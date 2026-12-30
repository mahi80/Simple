# AWS Agent Toolkit workflow

This repository uses AWS services as a first-class deployment target. When implementing, reviewing, or operating AWS-facing changes, the coding agent MUST use the official AWS Agent Toolkit for AWS rather than relying only on general model knowledge.

## Required agent setup

Install or enable the official `aws-core` plugin for the coding agent. It bundles AWS skills and the AWS MCP Server. Official source: https://github.com/aws/agent-toolkit-for-aws

For agents that support local skill installation, the AWS skills can also be discovered/installed with:

```bash
npx skills add aws/agent-toolkit-for-aws/skills
```

The AWS MCP Server and local skills are separate capabilities: configure the MCP server for live AWS documentation/API access, and load the relevant skills for implementation guidance. AWS API calls and sandboxed execution require an appropriately configured AWS identity; documentation search and skill discovery do not.

For data-lake work, also enable the official `aws-data-analytics` plugin/skills when available. For building or deploying the application's own Bedrock AgentCore runtime, enable `aws-agents` as a separate specialist package. Do not confuse these packages:
- `aws-core`: general AWS architecture, IAM, IaC, compute, networking, SDKs, observability, cost and Well-Architected practices.
- `aws-data-analytics`: S3/Glue/Athena/OpenSearch/MSK and analytics workflows.
- `aws-agents`: Bedrock AgentCore and agent application implementation.

## Mandatory workflow for every AWS change

1. Discover and load the relevant AWS skill(s) before designing the change.
2. Search current AWS documentation through the AWS MCP Server for service limits, supported resource arguments, IAM actions/condition keys, regional availability and recommended patterns.
3. Inspect this repository's existing Terraform, IAM, application configuration and deployment docs before editing.
4. Prefer the smallest managed AWS architecture that meets the requirement. Explain material alternatives and cost/security trade-offs.
5. Implement least-privilege IAM. Scope actions to exact resources and prefixes; avoid wildcard permissions unless AWS requires them and document why.
6. Keep secrets out of source, Terraform variables committed to Git, logs and generated artifacts. Prefer workload identity and role assumption.
7. Add tests for contracts, configuration and failure paths. Run formatting, static analysis, unit tests, Terraform fmt/init/validate, and plan checks where credentials and tooling allow.
8. Use read-only AWS inspection by default. Never create, modify or delete live AWS resources, incur billable usage, change IAM, or deploy without explicit user approval for that operation.
9. Before any deployment, show the Terraform plan/change set, region, account identity, expected cost drivers, data impact, rollback and approval boundary.
10. Record what was verified locally, what was verified through AWS tooling, and what remains unverified. Never claim a deployment or validation succeeded unless the tool result confirms it.

## Repository-specific guardrails

- Continue work on `feat/enterprise-intelligence-platform`; do not merge into `main` unless explicitly asked.
- The current lake pipeline is Raw JSONL → Silver Parquet → Gold daily event aggregates. Both ETL jobs currently use overwrite mode and require complete input prefixes; do not present them as incremental.
- Keep tenant isolation in every storage layout, query, aggregation and IAM policy. Never aggregate across tenants.
- Preserve `event_id` deduplication and schema-version validation.
- Treat the local Redpanda, MinIO, AWS Emulator and Glue Local stack as development/test tools, not proof of production AWS behavior.
- Do not weaken authentication, encryption, bucket public-access blocks, ACL filtering or IAM boundaries to make tests pass.
- Production readiness requires explicit review of source-native ACL propagation, OAuth refresh, durable outbox/replay, incremental ETL, quarantine, KMS, Lake Formation, networking, observability, backup/recovery and cost controls.
