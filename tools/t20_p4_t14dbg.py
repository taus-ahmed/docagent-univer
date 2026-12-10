"""RUN T20 P4: widths and fonts of the T14 D1 synthetic page, with the
printed size (pt) on and off. python tools/t20_p4_t14dbg.py"""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests import test_t14_d1_density as T  # noqa: E402
import organized_layout as OL  # noqa: E402

for mode in ("pt on", "pt off"):
    if mode == "pt off":
        OL.printed_pt = lambda s: None
    with tempfile.TemporaryDirectory() as d:
        ws, _v = T._sheet(Path(d), T._wrapped_label_page())
        print(mode, {k: round(x.width, 1) for k, x in ws.column_dimensions.items()},
              {k: x.height for k, x in ws.row_dimensions.items()})
        for r in ws.iter_rows():
            for c in r:
                if c.value is not None:
                    print("   ", c.coordinate, c.font.sz, c.font.b, c.alignment.wrap_text, str(c.value)[:40])
