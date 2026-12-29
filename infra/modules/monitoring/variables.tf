variable "log_analytics_workspace_name" {
  description = "Name of the Log Analytics workspace: 4-63 letters, digits and dashes."
  type        = string
}

variable "application_insights_name" {
  description = "Name of the Application Insights component."
  type        = string
}

variable "resource_group_name" {
  description = "Name of the resource group to create the monitoring resources in."
  type        = string
}

variable "location" {
  description = "Azure region for the monitoring resources."
  type        = string
}

variable "retention_in_days" {
  description = "Log retention period of the Log Analytics workspace, in days."
  type        = number
  default     = 30
}
