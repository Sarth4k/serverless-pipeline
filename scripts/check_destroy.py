"""Read a saved destroy plan locally. Never apply or print its contents."""
import argparse
import json
import re
import subprocess
from pathlib import Path

NAME = "serverless-pipeline-dev"


def check(root, account, changes, api_id=None, exclusive_oidc=False):
    if root not in ("bootstrap", "infra") or not re.fullmatch("[0-9]{12}", account):
        raise ValueError("Invalid scope")
    n = NAME
    boot = root == "bootstrap"
    bucket = f"{n}-{'state' if boot else 'uploads'}-{account}-ap-south-1"
    group = "state" if boot else "uploads"
    targets = {"aws_s3_bucket."+group: ("bucket", bucket)}
    for kind in ("public_access_block", "ownership_controls", "versioning",
                 "server_side_encryption_configuration", "policy", "lifecycle_configuration"):
        targets[f"aws_s3_bucket_{kind}.{group}"] = ("bucket", bucket)
    if boot:
        targets["aws_iam_role.deploy"] = ("name", n+"-deploy")
        targets["aws_iam_role_policy.deploy"] = ("role", n+"-deploy")
        if exclusive_oidc:
            targets["aws_iam_openid_connect_provider.github[0]"] = (
                "arn", f"arn:aws:iam::{account}:oidc-provider/token.actions.githubusercontent.com")
    else:
        if not re.fullmatch("[a-z0-9]{10}", api_id or ""):
            raise ValueError("Supply independently verified API ID")
        fn = f"arn:aws:lambda:ap-south-1:{account}:function:{n}-processor"
        targets.update({
            "aws_s3_bucket_notification.events": ("bucket", bucket),
            "aws_dynamodb_table.jobs": ("name", n+"-jobs"),
            "aws_lambda_permission.api": ("function_name", n+"-status"),
            "aws_lambda_event_source_mapping.main": ("function_arn", fn),
            "aws_cloudwatch_dashboard.main[0]": ("dashboard_name", n+"-dashboard"),
            "aws_cloudwatch_log_group.api": ("name", "/aws/apigateway/"+n),
            "aws_apigatewayv2_api.api": ("id", api_id)})
        for address in ("integration.status", "route.status", "stage.dev"):
            targets["aws_apigatewayv2_"+address] = ("api_id", api_id)
        for key, suffix in [("main","processing"), ("dead","dlq")]:
            targets["aws_sqs_queue."+key] = ("name", n+"-"+suffix)
            policy = "policy" if key == "main" else "redrive_allow_policy"
            targets[f"aws_sqs_queue_{policy}.{key}"] = (
                "queue_url", f"https://sqs.ap-south-1.amazonaws.com/{account}/{n}-{suffix}")
        for key in ("processor","age","dead"):
            targets[f'aws_cloudwatch_metric_alarm.main["{key}"]'] = ("alarm_name", n+"-"+key)
    for key in ("processor", "status"):
        suffix = f'.fn["{key}"]'
        if boot:
            targets["aws_iam_role"+suffix] = ("name", n+"-"+key)
            targets["aws_iam_role_policy"+suffix] = ("role", n+"-"+key)
        else:
            targets["aws_lambda_function"+suffix] = ("function_name", n+"-"+key)
            targets["aws_cloudwatch_log_group"+suffix] = ("name", "/aws/lambda/"+n+"-"+key)
    count = 0
    for item in changes:
        if item["mode"] == "data":
            continue
        addr, change = item["address"], item["change"]
        if addr not in targets or change["actions"] != ["delete"]:
            raise ValueError("Unapproved address or action: "+addr)
        field, value = targets[addr]
        old = change["before"]
        if old.get(field) != value or any("schoolms" in str(v).lower() for v in old.values()):
            raise ValueError("Unexpected identity: "+addr)
        arn = old.get("arn") or ""
        if arn.startswith("arn:"):
            parts = arn.split(":")
            if parts[4] not in ("",account) or parts[3] not in ("","ap-south-1"):
                raise ValueError("Wrong account or region: "+addr)
        tags = old.get("tags_all") or {}
        if tags and (tags.get("Project") != "serverless-pipeline" or tags.get("Environment") != "dev"):
            raise ValueError("Unexpected tags: "+addr)
        count += 1
    if not count:
        raise ValueError("No deletions to review")
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", choices=("bootstrap","infra"))
    parser.add_argument("account")
    parser.add_argument("--api-id")
    parser.add_argument("--exclusive-oidc", action="store_true")
    args = parser.parse_args()
    if not Path(args.root,"remove.tfplan").is_file():
        parser.error("Missing reviewed remove.tfplan")
    plan = json.loads(subprocess.check_output(["terraform","-chdir="+args.root,"show","-json","remove.tfplan"]))
    if plan["variables"]["account"]["value"] != args.account:
        parser.error("Unexpected plan account")
    print(check(args.root,args.account,plan["resource_changes"],args.api_id,args.exclusive_oidc),
          "deletions passed local checks. Review live ownership and the complete plan before approval.")