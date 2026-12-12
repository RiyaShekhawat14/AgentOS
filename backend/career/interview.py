"""Interview coach: practice questions one at a time, a score for each answer, and a model answer.

Questions come from the built-in bank (by topic) or are written by the model from a job
description. Scoring is the same fixed rubric as the answer_scorer tool, so it is repeatable;
the model only adds a sample answer and one tip, and the score does not depend on it.
"""
import random

from backend.engine.llm import LLMError, get_llm
from backend.engine.prompts import parse_json
from backend.tools.answer_scorer import score
from backend.tools.question_bank import BANK, find_topic, key_points

MAX_QUESTIONS = 10
MAX_ANSWER = 5_000
MAX_JD = 10_000

FROM_JD = (
    "You are an interviewer hiring a fresher (entry level). Write {count} interview questions for the "
    "job description below: mostly basic technical questions about the skills it asks for, one "
    "question each, plus one behavioural (HR) question. For each give 3 to 5 key points a good "
    "answer covers, each key point only 2 to 5 words (e.g. \"async endpoints\").\n"
    'Reply with JSON only: {{"questions": [{{"question": "...", "key_points": ["..."], '
    '"type": "technical" or "hr"}}]}}'
)
FEEDBACK = (
    "You are an interview coach. Question: {question}\nKey points: {points}\n"
    "Candidate's answer: {answer}\n\nWrite a model answer of 60 to 120 words that a fresher could say, "
    "and one short tip to improve the candidate's answer. Do not invent personal experience for them.\n"
    'Reply with JSON only: {{"model_answer": "...", "tip": "..."}}'
)


class CoachError(Exception):
    """The model could not write questions (score and the question bank still work without it)."""


def topics() -> list[dict]:
    return [{"id": t, "count": len(items)} for t, items in BANK.items()]


def bank_questions(topic: str, count: int, seed=None) -> list[dict]:
    topic = find_topic(topic)
    count = max(1, min(int(count), MAX_QUESTIONS))
    picked = random.Random(seed).sample(BANK[topic], min(count, len(BANK[topic])))
    kind = "hr" if topic == "hr" else "technical"
    return [{"question": q, "key_points": p, "type": kind} for q, p in picked]


def jd_questions(jd: str, count: int, llm=None) -> list[dict]:
    count = max(1, min(int(count), MAX_QUESTIONS))
    messages = [{"role": "system", "content": FROM_JD.format(count=count)},
                {"role": "user", "content": f"Job description:\n{jd[:MAX_JD]}"}]
    try:
        reply = parse_json((llm or get_llm()).chat(messages)) or {}
    except LLMError as e:
        raise CoachError(str(e))
    out = []
    for item in reply.get("questions") or []:
        if not isinstance(item, dict):
            continue
        q = str(item.get("question") or "").strip()[:400]
        points = [str(p).strip()[:120] for p in (item.get("key_points") or []) if str(p).strip()][:6]
        kind = "hr" if str(item.get("type")).lower() == "hr" else "technical"
        if q and points:
            out.append({"question": q, "key_points": points, "type": kind})
    if not out:
        raise CoachError("The model did not write usable questions. Please try again.")
    return out[:count]


def check(question: str, answer: str, points: list[str] | None, kind: str | None, llm=None) -> dict:
    points = points or key_points(question)
    result = score(question, answer, points, kind if kind in ("hr", "technical") else None)
    result["key_points"] = points
    try:
        reply = parse_json((llm or get_llm()).chat([{"role": "user", "content": FEEDBACK.format(
            question=question, points="; ".join(points or []) or "not given", answer=answer[:MAX_ANSWER])}])) or {}
        plain = lambda v: str(v or "").replace("**", "").strip()  # noqa: E731  (the page shows plain text)
        result["model_answer"] = plain(reply.get("model_answer"))[:1500] or None
        result["tip"] = plain(reply.get("tip"))[:300] or None
    except LLMError:
        # The score never depends on the model, so a model problem only hides the sample answer.
        result["model_answer"], result["tip"] = None, None
        result["note"] = "The sample answer is not available right now (the model did not answer)."
    return result
