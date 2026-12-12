"""Career pages: Resume tailor (and, later, the Interview coach)."""
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from backend.auth.deps import get_current_user
from backend.career import resume
from backend.db.models import User
from backend.tools.base import ToolError
from backend.tools.files import document_text

router = APIRouter(prefix="/career", tags=["career"])

MAX_UPLOAD = 5 * 1024 * 1024


async def _texts(file: UploadFile | None, resume_text: str, jd_text: str) -> tuple[str, str]:
    text = (resume_text or "").strip()
    if file is not None and file.filename:
        data = await file.read(MAX_UPLOAD + 1)
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "The resume file is too big (max 5 MB).")
        try:
            text = document_text(file.filename, data)
        except ToolError as e:
            raise HTTPException(400, str(e))
    jd = (jd_text or "").strip()
    if not text:
        raise HTTPException(400, "Upload your resume or paste its text.")
    if not jd:
        raise HTTPException(400, "Paste the job description.")
    if len(text) > resume.MAX_RESUME or len(jd) > resume.MAX_JD:
        raise HTTPException(400, "The resume or job description is too long.")
    return text, jd


@router.post("/resume/analyze")
async def analyze_resume(file: UploadFile | None = File(None), resume_text: str = Form(""),
                         jd_text: str = Form(""), user: User = Depends(get_current_user)):
    text, jd = await _texts(file, resume_text, jd_text)
    return resume.analyze(text, jd)


@router.post("/resume/tailor")
async def tailor_resume(file: UploadFile | None = File(None), resume_text: str = Form(""),
                        jd_text: str = Form(""), user: User = Depends(get_current_user)):
    text, jd = await _texts(file, resume_text, jd_text)
    try:
        # The model call blocks for a few seconds; run it off the event loop.
        return await run_in_threadpool(resume.tailor, text, jd)
    except resume.TailorError as e:
        raise HTTPException(502, str(e))
