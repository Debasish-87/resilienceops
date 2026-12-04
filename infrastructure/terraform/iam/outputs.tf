output "eks_cluster_role_arn" {
  description = "IAM role ARN for EKS control plane"
  value       = aws_iam_role.eks_cluster.arn
}

output "eks_cluster_role_name" {
  value = aws_iam_role.eks_cluster.name
}

output "eks_node_role_arn" {
  description = "IAM role ARN for EC2 worker nodes"
  value       = aws_iam_role.eks_node.arn
}

output "eks_node_role_name" {
  value = aws_iam_role.eks_node.name
}

output "eks_cni_role_arn" {
  description = "Dedicated IAM role for VPC CNI Pod Identity"
  value       = aws_iam_role.eks_cni.arn
}
