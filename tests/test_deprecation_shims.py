"""P2 验收：core/ 转发壳把归档脚本的导入转发到新位置的同一实现（离线可验）。

注意：shim 是独立模块对象（star-import 复制名字进其命名空间），
所以断言对象是"名字解析到同一函数/类对象"，而非模块同一。
"""

import importlib

import capabilities.rag_vector_store
import domain.agentic_rag
import infra.logger
import infra.saas_platform.models.tenant


def _imp(name: str):
    return importlib.import_module(name)


def test_shim_forwards_same_objects():
    """shim 暴露的名字与新位置的实现是同一个对象。"""
    core_logger = _imp("core.logger")
    assert core_logger.logger is infra.logger.logger

    assert _imp("core.config").settings is _imp("infra.settings").settings
    assert _imp("core.lc_baseline").llm is _imp("infra.lc_baseline").llm
    assert _imp("core.memory_manager").memory_manager is not None
    assert _imp("core.rag_vector_store").get_vector_store is capabilities.rag_vector_store.get_vector_store


def test_shim_subpackages_resolve():
    """子包 shim（core.eval / core.security / core.saas_platform）名字转发正确。"""
    assert _imp("core.eval.ab_test").ab_manager is _imp("infra.eval.ab_test").ab_manager
    assert _imp("core.security.security").InputValidator is _imp("infra.security.security").InputValidator

    shim_tenant = _imp("core.saas_platform.models.tenant")
    real_tenant = _imp("infra.saas_platform.models.tenant")
    assert shim_tenant.Tenant is real_tenant.Tenant


def test_shim_covers_all_scanned_paths():
    """扫描出的全部旧路径均可解析（防止归档脚本断链）。"""
    scanned = [
        "core.agentic_rag", "core.alert_manager", "core.config",
        "core.eval.ab_test", "core.eval.llm_judge", "core.eval.offline_evaluator",
        "core.lc_baseline", "core.logger", "core.memory_agent",
        "core.memory_manager", "core.new_tools", "core.performance_optimizer",
        "core.rag_chain", "core.rag_vector_store", "core.rate_limiter",
        "core.saas_platform.models.tenant", "core.security.security",
        "core.structured_logger", "core.tools", "core.version_manager",
    ]
    for m in scanned:
        assert _imp(m) is not None, f"shim 解析失败: {m}"
