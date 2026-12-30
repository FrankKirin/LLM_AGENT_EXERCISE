"""租户解析中间件：X-Tenant-Api-Key → 租户对象 → contextvars。

挂在 MetricsMiddleware 之后（add_middleware 后加者包外层，即最先看到请求）——
tenant_id 就绪是后续配额/记忆/检索的前提。

无 Key 的请求（/health、/metrics 等基础设施路由）放行，tenant_id 保持 None，
由各能力自行决定是否拒绝；带 Key 但无效 → 401 统一包络短路，
fail-fast：不让无效请求渗进业务层产生 N 个下游错误。
"""
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from infra.logger import logger
from infra.saas_platform.auth import verify_tenant
from infra.saas_platform.db.session import AsyncSessionLocal
from infra.structured_logger import clear_request_context
from infra.tenant_context import clear_tenant_context, set_tenant_context


class TenantResolutionMiddleware(BaseHTTPMiddleware):
    # 建租户等管理路由：租户尚不存在——中间件若验证它们，建租户永远 401（自锁死）
    TENANT_MGMT_PATHS = ("/saas/create_tenant",)

    async def dispatch(self, request, call_next):
        api_key = request.headers.get("X-Tenant-Api-Key")
        if not api_key or request.url.path in self.TENANT_MGMT_PATHS:
            # 基础设施路由（/health、/metrics）与租户管理路由不带 Key 也必须可访问
            return await call_next(request)

        async with AsyncSessionLocal() as db:
            try:
                tenant = await verify_tenant(api_key, db)
            except Exception as e:  # noqa: BLE001  fail-fast：验证失败（无效Key/DB异常）统一短路401，
                # 不让任何验证异常渗进业务层产生 N 个下游错误
                logger.warning("租户密钥验证失败", error=str(e))
                return JSONResponse(
                    status_code=401,
                    content={
                        "code": 401,
                        "data": None,
                        "message": "租户密钥无效或租户已停用",
                    },
                )

        set_tenant_context(str(tenant.id))
        try:
            return await call_next(request)
        finally:
            clear_tenant_context()
            clear_request_context()
