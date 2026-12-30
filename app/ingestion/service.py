import asyncio
import logging

from app.connectors.base import Connector
from app.data_lake.s3 import S3LakeWriter
from app.storage.postgres import PostgresStore
from app.streaming.events import RecordEvent
from app.streaming.kafka import KafkaPublisher

logger = logging.getLogger(__name__)


class IngestionService:
    def __init__(
        self,
        store: PostgresStore,
        graph=None,
        search=None,
        publisher: KafkaPublisher | None = None,
        lake: S3LakeWriter | None = None,
    ):
        self.store = store
        self.graph = graph
        self.search = search
        self.publisher = publisher
        self.lake = lake

    async def _dispatch_outbox(self, limit: int = 100) -> int:
        if self.publisher is None:
            return 0
        published = 0
        while True:
            pending = await self.store.claim_outbox(limit=limit)
            for item in pending:
                event = RecordEvent.model_validate(item["payload"])
                try:
                    await self.publisher.publish(event)
                except Exception as exc:
                    await self.store.mark_outbox_failed(item["event_id"], str(exc))
                    raise
                await self.store.mark_outbox_published(item["event_id"])
                published += 1
            if len(pending) < limit:
                return published

    async def run_outbox_worker(self, poll_interval: float = 5.0):
        """Continuously retry durable events, including after the originating sync has ended."""
        if self.publisher is None:
            return
        while True:
            try:
                await self._dispatch_outbox()
            except Exception:  # noqa: BLE001 - keep the worker alive after transient broker/database errors
                logger.exception("Outbox dispatch failed; pending events will be retried")
            await asyncio.sleep(poll_interval)

    async def sync(self, connector: Connector, tenant_id: str, page_limit: int = 20):
        kafka_published = await self._dispatch_outbox()
        cursor = await self.store.get_checkpoint(connector.name, tenant_id)
        total = 0
        pages = 0
        while pages < page_limit:
            records, next_cursor = await connector.fetch_records(cursor)
            if records:
                events = [RecordEvent.from_record(record) for record in records]
                # Record state and Kafka publication intent are committed atomically.
                await self.store.upsert_records(
                    records,
                    outbox_events=events if self.publisher else None,
                    topic=self.publisher.topic if self.publisher else "enterprise.records.v1",
                )
                kafka_published += await self._dispatch_outbox()
                if self.graph:
                    await self.graph.upsert_records(records)
                if self.search:
                    await self.search.upsert_records(records)
                if self.lake:
                    await asyncio.to_thread(self.lake.write_events, events)
            total += len(records)
            pages += 1
            # Advance only after the database, outbox/Kafka, graph, search and S3 sinks succeed.
            await self.store.save_checkpoint(connector.name, tenant_id, next_cursor)
            if not next_cursor:
                break
            cursor = next_cursor
        return {
            "connector": connector.name,
            "records_upserted": total,
            "pages": pages,
            "next_cursor": cursor,
            "kafka_published": self.publisher is not None,
            "kafka_events_published": kafka_published,
            "s3_landed": self.lake is not None,
        }
