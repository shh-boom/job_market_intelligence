# Start here — plain English for data engineers

What this repo does, how to run it, and how it plugs into **Airflow / Spark / dbt / Kafka** — without needing advanced Python.

**Brand new to Python?** Start with **[NEW_TO_PYTHON.md](NEW_TO_PYTHON.md)** (guided reading order + tiny concept glossary).

---

## 1. One sentence

A small **ingestion CLI** writes **raw job-like rows** to **JSONL** (one JSON object per line). You can use **fake data** (`mock`) or **real jobs** from **Arbeitnow** (HTTP or a **browser-saved JSON file** when Cloudflare blocks Python).

---

## 2. Map to what you already know

| Idea | Here |
|------|------|
| **Bronze / landing** | Files under `data/raw/*.jsonl` (or another `--out` path) |
| **One row per event** | One **line** in the file |
| **Silver / Gold** | **Not in this repo** — Spark, dbt, warehouse |
| **ELT** | This tool = **Extract** (+ land to file). **Load/Transform** elsewhere |

---

## 3. What each output line contains

Same **envelope** for mock and Arbeitnow:

- **`source`** — `mock_messy_jobs` or `arbeitnow_api`
- **`url`** — job URL or request URL
- **`http_status`**, **`content_type`**
- **`body_text`** — **string** holding the **inner** job JSON (your pipeline parses this again)
- **`fetched_at`**, **`extra`** (indexes, page, slug, errors, Cloudflare hints, …)

**Why `body_text` is a string inside JSON?** Stable outer schema; inner payload stays opaque until Silver.

---

## 4. Folder map (plain)

| Path | Meaning |
|------|--------|
| `scraper/cli.py` | Command-line “menu” |
| `scraper/models.py` | Column names for one row |
| `scraper/sink.py` | Append one line to JSONL |
| `scraper/http_client.py` | HTTP with delay + retries |
| `scraper/sources/mock_jobs.py` | Fake messy jobs |
| `scraper/sources/arbeitnow.py` | Real API: HTTP + **optional file snapshot** |
| `scraper/sources/html_template.py` | HTML pattern — **not** on the CLI yet |
| `data/raw/` | Where people usually write `jobs.jsonl`, `arbeitnow_jobs.jsonl`, `arbeitnow_page1.json` |
| `data/examples/` | Tiny test JSON (e.g. `arbeitnow_snapshot_minimal.json`) |

---

## 5. What to run

Setup once:

```bash
cd /path/to/job_tracker
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

**Mock:**

```bash
PYTHONPATH=. python -m scraper.cli --source mock --mock-count 5 --out data/raw/jobs.jsonl
```

**Arbeitnow via HTTP** (often **403** from Cloudflare — then use snapshot below):

```bash
PYTHONPATH=. python -m scraper.cli --source arbeitnow --arbeitnow-pages 1 --delay 2 --out data/raw/arbeitnow_jobs.jsonl
```

**Arbeitnow via saved JSON** (open the API URL in a browser, save as `arbeitnow_page1.json`):

```bash
PYTHONPATH=. python -m scraper.cli --source arbeitnow \
  --arbeitnow-from-json data/raw/arbeitnow_page1.json \
  --out data/raw/arbeitnow_jobs.jsonl
```

**Test without network:**

```bash
PYTHONPATH=. python -m scraper.cli --source arbeitnow \
  --arbeitnow-from-json data/examples/arbeitnow_snapshot_minimal.json --out -
```

**`PYTHONPATH=.`** — tell Python the `scraper` package lives in the current folder.

**Useful:** `--out -` → print lines; `--mock-count N`; for Arbeitnow HTTP: `--arbeitnow-pages`, `--arbeitnow-start-page`, `--arbeitnow-visa true|false`.

Full Arbeitnow + 403 help: **[ARBEITNOW.md](ARBEITNOW.md)**.

---

## 6. Flow in plain steps

**Mock:** CLI → mock source builds fake dict → `json.dumps` into `body_text` → append line.

**Arbeitnow HTTP:** CLI → GET API (with browser-like headers) → for each item in `data[]`, one line.

**Arbeitnow snapshot:** CLI → read file → same loop over `data[]` → no HTTP.

---

## 7. Python words (optional)

| Term | Meaning |
|------|--------|
| **dataclass** | Named fields for one row |
| **yield / generator** | Produce rows one at a time |
| **ABC** | “Every source must implement the same method” |
| **argparse** | `--flags` on the command line |
| **httpx** | HTTP library used for Arbeitnow HTTP mode |

---

## 8. Next steps: Airflow, Spark, dbt, Kafka

- **Airflow**: schedule the same shell command; consider **dated paths** instead of one endless append-only file.
- **Spark**: read JSONL → `from_json(body_text, schema)` → Silver.
- **dbt**: usually on warehouse tables → load JSONL (or Kafka → warehouse) first.
- **Kafka**: each JSONL line ≈ one message value; see **[KAFKA.md](KAFKA.md)** — **no change** to this scraper required.

---

## 9. FAQ

**Why mock?** Safe dev without sites or keys.

**Why does my file keep growing?** We **append**. Delete the file or use a new `--out` for a clean test.

**Why 403 on Arbeitnow?** **Cloudflare**. Use **`--arbeitnow-from-json`** with browser-saved JSON — see **[ARBEITNOW.md](ARBEITNOW.md)**.

---

## 10. More detail

- **[PROJECT_DEEP_DIVE.md](PROJECT_DEEP_DIVE.md)** — modules and code flow  
- **[../README.md](../README.md)** — doc index and CLI table  
- **[../AGENTS.md](../AGENTS.md)** — maintainer / agent context  
