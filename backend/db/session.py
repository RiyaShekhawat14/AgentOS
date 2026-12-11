import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://agentos:agentos@localhost:5432/agentos",
)
# Hosted databases (Neon, Render, Heroku) give "postgres://..." or "postgresql://...".
# Newer SQLAlchemy reads a plain "postgresql://" as the psycopg (v3) driver, but this project
# installs psycopg2, so name the driver explicitly.
for _prefix in ("postgres://", "postgresql://"):
    if DATABASE_URL.startswith(_prefix):
        DATABASE_URL = "postgresql+psycopg2://" + DATABASE_URL[len(_prefix):]
        break
# Give up if the database does not answer, so a database problem shows up as a clear error
# instead of making every request hang. Free hosted databases need a few seconds to wake up.
_connect_args = (
    {"connect_timeout": int(os.getenv("DB_CONNECT_TIMEOUT", "15"))}
    if DATABASE_URL.startswith("postgresql") else {}
)
# pool_pre_ping checks a pooled connection before using it, so requests keep working
# after the database restarts instead of failing once per stale connection.
engine = create_engine(DATABASE_URL, connect_args=_connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False)

class Base(DeclarativeBase):
    pass

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()