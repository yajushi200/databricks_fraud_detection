# Devlog

## v0.1: Foundations + Bronze (Nov 8 – Nov 29, 2026)

### Built
- Repo, project board, ADRs 0001–0006, architecture doc, naming conventions
- Unity Catalog layout: `dev_fraud_detection` catalog, 7 schemas, `landing.raw_data` and `ops.checkpoints` volumes
- Profiling of all 5 sources: 19 findings in `docs/data_profile.md`
- Bronze ingestion with three methods: CTAS (mcc, fraud_labels), COPY INTO (cards, users, CVV excluded by an explicit schema), Auto Loader (transactions, split into 118 monthly files)
- Reconciliation: 13,073,770 rows from 116 files; incremental load proven with one new monthly file (118,905 rows)
- First unit tests: `parse_amount` and `split_errors` (7 tests, pytest)

### Broke (and fixed)
- 0001: `INSERT INTO` duplicated `bronze.mcc` (109 → 327), fixed with `RESTORE`
- 0002: `COPY INTO` with `force` duplicated `bronze.cards`, fixed with `RESTORE`
- 0003: deleting the Auto Loader checkpoint duplicated transactions; a first restore to the wrong version was caught and corrected
- 0004: schema drift stopped the stream twice; fixed with `mergeSchema` on the writer
- A unit test caught `split_errors` keeping spaces around commas; the function now trims them

### Learned
- How a real project is run: milestones, a project board, and issues linked to every commit by their reference number.
- How to write ADRs and why they matter: writing each decision down first made the design easier to remember, follow and defend.
- Profiling before building: every finding became a rule for silver, and breaking an average down by type can reveal a hidden signal (overall, transactions with errors were 2.8x riskier, but Bad CVV alone was 23x).
- Compliance starts at ingestion: CVV is excluded by an explicit table schema so it can never be stored (PCI DSS), and PII columns are flagged for masking.
- Each ingestion method is idempotent in its own way: CTAS replaces, COPY INTO remembers loaded files, and Auto Loader keeps a checkpoint. A plain INSERT INTO is not idempotent at all.
- Schema evolution has two halves: Auto Loader evolves the source schema, but the Delta table enforces its own and needs mergeSchema.
- Reconcile every load: rows in the source files must equal rows in the table.
- Breaking things on purpose showed me real failures I could face at work, and taught me to read error messages instead of guessing.
- How to write unit tests, read a failing test, and decide whether the code or the test was wrong. Money uses Decimal, not float, because floats are not exact.

### Next
- v0.2: Azure setup, silver declarative pipeline (expectations, quarantine, SCD2), gold star schema


## v0.2: Azure + Silver + Gold (in progress, started Dec 1, 2026)

### Built
- Azure free account with a budget and alerts ($25 / $75 / $150), resource group `rg-fraud-lakehouse` (Canada Central) with tags
- Databricks workspace `dbw-fraud-lakehouse` (Premium); ADLS Gen2 storage (hierarchical namespace, LRS) with `landing` and `managed` containers
- Unity Catalog on Azure: access connector (managed identity) → storage credential → external locations → catalog `prod_fraud_detection` and external volume `landing.raw_data`
- Key Vault `kv-fraud-lakehouse-yg` (RBAC model) and Key Vault-backed secret scope `kv-fraud`
- Service principal `sp-fraud-lakehouse-jobs`; a test job runs as the SP with least-privilege grants
- Silver pipeline `silver_dev` (Lakeflow Declarative Pipeline, code in `pipelines/silver/`): `transactions` (typed, deduplicated with AUTO CDC, latest `_ingested_at` wins), `fraud_labels` and `mcc` (materialized views)
- Data quality rules on silver (ADR 0008): drop + quarantine for unusable rows (`transactions_quarantine`), warn rules for F3, F8 and rescued data, fail rule on fraud labels, drop rule on mcc
- Silver cards and users with history (SCD Type 2, AUTO CDC); card number truncated to last 4 digits (PCI); lineage columns and current_age excluded from history; warn rule for incomes under $1,000 (F17)

