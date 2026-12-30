from datetime import datetime, timezone, timedelta
from app.connectors.base import Connector
from app.models import EnterpriseRecord, Permission

class MockConnector(Connector):
    """Deterministic, clearly synthetic enterprise dataset for local demonstrations."""
    name = "mock"

    def __init__(self, tenant_id: str):
        self.tenant_id = tenant_id

    async def health(self) -> dict:
        return {"name": self.name, "status": "ok", "mode": "synthetic"}

    async def fetch_records(self, cursor: str | None = None):
        if cursor:
            return [], None
        now = datetime.now(timezone.utc)
        records = []
        departments = ["Engineering", "Product", "Finance", "Human Resources", "Operations"]
        names = ["Aarav Mehta", "Diya Sharma", "Kabir Verma", "Anaya Iyer", "Vivaan Rao",
                 "Saanvi Kapoor", "Arjun Nair", "Myra Das", "Reyansh Singh", "Aadhya Joshi"]
        for i in range(1, 51):
            department = departments[(i - 1) % len(departments)]
            name = names[(i - 1) % len(names)] if i <= len(names) else f"Employee {i:03d}"
            records.append(EnterpriseRecord(
                id=f"mock:employee:{1000+i}", source="mock", source_id=str(1000+i),
                tenant_id=self.tenant_id, record_type="employee", title=name,
                text=f"{department} employee. Synthetic profile for enterprise graph demonstrations.",
                updated_at=now - timedelta(days=i % 30),
                permissions=Permission(tenant_id=self.tenant_id),
                attributes={"department":department,"manager_id":str(1000 + ((i-1)//5)*5),
                            "email":f"employee{i:03d}@example.test","synthetic":True}))

        project_names = ["Manufacturing Analytics", "Customer 360", "HR Modernisation",
                         "Cloud Migration", "AI Knowledge Assistant", "Finance Data Hub",
                         "Supply Chain Visibility", "Identity Governance", "Service Automation",
                         "Enterprise Search"]
        for i, title in enumerate(project_names, start=1):
            owner = str(1001 + ((i-1) * 5) % 50)
            project_id = f"PRJ-{i:03d}"
            records.append(EnterpriseRecord(
                id=f"mock:project:{project_id}", source="mock", source_id=project_id,
                tenant_id=self.tenant_id, record_type="project", title=title,
                text=f"{title} programme. Scope, milestones, risks and delivery decisions.",
                updated_at=now - timedelta(days=i),
                permissions=Permission(tenant_id=self.tenant_id),
                attributes={"owner_id":owner,"status":["In Progress","Planning","At Risk"][i % 3],
                            "department":departments[(i-1) % len(departments)],"synthetic":True}))

        docs = [
            ("POL-7","Engineering Access Policy","Production access requires manager approval and a recorded ticket."),
            ("POL-8","Data Classification Standard","Confidential information must only be shared with authorised groups."),
            ("RUN-3","Incident Response Runbook","Declare severity, assign an incident commander and record recovery actions."),
            ("ADR-12","Enterprise Search Architecture","Search results must preserve source provenance and source permissions."),
            ("HR-4","New Starter Guide","Managers coordinate onboarding, equipment and mandatory training."),
            ("SEC-9","Data Retention Policy","Deletion requests must propagate to primary and derived data stores."),
        ]
        for doc_id, title, body in docs:
            records.append(EnterpriseRecord(
                id=f"mock:doc:{doc_id}", source="mock", source_id=doc_id,
                tenant_id=self.tenant_id, record_type="document", title=title, text=body,
                updated_at=now - timedelta(days=3),
                permissions=Permission(tenant_id=self.tenant_id, visibility="group",
                                       allowed_group_ids=["engineering","security"]),
                attributes={"classification":"internal","synthetic":True}))

        for i in range(1, 31):
            records.append(EnterpriseRecord(
                id=f"mock:issue:ENG-{i}", source="mock", source_id=f"ENG-{i}",
                tenant_id=self.tenant_id, record_type="issue",
                title=f"{['Implement connector retry','Review graph permissions','Improve ingestion latency'][i % 3]} #{i}",
                text="Synthetic Jira issue for project delivery and reliability tracking.",
                updated_at=now - timedelta(hours=i),
                permissions=Permission(tenant_id=self.tenant_id),
                attributes={"key":f"ENG-{i}","status":["To Do","In Progress","Done"][i % 3],
                            "project_id":f"PRJ-{(i % 10)+1:03d}","synthetic":True}))
        return records, None
