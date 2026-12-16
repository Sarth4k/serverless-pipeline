import json
import os
import re
import boto3

table = boto3.resource("dynamodb").Table(os.environ["TABLE"])


def reply(code, data):
    return {"statusCode": code, "headers": {"content-type": "application/json"},
            "body": json.dumps(data, default=int)}


def handler(event, context):
    job = (event.get("pathParameters") or {}).get("job_id", "")
    if not re.fullmatch("[a-f0-9]{64}", job):
        return reply(400, {"error": "Invalid job ID"})
    try:
        item = table.get_item(Key={"job_id": job}, ConsistentRead=True).get("Item")
        if not item:
            return reply(404, {"error": "Unknown job"})
        print(json.dumps({"job": job, "status": item["status"]}))
        return reply(200, {k: item[k] for k in ("job_id", "status", "total_rows", "valid_rows",
                           "invalid_rows", "started_at", "finished_at", "error_summary") if k in item})
    except Exception as exc:
        print(json.dumps({"error": type(exc).__name__}))
        return reply(500, {"error": "Status unavailable"})
