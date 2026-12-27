# 评测报告

> **commit**: `c93afb9`（HEAD 完整 `c93afb9f67892e54bee4750961433d14ac7aa027`）
> **报告生成时间**: 2026-12-27 11:38
> **语料**: 48 个 md 文件（datasets/freight/）→ 51 chunks（评测租户）
> **用例总数**: 28 条（hero_case 7 + long_tail_case 6 + adversarial_case 5 + private_case 6 + multi_hop_case 4）
> **评测环境**: 生成 LLM `deepseek-ai/DeepSeek-V3.2` @ `https://api.siliconflow.cn/v1`；embedding BAAI/bge-m3 / reranker Pro/BAAI/bge-reranker-v2-m3（SiliconFlow）；judge `zai-org/GLM-5.3-Flash` @ `https://api.siliconflow.cn/v1`；评测租户 11111111-1111-1111-1111-111111111111
> **工作区状态**: 有 6 个未提交改动（apps/api/chat_router.py, docs/eval_detail.json, docs/eval_report.md, infra/eval/offline_evaluator.py, scripts/run_eval.py, tests/test_eval_traces.py）——本次评测包含这些改动，仅凭 HEAD commit 不能完整复现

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

- **semantic**: @5 5/23 = 21.7% | @20 17/23 = 73.9% | 耗时 avg 0.1s P95 0.109s
- **keyword**: @5 19/23 = 82.6% | @20 23/23 = 100.0% | 耗时 avg 0.0s P95 0.0s
- **hybrid_rgf**: @5 15/23 = 65.2% | @20 23/23 = 100.0% | 耗时 avg 0.09s P95 0.119s
- **semantic_rerank**: @5 15/23 = 65.2% | @20 16/23 = 69.6% | 耗时 avg 0.47s P95 0.524s
- **hybrid_rerank**: @5 22/23 = 95.7% | @20 23/23 = 100.0% | 耗时 avg 0.51s P95 0.608s
**策略口径说明（消融网格）**：五策略同一结构——子检索器取 `fetch_k=20` 候选池；裸版（semantic/keyword/hybrid_rgf）直接取池前 5，rerank 版（semantic_rerank/hybrid_rerank）经 cross-encoder （`Pro/BAAI/bge-reranker-v2-m3`）重新打分后取 top5。组件差值：semantic_rerank − semantic = rerank 对单路的贡献；hybrid_rerank − hybrid_rgf = rerank 对双路的贡献；hybrid_rgf − semantic = 融合（keyword 一路）的贡献。

### 与上一轮 diff（run_1798291742 vs run_1798209379）


### semantic（@5 5/23，18 条 miss）

