"""Validate raw enterprise event JSONL and write Silver Parquet plus quarantine.

Run with the AWS Glue 6.0 local image or as an AWS Glue Spark job.
Required arguments: --input-path, --output-path and --quarantine-path.
"""

from __future__ import annotations

import argparse
import sys

from awsglue.context import GlueContext
from awsglue.job import Job
from pyspark import SparkContext
from pyspark.sql import functions as F


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-path", required=True, help="Raw JSONL S3 or local path")
    parser.add_argument("--output-path", required=True, help="Silver Parquet S3 or local path")
    parser.add_argument(
        "--quarantine-path", required=True, help="Invalid raw event JSON output path"
    )
    parser.add_argument("--job-name", default="enterprise-raw-to-silver")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    spark_context = SparkContext.getOrCreate()
    glue_context = GlueContext(spark_context)
    spark = glue_context.spark_session
    job = Job(glue_context)
    job.init(args.job_name, {"JOB_NAME": args.job_name})

    raw = spark.read.option("recursiveFileLookup", "true").json(args.input_path)
    required = ["event_id", "schema_version", "tenant_id", "record_id", "occurred_at"]
    missing = [name for name in required if name not in raw.columns]
    if missing:
        raise ValueError(f"Raw event input is missing required columns: {missing}")

    parsed = raw.withColumn("_parsed_occurred_at", F.to_timestamp("occurred_at"))
    invalid_condition = (
        F.col("event_id").isNull()
        | F.col("tenant_id").isNull()
        | F.col("record_id").isNull()
        | F.col("occurred_at").isNull()
        | F.col("schema_version").isNull()
        | (F.col("schema_version") != 1)
        | F.col("_parsed_occurred_at").isNull()
    )
    invalid = parsed.filter(invalid_condition).withColumn(
        "quarantine_reason",
        F.when(F.col("event_id").isNull(), F.lit("missing_event_id"))
        .when(F.col("tenant_id").isNull(), F.lit("missing_tenant_id"))
        .when(F.col("record_id").isNull(), F.lit("missing_record_id"))
        .when(F.col("occurred_at").isNull(), F.lit("missing_occurred_at"))
        .when(F.col("schema_version").isNull(), F.lit("missing_schema_version"))
        .when(F.col("schema_version") != 1, F.lit("unsupported_schema_version"))
        .otherwise(F.lit("invalid_occurred_at")),
    ).drop("_parsed_occurred_at")

    valid = parsed.filter(~invalid_condition).drop("_parsed_occurred_at")
    quarantine_count = invalid.count()
    valid_count = valid.count()

    # Full-prefix rebuild semantics: replace both derived Silver and quarantine outputs.
    (
        invalid.write.mode("overwrite")
        .partitionBy("quarantine_reason")
        .json(args.quarantine_path)
    )
    silver = (
        valid.dropDuplicates(["event_id"])
        .withColumn("occurred_at", F.to_timestamp("occurred_at"))
        .withColumn("event_date", F.to_date("occurred_at"))
        .withColumn("processed_at", F.current_timestamp())
    )
    (
        silver.write.mode("overwrite")
        .format("parquet")
        .partitionBy("tenant_id", "event_date")
        .save(args.output_path)
    )
    print(
        f"Raw-to-Silver complete: valid_input_rows={valid_count}, "
        f"quarantined_rows={quarantine_count}"
    )
    job.commit()


if __name__ == "__main__":
    main()
