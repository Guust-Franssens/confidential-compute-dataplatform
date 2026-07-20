# ---------------------------------------------------------------------------
# Azure: resource group + Databricks workspace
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
  sku                 = "premium" # Unity Catalog + confidential compute require Premium.
  tags                = var.tags
}

# ---------------------------------------------------------------------------
# Unity Catalog managed storage
# We provision dedicated ADLS Gen2 storage + an access connector so the catalog
# has its own managed location. This makes the module work even when the
# metastore has no default storage root.
# ---------------------------------------------------------------------------
resource "azurerm_databricks_access_connector" "uc" {
  name                = "${var.workspace_name}-ac"
  resource_group_name = azurerm_resource_group.this.name
  location            = azurerm_resource_group.this.location

  identity {
    type = "SystemAssigned"
  }

  tags = var.tags
}

resource "azurerm_storage_account" "uc" {
  name                     = var.storage_account_name
  resource_group_name      = azurerm_resource_group.this.name
  location                 = azurerm_resource_group.this.location
  account_tier             = "Standard"
  account_replication_type = "LRS"
  is_hns_enabled           = true # ADLS Gen2 (hierarchical namespace) is required by Unity Catalog.
  tags                     = var.tags
}

resource "azurerm_storage_container" "uc" {
  name                  = "unity-catalog"
  storage_account_id    = azurerm_storage_account.uc.id
  container_access_type = "private"
}

resource "azurerm_role_assignment" "uc" {
  scope                = azurerm_storage_account.uc.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_databricks_access_connector.uc.identity[0].principal_id
}

# ---------------------------------------------------------------------------
# Unity Catalog objects (catalog + schema with the managed location above)
# Requires a metastore assigned to the workspace (auto in most Azure Databricks
# accounts) and CREATE STORAGE CREDENTIAL / EXTERNAL LOCATION privileges.
# ---------------------------------------------------------------------------
resource "databricks_storage_credential" "uc" {
  name = "${var.catalog_name}-cred"

  azure_managed_identity {
    access_connector_id = azurerm_databricks_access_connector.uc.id
  }

  depends_on = [azurerm_role_assignment.uc]
}

resource "databricks_external_location" "uc" {
  name            = "${var.catalog_name}-loc"
  url             = "abfss://${azurerm_storage_container.uc.name}@${azurerm_storage_account.uc.name}.dfs.core.windows.net/"
  credential_name = databricks_storage_credential.uc.name

  depends_on = [azurerm_role_assignment.uc]
}

resource "databricks_catalog" "this" {
  name         = var.catalog_name
  storage_root = databricks_external_location.uc.url
  comment      = "Confidential-compute demo catalog"

  depends_on = [databricks_external_location.uc]
}

resource "databricks_schema" "this" {
  catalog_name = databricks_catalog.this.name
  name         = var.schema_name
  comment      = "Sensitive data served over confidential compute"
}

# ---------------------------------------------------------------------------
# Confidential all-purpose cluster (single node) on an AMD SEV-SNP VM.
# The confidential VM family must be available in the region AND have vCPU
# quota (often 0 by default). See the module README.
# ---------------------------------------------------------------------------
data "databricks_current_user" "me" {}

data "databricks_spark_version" "lts" {
  long_term_support = true
  latest            = true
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
}
