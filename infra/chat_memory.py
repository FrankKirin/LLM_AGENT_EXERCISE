"""兼容层（deprecated）：旧 API 转发到 capabilities.memory_manager。

M2-P1 后 MemoryManager 的方法签名带 tenant_id。本适配层从
infra.tenant_context 读取当前请求的租户（中间件已解析），
使旧调用方（apps/api/rag_router.py、domain/react_agent_new.py）
零改动继续工作。

无租户上下文时 fail-fast 报错而非静默用 None——
静默 None 会让检索 filter 失效、回退成全库命中（隔离形同虚设）。
"""
from langchain_core.messages import AIMessage, HumanMessage

from capabilities.memory_manager import memory_manager as _real_memory_manager
from infra.tenant_context import get_tenant_id


def _require_tenant():
    tenant_id = get_tenant_id()
    if tenant_id is None:
        raise ValueError(
            "当前请求无租户上下文：请携带 X-Tenant-Api-Key 访问，"
            "或经 TenantResolutionMiddleware 启动的服务调用"
        )
    return tenant_id


class ChatMemoryManager:
    """旧 API 适配器：get_history / add_HumanMessage / add_AIMessage
    转发到 MemoryManager 的短期记忆（tenant 从 contextvars 取）。

    包装的是 capabilities.memory_manager 的模块级单例（非新建实例），
    因此两个消费者写入的底层 store 天然共享——这是"合一"的物理保证。
    """

    def __init__(self):
        self._mm = _real_memory_manager

    def get_history(self, session_id: str):
        return self._mm.get_short_term(session_id, _require_tenant())

    async def add_HumanMessage(self, session_id: str, content: str):
        self._mm.add_to_short_term(session_id, HumanMessage(content=content), _require_tenant())

    async def add_AIMessage(self, session_id: str, content: str):
        self._mm.add_to_short_term(session_id, AIMessage(content=content), _require_tenant())


memory_manager = ChatMemoryManager()
