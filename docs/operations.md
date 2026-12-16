# Operator runbook

All commands assume PowerShell in the project root, Mumbai and an authorized short-lived AWS session. No live steps have run. Get approval for costs, account changes, publishing, deployment and destruction separately. Never include credentials, plans, state, emails or real data in Git or screenshots.

## Before creating anything

```powershell
$env:AWS_DEFAULT_REGION = 'ap-south-1'
aws configure get region
aws sts get-caller-identity --query Account --output text
$env:TF_VAR_account = Read-Host 'Confirm expected 12 digit account'
aws iam list-open-id-connect-providers
```

Compare account and CLI profile region manually. Inspect Billing > Free Tier, Credits, Bills and existing Budgets. Check existing resources named serverless-pipeline-dev and bucket ownership. Stop on conflicts. Never import unrelated resources. Existing GitHub OIDC providers must support sts.amazonaws.com. Leave create_oidc false to reuse an external one. If this root creates it, keep $env:TF_VAR_create_oidc = 'true' on every later plan, including cleanup. Only set TF_VAR_create_oidc=true if absent and approved. Use approved least-privilege operator credentials.

For 100 small monthly uploads, 500 lookups, 10 MB input and light retries, the earlier planning ranges give about $0.40 to $1.20/month before tax or credits with the dashboard disabled. S3 uploads and state each $0.01 to $0.05, SQS $0.05 to $0.40, Lambda $0.01 to $0.05, DynamoDB $0.01 to $0.10, HTTP API under $0.01, logs $0.01 to $0.20 and three alarms $0.30. IAM, STS, OIDC and basic budget monitoring have no expected direct charge. The optional dashboard adds about $3/month before allowances. Reprice before deployment.

The $1 monthly account-wide budget is independently managed. The existing Serverless-Budget has actual alerts at 85% and 100% and a forecast alert at 100%. It is external to Terraform and must be retained. Existing SchoolMS spending can trigger these emails. Alerts can lag and do not stop spending. No budget actions affect any workload.

Read [operator access and isolation](access.md) first. Run each phase in the corresponding operator session. The two operators must exchange verified non-secret outputs, not credentials or bootstrap state.

## Operator deployment

Terraform configuration describes desired resources. State maps addresses to deployed IDs. Plan shows a proposed diff. Apply executes a reviewed plan. Keep bootstrap state private on encrypted storage with a secure backup. It contains confidential resource metadata. Use a single bootstrap operator. Only application state is remote. Never lose bootstrap state or delete the backend first.

```powershell
$env:AWS_PROFILE = 'pipeline-bootstrap'

terraform -chdir=bootstrap init
terraform -chdir=bootstrap plan -out=bootstrap.tfplan
# Stop for review and explicit approval before this command
terraform -chdir=bootstrap apply bootstrap.tfplan
$state = terraform -chdir=bootstrap output -raw state
# Switch to the approved regular operator session and confirm identity
$env:AWS_PROFILE = 'pipeline-app'
aws sts get-caller-identity --query '[Account,Arn]'
.venv/Scripts/python scripts/package.py
terraform -chdir=infra init -reconfigure "-backend-config=bucket=$state"
# STOP on first setup. Complete the API creation and role rescoping in access.md.
terraform -chdir=infra plan -out=app.tfplan
# Stop again for cost and plan approval
terraform -chdir=infra apply app.tfplan
terraform -chdir=infra output
$env:TF_VAR_api_id = terraform -chdir=infra output -raw api_id
# Return the verified API ID to the bootstrap operator
$env:AWS_PROFILE = 'pipeline-bootstrap'
terraform -chdir=bootstrap plan -out=scope.tfplan
# Review API read scope and obtain approval
terraform -chdir=bootstrap apply scope.tfplan
```

Retain the api_id input for future bootstrap plans. S3 state uses versioning, native .tflock locking and AES256. Avoid concurrent local and CI deployments. Investigate a lock before any manual intervention. Wait for initial S3 versioning propagation before uploads. Verify bucket region, alarm states, event source enablement and budget recipients.

## CI and release

After explicit approval create an empty Sarth4k/serverless-pipeline repo, protect main, require reviews and secure workflow changes. Inspect git status, git diff --cached and run a secret scan before any push. CI runs tests, packaging, Terraform checks and tfsec and project policy checks on pull requests and main. No PR cloud credentials. Set repository variables AWS_ACCOUNT_ID and AWS_ROLE_ARN from approved outputs. Only enable DEPLOY_ENABLED=true after separate approval. No long-lived keys.

The OIDC provider exchanges a main-branch GitHub token for STS credentials. Any workflow on that branch with id-token write can request the role. Restrict write access. The role can update Lambda code/configuration, and alarms, read the project and update state. It cannot provision the full stack. Operators handle IAM, storage and structural changes. Review scoped AWS read denials during first live refresh. Do not grant admin.

Dispatch Pipeline on main with empty digest. Compare commit, addresses and full private local plan. Review costs. Only after approval, dispatch again with the matching digest. The release job replans and rejects changed digests, creation, replacement, deletion and updates outside its allowlist. State and plan files stay off public artifacts. No automatic destroy. The digest checks consistency, it does not enforce independent reviewers.

## Demo and diagnosis

The demo identity needs upload, signed invocation, GetItem and backend read access. Use synthetic samples. The script checks unsigned denial, unknown ID, terminal outcome and API/table agreement.