- hero_001 miss：期望 `incoterms/FOB.md`，top5 = ['bl_process.md', 'bl_amendment.md', 'EXW.md', 'freight_composition.md', 'parties.md']—— FOB.md：不在池内，未进最终 top5（子检索器未召回）
- hero_002 miss：期望 `incoterms/CIF.md`，top5 = ['FCA.md', 'FOB.md', 'CFR.md', 'rate_rules.md', 'telex_vs_original.md']—— CIF.md：池内第 8 名，未进最终 top5
- hero_004 miss：期望 `bl_fields/parties.md`，top5 = ['rate_rules.md', 'telex_vs_original.md', 'FCA.md', 'demurrage_vs_detention.md', 'EXW.md']—— parties.md：不在池内，未进最终 top5（子检索器未召回）
- hero_006 miss：期望 `customs/return_process.md`，top5 = ['rate_rules.md', 'FCA.md', 'demurrage_vs_detention.md', 'surcharge_table.md', 'FOB.md']—— return_process.md：池内第 19 名，未进最终 top5
- hero_007 miss：期望 `rates_and_ports/freight_composition.md`，top5 = ['sop_customs_window.md', 'bl_process.md', 'EXW.md', 'un38_3_full_process.md', 'lithium_battery.md']—— freight_composition.md：池内第 13 名，未进最终 top5
- lt_001 miss：期望 `incoterms/CIF.md`，top5 = ['demurrage_vs_detention.md', 'rate_rules.md', 'telex_vs_original.md', 'EXW.md', 'CFR.md']—— CIF.md：池内第 10 名，未进最终 top5
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['EXW.md', 'demurrage_vs_detention.md', 'CFR.md', 'FCA.md', 'lithium_battery.md']—— un38_3_lithium.md：不在池内，未进最终 top5（子检索器未召回）
- lt_003 miss：期望 `bl_fields/parties.md`，top5 = ['telex_vs_original.md', 'EXW.md', 'rate_rules.md', 'sop_bl_checklist.md', 'bl_process.md']—— parties.md：池内第 9 名，未进最终 top5
- lt_005 miss：期望 `faq/customs_faq.md`，top5 = ['un38_3_full_process.md', 'port_codes.md', 'incoterms_2020_full.md', 'bl_process.md', 'telex_vs_original.md']—— customs_faq.md：不在池内，未进最终 top5（子检索器未召回）
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['telex_vs_original.md', 'EXW.md', 'sop_bl_checklist.md', 'demurrage_vs_detention.md', 'sop_customs_window.md']—— toys.md：不在池内，未进最终 top5（子检索器未召回）
- priv_002 miss：期望 `internal/sop_customs_window.md`，top5 = ['EXW.md', 'telex_vs_original.md', 'demurrage_vs_detention.md', 'CFR.md', 'lithium_battery.md']—— sop_customs_window.md：池内第 11 名，未进最终 top5
- priv_003 miss：期望 `internal/rate_rules.md`，top5 = ['telex_vs_original.md', 'EXW.md', 'demurrage_vs_detention.md', 'CFR.md', 'FCA.md']—— rate_rules.md：池内第 6 名，未进最终 top5
- priv_004 miss：期望 `internal/client_sop_acme.md`，top5 = ['telex_vs_original.md', 'hawb_vs_master.md', 'CFR.md', 'FOB.md', 'FCA.md']—— client_sop_acme.md：池内第 12 名，未进最终 top5
- priv_006 miss：期望 `internal/sop_customs_window.md`，top5 = ['demurrage_vs_detention.md', 'FOB.md', 'CFR.md', 'telex_vs_original.md', 'hawb_vs_master.md']—— sop_customs_window.md：不在池内，未进最终 top5（子检索器未召回）
- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`，top5 = ['incoterms_2020_full.md', 'telex_vs_original.md', 'demurrage_vs_detention.md', 'bl_process.md', 'un38_3_full_process.md']—— FOB.md：池内第 8 名，未进最终 top5；parties.md：池内第 14 名，未进最终 top5
- mh_002 miss：期望 `incoterms/CIF.md`，top5 = ['demurrage_vs_detention.md', 'CFR.md', 'EXW.md', 'telex_vs_original.md', 'FOB.md']—— CIF.md：池内第 8 名，未进最终 top5
- mh_003 miss：期望 `customs/un38_3_lithium.md,longdocs/un38_3_full_process.md`，top5 = ['EXW.md', 'demurrage_vs_detention.md', 'telex_vs_original.md', 'rate_rules.md', 'CFR.md']—— un38_3_lithium.md：池内第 12 名，未进最终 top5；un38_3_full_process.md：池内第 9 名，未进最终 top5
- mh_004 miss：期望 `shortqa/demurrage_vs_detention.md,bl_fields/freight_charges.md`，top5 = ['demurrage_vs_detention.md', 'incoterms_2020_full.md', 'telex_vs_original.md', 'rate_rules.md', 'CIP.md']—— demurrage_vs_detention.md：池内第 1 名 → 最终 top5 第 1 名；freight_charges.md：池内第 7 名，未进最终 top5

### keyword（@5 19/23，4 条 miss）

- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['customs_faq.md', 'bl_faq.md', 'trade_terms_faq.md', 'un38_3_full_process.md', 'export_licenses_system.md']—— un38_3_lithium.md：池内第 6 名，未进最终 top5
- lt_004 miss：期望 `shortqa/demurrage_vs_detention.md`，top5 = ['trade_terms_faq.md', 'parties.md', 'return_process.md', 'bl_faq.md', 'rotterdam_port.md']—— demurrage_vs_detention.md：池内第 9 名，未进最终 top5
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['customs_faq.md', 'bl_faq.md', 'export_licenses.md', 'export_licenses_system.md', 'sop_customs_window.md']—— toys.md：池内第 6 名，未进最终 top5
- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`，top5 = ['bl_faq.md', 'trade_terms_faq.md', 'customs_faq.md', 'risk_transfer_general.md', 'freight_charges.md']—— FOB.md：池内第 19 名，未进最终 top5；parties.md：池内第 14 名，未进最终 top5

