output "resource_group_name" {
  description = "Name of the bootstrap resource group."
  value       = azurerm_resource_group.bootstrap.name
}

output "storage_account_name" {
  description = "Globally unique name of the storage account that holds Terraform state."
  value       = azurerm_storage_account.tfstate.name
}

output "container_name" {
  description = "Name of the private blob container that holds Terraform state."
  value       = azurerm_storage_container.tfstate.name
}
