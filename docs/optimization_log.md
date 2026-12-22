# 性能优化改动日志

> 每次确定性能更好的改动追加一条。格式：改动文件 → 改动前/后代码 → 指标变化 → 踩坑。
> 与 eval_report.md 互补：eval_report 管评测数字（会被 run_eval.py 重建），
> optimization_log 管改动视角（人工追加，不会被重建）。

---

## #1 glossary 拆分（2026-12-22）

**改动文件**：
- 删除 `datasets/freight/glossary/freight_glossary.md`（1611 字，32 术语挤在一篇）
- 新增 `glossary/trade_terms.md` / `bl_documents.md` / `charges_fees.md` / `codes_standards.md`

**改动内容**：术语定义零改动，按主题分组搬移（贸易术语 / 提单单证 / 费用 / 编码标准）

**改动前**：
```
semantic: 3/13 = 23.1%
mmr: 2/13 = 15.4%
```

**改动后**：
```
semantic: 3/13 = 23.1%  ← 无变化（假设证伪）
mmr: 3/13 = 23.1%       ← +1（多样性锚点改善）
```

**踩坑**：假设"hub 文档挤压"被证伪——根因是术语表形态（任何术语 query 都召回术语表，
query 磁铁性质不随文档大小消失），拆小只换了磁铁没除磁铁

---

## #2 HybridRetriever 三 bug 修复（2026-12-22）

**改动文件**：`rag/retrieval/vector_retriever.py`

**改动内容**：
- Bug 1：`_merge_results` 从"拼接即 break"改为 RRF（Reciprocal Rank Fusion）——
  旧实现 semantic_results + keyword_results 列表拼接、semantic 在前、填满 topk 即 break，
  keyword 结果从未被检查
- Bug 2：合并后 `model_copy(update={"rank": i+1})` 重编号——旧实现透传子检索器 rank，
  出现两个 rank=1
- Bug 3：子检索器各取 fetch_k=20（候选池放大），合并去重后再截 top_k——
  旧实现各取 top_k，keyword 链路 rank 6-top_k 的文档没机会进入融合结果

**改动前**：
```python
for item in semantic_results + keyword_results:  # 拼接即 break
    if ele not in seen:
        results.append(item)
        if len(results) >= topk:
            break  # semantic 填满即停，keyword 进不来
```

**改动后**：
```python
def _accumulate(results, weight):
    for rank, item in enumerate(results, 1):
        rrf_score = weight / (self.rrf_k + rank)  # 经典 RRF：1/(k+rank)
        scores[ele] = scores.get(ele, 0.0) + rrf_score
_accumulate(semantic_results, self.semantic_weight)
_accumulate(keyword_results, self.keyword_weight)
ranked = sorted(docs.values(), key=lambda r: -scores[...])
```

**改动前指标**：hybrid 3/13 = 23.1%（与 semantic 逐条一致）

**改动后指标**：hybrid 5/13 = 38.5%（+2 命中：hero_001/hero_002 转 HIT，脱离 semantic 复读）

**踩坑**：无

---

## #3 术语表移出 semantic 索引（P1A，2026-12-22）

**改动文件**：
- `scripts/ingest_freight_kb.py`——glossary/ 下文档 metadata 打 `type: "lookup_table"`
- `rag/retrieval/vector_retriever.py`——SemanticRetriever / MMRRetriever filter 排除

**改动前**：
```python
filter={"tenant_id": tenant_id} if tenant_id else None
```

**改动后**：
```python
filter={"$and": [{"tenant_id": tenant_id}, {"type": {"$ne": "lookup_table"}}]}
        if tenant_id else {"type": {"$ne": "lookup_table"}}
```

**改动前指标**：semantic 23.1% / hybrid 38.5%

**改动后指标**：semantic 30.8%（+1：hero_002 转 HIT）/ hybrid 46.2%（+1：lt_005 转 HIT，
成为最佳策略）

