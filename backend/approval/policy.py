import os
from dataclasses import dataclass
from typing import Iterable, Mapping

# What happens when the agent owner has not chosen a mode for a tool.
# Only `code` is risky enough to ask first.
DEFAULT_MODES = {
    "web_search": "auto",
    "calculator": "auto",
    "csv_reader": "auto",
    "code": "ask",
}
MODES = ("auto", "ask", "blocked")


@dataclass(frozen=True)
class Decision:
    mode: str  # auto = run now, ask = wait for a human, blocked = never run
    reason: str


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
    # DISABLE_CODE_TOOL=1 on the server to turn the tool off for everyone.
    if tool == "code" and os.getenv("DISABLE_CODE_TOOL", "").lower() in ("1", "true", "yes"):
        return Decision("blocked", "The code tool is turned off on this server.")
    if tool not in (enabled_tools or []):
        return Decision("blocked", f"'{tool}' is not enabled for this agent.")
    chosen = (permissions or {}).get(tool)
    if chosen is None:
        return Decision(DEFAULT_MODES[tool], f"Default setting for '{tool}'.")
    if chosen not in MODES:
        return Decision("ask", f"Unknown permission '{chosen}' for '{tool}', so a human must approve.")
    return Decision(chosen, f"Agent setting for '{tool}'.")
