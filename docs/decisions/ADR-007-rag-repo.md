# ADR-007 RAG语料库

- **状态**：已采纳
- **日期**：2026-12

## 背景

语料库 `datasets/freight/` 下有 12 个子目录 + 1 个根文件，共 49 个 md 文件、57 chunks。不同目录的文档性质不同——有的是"答案文档"（用户问什么就检索什么），有的是"查找表"（查术语/代码时用）。如果不区分，所有文档平等参与检索，术语表会挤占答案文档的 top5 位置（"query 磁铁"效应）。

## 语料分类

| 目录 | 文件数 | chunks | 性质 |
|---|---:|---:|---|
| `hs_codes/` | 6 | 6 | 答案文档——HS 编码归类要点 |
| `incoterms/` | 8 | 8 | 答案文档——贸易术语详解 |
| `customs/` | 5 | 5 | 答案文档——报关/监管文件流程 |
| `bl_fields/` | 5 | 5 | 答案文档——提单字段说明 |
| `faq/` | 3 | 3 | 答案文档——客服问答实录 |
| `shortqa/` | 3 | 3 | 答案文档——一句话区分要点 |
| `rates_and_ports/` | 6 | 8 | 答案文档——港口/运价操作要点 |
| `longdocs/` | 3 | 5 | 答案文档——长文档（Incoterms 全文、UN38.3 全流程） |
| `tables/` | 1 | 1 | 答案文档——附加费速查表 |
| `processs/` | 1 | 1 | 答案文档——改单流程 |
| `glossary/` | 4 | 4 | **查找表**——术语速查（术语/英文全称/中文含义） |
| `internal/` | 4 | 4 | **内部 SOP**——公司内部规定（演示数据，非通用知识） |
| `(root)` | 1 | 6 | 核查清单——事实核对用，非答案文档 |

## Metadata 字段

每个 chunk 入库时携带以下 metadata（存于 Chroma collection）：

| 字段 | 含义 | 示例 |
|---|---|---|
| `tenant_id` | 租户标识——检索时按此过滤，实现租户隔离 | `11111111-1111-1111-1111-111111111111` |
| `source` | 文件相对路径（相对 `datasets/`）——citation 回链用 | `freight/hs_codes/lithium_battery.md` |
| `chunk_id` | chunk 唯一 ID——文件名 + 序号（多 chunk 文件按序号区分） | `lithium_battery#1` |
| `type` | 文档类型标记——检索层据此过滤 | `lookup_table`（仅 glossary 文档有此字段，其余文档无此字段） |

## lookup_table 标记

### 作用

`type=lookup_table` 是 metadata 字段，标记"查找表"类文档（glossary/ 下的术语速查表）。检索层在 Semantic 和 MMR 链路中通过 Chroma where filter 排除 `type=lookup_table` 的文档：

```python
filter={"$and": [{"tenant_id": tenant_id}, {"type": {"$ne": "lookup_table"}}]}
```

术语表是"查询磁铁"——任何术语 query 都跟术语表语义相近，会挤占答案文档的 top5 位置。排除后，语义检索结果更干净，术语精确匹配由 Keyword（BM25）链路覆盖（BM25 不排除 lookup_table）。

### 标记方式

入库脚本 `scripts/ingest_freight_kb.py` 在写入 Chroma 时，对路径含 `glossary` 的文件打标记：

```python
if "glossary" in fp.relative_to(DATASETS_DIR.parent).parts:
    doc.metadata["type"] = "lookup_table"
```

### 过滤范围

| 检索链路 | 是否排除 lookup_table | 原因 |
|---|---|---|
| Semantic | ✅ 排除 | 术语表挤占答案文档位置 |
| MMR | ✅ 排除 | 候选池去掉磁铁，多样性锚点转向答案文档 |
| Keyword (BM25) | ❌ 不排除 | 术语精确匹配需要 BM25 覆盖 |

## internal/ 未标记问题

`internal/` 下 4 个文件没有 `type` 标记，被当成普通答案文档参与所有检索链路。这些文档内容是正确的虚构演示数据，但在通用/长尾问题上被错误召回（通用关键词相似），LLM 复述后 judge 判定为"文档外编造"。

### 待决方案

- **方案 A**：给 `internal/` 打 `type=internal_sop` 标记，semantic/MMR 排除——通用问题不召回内部 SOP，private_case 类问题走 keyword 链路或显式指定
- **方案 B**：保持现状，靠评测 `key_not_contain` 防线拦截——但 judge 趋势线仍受影响
- **方案 C**：入库时按目录自动分类（glossary→lookup_table，internal→internal_sop，其余→answer），检索层按 query 类型选择过滤策略

## 后果

- lookup_table 机制已验证有效：glossary 排除后 hybrid_rerank @5 = 95.7%（semantic 单独仅 26.1%）
- internal/ 未标记是已知缺口：长尾/多跳用例的 judge 评分被内部 SOP 污染
- `(root)` 下的 FACT_CHECK_CHECKLIST.md 无 type 标记，但内容是核查清单非答案文档，query 不会命中，暂不影响检索
