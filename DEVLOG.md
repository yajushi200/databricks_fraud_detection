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