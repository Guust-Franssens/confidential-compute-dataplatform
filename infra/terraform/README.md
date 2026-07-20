# Terraform: provision the core infra in a fresh tenant

This module stands up the portable core the demo needs, from nothing:

- Resource group + **Azure Databricks workspace** (Premium)
- A single-node **all-purpose cluster on an AMD SEV-SNP confidential VM**

It outputs the workspace host, the cluster's **HTTP Path**, and a ready-to-run **seed command**.
The **catalog, schema, and synthetic data are created post-apply** by `scripts/seed_sensitive_data.py`
(kept out of Terraform so the module stays portable across tenants with different Unity Catalog and
storage policies).

## Prerequisites

1. **Azure CLI** logged in: `az login` (the Databricks provider reuses this identity).
2. A **Unity Catalog metastore assigned** to the region/workspace (auto in most Azure Databricks accounts).
3. **Confidential VM quota.** These families often default to `0`, and some regions offer only v6.
   Check and raise before `apply`:
   ```bash
   az vm list-usage --location <region> -o table   # look for the DCad/ECad/DCas/ECas families
   az provider register --namespace Microsoft.Quota
   az extension add --name quota
   az quota update --resource-name standardDCadsv6Family \
     --scope /subscriptions/<sub>/providers/Microsoft.Compute/locations/<region> \
     --limit-object value=16 --resource-type dedicated
   ```

## Usage

```bash
cd infra/terraform
cp terraform.tfvars.example terraform.tfvars   # then edit subscription_id (+ optional overrides)
terraform init
terraform apply
```

Then create + seed the sensitive table and query it (from the repo root):

```bash
terraform -chdir=infra/terraform output -raw seed_command | bash
uv run python scripts/sql_cli.py -q "SELECT city, count(*) FROM confidential_demo.sensitive.patients GROUP BY city"
```

> If your metastore has **no default storage root**, `CREATE CATALOG` needs a managed location.
> Either configure default storage, or seed into an existing catalog you can write to:
> `... seed_sensitive_data.py --catalog <existing_catalog>`.

Grab connection details for Power BI:

```bash
terraform -chdir=infra/terraform output http_path
terraform -chdir=infra/terraform output workspace_host
```

## Teardown

```bash
terraform destroy
```

## Notes

- **Quota is the usual blocker.** If `apply` fails on the cluster with a quota error, raise it as above and re-apply.
- **Node type**: set `confidential_node_type` to a family available in your region
  (`databricks clusters list-node-types` shows the "Confidential - ..." categories).
- `terraform.tfvars` and state files are gitignored; do not commit them.
