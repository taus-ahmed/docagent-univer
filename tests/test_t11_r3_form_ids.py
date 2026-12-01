"""RUN T11 R3: a box holding only printed text in lines of different print
(a form's id stack) is that many texts, one cell each; lines in one print
(a wrapped box name) stay one text. Synthetic words, not from the corpus."""
from __future__ import annotations

from tests.harness import bootstrap as bs

bs.bootstrap()


def _w(t, x0, baseline, size, bold=False):
    return {"id": f"w{x0}-{baseline}", "text": t, "x0": x0, "x1": x0 + 4 * len(t),
            "top": baseline - size, "bottom": baseline, "baseline": baseline,
            "size": size, "bold": bold}


def _texts(parts):
    import form_boxes as FB
    return [FB.label_text(p) for p in parts]


def test_an_id_stack_in_three_prints_is_three_texts():
    import structure_engine as S
    ws = [_w("OMB", 400, 60, 7.0), _w("No.", 416, 60, 7.0), _w("1545-0116", 432, 60, 7.0),
          _w("Form", 400, 76, 10.0, True), _w("1099-NEC", 424, 76, 10.0, True),
          _w("(Rev.", 400, 90, 8.0), _w("April", 424, 90, 8.0), _w("2025)", 446, 90, 8.0)]
    assert _texts(S._label_style_parts(ws)) == ["OMB No. 1545-0116", "Form 1099-NEC",
                                                 "(Rev. April 2025)"]


def test_a_wrapped_box_name_in_one_print_stays_one_text():
    import structure_engine as S
    ws = [_w("Employer's", 40, 60, 7.0), _w("name,", 84, 60, 7.0),
          _w("address", 40, 69, 7.0), _w("and", 72, 69, 7.0), _w("ZIP", 88, 69, 7.0)]
    assert _texts(S._label_style_parts(ws)) == ["Employer's name, address and ZIP"]


def test_bold_over_regular_at_one_size_is_two_texts():
    import structure_engine as S
    ws = [_w("Statement", 40, 60, 9.0, True), _w("Copy", 40, 72, 9.0)]
    assert _texts(S._label_style_parts(ws)) == ["Statement", "Copy"]


def test_a_box_with_a_value_keeps_its_label_whole():
    """The split is for boxes that print text only: a box with a value
    keeps its label as one cell (its lines are the value's name)."""
    import inspect
    import structure_engine as S
    src = inspect.getsource(S._place_form)
    assert "_label_style_parts(labs) if labs and not vals" in src
