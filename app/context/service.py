from app.retrieval.opensearch_store import OpenSearchStore

class ContextService:
    def __init__(self, search: OpenSearchStore):
        self.search = search

    async def retrieve(self, tenant_id: str, user_id: str, group_ids: list[str], question: str, limit: int = 8):
        # ACL filters execute inside OpenSearch; only authorised source text is returned.
        return await self.search.search(tenant_id, user_id, group_ids, question, limit)
