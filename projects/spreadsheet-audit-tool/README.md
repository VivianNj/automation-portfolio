# Spreadsheet Audit Tool

A fast first pass over a messy Excel or Google Sheets workbook. Point it at an
`.xlsx` file and it produces a plain-English report with a health score:

- Broken references (`#REF!`) and error values
- Volatile functions (`NOW`, `TODAY`, `INDIRECT`, `OFFSET`, ...) that slow
  workbooks down or change results between opens
- `VLOOKUP` without exact match, which can silently return the wrong row
- External imports that break when sharing or source layouts change
- Hard-coded numbers buried inside formulas
- Inconsistent formula patterns down a column — usually a manual overwrite
- Hidden sheets, merged cells, and suspiciously large used ranges

## Try it

```bash
pip install -r requirements.txt
python3 make_demo_workbook.py          # creates a fictional messy workbook
python3 sheet_audit.py demo_workbook.xlsx --out report.md
python3 -m unittest -v                 # tests
```

See `sample_report.md` for the report the demo workbook produces.

For a Google Sheet, export first: File > Download > Microsoft Excel (.xlsx),
then run the tool on the download. The original is never modified.

## Limits, stated plainly

- This is a pattern check, not a logic check. It cannot tell whether a correct
  looking formula computes the right business number — that still needs a
  human who knows what the sheet is for.
- Formulas are read, not recalculated, so a formula that would error only for
  some inputs will not be caught unless the error is already stored in the file.
- Findings are prompts for review, not automatic fixes. Apply fixes to a copy
  and check totals against the source before relying on the result.
