"""M3-P1 验收：领域工具（离线可验——工具为纯确定性数据/计算，无网络调用）。"""

from capabilities.freight_tools import (
    bl_field_check,
    freight_rate_query,
    hs_code_lookup,
    incoterms_explain,
)


def test_hs_code_lookup_returns_segment_and_boundary():
    """HS 编码查询：返回编码段 + boundary 诚实划界（不编造 10 位码）。"""
    result = hs_code_lookup.invoke({"category": "锂电池"})
    assert "8507.60" in result
    assert "10位码需按海关税则注释确定" in result
    assert "UN38.3" in result


def test_hs_code_lookup_alias():
    """品类别名解析：'电池' → 锂电池。"""
    result = hs_code_lookup.invoke({"category": "电池"})
    assert "8507.60" in result


def test_hs_code_lookup_unknown_category():
    """未收录品类：明确列出可查询品类，不编造。"""
    result = hs_code_lookup.invoke({"category": "药品"})
    assert "未收录品类" in result
    assert "锂电池" in result  # 列出可查询品类


def test_bl_field_check_detects_inconsistency():
    """提单校验：收货人/通知方不一致 + 超重 → consistent: false + issues。"""
    result = bl_field_check.invoke({
        "fields": {
            "consignee": "ABC公司",
            "notify_party": "XYZ公司",
            "container_type": "40'GP",
            "gross_weight_ton": 30,
            "port_of_discharge": "HAM",
            "container_no": "MSKU1234567",
        }
    })
    assert "consistent: false" in result
    assert "收货人与通知方不一致" in result
    assert "超重" in result


def test_bl_field_check_passes_valid():
    """合规提单：consistent: true。"""
    result = bl_field_check.invoke({
        "fields": {
            "consignee": "ABC公司",
            "notify_party": "ABC公司",
            "container_type": "40'HQ",
            "gross_weight_ton": 20,
            "port_of_discharge": "USLGB / LGB",
            "container_no": "MSKU1234567",
        }
    })
    assert "consistent: true" in result


def test_bl_field_check_detects_bad_container_no():
    """箱号格式非法被拦截。"""
    result = bl_field_check.invoke({
        "fields": {
            "consignee": "X", "notify_party": "X",
            "container_type": "40'GP", "gross_weight_ton": 10,
            "port_of_discharge": "HAM", "container_no": "BADNO12345",
        }
    })
    assert "箱号格式非法" in result


def test_incoterms_explain_cif_risk_point():
    """CIF 风险转移点：装运港装船（与 FOB 相同——防 LLM 说错到目的港）。"""
    result = incoterms_explain.invoke({"term": "CIF"})
    assert "装运港装上船" in result
    assert "协会货物条款C险" in result


def test_incoterms_explain_alias():
    """中文别名：'成本加保险费加运费' → CIF。"""
    result = incoterms_explain.invoke({"term": "成本加保险费加运费"})
    assert "CIF" in result


def test_freight_rate_query_mock_with_note():
    """运价查询：mock 数据 + note 诚实标注（时效数据不进文档库的设计证据）。"""
    result = freight_rate_query.invoke({"origin": "上海", "destination": "汉堡"})
    assert "$2000/TEU" in result
    assert "mock" in result
    assert "真实运价需接运价 API" in result


def test_freight_rate_query_unknown_route():
    """未收录航线：提示接运价 API，不编造运价。"""
    result = freight_rate_query.invoke({"origin": "青岛", "destination": "汉堡"})
    assert "未收录航线" in result
    assert "真实运价需接运价 API" in result


def test_tools_registered_in_agentic_rag():
    """领域工具已集成进 Agentic RAG 工具箱（8 工具）。"""
    from domain.agentic_rag import retrieval_tools

    names = {t.name for t in retrieval_tools}
    assert {"semantic_search", "keyword_search", "hybrid_search", "mmr_search"} <= names
    assert {"hs_code_lookup", "bl_field_check", "incoterms_explain", "freight_rate_query"} <= names
    assert len(retrieval_tools) == 8
