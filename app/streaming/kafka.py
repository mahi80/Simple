import asyncio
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
    dead_letter_topic: str | None = None,
    max_attempts: int = 3,
):
    """Consume at-least-once; commit after success or durable DLQ publication."""
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least one")
    consumer = AIOKafkaConsumer(
        topic,
        bootstrap_servers=bootstrap_servers,
        group_id=group_id,
        enable_auto_commit=False,
        auto_offset_reset="earliest",
    )
    dlq = (
        AIOKafkaProducer(bootstrap_servers=bootstrap_servers, acks="all")
        if dead_letter_topic
        else None
    )
    await consumer.start()
    if dlq:
        await dlq.start()
    try:
        async for message in consumer:
            payload = json.loads(message.value)
            event = RecordEvent.model_validate(payload)
            last_error = None
            for attempt in range(max_attempts):
                try:
                    await handler(event)
                    last_error = None
                    break
                except Exception as exc:  # noqa: BLE001 - retry arbitrary downstream handler failures
                    last_error = exc
                    if attempt + 1 < max_attempts:
                        await asyncio.sleep(min(2**attempt, 10))
            if last_error is not None:
                if dlq is None:
                    raise last_error
                await dlq.send_and_wait(
                    dead_letter_topic,
                    value=message.value,
                    key=message.key,
                    headers=[("failure", str(last_error).encode("utf-8")[:1000])],
                )
            await consumer.commit()
    finally:
        if dlq:
            await dlq.stop()
        await consumer.stop()
