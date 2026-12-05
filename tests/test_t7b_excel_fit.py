"""RUN T7b Stage 1: Organized sheets are readable - no number or date shows
###, print setup fits the page width, text on a fill can be read. Synthetic
sheets, not from the corpus."""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import openpyxl
from openpyxl.styles import Font, PatternFill

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.services import excel_fit as F  # noqa: E402


def test_shown_text_follows_the_number_format():
    assert F.shown_text(1234567.5, "#,##0.00") == "1,234,567.50"
    assert F.shown_text(-1234.5, '"$"#,##0.00_);("$"#,##0.00)') == "($1,234.50)"
    assert F.shown_text(26.08, "#,##0.00;#,##0.00-") == "26.08"
    assert F.shown_text(-26.08, "#,##0.00;#,##0.00-") == "26.08-"
    assert F.shown_text(-5, "#,##0") == "-5"
    assert len(F.shown_text(dt.date(2031, 4, 15), "mm/dd/yyyy")) == 10


def _sheet(cells, widths):
    wb = openpyxl.Workbook()
    ws = wb.active
    for k, w in enumerate(widths, 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(k)].width = w
    for (r, c), (v, fmt, bold, size) in cells.items():
        cell = ws.cell(row=r, column=c, value=v)
        cell.number_format = fmt
        cell.font = Font(bold=bold, size=size)
    return wb, ws


def test_a_number_too_wide_for_its_column_widens_only_that_column():
    wb, ws = _sheet({(1, 2): (1234567.89, "#,##0.00", True, 12)}, [10, 3, 10, 10])
    assert F.short_numbers(ws)
    F.fit_numbers(ws)
    assert not F.short_numbers(ws)
    assert ws.column_dimensions["A"].width == 10 and ws.column_dimensions["C"].width == 10
    assert ws.column_dimensions["B"].width > 3


def test_a_merged_number_widens_the_narrowest_columns_it_spans():
    wb, ws = _sheet({(1, 1): (-98765432.1, '"$"#,##0.00_);("$"#,##0.00)', False, 11)},
                    [2, 6, 1.5, 9])
    ws.merge_cells("A1:C1")
    F.fit_numbers(ws)
    assert not F.short_numbers(ws)
    # the widest column of the span (B, 6) is not raised past the others'
    widths = [ws.column_dimensions[k].width for k in "ABC"]
    assert widths[1] == 6 and widths[0] > 2 and widths[2] > 1.5
    assert ws.column_dimensions["D"].width == 9          # outside the span


def test_a_date_and_a_saved_workbook_pass_the_rule(tmp_path):
    wb, ws = _sheet({(2, 1): (dt.date(2031, 12, 31), "mm/dd/yyyy", False, 11),
                     (3, 2): (12.5, "#,##0.00", False, 11)}, [4, 4, 4])
    F.finish(ws)
    wb.save(tmp_path / "x.xlsx")
    ws2 = openpyxl.load_workbook(tmp_path / "x.xlsx").active
    assert not F.short_numbers(ws2)


def test_print_setup_landscape_when_wider_than_tall_and_one_page_wide():
    wb, ws = _sheet({(1, k): ("x", "General", False, 11) for k in range(1, 30)}, [12] * 29)
    F.print_setup(ws)
    assert ws.page_setup.orientation == "landscape"
    assert ws.sheet_properties.pageSetUpPr.fitToPage and ws.page_setup.fitToWidth == 1
    assert ws.page_setup.fitToHeight >= 1 and ws.print_title_rows is None
    wb, ws = _sheet({(r, 1): ("x", "General", False, 11) for r in range(1, 200)}, [12])
    F.print_setup(ws)
    assert ws.page_setup.orientation == "portrait"


def test_text_on_a_fill_is_made_readable():
    wb, ws = _sheet({(1, 1): ("Heading", "General", True, 11),
                     (1, 2): ("Light", "General", False, 11),
                     (1, 3): ("Kept", "General", False, 11)}, [10, 10, 10])
    ws["A1"].fill = PatternFill(fill_type="solid", fgColor="1F3864")      # dark navy
    ws["B1"].fill = PatternFill(fill_type="solid", fgColor="FFF2CC")      # pale yellow
    ws["B1"].font = Font(color="FFFFFF")                                   # white on pale
    ws["C1"].fill = PatternFill(fill_type="solid", fgColor="D9D9D9")      # black on grey
    assert len(F.low_contrast(ws)) == 2
    assert F.fix_contrast(ws) == 2
    assert not F.low_contrast(ws)
    assert ws["A1"].font.color.rgb.endswith("FFFFFF") and ws["A1"].font.b
    assert ws["B1"].font.color.rgb.endswith("000000")


