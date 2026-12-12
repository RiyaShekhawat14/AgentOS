"""Resume tailor: compare a resume with a job description, then rewrite the resume for that job.

The rewrite is done by the language model, but the code checks its work: the name and contact
line come from the original resume, and a skill the original never mentions is not allowed in.
"""
import base64
import re

from backend.engine.llm import LLMError, get_llm
from backend.engine.prompts import parse_json
from backend.tools.files import build_docx
from backend.tools.jd_matcher import SKILLS, match, skills_in
from backend.tools.resume_parser import parse

MAX_RESUME = 20_000
MAX_JD = 10_000
MAX_SECTIONS = 10
MAX_LINES = 15

SYSTEM = (
    "You rewrite a student's resume for one job description. Rules you must follow:\n"
    "1. Use ONLY facts that are in the resume. Never add a skill, tool, company, date, number, "
    "award or project that is not in it.\n"
    "2. You may reorder sections and lines, put the parts that match the job first, rephrase "
    "lines with strong action verbs, and write a 2-line summary from facts in the resume.\n"
    "3. Skills the job wants but the resume does not have are listed for you: do NOT add them.\n"
    "4. Keep every line short (under 30 words). Do not include the name or contact details.\n"
    'Reply with JSON only: {"summary": "...", "sections": [{"heading": "Skills", "lines": ["..."]}]}'
)


class TailorError(Exception):
    """The resume could not be rewritten (the model failed or broke the rules twice)."""


def analyze(resume: str, jd: str) -> dict:
    parsed = parse(resume)
    return {"match": match(resume, jd),
            "resume": {"name": parsed["name"], "email": parsed["email"], "phone": parsed["phone"],
                       "links": parsed["links"], "sections": list(parsed["sections"]),
                       "missing_sections": parsed["missing_sections"]}}


def _clean(reply: dict) -> tuple[str, list[tuple[str, list[str]]]]:
    summary = str(reply.get("summary") or "").strip()[:600]
    sections = []
    for item in (reply.get("sections") or [])[:MAX_SECTIONS]:
        if not isinstance(item, dict):
            continue
        heading = str(item.get("heading") or "").strip()[:60]
        lines = item.get("lines")
        if isinstance(lines, str):
            lines = [lines]
        if not heading or not isinstance(lines, list):
            continue
        clean = [str(x).strip()[:400] for x in lines[:MAX_LINES] if str(x).strip()]
        if clean:
            sections.append((heading, clean))
    return summary, sections


_VERBS = set("""built build developed develop designed design created create led lead improved improve
implemented implement worked work used using made make wrote write managed manage delivered deliver added
helped help reduced reduce increased increase automated automate integrated integrate deployed deploy tested
test maintained maintain optimized optimize engineered engineer collaborated collaborate contributed
contribute achieved achieve applied apply launched launch skilled proficient experienced hands strong
familiar knowledge expected focused passionate motivated eager seeking ability""".split())
_STOP = set("""the and with for from into using that this their have has were was are via over across within
about also able such both more most well than then them they who what when where which while each other
these those your yours ours""".split())


def _content_words(text: str) -> list[str]:
    words = re.findall(r"[a-z][a-z0-9+#.]{3,}", text.lower())
    return [w.strip(".") for w in words if w.strip(".") not in _STOP and w.strip(".") not in _VERBS]


def _is_grounded(line: str, source_words: set[str], source_skills: list[str] = ()) -> bool:
    """True when most content words of the line already appear in the resume.
    Catches made-up claims such as 'designed database schemas' that name no new skill.
    A skill the resume has counts as known however it is written ('RAG' or its full name)."""
    text = line.lower().replace("\u2011", "-")
    for skill in source_skills:
        for alias in sorted(SKILLS[skill], key=len, reverse=True):
            text = text.replace(alias, " ")
    words = _content_words(text)
    if not words:
        return True
    found = sum(1 for w in words if w in source_words or any(s.startswith(w[:5]) for s in source_words
                                                             if len(w) >= 5))
    return found / len(words) >= 0.6


def _as_text(summary: str, sections) -> str:
    return "\n".join([summary] + [f"{h}\n" + "\n".join(lines) for h, lines in sections])


def _added_skills(original: str, new_text: str) -> list[str]:
    return sorted(set(skills_in(new_text)) - set(skills_in(original)))


def _drop_skill(lines: list[str], skill: str) -> list[str]:
    """Remove a skill from comma lists and drop lines that are about that skill."""
    out = []
    for line in lines:
        if skill in skills_in(line):
            parts = [p for p in re.split(r"\s*[,|;]\s*", line) if skill not in skills_in(p)]
            if len(parts) > 1 or (parts and parts[0] != line):
                line = ", ".join(parts)
            else:
                continue
        if line.strip():
            out.append(line)
    return out


def tailor(resume: str, jd: str, llm=None) -> dict:
    before = match(resume, jd)
    parsed = parse(resume)
    llm = llm or get_llm()
    user = (f"Job description:\n{jd}\n\nResume:\n{resume}\n\n"
            f"Skills the job wants that the resume already has: {', '.join(before['matched_skills']) or 'none'}\n"
            f"Skills the job wants that the resume does NOT have (do not add): "
            f"{', '.join(before['missing_skills']) or 'none'}")
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
    summary, sections, removed = "", [], []
    for attempt in range(2):
        try:
            reply = parse_json(llm.chat(messages))
        except LLMError as e:
            raise TailorError(str(e))
        summary, sections = _clean(reply or {})
        if not sections:
            messages.append({"role": "user", "content": "That was not valid. " + SYSTEM.splitlines()[-1]})
            continue
        added = _added_skills(resume, _as_text(summary, sections))
        if not added:
            break
        if attempt == 0:
            messages.append({"role": "user", "content":
                             f"You added skills that are not in the resume: {', '.join(added)}. "
                             "Remove them and reply again with the same JSON format."})
            continue
        for skill in added:  # second try still added some: take them out in code
            summary = summary if skill not in skills_in(summary) else ""
            sections = [(h, _drop_skill(lines, skill)) for h, lines in sections]
            sections = [(h, lines) for h, lines in sections if lines]
        removed = added
    source_words, source_skills = set(_content_words(resume)), skills_in(resume)
    grounded = lambda text: _is_grounded(text, source_words, source_skills)  # noqa: E731
    dropped = [ln for _, lines in sections for ln in lines if not grounded(ln)]
    sections = [(h, [ln for ln in lines if grounded(ln)]) for h, lines in sections]
    sections = [(h, lines) for h, lines in sections if lines]
    if summary and not grounded(summary):
        dropped.append(summary)
        summary = ""
    if not sections:
        raise TailorError("The model did not return a usable resume. Please try again.")
    if summary:
        sections = [("Summary", [summary])] + [(h, ls) for h, ls in sections if h.lower() != "summary"]
    tailored_text = _as_text("", sections)
    after = match(tailored_text, jd)
    contact = " | ".join(x for x in [parsed["email"], parsed["phone"], *parsed["links"][:2]] if x)
    name = parsed["name"] or "Resume"
    docx = build_docx(name, contact, sections)
    return {
        "name": name, "contact": contact,
        "sections": [{"heading": h, "lines": ls} for h, ls in sections],
        "before": before["match_score"], "after": after["match_score"],
        "matched_skills": after["matched_skills"], "missing_skills": after["missing_skills"],
        "removed_skills": removed,
        "removed_lines": dropped,
        "file_name": re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-").lower() + "-tailored.docx",
        "docx_base64": base64.b64encode(docx).decode(),
    }

