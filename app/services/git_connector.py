"""GET-only GitHub access and blob inspection of an operator-selected local HEAD."""
import base64
import binascii
import re
from pathlib import Path
from urllib.parse import quote

import httpx
from fastapi import HTTPException

from ..config import MAX_BYTES, settings
from .code_parser import SourceError, language_for


def checked_path(path):
    if ("\\" in path or ":" in path or any(ord(c) < 32 for c in path)
            or any(part in ("", ".", "..", ".git") or part.startswith("-")
                   for part in path.split("/"))):
        raise SourceError("Choose a relative repository path without traversal or options.")
    name = path.split("/")[-1]
    language_for(name)
    return name


def local(path):
    if not settings.repo:
        raise HTTPException(409, "No local repository is configured. Set LOCAL_REPO_PATH.")
    try:
        from git import GitCommandError, InvalidGitRepositoryError, NoSuchPathError, Repo
    except ImportError:
        raise HTTPException(503, "Local imports require Git on the server PATH.") from None
    try:
        root = Path(settings.repo).resolve(strict=True)
        with Repo(root, search_parent_directories=False) as repo:
            repo.git.update_environment(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1",
                                        GIT_LITERAL_PATHSPECS="1", GIT_TERMINAL_PROMPT="0")
            # Resolve the immutable tree, never the working tree or a user-supplied ref.
            head = repo.head.commit
            blob = head.tree / path
            if blob.type != "blob" or blob.mode not in (0o100644, 0o100755):
                raise SourceError("Select a regular tracked file, not a link or submodule.")
            if blob.size > MAX_BYTES:
                raise SourceError("Repository file exceeds 512 KiB.")
            code = blob.data_stream.read()
            history = [{"sha": c.hexsha, "date": c.committed_datetime.isoformat(),
                        "message": c.summary[:140]}
                       for c in repo.iter_commits(head.hexsha, paths=[path], max_count=5)]
            return code, f"{root.name}/{path}", history
    except SourceError:
        raise
    except (OSError, KeyError, ValueError, GitCommandError, InvalidGitRepositoryError,
            NoSuchPathError, TypeError, AttributeError):
        raise HTTPException(404, "Cannot read that tracked file at the configured repository HEAD.") from None


def github(repository, path, ref):
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repository, re.ASCII) or any(
            x in (".", "..") for x in repository.split("/")):
        raise SourceError("Provide a GitHub repository in owner/repository form.")
    if not re.fullmatch(r"[\w./-]{1,160}", ref):
        raise SourceError("Enter a branch name, tag or commit SHA.")
    headers = {"Accept": "application/vnd.github+json"}
    if settings.github_token:
        headers["Authorization"] = "Bearer " + settings.github_token
    url = f"https://api.github.com/repos/{repository}"
    try:
        with httpx.Client(headers=headers, timeout=12, follow_redirects=False) as client:
            log = client.get(url + "/commits", params={"path": path, "sha": ref, "per_page": 5})
            log.raise_for_status()
            history = [{"sha": item["sha"], "date": item["commit"]["committer"]["date"],
                        "message": item["commit"]["message"].split("\n")[0][:140]}
                       for item in log.json()]
            if not history:
                raise HTTPException(404, "No commit for this path and ref.")
            data = client.get(url + "/contents/" + quote(path, safe="/"), params={"ref": ref})
            data.raise_for_status()
            payload = data.json()
            if not isinstance(payload, dict) or payload.get("type") != "file":
                raise SourceError("Choose a single regular repository file.")
            if payload["size"] > MAX_BYTES or payload["encoding"] != "base64":
                raise SourceError("Select a text file of at most 512 KiB.")
            return (base64.b64decode(payload["content"]), f"{repository}@{ref}/{path}", history)
    except SourceError:
        raise
    except httpx.TimeoutException:
        raise HTTPException(504, "GitHub timed out. Try again.") from None
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        if status == 404:
            raise HTTPException(404, "GitHub could not find this repository, ref or path.") from None
        if status in (401, 403, 429):
            raise HTTPException(502, "Check GitHub read access and API rate limits.") from None
        raise HTTPException(502, "GitHub could not return this file.") from None
    except (httpx.HTTPError, KeyError, TypeError, ValueError, binascii.Error):
        raise HTTPException(502, "Invalid or unavailable GitHub response.") from None


def fetch(request):
    name = checked_path(request.path)
    if request.source == "local":
        return name, *local(request.path)
    return name, *github(request.repository, request.path, request.ref or "HEAD")
