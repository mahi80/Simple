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

The versioned `RecordEvent` envelope carries tenant, source, source record ID, event ID, occurrence time and a normalized record snapshot. Tenant ID is the Kafka partition key to preserve per-tenant partition ordering. Consumers disable auto-commit and commit only after the handler completes; handlers must remain idempotent because delivery is at-least-once, not exactly-once end-to-end.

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

Use an approved AWS identity (SSO/assumed role), remote state with locking and an environment-specific bucket name. Review the plan before applying. The Terraform does not provision MSK, networking, Glue ETL jobs, Lake Formation permissions or production KMS policies yet.

## Operational boundaries

- Redpanda is a local Kafka-compatible development broker, not AWS MSK.
- MinIO is a local S3-compatible emulator, not AWS S3.
- Kafka publisher/consumer and S3 writer are reusable components; the API's connector sync path is not yet wired to publish events or land every batch automatically.
- Glue control-plane wrapper requires AWS credentials and an existing crawler. Do not set a Glue crawler name when running only local MinIO.
- No claim of exactly-once delivery: the design is at-least-once with idempotent processing expected.
