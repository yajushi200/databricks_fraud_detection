from pyspark import pipelines as dp
from pyspark.sql.functions import col, regexp_replace, to_timestamp, split, trim, transform


@dp.temporary_view(name="txns_typed")
def txns_typed():
    """Typed stream from bronze. Not stored; feeds the AUTO CDC flow below."""
    return (
        spark.readStream.table("dev_fraud_detection.bronze.transactions")  # noqa: F821
        .select(
            col("id").cast("bigint").alias("id"),
            to_timestamp(col("date"), "yyyy-MM-dd HH:mm:ss").alias("txn_ts"),
            col("client_id").cast("bigint").alias("client_id"),
            col("card_id").cast("bigint").alias("card_id"),
            regexp_replace(col("amount"), r"\$", "").cast("decimal(12,2)").alias("amount"),
            col("use_chip"),
            col("merchant_id").cast("bigint").alias("merchant_id"),
            col("merchant_city"),
            col("merchant_state"),
            col("zip"),
            col("mcc").cast("int").alias("mcc"),
            transform(split(col("errors"), ","), lambda e: trim(e)).alias("errors"),
            col("_rescued_data"),
            col("_ingested_at"),
            col("_source_file"),
        )
    )


dp.create_streaming_table(
    name="transactions",
    comment="Silver transactions: typed, one row per id (latest _ingested_at wins). Bronze keeps every version.",
)

dp.create_auto_cdc_flow(
    target="transactions",
    source="txns_typed",
    keys=["id"],
    sequence_by=col("_ingested_at"),
    stored_as_scd_type=1,
)