from app.models import EnterpriseRecord, Permission
from app.streaming.events import RecordEvent


def make_record(tenant="tenant-a"):
    return EnterpriseRecord(
        id="mock:issue:1",
        source="mock",
        source_id="1",
        tenant_id=tenant,
        record_type="issue",
        title="Example issue",
        permissions=Permission(tenant_id=tenant),
    )


def test_event_round_trip_preserves_record_and_tenant_partition():
    event = RecordEvent.from_record(make_record())
    decoded = RecordEvent.model_validate_json(event.to_message())

    assert decoded.record_id == "mock:issue:1"
    assert decoded.tenant_id == "tenant-a"
    assert decoded.partition_key() == b"tenant-a"
    assert decoded.record["title"] == "Example issue"
    assert decoded.schema_version == 1


def test_event_ids_are_unique_for_replay_tracking():
    first = RecordEvent.from_record(make_record())
    second = RecordEvent.from_record(make_record())

    assert first.event_id != second.event_id
