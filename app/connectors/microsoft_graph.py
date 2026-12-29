from datetime import datetime, timezone
from app.connectors.base import Connector
from app.connectors.http import JsonApi
from app.models import EnterpriseRecord, Permission

class MicrosoftGraphConnector(Connector):
    name = "microsoft_graph"

    def __init__(self, base_url: str, access_token: str, tenant_id: str):
        if not access_token:
            raise ValueError("MS_GRAPH_ACCESS_TOKEN is required")
        self.api = JsonApi(base_url, {"Authorization": f"Bearer {access_token}"})
        self.tenant_id = tenant_id

    async def health(self):
        await self.api.get("/users", {"$top": 1, "$select": "id"})
        return {"name": self.name, "status": "ok"}

    async def fetch_records(self, cursor: str | None = None):
        # Graph returns @odata.nextLink. Follow only URLs from the trusted Graph host in a hardened deployment.
        data = await self.api.get(cursor or "/users", None if cursor else {"$top": 100, "$select": "id,displayName,jobTitle,department,mail"})
        now = datetime.now(timezone.utc)
        records = [EnterpriseRecord(
            id=f"m365:user:{u['id']}", source="microsoft_graph", source_id=u["id"],
            tenant_id=self.tenant_id, record_type="employee",
            title=u.get("displayName") or u["id"],
            text=" ".join(filter(None, [u.get("jobTitle"), u.get("department"), u.get("mail")])),
            updated_at=now, permissions=Permission(tenant_id=self.tenant_id),
            attributes={k:v for k,v in u.items() if k != "id"})
            for u in data.get("value", [])]
        return records, data.get("@odata.nextLink")
