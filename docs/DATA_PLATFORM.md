# Streaming and AWS data lake

## Local development

Start the default application stack:

```bash
cp .env.example .env
docker compose up --build
```

- Kafka bootstrap: `localhost:19092` from the host, `redpanda:9092` inside Compose.
- Topic contract: `enterprise.records.v1`.
- MinIO console: `http://localhost:9001` (local-only credentials from `.env.example`).
- S3 endpoint inside Compose: `http://minio:9000`.

Connector sync persists normalized records to PostgreSQL and, in the same transaction, records Kafka publication intent in a PostgreSQL outbox. The dispatcher publishes pending outbox events to Kafka and marks them published only after broker acknowledgement. Graph, search and S3 projections then run, and the connector checkpoint advances only after all configured sinks succeed. Event IDs are deterministic for a record version, enabling downstream deduplication. Kafka delivery remains at-least-once, not exactly-once: a crash after broker acknowledgement but before the outbox status update can cause a duplicate, so consumers must deduplicate by event_id.

## AWS Emulator (official AWS API emulator)

AWS Emulator is an optional local API endpoint for AWS CLI/SDK integration tests. It is built from AWS's official package using the Dockerfile under `infra/aws-emulator`; AWS does not publish a prebuilt container image.

```bash
mkdir -p ~/.aws/emulator
docker compose --profile aws-tools up -d --build aws-emulator
source scripts/aws-emulator-env.sh
aws sts get-caller-identity
aws s3api create-bucket --bucket emulator-smoke-test
aws s3api list-buckets
```

The emulator listens on `https://127.0.0.1:9297`. The shell helper points AWS CLI/Boto3 calls in that shell at the emulator and trusts its generated CA certificate. Do not export these variables into normal AWS deployment shells. The emulator stores resources in memory and deletes them when it stops; IAM and resource policies are not evaluated as on AWS, so it must not be used for security validation or production workloads. Check the official release fidelity scores for each service/API operation before relying on it.

AWS Emulator documentation: https://docs.aws.amazon.com/emulator/latest/userguide/what-is-service.html

## AWS Glue 6.0 Local ETL

The optional `glue-local` service uses AWS's published Glue 6.0 image, including the Glue ETL libraries and Spark runtime. It is separate from AWS Emulator: Glue Local runs Spark ETL code, while AWS Emulator emulates AWS API calls.

Run the raw JSONL to Silver Parquet job against the MinIO raw zone:

```bash
docker compose --profile aws-tools run --rm --entrypoint spark-submit glue-local \
  --conf spark.hadoop.fs.s3a.endpoint=http://minio:9000 \
  --conf spark.hadoop.fs.s3a.path.style.access=true \
  --conf spark.hadoop.fs.s3a.connection.ssl.enabled=false \
  --conf spark.hadoop.fs.s3a.access.key=minioadmin \
  --conf spark.hadoop.fs.s3a.secret.key=minioadmin \
  --conf spark.hadoop.fs.s3a.aws.credentials.provider=org.apache.hadoop.fs.s3a.SimpleAWSCredentialsProvider \
  /home/hadoop/workspace/jobs/glue/transform_raw_to_silver.py \
  --input-path s3a://enterprise-lake/raw/ \
  --output-path s3a://enterprise-lake/silver/enterprise_records/ \
  --quarantine-path s3a://enterprise-lake/quarantine/raw_to_silver/
```

The job recursively reads JSONL files so the raw directory's `tenant_id=...` Hive-style path does not collide with the `tenant_id` field inside each event. It validates required event fields, schema version and timestamps; invalid rows are written as JSON under `quarantine/raw_to_silver/` with a `quarantine_reason` partition, while valid rows are deduplicated by `event_id`, assigned `event_date`, and written as Parquet partitioned by tenant and event date. The job uses overwrite mode at the supplied Silver output root so a full-raw-prefix rerun replaces the derived dataset rather than appending duplicate partitions; pass the complete raw prefix when using this mode. The Glue 6.0 image is large (allow at least 10 GB free disk space). The first run downloads the image.

Run the Silver-to-Gold aggregation locally after the Silver job completes:

```bash
docker compose --profile aws-tools run --rm --entrypoint spark-submit glue-local \
  --conf spark.hadoop.fs.s3a.endpoint=http://minio:9000 \
  --conf spark.hadoop.fs.s3a.path.style.access=true \
  --conf spark.hadoop.fs.s3a.connection.ssl.enabled=false \
  --conf spark.hadoop.fs.s3a.access.key=minioadmin \
  --conf spark.hadoop.fs.s3a.secret.key=minioadmin \
  --conf spark.hadoop.fs.s3a.aws.credentials.provider=org.apache.hadoop.fs.s3a.SimpleAWSCredentialsProvider \
  /home/hadoop/workspace/jobs/glue/transform_silver_to_gold.py \
  --input-path s3a://enterprise-lake/silver/enterprise_records/ \
  --output-path s3a://enterprise-lake/gold/daily_event_metrics/ \
  --quarantine-path s3a://enterprise-lake/quarantine/silver_to_gold/
```

