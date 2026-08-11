from io import BytesIO

from openpyxl import load_workbook
import pandas as pd

from retail_intelligence.export import to_excel_bytes


def test_excel_export_is_a_valid_formatted_workbook():
    data = pd.DataFrame([{"product": "Auron Air", "price": 999.90}])
    workbook = load_workbook(BytesIO(to_excel_bytes(data)))
    worksheet = workbook["Product Prices"]

    assert worksheet.max_row == 2
    assert worksheet["A2"].value == "Auron Air"
    assert worksheet.freeze_panes == "A2"
    assert worksheet.auto_filter.ref == "A1:B2"


def test_excel_export_preserves_a_filtered_view_only():
    filtered = pd.DataFrame([
        {"Producto": "Auron Air", "Modelo": "AU-1", "Precio": 999.90},
        {"Producto": "Auron Pro", "Modelo": "AU-2", "Precio": 1299.00},
    ])
    worksheet = load_workbook(BytesIO(to_excel_bytes(filtered)))["Product Prices"]
    assert worksheet.max_row == 3
    assert [worksheet.cell(row=row, column=2).value for row in (2, 3)] == ["AU-1", "AU-2"]
