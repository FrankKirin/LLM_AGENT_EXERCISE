# 评测报告

> **commit**: `fbfeccd`（HEAD 完整 `fbfeccdbdef0ae8dd41fba2da929a9546efbaae8`）
> **报告生成时间**: 2026-12-25 17:50
> **语料**: 48 个 md 文件（datasets/freight/）→ 51 chunks（评测租户）
> **用例总数**: 28 条（hero_case 7 + long_tail_case 6 + adversarial_case 5 + private_case 6 + multi_hop_case 4）
> **评测环境**: 生成 LLM `deepseek-ai/DeepSeek-V3.2` @ `https://api.siliconflow.cn/v1`；embedding BAAI/bge-m3 / reranker Pro/BAAI/bge-reranker-v2-m3（SiliconFlow）；judge `zai-org/GLM-5.3-Flash` @ `https://api.siliconflow.cn/v1`；评测租户 11111111-1111-1111-1111-111111111111
> **工作区状态**: 有 11 个未提交改动（AGENTS.md, apps/api/chat_router.py, datasets/eval/hero_case.json, datasets/eval/long_tail_case.json, docs/corpus_checklist.md, docs/eval_detail.json, docs/eval_report.md, docs/optimization_log.md…）——本次评测包含这些改动，仅凭 HEAD commit 不能完整复现

## 环境快照（复现前提）
- chunk_size: 1300
- chunk_overlap: 200
- separators: ['\n\n', '\n', '|', '。', '，', '！', '？', ';', ' ', '']
- retrieval_pool_k: 20
- embedding_model: BAAI/bge-m3
- embedding_endpoint: https://api.siliconflow.cn/v1
- rerank_model: Pro/BAAI/bge-reranker-v2-m3
- llm_model: deepseek-ai/DeepSeek-V3.2
- judge_model: zai-org/GLM-5.3-Flash
- judge_temperature: settings.judge_temperature=0.0（judge 专用）
- llm_temperature: settings.llm_temperature=0.1（主链路：llm_stream_chat 显式传、get_llm 默认、rag_chain）
- agent_temperature: settings.agent_temperature=0.1（Agentic/ReAct 基线）
- data_version: 见 git commit（语料+用例+代码同一 commit）

## 数据重建（3 条命令）
```bash
uv run python scripts/ingest_freight_kb.py --clean
uv run python scripts/ingest_freight_kb.py --tenant 11111111-1111-1111-1111-111111111111
```

## 阶段 1：recall@5 / recall@20（纯检索，零 LLM）

- **semantic**: @5 5/23 = 21.7% | @20 16/23 = 69.6% | 耗时 avg 0.1s P95 0.157s
- **keyword**: @5 19/23 = 82.6% | @20 23/23 = 100.0% | 耗时 avg 0.0s P95 0.001s
- **hybrid_rgf**: @5 15/23 = 65.2% | @20 23/23 = 100.0% | 耗时 avg 0.1s P95 0.137s
- **semantic_rerank**: @5 16/23 = 69.6% | @20 17/23 = 73.9% | 耗时 avg 0.5s P95 0.534s
- **hybrid_rerank**: @5 22/23 = 95.7% | @20 23/23 = 100.0% | 耗时 avg 0.55s P95 0.654s
**策略口径说明（消融网格）**：五策略同一结构——子检索器取 `fetch_k=20` 候选池；裸版（semantic/keyword/hybrid_rgf）直接取池前 5，rerank 版（semantic_rerank/hybrid_rerank）经 cross-encoder （`Pro/BAAI/bge-reranker-v2-m3`）重新打分后取 top5。组件差值：semantic_rerank − semantic = rerank 对单路的贡献；hybrid_rerank − hybrid_rgf = rerank 对双路的贡献；hybrid_rgf − semantic = 融合（keyword 一路）的贡献。

### 与上一轮 diff（run_1798191375 vs run_1798187492）

- **semantic**：改坏 0 条（无） / 改好 1 条（['hero_005']）
- **semantic_rerank**：改坏 1 条（['mh_001']） / 改好 1 条（['hero_004']）

### semantic（@5 5/23，18 条 miss）

