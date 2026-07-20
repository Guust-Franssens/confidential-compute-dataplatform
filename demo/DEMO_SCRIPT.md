# Demo click-through: sensitive BI on a Databricks confidential-compute SQL endpoint

This walks the **top (confidential) row** of `Databricks-Fabric-Confidential-Compute-Architecture.png`
live: sensitive data, processed and served entirely on an Azure confidential-compute (AMD SEV-SNP)
VM, queried by Power BI over the cluster's SQL endpoint via ODBC in DirectQuery.

The Fabric self-service path, Power BI Report Server on a CCVM, and Purview are **narrated** over
the slide, not built.

## The one-line pitch

> A Databricks **SQL Warehouse cannot run on confidential VMs**, so we serve the sensitive data from
> an **all-purpose cluster running on an AMD SEV-SNP confidential VM** and point Power BI at that
> cluster's **SQL endpoint (HTTP Path) over ODBC**. Data is encrypted in use, not just at rest and in
> transit. DirectQuery keeps raw rows inside the enclave; only aggregated results leave over TLS.

## What you need

| Thing | Value |
|---|---|
| Databricks workspace | Any Premium Azure Databricks workspace with Unity Catalog |
| Confidential node type | e.g. `Standard_DC4ads_v6` ("Confidential - General Purpose", AMD SEV-SNP) |
| Demo data | `confidential_demo.sensitive.patients` (synthetic health PII, 500 rows) |
| ODBC driver | Simba Spark ODBC Driver (see README prerequisites) |
| Auth | `az login` + a Databricks CLI profile |

> Confidential VM families often default to **0 quota**, and some regions offer only the v6
> families. Check with `az vm list-usage` and request a small bump if needed (see the README).

## The kit (`scripts/`)

```bash
uv sync                                        # one-time: create .venv + install deps
uv run python scripts/create_confidential_cluster.py     # create/start the confidential cluster
uv run python scripts/seed_sensitive_data.py             # create + fill the sensitive UC table in-enclave
uv run python scripts/get_connection_details.py          # print host + HTTP path + ODBC string + PBI steps
uv run python scripts/sql_cli.py -q "SELECT ..."         # ad-hoc SQL CLI on the endpoint (omit -q for a sql> prompt)
```

Auth uses your ambient Databricks CLI profile.

## Run of show

**0. Set the stage (slide).** Show the diagram. Point at the top row. State the pitch above.

**1. SOURCE + PROCESS: the confidential cluster.**
- In Databricks > Compute, open the `confidential-compute-demo` cluster.
- Show the node type badge: **Confidential - General Purpose (`Standard_DC4ads_v6`)**. This is the
  "prove it" moment: the driver runs in an AMD SEV-SNP encrypted VM (memory encrypted in use).
- Talking point: a SQL Warehouse cannot pick this VM family, which is exactly why we use an
  all-purpose cluster here.

**2. STORAGE: governed, sensitive Delta.**
- Show `confidential_demo.sensitive.patients` in Catalog Explorer (diagnosis, national_id, salary).
- Note Unity Catalog governs who/what can reach it, and it was **created inside the cluster** (born
  in confidential compute) by `seed_sensitive_data.py` over the same SQL endpoint.

**3. SQL ENDPOINT: the linchpin.**
- Run `get_connection_details.py`. Show the **HTTP Path** `sql/protocolv1/o/<org>/<cluster-id>`.
- This is the cluster's Spark Thrift/SQL endpoint. It is what Power BI (and dbt, ODBC, JDBC) talk to.

**4. SERVING: Power BI over ODBC, DirectQuery.**
- Power BI Desktop > Get data > ODBC > paste the printed connection string (or a System DSN).
- Choose **DirectQuery**. Load `patients`. Build one visual (e.g. avg treatment cost by city,
  high-risk count).
- Talking point: with DirectQuery the raw rows never leave the confidential cluster; Power BI issues
  a query, the cluster computes in encrypted memory, and only the aggregate returns over TLS.

**5. Narrate the rest (slide).**
- The report server would be **Power BI Report Server on a CCVM** (no native Databricks connector,
  so it uses this same ODBC route). Rendering also stays on confidential compute.
- The bottom row is the **non-sensitive** path: mirror the catalog to **Fabric/OneLake** for
  self-service in the Power BI cloud service. That compute is standard, not confidential, which is
  precisely why sensitive data does not flow down that path.
- **Purview** and **Unity Catalog** govern both paths.

## Teardown

```bash
uv run python scripts/create_confidential_cluster.py   # (if re-running) it reuses/starts the same cluster
databricks clusters delete --cluster-id <id>           # or delete in the UI to stop cost
# optional: drop the demo catalog
#   in a notebook / SQL editor: DROP CATALOG confidential_demo CASCADE
```

The cluster auto-terminates after 60 minutes by default. Raise `--autotermination` for a long demo.
