module "vpc" {
  source = "./vpc"

  aws_region              = var.aws_region
  project_name            = var.project_name
  environment             = var.environment
  cluster_name            = var.cluster_name
  vpc_cidr                = var.vpc_cidr
  availability_zone_count = var.availability_zone_count
  nat_gateway_count       = var.nat_gateway_count
}

module "iam" {
  source = "./iam"

  aws_region   = var.aws_region
  project_name = var.project_name
  environment  = var.environment
}

module "eks" {
  source = "./eks"

  aws_region   = var.aws_region
  project_name = var.project_name
  environment  = var.environment
  cluster_name = var.cluster_name
  cni_role_arn = module.iam.eks_cni_role_arn

  kubernetes_version = var.kubernetes_version

  private_subnet_ids = module.vpc.private_subnet_ids

  cluster_role_arn = module.iam.eks_cluster_role_arn
  node_role_arn    = module.iam.eks_node_role_arn

  endpoint_public_access_cidrs = var.endpoint_public_access_cidrs

  node_instance_types = var.node_instance_types
  node_desired_size   = var.node_desired_size
  node_min_size       = var.node_min_size
  node_max_size       = var.node_max_size

  depends_on = [
    module.vpc,
    module.iam
  ]
}
