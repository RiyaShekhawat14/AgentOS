"""Ready-made agents. A template only fills the New agent form; the user can change anything before saving."""
from fastapi import APIRouter, Depends

from backend.approval.policy import disabled_tools
from backend.auth.deps import get_current_user
from backend.db.models import User

router = APIRouter(prefix="/agent-templates", tags=["agents"])

TEMPLATES = [
    {
        "id": "placement",
        "name": "Placement Coach",
        "summary": "Reads your resume, matches it with a job description and runs interview practice.",
        "instructions": (
            "You help a student prepare for placements. Uploaded resumes and job descriptions are in the "
            "agent's files: use their file names with the tools. Only use facts that are in the resume. "
            "Keep answers short and practical."),
        "tools": {"resume_parser": "auto", "jd_matcher": "auto", "resume_export": "ask",
                  "question_bank": "auto", "answer_scorer": "auto", "web_fetch": "auto"},
        "starter": "Match my resume with this job and tell me the missing skills.",
    },
    {
        "id": "marketing",
        "name": "Marketing Agent",
        "summary": "Writes marketing emails for a mailing list. Emails wait in the Outbox until you approve.",
        "instructions": (
            "You write short, friendly marketing emails for our shop. Start the body with \"Hi {name},\". "
            "Never invent discount codes, prices or dates that the user did not give. "
            "Put the email in the Outbox with the queue_email tool."),
        "tools": {"queue_email": "auto", "web_search": "auto"},
        "starter": "Write an email for the list \"customers\" about this week's offer.",
    },
    {
        "id": "code",
        "name": "Code Helper",
        "summary": "Reviews Python code and public GitHub repositories, tests solutions and saves code files.",
        "instructions": (
            "You review code. Point out bugs first, then style. Show short fixed code. "
            "Ask before running anything. When the user wants the code as a file, save it with code_file."),
        "tools": {"code_linter": "auto", "github_reader": "auto", "test_runner": "ask", "code_file": "ask"},
        "starter": "Check this function for bugs: def add(a, b): return a - b",
    },
    {
        "id": "research",
        "name": "Research Assistant",
        "summary": "Searches the web, reads pages, documents and CSV files, does the maths and saves PDFs.",
        "instructions": (
            "You research a question and answer with short points and the sources you used. "
            "To summarise an uploaded file, read it with document_reader. "
            "When the user asks for a PDF, save your answer with pdf_export."),
        "tools": {"web_search": "auto", "web_fetch": "auto", "calculator": "auto", "csv_reader": "auto",
                  "document_reader": "auto", "pdf_export": "ask"},
        "starter": "Find the latest repo rate in India and explain it in two lines.",
    },
    {
        "id": "team",
        "name": "Team Lead",
        "summary": "Splits a big task, gives parts to your other agents, checks their work and combines it.",
        "instructions": (
            "You lead a team of agents. Split the task into parts, give each part to the teammate whose "
            "tools fit it with ask_agent (one part at a time, with every detail it needs), then check "
            "and combine their answers. Do small maths yourself with the calculator. "
            "When the user asks for a PDF, save the combined answer with pdf_export."),
        "tools": {"ask_agent": "auto", "calculator": "auto", "pdf_export": "ask"},
        "starter": "Ask the Research Assistant to find the latest repo rate in India, then explain it in two lines.",
    },
]


def available_templates() -> list[dict]:
    """Templates without the tools this server has turned off."""
    off = set(disabled_tools())
    return [{**t, "tools": {name: mode for name, mode in t["tools"].items() if name not in off}} for t in TEMPLATES]


@router.get("")
def list_templates(user: User = Depends(get_current_user)):
    return {"templates": available_templates(), "disabled_tools": disabled_tools()}
