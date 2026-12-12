import base64
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

from backend.tools.base import Tool, ToolContext, ToolError

API = "https://api.github.com"
TIMEOUT = 10
MAX_TEXT = 8_000
MAX_ENTRIES = 100
_REPO = re.compile(r"^(?:https?://github\.com/)?([A-Za-z0-9-]{1,39})/([A-Za-z0-9._-]{1,100}?)(?:\.git)?/?$")


def api_get(path: str, raw: bool = False):
    """GET from the GitHub API. Tests replace this function."""
    headers = {"User-Agent": "AgentOS", "Accept": "application/vnd.github.raw" if raw else
               "application/vnd.github+json"}
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(API + path, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            body = response.read(2_000_000).decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise ToolError("Repository or path not found (it must be public).")
        if e.code in (403, 429):
            raise ToolError("GitHub's limit for requests without a token was reached; try again later.")
        raise ToolError(f"GitHub answered with error {e.code}.")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ToolError(f"GitHub is not reachable right now: {e}")
    return body if raw else json.loads(body)


def _repo(raw) -> tuple[str, str]:
    m = _REPO.match(str(raw or "").strip())
    if not m:
        raise ToolError("Give the repository as 'owner/name' or its github.com link.")
    return m.group(1), m.group(2)


def _cut(text: str) -> dict:
    return {"text": text[:MAX_TEXT], "cut": len(text) > MAX_TEXT}


def run(args: dict, ctx: ToolContext):
    owner, name = _repo(args.get("repo"))
    base = f"/repos/{owner}/{name}"
    path = str(args.get("path") or "").strip().strip("/")
    if ".." in path.split("/"):
        raise ToolError("Invalid path.")
    if path:
        item = api_get(f"{base}/contents/{urllib.parse.quote(path)}")
        if isinstance(item, list):
            return {"repo": f"{owner}/{name}", "path": path,
                    "entries": [{"name": e.get("name"), "type": e.get("type")} for e in item[:MAX_ENTRIES]]}
        if item.get("type") != "file":
            raise ToolError("That path is not a file or folder.")
        if item.get("size", 0) > 1_000_000:
            raise ToolError("That file is too big to read here.")
        content = base64.b64decode(item.get("content") or "").decode("utf-8", errors="replace")
        return {"repo": f"{owner}/{name}", "path": path, **_cut(content)}
    info = api_get(base)
    try:
        readme = api_get(f"{base}/readme", raw=True)
    except ToolError:
        readme = ""
    try:
        top = api_get(f"{base}/contents")
    except ToolError:
        top = []
    return {
        "repo": info.get("full_name") or f"{owner}/{name}",
        "description": info.get("description"),
        "language": info.get("language"),
        "topics": info.get("topics") or [],
        "stars": info.get("stargazers_count"),
        "forks": info.get("forks_count"),
        "last_push": info.get("pushed_at"),
        "url": info.get("html_url"),
        "files": [{"name": e.get("name"), "type": e.get("type")} for e in (top or [])[:MAX_ENTRIES]],
        "readme": _cut(readme),
    }


TOOL = Tool(
    name="github_reader",
    description="Read a public GitHub repository: description, language, topics, top-level files and "
                "README, or one file or folder when 'path' is given. Useful to explain a project or "
                "write resume points from it.",
    args={"repo": "owner/name or https://github.com/owner/name",
          "path": "optional file or folder inside the repo, e.g. backend/main.py"},
    run=run,
)
