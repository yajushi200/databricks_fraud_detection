from pyspark import pipelines as dp
from pyspark.sql.functions import col


@dp.materialized_view(
    name="mcc",
    comment="Silver MCC lookup: typed merchant category codes",
)
@dp.expect_or_drop("valid_mcc", "mcc IS NOT NULL")  # lookup row without a code cannot join (ADR 0008)
def mcc():
    return (
        spark.read.table("dev_fraud_detection.bronze.mcc")  # noqa: F821
        .select(
            col("mcc").try_cast("int").alias("mcc"),
            col("description"),
            col("_ingested_at"),
            col("_source_file"),
        )
    )