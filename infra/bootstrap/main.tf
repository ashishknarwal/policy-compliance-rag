resource "azurerm_resource_group" "bootstrap" {
  name     = var.resource_group_name
  location = var.location
}

# Lowercase alphanumeric suffix keeps the storage account name globally unique.
resource "random_string" "suffix" {
  length  = 6
  special = false
  upper   = false
}

# 18-char prefix + 6-char suffix = 24 chars, the maximum storage account name length.
resource "azurerm_storage_account" "tfstate" {
  name                     = "stpolicyragtfstate${random_string.suffix.result}"
  resource_group_name      = azurerm_resource_group.bootstrap.name
  location                 = azurerm_resource_group.bootstrap.location
  account_tier             = "Standard"
  account_replication_type = "LRS"
  min_tls_version          = "TLS1_2"

  blob_properties {
    versioning_enabled = true
  }
}

resource "azurerm_storage_container" "tfstate" {
  name                  = "tfstate"
  storage_account_name  = azurerm_storage_account.tfstate.name
  container_access_type = "private"
}
