from datetime import UTC, datetime

import pytest

from app.ingestion.service import IngestionService
from app.streaming.events import RecordEvent


class FakeStore:
    def __init__(self, payload):
        self.items = [{"event_id": "event-1", "payload": payload, "topic": "records"}]
        self.published = []
        self.failures = []

    async def pending_outbox(self, limit=100):
        return self.items[:limit]

    async def mark_outbox_published(self, event_id):
        self.published.append(event_id)
        self.items = [item for item in self.items if item["event_id"] != event_id]

    async def mark_outbox_failed(self, event_id, error):
        self.failures.append((event_id, error))


class FakePublisher:
    topic = "records"

    def __init__(self, error=None):
        self.events = []
        self.error = error

    async def publish(self, event):
        if self.error:
            raise self.error
        self.events.append(event)


def payload():
    return RecordEvent(
        event_id="event-1",
        tenant_id="tenant-a",
        record_id="record-1",
        source="mock",
        source_id="source-1",
        occurred_at=datetime.now(UTC),
        record={"id": "record-1"},
    ).model_dump(mode="json")


@pytest.mark.asyncio
async def test_outbox_dispatch_marks_event_published_after_kafka_ack():
    store = FakeStore(payload())
    publisher = FakePublisher()
    service = IngestionService(store, publisher=publisher)

    count = await service._dispatch_outbox()

    assert count == 1
    assert [event.event_id for event in publisher.events] == ["event-1"]
    assert store.published == ["event-1"]
    assert store.failures == []


@pytest.mark.asyncio
async def test_outbox_dispatch_records_failure_and_keeps_event_pending():
    store = FakeStore(payload())
    publisher = FakePublisher(RuntimeError("broker unavailable"))
    service = IngestionService(store, publisher=publisher)

    with pytest.raises(RuntimeError, match="broker unavailable"):
        await service._dispatch_outbox()

    assert store.published == []
    assert store.failures == [("event-1", "broker unavailable")]
    assert len(store.items) == 1
