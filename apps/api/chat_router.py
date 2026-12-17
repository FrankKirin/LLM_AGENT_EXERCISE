# 路由具体实现
import json

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from infra.llm_client import llm_stream_chat
from infra.logger import logger

# tags会讲这个路由的接口归到“对话接口”分类下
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
