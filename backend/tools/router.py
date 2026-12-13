import re
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.auth.deps import get_current_user
from backend.db.models import Agent, User
from backend.db.session import get_db
from backend.tools import stored_files
from backend.tools.base import agent_data_dir

router = APIRouter(prefix="/agents/{agent_id}/files", tags=["files"])

MAX_FILE_BYTES = 5 * 1024 * 1024
# CSV for the CSV reader; resumes, job descriptions and notes for the career tools.
ALLOWED_TYPES = (".csv", ".pdf", ".docx", ".txt", ".md")


def _owned_agent(agent_id: int, user: User, db: Session) -> Agent:
    agent = db.get(Agent, agent_id)
    if agent is None or agent.user_id != user.id:
        raise HTTPException(404, "Agent not found")
    return agent


def _safe_name(raw: str | None) -> str:
    name = re.sub(r"[^A-Za-z0-9._ -]", "_", Path(raw or "").name).strip()
    if Path(name).suffix.lower() not in ALLOWED_TYPES or len(name) <= len(Path(name).suffix):
        raise HTTPException(400, "Only .csv, .pdf, .docx, .txt and .md files are allowed")
    return name


@router.get("")
def list_files(agent_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _owned_agent(agent_id, user, db)
    stored_files.sync(db, agent_id)
    folder = agent_data_dir(agent_id)
    files = sorted(f for f in folder.iterdir() if f.is_file() and f.suffix.lower() in ALLOWED_TYPES) \
        if folder.is_dir() else []
    return [{"name": f.name, "size": f.stat().st_size} for f in files]


@router.post("", status_code=201)
async def upload_file(agent_id: int, file: UploadFile = File(...),
                      user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _owned_agent(agent_id, user, db)
    name = _safe_name(file.filename)
    data = await file.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise HTTPException(413, "File is larger than 5 MB")
    folder = agent_data_dir(agent_id)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(data)
    stored_files.save(db, agent_id, name, data)
    return {"name": name, "size": len(data)}


@router.get("/{name}")
def download_file(agent_id: int, name: str, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    _owned_agent(agent_id, user, db)
    stored_files.sync(db, agent_id)
    path = agent_data_dir(agent_id) / _safe_name(name)
    if not path.is_file():
        raise HTTPException(404, "File not found")
    return FileResponse(path, filename=path.name)


@router.delete("/{name}")
def delete_file(agent_id: int, name: str, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    _owned_agent(agent_id, user, db)
    stored_files.sync(db, agent_id)
    path = agent_data_dir(agent_id) / _safe_name(name)
    if not path.is_file():
        raise HTTPException(404, "File not found")
    path.unlink()
    stored_files.remove(db, agent_id, path.name)
    return {"ok": True}
