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
# MAGIC %md
# MAGIC ## 02. dim_cards (CTAS)
# MAGIC - One row per card version, so each transaction finds the card details valid on its date.
# MAGIC - The first version is valid from 1900-01-01, a placeholder for "from the beginning" (ADR 0009).
# MAGIC - `valid_to` is null while a version is still current.

# COMMAND ----------
spark.sql(f"""
    CREATE OR REPLACE TABLE {catalog}.{target_schema}.dim_cards
    COMMENT 'Cards with history: one row per card version. First version valid from 1900-01-01 (ADR 0009).'
    AS
    WITH numbered AS (
        SELECT
            id,
            client_id,
            card_brand,
            card_type,
            card_last4,
            expires,
            acct_open_date,
            has_chip,
            card_on_dark_web,
            num_cards_issued,
            year_pin_last_changed,
            credit_limit,
            __START_AT,
            __END_AT,
            row_number() OVER (PARTITION BY id ORDER BY __START_AT) AS version_no
        FROM {catalog}.{source_schema}.cards
    )
    SELECT
        id AS card_id,
        client_id,
        card_brand,
        card_type,
        card_last4,
        expires,
        acct_open_date,
        has_chip,
        card_on_dark_web,
        num_cards_issued,
        year_pin_last_changed,
        credit_limit,
        version_no,
        CASE
            WHEN version_no = 1 THEN TIMESTAMP '1900-01-01'
            ELSE __START_AT
        END AS valid_from,
        __END_AT AS valid_to
    FROM numbered
""")

# COMMAND ----------
# MAGIC %md
# MAGIC ### Check: every card has one current version
# MAGIC - Compares the number of cards with the number of rows that have no end date.
# MAGIC - If they differ, new transactions could match no row or two rows.

# COMMAND ----------
row = spark.sql(f"""
    SELECT
        count(DISTINCT card_id)   AS cards,
        count_if(valid_to IS NULL) AS current_versions
    FROM {catalog}.{target_schema}.dim_cards
""").first()

if row["cards"] != row["current_versions"]:
    raise ValueError(
        f"dim_cards: {row['cards']} cards but {row['current_versions']} current versions"
    )

print(f"dim_cards: {row['cards']} cards, one current version each")
# COMMAND ----------
# MAGIC %md
# MAGIC ## 03. dim_users (CTAS)
# MAGIC - One row per user version, same pattern as dim_cards (ADR 0009).
# MAGIC - Address, location, gender, birth month and ages are left out: not needed for fraud analysis.
# MAGIC - Number of cards is counted from dim_cards, not copied (F15).

# COMMAND ----------
spark.sql(f"""
    CREATE OR REPLACE TABLE {catalog}.{target_schema}.dim_users
    COMMENT 'Users with history: one row per user version. First version valid from 1900-01-01 (ADR 0009). No address, location or gender.'
    AS
    WITH numbered AS (
        SELECT
            id,
            birth_year,
            per_capita_income,
            yearly_income,
            total_debt,
            credit_score,
            __START_AT,
            __END_AT,
            row_number() OVER (PARTITION BY id ORDER BY __START_AT) AS version_no
        FROM {catalog}.{source_schema}.users
    )
    SELECT
        id AS client_id,
        birth_year,
        per_capita_income,
        yearly_income,
        total_debt,
        credit_score,
        version_no,
        CASE
            WHEN version_no = 1 THEN TIMESTAMP '1900-01-01'
            ELSE __START_AT
        END AS valid_from,
        __END_AT AS valid_to
    FROM numbered
""")
# COMMAND ----------
row = spark.sql(f"""
    SELECT
        count(DISTINCT client_id)  AS users,
        count_if(valid_to IS NULL) AS current_versions
    FROM {catalog}.{target_schema}.dim_users
""").first()

if row["users"] != row["current_versions"]:
    raise ValueError(
        f"dim_users: {row['users']} users but {row['current_versions']} current versions"
    )

print(f"dim_users: {row['users']} users, one current version each")
# COMMAND ----------
