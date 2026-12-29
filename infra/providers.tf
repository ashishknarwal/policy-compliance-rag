terraform {
  backend "azurerm" {
    resource_group_name  = "rg-policy-rag-tfstate"
    storage_account_name = "stpolicyragtfstate85c8q7"
    container_name       = "tfstate"
    key                  = "policy-rag.tfstate"
  }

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

# "none" keeps plan/apply from blocking on resource-provider registration; the resource
# providers used by this configuration must be registered on the subscription beforehand.
# Subscription is read from ARM_SUBSCRIPTION_ID; credentials come from the environment
# (ARM_TENANT_ID / ARM_CLIENT_ID / ARM_CLIENT_SECRET) or an existing Azure CLI login.
provider "azurerm" {
  resource_provider_registrations = "none"
  features {}
}
