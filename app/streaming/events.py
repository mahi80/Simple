from datetime import UTC, datetime
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from pydantic import BaseModel, Field

from app.models import EnterpriseRecord


class RecordEvent(BaseModel):
    """Versioned, replayable event envelope for normalized enterprise records."""

    event_id: str = ""
    event_type: str = "enterprise.record.upserted"
    schema_version: int = 1
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    tenant_id: str
    record_id: str
    source: str
    source_id: str
    record: dict[str, Any]

    @classmethod
    def from_record(cls, record: EnterpriseRecord) -> "RecordEvent":
        event_id = str(
            uuid5(
                NAMESPACE_URL,
                f"{record.id}:{record.updated_at.isoformat()}:{record.is_deleted}",
            )
        )
        return cls(
            event_id=event_id,
            tenant_id=record.tenant_id,
            record_id=record.id,
            source=record.source,
            source_id=record.source_id,
            record=record.model_dump(mode="json"),
        )

    def partition_key(self) -> bytes:
        # Tenant affinity keeps events for a tenant ordered within a Kafka partition.
        return self.tenant_id.encode("utf-8")

    def to_message(self) -> bytes:
        return self.model_dump_json().encode("utf-8")
