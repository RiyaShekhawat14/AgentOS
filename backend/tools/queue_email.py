from backend.db.models import Agent
from backend.db.session import SessionLocal
from backend.marketing import service
from backend.tools.base import Tool, ToolContext, ToolError

session_factory = SessionLocal  # tests replace this


def run(args: dict, ctx: ToolContext):
    with session_factory() as db:
        agent = db.get(Agent, ctx.agent_id)
        if agent is None:
            raise ToolError("Agent not found.")
        try:
            item = service.queue(db, agent.user_id, agent.id, None, args.get("list"), args.get("subject"),
                                 args.get("body"))
        except ValueError as e:
            raise ToolError(str(e))
        count = len(service.subscribers(db, agent.user_id, item.list_name))
        return {"outbox_id": item.id, "list": item.list_name, "recipients": count,
                "note": "Saved in the Outbox. It is sent only after the user approves it there."}


TOOL = Tool(
    name="queue_email",
    description="Write an email to one of the user's mailing lists and put it in the Outbox. Nothing is "
                "sent until the user approves it. Use {name} in the body for the contact's name. Plain text.",
    args={"list": "mailing list name, e.g. customers",
          "subject": "subject line (max 150 characters)",
          "body": "email text (max 5000 characters); you may use {name}"},
    run=run,
)
