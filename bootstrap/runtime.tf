resource "aws_iam_role" "fn" {
  for_each           = toset(["processor", "status"])
  name               = "${local.name}-${each.key}"
  assume_role_policy = jsonencode({ Version = "2012-10-17", Statement = [{ Effect = "Allow", Principal = { Service = "lambda.amazonaws.com" }, Action = "sts:AssumeRole" }] })
}
resource "aws_iam_role_policy" "fn" {
  for_each = toset(["processor", "status"])
  role     = aws_iam_role.fn[each.key].id
  name     = "runtime"
  policy = jsonencode({ Version = "2012-10-17", Statement = concat([
    { Effect = "Allow", Action = ["logs:CreateLogStream", "logs:PutLogEvents"], Resource = "arn:aws:logs:${local.suffix}:log-group:/aws/lambda/${local.name}-${each.key}:*" },
    { Effect = "Allow", Action = ["dynamodb:GetItem"], Resource = "arn:aws:dynamodb:${local.suffix}:table/${local.name}-jobs" }
    ], each.key == "processor" ? [
    { Effect = "Allow", Action = ["dynamodb:PutItem"], Resource = "arn:aws:dynamodb:${local.suffix}:table/${local.name}-jobs" },
    { Effect = "Allow", Action = ["s3:GetObjectVersion"], Resource = "arn:aws:s3:::${local.name}-uploads-${var.account}-ap-south-1/uploads/*.csv" },
    { Effect = "Allow", Action = ["sqs:ReceiveMessage", "sqs:GetQueueAttributes", "sqs:DeleteMessage"], Resource = "arn:aws:sqs:${local.suffix}:${local.name}-processing" }
  ] : []) })
}
