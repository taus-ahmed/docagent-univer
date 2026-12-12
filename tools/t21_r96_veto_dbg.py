r"""RUN T21 7B (run 96, one-off): the invented page of
tests/test_t21_7b_panel_veto.py - which variant gives a gap band."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend" / "engine"), str(ROOT / "tests")]
import structure_engine as S  # noqa: E402
import printed_rows as PR  # noqa: E402
import test_t21_7b_panel_veto as T  # noqa: E402

S.GAP_FIGURE_OWN_LINE = True
p = T._page()
print("with mark", len(S._gap_bands(p)))
p2 = T._page()
p2["words"] = [w for w in p2["words"] if w["id"] != "mark"]
print("no mark", len(S._gap_bands(p2)))
print("drop 0", len(S._gap_bands(T._page(marker_drop=0.0))))
S.GAP_FIGURE_OWN_LINE = False
print("drop 0 switch off", len(S._gap_bands(T._page(marker_drop=0.0))))
S.GAP_FIGURE_OWN_LINE = True
p3 = T._page()
p3["words"] = [w for w in p3["words"] if not (w["x0"] >= 330 and w["top"] < 100)]
print("mark, no right text level", len(S._gap_bands(p3)))
ws = {w["id"]: w for w in p["words"]}
print("same_line alpha/mark", PR.same_line(ws["w0"], ws["mark"]), PR.same_line(ws["mark"], ws["w0"]))
