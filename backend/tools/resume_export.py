import re

from backend.tools.base import Tool, ToolContext, ToolError
from backend.tools.files import build_docx

MAX_SECTIONS = 12
MAX_LINES = 20
MAX_LINE_LENGTH = 400


def _file_name(raw, ctx: ToolContext) -> str:
    stem = re.sub(r"[^A-Za-z0-9_ -]", "", str(raw or "").rsplit(".", 1)[0]).strip() or "resume"
    stem = stem[:60]
    name, n = f"{stem}.docx", 2
    while (ctx.data_dir / name).exists():  # never overwrite a file the user uploaded
        name, n = f"{stem}-{n}.docx", n + 1
    return name


def _sections(raw) -> list[tuple[str, list[str]]]:
    if isinstance(raw, dict):
        items = list(raw.items())
    elif isinstance(raw, list):
        items = [(s.get("heading"), s.get("lines")) for s in raw if isinstance(s, dict)]
    else:
        raise ToolError("'sections' must be an object like {\"Skills\": [\"Python, SQL\"], ...}.")
    sections = []
    for heading, lines in items[:MAX_SECTIONS]:
        heading = str(heading or "").strip()[:60]
        if isinstance(lines, str):
            lines = [lines]
        if not heading or not isinstance(lines, list):
            continue
        clean = [str(ln).strip()[:MAX_LINE_LENGTH] for ln in lines[:MAX_LINES] if str(ln).strip()]
        if clean:
            sections.append((heading, clean))
    if not sections:
        raise ToolError("Give at least one section with lines in 'sections'.")
    return sections


def run(args: dict, ctx: ToolContext):
    name = str(args.get("name") or "").strip()[:80]
    if not name:
        raise ToolError("Give the person's name in 'name'.")
    contact = str(args.get("contact") or "").strip()[:200]
    sections = _sections(args.get("sections"))
    file_name = _file_name(args.get("file_name"), ctx)
    ctx.data_dir.mkdir(parents=True, exist_ok=True)
    data = build_docx(name, contact, sections)
    (ctx.data_dir / file_name).write_bytes(data)
    return {"file": file_name, "size": len(data), "sections": [h for h, _ in sections],
            "note": "Saved in the agent's files. Download it from the agent page."}


TOOL = Tool(
    name="resume_export",
    description="Save a resume as a Word (.docx) file in the agent's files. Write the content yourself "
                "first (tailored to the job), then call this tool. Never invent experience or skills.",
    args={"name": "person's full name (title of the resume)",
          "contact": "one line: email | phone | LinkedIn | GitHub",
          "sections": "object of section heading -> list of lines, e.g. "
                      "{\"Skills\": [\"Python, SQL\"], \"Projects\": [\"AgentOS - ...\"]}",
          "file_name": "optional file name, e.g. resume-google"},
    run=run,
)
