"""Excel export utilities."""

from io import BytesIO
import pandas as pd


def to_excel_bytes(frame: pd.DataFrame) -> bytes:
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        frame.to_excel(writer, index=False, sheet_name="Product Prices")
        worksheet = writer.sheets["Product Prices"]
        worksheet.freeze_panes = "A2"
        worksheet.auto_filter.ref = worksheet.dimensions
        for column in worksheet.columns:
            width = min(max(len(str(cell.value or "")) for cell in column) + 2, 45)
            worksheet.column_dimensions[column[0].column_letter].width = width
    return output.getvalue()
