"""RUN T20 P2 (resumed): run given tests with this run's As Printed changes
switched off in-process, to tell a pre-existing failure from a new one
without swapping files. T20_OFF=guard,indent (default both)."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend"), str(ROOT / "backend" / "engine")]

import pytest  # noqa: E402

_args = [a for a in sys.argv[1:] if not a.startswith("--off=")]
_off = [a[6:] for a in sys.argv[1:] if a.startswith("--off=")]
OFF = set((_off[0] if _off else os.environ.get("T20_OFF") or "guard,indent").split(","))
sys.argv[1:] = _args


class Off:
    def pytest_configure(self, config):
        import as_printed as AP
        import column_fold as CF
        orig, ind = CF.fold_columns, AP._indent_columns
        if "guard" in OFF:
            CF.fold_columns = lambda cells, ncols, on_merge=None, **kw: orig(
                cells, ncols, on_merge, **dict(kw, apart=None))
        if "indent" in OFF:
            AP._indent_columns = lambda oc, g, dp, body, folded=None: ind(oc, g, dp, body, None)


sys.exit(pytest.main(sys.argv[1:] + ["-q", "-p", "no:cacheprovider"], plugins=[Off()]))
