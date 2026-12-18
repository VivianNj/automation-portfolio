# Google Sheets Formula Fixes

Worked examples with fictional data. Each formula below is live in the sample
workbook they were taken from; change an input and the result updates.

## 1. ISO week number to real dates

Converting a week number into dates is where off-by-one errors hide, because
ISO week 1 can start in the previous calendar year (for example, 2026 week 1
starts on Monday 29 December 2025).

Monday of an ISO week, given `year` in A5 and `week` in B5:

```text
=DATE(A5,1,4)-WEEKDAY(DATE(A5,1,4),3)+(B5-1)*7
```

Sunday is simply Monday + 6, and `=ISOWEEKNUM(monday)` checks the result
round-trips to the week you asked for. Test the year boundaries, not just a
mid-year week: week 1 and week 52 are where naive formulas break.

Note: this is the ISO Monday-start convention. If a client uses US
Sunday-start weeks, confirm that first — the results differ by days around
year-end.

## 2. Fragile VLOOKUP to XLOOKUP / INDEX-MATCH

VLOOKUP breaks when a column is inserted, and shows a bare `#N/A` when a code
is missing. Both replacements return the same result on a normal match and a
clear message on a missing one:

```text
Old:  =VLOOKUP(A13,$A$6:$C$9,3,FALSE)
New:  =XLOOKUP(A13,$A$6:$A$9,$C$6:$C$9,"Not found")
New:  =IFNA(INDEX($C$6:$C$9,MATCH(A13,$A$6:$A$9,0)),"Not found")
```

INDEX/MATCH is the fallback for older Excel versions without XLOOKUP.

## 3. Safe cross-file import

A bare IMPORTRANGE fails silently into an error cell when sharing changes.
Wrap it so the failure is readable:

```text
=IFERROR(IMPORTRANGE("source_spreadsheet_url","Data!A:C"),
         "Import unavailable — check sharing")
```

One limit no formula can fix: only the file owner can grant IMPORTRANGE access
between two files. If that permission was never granted, the owner has to
click "Allow access" — a freelancer cannot grant it for them.
