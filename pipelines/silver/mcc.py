from pyspark import pipelines as dp
from pyspark.sql.functions import col


@dp.materialized_view(
    name="mcc",
    comment="Silver MCC lookup: typed merchant category codes",
)
def mcc():
    return (
        spark.read.table("dev_fraud_detection.bronze.mcc")  # noqa: F821
        .select(
            col("mcc").cast("int").alias("mcc"),
            col("description"),
            col("_ingested_at"),
            col("_source_file"),
        )
    )
