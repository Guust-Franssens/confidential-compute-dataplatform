# azurerm uses your `az login` context. Set subscription explicitly (required by azurerm 4.x).
provider "azurerm" {
  features {}
  subscription_id = var.subscription_id
}

# The Databricks provider targets the workspace created below and authenticates
# with your Azure CLI / Entra identity (no PAT needed).
provider "databricks" {
  host                        = "https://${azurerm_databricks_workspace.this.workspace_url}"
  azure_workspace_resource_id = azurerm_databricks_workspace.this.id
}
