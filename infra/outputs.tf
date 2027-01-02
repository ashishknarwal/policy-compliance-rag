output "resource_group_name" {
  description = "Name of the main resource group."
  value       = azurerm_resource_group.main.name
}

output "managed_identity_id" {
  description = "Resource ID of the user-assigned managed identity."
  value       = azurerm_user_assigned_identity.app.id
}

output "managed_identity_client_id" {
  description = "Client (application) ID of the user-assigned managed identity."
  value       = azurerm_user_assigned_identity.app.client_id
}

output "managed_identity_principal_id" {
  description = "Object (principal) ID of the user-assigned managed identity."
  value       = azurerm_user_assigned_identity.app.principal_id
}

output "storage_account_name" {
  description = "Name of the policy document storage account."
  value       = module.storage.storage_account_name
}

output "raw_policies_container_name" {
  description = "Name of the private blob container that holds raw policy documents."
  value       = module.storage.raw_policies_container_name
}

output "search_service_name" {
  description = "Name of the Azure AI Search service."
  value       = module.search.search_service_name
}

output "container_registry_name" {
  description = "Name of the Azure Container Registry."
  value       = module.acr.container_registry_name
}

output "container_registry_login_server" {
  description = "Login server URL of the Azure Container Registry."
  value       = module.acr.container_registry_login_server
}

output "log_analytics_workspace_id" {
  description = "Resource ID of the Log Analytics workspace."
  value       = module.monitoring.log_analytics_workspace_id
}

output "application_insights_name" {
  description = "Name of the Application Insights component."
  value       = module.monitoring.application_insights_name
}

output "container_app_environment_id" {
  description = "Resource ID of the Azure Container Apps environment."
  value       = module.container_apps.container_app_environment_id
}

output "ollama_base_url" {
  description = "HTTPS base URL of the Ollama Container App."
  value       = module.container_apps.ollama_fqdn
}
