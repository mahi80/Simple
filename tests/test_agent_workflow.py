from app.agents.workflow import build_agent

class FakeContext:
    async def retrieve(self, tenant_id, user_id, group_ids, question, limit):
        return [{"title":"Access Policy","text":"Manager approval is required."}]

async def test_agent_retrieves_and_answers_from_authorised_context():
    agent = build_agent(FakeContext())
    result = await agent.ainvoke({
        "tenant_id":"t1","user_id":"u1","group_ids":["engineering"],
        "question":"How do I get production access?"
    })
    assert "Manager approval is required" in result["answer"]
