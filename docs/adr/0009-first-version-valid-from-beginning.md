# ADR 0009: First card and user version is valid from the beginning

**Status:** Accepted
**Date:** 2026-12-23

## Context
Silver cards and users keep history (SCD Type 2). A version starts at `_ingested_at`,
the time the file was loaded (late 2026). The transactions are from 2010 to 2019.
A point-in-time join on the transaction date would match no version, so every
transaction would have empty card and user details.

## Considered options
- **Always use the current version:** simple, but old transactions change every time
  a card changes, and the history in silver is never used.
- **Treat the first version as valid from the beginning:** one match per transaction,
  and later changes only affect later transactions.

## Decision
In gold, the first version of each card and user is valid from the beginning,
written as `1900-01-01` (a placeholder, not a real date).
Later versions keep their own start date. Silver is not changed.

## Consequences
- Each transaction matches at most one card version and one user version
- History keeps working when new versions arrive
- **Assumption:** the first value is the oldest we have. It does not prove what the
  value was in 2010 to 2019
- Check: gold fact row count must equal the silver transactions row count