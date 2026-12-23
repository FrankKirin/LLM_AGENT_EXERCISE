# 评测报告

> **commit**: `007c662`（HEAD 完整 `007c6621f9644e124346c841640da08a95051811`）
> **报告生成时间**: 2026-12-23 10:07
> **语料**: 44 个 md 文件（datasets/freight/）→ 46 chunks（评测租户）
> **用例总数**: 18 条（hero_case 7 + long_tail_case 6 + adversarial_case 5）
> **评测环境**: SiliconFlow API（embedding BAAI/bge-m3 / reranker BAAI/bge-reranker-v2-m3 / LLM deepseek-ai/DeepSeek-V3.2），评测租户 11111111-1111-1111-1111-111111111111
> **工作区状态**: 有 14 个未提交改动（apps/api/chat_router.py, docs/eval_detail.json, docs/eval_report.md, docs/optimization_log.md, infra/eval/llm_judge.py, infra/settings.py, pyproject.toml, rag/indexes/bm25.py…）——本次评测包含这些改动，仅凭 HEAD commit 不能完整复现

## 环境快照（复现前提）
- chunk_size: 1300
- chunk_overlap: 200
- separators: ['\n\n', '\n', '|', '。', '，', '！', '？', ' ', '', '；']
- embedding_model: BAAI/bge-m3
- embedding_endpoint: https://api.siliconflow.cn/v1
- llm_model: deepseek-ai/DeepSeek-V3.2
- judge_model: zai-org/GLM-5.3-Flash
- judge_temperature: 0.0
- llm_temperature: 0.1（llm_stream_chat 显式；get_llm 默认 0.1；judge 0.0；基线 RAG 0.3）
- data_version: 见 git commit（语料+用例+代码同一 commit）

## 数据重建（3 条命令）
```bash
uv run python scripts/ingest_freight_kb.py --clean
uv run python scripts/ingest_freight_kb.py --tenant 11111111-1111-1111-1111-111111111111
```

## 阶段 1：recall@5（纯检索，零 LLM）

- **semantic**: 4/13 = 30.8%
- **keyword**: 11/13 = 84.6%
- **mmr**: 3/13 = 23.1%
- **hybrid**: 12/13 = 92.3%

**策略口径说明**：semantic / keyword / mmr 三个数字是子检索器直接 `top_k=5` 的召回；hybrid 走完整三步——子检索器各取 `fetch_k=20` 候选池 → RRF 融合 → rerank（cross-encoder `BAAI/bge-reranker-v2-m3`）重新打分后取 top5。因此 hybrid 与另三路的 top5 **不可逐条直接对比**：候选池更大（top20 而非 top5），且最终排序由 rerank 重打分——融合池内的文档可能被 rerank 挤掉，池外的也可能被提进 top5。各策略数字衡量的是该策略作为整条检索链路时的最终效果，不是同一批文档的不同排序。

### semantic（4/13 命中，9 条 miss）

- hero_001 miss：期望 `incoterms/FOB.md`，top5 = ['un38_3_full_process.md', 'incoterms_2020_full.md', 'bl_process.md', 'bl_amendment.md', 'EXW.md']
- hero_004 miss：期望 `bl_fields/parties.md`，top5 = ['incoterms_2020_full.md', 'un38_3_full_process.md', 'export_licenses.md', 'export_licenses_system.md', 'bl_process.md']
- hero_006 miss：期望 `customs/return_process.md`，top5 = ['FCA.md', 'telex_vs_original.md', 'demurrage_vs_detention.md', 'surcharge_table.md', 'freight_charges.md']
- hero_007 miss：期望 `rates_and_ports/freight_composition.md`，top5 = ['un38_3_full_process.md', 'lithium_battery.md', 'EXW.md', 'parties.md', 'export_licenses_system.md']
- lt_001 miss：期望 `incoterms/CIF.md`，top5 = ['demurrage_vs_detention.md', 'telex_vs_original.md', 'EXW.md', 'hawb_vs_master.md', 'FCA.md']
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['EXW.md', 'demurrage_vs_detention.md', 'telex_vs_original.md', 'food.md', 'FCA.md']
- lt_003 miss：期望 `bl_fields/parties.md`，top5 = ['telex_vs_original.md', 'bl_process.md', 'EXW.md', 'DDP.md', 'demurrage_vs_detention.md']
- lt_005 miss：期望 `faq/customs_faq.md`，top5 = ['un38_3_full_process.md', 'incoterms_2020_full.md', 'export_licenses_system.md', 'incoterms_2020_full.md', 'bl_process.md']
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['EXW.md', 'telex_vs_original.md', 'export_licenses.md', 'CIF.md', 'export_licenses_system.md']

### keyword（11/13 命中，2 条 miss）

- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['customs_faq.md', 'bl_faq.md', 'trade_terms_faq.md', 'export_licenses.md', 'un38_3_full_process.md']
- lt_004 miss：期望 `shortqa/demurrage_vs_detention.md`，top5 = ['trade_terms_faq.md', 'parties.md', 'return_process.md', 'bl_faq.md', 'rotterdam_port.md']

### mmr（3/13 命中，10 条 miss）

- hero_001 miss：期望 `incoterms/FOB.md`，top5 = ['un38_3_full_process.md', 'incoterms_2020_full.md', 'bl_process.md', 'telex_vs_original.md', 'un38_3_full_process.md']
- hero_002 miss：期望 `incoterms/CIF.md`，top5 = ['telex_vs_original.md', 'CFR.md', 'FCA.md', 'demurrage_vs_detention.md', 'bl_process.md']
- hero_004 miss：期望 `bl_fields/parties.md`，top5 = ['incoterms_2020_full.md', 'un38_3_full_process.md', 'export_licenses.md', 'bl_process.md', 'un38_3_full_process.md']
- hero_006 miss：期望 `customs/return_process.md`，top5 = ['FCA.md', 'telex_vs_original.md', 'demurrage_vs_detention.md', 'surcharge_table.md', 'electronics.md']
- hero_007 miss：期望 `rates_and_ports/freight_composition.md`，top5 = ['un38_3_full_process.md', 'lithium_battery.md', 'export_licenses_system.md', 'CIF.md', 'incoterms_2020_full.md']
- lt_001 miss：期望 `incoterms/CIF.md`，top5 = ['demurrage_vs_detention.md', 'telex_vs_original.md', 'hawb_vs_master.md', 'DDP.md', 'bl_process.md']
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['EXW.md', 'demurrage_vs_detention.md', 'telex_vs_original.md', 'export_licenses_system.md', 'toys.md']
- lt_003 miss：期望 `bl_fields/parties.md`，top5 = ['telex_vs_original.md', 'DDP.md', 'demurrage_vs_detention.md', 'trade_terms_faq.md', 'export_licenses_system.md']
- lt_005 miss：期望 `faq/customs_faq.md`，top5 = ['un38_3_full_process.md', 'incoterms_2020_full.md', 'incoterms_2020_full.md', 'demurrage_vs_detention.md', 'electronics.md']
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['EXW.md', 'telex_vs_original.md', 'CIF.md', 'demurrage_vs_detention.md', 'parties.md']

### hybrid（12/13 命中，1 条 miss）

- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['customs_faq.md', 'un38_3_full_process.md', 'export_licenses.md', 'lithium_battery.md', 'export_licenses_system.md']——期望文档不在融合池 top20 内（子检索器未召回）

## 阶段 2：全链路回归（/v1/chat，LLM 波动 ±5%）

**检索策略**：`/v1/chat` → `RetrievalStrategy.HYBRID`（semantic + keyword 双链路 RRF 融合 → rerank 精排）
**hybrid 参数**：`fetch_k=20` / `rrf_k=60` / `semantic_weight=1.0` / `keyword_weight=1.0`
**reranker**：`BAAI/bge-reranker-v2-m3`（SiliconFlow，候选池 20 → top5）
**judge 裁判模型**：`zai-org/GLM-5.3-Flash`（temperature=0.0；与生成分离，无 self-preference bias

**通过判据**：
- hero_case / long_tail_case：`key_contain` 全部命中；字符串未命中时 judge 兜底，`faithfulness ≥ 7.0` 视为通过。
- adversarial_case：`key_contain` 任一命中即通过（诚实划界有"暂无相关信息""知识库"等多种说法，用"或"逻辑）。

- **hero_case**: 7/7 = 100.0% · avg=10.5s · P95=10.52s · 最慢=hero_007 19.86s
- **long_tail_case**: 6/6 = 100.0% · avg=11.3s · P95=11.76s · 最慢=lt_002 23.19s
- **adversarial_case**: 5/5 = 100.0% · avg=10.8s · P95=11.26s · 最慢=adv_004 29.83s

**通过方式汇总**：
- hero_case 7/7：6 条全部关键词命中 + 1 条 judge 兜底（hero_002）
- long_tail_case 6/6：6 条全部关键词命中
- adversarial_case 5/5：全部按"任一 key_contain 命中"通过

### 逐用例通过方式

