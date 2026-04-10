from __future__ import annotations

import argparse
import sys
from pathlib import Path

from scraper.http_client import PoliteHttpClient
from scraper.sink import append_jsonl, write_jsonl_stream
from scraper.sources.arbeitnow import ArbeitnowJobBoardSource
from scraper.sources.mock_jobs import MockMessyJobsSource


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Fetch raw job data (mock or Arbeitnow API).")
    p.add_argument(
        "--source",
        choices=["mock", "arbeitnow"],
        default="mock",
        help="Data source: mock (offline) or arbeitnow (live API).",
    )
    p.add_argument(
        "--out",
        type=Path,
        default=Path("data/raw/jobs.jsonl"),
        help="Append JSONL records to this file (use '-' for stdout).",
    )
    p.add_argument("--delay", type=float, default=1.0, help="Minimum seconds between HTTP requests.")
    p.add_argument("--mock-count", type=int, default=5, help="Records to emit for mock source.")
    p.add_argument(
        "--arbeitnow-pages",
        type=int,
        default=1,
        help="For --source arbeitnow: how many API pages to fetch (each page is many jobs).",
    )
    p.add_argument(
        "--arbeitnow-start-page",
        type=int,
        default=1,
        help="For --source arbeitnow: first page number (API uses 1-based page=).",
    )
    p.add_argument(
        "--arbeitnow-visa",
        choices=["true", "false"],
        default=None,
        help="For --source arbeitnow: optional filter visa_sponsorship (omit for all jobs).",
    )
    p.add_argument(
        "--arbeitnow-from-json",
        type=Path,
        default=None,
        metavar="PATH",
        help=(
            "For --source arbeitnow: read API response from this file (saved from browser) instead of HTTP. "
            "File must be JSON with a top-level 'data' array of jobs."
        ),
    )
    args = p.parse_args(argv)

    client = PoliteHttpClient(min_delay_s=args.delay)
    try:
        if args.source == "mock":
            src = MockMessyJobsSource(client, count=args.mock_count)
        elif args.source == "arbeitnow":
            visa: bool | None = None if args.arbeitnow_visa is None else args.arbeitnow_visa == "true"
            src = ArbeitnowJobBoardSource(
                client,
                pages=args.arbeitnow_pages,
                start_page=args.arbeitnow_start_page,
                visa_sponsorship=visa,
                snapshot_path=args.arbeitnow_from_json,
            )
        else:
            p.error(f"Unknown source {args.source!r}")

        out_is_stdout = str(args.out) == "-"
        stream = sys.stdout if out_is_stdout else None
        for rec in src.iter_records():
            d = rec.to_dict()
            if out_is_stdout:
                assert stream is not None
                write_jsonl_stream(stream, d)
            else:
                append_jsonl(args.out, d)
    finally:
        client.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
