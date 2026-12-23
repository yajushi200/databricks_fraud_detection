# Databricks notebook source
# MAGIC %md
# MAGIC # Gold Star Schema
# MAGIC - Builds the dimensions first, then the fact table, from silver.
# MAGIC - First card and user version is valid from the beginning (ADR 0009).

# COMMAND ----------
from databricks.connect import DatabricksSession
spark = DatabricksSession.builder.getOrCreate()

# COMMAND ----------
catalog = "dev_fraud_detection"
source_schema = "silver"
target_schema = "gold"

# COMMAND ----------
# MAGIC %md
# MAGIC ## 01. dim_mcc (CTAS)
# MAGIC One row per merchant category code.

# COMMAND ----------
spark.sql(f"""
    CREATE OR REPLACE TABLE {catalog}.{target_schema}.dim_mcc AS
    SELECT
        mcc,
        description
    FROM {catalog}.{source_schema}.mcc
""")
# COMMAND ----------
# MAGIC %md
# MAGIC ### Check: dim_mcc keys are unique
# MAGIC - Compares all rows with distinct `mcc` codes and stops the run if they differ.
# MAGIC - A duplicate code would count every matching transaction twice in reports.
# COMMAND ----------
row = spark.sql(f"""
    SELECT
        count(*)            AS total_rows,
        count(DISTINCT mcc) AS unique_keys
    FROM {catalog}.{target_schema}.dim_mcc
""").first()

if row["total_rows"] != row["unique_keys"]:
    raise ValueError(
        f"dim_mcc: {row['total_rows']} rows but only {row['unique_keys']} unique mcc codes"
    )

print(f"dim_mcc: {row['total_rows']} rows, all keys unique")

# COMMAND ----------
