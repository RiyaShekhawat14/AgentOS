"""Multi-agent: one agent gives part of its task to another agent of the same user.

The engine runs the helper agent itself (see RunEngine._delegate), because it needs the run, the database
and the model. The helper works in its own run, with its own tools and its own approval rules, and
cannot ask a third agent (one level only, so agents can never call each other in a loop).
"""
from backend.tools.base import Tool, ToolContext, ToolError


def _run(args: dict, ctx: ToolContext):
    raise ToolError("ask_agent only works inside an agent run.")


TOOL = Tool(
    name="ask_agent",
    description=("Give part of the task to one of your teammate agents (listed under 'Your team') and get "
                 "its answer back. Say exactly what you need from it."),
    args={"agent": "name of the teammate agent", "task": "what it should do, with every detail it needs"},
    run=_run,
)
