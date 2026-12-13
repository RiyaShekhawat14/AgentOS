import json
import re

PLAN_REQUEST = (
    "Before acting, write a short plan (2 to 5 steps). "
    'Reply with JSON only: {"plan": ["step 1", "step 2"]}'
)
FORMAT_REMINDER = (
    "Your last reply was not valid. Reply with ONE JSON object only, either "
    '{"action": "tool", "thought": "...", "tool": "<name>", "args": {...}} or '
    '{"action": "final", "answer": "..."}.'
)
FORCE_FINAL = (
    "You have used all the tool calls you are allowed. Give your best final answer now from what "
    'you already know. Reply with JSON only: {"action": "final", "answer": "..."}'
)
USE_TOOL_REMINDER = (
    "You have not used any tool for this yet: the task or your plan calls for {tools}. "
    "Do not answer from memory. Reply with ONE JSON object that calls the tool now, "
    '{{"action": "tool", "thought": "...", "tool": "<name>", "args": {{...}}}}. '
    "Give a final answer only after you have read the tool result."
)
VERIFY_REQUEST = (
    "Check your final answer before it goes to the user. Compare it with the task and with the tool "
    "results above. Is everything the task asked for done (for example a file that had to be saved), "
    "and does every number and fact match the tool results? Only report a real problem: a wrong or "
    "unsupported fact or number (a calculated number that no tool result shows is a problem: it must be "
    "calculated with a tool), or something the user asked for that is missing. Do not complain "
    "about which tool or teammate did the work. "
    'Reply with JSON only: {"ok": true} or {"ok": false, "problem": "<what is wrong or missing>"}'
)
VERIFY_FIX = (
    "A check of your answer found a problem: {problem}\n"
    "Fix it: use a tool if something is missing, then give the corrected final answer as ONE JSON object."
)
OBSERVATION_LIMIT = 2000


def team_text(agents: list[dict]) -> str:
    """The 'Your team' part of the prompt for an agent that may use ask_agent."""
    if not agents:
        return "Your team: you have no teammate agents yet, so do not use ask_agent."
    lines = [f"- {a['name']}: tools {', '.join(a['tools']) or 'none'}. {a['about'][:150]}" for a in agents]
    return ("Your team (other agents you can give work to with ask_agent; each one only has its own tools):\n"
            + "\n".join(lines))


def tools_named(text: str, tools: list[str]) -> list[str]:
    """Tools that the text names, for example 'use the calculator tool' or 'web search'."""
    low = (text or "").lower()
    found = []
    for name in tools:
        # 'code' is also a normal word, so only 'code tool' counts for it.
        pattern = r"\bcode tool\b" if name == "code" else \
            r"\b(?:%s|%s)\b" % (re.escape(name), re.escape(name.replace("_", " ")))
        if re.search(pattern, low):
            found.append(name)
    return found


def build_system_prompt(instructions: str, tools: list[dict], memory: list[dict], docs: list[dict]) -> str:
    parts = ["You are an autonomous operations agent working for a user. "
             "Do the task step by step and be accurate."]
    if instructions.strip():
        parts.append("Instructions from the agent owner:\n" + instructions.strip())
    if tools:
        lines = [f"- {t['name']}: {t['description']} Arguments: {json.dumps(t['args'])}" for t in tools]
        parts.append("You can use these tools:\n" + "\n".join(lines))
    else:
        parts.append("You have no tools. Answer directly.")
    if memory:
        parts.append("What you remember from earlier runs:\n" +
                     "\n".join(f"- ({m['kind']}) {m['content']}" for m in memory))
    if docs:
        parts.append("Relevant text from the user's documents:\n" +
                     "\n".join(f"[{d['source']}] {d['text'][:600]}" for d in docs))
    parts.append(
        "Always reply with ONE JSON object and nothing else.\n"
        'To use a tool: {"action": "tool", "thought": "why", "tool": "<name>", "args": {...}}\n'
        'To finish: {"action": "final", "answer": "<clear answer for the user>", '
        '"remember": "<optional fact worth keeping for the future>"}\n'
        "Rules: use tools for maths and data instead of guessing. If your plan or the task says to "
        "use a tool, call it before you give the final answer. If a tool fails, read the error "
        "and fix your input or try another way. Never invent data.")
    return "\n\n".join(parts)


def shorten(value, limit: int = OBSERVATION_LIMIT) -> str:
    text = value if isinstance(value, str) else json.dumps(value, default=str)
    return text if len(text) <= limit else text[:limit] + "...[cut]"


def parse_json(text: str):
    """Return a dict from the model's reply, even when it added text around the JSON."""
    text = (text or "").strip()
    for candidate in (text, _between_braces(text)):
        if candidate:
            try:
                value = json.loads(candidate)
            except ValueError:
                continue
            if isinstance(value, list):  # several steps at once: do the first one now
                value = next((v for v in value if isinstance(v, dict)), None)
            if isinstance(value, dict):
                return value
    return None


def _between_braces(text: str):
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    start, end = text.find("{"), text.rfind("}")
    return text[start:end + 1] if start != -1 and end > start else None


def check_action(data) -> str | None:
    """None when the reply is a usable action, otherwise a short reason."""
    if not isinstance(data, dict):
        return "not a JSON object"
    if data.get("action") == "final":
        return None if isinstance(data.get("answer"), str) and data["answer"].strip() else "empty answer"
    if data.get("action") == "tool":
        if not isinstance(data.get("tool"), str) or not data["tool"].strip():
            return "missing tool name"
        if data.get("args") not in (None, {}) and not isinstance(data.get("args"), dict):
            return "args must be an object"
        return None
    return "action must be 'tool' or 'final'"
