from datetime import datetime, timezone
from app.connectors.base import Connector
from app.models import EnterpriseRecord, Permission

class MockConnector(Connector):
    name = "mock"

    def __init__(self, tenant_id: str):
        self.tenant_id = tenant_id

    async def health(self) -> dict:
        return {"name": self.name, "status": "ok", "mode": "synthetic"}

    async def fetch_records(self, cursor: str | None = None):
        if cursor:
            return [], None
        now = datetime.now(timezone.utc)
        records = [
            EnterpriseRecord(id="mock:employee:1001", source="mock", source_id="1001",
                tenant_id=self.tenant_id, record_type="employee", title="Aarav Mehta",
                text="Engineering Director. Manages the Platform Engineering team.",
                updated_at=now, permissions=Permission(tenant_id=self.tenant_id),
                attributes={"department":"Engineering","manager_id":"1000"}),
            EnterpriseRecord(id="mock:project:PRJ-42", source="mock", source_id="PRJ-42",
                tenant_id=self.tenant_id, record_type="project", title="Manufacturing Analytics",
                text="Modernisation project for manufacturing data and operational intelligence.",
                updated_at=now, permissions=Permission(tenant_id=self.tenant_id),
                attributes={"owner_id":"1001","status":"In Progress"}),
            EnterpriseRecord(id="mock:doc:POL-7", source="mock", source_id="POL-7",
                tenant_id=self.tenant_id, record_type="document", title="Engineering Access Policy",
                text="Access to production systems requires manager approval and a recorded ticket.",
                updated_at=now, permissions=Permission(tenant_id=self.tenant_id),
                attributes={"project_id":"PRJ-42","classification":"internal"}),
        ]
        return records, None
