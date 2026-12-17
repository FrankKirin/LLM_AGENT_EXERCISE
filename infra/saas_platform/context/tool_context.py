from uuid import UUID

from pydantic import BaseModel


class ToolContext(BaseModel):
    """
        系统提供给Tool的上下文；
    """
    tenant_id: UUID
    user_id: str | None = None
    session_id: str | None = None