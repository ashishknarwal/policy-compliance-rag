locals {
  ollama_app_name     = "ca-policy-rag-ollama"
  ollama_storage_name = "ollama-models"
  ollama_share_name   = "ollama-models"
  ollama_mount_path   = "/root/.ollama"
}

resource "azurerm_container_app_environment" "this" {
  name                       = var.name
  location                   = var.location
  resource_group_name        = var.resource_group_name
  log_analytics_workspace_id = var.log_analytics_workspace_id
}

resource "azurerm_container_app_environment_storage" "ollama_models" {
  name                         = local.ollama_storage_name
  container_app_environment_id = azurerm_container_app_environment.this.id
  account_name                 = var.storage_account_name
  share_name                   = local.ollama_share_name
  access_key                   = var.storage_primary_access_key
  access_mode                  = "ReadWrite"
}

resource "azurerm_container_app" "ollama" {
  name                         = local.ollama_app_name
  container_app_environment_id = azurerm_container_app_environment.this.id
  resource_group_name          = var.resource_group_name
  revision_mode                = "Single"

  template {
    min_replicas = 0
    max_replicas = 1

    container {
      name   = "ollama"
      image  = "ollama/ollama:latest"
      cpu    = 4.0
      memory = "8Gi"

      env {
        name  = "OLLAMA_KEEP_ALIVE"
        value = "5m"
      }

      env {
        name  = "OLLAMA_HOST"
        value = "0.0.0.0:11434"
      }

      volume_mounts {
        name = local.ollama_storage_name
        path = local.ollama_mount_path
      }
    }

    volume {
      name         = local.ollama_storage_name
      storage_name = azurerm_container_app_environment_storage.ollama_models.name
      storage_type = "AzureFile"
    }
  }

  ingress {
    target_port      = 11434
    transport        = "http"
    external_enabled = var.ollama_external_enabled

    dynamic "ip_security_restriction" {
      for_each = trimspace(var.dev_allowed_ip_cidr) != "" ? [var.dev_allowed_ip_cidr] : []

      content {
        name             = "allow-dev-ip"
        description      = "Allow access only from the configured development IP CIDR."
        action           = "Allow"
        ip_address_range = ip_security_restriction.value
      }
    }

    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  lifecycle {
    precondition {
      condition     = !var.ollama_external_enabled || trimspace(var.dev_allowed_ip_cidr) != ""
      error_message = "Set dev_allowed_ip_cidr when ollama_external_enabled is true so Ollama is not exposed to the public internet."
    }
  }
}
