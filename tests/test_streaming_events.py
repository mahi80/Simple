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


def test_event_id_is_stable_for_replayed_record_version():
    record = make_record()
    first = RecordEvent.from_record(record)
    second = RecordEvent.from_record(record)

    assert first.event_id == second.event_id


def test_updated_record_version_gets_new_event_id():
    from datetime import UTC, datetime

    record = make_record()
    first = RecordEvent.from_record(record)
    record.updated_at = datetime.now(UTC)
    second = RecordEvent.from_record(record)

    assert first.event_id != second.event_id


def test_event_ids_differ_for_different_records():
    first = RecordEvent.from_record(make_record())
    other = make_record()
    other.id = "mock:issue:2"
    second = RecordEvent.from_record(other)

    assert first.event_id != second.event_id
