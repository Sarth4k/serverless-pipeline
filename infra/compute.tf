locals {
  functions = toset(["processor", "status"])
}
# tfsec:ignore:aws-cloudwatch-log-group-customer-key
resource "aws_cloudwatch_log_group" "fn" {
  for_each          = local.functions
  name              = "/aws/lambda/${local.name}-${each.key}"
  retention_in_days = 7
}
# tfsec:ignore:aws-lambda-enable-tracing
resource "aws_lambda_function" "fn" {
  for_each         = local.functions
  function_name    = "${local.name}-${each.key}"
  role             = "arn:aws:iam::${var.account}:role/${local.name}-${each.key}"
  filename         = "../build/${each.key}.zip"
  source_code_hash = filebase64sha256("../build/${each.key}.zip")
  runtime          = "python3.12"
  handler          = "${each.key}.handler"
  memory_size      = each.key == "processor" ? 256 : 128
  timeout          = each.key == "processor" ? 30 : 5
  environment {
    variables = merge({ TABLE = aws_dynamodb_table.jobs.name }, each.key == "processor" ? { BUCKET = aws_s3_bucket.uploads.id } : {})
  }
  depends_on = [aws_cloudwatch_log_group.fn]
}
resource "aws_apigatewayv2_api" "api" {
  name          = "${local.name}-api"
  protocol_type = "HTTP"
}
resource "aws_apigatewayv2_integration" "status" {
  api_id                 = aws_apigatewayv2_api.api.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.fn["status"].invoke_arn
  payload_format_version = "2.0"
}
resource "aws_apigatewayv2_route" "status" {
  api_id             = aws_apigatewayv2_api.api.id
  route_key          = "GET /jobs/{job_id}"
  authorization_type = "AWS_IAM"
  target             = "integrations/${aws_apigatewayv2_integration.status.id}"
}
resource "aws_apigatewayv2_stage" "dev" {
  api_id      = aws_apigatewayv2_api.api.id
  name        = "dev"
  auto_deploy = true
  access_log_settings {
    destination_arn = aws_cloudwatch_log_group.api.arn
    format          = jsonencode({ requestId = "$context.requestId", route = "$context.routeKey", status = "$context.status", latency = "$context.responseLatency" })
  }
  default_route_settings {
    throttling_burst_limit = 5
    throttling_rate_limit  = 2
  }
}
resource "aws_lambda_permission" "api" {
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.fn["status"].function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.api.execution_arn}/dev/GET/jobs/*"
}
output "endpoint" { value = aws_apigatewayv2_stage.dev.invoke_url }
output "caller_resource" { value = "${aws_apigatewayv2_api.api.execution_arn}/dev/GET/jobs/*" }

# tfsec:ignore:aws-cloudwatch-log-group-customer-key
resource "aws_cloudwatch_log_group" "api" {
  name              = "/aws/apigateway/${local.name}"
  retention_in_days = 7
}
