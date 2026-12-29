variable "name" {
  description = "Globally unique container registry name: 5-50 alphanumeric characters."
  type        = string
}

variable "resource_group_name" {
  description = "Name of the resource group to create the container registry in."
  type        = string
}

variable "location" {
  description = "Azure region for the container registry."
  type        = string
}

variable "sku" {
  description = "SKU of the container registry."
  type        = string
  default     = "Basic"
}

variable "admin_enabled" {
  description = "Whether the registry admin user is enabled."
  type        = bool
  default     = false
}