Gold output is grouped by tenant, event date, source and event type, with event and distinct-record counts. Invalid Silver rows are written as JSON under `quarantine/silver_to_gold/`, partitioned by `quarantine_reason`. Like Silver, it uses overwrite mode and expects a complete input dataset.

## S3 layout and Glue Catalog

The raw writer stores newline-delimited event JSON under:

```
raw/tenant_id=<tenant>/year=YYYY/month=MM/day=DD/<timestamp>-<event-id>.jsonl
```

The Terraform in `infra/aws` provisions a private, versioned S3 bucket, Glue database, raw/Silver/Gold crawlers, IAM-scoped Glue 6.0 ETL jobs, and a least-privilege IAM policy for the application to write only to the raw zone. It uploads the same `jobs/glue/transform_raw_to_silver.py` and `jobs/glue/transform_silver_to_gold.py` scripts used by local Glue tests. Crawlers discover schema metadata; they do not run the Spark transformations.

For real AWS deployment:

```bash
cd infra/aws
terraform init
terraform plan -var='lake_bucket_name=<globally-unique-bucket-name>'
terraform apply -var='lake_bucket_name=<globally-unique-bucket-name>'

# Start the managed Glue Spark job after the apply completes.
aws glue start-job-run --job-name "$(terraform output -raw glue_silver_job_name)"

# Discover the Silver Parquet schema in the Glue Data Catalog.
aws glue start-crawler --name "$(terraform output -raw glue_silver_crawler_name)"
```

Use an approved AWS identity, remote state with locking and an environment-specific bucket name. Review the plan before applying. Attach the `lake_ingest_policy_arn` output to the application workload role so the API can write to `raw/*`; do not put long-lived AWS keys in `.env`. Optional MSK Serverless provisioning requires at least two private subnet IDs and security group IDs. The application publisher still needs AWS MSK IAM SASL authentication before it can connect to MSK. Lake Formation governance, KMS policies, production networking and IAM integration remain deployment-specific work.

## Operational boundaries

- Redpanda is a local Kafka-compatible broker, not AWS MSK.
- MinIO is the local S3-compatible object store used by the application and Glue Local test job.
- AWS Emulator is an AWS API emulator; it does not run managed AWS service runtimes and does not validate IAM policy enforcement.
- AWS Glue Local runs the ETL libraries locally; it is not a local copy of the managed Glue control plane or Glue Crawler service.
- AWS Emulator state is in-memory and is lost when its process stops.
- MinIO credentials and disabled OpenSearch security are local-development settings only.
- The pipeline is at-least-once. A failure between Kafka publication and S3 landing can cause Kafka events to be republished; consumers must deduplicate using `event_id`.


## Silver to Gold aggregation

The Gold job reads the Silver Parquet dataset, validates the fields required for aggregation, deduplicates by `event_id`, and groups by tenant, event date, source and event type. It publishes `event_count` and `distinct_record_count` to `gold/daily_event_metrics/`, partitioned by tenant and event date. This is a tenant-scoped operational summary, not a business KPI model: domain-specific measures and definitions still need to be agreed with data owners. Full mode rebuilds the supplied Silver/Gold output prefixes and their quarantine prefixes. Incremental mode is described below and replaces only the bounded date partitions after preserving existing Silver rows. Full-mode quarantine output is replaced on each run; archive it externally before rerunning if historical quarantine retention is required. Run Silver successfully before Gold.


## Transactional event outbox

The API writes each normalized record and its corresponding outbox event in one PostgreSQL transaction. This closes the failure window where the database commit succeeds but the process crashes before attempting Kafka publication. A background dispatcher polls the outbox every five seconds, including when no connector sync is running; connector syncs also drain pending events before advancing checkpoints. Publication failures leave the outbox row pending and record the last error and attempt count. The dispatcher marks an event published only after Kafka acknowledges it.

The outbox is an at-least-once delivery mechanism, not an exactly-once guarantee. A process crash between Kafka acknowledgement and the PostgreSQL published-status update can produce a duplicate. Consumers must use the stable event_id for idempotency. The dispatcher claims rows in a short PostgreSQL transaction using `FOR UPDATE SKIP LOCKED`, marks them processing with a five-minute lease, and publishes outside the database transaction. Expired leases are reclaimable after a worker crash, and concurrent workers do not claim the same live lease. A duplicate is still possible if a lease expires during a slow publish or if the broker acknowledges before the worker records the published state. Published rows are retained for audit/recovery and currently have no automated retention policy. For an existing database created before lease support, apply `migrations/001_outbox_claim_lease.sql` before starting the updated application; fresh databases create the lease column automatically. S3 landing and Neo4j/OpenSearch projections are still separate sinks rather than part of the PostgreSQL transaction.


