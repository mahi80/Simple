from app.connectors.base import Connector
from app.storage.postgres import PostgresStore

class IngestionService:
    def __init__(self, store: PostgresStore, graph=None, search=None):
        self.store, self.graph, self.search = store, graph, search

    async def sync(self, connector: Connector, tenant_id: str, page_limit: int = 20):
        cursor = await self.store.get_checkpoint(connector.name, tenant_id)
        total = 0
        pages = 0
        while pages < page_limit:
            records, next_cursor = await connector.fetch_records(cursor)
            if records:
                await self.store.upsert_records(records)
                if self.graph:
                    await self.graph.upsert_records(records)
                if self.search:
                    await self.search.upsert_records(records)
            total += len(records)
            pages += 1
            # Save only after all configured sinks succeed: replay is safe because writes are upserts.
            await self.store.save_checkpoint(connector.name, tenant_id, next_cursor)
            if not next_cursor:
                break
            cursor = next_cursor
        return {"connector":connector.name,"records_upserted":total,"pages":pages,
                "next_cursor":cursor}