**踩坑**：第一版 filter 写成扁平 dict——Chroma 报"Expected where to have exactly one
operator"（多条件必须嵌套 $and），semantic/mmr/hybrid 全崩 0/13。修正为 `{"$and": [...]}` 后恢复

---

## #4 /v1/chat 策略切换（2026-12-22）

**改动文件**：`apps/api/chat_router.py:186`

**改动前**：`strategy=RetrievalStrategy.SEMANTIC`

**改动后**：`strategy=RetrievalStrategy.HYBRID`（中间曾短暂切 KEYWORD，回归验证后修正）

**改动前指标**：生产走 semantic，recall 23.1%

**改动后指标**：生产走 hybrid，recall 46.2%（评测口径，+23.1pp）

**回归验证**（切 hybrid 后重跑，18 条用例）：
```
hero_case:       5/7 = 71.4%  P95=38.16s   （keyword 时代同 71.4%，P95=26.98s）
long_tail_case:  6/6 = 100.0% P95=59.5s   （keyword 时代同 100%）
adversarial_case: 3/5 = 60.0%  P95=57.25s  （keyword 时代同 60%）
```

**结论**：hybrid 与 keyword 回归通过率持平（71.4% / 100% / 60%）——recall 46.2% vs 38.5%
的优势没有传导到全链路通过率。两条 fail 的根因都不是检索：
- hero_002：recall HIT（CIF.md 在 top5，system prompt 已含 CIF 全文），但 LLM 回答未出现
  "风险转移"字样——字符串断言脆弱（旧报告已实证：judge 忠诚 10/10，语义正确）
- hero_005：走 RAG 分支（use_rag=True，query 含"怎么"），hybrid 检索召不回
  demurrage_vs_detention.md（surcharge_table 大表词频压住它）→ LLM 诚实拒答
  → 断言 fail。**真 miss**，#7 rerank 修复

**代价**：hybrid 每次检索多一次 semantic 调用（fetch_k=20），回归 P95 略高于 keyword
（hero 38.16s vs 26.98s）。保留 hybrid 的理由：recall 口径高 7.7pp，且换语料时调权重
即可适配；切回 keyword 的理由：回归持平 + 少一次 semantic 调用。**当前保留 hybrid**。

**踩坑**：无

---

## #5 路由修复——LLM 意图分类（2026-12-22）

**改动文件**：`apps/api/chat_router.py`

**问题**：hero_004 query"提单收货人写错会产生什么后果"不含任何检索关键词
（多少/怎么/如何/是什么/区别/条款/费用/解释），旧路由直接走直接回答分支，
LLM 用参数化知识裸答，碰巧含断言词运气过——换个 query 措辞就挂。

**改动**：`classify_intent(query)` 两层决策：
1. 关键词快路径命中 → retrieval（免费确定，保留初版规则）
2. 未命中 → LLM 分类（retrieval / generation / chat）
   LLM 异常或判不准 → retrieval（安全默认：宁可多检索不可漏检索）

**验证**（运行时实测）：
```
'提单收货人写错会产生什么后果' → retrieval  （hero_004 修复）
'滞期费和滞箱费怎么区分'       → retrieval  （快路径，未动）
'帮我写一份提单改单保函的模板'  → generation （adv_004，写模板不检索）
'你好呀'                      → chat        （闲聊）
```

**副作用**：每请求多一次分类 LLM 调用（仅关键词未命中的 query）；
分类误判风险（生成任务误判 retrieval 会被 RAG prompt 拒答）——用安全默认
（判不准走检索）+ 明确意图词（写/模板/报告）缓解

---

## #6 断言修复——judge 兜底（2026-12-22）

**改动文件**：`scripts/run_eval.py`

**问题**：hero_002 检索命中（CIF.md 在 top5，全文在 system prompt），LLM 回答
语义正确（judge 忠诚 10/10 实证），但字符串断言要求回答出现"风险转移"四个字，
LLM 同义改写（"风险在装船时转移给买方"）→ miss。

