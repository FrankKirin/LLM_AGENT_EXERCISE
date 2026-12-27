# 路由具体实现
import json
import time
import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from langchain_core.messages import HumanMessage
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from capabilities.memory_manager import memory_manager
from infra.llm_client import llm_chat_with_tools, llm_stream_chat
from infra.logger import logger
from infra.response import ErrorCode, fail
from infra.saas_platform.auth import check_token_quota
from infra.saas_platform.db.session import get_db
from infra.saas_platform.models.tenant import TokenUsageLog
from infra.tenant_context import get_tenant_id
from rag.rag_factory import build_retrieval_service
from rag.retrieval.service import RetrievalStrategy

# tags会讲这个路由的接口归到"对话接口"分类下
router = APIRouter(prefix="/chat", tags=["对话接口"])

# 会校验前端传的json是否符合format
class ChatRequest(BaseModel):
    messages: list[dict[str, str]]


def stream_generator(messages):
    # 用请求参数调用流式接口，stream保存response
    # token_usage会在最后一个Done之前发送，并且这个choices内容是空数组
    try:
        for chunk in llm_stream_chat(messages):
            if chunk.choices and chunk.choices[0].delta.content:
                content = chunk.choices[0].delta.content
                # SSE标准格式
                yield f"data: {content}\n\n"

            # usage-only 的最后一个 chunk，choices 是空数组
            if chunk.usage:
                yield "event: usage\ndata: " + json.dumps(
                    {"total_tokens": chunk.usage.total_tokens},
                    ensure_ascii=False,
                ) + "\n\n"

        # SSE流结束标志，只在流结束时发送一次
        yield "data: [DONE]\n\n"
    except Exception as e:  # noqa: BLE001  SSE 建立后只能通过事件返回错误
        # 用yield，而不是raise：SSE连接建立后不能再返回新的HTTP响应
        logger.error("流式输出异常", error=str(e))
        yield "event: error\ndata: " + json.dumps(
            {"message": str(e)}, ensure_ascii=False
        ) + "\n\n"


@router.post("/stream")
async def chat_stream(req: ChatRequest):
    try:
        return StreamingResponse(
            stream_generator(req.messages),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            },
        )
    except Exception as e:  # noqa: BLE001  统一转成 HTTP 500
        logger.error("对话接口顶层异常", error=str(e))
        raise HTTPException(status_code=500, detail=f"服务异常：{e!s}")


# ==================== M2-P2：统一对话入口 ====================

# 路由决策（方案 B：业务词快路径 + 虚词移出 + 生成意图词前置）：
# - 生成意图词（写一份/模板/报告等）先查——防"写保函模板"被业务词（提单/保函）
#   误命中检索分支（检索分支拒答规则会卡死生成任务）
# - 业务词（HS/提单/运价/滞期费等货代专属词）再查——闲聊里几乎不出现，
#   命中基本是检索；虚词（怎么/如何/是什么/区别/费用/解释/多少）全部移出快路径——
#   虚词在闲聊里到处都是（"怎么样"含"怎么"实测误命中天气 query），虚词命中的走分类器
# - 都不命中 → LLM 分类（retrieval/generation/chat），判不准默认 retrieval
# 强生成词：单独出现就是写作意图——"写一份""模板"在闲聊里几乎不出现
STRONG_GENERATION_KEYWORDS = ("写一份", "写个", "写篇", "模板", "草稿", "邮件", "起草")
# 弱生成词：单独出现两义（"影响报告"是话题名，"分析报告"是产物名），
# 需跟写指令词组合才判 generation——adv_003"红海危机对运价的影响报告"
# 里"报告"是话题尾巴，单独命中会误判生成（AI 裸写幻觉），组合规则修复
WEAK_GENERATION_TERMS = ("报告",)
# 写指令词：跟弱生成词组合才构成写作意图
WRITE_INSTRUCTIONS = ("写", "起草", "拟", "出", "整理", "做")
RETRIEVAL_KEYWORDS = (
    # 贸易术语
    "FOB", "CIF", "CFR", "CIP", "DDP", "EXW", "FCA", "Incoterms", "条款",
    # 单证
    "提单", "收货人", "通知方", "发票", "装箱单", "舱单", "唛码", "箱号", "封号",
    "电放", "保函", "报关", "清关", "海关", "通关单",
    # 费用
    "运价", "海运费", "THC", "BAF", "DDC", "滞期费", "滞箱费", "附加费",
    # 编码监管
    "HS", "编码", "监管", "法检", "许可证", "UN38.3", "危险品", "认证", "检验", "检测",
    # 货物品类
    "锂电池", "电池", "玩具", "食品", "服装", "机械", "电子", "旧机电",
    # 流程
    "出口", "进口", "退运", "退税", "截关", "甩柜", "集装箱", "订舱", "掏箱",
)


