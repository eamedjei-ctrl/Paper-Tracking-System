"""Attachments: file-type check by content, size limit, permissions, signed downloads, audit,
storage accounting, confidentiality and tenant isolation."""

import io
import uuid
import zipfile

from sqlalchemy import select

from app.models.audit_log import AuditLog
from app.models.organization import Organization
from tests.factories import DOCS, add_user, change_status, create_document, me, signup

PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 50
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 50
EXE = b"MZ\x90\x00\x03\x00\x00\x00" + b"\x00" * 100  # a Windows program


def _zip(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


DOCX = _zip({"[Content_Types].xml": b"<x/>", "word/document.xml": b"<w:document/>"})
XLSX = _zip({"[Content_Types].xml": b"<x/>", "xl/workbook.xml": b"<workbook/>"})


def _upload(client, headers, doc_id, content: bytes, name: str = "file.pdf"):
    return client.post(f"{DOCS}/{doc_id}/attachments", files={"file": (name, content)}, headers=headers)


def test_upload_each_allowed_type_and_list(client):
    owner = signup(client)
    h = owner["headers"]
    doc = create_document(client, h)
    for content, name, mime, ext in [
        (PDF, "scan.pdf", "application/pdf", ".pdf"),
        (PNG, "photo.png", "image/png", ".png"),
        (JPG, "photo.jpeg", "image/jpeg", ".jpg"),
        (DOCX, "letter.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", ".docx"),
    ]:
        r = _upload(client, h, doc["id"], content, name)
        assert r.status_code == 201, r.text
        assert r.json()["mime_type"] == mime and r.json()["file_name"].endswith(ext)
        assert r.json()["size_bytes"] == len(content)
    assert len(client.get(f"{DOCS}/{doc['id']}/attachments", headers=h).json()) == 4


def test_exe_renamed_to_pdf_is_rejected(client):
    owner = signup(client)
    doc = create_document(client, owner["headers"])
    for content in (EXE, XLSX, b"just text pretending", b""):
        r = _upload(client, owner["headers"], doc["id"], content, "invoice.pdf")
        assert r.status_code == 400
        assert r.json()["error"]["code"] in ("file_type_not_allowed", "empty_file")


def test_file_name_is_cleaned_and_extension_follows_content(client):
    owner = signup(client)
    doc = create_document(client, owner["headers"])
    r = _upload(client, owner["headers"], doc["id"], PNG, "../../etc/My Photo (1).pdf")
    assert r.json()["file_name"] == "My_Photo_1_.png"


def test_too_large_is_413(client):
    owner = signup(client)
    doc = create_document(client, owner["headers"])
    big = PDF + b"0" * (1024 * 1024)  # just over the 1 MB test limit
    r = _upload(client, owner["headers"], doc["id"], big)
    assert r.status_code == 413 and r.json()["error"]["code"] == "file_too_large"


def test_who_may_upload_and_archived(client):
    owner = signup(client)
    h = owner["headers"]
    staff = add_user(client, h, "staff")
    viewer = add_user(client, h, "viewer")
    doc = create_document(client, staff["headers"])  # staff = creator + holder
    assert _upload(client, staff["headers"], doc["id"], PDF).status_code == 201
    assert _upload(client, h, doc["id"], PDF).status_code == 201  # owner/admin
    other = add_user(client, h, "staff")
    assert _upload(client, other["headers"], doc["id"], PDF).status_code == 403
    assert _upload(client, viewer["headers"], doc["id"], PDF).status_code == 404  # viewer w/o dept can't see it
    for s in ("in_review", "approved", "archived"):
        change_status(client, staff["headers"], doc["id"], s)
    r = _upload(client, staff["headers"], doc["id"], PDF)
    assert r.status_code == 409 and r.json()["error"]["code"] == "document_archived"


def test_signed_download_link_works_and_expires(client, monkeypatch):
    owner = signup(client)
    doc = create_document(client, owner["headers"])
    att = _upload(client, owner["headers"], doc["id"], PDF, "scan.pdf").json()
    link = client.get(f"/api/v1/attachments/{att['id']}/download", headers=owner["headers"]).json()
    assert link["expires_in"] == 300 and "/api/v1/files/" in link["url"]
    r = client.get(link["url"].replace("http://testserver", ""))  # no login needed: the link is the permission
    assert r.status_code == 200 and r.content == PDF
    assert r.headers["content-type"] == "application/pdf"
    assert 'filename="scan.pdf"' in r.headers["content-disposition"]
    assert client.get("/api/v1/files/not-a-real-token").status_code == 404

    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "download_url_seconds", -1)  # already expired
    link = client.get(f"/api/v1/attachments/{att['id']}/download", headers=owner["headers"]).json()
    assert client.get(link["url"].replace("http://testserver", "")).status_code == 404