```powershell
.venv/Scripts/python scripts/demo.py samples/valid.csv
.venv/Scripts/python scripts/demo.py samples/mixed.csv --expect COMPLETED_WITH_ERRORS
.venv/Scripts/python scripts/demo.py samples/invalid-headers.csv --expect FAILED
aws logs tail /aws/lambda/serverless-pipeline-dev-processor --since 30m
aws logs tail /aws/lambda/serverless-pipeline-dev-status --since 30m
aws cloudwatch describe-alarms --alarm-name-prefix serverless-pipeline-dev
# Optional dashboard only
# aws cloudwatch get-dashboard --dashboard-name serverless-pipeline-dev-dashboard
aws sqs get-queue-attributes --queue-url (terraform -chdir=infra output -raw dlq) --attribute-names ApproximateNumberOfMessages
aws lambda list-event-source-mappings --function-name serverless-pipeline-dev-processor
```

Logs Insights on processor: `fields status | filter ispresent(status) | stats count(*) by status`. Check invocations, duration, errors, backlog, oldest age and API 4xx/5xx over the same UTC window. Allow metric publication delay.

| Isolated exercise | Diagnosis and recovery | AWS result |
|---|---|---|
| Malformed CSV | Compare FAILED header and mixed row counts. Fix file and upload a new version. | Pending |
| Duplicate | Replay the identical S3 message with the original version via an authorized project queue sender. Check duplicate log and unchanged finish time. | Pending |
| IAM denial | After separate plan approval remove only processor GetObjectVersion. Upload one sample, confirm AccessDenied and retry, immediately restore via reviewed rollback. | Pending |
| Timeout | On an isolated test stack only, add a forced sleep longer than 30 seconds. Observe timeout logs, five receives and DLQ. Restore original ZIP immediately after verification. | Pending |
| Missing signature | Compare unsigned 403 and signed 200. Check region, clock, session and invoke ARN. | Pending |

Prepare rollback before injection, restore in a finally path even on errors, and confirm a clean plan. Redrive only approved project messages after fixing the cause. Confirm a terminal job, drained backlog and recovered alarms. Never use production data.

## Cleanup after separate destruction approval

Disable releases and stop uploads. Check account again. Save any required results securely. Inventory both roots. Inspect each bucket including all versions and markers. Never empty shared buckets. Keep remote state available until application destruction is verified.

```powershell
# Bootstrap operator
$env:AWS_PROFILE = 'pipeline-bootstrap'
terraform -chdir=bootstrap state list
$state = terraform -chdir=bootstrap output -raw state
# Regular operator
$env:AWS_PROFILE = 'pipeline-app'
terraform -chdir=infra state list
$api = Read-Host 'Independently verified project API ID'
$uploads = terraform -chdir=infra output -raw uploads
aws s3api list-object-versions --bucket $uploads --expected-bucket-owner $env:TF_VAR_account
terraform -chdir=infra plan -destroy -out=remove.tfplan
.venv/Scripts/python scripts/check_destroy.py infra $env:TF_VAR_account --api-id $api
if ($LASTEXITCODE -ne 0) { throw 'Stop and review application ownership' }
```

After approved review temporarily grant empty-uploads and use S3 console Empty on the verified upload bucket only, including versions and delete markers. Abort incomplete multipart transfers. Confirm no entries remain. Ensure plan contains only intended removals.

```powershell
terraform -chdir=infra apply remove.tfplan
terraform -chdir=infra state list
# Stop and verify application removal before switching to the bootstrap operator
$env:AWS_PROFILE = 'pipeline-bootstrap'
terraform -chdir=bootstrap plan -destroy -out=remove.tfplan
.venv/Scripts/python scripts/check_destroy.py bootstrap $env:TF_VAR_account
if ($LASTEXITCODE -ne 0) { throw 'Stop and review bootstrap ownership' }
aws s3api list-object-versions --bucket $state --expected-bucket-owner $env:TF_VAR_account
```

The guard rejects managed provider removal by default. Only after confirming exclusive ownership and separate approval, append --exclusive-oidc to the bootstrap guard and temporarily authorize provider-retire. For shared issuers follow access.md. Verify application state empty, check AWS inventory, preserve any required protected backup. If a created OIDC provider is shared, stop and arrange a reviewed ownership transfer first. A reused data source is never destroyed. After separate approval temporarily grant empty-state and empty only the project state bucket including versions using S3 console. For restricted CLI access list versions then delete each individually reviewed version and marker with aws s3api delete-object --bucket BUCKET --key KEY --version-id VERSION --expected-bucket-owner ACCOUNT. Never use bulk account cleanup. Revoke cleanup grants afterward. Then run:

```powershell
terraform -chdir=bootstrap apply remove.tfplan
terraform -chdir=bootstrap state list
# The following discovery checks require an authorized inventory reader
aws sqs list-queues --queue-name-prefix serverless-pipeline-dev
aws logs describe-log-groups --log-group-name-prefix /aws/lambda/serverless-pipeline-dev
aws cloudwatch describe-alarms --alarm-name-prefix serverless-pipeline-dev
aws dynamodb describe-table --table-name serverless-pipeline-dev-jobs --query Table.TableStatus
```

Verify both buckets, functions, mapping, API, table, queues, log groups, alarms, dashboard, project roles and exclusively owned OIDC provider are absent in the correct account. AccessDenied is inconclusive. Remove stale GitHub variables. Check delayed billing and any retained state backups. Do not run cleanup before the demonstration.
