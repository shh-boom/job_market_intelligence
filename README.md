# Job tracker (raw ingestion)

Small Python tool that writes **bronze** job-like rows as **JSONL** (one JSON object per line). Use the file (or stdout) as landing input for **Spark, Kafka, Airflow, warehouse loads, dbt** (transformations happen downstream).

## Documentation map

| Doc | Audience |
|-----|----------|
| **[docs/PROJECT_NAVIGATION.md](docs/PROJECT_NAVIGATION.md)** | **Entry point, packages, `requirements.txt`, `.pyc` / `__pycache__`** |
| **[docs/NEW_TO_PYTHON.md](docs/NEW_TO_PYTHON.md)** | **Learning Python** — what the code does, reading order, basic concepts |
| **[docs/START_HERE.md](docs/START_HERE.md)** | Data engineers — plain language, minimal Python |
| **[docs/ARBEITNOW.md](docs/ARBEITNOW.md)** | Real jobs via Arbeitnow API + **browser snapshot** when Cloudflare blocks Python |
| **[docs/KAFKA.md](docs/KAFKA.md)** | How JSONL maps to Kafka **without** changing this repo |
| **[docs/PROJECT_DEEP_DIVE.md](docs/PROJECT_DEEP_DIVE.md)** | Python modules and execution flow |
| **[AGENTS.md](AGENTS.md)** | Agents / maintainers — contracts, layout, CLI flags |

## Setup

```bash
cd job_tracker
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Always run CLI from repo root with **`PYTHONPATH=.`** so `import scraper` works.

## Quick run — mock (offline)

```bash
PYTHONPATH=. python -m scraper.cli --source mock --mock-count 5 --out data/raw/jobs.jsonl
```

## Quick run — Arbeitnow

**HTTP** (may return **403** — Cloudflare often blocks scripted clients):

```bash
PYTHONPATH=. python -m scraper.cli --source arbeitnow --arbeitnow-pages 1 --delay 2 --out data/raw/arbeitnow_jobs.jsonl
```

**Recommended when HTTP fails:** save JSON from the browser (`https://www.arbeitnow.com/api/job-board-api?page=1`), then:

```bash
PYTHONPATH=. python -m scraper.cli \
  --source arbeitnow \
  --arbeitnow-from-json data/raw/arbeitnow_page1.json \
  --out data/raw/arbeitnow_jobs.jsonl
```

**Fixture (no network):** `data/examples/arbeitnow_snapshot_minimal.json`

Details: **[docs/ARBEITNOW.md](docs/ARBEITNOW.md)**.

## CLI flags (reference)

| Flag | Sources | Meaning |
|------|---------|--------|
| `--source` | all | `mock` (default) or `arbeitnow` |
| `--out` | all | Output JSONL path, or `-` for stdout |
| `--delay` | all | Minimum seconds between HTTP requests (Arbeitnow HTTP; mock ignores) |
| `--mock-count` | mock | Number of synthetic rows |
| `--arbeitnow-pages` | arbeitnow | Pages to fetch over HTTP (ignored if `--arbeitnow-from-json` set) |
| `--arbeitnow-start-page` | arbeitnow | First page number (1-based) |
| `--arbeitnow-visa` | arbeitnow | `true` / `false` → API `visa_sponsorship` query param |
| `--arbeitnow-from-json` | arbeitnow | Path to saved API JSON (`data` array); **no HTTP** |

**Note:** File output **appends** each run. Use a new `--out` path or delete the file for a clean run.

## Repo layout (data)

- `data/raw/` — typical landing files (e.g. `jobs.jsonl`, `arbeitnow_jobs.jsonl`, browser-saved `arbeitnow_page1.json`)
- `data/examples/` — small fixtures (e.g. `arbeitnow_snapshot_minimal.json`)

## Dependencies

`httpx`, `beautifulsoup4`, `tenacity` — see `requirements.txt`. Python **3.10+**.
