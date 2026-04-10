# Using Arbeitnow (real data) instead of mock

Arbeitnow exposes a **free, no-API-key** job board API. This project calls it and writes the same **bronze JSONL** shape as the mock source (one line per job).

- API overview: [Arbeitnow Job Board API](https://www.arbeitnow.com/blog/job-board-api)
- Terms appear in the JSON `meta` field: do **not** hammer the API; keep **reasonable** page counts and delays; **link back** to Arbeitnow when you publish dashboards or derived datasets.

### If Python gets HTTP 403 (very common)

Arbeitnow is behind **Cloudflare**. Scripts often get **403** and HTML titled **“Just a moment…”** instead of JSON. **Your code is not wrong** — the edge is challenging non-browser clients.

**Reliable fix — use a JSON snapshot from your browser:**

1. Open this in **Chrome/Firefox** (while logged in or not — usually works):  
   `https://www.arbeitnow.com/api/job-board-api?page=1`
2. You should see **raw JSON** on the page.
3. **Save** the page: `File → Save As…` → e.g. `arbeitnow_page1.json` (or copy the whole response from DevTools → Network → the request → Response → save to file).
4. Run ingestion **from the file** (no HTTP):

```bash
PYTHONPATH=. python -m scraper.cli \
  --source arbeitnow \
  --arbeitnow-from-json path/to/arbeitnow_page1.json \
  --out data/raw/arbeitnow_jobs.jsonl
```

5. To test the pipeline without the real API, use the tiny fixture:  
   `data/examples/arbeitnow_snapshot_minimal.json`

---

## Step 1 — No code changes needed (already wired)

The repo includes:

- `scraper/sources/arbeitnow.py` — calls `https://www.arbeitnow.com/api/job-board-api`
- `scraper/cli.py` — `--source arbeitnow` plus pagination / visa flags

Activate your venv, install deps, then run from **`job_tracker/`** root:

```bash
PYTHONPATH=. python -m scraper.cli \
  --source arbeitnow \
  --arbeitnow-pages 1 \
  --delay 2 \
  --out data/raw/arbeitnow_jobs.jsonl
```

**What this does**

- Fetches API **page=1** (and more pages if you increase `--arbeitnow-pages`).
- Writes **one JSONL line per job** (not one line per HTTP response).
- Each line is still a `RawFetchRecord`: metadata columns + **`body_text`** = JSON string of that job (`title`, `company_name`, `url`, `description`, …).

---

## Step 2 — Useful flags

| Flag | Meaning |
|------|--------|
| `--arbeitnow-pages 3` | Fetch 3 pages in sequence (`start_page`, `start_page+1`, …). |
| `--arbeitnow-start-page 2` | Start at page 2 (1-based, same as the API). |
| `--arbeitnow-visa true` | Adds `visa_sponsorship=true` to the query (when the API supports it). |
| `--arbeitnow-visa false` | Adds `visa_sponsorship=false`. |
| `--arbeitnow-from-json PATH` | **Skip HTTP**; read the same JSON shape the API returns (must include top-level `data` array). Use when Cloudflare blocks Python. |
| `--delay 2` | Seconds between HTTP calls (polite; use especially if `pages` > 1). |

Example: first two pages, slower requests:

```bash
PYTHONPATH=. python -m scraper.cli --source arbeitnow \
  --arbeitnow-pages 2 --delay 2 \
  --out data/raw/arbeitnow_jobs.jsonl
```

---

## Step 3 — Check the file

- **Success:** many lines; `http_status` **200**; `body_text` is job JSON (parse with `json.loads` twice: outer line, then inner `body_text`).
- **Failure:** you may see **one** line with `"error": "non_200"` and `http_status` **403** — see troubleshooting below.

Quick check:

```bash
head -n 1 data/raw/arbeitnow_jobs.jsonl | python3 -c "import json,sys; print(json.loads(sys.stdin.read())['http_status'])"
```

---

## Step 4 — If you were building this from scratch (mental model)

1. Add a class that subclasses `RawSource` and implements `iter_records()`.
2. Inside, use `self._client.get(api_url)` (shared **PoliteHttpClient**).
3. Parse `response.json()`, loop `payload["data"]`, for each job `json.dumps(job)` → `body_text`.
4. Register `--source arbeitnow` in `cli.py` and construct your class.

That is exactly what `arbeitnow.py` + `cli.py` do now.

---

## Troubleshooting: HTTP 403 / “Just a moment…” HTML

Arbeitnow sits behind **Cloudflare**. Many **Python/httpx** requests get **403** with that HTML page. The scraper now sends **browser-like headers** (Referer, Origin, Chrome User-Agent); that may help on some networks but **often is not enough**.

**What works reliably**

- Use **`--arbeitnow-from-json`** with JSON saved from the browser (see the top of this doc).

**Optional**

- Run HTTP mode from a **home** network with **`--delay 2`** and small **`--arbeitnow-pages`**.
- If a row has `"cloudflare_challenge": true` in `extra`, that confirms the block.

**Important:** do not try to defeat Cloudflare or break the site’s terms; the snapshot workflow uses the same JSON your browser already received.

---

## Downstream (Spark / dbt / Kafka)

Same envelope as mock: read JSONL, then parse **`body_text`** to columns, for example:

- `title`, `company_name`, `location`, `remote`, `tags`, `job_types`, `created_at`, `url`, `slug`, `description` (often HTML — clean in Silver).

To stream the same lines to **Kafka** without changing this repo, see **[KAFKA.md](KAFKA.md)**.

---

## Summary

| Goal | Action |
|------|--------|
| Switch off mock | `--source arbeitnow` |
| Reliable ingest under Cloudflare | **`--arbeitnow-from-json`** + browser-saved JSON |
| Quick test | `data/examples/arbeitnow_snapshot_minimal.json` |
| More jobs (HTTP only) | Increase `--arbeitnow-pages`; use `--delay` |
| Visa filter | `--arbeitnow-visa true` or `false` |
| HTTP 403 | Use snapshot workflow; see [Troubleshooting](#troubleshooting-http-403--just-a-moment-html) |
