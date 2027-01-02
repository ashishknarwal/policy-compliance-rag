output "storage_account_id" {
  description = "Resource ID of the storage account."
  value       = azurerm_storage_account.this.id
}

output "storage_account_name" {
  description = "Name of the storage account."
  value       = azurerm_storage_account.this.name
}

output "primary_access_key" {
  description = "Primary access key for the storage account, used by Container Apps environment storage."
  value       = azurerm_storage_account.this.primary_access_key
  sensitive   = true
}

output "raw_policies_container_name" {
  description = "Name of the private blob container that holds raw policy documents."
  value       = azurerm_storage_container.raw_policies.name
}
