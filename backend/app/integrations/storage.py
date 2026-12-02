"""File storage: where attachment files live.

WHY FILES ARE NOT STORED IN THE DATABASE
The database holds only facts ABOUT the file (name, size, type, who uploaded it, and its
"key" = its address in storage). The file itself goes to storage built for big files:
- databases get slow and backups get huge when they hold megabytes of PDFs and photos;
- S3 / R2 are cheap, practically unlimited, and can hand files straight to the browser.

Two backends, chosen with STORAGE_BACKEND in .env:
- LocalStorage ("local"): a folder on this computer (./uploads). Good for development.
- S3Storage ("s3"): Amazon S3 or Cloudflare R2 (R2 speaks the same language as S3).

Every backend does the same three things: upload(content, key), delete(key),
get_download_url(key, ...). The rest of the app never knows which one is used.

Download links are SIGNED and EXPIRE (5 minutes by default): the link itself proves you
were allowed to download, and a link copied into a chat stops working soon after.

Keys look like: {organization_id}/{document_id}/{random uuid}_{safe file name}
"""

import re
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Protocol

import jwt

from app.core.config import get_settings


def safe_filename(name: str, max_length: int = 100) -> str:
    """'../../My Report (final).PDF' -> 'My_Report_final_.PDF'. Only letters, digits, . _ -"""
    name = Path(name.replace("\\", "/")).name  # drop any folder part (no "../" tricks)
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._") or "file"
    return name[-max_length:]


def build_key(organization_id: uuid.UUID, document_id: uuid.UUID, filename: str) -> str:
    return f"{organization_id}/{document_id}/{uuid.uuid4().hex}_{safe_filename(filename)}"


class Storage(Protocol):
    def upload(self, content: bytes, key: str, mime_type: str) -> None: ...

    def delete(self, key: str) -> None: ...

    def get_download_url(self, key: str, *, filename: str, mime_type: str, expires_seconds: int, base_url: str) -> str:
        """A link that works for `expires_seconds`. base_url = this API's address (local only)."""
        ...


# ---------------- local folder ----------------

_FILE_TOKEN_TYPE = "file_download"


class LocalStorage:
    def __init__(self, root: str):
        self.root = Path(root).resolve()

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if self.root not in path.parents:  # never read/write outside the uploads folder
            raise ValueError("Invalid storage key")
        return path

    def upload(self, content: bytes, key: str, mime_type: str) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def get_download_url(self, key: str, *, filename: str, mime_type: str, expires_seconds: int, base_url: str) -> str:
        # A signed token (like the login tokens) holding the key; GET /api/v1/files/{token} serves it.
        claims = {
            "typ": _FILE_TOKEN_TYPE,
            "key": key,
            "name": filename,
            "mime": mime_type,
            "exp": datetime.now(UTC) + timedelta(seconds=expires_seconds),
        }
        token = jwt.encode(claims, get_settings().jwt_secret, algorithm="HS256")
        return f"{base_url.rstrip('/')}/api/v1/files/{token}"


def read_download_token(token: str) -> dict | None:
    """The claims of a valid, unexpired local download token, or None."""
    try:
        claims = jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
    return claims if claims.get("typ") == _FILE_TOKEN_TYPE else None


# ---------------- Amazon S3 / Cloudflare R2 ----------------


class S3Storage:
    def __init__(self, client, bucket: str):
        self.client = client  # a boto3 S3 client (tests pass a fake one)
        self.bucket = bucket

    @classmethod
    def from_settings(cls) -> "S3Storage":
        import boto3  # imported here so the app starts even if boto3 isn't needed

        s = get_settings()
        client = boto3.client(
            "s3",
            endpoint_url=s.s3_endpoint_url or None,
            aws_access_key_id=s.s3_access_key_id,
            aws_secret_access_key=s.s3_secret_access_key,
            region_name=s.s3_region,
        )
        return cls(client, s.s3_bucket)

    def upload(self, content: bytes, key: str, mime_type: str) -> None:
        self.client.put_object(Bucket=self.bucket, Key=key, Body=content, ContentType=mime_type)

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=key)

    def get_download_url(self, key: str, *, filename: str, mime_type: str, expires_seconds: int, base_url: str) -> str:
        # S3/R2 signs the link itself; the browser downloads straight from S3/R2.
        return self.client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": self.bucket,
                "Key": key,
                "ResponseContentDisposition": f'attachment; filename="{filename}"',
                "ResponseContentType": mime_type,
            },
            ExpiresIn=expires_seconds,
        )


_storage: Storage | None = None


def get_storage() -> Storage:
    """The storage chosen in .env (created once)."""
    global _storage
    if _storage is None:
        s = get_settings()
        _storage = S3Storage.from_settings() if s.storage_backend == "s3" else LocalStorage(s.upload_dir)
    return _storage
