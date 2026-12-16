# Interview practice

## Architecture and Lambda

1. **Why asynchronous processing?** The uploader can finish while the queue holds work during a surge.
2. **Why two functions?** The status path needs only reads. Separating it keeps query traffic out of processing capacity.
3. **Who polls SQS?** Lambda's managed event source mapping polls the queue and invokes the handler.
4. **What is a cold start?** Lambda prepares a new execution environment and initializes module-level clients.
5. **Why create clients outside the handler?** Warm invocations can reuse SDK clients and connections.
6. **What does timeout cover?** The entire invocation, including every message in a batch.
7. **Why cap concurrency?** To limit concurrent processing pressure. Two concurrent batches still allow several records per invocation.
8. **Why allow only 1 MiB?** Memory and processing time remain easier to predict. S3 still accepts larger uploads.

## Storage, queues and failures

9. **What does S3 send?** Metadata including bucket, encoded key and version.
10. **Why decode plus signs?** Event keys use form-style URL encoding. Spaces may arrive as plus.
11. **Why versioning?** A delayed event must retrieve the original bytes even after overwrite.
12. **How is the bucket private?** Public blocks, owner enforcement, restricted IAM and TLS enforcement.
13. **Does encryption grant access?** No. Authorization and encryption serve different purposes.
14. **What does at least once mean?** A message can be delivered again even after a successful attempt.
15. **What is visibility?** Received messages are temporarily hidden from other consumers.
16. **Why 180 seconds?** Six times the 30-second function timeout allows room for retries and throttling.
17. **What if a batch partially fails?** Return failed message identifiers. Successful messages can be acknowledged.
18. **What if Lambda times out?** No partial response arrives. The whole batch may return.
19. **Why a DLQ?** It isolates repeatedly failing messages for investigation.
20. **How do you recover a DLQ?** Diagnose, fix, test a small replay, then authorize controlled redrive.
21. **Should invalid email cause retries?** No. The same bytes produce the same error. Record the row and continue.
22. **Why is the queue old despite few messages?** A poison message, unavailable consumer or throttling can delay a small backlog.

## DynamoDB and APIs

23. **Why on-demand capacity?** Demo traffic is sparse and unpredictable.
24. **What is the partition key?** A hash of bucket, key and version identifying one job.
25. **Why avoid read-then-write locking?** Two workers can both see no item. A conditional write serializes acquisition.
26. **How do you recover from a crash?** The lease expires, allowing another attempt to acquire a fresh owner token.
27. **Can the old worker finish later?** Its final write fails if the ownership token changed.
28. **Does TTL release locks?** Lease time controls recovery. TTL eventually deletes old job history.
29. **Can identical bytes create two jobs?** Yes. Separate versions represent separate uploads.
30. **Why consistent reads?** A recent terminal write should be visible immediately in a regional lookup.
31. **How is status authenticated?** SigV4 signs a request for execute-api using current credentials.
32. **What is authorization?** IAM checks whether the caller may invoke the requested method and path.
33. **Why return generic 500?** Avoid exposing account, table or SDK internals.
34. **Would this support multiple tenants?** It needs job ownership and caller-specific authorization first.

## Infrastructure and operations

35. **Why remote state?** Operators and automation need the same mapping of Terraform resources to AWS objects.
36. **Why state locking?** Two writers could otherwise update the same state concurrently.
37. **Why separate bootstrap?** Terraform needs its backend before initializing the application root.
38. **Does validate prove deployability?** No. Account permissions, quotas and service integrations require live checks.
39. **What is drift?** Resource settings differ from the intended configuration, often after manual changes.
40. **What is OIDC?** A signed identity token lets AWS verify a GitHub workflow and issue temporary credentials.
41. **Why check audience and subject?** They restrict the intended token recipient and repository/branch.
42. **Why no apply on pull requests?** Unreviewed changes must not control cloud resources.
43. **Why restrict the release role?** A compromised job should have limited authority over infrastructure.
44. **Why scan IaC?** Catch risky configuration before provisioning. Checks cannot prove effective cloud permissions.
45. **How do you investigate missing jobs?** Check suffix, notification policy, queue depth, mapping state, Lambda logs and table key.
46. **Why might Lambda Errors be zero during retries?** A successful invocation can report failed message IDs.
47. **How do logs differ from metrics?** Logs describe individual events. Metrics aggregate measurements over time.
48. **Does a budget cap spending?** No. It reports threshold crossings after usage data arrives.
49. **Why can bucket destruction fail?** Noncurrent versions and delete markers can remain after ordinary deletion.
50. **How would you scale beyond small files?** Stream bounded chunks, checkpoint progress and make chunk results idempotent.

## Exercises

- Predict sample counts before running the local suite. Change a copy to contain whitespace and a negative amount.
- Trace the stale-worker test. Explain why the final write loses its condition.
- In a disposable checkout change visibility to 60 seconds. Run the mock Terraform test and explain the failed assertion.
- Compare an unsigned request, an authorized unknown ID and an existing job after deployment.
- Rehearse the five isolated exercises in docs/operations.md. Use separate approval for every live injection and recovery plan.

## Five-minute demonstration

1. **0–1 minute.** Open README. Follow the data flow, then explain why the queue protects the uploader from downstream delays.
2. **1–2 minutes.** Open src/processor.py. Point to the lease, conditional final write and batch failure list. Run the offline tests.
3. **2–3 minutes.** Show infra/compute.tf and infra/events.tf. Explain distinct roles and visibility. Run terraform -chdir=infra test.
4. **3–4 minutes.** If deployed, run the three demo commands from the runbook. Compare counts, response codes and logs. Otherwise show the fixture tests and explicitly describe them as local simulation.
5. **4–5 minutes.** Show the workflow's branch restriction, digest approval and rollback options. Show verified evidence only. Close with limits, monitoring, ongoing cost and cleanup.

## Resume wording supported by verification

- Built Python CSV validation and job status handlers with automated tests for malformed data and API errors.
- Implemented version-based job identity and conditional processing leases, tested locally with concurrent deliveries and verified with two live duplicate events.
- Deployed and verified Terraform infrastructure for an S3, SQS, Lambda, DynamoDB and IAM-authenticated HTTP API pipeline.
- Automated mock Terraform checks covering queue settings, bucket protections, status authentication and retention controls.
- Tested real IAM denial recovery, Lambda timeouts, dead-letter delivery and signed status lookups in a Mumbai AWS demonstration environment.
