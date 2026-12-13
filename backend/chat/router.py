"""Chat with an agent.

Each message starts a normal run, so tools, approvals, the audit log and the run limits all
apply. The run's task is the new message followed by the last few turns of the chat, so the
agent can follow the conversation.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, field_validator
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.auth.deps import get_current_user, get_owned_agent
from backend.db.models import Agent, Chat, ChatTurn, Run, Step, User
from backend.db.session import get_db
from backend.runs import service as runs

router = APIRouter(prefix="/chats", tags=["chat"])

HISTORY_TURNS = 6       # earlier turns sent with each new message
HISTORY_REPLY_CHARS = 600
MAX_MESSAGE = 1500      # leaves room for the history inside the 2000-character task limit elsewhere


class ChatIn(BaseModel):
    agent_id: int


class MessageIn(BaseModel):
    message: str

    @field_validator("message")
    @classmethod
    def _message(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Message cannot be empty")
        if len(v) > MAX_MESSAGE:
            raise ValueError(f"Message is too long (max {MAX_MESSAGE} characters)")
        return v


def _owned_chat(db: Session, chat_id: int, user: User) -> Chat:
    chat = db.get(Chat, chat_id)
    if chat is None or chat.user_id != user.id:
        raise HTTPException(404, "Chat not found")
    return chat


def _live_steps(db: Session, run_id: int, steps: list[Step]) -> list[dict]:
    """Tool steps and self-checks of the run. A teammate agent's steps (ask_agent) follow its step,
    with their own run_id, so their approvals can be answered from the chat too."""
    out = []
    for s in steps:
        if s.type == "verify":
            out.append({"id": s.id, "run_id": run_id, "tool": "self_check", "status": s.status, "ms": s.ms})
        if s.type != "tool" or not s.tool:
            continue
        out.append({"id": s.id, "run_id": run_id, "tool": s.tool, "status": s.status, "ms": s.ms,
                    **({"agent": (s.output or {}).get("agent")} if s.tool == "ask_agent" else {})})
        child_id = (s.output or {}).get("run_id") if s.tool == "ask_agent" else None
        if child_id:
            child = db.scalars(select(Step).where(Step.run_id == child_id, Step.type.in_(("tool", "verify")))
                               .order_by(Step.id)).all()
            out += [{"id": c.id, "run_id": child_id, "tool": c.tool if c.type == "tool" else "self_check",
                     "status": c.status, "ms": c.ms, "helper": (s.output or {}).get("agent")}
                    for c in child if c.tool or c.type == "verify"]
    return out


def _turn_json(db: Session, turn: ChatTurn) -> dict:
    run = db.get(Run, turn.run_id)
    steps = db.scalars(select(Step).where(Step.run_id == turn.run_id).order_by(Step.id)).all()
    detail = runs.run_json(run, list(steps)) if run else {}
    return {"id": turn.id, "message": turn.message, "run_id": turn.run_id,
            "status": detail.get("status"), "reply": detail.get("result"), "error": detail.get("error"),
            "tools": [s.tool for s in steps if s.type == "tool" and s.tool],
            # what the agent is doing, for the live view in the chat
            "steps": _live_steps(db, turn.run_id, steps),
            "created": turn.created.isoformat() if turn.created else None}


def _turns(db: Session, chat_id: int) -> list[ChatTurn]:
    return list(db.scalars(select(ChatTurn).where(ChatTurn.chat_id == chat_id).order_by(ChatTurn.id)).all())


def compose_task(message: str, earlier: list[tuple[str, str | None]]) -> str:
    """The new message first (so the Runs list reads well), then the recent conversation."""
    if not earlier:
        return message
    lines = []
    for said, reply in earlier[-HISTORY_TURNS:]:
        lines.append(f"User: {said[:400]}")
        lines.append(f"Agent: {(reply or '(no reply)')[:HISTORY_REPLY_CHARS]}")
    return (f"{message}\n\n(This is a chat. Earlier messages, oldest first - use them only as context:\n"
            + "\n".join(lines) + ")")


@router.get("")
def list_chats(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    chats = db.scalars(select(Chat).where(Chat.user_id == user.id).order_by(Chat.id.desc())).all()
    names = {a.id: a.name for a in db.scalars(select(Agent).where(Agent.user_id == user.id))}
    return [{"id": c.id, "agent_id": c.agent_id, "agent_name": names.get(c.agent_id), "title": c.title,
             "created": c.created.isoformat() if c.created else None} for c in chats]


@router.post("", status_code=201)
def create_chat(body: ChatIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    agent = get_owned_agent(db, body.agent_id, user)
    chat = Chat(user_id=user.id, agent_id=agent.id, title="New chat")
    db.add(chat)
    db.commit()
    db.refresh(chat)
    return {"id": chat.id, "agent_id": agent.id, "agent_name": agent.name, "title": chat.title}


@router.get("/{chat_id}")
def get_chat(chat_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    chat = _owned_chat(db, chat_id, user)
    agent = db.get(Agent, chat.agent_id)
    return {"id": chat.id, "agent_id": chat.agent_id, "agent_name": agent.name if agent else None,
            "title": chat.title, "turns": [_turn_json(db, t) for t in _turns(db, chat.id)]}


@router.post("/{chat_id}/messages", status_code=201)
def send_message(chat_id: int, body: MessageIn, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    chat = _owned_chat(db, chat_id, user)
    agent = get_owned_agent(db, chat.agent_id, user)
    earlier = [(t.message, _turn_json(db, t)["reply"]) for t in _turns(db, chat.id)]
    if any(_turn_json(db, t)["status"] in ("running", "waiting_approval") for t in _turns(db, chat.id)):
        raise HTTPException(409, "Wait for the agent to answer the last message first.")
    runs.ensure_capacity(db, user.id)
    run = runs.create_run(db, agent, compose_task(body.message, earlier))
    turn = ChatTurn(chat_id=chat.id, run_id=run.id, message=body.message)
    db.add(turn)
    if not earlier:
        chat.title = body.message[:60] + ("..." if len(body.message) > 60 else "")
    db.commit()
    db.refresh(turn)
    runs.launch(db.get_bind(), run.id)
    return _turn_json(db, turn)


@router.delete("/{chat_id}")
def delete_chat(chat_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Deletes the conversation. Its runs stay on the Runs page."""
    chat = _owned_chat(db, chat_id, user)
    db.execute(delete(ChatTurn).where(ChatTurn.chat_id == chat.id))
    db.delete(chat)
    db.commit()
    return {"ok": True}
