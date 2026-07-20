variable "subscription_id" {
  type        = string
  description = "Azure subscription id to deploy into."
}

variable "location" {
  type        = string
  default     = "swedencentral"
  description = "Azure region. Must offer a confidential VM family and have vCPU quota for it."
}

variable "resource_group_name" {
  type        = string
  default     = "rg-confidential-compute-demo"
  description = "Resource group to create for the demo."
}

variable "workspace_name" {
  type        = string
  default     = "dbx-confidential-demo"
  description = "Azure Databricks workspace name."
}

variable "storage_account_name" {
  type        = string
  description = "Globally-unique ADLS Gen2 account name for Unity Catalog managed storage (3-24 lowercase alphanumerics)."
}

variable "confidential_node_type" {
  type        = string
  default     = "Standard_DC4ads_v6"
  description = "Confidential VM node type (AMD SEV-SNP). List options: `databricks clusters list-node-types`."
}

variable "cluster_name" {
  type        = string
  default     = "confidential-compute-demo"
  description = "Name of the confidential all-purpose cluster."
}

variable "autotermination_minutes" {
  type        = number
  default     = 60
  description = "Cluster auto-termination (minutes). Raise for a long-running DirectQuery demo."
}

variable "catalog_name" {
  type        = string
  default     = "confidential_demo"
  description = "Unity Catalog catalog to create."
}

variable "schema_name" {
  type        = string
  default     = "sensitive"
  description = "Schema to create inside the catalog."
}

variable "tags" {
  type        = map(string)
  default     = { purpose = "confidential-compute-demo" }
  description = "Tags applied to Azure resources."
}
