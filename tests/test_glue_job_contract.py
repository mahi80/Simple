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
    assert '.partitionBy("tenant_id", "event_date")' in script
    assert '.partitionBy("quarantine_reason")' in script
    assert 'unsupported_schema_version' in script
