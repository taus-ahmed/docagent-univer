"""Upload input handling: safe names, page selection, content checks, image normalisation, the streamed upload.

Moved verbatim from app/api/routes/extract.py (round 13); extract.py re-exports every name.
"""

import app.services.paths  # noqa: F401  (engine on sys.path)
from fastapi import HTTPException
from typing import Optional
from pathlib import Path
from fastapi import UploadFile
from log_safety import exc_brief
import io
import json
import re
from app.config import settings
import warnings
# --imports-end--


_IMAGE_EXTENSIONS = frozenset({
    ".jpg", ".jpeg", ".png", ".webp", ".tiff", ".tif", ".bmp",
    ".heic", ".heif", ".gif", ".avif",
})


_UPLOAD_IMAGE_FORMATS = {
    "PNG": ".png",
    "JPEG": ".jpg",
    "TIFF": ".tiff",
}


def _safe_upload_name(filename: str, canonical_suffix: str) -> str:
    """A single safe stored name whose suffix matches the file's content."""
    raw = str(filename or "")
    portable = raw.replace("\\", "/")
    if not raw or portable != Path(portable).name or portable in (".", ".."):
        raise HTTPException(status_code=400, detail="Unsafe upload filename.")
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", portable).strip("._-")
    stem = re.sub(r"[^A-Za-z0-9_-]", "_", Path(cleaned).stem).strip("_-")
    if not stem:
        stem = "document"
    return f"{stem[:100]}{canonical_suffix}"


def _unique_upload_name(filename: str, used_names: set[str]) -> str:
    """Return a case-insensitively unique stored name within one batch."""
    candidate = filename
    stem = Path(filename).stem
    suffix = Path(filename).suffix
    sequence = 2
    while candidate.casefold() in used_names:
        candidate = f"{stem}-{sequence}{suffix}"
        sequence += 1
    used_names.add(candidate.casefold())
    return candidate


def _page_list(parsed, filename, page_count, what):
    """One file's 1-based page list, checked: ints, positive, within the
    file, once each in the order given. None when it names EVERY page of the
    file (then it is no selection at all, and the output is the one every
    page gives)."""
    if not isinstance(parsed, list):
        raise HTTPException(
            status_code=400,
            detail=f"{what} must be a JSON array of integers.")
    if not parsed:
        raise HTTPException(
            status_code=400, detail=f"{what} cannot be empty.")
    if any(type(page) is not int for page in parsed):
        raise HTTPException(
            status_code=400,
            detail="Every selected page must be an integer.")
    if any(page <= 0 for page in parsed):
        raise HTTPException(
            status_code=400,
            detail="Every selected page must be a positive 1-based number.")
    normalized = list(dict.fromkeys(parsed))
    too_high = next((page for page in normalized if page > page_count), None)
    if too_high is not None:
        raise HTTPException(
            status_code=400,
            detail=(f"Selected page {too_high} is out of range for "
                    f"{filename}; the document has {page_count} page(s)."))
    if len(normalized) == page_count:
        return None                       # every page: no selection
    return normalized


