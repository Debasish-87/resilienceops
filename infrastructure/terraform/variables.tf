variable "aws_region" {
  description = "AWS deployment region"
  type        = string
  default     = "ap-south-1"
}

variable "project_name" {
  description = "ResilienceOps project name"
  type        = string
  default     = "resilienceops"
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "dev"
}

variable "vpc_cidr" {
  description = "Project VPC CIDR"
  type        = string
  default     = "10.20.0.0/16"
}

variable "availability_zone_count" {
  description = "Number of availability zones"
  type        = number
  default     = 2

  validation {
    condition     = var.availability_zone_count == 2
    error_message = "ResilienceOps currently requires exactly two Availability Zones."
  }
}

variable "cluster_name" {
  description = "EKS cluster name"
  type        = string
  default     = "resilienceops-dev"
}

variable "kubernetes_version" {
  description = "EKS Kubernetes version"
  type        = string
}

variable "endpoint_public_access_cidrs" {
  description = "Trusted public IP CIDRs for Kubernetes API access"
  type        = list(string)

  validation {
    condition = length(var.endpoint_public_access_cidrs) > 0 && alltrue([
      for cidr in var.endpoint_public_access_cidrs :
      can(cidrhost(cidr, 0))
    ])
    error_message = "Provide at least one valid trusted CIDR."
  }
}

variable "node_instance_types" {
  description = "EC2 worker node instance types"
  type        = list(string)
  default     = ["t3.medium"]
}

variable "node_desired_size" {
  description = "Desired number of worker nodes"
  type        = number
  default     = 2
}

variable "node_min_size" {
  description = "Minimum number of worker nodes"
  type        = number
  default     = 2
}

variable "node_max_size" {
  description = "Maximum number of worker nodes"
  type        = number
  default     = 4

  validation {
    condition = (
      var.node_min_size >= 1 &&
      var.node_min_size <= var.node_desired_size &&
      var.node_desired_size <= var.node_max_size
    )
    error_message = "Worker scaling must satisfy min_size <= desired_size <= max_size, with min_size >= 1."
  }
}

variable "nat_gateway_count" {
  description = "Number of NAT Gateways"
  type        = number
  default     = 1

  validation {
    condition     = var.nat_gateway_count >= 1 && var.nat_gateway_count <= 2
    error_message = "nat_gateway_count must be 1 or 2."
  }
}
