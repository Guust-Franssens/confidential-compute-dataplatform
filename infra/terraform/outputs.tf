output "workspace_url" {
  description = "Azure Databricks workspace URL."
  value       = "https://${azurerm_databricks_workspace.this.workspace_url}"
}

output "workspace_host" {
  description = "Workspace hostname (no scheme), for ODBC/Power BI."
  value       = azurerm_databricks_workspace.this.workspace_url
}

output "cluster_id" {
  description = "Confidential cluster id."
  value       = databricks_cluster.confidential.id
}

output "http_path" {
  description = "SQL endpoint HTTP Path for Power BI / ODBC (points at the confidential cluster)."
  value       = "sql/protocolv1/o/${azurerm_databricks_workspace.this.workspace_id}/${databricks_cluster.confidential.id}"
}

output "seed_command" {
  description = "Post-apply command to create + seed the synthetic sensitive table over the confidential endpoint."
  value       = "uv run python scripts/seed_sensitive_data.py --cluster-name ${var.cluster_name} --catalog ${var.catalog_name} --schema ${var.schema_name}"
}
