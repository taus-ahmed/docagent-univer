"""Read a PDF with the text it hides still in it (RUN T21, owner decision N2).

Since N2 the reader leaves out text a page holds but does not show. The real
files that carry shredded or overprinted text carry it in exactly such hidden
text, and two recorded model answers were recorded with it in the prompt. The
tests of those mechanisms, and the replay of those recordings, read the file
the way it was read then; what the reader does today is asserted in
tests/test_t21_n2_model_reads_shown_text.py."""
from __future__ import annotations

import contextlib


@contextlib.contextmanager
def every_glyph_read():
    import hidden_text
    was = hidden_text.hidden_chars
    hidden_text.hidden_chars = lambda page: {}
    try:
        yield
    finally:
        hidden_text.hidden_chars = was
