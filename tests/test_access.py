import json
from pathlib import Path
import pytest
from scripts.policies import build
from scripts.check_destroy import check

ACCOUNT = "123456789012"
API = "a1b2c3d4e5"


def test_policy_examples_and_limits():
    docs = build(ACCOUNT, API)
    docs["api-initial"] = build(ACCOUNT)["api-initial"]
    for name, policy in docs.items():
        assert json.loads(Path("iam", name+".json").read_text()) == policy
        assert len(json.dumps(policy, separators=(",",":"))) <= 6144
        for row in policy["Statement"]:
            assert not any("*" in action for action in row["Action"])
            if "*" in row["Resource"]:
                assert "Condition" in row


def test_regular_role():
    docs = build(ACCOUNT, API)
    rows = [row for name, doc in docs.items() if name.startswith("app-") for row in doc["Statement"]]
    for row in rows:
        for action in row["Action"]:
            if action.startswith("iam:"):
                assert action == "iam:PassRole"
                assert row["Condition"]["StringEquals"]["iam:PassedToService"] == "lambda.amazonaws.com"
            if action == "apigateway:DELETE":
                assert all(API in arn for arn in row["Resource"])
            if action.startswith("s3:Delete"):
                assert all("-state-" not in arn or arn.endswith(".tflock") for arn in row["Resource"])
            assert "Dashboard" not in action
    assert "app-api" not in build(ACCOUNT)
    assert "api-initial" not in docs
    with pytest.raises(ValueError):
        build(ACCOUNT, "*")


def test_destroy_guard():
    def row(address, **before):
        return [{"address":address, "mode":"managed","change":{"actions":["delete"],"before":before}}]
    assert check("infra", ACCOUNT, row("aws_apigatewayv2_api.api",id=API),API)==1
    for example in [row("aws_apigatewayv2_api.api",id="otherapi00"),
                    row("aws_s3_bucket.uploads",bucket="schoolms"),
                    row("aws_dynamodb_table.jobs",name="serverless-pipeline-dev-jobs",tags_all={"Project":"SchoolMS"}),
                    row("aws_iam_role.deploy",name="serverless-pipeline-dev-deploy")]:
        with pytest.raises(ValueError):
            check("infra", ACCOUNT, example, API)
    oidc = row("aws_iam_openid_connect_provider.github[0]",
               arn=f"arn:aws:iam::{ACCOUNT}:oidc-provider/token.actions.githubusercontent.com")
    with pytest.raises(ValueError):
        check("bootstrap",ACCOUNT,oidc)
    assert check("bootstrap",ACCOUNT,oidc,exclusive_oidc=True)==1

def test_gateway_tag_creation():
    rows = build(ACCOUNT)["api-initial"]["Statement"]
    grant, = [r for r in rows if "/tags/" in r["Resource"][0]]
    assert grant["Action"] == ["apigateway:POST"]
    assert grant["Resource"][0].endswith("%2Fv2%2Fapis%2F*")
    assert grant["Condition"]["StringEquals"]["aws:RequestTag/Project"] == "serverless-pipeline"
