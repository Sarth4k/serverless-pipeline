"""Exercise the handlers with an in-memory conditional-write adapter."""
import io
import json
import os
import runpy
import sys
import unittest
from threading import Lock
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from concurrent.futures import ThreadPoolExecutor


class Conflict(Exception):
    response = {"Error": {"Code": "ConditionalCheckFailedException"}}


class Table:
    def __init__(self):
        self.rows = {}
        self.lock = Lock()

    def get_item(self, Key, **kwargs):
        return {"Item": self.rows.get(Key["job_id"])}

    def put_item(self, Item, ExpressionAttributeValues, **kwargs):
        with self.lock:
            old = self.rows.get(Item["job_id"], {})
            vals = ExpressionAttributeValues
            if ":o" in vals:
                if old.get("owner") != vals[":o"]:
                    raise Conflict()
            elif old and old.get("lease_until", float("inf")) > vals[":now"]:
                raise Conflict()
            self.rows[Item["job_id"]] = Item.copy()


class Offline(unittest.TestCase):
    def setUp(self):
        sdk = MagicMock()
        self.table = sdk.resource.return_value.Table.return_value = Table()
        self.s3 = sdk.client.return_value
        with patch.dict(sys.modules, {"boto3": sdk, "botocore.exceptions": SimpleNamespace(ClientError=Conflict)}), patch.dict(os.environ, TABLE="jobs"):
            self.process = runpy.run_path("src/processor.py")["handler"]
            self.status = runpy.run_path("src/status.py")["handler"]
        env = patch.dict(os.environ, BUCKET="uploads")
        env.start()
        self.addCleanup(env.stop)
        self.s3.get_object.side_effect = self.read

    def read(self, VersionId, **kwargs):
        from pathlib import Path
        data = Path("samples", VersionId+".csv").read_bytes()
        return dict(Body=io.BytesIO(data), ContentLength=len(data))

    def send(self, *versions):
        messages = []
        for v in versions:
            source = dict(bucket=dict(name="uploads"), object=dict(key="uploads/x.csv", versionId=v))
            messages.append(dict(messageId=v, body=json.dumps(dict(Records=[dict(s3=source)]))))
        return self.process(dict(Records=messages), None)["batchItemFailures"]

    def test_samples(self):
        self.assertEqual(self.send("valid", "mixed", "invalid-rows", "invalid-headers"), [])
        for job, item in self.table.rows.items():
            expected = {"valid": ("COMPLETED", 1, 0), "mixed": ("COMPLETED_WITH_ERRORS", 1, 2),
                        "invalid-rows": ("COMPLETED_WITH_ERRORS", 0, 2), "invalid-headers": ("FAILED", 0, 0)}
            response = self.status(dict(pathParameters=dict(job_id=job)), None)
            self.assertEqual(response["statusCode"], 200)
            body = json.loads(response["body"])
            self.assertEqual((body["status"], body["valid_rows"], body["invalid_rows"]), expected[item["version"]])
            self.assertNotIn("object_key", body)

    def test_simultaneous_duplicates(self):
        with ThreadPoolExecutor(5) as pool:
            list(pool.map(self.send, ["valid"]*10))
        self.assertEqual(self.send("valid", "valid"), [])
        self.assertEqual(len(self.table.rows), 1)
        self.assertEqual(self.s3.get_object.call_count, 1)

    def test_retry(self):
        self.s3.get_object.side_effect = [TimeoutError(), self.read("valid")]
        self.assertEqual(self.send("mixed", "valid"), [{"itemIdentifier": "mixed"}])
        self.assertTrue(self.send("mixed"))
        for row in self.table.rows.values():
            if row["status"] == "PROCESSING":
                row["lease_until"] = 0
        self.s3.get_object.side_effect = self.read
        self.assertFalse(self.send("mixed"))
        self.assertEqual(len(self.table.rows), 2)

    def test_status_errors(self):
        event = dict(pathParameters=dict(job_id="a"*64))
        self.assertEqual(self.status(event, None)["statusCode"], 404)
        self.assertEqual(self.status({}, None)["statusCode"], 400)
        with patch.object(self.table, "get_item", side_effect=Exception("private")):
            result = self.status(event, None)
            self.assertEqual(result["statusCode"], 500)
            self.assertNotIn("private", result["body"])
