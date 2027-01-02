output "container_app_environment_id" {
  description = "Resource ID of the Azure Container Apps environment."
  value       = azurerm_container_app_environment.this.id
}

output "ollama_app_name" {
  description = "Name of the Ollama Container App."
  value       = azurerm_container_app.ollama.name
}

output "ollama_fqdn" {
  description = "HTTPS base URL of the Ollama Container App."
  value       = "https://${azurerm_container_app.ollama.latest_revision_fqdn}"
}
