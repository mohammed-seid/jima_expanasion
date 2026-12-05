"""Styled multi-tab Excel workbook export mirroring the QMD Google Sheets engine."""

from __future__ import annotations

from io import BytesIO
import re

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from src.sections import SectionReport

FILL_DARK_GREEN = PatternFill("solid", fgColor="1B5E20")
FILL_PRI_GREEN = PatternFill("solid", fgColor="2E7D32")
FILL_LGT_GREEN = PatternFill("solid", fgColor="E8F5E9")
FILL_ZEBRA = PatternFill("solid", fgColor="F9FAF9")
FILL_WHITE = PatternFill("solid", fgColor="FFFFFF")

FONT_BANNER_TOP = Font(name="Calibri", size=12, bold=True, color="FFFFFF")
FONT_BANNER_SUB = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
FONT_BANNER_META = Font(name="Calibri", size=9, italic=True, color="212121")
FONT_TBL_TITLE = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
FONT_HDR = Font(name="Calibri", size=9, bold=True, color="1B5E20")
FONT_BODY = Font(name="Calibri", size=9, color="212121")
FONT_TOTAL = Font(name="Calibri", size=10, bold=True, color="212121")

THIN_GRAY = Side(style="thin", color="D9D9D9")
DOUBLE_GREEN = Side(style="double", color="2E7D32")
BORDER_DATA = Border(left=THIN_GRAY, right=THIN_GRAY, top=THIN_GRAY, bottom=THIN_GRAY)
BORDER_TOTAL = Border(left=THIN_GRAY, right=THIN_GRAY, top=THIN_GRAY, bottom=DOUBLE_GREEN)


def _classify_column(col_name: str) -> str:
    if re.search(r"(\(%\)|\bPct\b|\bRate\b|\bShare\b|Retention)", col_name):
        return "PERCENT"
    if (
        re.search(r"(\(N\)|\(Sum\)|Total Seedlings|Total Trees|Total Qty|Total Planned|Total 3-Yr|Capacity \(Sum\))", col_name)
        or col_name in {"Interviews", "Eligible", "Rank_N", "Ranked (N)", "Top-1 (N)", "Top-3 (N)", "Top-5 (N)", "Borda Score"}
    ):
        return "NUMBER"
    if re.search(r"(Mean|Avg|Median|Min|Max|Price|ETB|Elasticity|Duration|Precision|Drift|\(ha\))", col_name):
        return "DECIMAL2"
    return "TEXT"


def _clean_cell_value(val):
    if val is None or (isinstance(val, float) and (np.isnan(val) or np.isinf(val))):
        return ""
    if pd.isna(val):
        return ""
    if isinstance(val, (np.integer,)):
        return int(val)
    if isinstance(val, (np.floating,)):
        return float(val)
    if isinstance(val, (np.bool_, bool)):
        return bool(val)
    return val


def build_styled_excel_bytes(sections: list[SectionReport]) -> bytes:
    """Export all 9 section reports into a single OAF-styled Excel workbook."""
    wb = Workbook()
    # Remove default sheet after creating the real ones
    default_ws = wb.active

    for sec in sections:
        sheet_title = sec.sheet_name[:31]
        ws = wb.create_sheet(title=sheet_title)
        ws.views.sheetView[0].showGridLines = True

        # Top 3 banner rows
        ws.cell(row=1, column=1, value="ONE ACRE FUND — ETHIOPIA TREE SEEDLING DEMAND STUDY (JIMMA EXPANSION SURVEY)")
        ws.cell(row=2, column=1, value=sec.banner_title)
        ws.cell(row=3, column=1, value=sec.banner_sub)

        for col_idx in range(1, 17):
            c1 = ws.cell(row=1, column=col_idx)
            c1.fill = FILL_DARK_GREEN
            c1.font = FONT_BANNER_TOP
            c1.alignment = Alignment(horizontal="left", vertical="center")

            c2 = ws.cell(row=2, column=col_idx)
            c2.fill = FILL_PRI_GREEN
            c2.font = FONT_BANNER_SUB
            c2.alignment = Alignment(horizontal="left", vertical="center")

            c3 = ws.cell(row=3, column=col_idx)
            c3.fill = FILL_LGT_GREEN
            c3.font = FONT_BANNER_META
            c3.alignment = Alignment(horizontal="left", vertical="center")

        cur_row = 5
        col_widths: dict[int, int] = {}

        for tbl in sec.tables:
            t_df = tbl.data.copy()
            if len(t_df) == 0:
                t_df = pd.DataFrame({"Note": ["No records available for this table yet."]})
                has_total = False
            else:
                has_total = tbl.has_total

            ncols = len(t_df.columns)
            # Table title bar
            ws.cell(row=cur_row, column=1, value=tbl.title)
            for ci in range(1, ncols + 1):
                cell = ws.cell(row=cur_row, column=ci)
                cell.fill = FILL_DARK_GREEN
                cell.font = FONT_TBL_TITLE
                cell.alignment = Alignment(horizontal="left", vertical="center")

            header_row = cur_row + 1
            data_start = header_row + 1
            total_row = header_row + len(t_df)

            col_types = [_classify_column(str(c)) for c in t_df.columns]

            # Header row
            for ci, col_name in enumerate(t_df.columns, start=1):
                hcell = ws.cell(row=header_row, column=ci, value=str(col_name))
                hcell.fill = FILL_LGT_GREEN
                hcell.font = FONT_HDR
                hcell.border = BORDER_DATA
                hcell.alignment = Alignment(
                    horizontal="left" if ci == 1 else "center",
                    vertical="center",
                    wrap_text=True,
                )
                col_widths[ci] = max(col_widths.get(ci, 12), min(36, len(str(col_name)) + 4))

            # Data rows
            for r_offset, (_, row_vals) in enumerate(t_df.iterrows()):
                r_idx = data_start + r_offset
                is_tot_row = has_total and (r_idx == total_row)
                row_fill = FILL_LGT_GREEN if is_tot_row else (FILL_ZEBRA if r_offset % 2 == 1 else FILL_WHITE)
                row_font = FONT_TOTAL if is_tot_row else FONT_BODY
                row_border = BORDER_TOTAL if is_tot_row else BORDER_DATA

                for ci, raw_val in enumerate(row_vals.tolist(), start=1):
                    val = _clean_cell_value(raw_val)
                    dcell = ws.cell(row=r_idx, column=ci, value=val)
                    dcell.fill = row_fill
                    dcell.font = row_font
                    dcell.border = row_border

                    ctype = col_types[ci - 1]
                    if isinstance(val, (int, float)) and not isinstance(val, bool):
                        if ctype == "PERCENT":
                            dcell.number_format = "0.0%"
                        elif ctype == "NUMBER":
                            dcell.number_format = "#,##0"
                        elif ctype == "DECIMAL2":
                            dcell.number_format = "#,##0.00"
                        dcell.alignment = Alignment(horizontal="right", vertical="center")
                    else:
                        dcell.alignment = Alignment(horizontal="left", vertical="center")

                    col_widths[ci] = max(col_widths.get(ci, 12), min(42, len(str(val)) + 3))

            cur_row = total_row + 3

        for ci, width in col_widths.items():
            ws.column_dimensions[get_column_letter(ci)].width = max(12, width)

    wb.remove(default_ws)
    out = BytesIO()
    wb.save(out)
    return out.getvalue()
