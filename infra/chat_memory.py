"""兼容层（deprecated）：旧 API 转发到 core.memory_manager。

P0-1 记忆合一后，短期记忆的唯一存储是 MemoryManager.short_term。
保留本模块仅为兼容旧导入路径（api/rag_router.py、core/react_agent_new.py），
新代码请直接 from capabilities.memory_manager import memory_manager。
"""
from langchain_core.messages import AIMessage, HumanMessage

from capabilities.memory_manager import memory_manager as _real_memory_manager


class ChatMemoryManager:
    """旧 API 适配器：get_history / add_HumanMessage / add_AIMessage
    转发到 MemoryManager 的短期记忆。

    包装的是 core.memory_manager 的模块级单例（非新建实例），
    因此两个消费者写入的底层 store 天然共享——这是"合一"的物理保证。
    """

    def __init__(self):
        self._mm = _real_memory_manager

    def get_history(self, session_id: str):
        return self._mm.get_short_term(session_id)

    async def add_HumanMessage(self, session_id: str, content: str):
        self._mm.add_to_short_term(session_id, HumanMessage(content=content))

    async def add_AIMessage(self, session_id: str, content: str):
        self._mm.add_to_short_term(session_id, AIMessage(content=content))


memory_manager = ChatMemoryManager()
