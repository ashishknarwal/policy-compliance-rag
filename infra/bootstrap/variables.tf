variable "resource_group_name" {
  description = "Name of the resource group that holds the Terraform state storage account."
  type        = string
  default     = "rg-policy-rag-tfstate"
}

variable "location" {
  description = "Azure region for the bootstrap resources."
  type        = string
  default     = "swedencentral"
}
