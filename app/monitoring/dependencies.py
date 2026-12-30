"""Read-only health checks for the platform's stateful dependencies."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text


class DependencyMonitor:
    def __init__(self, postgres: Any, graph: Any, search: Any):
        self.postgres = postgres
        self.graph = graph
        self.search = search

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

    async def get_status(self) -> dict[str, Any]:
        checks = {
            "postgresql": self._postgres,
            "neo4j": self._neo4j,
            "opensearch": self._opensearch,
        }
        results: dict[str, Any] = {}

        async def run(name: str, check: Any) -> None:
            try:
                results[name] = await asyncio.wait_for(check(), timeout=5)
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
