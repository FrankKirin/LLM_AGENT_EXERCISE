"""统一响应包装。

所有业务接口统一返回 {"code": 0, "data": ..., "message": "ok"}；
错误由全局异常处理器统一包装为 {"code": <错误码>, "data": null, "message": "..."}。
SSE 流式接口不受此约束（走事件协议），健康检查保持裸返回。
"""

# 集中定义错误码，避免散落各处
class ErrorCode:
    OK = 0
    INTERNAL_ERROR = 500
    BAD_REQUEST = 400
    UNAUTHORIZED = 401
    FORBIDDEN = 403
    NOT_FOUND = 404
    RATE_LIMITED = 429
    QUOTA_EXCEEDED = 402  # 配额耗尽：业务错误而非系统错误


def ok(data=None, message: str = "ok") -> dict:
    """成功响应包装"""
    return {"code": ErrorCode.OK, "data": data, "message": message}


def fail(code: int, message: str, data=None) -> dict:
    """失败响应包装（供路由内主动返回错误时使用）"""
    return {"code": code, "data": data, "message": message}
