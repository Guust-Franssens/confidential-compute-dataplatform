terraform {
  required_version = ">= 1.6"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
    databricks = {
      source  = "databricks/databricks"
      version = "~> 1.55"
    }
    time = {
      source  = "hashicorp/time"
      version = "~> 0.11"
    }
  }
}
