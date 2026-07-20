# Terraform: provision the whole demo in a fresh tenant

This module stands up everything the demo needs, from nothing:

- Resource group + **Azure Databricks workspace** (Premium)
- **Unity Catalog managed storage** (ADLS Gen2 + access connector + storage credential + external location)
- A **catalog + schema** with that managed location (works even if the metastore has no default storage root)
- A single-node **all-purpose cluster on an AMD SEV-SNP confidential VM**

It outputs the workspace host, the cluster's **HTTP Path**, and a ready-to-run **seed command**.

## Prerequisites

1. **Azure CLI** logged in: `az login` (the Databricks provider reuses this identity).
2. A **Unity Catalog metastore assigned** to the region/workspace. Most Azure Databricks accounts
   auto-provision one; if not, an account admin must create and assign it. Creating the storage
   credential / external location also needs metastore privileges.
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
cp terraform.tfvars.example terraform.tfvars   # then edit subscription_id + storage_account_name
terraform init
terraform plan
terraform apply
```

Then seed the synthetic sensitive table and query it (from the repo root):

```bash
terraform -chdir=infra/terraform output -raw seed_command | bash   # or copy/paste it
uv run python scripts/sql_cli.py -q "SELECT city, count(*) FROM confidential_demo.sensitive.patients GROUP BY city"
```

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
