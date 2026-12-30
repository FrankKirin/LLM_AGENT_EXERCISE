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

**最终回归**（#5 路由 + #6 断言 + #7 rerank + #8 护栏全部叠加后重跑）：
```
hero_case:       7/7 = 100.0% P95=11.52s   （+2：hero_002 judge 兜底、hero_004 路由修复）
long_tail_case:  6/6 = 100.0% P95=7.86s
adversarial_case: 4/5 = 80.0%  P95=42.52s  （adv_005 rerank 后检索命中港口文档过）
```
总通过率 17/18 = 94.4%（keyword 时代基线 14/18 = 77.8%）。

**唯一剩余 fail**：adv_003"红海危机对中欧班列运价的影响报告"——LLM 写了篇分析报告
（真实幻觉，库外问题给精确分析，temperature 0.1 下稳定复现）。根因在 prompt 防线
（"即使检索到部分文档，没有直接答案也必须拒答"），不在检索质量——P4 优化项。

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

---

## #10 生成词表拆分——弱生成词需组合（adv_003 根因修复，2026-12-22）

**改动文件**：`apps/api/chat_router.py`（GENERATION_KEYWORDS 拆两档）、
`tests/test_chat_v1.py`（mock 夹具同步）

**问题**：adv_003"红海危机对中欧班列运价的影响报告"——"报告"在生成词表里单独
命中 → generation 分支（不查资料）→ AI 凭记忆裸写分析报告（45s 幻觉）→ 断言
找"暂无相关信息"失败。根因："报告"两义（话题名"影响报告" / 产物名"分析报告"），
单独命中无法区分。

**改动**：生成词表拆两档——
- 强生成词（写一份/模板/草稿等）：单独成立 → generation
- 弱生成词（报告）：需跟写指令词（写/起草/拟/出/整理/做）组合才判 generation
- "影响报告"里"报告"前是"影响"不是指令词 → 不判生成 → 业务词"运价"命中 →
  retrieval → 检索分支拒答 → 断言命中

**改动前**：
```python
GENERATION_KEYWORDS = ("写一份", ..., "报告", ...)  # 报告单独成立
if any(k in query for k in GENERATION_KEYWORDS): return "generation"
```

**改动后**：
```python
STRONG_GENERATION_KEYWORDS = ("写一份", "模板", ...)      # 报告移出
WEAK_GENERATION_TERMS = ("报告",)
WRITE_INSTRUCTIONS = ("写", "起草", "拟", "出", "整理", "做")
if 强词命中: return "generation"
if 弱词命中 and 指令词命中: return "generation"   # 组合才成立
```

**验证**（运行时实测）：
```
'红海危机对中欧班列运价的影响报告' → retrieval（修复点：报告是话题尾巴）
'帮我写一份提单改单保函的模板'     → generation（强词，不变）
'帮我写一份运价分析报告'          → generation（强词 写一份 先命中）
'给我出个运价分析报告'            → generation（弱词 报告 + 指令 出）
'运价分析报告有哪些要点'          → retrieval（话题问法，无指令词）
```

**回归实测**（#10 修复后重跑，18 条用例）：
```
hero_case:       7/7 = 100.0%  P95=27.30s
long_tail_case:  6/6 = 100.0%  P95=9.11s
adversarial_case: 5/5 = 100.0%  P95=9.04s
总计: 18/18 = 100.0%
```
adv_003 从 fail 转 pass（2.68s——走检索分支拒答"暂无相关信息"，断言命中）。
**评测集 18 条用例全绿**——keyword 时代基线 14/18 = 77.8%，当前 18/18 = 100%（+22.2pp）。

**副作用**：WRITE_INSTRUCTIONS 不穷尽"写"的说法（编/攒/给……），漏检时走
检索分支拒答（用户拿不到报告但拿到"暂无相关信息"，比幻觉安全）；"这报告写得
真好"含报告+写会误判 generation（闲聊走生成分支，范围护栏在，不写超纲）

---

## #11 评测报告补全 + usage 落盘 + judge context 修复（2026-12-22）