def classify_intent(query: str) -> str:
    """意图分类：generation / retrieval / chat。

    四层决策：
    1. 强生成词（写一份/模板等）单独成立 → generation
    2. 弱生成词（报告）需跟写指令词（写/出/拟等）组合才判 generation——
       "影响报告"里"报告"是话题尾巴不是写作指令，不判生成走业务词检索
       （adv_003 根因修复：误判生成 → AI 裸写幻觉）
    3. 业务词命中 → retrieval（免费——闲聊里业务词几乎不出现，误伤率极低）
    4. 都不命中 → LLM 分类（虚词命中的 query 全走这层）
       LLM 异常或判不准 → retrieval（安全默认：宁可多检索不可漏检索——
       检索型 query 漏检索 = 幻觉风险，生成型误判检索 = 拒答，谈不上风险）
    """
    if any(k in query for k in STRONG_GENERATION_KEYWORDS):
        return "generation"
    if any(t in query for t in WEAK_GENERATION_TERMS) and \
            any(w in query for w in WRITE_INSTRUCTIONS):
        return "generation"
    if any(k in query for k in RETRIEVAL_KEYWORDS):
        return "retrieval"

    prompt = (
        "判断用户问题的意图，只输出一个词：\n"
        "- retrieval：询问知识、规则、费用、流程、后果等，需要查知识库回答\n"
        "- generation：要求撰写内容（模板、报告、草稿、邮件）\n"
        "- chat：问候、闲聊、与业务无关\n"
        f"用户问题：{query}"
    )
    try:
        resp = llm_chat_with_tools([{"role": "user", "content": prompt}], tools=None)
        verdict = (resp.choices[0].message.content or "").strip().lower()
    except Exception as e:  # noqa: BLE001  LLM 分类失败 → 安全默认 retrieval
        logger.warning("意图分类失败，默认检索", error=str(e))
        return "retrieval"
    if verdict.startswith("generation"):
        return "generation"
    if verdict.startswith("chat"):
        return "chat"
    return "retrieval"  # 判不准 → 检索型（安全默认）

RAG_SYSTEM_PROMPT = """你是企业知识库问答助手。
严格**仅根据参考文档内容回答**。
如果文档没有相关信息，直接回答【暂无相关信息】，禁止编造。
如果参考文档中的SOP、处理流程或必办清单包含多个步骤、分支条件或必办项，必须完整列出所有关键步骤和对应情形，不要只回答第一步。

参考文档：
{context}

用户问题：{question}

"""


class UnifiedChatRequest(BaseModel):
    """统一对话入口请求体。租户身份从 Header（中间件解析），不在 body 里重复传。"""

    user_id: str
    session_id: str
    query: str


_retrieval_service = None


def _get_retrieval_service():
    """惰性单例：BM25 索引构建一次复用（文档量小，惰性构建避免空库时浪费）。"""
    global _retrieval_service
    if _retrieval_service is None:
        _retrieval_service = build_retrieval_service()
    return _retrieval_service


def _build_citation_events(response) -> list[str]:
    """检索结果 → citation 事件（doc_id/source/score/text）。

    引用可回链原文从口号变协议字段：RetrievalResult.metadata 直接复用
    （M2-P1 已带 tenant 过滤，citation 天然只含本租户文档）。
    text 字段 = chunk 原文——SSE 协议即数据源，评测/judge 复用同一份检索结果
    （judge 评"忠于实际检索 context"靠它，路 A）。
    """
    events = []
    for r in response.results:
        meta = r.document.metadata
        events.append(
            "event: citation\ndata: " + json.dumps(
                {
                    "doc_id": meta.get("chunk_id", ""),
                    "source": meta.get("source", ""),
                    # 当前 rag RetrievalResult 未携带相似度数值（score 列预留），如实置 None
                    "score": None,
                    "strategy": r.strategy,
                    "text": r.document.page_content,
                },
                ensure_ascii=False,
            ) + "\n\n"
        )
    return events


async def _write_usage_log(tenant_id: str, session_id: str, usage) -> None:
    """流式 usage → TokenUsageLog 落库（配额统计的真实数据源）。

    OpenAI 流式最后一个 chunk 的 usage 分设 prompt/completion，
    与 TokenUsageLog 列一一对应——配额检查（check_token_quota）读这张表。
    尽力而为：客户端断连导致生成器中断时日志缺失，配额统计略有偏差，
    以 try/except 兜底不阻断响应。
    """
    try:
        from infra.saas_platform.db.session import AsyncSessionLocal

        async with AsyncSessionLocal() as db:
            db.add(TokenUsageLog(
                tenant_id=uuid.UUID(tenant_id),
                thread_id=f"{session_id}",
                prompt_tokens=usage.prompt_tokens,
                completion_tokens=usage.completion_tokens,
            ))
            await db.commit()
    except Exception as e:  # noqa: BLE001  尽力而为：断连/DB 故障不阻断已建立的 SSE 响应
        logger.warning("Token用量落库失败（不影响响应）", error=str(e))


v1_router = APIRouter(prefix="/v1", tags=["统一对话入口"])


