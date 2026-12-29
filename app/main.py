from fastapi import FastAPI, HTTPException
from app.config import settings
from app.connectors.registry import build_connectors

app = FastAPI(title="Enterprise Intelligence Platform", version="0.1.0")
connectors = build_connectors()

@app.get("/health")
async def health():
    return {"status":"ok","environment":settings.app_env,"connector_mode":settings.connector_mode}

@app.get("/connectors")
async def connector_status():
    results = []
    for connector in connectors:
        try:
            results.append(await connector.health())
        except Exception as exc:
            results.append({"name":connector.name,"status":"error","detail":str(exc)})
    return {"connectors":results}

@app.post("/connectors/{name}/sync")
async def sync_connector(name: str):
    connector = next((item for item in connectors if item.name == name), None)
    if connector is None:
        raise HTTPException(status_code=404, detail="Connector not configured")
    try:
        records, cursor = await connector.fetch_records()
        return {"connector":name,"records_fetched":len(records),"next_cursor":cursor,
                "records":[record.model_dump(mode="json") for record in records]}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Connector sync failed: {exc}") from exc
