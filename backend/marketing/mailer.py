"""Sends one email. Two ways, chosen with EMAIL_PROVIDER:

* brevo (HTTPS API) - works on hosts that block SMTP ports, such as Render's free plan.
  Needs BREVO_API_KEY and EMAIL_FROM (a sender address verified in Brevo).
* smtp - any SMTP server (Gmail with an app password, Outlook...). Needs SMTP_HOST, SMTP_PORT
  (587 by default), SMTP_USER and SMTP_PASSWORD, and EMAIL_FROM (defaults to SMTP_USER).
"""
import json
import os
import smtplib
import ssl
import urllib.error
import urllib.request
from email.message import EmailMessage

BREVO_URL = "https://api.brevo.com/v3/smtp/email"
TIMEOUT = 20


class MailError(Exception):
    """The email could not be sent (settings missing or the provider refused it)."""


def provider() -> str:
    return os.getenv("EMAIL_PROVIDER", "").strip().lower()


def status() -> dict:
    p, sender = provider(), os.getenv("EMAIL_FROM") or os.getenv("SMTP_USER") or ""
    if p == "brevo":
        missing = [k for k in ("BREVO_API_KEY", "EMAIL_FROM") if not os.getenv(k)]
    elif p == "smtp":
        missing = [k for k in ("SMTP_HOST",) if not os.getenv(k)]
        if not (os.getenv("EMAIL_FROM") or os.getenv("SMTP_USER")):
            missing.append("EMAIL_FROM")
    else:
        return {"ready": False, "provider": None, "sender": None,
                "error": "Email is not set up on the server (EMAIL_PROVIDER is brevo or smtp)."}
    error = f"Missing settings: {', '.join(missing)}" if missing else None
    return {"ready": not missing, "provider": p, "sender": sender or None, "error": error}


def send(to_email: str, to_name: str, subject: str, text: str, unsubscribe_url: str) -> None:
    state = status()
    if not state["ready"]:
        raise MailError(state["error"])
    body = f"{text}\n\n--\nYou get this email because you joined this list. Unsubscribe: {unsubscribe_url}"
    if state["provider"] == "brevo":
        payload = {"sender": {"email": os.environ["EMAIL_FROM"], "name": os.getenv("EMAIL_FROM_NAME", "AgentOS")},
                   "to": [{"email": to_email, **({"name": to_name} if to_name else {})}],
                   "subject": subject, "textContent": body,
                   "headers": {"List-Unsubscribe": f"<{unsubscribe_url}>",
                               "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"}}
        request = urllib.request.Request(BREVO_URL, data=json.dumps(payload).encode(), headers={
            "api-key": os.environ["BREVO_API_KEY"], "content-type": "application/json",
            "accept": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT):
                return
        except urllib.error.HTTPError as e:
            raise MailError(f"Brevo refused the email ({e.code}): {e.read().decode('utf-8', 'replace')[:200]}")
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise MailError(f"Cannot reach Brevo: {e}")
    msg = EmailMessage()
    msg["From"] = state["sender"]
    msg["To"] = f"{to_name} <{to_email}>" if to_name else to_email
    msg["Subject"] = subject
    msg["List-Unsubscribe"] = f"<{unsubscribe_url}>"
    msg["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
    msg.set_content(body)
    port = int(os.getenv("SMTP_PORT", "587"))
    try:
        if port == 465:
            server = smtplib.SMTP_SSL(os.environ["SMTP_HOST"], port, timeout=TIMEOUT, context=ssl.create_default_context())
        else:
            server = smtplib.SMTP(os.environ["SMTP_HOST"], port, timeout=TIMEOUT)
            if os.getenv("SMTP_STARTTLS", "1") != "0":
                server.starttls(context=ssl.create_default_context())
        with server:
            if os.getenv("SMTP_USER") and os.getenv("SMTP_PASSWORD"):
                server.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
            server.send_message(msg)
    except (smtplib.SMTPException, OSError) as e:
        raise MailError(f"The SMTP server refused or could not be reached: {e}")
