"""Mailing lists, the outbox, and sending an approved email to every subscribed contact."""
import os
import re
import secrets
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.db.models import Contact, OutboxEmail
from backend.engine.llm import get_llm
from backend.engine.prompts import parse_json
from backend.marketing import mailer

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
LIST_NAME = re.compile(r"^[a-z0-9][a-z0-9 _-]{0,59}$")
MAX_CONTACTS_PER_LIST = 500
MAX_SUBJECT = 150
MAX_BODY = 5000


def clean_list(name) -> str:
    value = re.sub(r"\s+", " ", str(name or "").strip().lower())
    if not LIST_NAME.match(value):
        raise ValueError("List name: letters, numbers, spaces, - or _, up to 60 characters.")
    return value


def add_contact(db: Session, user_id: int, list_name: str, email: str, name: str = "") -> Contact:
    list_name, email = clean_list(list_name), str(email or "").strip().lower()
    if not EMAIL.match(email):
        raise ValueError(f"'{email}' is not a valid email address.")
    existing = db.scalar(select(Contact).where(Contact.user_id == user_id, Contact.list_name == list_name,
                                               Contact.email == email))
    if existing:
        return existing
    count = db.scalar(select(func.count(Contact.id)).where(Contact.user_id == user_id,
                                                          Contact.list_name == list_name)) or 0
    if count >= MAX_CONTACTS_PER_LIST:
        raise ValueError(f"A list can have at most {MAX_CONTACTS_PER_LIST} contacts.")
    contact = Contact(user_id=user_id, list_name=list_name, email=email, name=str(name or "").strip()[:100],
                      token=secrets.token_urlsafe(24))
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


def subscribers(db: Session, user_id: int, list_name: str) -> list[Contact]:
    return list(db.scalars(select(Contact).where(Contact.user_id == user_id, Contact.list_name == list_name,
                                                 Contact.subscribed.is_(True))).all())


def lists(db: Session, user_id: int) -> list[dict]:
    counts: dict[str, dict] = {}
    for c in db.scalars(select(Contact).where(Contact.user_id == user_id)).all():
        entry = counts.setdefault(c.list_name, {"name": c.list_name, "contacts": 0, "subscribed": 0})
        entry["contacts"] += 1
        entry["subscribed"] += 1 if c.subscribed else 0
    return sorted(counts.values(), key=lambda e: e["name"])


def queue(db: Session, user_id: int, agent_id: int | None, run_id: int | None, list_name: str,
          subject: str, body: str) -> OutboxEmail:
    list_name = clean_list(list_name)
    # Emails are plain text, so markdown bold from the model would show as **stars**.
    subject = str(subject or "").replace("**", "").strip()
    body = str(body or "").replace("**", "").strip()
    if not subject or not body:
        raise ValueError("Give both a subject and a body.")
    if len(subject) > MAX_SUBJECT or len(body) > MAX_BODY:
        raise ValueError(f"Subject max {MAX_SUBJECT} and body max {MAX_BODY} characters.")
    if not subscribers(db, user_id, list_name):
        raise ValueError(f"The list '{list_name}' has no subscribed contacts. Add contacts on the Marketing page.")
    item = OutboxEmail(user_id=user_id, agent_id=agent_id, run_id=run_id, list_name=list_name,
                       subject=subject, body=body)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


DRAFT_PROMPT = """Write a short, friendly marketing email from this brief:
{brief}

Rules: plain text, no Markdown. Start the body with "Hi {{name}}," ({{name}} is filled in for each person).
Keep it under 150 words and end with a short sign-off. Use only facts from the brief: never invent
discount codes, prices, dates, links, phone numbers or shop names. Where one is needed, leave it out.
Reply with JSON only: {{"subject": "...", "body": "..."}}"""


def draft(brief: str, llm=None) -> dict:
    """An email the user can edit before saving it to the Outbox. Nothing is sent or saved here."""
    reply = parse_json((llm or get_llm()).chat([{"role": "user", "content": DRAFT_PROMPT.format(brief=brief)}])) or {}
    subject = str(reply.get("subject") or "").replace("**", "").strip()[:MAX_SUBJECT]
    body = str(reply.get("body") or "").replace("**", "").strip()[:MAX_BODY]
    if not subject or not body:
        raise ValueError("The model did not write a usable email. Try again or write it yourself.")
    return {"subject": subject, "body": body}


def unsubscribe_url(token: str) -> str:
    base = (os.getenv("PUBLIC_API_URL") or "http://localhost:8000").rstrip("/")
    return f"{base}/unsubscribe/{token}"


def send(db: Session, item: OutboxEmail) -> OutboxEmail:
    """Send an approved email to every subscribed contact, one by one (nobody sees the others)."""
    state = mailer.status()
    if not state["ready"]:
        raise mailer.MailError(state["error"])
    sent, errors = 0, []
    for contact in subscribers(db, item.user_id, item.list_name):
        text = item.body.replace("{name}", contact.name or "there")
        try:
            mailer.send(contact.email, contact.name, item.subject, text, unsubscribe_url(contact.token))
            sent += 1
        except mailer.MailError as e:
            errors.append(f"{contact.email}: {e}")
    item.sent_count = sent
    item.status = "sent" if sent and not errors else ("failed" if not sent else "sent")
    item.error = "; ".join(errors)[:2000] or None
    item.decided = datetime.utcnow()
    db.commit()
    return item
