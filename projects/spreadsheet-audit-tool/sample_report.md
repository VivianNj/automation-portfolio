# Spreadsheet Audit Report

- **File:** `demo_workbook.xlsx`
- **Health score:** 74/100
- **Sheets:** 2  |  **Formulas checked:** 13  |  **Cells checked:** 50

**Findings:** 1 high, 3 medium, 4 low

| Severity | Category | Location | What it means |
|---|---|---|---|
| high | broken-reference | Orders!E4 | Formula contains #REF! — something it pointed at was deleted. |
| medium | inconsistent-formula | Orders!D6 | Column D mostly uses one formula pattern (9/10 cells) but 1 cell(s) differ — often a manual overwrite. |
| medium | vlookup-approximate-match | Orders!E2 | VLOOKUP without FALSE/0 uses approximate match and can silently return the wrong row. |
| medium | volatile-function | Orders!E3 | TODAY() recalculates constantly and can slow the workbook or change results between opens. |
| low | hidden-sheet | Archive2024!- | Sheet 'Archive2024' is hidden; hidden logic is easy to forget or break. |
| low | merged-cells | Orders!- | 1 merged range(s); merged cells break sorting, filtering and lookups. |
| low | hard-coded-constant | Orders!D6 | Formula embeds number(s) 1.075; a named input cell is easier to audit and update. |
| low | hard-coded-constant | Orders!E4 | Formula embeds number(s) 2; a named input cell is easier to audit and update. |

This is an automated first pass. Each finding should be reviewed in context before changing the workbook, and fixes should be applied to a copy first.
