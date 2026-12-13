"""Audit log: what happened, when and how, for every run of the user's agents.

Built from the runs and steps that the engine already stores, so nothing new is written to
the database. Steps have no clock time of their own; a step's time is the run's start plus
the time the earlier steps took, so it is close but not exact ("approx": true).
"""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.approval.policy import DEFAULT_MODES
from backend.auth.deps import get_current_user
from backend.db.models import Agent, Run, Step, User
from backend.db.session import get_db

router = APIRouter(tags=["audit"])

LEVELS = ("info", "success", "warning", "error")
KINDS = ("run", "plan", "tool", "approval", "result")
REJECTED_TEXT = "The user rejected this action."
NO_ANSWER_TEXT = "No one answered in time, so the action was not run."


def _short(value, limit: int = 300) -> str:
    text = value if isinstance(value, str) else ("" if value is None else str(value))
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _event(run: Run, agent: Agent, at: datetime | None, kind: str, level: str, title: str,
           detail: str = "", step: Step | None = None, approx: bool = False, key: str = "") -> dict:
    return {
        "id": key or (f"s{step.id}" if step else f"r{run.id}"),
        "at": at.isoformat() if at else None, "approx": approx,
        "kind": kind, "level": level, "title": title, "detail": detail,
        "run_id": run.id, "task": _short(run.task, 120), "agent_id": agent.id, "agent": agent.name,
        "step_id": step.id if step else None, "tool": step.tool if step else None,
        "input": step.input if step else None, "output": step.output if step else None,
        "ms": step.ms if step else None,
    }


def _tool_events(run: Run, agent: Agent, step: Step, at: datetime) -> list[dict]:
    """A tool step, plus the approval story around it when the tool needs a yes first."""
    out = step.output or {}
    error = out.get("error") or ""
    events = []
    # The owner's setting, or the tool's default when the owner chose nothing (e.g. resume_export asks).
    mode = (agent.permissions or {}).get(step.tool, DEFAULT_MODES.get(step.tool))
    asked = step.status == "waiting_approval" or (mode == "ask" and step.status != "blocked")
    if asked:
        events.append(_event(run, agent, at, "approval", "warning",
                             f"Asked for your approval to use {step.tool}", step=step, approx=True,
                             key=f"s{step.id}-ask"))
    if step.status == "waiting_approval":
        return events  # still waiting; nothing ran yet
    if asked:
        if error == REJECTED_TEXT or step.status == "rejected":
            events.append(_event(run, agent, at, "approval", "warning", f"You rejected {step.tool}",
                                 "The action was not run.", step, True, f"s{step.id}-no"))
            return events
        if error == NO_ANSWER_TEXT:
            events.append(_event(run, agent, at, "approval", "warning", f"No answer for {step.tool}",
                                 error, step, True, f"s{step.id}-no"))
            return events
        events.append(_event(run, agent, at, "approval", "success", f"You approved {step.tool}",
                             step=step, approx=True, key=f"s{step.id}-yes"))
    if step.status == "blocked":
        events.append(_event(run, agent, at, "tool", "warning", f"Blocked {step.tool}",
                             _short(error) or "This tool is not allowed for the agent.", step, True))
    elif step.status == "failed":
        events.append(_event(run, agent, at, "tool", "error", f"{step.tool} failed",
                             _short(error), step, True))
    elif step.status == "running":
        events.append(_event(run, agent, at, "tool", "info", f"Using {step.tool}", step=step, approx=True))
    else:
        events.append(_event(run, agent, at, "tool", "success", f"Used {step.tool}",
                             _short(out.get("result") if "result" in out else out.get("output", "")),
                             step, True))
    return events


def run_events(run: Run, agent: Agent, steps: list[Step]) -> list[dict]:
    """Every event of one run, oldest first."""
    events = [_event(run, agent, run.started, "run", "info", "Run started", _short(run.task))]
    clock = run.started or datetime.utcnow()
    for step in steps:
        at = clock
        clock = clock + timedelta(milliseconds=step.ms or 0)
        if step.type == "plan":
            plan = (step.output or {}).get("plan") or []
            events.append(_event(run, agent, at, "plan", "info", "Made a plan",
                                 " → ".join(_short(p, 80) for p in plan), step, True))
        elif step.type == "tool":
            events += _tool_events(run, agent, step, at)
        elif step.type == "observe":
            out = step.output or {}
            when = run.ended or clock
            if step.status == "done":
                events.append(_event(run, agent, when, "result", "success", "Run finished",
                                     _short(out.get("answer")), step))
            else:
                events.append(_event(run, agent, when, "result", "error", "Run failed",
                                     _short(out.get("error")), step))
    for seq, e in enumerate(events):
        e["seq"] = seq  # keeps the order inside a run when two events share a time
    return events


@router.get("/audit")
def audit(limit: int = Query(200, ge=1, le=1000), run_id: int | None = None,
          level: str | None = Query(None, description="Comma-separated: info,success,warning,error"),
          kind: str | None = Query(None, description="Comma-separated: run,plan,tool,approval,result"),
          user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Newest first. Filter by run, level or kind."""
    query = (select(Run, Agent).join(Agent, Agent.id == Run.agent_id)
             .where(Agent.user_id == user.id).order_by(Run.id.desc()).limit(100))
    if run_id is not None:
        query = query.where(Run.id == run_id)
    rows = db.execute(query).all()
    steps_by_run: dict[int, list[Step]] = {}
    if rows:
        ids = [run.id for run, _ in rows]
        for step in db.scalars(select(Step).where(Step.run_id.in_(ids)).order_by(Step.id)):
            steps_by_run.setdefault(step.run_id, []).append(step)
    events = []
    for run, agent in rows:
        events += run_events(run, agent, steps_by_run.get(run.id, []))
    levels = {x for x in (level or "").split(",") if x in LEVELS}
    kinds = {x for x in (kind or "").split(",") if x in KINDS}
    if levels:
        events = [e for e in events if e["level"] in levels]
    if kinds:
        events = [e for e in events if e["kind"] in kinds]
    events.sort(key=lambda e: (e["at"] or "", e["run_id"], e["seq"]), reverse=True)
    return events[:limit]
