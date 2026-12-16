# Operator access and safe removal

Current onboarding is recorded in [progress](../PROJECT_PROGRESS.md). Do not repeat completed setup. The JSON files in [iam](../iam/) use the example account 123456789012 and API a1b2c3d4e5. Never install the examples unchanged. SchoolMS must stay outside this project's state, IAM and cleanup scope.

## Prepare short-lived access

1. Have an authorized IAM administrator use their existing MFA-protected administrative session. Never use root credentials. Prefer IAM Identity Center if already available. For the requested IAM user, create or inspect **serverless-deployer** with console access only, an MFA device and no access keys. Do not reuse an identity with SchoolMS access. Review all groups, inline policies, managed policies and role trusts first.
2. Grant that user AWS's **SignInLocalDevelopmentAccess** policy and permission to assume only the regular operator role. The operator role is separate from both Lambda roles and the GitHub deployment role. Have the administrator create **serverless-pipeline-dev-operator** and **serverless-pipeline-dev-bootstrap-operator** outside the stacks. Trust only the corresponding named operator. For this single-operator lab both roles trust serverless-deployer with MFA. Use separate operators for production.
3. Example user policy and matching regular role trust follow. Replace ACCOUNT with the verified 12-digit account. Require MFA for console sign-in and use a one-hour role session limit. For bootstrap substitute the exact bootstrap operator principal and role in both documents.

```json
{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Action":"sts:AssumeRole","Resource":"arn:aws:iam::ACCOUNT:role/serverless-pipeline-dev-operator"}]}
```

```json
{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"AWS":"arn:aws:iam::ACCOUNT:user/serverless-deployer"},"Action":"sts:AssumeRole","Condition":{"Bool":{"aws:MultiFactorAuthPresent":"true"}}}]}
```

4. After approval, use CLI v2 browser login on your own Windows profile. The CLI stores a temporary session locally. Never paste it into a terminal command, Terraform variable or GitHub secret. Use a fresh shell with no inherited AWS credential variables. Do not overwrite existing profiles.

```powershell
aws login --profile pipeline-signin --region ap-south-1
aws sts get-caller-identity --profile pipeline-signin --query Arn
```

Choose the IAM user in the browser and complete MFA. Append the following named profile to your personal AWS config only after authorization. The credential process lets Terraform use the CLI's refreshed login session. Never run the export command interactively or log its output.

```ini
[profile pipeline-source]
credential_process = aws configure export-credentials --profile pipeline-signin --format process
region = ap-south-1

[profile pipeline-app]
source_profile = pipeline-source
role_arn = arn:aws:iam::ACCOUNT:role/serverless-pipeline-dev-operator
role_session_name = pipeline-app
duration_seconds = 3600
region = ap-south-1
```

The bootstrap operator uses the same pattern with separate signin/source profiles and role, named pipeline-bootstrap. Keep their local state private. Before each plan or apply:

```powershell
$env:AWS_PROFILE = 'pipeline-app'
$env:AWS_REGION = 'ap-south-1'
aws sts get-caller-identity --query '[Account,Arn]'
```

Verify the account and assumed role. If authentication fails, stop and fix the named profile. Do not fall back to default or root. End browser login with `aws logout --profile pipeline-signin`. Issued STS sessions may last until expiry. See [AWS CLI console login](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sign-in.html) and [credential process](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sourcing-external.html).

## Generate policies offline

```powershell
$env:TF_VAR_account = Read-Host 'Expected account number'
.venv/Scripts/python scripts/policies.py $env:TF_VAR_account
```

Use build/iam/initial for the first step. Attach each listed JSON document as a separate customer-managed policy to its intended role. These are lifecycle permissions for Terraform refresh, plan, apply and destroy. They do not enforce a human approval by themselves. Keep roles short-lived, approve every change separately and authorize deletion only for reviewed teardown windows. Have the administrator validate policies in IAM Access Analyzer before installation. No live IAM simulation has run.

