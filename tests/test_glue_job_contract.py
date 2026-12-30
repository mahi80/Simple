from pathlib import Path


def test_glue_job_exposes_raw_silver_and_quarantine_paths():
    script = Path("jobs/glue/transform_raw_to_silver.py").read_text()
    assert 'parser.add_argument("--input-path", required=True' in script
    assert 'parser.add_argument("--output-path", required=True' in script
    assert 'parser.add_argument("--quarantine-path", required=True' in script
    assert 'option("recursiveFileLookup", "true")' in script
    assert 'dropDuplicates(["event_id"])' in script
    assert '.format("parquet")' in script
    assert 'mode("overwrite")' in script
    assert 'F.col("schema_version").isNull()' in script
    assert 'F.col("_parsed_occurred_at").isNull()' in script
    assert '.partitionBy(\n        "tenant_id", "event_date"\n    )' in script
    assert '.partitionBy("quarantine_reason")' in script
    assert 'unsupported_schema_version' in script

 
def test_incremental_mode_is_bounded_and_replayable():
    script = Path("jobs/glue/transform_raw_to_silver.py").read_text()
    assert 'choices=["full", "incremental"]' in script
    assert '"--start-date"' in script
    assert '"--end-date"' in script
    assert '"--batch-id"' in script
    assert 'spark.sql.sources.partitionOverwriteMode", "dynamic"' in script
    assert 'batch_id={args.batch_id}' in script
    assert 'date.fromisoformat' in script
    assert 'spark.read.parquet(args.output_path)' in script
    assert 'unionByName(silver, allowMissingColumns=True)' in script
    assert 'dropDuplicates(["event_id"])' in script