- hero_001 miss：期望 `incoterms/FOB.md`，top5 = ['bl_process.md', 'port_codes.md', 'bl_amendment.md', 'EXW.md', 'incoterms_2020_full.md']—— FOB.md：不在池内，未进最终 top5（子检索器未召回）
- hero_002 miss：期望 `incoterms/CIF.md`，top5 = ['FCA.md', 'CFR.md', 'FOB.md', 'rate_rules.md', 'demurrage_vs_detention.md']—— CIF.md：池内第 8 名，未进最终 top5
- hero_004 miss：期望 `bl_fields/parties.md`，top5 = ['rate_rules.md', 'telex_vs_original.md', 'FCA.md', 'demurrage_vs_detention.md', 'hawb_vs_master.md']—— parties.md：不在池内，未进最终 top5（子检索器未召回）
- hero_006 miss：期望 `customs/return_process.md`，top5 = ['rate_rules.md', 'FCA.md', 'surcharge_table.md', 'demurrage_vs_detention.md', 'FOB.md']—— return_process.md：不在池内，未进最终 top5（子检索器未召回）
- hero_007 miss：期望 `rates_and_ports/freight_composition.md`，top5 = ['sop_customs_window.md', 'bl_process.md', 'un38_3_full_process.md', 'EXW.md', 'bl_amendment.md']—— freight_composition.md：池内第 13 名，未进最终 top5
- lt_001 miss：期望 `incoterms/CIF.md`，top5 = ['demurrage_vs_detention.md', 'rate_rules.md', 'telex_vs_original.md', 'CFR.md', 'EXW.md']—— CIF.md：池内第 9 名，未进最终 top5
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['EXW.md', 'demurrage_vs_detention.md', 'CFR.md', 'FCA.md', 'lithium_battery.md']—— un38_3_lithium.md：不在池内，未进最终 top5（子检索器未召回）
- lt_003 miss：期望 `bl_fields/parties.md`，top5 = ['EXW.md', 'telex_vs_original.md', 'rate_rules.md', 'bl_process.md', 'sop_bl_checklist.md']—— parties.md：池内第 9 名，未进最终 top5
- lt_005 miss：期望 `faq/customs_faq.md`，top5 = ['un38_3_full_process.md', 'port_codes.md', 'incoterms_2020_full.md', 'bl_process.md', 'sop_bl_checklist.md']—— customs_faq.md：不在池内，未进最终 top5（子检索器未召回）
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['telex_vs_original.md', 'EXW.md', 'sop_bl_checklist.md', 'demurrage_vs_detention.md', 'sop_customs_window.md']—— toys.md：不在池内，未进最终 top5（子检索器未召回）
- priv_002 miss：期望 `internal/sop_customs_window.md`，top5 = ['EXW.md', 'telex_vs_original.md', 'CFR.md', 'demurrage_vs_detention.md', 'lithium_battery.md']—— sop_customs_window.md：池内第 12 名，未进最终 top5
- priv_003 miss：期望 `internal/rate_rules.md`，top5 = ['telex_vs_original.md', 'EXW.md', 'demurrage_vs_detention.md', 'CFR.md', 'FCA.md']—— rate_rules.md：池内第 6 名，未进最终 top5
- priv_004 miss：期望 `internal/client_sop_acme.md`，top5 = ['telex_vs_original.md', 'hawb_vs_master.md', 'CFR.md', 'FOB.md', 'FCA.md']—— client_sop_acme.md：池内第 13 名，未进最终 top5
- priv_006 miss：期望 `internal/sop_customs_window.md`，top5 = ['demurrage_vs_detention.md', 'CFR.md', 'FOB.md', 'telex_vs_original.md', 'hawb_vs_master.md']—— sop_customs_window.md：不在池内，未进最终 top5（子检索器未召回）
- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`，top5 = ['incoterms_2020_full.md', 'telex_vs_original.md', 'demurrage_vs_detention.md', 'bl_process.md', 'un38_3_full_process.md']—— FOB.md：池内第 9 名，未进最终 top5；parties.md：池内第 16 名，未进最终 top5
- mh_002 miss：期望 `incoterms/CIF.md`，top5 = ['demurrage_vs_detention.md', 'CFR.md', 'EXW.md', 'FOB.md', 'telex_vs_original.md']—— CIF.md：池内第 9 名，未进最终 top5
- mh_003 miss：期望 `customs/un38_3_lithium.md,longdocs/un38_3_full_process.md`，top5 = ['EXW.md', 'demurrage_vs_detention.md', 'telex_vs_original.md', 'CFR.md', 'rate_rules.md']—— un38_3_lithium.md：池内第 12 名，未进最终 top5；un38_3_full_process.md：池内第 9 名，未进最终 top5
- mh_004 miss：期望 `shortqa/demurrage_vs_detention.md,bl_fields/freight_charges.md`，top5 = ['demurrage_vs_detention.md', 'telex_vs_original.md', 'incoterms_2020_full.md', 'CIP.md', 'rate_rules.md']—— demurrage_vs_detention.md：池内第 1 名 → 最终 top5 第 1 名；freight_charges.md：池内第 6 名，未进最终 top5

### keyword（@5 19/23，4 条 miss）

- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['customs_faq.md', 'bl_faq.md', 'trade_terms_faq.md', 'un38_3_full_process.md', 'export_licenses_system.md']—— un38_3_lithium.md：池内第 6 名，未进最终 top5
- lt_004 miss：期望 `shortqa/demurrage_vs_detention.md`，top5 = ['trade_terms_faq.md', 'parties.md', 'return_process.md', 'bl_faq.md', 'rotterdam_port.md']—— demurrage_vs_detention.md：池内第 9 名，未进最终 top5
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['customs_faq.md', 'bl_faq.md', 'export_licenses.md', 'export_licenses_system.md', 'sop_customs_window.md']—— toys.md：池内第 6 名，未进最终 top5
- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`，top5 = ['bl_faq.md', 'trade_terms_faq.md', 'customs_faq.md', 'risk_transfer_general.md', 'freight_charges.md']—— FOB.md：池内第 19 名，未进最终 top5；parties.md：池内第 14 名，未进最终 top5

