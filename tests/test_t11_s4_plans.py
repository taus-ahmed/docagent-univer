"""RUN T11 S4: a page whose geometry plan validates is not asked for a model
plan; a page whose geometry plan does not validate still is. Synthetic
pages, a stub ask; no network."""
from __future__ import annotations

import contextlib
import io

from tests.harness import bootstrap as bs

bs.bootstrap()

from tests.run_q_support import make_pdf  # noqa: E402


def _perc(tmp_path):
    import perception as P
    rows = [(72, 700, "Statement of account"), (72, 680, "Date Description Amount")]
    rows += [(72, 660 - 14 * k, f"07/0{k + 1}/2026 Item {k} {10 + k}.00") for k in range(5)]
    path = make_pdf(tmp_path / "s.pdf", [rows])
    with contextlib.redirect_stdout(io.StringIO()):
        return P.read_document(path)


def test_a_page_whose_geometry_plan_validates_is_not_asked(tmp_path, monkeypatch):
    import structure_engine as S
    import structure_geometry as G
    perc = _perc(tmp_path)
    page = perc["pages"][0]
    assert not S.validate(G.fallback_plan(page), page)      # the premise
    asked = []
    S.make_plans(perc, lambda pg: (lambda prompt, ids: asked.append(pg["page"])), "sha", "m")
    assert asked == []
    e = perc["plans"]["1"]
    assert e["source"] == "fallback" and e["skipped"] == "geometry plan validates"
    assert S.stored_plans(perc) == {}                        # never read as a model plan


def test_a_page_whose_geometry_plan_does_not_validate_is_asked(tmp_path, monkeypatch):
    import structure_engine as S
    perc = _perc(tmp_path)
    monkeypatch.setattr(S, "validate", lambda plan, page, prop=None: ["an error"])
    asked = []

    def ask_page(pg):
        def ask(prompt, ids):
            asked.append(pg["page"])
            return None, None
        return ask
    with contextlib.redirect_stdout(io.StringIO()):
        S.make_plans(perc, ask_page, "sha", "m")
    assert asked and set(asked) == {1}


def test_the_switch_turns_the_skip_off(tmp_path, monkeypatch):
    import structure_engine as S
    perc = _perc(tmp_path)
    monkeypatch.setattr(S, "PLANS_SKIP_VALID_GEOMETRY", False)
    asked = []

    def ask_page(pg):
        def ask(prompt, ids):
            asked.append(pg["page"])
            return None, None
        return ask
    with contextlib.redirect_stdout(io.StringIO()):
        S.make_plans(perc, ask_page, "sha", "m")
    assert asked
