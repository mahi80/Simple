"""Validate raw enterprise event JSONL and write deduplicated Silver Parquet.

Run with the AWS Glue 6.0 local image or as an AWS Glue Spark job.
Required arguments: --input-path and --output-path.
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

    invalid = raw.filter(
        F.col("event_id").isNull()
        | F.col("tenant_id").isNull()
        | F.col("record_id").isNull()
        | F.col("occurred_at").isNull()
        | F.col("schema_version").isNull()
        | (F.col("schema_version") != 1)
    )
    invalid_count = invalid.limit(1).count()
    if invalid_count:
        raise ValueError("Raw event input contains null required fields or unsupported schema versions")

    silver = (
        raw.dropDuplicates(["event_id"])
        .withColumn("occurred_at", F.to_timestamp("occurred_at"))
        .withColumn("event_date", F.to_date("occurred_at"))
        .withColumn("processed_at", F.current_timestamp())
    )
    if silver.filter(F.col("event_date").isNull()).limit(1).count():
        raise ValueError("Raw event input contains an invalid occurred_at timestamp")

    (
        silver.write.mode("overwrite")
        .format("parquet")
        .partitionBy("tenant_id", "event_date")
        .save(args.output_path)
    )
    job.commit()


if __name__ == "__main__":
    main()