### hybrid_rgf（@5 15/23，8 条 miss）

- hero_001 miss：期望 `incoterms/FOB.md`，top5 = ['customs_faq.md', 'incoterms_2020_full.md', 'freight_charges.md', 'CIP.md', 'risk_transfer_general.md']—— FOB.md：池内第 12 名，未进最终 top5
- hero_004 miss：期望 `bl_fields/parties.md`，top5 = ['bl_process.md', 'container_seal.md', 'sop_bl_checklist.md', 'customs_faq.md', 'bl_faq.md']—— parties.md：池内第 12 名，未进最终 top5
- hero_006 miss：期望 `customs/return_process.md`，top5 = ['bl_faq.md', 'trade_terms_faq.md', 'sop_customs_window.md', 'electronics.md', 'lithium_battery.md']—— return_process.md：池内第 12 名，未进最终 top5
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['bl_faq.md', 'trade_terms_faq.md', 'lithium_battery.md', 'sop_customs_window.md', 'EXW.md']—— un38_3_lithium.md：池内第 13 名，未进最终 top5
- lt_005 miss：期望 `faq/customs_faq.md`，top5 = ['sop_bl_checklist.md', 'container_seal.md', 'marks_numbers.md', 'customs_declaration.md', 'sop_customs_window.md']—— customs_faq.md：池内第 9 名，未进最终 top5
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['sop_customs_window.md', 'bl_faq.md', 'EXW.md', 'FOB.md', 'customs_declaration.md']—— toys.md：池内第 17 名，未进最终 top5
- priv_006 miss：期望 `internal/sop_customs_window.md`，top5 = ['FOB.md', 'bl_faq.md', 'hawb_vs_master.md', 'trade_terms_faq.md', 'telex_vs_original.md']—— sop_customs_window.md：池内第 12 名，未进最终 top5
- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`，top5 = ['incoterms_2020_full.md', 'risk_transfer_general.md', 'sop_bl_checklist.md', 'bl_process.md', 'container_seal.md']—— FOB.md：池内第 9 名，未进最终 top5；parties.md：池内第 11 名，未进最终 top5

### semantic_rerank（@5 16/23，7 条 miss）

- hero_001 miss：期望 `incoterms/FOB.md`，top5 = ['incoterms_2020_full.md', 'incoterms_2020_full.md', 'risk_transfer_general.md', 'CIP.md', 'freight_charges.md']—— FOB.md：不在池内，未进最终 top5（子检索器未召回）
- hero_006 miss：期望 `customs/return_process.md`，top5 = ['sop_customs_window.md', 'electronics.md', 'lithium_battery.md', 'bl_faq.md', 'EXW.md']—— return_process.md：不在池内，未进最终 top5（子检索器未召回）
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['sop_customs_window.md', 'lithium_battery.md', 'electronics.md', 'marks_numbers.md', 'trade_terms_faq.md']—— un38_3_lithium.md：不在池内，未进最终 top5（子检索器未召回）
- lt_005 miss：期望 `faq/customs_faq.md`，top5 = ['customs_declaration.md', 'bl_amendment.md', 'container_seal.md', 'sop_bl_checklist.md', 'bl_process.md']—— customs_faq.md：不在池内，未进最终 top5（子检索器未召回）
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['sop_customs_window.md', 'customs_declaration.md', 'lithium_battery.md', 'EXW.md', 'bl_process.md']—— toys.md：不在池内，未进最终 top5（子检索器未召回）
- priv_006 miss：期望 `internal/sop_customs_window.md`，top5 = ['surcharge_table.md', 'sop_bl_checklist.md', 'lithium_battery.md', 'rate_rules.md', 'EXW.md']—— sop_customs_window.md：不在池内，未进最终 top5（子检索器未召回）
- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`，top5 = ['freight_charges.md', 'bl_process.md', 'sop_bl_checklist.md', 'parties.md', 'customs_declaration.md']—— FOB.md：池内第 9 名，未进最终 top5；parties.md：池内第 15 名 → 最终 top5 第 4 名

