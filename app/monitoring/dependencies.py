"""Read-only health checks for the platform's stateful dependencies."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from aiokafka import AIOKafkaConsumer
from sqlalchemy import text


class DependencyMonitor:
    def __init__(
        self,
        postgres: Any,
        graph: Any,
        search: Any,
        lake: Any,
        kafka_bootstrap_servers: str,
        kafka_topic: str,
    ):
        self.postgres = postgres
        self.graph = graph
        self.search = search
        self.lake = lake
        self.kafka_bootstrap_servers = kafka_bootstrap_servers
        self.kafka_topic = kafka_topic

    async def _postgres(self) -> dict[str, Any]:
        async with self.postgres.engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        return {"status": "healthy", "detail": "SQL query succeeded"}

    async def _neo4j(self) -> dict[str, Any]:
        async with self.graph.driver.session() as session:
            result = await session.run("RETURN 1 AS health")
            await result.consume()
        return {"status": "healthy", "detail": "Cypher query succeeded"}

    async def _opensearch(self) -> dict[str, Any]:
        response = await asyncio.to_thread(
            self.search.client.cluster.health, request_timeout=3
        )
        cluster_status = str(response.get("status", "unknown")).lower()
        healthy = cluster_status in {"green", "yellow"}
        return {
            "status": "healthy" if healthy else "unhealthy",
            "detail": f"Cluster status: {cluster_status}",
        }

    async def _kafka(self) -> dict[str, Any]:
        consumer = AIOKafkaConsumer(
            bootstrap_servers=self.kafka_bootstrap_servers,
            request_timeout_ms=3000,
            metadata_max_age_ms=3000,
        )
        started = False
        try:
            await consumer.start()
            started = True
            partitions = consumer.partitions_for_topic(self.kafka_topic)
            if not partitions:
                return {
                    "status": "unhealthy",
                    "detail": f"Topic metadata unavailable: {self.kafka_topic}",
                }
            return {
                "status": "healthy",
                "detail": f"Broker reachable; {len(partitions)} topic partition(s)",
            }
        finally:
            if started:
                await consumer.stop()

    async def _object_storage(self) -> dict[str, Any]:
        await asyncio.to_thread(
            self.lake.client.head_bucket, Bucket=self.lake.bucket
        )
        return {
            "status": "healthy",
            "detail": f"S3-compatible bucket reachable: {self.lake.bucket}",
        }

    async def get_status(self) -> dict[str, Any]:
        checks = {
            "postgresql": self._postgres,
            "neo4j": self._neo4j,
            "opensearch": self._opensearch,
            "kafka": self._kafka,
            "object_storage": self._object_storage,
        }
        results: dict[str, Any] = {}

        async def run(name: str, check: Any) -> None:
            try:
                results[name] = await asyncio.wait_for(check(), timeout=6)
            except Exception as exc:  # noqa: BLE001 - report each dependency independently
                results[name] = {
                    "status": "unhealthy",
                    "detail": f"{type(exc).__name__}: {exc}",
                }

        await asyncio.gather(*(run(name, check) for name, check in checks.items()))
        return {
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "dependencies": results,
        }
