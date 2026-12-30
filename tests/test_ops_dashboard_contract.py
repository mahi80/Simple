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
    assert "Telemetry pending" in page
    assert "not yet connected" in page
    assert "Not measured" in page
