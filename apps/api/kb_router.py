"""知识库文档入库 API：POST /v1/kb/documents。

上传 → 落临时文件 → 切分 → 写入前强制注入 tenant_id metadata → Chroma。

tenant_id 是检索过滤（rag/ 四检索器 metadata_filter）生效的数据前提：
没有带 tenant_id 的文档，filter 命中 0 条，隔离变成"什么都检索不到"的假隔离。
"""
import tempfile
from pathlib import Path

from fastapi import APIRouter, File, UploadFile

from capabilities.rag_vector_store import add_documents_to_vector, load_pdf, load_txt
from infra.logger import logger
from infra.response import fail, ok
from infra.tenant_context import get_tenant_id

router = APIRouter(prefix="/v1/kb", tags=["知识库文档入库"])

SUPPORTED_EXT = {"pdf", "txt", "md"}


@router.post("/documents")
async def upload_document(file: UploadFile = File(...)):
    """上传文档入库（tenant_id 由中间件解析，注入 metadata）。

    输入：multipart 文件上传（pdf/txt/md）
    处理：落临时文件 → 加载切分 → 每篇 Document metadata 注入 tenant_id → 写向量库
    输出：{code:0, data:{documents: 切分后块数, tenant_id}}
    """
    tenant_id = get_tenant_id()
    if tenant_id is None:
        return fail(401, "当前请求无租户上下文：请携带 X-Tenant-Api-Key")

    filename = file.filename or "upload.txt"
    suffix = filename.rsplit(".", 1)[-1].lower()
    if suffix not in SUPPORTED_EXT:
        return fail(400, f"不支持的文件类型: .{suffix}，支持 {sorted(SUPPORTED_EXT)}")

    # UploadFile 是流，没有磁盘路径——落临时文件后复用 load_pdf/load_txt 切分
    tmp_path = Path(tempfile.mktemp(suffix=f".{suffix}"))
    try:
        tmp_path.write_bytes(await file.read())
        docs = load_pdf(str(tmp_path)) if suffix == "pdf" else load_txt(str(tmp_path))
    finally:
        tmp_path.unlink(missing_ok=True)

    # 写入前强制注入 tenant_id——检索过滤的前提
    for doc in docs:
        doc.metadata["tenant_id"] = tenant_id

    add_documents_to_vector(docs)  # 只记日志不返回计数——用本地 len
    logger.info("文档入库完成", tenant_id=tenant_id, documents=len(docs))
    return ok({"documents": len(docs), "tenant_id": tenant_id})
