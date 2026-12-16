# Serverless File Processing Pipeline

An event-driven file processing pipeline built on AWS that automatically validates CSV files, stores processing results and exposes job status through an authenticated API.

I built this project to get hands-on experience with serverless architecture, infrastructure as code, CI/CD and cloud infrastructure troubleshooting.

## Architecture

```mermaid
flowchart LR
    A[CSV Upload] --> B[Amazon S3]
    B --> C[Amazon SQS]
    C --> D[AWS Lambda]
    D --> E[Amazon DynamoDB]
    C --> F[Dead Letter Queue]
    G[Client] --> H[API Gateway]
    H --> I[Status Lambda]
    I --> E
    D --> J[CloudWatch]
```

## How it works

1. A CSV file is uploaded to an S3 bucket.
2. S3 sends an event notification to an SQS queue.
3. Lambda consumes the message and validates the CSV file.
4. Processing results are stored in DynamoDB.
5. Users can retrieve the processing status through an IAM-authenticated HTTP API.
6. Failed messages are retried and eventually moved to a dead-letter queue if processing continues to fail.

Duplicate events are handled using conditional writes in DynamoDB to prevent the same file from being processed multiple times.

## Tech Stack

| Technology | Purpose |
|---|---|
| Python | Lambda functions and CSV validation |
| Amazon S3 | File storage |
| Amazon SQS | Asynchronous message processing |
| AWS Lambda | Serverless processing |
| Amazon DynamoDB | Job status and processing results |
| API Gateway | HTTP API |
| CloudWatch | Monitoring, logs and alarms |
| Terraform | Infrastructure provisioning |
| GitHub Actions | CI/CD |
| AWS IAM and OIDC | Authentication and access management |
| Pytest and Moto | Automated testing |

## Project Structure

```text
serverless-pipeline/
├── bootstrap/          # Terraform state and IAM setup
├── infra/              # Application infrastructure
├── src/                # Lambda functions
├── tests/              # Automated tests
├── scripts/            # Verification and utility scripts
├── iam/                # IAM policies
├── docs/               # Project documentation
├── .github/workflows/  # CI/CD pipeline
└── README.md
```

## Infrastructure as Code

The AWS infrastructure is managed using Terraform and divided into two stacks:

- **Bootstrap:** Creates the Terraform state bucket, IAM roles and GitHub OIDC configuration.
- **Application:** Creates the file processing pipeline, API and monitoring resources.

Terraform state is stored in a private, encrypted S3 bucket with versioning and state locking enabled.

The infrastructure was deployed in the AWS Mumbai region (`ap-south-1`).

## CI/CD

GitHub Actions is used to validate the code, run automated tests, check Terraform configurations and deploy infrastructure changes.

Authentication between GitHub and AWS is handled through OIDC instead of storing permanent AWS access keys in GitHub secrets.

Separate IAM roles are used for infrastructure deployment and Lambda execution.

## Testing

The pipeline was tested locally and on actual AWS infrastructure.

### CSV processing results

| Input | Total rows | Valid | Invalid | Status |
|---|---:|---:|---:|---|
| Valid CSV | 1 | 1 | 0 | COMPLETED |
| Mixed CSV | 3 | 1 | 2 | COMPLETED_WITH_ERRORS |
| Invalid headers | 0 | 0 | 0 | FAILED |
| Invalid rows | 2 | 0 | 2 | COMPLETED_WITH_ERRORS |

### Failure scenarios tested

- Malformed CSV files
- Duplicate SQS events
- IAM permission failures
- Lambda execution timeouts
- Dead-letter queue delivery
- Unauthorized API requests

The pipeline was also tested after restoring permissions and Lambda configurations to verify successful recovery.

All 18 automated Python tests passed.

## Monitoring

CloudWatch is used to monitor Lambda execution, processing errors, queue metrics and failed messages.

Alarms are configured for:

- Lambda processing errors
- SQS oldest message age
- Messages in the dead-letter queue

The CloudWatch dashboard is disabled by default to reduce unnecessary costs. API Gateway access logging is omitted to avoid modifying shared account-level logging policies.

## Running Tests Locally

Create a Python virtual environment:

```powershell
python -m venv .venv
```

Run the tests after installing the project dependencies:

```powershell
.venv\Scripts\python.exe -m pytest -v
```

Run the complete local verification:

```powershell
.venv\Scripts\python.exe scripts\verify.py
```

## Cost Management

The project uses serverless and on-demand AWS services to keep infrastructure costs low.

- DynamoDB on-demand capacity
- Seven-day CloudWatch log retention
- Optional CloudWatch dashboard
- $1 monthly AWS budget alert
- Terraform-based infrastructure cleanup

Estimated monthly cost under light usage is approximately $0.40–$1.20, depending on actual usage and applicable AWS allowances.

## What I Learned

- Designing event-driven applications using AWS services.
- Managing infrastructure using Terraform and remote state.
- Configuring secure CI/CD authentication with GitHub OIDC.
- Working with IAM roles and least-privilege permissions.
- Handling duplicate events, retries and processing failures.
- Troubleshooting AWS permission errors and deployment issues.
- Monitoring serverless applications using CloudWatch.

## Future Improvements

- Add support for JSON and larger file formats.
- Add a frontend for uploading files and viewing job status.
- Introduce automated DLQ recovery.
- Add distributed tracing.
