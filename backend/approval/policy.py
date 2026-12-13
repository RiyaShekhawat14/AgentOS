import os
from dataclasses import dataclass
from typing import Iterable, Mapping

# What happens when the agent owner has not chosen a mode for a tool.
# Tools that run code or write files ask first; tools that only read are automatic.
DEFAULT_MODES = {
    "web_search": "auto",
    "calculator": "auto",
    "csv_reader": "auto",
    "code": "ask",
    "resume_parser": "auto",
    "jd_matcher": "auto",
    "resume_export": "ask",  # writes a file
    "question_bank": "auto",
    "answer_scorer": "auto",
    "web_fetch": "auto",
    "test_runner": "ask",  # runs code
    "code_linter": "auto",  # reads code, never runs it
    "github_reader": "auto",
    "queue_email": "auto",  # only drafts: the Outbox asks before anything is sent
    "document_reader": "auto",
    "pdf_export": "ask",  # writes a file
    "code_file": "ask",  # writes a file (never runs it)
    "ask_agent": "auto",  # the helper agent still asks before its own risky tools
}
MODES = ("auto", "ask", "blocked")
CODE_TOOLS = ("code", "test_runner")  # tools that run Python on the server


@dataclass(frozen=True)
class Decision:
    mode: str  # auto = run now, ask = wait for a human, blocked = never run
    reason: str


def disabled_tools() -> list[str]:
    """Tools turned off for everyone on this server (DISABLE_CODE_TOOL=1)."""
    return list(CODE_TOOLS) if os.getenv("DISABLE_CODE_TOOL", "").lower() in ("1", "true", "yes") else []


def decide(enabled_tools: Iterable[str] | None, permissions: Mapping[str, str] | None,
           tool: str) -> Decision:
    """Decide what to do before a tool runs.

    The order matters: a tool the agent does not have is blocked first, then the
    owner's setting is used, then the default. Anything unknown is treated as
    'ask' (the safe choice), except unknown tool names, which are blocked.
    """
    if tool not in DEFAULT_MODES:
        return Decision("blocked", f"'{tool}' is not a known tool.")
    # On a public website, anyone can register and approve their own code run. Set
    # DISABLE_CODE_TOOL=1 on the server to turn off every tool that runs Python, for everyone.
    if tool in disabled_tools():
        return Decision("blocked", f"The {tool} tool is turned off on this server.")
    if tool not in (enabled_tools or []):
        return Decision("blocked", f"'{tool}' is not enabled for this agent.")
    chosen = (permissions or {}).get(tool)
    if chosen is None:
        return Decision(DEFAULT_MODES[tool], f"Default setting for '{tool}'.")
    if chosen not in MODES:
        return Decision("ask", f"Unknown permission '{chosen}' for '{tool}', so a human must approve.")
    return Decision(chosen, f"Agent setting for '{tool}'.")
