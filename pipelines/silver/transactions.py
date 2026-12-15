from pyspark import pipelines as dp
from pyspark.sql.functions import col, regexp_replace, to_timestamp, split, trim, transform


@dp.table(name="transactions", comment="Silver transactions: typed, from bronze")
def transactions():
    return (
        spark.readStream.table("dev_fraud_detection.bronze.transactions") 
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