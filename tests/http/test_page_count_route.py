"""POST /api/extract/page-count — the page-selection dialog's question.

Deleted in a 'cleanup' (6dceab5) while the extract page still called it: the
call 404ed, the page swallowed the error, and the "choose pages" dialog for a
multi-page PDF never appeared again. Found by the Part A7 browser test."""
import io


def _pdf(pages):
    from pypdf import PdfWriter
    w = PdfWriter()
    for _ in range(pages):
        w.add_blank_page(200, 200)
    b = io.BytesIO()
    w.write(b)
    return b.getvalue()


def test_page_count_answers_per_file(client, auth):
    r = client.post("/api/extract/page-count", headers=auth["acme2"],
                    files=[("files", ("a.pdf", _pdf(3), "application/pdf")),
                           ("files", ("b.pdf", _pdf(1), "application/pdf"))])
    assert r.status_code == 200, r.text
    assert [x["page_count"] for x in r.json()] == [3, 1]


def test_page_count_answers_no_thumbnails_unless_asked(client, auth):
    r = client.post("/api/extract/page-count", headers=auth["acme2"],
                    files=[("files", ("a.pdf", _pdf(3), "application/pdf"))])
    assert r.status_code == 200, r.text
    assert "thumbnails" not in r.json()[0]


def test_page_count_thumbnails_one_picture_per_page(client, auth):
    """RUN T19 phase 3: the picker's pictures. One data URL per page in page
    order (or null for the whole file when nothing can be drawn - the answer
    still carries the count, so the picker shows numbered ticks)."""
    r = client.post("/api/extract/page-count", headers=auth["acme2"], data={"thumbnails": "true"},
                    files=[("files", ("a.pdf", _pdf(3), "application/pdf")),
                           ("files", ("b.pdf", _pdf(1), "application/pdf"))])
    assert r.status_code == 200, r.text
    a, b = r.json()
    assert a["page_count"] == 3 and b["page_count"] == 1
    assert b["thumbnails"] is None                   # one page: nothing to choose
    if a["thumbnails"] is not None:                  # poppler present
        assert len(a["thumbnails"]) == 3
        assert all(t.startswith("data:image/jpeg;base64,") for t in a["thumbnails"])


def test_thumbnails_helper_refuses_images_and_long_files():
    from app.services.uploads import THUMBNAIL_MAX_PAGES, page_thumbnails
    assert page_thumbnails(b"\x89PNG", "image", 1) is None
    assert page_thumbnails(_pdf(1), "pdf", 1) is None
    assert page_thumbnails(_pdf(2), "pdf", THUMBNAIL_MAX_PAGES + 1) is None


def test_page_count_needs_a_signed_in_user(client):
    r = client.post("/api/extract/page-count",
                    files=[("files", ("a.pdf", _pdf(1), "application/pdf"))])
    assert r.status_code in (401, 403)          # no token: refused
