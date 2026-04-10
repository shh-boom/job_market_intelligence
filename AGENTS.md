# Agent context — job_tracker scraper

Quick orientation for **humans and coding agents** editing or extending this repo.

---

## Purpose

- **Ingestion-only**: emit **bronze** rows as **JSONL** (one JSON object per line). Same envelope for every source.
- **`--source mock`**: synthetic messy jobs, **no network** — good for pipeline dev.
- **`--source arbeitnow`**: real jobs from [Arbeitnow Job Board API](https://www.arbeitnow.com/blog/job-board-api) (no API key).
  - **HTTP mode**: `GET https://www.arbeitnow.com/api/job-board-api?page=…` with **`ARBEITNOW_REQUEST_HEADERS`** (browser-like Referer, Origin, Sec-Fetch-*, Chrome User-Agent) merged per request in `arbeitnow.py`.
  - **Cloudflare**: many clients get **403** + HTML “Just a moment…”. On 403, `extra` may include **`cloudflare_challenge`: true** and a **`hint`** string.
  - **Snapshot mode**: `--arbeitnow-from-json PATH` — read full API-shaped JSON from disk (`top-level "data"` array); **no HTTP**. User saves JSON from a real browser session.
- **Silver/Gold, warehouse tables, ML, Streamlit, Airflow DAGs, Kafka producers** are **out of scope** for the `scraper` package unless explicitly added elsewhere.

---

## How to run

From repo root **`job_tracker/`**:

```bash
source .venv/bin/activate   # optional
pip install -r requirements.txt
```

```bash
# Mock
PYTHONPATH=. python -m scraper.cli --source mock --mock-count 5 --out data/raw/jobs.jsonl

# Arbeitnow HTTP (may 403)
PYTHONPATH=. python -m scraper.cli --source arbeitnow --arbeitnow-pages 1 --delay 2 --out data/raw/arbeitnow_jobs.jsonl

# Arbeitnow from browser-saved JSON (reliable under Cloudflare)
PYTHONPATH=. python -m scraper.cli --source arbeitnow \
  --arbeitnow-from-json data/raw/arbeitnow_page1.json \
  --out data/raw/arbeitnow_jobs.jsonl

# Fixture (no network)
PYTHONPATH=. python -m scraper.cli --source arbeitnow \
  --arbeitnow-from-json data/examples/arbeitnow_snapshot_minimal.json --out -
```

- **`PYTHONPATH=.`** — required for `import scraper` when not installed as a package.
- **`--out -`** — JSONL to stdout.
- **Append behavior** — `sink.append_jsonl` opens with `"a"`; repeated runs grow the file unless you rotate paths or delete.

---

## CLI reference (`scraper/cli.py`)

| Argument | When | Description |
|----------|------|-------------|
| `--source` | always | `mock` \| `arbeitnow` (default `mock`) |
| `--out` | always | Path to JSONL or `-` for stdout (default `data/raw/jobs.jsonl`) |
| `--delay` | always | `PoliteHttpClient.min_delay_s` (default `1.0`) |
| `--mock-count` | mock | Rows to emit (default `5`) |
| `--arbeitnow-pages` | arbeitnow | Consecutive pages to fetch via HTTP (default `1`; ignored if `--arbeitnow-from-json` set) |
| `--arbeitnow-start-page` | arbeitnow | First page index (default `1`) |
| `--arbeitnow-visa` | arbeitnow | `true` \| `false` → query param `visa_sponsorship` |
| `--arbeitnow-from-json` | arbeitnow | If set, **`ArbeitnowJobBoardSource.snapshot_path`** — parse file, yield one record per job in `data` |

---

## Data contract (`RawFetchRecord` — `scraper/models.py`)

Do **not** change field names without updating downstream consumers.

| Field | Meaning |
|--------|--------|
| `source` | e.g. `mock_messy_jobs`, `arbeitnow_api` |
| `url` | Job or request URL; snapshot mode may use `file://…` only for error rows |
| `http_status`, `content_type` | From HTTP when applicable; snapshot success uses `200` / `application/json` |
| `body_text` | **Opaque payload string** — inner job JSON (mock / Arbeitnow) for consumers to `json.loads` |
| `body_bytes_b64` | Reserved; usually `null` |
| `fetched_at` | UTC ISO timestamp |
| `extra` | e.g. `batch_index`, `page`, `slug`, `error`, `cloudflare_challenge`, `hint` |

**Envelope pattern:** outer line = metadata + `body_text` string; inner job = parse `body_text`.

---

## Code layout

| Path | Role |
|------|------|
| `scraper/cli.py` | Argparse, builds `PoliteHttpClient` + source, loop → `sink` |
| `scraper/models.py` | `RawFetchRecord`, `to_dict()` |
| `scraper/base_source.py` | `RawSource` ABC |
| `scraper/sink.py` | `append_jsonl`, `write_jsonl_stream` |
| `scraper/http_client.py` | `PoliteHttpClient`, default bot User-Agent; throttle + tenacity retries |
| `scraper/robots.py` | `allowed_by_robots` |
| `scraper/sources/mock_jobs.py` | `MockMessyJobsSource` |
| `scraper/sources/arbeitnow.py` | `ArbeitnowJobBoardSource`, `ARBEITNOW_API_BASE`, `ARBEITNOW_REQUEST_HEADERS`, `_yield_jobs_from_payload`, snapshot + HTTP branches |
| `scraper/sources/html_template.py` | `HtmlListDetailSource` — **not** wired to CLI |
| `data/raw/` | Typical outputs / user-provided API snapshots |
| `data/examples/` | Test fixtures |
| `docs/START_HERE.md` | DE-friendly overview |
| `docs/ARBEITNOW.md` | Arbeitnow usage, Cloudflare, snapshot steps |
| `docs/KAFKA.md` | JSONL → Kafka patterns (no code in repo) |
| `docs/PROJECT_DEEP_DIVE.md` | Deeper Python walkthrough |

---

## Extending (checklist)

1. New **`RawSource`**: implement `iter_records()` → yield `RawFetchRecord`.
2. **`cli.py`**: add `--source` choice and constructor args.
3. HTTP: prefer shared `PoliteHttpClient`; respect ToS / `robots.txt` for crawlers; do **not** bypass Cloudflare or abuse APIs.
4. Keep bronze **raw**; normalize in Spark/dbt.

---

## Dependencies

- `requirements.txt`: `httpx`, `beautifulsoup4`, `tenacity`
- Python **3.10+**

---

## Conventions

- Scope changes to ingestion + agreed schema unless the user expands scope.
- For prod-style runs, prefer **partitioned paths** (e.g. `data/raw/dt=YYYY-MM-DD/...`) in orchestration rather than one ever-growing file.
- After behavior changes, update **README**, **AGENTS**, and the relevant **docs/** file.

---

## Quick tests

```bash
PYTHONPATH=. python -m scraper.cli --source mock --mock-count 2 --out -
PYTHONPATH=. python -m scraper.cli --source arbeitnow --arbeitnow-from-json data/examples/arbeitnow_snapshot_minimal.json --out -
```

Each line must be valid JSON with `source`, `body_text`, `fetched_at`, etc.

---

## Related docs

- [README.md](README.md) — entry point + doc map
- [docs/PROJECT_NAVIGATION.md](docs/PROJECT_NAVIGATION.md) — entry point, packages, deps, `.pyc` / `__pycache__`
- [docs/NEW_TO_PYTHON.md](docs/NEW_TO_PYTHON.md) — beginners: reading order + Python concepts
- [docs/START_HERE.md](docs/START_HERE.md)
- [docs/ARBEITNOW.md](docs/ARBEITNOW.md)
- [docs/KAFKA.md](docs/KAFKA.md)
- [docs/PROJECT_DEEP_DIVE.md](docs/PROJECT_DEEP_DIVE.md)