@v1_router.post("/chat")
async def unified_chat(req: UnifiedChatRequest, db: AsyncSession = Depends(get_db)):
    """统一对话入口：租户解析（中间件）→ 配额 → 记忆 → 路由决策 → SSE。

    SSE 事件协议：meta → token* → citation（检索命中时）→ usage → done
    """
    tenant_id = get_tenant_id()
    if tenant_id is None:
        return fail(401, "当前请求无租户上下文：请携带 X-Tenant-Api-Key")

    # ① 配额检查：超限 → 402 语义化（M0 的 QUOTA_EXCEEDED 首次启用）
    if not await check_token_quota(uuid.UUID(tenant_id), db):
        # 真实 HTTP 402（与中间件 401 一致：语义化状态码 + 包络 body）
        return JSONResponse(
            status_code=402,
            content=fail(ErrorCode.QUOTA_EXCEEDED, "月度token配额耗尽，请联系管理员升级套餐"),
        )

    # ② 记忆加载（M2-P1：三级记忆按租户隔离）
    memory_context = memory_manager.build_memory_context(req.query, tenant_id)

    # ③ 路由决策（关键词快路径 + LLM 意图分类）
    intent = classify_intent(req.query)
    use_rag = intent == "retrieval"

    citation_events = []
    if use_rag:
        response = _get_retrieval_service().search(
            query=req.query,
            strategy=RetrievalStrategy.HYBRID,
            top_k=5,
            tenant_id=tenant_id,
        )
        context = "\n\n".join(r.document.page_content for r in response.results)
        citation_events = _build_citation_events(response)
        messages = [
            {"role": "system", "content": RAG_SYSTEM_PROMPT.format(
                context=context or "（无相关文档）", question=req.query)},
            {"role": "user", "content": req.query},
        ]
    else:
        # chat / generation 共用分支的范围护栏（方案一：system prompt 划范围）：
        # 闲聊友好回应，但超纲问题（天气/诗词/娱乐）温和引导回业务——
        # 防止用户拿知识库助手当通用聊天机器人薅 token。
        # generation 任务（写保函模板等业务写作）不受影响——业务写作在范围内。
        messages = [
            {"role": "system", "content": (
                f"用户背景：{memory_context}\n"
                "你是货代业务助手。闲聊时可以友好回应，但不要展开回答货代之外的问题"
                "（天气、诗词、娱乐等）——遇到超纲问题，温和地说"
                "“我是货代业务助手，这个帮不了你，但货代问题随时问我”"
            )},
            {"role": "user", "content": req.query},
        ]

    # 短期记忆落库（会话历史，按租户 key）
    memory_manager.add_to_short_term(
        req.session_id,
        HumanMessage(content=req.query),
        tenant_id,
    )

    async def unified_stream():
        # 首帧 meta：前端可立即显示会话上下文（session_id/model）
        yield "event: meta\ndata: " + json.dumps(
            {"session_id": req.session_id, "model": "unified-chat"},
            ensure_ascii=False,
        ) + "\n\n"
        # 检索命中时先发 citation，再发 token 流
        for ev in citation_events:
            yield ev

        usage = None
        # 时延分解打点（评测区分"首字延迟慢"还是"模型生成慢"）：
        # t0 = LLM 请求发起前（检索已完成/messages 已组好）——ttft 纯 LLM 侧首字延迟；
        # ttft_sec = 首 token 到达 − t0；gen_sec = 流结束（usage 帧）− 首 token。
        # 随 usage 事件扩展字段下发（UI 只取 total_tokens，向后兼容）。
        t_llm_start = time.perf_counter()
        ttft_sec: float | None = None
        try:
            for chunk in llm_stream_chat(messages):
                if chunk.choices and chunk.choices[0].delta.content:
                    if ttft_sec is None:
                        ttft_sec = round(time.perf_counter() - t_llm_start, 3)
                    yield f"data: {chunk.choices[0].delta.content}\n\n"
                if chunk.usage:
                    usage = chunk.usage
                    gen_sec = (
                        round(time.perf_counter() - t_llm_start - ttft_sec, 3)
                        if ttft_sec is not None else None
                    )
                    yield "event: usage\ndata: " + json.dumps(
                        {
                            "total_tokens": chunk.usage.total_tokens,
                            "ttft_sec": ttft_sec,
                            "gen_sec": gen_sec,
                        },
                        ensure_ascii=False,
                    ) + "\n\n"
            yield "data: [DONE]\n\n"
        except Exception as e:  # noqa: BLE001  SSE 建立后只能通过事件返回错误
            logger.error("统一入口流式异常", error=str(e))
            yield "event: error\ndata: " + json.dumps(
                {"message": str(e)}, ensure_ascii=False
            ) + "\n\n"

        # ④ 用量落库（配额统计闭环）
        if usage is not None:
            await _write_usage_log(tenant_id, req.session_id, usage)

    return StreamingResponse(
        unified_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
