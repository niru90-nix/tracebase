# Tracebase

A local, read-only legacy code assistant for application maintenance. FastAPI serves a Jinja2 workspace with plain JavaScript, CSS and locally highlighted source. SQLite keeps immutable source snapshots, vectors, sessions, audit events, answers and feedback. FAISS runs on the CPU.

**Start with the synthetic samples.** The default offline engine uses deterministic code analysis. It needs no model, network connection or API key after installation. For generative answers, select OpenAI, Azure OpenAI or an Ollama server. The selected provider appears in the workspace.

## 1. Run locally

Use 64-bit CPython 3.10–3.12. Python 3.12 is the tested version. Git is optional unless you want to read a local repository. Extract the ZIP and open a terminal in the directory containing `run.py`.

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe run.py
```

These commands work without changing the PowerShell execution policy. If you use another supported version, change the version selector on the first line. Copy the example only on first setup to preserve your settings.

### macOS or Linux

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python run.py
```

Open [the local workspace](http://127.0.0.1:8000). On each startup the app initializes the database, reconciles the accounts, indexes missing samples and starts Uvicorn. No frontend build or separate database service is required. Use **Ctrl+C** to stop. Once the virtual environment is active, `python run.py` is the single start command. You can also omit the `.env` file for the default demo.

## 2. Try a maintenance task

1. Select **Maintenance Engineer** on the sign-in screen and click **Sign in**. The three roles have separate accounts.
2. Open **payroll_calc.cbl**. Ask “How is overtime calculated?” Review the arithmetic and use the line references to jump into the source. The external `EMPLOYEE-REC` copybook is intentionally unavailable. Check it separately before making layout changes.
3. Open **LegacyBillingServlet.java** and choose **Find dependencies**. Follow the link into **order_reconcile.sql**. Return to the servlet to continue the conversation. Check how the caller manages commit and rollback.
4. Expand the confidence indicator to see the inputs to the estimate. Vote on an answer and choose **Add note** to record a correction. **Question history** restores any of the last 30 answers for your account and that snapshot. **New chat** clears the current view while retaining history.
5. Use **Upload file** to ingest your own UTF-8 snapshot. For Git imports, sign in as **Admin**. Click the file name above the editor for provenance and commit history.

| Role | Username | Demo password | Access |
| --- | --- | --- | --- |
| Maintenance_Engineer | `engineer` | `Engineer-demo1!` | Browse, upload, ask questions and rate own answers |
| Read_Only_Viewer | `viewer` | `Viewer-demo1!` | Browse source and inspect history of Git snapshots |
| Admin | `admin` | `Admin-demo1!` | Engineer access, Git import, activity log and feedback review |

The profile menu contains **Sign out** and, for admins, **Activity & feedback**. On narrow screens use the top-left explorer button and the Source and Assistant tabs. **Enter** submits a question. **Shift+Enter** inserts a line break.

## 3. Choose a model

Edit `.env` and restart the app. Existing environment variables take precedence. The default `LLM_PROVIDER=offline` never calls a model. For each other provider, use a deployment that supports Chat Completions, JSON object mode and the requested output length. `LLM_TIMEOUT` defaults to 35 seconds per SDK operation. Automatic retries are off.

| Provider | Settings in `.env` |
| --- | --- |
| OpenAI | Set `LLM_PROVIDER=openai`, supply `OPENAI_API_KEY` and choose an available `OPENAI_MODEL`. The default base URL is `https://api.openai.com/v1`. |
| Azure OpenAI | Set `LLM_PROVIDER=azure`, `AZURE_OPENAI_ENDPOINT` to the resource root, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_DEPLOYMENT` to the deployment name and `AZURE_OPENAI_API_VERSION` to a supported version. |
| Ollama | Start your local server and pull a suitable model, for example with `ollama pull llama3.2`. Set `LLM_PROVIDER=ollama`, `OLLAMA_MODEL=llama3.2` and `OLLAMA_BASE_URL=http://127.0.0.1:11434/v1`. The server needs enough memory for the selected model and context. |

See the [OpenAI Python SDK](https://github.com/openai/openai-python/tree/v1.109.1) and [Ollama compatibility guide](https://docs.ollama.com/openai) for provider details. Model availability depends on your account or local installation. Cloud use can incur charges. Errors are surfaced without silently substituting an offline answer.

## 4. Import source without modifying it

Supported extensions are `.cbl` and `.cob` for COBOL, `.sql`, `.pls` and `.pkb` for PL/SQL, and `.java` for Java. Each snapshot is limited to 512 KiB, 16,000 lines, 4,000 characters per line and 800 sections. Convert EBCDIC or other legacy encodings to UTF-8 first. The parser normalizes tabs, line endings, trailing spaces and fixed-format COBOL sequence columns. Syntax checks catch common structural errors but cannot validate every dialect. Source is never compiled or executed.

- **GitHub** — Choose **Import from Git**, enter `owner/repository`, a branch, tag or SHA and one relative file path. The connector uses only GET requests to GitHub’s [commit history](https://docs.github.com/en/rest/commits/commits) and [repository contents](https://docs.github.com/en/rest/repos/contents) endpoints. Prefer a commit SHA for reproducible imports. For private repositories, give the server a narrowly scoped read-only `GITHUB_TOKEN`. Redirects are disabled.
- **Local Git** — Set `LOCAL_REPO_PATH` to one approved existing worktree, restart, and select **Local Git · HEAD**. Use a path such as `src/billing/Invoice.java`. GitPython reads the committed blob and up to five commit subjects, timestamps and hashes. Uncommitted edits, untracked files and symbolic links are excluded. There is no checkout, fetch, push or file write to that repository.
- **Snapshots** — Reimporting the same normalized source, provenance and revision reuses its record. Changes create a new record. The library is shared by every signed-in user. The app does not synchronize in the background.

## 5. Retrieval, confidence and feedback

The parser identifies COBOL divisions, paragraphs and PERFORM targets, PL/SQL subprograms, cursors and exception blocks, and Java classes, methods and handlers. A token and character budget bounds each section at line boundaries. Local feature hashing converts identifiers, split words and maintenance concepts into normalized 1,536-dimensional vectors. This is a lightweight lexical embedding scheme. It can miss synonyms and indirect calls.

SQLite stores each vector with its module ID, section label and line range. The module record holds the code and revision history. A CPU FAISS inner-product index is built lazily and refreshed after ingestion. Retrieval takes up to three selected-module sections and two related sections based on detected calls, declarations and shared tables. Dynamic dispatch, generated SQL and omitted dependencies require human review.

The browser consumes newline-delimited JSON progress events followed by a validated answer. The score is `round(0.65 × retrieval + 0.35 × assessment)`. Retrieval is the best selected-module cosine similarity expressed as a percentage. Assessment is the model’s 0–100 self-evaluation, or a rule-based structural coverage estimate in offline mode. The score is a heuristic, not a calibrated probability of correctness.

The next model request can include the previous question and up to three recent nonempty correction notes from the same user and snapshot. Feedback updates a single vote per answer. It does not train model weights. Offline mode records feedback for review and uses source rules to answer.

## 6. Privacy and security boundaries

**Use synthetic or approved material only.** The regex scrubber reduces exposure. It cannot guarantee anonymization, protect every proprietary rule or establish compliance with an agreement.

- Source is parsed, embedded and searched locally. Before any model call, one request-scoped scrubber processes the full source before slicing it, the question, preceding question and feedback. It strips code comments and masks quoted literals, numeric constants, common credentials, IP addresses, email addresses, client identifiers, table references and qualified names. Add organization-specific terms to `PRIVATE_TERMS`, separated by commas.
- Masked code structure, unrecognized names, line ranges, revision dates and pseudonymous relationships can reach the configured provider. Raw filenames, paths, commit messages, author names and Git credentials are excluded from model context. Treat model output, imported code and user notes as untrusted. Test masking against your data before enabling external calls.
- The default `data/workspace.sqlite3` contains **unencrypted** normalized code, questions, answers and corrections. Protect the directory and backups. All roles can read all snapshots. Administrators can inspect recent feedback and audit events. Use separate data directories for different trust boundaries. There is no automatic retention policy.
- Demo credentials are public and restricted by the launcher to loopback. Before using confidential source, use a fresh `DATA_DIR`, set `DEMO_MODE=false`, supply distinct `ADMIN_PASSWORD`, `ENGINEER_PASSWORD` and `VIEWER_PASSWORD` values of at least 12 characters, and set `SECRET_KEY` using `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Keep `.env` private. Never switch a sensitive database back to demo mode.
- Passwords use salted scrypt. The server stores HMAC digests of random, revocable session cookies. Cookies are HttpOnly and SameSite Strict. Sessions default to eight hours. With no demo secret set, sessions are invalidated on restart. The API requires `X-Tracebase: 1` on POST requests and checks the browser origin. Use HTTPS and `COOKIE_SECURE=true` behind a trusted proxy. Keep this single-process prototype local. Before wider deployment add rate limiting, organization identity management, encrypted storage, retention controls and security review.

## 7. Verify or troubleshoot

From the project directory, use the same interpreter that runs the server.

```sh
python -m unittest discover -s tests -v
```

The suite creates an isolated SQLite store and a temporary Git repository. HTTP services are simulated, including the three SDK integrations, invalid responses and timeouts. The local Git test skips if Git is missing. No real API keys are needed.

| Symptom | What to check |
| --- | --- |
| Port already in use | Set `PORT=8001` in `.env`, restart and open that port. |
| Missing FAISS wheel | Use 64-bit CPython 3.12 and install the pinned requirements in a fresh environment. |
| Login does not persist | Use one hostname consistently. Leave `COOKIE_SECURE=false` for a local HTTP demo. |
| GitHub access error | Verify the path, ref, token permissions and rate limits. Check that Git is on PATH for local reads. |
| Model error | Check the endpoint, deployment, JSON mode, context capacity and timeout. Select offline mode to test the local pipeline independently. |
| Need a clean demo | Stop the server, select a new empty `DATA_DIR`, then restart. The former database remains untouched. |
