import json
import os
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import boto3
import pytest
from moto import mock_aws

GOOD = b"id,name,email,amount\n1,Ada,a@b.co,12.95\n"


@pytest.fixture
def pipeline(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-south-1")
    monkeypatch.setenv("BUCKET", "demo-uploads")
    monkeypatch.setenv("TABLE", "jobs")
    with mock_aws():
        from src import processor as p, status
        db = boto3.resource("dynamodb")
        t = db.create_table(TableName="jobs", BillingMode="PAY_PER_REQUEST",
                            KeySchema=[dict(AttributeName="job_id", KeyType="HASH")],
                            AttributeDefinitions=[dict(AttributeName="job_id", AttributeType="S")])
        p.table = status.table = t
        s = p.s3 = boto3.client("s3")
        b = os.environ["BUCKET"]
        s.create_bucket(Bucket=b, CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
        s.put_bucket_versioning(Bucket=b, VersioningConfiguration={"Status": "Enabled"})

        def upload(data=GOOD):
            k = "uploads/a b.csv"
            v = s.put_object(Bucket=b, Key=k, Body=data)["VersionId"]
            record = {"s3": {"bucket": {"name": b}, "object": {"key": "uploads/a+b.csv", "versionId": v}}}
            return {"messageId": v, "body": json.dumps({"Records": [record]})}, p.identity(b, k, v)

        yield p, status, upload


def run(p, *messages):
    return p.handler({"Records": messages}, None)["batchItemFailures"]


def get(status, job):
    return status.handler({"pathParameters": {"job_id": job}}, None)


@pytest.mark.parametrize("data,state,bad", [
    (GOOD, "COMPLETED", 0), (b"wrong", "FAILED", 0),
    (GOOD+b"2,x\n", "COMPLETED_WITH_ERRORS", 1),
    (GOOD+b"0,,bad,NaN\n", "COMPLETED_WITH_ERRORS", 1),
    (GOOD+b'"oops', "FAILED", 0), (b"x"*1048577, "FAILED", 0)])
def test_validation(pipeline, data, state, bad):
    p, status, upload = pipeline
    msg, job = upload(data)
    assert not run(p, msg)
    answer = get(status, job)
    assert answer["statusCode"] == 200
    result = json.loads(answer["body"])
    assert result["status"] == state and result["invalid_rows"] == bad
    assert result["valid_rows"] == int(state != "FAILED")
    assert "bucket" not in result


def test_duplicates_and_versions(pipeline):
    p, _, upload = pipeline
    a, first = upload()
    b, second = upload()
    assert first != second
    with patch.object(p.s3, "get_object", wraps=p.s3.get_object) as read:
        assert not run(p, a, a, dict(a, messageId="another"), b)
        assert read.call_count == 2
    assert p.table.scan()["Count"] == 2


def test_overlap_and_stale_owner(pipeline):
    p, status, upload = pipeline
    msg, job = upload()
    original = p.validate

    def overlap(data):
        with patch.object(p, "validate", original), ThreadPoolExecutor(1) as pool:
            assert pool.submit(run, p, msg).result()
            p.table.update_item(Key={"job_id": job}, UpdateExpression="SET lease_until = :v",
                                ExpressionAttributeValues={":v": 0})
            assert not pool.submit(run, p, msg).result()
        return {"status": "FAILED"}

    with patch.object(p, "validate", overlap):
        assert run(p, msg)
    assert json.loads(get(status, job)["body"])["status"] == "COMPLETED"
    assert not run(p, msg)


def test_partial_retry(pipeline):
    p, status, upload = pipeline
    a, job = upload()
    b, other = upload()
    read = p.s3.get_object
    with patch.object(p.s3, "get_object", side_effect=lambda **kw:
                      read(**kw) if kw["VersionId"] == b["messageId"] else 1/0):
        assert run(p, a, b) == [{"itemIdentifier": a["messageId"]}]
    assert json.loads(get(status, other)["body"])["status"] == "COMPLETED"
    p.table.update_item(Key={"job_id": job}, UpdateExpression="SET lease_until = :v",
                        ExpressionAttributeValues={":v": 0})
    assert not run(p, a)


def test_errors(pipeline):
    p, status, _ = pipeline
    assert get(status, "wrong")["statusCode"] == 400
    assert get(status, "a"*64)["statusCode"] == 404
    with patch.object(p.table, "get_item", side_effect=Exception("private")):
        result = get(status, "a"*64)
        assert result["statusCode"] == 500 and "private" not in result["body"]
