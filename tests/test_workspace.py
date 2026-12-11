"""Integration and boundary checks. All networked services are simulated in process."""
import json
import os
import shutil
import tempfile
import unittest
import uuid
from base64 import b64encode
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

# Isolation must happen before the app imports settings or constructs its engine.
TEST_ROOT = Path(tempfile.gettempdir()).resolve()
TEMP = TEST_ROOT / ("tracebase-test-" + uuid.uuid4().hex)
TEMP.mkdir()
os.environ.update(DATA_DIR=str(TEMP), DEMO_MODE="true", HOST="127.0.0.1",
                  SECRET_KEY="test-only-" * 5, COOKIE_SECURE="false",
                  LLM_PROVIDER="offline", GITHUB_TOKEN="", LOCAL_REPO_PATH="",
                  PRIVATE_TERMS="ConfidentialCo", SESSION_HOURS="8")

from app.config import DEMO_USERS, MAX_BYTES, ROOT, settings  # noqa: E402
from app.database import Session, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Chunk, Module  # noqa: E402
from app.routes.code_routes import seed_samples  # noqa: E402
from app.services import ai_agent, git_connector  # noqa: E402
from app.services.anonymizer import Scrubber  # noqa: E402
from app.services.code_parser import chunks, language_for, normalize, symbols  # noqa: E402
from app.services.rag_engine import index  # noqa: E402

CLIENT_HEADERS = {"X-Tracebase": "1"}
PASSWORDS = {user: password for user, password, _ in DEMO_USERS}
VALID = {"purpose": "Read and validate batch input.", "flow": ["Read one record."],
         "dependencies": "Check the input file.", "self_evaluation": 86}


def tearDownModule():
    engine.dispose()
    if TEMP.resolve().parent == TEST_ROOT and TEMP.name.startswith("tracebase-test-"):
        shutil.rmtree(TEMP)


