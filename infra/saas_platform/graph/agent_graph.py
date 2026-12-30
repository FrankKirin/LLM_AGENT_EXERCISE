from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel

from infra.llm_client import get_llm
from infra.saas_platform.models.tenant import TenantAgentConfig


class AgentState(BaseModel):
    user_query: str
    answer: str
    prompt_tokens: int
    completion_tokens: int

def build_agent_with_tenant_config(tenant_cfg: TenantAgentConfig):
    llm = get_llm(model=tenant_cfg.model_name, temperature=tenant_cfg.temperature)
    async def agent_node(state: AgentState):
        resp = await llm.ainvoke([
            {"role":"system", "content": tenant_cfg.system_prompt},
            {"role":"user", "content": state.user_query}
        ]) 
        return {"answer": resp.content, 
                "completion_tokens": resp.response_metadata['token_usage']['completion_tokens'],
                "prompt_tokens": resp.response_metadata['token_usage']['prompt_tokens']}

    graph_builder = StateGraph(AgentState)
    graph_builder.add_node("agent_node", agent_node)
    graph_builder.add_edge(START, "agent_node")
    graph_builder.add_edge("agent_node", END)
    compiled_graph = graph_builder.compile()
    return compiled_graph

# 测试新的硅基流动api
def test_llm():
    llm = get_llm()
    res = llm.invoke(["user", "你是什么模型？"])
    print(res.content)

if __name__ == "__main__":
    # import asyncio
    # asyncio.run(test_llm())
    test_llm()