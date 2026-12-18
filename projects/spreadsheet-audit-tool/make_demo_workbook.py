#!/usr/bin/env python3
"""Create a fictional messy workbook so anyone can try the audit tool."""

from openpyxl import Workbook


def main(path="demo_workbook.xlsx"):
    wb = Workbook()
    ws = wb.active
    ws.title = "Orders"
    ws.append(["Code", "Qty", "Price", "Total", "Lookup"])
    for i in range(2, 12):
        ws.cell(row=i, column=1, value=f"SKU-{100 + i}")
        ws.cell(row=i, column=2, value=i)
        ws.cell(row=i, column=3, value=9.99)
        ws.cell(row=i, column=4, value=f"=B{i}*C{i}")
    ws["D6"] = "=B6*C6*1.075"            # someone added tax in one row only
    ws["E2"] = "=VLOOKUP(A2,A2:C11,3)"   # approximate match, no FALSE
    ws["E3"] = "=TODAY()"                # volatile
    ws["E4"] = "=#REF!*2"                # deleted reference
    ws.merge_cells("A14:C14")
    ws["A14"] = "Notes from last quarter"
    old = wb.create_sheet("Archive2024")
    old["A1"] = "old prices"
    old.sheet_state = "hidden"
    wb.save(path)
    print(f"Wrote {path}")


if __name__ == "__main__":
    main()
