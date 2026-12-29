terraform {
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

# No backend block: state is stored locally in this directory (ignored by the root .gitignore).
# Subscription is read from ARM_SUBSCRIPTION_ID; credentials come from the environment
# (ARM_TENANT_ID / ARM_CLIENT_ID / ARM_CLIENT_SECRET) or an existing Azure CLI login.
provider "azurerm" {
  features {}
  resource_provider_registrations = "none"
}
