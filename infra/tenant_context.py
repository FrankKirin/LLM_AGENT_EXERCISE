"""租户上下文：中间件解析一次，contextvars 全程透传。

为什么用 contextvars 而不是函数参数：
tenant_id 要穿过 中间件 → router → 编排器 → 记忆/检索/配额 5 层，
函数参数意味着每层签名都加一个参数；contextvars 在异步任务里天然隔离，
任一层 get_tenant_id() 即可取值，不穿透签名。

user_id / session_id 复用 infra.structured_logger 的 ContextVar
（日志上下文与业务上下文是同一份请求身份，不重复定义）。
本模块只负责 tenant_id 的写入与读取。
"""
from contextvars import ContextVar

from infra.structured_logger import session_id_var, user_id_var

# tenant_id 是本模块新增的唯一变量：请求级租户身份
tenant_id_var: ContextVar = ContextVar("tenant_id", default=None)


def set_tenant_context(tenant_id: str):
    """写入当前请求的租户身份（中间件调用，一次写入全程可读）。"""
    tenant_id_var.set(tenant_id)


def get_tenant_id() -> str | None:
    """读取当前请求的 tenant_id；无租户上下文时为 None。"""
    return tenant_id_var.get()


def get_user_id() -> str | None:
    """读取当前请求的 user_id（复用日志上下文的变量）。"""
    return user_id_var.get()


def get_session_id() -> str | None:
    """读取当前请求的 session_id（复用日志上下文的变量）。"""
    return session_id_var.get()


def clear_tenant_context():
    """请求结束时清理 tenant_id，防止协程复用 contextvars 时读到上一个请求的值。

    user_id/session_id 的清理由 infra.structured_logger.clear_request_context()
    负责（它同时清理 trace_id）。
    """
    tenant_id_var.set(None)
