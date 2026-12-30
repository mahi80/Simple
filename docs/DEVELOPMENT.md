# Development

## Docker Compose (recommended)

```bash
cp .env.example .env
docker compose up --build
```

Open `http://localhost:8000/docs`. The local stack includes PostgreSQL, Neo4j and OpenSearch.

## Seed and query the synthetic enterprise

1. Call `POST /connectors/mock/sync`.
2. Call `POST /context/search` with tenant `demo-tenant`, a user ID and group IDs `engineering` and `security`.
3. Call `POST /agent/ask` with the same request to run the LangGraph retrieval-and-answer workflow.

The synthetic connector creates employee, project, document and issue records. Synthetic records are marked in their attributes.

## Live connectors

Set `CONNECTOR_MODE=live` and configure the credentials for the sources you want to enable. Incomplete integrations are skipped rather than preventing startup.

- Microsoft Graph: bearer token with only the required directory and content scopes.
- Jira: Jira Cloud base URL, service account email and API token.
- Salesforce: instance URL and OAuth access token from an approved Connected App flow.
- Workday: tenant-approved REST resource URL and OAuth token. Resource paths and payload mappings are tenant-specific.

## Host-based development

If running Uvicorn outside Docker, change database and service hostnames in `.env` to `localhost`, then install `pip install -e ".[dev]"`.

## Security notes

The Docker Compose credentials and disabled OpenSearch security are for local development only. Never expose these ports publicly. Production requires managed secrets, TLS, strong service credentials, source-native ACL extraction, OAuth refresh, rate-limit-aware retry, outbox-based projection and audit-grade identity.
