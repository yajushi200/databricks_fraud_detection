from pyspark import pipelines as dp
from pyspark.sql.functions import col, last_day, lit, regexp_replace, right, try_to_date, when


@dp.temporary_view(name="cards_typed")
def cards_typed():
    """Typed stream from bronze cards. Full card number never leaves bronze (PCI)."""
    return (
        spark.readStream.table("dev_fraud_detection.bronze.cards")  # noqa: F821
        .select(
            col("id").try_cast("bigint").alias("id"),
            col("client_id").try_cast("bigint").alias("client_id"),
            col("card_brand"),
            col("card_type"),
            right(col("card_number"), lit(4)).alias("card_last4"),                    
            last_day(try_to_date(col("expires"), lit("MM/yyyy"))).alias("expires"),     
            try_to_date(col("acct_open_date"), lit("MM/yyyy")).alias("acct_open_date"),
            when(col("has_chip") == "YES", True)
            .when(col("has_chip") == "NO", False)
            .otherwise(None)
            .alias("has_chip"),                                                       
            when(col("card_on_dark_web") == "Yes", True)
            .when(col("card_on_dark_web") == "No", False)
            .otherwise(None)
            .alias("card_on_dark_web"),                                               
            col("num_cards_issued").try_cast("int").alias("num_cards_issued"),
            col("year_pin_last_changed").try_cast("int").alias("year_pin_last_changed"),
            regexp_replace(col("credit_limit"), r"\$", "").try_cast("decimal(12,2)").alias("credit_limit"),
            col("_ingested_at"),
            col("_source_file"),
        )
    )

dp.create_streaming_table(
    name="cards",
    comment="Silver cards with history (SCD Type 2): one row per card version, __START_AT/__END_AT show when each version was valid. Card number truncated to last 4 digits (PCI).",
)

dp.create_auto_cdc_flow(
    target="cards",
    source="cards_typed",
    keys=["id"],
    sequence_by=col("_ingested_at"),
    stored_as_scd_type=2,
    track_history_except_column_list=["_ingested_at", "_source_file"],
)