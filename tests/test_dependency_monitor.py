from unittest.mock import Mock

import pytest

from app.monitoring import dependencies


class FakeConsumer:
    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.started = False
        self.stopped = False

    async def start(self):
        self.started = True

    def partitions_for_topic(self, topic):
        assert topic == "enterprise.records.v1"
        return {0, 1, 2}

    async def stop(self):
        self.stopped = True


@pytest.mark.asyncio
async def test_kafka_probe_reports_topic_metadata(monkeypatch):
    monkeypatch.setattr(dependencies, "AIOKafkaConsumer", FakeConsumer)
    monitor = dependencies.DependencyMonitor(
        postgres=None,
        graph=None,
        search=None,
        lake=None,
        kafka_bootstrap_servers="redpanda:9092",
        kafka_topic="enterprise.records.v1",
    )

    result = await monitor._kafka()

    assert result == {
        "status": "healthy",
        "detail": "Broker reachable; 3 topic partition(s)",
    }


@pytest.mark.asyncio
async def test_object_storage_probe_checks_bucket_without_listing_objects():
    lake = Mock()
    lake.bucket = "enterprise-lake"
    monitor = dependencies.DependencyMonitor(
        postgres=None,
        graph=None,
        search=None,
        lake=lake,
        kafka_bootstrap_servers="redpanda:9092",
        kafka_topic="enterprise.records.v1",
    )

    result = await monitor._object_storage()

    assert result["status"] == "healthy"
    lake.client.head_bucket.assert_called_once_with(Bucket="enterprise-lake")
    lake.client.list_objects_v2.assert_not_called()


@pytest.mark.asyncio
async def test_dependency_failures_are_isolated():
    class PartialFailureMonitor(dependencies.DependencyMonitor):
        async def _postgres(self):
            return {"status": "healthy", "detail": "ok"}

        async def _neo4j(self):
            raise RuntimeError("graph unavailable")

        async def _opensearch(self):
            return {"status": "healthy", "detail": "ok"}

        async def _kafka(self):
            return {"status": "healthy", "detail": "ok"}

        async def _object_storage(self):
            return {"status": "healthy", "detail": "ok"}

    monitor = PartialFailureMonitor(None, None, None, None, "", "")

    result = await monitor.get_status()

    assert result["dependencies"]["postgresql"]["status"] == "healthy"
    assert result["dependencies"]["neo4j"]["status"] == "unhealthy"
    assert "graph unavailable" in result["dependencies"]["neo4j"]["detail"]
    assert result["dependencies"]["kafka"]["status"] == "healthy"
    assert result["dependencies"]["object_storage"]["status"] == "healthy"
