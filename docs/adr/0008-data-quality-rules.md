# ADR 0008: Data quality rules and quarantine in silver

**Status:** Accepted
**Date:** 2026-12-16

## Context
The profile (docs/data_profile.md) lists findings F1–F19. Silver needs rules that
trace back to these findings. The profile first proposed failing the pipeline when
amount or date cannot be parsed (F6, F10). A failed run blocks every good row in
the same batch because of one bad row.

## Decision
Three levels:
- **Drop + quarantine:** row is unusable (no id, amount or timestamp cannot be parsed).
  Dropped from silver, kept in `silver.transactions_quarantine` with the failed rule.
- **Warn:** odd but possibly real (zero amount F8, channel conflict F3, rescued data).
  Row stays in silver; the count shows in pipeline metrics.
- **Fail:** the data cannot be trusted at all (unexpected fraud label values F16).

F6 and F10 change from fail to drop + quarantine.
Odd values that may be fraud signals are flagged, never dropped (F3, F8, F18).

- **Drop (no quarantine):** mcc rows with no code; a 109-row lookup, dropped rows are counted in metrics and still in bronze.

## Consequences
- One bad row no longer blocks a whole load; nothing is silently lost
- Someone must review the quarantine table, and a spike in quarantined rows
  should alert (job monitoring in v0.3)
- Every rule names the finding it comes from