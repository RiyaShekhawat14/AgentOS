import os
import time
from datetime import datetime
from typing import Callable, TypedDict

from langgraph.graph import END, START, StateGraph
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.approval import service as approval
from backend.approval.policy import decide
from backend.db.models import Agent, Run, Step
from backend.engine import prompts
from backend.engine.llm import LLMError
from backend.tools.registry import describe, run_tool

MAX_STEPS = int(os.getenv("AGENT_MAX_STEPS", "8"))          # tool calls per run
RUN_TIMEOUT = float(os.getenv("AGENT_RUN_TIMEOUT", "300"))  # seconds, waiting for a human not counted
APPROVAL_TIMEOUT = float(os.getenv("AGENT_APPROVAL_TIMEOUT", "600"))
FORMAT_RETRIES = 2  # extra tries when the model does not answer in the expected JSON
# Self-check: before a final answer that used tools goes out, the model checks it once against the
# task and the tool results, and gets one chance to fix a problem. AGENT_VERIFY=0 turns it off.
VERIFY = os.getenv("AGENT_VERIFY", "1").lower() not in ("0", "false", "no")
ACTIVE = ("running", "waiting_approval")


class State(TypedDict, total=False):
    messages: list
    action: dict
    step_id: int
    tool_calls: int
    route: str
    answer: str
    remember: str
    plan: list
    nudged_at: int  # how many tools had run when the model was last told to use a skipped tool
    used: list  # tools that have run in this run
    verified: bool  # the self-check has already sent the model back once


def _default_retrieve(agent_id, query, k=4):
    from backend.rag.service import retrieve
    return retrieve(agent_id, query, k)


def _default_memory_get(agent_id):
    from backend.memory.service import get
    return get(agent_id)


def _default_memory_save(agent_id, kind, content):
    from backend.memory.service import save
    return save(agent_id, kind, content)


