import json

import pytest

from app.data_lake import s3 as s3_module
from app.data_lake.s3 import S3LakeWriter
from app.models import EnterpriseRecord, Permission
from app.streaming.events import RecordEvent


class FakeS3Client:
    def __init__(self):
        self.calls = []

    def put_object(self, **kwargs):
        self.calls.append(kwargs)


def make_event(tenant_id: str, record_id: str) -> RecordEvent:
    record = EnterpriseRecord(
        id=record_id,
        source="mock",
        source_id=record_id,
        tenant_id=tenant_id,
        record_type="document",
        title="Test record",
        permissions=Permission(tenant_id=tenant_id),
    )
    return RecordEvent.from_record(record)


def test_writer_lands_jsonl_under_tenant_partition(monkeypatch):
    client = FakeS3Client()
    monkeypatch.setattr(s3_module.boto3, "client", lambda *args, **kwargs: client)
    writer = S3LakeWriter("test-lake", "raw", "http://minio:9000")

    key = writer.write_events([make_event("tenant/a", "record-1")])

    assert key is not None
    assert key.startswith("raw/tenant_id=tenant%2Fa/year=")
    assert key.endswith(".jsonl")
    assert len(client.calls) == 1
    payload = client.calls[0]["Body"].decode("utf-8").splitlines()
    assert len(payload) == 1
    assert json.loads(payload[0])["tenant_id"] == "tenant/a"
    assert client.calls[0]["ContentType"] == "application/x-ndjson"


def test_writer_rejects_mixed_tenant_batch_before_upload(monkeypatch):
    client = FakeS3Client()
    monkeypatch.setattr(s3_module.boto3, "client", lambda *args, **kwargs: client)
    writer = S3LakeWriter("test-lake")

    with pytest.raises(ValueError, match="exactly one tenant"):
        writer.write_events(
            [make_event("tenant-a", "record-1"), make_event("tenant-b", "record-2")]
        )

    assert client.calls == []


def test_writer_returns_none_for_empty_batch(monkeypatch):
    client = FakeS3Client()
    monkeypatch.setattr(s3_module.boto3, "client", lambda *args, **kwargs: client)
    writer = S3LakeWriter("test-lake")

    assert writer.write_events([]) is None
    assert client.calls == []
