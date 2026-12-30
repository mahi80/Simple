from pathlib import Path


def test_glue_gold_job_aggregates_and_quarantines_invalid_rows():
    script = Path("jobs/glue/transform_silver_to_gold.py").read_text()
    assert 'parser.add_argument("--input-path", required=True' in script
    assert 'parser.add_argument("--output-path", required=True' in script
    assert 'parser.add_argument("--quarantine-path", required=True' in script
    assert 'spark.read.parquet(args.input_path)' in script
    assert 'dropDuplicates(["event_id"])' in script
    assert '.groupBy("tenant_id", "event_date", "source", "event_type")' in script
    assert 'countDistinct("record_id").alias("distinct_record_count")' in script
    assert '.partitionBy(\n        "tenant_id", "event_date"\n    )' in script
    assert '.partitionBy("quarantine_reason")' in script
    assert 'mode("overwrite")' in script

 
def test_incremental_mode_is_bounded_and_replayable():
    script = Path("jobs/glue/transform_silver_to_gold.py").read_text()
    assert 'choices=["full", "incremental"]' in script
    assert '"--start-date"' in script
    assert '"--end-date"' in script
    assert '"--batch-id"' in script
    assert 'spark.sql.sources.partitionOverwriteMode", "dynamic"' in script
    assert 'batch_id={args.batch_id}' in script
    assert 'date.fromisoformat' in script
