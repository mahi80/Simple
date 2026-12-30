import pytest
from app.connectors.mock import MockConnector

@pytest.mark.asyncio
async def test_mock_connector_returns_realistic_synthetic_records():
    connector = MockConnector("tenant-test")
    records, cursor = await connector.fetch_records()
    assert len(records) >= 90
    assert cursor is None
    assert all(record.tenant_id == "tenant-test" for record in records)
    assert all(record.source == "mock" for record in records)
    assert {record.record_type for record in records} >= {"employee", "project", "document", "issue"}
    assert all(record.attributes.get("synthetic") is True
               for record in records if record.record_type != "employee")