class Workspace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app, headers=CLIENT_HEADERS)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def setUp(self):
        self.client.cookies.clear()

    def login(self, name="engineer"):
        r = self.client.post("/api/login", json={"username": name, "password": PASSWORDS[name]})
        self.assertEqual(r.status_code, 200, r.text)
        return r

    def ask(self, mid=1, q="Explain the control flow", **extra):
        return self.client.post("/api/chat", json={"module_id": mid, "question": q, **extra})

    def upload(self, name, code):
        return self.client.post("/api/modules/upload", files={"file": (name, code)})

    def test_authentication_and_revocation(self):
        self.assertEqual(self.client.get("/api/modules").status_code, 401)
        self.assertEqual(self.client.get("/", follow_redirects=False).status_code, 303)
        self.assertIn("Demo accounts", self.client.get("/login").text)
        self.assertEqual(self.client.post("/api/login", json={
            "username": "engineer", "password": "bad"}).status_code, 401)
        cookie = self.login().headers["set-cookie"]
        self.assertIn("httponly", cookie.lower())
        self.assertIn("samesite=strict", cookie.lower())
        self.assertIn("AI Assistant", self.client.get("/").text)
        self.assertIn("default-src 'self'", self.client.get("/").headers["content-security-policy"])
        self.assertEqual(self.client.post("/api/logout", json={},
                                          headers={"Origin": "https://outside.invalid"}).status_code, 403)
        token = self.client.cookies.get("tracebase_session")
        self.assertEqual(self.client.post("/api/logout", json={}).status_code, 200)
        self.client.cookies.set("tracebase_session", token)
        self.assertEqual(self.client.get("/api/modules").status_code, 401)

    def test_all_extensions_and_structure(self):
        for ext, lang in {"cbl": "COBOL", "cob": "COBOL", "sql": "PL/SQL",
                          "pls": "PL/SQL", "pkb": "PL/SQL", "java": "Java"}.items():
            self.assertEqual(language_for("x." + ext.upper()), lang)
        for file in (ROOT / "sample_legacy_code").iterdir():
            lang = language_for(file.name)
            code = normalize(file.read_bytes(), lang)
            blocks = list(chunks(code, lang))
            self.assertGreater(len(blocks), 2)
            self.assertEqual("\n".join(b.text for b in blocks), code)
            s = symbols(code, lang)
            if lang == "COBOL":
                self.assertEqual(s["reads"], ["EMPLOYEE-FILE"])
                self.assertEqual(s["performs"], ["1000-CALCULATE-PAY", "2000-WRITE-PAYROLL"])
            elif lang == "Java":
                self.assertTrue(any("doPost" in b.label and b.end - b.start > 10 for b in blocks))
            else:
                self.assertNotIn("VALUES", s["calls"])

    def test_seed_idempotence_and_stored_vectors(self):
        with Session() as db:
            before = db.query(Chunk).count()
            seed_samples(db)
            self.assertEqual(db.query(Chunk).count(), before)
            self.assertEqual(db.query(Module).filter_by(origin="sample").count(), 3)
            self.assertGreater(len(db.query(Chunk).first().vector), 1000)
        index.last = None
        self.login()
        self.assertEqual(self.ask().status_code, 200)
        self.assertEqual(index.index.ntotal, before)

    def test_upload_validation_and_html_escaping(self):
        self.login()
        for name, code in [("invalid.py", b"oops"), ("broken.cob", b"bad syntax"),
                           ("broken.pls", b"BEGIN should_fail();"), ("empty.sql", b""),
                           ("binary.sql", b"\xffSELECT x"), ("bad.java", b"class Bad {"),
                           ("../file.cbl", b"source"), ("oversize.sql", b"x" * (MAX_BYTES + 1))]:
            self.assertIn(self.upload(name, code).status_code, (413, 422), name)
        good = b'\xef\xbb\xbfclass Safe {\r\n\tString x = "<script>alert(1)</script>";\r\n}'
        first = self.upload("Safe.java", good).json()
        self.assertEqual(first["id"], self.upload("Safe.java", good).json()["id"])
        data = self.client.get("/api/modules/" + str(first["id"])).json()
        self.assertNotIn("<script>", data["highlighted"])
        self.assertIn("&lt;script&gt;", data["highlighted"])
        self.assertIn("\n    String", data["code"])
        self.assertEqual(self.client.get("/api/modules/999999").status_code, 404)
        self.assertEqual(self.ask(q="   ").status_code, 422)

    def test_rbac(self):
        self.login("viewer")
        self.assertEqual(self.client.get("/api/modules/1").status_code, 200)
        self.assertEqual(self.ask().status_code, 403)
        self.assertEqual(self.upload("x.sql", b"SELECT 1 FROM dual;").status_code, 403)
        self.assertEqual(self.client.get("/api/history/1").status_code, 403)
        self.assertEqual(self.client.post("/api/feedback/1", json={"vote": 1}).status_code, 403)
        self.assertNotIn('id="composer"', self.client.get("/").text)
        self.login()
        self.assertEqual(self.client.get("/api/admin").status_code, 403)
        self.assertEqual(self.client.post("/api/modules/repository", json={
            "source": "local", "path": "x.sql"}).status_code, 403)
        self.login("admin")
        self.assertIn('id="repo"', self.client.get("/").text)
        self.assertTrue(self.client.get("/api/admin").json()["events"])

    def test_cross_module_retrieval_and_structured_output(self):
        self.login()
        for mid, target in [(3, 2), (2, 3)]:
            a = self.ask(mid, "What are the dependencies and downstream impact?").json()
            self.assertTrue(a["purpose"] and a["flow"] and a["dependencies"])
            self.assertEqual(a["confidence"], round(.65*a["similarity"] + .35*a["self_evaluation"]))
            linked = next(r for r in a["sources"] if r["module_id"] == target)
            self.assertIn("call", linked["relation"].lower())
            if target == 2:
                self.assertEqual(linked["start"], 1)
        self.assertIn("1.5", str(self.ask(1, "How is overtime calculated?").json()["flow"]))
        self.assertEqual(self.ask(3, previous_id=a["id"]).status_code, 404)

    def test_stream_history_and_correction_ownership(self):
        self.login()
        r = self.client.post("/api/chat?stream=true", json={"module_id": 1, "question": "Show errors"})
        events = [json.loads(line) for line in r.text.splitlines()]
        self.assertEqual([e["type"] for e in events], ["status", "answer"])
        aid = events[-1]["data"]["id"]
        path = "/api/feedback/" + str(aid)
        self.assertEqual(self.client.post(path, json={"vote": 0}).status_code, 422)
        for vote in (1, -1):
            self.assertEqual(self.client.post(path, json={"vote": vote, "notes": "Check EOF"}).status_code, 200)
        item = self.client.get("/api/history/1").json()[0]
        self.assertEqual(item["feedback"], {"vote": -1, "notes": "Check EOF"})
        self.login("admin")
        self.assertEqual(self.client.post(path, json={"vote": 1}).status_code, 404)
        self.assertNotIn(aid, [a["id"] for a in self.client.get("/api/history/1").json()])
        self.assertIn("Check EOF", str(self.client.get("/api/admin").json()["ratings"]))

    def test_sensitive_patterns(self):
        text = ("Client ID: NORTH8812, client_id=Private_client, api_key=KeyData, "
                "db_password=Secret77, 10.2.3.4:9080, owner@company.test, "
                "SELECT a.id FROM BigBank.Settlements a WHERE id = 'Code8901', "
                "jdbc:oracle:thin:@internal-db:9123/secret, 123-45-6789, ConfidentialCo")
        masked = Scrubber().mask(text)
        for secret in ("NORTH8812", "Private_client", "KeyData", "Secret77", "10.2.3.4",
                       "company.test", "BigBank", "Settlements", "Code8901", "internal-db",
                       "123-45-6789", "ConfidentialCo"):
            self.assertNotIn(secret, masked)
        self.assertNotIn("Real Person", Scrubber().mask("       AUTHOR. Real Person.", "COBOL"))

    def test_outbound_request_is_masked_including_feedback(self):
        self.login()
        code = b"CREATE PROCEDURE process_batch AS BEGIN\n/* HiddenName */\nUPDATE Bank.clients SET password='Secret777' WHERE id=99871;\nEND;"
        mid = self.upload("PrivateFilename.pls", code).json()["id"]
        first = self.ask(mid, "Where is 192.168.10.20?").json()
        self.client.post("/api/feedback/" + str(first["id"]),
                         json={"vote": -1, "notes": "Use admin@site.test. Verify rollback."})
        with patch.object(settings, "provider", "openai"), patch.object(
                ai_agent, "ask_model", return_value=ai_agent.Analysis(**VALID)) as model:
            result = self.ask(mid, "Client ID: NAME882, explain Bank.clients", previous_id=first["id"])
            self.assertEqual(result.status_code, 200, result.text)
            payload = json.dumps(model.call_args.args[0])
            self.assertIn("Verify rollback", payload)
            self.assertIn("UPDATE", payload)
            for secret in ("PrivateFilename", "HiddenName", "Bank.clients", "Secret777",
                           "99871", "192.168.10.20", "admin@site.test", "NAME882"):
                self.assertNotIn(secret, payload)
            self.assertEqual(result.json()["self_evaluation"], 86)

    def test_sdk_providers_and_failures(self):
        # Exercise the real SDK's URL construction, request serialization and response parsing.
        routes = []
        def respond(request):
            routes.append(str(request.url))
            self.assertEqual(request.method, "POST")
            self.assertEqual(json.loads(request.content)["response_format"]["type"], "json_object")
            return httpx.Response(200, json={"id": "test", "model": "test", "created": 1,
                "object": "chat.completion", "choices": [{"index": 0, "finish_reason": "stop",
                "message": {"role": "assistant", "content": json.dumps(VALID)}}]})
        def fake_send(client, request, **kwargs):
            response = respond(request)
            response.request = request
            return response
        env = dict(OPENAI_API_KEY="fake", OPENAI_BASE_URL="https://openai.invalid/v1",
                   AZURE_OPENAI_API_KEY="fake", AZURE_OPENAI_ENDPOINT="https://azure.invalid",
                   AZURE_OPENAI_DEPLOYMENT="test-deployment", OLLAMA_BASE_URL="http://localhost:11434/v1")
        with patch.dict(os.environ, env), patch.object(httpx.Client, "send", fake_send):
            for provider in ("openai", "azure", "ollama"):
                with patch.object(settings, "provider", provider):
                    self.assertEqual(ai_agent.ask_model({"question": "test"}).model_dump(), VALID)
        self.assertIn("openai.invalid/v1/chat/completions", routes[0])
        self.assertIn("deployments/test-deployment/chat/completions", routes[1])
        self.assertIn("localhost:11434/v1/chat/completions", routes[2])
        self.login()
        with patch.object(settings, "provider", "ollama"):
            with patch.object(httpx.HTTPTransport, "handle_request", side_effect=httpx.ReadTimeout("internal")):
                self.assertEqual(self.ask().status_code, 504)
            with patch.object(httpx.HTTPTransport, "handle_request", return_value=httpx.Response(
                    200, request=httpx.Request("POST", "https://unused.invalid"), json={"choices": []})):
                self.assertEqual(self.ask().status_code, 502)

    def test_github_reads_only_and_errors(self):
        self.login("admin")
        calls = []
        def get(client, url, **kwargs):
            calls.append(url)
            req = httpx.Request("GET", url)
            if url.endswith("/commits"):
                return httpx.Response(200, request=req, json=[{"sha": "a" * 40, "commit": {
                    "message": "Add report", "committer": {"date": "2024-10-03T12:00:00Z"}}}])
            return httpx.Response(200, request=req, json={"type": "file", "size": 19, "encoding": "base64",
                "content": b64encode(b"SELECT 1 FROM dual;").decode()})
        body = {"source": "github", "repository": "team/demo", "path": "db/report.sql"}
        endpoint = "/api/modules/repository"
        with patch.object(git_connector.httpx.Client, "get", get):
            response = self.client.post(endpoint, json=body)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(calls, ["https://api.github.com/repos/team/demo/commits",
                                 "https://api.github.com/repos/team/demo/contents/db/report.sql"])
        view = self.client.get("/api/modules/" + str(response.json()["id"])).json()
        self.assertEqual(view["commits"][0]["message"], "Add report")
        with patch.object(git_connector.httpx.Client, "get", side_effect=httpx.ReadTimeout("test")):
            self.assertEqual(self.client.post(endpoint, json=body).status_code, 504)
        for path in ("../x.java", "dir/../x.sql", "C:\\foo.sql", "-bad.java", "/abs.sql"):
            self.assertEqual(self.client.post(endpoint, json={**body, "path": path}).status_code, 422)

    @unittest.skipUnless(shutil.which("git"), "Git is optional except for the local connector")
    def test_local_git_reads_head_without_mutation(self):
        from git import Actor, Repo
        self.login("admin")
        root = TEMP / "test_repo"
        person = Actor("Demo Author", "demo@example.invalid")
        with Repo.init(root) as repo:
            path = root / "head.sql"
            path.write_text("SELECT 1 FROM dual;", encoding="utf-8")
            repo.index.add(["head.sql"])
            head = repo.index.commit("Create report", author=person, committer=person)
            path.write_text("Working changes", encoding="utf-8")
            with patch.object(settings, "repo", str(root)):
                r = self.client.post("/api/modules/repository", json={"source": "local", "path": "head.sql"})
            self.assertEqual(r.status_code, 200, r.text)
            view = self.client.get("/api/modules/" + str(r.json()["id"])).json()
            self.assertEqual(view["code"], "SELECT 1 FROM dual;")
            self.assertEqual(view["commits"][0]["sha"], head.hexsha)
            self.assertEqual(path.read_text(encoding="utf-8"), "Working changes")
            self.assertEqual(repo.head.commit, head)


if __name__ == "__main__":
    unittest.main()
