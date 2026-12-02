"""/api/upload — attach, open and remove a paper's PDF. /api/files/{token} serves it."""
from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..deps import Caller, require_user
from ..errors import ApiError
from ..models import ActivityEvent, Paper
from ..plans import MAX_PDF_BYTES, get_entitlements
from ..security import make_token, read_token
from ..storage import delete_pdf, full_path, pdf_path, save_pdf

router = APIRouter()


def _own_paper(c: Caller, paper_id: str | None) -> Paper:
    p = c.db.get(Paper, paper_id) if paper_id else None
    if not p or p.owner_id != c.id:
        raise ApiError(404, "Paper not found")
    return p


@router.post("/upload")
def upload_pdf(file: UploadFile = File(...), paperId: str = Form(...), c: Caller = Depends(require_user)):
    paper = _own_paper(c, paperId)
    content = file.file.read(MAX_PDF_BYTES + 1)
    if len(content) > MAX_PDF_BYTES:
        raise ApiError(413, "PDF is larger than 50 MB")
    if not content.startswith(b"%PDF-"):  # check the bytes, not just the file name
        raise ApiError(415, "That file isn't a valid PDF")

    _, _, ent = get_entitlements(c.db, c.id)
    used = c.db.scalar(select(func.coalesce(func.sum(Paper.pdf_size), 0)).where(Paper.owner_id == c.id)) - (paper.pdf_size or 0)
    if used + len(content) > ent.storage_bytes:
        raise ApiError(402, "This upload would exceed your storage allowance")

    rel = pdf_path(c.id, paper.id)
    try:
        save_pdf(rel, content)
    except OSError:
        raise ApiError(500, "Upload failed. Please try again.")
    paper.pdf_path, paper.pdf_name, paper.pdf_size = rel, (file.filename or "paper.pdf")[:200], len(content)
    c.db.add(ActivityEvent(owner_id=c.id, paper_id=paper.id, kind="upload", message="Attached a PDF"))
    c.db.commit()
    return {"pdf": {"name": paper.pdf_name, "size": paper.pdf_size, "path": rel}}


@router.get("/upload")
def open_pdf(paperId: str | None = None, c: Caller = Depends(require_user)):
    paper = _own_paper(c, paperId)
    if not paper.pdf_path:
        raise ApiError(404, "No PDF attached")
    token = make_token(c.id, 0, kind="file", minutes=5, path=paper.pdf_path)
    return {"url": f"{get_settings().api_url}/api/files/{token}"}


@router.get("/files/{token}")
def serve_pdf(token: str, db: Session = Depends(get_db)):
    data = read_token(token, kind="file")
    if not data:
        raise ApiError(404, "This link has expired. Open the PDF again from PaperTrail.")
    p = full_path(data["path"])
    if not p.is_file():
        raise ApiError(404, "File not found")
    paper = db.scalar(select(Paper).where(Paper.pdf_path == data["path"]))
    return FileResponse(p, media_type="application/pdf", filename=paper.pdf_name if paper else "paper.pdf", content_disposition_type="inline")


@router.delete("/upload")
def remove_pdf(paperId: str | None = None, c: Caller = Depends(require_user)):
    paper = _own_paper(c, paperId)
    if paper.pdf_path:
        delete_pdf(paper.pdf_path)
    paper.pdf_path = paper.pdf_name = paper.pdf_size = None
    c.db.commit()
    return {"ok": True}
