# Project progress | 2026-12-16

## Verified locally

- Empty F:/work/serverless-pipeline initialized on main. Windows sandbox Git metadata owner differs from user. Used command-scoped safe.directory only. No global settings changed.
- AWS CLI 2.44.1, Terraform 1.17.3, Python 3.12.10, Git 2.53.0. Dependencies isolated in .venv. PyPI timed out. Recovered through a cached wheelhouse with PyPI SHA-256 checks. pip check passed.
- PowerShell execution policy blocked the wrapper. No policy change. Run .venv/Scripts/python scripts/verify.py directly. Exit 0. Four offline tests and ten Moto cases passed. Tested samples, size and syntax, duplicate delivery, versions, overlapping attempts, stale owner rejection, retry isolation, recovery and status errors.
- Both ZIPs inspected, one handler per archive. Workflow parsed as YAML with ci and release jobs. GitHub execution unverified.
- Both roots initialized with backend disabled. fmt checks, validation, two Terraform mock plans and 20 project checks passed. tfsec 1.28.14 passed configured gates after API log fix and twelve resource exceptions in docs/security.md.
- Ignore rules checked for state, variables, plan files, credentials and build artifacts.

## AWS read-only preflight

Mumbai configured. STS identity confirmed, account ending 2268. Active paid plan. Usage API showed a CloudWatch storage allowance but did not establish coverage for all services. Credit balance and expiry unknown. Estimate before allowances historical $3.40–4.20 monthly. No matching S3 buckets or IAM roles found. GitHub provider absent at lookup. Recheck account, budget, credits, region and all resource names before applying.
- Bootstrap speculative plan with create_oidc true and placeholder email: 11 add, 0 change, 0 destroy. Seven S3 resources, budget, provider, role and policy.
- Application speculative plan against authenticated provider in ignored build/preview with backend removed and package paths adjusted: 32 add, 0 change, 0 destroy. Empty local state. Neither preview saved for apply.
- Inventory created by this project: none. At that earlier checkpoint no infrastructure changes or publication had occurred. No observed usage charges attributed to this project.

## Current checkpoint

The private repository is published. [Hosted CI passed on 1b0a011](https://github.com/Sarth4k/serverless-pipeline/actions/runs/49867930021) after adding the signed Linux AWS provider checksum. The [initial run](https://github.com/Sarth4k/serverless-pipeline/actions/runs/49867393024) failed during validation because the lock file contained the Windows package hash only. Both roots now include both platforms. The local suite passed 17 tests, Terraform validation, configured tfsec and project checks after removing budget management.

The existing external Serverless-Budget is $1 monthly with 85% and 100% actual alerts and a 100% forecast alert. Retain it at teardown. Dashboard disabled. No Terraform apply or workload deployment. GitHub variables AWS_ACCOUNT_ID, AWS_ROLE_ARN and DEPLOY_ENABLED are configured. Deployment remains disabled. No OIDC exchange or AWS integration tests yet.

AWS onboarding used the existing root session only for initial IAM administration and preflight, never Terraform. The existing serverless-deployer user had console access and no access keys. Added SignInLocalDevelopmentAccess and PipelineSelfEnrollMFA for its own device. Created serverless-pipeline-dev-operator (app-storage, app-compute, app-monitor, api-initial) and serverless-pipeline-dev-bootstrap-operator (bootstrap, provider-create). Both trust only that IAM user with MFA and allow one-hour sessions. This separates role permissions but uses one human operator. No permanent keys created. MFA enrollment and temporary browser authentication are pending. Both operator roles and onboarding grants are outside Terraform. Retire only the new grants and roles after separate approval. Preserve the existing user, budget and unrelated resources.

## Remaining work

1. Verify MFA and temporary role sessions. Check live resource collisions and credits. Obtain separate approval for each new saved plan. Previous previews are obsolete.
2. Bootstrap, initialize remote state, create and scope the API, deploy application, verify CI OIDC and release.
3. Exercise live integration and failure recovery, document evidence, then ask whether to retain or destroy.
