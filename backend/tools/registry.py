from backend.tools import (answer_scorer, ask_agent, calculator, code, code_file, code_linter, csv_reader, document_reader,
                           github_reader, jd_matcher, pdf_export, queue_email, question_bank, resume_export,
                           resume_parser, test_runner, web_fetch, web_search)
from backend.tools import stored_files
from backend.tools.base import Tool, ToolContext, ToolError, agent_data_dir

TOOLS: dict[str, Tool] = {m.TOOL.name: m.TOOL for m in (
    web_search, calculator, csv_reader, code,
    resume_parser, jd_matcher, resume_export,          # resume
    question_bank, answer_scorer, web_fetch,           # interview prep
    test_runner, code_linter, github_reader,           # coding
    queue_email,                                       # marketing
    document_reader, pdf_export, code_file,            # documents and files
    ask_agent,                                         # multi-agent (run by the engine)
)}


def get_tool(name: str) -> Tool:
    if name not in TOOLS:
        raise ToolError(f"Unknown tool '{name}'. Available tools: {', '.join(TOOLS)}")
    return TOOLS[name]


def describe(names) -> list[dict]:
    """Tool descriptions for the LLM prompt (only the tools this agent may use)."""
    return [{"name": t.name, "description": t.description, "args": t.args}
            for t in (TOOLS[n] for n in names if n in TOOLS)]


def run_tool(name: str, args: dict, agent_id: int, db=None):
    """Run one tool. Returns {"ok": True, "result": ...} or {"ok": False, "error": "..."}.

    Never raises, so one bad tool call cannot crash a run. With a database session, the agent's
    files are brought back from the database first and new ones (e.g. an exported resume) saved after.
    """
    try:
        tool = get_tool(name)
        if not isinstance(args, dict):
            raise ToolError("Tool arguments must be an object.")
        if db is not None:
            stored_files.sync(db, agent_id)
        result = tool.run(args, ToolContext(agent_id=agent_id, data_dir=agent_data_dir(agent_id)))
        if db is not None:
            stored_files.sync(db, agent_id)
        return {"ok": True, "result": result}
    except ToolError as e:
        return {"ok": False, "error": str(e)}
    except Exception as e:  # a tool bug must not stop the whole run
        return {"ok": False, "error": f"{name} failed: {e}"}
