resource "random_string" "suffix" {
  length  = 6
  special = false
  upper   = false
}

locals {
  suffix = random_string.suffix.result

  # Globally unique resource names share one random lowercase alphanumeric suffix.
  storage_account_name           = "stpolicyrag${local.suffix}" # 17 of max 24 chars
  search_service_name            = "srch-policy-rag-${local.suffix}"
  container_registry_name        = "crpolicyrag${local.suffix}"
  log_analytics_workspace_name   = "log-policy-rag-${local.suffix}"
  application_insights_name      = "appi-policy-rag-${local.suffix}"
  container_app_environment_name = "cae-policy-rag-${local.suffix}"
}

resource "azurerm_resource_group" "main" {
  name     = var.resource_group_name
  location = var.location
}

resource "azurerm_user_assigned_identity" "app" {
  name                = var.managed_identity_name
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
}

module "storage" {
  source = "./modules/storage"

  name                = local.storage_account_name
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
}

module "search" {
  source = "./modules/search"

  name                = local.search_service_name
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
}

module "acr" {
  source = "./modules/acr"

  name                = local.container_registry_name
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
}

module "monitoring" {
  source = "./modules/monitoring"

  log_analytics_workspace_name = local.log_analytics_workspace_name
  application_insights_name    = local.application_insights_name
  resource_group_name          = azurerm_resource_group.main.name
  location                     = azurerm_resource_group.main.location
}

module "container_apps" {
  source = "./modules/container_apps"

  name                       = local.container_app_environment_name
  resource_group_name        = azurerm_resource_group.main.name
  location                   = azurerm_resource_group.main.location
  log_analytics_workspace_id = module.monitoring.log_analytics_workspace_id
  storage_account_name       = module.storage.storage_account_name
  storage_primary_access_key = module.storage.primary_access_key
  dev_allowed_ip_cidr        = var.dev_allowed_ip_cidr
  ollama_external_enabled    = var.ollama_external_enabled
}

# The application identity reads policy documents from blob storage.
resource "azurerm_role_assignment" "app_storage_blob_data_reader" {
  scope                = module.storage.storage_account_id
  role_definition_name = "Storage Blob Data Reader"
  principal_id         = azurerm_user_assigned_identity.app.principal_id
  principal_type       = "ServicePrincipal"
}

# The application identity reads and writes indexes on the search service.
resource "azurerm_role_assignment" "app_search_index_data_contributor" {
  scope                = module.search.search_service_id
  role_definition_name = "Search Index Data Contributor"
  principal_id         = azurerm_user_assigned_identity.app.principal_id
  principal_type       = "ServicePrincipal"
}
