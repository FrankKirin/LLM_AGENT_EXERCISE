"""P1-2 验收：ChatOpenAI 单一出口 get_llm（离线可验，不发起网络请求）。"""

from infra.llm_client import get_llm


def test_get_llm_singleton():
    assert get_llm() is get_llm()


def test_get_llm_overrides():
    """动态覆盖参数不改变单例身份（租户配置场景）。"""
    llm_a = get_llm(model="tenant-model", temperature=0.7)
    assert llm_a is not get_llm()  # 参数不同 → 新实例
    assert llm_a is get_llm(model="tenant-model", temperature=0.7)  # 同参 → 缓存命中
