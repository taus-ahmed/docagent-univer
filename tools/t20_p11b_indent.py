"""T20 P11b: print the label cells of the T15 L2 indent probe (debug)."""
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()
from tests.test_t12_as_printed import build  # noqa: E402
from tests.test_t15_l2_indent import _statement  # noqa: E402

items = _statement([60, 90, 120])
if len(sys.argv) > 1 and sys.argv[1] == "gutter":
    items = [("t", 60, 700, 10, "Heading", "B"), ("t", 90, 686, 10, "Item", "R"),
             ("t", 40, 672, 10, "12.50", "R"), ("t", 90, 672, 10, "Item two", "R"),
             ("t", 60, 658, 10, "Heading two", "B")]
import as_printed as AP  # noqa: E402

for _n in ("_one_column_figures", "_drop_empty_columns", "_fold_unsupported_columns",
           "_indent_columns"):
    def _wrap(*a, _f=getattr(AP, _n), _n=_n, **k):
        print("before", _n, [list(map(lambda x: round(x, 1), g)) for g in a[1]])
        r = _f(*a, **k)
        print("after ", _n, [list(map(lambda x: round(x, 1), g)) for g in a[1]], r)
        return r
    setattr(AP, _n, _wrap)
with tempfile.TemporaryDirectory() as d:
    _p, ld, cells = build(pathlib.Path(d), items)
    print("grid_x", ld["sheets"][0]["grid_x"])
    for c in cells:
        print(c["row"], c["col"], repr(c["text"]), c.get("indent"), c.get("align"),
              {k: c[k] for k in c if k in ("x0", "x1", "fold", "off")})
