"""Run from repository root after approved deployment."""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen, Request

import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest

parser = argparse.ArgumentParser()
parser.add_argument("file", type=Path)
parser.add_argument("--expect", default="COMPLETED")
args = parser.parse_args()
session = boto3.Session(region_name="ap-south-1")


def output(name):
    return subprocess.check_output(["terraform", "-chdir=infra", "output", "-raw", name], text=True).strip()


bucket = output("uploads")
endpoint = output("endpoint").rstrip("/")
if not endpoint.startswith("https://") or not endpoint.endswith(".execute-api.ap-south-1.amazonaws.com/dev"):
    sys.exit("Unexpected endpoint")
key = "uploads/" + args.file.name
version = session.client("s3").put_object(Bucket=bucket, Key=key, Body=args.file.read_bytes())["VersionId"]
import hashlib
job = hashlib.sha256(json.dumps([bucket, key, version]).encode()).hexdigest()
print("Job", job)


def fetch(identifier, signed=True):
    url = endpoint + "/jobs/" + identifier
    req = AWSRequest(method="GET", url=url)
    if signed:
        SigV4Auth(session.get_credentials().get_frozen_credentials(), "execute-api", "ap-south-1").add_auth(req)
    try:
        with urlopen(Request(url, headers=dict(req.headers)), timeout=10) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        return error.code, {}


assert fetch(job, False)[0] == 403
assert fetch("0"*64)[0] == 404
for attempt in range(40):
    code, body = fetch(job)
    if code == 200 and body["status"] != "PROCESSING":
        print(body)
        assert body["status"] == args.expect
        item = session.resource("dynamodb").Table(output("jobs")).get_item(
            Key={"job_id": job}, ConsistentRead=True)["Item"]
        assert all(item[k] == v for k, v in body.items())
        break
    assert code in (200, 404), code
    time.sleep(3)
else:
    sys.exit("Timed out")
