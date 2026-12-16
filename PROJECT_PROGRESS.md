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

## Earlier onboarding checkpoint

The private repository is published. [Hosted CI passed on 1b0a011](https://github.com/Sarth4k/serverless-pipeline/actions/runs/49867930021) after adding the signed Linux AWS provider checksum. The [initial run](https://github.com/Sarth4k/serverless-pipeline/actions/runs/49867393024) failed during validation because the lock file contained the Windows package hash only. Both roots now include both platforms. The local suite passed 17 tests, Terraform validation, configured tfsec and project checks after removing budget management.

The existing external Serverless-Budget is $1 monthly with 85% and 100% actual alerts and a 100% forecast alert. Retain it at teardown. Dashboard disabled. No Terraform apply or workload deployment. GitHub variables AWS_ACCOUNT_ID, AWS_ROLE_ARN and DEPLOY_ENABLED are configured. Deployment remains disabled. No OIDC exchange or AWS integration tests yet.

AWS onboarding used the existing root session only for initial IAM administration and preflight, never Terraform. The existing serverless-deployer user had console access and no access keys. Added SignInLocalDevelopmentAccess and PipelineSelfEnrollMFA for its own device. Created serverless-pipeline-dev-operator (app-storage, app-compute, app-monitor, api-initial) and serverless-pipeline-dev-bootstrap-operator (bootstrap, provider-create). Both trust only that IAM user with MFA and allow one-hour sessions. This separates role permissions but uses one human operator. No permanent keys created. MFA enrollment and temporary browser authentication are pending. Both operator roles and onboarding grants are outside Terraform. Retire only the new grants and roles after separate approval. Preserve the existing user, budget and unrelated resources.

## 2026-12-17 | Bootstrap verified

Verified serverless-deployer and MFA-protected STS sessions for both operator roles in ap-south-1. Applied the approved bootstrap plan with the bootstrap role. Terraform reported 14 added, 0 changed, 0 destroyed. A subsequent refresh and plan reported no changes. The 14 resources comprise the private S3 state bucket and six controls, a GitHub OIDC provider, three roles and three inline policies. Keep the untracked bootstrap state protected. The application backend was initialized with the regular operator, S3 encryption and native locking. Budget remains external at $1. Dashboard disabled.

The targeted HTTP API plan proposes one creation and no changes or deletions. It requires separate approval. The API ID will scope subsequent operator permissions. The app stack, live tests, OIDC exchange and release remain pending. [Hosted CI](https://github.com/Sarth4k/serverless-pipeline/actions/runs/49868339533) passed for the previous documentation update. No deployment workflow enabled.

Before cleanup confirm exclusive ownership of the OIDC provider, destroy application resources first and preserve the external budget and existing IAM user. Retain infrastructure until an explicit decision after testing.

## Processing deployment and GitHub federation

The API-only apply failed with AccessDenied on the encoded HTTP API tag-on-create path. No API was created. The corrected policy template allows the required POST with project and environment request tags. The core stack was deployable independently. Its approved routine plan added 18 resources, changed 0 and destroyed 0. Verified both functions, encrypted queues, enabled event mapping and on-demand table. Bootstrap refresh and core replan showed no changes. No dashboard. Integration outcomes are recorded below.

[CI passed](https://github.com/Sarth4k/serverless-pipeline/actions/runs/49875670225). [First OIDC check failed](https://github.com/Sarth4k/serverless-pipeline/actions/runs/49875712086). GitHub reported use_immutable_subject=true for this repository. The previous trust used only names. A bootstrap plan updated just the deployment role's subject to the exact immutable owner/repository IDs and refs/heads/main. [The retry verified a temporary STS deployment session in Mumbai](https://github.com/Sarth4k/serverless-pipeline/actions/runs/49876242602). This check did not apply Terraform. The release job remains gated.

## Final verification | 2026-12-17

The temporary IAM administrator session completed the operator grants only. The operator now has the verified API scope in the inline policy named api-initial and a four-hour conditional demo grant. Terraform used only the MFA-protected operator and bootstrap roles and the OIDC release role. API creation succeeded. Seven further resources were created before stage tagging and logging errors. After narrowing stage tag permissions and opting out of shared gateway logging permissions, the plan added only the missing dev stage.

[Live AWS evidence](docs/live-results.md) covers the four CSV samples, signed and unsigned responses, duplicate events, IAM recovery, timeouts and DLQ. Restored both temporary fault configurations. A post-recovery upload completed. One synthetic DLQ message remains and the DLQ alarm is expected to stay in ALARM until it clears. No destructive cleanup was run.

- 18 Python tests passed. Both Terraform roots validated, both configured tfsec scans passed and the project policy checks passed.
- [GitHub plan](https://github.com/Sarth4k/serverless-pipeline/actions/runs/49881758648) and [OIDC release](https://github.com/Sarth4k/serverless-pipeline/actions/runs/49882264916) used commit f984c8b and the same reviewed digest. GitHub changed only the three alarm descriptions. Subsequent non-root plans showed zero changes for both roots.
- Inventory: 14 bootstrap and 27 application Terraform resources including configuration objects. Two separately managed operator roles remain. Keep the existing user and external budget. No dashboard. Estimated demo cost $0.40 to $1.20 monthly before allowances. Actual cost not measured.
- Awaiting the owner's decision on retention or teardown. Follow docs/operations.md and docs/access.md, including the shared issuer check. The external budget and unrelated workloads must be preserved.
