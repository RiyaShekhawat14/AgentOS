from dotenv import load_dotenv
load_dotenv()

import os
import threading
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from backend.rag.router import router as rag_router
from backend.memory.router import router as memory_router
from backend.metrics.router import router as metrics_router
from backend.auth.router import router as auth_router
from backend.agents.router import router as agents_router
from backend.tools.router import router as files_router
from backend.approval.router import router as approval_router
from backend.runs.router import router as runs_router
from backend.scheduler.router import router as schedule_router
from backend.audit.router import router as audit_router
from backend.career.router import router as career_router
from backend.agents.templates import router as templates_router
from backend.chat.router import router as chat_router
from backend.marketing.router import router as marketing_router
from backend.scheduler import service as scheduler_service
from backend.db import models  # noqa: F401  (registers the tables)
from backend.db.session import Base, SessionLocal, engine
from backend.runs.service import fail_interrupted_runs
from fastapi.middleware.cors import CORSMiddleware

def _prepare_database_and_scheduler() -> None:
    """Create any new tables and start the scheduler.

    This runs in the background on purpose: if the database is slow or still starting,
    the API must still come up (so /docs and /health work) instead of waiting for it.
    """
    for _ in range(12):
        try:
            Base.metadata.create_all(engine)  # creates any table that is new since the last start
            with SessionLocal() as db:
                closed = fail_interrupted_runs(db)
            if closed:
                print(f"Marked {closed} unfinished run(s) from before the restart as failed.")
            scheduler_service.start()
            return
        except Exception as e:
            print(f"Database not ready yet ({type(e).__name__}). Trying again in 5 seconds...")
            time.sleep(5)
    print("Could not start the scheduler. Start the database, then restart the backend.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    threading.Thread(target=_prepare_database_and_scheduler, daemon=True, name="startup").start()
    yield
    scheduler_service.stop()


# Initialize FastAPI application
app = FastAPI(title="AgentOS", lifespan=lifespan)

@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    return response


# The website normally calls the API through its own /api address, so CORS is only needed
# when a page calls the backend directly (for example a frontend started with NEXT_PUBLIC_API_URL).
# When the website is hosted elsewhere (e.g. Vercel), put its address in CORS_ORIGINS,
# separated by commas: CORS_ORIGINS=https://my-app.vercel.app
_extra_origins = [o.strip().rstrip("/") for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        *_extra_origins,
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Register all routers
app.include_router(auth_router)
app.include_router(agents_router)
app.include_router(files_router)
app.include_router(approval_router)
app.include_router(runs_router)
app.include_router(rag_router)
app.include_router(memory_router)
app.include_router(metrics_router)
app.include_router(schedule_router)
app.include_router(audit_router)
app.include_router(career_router)
app.include_router(chat_router)
app.include_router(templates_router)
app.include_router(marketing_router)

@app.get("/health")
def health():
    return {"status": "ok"}