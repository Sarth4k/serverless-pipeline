mock_provider "aws" {}
variables {
  account     = "123456789012"
  create_oidc = true
}
run "controls" {
  command = plan
  assert {
    condition     = aws_s3_bucket_public_access_block.state.block_public_policy && aws_s3_bucket_public_access_block.state.restrict_public_buckets && aws_s3_bucket_versioning.state.versioning_configuration[0].status == "Enabled"
    error_message = "Check state protections."
  }
}