def _parse_selected_pages(
    value: Optional[str], page_counts: list[tuple[str, int]],
) -> Optional[list]:
    """The batch's page choice, one entry per file in upload order, or None
    when every page of every file is wanted.

    Two forms of `selected_pages` (RUN T19):

      `[1, 2, 5]`                       one list, applied to EVERY file (the
                                        form older callers send)
      `[{"name": "a.pdf", "pages": [1, 2, 5]}, {"name": "b.pdf"}, null]`
                                        one entry per file, in upload order
                                        (matched by position; a `name`, when
                                        given, must be that file's name); an
                                        entry without `pages`, or null, means
                                        every page of that file

    The answer is `[pages or None, ...]`, one per file, FILE page numbers,
    checked against each file's own page count. A list naming every page of
    a file is None for that file.
    """
    if value is None or value == "":
        return None
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=400,
            detail="selected_pages must be a valid JSON array of integers.")
    if not isinstance(parsed, list):
        raise HTTPException(
            status_code=400,
            detail="selected_pages must be a JSON array of integers.")
    if not parsed:
        raise HTTPException(
            status_code=400, detail="selected_pages cannot be empty.")
    per_file = any(item is None or isinstance(item, (dict, list)) for item in parsed)
    if not per_file:
        # one list for every file
        out = [_page_list(parsed, filename, page_count, "selected_pages")
               for filename, page_count in page_counts]
        return out if any(p is not None for p in out) else None
    if len(parsed) != len(page_counts):
        raise HTTPException(
            status_code=400,
            detail=(f"selected_pages names {len(parsed)} file(s) but "
                    f"{len(page_counts)} were uploaded; give one entry per "
                    f"file, in upload order."))
    out = []
    for i, (item, (filename, page_count)) in enumerate(zip(parsed, page_counts)):
        if item is None:
            out.append(None)
            continue
        if isinstance(item, list):
            out.append(_page_list(item, filename, page_count, f"selected_pages[{i}]"))
            continue
        if not isinstance(item, dict):
            raise HTTPException(
                status_code=400,
                detail=(f"selected_pages[{i}] must be an object with \"pages\" "
                        f"(and optionally \"name\"), a list of pages, or null."))
        name = item.get("name")
        if name is not None and str(name) != str(filename):
            raise HTTPException(
                status_code=400,
                detail=(f"selected_pages[{i}] names \"{name}\" but the file in "
                        f"that position is \"{filename}\"; entries follow the "
                        f"upload order."))
        pages = item.get("pages")
        if pages is None:
            out.append(None)
            continue
        out.append(_page_list(pages, filename, page_count, f"selected_pages[{i}].pages"))
    return out if any(p is not None for p in out) else None


def pages_for_file(selected_pages, i: int):
    """The page list for the i-th file of a job's `selected_pages`, or None
    (every page). Takes the per-file form (`[pages or None, ...]`) and the
    one-list-for-all form a caller may still hand the worker."""
    if selected_pages is None:
        return None
    if all(isinstance(p, int) and not isinstance(p, bool) for p in selected_pages):
        return list(selected_pages)          # one list, every file
    entry = selected_pages[i] if 0 <= i < len(selected_pages) else None
    return list(entry) if isinstance(entry, (list, tuple)) else None


PAGE_CHOICE_MARK = "page_choice"


def page_choice_mark(names, page_counts, per_file):
    """RUN T19: what the job REMEMBERS of the user's page choice, kept on the
    job row (`ExtractionJob.set_mark`): one entry per file with a subset -
    `{"name", "pages": [...], "of": page count}`. Empty when every page of
    every file was wanted. A re-run reads it back (`page_choice_payload`)."""
    out = []
    for i, name in enumerate(names):
        pages = pages_for_file(per_file, i)
        if pages is None:
            continue
        count = next((n for f, n in page_counts if f == name), None)
        if count is None and i < len(page_counts):
            count = page_counts[i][1]
        out.append({"name": str(name), "pages": [int(p) for p in pages],
                    "of": int(count or 0)})
    return out


def page_choice_of(job) -> list:
    """The stored page choice of a job ([] when every page was read)."""
    try:
        m = job.marks().get(PAGE_CHOICE_MARK)
    except Exception:
        return []
    return [e for e in m if isinstance(e, dict) and isinstance(e.get("pages"), list)] \
        if isinstance(m, list) else []


def pages_chosen_for(job, name) -> Optional[list]:
    """The pages the job read of the file called `name`, or None (all)."""
    for e in page_choice_of(job):
        if str(e.get("name")) == str(name):
            return [int(p) for p in e["pages"]]
    return None


def page_choice_payload(job, names) -> Optional[str]:
    """The `selected_pages` form value that repeats a job's page choice for
    the files `names` (a re-run), or None when the job read every page."""
    choice = page_choice_of(job)
    if not choice:
        return None
    out = []
    for name in names:
        pages = pages_chosen_for(job, name)
        out.append({"name": str(name), "pages": pages} if pages is not None else None)
    return json.dumps(out) if any(e is not None for e in out) else None


def page_choice_text(choice: list) -> Optional[str]:
    """The job list's words for a page choice: "pages 1, 2, 5 of 6" for one
    file, "a.pdf: pages 1, 2, 5 of 6; b.pdf: pages 2 of 3" for several, None
    when every page was read."""
    if not choice:
        return None
    parts = []
    for e in choice:
        pages = ", ".join(str(int(p)) for p in e.get("pages") or [])
        of = int(e.get("of") or 0)
        words = f"pages {pages} of {of}" if of else f"pages {pages}"
        parts.append(words if len(choice) == 1 else f"{e.get('name')}: {words}")
    return "; ".join(parts)