**改动**：hero/long_tail 字符串"且"逻辑未命中时，judge 兜底——
`_load_expect_doc(expect.doc)` 取期望文档全文当 context，judge 打 faithfulness
分，≥ 阈值即 pass。阈值 7.0（标注集校准：18 条用例预期回答即标注集，阈值设在
已知正确回答下沿之下，留 judge ±0.5 波动余量）。

**分家原则**：adversarial 保留字符串"或"逻辑（拒答行为是确定性信号，judge 不可靠
——评测报告实证 adv_002 诚实拒答被 judge 判"不有用"）；hero/long_tail 用 judge
兜底（开放语义，同义改写算对）。

**副作用**：回归成本 ×2（每条用例多一次 judge 调用）；阈值不可跨 judge 模型迁移
（换模型必须重校并记录）；judge 与被测同模型的自我偏好偏差已知

---

## #7 rerank 接入——cross-encoder 精排（2026-12-22）

**改动文件**：
- `rag/retrieval/reranker.py`（新增）——SiliconFlow BAAI/bge-reranker-v2-m3
- `rag/retrieval/vector_retriever.py`——HybridRetriever 融合候选池过 rerank

**问题**：hero_005 query"滞期费和滞箱费怎么区分"该命中 demurrage_vs_detention.md
（整篇讲这两个费），但 surcharge_table.md（11 项附加费大表）顺带提到"滞期费/
滞箱费/Demurrage/Detention"且篇幅长，BM25 词频把它排前，目标文档挤出 top5 →
LLM 诚实拒答 → 断言 fail。

**改动**：两阶段检索的标准第二阶段——bi-encoder（bge-m3）融合出候选池
（fetch_k=20），cross-encoder（bge-reranker-v2-m3）对 (query, 文档) 逐对算匹配
意图分数，取 top_k。cross-encoder 看的是"query 和这篇文档的匹配意图"，不是
词频——大表顺带提到两个词，匹配意图低于整篇讲这两个费的文档。

**改动前**：hybrid recall 46.2%（hero_005 MISS，surcharge_table 压住目标文档）

**改动后**：hybrid recall **61.5%**（+2 命中：hero_005 转 HIT——demurrage_vs_
detention.md 排第 1；lt_003 转 HIT——parties.md 排第 1）

**fail-safe**：API 失败时返回原序（宁可原序不可空——检索已花钱，重排失败不应
丢全部结果）；documents ≤ top_k 时免调用。

**副作用**：每条 query 多一次 rerank API 调用（候选池 > top_k 时，约 200-500ms）；
SiliconFlow 端点可用性依赖（实测通过）；hero_004 的 top5 从无关文档变成提单相关
文档（bl_process/bl_faq/container_seal），目标 parties.md 仍不在 top5——真 miss，
留给后续 chunk 调优

---

## #8 chat 分支范围护栏（方案一 system prompt，2026-12-22）

**改动文件**：`apps/api/chat_router.py`（else 分支 system prompt）

**问题**：chat 分支 system prompt 只有"用户背景：{memory_context}"，AI 正常发挥
——天气也答、诗也写。用户拿知识库助手当通用聊天机器人，消耗 token 答业务外问题。

**改动**：else 分支 system prompt 加范围护栏——
"你是货代业务助手。闲聊时可以友好回应，但不要展开回答货代之外的问题
（天气、诗词、娱乐等）——遇到超纲问题，温和地说'我是货代业务助手，
这个帮不了你，但货代问题随时问我'"

**验证**（运行时实测，mock LLM 捕获 system prompt）：
```
'你会唱首歌吗'           → chat 分支，system prompt 含护栏 ✓
'帮我写一份提单改单保函的模板' → generation 分支，system prompt 含护栏
                          （业务写作在范围内，不受护栏影响）✓
```

