"""Read and write the documents kept in an agent's file folder (resume, notes, job description).

Shared by the resume and interview tools. Only the base file name is used, so a name
like '../x' can never leave the agent's folder.
"""
import re
import zipfile
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from pypdf import PdfReader

from backend.tools.base import ToolContext, ToolError

DOCUMENT_TYPES = (".pdf", ".docx", ".txt", ".md")
MAX_TEXT = 60_000  # characters kept from one document
# Code files the code_file tool may save (text only; nothing in the agent's files is ever run).
CODE_TYPES = (".py", ".js", ".ts", ".tsx", ".jsx", ".java", ".c", ".cpp", ".html", ".css", ".sql", ".json", ".sh")

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def available(ctx: ToolContext, types=DOCUMENT_TYPES) -> list[str]:
    if not ctx.data_dir.is_dir():
        return []
    return sorted(p.name for p in ctx.data_dir.iterdir() if p.is_file() and p.suffix.lower() in types)


def _docx_text(data: bytes) -> str:
    from xml.etree import ElementTree

    try:
        with zipfile.ZipFile(BytesIO(data)) as z:
            root = ElementTree.fromstring(z.read("word/document.xml"))
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError):
        raise ToolError("Could not read this Word file. Save it again as .docx or upload a PDF.")
    lines = []
    for para in root.iter(_W + "p"):
        text = "".join(t.text or "" for t in para.iter(_W + "t")).strip()
        if text:
            lines.append(text)
    return "\n".join(lines)


def _pdf_text(data: bytes) -> str:
    try:
        reader = PdfReader(BytesIO(data))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception:
        raise ToolError("Could not read this PDF (it may be damaged or password protected).")


def read_document(ctx: ToolContext, name) -> str:
    """Text of a PDF, DOCX, TXT or MD file uploaded to the agent."""
    if not name or not str(name).strip():
        raise ToolError(f"Give the file name in 'file'. Files you can use: {available(ctx) or 'none'}")
    path = ctx.data_dir / Path(str(name).strip()).name
    if path.suffix.lower() not in DOCUMENT_TYPES or not path.is_file():
        raise ToolError(f"File '{name}' not found. Files you can use: {available(ctx) or 'none'}")
    return document_text(path.name, path.read_bytes())


def document_text(name: str, data: bytes) -> str:
    """Text of PDF, DOCX, TXT or MD file contents (also used for uploads on the Resume page)."""
    suffix = Path(name).suffix.lower()
    if suffix not in DOCUMENT_TYPES:
        raise ToolError("Only .pdf, .docx, .txt and .md files can be read.")
    if suffix == ".pdf":
        text = _pdf_text(data)
    elif suffix == ".docx":
        text = _docx_text(data)
    else:
        text = data.decode("utf-8", errors="replace")
    text = re.sub(r"[ \t]+", " ", text).strip()
    if not text:
        raise ToolError("No readable text found in this file (a scanned PDF cannot be read).")
    return text[:MAX_TEXT]


def text_from_args(ctx: ToolContext, args: dict, file_key: str, text_key: str, label: str) -> str:
    """Use the pasted text if given, otherwise read the named file."""
    text = str(args.get(text_key) or "").strip()
    if text:
        return text[:MAX_TEXT]
    if args.get(file_key):
        return read_document(ctx, args.get(file_key))
    raise ToolError(f"Give the {label} as text in '{text_key}' or as an uploaded file in '{file_key}'.")


# --- writing a simple Word file (no extra library needed) ---

_CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/word/document.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
    '</Types>'
)
_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" '
    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
    'Target="word/document.xml"/></Relationships>'
)


def _run(text: str, size: int, bold: bool = False) -> str:
    props = f'<w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>{"<w:b/>" if bold else ""}' \
            f'<w:sz w:val="{size}"/></w:rPr>'
    return f'<w:r>{props}<w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def _para(text: str, size: int = 22, bold: bool = False, center: bool = False,
          bullet: bool = False, space_after: int = 80) -> str:
    props = f'<w:spacing w:after="{space_after}"/>'
    if center:
        props += '<w:jc w:val="center"/>'
    if bullet:
        props += '<w:ind w:left="360" w:hanging="240"/>'
        text = "• " + text
    return f'<w:p><w:pPr>{props}</w:pPr>{_run(text, size, bold)}</w:p>'


def build_docx(title: str, subtitle: str, sections: list[tuple[str, list[str]]]) -> bytes:
    """A plain one-column document: name, contact line, then headed sections of bullet lines."""
    body = [_para(title, size=36, bold=True, center=True, space_after=40)]
    if subtitle:
        body.append(_para(subtitle, size=20, center=True, space_after=200))
    for heading, lines in sections:
        body.append(_para(heading.upper(), size=24, bold=True, space_after=60))
        for line in lines:
            body.append(_para(line, bullet=True))
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
        + "".join(body)
        + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
          '<w:pgMar w:top="1000" w:right="1000" w:bottom="1000" w:left="1000"/></w:sectPr>'
          '</w:body></w:document>'
    )
    out = BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", _CONTENT_TYPES)
        z.writestr("_rels/.rels", _RELS)
        z.writestr("word/document.xml", document)
    return out.getvalue()


def unique_name(ctx: ToolContext, raw, suffix: str, default: str) -> str:
    """A safe file name with this suffix that does not overwrite a file already in the agent's folder."""
    stem = re.sub(r"[^A-Za-z0-9_ -]", "", Path(str(raw or "")).stem).strip()[:60] or default
    name, n = f"{stem}{suffix}", 2
    while (ctx.data_dir / name).exists():
        name, n = f"{stem}-{n}{suffix}", n + 1
    return name
