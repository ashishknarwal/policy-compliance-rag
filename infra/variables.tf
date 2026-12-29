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
