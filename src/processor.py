import csv
import hashlib
import io
import json
import os
import re
import time
import uuid
from urllib.parse import unquote_plus

import boto3
from botocore.exceptions import ClientError

table = boto3.resource("dynamodb").Table(os.environ["TABLE"])
s3 = boto3.client("s3")
LIMIT = 1048576


def identity(bucket, key, version):
    return hashlib.sha256(json.dumps([bucket, key, version]).encode()).hexdigest()


def validate(body):
    try:
        rows = csv.reader(io.StringIO(body.decode("utf-8-sig"), newline=""), strict=True)
        if next(rows, []) != ["id", "name", "email", "amount"]:
            raise ValueError("Invalid header")
        errors = []
        count = 0
        for count, row in enumerate(rows, 1):
            if count > 1000:
                raise ValueError("Too many rows")
            problem = "columns"
            if len(row) == 4:
                ident, name, email, amount = map(str.strip, row)
                checks = {
                    "id": re.fullmatch(r"[1-9][0-9]*", ident),
                    "name": name,
                    "email": re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email),
                    "amount": re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?", amount),
                }
                problem = ",".join(k for k, ok in checks.items() if not ok)
            if problem:
                errors.append(f"{count}:{problem}")
        if not count:
            raise ValueError("Empty file")
        return {"status": "COMPLETED_WITH_ERRORS" if errors else "COMPLETED",
                "total_rows": count, "valid_rows": count-len(errors),
                "invalid_rows": len(errors), "error_summary": errors}
    except (UnicodeError, csv.Error):
        raise ValueError("Malformed CSV") from None


def process(event):
    source = event["s3"]
    bucket = source["bucket"]["name"]
    obj = source["object"]
    key = unquote_plus(obj["key"])
    version = obj["versionId"]
    if (bucket != os.environ["BUCKET"] or not key.startswith("uploads/")
            or not key.endswith(".csv") or not version or version == "null"):
        raise RuntimeError("Unexpected source")
    job = identity(bucket, key, version)
    now = int(time.time())
    item = dict(job_id=job, bucket=bucket, object_key=key, version=version,
                status="PROCESSING", owner=str(uuid.uuid4()), started_at=now,
                lease_until=now+60, expires_at=now+30*86400)
    try:
        table.put_item(Item=item, ConditionExpression="attribute_not_exists(job_id) OR lease_until <= :now",
                       ExpressionAttributeValues={":now": now})
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
        current = table.get_item(Key={"job_id": job}, ConsistentRead=True)["Item"]
        if current["status"] == "PROCESSING":
            raise RuntimeError("Busy")
        print(json.dumps({"job": job, "event": "duplicate"}))
        return
    result = s3.get_object(Bucket=bucket, Key=key, VersionId=version)
    stream = result["Body"]
    try:
        data = stream.read(LIMIT+1)
    finally:
        stream.close()
    if len(data) != min(result["ContentLength"], LIMIT+1):
        raise IOError("Incomplete download")
    try:
        if len(data) > LIMIT:
            raise ValueError("File too large")
        item.update(validate(data))
    except ValueError as exc:
        item.update(status="FAILED", error_summary=[str(exc)], total_rows=0,
                    valid_rows=0, invalid_rows=0)
    del item["lease_until"]
    owner = item.pop("owner")
    item["finished_at"] = int(time.time())
    table.put_item(Item=item, ConditionExpression="#o = :o",
                   ExpressionAttributeNames={"#o": "owner"}, ExpressionAttributeValues={":o": owner})
    print(json.dumps({"job": job, "status": item["status"]}))


def handler(event, context):
    failures = []
    for msg in event["Records"]:
        try:
            body = json.loads(msg["body"])
            if body.get("Event") == "s3:TestEvent":
                continue
            for record in body["Records"]:
                process(record)
        except Exception as exc:
            print(json.dumps({"message": msg["messageId"], "retry": type(exc).__name__,
                              "code": getattr(exc, "response", {}).get("Error", {}).get("Code")}))
            failures.append({"itemIdentifier": msg["messageId"]})
    return {"batchItemFailures": failures}
