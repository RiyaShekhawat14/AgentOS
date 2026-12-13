"""Read an uploaded PDF, Word, text or Markdown file, e.g. to summarise it or answer questions about it."""
from backend.tools.base import Tool, ToolContext
from backend.tools.files import read_document

MAX_CHARS = 12_000  # about 3,000 words: keeps one step inside the model's per-minute limit


def _run(args: dict, ctx: ToolContext) -> dict:
    text = read_document(ctx, args.get("file"))
    return {"file": str(args.get("file")).strip(), "characters": len(text),
            "truncated": len(text) > MAX_CHARS, "text": text[:MAX_CHARS]}


TOOL = Tool(
    name="document_reader",
    description="Read the text of a PDF, Word (.docx), .txt or .md file the user uploaded or attached, "
                "for example to summarise it.",
    args={"file": "the file name, e.g. report.pdf"},
    run=_run,
)
