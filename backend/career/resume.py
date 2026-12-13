"""Resume tailor: compare a resume with a job description, then improve the student's own resume for it.

The resume keeps its own sections, order and lines. The language model only suggests edits to some
lines (and a summary if there is none), and the code checks every edit: a skill, claim or number that
the original resume does not have is refused and the original line stays.
"""
import base64
import re

from backend.career.resume_pdf import build_resume_pdf
from backend.engine.llm import LLMError, get_llm
from backend.engine.prompts import parse_json
from backend.tools.files import build_docx
from backend.tools.jd_matcher import SKILLS, match, skills_in
from backend.tools.pdf_export import _PLAIN
from backend.tools.resume_parser import MAX_LINES_PER_SECTION, _section_of, parse

MAX_RESUME = 20_000
MAX_JD = 10_000

SYSTEM = (
    "You improve a student's OWN resume for one job description by suggesting small edits to its "
    "lines. Everything you do not edit stays exactly as it is. Rules you must follow:\n"
    "1. Use ONLY facts that are in the resume. Never add a skill, tool, company, date, number, "
    "award or project that is not in it.\n"
    "2. Improve the project and experience bullets that matter most for this job first: start with a "
    "strong action verb, use the job's words for skills and work the resume already shows, and bring "
    "out what matches the job. Keep each line about as long as before (under 35 words).\n"
    "3. Skills the job wants but the resume does not have are listed for you: do NOT add them.\n"
    "4. 'old' must be copied exactly from one resume line. Edit at most 12 lines. Do not edit the "
    "name, contact details, dates, marks or section headings.\n"
    "5. If the resume has no summary, write a 2-line summary from facts in the resume, else leave it empty.\n"
    'Reply with JSON only: {"summary": "...", "edits": [{"old": "<exact resume line>", "new": "<better line>"}]}'
)
MAX_EDITS = 12


class TailorError(Exception):
    """The resume could not be rewritten (the model failed or broke the rules twice)."""


def analyze(resume: str, jd: str) -> dict:
    parsed = parse(resume)
    return {"match": match(resume, jd),
            "resume": {"name": parsed["name"], "email": parsed["email"], "phone": parsed["phone"],
                       "links": parsed["links"], "sections": list(parsed["sections"]),
                       "missing_sections": parsed["missing_sections"]}}


_VERBS = set("""built build developed develop designed design created create led lead improved improve
implemented implement worked work used using made make wrote write managed manage delivered deliver added
helped help reduced reduce increased increase automated automate integrated integrate deployed deploy tested
test maintained maintain optimized optimize engineered engineer collaborated collaborate contributed
contribute achieved achieve applied apply launched launch skilled proficient experienced hands strong
familiar knowledge expected focused passionate motivated eager seeking ability
student final year graduate fresher undergraduate engineer engineering developer building developing creating
designing ensuring reliable reliability scalable efficient clean robust modern solid background interest
interested personal""".split())
_STOP = set("""the and with for from into using that this their have has were was are via over across within
about also able such both more most well than then them they who what when where which while each other
these those your yours ours""".split())


def _is_verb(word: str) -> bool:
    """An action verb or general word in any form: 'deployed' and 'deploying' count as 'deploy'."""
    return word in _VERBS or any(word.endswith(end) and word[:-len(end)] in _VERBS
                                 for end in ("d", "ed", "ing", "s", "es"))


def _content_words(text: str) -> list[str]:
    words = (w.strip(".") for w in re.findall(r"[a-z][a-z0-9+#.]{3,}", text.lower()))
    return [w for w in words if w not in _STOP and not _is_verb(w)]


def _is_grounded(line: str, source_words: set[str], source_skills: list[str] = (), share: float = 0.6) -> bool:
    """True when most content words of the line already appear in the resume.
    Catches made-up claims such as 'designed database schemas' that name no new skill.
    A skill the resume has counts as known however it is written ('RAG' or its full name)."""
    text = line.lower().replace("\u2011", "-")
    # longest names first, so 'javascript' is not cut to 'script' by 'java'
    for alias in sorted({a for skill in source_skills for a in SKILLS[skill]}, key=len, reverse=True):
        text = text.replace(alias, " ")
    words = _content_words(text)
    if not words:
        return True
    # a word counts as known when the resume has it, a word starting like it, or a longer word holding it
    found = sum(1 for w in words if w in source_words or any(
        (len(w) >= 5 and s.startswith(w[:5])) or w in s for s in source_words))
    return found / len(words) >= share


def _added_skills(original: str, new_text: str) -> list[str]:
    return sorted(set(skills_in(new_text)) - set(skills_in(original)))


_BULLET = re.compile(r"^[^\w(+#@\"'\[]+")  # bullet signs in front of a line (PDFs make odd ones like \x7f)


def _plain(text) -> str:
    """Model text as one plain line: no bullet sign in front, normal hyphens and spaces."""
    text = re.sub(r"[\x00-\x1f\x7f]", " ", str(text or "").translate(_PLAIN))
    return _BULLET.sub("", re.sub(r"\s+", " ", text)).strip()


def _norm(line: str) -> str:
    return _plain(line).lower()