def test_delete_rules_storage_count_and_audit(client, db):
    owner = signup(client)
    h = owner["headers"]
    staff = add_user(client, h, "staff")
    doc = create_document(client, staff["headers"])
    a1 = _upload(client, staff["headers"], doc["id"], PDF).json()
    a2 = _upload(client, staff["headers"], doc["id"], PNG).json()
    org_id = uuid.UUID(me(client, h)["organization_id"])
    assert db.get(Organization, org_id).storage_bytes_used == len(PDF) + len(PNG)

    other = add_user(client, h, "staff")
    client.post(f"{DOCS}/{doc['id']}/transfer", json={"to_user_id": other["id"]}, headers=staff["headers"])
    assert client.delete(f"/api/v1/attachments/{a1['id']}", headers=other["headers"]).status_code == 403
    assert client.delete(f"/api/v1/attachments/{a1['id']}", headers=staff["headers"]).status_code == 204
    assert client.delete(f"/api/v1/attachments/{a2['id']}", headers=h).status_code == 204  # admin
    assert client.get(f"/api/v1/attachments/{a1['id']}/download", headers=h).status_code == 404
    assert client.get(f"{DOCS}/{doc['id']}/attachments", headers=h).json() == []
    db.expire_all()
    assert db.get(Organization, org_id).storage_bytes_used == 0

    actions = db.scalars(select(AuditLog.action).where(AuditLog.action.like("attachment.%"))).all()
    assert sorted(actions) == ["attachment.deleted"] * 2 + ["attachment.uploaded"] * 2


def test_download_is_audited(client, db):
    owner = signup(client)
    doc = create_document(client, owner["headers"])
    att = _upload(client, owner["headers"], doc["id"], PDF).json()
    client.get(f"/api/v1/attachments/{att['id']}/download", headers=owner["headers"])
    trail = client.get(f"{DOCS}/{doc['id']}/audit", headers=owner["headers"]).json()["items"]
    assert [e["action"] for e in trail][-2:] == ["attachment.uploaded", "attachment.downloaded"]


def test_confidential_attachments_are_hidden(client):
    owner = signup(client)
    staff = add_user(client, owner["headers"], "staff")
    outsider = add_user(client, owner["headers"], "staff")
    doc = create_document(client, staff["headers"], "Secret", is_confidential=True)
    att = _upload(client, staff["headers"], doc["id"], PDF).json()
    oh = outsider["headers"]
    assert client.get(f"{DOCS}/{doc['id']}/attachments", headers=oh).status_code == 404
    assert client.get(f"/api/v1/attachments/{att['id']}/download", headers=oh).status_code == 404
    assert client.delete(f"/api/v1/attachments/{att['id']}", headers=oh).status_code == 404
    assert client.get(f"/api/v1/attachments/{att['id']}/download", headers=owner["headers"]).status_code == 200


def test_tenant_isolation(client):
    a = signup(client)
    b = signup(client)
    b_doc = create_document(client, b["headers"])
    b_att = _upload(client, b["headers"], b_doc["id"], PDF).json()
    ah = a["headers"]
    assert _upload(client, ah, b_doc["id"], PDF).status_code == 404
    assert client.get(f"{DOCS}/{b_doc['id']}/attachments", headers=ah).status_code == 404
    assert client.get(f"/api/v1/attachments/{b_att['id']}/download", headers=ah).status_code == 404
    assert client.delete(f"/api/v1/attachments/{b_att['id']}", headers=ah).status_code == 404
    assert len(client.get(f"{DOCS}/{b_doc['id']}/attachments", headers=b["headers"]).json()) == 1


def test_has_attachments_filter(client):
    owner = signup(client)
    h = owner["headers"]
    with_file = create_document(client, h, "With file")
    create_document(client, h, "Without file")
    _upload(client, h, with_file["id"], PDF)
    titles = lambda v: {d["title"] for d in client.get(DOCS, params={"has_attachments": v}, headers=h).json()["items"]}  # noqa: E731
    assert titles("true") == {"With file"} and titles("false") == {"Without file"}
