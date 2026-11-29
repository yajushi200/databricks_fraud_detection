# 0003: Deleting the Auto Loader checkpoint duplicated bronze.transactions

| | |
|---|---|
| Date | 2026-11-29 |
| Table | `dev_fraud_detection.bronze.transactions` |
| Checkpoint | `/Volumes/dev_fraud_detection/ops/checkpoints/bronze_transactions/_checkpoint` |
| Task | W1-4 bronze ingestion (refs #10) |
| Type | Planned break-it, plus an unplanned wrong-version restore during the fix |
| Impact | 13,073,770 → 26,147,540 rows (every file loaded twice); then briefly 1,029,276 rows after a restore to the wrong version. Dev only, no downstream tables yet |

## What happened

`bronze.transactions` is loaded by Auto Loader (`cloudFiles`, CSV, `availableNow`)
from 116 monthly files (115 initial + August 2019 added as a "new arrival").
Before the break it held 13,073,770 rows, each file loaded once.

I deleted only the checkpoint folder (the schema location was kept) and re-ran the stream:

```powershell
databricks fs rm dbfs:/Volumes/dev_fraud_detection/ops/checkpoints/bronze_transactions/_checkpoint -r --profile free
```

**Prediction:** all 116 files would be reprocessed and the row count would double.
**Observed:** 26,147,540 rows; every file had two different `_ingested_at` values.

## Why

The checkpoint is Auto Loader's only record of which files it has processed. With it
gone, the stream started fresh, treated all 116 files as new, and appended them again.
There was no error or warning: the stream simply created a new checkpoint.

## How it was detected

- The row count was double the expected total.
- The obvious check lied: `count(distinct _source_file)` still returned 116.
- A better check exposed it: grouping by `_source_file` and counting distinct
  `_ingested_at` values showed `times_loaded = 2` for all 116 files.
- `cloud_files_state('<checkpoint path>')` showed the new checkpoint had recorded 116 files.

## Fix (including a mistake)

**Reasoning:** after the duplicate run, the new checkpoint already recorded all 116 files.
So restoring only the table would make the table and the checkpoint agree again, and
the next run would add 0 rows.

**Mistake:** I first restored to version 1, assuming it meant "after the first load".
It was only the first micro-batch of the first run:

| Version | Operation | Rows written | Meaning |
|---|---|---|---|
| 0 | CREATE TABLE | 0 | empty table |
| 1 | STREAMING UPDATE | 1,029,276 | first micro-batch of run 1 (10 files) |
| 2 | STREAMING UPDATE | rest of run 1 | |
| 3 | SET TBLPROPERTIES | 0 | table setting |
| 4 | STREAMING UPDATE | 118,905 | August 2019 (new arrival) |
| 5 | OPTIMIZE | 0 (compaction only) | last good state |
| 6 | STREAMING UPDATE | 1,029,276 | duplicate run starts (same count as v1) |
| 7 | STREAMING UPDATE | rest of duplicate run | |

The table dropped to 1,029,276 rows from 10 files, while the checkpoint still said 116 files
were done. Running the stream in that state would have processed 0 files and silently
left about 12 million rows missing.

**Corrected fix:**
1. Read the history: v4 matched August's 118,905 rows, v5 (OPTIMIZE) changes no data,
   and v6 repeats v1's 1,029,276, so the damage starts at v6.
2. Verified before restoring: `SELECT count(*) ... VERSION AS OF 5` → 13,073,770.
3. `RESTORE TABLE dev_fraud_detection.bronze.transactions TO VERSION AS OF 5`.
4. Checked: 13,073,770 rows, `times_loaded = 1` for all 116 files.
5. Re-ran the stream: 0 files processed, count unchanged. Table and checkpoint agree.

## Prevention

- Never delete a checkpoint in a pipeline. Resetting a stream is a deliberate, documented
  operation: reset the checkpoint and the target table together.
- Always verify a candidate version with `VERSION AS OF n` before `RESTORE`.
  One stream run can create several versions (one per micro-batch).
- The reconciliation check counts loads per file (`times_loaded`), not just distinct files.
- Later: log the table version and row count after every successful load (`ops.load_log`),
  so the last good version is known without reading the history.

## What I learned

- A streaming table has two pieces of state, the table and its checkpoint, and they must agree.
- Fixing one without checking the other can cause silent data loss.
- A check can look healthy while measuring the wrong thing.
- Read the history, form a hypothesis, verify with time travel, then restore.