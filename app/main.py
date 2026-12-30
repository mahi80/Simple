import asyncio
from contextlib import asynccontextmanager
import secrets

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from app.agents.workflow import build_agent
from app.config import settings
from app.connectors.registry import build_connectors
from app.context.service import ContextService
from app.data_lake.s3 import S3LakeWriter
from app.graph.neo4j_store import Neo4jStore
from app.ingestion.service import IngestionService
from app.monitoring.aws_glue import GlueJobMonitor
from app.monitoring.dependencies import DependencyMonitor
from app.retrieval.opensearch_store import OpenSearchStore
from app.storage.postgres import PostgresStore
from app.streaming.kafka import KafkaPublisher

connectors = build_connectors()
postgres = PostgresStore(settings.database_url)
graph = Neo4jStore(settings.neo4j_uri, settings.neo4j_user, settings.neo4j_password)
search = OpenSearchStore(
    settings.opensearch_host,
    settings.opensearch_port,
    settings.opensearch_user,
    settings.opensearch_password,
)
publisher = KafkaPublisher(settings.kafka_bootstrap_servers, settings.kafka_topic_records)
lake = S3LakeWriter(settings.s3_bucket, settings.s3_prefix_raw, settings.s3_endpoint_url)
ingestion = IngestionService(postgres, graph, search, publisher, lake)
context = ContextService(search)
agent = build_agent(context)
glue_monitor = GlueJobMonitor(
    settings.aws_region,
    {"silver": settings.glue_silver_job_name, "gold": settings.glue_gold_job_name},
)
dependency_monitor = DependencyMonitor(
    postgres,
    graph,
    search,
    lake,
    settings.kafka_bootstrap_servers,
    settings.kafka_topic_records,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await postgres.initialize()
    await graph.initialize()
    await search.initialize()
    await publisher.start()
    outbox_task = asyncio.create_task(ingestion.run_outbox_worker())
    try:
        yield
    finally:
        outbox_task.cancel()
        try:
            await outbox_task
        except asyncio.CancelledError:
            pass
        try:
            await publisher.close()
        finally:
            await postgres.close()
            await graph.close()


app = FastAPI(title="Enterprise Intelligence Platform", version="0.2.1", lifespan=lifespan)


class ContextRequest(BaseModel):
    tenant_id: str = settings.tenant_id
    user_id: str
    group_ids: list[str] = Field(default_factory=list)
    question: str
    limit: int = Field(default=8, ge=1, le=25)



async def require_ops_token(x_ops_token: str | None = Header(default=None)):
    if not settings.ops_api_token:
        raise HTTPException(status_code=503, detail="Operations dashboard token is not configured")
    if not x_ops_token or not secrets.compare_digest(x_ops_token, settings.ops_api_token):
        raise HTTPException(status_code=401, detail="Invalid operations token")


@app.get("/ops/overview", dependencies=[Depends(require_ops_token)])
async def ops_overview():
    return await postgres.get_ops_overview(settings.tenant_id)


@app.get("/ops/connectors", dependencies=[Depends(require_ops_token)])
async def ops_connectors():
    results = []
    for connector in connectors:
        try:
            results.append(await connector.health())
        except Exception as exc:  # noqa: BLE001 - isolate connector health failures
            results.append({"name": connector.name, "status": "error", "detail": str(exc)})
    return {"connectors": results}



@app.get("/ops/glue", dependencies=[Depends(require_ops_token)])
async def ops_glue():
    return await glue_monitor.get_status()


@app.get("/ops/dependencies", dependencies=[Depends(require_ops_token)])
async def ops_dependencies():
    return await dependency_monitor.get_status()


@app.get("/health")
async def health():
    return {"status": "ok", "environment": settings.app_env, "connector_mode": settings.connector_mode}


@app.get("/connectors")
async def connector_status():
    results = []
    for connector in connectors:
        try:
            results.append(await connector.health())
        except Exception as exc:  # noqa: BLE001 - isolate connector health failures per adapter
            results.append({"name": connector.name, "status": "error", "detail": str(exc)})
    return {"connectors": results}


@app.post("/connectors/{name}/sync")
async def sync_connector(name: str):
    connector = next((item for item in connectors if item.name == name), None)
    if connector is None:
        raise HTTPException(status_code=404, detail="Connector not configured")
    try:
        return await ingestion.sync(connector, settings.tenant_id)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Connector sync failed: {exc}") from exc


@app.post("/context/search")
async def search_context(request: ContextRequest):
    try:
        hits = await context.retrieve(
            request.tenant_id, request.user_id, request.group_ids, request.question, request.limit
        )
        return {"results": hits, "count": len(hits)}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Context retrieval failed: {exc}") from exc


@app.post("/agent/ask")
async def ask_agent(request: ContextRequest):
    try:
        result = await agent.ainvoke(
            {
                "tenant_id": request.tenant_id,
                "user_id": request.user_id,
                "group_ids": request.group_ids,
                "question": request.question,
            }
        )
        return {
            "answer": result.get("answer", ""),
            "evidence": result.get("evidence", []),
            "mode": result.get("mode", "unknown"),
        }
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Agent execution failed: {exc}") from exc
