#!/usr/bin/env python3
"""Audit an .xlsx workbook and produce a plain-English health report.

The audit is a first pass, not a verdict: it flags patterns that commonly
break spreadsheets so a human can review them in context. It never modifies
the workbook, and it does not recalculate formulas — a Google Sheet should be
exported to .xlsx first (File > Download > Microsoft Excel).

Usage:
    python3 sheet_audit.py workbook.xlsx [--out report.md] [--json report.json]
"""

import argparse
import json
import re
import sys
from collections import Counter, defaultdict

from openpyxl import load_workbook

VOLATILE = ("NOW", "TODAY", "RAND", "RANDBETWEEN", "INDIRECT", "OFFSET")
ERROR_VALUES = ("#REF!", "#VALUE!", "#DIV/0!", "#NAME?", "#N/A", "#NUM!", "#NULL!")
SEVERITY_POINTS = {"high": 10, "medium": 4, "low": 1}


def _finding(severity, category, sheet, cell, detail):
    return {
        "severity": severity,
        "category": category,
        "sheet": sheet,
        "cell": cell,
        "detail": detail,
    }


def _normalize_formula(formula):
    """Strip row numbers so the same pattern down a column compares equal."""
    return re.sub(r"(\$?[A-Z]{1,3})\$?\d+", r"\1#", formula.upper())


def audit(path):
    wb = load_workbook(path, data_only=False)
    findings = []
    stats = {"sheets": len(wb.sheetnames), "formulas": 0, "cells_checked": 0}

    for ws in wb.worksheets:
        if ws.sheet_state != "visible":
            findings.append(_finding(
                "low", "hidden-sheet", ws.title, "-",
                f"Sheet '{ws.title}' is {ws.sheet_state}; hidden logic is easy to forget or break."))
        if ws.merged_cells.ranges:
            findings.append(_finding(
                "low", "merged-cells", ws.title, "-",
                f"{len(ws.merged_cells.ranges)} merged range(s); merged cells break sorting, filtering and lookups."))
        used = ws.max_row * ws.max_column
        if used > 200_000:
            findings.append(_finding(
                "medium", "very-large-range", ws.title, "-",
                f"Used range is about {used:,} cells; check for stray formatting or formulas far beyond the data."))

        column_patterns = defaultdict(Counter)
        column_cells = defaultdict(dict)
        import_sources = Counter()

        for row in ws.iter_rows():
            for cell in row:
                if cell.value is None:
                    continue
                stats["cells_checked"] += 1
                value = cell.value

                if cell.data_type == "e" or (isinstance(value, str) and value in ERROR_VALUES):
                    findings.append(_finding(
                        "high", "error-value", ws.title, cell.coordinate,
                        f"Cell holds error value {value}."))
                    continue
                if not (isinstance(value, str) and value.startswith("=")):
                    continue

                stats["formulas"] += 1
                formula = value
                upper = formula.upper()

                if "#REF!" in upper:
                    findings.append(_finding(
                        "high", "broken-reference", ws.title, cell.coordinate,
                        "Formula contains #REF! — something it pointed at was deleted."))
                for fn in VOLATILE:
                    if re.search(rf"\b{fn}\s*\(", upper):
                        findings.append(_finding(
                            "medium", "volatile-function", ws.title, cell.coordinate,
                            f"{fn}() recalculates constantly and can slow the workbook or change results between opens."))
                if "VLOOKUP" in upper and not re.search(r",\s*(FALSE|0)\s*\)", upper):
                    findings.append(_finding(
                        "medium", "vlookup-approximate-match", ws.title, cell.coordinate,
                        "VLOOKUP without FALSE/0 uses approximate match and can silently return the wrong row."))
                if "IMPORTRANGE" in upper or "[" in formula:
                    findings.append(_finding(
                        "medium", "external-import", ws.title, cell.coordinate,
                        "Formula pulls from another file; if sharing or the source layout changes, this breaks."))
                    import_sources[_normalize_formula(formula)] += 1
                constants = [n for n in re.findall(r"(?<![A-Z0-9_.])\d+(?:\.\d+)?", formula)
                             if float(n) not in (0.0, 1.0)]
                # Ignore the column index in VLOOKUP(...,3,FALSE) style calls.
                if constants and "VLOOKUP" not in upper:
                    findings.append(_finding(
                        "low", "hard-coded-constant", ws.title, cell.coordinate,
                        f"Formula embeds number(s) {', '.join(sorted(set(constants)))}; "
                        "a named input cell is easier to audit and update."))

                pattern = _normalize_formula(formula)
                column_patterns[cell.column_letter][pattern] += 1
                column_cells[cell.column_letter].setdefault(pattern, []).append(cell.coordinate)

        for column, patterns in column_patterns.items():
            total = sum(patterns.values())
            if total < 4 or len(patterns) < 2:
                continue
            common, common_count = patterns.most_common(1)[0]
            if common_count / total < 0.6:
                continue
            for pattern, count in patterns.items():
                if pattern == common:
                    continue
                cells = ", ".join(column_cells[column][pattern][:5])
                findings.append(_finding(
                    "medium", "inconsistent-formula", ws.title, cells,
                    f"Column {column} mostly uses one formula pattern ({common_count}/{total} cells) "
                    f"but {count} cell(s) differ — often a manual overwrite."))

    score = max(0, 100 - sum(SEVERITY_POINTS[f["severity"]] for f in findings))
    order = {"high": 0, "medium": 1, "low": 2}
    findings.sort(key=lambda f: (order[f["severity"]], f["sheet"], f["cell"]))
    return {"file": str(path), "score": score, "stats": stats, "findings": findings}


def render_markdown(report):
    lines = [
        "# Spreadsheet Audit Report",
        "",
        f"- **File:** `{report['file']}`",
        f"- **Health score:** {report['score']}/100",
        f"- **Sheets:** {report['stats']['sheets']}  |  "
        f"**Formulas checked:** {report['stats']['formulas']}  |  "
        f"**Cells checked:** {report['stats']['cells_checked']}",
        "",
    ]
    if not report["findings"]:
        lines.append("No issues found by the automated checks. A human review of "
                     "the logic is still recommended before relying on the numbers.")
        return "\n".join(lines) + "\n"

    counts = Counter(f["severity"] for f in report["findings"])
    lines.append(f"**Findings:** {counts.get('high', 0)} high, "
                 f"{counts.get('medium', 0)} medium, {counts.get('low', 0)} low")
    lines.append("")
    lines.append("| Severity | Category | Location | What it means |")
    lines.append("|---|---|---|---|")
    for f in report["findings"]:
        detail = f["detail"].replace("|", "\\|")
        lines.append(f"| {f['severity']} | {f['category']} | {f['sheet']}!{f['cell']} | {detail} |")
    lines.append("")
    lines.append("This is an automated first pass. Each finding should be reviewed "
                 "in context before changing the workbook, and fixes should be "
                 "applied to a copy first.")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", help="Path to the .xlsx file to audit")
    parser.add_argument("--out", help="Write the Markdown report here (default: stdout)")
    parser.add_argument("--json", help="Also write the raw findings as JSON here")
    args = parser.parse_args(argv)

    try:
        report = audit(args.workbook)
    except Exception as exc:  # unreadable file, wrong format, etc.
        print(f"Could not audit {args.workbook}: {exc}", file=sys.stderr)
        return 1

    markdown = render_markdown(report)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(markdown)
        print(f"Report written to {args.out} (score {report['score']}/100, "
              f"{len(report['findings'])} findings)")
    else:
        print(markdown)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
