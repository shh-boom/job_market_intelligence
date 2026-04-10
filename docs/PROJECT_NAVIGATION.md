# Navigating this repository

For people who already know Python — **entry points**, **layout**, **dependencies**, and **`__pycache__` / `.pyc`**.

---

## 1. Is this one app or many “systems”?

This repo is a **single Python application**: a **CLI** that writes **JSONL**. There is **no** separate API server, database, or microservice in the codebase.

**Outside** this repo (your choice later): Kafka, Spark, Airflow, a warehouse, etc. Those are **documented** in `docs/KAFKA.md`, `docs/START_HERE.md`, etc., but **not implemented** here.

---

## 2. Start script / entry point

There is **no** `main.py` at the root. The intended entry is:

```bash
PYTHONPATH=. python -m scraper.cli [flags...]
```

What that does:

| Piece | Meaning |
|--------|--------|
| `python -m scraper.cli` | Run the module `scraper/cli.py` as `__main__` |
| `PYTHONPATH=.` | Put the **current directory** on `sys.path` so `import scraper` resolves (project is not installed as a package unless you `pip install -e .`) |

The actual “start” code is at the **bottom** of `scraper/cli.py`:

```python
if __name__ == "__main__":
    raise SystemExit(main())
```

So **`scraper/cli.py`** is the **only** module designed to be the process entrypoint. Everything else is **imported** by it or by those imports.

**Alternative:** from repo root, with `PYTHONPATH` set:

```bash
PYTHONPATH=. python scraper/cli.py
```

Usually `python -m scraper.cli` is preferred (correct package context).

---

## 3. Package layout (how imports work)

```
job_tracker/                 ← repo root; put this on PYTHONPATH
├── scraper/                 ← Python **package** (directory + __init__.py)
│   ├── __init__.py          ← makes `scraper` importable
│   ├── cli.py               ← entry module when using -m scraper.cli
│   ├── models.py
│   ├── sink.py
│   ├── base_source.py
│   ├── http_client.py
│   ├── robots.py
│   └── sources/             ← subpackage
│       ├── __init__.py
│       ├── mock_jobs.py
│       ├── arbeitnow.py
│       └── html_template.py
├── data/
├── docs/
├── requirements.txt
└── README.md
```

- **`import scraper.http_client`** works when `job_tracker` is on the path and `scraper/__init__.py` exists.
- **`from scraper.sources.mock_jobs import MockMessyJobsSource`** — absolute imports from the package root.

There is **no** `setup.py` / `pyproject.toml` in this repo by default; you run with **`PYTHONPATH=.`** or you could add packaging later (`pip install -e .`).

---

## 4. Dependency packages (`requirements.txt`)

These are **direct** dependencies:

| Package | Role in this project |
|---------|------------------------|
| **httpx** | HTTP client used by `PoliteHttpClient` (`http_client.py`) for Arbeitnow and any future HTTP sources. |
| **beautifulsoup4** | HTML parsing in `html_template.py` (list/detail template). Not used by mock or Arbeitnow JSON path. |
| **tenacity** | Retries with backoff on `PoliteHttpClient.get()` (`@retry` decorator). |

**Transitive** dependencies (installed automatically): e.g. `httpx` pulls in `httpcore`, `certifi`, `anyio`, etc. You normally only pin top-level packages unless you need reproducible builds (`pip freeze`).

**Stdlib only** (no pip): `argparse`, `json`, `sys`, `pathlib`, `abc`, `dataclasses`, `urllib.robotparser`, etc.

---

## 5. What are `.pyc` files and `__pycache__`?

When Python **imports** a `.py` module, it **compiles** it to **bytecode** and can save it as:

```
scraper/__pycache__/cli.cpython-311.pyc
```

| Question | Answer |
|----------|--------|
| **What is `.pyc`?** | Cached **bytecode** (not source). Speeds up **subsequent** imports of the same module. |
| **Who creates it?** | Python automatically, when you run or import code. |
| **Should I edit it?** | **No.** Always edit **`.py`** files. |
| **Can I delete `__pycache__`?** | **Yes.** Safe. Folders/files are recreated on next run. |
| **Commit to git?** | Usually **no** — add `__pycache__/` and `*.pyc` to `.gitignore` (this repo may or may not have that file yet). |

If you see `.pyc` **only** and **missing** `.py` somewhere, something deleted sources — restore `.py` from version control; `.pyc` alone is not the source of truth.

---

## 6. Virtual environment (`.venv`)

If you use `python3 -m venv .venv`, you get an **isolated** install of packages from `requirements.txt`. The venv is **not** the “start script”; it’s just **which Python** and **which site-packages** you use.

Typical:

```bash
source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=. python -m scraper.cli --help
```

---

## 7. Practical navigation checklist

1. **See CLI surface:** `PYTHONPATH=. python -m scraper.cli --help`
2. **Trace execution:** open `scraper/cli.py` → follow imports to `sources/*`, `sink`, `models`.
3. **Find symbols:** IDE “Go to definition” or `rg "class Arbeitnow" scraper`
4. **Run tests manually:** mock and Arbeitnow snapshot (see `README.md` / `docs/ARBEITNOW.md`).

---

## 8. Doc index (orientation)

| Doc | Purpose |
|-----|---------|
| [README.md](../README.md) | Commands + flags |
| [AGENTS.md](../AGENTS.md) | Maintainer/agent contract |
| [ARBEITNOW.md](ARBEITNOW.md) | Arbeitnow + snapshot + 403 |
| [KAFKA.md](KAFKA.md) | Downstream Kafka (no code in repo) |
| [PROJECT_DEEP_DIVE.md](PROJECT_DEEP_DIVE.md) | Module-by-module detail |

---

*This file is about **repo mechanics**. For Python basics, see [NEW_TO_PYTHON.md](NEW_TO_PYTHON.md).*