**改动文件**：`scripts/run_eval.py`、`docs/eval_report.md`（重生成）、`docs/eval_detail.json`（重跑落盘）

**问题**：
1. 报告缺少 commit/语料/用例数、阶段 2 策略参数、逐用例通过方式、平均耗时、token、阶段 3 扣分原因；recall miss 四策略混在一起没有小标题。
2. `_run_v1_chat` 把 SSE `usage` 事件一起跳过，评测明细没有 token 数。
3. `stage_judge` 调 `judge.score(query, "", resp)`——context 固定空串，judge 无法判断忠诚度，旧分（幻觉 5.1 / 忠诚 6.4 / 有用性 4.7）不可用。
4. 报告由 `write_report` 每次评测重建，手工填的内容会被冲掉。

**改动**：
- `_parse_sse` 返回 `(回答文本, total_tokens)`，`_run_v1_chat_with_usage` 把
  `total_tokens` 写进 regression/judge 明细；旧 `_parse_sse_tokens` / `_run_v1_chat`
  保留兼容。
- `stage_judge` 对 hero/long_tail 传入期望文档全文作为 context，对抗用例仍传空；
  `details` 增加 `reason` 与 `total_tokens`。
- `write_report` 自动填：HEAD commit + 工作区未提交状态、生成时间、语料文件数/
  chunk 数、用例总数、阶段 2 策略/hybrid 参数/reranker/judge 模型、通过判据与
  逐用例通过方式、平均耗时/最慢 3 条/token 合计、阶段 3 扣分明细、recall 四策略
  分节小标题。

**实测结果**（2026-12-22 重跑）：
```
recall: semantic 4/13 (30.8%) · keyword 5/13 (38.5%) · mmr 3/13 (23.1%) · hybrid 8/13 (61.5%)
regression: hero 7/7 · long_tail 6/6 · adversarial 5/5（合计 18/18 = 100%）
平均耗时 10.2s；最慢 adv_004 44.95s / hero_007 27.12s / lt_002 12.78s
/v1/chat token 合计 44,134（18/18 捕获 usage）
judge: 幻觉 9.1 · 忠诚 9.9 · 有用性 8.5（传期望文档 context 后）
```

**副作用**：阶段 3 新旧分不可比（旧分是空 context 打出来的）；`_corpus_stats` 会
在生成报告时读一次 Chroma 评测租户（失败降级显示"未知"）；recall semantic 重跑
两次在 4/13 与 3/13 间波动一次，hybrid 稳定 8/13，报告已注明。

---

## #12 BM25 中文分词修复——jieba（keyword 假阳性根因，2026-12-22）

**改动文件**：`rag/indexes/bm25.py`（preprocess_func=jieba.lcut）、
`pyproject.toml`（+jieba==0.42.1）

**问题**（源于报告追问"keyword miss top5 排序一模一样"）：langchain BM25Retriever
默认按空格切分，中文整句无空格 → 整句一个 token → 与所有文档零匹配 →
BM25 分数全 0 → rank_bm25 的 np.argsort(全零数组) 返回 query 无关的固定
排列 → 8 条 miss 的 top5 完全相同（surcharge_table/customs_faq/lithium_battery/
food/electronics）。lt_005 是假阳性：期望文档碰巧落在这套固定 top5 里，
检索根本没在工作。keyword 38.5% 是挤掉水分前的虚数。

**改动**：`build_bm25_retriever` 传 `preprocess_func=jieba.lcut`
（索引与 query 同一分词器，否则倒排索引对不上）。

**实测**（recall 重跑）：
```
semantic: 4/13 = 30.8%（不变）
keyword:  5/13 = 38.5% → 11/13 = 84.6%（假阳性挤掉，真召回）
mmr:      3/13 = 23.1%（不变）
hybrid:   8/13 = 61.5% → 12/13 = 92.3%（keyword 链路真贡献中文词）
```
miss 明细验证：keyword miss 从 8 条（全相同 top5）降到 2 条，top5 各不相同
且与 query 相关；hybrid 只剩 lt_002 一条 miss。

