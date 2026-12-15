from pyspark import pipelines as dp
from pyspark.sql.functions import col


@dp.table(name="transactions", comment="Silver transactions: typed, from bronze")
def transactions():
    return (
        spark.readStream.table("dev_fraud_detection.bronze.transactions")  # noqa: F821
        .select(
            col("id").cast("bigint").alias("id"),
            col("date"),
            col("client_id").cast("bigint").alias("client_id"),
            col("card_id").cast("bigint").alias("card_id"),
            col("amount"),
            col("use_chip"),
            col("merchant_id").cast("bigint").alias("merchant_id"),
            col("merchant_city"),
            col("merchant_state"),
            col("zip"),
            col("mcc").cast("int").alias("mcc"),
            col("errors"),
            col("_rescued_data"),
            col("_ingested_at"),
            col("_source_file"),
        )
    )