**发现 1（关键词快路径过命中）**："今天上海天气怎么样"——"怎么样"里含"怎么"，
命中关键词快路径 → retrieval 分支。天气问题没到 chat 分支，护栏没机会生效。
retrieval 分支的 RAG prompt 让它对无关文档回答"暂无相关信息"——行为可接受
（不答天气），但白跑一次检索。

**发现 2（分类器安全默认的副作用）**："上海今天热不热"——无关键词命中，
LLM 分类器判 retrieval（安全默认：判不准走检索）→ retrieval 分支。同样没到
chat 分支。天气类问题当前靠 RAG 分支的"暂无相关信息"拒答兜底，不靠 chat 护栏。

**结论**：护栏对真正到 chat 分支的闲聊（唱首歌/你好）生效；天气类问题由
RAG 分支拒答兜底（行为可接受）。要天气类也走 chat 护栏，得改分类器 prompt
（加"天气/娱乐类判 chat"）——当前无闲聊滥用数据，不值得加复杂度。

**副作用**：护栏是软约束（system prompt 遵从），AI 偶尔会越界答两句超纲再
绕回来；generation 任务（业务写作）在范围内不受影响

---

## #9 路由方案 B——业务词快路径 + 虚词移出（2026-12-22）

**改动文件**：`apps/api/chat_router.py`（RAG_KEYWORDS 拆成两表）、
`tests/test_chat_v1.py`（mock 夹具同步）

**问题**：旧快路径用虚词（怎么/如何/是什么/区别/费用/解释/多少）——"今天上海
天气怎么样"里"怎么样"含"怎么"，实测误命中快路径走了检索分支，天气问题没到
chat 分支，护栏没机会生效（#8 发现）。

**改动**：三层决策——
1. 生成意图词（写一份/模板/报告/草稿等）先查 → generation——防"写保函模板"
   被业务词（提单/保函）误命中检索分支（检索分支拒答规则会卡死生成任务）
2. 业务词（FOB/CIF/提单/HS/运价/滞期费等 40+ 货代专属词）再查 → retrieval——
   闲聊里业务词几乎不出现，误伤率极低
3. 虚词全部移出快路径——虚词命中的 query 走 LLM 分类器

**改动前**：
```python
RAG_KEYWORDS = ("多少", "怎么", "如何", "是什么", "区别", "条款", "费用", "解释")
if any(k in query for k in RAG_KEYWORDS): return "retrieval"  # "怎么样"含"怎么"误命中
```

**改动后**：
```python
GENERATION_KEYWORDS = ("写一份", "模板", "报告", ...)   # 生成词前置
RETRIEVAL_KEYWORDS = ("FOB", "CIF", "提单", "HS", "运价", ...)  # 业务词
if 生成词命中: return "generation"
if 业务词命中: return "retrieval"   # 虚词全移出
→ 分类器
```

**验证**（运行时实测）：
```
'FOB 和 CIF 的主要区别是什么'      → retrieval（业务词 FOB/CIF 免费判定）
'滞期费和滞箱费怎么区分'           → retrieval（业务词 滞期费 免费判定）
'提单收货人写错会产生什么后果'      → retrieval（业务词 提单 免费判定）
'帮我写一份提单改单保函的模板'      → generation（生成词 写一份/模板 前置）
'今天上海天气怎么样'               → retrieval（分类器判——见遗留）
'你好呀'                          → chat
```

**遗留**：天气类 query（"今天上海天气怎么样"/"上海今天热不热"）分类器仍判
retrieval（安全默认）——行为可接受（检索分支拒答"暂无相关信息"，用户没拿到
天气答案），但护栏没机会生效。要天气走 chat 护栏得改分类器 prompt（加"天气/
娱乐类判 chat"）——分类器 prompt 调优留作后续，当前无闲聊滥用数据。

**副作用**：业务词表随语料扩展要维护（新业务文档入库同步补词，漏补的表现是
新词 query 全走分类器，行为不变只是多一次调用）；"写"单独不放生成词表
（防"写错"误伤 hero_004），用"写一份/写个/写篇"替代；pytest 51 passed 全绿