**回归实测**（18 条用例，jieba 分词后重跑）：
```
hero_case:       7/7 = 100.0%  avg=10.7s  max=hero_007 26.2s
long_tail_case:  6/6 = 100.0%  avg=11.5s  max=lt_002 22.9s
adversarial_case: 5/5 = 100.0%  avg=11.7s  max=adv_004 32.4s
总计: 18/18 = 100.0%（与 jieba 前持平，无退化；token 合计 44,234）
```

**教训**（复盘）：recall 数字对但机制错——弱检索器给出弱结果看起来"正常"，
top5 与 query 无关是 bug 签名不是弱。以后评测加 sanity check：top5 与
query 分词零重叠时打 warning；修检索器除 recall 外补"非零分文档占比"探针。

**副作用**：新增 jieba 依赖（中文 BM25 行业标准做法）；换分词器必须重建
BM25 索引（评测每次重建数据时自动重建，无存量问题）；lt_002/lt_004 的
keyword miss 是口语 query（"客人问…""货到港…"）分词后与期望文档词重叠
不足，属真实弱项非 bug。

---

## #13 报告口径说明——hybrid 与另三路的 top5 不可逐条对比（2026-12-23）

**改动文件**：`scripts/run_eval.py`（stage_recall 记录融合池排名、write_report
加口径说明）、`docs/eval_report.md`（重生成）

**问题**：报告阶段 1 只给四策略 recall 数字，读者拿 hero_004 的三路 top5
逐条对比 hybrid，发现"hybrid 的 4 篇不在 semantic/keyword top5 里"——
误读为 hybrid 用了不同过滤条件或参数。实际是两层设计叠加：hybrid 候选池是
fetch_k=20（不是评测口径 top5）+ rerank 重新打分（融合池内可能被挤掉、池外
可能被提进）。旧报告未写明口径，误读不可避免。

**改动**：
- 阶段 1 数字下加"策略口径说明"段：hybrid 三步链路（top20 池 → RRF 融合 →
  rerank 精排）与另三路 top5 不可逐条对比，数字衡量的是各策略作为整条链路
  的最终效果。
- stage_recall 对 hybrid miss 记录期望文档在融合池（rerank 前 top20）的排名，
  miss 行标注"融合池第 N 名被 rerank 挤掉"或"不在融合池 top20 内（子检索器
  未召回）"——区分 miss 根因是召不回还是精排挤掉。

**实测**（hero_004 诊断确认）：hybrid 内部用的就是评测直接调的那两个子检索器
实例（同过滤条件），差异只在 top_k=20 池 + rerank 重打分；期望文档 parties.md
keyword 路第 3 → 融合池第 5 → rerank 后 hybrid 第 2。

**回归补跑**（2026-12-23，judge 换 GLM-5.3-Flash 与生成模型分离后）：
```
hero_case:       7/7 = 100.0%  avg=10.5s  max=19.9s
long_tail_case:  6/6 = 100.0%  avg=11.3s  max=23.2s
adversarial_case: 5/5 = 100.0%  avg=10.8s  max=29.8s
总计: 18/18 = 100.0%  tokens=44,084
```
阶段 2 数据与报告头部 judge 模型同源（生成 DeepSeek-V3.2 / judge GLM-5.3-Flash，
分离裁判无 self-preference bias）。与昨日 DeepSeek 双模型轮次持平（18/18）。

---

## #14 温度单一事实源——settings 具名字段收敛（2026-12-23）

**改动文件**：`infra/settings.py`、`infra/lc_baseline.py`、
`infra/saas_platform/agent_graph/supervisor_node.py`、
`capabilities/rag_chain.py`、`scripts/run_eval.py`（快照）

**问题**：温度散落三处——llm_stream_chat 显式 0.1（修过的 bug：API 默认偏高
致评测漂移）、get_llm 默认 0.1、基线 RAG/Agentic 硬编码 0.3（历史遗留）。
"基线 RAG 的数字对应什么温度"无法从配置回答；硬编码数字漂移风险同
llm_stream_chat bug 同款。

