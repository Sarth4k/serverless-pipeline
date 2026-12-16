"""Fail closed on project security regressions in Terraform mock plans."""
import json
import subprocess
from pathlib import Path


def plan(root):
    result = subprocess.run(["terraform", "-chdir="+root, "test", "-verbose", "-json"],
                            stdout=subprocess.PIPE, check=True)
    data = [json.loads(line) for line in result.stdout.splitlines()]
    changes = next(row["test_plan"]["resource_changes"] for row in data if "test_plan" in row)
    return {r["address"]: r["change"]["after"] for r in changes if r["mode"] == "managed"}


def require(test, reason):
    if not test:
        raise SystemExit("FAIL: "+reason)
    print("PASS", reason)


for root, bucket in [("bootstrap", "state"), ("infra", "uploads")]:
    resources = plan(root)
    def resource(kind):
        return resources["aws_s3_bucket_"+kind+"."+bucket]
    block = resource("public_access_block")
    require(all(block[k] for k in ["block_public_acls", "ignore_public_acls",
                                    "block_public_policy", "restrict_public_buckets"]), bucket+" private")
    require(resource("versioning")["versioning_configuration"][0]["status"] == "Enabled", bucket+" versions")
    encryption = resource("server_side_encryption_configuration")["rule"][0]
    require(encryption["apply_server_side_encryption_by_default"][0]["sse_algorithm"] == "AES256", bucket+" encryption")
    require(resource("ownership_controls")["rule"][0]["object_ownership"] == "BucketOwnerEnforced", bucket+" ownership")
    require("aws_s3_bucket_policy."+bucket in resources and "aws:SecureTransport" in
            Path(root, "storage.tf").read_text(), bucket+" TLS policy present")
    require(all(not name.startswith(("aws_iam_access_key.", "aws_iam_user.", "aws_lambda_function_url."))
                for name in resources), root+" no static identities or function URLs")
    if root == "bootstrap":
        require(len([k for k in resources if k.startswith("aws_iam_role.fn")]) == 2, "separate runtime roles")
        trust = Path(root, "identity.tf").read_text()
        require(all(x in trust for x in ["StringEquals", "sts.amazonaws.com",
                "repo:Sarth4k@113513760/serverless-pipeline@1499621256:ref:refs/heads/main", "sts:AssumeRoleWithWebIdentity"])
                and "AdministratorAccess" not in trust, "OIDC trust markers")
        continue
    require(resources["aws_apigatewayv2_route.status"]["authorization_type"] == "AWS_IAM", "signed API")
    require(all(resources["aws_sqs_queue."+name]["sqs_managed_sse_enabled"] for name in ["main","dead"]), "queue encryption")

    require(all(resources[f'aws_cloudwatch_log_group.fn["{name}"]']["retention_in_days"] == 7
                for name in ["processor","status"]), "bounded logs")
    require(resources["aws_dynamodb_table.jobs"]["ttl"][0]["enabled"], "job TTL")
    require(resources["aws_lambda_event_source_mapping.main"]["batch_size"] <= 5, "bounded batches")
    require(all(x in Path(root, "events.tf").read_text() for x in ["aws:SourceAccount","aws:SourceArn","byQueue"]),
            "queue source and redrive restrictions present")
