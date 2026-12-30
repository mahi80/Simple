from datetime import datetime, timezone
from sqlalchemy import DateTime, String, Text, JSON, Boolean, UniqueConstraint
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from app.models import EnterpriseRecord

class Base(DeclarativeBase):
    pass

class StoredRecord(Base):
    __tablename__ = "enterprise_records"
    __table_args__ = (UniqueConstraint("tenant_id", "source", "source_id", name="uq_record_source"),)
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
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

class PostgresStore:
    def __init__(self, database_url: str):
        self.engine = create_async_engine(database_url, pool_pre_ping=True)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    async def initialize(self):
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def upsert_records(self, records: list[EnterpriseRecord]):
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

    async def close(self):
        await self.engine.dispose()
