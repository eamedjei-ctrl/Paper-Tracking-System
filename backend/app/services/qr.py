"""QR codes and printable labels.

Each QR code contains the PUBLIC tracking link:  {PUBLIC_APP_URL}/track/{tracking number}
Scanning it with any phone camera opens the public tracking page (no login needed).

- qr_png():     just the QR code (PNG image)
- label_png():  a sticker image: QR code + tracking number + organization name + title
- labels_pdf(): one label per page (single) or a sheet of labels on A4 (batch), for printing
Confidential documents never print their title on a label (it says "Confidential" instead):
labels stick on paper that anyone in the corridor can read.
"""

import io

import qrcode
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from app.core.config import get_settings
from app.models.document import Document


def tracking_url(tracking_number: str) -> str:
    return f"{get_settings().public_app_url.rstrip('/')}/track/{tracking_number}"


def _qr_image(data: str, box_size: int = 10) -> Image.Image:
    # error_correction M = still scans if ~15% of the code is scratched or dirty
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=box_size, border=2)
    qr.add_data(data)
    qr.make(fit=True)
    return qr.make_image(fill_color="black", back_color="white").get_image().convert("RGB")


def _png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def qr_png(tracking_number: str) -> bytes:
    return _png(_qr_image(tracking_url(tracking_number)))


def label_title(doc: Document) -> str:
    return "Confidential" if doc.is_confidential else doc.title


def _shorten(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def label_png(doc: Document, organization_name: str) -> bytes:
    """A 900x400 px sticker: QR on the left, text on the right."""
    width, height = 900, 400
    img = Image.new("RGB", (width, height), "white")
    qr = _qr_image(tracking_url(doc.tracking_number), box_size=10).resize((360, 360))
    img.paste(qr, (20, 20))
    draw = ImageDraw.Draw(img)
    big, medium, small = (ImageFont.load_default(size=s) for s in (44, 30, 26))
    x = 400
    draw.text((x, 40), doc.tracking_number, fill="black", font=big)
    draw.text((x, 120), _shorten(organization_name, 28), fill="black", font=medium)
    draw.text((x, 180), _shorten(label_title(doc), 32), fill="black", font=small)
    draw.text((x, 320), "Scan to track", fill="gray", font=small)
    draw.rectangle((2, 2, width - 3, height - 3), outline="black", width=2)
    return _png(img)


LABEL_W, LABEL_H = 90 * mm, 40 * mm  # one sticker


def _draw_label(c: canvas.Canvas, x: float, y: float, doc: Document, organization_name: str) -> None:
    """Draw one label with its bottom-left corner at (x, y)."""
    c.rect(x, y, LABEL_W, LABEL_H)
    size = LABEL_H - 6 * mm
    qr = ImageReader(io.BytesIO(_png(_qr_image(tracking_url(doc.tracking_number)))))
    c.drawImage(qr, x + 3 * mm, y + 3 * mm, size, size)
    tx = x + size + 6 * mm
    c.setFont("Helvetica-Bold", 12)
    c.drawString(tx, y + LABEL_H - 10 * mm, doc.tracking_number)
    c.setFont("Helvetica", 9)
    c.drawString(tx, y + LABEL_H - 17 * mm, _shorten(organization_name, 30))
    c.drawString(tx, y + LABEL_H - 23 * mm, _shorten(label_title(doc), 30))
    c.setFont("Helvetica-Oblique", 7)
    c.drawString(tx, y + 5 * mm, "Scan to track")


def labels_pdf(docs: list[Document], organization_name: str, *, sheet: bool) -> bytes:
    """sheet=False: one label-sized page per document. sheet=True: 2 x 6 labels per A4 page."""
    buf = io.BytesIO()
    if not sheet:
        c = canvas.Canvas(buf, pagesize=(LABEL_W, LABEL_H))
        for doc in docs:
            _draw_label(c, 0, 0, doc, organization_name)
            c.showPage()
    else:
        c = canvas.Canvas(buf, pagesize=A4)
        page_w, page_h = A4
        cols, rows = 2, 6
        margin_x = (page_w - cols * LABEL_W) / 2
        margin_y = (page_h - rows * LABEL_H) / 2
        for i, doc in enumerate(docs):
            pos = i % (cols * rows)
            if i and pos == 0:
                c.showPage()
            col, row = pos % cols, pos // cols
            _draw_label(c, margin_x + col * LABEL_W, page_h - margin_y - (row + 1) * LABEL_H, doc, organization_name)
    c.setTitle("Document labels")
    c.save()
    return buf.getvalue()
