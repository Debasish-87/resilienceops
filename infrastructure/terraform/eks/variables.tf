variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "ap-south-1"
}

variable "project_name" {
  description = "Project name"
  type        = string
  default     = "resilienceops"
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "dev"
}

variable "cluster_name" {
  description = "EKS cluster name"
  type        = string
  default     = "resilienceops-dev"
}

variable "kubernetes_version" {
  description = "Kubernetes version supported by Amazon EKS"
  type        = string
}

variable "private_subnet_ids" {
  description = "Private subnet IDs across Availability Zones"
  type        = list(string)

  validation {
    condition     = length(var.private_subnet_ids) >= 2
    error_message = "At least two private subnets are required for multi-AZ deployment."
  }
}

variable "cluster_role_arn" {
  description = "IAM role ARN for EKS control plane"
  type        = string
}

variable "node_role_arn" {
  description = "IAM role ARN for EKS worker nodes"
  type        = string
}

variable "endpoint_public_access_cidrs" {
  description = "Trusted CIDR ranges allowed to access the public Kubernetes API endpoint"
  type        = list(string)

  validation {
    condition = alltrue([
      for cidr in var.endpoint_public_access_cidrs :
      can(cidrhost(cidr, 0))
    ])
    error_message = "Every endpoint access entry must be a valid CIDR."
  }
}

variable "node_instance_types" {
  description = "EC2 instance types for worker nodes"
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
}

variable "node_disk_size" {
  description = "Worker node root disk size in GiB"
  type        = number
  default     = 30
}

variable "cni_role_arn" {
  description = "Dedicated IAM role for VPC CNI Pod Identity"
  type        = string
}
