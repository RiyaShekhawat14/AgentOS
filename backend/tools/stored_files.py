"""Keep an agent's files in the database as well as in its folder on disk.

The tools read and write files in the agent's folder. On a cloud server that folder is wiped on
every restart, so the database holds the lasting copy: sync() copies new files from the folder
into the database, and brings back to the folder any file the database has but the folder lost.
"""
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.db.models import AgentFile
from backend.tools.base import agent_data_dir
from backend.tools.files import CODE_TYPES

FILE_TYPES = (".csv", ".pdf", ".docx", ".txt", ".md") + CODE_TYPES


def save(db: Session, agent_id: int, name: str, data: bytes) -> None:
    row = db.scalar(select(AgentFile).where(AgentFile.agent_id == agent_id, AgentFile.name == name))
    if row is None:
        db.add(AgentFile(agent_id=agent_id, name=name, data=data, size=len(data)))
    else:
        row.data, row.size = data, len(data)
    db.commit()


def remove(db: Session, agent_id: int, name: str) -> None:
    db.execute(delete(AgentFile).where(AgentFile.agent_id == agent_id, AgentFile.name == name))
    db.commit()


def sync(db: Session, agent_id: int) -> None:
    folder = agent_data_dir(agent_id)
    on_disk = {p.name: p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in FILE_TYPES} \
        if folder.is_dir() else {}
    stored = set(db.scalars(select(AgentFile.name).where(AgentFile.agent_id == agent_id)))
    for name, path in on_disk.items():
        if name not in stored:  # e.g. a Word file the resume tool just made
            save(db, agent_id, name, path.read_bytes())
    missing = stored - on_disk.keys()
    if missing:
        folder.mkdir(parents=True, exist_ok=True)
        for row in db.scalars(select(AgentFile).where(AgentFile.agent_id == agent_id, AgentFile.name.in_(missing))):
            (folder / row.name).write_bytes(row.data)
