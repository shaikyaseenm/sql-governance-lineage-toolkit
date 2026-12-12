variable "project_prefix" {
  type        = string
  description = "Short organizational prefix for governed resources."
  default     = "ent-analytics"
}

variable "environment" {
  type        = string
  description = "Target deployment environment (dev, staging, prod)."
  default     = "dev"
}
