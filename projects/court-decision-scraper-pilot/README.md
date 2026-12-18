# Court Decision Scraper — Pilot

A small, honest proof of the approach proposed for the Caseway job. It is a
pilot, not a production pipeline, and it does not claim millions of documents.

## What it proves

- **One adapter per court on a shared pattern.** `court_pilot.py` adapts the
  Supreme Court of Canada's JSON feed (which explicitly carries recently
  published and updated — translated, amended or corrected — documents) into
  normalized records: court, neutral citation, decision date, file numbers,
  judges, language, source URL, collection date.
- **Missing data is not guessed.** Pre-neutral-citation decisions parse with
  `neutral_citation = None` for downstream QA instead of a fabricated value.
- **Idempotent, versioned ingestion.** Re-running the same feed writes
  nothing; an amended decision creates a new version and keeps the old one.
  Withdrawals would be tombstones (`status='withdrawn'`), never deletes, so
  a search index can purge them.
- **429/503 handling.** `Retry-After` is honoured, otherwise capped
  exponential backoff; persistent 429 raises `RateLimited` so the caller
  checkpoints and resumes later at a lower rate. No proxy rotation or
  identity evasion.
- **Azure mapping.** SQLite here stands in for Azure SQL/Postgres;
  `blob_path()` shows the Blob/Data Lake raw layout
  (`raw/court=scc/year=2026/2026-SCC-5-en.html`). In Azure: Container Apps
  Jobs for scheduled/backfill runs, Key Vault + managed identity for
  secrets, Application Insights alerts on parse-yield and error rates.

## Run it

```bash
python3 -m unittest -v          # offline tests against the fixture
python3 court_pilot.py --fixture fixture_feed.json
```

The fixture mirrors the live feed's structure (checked 2026-12-18); the live
fetch path (`fetch_feed`) is included but was not run against the court site
for this pilot, in line with collecting only within each site's terms.

## Known limits

- One court, one format (JSON feed). HTML/PDF/Word courts each need their
  own adapter, golden-file tests, and a terms/robots check before collection.
- No Azure tenant was available, so the Azure side is code-ready design,
  not a deployed proof.
- Judge/citation extraction from unstructured PDFs will need confidence
  flags and human QA sampling; it will not be 100% automatic.
