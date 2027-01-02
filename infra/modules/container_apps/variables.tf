variable "name" {
  description = "Name of the Azure Container Apps environment."
  type        = string
}

variable "resource_group_name" {
  description = "Name of the resource group to create Container Apps resources in."
  type        = string
}

variable "location" {
  description = "Azure region for the Container Apps resources."
  type        = string
}

variable "log_analytics_workspace_id" {
  description = "Resource ID of the existing Log Analytics workspace."
  type        = string
}

variable "storage_account_name" {
  description = "Name of the storage account hosting the Ollama models file share."
  type        = string
}

variable "storage_primary_access_key" {
  description = "Primary access key for the storage account hosting the Ollama models file share."
  type        = string
  sensitive   = true
}

variable "dev_allowed_ip_cidr" {
  description = "IPv4 CIDR allowed to reach the Ollama endpoint externally. Required when ollama_external_enabled is true."
  type        = string
  default     = ""
}

variable "ollama_external_enabled" {
  description = "Whether the Ollama container app ingress is externally enabled for local development."
  type        = bool
  default     = true
}
