"""Storage backends (S3 with a fake client: no network) and QR codes / labels."""

import io

from PIL import Image

from app.core.filetypes import DOCX, JPEG, PDF, PNG, detect_file_type
from app.integrations.storage import LocalStorage, S3Storage, build_key, safe_filename
from app.services import qr
from tests.factories import DOCS, add_user, create_document, signup


class FakeS3Client:
    """Records what S3Storage asks boto3 to do."""

    def __init__(self):
        self.calls = []

    def put_object(self, **kw):
        self.calls.append(("put_object", kw))

    def delete_object(self, **kw):
        self.calls.append(("delete_object", kw))

    def generate_presigned_url(self, op, Params, ExpiresIn):  # noqa: N803 (boto3's names)
        self.calls.append(("presign", op, Params, ExpiresIn))
        return f"https://r2.example.com/{Params['Key']}?X-Amz-Expires={ExpiresIn}&X-Amz-Signature=abc"


def test_s3_storage_uses_boto3_correctly():
    fake = FakeS3Client()
    s3 = S3Storage(fake, "my-bucket")
    s3.upload(b"%PDF-1", "org/doc/x_scan.pdf", "application/pdf")
    url = s3.get_download_url(
        "org/doc/x_scan.pdf", filename="scan.pdf", mime_type="application/pdf", expires_seconds=300, base_url="ignored"
    )
    s3.delete("org/doc/x_scan.pdf")
    assert fake.calls[0] == (
        "put_object",
        {"Bucket": "my-bucket", "Key": "org/doc/x_scan.pdf", "Body": b"%PDF-1", "ContentType": "application/pdf"},
    )
    op, name, params, expires = fake.calls[1]
    assert (name, expires, params["Bucket"]) == ("get_object", 300, "my-bucket")
    assert params["ResponseContentDisposition"] == 'attachment; filename="scan.pdf"'
    assert url.startswith("https://r2.example.com/org/doc/x_scan.pdf")
    assert fake.calls[2] == ("delete_object", {"Bucket": "my-bucket", "Key": "org/doc/x_scan.pdf"})


def test_local_storage_refuses_paths_outside_its_folder(tmp_path):
    store = LocalStorage(str(tmp_path))
    store.upload(b"x", "a/b/c.pdf", "application/pdf")
    assert store.read("a/b/c.pdf") == b"x"
    for bad in ("../outside.pdf", "/etc/passwd"):
        try:
            store.upload(b"x", bad, "application/pdf")
            raise AssertionError("should have refused")
        except ValueError:
            pass


def test_keys_and_safe_names():
    key = build_key("ORG", "DOC", "My file.pdf")
    org, doc, rest = key.split("/")
    assert (org, doc) == ("ORG", "DOC") and rest.endswith("_My_file.pdf") and len(rest.split("_", 1)[0]) == 32
    assert safe_filename("..\\..\\windows\\evil.docx") == "evil.docx"
    assert safe_filename("....") == "file"


def test_magic_bytes():
    assert detect_file_type(b"%PDF-1.7 ...") == PDF
    assert detect_file_type(b"\x89PNG\r\n\x1a\n...") == PNG
    assert detect_file_type(b"\xff\xd8\xff\xdb...") == JPEG
    assert detect_file_type(b"MZ\x90\x00") is None  # .exe
    assert detect_file_type(b"PK\x03\x04 broken zip") is None
    buf = io.BytesIO()
    import zipfile

    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", "<w/>")
    assert detect_file_type(buf.getvalue()) == DOCX


# ---------- QR codes ----------


def test_qr_png_encodes_the_public_tracking_url(client):
    owner = signup(client)
    doc = create_document(client, owner["headers"])
    r = client.get(f"{DOCS}/{doc['id']}/qr", headers=owner["headers"])
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    expected_url = f"https://track.example.com/track/{doc['tracking_number']}"
    assert qr.tracking_url(doc["tracking_number"]) == expected_url
    # Same input -> same QR: regenerating from the expected URL gives identical pixels.
    served = Image.open(io.BytesIO(r.content)).convert("RGB")
    expected = Image.open(io.BytesIO(qr.qr_png(doc["tracking_number"]))).convert("RGB")
    assert served.tobytes() == expected.tobytes()
    other = qr._qr_image("https://track.example.com/track/WRONG-2026-0001")
    assert other.tobytes() != served.tobytes()


def test_label_png_and_pdfs(client):
    owner = signup(client)
    h = owner["headers"]
    d1 = create_document(client, h, "First")
    d2 = create_document(client, h, "Second", is_confidential=True)
    r = client.get(f"{DOCS}/{d1['id']}/qr", params={"label": "true"}, headers=h)
    assert r.status_code == 200 and Image.open(io.BytesIO(r.content)).size == (900, 400)

    r = client.get(f"{DOCS}/{d1['id']}/qr/label.pdf", headers=h)
    assert r.status_code == 200 and r.content.startswith(b"%PDF-") and r.headers["content-type"] == "application/pdf"

    many = [d1["id"], d2["id"]] * 7  # 14 ids (duplicates dropped -> 2 labels)
    r = client.post(f"{DOCS}/qr/batch", json={"document_ids": many}, headers=h)
    assert r.status_code == 200 and r.content.startswith(b"%PDF-")
    assert client.post(f"{DOCS}/qr/batch", json={"document_ids": []}, headers=h).status_code == 422


def test_confidential_label_hides_title():
    class Doc:
        is_confidential = True
        title = "Salary review"

    assert qr.label_title(Doc()) == "Confidential"


def test_qr_respects_visibility_and_tenancy(client):
    owner = signup(client)
    staff = add_user(client, owner["headers"], "staff")
    outsider = add_user(client, owner["headers"], "staff")
    secret = create_document(client, staff["headers"], "Secret", is_confidential=True)
    oh = outsider["headers"]
    assert client.get(f"{DOCS}/{secret['id']}/qr", headers=oh).status_code == 404
    assert client.get(f"{DOCS}/{secret['id']}/qr/label.pdf", headers=oh).status_code == 404
    assert client.post(f"{DOCS}/qr/batch", json={"document_ids": [secret["id"]]}, headers=oh).status_code == 404
    other_org = signup(client)
    oo = other_org["headers"]
    assert client.get(f"{DOCS}/{secret['id']}/qr", headers=oo).status_code == 404
    assert client.post(f"{DOCS}/qr/batch", json={"document_ids": [secret["id"]]}, headers=oo).status_code == 404
