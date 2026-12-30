"""Build tenant-scoped daily Gold aggregates and quarantine invalid Silver rows."""

from __future__ import annotations

import argparse
import sys

from awsglue.context import GlueContext
from awsglue.job import Job
from pyspark import SparkContext
from pyspark.sql import functions as F


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-path", required=True, help="Silver Parquet input path")
    parser.add_argument("--output-path", required=True, help="Gold Parquet output path")
    parser.add_argument(
        "--quarantine-path", required=True, help="Invalid Silver row JSON output path"
    )
    parser.add_argument("--job-name", default="enterprise-silver-to-gold")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    glue_context = GlueContext(SparkContext.getOrCreate())
    spark = glue_context.spark_session
    job = Job(glue_context)
    job.init(args.job_name, {"JOB_NAME": args.job_name})

    silver = spark.read.parquet(args.input_path)
    required = ["event_id", "tenant_id", "event_date", "record_id", "source", "event_type"]
    missing = [name for name in required if name not in silver.columns]
    if missing:
        raise ValueError(f"Silver input is missing required columns: {missing}")

    invalid_condition = (
        F.col("event_id").isNull()
        | F.col("tenant_id").isNull()
        | F.col("event_date").isNull()
        | F.col("record_id").isNull()
        | F.col("source").isNull()
        | F.col("event_type").isNull()
    )
    invalid = silver.filter(invalid_condition).withColumn(
        "quarantine_reason",
        F.when(F.col("event_id").isNull(), F.lit("missing_event_id"))
        .when(F.col("tenant_id").isNull(), F.lit("missing_tenant_id"))
        .when(F.col("event_date").isNull(), F.lit("missing_event_date"))
        .when(F.col("record_id").isNull(), F.lit("missing_record_id"))
        .when(F.col("source").isNull(), F.lit("missing_source"))
        .otherwise(F.lit("missing_event_type")),
    )
    valid = silver.filter(~invalid_condition)
    quarantine_count = invalid.count()
    valid_count = valid.count()

    # Full-prefix rebuild semantics: replace both derived Gold and quarantine outputs.
    (
        invalid.write.mode("overwrite")
        .partitionBy("quarantine_reason")
        .json(args.quarantine_path)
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
    (
        gold.write.mode("overwrite")
        .format("parquet")
        .partitionBy("tenant_id", "event_date")
        .save(args.output_path)
    )
    print(
        f"Silver-to-Gold complete: valid_input_rows={valid_count}, "
        f"quarantined_rows={quarantine_count}"
    )
    job.commit()


if __name__ == "__main__":
    main()