class RunEngine:
    """Runs ONE agent run: plan -> choose action -> permission check -> tool -> observe -> ... -> answer.

    Everything it talks to is passed in, so tests can use a fake model and a fake clock.
    """

    def __init__(self, run_id: int, session_factory: Callable[[], Session], llm,
                 retrieve=_default_retrieve, memory_get=_default_memory_get,
                 memory_save=_default_memory_save, sleep=time.sleep, clock=time.monotonic,
                 parent_run_id: int | None = None):
        self.run_id = run_id
        self.parent_run_id = parent_run_id  # set when another agent asked this one (ask_agent)
        self.session_factory = session_factory
        self.llm = llm
        self.retrieve, self.memory_get, self.memory_save = retrieve, memory_get, memory_save
        self.sleep, self.clock = sleep, clock
        self.db: Session | None = None
        self.run: Run | None = None
        self.agent: Agent | None = None
        self.started = 0.0
        self.waited = 0.0  # time spent waiting for a human, not counted against the timeout

    # ---------- public ----------
    def execute(self) -> None:
        self.db = self.session_factory()
        try:
            self.run = self.db.get(Run, self.run_id)
            self.agent = self.db.get(Agent, self.run.agent_id) if self.run else None
            if self.run is None or self.agent is None:
                return
            self.started = self.clock()
            self._graph().invoke({"tool_calls": 0, "route": ""},
                                 {"recursion_limit": 12 * (MAX_STEPS + 6)})
        except Exception as e:  # never leave a run stuck in "running"
            self._finish("failed", error=f"Something went wrong: {e}")
        finally:
            self.db.close()

    # ---------- database helpers ----------
    def _step(self, type_, tool=None, input_=None, output=None, status="done", ms=0) -> Step:
        step = Step(run_id=self.run.id, type=type_, tool=tool, input=input_, output=output,
                    status=status, ms=ms)
        self.db.add(step)
        self.db.commit()
        return step

    def _status(self) -> str | None:
        """'stopped' / 'timeout' / None (fine to continue). Reads fresh data every time."""
        self.db.refresh(self.run)
        if self.run.status not in ACTIVE:
            return "stopped"
        if self.parent_run_id is not None:
            parent = self.db.get(Run, self.parent_run_id)
            if parent is not None:
                self.db.refresh(parent)
            if parent is None or parent.status not in ACTIVE:
                # The agent that asked was stopped, so this helper run stops too.
                self.run.status, self.run.ended = "failed", datetime.utcnow()
                self.db.add(Step(run_id=self.run.id, type="observe", status="failed",
                                 output={"error": "Stopped because the agent that asked for this was stopped."}))
                self.db.commit()
                return "stopped"
        if self.clock() - self.started - self.waited > RUN_TIMEOUT:
            return "timeout"
        return None

    def _finish(self, status: str, answer: str | None = None, error: str | None = None) -> None:
        try:
            self.db.rollback()
            self.db.refresh(self.run)
            if self.run.status not in ACTIVE:
                return  # already stopped by the user
            output = {"answer": answer} if status == "done" else {"error": error}
            self._step("observe", output=output, status=status)
            self.run.status = status
            self.run.ended = datetime.utcnow()
            self.db.commit()
        except Exception:
            self.db.rollback()

    @staticmethod
    def _safe(fn, *args, default):
        try:
            return fn(*args)
        except Exception:
            return default  # knowledge / memory problems must not stop a run

    # ---------- model helper ----------
    def _ask(self, messages: list, allow_tools: bool = True):
        """Call the model until it answers in the expected JSON. Returns (action dict, raw text)."""
        convo = list(messages)
        for _ in range(FORMAT_RETRIES + 1):
            raw = self.llm.chat(convo)
            data = prompts.parse_json(raw)
            problem = prompts.check_action(data)
            if problem is None and (allow_tools or data["action"] == "final"):
                return data, raw
            convo += [{"role": "assistant", "content": raw},
                      {"role": "user", "content": prompts.FORMAT_REMINDER + f" (Problem: {problem or 'tools are not allowed now'})"}]
        raise LLMError("The model did not answer in the expected format. Try again or use a bigger model.")

    # ---------- graph ----------
    def _node(self, fn):
        def wrapped(state: State):
            try:
                return fn(state)
            except LLMError as e:
                self._finish("failed", error=str(e))
            except Exception as e:
                self._finish("failed", error=f"Something went wrong: {e}")
            return {"route": "end"}
        return wrapped

    def _graph(self):
        g = StateGraph(State)
        for name, fn in [("init", self._init), ("plan", self._plan), ("decide", self._decide),
                         ("guard", self._guard), ("approve", self._approve),
                         ("execute", self._execute), ("verify", self._verify), ("finish", self._finish_node)]:
            g.add_node(name, self._node(fn))
        route = lambda s: s.get("route", "end")  # noqa: E731
        g.add_edge(START, "init")
        g.add_conditional_edges("init", route, {"plan": "plan", "end": END})
        g.add_conditional_edges("plan", route, {"decide": "decide", "end": END})
        g.add_conditional_edges("decide", route, {"final": "finish", "tool": "guard", "verify": "verify",
                                                  "decide": "decide", "end": END})
        g.add_conditional_edges("verify", route, {"final": "finish", "decide": "decide", "end": END})
        g.add_conditional_edges("guard", route, {"execute": "execute", "approve": "approve",
                                                 "decide": "decide", "end": END})
        g.add_conditional_edges("approve", route, {"execute": "execute", "decide": "decide", "end": END})
        g.add_conditional_edges("execute", route, {"decide": "decide", "end": END})
        g.add_edge("finish", END)
        return g.compile()

    def _alive_or_end(self):
        """Returns {'route': 'end'} when the run must stop now, otherwise None."""
        problem = self._status()
        if problem == "timeout":
            self._finish("failed", error=f"The run took longer than {int(RUN_TIMEOUT)} seconds and was stopped.")
        return {"route": "end"} if problem else None

    def _init(self, state: State):
        agent, run = self.agent, self.run
        usable = [t for t in agent.tools or []
                  if decide(agent.tools, agent.permissions, t).mode != "blocked"]
        if self.parent_run_id is not None:
            usable = [t for t in usable if t != "ask_agent"]  # a helper cannot ask a third agent
        memory = self._safe(self.memory_get, agent.id, default=[])
        docs = self._safe(self.retrieve, agent.id, run.task, 4, default=[])
        system = prompts.build_system_prompt(agent.instructions or "", describe(usable), memory, docs)
        if "ask_agent" in usable:
            system += "\n\n" + prompts.team_text([
                {"name": a.name, "tools": list(a.tools or []), "about": a.instructions or ""}
                for a in self._team()])
        return {"route": "plan", "messages": [{"role": "system", "content": system},
                                              {"role": "user", "content": f"Task: {run.task}"}]}

    def _plan(self, state: State):
        stop = self._alive_or_end()
        if stop:
            return stop
        t0 = self.clock()
        messages = state["messages"] + [{"role": "user", "content": prompts.PLAN_REQUEST}]
        plan = []
        data = prompts.parse_json(self.llm.chat(messages)) or {}
        if isinstance(data.get("plan"), list):
            plan = [str(p)[:300] for p in data["plan"][:6]]
        self._step("plan", output={"plan": plan}, ms=int((self.clock() - t0) * 1000))
        note = "Your plan: " + "; ".join(plan) if plan else "Work step by step."
        return {"route": "decide", "plan": plan,
                "messages": state["messages"] + [{"role": "user", "content": note}]}

    def _decide(self, state: State):
        stop = self._alive_or_end()
        if stop:
            return stop
        messages = state["messages"]
        out_of_calls = state["tool_calls"] >= MAX_STEPS
        if out_of_calls:
            messages = messages + [{"role": "user", "content": prompts.FORCE_FINAL}]
        action, raw = self._ask(messages, allow_tools=not out_of_calls)
        update = {"messages": state["messages"] + [{"role": "assistant", "content": raw}], "action": action}
        if action["action"] == "final":
            # Some models plan to use a tool and then answer from memory (and get sums wrong).
            # If the task or plan names a tool this agent may use and it has not run yet,
            # send the model back. It is sent back again only after it has run another tool in between
            # (e.g. it read the file but still has not made the PDF), so this can never loop.
            usable = [t for t in self.agent.tools or []
                      if decide(self.agent.tools, self.agent.permissions, t).mode != "blocked"]
            named = prompts.tools_named(f"{self.run.task} {' '.join(state.get('plan') or [])}", usable)
            used = state.get("used") or []
            # Work given to a teammate (ask_agent) counts: the teammate used the tools.
            wanted = [] if "ask_agent" in used else [t for t in named if t not in used]
            last = state.get("nudged_at")
            if wanted and (last is None or len(used) > last):
                reminder = prompts.USE_TOOL_REMINDER.format(tools=", ".join(wanted))
                return {"route": "decide", "nudged_at": len(used),
                        "messages": update["messages"] + [{"role": "user", "content": reminder}]}
        if action["action"] == "final":
            # Check the answer once if tools were used. Helper runs are checked too: only they can see
            # their own tool results (the agent that asked only gets their answer).
            check = VERIFY and state.get("used") and not state.get("verified")
            return {**update, "route": "verify" if check else "final", "answer": action["answer"].strip(),
                    "remember": str(action.get("remember") or "").strip()}
        return {**update, "route": "tool"}

    def _guard(self, state: State):
        stop = self._alive_or_end()
        if stop:
            return stop
        action = state["action"]
        tool, args = action["tool"].strip(), action.get("args") or {}
        verdict = decide(self.agent.tools, self.agent.permissions, tool)
        if verdict.mode == "blocked":
            self._step("tool", tool, args, {"ok": False, "error": verdict.reason, "thought": action.get("thought")},
                       status="blocked")
            return self._observed(state, tool, {"ok": False, "error": f"Not allowed: {verdict.reason}"})
        if verdict.mode == "ask":
            step = self._step("tool", tool, args, None, status="running")
            approval.request_approval(self.db, self.run, step)
            return {"route": "approve", "step_id": step.id}
        step = self._step("tool", tool, args, None, status="running")
        return {"route": "execute", "step_id": step.id}

    def _approve(self, state: State):
        t0 = self.clock()
        outcome = approval.wait_for_decision(self.session_factory, state["step_id"],
                                             timeout=APPROVAL_TIMEOUT, sleep=self.sleep)
        self.waited += self.clock() - t0
        if outcome == "cancelled":
            return {"route": "end"}
        self.db.expire_all()
        step = self.db.get(Step, state["step_id"])
        if outcome == "approved":
            step.status = "running"
            self.db.commit()
            return {"route": "execute"}
        reason = ("No one answered in time, so the action was not run." if outcome == "timeout"
                  else "The user rejected this action.")
        step.output = {"ok": False, "error": reason, "thought": state["action"].get("thought")}
        self.db.commit()
        return self._observed(state, step.tool, {"ok": False, "error": reason})

    def _execute(self, state: State):
        stop = self._alive_or_end()
        if stop:
            return stop
        action = state["action"]
        tool, args = action["tool"].strip(), action.get("args") or {}
        t0 = self.clock()
        if tool == "ask_agent":
            result = self._delegate(args, state["step_id"])
        else:
            result = run_tool(tool, args, self.agent.id, db=self.db)
        step = self.db.get(Step, state["step_id"])
        step.status = "done" if result["ok"] else "failed"
        step.output = {**result, "thought": action.get("thought")}
        step.ms = int((self.clock() - t0) * 1000)
        self.db.commit()
        return self._observed(state, tool, result)

    def _observed(self, state: State, tool: str, result: dict):
        """Tell the model what happened and go back to choosing the next action."""
        text = f"Result of {tool}: " + prompts.shorten(result)
        if not result.get("ok"):
            text += "\nThat did not work. Fix the input, try another way, or explain the problem in your final answer."
        return {"route": "decide", "tool_calls": state["tool_calls"] + 1,
                "used": (state.get("used") or []) + [tool],
                "messages": state["messages"] + [{"role": "user", "content": text}]}

    # ---------- multi-agent ----------
    def _team(self) -> list[Agent]:
        """The user's other agents, which this agent can ask for help."""
        return list(self.db.scalars(select(Agent).where(Agent.user_id == self.agent.user_id,
                                                        Agent.id != self.agent.id).order_by(Agent.id)))

    def _delegate(self, args: dict, step_id: int) -> dict:
        """ask_agent: run a teammate agent on a sub-task, in its own run, and return its answer."""
        name, task = str(args.get("agent") or "").strip(), str(args.get("task") or "").strip()
        team = self._team()
        helper = next((a for a in team if a.name.strip().lower() == name.lower()), None)
        if helper is None:
            names = ", ".join(a.name for a in team) or "none"
            return {"ok": False, "error": f"No teammate agent called '{name}'. Your team: {names}."}
        if not task:
            return {"ok": False, "error": "Say what the teammate agent should do (task)."}
        child = Run(agent_id=helper.id, status="running",
                    task=f"{task[:4000]}\n\n(Asked by your teammate agent '{self.agent.name}'.)")
        self.db.add(child)
        self.db.commit()
        step = self.db.get(Step, step_id)
        step.output = {"agent": helper.name, "run_id": child.id}  # lets the pages link to it while it works
        self.db.commit()
        t0 = self.clock()
        RunEngine(child.id, self.session_factory, self.llm, retrieve=self.retrieve,
                  memory_get=self.memory_get, memory_save=self.memory_save, sleep=self.sleep,
                  clock=self.clock, parent_run_id=self.run.id).execute()
        self.waited += self.clock() - t0  # the helper has its own time limit
        self.db.expire_all()
        child = self.db.get(Run, child.id)
        last = self.db.scalars(select(Step).where(Step.run_id == child.id, Step.type == "observe")
                               .order_by(Step.id.desc())).first()
        out = (last.output if last else None) or {}
        if child.status == "done":
            return {"ok": True, "agent": helper.name, "run_id": child.id, "result": out.get("answer")}
        return {"ok": False, "agent": helper.name, "run_id": child.id,
                "error": f"{helper.name} could not finish: {out.get('error') or 'no answer'}"}

    # ---------- self-check ----------
    def _verify(self, state: State):
        stop = self._alive_or_end()
        if stop:
            return stop
        t0 = self.clock()
        try:
            data = prompts.parse_json(self.llm.chat(state["messages"] + [
                {"role": "user", "content": prompts.VERIFY_REQUEST}]))
        except Exception:
            data = None  # the check could not run (e.g. rate limit): keep the answer rather than fail the run
        if not isinstance(data, dict) or not isinstance(data.get("ok"), bool):
            return {"route": "final"}
        problem = str(data.get("problem") or "").strip()[:500]
        ok = data["ok"] or not problem
        self._step("verify", output={"ok": ok, **({"problem": problem} if not ok else {})},
                   status="done" if ok else "failed", ms=int((self.clock() - t0) * 1000))
        if ok:
            return {"route": "final"}
        return {"route": "decide", "verified": True,
                "messages": state["messages"] + [
                    {"role": "user", "content": prompts.VERIFY_FIX.format(problem=problem)}]}

    def _finish_node(self, state: State):
        answer = state["answer"]
        task = self.run.task
        self._safe(self.memory_save, self.agent.id, "short",
                   f"Task: {task[:200]} | Result: {answer[:300]}", default=None)
        if state.get("remember"):
            self._safe(self.memory_save, self.agent.id, "long", state["remember"][:500], default=None)
        self._finish("done", answer=answer)
        return {"route": "end"}
