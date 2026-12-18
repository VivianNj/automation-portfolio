import os
import tempfile
import unittest

from openpyxl import Workbook

from sheet_audit import audit, render_markdown


def build_workbook(path, messy=True):
    wb = Workbook()
    ws = wb.active
    ws.title = "Sales"
    ws.append(["Code", "Qty", "Price", "Total"])
    for i in range(2, 8):
        ws.cell(row=i, column=1, value=f"A-{i}")
        ws.cell(row=i, column=2, value=i)
        ws.cell(row=i, column=3, value=10)
        ws.cell(row=i, column=4, value=f"=B{i}*C{i}")
    if messy:
        ws["D5"] = "=B5*C5*1.075"          # hard-coded tax + inconsistent pattern
        ws["F2"] = "=VLOOKUP(A2,A2:C7,3)"  # approximate match
        ws["F3"] = "=NOW()"                # volatile
        ws["F4"] = "=#REF!+1"              # broken reference
        ws.merge_cells("A10:B10")
        hidden = wb.create_sheet("OldData")
        hidden["A1"] = "leftover"
        hidden.sheet_state = "hidden"
    wb.save(path)


class TestSheetAudit(unittest.TestCase):
    def run_audit(self, messy):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "book.xlsx")
            build_workbook(path, messy=messy)
            return audit(path)

    def test_messy_workbook_flags_expected_categories(self):
        report = self.run_audit(messy=True)
        categories = {f["category"] for f in report["findings"]}
        for expected in ("broken-reference", "volatile-function",
                         "vlookup-approximate-match", "hard-coded-constant",
                         "inconsistent-formula", "merged-cells", "hidden-sheet"):
            self.assertIn(expected, categories)
        self.assertLess(report["score"], 100)

    def test_clean_workbook_scores_well(self):
        report = self.run_audit(messy=False)
        self.assertEqual([f for f in report["findings"] if f["severity"] == "high"], [])
        self.assertGreaterEqual(report["score"], 90)

    def test_report_renders_markdown(self):
        report = self.run_audit(messy=True)
        text = render_markdown(report)
        self.assertIn("# Spreadsheet Audit Report", text)
        self.assertIn("Health score", text)


if __name__ == "__main__":
    unittest.main()