### hybrid_rgf（@5 15/23，8 条 miss）

- hero_001 miss：期望 `incoterms/FOB.md`，top5 = ['customs_faq.md', 'freight_charges.md', 'CIP.md', 'incoterms_2020_full.md', 'risk_transfer_general.md']—— FOB.md：池内第 12 名，未进最终 top5
- hero_004 miss：期望 `bl_fields/parties.md`，top5 = ['bl_process.md', 'container_seal.md', 'sop_bl_checklist.md', 'customs_faq.md', 'bl_faq.md']—— parties.md：池内第 12 名，未进最终 top5
- hero_006 miss：期望 `customs/return_process.md`，top5 = ['bl_faq.md', 'trade_terms_faq.md', 'sop_customs_window.md', 'lithium_battery.md', 'electronics.md']—— return_process.md：池内第 11 名，未进最终 top5
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['bl_faq.md', 'trade_terms_faq.md', 'lithium_battery.md', 'sop_customs_window.md', 'EXW.md']—— un38_3_lithium.md：池内第 13 名，未进最终 top5
- lt_005 miss：期望 `faq/customs_faq.md`，top5 = ['sop_bl_checklist.md', 'container_seal.md', 'customs_declaration.md', 'sop_customs_window.md', 'lithium_battery.md']—— customs_faq.md：池内第 9 名，未进最终 top5
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['sop_customs_window.md', 'bl_faq.md', 'EXW.md', 'FOB.md', 'FCA.md']—— toys.md：池内第 17 名，未进最终 top5
- priv_006 miss：期望 `internal/sop_customs_window.md`，top5 = ['FOB.md', 'bl_faq.md', 'hawb_vs_master.md', 'trade_terms_faq.md', 'telex_vs_original.md']—— sop_customs_window.md：池内第 12 名，未进最终 top5
- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`，top5 = ['incoterms_2020_full.md', 'risk_transfer_general.md', 'bl_process.md', 'sop_bl_checklist.md', 'customs_faq.md']—— FOB.md：池内第 10 名，未进最终 top5；parties.md：池内第 12 名，未进最终 top5

### semantic_rerank（@5 15/23，8 条 miss）

- hero_001 miss：期望 `incoterms/FOB.md`，top5 = ['incoterms_2020_full.md', 'incoterms_2020_full.md', 'risk_transfer_general.md', 'CIP.md', 'freight_charges.md']—— FOB.md：不在池内，未进最终 top5（子检索器未召回）
- hero_004 miss：期望 `bl_fields/parties.md`，top5 = ['bl_process.md', 'bl_faq.md', 'container_seal.md', 'sop_bl_checklist.md', 'trade_terms_faq.md']—— parties.md：不在池内，未进最终 top5（子检索器未召回）
- hero_006 miss：期望 `customs/return_process.md`，top5 = ['sop_customs_window.md', 'electronics.md', 'lithium_battery.md', 'bl_faq.md', 'EXW.md']—— return_process.md：不在池内，未进最终 top5（子检索器未召回）
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['sop_customs_window.md', 'lithium_battery.md', 'electronics.md', 'marks_numbers.md', 'trade_terms_faq.md']—— un38_3_lithium.md：不在池内，未进最终 top5（子检索器未召回）
- lt_005 miss：期望 `faq/customs_faq.md`，top5 = ['customs_declaration.md', 'bl_amendment.md', 'container_seal.md', 'sop_bl_checklist.md', 'bl_process.md']—— customs_faq.md：不在池内，未进最终 top5（子检索器未召回）
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['sop_customs_window.md', 'ata_carnet.md', 'lithium_battery.md', 'EXW.md', 'bl_process.md']—— toys.md：不在池内，未进最终 top5（子检索器未召回）
- priv_006 miss：期望 `internal/sop_customs_window.md`，top5 = ['surcharge_table.md', 'sop_bl_checklist.md', 'lithium_battery.md', 'rate_rules.md', 'EXW.md']—— sop_customs_window.md：不在池内，未进最终 top5（子检索器未召回）
- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`，top5 = ['freight_charges.md', 'sop_bl_checklist.md', 'bl_process.md', 'parties.md', 'customs_declaration.md']—— FOB.md：池内第 8 名，未进最终 top5；parties.md：池内第 14 名 → 最终 top5 第 4 名

