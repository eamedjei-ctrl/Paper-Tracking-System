"""Find out what a file REALLY is by looking at its first bytes ("magic bytes").

Why not trust the file name or the browser? Because both are chosen by the uploader:
anyone can rename virus.exe to report.pdf. The first bytes of a file are set by the program
that created it, so a real PDF always starts with "%PDF-", a PNG with "\\x89PNG", and so on.
An .exe starts with "MZ" and matches nothing below, so it is refused.

Allowed: PDF, JPEG, PNG, DOCX (Word).
"""

import io
import zipfile
from dataclasses import dataclass


@dataclass(frozen=True)
class FileType:
    extension: str  # what we save it as, e.g. ".pdf"
    mime_type: str  # what we tell browsers, e.g. "application/pdf"


PDF = FileType(".pdf", "application/pdf")
PNG = FileType(".png", "image/png")
JPEG = FileType(".jpg", "image/jpeg")
DOCX = FileType(".docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")


def detect_file_type(content: bytes) -> FileType | None:
    """Return the file type, or None if it isn't one we allow."""
    if content.startswith(b"%PDF-"):
        return PDF
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return PNG
    if content.startswith(b"\xff\xd8\xff"):
        return JPEG
    if content.startswith(b"PK\x03\x04"):
        # A .docx is a ZIP file. So are .xlsx, .apk, .jar... Only accept it if it contains
        # the part every Word document has: word/document.xml.
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as z:
                if "word/document.xml" in z.namelist():
                    return DOCX
        except zipfile.BadZipFile:
            return None
    return None
