# Confidential-compute BI on Azure Databricks

Serve **sensitive data** to Power BI while keeping it **encrypted in use**, by pointing BI at the
SQL endpoint of an Azure Databricks **all-purpose cluster running on an AMD SEV-SNP confidential VM**.

> **Why not just a SQL Warehouse?** Because Databricks **SQL Warehouses cannot run on confidential
> VM SKUs** (DCasv5/6, ECasv5/6, ...). An **all-purpose cluster can**, and it exposes the same
> SQL/ODBC endpoint. So the cluster's SQL endpoint is the only Databricks-native way to serve SQL/BI
> on compute that encrypts data in memory, not just at rest (CMK) and in transit (TLS).

![Reference architecture](Databricks-Fabric-Confidential-Compute-Architecture.png)

## The idea

Azure Databricks is the single processing engine for all data. The serving path then splits by
sensitivity:

- **Confidential path (this repo):** curated Delta tables served by an **all-purpose cluster on a
  confidential VM**. Power BI (or Power BI Report Server) connects to the cluster's **SQL endpoint
  over ODBC** in **DirectQuery**, so raw rows are processed only inside the SEV-SNP enclave and only
  aggregated results leave over TLS.
- **Self-service path (narrated):** non-sensitive data mirrored to Microsoft Fabric / OneLake for
  the Power BI cloud service. That compute is standard (not confidential), which is exactly why
  sensitive data stays on the cluster path.

Unity Catalog governs access on both paths.

## What's in here

| Path | What it does |
|---|---|
| `scripts/create_confidential_cluster.py` | Create/start a single-node all-purpose cluster on a confidential VM |
| `scripts/seed_sensitive_data.py` | Create a synthetic health-PII Delta table, born inside the enclave, via the SQL endpoint |
| `scripts/sql_cli.py` | Tiny SQL CLI against the confidential endpoint (`-q "..."` or interactive `sql>`) |
| `scripts/get_connection_details.py` | Print host + HTTP path + a ready ODBC string + Power BI steps |
| `scripts/dbx_common.py` | Shared helpers (endpoint resolution, ODBC connection strings, auth) |
| `demo/DEMO_SCRIPT.md` | A run-of-show for presenting the pattern live |

## Provision from scratch (Terraform)

To stand up the whole thing in a **fresh tenant** (resource group, Databricks workspace, Unity
Catalog storage + catalog/schema, and the confidential cluster), use the Terraform module in
[`infra/terraform/`](infra/terraform/). It outputs the workspace host, the cluster HTTP Path, and a
ready-to-run seed command. Confidential-VM quota is a documented prerequisite (see that README).

```bash
cd infra/terraform
cp terraform.tfvars.example terraform.tfvars   # set subscription_id + a unique storage_account_name
terraform init && terraform apply
```

If you already have a workspace, skip Terraform and use the scripts below.

## Prerequisites

- An **Azure Databricks (Premium)** workspace with **Unity Catalog**.
- **Quota for a confidential VM family.** These often default to `0`, and some regions offer only the
  v6 families. Check and request a small bump:
  ```bash
  az vm list-usage --location <region> -o table | Select-String "DCad|ECad|DCas|ECas"
  # if 0, self-service raise (small amounts auto-apply):
  az provider register --namespace Microsoft.Quota
  az extension add --name quota
  az quota update --resource-name standardDCadsv6Family \
    --scope /subscriptions/<sub>/providers/Microsoft.Compute/locations/<region> \
    --limit-object value=16 --resource-type dedicated
  ```
- **Simba Spark ODBC Driver** (Windows: `winget install Databricks.SparkODBCDriver`).
- **Python 3.11+** and [**uv**](https://github.com/astral-sh/uv).
- **Azure CLI** (`az login`) and the **Databricks CLI** with a configured profile.

## Quickstart

```bash
uv sync

# 1. Create the confidential cluster (pick a confidential node type available in your region)
uv run python scripts/create_confidential_cluster.py --node-type Standard_DC4ads_v6

# 2. Seed synthetic sensitive data (created inside the enclave, over the SQL endpoint)
uv run python scripts/seed_sensitive_data.py
#    If your metastore has no default storage root, target an existing catalog:
#    uv run python scripts/seed_sensitive_data.py --catalog main

# 3. Query it through the confidential SQL endpoint
uv run python scripts/sql_cli.py -q "SELECT city, count(*) AS n FROM confidential_demo.sensitive.patients GROUP BY city ORDER BY n DESC"

# 4. Get the connection details for Power BI
uv run python scripts/get_connection_details.py
```

To find confidential node types your workspace exposes:
`databricks clusters list-node-types -o json` (look for the "Confidential - ..." categories).

## Connect Power BI

- **Power BI Desktop (quickest):** Get data > **Azure Databricks** > enter the **Server hostname**
  and **HTTP Path** from step 4 > **DirectQuery** > sign in with Entra ID.
- **Power BI Report Server (the confidential serving path in the diagram):** PBIRS has **no native
  Databricks connector**, so connect via **ODBC** using the Simba Spark driver and the printed
  connection string (or a System DSN). Build the model in the Report Server optimized Power BI Desktop.
- Use **DirectQuery** so raw rows stay on the confidential cluster.

## How the data stays fresh

Delta Lake is **ACID and versioned**. Every write (append, `MERGE`, `UPDATE`, streaming micro-batch)
commits a new table version, and the cluster's SQL endpoint reads the **latest committed version on
each query**. So DirectQuery reflects source changes with **no reimport and no metadata sync**. The
only things that need an action are **schema changes** (refresh the consumer's metadata) and, on the
Fabric self-service path, the SQL analytics endpoint's metadata refresh.

## Caveats and production notes

- All-purpose clusters are **not optimized for high BI concurrency** (SQL Warehouses are). Great for
  demos and moderate serving; evaluate carefully for large-scale BI.
- Keep the cluster **running** for DirectQuery (raise `--autotermination`). Confidential VMs plus an
  always-on cluster cost more than a serverless warehouse.
- Confidential VM availability and quota vary by region.
- This is a **demo**: data is synthetic, and the code favors clarity over production hardening.

## Teardown

```bash
databricks clusters delete --cluster-id <id>     # or delete in the UI to stop cost
# optional: DROP CATALOG confidential_demo CASCADE   (in a notebook / SQL editor)
```

## Disclaimer

Community sample, provided as-is, not an official Microsoft product. All data is synthetic. Validate
security and compliance for your own environment before using anything like this in production.

## License

[MIT](LICENSE).
