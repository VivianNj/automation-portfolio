"""Pilot adapter: Supreme Court of Canada JSON feed -> normalized decisions.

Demonstrates the shared-framework pattern proposed for Caseway:
one adapter per court, normalized metadata, idempotent ingestion,
versioning for amended/corrected decisions, and 429-aware backoff.
Local SQLite stands in for Azure SQL; blob_path() shows the Azure
Blob/Data Lake layout. Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

COURT = "Supreme Court of Canada"
FEED_URL = "https://decisions.scc-csc.ca/scc-csc/scc-csc/en/json/rss.do"
USER_AGENT = "CaseLitePilot/0.1 (respectful collection; contact: operator)"


@dataclass
class Decision:
    court: str
    source_id: str
    title: str
    neutral_citation: str | None
    decision_date: str | None
    file_numbers: list[str] = field(default_factory=list)
    judges: list[str] = field(default_factory=list)
    language: str = "en"
    source_url: str = ""
    date_modified: str | None = None
    collected_at: str = ""

    @property
    def dedupe_key(self) -> str:
        cite = self.neutral_citation or self.source_id
        return f"{self.court}|{cite}|{self.language}"

    @property
    def content_hash(self) -> str:
        payload = json.dumps(
            {k: v for k, v in asdict(self).items() if k != "collected_at"},
            sort_keys=True, ensure_ascii=False,
        )
        return hashlib.sha256(payload.encode()).hexdigest()


def parse_scc_feed(payload: dict, collected_at: str | None = None) -> list[Decision]:
    """Normalize SCC JSON-feed items. Missing citation/docket stay None/[]
    rather than being guessed; downstream QA flags them."""
    collected_at = collected_at or datetime.now(timezone.utc).isoformat()
    out = []
    for item in payload.get("items", []):
        out.append(Decision(
            court=COURT,
            source_id=str(item.get("id", "")),
            title=item.get("title", "").strip(),
            neutral_citation=item.get("_neutral_citation"),
            decision_date=item.get("date_published"),
            file_numbers=[str(d) for d in item.get("_docket_numbers", [])],
            judges=list(item.get("_adjudicators", [])),
            language="en",
            source_url=item.get("url", ""),
            date_modified=item.get("date_modified"),
            collected_at=collected_at,
        ))
    return out


def classify_change(old_hash: str | None, new: Decision) -> str:
    if old_hash is None:
        return "new"
    return "unchanged" if old_hash == new.content_hash else "amended"


def backoff_delay(attempt: int, retry_after: float | None = None,
                  base: float = 2.0, cap: float = 300.0) -> float:
    """Honour Retry-After; otherwise exponential backoff with a cap."""
    if retry_after is not None:
        return min(retry_after, cap)
    return min(base * (2 ** attempt), cap)


class RateLimited(Exception):
    def __init__(self, retry_after: float | None):
        self.retry_after = retry_after
        super().__init__(f"429 rate limited, retry_after={retry_after}")


def fetch_feed(url: str = FEED_URL, max_retries: int = 3,
               sleep=time.sleep) -> dict:
    """Fetch with throttling-friendly retries. On persistent 429 the caller
    checkpoints and resumes later at a lower rate; it never rotates
    identities to evade the limit."""
    for attempt in range(max_retries + 1):
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and attempt < max_retries:
                ra = e.headers.get("Retry-After")
                sleep(backoff_delay(attempt, float(ra) if ra and ra.isdigit() else None))
                continue
            if e.code == 429:
                ra = e.headers.get("Retry-After")
                raise RateLimited(float(ra) if ra and ra.isdigit() else None) from e
            raise
    raise RuntimeError("unreachable")


def blob_path(d: Decision) -> str:
    """Azure Blob/Data Lake layout for the immutable raw file."""
    year = (d.decision_date or "unknown")[:4]
    slug = (d.neutral_citation or d.source_id).replace(" ", "-")
    return f"raw/court=scc/year={year}/{slug}-{d.language}.html"


SCHEMA = """
CREATE TABLE IF NOT EXISTS decisions (
    dedupe_key TEXT NOT NULL,
    version INTEGER NOT NULL,
    content_hash TEXT NOT NULL,
    court TEXT, neutral_citation TEXT, decision_date TEXT,
    file_numbers TEXT, judges TEXT, language TEXT,
    source_url TEXT, date_modified TEXT, collected_at TEXT,
    blob_path TEXT, status TEXT NOT NULL DEFAULT 'active',
    PRIMARY KEY (dedupe_key, version)
);
"""


def ingest(db: sqlite3.Connection, decisions: list[Decision]) -> dict:
    """Idempotent upsert: unchanged -> no write; amended -> new version,
    old version kept. Withdrawals would set status='withdrawn' (tombstone)
    instead of deleting, so downstream indexes can purge."""
    db.executescript(SCHEMA)
    counts = {"new": 0, "unchanged": 0, "amended": 0}
    for d in decisions:
        row = db.execute(
            "SELECT version, content_hash FROM decisions "
            "WHERE dedupe_key=? ORDER BY version DESC LIMIT 1",
            (d.dedupe_key,)).fetchone()
        change = classify_change(row[1] if row else None, d)
        counts[change] += 1
        if change == "unchanged":
            continue
        version = (row[0] + 1) if row else 1
        db.execute(
            "INSERT INTO decisions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (d.dedupe_key, version, d.content_hash, d.court,
             d.neutral_citation, d.decision_date, json.dumps(d.file_numbers),
             json.dumps(d.judges, ensure_ascii=False), d.language,
             d.source_url, d.date_modified, d.collected_at, blob_path(d),
             "active"))
    db.commit()
    return counts


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixture", help="parse a saved feed JSON instead of fetching")
    ap.add_argument("--db", default="decisions.db")
    ap.add_argument("--out", default="sample_output.json")
    args = ap.parse_args()

    if args.fixture:
        payload = json.loads(open(args.fixture, encoding="utf-8").read())
    else:
        payload = fetch_feed()
    decisions = parse_scc_feed(payload)
    counts = ingest(sqlite3.connect(args.db), decisions)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump([asdict(d) | {"dedupe_key": d.dedupe_key,
                                "blob_path": blob_path(d)}
                   for d in decisions], f, indent=2, ensure_ascii=False)
    print(f"{len(decisions)} decisions parsed; ingest: {counts}")


if __name__ == "__main__":
    main()
