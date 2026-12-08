"""RUN T17, phase 4: labels of boxed forms: numbered boxes, labels under or
right of their figures. Invented pages."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "engine"))
import label_check as L  # noqa: E402


def page(*rows):
    """rows: (top, [(x0, text)]), one word each 6 points a letter"""
    out = []
    for top, runs in rows:
        ws = []
        for x, text in runs:
            for t in text.split():
                ws.append({"text": t, "x0": x, "x1": x + 5 * len(t), "top": top, "bottom": top + 9, "page": 1})
                x += 5 * len(t) + 4
        out.append(ws)
    return out


def check(lines, **values):
    """[flagged labels] of a template asking for `values` ({label: value})"""
    fields = [{"ref": f"B{i}", "row_label": k.replace("_", " ")} for i, k in enumerate(values)]
    ctx = SimpleNamespace(lines=lines, fields=fields, values={f["ref"]: v for f, v in zip(fields, values.values())},
                          value_pages={})
    return sorted(next(f["row_label"] for f in fields if f["row_label"] == r.flags[0][0]) for r in L.label_adjacency(ctx))


#: the figure of each box stands at its right edge, under no word of its label
BOXES = page((100, [(50, "1 Rent income"), (220, "2 Duty held back"), (390, "3 Late charges")]),
             (115, [(340, "52,295.27"), (510, "11,899.80")]),
             (140, [(50, "4 Care cover"), (220, "5 Pay for work"), (390, "6 Net sum")]),
             (155, [(340, "52,919.50"), (510, "1,667.44")]))


def test_every_figure_of_the_next_box_is_flagged():
    # one box to the right throughout; `Late charges` has its own figure, so two labels hold 11,899.80
    assert check(BOXES, Duty_held_back="11,899.80", Late_charges="11,899.80", Pay_for_work="1,667.44",
                 Rent_income="52,295.27") == ["Duty held back", "Pay for work", "Rent income"]


def test_right_figures_of_numbered_boxes_are_not_flagged():
    assert check(BOXES, Duty_held_back="52,295.27", Late_charges="11,899.80", Pay_for_work="52,919.50",
                 Net_sum="1,667.44") == []


UNDER = page((100, [(50, "8,120.00"), (220, "940.10"), (390, "77.25")]),
             (112, [(50, "Gross"), (220, "Duty"), (390, "Levy")]),
             (140, [(50, "6,000.00"), (220, "310.40"), (390, "15.15")]),
             (152, [(50, "Salary"), (220, "Bonus"), (390, "Refund")]))


def test_labels_printed_under_their_figures():
    right = dict(Gross="8,120.00", Duty="940.10", Levy="77.25", Salary="6,000.00", Bonus="310.40")
    assert check(UNDER, **right) == []
    # one printed figure under two printed labels: the box it does not stand in was empty
    assert check(UNDER, **{**right, "Bonus": "15.15"}, Refund="15.15") == ["Bonus"]
    assert check(UNDER, **{**right, "Bonus": "6,000.00", "Salary": "310.40"}) == ["Bonus", "Salary"]


RIGHT = page((100, [(50, "8,120.00"), (110, "Gross")]), (120, [(50, "940.10"), (110, "Duty")]),
             (140, [(50, "77.25"), (110, "Levy")]), (160, [(50, "15.00"), (110, "Refund")]))


def test_labels_printed_right_of_their_figures():
    right = dict(Gross="8,120.00", Duty="940.10", Levy="77.25", Refund="15.00")
    assert check(RIGHT, **right) == []
    assert check(RIGHT, **{**right, "Levy": "15.00", "Refund": "77.25"}) == ["Levy", "Refund"]
