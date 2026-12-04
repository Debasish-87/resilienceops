locals {
  addon_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# Pod Identity Agent
resource "aws_eks_addon" "pod_identity_agent" {
  cluster_name = aws_eks_cluster.main.name
  addon_name   = "eks-pod-identity-agent"

  resolve_conflicts_on_create = "OVERWRITE"
  resolve_conflicts_on_update = "PRESERVE"

  tags = local.addon_tags

  depends_on = [
    aws_eks_node_group.main
  ]
}

# VPC CNI with dedicated Pod Identity
resource "aws_eks_addon" "vpc_cni" {
  cluster_name = aws_eks_cluster.main.name
  addon_name   = "vpc-cni"

  resolve_conflicts_on_create = "OVERWRITE"
  resolve_conflicts_on_update = "PRESERVE"

  pod_identity_association {
    role_arn        = var.cni_role_arn
    service_account = "aws-node"
  }

  tags = local.addon_tags

  depends_on = [
    aws_eks_node_group.main,
    aws_eks_addon.pod_identity_agent
  ]
}

# CoreDNS
resource "aws_eks_addon" "coredns" {
  cluster_name = aws_eks_cluster.main.name
  addon_name   = "coredns"

  resolve_conflicts_on_create = "OVERWRITE"
  resolve_conflicts_on_update = "PRESERVE"

  tags = local.addon_tags

  depends_on = [
    aws_eks_node_group.main,
    aws_eks_addon.vpc_cni
  ]
}

# Kubernetes service networking
resource "aws_eks_addon" "kube_proxy" {
  cluster_name = aws_eks_cluster.main.name
  addon_name   = "kube-proxy"

  resolve_conflicts_on_create = "OVERWRITE"
  resolve_conflicts_on_update = "PRESERVE"

  tags = local.addon_tags

  depends_on = [
    aws_eks_node_group.main,
    aws_eks_addon.vpc_cni
  ]
}
