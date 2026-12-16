locals {
  metrics = {
    processor = ["AWS/Lambda", "Errors", "FunctionName", aws_lambda_function.fn["processor"].function_name, "Sum", 1]
    status    = ["AWS/Lambda", "Errors", "FunctionName", aws_lambda_function.fn["status"].function_name, "Sum", 1]
    age       = ["AWS/SQS", "ApproximateAgeOfOldestMessage", "QueueName", aws_sqs_queue.main.name, "Maximum", 300]
    dead      = ["AWS/SQS", "ApproximateNumberOfMessagesVisible", "QueueName", aws_sqs_queue.dead.name, "Maximum", 1]
    depth     = ["AWS/SQS", "ApproximateNumberOfMessagesVisible", "QueueName", aws_sqs_queue.main.name, "Maximum", 1]
    api       = ["AWS/ApiGateway", "5xx", "ApiId", aws_apigatewayv2_api.api.id, "Sum", 1]
    denied    = ["AWS/ApiGateway", "4xx", "ApiId", aws_apigatewayv2_api.api.id, "Sum", 1]
  }
  charts = concat([for m in values(local.metrics) : m], [for f in values(aws_lambda_function.fn) : ["AWS/Lambda", "Invocations", "FunctionName", f.function_name, "Sum", 1]], [for f in values(aws_lambda_function.fn) : ["AWS/Lambda", "Duration", "FunctionName", f.function_name, "Maximum", 1]])
}
variable "enable_dashboard" {
  type        = bool
  default     = false
  description = "Create the optional paid dashboard. Alarms remain enabled."
}
resource "aws_cloudwatch_dashboard" "main" {
  count          = var.enable_dashboard ? 1 : 0
  dashboard_name = "${local.name}-dashboard"
  dashboard_body = jsonencode({ widgets = [for i, m in local.charts : {
    type       = "metric", width = 8, height = 5, x = (i % 3) * 8, y = floor(i / 3) * 5,
    properties = { region = "ap-south-1", period = 60, stat = m[4], metrics = [slice(m, 0, 4)], title = "${m[1]} ${m[3]}" }
  }] })
}
resource "aws_cloudwatch_metric_alarm" "main" {
  for_each = { for k, m in local.metrics : k => m if contains(["age", "dead", "processor"], k) }
  alarm_description = {
    age       = "Oldest job is at least five minutes old. Check Lambda throttles and the event source mapping."
    dead      = "A job exhausted its retries. Inspect processor logs and correct the cause before redrive."
    processor = "A Lambda invocation failed. Check timeout, memory and CloudWatch logs for this minute."
  }[each.key]
  alarm_name          = "${local.name}-${each.key}"
  namespace           = each.value[0]
  metric_name         = each.value[1]
  dimensions          = { (each.value[2]) = each.value[3] }
  statistic           = each.value[4]
  threshold           = each.value[5]
  comparison_operator = "GreaterThanOrEqualToThreshold"
  period              = 60
  evaluation_periods  = 1
  treat_missing_data  = "notBreaching"
}
