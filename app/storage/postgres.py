from datetime import datetime, timedelta, timezone

from sqlalchemy import Boolean, DateTime, Integer, JSON, String, Text, UniqueConstraint, and_, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.models import EnterpriseRecord
from app.streaming.events import RecordEvent


class Base(DeclarativeBase):
    pass


class StoredRecord(Base):
    __tablename__ = "enterprise_records"
    __table_args__ = (
        UniqueConstraint("tenant_id", "source", "source_id", name="uq_record_source"),
    )
    id: Mapped[str] = mapped_column(String(512), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(200), index=True)
    source: Mapped[str] = mapped_column(String(80), index=True)
    source_id: Mapped[str] = mapped_column(String(512))
    record_type: Mapped[str] = mapped_column(String(100), index=True)
    title: Mapped[str] = mapped_column(String(1000))
    text: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    url: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    permissions: Mapped[dict] = mapped_column(JSON)
    attributes: Mapped[dict] = mapped_column(JSON)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)


class SyncCheckpoint(Base):
    __tablename__ = "sync_checkpoints"
    connector: Mapped[str] = mapped_column(String(100), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(200), primary_key=True)
    cursor: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class OutboxEvent(Base):
    __tablename__ = "outbox_events"
    event_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(200), index=True)
    topic: Mapped[str] = mapped_column(String(249))
    payload: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)


class PostgresStore:
    def __init__(self, database_url: str):
        self.engine = create_async_engine(database_url, pool_pre_ping=True)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    async def initialize(self):
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def upsert_records(
        self, records: list[EnterpriseRecord], outbox_events: list[RecordEvent] | None = None,
        topic: str = "enterprise.records.v1",
    ):
        async with self.sessions() as session:
            for record in records:
                row = await session.get(StoredRecord, record.id)
                values = record.model_dump(mode="python")
                values["permissions"] = record.permissions.model_dump()
                if row is None:
                    session.add(StoredRecord(**values))
                else:
                    for key, value in values.items():
                        setattr(row, key, value)

            # Persist source changes and event intent in one PostgreSQL transaction.
            # The event_id primary key makes replays idempotent.
            for event in outbox_events or []:
                payload = event.model_dump(mode="json")
                statement = (
                    pg_insert(OutboxEvent)
                    .values(
                        event_id=event.event_id,
                        tenant_id=event.tenant_id,
                        topic=topic,
                        payload=payload,
                        status="pending",
                        attempts=0,
                    )
                    .on_conflict_do_nothing(index_elements=["event_id"])
                )
                await session.execute(statement)
            await session.commit()

    async def claim_outbox(self, limit: int = 20, lease_seconds: int = 300) -> list[dict]:
        now = datetime.now(timezone.utc)
        async with self.sessions() as session:
            result = await session.execute(
                select(OutboxEvent)
                .where(
                    or_(
                        OutboxEvent.status == "pending",
                        and_(
                            OutboxEvent.status == "processing",
                            OutboxEvent.locked_until < now,
                        ),
                    )
                )
                .order_by(OutboxEvent.created_at, OutboxEvent.event_id)
                .limit(limit)
                .with_for_update(skip_locked=True)
            )
            rows = result.scalars().all()
            for row in rows:
                row.status = "processing"
                row.locked_until = now + timedelta(seconds=lease_seconds)
            await session.commit()
            return [
                {
                    "event_id": row.event_id,
                    "topic": row.topic,
                    "payload": row.payload,
                    "tenant_id": row.tenant_id,
                }
                for row in rows
            ]

    async def mark_outbox_published(self, event_id: str):
        async with self.sessions() as session:
            row = await session.get(OutboxEvent, event_id)
            if row is not None:
                row.status = "published"
                row.published_at = datetime.now(timezone.utc)
                row.last_error = None
                row.locked_until = None
                await session.commit()

    async def mark_outbox_failed(self, event_id: str, error: str):
        async with self.sessions() as session:
            row = await session.get(OutboxEvent, event_id)
            if row is not None:
                row.attempts += 1
                row.status = "pending"
                row.locked_until = None
                row.last_error = error[:4000]
                await session.commit()

    async def get_checkpoint(self, connector: str, tenant_id: str) -> str | None:
        async with self.sessions() as session:
            row = await session.get(SyncCheckpoint, (connector, tenant_id))
            return row.cursor if row else None

    async def save_checkpoint(self, connector: str, tenant_id: str, cursor: str | None):
        async with self.sessions() as session:
            row = await session.get(SyncCheckpoint, (connector, tenant_id))
            if row is None:
                session.add(SyncCheckpoint(connector=connector, tenant_id=tenant_id, cursor=cursor))
            else:
                row.cursor = cursor
                row.updated_at = datetime.now(timezone.utc)
            await session.commit()


    async def get_ops_overview(self, tenant_id: str) -> dict:
        """Return tenant-scoped operational counters for the read-only dashboard."""
        async with self.sessions() as session:
            records = await session.scalar(
                select(func.count()).select_from(StoredRecord).where(
                    StoredRecord.tenant_id == tenant_id
                )
            )
            outbox_rows = await session.execute(
                select(OutboxEvent.status, func.count())
                .where(OutboxEvent.tenant_id == tenant_id)
                .group_by(OutboxEvent.status)
            )
            outbox = {status: count for status, count in outbox_rows.all()}
            attempts = await session.scalar(
                select(func.coalesce(func.sum(OutboxEvent.attempts), 0)).where(
                    OutboxEvent.tenant_id == tenant_id
                )
            )
            errors = await session.execute(
                select(
                    OutboxEvent.event_id, OutboxEvent.topic, OutboxEvent.attempts,
                    OutboxEvent.last_error, OutboxEvent.created_at,
                )
                .where(
                    OutboxEvent.tenant_id == tenant_id,
                    OutboxEvent.last_error.is_not(None),
                )
                .order_by(OutboxEvent.created_at.desc())
                .limit(10)
            )
            checkpoints = await session.execute(
                select(SyncCheckpoint.connector, SyncCheckpoint.updated_at)
                .where(SyncCheckpoint.tenant_id == tenant_id)
                .order_by(SyncCheckpoint.updated_at.desc())
            )
            return {
                "tenant_id": tenant_id,
                "records_total": int(records or 0),
                "outbox": {
                    "pending": int(outbox.get("pending", 0)),
                    "processing": int(outbox.get("processing", 0)),
                    "published": int(outbox.get("published", 0)),
                    "total_attempts": int(attempts or 0),
                },
                "recent_errors": [
                    {
                        "event_id": row.event_id,
                        "topic": row.topic,
                        "attempts": row.attempts,
                        "message": row.last_error,
                        "created_at": row.created_at.isoformat() if row.created_at else None,
                    }
                    for row in errors.all()
                ],
                "checkpoints": [
                    {
                        "connector": row.connector,
                        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
                    }
                    for row in checkpoints.all()
                ],
            }

    async def close(self):
        await self.engine.dispose()
