# Job tracker scraper — deep reference

> **Too dense?** Read **[START_HERE.md](START_HERE.md)** first. It uses plain language for data engineers and explains the same project without advanced Python.

This document explains **what the scraper package does**, **how execution flows from the CLI to disk**, and **what each module is for**. It complements the root [README.md](../README.md). For Arbeitnow-specific behavior (Cloudflare, snapshots), see [ARBEITNOW.md](ARBEITNOW.md). For Kafka, see [KAFKA.md](KAFKA.md).

---

## Table of contents

1. [Big picture](#1-big-picture)
2. [End-to-end path](#2-end-to-end-path-command-to-disk)
3. [Why `PYTHONPATH=.`](#3-why-pythonpath)
4. [Entrypoint: `scraper/cli.py`](#4-entrypoint-scraperclipy)
5. [Data shape: `RawFetchRecord`](#5-data-shape-rawfetchrecord)
6. [Mock source: `MockMessyJobsSource`](#6-mock-source-mockmessyjobssource)
7. [Arbeitnow source: `ArbeitnowJobBoardSource`](#7-arbeitnow-source-arbeitnowjobboardsource)
8. [Plug-in contract: `RawSource`](#8-plug-in-contract-rawsource)
9. [Writing output: `scraper/sink.py`](#9-writing-output-scrapersinkpy)
10. [HTTP client: `PoliteHttpClient`](#10-http-client-politehttpclient)
11. [`robots.txt` helper](#11-robotstxt-helper)
12. [Reading one line of JSONL](#12-reading-one-line-of-jsonl)
13. [`if __name__ == "__main__"`](#13-if-__name__-__main__)
14. [HTML template (not wired to CLI)](#14-html-template-not-wired-to-cli)
15. [Suggested next learning steps](#15-suggested-next-learning-steps)

---

## 1. Big picture

The scraper’s job is to produce **bronze** data: **one row per fetched resource**, with **raw body text** (HTML or JSON string) plus **metadata** (URL, status, time, etc.). **Cleaning** (normal titles, salaries, dates) is intentionally **not** done here; that belongs in Spark, dbt, or similar downstream.

The default **`mock`** source **does not use the network**. It generates **messy** JSON so you can practice pipelines safely.

The **`arbeitnow`** source either **GETs** the public Job Board API (with extra browser-like headers in `ARBEITNOW_REQUEST_HEADERS`) or reads a **snapshot file** (`--arbeitnow-from-json`) containing the same JSON shape (`data` array). Cloudflare often blocks HTTP from Python; snapshot mode avoids that.

---

## 2. End-to-end path (command to disk)

```text
You run:  python -m scraper.cli  (with PYTHONPATH=. )
            │
            ▼
cli.py:    parse args → PoliteHttpClient → source (mock | ArbeitnowJobBoardSource)
            │
            ├── mock:     MockMessyJobsSource.iter_records()
            │
            └── arbeitnow: ArbeitnowJobBoardSource.iter_records()
                 ├── snapshot_path set → read JSON file → _yield_jobs_from_payload
                 └── else → GET API per page (with ARBEITNOW_REQUEST_HEADERS) → _yield_jobs_from_payload
            │
            ▼
cli.py:    for each RawFetchRecord → to_dict() → append_jsonl(...) or stdout
            │
            ▼
Disk/stdout: one JSON line per record (JSONL)
```

---

## 3. Why `PYTHONPATH=.`?

Python needs to find the package named `scraper` as a **top-level import** (`import scraper`, `from scraper.x import y`).

When you run from the project root (`job_tracker/`), setting **`PYTHONPATH=.`** means: “also look for packages in **this directory**.” That directory contains the `scraper/` folder, so Python treats `scraper` as a package.

Without that (and without installing the project as a package), imports like `from scraper.http_client import PoliteHttpClient` often fail with `ModuleNotFoundError`.

**Typical invocation:**

```bash
cd /path/to/job_tracker
PYTHONPATH=. python -m scraper.cli --source mock --mock-count 5
PYTHONPATH=. python -m scraper.cli --source arbeitnow --arbeitnow-from-json data/examples/arbeitnow_snapshot_minimal.json --out -
```

---

## 4. Entrypoint: `scraper/cli.py`

The CLI is the **only** module meant to be run directly. It:

1. Parses arguments (`argparse`): `--source mock|arbeitnow`, `--out`, `--delay`, mock- and Arbeitnow-specific flags (see [README.md](../README.md) table).
2. Builds **`PoliteHttpClient(min_delay_s=args.delay)`** (shared; mock does not call HTTP).
3. Instantiates **`MockMessyJobsSource`** or **`ArbeitnowJobBoardSource`** (with `snapshot_path` if `--arbeitnow-from-json` is set).
4. Iterates **`src.iter_records()`**, **`rec.to_dict()`**, then **`append_jsonl`** or **`write_jsonl_stream`**.

Key behaviors:

- **`try` / `finally`**: **`client.close()`** always runs.
- **`--out -`**: stdout instead of a file.
- **Append mode** for file paths.

See `scraper/cli.py` in the repo for the full argument list and branches.

---

## 5. Data shape: `RawFetchRecord`

Defined in `scraper/models.py` as a **`@dataclass`**. One instance = **one bronze row** (one logical fetch).

Fields:

| Field | Meaning |
|--------|--------|
| `source` | e.g. `mock_messy_jobs`, `arbeitnow_api`. |
| `url` | Job or request URL (mock uses `example.invalid`; Arbeitnow uses job `url` or API URL; errors may use `file://`). |
| `http_status` | HTTP status if applicable (mock uses `200`). |
| `content_type` | Response content-type if applicable. |
| `body_text` | **Raw** payload as a string (JSON or HTML). Main payload for downstream parsing. |
| `body_bytes_b64` | Optional; reserved for binary-safe storage (not used by mock). |
| `fetched_at` | UTC timestamp string, auto-filled via `default_factory`. |
| `extra` | e.g. `batch_index`, `page`, `slug`, `error`, `cloudflare_challenge`, `hint`. |

**`to_dict()`** uses `dataclasses.asdict()` so the record can be serialized with **`json.dumps`** as one JSON object.

---

## 6. Mock source: `MockMessyJobsSource`

File: `scraper/sources/mock_jobs.py`. Subclasses **`RawSource`**.

- Implements **`iter_records()`** as a **generator** (`yield`).
- Builds a Python **`payload`** dict (title, location, messy salary, inconsistent dates).
- **`json.dumps(payload)`** → string stored in **`body_text`**.
- Yields **`RawFetchRecord(...)`** per iteration.

**Why nested JSON?** The file line is JSON whose field `body_text` is a **string**. That string **itself** is JSON. This mimics real systems: **envelope** (metadata) + **opaque body** (raw content). Downstream: `json.loads(line)` then `json.loads(record["body_text"])`.

**Intentional mess:** salary may be a dict, a string, `null`, or `{ "text": "competitive" }`; dates alternate between ISO-like and `DD/MM/YYYY` so cleaning layers have real variation.

---

## 7. Arbeitnow source: `ArbeitnowJobBoardSource`

File: `scraper/sources/arbeitnow.py`.

- **`ARBEITNOW_API_BASE`**: `https://www.arbeitnow.com/api/job-board-api`
- **`ARBEITNOW_REQUEST_HEADERS`**: merged into each **`get()`** in HTTP mode (Referer, Origin, Accept, Sec-Fetch-*, Chrome-like User-Agent).
- **`snapshot_path`**: if provided, **`iter_records`** reads the file once and yields via **`_yield_jobs_from_payload`** (no HTTP). File must be a JSON object with a **`data`** array of job objects.
- **HTTP path**: loops pages, **`get(url, headers=ARBEITNOW_REQUEST_HEADERS)`**; on non-200, yields one error row (truncated `body_text`); may set **`extra.cloudflare_challenge`** and **`extra.hint`** when the body looks like a Cloudflare challenge.
- **`_yield_jobs_from_payload`**: shared by HTTP and snapshot; one **`RawFetchRecord` per job** with **`body_text=json.dumps(job)`**.

Details and user steps: [ARBEITNOW.md](ARBEITNOW.md).

---

## 8. Plug-in contract: `RawSource`

File: `scraper/base_source.py`. Abstract base class (**`ABC`**) with:

- **`name`**: string identifier for the source.
- **`__init__(self, client)`**: stores **`PoliteHttpClient`** for subclasses that call **`self._client.get(url)`**.
- **`iter_records()`**: abstract; must yield **`RawFetchRecord`** instances.

Any new source (REST API, HTML list+detail, etc.) should implement **`iter_records()`** the same way so **`cli.py`** stays a thin router.

---

## 9. Writing output: `scraper/sink.py`

- **`append_jsonl(path, record)`**: ensures parent directories exist, serializes **`record`** to one JSON line, opens the file in **`"a"`** (append), writes the line plus newline.
- **`write_jsonl_stream(stream, record)`**: same serialization to a text stream (stdout).

**JSONL** = **JSON Lines**: one JSON value per line, **not** a single JSON array. Streaming tools and Spark often read this format line by line.

**`ensure_ascii=False`**: preserves non-ASCII characters (e.g. **ü**) in UTF-8 files.

---

## 10. HTTP client: `PoliteHttpClient`

File: `scraper/http_client.py`. Wraps **`httpx.Client`**.

- **`DEFAULT_HEADERS`**: includes a **User-Agent** string identifying the bot (customize with your real contact URL/email before production crawling).
- **`_throttle()`**: enforces a **minimum delay** between requests (`min_delay_s`) using monotonic clock and `time.sleep` when needed.
- **`get()`**: decorated with **tenacity** **`@retry`** (limited attempts, exponential backoff with jitter) for transient failures.

The **mock** source does **not** call **`get()`**; it is still passed a client so the **same CLI** can support HTTP sources without a different constructor signature. **Arbeitnow HTTP** passes per-request headers via **`get(url, headers=...)`**; those merge with the client defaults.

---

## 11. `robots.txt` helper

File: `scraper/robots.py`. Function **`allowed_by_robots(user_agent, url, robots_cache)`**:

- Parses the URL’s origin, fetches **`/robots.txt`** for that host (cached per base URL in **`robots_cache`**).
- Returns whether **`rp.can_fetch(user_agent, url)`** allows the request.

**Note:** If **`robots.txt`** cannot be read, the current policy treats that as **allow** (`True`) for local learning. For strict production crawlers, you may want **deny-by-default** instead.

Used by **`HtmlListDetailSource`** in `scraper/sources/html_template.py`, **not** by the mock source.

---

## 12. Reading one line of JSONL

1. Read one line from `data/raw/jobs.jsonl`.
2. **`outer = json.loads(line)`** → dict with keys like `source`, `url`, `body_text`, …
3. **`inner = json.loads(outer["body_text"])`** → job fields (`title`, `company_name`, … for Arbeitnow; mock has messy salary/date fields).

If `body_text` were HTML instead, step 3 would be an HTML parser (e.g. BeautifulSoup), not `json.loads`.

---

## 13. `if __name__ == "__main__"`

At the bottom of `scraper/cli.py`:

```python
if __name__ == "__main__":
    raise SystemExit(main())
```

When you run **`python -m scraper.cli`**, Python loads **`cli.py`** as the main module, so **`__name__`** is `"__main__"` and **`main()`** runs. **`SystemExit(main())`** propagates the integer exit code (0 = success) to the shell.

Importing **`scraper.cli`** from another module does **not** run **`main()`** automatically.

---

## 14. HTML template (not wired to CLI)

File: `scraper/sources/html_template.py` defines **`HtmlListDetailSource`**:

1. Checks **`robots.txt`** for the listing URL.
2. **`GET`** listing page → yields a **`RawFetchRecord`** for the listing HTML.
3. Parses listing HTML with **BeautifulSoup** and a CSS selector to find job detail links.
4. For each allowed detail URL, **`GET`** and yield another **`RawFetchRecord`**.

This class is a **template**: you must set **`LIST_URL`**, **`LIST_ITEM_LINK_SELECTOR`**, and respect the target site’s **Terms of Service**. It is **not** registered in **`cli.py`** `--source` choices yet; to use it, add a new choice and branch in **`main()`**, or instantiate it from another script.

---

## 15. Suggested next learning steps

1. Run **`--out -`** for mock and for **`--arbeitnow-from-json data/examples/arbeitnow_snapshot_minimal.json`**.
2. Add a **Kafka producer** (separate script) — see [KAFKA.md](KAFKA.md).
3. **Silver** in Spark/dbt: parse **`body_text`**, normalize fields (Arbeitnow `description` is often HTML).

---

## File map (quick reference)

| Path | Role |
|------|------|
| `scraper/cli.py` | CLI: args, `mock` / `arbeitnow`, loop, sink. |
| `scraper/models.py` | `RawFetchRecord` dataclass. |
| `scraper/base_source.py` | `RawSource` ABC. |
| `scraper/http_client.py` | `PoliteHttpClient`, retries, throttle. |
| `scraper/robots.py` | `allowed_by_robots`. |
| `scraper/sink.py` | JSONL append / stream write. |
| `scraper/sources/mock_jobs.py` | Mock generator source. |
| `scraper/sources/arbeitnow.py` | Arbeitnow HTTP + snapshot; `ARBEITNOW_REQUEST_HEADERS`. |
| `scraper/sources/html_template.py` | List → detail HTML template (not in CLI). |
| `data/examples/arbeitnow_snapshot_minimal.json` | Fixture for snapshot mode. |

---

*Align with `scraper/*.py` in the repo; [AGENTS.md](../AGENTS.md) summarizes current CLI and contracts.*
