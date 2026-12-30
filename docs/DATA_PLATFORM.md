# Streaming and AWS data lake

## Local development

The Compose stack adds Redpanda (Kafka-compatible broker) and MinIO (S3-compatible object storage). Start it with:

```bash
docker compose up --build
```

- Kafka bootstrap: `localhost:19092` from the host, `redpanda:9092` inside Compose.
- Topic contract: `enterprise.records.v1`.
- MinIO console: `http://localhost:9001` (local-only credentials from `.env.example`).
- S3 endpoint inside Compose: `http://minio:9000`.

The versioned `RecordEvent` envelope carries tenant, source, source record ID, deterministic event ID, occurrence time and a normalized record snapshot. Tenant ID is the Kafka partition key to preserve per-tenant partition ordering. The connector sync path now publishes each normalized record to Kafka and writes the page as immutable JSONL to S3 after PostgreSQL/Neo4j/OpenSearch projections succeed. The connector checkpoint advances only after these sinks succeed. A replay reuses the deterministic event ID for the same record version, allowing downstream consumers to deduplicate. Consumers disable auto-commit, retry handler failures with bounded exponential backoff, and commit only after success or durable publication to a configured dead-letter topic. Without a DLQ, exhausted failures stop the consumer and leave the offset uncommitted for operator recovery. Delivery remains at-least-once, not exactly-once end-to-end.

## S3 layout and Glue

The S3 writer stores immutable newline-delimited JSON event batches under:

```
raw/tenant_id=<tenant>/year=YYYY/month=MM/day=DD/<timestamp>-<event-id>.jsonl
```

The Glue Crawler scans the raw prefix and registers discovered tables in the Glue Data Catalog. It discovers and updates schema metadata; it does not consume Kafka or perform the streaming transformations. Glue ETL/Spark jobs and curated Silver/Gold zones are a subsequent milestone.

## AWS deployment

The Terraform in `infra/aws` provisions a private, versioned S3 bucket, Glue database, least-privilege crawler role and crawler for the raw prefix.

```bash
cd infra/aws
terraform init
terraform plan -var='lake_bucket_name=<globally-unique-bucket-name>'
terraform apply -var='lake_bucket_name=<globally-unique-bucket-name>'
```

Use an approved AWS identity (SSO/assumed role), remote state with locking and an environment-specific bucket name. Review the plan before applying. MSK Serverless can be provisioned optionally by setting `enable_msk_serverless=true`, `msk_subnet_ids` (at least two private subnets in separate Availability Zones) and `msk_security_group_ids`. The output exposes the IAM SASL bootstrap brokers and a narrowly scoped client policy ARN. Attach that policy to the workload role and configure the Kafka client with AWS MSK IAM authentication; the current local `aiokafka` publisher uses the standard Kafka protocol and does not yet implement the AWS IAM SASL signing plugin. Networking, Glue ETL jobs, Lake Formation permissions and production KMS policies remain deployment-specific follow-up work.

## Operational boundaries

- Redpanda is a local Kafka-compatible development broker, not AWS MSK.
- MinIO is a local S3-compatible emulator, not AWS S3.
- Kafka publisher/consumer and S3 writer are reusable components; the API's connector sync path is not yet wired to publish events or land every batch automatically.
- Glue control-plane wrapper requires AWS credentials and an existing crawler. Do not set a Glue crawler name when running only local MinIO.
- No claim of exactly-once delivery: the design is at-least-once with deterministic event IDs and idempotent processing expected. A crash between Kafka publication and S3 landing can cause the Kafka event to be published again on retry; consumers must deduplicate by event_id.
