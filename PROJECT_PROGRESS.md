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
- Inventory created by this project: none. No infrastructure changes or GitHub publication. No observed usage charges attributed to this project.

## Pending

1. Confirm account and budget email, review credits and fresh bootstrap plan, approve account changes and costs before apply. Keep create_oidc=true for subsequent plans if this stack owns the provider.
2. Initialize remote state and review full app plan. Approve before apply. Restrict deployment role to new API ID through separate approved bootstrap update.
3. Validate live integrations, counts, signatures, CloudWatch and all five exercises in docs/operations.md. Record logs, timings, restoration and billing. No live failure exercises performed.
4. Review staged changes and secrets, obtain publication approval, create repository, push and test CI. Obtain separate release approval. Verify OIDC and updates. Review any provider read permissions that fail in AWS.
5. Retain deployment for demonstration until explicitly authorized cleanup. Verify resource absence after destruction. Refresh resume claims only with evidence.
## Offline access and cost revision

Earlier authenticated previews are obsolete. No account queries, deployments or changes during this revision. Bootstrap now owns the two runtime roles and their policies. Separate JSON bundles use example IDs, with a local renderer for exact ARNs. The existing GitHub role remains update-only. Budget reduced to $1 account-wide. Dashboard off by default, optional opt-in, three alarms retained. Estimated $0.40 to $1.20 per month before credits and tax. Inspect live dependencies before destruction. Both buckets refuse automatic emptying. Shared OIDC deletion requires special care.

17 local tests passed. Both Terraform roots validated, mock tests covered default and enabled dashboard and budget. Both configured tfsec scans and 20 project checks passed. Checked policy action names against AWS public service metadata. Effective access, new plans, temporary sessions and actual teardown remain unverified. See docs/access.md before replacing old deployment procedures.