### Broke (and fixed)
- 0005: removed Storage Blob Data Contributor from the access connector → 403 from ADLS; fixed by re-adding the role
- Key Vault 403: granted Secrets User to the wrong app ("Databricks" instead of "AzureDatabricks"); fixed and removed the wrong assignment
- Job as SP failed twice: first I needed the Service Principal **Use** role to set Run as, then READ VOLUME alone was not enough until USE CATALOG and USE SCHEMA were added
- Changing column types on the silver streaming table failed ("incompatible data types StringType and LongType"); fixed with a full refresh
- Dedupe break-it: a resent file with the same transaction id and a different amount created 2 rows in silver; fixed with AUTO CDC keyed on id (SCD Type 1). Reconciled: bronze 13,073,771 → silver 13,073,770
- DQ break-it with 4 bad rows: 2 went to quarantine, 2 stayed in silver as warnings. The broken amount was also counted by the zero-amount warning, because `null <> 0` is null, not true. Rule changed to `amount IS NULL OR amount <> 0`. Re-tested Dec 22 with 2 new rows: `nonzero_amount` failed 1, as predicted (#32)
- SCD2 break-it: a cards update file without the cvv column loaded with every column shifted left (Spark maps multi-file CSV by position, not header), so both cards got a wrong new version. Fixed the file, deleted the bad bronze rows, full refresh of silver cards. Re-test: changed card got 1 new version, unchanged card got none

### Constraints (free trial)
- Trial Databricks SKU is not allowed on a free subscription, so I used Premium
- 4 regional vCPUs → single-node clusters only
- The managed NAT gateway costs about CA$1.5–2/day even when idle
- File events on external locations skipped (they need wider storage permissions); directory listing is enough at this scale

### Learned
- Management plane vs data plane: Owner or Contributor can manage a resource but cannot read its data or secrets without a data role
- RBAC does not stop an owner; banks add separation of duties, PIM and audit alerts
- Each integration uses its own identity: the access connector for storage, the AzureDatabricks app for Key Vault, a service principal for jobs
- Unity Catalog checks the whole path (catalog → schema → object); the error names only the last check, so verify with SHOW GRANTS
- `[REDACTED]` only masks notebook output; the real control is who can read the scope
- Streaming tables only append; "latest wins" needs AUTO CDC, and bronze stays the immutable audit trail
- Full refresh rebuilds a table from its source: fine in dev, risky in prod when the source has retention limits
- Schema enforcement blocks accidental changes; a deliberate change needs new code plus a full refresh

- Parsing must use try_cast / try_to_timestamp, otherwise a bad value crashes the pipeline before any rule runs
- Expectations count a null result as a failure; SQL has three-valued logic (true, false, null)
- Expectation metrics are per run; the table holds everything ever loaded
- SCD is the modeling pattern, AUTO CDC the tool; overwrite mode also works as a dedupe for facts
- Technical columns must be excluded from SCD2 history, or every reload creates fake versions
- Deleting rows from a streaming source breaks the stream; the fix is a full refresh of the downstream table

## v0.3: Govern + Orchestrate (in progress, started Dec 22, 2026)

### Built
- COPY INTO for cards and users rejects files whose header does not match; a check stops the run if `has_chip` has unexpected values (ADR 0005, #38)

### Broke (and fixed)
- A reviewer pointed out that the v0.2 column shift also works in reverse and could store the CVV in `has_chip`. I loaded two fake files with different headers: with the old setting they loaded with no error and one row was wrong; with `enforceSchema = false` the load failed and 0 rows were written

### Learned
- Selecting columns by name does not help if the names were mapped by position
- Quarantine a bad row, but reject a bad file
- `NOT IN` skips nulls, so a value check needs `IS NULL` as well
