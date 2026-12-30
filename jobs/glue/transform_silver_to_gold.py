"""Build tenant-scoped Gold aggregates with full or bounded incremental mode."""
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
    parser.add_argument("--job-name", default="enterprise-silver-to-gold")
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
        spark.conf.set("spark.sql.sources.partitionOverwriteMode", "dynamic")
    job = Job(glue_context)
    job.init(args.job_name, {"JOB_NAME": args.job_name})

    silver = spark.read.parquet(args.input_path)
    required = ["event_id", "tenant_id", "event_date", "record_id", "source", "event_type"]
    missing = [name for name in required if name not in silver.columns]
    if missing:
        raise ValueError(f"Silver input is missing required columns: {missing}")

    invalid_condition = (
        F.col("event_id").isNull() | F.col("tenant_id").isNull()
        | F.col("event_date").isNull() | F.col("record_id").isNull()
        | F.col("source").isNull() | F.col("event_type").isNull()
    )
    invalid = silver.filter(invalid_condition).withColumn(
        "quarantine_reason",
        F.when(F.col("event_id").isNull(), "missing_event_id")
        .when(F.col("tenant_id").isNull(), "missing_tenant_id")
        .when(F.col("event_date").isNull(), "missing_event_date")
        .when(F.col("record_id").isNull(), "missing_record_id")
        .when(F.col("source").isNull(), "missing_source")
        .otherwise("missing_event_type"),
    )
    valid = silver.filter(~invalid_condition)
    if args.write_mode == "incremental":
        start = F.to_date(F.lit(args.start_date))
        end = F.to_date(F.lit(args.end_date))
        valid = valid.filter((F.col("event_date") >= start) & (F.col("event_date") <= end))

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

    gold = (
        valid.dropDuplicates(["event_id"])
        .groupBy("tenant_id", "event_date", "source", "event_type")
        .agg(
            F.count(F.lit(1)).alias("event_count"),
            F.countDistinct("record_id").alias("distinct_record_count"),
        )
        .withColumn("processed_at", F.current_timestamp())
    )
    gold.write.mode("overwrite").format("parquet").partitionBy(
        "tenant_id", "event_date"
    ).save(args.output_path)
    print(
        f"Silver-to-Gold mode={args.write_mode} batch_id={args.batch_id or 'full'} "
        f"valid_input_rows={valid_count} quarantined_rows={quarantine_count}"
    )
    job.commit()


if __name__ == "__main__":
    main()
