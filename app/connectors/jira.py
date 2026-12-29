import base64
from datetime import datetime, timezone
from app.connectors.base import Connector
from app.connectors.http import JsonApi
from app.models import EnterpriseRecord, Permission

class JiraConnector(Connector):
    name = "jira"

    def __init__(self, base_url: str, email: str, api_token: str, tenant_id: str):
        if not all([base_url, email, api_token]):
            raise ValueError("JIRA_BASE_URL, JIRA_EMAIL and JIRA_API_TOKEN are required")
        token = base64.b64encode(f"{email}:{api_token}".encode()).decode()
        self.api = JsonApi(base_url, {"Authorization": f"Basic {token}", "Accept":"application/json"})
        self.tenant_id = tenant_id

    async def health(self):
        await self.api.get("/rest/api/3/myself")
        return {"name": self.name, "status": "ok"}

    async def fetch_records(self, cursor: str | None = None):
        start = int(cursor or 0)
        data = await self.api.get("/rest/api/3/search", {
            "startAt": start, "maxResults": 100,
            "fields": "summary,description,status,project,assignee,updated"
        })
        records = []
        for issue in data.get("issues", []):
            fields = issue.get("fields", {})
            updated = fields.get("updated")
            try:
                timestamp = datetime.fromisoformat(updated.replace("Z", "+00:00")) if updated else datetime.now(timezone.utc)
            except ValueError:
                timestamp = datetime.now(timezone.utc)
            records.append(EnterpriseRecord(
                id=f"jira:issue:{issue['id']}", source="jira", source_id=issue["id"],
                tenant_id=self.tenant_id, record_type="issue",
                title=fields.get("summary") or issue["key"],
                text=str(fields.get("description") or ""),
                updated_at=timestamp, url=f"{self.api.client.base_url}browse/{issue['key']}",
                permissions=Permission(tenant_id=self.tenant_id),
                attributes={"key":issue["key"],"status":(fields.get("status") or {}).get("name"),
                            "project":(fields.get("project") or {}).get("key")}))
        next_start = start + len(records)
        next_cursor = str(next_start) if next_start < data.get("total", 0) and records else None
        return records, next_cursor
