# Serverless CSV pipeline | Mumbai

A small AWS demonstration with a private upload path, version-aware retries and a signed job lookup. **Private GitHub CI verified. Bootstrap and processing resources deployed in Mumbai. [GitHub OIDC release verified](https://github.com/Sarth4k/serverless-pipeline/actions/runs/49882264916). Signed API, end-to-end processing, retries and DLQ verified.** See [live results](docs/live-results.md), [progress](PROJECT_PROGRESS.md), [operations](docs/operations.md) and [practice](PRACTICE.md).

```mermaid
flowchart LR
 User -->|uploads/*.csv| S3[Versioned S3]
 S3 -->|ObjectCreated| Q[SQS standard]
 Q -->|poll batches| P[Processor Lambda]
 P -->|GetObjectVersion| S3
 P -->|conditional writes| D[(DynamoDB)]
 Q -->|redrive| DLQ
 Client -->|SigV4 GET /jobs/ID| A[HTTP API]
 A --> S[Status Lambda]
 S -->|consistent read| D
 P -.-> CW[CloudWatch]
 S -.-> CW
 Q -.-> CW
 A -.-> CW
 GH[GitHub Actions] -->|OIDC| STS --> TF[Terraform]
 TF --> State[Versioned S3 state + lockfile]
```

## Local lab

From PowerShell at the repository root. If Git flags the sandbox owner on this machine, use git -c safe.directory=F:/work/serverless-pipeline status after verifying the path. Use Python 3.12, Terraform 1.17.3, Git and AWS CLI v2. Docker is optional. Use tfsec 1.28.14 on PATH or the verified build/tfsec-windows-amd64.exe already prepared locally. See [scan review](docs/security.md). For a fresh checkout:

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt
.venv/Scripts/python scripts/verify.py
```

Run the dependency-free subset with `python -m unittest discover -s tests -p test_offline.py`. Local tests use fake storage and Moto. Mock Terraform tests run without AWS credentials. scripts/package.py makes deterministic ZIPs containing one handler each. Lambda provides boto3. Local and managed SDK versions can differ.

| Path | What to study |
|---|---|
| bootstrap/ | Operator-managed state bucket, GitHub identity and deployment and runtime roles |
| infra/ | Application Terraform, one root for dev, split by AWS service |
| src/ | Python processor and read-only status function |
| samples/ | Valid, mixed, invalid rows and invalid header inputs |
| tests/ | Offline adapter and Moto behavior tests |
| scripts/ | Packaging, security gates, verification and signed demonstration |
| .github/workflows/ | Pull request checks and manual deployment |
| docs/ | Deployment, billing, diagnostics and teardown |

## Data contract

Upload UTF-8 CSV with exact header `id,name,email,amount`. Limit 1 MiB and 1,000 data records. Positive integer ID, nonblank trimmed name, basic email pattern and unsigned decimal amount with at most two fractional digits. No uniqueness check on customer IDs. The first data record is 1. Errors list record numbers and field names. Raw rows stay in S3. DynamoDB stores a single summary item per object version. A broken header, encoding, CSV syntax, empty file or limit violation produces FAILED with zero accepted counts. Individual bad records yield COMPLETED_WITH_ERRORS. Clean input yields COMPLETED.

S3 events carry metadata. SQS separates upload from processing and can deliver duplicates. The event source polls up to five messages, hides them for 180 seconds and deletes successes. The function has 30 seconds for the whole batch. A reported message failure is retried after visibility expires. An invocation timeout retries the entire batch. The configured receive limit is five. The main queue retains for four days and the DLQ for fourteen. A DLQ move does not run a finalizer. A job can remain PROCESSING until recovered.

Job ID = SHA-256 of Python's default JSON serialization of [bucket, decoded key, version ID]. Never hash CSV content. An overwrite or identical re-upload creates a different job. A conditional PutItem admits only a new job or an expired 60-second lease. An active duplicate is retried. The terminal write requires the same owner token and removes the lease. Old workers cannot replace a newer result. A crash before commit can repeat validation. A crash after commit leaves a terminal record so redelivery skips it. There are no incremental result writes. Deduplication ends when TTL removes the row (eligible after 30 days). The summary is the only protected side effect. Logs can repeat.

## Security and visibility

Status is a project-wide lookup for callers granted execute-api:Invoke on the caller_resource output. There is no tenant isolation. IAM verifies the SigV4 signature and evaluates caller permissions. The API returns 200, 400, 404 or a generic 500. Unsigned access should fail at the gateway. Use non-sensitive object names. Runtime roles have separate log streams and table access. Only the processor can write jobs, consume SQS and read matching object versions. The source policy constrains the S3 grant to this bucket and account. Review other same-account identity grants separately.

S3 uses AES256, ownership enforcement, public blocks and TLS policies. SQS uses service encryption and DynamoDB uses default encryption. Logs expire after seven days. CloudWatch logs contain per-event details, metrics summarize behavior, the optional dashboard graphs metrics and alarms change state on thresholds. Three alarms cover processor invocation errors, old messages and visible DLQ backlog. No SNS notifications. Partial batch errors do not necessarily increment Lambda Errors. Use JSON logs to count terminal outcomes and retries.

See [operations](docs/operations.md) for exact deployment, monitoring, failure and cleanup procedures. Check [progress](PROJECT_PROGRESS.md) for evidence and untested assumptions.

## Deployment safety

Read [temporary login and IAM roles](docs/access.md) before deployment. [Sample policies](iam/) use fictitious IDs. Bootstrap owns all IAM roles managed by the stacks. The regular operator passes only the two runtime roles. The dashboard defaults off. Use enable_dashboard = true only with cost approval. Three alarms remain. The separately managed $1 monthly budget covers the account, including SchoolMS, and cannot cap spending. Old previews are obsolete. Both destroy plans require the [runbook](docs/operations.md) ownership checks.
