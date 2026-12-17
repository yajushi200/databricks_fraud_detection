from pyspark import pipelines as dp
from pyspark.sql.functions import (
    col, lit, regexp_replace, split, transform, trim, try_to_timestamp,
)

# Data quality rules (ADR 0008). A good row passes every rule.
DROP_RULES = {
    "valid_id": "id IS NOT NULL",            # key for AUTO CDC
    "valid_amount": "amount IS NOT NULL",    # F6: amount must parse
    "valid_txn_ts": "txn_ts IS NOT NULL",    # F10: date must parse
}
# Rows that fail at least one DROP rule
QUARANTINE_CONDITION = "NOT ({})".format(" AND ".join(DROP_RULES.values()))

WARN_RULES = {
    "nonzero_amount": "amount IS NULL OR amount <> 0",                                              # F8
    "no_rescued_data": "_rescued_data IS NULL",                                   # schema drift
    "no_channel_conflict": "use_chip <> 'Chip Transaction' OR merchant_city <> 'ONLINE'",  # F3
}

@dp.temporary_view(name="txns_typed")
def txns_typed():
    """Typed stream from bronze. Bad values become null (try_*), never crash.
    Feeds both the clean path and the quarantine."""
    return (
        spark.readStream.table("dev_fraud_detection.bronze.transactions")  # noqa: F821
        .select(
            col("id").try_cast("bigint").alias("id"),
            try_to_timestamp(col("date"), lit("yyyy-MM-dd HH:mm:ss")).alias("txn_ts"),
            col("client_id").try_cast("bigint").alias("client_id"),
            col("card_id").try_cast("bigint").alias("card_id"),
            regexp_replace(col("amount"), r"\$", "").try_cast("decimal(12,2)").alias("amount"),
            col("use_chip"),
            col("merchant_id").try_cast("bigint").alias("merchant_id"),
            col("merchant_city"),
            col("merchant_state"),
            col("zip"),
            col("mcc").try_cast("int").alias("mcc"),
            transform(split(col("errors"), ","), lambda e: trim(e)).alias("errors"),
            col("_rescued_data"),
            col("_ingested_at"),
            col("_source_file"),
        )
    )


@dp.temporary_view(name="txns_clean")
@dp.expect_all_or_drop(DROP_RULES)
@dp.expect_all(WARN_RULES)
def txns_clean():
    """Drops rows that fail DROP_RULES; counts WARN_RULES violations but keeps those rows."""
    return spark.readStream.table("txns_typed")  # noqa: F821


@dp.table(
    name="transactions_quarantine",
    comment="Rows that fail DROP_RULES. Kept for review, never deleted.",
)
def transactions_quarantine():
    return (
        spark.readStream.table("txns_typed")  # noqa: F821
        .where(QUARANTINE_CONDITION)
    )


dp.create_streaming_table(
    name="transactions",
    comment="Silver transactions: typed, valid rows only, one row per id (latest _ingested_at wins). Bronze keeps every version.",
)

dp.create_auto_cdc_flow(
    target="transactions",
    source="txns_clean",
    keys=["id"],
    sequence_by=col("_ingested_at"),
    stored_as_scd_type=1,
)