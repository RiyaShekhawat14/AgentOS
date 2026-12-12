import re

from backend.tools.base import Tool, ToolContext, ToolError
from backend.tools.question_bank import key_points as bank_points

MAX_ANSWER = 5_000
_STOP = set("a an and are as at be by for from in is it of on or the to with does do how what why".split())
_STAR = {
    "situation": ("when i", "during", "in my", "while working", "situation", "at my", "last year", "once"),
    "task": ("my task", "i had to", "i needed to", "goal was", "responsible for", "challenge was", "my role"),
    "action": ("i built", "i used", "i decided", "i created", "i fixed", "i wrote", "i designed",
               "i talked", "i led", "i added", "i changed", "so i"),
    "result": ("result", "as a result", "finally", "which reduced", "which improved", "we delivered",
               "it worked", "learned", "%", "outcome"),
}
_FILLERS = ("basically", "actually", "like ", "you know", "kind of", "sort of", "umm", " um ", " uh ")
_BEHAVIOURAL = ("tell me about", "describe a", "time you", "yourself", "strength", "weakness", "hire you",
                "five years", "conflict", "challenge you")


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9+#^]+", text.lower()) if len(w) > 1 and w not in _STOP}


def _covered(point: str, answer_words: set[str]) -> bool:
    words = _words(point)
    if not words:
        return False
    hits = sum(1 for w in words if w in answer_words or any(a.startswith(w[:5]) for a in answer_words
                                                             if len(w) >= 5))
    return hits / len(words) >= 0.5


def score(question: str, answer: str, points=None, kind=None) -> dict:
    low = " " + answer.lower() + " "
    words = answer.split()
    behavioural = kind == "hr" or (kind is None and any(c in question.lower() for c in _BEHAVIOURAL))
    feedback = []
    result: dict = {}

    # 1. Content: key points covered (6 marks)
    if points:
        answer_words = _words(answer)
        covered = [p for p in points if _covered(p, answer_words)]
        missed = [p for p in points if p not in covered]
        content = 6 * len(covered) / len(points)
        result.update(covered_points=covered, missed_points=missed)
        if missed:
            feedback.append("Also mention: " + "; ".join(missed[:4]) + ".")
    else:
        content = min(6.0, len(_words(answer)) / 12)  # no key points: judge by substance only
        result["note"] = "No key points were given, so content was judged only by detail."

    # 2. Structure (2 marks): STAR for behavioural answers, an example for technical ones
    if behavioural:
        star = {part: any(cue in low for cue in cues) for part, cues in _STAR.items()}
        structure = 2 * sum(star.values()) / 4
        result["star"] = star
        missing = [p for p, ok in star.items() if not ok]
        if missing:
            feedback.append("Use the STAR format; add the " + ", ".join(missing) + ".")
    else:
        has_example = any(c in low for c in ("for example", "e.g.", "such as", "in my project", "like when"))
        structure = 1.0 + (1.0 if has_example else 0.0)
        if not has_example:
            feedback.append("Add a short example, ideally from your own project.")

    # 3. Clarity (2 marks): length, fillers, numbers
    low_n, high_n = (60, 300) if behavioural else (30, 250)
    clarity = 2.0
    if len(words) < low_n:
        clarity -= 1.0
        feedback.append(f"Too short ({len(words)} words); aim for {low_n}-{high_n}.")
    elif len(words) > high_n:
        clarity -= 0.5
        feedback.append(f"Too long ({len(words)} words); keep it under {high_n}.")
    fillers = sum(low.count(f) for f in _FILLERS)
    if fillers >= 3:
        clarity -= 0.5
        feedback.append("Drop filler words like 'basically' and 'actually'.")
    if behavioural and not re.search(r"\d", answer):
        feedback.append("A number (users, % improvement, time saved) makes the result believable.")

    total = round(max(0.0, content + structure + clarity), 1)
    result.update(score=total, out_of=10, word_count=len(words), type="hr" if behavioural else "technical",
                  verdict="good" if total >= 7.5 else "okay" if total >= 5 else "needs work",
                  feedback=feedback or ["Well structured answer."])
    return result


def run(args: dict, ctx: ToolContext):
    question = str(args.get("question") or "").strip()
    answer = str(args.get("answer") or "").strip()
    if not question or not answer:
        raise ToolError("Give both 'question' and 'answer'.")
    if len(answer) > MAX_ANSWER:
        raise ToolError("The answer is too long (max 5000 characters).")
    points = args.get("key_points")
    if isinstance(points, str):
        points = [p.strip() for p in points.split(",") if p.strip()]
    if not isinstance(points, list) or not points:
        points = bank_points(question)
    kind = str(args.get("type") or "").lower() or None
    if kind not in (None, "hr", "technical"):
        raise ToolError("'type' must be 'hr' or 'technical'.")
    return score(question, answer, [str(p) for p in points] if points else None, kind)


TOOL = Tool(
    name="answer_scorer",
    description="Score an interview answer out of 10 with a fixed rubric: key points covered (6), "
                "structure - STAR for HR questions or an example for technical ones (2), and clarity (2). "
                "Returns the points missed and short feedback.",
    args={"question": "the interview question", "answer": "the candidate's answer",
          "key_points": "optional list of points a good answer covers (taken from question_bank if empty)",
          "type": "optional: hr or technical (guessed from the question if empty)"},
    run=run,
)