## Incremental ETL runs

Both Glue scripts support `--write-mode full` (the default) and bounded `--write-mode incremental`. Incremental runs require inclusive `--start-date` and `--end-date` values in `YYYY-MM-DD` format plus a caller-supplied `--batch-id`. The caller must pass a batch-scoped raw input prefix to Raw-to-Silver; the job filters valid records to the requested event-date window. Silver-to-Gold reads the Silver dataset and filters the same window before rebuilding the affected Gold tenant/date partitions.

Incremental mode sets Spark's dynamic partition overwrite behavior. Silver and Gold outputs use overwrite mode but replace only partitions present in the bounded input, preserving unrelated tenant/date partitions. Before rewriting affected Silver partitions, the job reads the existing rows in the date window, unions the incoming rows and deduplicates by `event_id`; this prevents a small incoming batch from deleting older records that share a tenant/date partition. Gold is recomputed from the complete Silver date window, so its affected aggregate partitions are rebuilt from the full set of Silver events. Incremental quarantine output is isolated under `<quarantine-path>/batch_id=<batch-id>/` and overwritten on replay of that batch ID, making a repeated batch deterministic rather than appending duplicate quarantine rows. Use a new batch ID for a new source batch. Do not reuse a batch ID for different input contents.

Example Raw-to-Silver incremental run:

```bash
spark-submit jobs/glue/transform_raw_to_silver.py \
  --input-path s3a://enterprise-lake/raw/tenant_id=tenant-a/year=2026/month=12/day=30/ \
  --output-path s3a://enterprise-lake/silver/enterprise_records/ \
  --quarantine-path s3a://enterprise-lake/quarantine/raw_to_silver/ \
  --write-mode incremental --start-date 2026-12-30 --end-date 2026-12-30 \
  --batch-id tenant-a-20261230-ingest-001
```

Example Gold incremental run:

```bash
spark-submit jobs/glue/transform_silver_to_gold.py \
  --input-path s3a://enterprise-lake/silver/enterprise_records/ \
  --output-path s3a://enterprise-lake/gold/daily_event_metrics/ \
  --quarantine-path s3a://enterprise-lake/quarantine/silver_to_gold/ \
  --write-mode incremental --start-date 2026-12-30 --end-date 2026-12-30 \
  --batch-id gold-20261230-run-001
```

This is bounded, caller-orchestrated incremental processing, not an automatic watermark scheduler: no durable manifest registry or checkpoint table currently allocates batches, prevents a caller from skipping a raw prefix, or coordinates concurrent writers. Keep Glue job concurrency at one per output dataset until a transactional commit/manifest protocol is implemented. The caller must ensure the batch prefix is complete and that late-arriving events are included in a later date-window run.


## Next.js operations dashboard

The read-only Next.js console runs at `http://localhost:3000` through Docker Compose. It polls the authenticated FastAPI `/ops/overview` and `/ops/connectors` endpoints every 15 seconds. The API token is sent only from the Next.js server-side route handlers to FastAPI; it is not embedded in browser JavaScript. Configure `OPS_API_TOKEN` in the local `.env` file and replace the sample value with a strong secret for any shared environment.

The overview currently reports tenant-scoped PostgreSQL record totals, outbox status/attempt counters, recent recorded delivery errors and connector sync checkpoint timestamps. Connector health comes from each configured adapter's health method. When `GLUE_SILVER_JOB_NAME` and `GLUE_GOLD_JOB_NAME` are configured and the API workload identity has `glue:GetJobRuns` permission for those jobs, the console reads the latest ten AWS Glue runs per stage, including state, start/completion timestamps, duration and failure message. Without job names, stages are marked not configured. Raw S3 object counts and Silver/Gold partition counts remain unmeasured. The dashboard does not expose operational write actions, retry controls or connector sync triggers. The API workload identity needs read-only `glue:GetJobRuns` permission on the configured job ARNs; no AWS job start/stop or mutation permission is used. Authentication is a shared-token development guard, not production identity, SSO or role-based authorization.


## Operations telemetry

The authenticated read-only `GET /ops/dependencies` endpoint probes PostgreSQL with `SELECT 1`, Neo4j with a read-only Cypher query, OpenSearch cluster health, Kafka topic metadata/partition availability, and S3-compatible bucket access via `HeadBucket`. Each dependency is checked independently with a bounded timeout; one failed dependency does not hide the health of the others. The Kafka probe creates a short-lived metadata-only consumer and does not join a consumer group or read messages. The object-storage probe does not list objects; object counts, byte totals and partition counts remain unmeasured. The Next.js operations dashboard polls this endpoint through its server-side token proxy.