def pages_not_selected_note(ed) -> Optional[str]:
    """The one line a download's Layout check carries for a record whose job
    left pages unticked, or None (every page read, or an older record)."""
    v = (ed or {}).get("validation") if isinstance(ed, dict) else None
    if not isinstance(v, dict):
        return None
    left = v.get("pages_not_selected")
    total = v.get("file_page_count")
    if not left or not total:
        return None
    try:
        from extractor import pages_not_selected_text
        return pages_not_selected_text(left, total)
    except Exception:
        return None


#: RUN T19 phase 3: the page picker shows a small picture of every page. A
#: PDF with more pages than this gets numbered ticks and no pictures (a
#: render of hundreds of pages would hold up the upload screen).
THUMBNAIL_MAX_PAGES = 60
THUMBNAIL_WIDTH_PX = 120


def page_thumbnails(content: bytes, kind: str, page_count: int) -> Optional[list]:
    """Small JPEG pictures of a PDF's pages, as data URLs in page order, for
    the extract page's picker; None when there are none to show (an image,
    a locked PDF, too many pages, or poppler not answering). Reads only the
    posted bytes; stores nothing. A page that failed to render is None in
    its place, so the picker still shows a tick for it."""
    if kind != "pdf" or page_count < 2 or page_count > THUMBNAIL_MAX_PAGES:
        return None
    import base64
    import tempfile
    try:
        import external_tools
    except Exception:
        return None
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(content)
            path = tmp.name
        try:
            images = external_tools.render(path, pages=page_count, dpi=20,
                                           size=(THUMBNAIL_WIDTH_PX, None), fmt="jpeg")
        finally:
            try:
                Path(path).unlink()
            except OSError:
                pass
    except Exception:
        return None
    out = []
    for im in images[:page_count]:
        try:
            buf = io.BytesIO()
            im.convert("RGB").save(buf, "JPEG", quality=60, optimize=True)
            out.append("data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii"))
        except Exception:
            out.append(None)
    while len(out) < page_count:
        out.append(None)
    return out if any(out) else None


#: RUN T21 phase 0: the page viewer asks the same route for LARGE pictures of
#: a few pages (the page on screen and its two neighbours). A requested width
#: is rounded UP to one of these, and capped at the last, so the cache holds a
#: handful of sizes per page and not one per window width.
VIEWER_WIDTHS_PX = (480, 800, 1200, 1600)
#: pages one viewer request may ask for (the page and its two neighbours)
VIEWER_MAX_PAGES_PER_CALL = 3
#: pictures kept in memory, across users; each is keyed by the firm, so one
#: firm's picture is never answered to another
VIEWER_CACHE_SIZE = 96

_viewer_cache: "dict[tuple, Optional[str]]" = {}
_viewer_cache_stats = {"hits": 0, "misses": 0}


def viewer_width(requested) -> int:
    """A requested width rounded UP to an allowed size, capped at 1600 px."""
    try:
        w = int(requested)
    except (TypeError, ValueError):
        w = VIEWER_WIDTHS_PX[0]
    for allowed in VIEWER_WIDTHS_PX:
        if w <= allowed:
            return allowed
    return VIEWER_WIDTHS_PX[-1]


def parse_viewer_pages(text, page_count: int) -> list:
    """`"3,4,5"` -> [3, 4, 5]: 1-based pages inside the file, at most
    VIEWER_MAX_PAGES_PER_CALL, in order; anything else is refused (400)."""
    try:
        pages = sorted({int(p) for p in str(text or "").replace(" ", "").split(",") if p})
    except ValueError:
        raise HTTPException(status_code=400, detail="pages must be page numbers, for example 3,4,5")
    if not pages or len(pages) > VIEWER_MAX_PAGES_PER_CALL:
        raise HTTPException(status_code=400,
                            detail=f"Ask for 1 to {VIEWER_MAX_PAGES_PER_CALL} pages at a time.")
    if pages[0] < 1 or pages[-1] > page_count:
        raise HTTPException(status_code=400, detail=f"Pages are numbered 1 to {page_count}.")
    return pages


