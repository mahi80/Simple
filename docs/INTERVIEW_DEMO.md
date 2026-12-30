# Interview demonstration: Enterprise Intelligence Agent

## Business story

A project lead asks: "Who owns Manufacturing Analytics, what is its status, and which access policy applies to production?"

The demonstration ingests synthetic employee, project, issue and policy records through the same connector contract used by live API adapters. PostgreSQL persists normalized source records and sync checkpoints. Neo4j stores record provenance. OpenSearch indexes content with tenant and group ACL metadata. The context API applies tenant and ACL filters before returning evidence. The LangGraph workflow retrieves that authorised evidence and produces a deterministic grounded response.

## Demo commands

1. Start services: `docker compose up --build`.
2. Open `http://localhost:8000/docs`.
3. Run `POST /connectors/mock/sync`.
4. Run `POST /context/search` with:
   ```json
   {
     "tenant_id": "demo-tenant",
     "user_id": "employee1001",
     "group_ids": ["engineering", "security"],
     "question": "Manufacturing Analytics production access policy"
   }
   ```
5. Run `POST /agent/ask` with the same request body.

## What to explain in the interview

- Stable source IDs make connector retries idempotent.
- Sync cursors advance only after configured projections succeed.
- PostgreSQL is the normalized system of record; graph and search are derived projections.
- ACL filtering is applied inside retrieval, before text enters agent state.
- The graph projection retains source provenance; entity-specific relationship modelling is the next graph milestone.
- The baseline agent is deterministic and grounded, not presented as a production LLM. Add model-backed generation only after evaluation and guardrails are in place.

## Known gaps to disclose

The current demo does not yet implement source-native ACL extraction for every connector, an outbox projector, graph entity resolution, vector embeddings, OAuth refresh, Workday tenant schema discovery, or a model-backed agent. These are explicit next milestones, not claimed capabilities.
