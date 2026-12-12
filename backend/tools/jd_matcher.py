import re

from backend.tools.base import Tool, ToolContext
from backend.tools.files import text_from_args

# Skills recruiters search for, with the other ways people write them.
SKILLS = {
    "python": ["python"], "java": ["java"], "c++": ["c++", "cpp"], "c": ["c language", "c programming"],
    "javascript": ["javascript", "js"], "typescript": ["typescript"], "go": ["golang"],
    "sql": ["sql"], "html": ["html", "html5"], "css": ["css", "css3"], "r": ["r programming"],
    "react": ["react", "react.js", "reactjs"], "next.js": ["next.js", "nextjs"],
    "node.js": ["node.js", "nodejs"], "express": ["express", "express.js"],
    "django": ["django"], "flask": ["flask"], "fastapi": ["fastapi"], "spring boot": ["spring boot", "spring"],
    "tailwind": ["tailwind", "tailwindcss"], "rest api": ["rest api", "restful", "rest apis"],
    "graphql": ["graphql"], "postgresql": ["postgresql", "postgres"], "mysql": ["mysql"],
    "mongodb": ["mongodb", "mongo"], "redis": ["redis"], "sqlite": ["sqlite"],
    "docker": ["docker"], "kubernetes": ["kubernetes", "k8s"], "aws": ["aws", "amazon web services"],
    "azure": ["azure"], "gcp": ["gcp", "google cloud"], "linux": ["linux", "unix"],
    "git": ["git", "github", "gitlab"], "ci/cd": ["ci/cd", "github actions", "jenkins", "continuous integration"],
    "machine learning": ["machine learning", "ml"], "deep learning": ["deep learning", "neural network",
                                                                     "neural networks"],
    "nlp": ["nlp", "natural language processing"], "computer vision": ["computer vision", "opencv"],
    "llm": ["llm", "llms", "large language model", "large language models", "generative ai", "genai"],
    "rag": ["rag", "retrieval augmented generation", "retrieval-augmented generation"],
    "langchain": ["langchain", "langgraph"], "pytorch": ["pytorch"], "tensorflow": ["tensorflow", "keras"],
    "scikit-learn": ["scikit-learn", "sklearn"], "pandas": ["pandas"], "numpy": ["numpy"],
    "power bi": ["power bi", "powerbi"], "tableau": ["tableau"], "excel": ["excel"],
    "data analysis": ["data analysis", "data analytics"], "statistics": ["statistics", "statistical"],
    "dsa": ["data structures", "algorithms", "dsa"], "oops": ["oops", "oop", "object oriented",
                                                             "object-oriented"],
    "dbms": ["dbms", "database management"], "operating systems": ["operating systems", "operating system"],
    "computer networks": ["computer networks", "networking"], "system design": ["system design"],
    "microservices": ["microservices", "microservice"], "testing": ["pytest", "unit testing", "jest",
                                                                   "testing"],
    "agile": ["agile", "scrum"], "communication": ["communication"], "teamwork": ["teamwork", "team player"],
    "problem solving": ["problem solving", "problem-solving"], "leadership": ["leadership"],
}
_STOP = set("""a an and are as at be by for from has have in is it its of on or our that the this to
we will with you your who what can able years year work working role team job using use plus good
strong knowledge experience must should preferred required candidate skills skill etc""".split())


def _has(text: str, alias: str) -> bool:
    return re.search(r"(?<![\w+#.])" + re.escape(alias) + r"(?![\w+#])", text) is not None


def skills_in(text: str) -> list[str]:
    low = text.lower()
    return [skill for skill, aliases in SKILLS.items() if any(_has(low, a) for a in aliases)]


def _keywords(text: str) -> set[str]:
    words = re.findall(r"[a-z][a-z+#.]{2,}", text.lower())
    return {w.strip(".") for w in words if w.strip(".") not in _STOP}


def _semantic(resume: str, jd: str):
    """Meaning-level similarity with the same model the knowledge base uses. None if unavailable."""
    try:
        from backend.rag.embedder import embed
        a, b = embed([resume[:4000], jd[:4000]])
        norm = (sum(x * x for x in a) * sum(y * y for y in b)) ** 0.5
        if not norm:
            return None
        return round(max(0.0, sum(x * y for x, y in zip(a, b)) / norm) * 100, 1)
    except Exception:
        return None


def match(resume: str, jd: str) -> dict:
    jd_skills, cv_skills = skills_in(jd), set(skills_in(resume))
    matched = [s for s in jd_skills if s in cv_skills]
    missing = [s for s in jd_skills if s not in cv_skills]
    jd_words, cv_words = _keywords(jd), _keywords(resume)
    keyword_cover = len(jd_words & cv_words) / len(jd_words) if jd_words else 0.0
    skill_cover = len(matched) / len(jd_skills) if jd_skills else keyword_cover
    semantic = _semantic(resume, jd)
    score = 0.7 * skill_cover + 0.3 * keyword_cover
    if semantic is not None:
        score = 0.6 * skill_cover + 0.2 * keyword_cover + 0.2 * semantic / 100
    score = round(score * 100)
    verdict = "strong match" if score >= 70 else "fair match" if score >= 45 else "weak match"
    tips = [f"Add '{s}' to your skills or a project line, but only if you really know it." for s in missing[:5]]
    if not re.search(r"\d+\s*%|\d+\s*(users|ms|x|times|k\b)", resume.lower()):
        tips.append("Show results with numbers (for example 'cut load time by 40%').")
    return {
        "match_score": score,
        "verdict": verdict,
        "jd_skills": jd_skills,
        "matched_skills": matched,
        "missing_skills": missing,
        "extra_skills": sorted(cv_skills - set(jd_skills))[:20],
        "keyword_coverage_percent": round(keyword_cover * 100),
        "semantic_similarity_percent": semantic,
        "tips": tips,
    }


def run(args: dict, ctx: ToolContext):
    resume = text_from_args(ctx, args, "resume_file", "resume_text", "resume")
    jd = text_from_args(ctx, args, "jd_file", "jd_text", "job description")
    return match(resume, jd)


TOOL = Tool(
    name="jd_matcher",
    description="Compare a resume with a job description. Returns a match score out of 100, the skills "
                "the job asks for, which ones the resume has and which are missing, and tips. The score is "
                "a guide for improving the resume, not the result of a real hiring system.",
    args={"resume_file": "uploaded resume file name (or give resume_text)",
          "resume_text": "resume text, if no file",
          "jd_file": "uploaded job description file name (or give jd_text)",
          "jd_text": "job description text, if no file"},
    run=run,
)
