variable "name" {
  description = "Globally unique storage account name: 3-24 lowercase letters and digits."
  type        = string
}

variable "resource_group_name" {
  description = "Name of the resource group to create the storage account in."
  type        = string
}

variable "location" {
  description = "Azure region for the storage account."
  type        = string
}

variable "container_name" {
  description = "Name of the private blob container for raw policy documents."
  type        = string
  default     = "raw-policies"
}
