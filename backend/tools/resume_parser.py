import re

from backend.tools.base import Tool, ToolContext, ToolError
from backend.tools.files import read_document

# Heading words seen on most student and fresher resumes -> one section name each.
SECTIONS = {
    "summary": ("summary", "profile", "objective", "about me", "career objective"),
    "education": ("education", "academic", "academics", "qualification", "qualifications"),
    "skills": ("skills", "technical skills", "core skills", "technologies", "tech stack", "tools"),
    "experience": ("experience", "work experience", "internship", "internships", "employment"),
    "projects": ("projects", "academic projects", "personal projects", "key projects"),
    "certifications": ("certifications", "certificates", "courses", "training", "trainings"),
    "achievements": ("achievements", "awards", "honors", "honours", "accomplishments"),
    "activities": ("activities", "extracurricular", "extra-curricular", "positions of responsibility",
                   "leadership", "volunteering"),
}
_HEADING = {word: name for name, words in SECTIONS.items() for word in words}
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE = re.compile(r"(?:\+?\d{1,3}[\s-]?)?(?:\d[\s-]?){10}")
_LINK = re.compile(r"(?:https?://)?(?:www\.)?(?:linkedin\.com|github\.com|leetcode\.com|[\w-]+\.(?:dev|io|me))/[\w./-]*",
                   re.I)
MAX_LINES_PER_SECTION = 40


def _section_of(line: str):
    key = re.sub(r"[^a-z -]", "", line.lower()).strip(" -")
    if len(key) > 40:
        return None
    return _HEADING.get(key)


def parse(text: str) -> dict:
    lines = [ln.strip(" •●▪*-\t") for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]
    sections: dict[str, list[str]] = {}
    current = "header"
    for line in lines:
        name = _section_of(line)
        if name:
            current = name
            sections.setdefault(current, [])
            continue
        bucket = sections.setdefault(current, [])
        if len(bucket) < MAX_LINES_PER_SECTION:
            bucket.append(line)
    header = sections.pop("header", [])
    found = [n for n in SECTIONS if sections.get(n)]
    missing = [n for n in ("education", "skills", "projects", "experience") if n not in found]
    skills = []
    for line in sections.get("skills", []):
        for part in re.split(r"[,|;/•]|:\s", line):
            part = part.strip(" .")
            if 1 < len(part) <= 40 and part.lower() not in (s.lower() for s in skills):
                skills.append(part)
    phone = _PHONE.search(text)
    return {
        "name": header[0] if header else None,
        "email": (_EMAIL.search(text) or [None])[0],
        "phone": re.sub(r"[\s-]", "", phone[0]) if phone else None,
        "links": sorted(set(m.group(0) for m in _LINK.finditer(text)))[:8],
        "sections": {n: sections[n] for n in found},
        "skills": skills[:60],
        "missing_sections": missing,
        "word_count": len(text.split()),
    }


def run(args: dict, ctx: ToolContext):
    text = read_document(ctx, args.get("file"))
    result = parse(text)
    if not result["sections"]:
        raise ToolError("No resume sections (Education, Skills, Projects...) were found in this file.")
    return {"file": str(args.get("file")).strip(), **result}


TOOL = Tool(
    name="resume_parser",
    description="Read a resume uploaded to the agent (PDF, DOCX, TXT or MD) and split it into name, "
                "contact details, links, sections (education, skills, projects, experience...) and a "
                "skills list. Also lists important sections that are missing.",
    args={"file": "resume file name, for example resume.pdf"},
    run=run,
)
