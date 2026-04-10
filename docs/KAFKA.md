# Sending JSONL to Kafka (no scraper code changes)

This repo **only writes JSONL** (or stdout). Kafka is **outside** the `scraper` package.

---

## Mental model

- **One JSONL line** = one **`RawFetchRecord`** as JSON = **one Kafka message value** (UTF-8 string).
- Put messages on a topic (e.g. `jobs.bronze`). Optional **key**: `slug`, `url`, or hash for partitioning.

---

## Typical patterns

1. **Separate producer script** (after the CLI runs): read `data/raw/*.jsonl` line by line → `producer.send(topic, value=line.encode())` (or use a JSON serializer).
2. **Same process, two sinks**: a small wrapper imports `iter_records()` and both appends to file and produces to Kafka (still no change to `scraper/` if the wrapper is another module).
3. **Airflow**: Task A runs `python -m scraper.cli ...`; Task B runs a producer reading the new file or stdin pipe.
4. **Kafka Connect**: FileStream connector or custom source reading newline-delimited files (ops-heavy; good for prod).

---

## Consumers

- **Spark Structured Streaming**: `readStream` Kafka → parse `value` as JSON → explode `body_text` in Silver.
- **Flink / ksqlDB**: analogous JSON parsing on the message value.

---

## Config you will need

- Broker bootstrap servers, topic name, serializers (String/JSON), and if applicable **SASL/SSL**.

This project does **not** ship a Kafka producer dependency; add `kafka-python` or `confluent-kafka` in a separate tool or folder if you implement one.
