from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.table import Table, TableStyleInfo


def build_sample_downloads(sample_file: Path) -> tuple[bytes, bytes]:
    """Return an Excel-friendly CSV plus a formatted XLSX template."""
    template = pd.read_csv(sample_file, encoding="utf-8-sig")
    csv_bytes = template.to_csv(index=False, lineterminator="\n").encode("utf-8-sig")
    excel_buffer = BytesIO()

    with pd.ExcelWriter(excel_buffer, engine="openpyxl") as writer:
        template.to_excel(writer, index=False, sheet_name="Financial Statements")
        sheet = writer.sheets["Financial Statements"]
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        sheet.sheet_view.showGridLines = False
        widths = {"A": 22, "B": 24, "C": 12, "D": 16}
        for column, width in widths.items():
            sheet.column_dimensions[column].width = width
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="344054")
            cell.alignment = Alignment(horizontal="center")
        table = Table(displayName="FinancialStatements", ref=sheet.dimensions)
        table.tableStyleInfo = TableStyleInfo(
            name="TableStyleMedium2",
            showFirstColumn=False,
            showLastColumn=False,
            showRowStripes=True,
            showColumnStripes=False,
        )
        sheet.add_table(table)

    return csv_bytes, excel_buffer.getvalue()
