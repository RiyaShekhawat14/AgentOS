"""Save code the agent wrote as a file the user can download and put in their own project folder.

The file is only saved, never run.
"""
from pathlib import Path

from backend.tools.base import Tool, ToolContext, ToolError
from backend.tools.files import CODE_TYPES, unique_name

MAX_CODE = 100_000


def _run(args: dict, ctx: ToolContext) -> dict:
    code = str(args.get("code") or "")
    raw_name = str(args.get("file") or "").strip()
    suffix = Path(raw_name).suffix.lower()
    if suffix not in CODE_TYPES:
        raise ToolError(f"Give a file name in 'file' ending in one of: {', '.join(CODE_TYPES)}.")
    if not code.strip():
        raise ToolError("Give the code to save in 'code'.")
    if len(code) > MAX_CODE:
        raise ToolError(f"'code' is too long (max {MAX_CODE} characters).")
    ctx.data_dir.mkdir(parents=True, exist_ok=True)
    name = unique_name(ctx, raw_name, suffix, "code")
    (ctx.data_dir / name).write_text(code, encoding="utf-8")
    return {"file": name, "lines": code.count("\n") + 1,
            "note": "Saved in the agent's files (not run). Download it from the agent page."}


TOOL = Tool(
    name="code_file",
    description="Save code you wrote as a file (e.g. app.py, index.html) that the user can download. "
                "The code is only saved, never run.",
    args={"file": "file name with its extension, e.g. app.py", "code": "the full code"},
    run=_run,
)
