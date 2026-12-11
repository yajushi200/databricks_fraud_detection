# 0005: Removing the storage role broke Unity Catalog access to ADLS

| | |
|---|---|
| Date | 2026-12-11 |
| Environment | prod (Azure Databricks workspace `dbw-fraud-lakehouse`, Canada Central) |
| Object | external volume `prod_fraud_detection.landing.raw_data` → `loc_fraud_landing` → `abfss://landing@stfraudlakehouseyg01.dfs.core.windows.net/` |
| Identity | Access Connector `ac-fraud-lakehouse` (system-assigned managed identity), via storage credential `cred_fraud_adls` |
| Task | W1-7 workspace, ADLS and managed identity (refs #13) |
| Type | Planned break-it |
| Impact | Every read of the landing volume failed until the role was restored. No data was lost |

## Setup

The access chain, with no keys anywhere:

```
managed identity (ac-fraud-lakehouse)
  → Azure role: Storage Blob Data Contributor on stfraudlakehouseyg01
    → storage credential (cred_fraud_adls)
      → external location (loc_fraud_landing)
        → external volume (prod_fraud_detection.landing.raw_data)
```

Before the break, this cell listed the uploaded test file:

```python
display(dbutils.fs.ls("/Volumes/prod_fraud_detection/landing/raw_data/"))
```

## What happened

I removed the Storage Blob Data Contributor role assignment from `ac-fraud-lakehouse`
on the storage account, waited a few minutes, and re-ran the cell.

**Prediction:** a permission error.
**Observed:** `[UNAUTHORIZED_ACCESS]`, HTTP 403 from `stfraudlakehouseyg01.dfs.core.windows.net`,
error code `AuthorizationPermissionMismatch`: "This request is not authorized to perform
this operation using this permission."

## Why

Unity Catalog still allowed the request (the volume, location and credential were unchanged),
so it issued a short-lived token from the managed identity. But Azure Storage checks the
identity's roles itself, and the identity no longer had a data-plane role, so storage refused it.

## How it was detected

The error names the storage host and an Azure error code, which shows the refusal came from
**Azure** (step 2 of the chain), not from Unity Catalog. A Unity Catalog refusal names a
privilege and a UC object instead (for example "does not have READ VOLUME on Volume ...").

## Fix

Re-added Storage Blob Data Contributor for `ac-fraud-lakehouse` on the storage account,
waited a few minutes for the role change to apply, and re-ran the cell: the file was listed again.

## Prevention

- Role assignments on storage are part of the platform setup and should be managed as code
  (Terraform or Bicep) and reviewed, not changed by hand in the portal.
- When "Databricks suddenly cannot read storage", check in this order: the role on the storage
  account, the identity picked in that role, the external location URL, then UC grants.
- Role changes are not instant: allow a few minutes before retesting.

## What I learned

- The error message tells you which side refused: an Azure 403 with a storage URL points to
  the role; a UC message naming a privilege points to grants.
- Unity Catalog never uses a stored key: it vends short-lived, scoped tokens from the managed identity.
- Least privilege in practice: the identity has a data-plane role only, so it can read and write
  files but cannot change the storage account or read its keys.
