"""Save the agent's answer as a simple PDF in the agent's files (no extra library needed).

The PDF uses the built-in Helvetica font, so it holds Western European letters; other characters
(e.g. Hindi) show as '?'. The rupee sign is written as 'Rs.'.
"""
import re
import textwrap

from backend.tools.base import Tool, ToolContext, ToolError
from backend.tools.files import unique_name

MAX_CONTENT = 20_000
PAGE_W, PAGE_H, MARGIN = 595, 842, 56  # A4 in points
STYLES = {"title": ("F2", 18, 24), "heading": ("F2", 13, 20), "text": ("F1", 11, 15)}


# Characters models often write that the built-in font lacks, mapped to ones it has.
_PLAIN = str.maketrans({"\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2015": "-", "\u2212": "-",
                        "\u202f": " ", "\u2009": " ", "\u200b": "", "\u2192": "->", "\u2190": "<-"})


def _pdf_text(text: str) -> bytes:
    data = text.replace("₹", "Rs.").translate(_PLAIN).encode("cp1252", errors="replace")
    return data.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def _lines(title: str, content: str) -> list[tuple[str, str]]:
    """(style, text) lines, wrapped to the page width. Markdown marks are turned into plain styles."""
    out = [("title", t) for t in textwrap.wrap(title, 46)] + [("text", "")]
    for raw in content.replace("\r\n", "\n").split("\n"):
        line = raw.replace("**", "").replace("`", "").rstrip()
        heading = re.match(r"^\s*#{1,6}\s+(.*)", line)
        bullet = re.match(r"^\s*(?:[-*•]|\d+[.)])\s+(.*)", line)
        if not line.strip():
            out.append(("text", ""))
        elif heading:
            out += [("heading", t) for t in textwrap.wrap(heading.group(1), 64)]
        elif bullet:
            mark = "• " if re.match(r"^\s*[-*•]", line) else line.strip().split()[0] + " "
            wrapped = textwrap.wrap(bullet.group(1), 80)
            out += [("text", (mark if i == 0 else "   ") + t) for i, t in enumerate(wrapped)]
        elif line.strip().startswith("|") and set(line.strip()) <= set("|-: "):
            continue  # a Markdown table rule
        else:
            out += [("text", t) for t in textwrap.wrap(line.strip().strip("|").replace(" | ", "   "), 84)]
    return out


def build_pdf(title: str, content: str) -> bytes:
    pages, page, y = [], [], PAGE_H - MARGIN
    for style, text in _lines(title, content):
        font, size, step = STYLES[style]
        if y - step < MARGIN:
            pages.append(page)
            page, y = [], PAGE_H - MARGIN
        y -= step
        if text:
            page.append(b"BT /%s %d Tf %d %d Td (%s) Tj ET" % (font.encode(), size, MARGIN, y, _pdf_text(text)))
    pages.append(page)
    return write_pdf(pages)


def write_pdf(pages: list[list[bytes]], footer: bool = True) -> bytes:
    """A PDF file from pages of drawing commands (fonts: F1 Helvetica, F2 Helvetica-Bold)."""
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", None,
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"]
    kids = []
    for n, lines in enumerate(pages, 1):
        foot = [b"BT /F1 9 Tf %d %d Td (Page %d of %d) Tj ET" % (PAGE_W - MARGIN - 60, MARGIN // 2, n, len(pages))]
        stream = b"\n".join(lines + (foot if footer else []))
        objects.append(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream))
        objects.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] /Contents %d 0 R "
                       b"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> >>" % (PAGE_W, PAGE_H, len(objects)))
        kids.append(b"%d 0 R" % len(objects))
    objects[1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (b" ".join(kids), len(kids))

    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for i, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (i, body)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    return bytes(out)


def _run(args: dict, ctx: ToolContext) -> dict:
    title = str(args.get("title") or "").strip()[:120]
    content = str(args.get("content") or "").strip()
    if not title or not content:
        raise ToolError("Give a 'title' and the text to save in 'content'.")
    if len(content) > MAX_CONTENT:
        raise ToolError(f"'content' is too long (max {MAX_CONTENT} characters). Shorten it first.")
    data = build_pdf(title, content)
    ctx.data_dir.mkdir(parents=True, exist_ok=True)
    name = unique_name(ctx, args.get("file") or title, ".pdf", "report")
    (ctx.data_dir / name).write_bytes(data)
    return {"file": name, "size": len(data), "note": "Saved in the agent's files. Download it from the agent page."}


TOOL = Tool(
    name="pdf_export",
    description="Save text (a summary, report or answer) as a PDF file the user can download. "
                "Use '# ' for headings and '- ' for bullet points.",
    args={"title": "the title at the top of the PDF", "content": "the text to save",
          "file": "optional file name, e.g. summary.pdf"},
    run=_run,
)
