from pyspark import pipelines as dp
from pyspark.sql.functions import col, when


@dp.materialized_view(
    name="fraud_labels",
    comment="Silver fraud labels: typed, is_fraud as boolean. Joined to transactions in gold (ADR 0007).",
)
@dp.expect_or_fail("valid_is_fraud", "is_fraud IS NOT NULL")  # F16: only Yes/No expected (ADR 0008)
def fraud_labels():
    return (
        spark.read.table("dev_fraud_detection.bronze.fraud_labels")  # noqa: F821
        .select(
            col("transaction_id").cast("bigint").alias("transaction_id"),
            when(col("is_fraud") == "Yes", True)
            .when(col("is_fraud") == "No", False)
            .otherwise(None)
            .alias("is_fraud"),
            col("_ingested_at"),
            col("_source_file"),
        )
    )