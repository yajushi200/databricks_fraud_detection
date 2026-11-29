# 0004: A new source column stopped the Auto Loader stream twice

| | |
|---|---|
| Date | 2026-11-29 |
| Test table | `dev_fraud_detection.bronze.transactions_drift_test` (isolated, not the real bronze table) |
| Test folder | `/Volumes/dev_fraud_detection/landing/raw_data/drift_test/` |
| Checkpoint | `/Volumes/dev_fraud_detection/ops/checkpoints/drift_test/` |
| Task | W1-4 bronze ingestion (refs #10) |
| Type | Planned break-it: schema drift |
| Impact | None on real data. The test stream stopped until the writer was allowed to evolve |

## What happened

I made two small files from September 2019 transactions:
`drift_1_normal.csv` (100 rows, the usual 12 columns) and
`drift_2_extra_col.csv` (the next 100 rows plus a new column, `device_type = "mobile"`).

1. **Bonus finding:** I first started the stream before the upload had landed. It failed with
   `CF_EMPTY_DIR_FOR_SCHEMA_INFERENCE`: Auto Loader cannot infer a schema from an empty folder.
2. File 1 loaded normally: 100 rows, 15 columns (12 + `_ingested_at`, `_source_file`, `_rescued_data`).
3. I added file 2. **Prediction:** the new values would go into `_rescued_data`.
   **Observed:** the stream failed with `UNKNOWN_FIELD_EXCEPTION.NEW_FIELDS_IN_FILE ... [device_type]`,
   "which can be fixed by an automatic retry".
4. I re-ran it. It failed again, with a different error: `DELTA_METADATA_MISMATCH`.
   The table schema had 15 columns; the data schema had 16.

## Why

Schema evolution in a stream has two halves:

| Side | What happened |
|---|---|
| **Reader** (Auto Loader) | The default mode, `addNewColumns`, fails once on purpose, saves the new column in the schema location, and reads it on the next run. This worked. |
| **Writer** (Delta table) | Delta enforces its own schema and rejects data with an unexpected column unless the write allows schema merging. The stream did not allow it. |

My prediction was wrong because `_rescued_data` only receives new columns in `rescue` mode
(`cloudFiles.schemaEvolutionMode = rescue`), where the schema never changes and the stream never fails.

## How it was detected

The stream failed loudly both times, with the column name and the file path in the error.
That is the intended behaviour: a source changing shape is an event someone should notice.

## Fix

Allowed the writer to evolve the table schema (a writer option, after `.writeStream`):

```python
.writeStream
.option("mergeSchema", "true")
```

Result: 200 rows, 16 columns. `device_type` was appended at the end, `mobile` for file 2's
100 rows and `NULL` for file 1's 100 rows. Both failed runs had committed nothing, so file 2
was loaded exactly once: a failed micro-batch is all-or-nothing.

If automatic schema migration is blocked on the compute, the alternative is
`ALTER TABLE ... ADD COLUMN device_type STRING` and then re-running the stream.

## Prevention and decisions

- In production, a Lakeflow Job with retries handles the expected first failure automatically,
  while the failure still shows up in the run history.
- Auto Loader cannot start on an empty folder by inference. For a new feed, provide the schema
  explicitly (`.schema(...)` or `cloudFiles.schemaHints`).
- Open decision for the real bronze stream (ADR update): allow evolution with `mergeSchema`
  (bronze keeps everything as received, silver enforces the contract), or keep it strict and
  use `rescue` mode. To decide before the pipeline is scheduled.
- Lakeflow Declarative Pipelines handle both halves of schema evolution, one reason silver uses them.

## What I learned

- A new column is handled on two sides: the reader's schema and the table's schema.
- Delta schema enforcement protects tables from silent shape changes.
- `addNewColumns` promotes new columns to real columns; `rescue` keeps them in `_rescued_data`.
- Failed batches write nothing, so retries do not duplicate data.
- Reader options go before `.load()`; writer options go after `.writeStream`.