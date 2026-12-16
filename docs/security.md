# Security scan review

tfsec v1.28.14 scans both projects. Local Windows executable SHA-256 c177de9da7f75965fdd7b7785ad7d668dfec36b28e6f6b5d62c84a4dfa6374b5 matches the release manifest. CI separately verifies the Linux build. scripts/scan.py also checks mock plan properties and selected policy strings. Neither evaluates effective permissions against a real AWS account.

HTTP API access logging is intentionally off. The user selected Lambda logs and API metrics to avoid shared log-delivery policy changes. The empty seven-day API log group remains managed to avoid deletion. Do not capture payloads or authorization headers.

The following thirteen resource findings have narrow tfsec annotations. Review them before using real data.

| Checks | Count | Decision and residual risk |
|---|---:|---|
| API Gateway access logs | 1 | No gateway request audit trail. Inspect API metrics and Lambda logs. |
| S3 bucket logging | 2 | No separate log destination for this demo. Object-level forensic history is incomplete. |
| S3 customer keys | 2 | Explicit AES256 avoids key charges. No operator-controlled key disable or rotation. |
| CloudWatch customer keys | 3 | Service encryption and seven-day retention. No independent key control. |
| DynamoDB encryption and customer key | 2 | DynamoDB provides default AWS-owned encryption. The static scanner expects explicit settings. Verify table status after deployment. |
| DynamoDB recovery | 1 | No point-in-time recovery for regenerable demo results. Deleting a job loses its duplicate guard. |
| Lambda tracing | 2 | No active X-Ray sampling. Correlate jobs using logs, with limited cross-service visibility. |

Run both roots with tfsec --no-ignores to review the full set. New findings outside these annotations fail the configured scan. Runtime and deployment roles are sensitive. The deployment role can change both handlers and state. Account-wide log group and alarm discovery have wildcard read scope. For a shared account evaluate stronger separation. Never use customer files in this lab.