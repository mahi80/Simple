# Development

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
uvicorn app.main:app --reload
```

Open `/docs` for the FastAPI interface. The default `CONNECTOR_MODE=mock` requires no external credentials.

## Enable live connectors

Set `CONNECTOR_MODE=live` and configure credentials in `.env`. Use dedicated least-privilege service principals and API tokens. Do not commit secrets.

- Microsoft Graph: bearer token with only the required directory and content scopes.
- Jira: Jira Cloud base URL, service account email and API token.
- Salesforce: instance URL and OAuth access token from an approved Connected App flow.
- Workday: tenant-approved REST resource URL and OAuth token. Resource paths and payload mappings are tenant-specific.

## Important implementation notes

This first connector slice establishes API access and normalization. Production hardening still required before enterprise use: OAuth token acquisition/refresh, host allowlisting for pagination URLs, durable sync checkpoints, retry/backoff with jitter, rate-limit handling, delta queries/webhooks, ACL ingestion, deletion tombstones, persistence, and tenant-specific Workday mapping.