| Role or phase | Documents | Scope |
|---|---|---|
| Bootstrap operator | bootstrap.json | State bucket configuration, two runtime roles, GitHub role and read access to its OIDC provider. Inline policy and trust changes are highly privileged. |
| Bootstrap only when creating a new provider | provider-create.json | One GitHub issuer. Remove immediately after provisioning. Never use on an existing provider. |
| Regular operator | app-storage.json, app-compute.json, app-monitor.json | Backend state object and lock, uploads, queues, jobs, Lambda, project logs and alarms. PassRole only to Lambda for the two runtime roles. |
| First API creation only | api-initial.json | Create named, tagged API and read tagged APIs. No API deletion. |
| Regular operator after ID verification | app-api.json | Manage only the specified API, its routes, integrations and dev stage. Remove api-initial first. |
| Temporary cleanup | empty-uploads.json or empty-state.json | Version deletion on one bucket. State emptying limited to its project key prefix. Grant to the corresponding operator only after inventory review. |
| Exclusive provider teardown only | provider-retire.json | Delete the tagged provider only after account-wide dependency checks. |

The GitHub role stays update-only. Do not attach these human policies to GitHub. Regional listing for logs and alarms and mapping creation require wildcard resources. Mapping creation is restricted to the processor ARN. The app role can change executable Lambda code and Terraform state. Reserve it for trusted maintainers. S3 bucket names are globally unique. Stop on any collision or unexpected ownership. The policies assume API Gateway account logging prerequisites already exist. Have the account owner review missing service-linked roles or delivery permissions separately. No account-wide logging or IAM administration is granted.

## API creation and changes

After bootstrap approval and remote initialization, use the regular role plus api-initial for a one-time targeted plan:

```powershell
terraform -chdir=infra plan "-target=aws_apigatewayv2_api.api" -out=api.tfplan
# Review and approve creation of just the named API first
terraform -chdir=infra apply api.tfplan
$api = terraform -chdir=infra output -raw api_id
```

Independently compare the ID with the created API's name, owner, region and Project/Environment tags. Check no SchoolMS routes or custom domain mappings reference it. Never copy an ID from another stack. Generate the scoped bundle:

```powershell
.venv/Scripts/python scripts/policies.py $env:TF_VAR_account --api-id $api
```

Replace api-initial with build/iam/scoped/app-api.json. Run the full application plan in [operations](operations.md). An API replacement requires repeating this gated procedure. Do not widen DELETE to every API. For a dashboard, add --dashboard when generating scoped policies and set TF_VAR_enable_dashboard=true in the application environment. Keep the permission until after removal. Revert to the default bundle afterward.

## SchoolMS isolation gate

Before applying or destroying, compare both state lists, bucket names, role names, region, tags, queue URLs, API ID and Lambda mapping with your project inventory. Use only the default Terraform workspace and dev/terraform.tfstate. Never import existing resources or use a shared state bucket. Check live dependencies using an authorized read-only inventory. The local guard checks plan identities, not external references. It deliberately stops on unexpected identifiers. Inspect any mismatch before proceeding.

The GitHub OIDC issuer is account-wide. Prefer reusing it through the data source. For a stack-created provider now shared with SchoolMS or any other trust, **never authorize provider deletion**. Transfer management first. With a secured state backup and separate approval, replace the managed provider block with a Terraform removed block using `lifecycle { destroy = false }`, remove the count condition on the existing-provider data source and update the GitHub trust to reference only that source. Review a normal plan showing forget without delete, apply it only after approval and verify the retained provider is absent from managed state. Never just flip create_oidc to false on an owned provider.

The IAM user, operator roles and attached policies are external access prerequisites. After both stacks are gone, have the IAM administrator remove grants and retire only identities and policies created exclusively for this project. Keep shared identities intact. No teardown can guarantee isolation without reviewing live ownership and dependencies.