variable "name" {
  description = "Globally unique search service name: 2-60 lowercase letters, digits and dashes, starting with a letter."
  type        = string
}

variable "resource_group_name" {
  description = "Name of the resource group to create the search service in."
  type        = string
}

variable "location" {
  description = "Azure region for the search service."
  type        = string
}

variable "sku" {
  description = "SKU of the search service."
  type        = string
  default     = "free"
}