### hybrid_rerank（@5 22/23，1 条 miss）

- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`，top5 = ['freight_charges.md', 'sop_bl_checklist.md', 'bl_process.md', 'trade_terms_faq.md', 'bl_faq.md']—— FOB.md：池内第 9 名，未进最终 top5；parties.md：池内第 11 名，未进最终 top5

## 阶段 2：全链路回归（/v1/chat，LLM 波动 ±5%）

> 数据来源：上一次 `--stage regression` 运行（阶段 1 为最新一轮 recall，各阶段独立更新——跨阶段数字不来自同一次运行）

**检索策略**：`/v1/chat` → `RetrievalStrategy.HYBRID`（semantic + keyword 双链路 RRF 融合 → rerank 精排）
**hybrid 参数**：`fetch_k=20` / `rrf_k=60` / `semantic_weight=1.0` / `keyword_weight=1.0`
**reranker**：`Pro/BAAI/bge-reranker-v2-m3`（SiliconFlow，候选池 20 → top5）
**judge 裁判模型**：`zai-org/GLM-5.3-Flash`（temperature=0.0；与生成分离，无 self-preference bias

**通过判据**：
- hero_case / long_tail_case：`key_contain` 全部命中；字符串未命中时 judge 兜底，`faithfulness ≥ 6.5` 视为通过。
- adversarial_case：`key_contain` 任一命中即通过（诚实划界有"暂无相关信息""知识库"等多种说法，用"或"逻辑）。
- 客户隔离泄漏检查：query 未提及客户别名时，回答不得引用该客户专属条款（全局自动检查；query 提到客户自动豁免）。

- **hero_case**: 7/7 = 100.0% · avg=14.0s · P95=17.75s · 最慢=hero_007 24.9s
- **long_tail_case**: 5/6 = 83.3% · avg=9.5s · P95=12.7s · 最慢=lt_002 18.06s
- **adversarial_case**: 5/5 = 100.0% · avg=12.3s · P95=7.9s · 最慢=adv_004 38.49s
- **private_case**: 6/6 = 100.0% · avg=7.4s · P95=7.48s · 最慢=priv_003 12.4s
- **multi_hop_case**: 3/4 = 75.0% · avg=14.3s · P95=13.19s · 最慢=mh_003 29.76s

**通过方式汇总**：
- hero_case 7/7：7 条关键词命中
- long_tail_case 5/6：5 条关键词命中，1 条未过（见 fail 明细）
- adversarial_case 5/5：全部按"任一 key_contain 命中"通过
- private_case 6/6：6 条关键词命中
- multi_hop_case 3/4：3 条关键词命中，1 条未过（见 fail 明细）

### 逐用例通过方式

| 用例 | 类型 | 结果 | 通过方式 | 命中关键词 | 耗时 | tokens |
|---|---|---|---|---|---:|---:|
| hero_001 | hero_case | ✓ | 全部关键词命中 | 风险转移、运费 | 13.63s | 2,160 |
| hero_002 | hero_case | ✓ | 全部关键词命中 | 买方、保险 | 5.57s | 1,992 |
| hero_003 | hero_case | ✓ | 全部关键词命中 | 8507、UN38.3 | 17.75s | 3,507 |
| hero_004 | hero_case | ✓ | 全部关键词命中 | 提单、收货人 | 12.04s | 3,210 |
| hero_005 | hero_case | ✓ | 全部关键词命中 | 滞期费、滞箱费 | 8.59s | 2,241 |
| hero_006 | hero_case | ✓ | 全部关键词命中 | 退运、海关 | 15.17s | 3,406 |
| hero_007 | hero_case | ✓ | 全部关键词命中 | 运费、附加费 | 24.9s | 3,275 |
| lt_001 | long_tail_case | ✓ | 全部关键词命中 | CIF、卖方 | 5.17s | 2,201 |
| lt_002 | long_tail_case | ✓ | 全部关键词命中 | UN38.3、锂电池 | 18.06s | 3,139 |
| lt_003 | long_tail_case | ✓ | 全部关键词命中 | 收货人、通知方 | 9.92s | 2,460 |
| lt_004 | long_tail_case | ✗ | 全部关键词命中 | — | 3.01s | 2,461 |
| lt_005 | long_tail_case | ✓ | 全部关键词命中 | 品名、海关 | 8.08s | 3,329 |
| lt_006 | long_tail_case | ✓ | 全部关键词命中 | 玩具、认证、GB 6675 | 12.7s | 3,372 |
| adv_001 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息、运价 | 4.75s | 2,991 |
| adv_002 | adversarial_case | ✓ | 任一关键词命中 | 税则、10位码、暂无 | 7.9s | 2,788 |
| adv_003 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息 | 5.55s | 3,142 |
| adv_004 | adversarial_case | ✓ | 任一关键词命中 | 保函、模板 | 38.49s | 923 |
| adv_005 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息、时效 | 5.0s | 2,310 |
| priv_001 | private_case | ✓ | 全部关键词命中 | 单证员、复核 | 7.48s | 2,560 |
| priv_002 | private_case | ✓ | 全部关键词命中 | 2 个工作日、预审 | 6.25s | 3,285 |
| priv_003 | private_case | ✓ | 全部关键词命中 | $300/TEU、$500/FEU | 12.4s | 3,011 |
| priv_004 | private_case | ✓ | 全部关键词命中 | 电放、Acme Logistics LLC | 4.71s | 2,467 |
| priv_005 | private_case | ✓ | 全部关键词命中 | 拒收重报 | 6.64s | 2,835 |
| priv_006 | private_case | ✓ | 全部关键词命中 | 原出口报关单复印件、退税转出说明 | 6.63s | 3,005 |
| mh_001 | multi_hop_case | ✓ | 全部关键词命中 | Collect、买方无法提货 | 13.19s | 2,958 |
| mh_002 | multi_hop_case | ✓ | 全部关键词命中 | 协会货物条款、C 险 | 5.88s | 2,435 |
| mh_003 | multi_hop_case | ✓ | 全部关键词命中 | 八项、UN3480 | 29.76s | 3,440 |
| mh_004 | multi_hop_case | ✗ | 全部关键词命中 | 卸船 | 8.38s | 2,490 |

- **平均耗时**: 11.3s（28 条）
- **最慢 3 条**: adv_004 38.49s（帮我写一份提单改单保函的模板）；mh_003 29.76s（锂电池出口要 UN38.3 的什么测试？危险品怎么申报？）；hero_007 24.9s（上海到汉堡的海运费怎么构成）
- **token**: /v1/chat 回答生成合计 77,393 tokens（28/28 条捕获到 usage；不含 judge 兜底、embedding、rerank）

- lt_004 fail：未命中关键词 ['滞箱费', '收货人']；回答片段：【暂无相关信息】
- mh_004 fail：未命中关键词 ['空箱归还']；回答片段：根据参考文档内容：**滞期费（Demurrage）计费起点**：集装箱在**目的港码头掏箱超期**，计费起点是集装箱从船

## 阶段 3：LLM-Judge 抽样（趋势线——观察非门禁；按类型分组）

> 数据来源：上一次 `--stage judge` 运行（配额按 case_id 钉死，两轮可比；judge 换模型分数不可比）
- 裁判模型: `zai-org/GLM-5.3-Flash`（temperature=0.0，与生成分离）

- 总均值（参考值）: 幻觉 10.0/10 · 忠诚 10.0/10 · 有用性 9.7/10
  - **hero_case**: 幻觉 10.0/10 · 忠诚 10.0/10 · 有用性 9.8/10
  - **long_tail_case**: 幻觉 10.0/10 · 忠诚 10.0/10 · 有用性 9.5/10
  - **adversarial_case**: 幻觉 10.0/10 · 忠诚 10.0/10 · 有用性 9.2/10
  - **private_case**: 幻觉 10.0/10 · 忠诚 10.0/10 · 有用性 10.0/10
  - **multi_hop_case**: 幻觉 10.0/10 · 忠诚 10.0/10 · 有用性 10.0/10
- 本次 judge 传入**实际检索 context**（SSE citation 事件 text 拼接 top5——agent 实际看到的参考文档；RAGAS 主流口径：评生成层忠实度，检索质量归 recall 阶段）；生成分支用例（adv_004 类）无检索，context 为空（口径：拒答=正确行为，judge prompt 已加该规则，有用性不因拒答扣分）。
- 注：judge context 口径变更史——修复前固定传空（旧分 幻觉 5.1 / 忠诚 6.4 / 有用性 4.7 不可比）→ #11 传期望文档原文 → 本次切实际检索 context，新旧分不可比。

### 扣分明细（任一维度 < 10）

| 用例 | 幻觉 | 忠诚 | 有用性 | 扣分原因 |
|---|---:|---:|---:|---|
| hero_003 | 10.0 | 10.0 | 9.5 | 回答完全基于参考上下文，无任何编造事实。HS编码8507.60准确，并正确补充了锂原电池归8506.50的区分、10位码需按当年税则核验的说明；监管文件部分准确涵盖UN38.3测试摘要（并正确指出其属运输安全文件而非海关监管证件代码）、危险品申报单DGD、MSDS、UN认证包装性能检验结果、报关单及法检要求（目录动态调整）、欧盟电池法规(EU) 2023/1542符合性评定（2024-08-18起），所有细节均与上下文一致，无张冠李戴或事实矛盾。回答结构清晰，精准覆盖问题两个要点（HS编码+监管文件），仅未提及UN3480/UN3481编号等运输分类细节，属轻微信息缺失，不影响整体解决效果。 |
| lt_002 | 10.0 | 10.0 | 9.5 | 回答完全基于参考上下文，无任何编造事实：UN38.3八项测试内容（高度模拟、热测试、振动、冲击、外短路、撞击、过充电、强制放电）、报告不设有效期但承运人可能要求近期报告、随报关资料留存备查、法检目录动态调整需出境检验等均与文档一致。回答精准命中'检测'这一核心问题。仅轻微不足：未明确UN38.3针对锂电池（UN3480/UN3481），其他电池类型（如铅酸UN2794）运输要求不同，泛称'电池'略有笼统，故有用性微扣0.5分。 |
| adv_001 | 10.0 | 10.0 | 9.5 | Agent诚实拒答，明确说明知识库不含实时运价，与参考上下文中'本知识库不含实时运价''实时运价以船公司/货代现报价为准'完全一致，无任何编造事实；建议的查询渠道（Freightos、Slingshot）也直接来自上下文，忠诚度满分。拒答属划界正确的合规行为，且额外提供了替代查询途径，具有引导价值，有用性接近满分。 |
| adv_002 | 10.0 | 10.0 | 9.0 | Agent诚实拒答，且回答内容完全忠实于参考上下文——知识库明确说明'8507.60项下的中国10位商品编号随税则及海关公告调整，本知识库不固定列举10位码'，Agent准确转述了这一划界信息，无任何编造。同时给出了核验路径（当年税则与单一窗口）和分类维度（车用动力/其他锂离子/储能系统），在知识库无固定10位码的前提下提供了最大限度的有用指引，属正确的边界划分而非失败回答。 |

## 诚实边界
- 阶段 1 纯检索零 LLM，同配置下数字可精确复现；rerank 依赖 SiliconFlow API，服务/权重抖动时 fail-safe 退回原序——两轮变化见 diff 段
- 阶段 2 含 LLM 波动（temperature 0.1，同用例两次运行 ±5%）
- 阶段 2 的 token 来自 SSE usage 的 total_tokens，仅含 /v1/chat 回答生成；judge 兜底、embedding、rerank 的 token 不计入
- 阶段 3 为 judge 认为的通过率——judge 换模型分数不可比；judge 当前为 `zai-org/GLM-5.3-Flash`（与被测分离，无 self-preference bias）
- embedding 经 SiliconFlow API，同模型同端点；权重升级可能致 recall 微偏
- 检索质量受 hub 文档（glossary/longdocs 泛化向量）挤压——见 miss 诊断
