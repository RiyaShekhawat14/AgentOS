"""Marketing page: mailing lists, the Outbox (approve before sending) and the public unsubscribe link."""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from backend.auth.deps import get_current_user
from backend.db.models import Contact, OutboxEmail, User
from backend.db.session import get_db
from backend.engine.llm import LLMError
from backend.marketing import mailer, service

router = APIRouter(tags=["marketing"])


class ContactIn(BaseModel):
    list_name: str
    email: str
    name: str = ""
    consent: bool = False  # the person agreed to get these emails


class ImportIn(BaseModel):
    list_name: str
    lines: str = Field(max_length=50_000)  # one "email, name" per line
    consent: bool = False


class ComposeIn(BaseModel):
    list_name: str
    subject: str = Field(min_length=1, max_length=service.MAX_SUBJECT)
    body: str = Field(min_length=1, max_length=service.MAX_BODY)


class DraftIn(BaseModel):
    brief: str = Field(min_length=3, max_length=1000)


class EditIn(BaseModel):
    subject: str = Field(min_length=1, max_length=service.MAX_SUBJECT)
    body: str = Field(min_length=1, max_length=service.MAX_BODY)


def _contact_json(c: Contact) -> dict:
    return {"id": c.id, "list_name": c.list_name, "email": c.email, "name": c.name, "subscribed": c.subscribed}


def _email_json(e: OutboxEmail) -> dict:
    return {"id": e.id, "list_name": e.list_name, "subject": e.subject, "body": e.body, "status": e.status,
            "agent_id": e.agent_id, "sent_count": e.sent_count, "error": e.error,
            "created": e.created.isoformat() if e.created else None,
            "decided": e.decided.isoformat() if e.decided else None}


def _owned_email(db: Session, email_id: int, user: User) -> OutboxEmail:
    item = db.get(OutboxEmail, email_id)
    if item is None or item.user_id != user.id:
        raise HTTPException(404, "Email not found")
    return item


def _need_consent(consent: bool):
    if not consent:
        raise HTTPException(400, "Only add people who agreed to get these emails (tick the consent box).")


@router.get("/marketing/status")
def email_status(user: User = Depends(get_current_user)):
    return mailer.status()


@router.get("/marketing/lists")
def get_lists(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.lists(db, user.id)


@router.get("/marketing/contacts")
def get_contacts(list_name: str | None = None, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    query = select(Contact).where(Contact.user_id == user.id)
    if list_name:
        query = query.where(Contact.list_name == list_name.strip().lower())
    return [_contact_json(c) for c in db.scalars(query.order_by(Contact.list_name, Contact.email)).all()]


@router.post("/marketing/contacts", status_code=201)
def add_contact(body: ContactIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _need_consent(body.consent)
    try:
        return _contact_json(service.add_contact(db, user.id, body.list_name, body.email, body.name))
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/marketing/contacts/import")
def import_contacts(body: ImportIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _need_consent(body.consent)
    added, errors = 0, []
    for number, line in enumerate(body.lines.splitlines(), 1):
        if not line.strip():
            continue
        email, _, name = line.partition(",")
        try:
            service.add_contact(db, user.id, body.list_name, email, name)
            added += 1
        except ValueError as e:
            errors.append(f"Line {number}: {e}")
    return {"added": added, "errors": errors[:20]}


@router.delete("/marketing/contacts/{contact_id}")
def delete_contact(contact_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    contact = db.get(Contact, contact_id)
    if contact is None or contact.user_id != user.id:
        raise HTTPException(404, "Contact not found")
    db.delete(contact)
    db.commit()
    return {"ok": True}


@router.get("/marketing/outbox")
def outbox(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    items = db.scalars(select(OutboxEmail).where(OutboxEmail.user_id == user.id)
                       .order_by(OutboxEmail.id.desc()).limit(100)).all()
    return [_email_json(e) for e in items]


@router.post("/marketing/outbox", status_code=201)
def compose(body: ComposeIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """An email the user wrote. Like an agent's email, it waits in the Outbox until approved."""
    try:
        return _email_json(service.queue(db, user.id, None, None, body.list_name, body.subject, body.body))
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/marketing/draft")
async def draft(body: DraftIn, user: User = Depends(get_current_user)):
    """Ask the model for a first draft; the user edits it before saving."""
    try:
        return await run_in_threadpool(service.draft, body.brief)
    except (LLMError, ValueError) as e:
        raise HTTPException(502, str(e))


@router.patch("/marketing/outbox/{email_id}")
def edit_email(email_id: int, body: EditIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    item = _owned_email(db, email_id, user)
    if item.status != "pending":
        raise HTTPException(409, "Only a waiting email can be edited.")
    item.subject, item.body = body.subject.strip(), body.body.strip()
    db.commit()
    return _email_json(item)


@router.post("/marketing/outbox/{email_id}/approve")
async def approve_email(email_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    item = _owned_email(db, email_id, user)
    if item.status != "pending":
        raise HTTPException(409, f"This email is already {item.status}.")
    item.status = "sending"  # a second click cannot send it twice
    db.commit()
    try:
        await run_in_threadpool(service.send, db, item)
    except mailer.MailError as e:
        item.status = "pending"
        db.commit()
        raise HTTPException(503, str(e))
    return _email_json(item)


@router.post("/marketing/outbox/{email_id}/reject")
def reject_email(email_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    item = _owned_email(db, email_id, user)
    if item.status != "pending":
        raise HTTPException(409, f"This email is already {item.status}.")
    item.status, item.decided = "rejected", datetime.utcnow()
    db.commit()
    return _email_json(item)


def _page(message: str, form: str = "") -> str:
    return ("<!doctype html><html><head><meta name='viewport' content='width=device-width'>"
            "<title>Unsubscribe</title></head><body style='font-family:sans-serif;max-width:480px;"
            f"margin:80px auto;text-align:center'><h2>{message}</h2>{form}</body></html>")


@router.get("/unsubscribe/{token}", response_class=HTMLResponse, include_in_schema=False)
def unsubscribe_page(token: str, db: Session = Depends(get_db)):
    """Public link at the bottom of every email. A button confirms it, so that mail scanners
    that open links do not unsubscribe people by accident."""
    contact = db.scalar(select(Contact).where(Contact.token == token))
    if contact is None:
        return _page("This link is not valid.")
    if not contact.subscribed:
        return _page("You are already unsubscribed.")
    return _page("Stop getting these emails?",
                 "<form method='post'><button style='font-size:16px;padding:10px 18px'>Unsubscribe</button></form>")


@router.post("/unsubscribe/{token}", response_class=HTMLResponse, include_in_schema=False)
def unsubscribe(token: str, db: Session = Depends(get_db)):
    """The button above, and one-click unsubscribe from mail apps (RFC 8058)."""
    contact = db.scalar(select(Contact).where(Contact.token == token))
    if contact is None:
        return _page("This link is not valid.")
    contact.subscribed = False
    db.commit()
    return _page("You are unsubscribed and will not get these emails again.")
