# Automation Portfolio

Practical automation samples built with Python and Google Sheets. Each project
states what it proves, how to run it, and its known limits. Sample and pilot
work is labelled as such — nothing here is presented as client production work.

## Projects

### 1. Spreadsheet Audit Tool
`projects/spreadsheet-audit-tool/`

A Python tool that audits an `.xlsx` workbook and produces a plain-English
report: broken references, volatile functions, approximate-match VLOOKUPs,
external imports, hard-coded constants inside formulas, inconsistent formula
patterns in a column, hidden sheets, and merged cells. Built to turn a slow
manual spreadsheet review into a fast, repeatable first pass.

### 2. Court Decision Scraper — Pilot
`projects/court-decision-scraper-pilot/`

A pilot adapter that normalizes the Supreme Court of Canada's JSON feed into
structured records with idempotent, versioned ingestion: re-running the same
feed writes nothing, and an amended decision creates a new version instead of
overwriting history. Includes offline tests.

### 3. Google Sheets Formula Fixes
`projects/google-sheets-formula-fixes/`

Worked examples: ISO week number to real Monday/Sunday dates (including the
year-boundary traps), fragile VLOOKUP replaced with XLOOKUP and INDEX/MATCH,
and a safe cross-file IMPORTRANGE pattern with a clear failure message.

## How I work

- Test on a copy first; originals stay untouched.
- Missing data is flagged, never guessed.
- Totals are checked against the source before delivery.
- Access is by invite or shared copy — never send a password.
- Secrets and client data never go into code or repositories.

## Run the tests

```bash
cd projects/court-decision-scraper-pilot && python3 -m unittest -v
cd ../spreadsheet-audit-tool && pip install -r requirements.txt && python3 -m unittest -v
```