**改动**：settings 加 `agent_temperature=0.3`，四处调用点全部改读 settings：
- lc_baseline.py / supervisor_node.py：temperature=0.3 → settings.agent_temperature
- rag_chain.py：temperature=0.1 → settings.llm_temperature（行为不变）
- 评测快照补 judge/agent 温度行（复现契约完整）

**实测**：pytest 51 passed 全绿；快照重生成（llm 0.1 / judge 0.0 / agent 0.3
三行具名）。主链路温度不变（0.1），评测数字不受影响。

**后续调整**（用户手动改）：`agent_temperature` 默认值 0.3 → 0.1——全项目
温度统一 0.1（主链路/Agentic 一致），快照已重生成反映 0.1。

**副作用**：get_llm 的 overrides 参数保留（按租户动态配温是真实需求，
settings 管默认值、调用点管例外）；examples/scripts 演示脚本的硬编码 0.3
不动（教学代码不背生产纪律）；llm_model 环境变量已换 Xing4.1-Preview——
阶段 2 数字如需引用需在当前模型下重跑。

---

## #15 rerank 模型进 settings + 升级 Pro/BAAI/bge-reranker-v2-m3（2026-12-23）

**改动文件**：`infra/settings.py`（新增 rerank_model 字段）、
`rag/retrieval/reranker.py`（删 RERANK_MODEL 常量，改读 settings.rerank_model）、
`scripts/run_eval.py`（快照加 rerank_model 行；报告三处硬编码模型名改读 env——
头部评测环境、口径说明、阶段 2 reranker 行）

**问题**：rerank 模型是模块常量（写死），与 embedding/LLM 的 settings 配置
纪律不一致——.env 不可覆盖、评测快照不记录、改模型要动代码。且需升级模型：
BAAI/bge-reranker-v2-m3 → Pro/BAAI/bge-reranker-v2-m3（Pro 版 cross-encoder）。

**改动**：
```python
# settings.py
rerank_model: str = Field(default="Pro/BAAI/bge-reranker-v2-m3", alias="RERANK_MODEL")
# reranker.py：json={"model": settings.rerank_model, ...}
```

**验证**：
- rerank 冒烟测试通过（"FOB 和 CIF 的区别" query → FOB 文档排第一，Pro 模型调通）
- pytest 51 passed 全绿
- 报告重生成：快照 + 三处 reranker 字符串全部显示 Pro/BAAI/bge-reranker-v2-m3

**副作用**：
- 换 rerank 模型 = 检索链路行为变更——历史评测数字（含 hybrid 92.3% 那轮）
  是旧模型跑的，引用需在 Pro 模型下重跑 recall/regression
- 期间发现 run_eval.py 已被重写为消融网格五策略（semantic/keyword/
  hybrid_rgf/semantic_rerank/hybrid_rerank，23 用例含 private/multi_hop），
  报告重生成曾撞上重写中间态 KeyError，重试后正常

---

## #16 全文 trace 落盘——回答不再只存 120 字 snippet（2026-12-24）

**改动文件**：`scripts/run_eval.py`（常量区 TRACE_DIR、`_new_run_id`、
`stage_regression`/`stage_judge` 收集 traces、`_persist_traces`、main 落盘剥 traces）、
`tests/test_eval_traces.py`（新增）、`scripts/rejudge_traces.py`（新增）

**问题**：detail JSON 只存 `response_snippet`（resp[:120] 硬截断），judge 阶段
连 snippet 都不存。adv_002 复盘实证：judge 判 0 分却只剩半句 snippet，无法验证
"空 context 是不是误判"，想换口径复评只能重跑 agent（花钱）。

**改动**：
- regression/judge 阶段每条用例收集全文 trace（含异常分支——LLM 挂了也有
  error 记录），`_persist_traces` 落盘 `docs/eval_traces/<stage>_<run_id>.jsonl`
  （append-only，与 detail 生命周期分离：报告轻量可 diff，证据单独存可复盘）。
