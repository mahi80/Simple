# Enterprise Intelligence Platform

A production-oriented reference implementation for enterprise context engineering and agentic workflows, aligned to the Simpplr Magnus Architect role.

## Current capabilities

- Mock enterprise dataset: 50 employees, 10 projects, 6 policy/runbook documents and 30 delivery issues.
- Connector contract and live API adapters for Microsoft Graph, Jira Cloud, Salesforce and a tenant-configured Workday endpoint.
- Normalized records with source provenance and tenant/user/group ACL metadata.
- PostgreSQL persistence and durable connector cursors.
- Neo4j provenance graph projection.
- OpenSearch indexing and tenant/ACL-filtered text retrieval.
- LangGraph retrieval-and-answer workflow with optional OpenAI model generation; deterministic grounded fallback works without an API key.
- Versioned Kafka event envelope, transactional PostgreSQL outbox, idempotent Kafka producer and at-least-once consumer contract.
- Local Redpanda Kafka-compatible broker and MinIO S3-compatible data lake in Docker Compose.
- S3 raw-zone JSONL writer and AWS Glue Crawler control-plane wrapper.
- Optional official AWS Emulator container for local AWS API/SDK tests, plus AWS Glue 6.0 local Spark runtime for full and bounded incremental Raw-to-Silver / Silver-to-Gold ETL with invalid-row quarantine and replay-safe batch paths.
- Terraform for a private/versioned S3 bucket, Glue Catalog database, raw/Silver/Gold crawlers, Glue 6.0 Raw-to-Silver and Silver-to-Gold ETL, and scoped workload IAM policies.
- FastAPI endpoints for connector health, ingestion, context search and agent questions.
- Next.js operations dashboard with tenant-scoped PostgreSQL/outbox metrics, connector health, sync checkpoints, recent delivery errors and read-only PostgreSQL/Neo4j/OpenSearch/Kafka/S3-compatible storage dependency checks.
- GitHub Actions CI.

## Quick start

```bash
cp .env.example .env
docker compose up --build
```

Open http://localhost:3000 for the Next.js operations dashboard and http://localhost:8000/docs for the FastAPI API. Call `POST /connectors/mock/sync`, then use `POST /agent/ask`. Redpanda is available at `localhost:19092`; MinIO console is at `http://localhost:9001`. Start the optional AWS development tools with `docker compose --profile aws-tools up -d aws-emulator` (builds AWS Emulator from AWS's published package) and use `docker compose --profile aws-tools run --rm --entrypoint spark-submit glue-local ...` for Glue ETL.

## Operations dashboard

The Next.js dashboard runs as the `dashboard` Compose service on port 3000 and polls read-only operations endpoints every 15 seconds. Set `OPS_API_TOKEN` in `.env` (the local example value is not suitable for production); the Next.js server proxies dashboard requests to FastAPI and keeps the token server-side. The API endpoints are `/ops/overview`, `/ops/connectors`, `/ops/glue` and `/ops/dependencies`. Dependency checks run bounded read-only connectivity probes against PostgreSQL, Neo4j, OpenSearch, Kafka topic metadata and the configured S3-compatible bucket independently, so one unavailable service does not suppress the others. Configure `GLUE_SILVER_JOB_NAME` and `GLUE_GOLD_JOB_NAME` plus read-only `glue:GetJobRuns` permissions to show recent AWS Glue run status. Current metrics include tenant-scoped record counts, outbox state/attempts, connector health, sync checkpoints and recent outbox errors. Glue run telemetry is available when configured; S3 object counts and partition/byte totals remain unmeasured (the current storage probe verifies bucket access only). This console is read-only and is not a substitute for production SSO/RBAC.

## AWS coding-agent workflow

AWS-facing engineering tasks must follow [AGENTS.md](AGENTS.md) and [docs/AWS_AGENT_WORKFLOW.md](docs/AWS_AGENT_WORKFLOW.md), which require the official AWS Agent Toolkit (`aws-core`) and the specialist analytics/agent skills where relevant. Live AWS changes remain approval-gated.

## Streaming and AWS data lake

See [docs/DATA_PLATFORM.md](docs/DATA_PLATFORM.md) for the Kafka event contract, local Redpanda/MinIO setup, S3 partition layout, Glue ETL quarantine/rebuild behavior, Glue Crawler behavior and Terraform deployment.

**Scope note:** Connector sync persists records to PostgreSQL, Neo4j and OpenSearch, publishes versioned Kafka events, and lands each page in the S3-compatible raw zone before advancing its checkpoint. Redpanda and MinIO are local-compatible services, not AWS MSK or S3. AWS Emulator is for API/SDK integration testing, not production or IAM security validation. Glue 6.0 Local runs the raw-to-Silver Parquet job; it does not emulate the managed Glue control plane or Crawler. The Gold layer provides tenant-scoped daily event counts by source and event type.

## Live connectors

Set `CONNECTOR_MODE=live` and populate credentials for the sources you want to enable. Incomplete integrations are skipped rather than preventing startup. Workday resource paths and response mapping are tenant-specific. Use least-privilege credentials and never commit secrets.

## Optional LLM

Set `OPENAI_API_KEY` and `OPENAI_MODEL` to enable model-backed grounded answers. Without a key, the LangGraph workflow returns retrieved evidence deterministically. The model receives only ACL-filtered context and is instructed to treat source text as untrusted data.

## Scope and hardening

This is an evolving reference implementation, not a certified production service. Source-native ACL extraction, OAuth token acquisition/refresh, connector delta subscriptions, graph entity resolution, vector embeddings, durable outbox projection, advanced retry policies, audit-grade identity and production secret management remain explicit hardening tasks. Optional AWS MSK Serverless infrastructure is defined in Terraform, but the application publisher still needs AWS IAM SASL authentication before it can connect to MSK. Managed Glue 6.0 Raw-to-Silver and Silver-to-Gold jobs plus Raw, Silver and Gold catalog crawlers are provisioned by Terraform. Lake Formation governance, production networking and KMS hardening remain follow-up work. Docker Compose credentials and disabled OpenSearch security are local-development settings only.
