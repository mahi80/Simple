from pathlib import Path


def test_operations_endpoints_require_shared_token_and_are_read_only():
    main = Path("app/main.py").read_text()
    assert "async def require_ops_token" in main
    assert "secrets.compare_digest" in main
    assert '@app.get("/ops/overview", dependencies=[Depends(require_ops_token)])' in main
    assert '@app.get("/ops/connectors", dependencies=[Depends(require_ops_token)])' in main
    assert "await postgres.get_ops_overview(settings.tenant_id)" in main


def test_dashboard_uses_server_side_token_proxy():
    overview = Path("dashboard/app/api/ops/overview/route.ts").read_text()
    connectors = Path("dashboard/app/api/ops/connectors/route.ts").read_text()
    page = Path("dashboard/app/page.tsx").read_text()
    assert 'process.env.OPS_API_TOKEN' in overview
    assert 'process.env.OPS_API_TOKEN' in connectors
    assert '"X-Ops-Token": token' in overview
    assert '"X-Ops-Token": token' in connectors
    assert 'fetch("/api/ops/overview"' in page
    assert 'setInterval(() => void refresh(), 15000)' in page


def test_dashboard_does_not_fabricate_unavailable_etl_metrics():
    page = Path("dashboard/app/page.tsx").read_text()
    assert "S3 / MinIO object metrics not yet exposed" in page
    assert "Not measured" in page
    assert "Raw object and partition counts remain unmeasured" in page



def test_glue_monitor_is_read_only_and_exposes_recent_runs():
    monitor = Path("app/monitoring/aws_glue.py").read_text()
    main = Path("app/main.py").read_text()
    assert 'client.get_job_runs(JobName=job_name, MaxResults=10)' in monitor
    assert 'asyncio.to_thread(self._get_job_runs, job_name)' in monitor
    assert '@app.get("/ops/glue", dependencies=[Depends(require_ops_token)])' in main
    assert 'fetch("/api/ops/glue"' in Path("dashboard/app/page.tsx").read_text()



def test_dependency_health_checks_are_authenticated_and_independent():
    main = Path("app/main.py").read_text()
    monitor = Path("app/monitoring/dependencies.py").read_text()
    page = Path("dashboard/app/page.tsx").read_text()
    route = Path("dashboard/app/api/ops/dependencies/route.ts").read_text()
    assert '@app.get("/ops/dependencies", dependencies=[Depends(require_ops_token)])' in main
    assert 'asyncio.gather(*(run(name, check) for name, check in checks.items()))' in monitor
    assert 'request_timeout=3' in monitor
    assert 'timeout=5' in monitor
    assert 'fetch("/api/ops/dependencies"' in page
    assert 'process.env.OPS_API_TOKEN' in route
    assert 'Kafka topic metadata' in page
    assert 'S3-compatible bucket access' in page
    assert 'partitions_for_topic(self.kafka_topic)' in monitor
    assert 'head_bucket, Bucket=self.lake.bucket' in monitor
