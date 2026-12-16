"""Render offline operator-role policies. Never calls AWS."""
import argparse
import json
import re
from pathlib import Path

NAME = "serverless-pipeline-dev"
REGION = "ap-south-1"


def statement(service, actions, resources, condition=None):
    row = {"Effect": "Allow", "Action": [service+":"+a for a in actions.split()],
           "Resource": [resources] if isinstance(resources, str) else resources}
    if condition:
        row["Condition"] = condition
    return row


def build(account, api_id=None, dashboard=False):
    if not re.fullmatch(r"[0-9]{12}", account):
        raise ValueError("Expected 12 digit AWS account")
    if api_id is not None and not re.fullmatch(r"[a-z0-9]{10}", api_id):
        raise ValueError("Expected a verified HTTP API ID")
    n, r, a = NAME, REGION, account
    zone = f"{r}:{a}"
    s = statement
    state = f"arn:aws:s3:::{n}-state-{a}-{r}"
    uploads = f"arn:aws:s3:::{n}-uploads-{a}-{r}"
    obj = state+"/dev/terraform.tfstate"
    roles = [f"arn:aws:iam::{a}:role/{n}-{x}" for x in ("processor", "status")]
    deploy = f"arn:aws:iam::{a}:role/{n}-deploy"
    oidc = f"arn:aws:iam::{a}:oidc-provider/token.actions.githubusercontent.com"
    functions = [f"arn:aws:lambda:{zone}:function:{n}-{x}" for x in ("processor", "status")]
    region = {"StringEquals": {"aws:RequestedRegion": r}}
    tag = {"StringEquals": {"aws:ResourceTag/Project": "serverless-pipeline",
                            "aws:ResourceTag/Environment": "dev"}}
    policies = {}

    def bucket(arn):
        return s("s3", "CreateBucket DeleteBucket ListBucket GetBucketLocation GetBucketAcl "
                 "GetBucketVersioning PutBucketVersioning GetBucketPolicy PutBucketPolicy DeleteBucketPolicy "
                 "GetBucketPublicAccessBlock PutBucketPublicAccessBlock GetBucketOwnershipControls "
                 "PutBucketOwnershipControls GetBucketTagging PutBucketTagging GetEncryptionConfiguration "
                 "PutEncryptionConfiguration GetLifecycleConfiguration PutLifecycleConfiguration "
                 "GetBucketLogging GetBucketWebsite GetBucketCORS GetBucketNotification "
                 "GetAccelerateConfiguration GetReplicationConfiguration GetBucketRequestPayment "
                 "GetBucketObjectLockConfiguration TagResource UntagResource ListTagsForResource", arn)

    policies["bootstrap"] = [
        bucket(state),
        s("iam", "GetOpenIDConnectProvider ListOpenIDConnectProviderTags", oidc),
        s("iam", "GetRole GetRolePolicy ListRolePolicies ListAttachedRolePolicies ListInstanceProfilesForRole "
          "ListRoleTags CreateRole DeleteRole UpdateRole UpdateRoleDescription UpdateAssumeRolePolicy "
          "PutRolePolicy DeleteRolePolicy TagRole UntagRole", roles+[deploy])]
    policies["provider-create"] = [s("iam", "CreateOpenIDConnectProvider TagOpenIDConnectProvider "
        "UntagOpenIDConnectProvider AddClientIDToOpenIDConnectProvider RemoveClientIDFromOpenIDConnectProvider "
        "UpdateOpenIDConnectProviderThumbprint", oidc)]
    policies["provider-retire"] = [s("iam", "DeleteOpenIDConnectProvider", oidc, tag)]
    for label, arn, prefix in [("state", state, "/dev/terraform.tfstate*"), ("uploads", uploads, "/*")]:
        policies["empty-"+label] = [
            s("s3", "ListBucketVersions ListBucketMultipartUploads GetBucketLocation", arn),
            s("s3", "DeleteObjectVersion DeleteObject AbortMultipartUpload", arn+prefix)]
    policies["app-storage"] = [
        s("s3", "ListBucket GetBucketLocation", state),
        s("s3", "GetObject PutObject", [obj, obj+".tflock"]),
        s("s3", "DeleteObject", obj+".tflock"),
        bucket(uploads), s("s3", "PutBucketNotification", uploads),
        s("sqs", "CreateQueue DeleteQueue GetQueueUrl GetQueueAttributes SetQueueAttributes "
          "ListQueueTags TagQueue UntagQueue", [f"arn:aws:sqs:{zone}:{n}-{q}" for q in ("dlq","processing")]),
        s("dynamodb", "CreateTable DeleteTable UpdateTable DescribeTable DescribeContinuousBackups "
          "DescribeTimeToLive UpdateTimeToLive TagResource UntagResource ListTagsOfResource",
          f"arn:aws:dynamodb:{zone}:table/{n}-jobs")]
    bound = {"ArnEquals": {"lambda:FunctionArn": functions[0]}, **region}
    mapping = f"arn:aws:lambda:{zone}:event-source-mapping:*"
    policies["app-compute"] = [
        s("iam", "PassRole", roles, {"StringEquals": {"iam:PassedToService": "lambda.amazonaws.com"}}),
        s("lambda", "CreateFunction DeleteFunction GetFunction GetFunctionConfiguration GetFunctionConcurrency "
          "GetFunctionCodeSigningConfig GetRuntimeManagementConfig ListVersionsByFunction UpdateFunctionCode "
          "UpdateFunctionConfiguration ListTags TagResource UntagResource", functions),
        s("lambda", "GetPolicy RemovePermission", functions[1]),
        s("lambda", "AddPermission", functions[1], {"StringEquals":{"lambda:Principal":"apigateway.amazonaws.com"}}),
        s("lambda", "CreateEventSourceMapping", "*", bound),
        s("lambda", "GetEventSourceMapping UpdateEventSourceMapping DeleteEventSourceMapping", mapping, bound),
        s("lambda", "ListTags", mapping),
        s("lambda", "TagResource UntagResource", mapping, tag)]
    groups = [f"arn:aws:logs:{zone}:log-group:/aws/{x}" for x in
              [f"lambda/{n}-processor", f"lambda/{n}-status", f"apigateway/{n}"]]
    policies["app-monitor"] = [
        s("logs", "DescribeLogGroups", "*", region),
        s("logs", "CreateLogGroup DeleteLogGroup PutRetentionPolicy DeleteRetentionPolicy ListTagsForResource "
          "TagResource UntagResource ListTagsLogGroup TagLogGroup UntagLogGroup", groups+[g+":*" for g in groups]),
        s("cloudwatch", "DescribeAlarms", "*", region),
        s("cloudwatch", "PutMetricAlarm DeleteAlarms ListTagsForResource TagResource UntagResource",
          [f"arn:aws:cloudwatch:{zone}:alarm:{n}-{x}" for x in ("age","dead","processor")])]
    if dashboard:
        policies["app-monitor"].append(s("cloudwatch", "GetDashboard PutDashboard DeleteDashboards",
                                         f"arn:aws:cloudwatch::{a}:dashboard/{n}-dashboard"))
    root = f"arn:aws:apigateway:{r}::"
    from urllib.parse import quote
    tag_path = root+"/tags/"+quote(root+"/v2/apis/",safe="")
    request_tags = {"StringEquals":{"aws:RequestTag/Project":"serverless-pipeline",
                                      "aws:RequestTag/Environment":"dev"}}
    if api_id:
        api = root+"/apis/"+api_id
        policies["app-api"] = [
            s("apigateway", "TagResource", api+"/stages", request_tags),
            s("apigateway", "GET PATCH DELETE", api),
            s("apigateway", "GET POST", [api+"/"+x for x in ("routes","integrations","stages")]),
            s("apigateway", "GET PATCH DELETE", [api+x for x in ("/routes/*","/integrations/*","/stages/dev")]),
            s("apigateway", "POST", tag_path+api_id+"%2Fstages%2F*", request_tags),
            s("apigateway", "GET POST PUT DELETE", [tag_path+api_id,tag_path+api_id+"%2Fstages%2Fdev"]),
            s("apigateway", "GET PUT DELETE", [root+"/tags/"+x for x in
              (api, api+"/stages/dev", api.replace(":","%3A").replace("/","%2F"),
               (api+"/stages/dev").replace(":","%3A").replace("/","%2F"))])]
    else:
        policies["api-initial"] = [
            s("apigateway", "POST", tag_path+"*", request_tags),
            s("apigateway", "POST", root+"/apis", {"StringEquals":{
                "apigateway:Request/ApiName": n+"-api", "aws:RequestTag/Project":"serverless-pipeline"}}),
            s("apigateway", "GET", root+"/apis/*", tag)]
    return {name: {"Version":"2012-10-17","Statement":rows} for name, rows in policies.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("account")
    parser.add_argument("--api-id")
    parser.add_argument("--dashboard", action="store_true")
    args = parser.parse_args()
    folder = Path("build/iam") / ("scoped" if args.api_id else "initial")
    folder.mkdir(exist_ok=True, parents=True)
    for name, doc in build(args.account, args.api_id, args.dashboard).items():
        (folder/(name+".json")).write_text(json.dumps(doc, indent=2)+"\n")
        print(name)