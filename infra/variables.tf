variable "resource_group_name" {
  description = "Name of the main resource group for the Policy & SOP Compliance Assistant."
  type        = string
  default     = "rg-policy-rag-dev"
}

variable "location" {
  description = "Azure region for all resources."
  type        = string
  default     = "swedencentral"
}

variable "managed_identity_name" {
  description = "Name of the user-assigned managed identity used by the application."
  type        = string
  default     = "id-policy-rag-app"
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
