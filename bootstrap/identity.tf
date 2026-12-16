variable "create_oidc" {
  type    = bool
  default = false
}
resource "aws_iam_openid_connect_provider" "github" {
  count          = var.create_oidc ? 1 : 0
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}
data "aws_iam_openid_connect_provider" "existing" {
  count = var.create_oidc ? 0 : 1
  arn   = "arn:aws:iam::${var.account}:oidc-provider/token.actions.githubusercontent.com"
}
locals {
  prefix    = "arn:aws"
  region    = "ap-south-1"
  suffix    = "${local.region}:${var.account}"
  object    = "arn:aws:s3:::${local.state}/dev/terraform.tfstate"
  functions = [for n in ["processor", "status"] : "arn:aws:lambda:${local.suffix}:function:${local.name}-${n}"]
}
resource "aws_iam_role" "deploy" {
  name = "${local.name}-deploy"
  assume_role_policy = jsonencode({ Version = "2012-10-17", Statement = [{
    Effect    = "Allow", Action = "sts:AssumeRoleWithWebIdentity",
    Principal = { Federated = var.create_oidc ? aws_iam_openid_connect_provider.github[0].arn : data.aws_iam_openid_connect_provider.existing[0].arn },
    Condition = { StringEquals = { "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com", "token.actions.githubusercontent.com:sub" = "repo:Sarth4k@113513760/serverless-pipeline@1499621256:ref:refs/heads/main" } }
  }] })
}
variable "api_id" {
  type    = string
  default = "pending"
  validation {
    condition     = can(regex("^[a-z0-9]+$", var.api_id))
    error_message = "Use the deployed API ID."
  }
}
resource "aws_iam_role_policy" "deploy" {
  name = "release"
  role = aws_iam_role.deploy.id
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = "s3:ListBucket", Resource = aws_s3_bucket.state.arn },
    { Effect = "Allow", Action = ["s3:GetObject", "s3:PutObject"], Resource = [local.object, "${local.object}.tflock"] },
    { Effect = "Allow", Action = "s3:DeleteObject", Resource = "${local.object}.tflock" },
    { Effect = "Allow", Action = ["s3:GetBucket*", "s3:GetEncryptionConfiguration", "s3:GetLifecycleConfiguration", "s3:GetAccelerateConfiguration", "s3:GetReplicationConfiguration", "s3:ListTagsForResource", "s3:GetBucketObjectLockConfiguration", "s3:ListBucket"], Resource = "arn:aws:s3:::${local.name}-uploads-${var.account}-ap-south-1" },
    { Effect = "Allow", Action = ["lambda:GetFunction", "lambda:GetFunctionConfiguration", "lambda:GetFunctionCodeSigningConfig", "lambda:GetFunctionConcurrency", "lambda:GetRuntimeManagementConfig", "lambda:GetPolicy", "lambda:ListVersionsByFunction", "lambda:ListTags", "lambda:UpdateFunctionCode", "lambda:UpdateFunctionConfiguration"], Resource = local.functions },
    { Effect = "Allow", Action = ["lambda:GetEventSourceMapping", "lambda:ListTags"], Resource = "arn:aws:lambda:${local.suffix}:event-source-mapping:*" },
    { Effect = "Allow", Action = ["sqs:GetQueueAttributes", "sqs:ListQueueTags", "sqs:GetQueueUrl"], Resource = "arn:aws:sqs:${local.suffix}:${local.name}-*" },
    { Effect = "Allow", Action = ["dynamodb:DescribeTable", "dynamodb:DescribeContinuousBackups", "dynamodb:DescribeTimeToLive", "dynamodb:ListTagsOfResource"], Resource = "arn:aws:dynamodb:${local.suffix}:table/${local.name}-jobs" },
    { Effect = "Allow", Action = ["logs:ListTagsForResource", "logs:ListTagsLogGroup"], Resource = ["arn:aws:logs:${local.suffix}:log-group:/aws/lambda/${local.name}-*", "arn:aws:logs:${local.suffix}:log-group:/aws/apigateway/${local.name}"] },
    { Effect = "Allow", Action = ["logs:DescribeLogGroups", "cloudwatch:DescribeAlarms"], Resource = "*" },
    { Effect = "Allow", Action = ["cloudwatch:ListTagsForResource", "cloudwatch:PutMetricAlarm"], Resource = "arn:aws:cloudwatch:${local.suffix}:alarm:${local.name}-*" },
    { Effect = "Allow", Action = "apigateway:GET", Resource = ["arn:aws:apigateway:${local.region}::/apis/${var.api_id}", "arn:aws:apigateway:${local.region}::/apis/${var.api_id}/*"] }
  ] })
}
output "deployment_role" { value = aws_iam_role.deploy.arn }