def test_a_long_sheet_prints_as_many_pages_tall_as_it_needs():
    wb, ws = _sheet({(r, 1): ("x", "General", False, 11) for r in range(1, 400)}, [12, 12])
    F.print_setup(ws)
    # 399 rows of 15 pt at full scale: 5985 pt over 720 pt pages
    assert ws.page_setup.fitToHeight == 9


def test_text_cut_by_a_full_neighbour_shrinks_or_wraps():
    wb, ws = _sheet({(1, 1): ("CHECK NUMBER TOTAL", "General", False, 11),
                     (1, 2): ("x", "General", False, 11),
                     (2, 1): ("A much longer description than this column can hold at all",
                              "General", False, 11),
                     (2, 2): ("y", "General", False, 11),
                     (3, 1): ("Runs on into an empty cell", "General", False, 11),
                     (4, 1): ("PAIDAMOUNTCOLUMNHEADING", "General", False, 11),
                     (4, 2): ("z", "General", False, 11)},
                    [14, 9, 9])
    # RUN T15 (L6): row 3 runs on through empty B3 PAST the sheet's last
    # column (B) - that was "fine" (the empty sheet beyond counted as
    # unlimited room); now the last column is the table's edge, so it is
    # cut too and is merged over B3 and wrapped
    assert len(F.text_overflow(ws)) == 4
    assert F.fit_text(ws) == 4
    assert "A3:B3" in {str(m) for m in ws.merged_cells.ranges}
    # a little too wide: shrunk - RUN T9: only while the result stays >= 8 pt;
    # past that a multi-word cell wraps instead
    assert ws["A1"].alignment.shrink_to_fit or ws["A1"].alignment.wrap_text
    assert ws["A2"].alignment.wrap_text and ws.row_dimensions[2].height > 15
    # one word: never broken into letters - shrunk, or (RUN T9: past the 8 pt
    # floor) its column widened like a number's
    assert ws["A4"].alignment.shrink_to_fit or ws.column_dimensions["A"].width > 14
    assert not F.text_cut(ws)


def test_as_printed_shows_a_number_without_separators_the_page_does_not_print():
    sys.path.insert(0, str(ROOT / "backend" / "engine"))
    import as_printed as AP
    assert AP.printed_format("629239", 629239, "#,##0") == "0"
    assert AP.printed_format("1050.00", 1050.0, "#,##0.00") == "0.00"
    assert AP.printed_format("1,050.00", 1050.0, "#,##0.00") == "#,##0.00"


def test_one_token_far_too_wide_widens_its_column_instead_of_shrinking():
    wb, ws = _sheet({(1, 1): ("ACCT-0000123456789", "General", False, 11),
                     (1, 2): ("x", "General", False, 11)}, [4, 9])
    F.fit_text(ws)
    assert not (ws["A1"].alignment and ws["A1"].alignment.shrink_to_fit)
    assert ws.column_dimensions["A"].width >= 18 and ws.column_dimensions["B"].width == 9
    assert not F.text_cut(ws)


def test_right_aligned_text_cut_on_its_left_is_found_and_fixed():
    from openpyxl.styles import Alignment
    wb, ws = _sheet({(1, 1): ("Account number", "General", False, 11),
                     (1, 2): ("7301558842", "General", False, 11)}, [16, 6])
    ws["B1"].alignment = Alignment(horizontal="right")
    assert F.text_overflow(ws) == [("B1", "7301558842")]
    F.fit_text(ws)
    assert not F.text_cut(ws)


def test_organized_numbers_show_what_the_page_prints():
    sys.path.insert(0, str(ROOT / "backend" / "engine"))
    import organized_layout as OL
    for printed in ("$32", "$1,000", "+£1,850.00", "+12.50", "(12.50)", "$1,234.56"):
        v, fmt = OL.typed(printed)
        assert F.shown_text(v, fmt).replace(" ", "") == printed, printed
    # a bracket without its partner is kept as printed text
    assert OL.typed("(1,514.37") == ("(1,514.37", None)
    assert OL.typed("1,514.37)") == ("1,514.37)", None)
