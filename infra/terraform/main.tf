# ---------------------------------------------------------------------------
# Azure: resource group + Databricks workspace (Premium, for confidential compute)
# ---------------------------------------------------------------------------
resource "azurerm_resource_group" "this" {
  name     = var.resource_group_name
  location = var.location
  tags     = var.tags
}

resource "azurerm_databricks_workspace" "this" {
  name                = var.workspace_name
  resource_group_name = azurerm_resource_group.this.name
  location            = azurerm_resource_group.this.location
  sku                 = "premium"
  tags                = var.tags
}

# Give the freshly-created workspace time to register its compute environment
# before launching a cluster (avoids the transient "WorkerEnv not found").
resource "time_sleep" "workspace_ready" {
  depends_on      = [azurerm_databricks_workspace.this]
  create_duration = "300s"
}

# ---------------------------------------------------------------------------
# Confidential all-purpose cluster (single node) on an AMD SEV-SNP VM.
# The confidential VM family must be available in the region AND have vCPU
# quota (often 0 by default). See the module README.
#
# depends_on on the data sources defers their read until apply (after the new
# workspace exists), so they resolve against the workspace created above.
# ---------------------------------------------------------------------------
data "databricks_current_user" "me" {
  depends_on = [time_sleep.workspace_ready]
}

data "databricks_spark_version" "lts" {
  long_term_support = true
  latest            = true
  depends_on        = [time_sleep.workspace_ready]
}

resource "databricks_cluster" "confidential" {
  cluster_name            = var.cluster_name
  spark_version           = data.databricks_spark_version.lts.id
  node_type_id            = var.confidential_node_type
  autotermination_minutes = var.autotermination_minutes
  num_workers             = 0
  data_security_mode      = "SINGLE_USER"
  single_user_name        = data.databricks_current_user.me.user_name

  spark_conf = {
    "spark.databricks.cluster.profile" = "singleNode"
    "spark.master"                     = "local[*]"
  }

  custom_tags = {
    ResourceClass = "SingleNode"
    purpose       = "confidential-compute-demo"
  }

  depends_on = [time_sleep.workspace_ready]
}
