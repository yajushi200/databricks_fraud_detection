from pyspark import pipelines as dp
from pyspark.sql.functions import col, regexp_replace


@dp.temporary_view(name="users_typed")
@dp.expect("income_at_least_1000", "yearly_income IS NULL OR yearly_income >= 1000")  
def users_typed():
    """Typed stream from bronze users. Contains PII; masked with UC column masks in v0.3."""
    return (
        spark.readStream.table("dev_fraud_detection.bronze.users")  # noqa: F821
        .select(
            col("id").try_cast("bigint").alias("id"),
            col("current_age").try_cast("int").alias("current_age"),          
            col("retirement_age").try_cast("int").alias("retirement_age"),
            col("birth_year").try_cast("int").alias("birth_year"),             
            col("birth_month").try_cast("int").alias("birth_month"),           
            col("gender"),                                                     
            col("address"),                                                    
            col("latitude").try_cast("double").alias("latitude"),             
            col("longitude").try_cast("double").alias("longitude"),          
            regexp_replace(col("per_capita_income"), r"\$", "").try_cast("decimal(12,2)").alias("per_capita_income"),
            regexp_replace(col("yearly_income"), r"\$", "").try_cast("decimal(12,2)").alias("yearly_income"),
            regexp_replace(col("total_debt"), r"\$", "").try_cast("decimal(12,2)").alias("total_debt"),
            col("credit_score").try_cast("int").alias("credit_score"),
            col("num_credit_cards").try_cast("int").alias("num_credit_cards"),
            col("_ingested_at"),
            col("_source_file"),
        )
    )


dp.create_streaming_table(
    name="users",
    comment="Silver users with history (SCD Type 2). Contains PII (address, latitude, longitude, birth_year, birth_month); masked in v0.3.",
)

dp.create_auto_cdc_flow(
    target="users",
    source="users_typed",
    keys=["id"],
    sequence_by=col("_ingested_at"),
    stored_as_scd_type=2,
    track_history_except_column_list=["_ingested_at", "_source_file", "current_age"],
)