def layout(text: str) -> tuple[list[str], list[tuple[str, list[str]]]]:
    """The resume as written: header lines (name, contact) and its sections in their own order,
    with the headings as the student wrote them. A line that only continues the line before it
    (a bullet wrapped in a PDF) is joined back to it."""
    header: list[str] = []
    sections: list[tuple[str, list[str]]] = []
    for raw in text.splitlines():
        line = _plain(raw)
        if not line:
            continue
        if _section_of(line):
            sections.append((line.rstrip(":"), []))
            continue
        if not sections:
            header.append(line)  # name and contact lines are kept one by one
            continue
        lines = sections[-1][1]
        # A PDF breaks a long bullet into lines: a line that starts small after a long line (or a comma)
        # is the rest of that bullet.
        continues = lines and (line[0].islower() or line[0] in "(&") and (
            len(lines[-1]) >= 60 or lines[-1].endswith(","))
        if continues:
            lines[-1] = f"{lines[-1]} {line}"
        else:
            lines.append(line)
    return header, [(h, ls[:MAX_LINES_PER_SECTION]) for h, ls in sections if ls]


def _ask(llm, messages: list) -> dict:
    for attempt in range(2):
        try:
            reply = parse_json(llm.chat(messages))
        except LLMError as e:
            raise TailorError(str(e))
        if isinstance(reply, dict) and isinstance(reply.get("edits", []), list):
            return reply
        messages = messages + [{"role": "user", "content": "That was not valid. " + SYSTEM.splitlines()[-1]}]
    raise TailorError("The model did not return usable edits. Please try again.")


def tailor(resume: str, jd: str, llm=None) -> dict:
    """Improve the student's own resume for the job: same sections, order and lines, with checked edits."""
    before = match(resume, jd)
    header, sections = layout(resume)
    if not sections:
        raise TailorError("No resume sections (Education, Skills, Projects...) were found. "
                          "Use headings such as Education, Skills and Projects.")
    has_summary = any(_section_of(h) == "summary" for h, _ in sections)
    clean = "\n".join(header + [f"{h}\n" + "\n".join(ls) for h, ls in sections])  # one line per bullet
    user = (f"Job description:\n{jd}\n\nResume:\n{clean}\n\n"
            f"Skills the job wants that the resume already has: {', '.join(before['matched_skills']) or 'none'}\n"
            f"Skills the job wants that the resume does NOT have (do not add): "
            f"{', '.join(before['missing_skills']) or 'none'}\n"
            f"The resume {'already has' if has_summary else 'has no'} summary.")
    reply = _ask(llm or get_llm(), [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}])

    source_words, source_skills = set(_content_words(resume)), skills_in(resume)

    def problem(new: str, old: str = "") -> str | None:
        """Why an edited line cannot go into the resume, or None when it is fine.
        A summary (no old line) is written in general words, so fewer of its words must be in the resume."""
        added = _added_skills(resume, new)
        if added:
            return "adds skills that are not in your resume: " + ", ".join(added)
        if not _is_grounded(new, source_words, source_skills, 0.6 if old else 0.4):
            return "makes claims that are not in your resume"
        if re.findall(r"\d+(?:\.\d+)?", new) and not set(re.findall(r"\d+(?:\.\d+)?", new)) \
                <= set(re.findall(r"\d+(?:\.\d+)?", resume)):
            return "has a number that is not in your resume"
        return None

    where = {_norm(line): (i, j) for i, (_, lines) in enumerate(sections) for j, line in enumerate(lines)}
    new_sections = [(h, list(lines)) for h, lines in sections]
    changes, rejected, done = [], [], set()
    for edit in (reply.get("edits") or [])[:MAX_EDITS]:
        if not isinstance(edit, dict):
            continue
        old, new = str(edit.get("old") or "").strip(), _plain(edit.get("new"))[:400]
        spot = where.get(_norm(old))
        if spot is None or not new or _norm(new) == _norm(old) or spot in done:
            continue  # not a line of this resume, or nothing changed
        if _section_of(sections[spot[0]][0]) == "education":
            continue  # degrees, colleges, years and marks stay exactly as written
        original = sections[spot[0]][1][spot[1]]
        why = problem(new, original)
        moved = set(skills_in(new)) - set(skills_in(original))
        if not why and moved and _section_of(sections[spot[0]][0]) != "skills":
            # e.g. a project line that now says it used a skill from another project
            why = "says this used " + ", ".join(sorted(moved)) + ", which the original line does not"
        if why:
            rejected.append({"before": original, "after": new, "reason": why})
            continue
        new_sections[spot[0]][1][spot[1]] = new
        done.add(spot)
        changes.append({"section": sections[spot[0]][0], "before": original, "after": new})

    summary = _plain(reply.get("summary"))[:600]
    added_summary = None
    if summary and not has_summary:
        why = problem(summary)
        if why:
            rejected.append({"before": "", "after": summary, "reason": why})
        else:
            new_sections.insert(0, ("Summary", [summary]))
            added_summary = summary

    tailored_text = "\n".join(header + [f"{h}\n" + "\n".join(ls) for h, ls in new_sections])
    after = match(tailored_text, jd)
    name = header[0] if header else "Resume"
    contact_lines = header[1:4]
    stem = re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-").lower() or "resume"
    return {
        "name": name, "contact": " | ".join(contact_lines), "contact_lines": contact_lines,
        "sections": [{"heading": h, "lines": ls} for h, ls in new_sections],
        "changes": changes, "added_summary": added_summary, "rejected": rejected,
        "before": before["match_score"], "after": after["match_score"],
        "matched_skills": after["matched_skills"], "missing_skills": after["missing_skills"],
        "file_name": f"{stem}-tailored.docx",
        "pdf_name": f"{stem}-tailored.pdf",
        "docx_base64": base64.b64encode(build_docx(name, " | ".join(contact_lines), new_sections)).decode(),
        "pdf_base64": base64.b64encode(build_resume_pdf(name, contact_lines, new_sections)).decode(),
    }
