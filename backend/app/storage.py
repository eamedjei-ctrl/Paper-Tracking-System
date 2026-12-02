"""PDF files on disk, under UPLOAD_DIR/<user_id>/<paper_id>.pdf.

Files are never served by path. GET /api/upload hands out a link with a signed token that expires
in 5 minutes, and /api/files/{token} checks it before sending the file.
"""
from pathlib import Path

from .config import get_settings


def pdf_path(user_id: str, paper_id: str) -> str:
    return f"{user_id}/{paper_id}.pdf"


def full_path(rel: str) -> Path:
    root = get_settings().upload_dir.resolve()
    p = (root / rel).resolve()
    if root not in p.parents:  # never step outside the upload folder
        raise ValueError("bad path")
    return p


def save_pdf(rel: str, content: bytes) -> None:
    p = full_path(rel)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(content)


def delete_pdf(rel: str) -> None:
    try:
        full_path(rel).unlink(missing_ok=True)
    except ValueError:
        pass


def delete_user_files(user_id: str) -> None:
    folder = get_settings().upload_dir / user_id
    if folder.is_dir():
        for f in folder.iterdir():
            f.unlink(missing_ok=True)
        folder.rmdir()
