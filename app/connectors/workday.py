from datetime import datetime, timezone
from app.connectors.base import Connector
from app.connectors.http import JsonApi
from app.models import EnterpriseRecord, Permission

class WorkdayConnector(Connector):
    """Workday adapter boundary.

    Workday API availability and resource paths vary by tenant, enabled services and security domains.
    Configure the tenant's approved REST endpoint; do not assume a universal endpoint or payload.
    """

    name = "workday"

    def __init__(self, base_url: str, access_token: str, tenant_id: str):
        if not base_url or not access_token:
            raise ValueError("WORKDAY_BASE_URL and WORKDAY_ACCESS_TOKEN are required")
        self.api = JsonApi(base_url, {"Authorization": f"Bearer {access_token}", "Accept":"application/json"})
        self.tenant_id = tenant_id

    async def health(self):
        # The configured base URL should point to the tenant-approved worker resource.
        await self.api.get("")
        return {"name": self.name, "status": "ok"}

    async def fetch_records(self, cursor: str | None = None):
        # Tenant-specific response mapping belongs here; retain source IDs and provenance.
        data = await self.api.get(cursor or "")
        rows = data.get("data", data.get("workers", []))
        records = [EnterpriseRecord(
            id=f"workday:worker:{row['id']}", source="workday", source_id=row["id"],
            tenant_id=self.tenant_id, record_type="employee",
            title=row.get("name") or row["id"], text=row.get("title", ""),
            updated_at=datetime.now(timezone.utc),
            permissions=Permission(tenant_id=self.tenant_id),
            attributes={k:v for k,v in row.items() if k not in {"id","name","title"}})
            for row in rows if row.get("id")]
        return records, data.get("next")
