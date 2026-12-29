from datetime import datetime, timezone
from typing import Any, Literal
from pydantic import BaseModel, Field

Source = Literal["mock", "microsoft_graph", "jira", "salesforce", "workday"]

class Permission(BaseModel):
    tenant_id: str
    visibility: Literal["tenant", "group", "user"] = "tenant"
    allowed_group_ids: list[str] = Field(default_factory=list)
    allowed_user_ids: list[str] = Field(default_factory=list)

class EnterpriseRecord(BaseModel):
    id: str
    source: Source
    source_id: str
    tenant_id: str
    record_type: str
    title: str
    text: str = ""
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    url: str | None = None
    permissions: Permission
    attributes: dict[str, Any] = Field(default_factory=dict)
    is_deleted: bool = False