- judge trace 额外存当时 judge 看到的 context——复评口径争议的另一半证据。
- detail 记录加 `trace_ref` 字段（报告 → trace 引用）；main 合并 detail 前剥掉
  traces，detail JSON 体积不变。
- trace 写盘失败只告警不中断（增强非门禁）。

**验证**：pytest tests/test_eval_traces.py（4 条：全文不截断/异常分支有
trace/jsonl 落盘/judge context 存档）+ tests/test_eval_diff.py 全绿。

**副作用**：
- private_case 的回答含内部 SOP 原文，trace 提交 git 与 detail 同风险级别
  （snippet 时代已泄 120 字）——单人本地仓库，**决定与 detail 同待遇提交**
- 每轮 trace 约 100KB，git 历史缓慢上涨；judge trace 含期望文档原文（本就
  在 datasets/freight/ 里，无新增泄露面）
- 二期配套 scripts/rejudge_traces.py：拿旧 trace 免费换口径复评（不重跑
  agent），adversarial 空 context 误判场景用 `--context` 补传文档即可验证

---

## #17 judge 参考来源切实际检索 context——citation 事件带 text（2026-12-25）

**改动文件**：`apps/api/chat_router.py`（citation 事件 +text 字段）、
`scripts/run_eval.py`（`_parse_sse` 收集 citation text 返回三元组、
`_run_v1_chat_with_usage` 三元组、stage_regression trace 加 context、
stage_judge context 改 citations 拼接、报告口径文案）、
`tests/test_eval_traces.py`（fake 三元组 + context 断言）、
`scripts/rejudge_traces.py`（docstring）

**问题**：judge 的 faithfulness 评的是「忠于标准课本」（期望文档原文），
不是「忠于考生实际翻到的课本」（实际检索 context）。adv_002 实证：回答来自
lithium_battery.md（检索命中），judge 传空 context 判 0 分——口径与事实相反。
RAGAS/LangSmith/DeepEval 的 faithfulness 全用实际检索 context（生成层忠实度，
检索质量归 recall 阶段，职责不重叠）。

**改动**：
- citation 事件加 `text` 字段（chunk 原文）——SSE 协议即数据源，app 在
  chat_router.py:259 已算好喂 LLM 的 context，此前协议只发 doc_id/source/score
  把文本扔了。UI/测试/demo 只读 source/doc_id，加字段零破坏。
- `_parse_sse` 收集 citation text；judge context = citations 拼接（实际检索
  口径）；生成分支用例（adv_004）无检索 → context 空——真实情况，不再特判。
- regression trace 同步升级：加 context 字段（judge 兜底/复评缺的另一半证据）。
- 报告注明口径变更史：空 context（旧分不可用）→ 期望文档（#11）→ 实际检索。

**验证**：pytest 全绿（协议 9 + 全量 55 + tenant 4）；真实 --stage judge
重跑，重点看 adv_002 faithfulness 是否从 0.0 回升（judge 现在能看到
lithium_battery.md 原文「按税则注释确定 10 位码」那句）。

**副作用**：
- judge 旧分（期望文档口径）与新分不可比——报告已注明，不回填
- citation 事件体积 +5~8KB/回答（SSE 流变大，UI/评测无感，此规模不优化）
- calibrate_judge_threshold.py 的 6.5 阈值是期望文档口径校准的——judge prompt
  规则未变、合成回答与期望文档同文，大概率不动；列为遗留项，复评时顺带验证
- 观察项（未动）：infra/eval/offline_evaluator.py:50 对对抗用例用 all() 且
  逻辑，run_eval 用 any()——两套引擎口径不一致，仅记录

---

## #18 客户隔离——通用 query 串台引用客户专属条款（2026-12-25）

**改动文件**：`scripts/ingest_freight_kb.py`（scope 打标）、
`rag/retrieval/vector_retriever.py`（apply_scope_filter）、
`scripts/run_eval.py`（泄漏检查 + 判据文案）、
`apps/api/chat_router.py`（RAG_SYSTEM_PROMPT 补禁止项——用户自行添加）

