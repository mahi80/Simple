import asyncio
from opensearchpy import OpenSearch, helpers
from app.models import EnterpriseRecord

class OpenSearchStore:
    def __init__(self, host: str, port: int, username: str = "", password: str = "", index: str = "enterprise-context"):
        auth = (username, password) if username else None
        self.client = OpenSearch(hosts=[{"host": host, "port": port}], http_auth=auth,
                                 use_ssl=False, verify_certs=False, timeout=20)
        self.index = index

    async def initialize(self):
        def create():
            if not self.client.indices.exists(index=self.index):
                self.client.indices.create(index=self.index, body={
                    "mappings":{"properties":{
                        "tenant_id":{"type":"keyword"}, "source":{"type":"keyword"},
                        "record_type":{"type":"keyword"}, "title":{"type":"text"},
                        "text":{"type":"text"}, "is_deleted":{"type":"boolean"},
                        "allowed_user_ids":{"type":"keyword"}, "allowed_group_ids":{"type":"keyword"},
                        "visibility":{"type":"keyword"}
                    }}
                })
        await asyncio.to_thread(create)

    async def upsert_records(self, records: list[EnterpriseRecord]):
        actions = []
        for r in records:
            actions.append({"_op_type":"index","_index":self.index,"_id":r.id,"_source":{
                "tenant_id":r.tenant_id,"source":r.source,"source_id":r.source_id,
                "record_type":r.record_type,"title":r.title,"text":r.text,"url":r.url,
                "updated_at":r.updated_at.isoformat(),"is_deleted":r.is_deleted,
                "visibility":r.permissions.visibility,
                "allowed_user_ids":r.permissions.allowed_user_ids,
                "allowed_group_ids":r.permissions.allowed_group_ids,
            }})
        await asyncio.to_thread(helpers.bulk, self.client, actions)

    async def search(self, tenant_id: str, user_id: str, group_ids: list[str], query: str, limit: int = 10):
        acl = [{"term":{"visibility":"tenant"}},
               {"term":{"allowed_user_ids":user_id}}]
        if group_ids:
            acl.append({"terms":{"allowed_group_ids":group_ids}})
        body = {"size":limit,"query":{"bool":{
            "must":[{"multi_match":{"query":query,"fields":["title^3","text"]}}],
            "filter":[{"term":{"tenant_id":tenant_id}},{"term":{"is_deleted":False}}],
            "should":acl,"minimum_should_match":1
        }}}
        result = await asyncio.to_thread(self.client.search, index=self.index, body=body)
        return [hit["_source"] | {"id":hit["_id"],"score":hit.get("_score")} for hit in result["hits"]["hits"]]