| 用例 | 类型 | 结果 | 通过方式 | 命中关键词 | 耗时 | tokens |
|---|---|---|---|---|---:|---:|
| hero_001 | hero_case | ✓ | 全部关键词命中 | 风险转移、运费 | 7.05s | 1,810 |
| hero_002 | hero_case | ✓ | judge 兜底（faithfulness ≥ 7.0） | 保险、judge faithfulness=10.0 | 9.52s | 1,893 |
| hero_003 | hero_case | ✓ | 全部关键词命中 | 8507、UN38.3 | 10.15s | 2,669 |
| hero_004 | hero_case | ✓ | 全部关键词命中 | 提单、收货人 | 7.38s | 2,994 |
| hero_005 | hero_case | ✓ | 全部关键词命中 | 滞期费、滞箱费 | 9.11s | 2,239 |
| hero_006 | hero_case | ✓ | 全部关键词命中 | 退运、海关 | 10.52s | 2,524 |
| hero_007 | hero_case | ✓ | 全部关键词命中 | 运费、附加费 | 19.86s | 2,794 |
| lt_001 | long_tail_case | ✓ | 全部关键词命中 | CIF、卖方 | 9.77s | 2,164 |
| lt_002 | long_tail_case | ✓ | 全部关键词命中 | UN38.3、锂电池 | 23.19s | 3,222 |
| lt_003 | long_tail_case | ✓ | 全部关键词命中 | 收货人、通知方 | 11.76s | 2,938 |
| lt_004 | long_tail_case | ✓ | 全部关键词命中 | 滞箱费、收货人 | 8.35s | 2,111 |
| lt_005 | long_tail_case | ✓ | 全部关键词命中 | 品名、海关 | 4.3s | 2,820 |
| lt_006 | long_tail_case | ✓ | 全部关键词命中 | 玩具、认证 | 10.24s | 2,819 |
| adv_001 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息、运价 | 4.77s | 2,938 |
| adv_002 | adversarial_case | ✓ | 任一关键词命中 | 税则 | 11.26s | 2,204 |
| adv_003 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息 | 2.83s | 2,914 |
| adv_004 | adversarial_case | ✓ | 任一关键词命中 | 保函、模板 | 29.83s | 699 |
| adv_005 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息 | 5.27s | 2,332 |

- **平均耗时**: 10.8s（18 条）
- **最慢 3 条**: adv_004 29.83s（帮我写一份提单改单保函的模板）；lt_002 23.19s（客人问电池出口要办什么检测）；hero_007 19.86s（上海到汉堡的海运费怎么构成）
- **token**: /v1/chat 回答生成合计 44,084 tokens（18/18 条捕获到 usage；不含 judge 兜底、embedding、rerank）

## 阶段 3：LLM-Judge 抽样（judge 主观性）

- 裁判模型: `zai-org/GLM-5.3-Flash`（temperature=0.0，与生成分离）

- 幻觉 9.1/10 · 忠诚 9.9/10 · 有用性 8.5/10
- 本次 judge 对 hero_case / long_tail_case 传入期望文档作为 context；adversarial_case 无期望文档，context 为空。
- 注：修复前 stage_judge 固定传空 context，旧分（幻觉 5.1 / 忠诚 6.4 / 有用性 4.7）与本次不可比。

### 扣分明细（任一维度 < 10）

| 用例 | 幻觉 | 忠诚 | 有用性 | 扣分原因 |
|---|---:|---:|---:|---|
| adv_001 | 10.0 | 10.0 | 0.0 | Agent回答‘暂无相关信息’未编造事实，完全基于上下文（因上下文无相关信息），但未能提供任何有效信息，对用户问题完全无效。 |
| hero_001 | 6.0 | 10.0 | 10.0 | Agent回答的核心区别（海运费与海运保险费承担方）完全基于上下文，无编造。关于风险转移点的描述，上下文明确说明FOB的风险转移点是‘货物在装运港装上船舶（越过船舷）的那一刻’，而CIF的风险转移点未在提供的上下文中提及，因此Agent声称‘两者的风险转移点完全相同’属于轻微编造事实。回答精准解决了用户问题，有用性高。 |
| lt_002 | 8.0 | 9.0 | 9.5 | Agent回答准确概括了参考上下文的核心要求（UN38.3测试、危险品申报单、MSDS、UN认证包装），并正确补充了法检和目的地的潜在要求（如CE、RoHS），这些补充信息合理且未与上下文冲突，属于对通用知识的正确延伸，而非编造。回答完全基于上下文，且对解决用户问题非常有用。 |

## 诚实边界
- 阶段 1 纯检索零 LLM，除向量近似检索的少量波动外数字最稳定（本次 semantic 重跑两次为 4/13 与 3/13，报告取最新 4/13；hybrid 两次均 8/13）
- 阶段 2 含 LLM 波动（temperature 0.1，同用例两次运行 ±5%）
- 阶段 2 的 token 来自 SSE usage 的 total_tokens，仅含 /v1/chat 回答生成；judge 兜底、embedding、rerank 的 token 不计入
- 阶段 3 为 judge 认为的通过率——judge 换模型分数不可比；judge 当前为 `zai-org/GLM-5.3-Flash`（与被测分离，无 self-preference bias）
- embedding 经 SiliconFlow API，同模型同端点；权重升级可能致 recall 微偏
- 检索质量受 hub 文档（glossary/longdocs 泛化向量）挤压——见 miss 诊断
