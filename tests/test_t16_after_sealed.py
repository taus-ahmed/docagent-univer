"""RUN T16, phase 9: what the sealed documents showed. Invented pages only."""
import sys
from pathlib import Path

for p in ("engine", ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / p))

import label_check as L  # noqa: E402
import slot_extractor as SX  # noqa: E402


def line(y, *ws, page=1):
    return [{"text": t, "x0": x, "x1": x + 5 * len(t), "top": y, "bottom": y + 9, "page": page} for t, x in ws]


BOXES = [line(100, ("1", 50), ("Interest", 58), ("2", 220), ("Wages", 228), ("paid", 258), ("3", 390), ("Penalties", 398), ("of", 448)),
         line(114, ("100.00", 340), ("200.00", 510))]


def test_a_figure_at_the_right_of_its_box_has_the_label_at_the_left_of_it():
    assert L.wrong_label("Wages paid", "100.00", BOXES, ["Interest", "Penalties"]) is None
    assert L.wrong_label("Penalties", "200.00", BOXES, ["Interest", "Wages paid"]) is None
    assert L.wrong_label("Wages paid", "200.00", BOXES, ["Interest", "Penalties"])
    assert L.wrong_label("Interest", "100.00", BOXES, ["Wages paid", "Penalties"])


def test_a_list_of_words_goes_on_under_its_running_heading():
    heads = ["Ref", "Name", "Street"]
    lines, located = [], []
    for pg in (1, 2, 3):
        lines.append(line(20, ("Ref", 10), ("Name", 60), ("Street", 160), page=pg))
        for i in range(3):
            ref, name, street = f"A{pg}{i}", f"Firm{pg}{i}", f"Road{pg}{i}"
            located.append(({"Ref": ref, "Name": name, "Street": street}, f"{ref} {name} {street}", pg, ref, [len(lines)]))
            lines.append(line(40 + 12 * i, (ref, 10), (name, 60), (street, 160), page=pg))
    kept, left = SX.select_region(located, lines, None, heads)
    assert len(kept) == 9 and left is None
