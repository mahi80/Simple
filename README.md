# Enterprise Intelligence Platform

A production-oriented reference implementation for enterprise context engineering and agentic workflows, aligned to the Simpplr Magnus Architect role.

## Current capabilities

- Connector contract with mock data and live API adapters for Microsoft Graph, Jira Cloud, Salesforce and a tenant-configured Workday endpoint.
- Normalized enterprise records with source provenance and tenant/user/group ACL metadata.
- PostgreSQL persistence and durable connector cursors.
- Neo4j provenance graph projection.
- OpenSearch indexing and tenant/ACL-filtered hybrid text retrieval.
- FastAPI endpoints for connector health, ingestion and context search.
- Docker Compose environment for PostgreSQL, Neo4j and OpenSearch.

## Quick start

```bash
cp .env.example .env
docker compose up --build
```

Then open http://localhost:8000/docs. Trigger `POST /connectors/mock/sync` and search with `POST /context/search`.

## Live connectors

Set `CONNECTOR_MODE=live` and populate the credentials for the sources you want to enable. Incomplete integrations are skipped rather than preventing startup. Workday endpoints and response mapping are tenant-specific. Use least-privilege credentials and never commit secrets.

## Important scope

This is an evolving reference implementation, not a certified production service. OAuth token acquisition/refresh, source-native ACL synchronization, delta subscriptions, durable outbox projection, retries, audit-grade identity, and production secret management remain explicit hardening tasks. Do not expose the local Docker services to the public internet.
