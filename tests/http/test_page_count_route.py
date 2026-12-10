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


def test_viewer_width_is_rounded_up_to_an_allowed_size_and_capped():
    """RUN T21 phase 0: the viewer's size parameter."""
    from app.services.uploads import VIEWER_WIDTHS_PX, viewer_width
    assert viewer_width(1) == 480
    assert viewer_width(480) == 480
    assert viewer_width(481) == 800
    assert viewer_width(1599) == 1600
    assert viewer_width(5000) == 1600                # capped
    assert viewer_width("x") == 480
    assert max(VIEWER_WIDTHS_PX) == 1600


def test_viewer_pages_refuses_bad_page_lists():
    import pytest
    from fastapi import HTTPException
    from app.services.uploads import parse_viewer_pages
    assert parse_viewer_pages("3, 2,4", 6) == [2, 3, 4]
    for bad in ("", "0", "7", "a", "1,2,3,4"):
        with pytest.raises(HTTPException):
            parse_viewer_pages(bad, 6)


def test_viewer_cache_hit_and_firm_key(monkeypatch):
    """A second ask for the same page at the same allowed size is a cache hit
    and renders nothing; another firm asking for the same bytes is a miss."""
    from app.services import uploads
    monkeypatch.setattr(uploads, "_viewer_cache", {})
    calls = []
    monkeypatch.setattr(uploads, "_render_one_page",
                        lambda c, p, w: calls.append((p, w)) or f"data:image/jpeg;base64,{p}-{w}")
    pdf = _pdf(4)
    a = uploads.viewer_pages(pdf, "pdf", 4, [2, 3], 900, "firm_a")
    assert a == [None, "data:image/jpeg;base64,2-1200", "data:image/jpeg;base64,3-1200", None]
    hits = uploads._viewer_cache_stats["hits"]
    again = uploads.viewer_pages(pdf, "pdf", 4, [2, 3], 1100, "firm_a")   # same allowed size
    assert again == a and calls == [(2, 1200), (3, 1200)]
    assert uploads._viewer_cache_stats["hits"] == hits + 2
    uploads.viewer_pages(pdf, "pdf", 4, [2], 1100, "firm_b")
    assert calls[-1] == (2, 1200) and len(calls) == 3                     # never shared across firms
    assert uploads.viewer_pages(b"\x89PNG", "image", 1, [1], 800, "firm_a") is None


def test_page_count_viewer_route(client, auth):
    r = client.post("/api/extract/page-count", headers=auth["acme2"],
                    data={"width": "2000", "pages": "2,3"},
                    files=[("files", ("a.pdf", _pdf(3), "application/pdf"))])
    assert r.status_code == 200, r.text
    t = r.json()[0]["thumbnails"]
    if t is not None:                                # poppler present
        assert t[0] is None and t[1].startswith("data:image/jpeg;base64,")
    r = client.post("/api/extract/page-count", headers=auth["acme2"],
                    data={"width": "800", "pages": "9"},
                    files=[("files", ("a.pdf", _pdf(3), "application/pdf"))])
    assert r.status_code == 400
    r = client.post("/api/extract/page-count", headers=auth["acme2"], data={"width": "800", "pages": "1"},
                    files=[("files", ("a.pdf", _pdf(3), "application/pdf")),
                           ("files", ("b.pdf", _pdf(3), "application/pdf"))])
    assert r.status_code == 400                      # one file at a time


def test_page_count_needs_a_signed_in_user(client):
    r = client.post("/api/extract/page-count",
                    files=[("files", ("a.pdf", _pdf(1), "application/pdf"))])
    assert r.status_code in (401, 403)          # no token: refused