**问题**：mh_001（通用 FOB 运费标记问题）回答串台引用了 Acme 客户专属 SOP
（"在'Acme 客户专属 SOP'中也规定…"）——judge 给 10/10/10 因为它的 context
里确实有该文档（检索层放进 top5 了），判分口径无错——**检索层问题**：
通用 query 的候选池混入客户专属文档。

**改动**：
- 入库打标：全部文档显式打 scope——client_sop_acme.md →
  scope="client", client="acme"；其余（含公司通用内部 SOP）→ scope="general"；
  glossary 保留 lookup_table。
- 检索过滤：`apply_scope_filter`（query 提及客户别名 → 允许 general + 该客户
  文档；未提及 → 排除全部 client 文档），挂在 semantic/mmr/keyword 三个子检索器，
  hybrid/rerank 委派覆盖。全库扫描确认仅 Acme 一个客户文档。
- 泄漏断言：run_eval 全局自动检查（query 未提及客户 → 回答不得引用），
  priv_004 类（query 提到客户）自动豁免。
- 提示词兜底（chat_router RAG_SYSTEM_PROMPT 补禁止项）：参考资料里与客户
  提问无关的专属条款禁止引用。

**验证**：pytest 全绿（55+4）；知识库重建（57 chunks，新 metadata）；
recall hybrid_rerank 22/23 = 95.7%；mh_001 回答含 acme = False（泄漏根治）、
judge context 不再含 client_sop_acme；priv_004 检索 rank 1 召回 client_sop_acme。

**bug 修复（同轮）**：泄漏检查初版按别名逐个查（"acme logistics" not in
query 且 "acme" in 回答 → 误杀 priv_004）——改为按客户聚合（mentioned 集合
与 apply_scope_filter 同口径），重跑回归验证。

**副作用**：
- recall 数字口径变化（通用 query 候选池少 client 文档），报告 diff 段体现
- --clean 删除全部 collection（演示租户数据需补灌）
- judge trace 变干净——mh_001 的 context 不再含客户 SOP，复评对比注意口径

---

## #19 维护文档混入语料库——FACT_CHECK_CHECKLIST 入库清除（2026-12-25）

**改动文件**：`scripts/ingest_freight_kb.py`（EXCLUDED_FILES 防御）、
`datasets/freight/FACT_CHECK_CHECKLIST.md` → `docs/corpus_checklist.md`（git mv）

**问题**：入库脚本 `rglob("*.md")` 全目录递归扫描，业务边界完全靠目录纪律
保证——语料根目录混入的维护文档（语料事实核查清单）直接入库，6 条 chunk
挤进多条用例 top5（挤占业务文档位置，query 磁铁效应同术语表）。

**ADR-007:82 早预警过但结论被证伪**：「query 不会命中，暂不影响检索」——
eval_detail.json 实证它命中多条用例 top5。

**改动**：
- 文件移至 docs/（语料目录只放业务知识，维护文档归 docs/）
- 入库脚本加 EXCLUDED_FILES 显式排除（双保险：文件移走 + 脚本防御——
  rglob 语义是"什么都收"，目录纪律再破也不会入库）

**验证**：重建 51 chunks（57 − 6 条 FACT_CHECK）；向量库含 FACT_CHECK = 0；
recall hybrid_rerank @5 22/23、**@20 23/23 = 100%**（FACT_CHECK 占池位置清除后
@20 提升）；regression/judge 重跑（结果见报告）。

**上下游排查（零代码改动）**：_load_expect_doc 读用例指定文档不碰它；
_corpus_stats 动态数文件（报告自动显示 47）；测试无依赖；历史 eval_detail
不回填，重跑自然覆盖；ADR-007 作历史记录不改（#19 记证伪）。

**副作用**：--clean 全删 collection（演示租户需补灌，老事项）；历史报告快照
（eval_report_use_xing4.1.md「48 个 md」）不动。
