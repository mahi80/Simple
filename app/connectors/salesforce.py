from datetime import datetime, timezone
from app.connectors.base import Connector
from app.connectors.http import JsonApi
from app.models import EnterpriseRecord, Permission

class SalesforceConnector(Connector):
    name = "salesforce"

    def __init__(self, instance_url: str, access_token: str, tenant_id: str):
        if not instance_url or not access_token:
            raise ValueError("SALESFORCE_INSTANCE_URL and SALESFORCE_ACCESS_TOKEN are required")
        self.api = JsonApi(instance_url, {"Authorization": f"Bearer {access_token}"})
        self.tenant_id = tenant_id

    async def health(self):
        await self.api.get("/services/data/v60.0/limits")
        return {"name": self.name, "status": "ok"}

    async def fetch_records(self, cursor: str | None = None):
        path = cursor or "/services/data/v60.0/query"
        params = None if cursor else {"q":"SELECT Id, Name, Type, Industry, LastModifiedDate FROM Account ORDER BY LastModifiedDate"}
        data = await self.api.get(path, params)
        records = [EnterpriseRecord(
            id=f"salesforce:account:{row['Id']}", source="salesforce", source_id=row["Id"],
            tenant_id=self.tenant_id, record_type="account", title=row.get("Name") or row["Id"],
            text=" ".join(filter(None,[row.get("Type"),row.get("Industry")])),
            updated_at=datetime.fromisoformat(row["LastModifiedDate"].replace("Z","+00:00")) if row.get("LastModifiedDate") else datetime.now(timezone.utc),
            permissions=Permission(tenant_id=self.tenant_id),
            attributes={k:v for k,v in row.items() if k not in {"Id","Name"}})
            for row in data.get("records", [])]
        return records, data.get("nextRecordsUrl")
