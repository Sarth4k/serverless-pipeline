mock_provider "aws" {
  mock_resource "aws_sqs_queue" {
    defaults = { arn = "arn:aws:sqs:ap-south-1:123456789012:example", url = "https://sqs.ap-south-1.amazonaws.com/123456789012/example" }
  }
  mock_resource "aws_iam_role" {
    defaults = { arn = "arn:aws:iam::123456789012:role/demo" }
  }
  mock_resource "aws_lambda_function" {
    defaults = { arn = "arn:aws:lambda:ap-south-1:123456789012:function:demo" }
  }
}
variables { account = "123456789012" }
run "dashboard_enabled" {
  command = plan
  variables { enable_dashboard = true }
  assert {
    condition     = length(aws_cloudwatch_dashboard.main) == 1
    error_message = "Opt-in must create one dashboard."
  }
}
run "controls" {
  assert {
    condition     = length(aws_cloudwatch_dashboard.main) == 0 && length(aws_cloudwatch_metric_alarm.main) == 3
    error_message = "Default must keep alarms without a dashboard."
  }
  command = plan
  assert {
    condition     = aws_apigatewayv2_route.status.authorization_type == "AWS_IAM" && aws_s3_bucket_public_access_block.uploads.restrict_public_buckets && aws_s3_bucket_public_access_block.uploads.block_public_policy && aws_s3_bucket_public_access_block.uploads.block_public_acls && aws_s3_bucket_public_access_block.uploads.ignore_public_acls
    error_message = "Private storage and IAM required."
  }
  assert {
    condition     = aws_sqs_queue.main.visibility_timeout_seconds >= 6 * aws_lambda_function.fn["processor"].timeout && aws_sqs_queue.main.sqs_managed_sse_enabled && aws_sqs_queue.dead.sqs_managed_sse_enabled && contains(aws_lambda_event_source_mapping.main.function_response_types, "ReportBatchItemFailures")
    error_message = "Unsafe queue settings."
  }
  assert {
    condition     = aws_s3_bucket_versioning.uploads.versioning_configuration[0].status == "Enabled" && aws_dynamodb_table.jobs.billing_mode == "PAY_PER_REQUEST" && aws_lambda_event_source_mapping.main.scaling_config[0].maximum_concurrency == 2
    error_message = "Identity or cost controls changed."
  }
}
