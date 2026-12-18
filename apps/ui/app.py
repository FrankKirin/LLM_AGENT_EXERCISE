"""Streamlit 最小 UI：对话（流式 + 引用回链）/ 租户切换 / 会话列表。

消费 /v1/chat 的 SSE 事件协议（M2-P2 定义）——协议即渲染数据源：
meta/token/citation/usage/error/done 六事件在 UI 里是视觉组件而非转义文本。

启动：uv run streamlit run apps/ui/app.py
（API 服务须先起：uv run python main.py——UI 直连 localhost:8000）
"""

import json

import requests
import streamlit as st

st.set_page_config(page_title="货代知识库助手", page_icon="🚢")

BASE_URL = "http://localhost:8000"


def check_health() -> bool:
    """页面加载即查服务——不通显示启动指引（UI 消费 SSE 协议，服务须在线）。"""
    try:
        return requests.get(f"{BASE_URL}/health", timeout=3).status_code == 200
    except requests.RequestException:
        return False


def chat_stream(
    tenant_key: str, session_id: str, query: str
) -> tuple[str, list[dict], dict | None]:
    """调 /v1/chat，解析 SSE 流——返回（回答文本, citation 列表, usage）。

    流式渲染：token 行逐块更新 placeholder（Streamlit 单次脚本运行内
    placeholder 更新不触发整页 rerun——视觉近似流式）。
    """
    resp = requests.post(
        f"{BASE_URL}/v1/chat",
        headers={"X-Tenant-Api-Key": tenant_key},
        json={"user_id": "ui_user", "session_id": session_id, "query": query},
        stream=True,
    )

    answer_ph = st.empty()
    answer, citations, usage = "", [], None
    current_event = None

    for raw in resp.iter_lines(decode_unicode=True):
        if not raw:
            continue
        if raw.startswith("event: "):
            current_event = raw[7:]
            continue
        if not raw.startswith("data: "):
            continue

        payload = raw[6:]
        if current_event == "citation":
            citations.append(json.loads(payload))
        elif current_event == "usage":
            usage = json.loads(payload)
        elif current_event == "meta":
            pass  # meta 事件（会话信息）不混入回答文本
        elif payload == "[DONE]":
            pass
        else:
            answer += payload
            answer_ph.markdown(answer)  # 逐块更新——流式视觉
        current_event = None  # data 行消费后重置——后续 token 行不当结构化事件

    return answer, citations, usage


# ==================== 页面 1：对话 ====================
st.header("💬 对话")

if not check_health():
    st.error(
        "**服务未就绪**——请先启动 API：`uv run python main.py`\n\n"
        "UI 消费 /v1/chat 的 SSE 事件协议（meta/token/citation/usage/done），"
        "服务须在线。"
    )
    st.stop()

col1, col2 = st.columns([1, 3])
with col1:
    tenant = st.selectbox(
        "租户（隔离演示——切换后 citation 卡片消失即隔离生效）",
        ["DemoFreight (key-demo-001)", "ControlFreight (key-demo-002)"],
    )
with col2:
    session_id = st.text_input("会话 ID", "ui_session_1")

query = st.text_area("问题", "滞期费和滞箱费怎么区分", height=80)

if st.button("提问") and query:
    tenant_key = tenant.split("(", 1)[1].strip(") ")
    with st.spinner("思考中（检索 + LLM 流式生成）…"):
        answer, citations, usage = chat_stream(
            tenant_key, session_id, query
        )

    # citation 卡片（引用回链可视化——协议字段变视觉元素）
    if citations:
        st.markdown("**📎 引用回链**")
        for c in citations:
            st.success(f"`{c.get('source', '?')}`（策略：{c.get('strategy', '?')}）")
    else:
        st.info("本次回答无 citation 事件——库内未命中相关文档（诚实划界）")

    if usage:
        st.caption(f"本次消耗：{usage.get('total_tokens', '?')} tokens")

    # 会话记录（页面 3 的数据源——本地记录，诚实标注边界）
    sessions = st.session_state.get("sessions", [])
    sessions.append({"session_id": session_id, "query": query[:30], "tenant": tenant.split(" ")[0]})
    st.session_state["sessions"] = sessions


# ==================== 页面 2：租户隔离 ====================
st.header("🔀 租户隔离")

st.info(
    "**演示方法**：保持问题不变，切换租户下拉后重新提问——\n"
    "租户 B（ControlFreight）的检索结果不含租户 A（DemoFreight）的文档，"
    "citation 卡片消失即隔离生效。\n\n"
    "**机制**：tenant_id 从 API Key 解析（中间件）→ contextvars 全程透传 → "
    "写入 metadata + 检索 filter 双保险（pytest 检索级隔离用例验证）。"
)

# ==================== 页面 3：会话列表 ====================
st.header("📋 会话")

sessions = st.session_state.get("sessions", [])
if sessions:
    st.write("本页记录 UI 内发起的会话（短期记忆 key = (tenant, session)）：")
    for s in reversed(sessions[-10:]):
        st.write(f"- `{s['session_id']}` · {s['tenant']} · {s['query']}…")
else:
    st.write("尚无会话——在页面 1 提问后会记录于此。")
    st.caption(
        "边界说明：会话历史查询 API（/v1/sessions）尚未实现——"
        "本页为 UI 侧本地记录；记忆加载（build_memory_context）已按 "
        "(tenant, session) key 注入 /v1/chat。"
    )
