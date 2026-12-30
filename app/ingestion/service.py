import asyncio

from app.connectors.base import Connector
from app.data_lake.s3 import S3LakeWriter
from app.storage.postgres import PostgresStore
from app.streaming.events import RecordEvent
from app.streaming.kafka import KafkaPublisher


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

    async def sync(self, connector: Connector, tenant_id: str, page_limit: int = 20):
        cursor = await self.store.get_checkpoint(connector.name, tenant_id)
        total = 0
        pages = 0
        while pages < page_limit:
            records, next_cursor = await connector.fetch_records(cursor)
            if records:
                await self.store.upsert_records(records)
                if self.graph:
                    await self.graph.upsert_records(records)
                if self.search:
                    await self.search.upsert_records(records)
                events = [RecordEvent.from_record(record) for record in records]
                if self.publisher:
                    for event in events:
                        await self.publisher.publish(event)
                if self.lake:
                    await asyncio.to_thread(self.lake.write_events, events)
            total += len(records)
            pages += 1
            # Checkpoint only after all configured sinks succeed. Stable event IDs make retries deduplicable.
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
            "s3_landed": self.lake is not None,
        }
