"""An ATS-friendly resume PDF: one column, real text, standard headings, no tables or pictures.

Applicant tracking systems read the text of a PDF from top to bottom, so the layout stays plain:
the name, the contact lines, then each section heading followed by its lines as bullets.
"""
from backend.tools.pdf_export import PAGE_H, PAGE_W, _PLAIN, _pdf_text, write_pdf
from backend.tools.resume_parser import _section_of

MARGIN = 50
WIDTH = PAGE_W - 2 * MARGIN
INDENT = 12  # text after the bullet

# Helvetica character widths (1/1000 of the font size) for the printable ASCII characters.
_W = [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,
      556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,
      1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
      667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,
      333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
      556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584]


def text_width(text: str, size: float, bold: bool = False) -> float:
    units = sum(_W[ord(c) - 32] if 32 <= ord(c) <= 126 else 556 for c in text.translate(_PLAIN))
    return units * size / 1000 * (1.06 if bold else 1)


def wrap(text: str, size: float, width: float, bold: bool = False) -> list[str]:
    """Split text into lines that fit the width (a word longer than the line is cut)."""
    lines, line = [], ""
    for word in text.split():
        while text_width(word, size, bold) > width:  # e.g. a very long link
            cut = len(word)
            while cut > 1 and text_width(word[:cut], size, bold) > width:
                cut -= 1
            if line:
                lines.append(line)
                line = ""
            lines.append(word[:cut])
            word = word[cut:]
        trial = f"{line} {word}".strip()
        if line and text_width(trial, size, bold) > width:
            lines.append(line)
            line = word
        else:
            line = trial
    if line:
        lines.append(line)
    return lines


class _Pages:
    def __init__(self):
        self.pages: list[list[bytes]] = [[]]
        self.y = PAGE_H - MARGIN

    def room(self, height: float) -> None:
        if self.y - height < MARGIN:
            self.pages.append([])
            self.y = PAGE_H - MARGIN

    def text(self, x: float, size: float, text: str, bold: bool = False) -> None:
        font = b"F2" if bold else b"F1"
        self.pages[-1].append(b"BT /%s %.1f Tf %.1f %.1f Td (%s) Tj ET" % (font, size, x, self.y, _pdf_text(text)))

    def rule(self) -> None:
        self.pages[-1].append(b"0.6 w %d %.1f m %d %.1f l S" % (MARGIN, self.y, PAGE_W - MARGIN, self.y))


def build_resume_pdf(name: str, contact_lines: list[str], sections: list[tuple[str, list[str]]]) -> bytes:
    doc = _Pages()
    for line in wrap(name or "Resume", 18, WIDTH, bold=True):
        doc.room(22)
        doc.y -= 22
        doc.text((PAGE_W - text_width(line, 18, True)) / 2, 18, line, bold=True)
    for contact in contact_lines:
        for line in wrap(contact, 10, WIDTH):
            doc.room(13)
            doc.y -= 13
            doc.text((PAGE_W - text_width(line, 10)) / 2, 10, line)
    for heading, lines in sections:
        doc.room(16 + 6 + 14)  # keep a heading with its first line
        doc.y -= 16
        doc.text(MARGIN, 11.5, heading.upper(), bold=True)
        doc.y -= 4
        doc.rule()
        doc.y -= 2
        bullets = _section_of(heading) != "summary"  # a summary reads as a short paragraph
        indent = INDENT if bullets else 0
        for item in lines:
            for i, part in enumerate(wrap(item, 10.5, WIDTH - indent)):
                doc.room(14)
                doc.y -= 14
                if bullets and i == 0:
                    doc.text(MARGIN, 10.5, "•")
                doc.text(MARGIN + indent, 10.5, part)
    return write_pdf(doc.pages, footer=False)
