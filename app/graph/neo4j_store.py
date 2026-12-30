from neo4j import AsyncGraphDatabase
from app.models import EnterpriseRecord

class Neo4jStore:
    def __init__(self, uri: str, username: str, password: str):
        self.driver = AsyncGraphDatabase.driver(uri, auth=(username, password))

    async def initialize(self):
        async with self.driver.session() as session:
            await session.run("CREATE CONSTRAINT enterprise_record_id IF NOT EXISTS FOR (r:Record) REQUIRE r.id IS UNIQUE")
            await session.run("CREATE INDEX record_tenant IF NOT EXISTS FOR (r:Record) ON (r.tenant_id)")

    async def upsert_records(self, records: list[EnterpriseRecord]):
        query = """
        UNWIND $rows AS row
        MERGE (r:Record {id: row.id})
        SET r += row
        MERGE (s:Source {name: row.source, tenant_id: row.tenant_id})
        MERGE (r)-[:ORIGINATES_FROM]->(s)
        """
        rows = [{
            "id": r.id, "tenant_id": r.tenant_id, "source": r.source,
            "source_id": r.source_id, "record_type": r.record_type,
            "title": r.title, "text": r.text, "updated_at": r.updated_at.isoformat(),
            "url": r.url, "is_deleted": r.is_deleted,
            "permissions_json": r.permissions.model_dump_json(),
            "attributes_json": str(r.attributes),
        } for r in records]
        async with self.driver.session() as session:
            await session.run(query, rows=rows)

    async def close(self):
        await self.driver.close()
