# Enterprise Intelligence Platform

A production-oriented reference implementation for enterprise context engineering and agentic workflows, aligned to the Simpplr Magnus Architect role.

## Goals

Build a working local platform with realistic synthetic enterprise data and real connector implementations that can be enabled with credentials:
- Microsoft Graph: users, groups, SharePoint/OneDrive content
- Jira Cloud REST API: projects and issues
- Salesforce REST API: accounts, contacts and opportunities
- Workday: adapter boundary for tenant-specific Workday APIs; mock mode works without credentials

## Architecture

Connectors -> normalized records -> ingestion/outbox -> PostgreSQL -> Neo4j knowledge graph + OpenSearch retrieval -> permission-aware context service -> LangGraph agent/MCP tools -> FastAPI.

Mock mode is the default. Real connectors use environment-based credentials and never require credentials to run the demo.

## Engineering principles

- Tenant and source permissions are enforced before context reaches the model.
- Connector sync is incremental, idempotent, observable and restartable.
- Source IDs and provenance are retained through normalization, graph and retrieval.
- Deletes and permission changes propagate to derived stores.
- External actions require typed tool contracts and approval where appropriate.
- Synthetic data is clearly marked and never mixed silently with live tenant data.

## Initial delivery phases

1. Connector contracts, normalized models and realistic mock dataset.
2. Real Microsoft Graph and Jira connectors; Salesforce and Workday adapters.
3. PostgreSQL persistence, sync checkpoints and audit events.
4. Neo4j graph projection, entity resolution and permission-aware traversal.
5. OpenSearch hybrid retrieval and GraphRAG context assembly.
6. LangGraph agent, MCP tools, approvals, checkpointing and evaluation.
7. Tests, observability, Docker Compose and AWS deployment documentation.

## Local development

See `docs/DEVELOPMENT.md` as implementation lands. Start with `cp .env.example .env` and `docker compose up --build`.

## Security

Never commit credentials. Use least-privilege OAuth scopes, tenant-scoped credentials, secret stores in production, and synthetic data for demos.
