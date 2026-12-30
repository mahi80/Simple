# Architecture and data flow

## Ingestion

A connector returns normalized `EnterpriseRecord` pages and an opaque cursor. The ingestion service writes idempotently to PostgreSQL first, then projects to Neo4j and OpenSearch, and only then advances the connector checkpoint. Replaying a page is safe because the normalized record ID is stable.

## Permission boundary

The record carries tenant ID, visibility, allowed users and allowed groups. Retrieval must filter by tenant and ACL before returning text to an agent. The OpenSearch query implements a tenant filter and ACL disjunction; the Python `can_access` function is the fail-closed reference policy for unit tests and any secondary retrieval path. Production connector adapters must populate source ACLs; default tenant-wide visibility is only appropriate for explicitly public-within-tenant content.

## Graph projection

Neo4j stores source records and provenance links. Entity-specific labels and relationships should be added through deterministic domain projectors as connector schemas become available. The initial projection intentionally avoids guessing entity identity across sources.

## Recovery and consistency

PostgreSQL is the system of record for normalized records and sync checkpoints. Graph and search are derived projections. A failure after PostgreSQL commit but before projection is recovered by replaying the connector page; a production implementation should add an outbox table and background projector to avoid relying on connector replay alone.
