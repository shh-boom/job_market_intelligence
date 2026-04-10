# New to Python? How this project works and where to start

This guide assumes you know **very basic** Python (variables, `if`, `for`, functions, lists, dicts) and explains **what this repo is doing** and **which file to open first**.

---

## 1. What is this project, in everyday words?

Imagine you want a **notebook** where each **line** is one **job** (or one “thing we downloaded”), with a fixed set of columns: where it came from, the URL, the time, and the **raw text** of the job.

This project is a **small program** that **fills that notebook**:

- It does **not** clean or analyze the jobs in depth (that would be a later step with SQL, Spark, etc.).
- It **creates lines** in a text file called **JSONL**: “JSON Lines” = **one JSON object per line**.

So the **product** of this project is mostly: **a growing text file** like `data/raw/jobs.jsonl`.

---

## 2. The two “modes” of data

1. **`mock`** — The program **invents** fake jobs inside Python. **No internet.** Good while you learn.
2. **`arbeitnow`** — The program gets **real** job data from the **Arbeitnow** public API, **or** reads a **JSON file** you saved from your browser (when the website blocks simple Python requests).

Both modes write **the same kind of line** to the file, so other tools always see the same shape.

---

## 3. Tiny Python ideas you will see here

You do **not** need to master these first. Skim this table; refer back when you see the word in code.

| Idea | One-line meaning |
|------|------------------|
| **Module** | A `.py` file (e.g. `cli.py`). |
| **Package** | A folder with `__init__.py` and other modules (here: folder `scraper/`). |
| **`import`** | “Use code from another file.” |
| **Class** | A blueprint for objects with data + methods (e.g. `RawFetchRecord`). |
| **`def`** | Defines a function. |
| **`if` / `elif` / `else`** | Chooses which branch runs (e.g. mock vs arbeitnow). |
| **`for` loop** | Repeats work for each item (e.g. each job record). |
| **`try` / `finally`** | `finally` runs even if something fails — here it **closes** the HTTP client. |
| **Method** | A function attached to a class (`rec.to_dict()`). |
| **`@dataclass`** | Shortcut to define a class that mostly holds **named fields** (like a row). |
| **Generator / `yield`** | A function that **produces values one by one** instead of building a huge list in memory. |

You can learn these **while** reading the files below.

---

## 4. Where to start reading (order matters)

### Step A — Run it once (no reading required)

From the folder that contains `scraper/` (the project root):

```bash
PYTHONPATH=. python -m scraper.cli --source mock --mock-count 2 --out -
```

- **`PYTHONPATH=.`** — Tells Python: “the `scraper` package is in **this folder**.”
- **`python -m scraper.cli`** — Runs the module `scraper/cli.py` as the main program.
- **`--out -`** — Prints to the screen instead of a file.

You should see **two long lines** of JSON. That is the **output** of the whole project.

---

### Step B — File 1: `scraper/cli.py` (the **front door**)

**Start here.** This file answers: *What happens when I run the command?*

Read from **top to bottom**:

1. **`import ...`** — Brings in tools from other files (`Path`, `argparse`, your own `scraper` modules).
2. **`def main(...)`** — The real program:
   - **`argparse`** builds the “menu” of flags (`--source`, `--out`, etc.) and puts values in **`args`**.
   - **`PoliteHttpClient(...)`** — Object used for **HTTP** (Arbeitnow). Mock does not use it much, but the same object is always created for simplicity.
   - **`if args.source == "mock":`** — Picks **which data source** object to build.
   - **`for rec in src.iter_records():`** — **Loop**: each `rec` is one **row** ready to write.
   - **`rec.to_dict()`** — Turns the row into a Python **dictionary** so it can become JSON text.
   - **`append_jsonl`** or **`write_jsonl_stream`** — Writes **one line** to a file or the terminal.
3. **`if __name__ == "__main__":`** — “Only run `main()` when this file is executed directly, not when someone just imports it.”

Until `cli.py` makes sense at a high level, **do not worry** about every detail in other files.

---

### Step C — File 2: `scraper/models.py` (the **shape of one row**)

This file defines **`RawFetchRecord`**: the **column names** and types for **one line** of output.