def _render_one_page(content: bytes, page: int, width: int) -> Optional[str]:
    import base64
    import tempfile
    try:
        import external_tools
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(content)
            path = tmp.name
        try:
            images = external_tools.render(path, pages=1, dpi=72, first_page=page,
                                           last_page=page, size=(width, None), fmt="jpeg")
        finally:
            try:
                Path(path).unlink()
            except OSError:
                pass
        if not images:
            return None
        buf = io.BytesIO()
        images[0].convert("RGB").save(buf, "JPEG", quality=80, optimize=True)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return None


def viewer_pages(content: bytes, kind: str, page_count: int, pages: list,
                 width, firm: str) -> Optional[list]:
    """LARGE pictures of `pages` for the page viewer, as a list in file page
    order with None for every page not asked for (the same shape as
    page_thumbnails). Rendered locally (no model, no cost), cached per
    (firm, file digest, page, allowed width). A scan or photo upload (not a
    PDF) gets None: the browser shows the uploaded image itself."""
    if kind != "pdf":
        return None
    import hashlib
    w = viewer_width(width)                   # the cache dict's insertion order is the LRU order
    digest = hashlib.sha256(content).hexdigest()
    out: list = [None] * page_count
    for p in pages:
        key = (str(firm), digest, int(p), w)
        if key in _viewer_cache:
            _viewer_cache_stats["hits"] += 1
            url = _viewer_cache.pop(key)
            _viewer_cache[key] = url          # most recently used goes last
        else:
            _viewer_cache_stats["misses"] += 1
            url = _render_one_page(content, int(p), w)
            if url is not None:               # a failed render is tried again next time
                _viewer_cache[key] = url
                while len(_viewer_cache) > VIEWER_CACHE_SIZE:
                    _viewer_cache.pop(next(iter(_viewer_cache)))
        out[int(p) - 1] = url
    return out if any(out) else None


def _validate_upload_content(filename: str, content: bytes,
                             password: Optional[str] = None) -> tuple[str, str, int]:
    """Validate content before any job, storage write, or worker exists."""
    if not content:
        raise HTTPException(status_code=400, detail="File is empty.")

    if content.startswith(b"%PDF-"):
        from pypdf import PdfReader
        try:
            reader = PdfReader(io.BytesIO(content), strict=False)
            locked = False
            if reader.is_encrypted:
                try:
                    decrypted = reader.decrypt("")
                except Exception:
                    decrypted = 0
                if not decrypted:
                    # PASSWORD-PROTECTED (Part 1.7): accepted, never refused for
                    # the whole batch. The worker opens it with the password
                    # given for it, or fails THAT file by name ("password
                    # required" / "password incorrect"). The password is used
                    # here only in memory, to count the pages.
                    from pdf_password import page_count_or_none
                    locked = True
                    page_count = page_count_or_none(content, password) or 1
            if not locked:
                page_count = len(reader.pages)
                for page in reader.pages:
                    _ = page.mediabox
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(status_code=400,
                                detail="PDF is malformed or truncated.")
        if page_count > settings.MAX_PDF_PAGES:
            # Part 3.4: the refusal states the file's own count, the limit and
            # the setting that holds it — the user can split the file, the
            # operator knows what governs it.
            raise HTTPException(
                status_code=400,
                detail=(f"{Path(str(filename or 'This PDF')).name} has {page_count} "
                        f"pages; the maximum is {settings.MAX_PDF_PAGES} pages per PDF "
                        f"(MAX_PDF_PAGES). Split it into smaller files and upload "
                        f"those."))
        return _safe_upload_name(filename, ".pdf"), "pdf", page_count

    image_magic = (
        content.startswith(b"\x89PNG\r\n\x1a\n")
        or content.startswith(b"\xff\xd8\xff")
        or content.startswith((b"II*\x00", b"MM\x00*"))
    )
    if not image_magic:
        raise HTTPException(
            status_code=400,
            detail="File content type is not supported. Allowed: PDF, PNG, JPEG, TIFF.")

    from PIL import Image
    previous_limit = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = settings.MAX_IMAGE_PIXELS
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(content)) as image:
                image_format = image.format
                width, height = image.size
                if image_format not in _UPLOAD_IMAGE_FORMATS:
                    raise HTTPException(
                        status_code=400,
                        detail="File content type is not supported. Allowed: PDF, PNG, JPEG, TIFF.")
                if width * height > settings.MAX_IMAGE_PIXELS:
                    raise HTTPException(
                        status_code=400,
                        detail=(f"{Path(str(filename or 'This image')).name} is "
                                f"{width} x {height} = {width * height:,} pixels; the "
                                f"limit is {settings.MAX_IMAGE_PIXELS:,} pixels "
                                f"(MAX_IMAGE_PIXELS). Scan it at 300 dpi or less."))
                image.verify()
    except HTTPException:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        # Pillow refuses before the size check above; its message carries
        # the image's own pixel count ("Image size (N pixels) exceeds …").
        import re as _re
        m = _re.search(r"\((\d+) pixels\)", str(exc))
        size = f" is {int(m.group(1)):,} pixels;" if m else " exceeds"
        raise HTTPException(
            status_code=400,
            detail=(f"{Path(str(filename or 'This image')).name}{size} the "
                    f"limit is {settings.MAX_IMAGE_PIXELS:,} pixels (MAX_IMAGE_PIXELS). "
                    f"Scan it at 300 dpi or less."))
    except Exception:
        raise HTTPException(status_code=400,
                            detail="Image is malformed or truncated.")
    finally:
        Image.MAX_IMAGE_PIXELS = previous_limit

    return (_safe_upload_name(filename, _UPLOAD_IMAGE_FORMATS[image_format]),
            "image", 1)


