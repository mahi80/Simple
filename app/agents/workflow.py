from typing import TypedDict
from langgraph.graph import END, StateGraph
from app.context.service import ContextService

class AgentState(TypedDict, total=False):
    tenant_id: str
    user_id: str
    group_ids: list[str]
    question: str
    evidence: list[dict]
    answer: str

def build_agent(context: ContextService):
    async def retrieve_node(state: AgentState):
        evidence = await context.retrieve(
            state["tenant_id"], state["user_id"], state.get("group_ids", []),
            state["question"], 8
        )
        return {"evidence": evidence}

    async def answer_node(state: AgentState):
        evidence = state.get("evidence", [])
        if not evidence:
            return {"answer": "I could not find authorised enterprise context for this question."}
        # The baseline is intentionally deterministic and grounded. Configure an LLM
        # adapter in a later deployment phase; never pass unfiltered source content.
        snippets = []
        for item in evidence[:6]:
            snippets.append(f"- {item.get('title','Untitled')}: {item.get('text','')}")
        answer = "Relevant authorised enterprise context:\n" + "\n".join(snippets)
        return {"answer": answer}

    graph = StateGraph(AgentState)
    graph.add_node("retrieve", retrieve_node)
    graph.add_node("answer", answer_node)
    graph.set_entry_point("retrieve")
    graph.add_edge("retrieve", "answer")
    graph.add_edge("answer", END)
    return graph.compile()