- **`@dataclass`** — Python generates `__init__` and a nice string representation for you.
- **Fields** like `source`, `url`, `body_text` — These become **keys** in the JSON on each line.
- **`to_dict()`** — Converts the dataclass to a plain **`dict`**, which is easy to turn into JSON.

**Important idea:** **`body_text`** is a **string**. Often that string **itself** contains JSON (the inner job). So you have **JSON inside JSON** — like an **envelope** (outer) and a **letter** (inner).

---

### Step D — File 3: `scraper/sink.py` (writing to disk)

Very small file:

- Opens a file in **append** mode (`"a"`).
- Writes **one** JSON object + **newline** per call.

This is why running the script **many times** makes the file **longer** instead of replacing it.

---

### Step E — File 4: `scraper/sources/mock_jobs.py` (fake data)

This is the **easiest** “source” to read:

- **Class** `MockMessyJobsSource` — Knows how to create fake jobs.
- **`iter_records`** — Uses **`yield`**: each time the loop in `cli.py` asks for the next item, this function **produces one** `RawFetchRecord`.

Trace the path: **`cli.py`** → **`MockMessyJobsSource.iter_records()`** → **`RawFetchRecord`** → **`sink`**.

---

### Step F — File 5: `scraper/base_source.py` (a **contract**)

Defines **`RawSource`**: “Every source must implement **`iter_records`**.”

This is an **abstract** idea: mock and Arbeitnow **both** promise the same interface, so **`cli.py`** can treat them the same in the `for` loop.

---

### Step G — File 6: `scraper/http_client.py` (HTTP helper)

Wraps **`httpx`** (HTTP library):

- Waits between requests (**polite**).
- Retries on transient failures.

Read this **after** you understand `cli.py` and mock.

---

### Step H — File 7: `scraper/sources/arbeitnow.py` (real jobs)

More moving parts:

- **HTTP path:** builds URL with `page=`, calls **`get`** with special **headers** (browser-like).
- **Snapshot path:** reads a **file** you saved; no HTTP.
- **`_yield_jobs_from_payload`** — Shared logic: take API JSON, loop **`data`**, emit one record per job.

Read this when you are comfortable with **`mock_jobs.py`** and **`http_client.py`**.

---

### Step I — Later: `scraper/sources/html_template.py`

**Template** for scraping HTML (list page → job pages). **Not** connected to the CLI yet. Open it when you study web scraping patterns, not on day one.

---

## 5. How the pieces connect (picture in words)

```text
You type a command
       ↓
cli.py  reads flags, picks mock or arbeitnow
       ↓
That source’s  iter_records()  yields one RawFetchRecord at a time
       ↓
cli.py  calls  to_dict()  then  sink  writes one JSON line
       ↓
File on disk (or terminal) has many lines = many jobs
```

---

## 6. What you should **not** stress about at first

- Every line of **`arbeitnow.py`** on the first read.
- **`robots.py`** and **`html_template.py`** until you care about real HTML crawling.
- **Kafka, Spark, dbt** — this repo only **prepares a file**; those tools are **next** in your learning path.

---

## 7. Other docs in this repo (when you are ready)

| Doc | Use when |
|-----|----------|
| [START_HERE.md](START_HERE.md) | You think like a **data engineer** more than a Python student |
| [README.md](../README.md) | Commands and flag table |
| [ARBEITNOW.md](ARBEITNOW.md) | Real data + browser snapshot + 403 / Cloudflare |
| [PROJECT_DEEP_DIVE.md](PROJECT_DEEP_DIVE.md) | Deeper technical walkthrough |
| [AGENTS.md](../AGENTS.md) | Quick reference for people maintaining the code |

---

## 8. Suggested practice order

1. Change **`--mock-count`** and see more/fewer lines.
2. Open **`mock_jobs.py`** and change a fake **title** string; run again and see it in the output.
3. Read **`models.py`** and match each field name to what you see in the JSON line.
4. Only then open **`arbeitnow.py`** and follow one HTTP request in your head.

Learning Python **through** a small real project is normal: you re-read the same files many times; each pass makes more sense.
