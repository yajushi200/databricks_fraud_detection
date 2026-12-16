# ADR 0007: Keep fraud labels separate in silver, join them in gold

**Status:** Accepted
**Date:** 2026-12-15

## Context
Fraud labels (`is_fraud`) come from a separate file keyed by transaction id.
In real banks, labels arrive late: a fraud is confirmed days or weeks after the
transaction (customer dispute, chargeback). Silver transactions is built as a
streaming table, so a stream-static join at ingest time would only see labels
that already exist and would never update rows when a label arrives later.

## Decision
- `silver.transactions`: transactions only (typed, deduplicated), no labels
- `silver.fraud_labels`: labels only (typed, is_fraud as boolean)
- Labels are joined in gold, in a materialized view, which recomputes and picks up late labels

## Consequences
- Late labels are handled correctly without reprocessing silver
- Each silver table has one source and one grain, which keeps it simple to test
- One extra join in gold
- A transaction with no label means "not yet labelled", not "not fraud". Gold must keep this as null, never default it to false