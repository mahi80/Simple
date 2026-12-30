import json
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote

import boto3

from app.streaming.events import RecordEvent


class S3LakeWriter:
    """Append immutable JSONL event objects to an S3-compatible raw landing zone."""

    def __init__(self, bucket: str, prefix: str = "raw", endpoint_url: str | None = None):
        if not bucket:
            raise ValueError("S3 lake bucket is required")
        self.bucket = bucket
        self.prefix = prefix.strip("/")
        self.client = boto3.client("s3", endpoint_url=endpoint_url or None)

    def write_events(self, events: list[RecordEvent]) -> str | None:
        if not events:
            return None
        now = datetime.now(UTC)
        tenant = quote(events[0].tenant_id, safe="-_.")
        if any(event.tenant_id != events[0].tenant_id for event in events):
            raise ValueError("A lake object must contain records from exactly one tenant")
        key = (
            f"{self.prefix}/tenant_id={tenant}/year={now:%Y}/month={now:%m}/"
            f"day={now:%d}/{now:%H%M%S%f}-{events[0].event_id}.jsonl"
        )
        body = "\n".join(event.model_dump_json() for event in events) + "\n"
        self.client.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=body.encode("utf-8"),
            ContentType="application/x-ndjson",
            Metadata={"record-count": str(len(events)), "schema-version": "1"},
        )
        return key
