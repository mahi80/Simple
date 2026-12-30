import json
from collections.abc import Awaitable, Callable

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer

from app.streaming.events import RecordEvent


class KafkaPublisher:
    def __init__(self, bootstrap_servers: str, topic: str):
        self.bootstrap_servers = bootstrap_servers
        self.topic = topic
        self._producer: AIOKafkaProducer | None = None

    async def start(self):
        self._producer = AIOKafkaProducer(
            bootstrap_servers=self.bootstrap_servers,
            enable_idempotence=True,
            acks="all",
            value_serializer=lambda value: value,
        )
        await self._producer.start()

    async def publish(self, event: RecordEvent):
        if self._producer is None:
            raise RuntimeError("Kafka publisher has not been started")
        await self._producer.send_and_wait(
            self.topic, event.to_message(), key=event.partition_key()
        )

    async def close(self):
        if self._producer is not None:
            await self._producer.stop()
            self._producer = None


async def consume_events(
    bootstrap_servers: str,
    topic: str,
    group_id: str,
    handler: Callable[[RecordEvent], Awaitable[None]],
):
    """Run an at-least-once consumer; handlers must be idempotent by event_id/record_id."""
    consumer = AIOKafkaConsumer(
        topic,
        bootstrap_servers=bootstrap_servers,
        group_id=group_id,
        enable_auto_commit=False,
        auto_offset_reset="earliest",
    )
    await consumer.start()
    try:
        async for message in consumer:
            payload = json.loads(message.value)
            event = RecordEvent.model_validate(payload)
            await handler(event)
            await consumer.commit()
    finally:
        await consumer.stop()
