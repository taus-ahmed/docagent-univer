"""RUN T16, phase 8: a backspace typed into a pattern in place of `\b` makes the pattern never match."""
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"


def test_no_control_character_hides_in_the_source():
    bad = [str(f) for d in ("app", "engine") for f in (BACKEND / d).rglob("*.py")
           if any(ord(ch) < 32 and ch not in "\t\r\n\f" for ch in f.read_text(encoding="utf-8", errors="replace"))]
    assert not bad


def test_an_ocr_typeface_is_fixed_width():
    import sys
    sys.path.insert(0, str(BACKEND / "engine"))
    import as_printed
    assert as_printed.font_family([{"text": "1", "font": "OCR-B"}]) == "mono"