def _is_image_file(file_path: Path) -> bool:
    return file_path.suffix.lower() in _IMAGE_EXTENSIONS


def _load_image_as_png_bytes(file_path: Path) -> bytes:
    """Load any supported image (including HEIC) as PNG bytes for vision LLM.
    Falls back to raw bytes if Pillow unavailable."""
    suffix = file_path.suffix.lower().lstrip(".")
    if suffix in {"heic", "heif"}:
        try:
            import pillow_heif
            pillow_heif.register_heif_opener()
        except ImportError:
            print("[IMAGE] pillow-heif not installed — run: pip install pillow-heif", flush=True)
    try:
        from PIL import Image
        import io as _io
        with Image.open(file_path) as img:
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGB")
            buf = _io.BytesIO()
            img.save(buf, format="PNG")
            return buf.getvalue()
    except Exception as exc:
        print(f"[IMAGE] Pillow failed ({exc_brief(exc)}), reading raw bytes", flush=True)
        return file_path.read_bytes()


class _IncomingUpload:
    """A file on its way into an extraction job: a name, and its bytes.

    ONE SOURCE OF FILES, TWO DOORS. The upload endpoint has a multipart
    `UploadFile`; the sample-document endpoint has a path on disk. Everything
    after the bytes - validation, the demo gate, the tenant, the template, the
    job row, storage, the worker thread - must be identical for both, or "the
    sample document goes through the same code path as an upload" is a claim
    rather than a fact. This is the only thing the two doors differ in.

    `read()` MAY BE CALLED MORE THAN ONCE AND GIVES THE SAME BYTES EVERY TIME.
    That is what lets the pipeline validate every file before it writes any of
    them while holding only ONE file's bytes at a time: the validation pass
    reads a file and lets it go, and the save pass reads it again. A list of
    every file's bytes would be simpler and would multiply peak memory by the
    batch size — 100 files is an allowed batch here, and 50MB an allowed file.
    """

    __slots__ = ("filename", "original_filename", "_upload", "_path", "_bytes")

    def __init__(self, filename, upload=None, path=None, content=None):
        self.filename = filename
        self.original_filename = filename
        self._upload = upload
        self._path = path
        self._bytes = content

    @classmethod
    def from_upload(cls, upload: UploadFile):
        return cls(upload.filename, upload=upload)

    @classmethod
    def from_path(cls, path, filename=None):
        path = Path(path)
        return cls(filename or path.name, path=path)

    async def read(self) -> bytes:
        if self._bytes is not None:
            return self._bytes
        if self._upload is not None:
            content = await self._upload.read()
            await self._upload.seek(0)
            return content
        return self._path.read_bytes()
