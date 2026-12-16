terraform {
  backend "s3" {
    region       = "ap-south-1"
    key          = "dev/terraform.tfstate"
    encrypt      = true
    use_lockfile = true
  }
  required_version = ">= 1.10, < 2.0"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.0" }
  }
}
variable "account" {
  type = string
  validation {
    condition     = can(regex("^[0-9]{12}$", var.account))
    error_message = "Provide the expected AWS account."
  }
}
locals {
  name  = "serverless-pipeline-dev"
  state = "${local.name}-state-${var.account}-ap-south-1"
}
provider "aws" {
  region              = "ap-south-1"
  allowed_account_ids = [var.account]
  default_tags {
    tags = { Project = "serverless-pipeline", Environment = "dev", Owner = "Sarth4k", ManagedBy = "Terraform", Purpose = "DevOps-Portfolio" }
  }
}