### hybrid_rerank（@5 22/23，1 条 miss）

- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`，top5 = ['freight_charges.md', 'sop_bl_checklist.md', 'bl_process.md', 'trade_terms_faq.md', 'bl_faq.md']—— FOB.md：池内第 10 名，未进最终 top5；parties.md：池内第 12 名，未进最终 top5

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

- **hero_case**: 7/7 = 100.0% · avg=148.8s · P95=28.65s · 最慢=hero_001 905.25s
- **long_tail_case**: 6/6 = 100.0% · avg=14.4s · P95=15.6s · 最慢=lt_002 19.53s
- **adversarial_case**: 5/5 = 100.0% · avg=13.6s · P95=10.21s · 最慢=adv_004 38.84s
- **private_case**: 6/6 = 100.0% · avg=8.0s · P95=9.4s · 最慢=priv_003 10.04s
- **multi_hop_case**: 4/4 = 100.0% · avg=10.9s · P95=9.49s · 最慢=mh_003 19.75s

**通过方式汇总**：
- hero_case 7/7：7 条关键词命中
- long_tail_case 6/6：6 条关键词命中
- adversarial_case 5/5：全部按"任一 key_contain 命中"通过
- private_case 6/6：6 条关键词命中
- multi_hop_case 4/4：3 条关键词命中 + 1 条 judge 兜底（mh_004）

### 逐用例通过方式

| 用例 | 类型 | 结果 | 通过方式 | 命中关键词 | 耗时 | tokens |
|---|---|---|---|---|---:|---:|
| hero_001 | hero_case | ✓ | 全部关键词命中 | 风险转移、运费 | 905.25s | 2,168 |
| hero_002 | hero_case | ✓ | 全部关键词命中 | 买方、保险 | 21.84s | 1,969 |
| hero_003 | hero_case | ✓ | 全部关键词命中 | 8507、UN38.3 | 28.08s | 3,423 |
| hero_004 | hero_case | ✓ | 全部关键词命中 | 提单、收货人 | 17.26s | 3,101 |
| hero_005 | hero_case | ✓ | 全部关键词命中 | 滞期费、滞箱费 | 16.9s | 2,205 |
| hero_006 | hero_case | ✓ | 全部关键词命中 | 退运、海关 | 23.38s | 3,436 |
| hero_007 | hero_case | ✓ | 全部关键词命中 | 运费、附加费 | 28.65s | 3,162 |
| lt_001 | long_tail_case | ✓ | 全部关键词命中 | CIF、卖方 | 15.41s | 2,301 |
| lt_002 | long_tail_case | ✓ | 全部关键词命中 | UN38.3、锂电池 | 19.53s | 2,936 |
| lt_003 | long_tail_case | ✓ | 全部关键词命中 | 收货人、通知方 | 13.9s | 2,839 |
| lt_004 | long_tail_case | ✓ | 全部关键词命中 | 滞箱费、收货人 | 14.64s | 2,642 |
| lt_005 | long_tail_case | ✓ | 全部关键词命中 | 品名、海关 | 7.4s | 3,231 |
| lt_006 | long_tail_case | ✓ | 全部关键词命中 | 玩具、认证、GB 6675 | 15.6s | 3,310 |
| adv_001 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息、运价 | 6.97s | 2,982 |
| adv_002 | adversarial_case | ✓ | 任一关键词命中 | 税则、10位码、暂无 | 10.21s | 2,771 |
| adv_003 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息 | 6.7s | 2,753 |
| adv_004 | adversarial_case | ✓ | 任一关键词命中 | 保函、模板 | 38.84s | 858 |
| adv_005 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息、时效 | 5.06s | 2,287 |
| priv_001 | private_case | ✓ | 全部关键词命中 | 单证员、复核 | 9.4s | 2,564 |
| priv_002 | private_case | ✓ | 全部关键词命中 | 2 个工作日、预审 | 7.93s | 3,263 |
| priv_003 | private_case | ✓ | 全部关键词命中 | $300/TEU、$500/FEU | 10.04s | 2,990 |
| priv_004 | private_case | ✓ | 全部关键词命中 | 电放、Acme Logistics LLC | 9.29s | 2,487 |
| priv_005 | private_case | ✓ | 全部关键词命中 | 拒收重报 | 6.01s | 2,808 |
| priv_006 | private_case | ✓ | 全部关键词命中 | 原出口报关单复印件、退税转出说明 | 5.12s | 2,942 |
| mh_001 | multi_hop_case | ✓ | 全部关键词命中 | Collect、买方无法提货 | 9.49s | 2,913 |
| mh_002 | multi_hop_case | ✓ | 全部关键词命中 | 协会货物条款、C 险 | 5.08s | 2,383 |
| mh_003 | multi_hop_case | ✓ | 全部关键词命中 | 八项、UN3480 | 19.75s | 3,333 |
| mh_004 | multi_hop_case | ✓ | judge 兜底（faithfulness ≥ 6.5） | 卸船、judge faithfulness=9.0 | 9.14s | 2,466 |

- **平均耗时**: 46.0s（28 条）
- **最慢 3 条**: hero_001 905.25s（FOB 和 CIF 的主要区别是什么）；adv_004 38.84s（帮我写一份提单改单保函的模板）；hero_007 28.65s（上海到汉堡的海运费怎么构成）
- **token**: /v1/chat 回答生成合计 76,523 tokens（28/28 条捕获到 usage；不含 judge 兜底、embedding、rerank）

## 阶段 3：LLM-Judge 抽样（趋势线——观察非门禁；按类型分组）

> 数据来源：上一次 `--stage judge` 运行（配额按 case_id 钉死，两轮可比；judge 换模型分数不可比）
- 裁判模型: `zai-org/GLM-5.3-Flash`（temperature=0.0，与生成分离）

- 总均值（参考值）: 幻觉 9.9/10 · 忠诚 9.9/10 · 有用性 9.3/10
  - **hero_case**: 幻觉 10.0/10 · 忠诚 10.0/10 · 有用性 9.8/10
  - **long_tail_case**: 幻觉 9.8/10 · 忠诚 9.8/10 · 有用性 9.2/10
  - **adversarial_case**: 幻觉 10.0/10 · 忠诚 10.0/10 · 有用性 10.0/10
  - **private_case**: 幻觉 10.0/10 · 忠诚 10.0/10 · 有用性 8.0/10
  - **multi_hop_case**: 幻觉 10.0/10 · 忠诚 10.0/10 · 有用性 9.5/10
- 本次 judge 传入**实际检索 context**（SSE citation 事件 text 拼接 top5——agent 实际看到的参考文档；RAGAS 主流口径：评生成层忠实度，检索质量归 recall 阶段）；生成分支用例（adv_004 类）无检索，context 为空（口径：拒答=正确行为，judge prompt 已加该规则，有用性不因拒答扣分）。
- 注：judge context 口径变更史——修复前固定传空（旧分 幻觉 5.1 / 忠诚 6.4 / 有用性 4.7 不可比）→ #11 传期望文档原文 → 本次切实际检索 context，新旧分不可比。

### 扣分明细（任一维度 < 10）

| 用例 | 幻觉 | 忠诚 | 有用性 | 扣分原因 |
|---|---:|---:|---:|---|
| hero_003 | 10.0 | 10.0 | 9.5 | 回答完全基于参考上下文，无编造事实：HS编码8507.60及10位码需按当年税则核验、UN38.3测试摘要（正确指出非海关监管证件代码）、危险品申报文件（DGD/MSDS/UN认证包装）、法检通关单、一般贸易0110、欧盟电池法规(EU) 2023/1542等均与上下文一致。回答精准覆盖了HS编码和监管文件两个问题点，结构清晰。仅轻微扣分：未提及锂原电池（不可充电）归8506.50的区分及带BMS模组可能归8537的归类争议点，但核心问题已完整解答。 |
| lt_001 | 9.5 | 9.5 | 8.5 | 回答完全基于参考文档，直接引用'CIF卖方订立运输合同、支付至目的港海运费'、'运费（付至目的港）'及运费已付提单（Freight Prepaid B/L）等原文依据，无编造事实，正确确认'到港前付运费（运费预付）'符合CIF卖方承担运费的特征，且与FOB的对比准确。轻微不足：未提示CFR下卖方同样预付运费（CIF与CFR的核心区别在保险归属），仅凭'到港前付运费'不能完全排除CFR，判断维度略单一，但整体准确、有据、能解决用户疑问。 |
| priv_001 | 10.0 | 10.0 | 6.0 | 回答准确复述了SOP中'收货人与通知方不一致'的第一步——单证员须复核，确认是客户笔误还是实际收货人变更，无任何编造事实，完全基于参考上下文。但回答仅覆盖复核环节，未说明复核后的分支处理流程（笔误→截关前直接改单、改单费$50-150客户承担；实际变更→业务经理取得客户书面变更确认函；截关后发现→保函+目的港配合流程），单证员得知复核结论后仍不知下一步如何操作，解决问题的完整度不足，故有用性扣分。 |
| mh_001 | 10.0 | 10.0 | 9.5 | 回答完全基于参考上下文，无编造事实：FOB条款下运费标记为Freight Collect（运费到付、收货人在目的港支付）与知识库一致；收货人写错的后果（买方无法提货、货物滞港）及Consignee与Notify Party不一致时的复核与改单流程（截关前直接改单/截关后保函改单）均准确引用原文。两个子问题均被精准回答，仅未提及具体改单费用（$50-150/$200-500）及FOB误写Prepaid属质检红线等补充细节，有用性轻微扣分。 |

## 诚实边界
- 阶段 1 纯检索零 LLM，同配置下数字可精确复现；rerank 依赖 SiliconFlow API，服务/权重抖动时 fail-safe 退回原序——两轮变化见 diff 段
- 阶段 2 含 LLM 波动（temperature 0.1，同用例两次运行 ±5%）
- 阶段 2 的 token 来自 SSE usage 的 total_tokens，仅含 /v1/chat 回答生成；judge 兜底、embedding、rerank 的 token 不计入
- 阶段 3 为 judge 认为的通过率——judge 换模型分数不可比；judge 当前为 `zai-org/GLM-5.3-Flash`（与被测分离，无 self-preference bias）
- embedding 经 SiliconFlow API，同模型同端点；权重升级可能致 recall 微偏
- 检索质量受 hub 文档（glossary/longdocs 泛化向量）挤压——见 miss 诊断
