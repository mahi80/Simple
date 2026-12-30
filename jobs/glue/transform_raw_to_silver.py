"""Validate raw events and write Silver Parquet with full or bounded incremental mode.

Incremental mode requires a batch-scoped input prefix, batch ID and inclusive date
window. It dynamically overwrites only touched tenant/date Silver partitions.
"""
from __future__ import annotations

import argparse
import sys
from datetime import date

from awsglue.context import GlueContext
from awsglue.job import Job
from pyspark import SparkContext
from pyspark.sql import functions as F


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-path", required=True)
    parser.add_argument("--output-path", required=True)
    parser.add_argument("--quarantine-path", required=True)
    parser.add_argument("--write-mode", choices=["full", "incremental"], default="full")
    parser.add_argument("--start-date", help="Inclusive YYYY-MM-DD; required for incremental")
    parser.add_argument("--end-date", help="Inclusive YYYY-MM-DD; required for incremental")
    parser.add_argument("--batch-id", help="Stable caller-supplied batch identifier")
    parser.add_argument("--job-name", default="enterprise-raw-to-silver")
    args = parser.parse_args(argv)
    if args.write_mode == "incremental":
        if not args.start_date or not args.end_date or not args.batch_id:
            parser.error("incremental mode requires --start-date, --end-date and --batch-id")
        try:
            start = date.fromisoformat(args.start_date)
            end = date.fromisoformat(args.end_date)
        except ValueError:
            parser.error("--start-date and --end-date must use YYYY-MM-DD")
        if start > end:
            parser.error("--start-date must not be after --end-date")
        if "/" in args.batch_id or args.batch_id in {".", ".."}:
            parser.error("--batch-id must be a single safe path segment")
    return args


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    glue_context = GlueContext(SparkContext.getOrCreate())
    spark = glue_context.spark_session
    if args.write_mode == "incremental":
        # Spark overwrites only partitions present in the incoming batch.
        spark.conf.set("spark.sql.sources.partitionOverwriteMode", "dynamic")
    job = Job(glue_context)
    job.init(args.job_name, {"JOB_NAME": args.job_name})

    raw = spark.read.option("recursiveFileLookup", "true").json(args.input_path)
    required = ["event_id", "schema_version", "tenant_id", "record_id", "occurred_at"]
    missing = [name for name in required if name not in raw.columns]
    if missing:
        raise ValueError(f"Raw event input is missing required columns: {missing}")

    parsed = raw.withColumn("_parsed_occurred_at", F.to_timestamp("occurred_at"))
    invalid_condition = (
        F.col("event_id").isNull() | F.col("tenant_id").isNull()
        | F.col("record_id").isNull() | F.col("occurred_at").isNull()
        | F.col("schema_version").isNull() | (F.col("schema_version") != 1)
        | F.col("_parsed_occurred_at").isNull()
    )
    invalid = parsed.filter(invalid_condition).withColumn(
        "quarantine_reason",
        F.when(F.col("event_id").isNull(), "missing_event_id")
        .when(F.col("tenant_id").isNull(), "missing_tenant_id")
        .when(F.col("record_id").isNull(), "missing_record_id")
        .when(F.col("occurred_at").isNull(), "missing_occurred_at")
        .when(F.col("schema_version").isNull(), "missing_schema_version")
        .when(F.col("schema_version") != 1, "unsupported_schema_version")
        .otherwise("invalid_occurred_at"),
    ).drop("_parsed_occurred_at")
    valid = parsed.filter(~invalid_condition).drop("_parsed_occurred_at")

    if args.write_mode == "incremental":
        valid = valid.filter(
            (F.to_date("occurred_at") >= F.to_date(F.lit(args.start_date)))
            & (F.to_date("occurred_at") <= F.to_date(F.lit(args.end_date)))
        )

    quarantine_count = invalid.count()
    valid_count = valid.count()
    if args.write_mode == "incremental":
        batch_quarantine_path = (
            f"{args.quarantine_path.rstrip('/')}/batch_id={args.batch_id}"
        )
        invalid.write.mode("overwrite").partitionBy("quarantine_reason").json(
            batch_quarantine_path
        )
    else:
        invalid.write.mode("overwrite").partitionBy("quarantine_reason").json(
            args.quarantine_path
        )

    silver = (
        valid.dropDuplicates(["event_id"])
        .withColumn("occurred_at", F.to_timestamp("occurred_at"))
        .withColumn("event_date", F.to_date("occurred_at"))
        .withColumn("processed_at", F.current_timestamp())
    )
    if args.write_mode == "incremental":
        # Dynamic overwrite replaces whole tenant/date partitions. Read and merge
        # existing rows for the affected date window first, or unrelated records
        # in those same partitions would be lost.
        output_path = spark._jvm.org.apache.hadoop.fs.Path(args.output_path)
        output_fs = output_path.getFileSystem(spark._jsc.hadoopConfiguration())
        if output_fs.exists(output_path):
            existing = spark.read.parquet(args.output_path).filter(
                (F.col("event_date") >= F.to_date(F.lit(args.start_date)))
                & (F.col("event_date") <= F.to_date(F.lit(args.end_date)))
            )
            silver = existing.unionByName(silver, allowMissingColumns=True)
        silver = silver.dropDuplicates(["event_id"])
    silver.write.mode("overwrite").format("parquet").partitionBy(
        "tenant_id", "event_date"
    ).save(args.output_path)
    print(
        f"Raw-to-Silver mode={args.write_mode} batch_id={args.batch_id or 'full'} "
        f"valid_input_rows={valid_count} quarantined_rows={quarantine_count}"
    )
    job.commit()


if __name__ == "__main__":
    main()
