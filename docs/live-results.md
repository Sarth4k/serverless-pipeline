# Live verification in Mumbai

The following checks used the project roles, synthetic samples and the deployed dev stage. All IDs and times below refer to the December 2026 exercise. The account-wide budget is independent of Terraform. The dashboard and gateway access logging are off. No request payloads or authorization headers are logged.

## Upload to status response

The demo script uploaded each version, computed its deterministic job key, checked unsigned HTTP 403 and signed unknown-job 404, polled the signed endpoint for HTTP 200 and compared returned fields with a consistent DynamoDB read.

| Input | Outcome | Total | Valid | Invalid |
|---|---|---:|---:|---:|
| valid.csv | COMPLETED | 1 | 1 | 0 |
| mixed.csv | COMPLETED_WITH_ERRORS | 3 | 1 | 2 |
| invalid-headers.csv | FAILED | 0 | 0 | 0 |
| invalid-rows.csv | COMPLETED_WITH_ERRORS | 2 | 0 | 2 |

The header failure was terminal. Lambda did not retry bad input. The mixed file reported a bad email and a record with missing name and email plus a malformed amount.

## Recovery evidence

- **Duplicate event.** A real S3 upload was followed by two SQS messages for the same bucket, key and version. Processor logs showed one completion and two duplicate skips for job prefix 6d49351c0eae. A new S3 version intentionally creates a new job.
- **IAM denial.** A temporary Terraform override denied GetObjectVersion only for uploads/iam-exercise.csv on the processor role. The logs showed an AccessDenied retry. The role was restored immediately using Terraform. SQS retried the original job (prefix ebf992356e44) after visibility expired. DynamoDB showed COMPLETED with one valid record, without another upload.
- **Unauthorized API.** Each unsigned lookup was rejected with 403. Signed requests succeeded under the temporary test grant. The negative lookup returned 404 after authentication.
- **API stage deployment.** A missing tag-on-create grant was narrowed to the API ID after initial provisioning. API Gateway then required regional CreateLogDelivery permissions. The approved design uses Lambda logs and API metrics only. The pre-existing empty gateway log group remains managed by Terraform.

For reproducible commands, see [operations](operations.md). The standard role is for infrastructure operations. Testing additionally needs project-scoped S3 PutObject, execute-api Invoke and DynamoDB GetItem. The time-limited exercise grant also permits reading project logs and metrics and sending test events to the main queue.

## Timeout and DLQ

The queue started empty. A temporary Terraform override deployed a test ZIP that slept only for one unique synthetic SQS marker, with a three-second processor timeout and 18-second queue visibility. No normal CSV could select that path. The processor logged attempts 1 through 5 and five timeout reports. The first retry arrived after 180 seconds, the next three at roughly 18-second intervals. The harness initially saw zero DLQ messages and failed its immediate assertion. Its finally block restored the original ZIP, 30-second timeout and 180-second visibility. A subsequent independent check confirmed zero messages in the main queue and one visible in the DLQ. CloudWatch also showed a maximum DLQ depth of one.

The processor alarm entered ALARM before returning to OK. The DLQ alarm entered ALARM with one retained synthetic message. The age alarm was observed OK. Its breach was not deliberately triggered. A fresh valid upload after rollback completed with one valid row. No redrive or deletion performed. Do not redrive this synthetic marker into the normal CSV handler. It is not an S3 notification. It will expire under the 14-day DLQ retention policy or can be removed with explicit approval.

CloudWatch returned invocation counts, five Lambda errors, a maximum observed processor duration of 3,000 ms and API request and 4xx metrics. These are test observations, not production performance claims. Charges and remaining credits have not been independently measured.
