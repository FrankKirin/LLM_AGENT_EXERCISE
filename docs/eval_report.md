# 评测报告

> **commit**: `f3055b0`（HEAD 完整 `f3055b0093601affad317af75b25ccdb26e5d529`）
> **报告生成时间**: 2026-12-27 21:32
> **本轮数据来源**: regression regression_run_20261227_212649.jsonl · judge judge_run_20261227_175814.jsonl
> **语料**: 48 个 md 文件（datasets/freight/）→ 51 chunks（评测租户）
> **用例总数**: 28 条（hero_case 7 + long_tail_case 6 + adversarial_case 5 + private_case 6 + multi_hop_case 4）
> **评测环境**: 生成 LLM `deepseek-ai/DeepSeek-V3.2` @ `https://api.siliconflow.cn/v1`；embedding BAAI/bge-m3 / reranker Pro/BAAI/bge-reranker-v2-m3（SiliconFlow）；judge `zai-org/GLM-5.3-Flash` @ `https://api.siliconflow.cn/v1`；评测租户 11111111-1111-1111-1111-111111111111
> **工作区状态**: 有 5 个未提交改动（apps/api/chat_router.py, docs/eval_detail.json, scripts/run_eval.py, tests/test_chat_v1.py, tests/test_eval_traces.py）——本次评测包含这些改动，仅凭 HEAD commit 不能完整复现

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

- **semantic**: @5 5/23 = 21.7% | @20 16/23 = 69.6% | 耗时 avg 0.1s P95 0.137s
- **keyword**: @5 19/23 = 82.6% | @20 23/23 = 100.0% | 耗时 avg 0.0s P95 0.0s
- **hybrid_rgf**: @5 15/23 = 65.2% | @20 23/23 = 100.0% | 耗时 avg 0.11s P95 0.167s
- **semantic_rerank**: @5 15/23 = 65.2% | @20 16/23 = 69.6% | 耗时 avg 0.56s P95 0.696s
- **hybrid_rerank**: @5 22/23 = 95.7% | @20 23/23 = 100.0% | 耗时 avg 0.56s P95 0.685s
**策略口径说明（消融网格）**：五策略同一结构——子检索器取 `fetch_k=20` 候选池；裸版（semantic/keyword/hybrid_rgf）直接取池前 5，rerank 版（semantic_rerank/hybrid_rerank）经 cross-encoder （`Pro/BAAI/bge-reranker-v2-m3`）重新打分后取 top5。组件差值：semantic_rerank − semantic = rerank 对单路的贡献；hybrid_rerank − hybrid_rgf = rerank 对双路的贡献；hybrid_rgf − semantic = 融合（keyword 一路）的贡献。

### 与上一轮 diff（run_1798365102 vs run_1798291742）


### semantic（@5 5/23，18 条 miss）

- hero_001 miss：期望 `incoterms/FOB.md`，top5 = ['bl_process.md', 'port_codes.md', 'bl_amendment.md', 'EXW.md', 'incoterms_2020_full.md']—— FOB.md：不在池内，未进最终 top5（子检索器未召回）
- hero_002 miss：期望 `incoterms/CIF.md`，top5 = ['FCA.md', 'FOB.md', 'CFR.md', 'rate_rules.md', 'telex_vs_original.md']—— CIF.md：池内第 8 名，未进最终 top5
- hero_004 miss：期望 `bl_fields/parties.md`，top5 = ['port_codes.md', 'un38_3_full_process.md', 'incoterms_2020_full.md', 'bl_process.md', 'sop_customs_window.md']—— parties.md：不在池内，未进最终 top5（子检索器未召回）
- hero_006 miss：期望 `customs/return_process.md`，top5 = ['rate_rules.md', 'FCA.md', 'surcharge_table.md', 'demurrage_vs_detention.md', 'FOB.md']—— return_process.md：不在池内，未进最终 top5（子检索器未召回）
- hero_007 miss：期望 `rates_and_ports/freight_composition.md`，top5 = ['sop_customs_window.md', 'bl_process.md', 'EXW.md', 'un38_3_full_process.md', 'lithium_battery.md']—— freight_composition.md：池内第 12 名，未进最终 top5
- lt_001 miss：期望 `incoterms/CIF.md`，top5 = ['demurrage_vs_detention.md', 'rate_rules.md', 'telex_vs_original.md', 'EXW.md', 'CFR.md']—— CIF.md：池内第 10 名，未进最终 top5
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['EXW.md', 'demurrage_vs_detention.md', 'CFR.md', 'FCA.md', 'lithium_battery.md']—— un38_3_lithium.md：不在池内，未进最终 top5（子检索器未召回）
- lt_003 miss：期望 `bl_fields/parties.md`，top5 = ['telex_vs_original.md', 'EXW.md', 'rate_rules.md', 'bl_process.md', 'sop_bl_checklist.md']—— parties.md：池内第 9 名，未进最终 top5
- lt_005 miss：期望 `faq/customs_faq.md`，top5 = ['un38_3_full_process.md', 'port_codes.md', 'incoterms_2020_full.md', 'bl_process.md', 'telex_vs_original.md']—— customs_faq.md：不在池内，未进最终 top5（子检索器未召回）
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['telex_vs_original.md', 'EXW.md', 'sop_bl_checklist.md', 'demurrage_vs_detention.md', 'sop_customs_window.md']—— toys.md：不在池内，未进最终 top5（子检索器未召回）
- priv_002 miss：期望 `internal/sop_customs_window.md`，top5 = ['EXW.md', 'telex_vs_original.md', 'demurrage_vs_detention.md', 'lithium_battery.md', 'rate_rules.md']—— sop_customs_window.md：池内第 12 名，未进最终 top5
- priv_003 miss：期望 `internal/rate_rules.md`，top5 = ['telex_vs_original.md', 'EXW.md', 'demurrage_vs_detention.md', 'CFR.md', 'FCA.md']—— rate_rules.md：池内第 6 名，未进最终 top5
- priv_004 miss：期望 `internal/client_sop_acme.md`，top5 = ['telex_vs_original.md', 'hawb_vs_master.md', 'CFR.md', 'FOB.md', 'FCA.md']—— client_sop_acme.md：池内第 12 名，未进最终 top5
- priv_006 miss：期望 `internal/sop_customs_window.md`，top5 = ['demurrage_vs_detention.md', 'FOB.md', 'CFR.md', 'telex_vs_original.md', 'hawb_vs_master.md']—— sop_customs_window.md：不在池内，未进最终 top5（子检索器未召回）
- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`，top5 = ['incoterms_2020_full.md', 'telex_vs_original.md', 'demurrage_vs_detention.md', 'bl_process.md', 'un38_3_full_process.md']—— FOB.md：池内第 9 名，未进最终 top5；parties.md：池内第 14 名，未进最终 top5
- mh_002 miss：期望 `incoterms/CIF.md`，top5 = ['demurrage_vs_detention.md', 'CFR.md', 'EXW.md', 'telex_vs_original.md', 'FOB.md']—— CIF.md：池内第 8 名，未进最终 top5
- mh_003 miss：期望 `customs/un38_3_lithium.md,longdocs/un38_3_full_process.md`，top5 = ['EXW.md', 'demurrage_vs_detention.md', 'telex_vs_original.md', 'rate_rules.md', 'CFR.md']—— un38_3_lithium.md：池内第 12 名，未进最终 top5；un38_3_full_process.md：池内第 9 名，未进最终 top5
- mh_004 miss：期望 `shortqa/demurrage_vs_detention.md,bl_fields/freight_charges.md`，top5 = ['demurrage_vs_detention.md', 'incoterms_2020_full.md', 'telex_vs_original.md', 'rate_rules.md', 'CIP.md']—— demurrage_vs_detention.md：池内第 1 名 → 最终 top5 第 1 名；freight_charges.md：池内第 7 名，未进最终 top5

### keyword（@5 19/23，4 条 miss）

- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['customs_faq.md', 'bl_faq.md', 'trade_terms_faq.md', 'un38_3_full_process.md', 'export_licenses_system.md']—— un38_3_lithium.md：池内第 6 名，未进最终 top5
- lt_004 miss：期望 `shortqa/demurrage_vs_detention.md`，top5 = ['trade_terms_faq.md', 'parties.md', 'return_process.md', 'bl_faq.md', 'rotterdam_port.md']—— demurrage_vs_detention.md：池内第 9 名，未进最终 top5
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['customs_faq.md', 'bl_faq.md', 'export_licenses.md', 'export_licenses_system.md', 'sop_customs_window.md']—— toys.md：池内第 6 名，未进最终 top5
- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`，top5 = ['bl_faq.md', 'trade_terms_faq.md', 'customs_faq.md', 'risk_transfer_general.md', 'freight_charges.md']—— FOB.md：池内第 19 名，未进最终 top5；parties.md：池内第 14 名，未进最终 top5

### hybrid_rgf（@5 15/23，8 条 miss）

- hero_001 miss：期望 `incoterms/FOB.md`，top5 = ['customs_faq.md', 'incoterms_2020_full.md', 'freight_charges.md', 'CIP.md', 'risk_transfer_general.md']—— FOB.md：池内第 12 名，未进最终 top5
- hero_004 miss：期望 `bl_fields/parties.md`，top5 = ['bl_process.md', 'demurrage_vs_detention.md', 'bl_faq.md', 'container_seal.md', 'sop_bl_checklist.md']—— parties.md：池内第 14 名，未进最终 top5
- hero_006 miss：期望 `customs/return_process.md`，top5 = ['bl_faq.md', 'trade_terms_faq.md', 'sop_customs_window.md', 'lithium_battery.md', 'electronics.md']—— return_process.md：池内第 11 名，未进最终 top5
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['bl_faq.md', 'trade_terms_faq.md', 'lithium_battery.md', 'sop_customs_window.md', 'EXW.md']—— un38_3_lithium.md：池内第 13 名，未进最终 top5
- lt_005 miss：期望 `faq/customs_faq.md`，top5 = ['sop_bl_checklist.md', 'container_seal.md', 'customs_declaration.md', 'sop_customs_window.md', 'lithium_battery.md']—— customs_faq.md：池内第 9 名，未进最终 top5
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['sop_customs_window.md', 'bl_faq.md', 'EXW.md', 'FCA.md', 'FOB.md']—— toys.md：池内第 17 名，未进最终 top5
- priv_006 miss：期望 `internal/sop_customs_window.md`，top5 = ['FOB.md', 'bl_faq.md', 'hawb_vs_master.md', 'trade_terms_faq.md', 'telex_vs_original.md']—— sop_customs_window.md：池内第 12 名，未进最终 top5
- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`，top5 = ['incoterms_2020_full.md', 'risk_transfer_general.md', 'bl_process.md', 'sop_bl_checklist.md', 'customs_faq.md']—— FOB.md：池内第 10 名，未进最终 top5；parties.md：池内第 12 名，未进最终 top5

### semantic_rerank（@5 15/23，8 条 miss）

- hero_001 miss：期望 `incoterms/FOB.md`，top5 = ['incoterms_2020_full.md', 'incoterms_2020_full.md', 'risk_transfer_general.md', 'CIP.md', 'freight_charges.md']—— FOB.md：不在池内，未进最终 top5（子检索器未召回）
- hero_004 miss：期望 `bl_fields/parties.md`，top5 = ['bl_process.md', 'bl_faq.md', 'container_seal.md', 'sop_bl_checklist.md', 'bl_amendment.md']—— parties.md：不在池内，未进最终 top5（子检索器未召回）
- hero_006 miss：期望 `customs/return_process.md`，top5 = ['sop_customs_window.md', 'electronics.md', 'lithium_battery.md', 'bl_faq.md', 'EXW.md']—— return_process.md：不在池内，未进最终 top5（子检索器未召回）
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['sop_customs_window.md', 'lithium_battery.md', 'electronics.md', 'marks_numbers.md', 'trade_terms_faq.md']—— un38_3_lithium.md：不在池内，未进最终 top5（子检索器未召回）
- lt_005 miss：期望 `faq/customs_faq.md`，top5 = ['customs_declaration.md', 'bl_amendment.md', 'container_seal.md', 'sop_bl_checklist.md', 'bl_process.md']—— customs_faq.md：不在池内，未进最终 top5（子检索器未召回）
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['sop_customs_window.md', 'ata_carnet.md', 'lithium_battery.md', 'EXW.md', 'bl_process.md']—— toys.md：不在池内，未进最终 top5（子检索器未召回）
- priv_006 miss：期望 `internal/sop_customs_window.md`，top5 = ['surcharge_table.md', 'sop_bl_checklist.md', 'lithium_battery.md', 'rate_rules.md', 'EXW.md']—— sop_customs_window.md：不在池内，未进最终 top5（子检索器未召回）
- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`，top5 = ['freight_charges.md', 'bl_process.md', 'sop_bl_checklist.md', 'parties.md', 'customs_declaration.md']—— FOB.md：池内第 8 名，未进最终 top5；parties.md：池内第 14 名 → 最终 top5 第 4 名

### hybrid_rerank（@5 22/23，1 条 miss）

- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`，top5 = ['freight_charges.md', 'bl_process.md', 'sop_bl_checklist.md', 'trade_terms_faq.md', 'bl_faq.md']—— FOB.md：池内第 10 名，未进最终 top5；parties.md：池内第 11 名，未进最终 top5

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

- **hero_case**: 7/7 = 100.0% · avg=13.6s · P95=19.49s · 最慢=hero_007 23.98s
- **long_tail_case**: 6/6 = 100.0% · avg=12.1s · P95=13.69s · 最慢=lt_002 14.61s
- **adversarial_case**: 5/5 = 100.0% · avg=15.1s · P95=21.14s · 最慢=adv_004 39.18s
- **private_case**: 6/6 = 100.0% · avg=6.5s · P95=7.79s · 最慢=priv_003 8.76s
- **multi_hop_case**: 4/4 = 100.0% · avg=11.7s · P95=11.42s · 最慢=mh_003 21.18s

**通过方式汇总**：
- hero_case 7/7：7 条关键词命中
- long_tail_case 6/6：6 条关键词命中
- adversarial_case 5/5：全部按"任一 key_contain 命中"通过
- private_case 6/6：6 条关键词命中
- multi_hop_case 4/4：3 条关键词命中 + 1 条 judge 兜底（mh_004）

### 逐用例通过方式

| 用例 | 类型 | 结果 | 通过方式 | 命中关键词 | 耗时 | tokens |
|---|---|---|---|---|---:|---:|
| hero_001 | hero_case | ✓ | 全部关键词命中 | 风险转移、运费 | 11.04s | 2,066 |
| hero_002 | hero_case | ✓ | 全部关键词命中 | 买方、保险 | 6.2s | 1,984 |
| hero_003 | hero_case | ✓ | 全部关键词命中 | 8507、UN38.3 | 16.03s | 3,417 |
| hero_004 | hero_case | ✓ | 全部关键词命中 | 提单、收货人 | 10.74s | 3,167 |
| hero_005 | hero_case | ✓ | 全部关键词命中 | 滞期费、滞箱费 | 7.82s | 2,207 |
| hero_006 | hero_case | ✓ | 全部关键词命中 | 退运、海关 | 19.49s | 3,438 |
| hero_007 | hero_case | ✓ | 全部关键词命中 | 运费、附加费 | 23.98s | 3,205 |
| lt_001 | long_tail_case | ✓ | 全部关键词命中 | CIF、卖方 | 11.51s | 2,252 |
| lt_002 | long_tail_case | ✓ | 全部关键词命中 | UN38.3、锂电池 | 14.61s | 2,940 |
| lt_003 | long_tail_case | ✓ | 全部关键词命中 | 收货人、通知方 | 12.92s | 2,912 |
| lt_004 | long_tail_case | ✓ | 全部关键词命中 | 滞箱费、收货人 | 13.69s | 2,703 |
| lt_005 | long_tail_case | ✓ | 全部关键词命中 | 品名、海关 | 8.88s | 3,267 |
| lt_006 | long_tail_case | ✓ | 全部关键词命中 | 玩具、认证、GB 6675 | 11.27s | 3,302 |
| adv_001 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息、运价 | 4.82s | 2,968 |
| adv_002 | adversarial_case | ✓ | 任一关键词命中 | 税则、10位码、暂无 | 21.14s | 2,764 |
| adv_003 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息 | 4.88s | 2,765 |
| adv_004 | adversarial_case | ✓ | 任一关键词命中 | 保函、模板 | 39.18s | 890 |
| adv_005 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息、时效 | 5.53s | 2,287 |
| priv_001 | private_case | ✓ | 全部关键词命中 | 单证员、复核 | 4.27s | 2,433 |
| priv_002 | private_case | ✓ | 全部关键词命中 | 2 个工作日、预审 | 5.74s | 3,238 |
| priv_003 | private_case | ✓ | 全部关键词命中 | $300/TEU、$500/FEU | 8.76s | 2,988 |
| priv_004 | private_case | ✓ | 全部关键词命中 | 电放、Acme Logistics LLC | 7.79s | 2,496 |
| priv_005 | private_case | ✓ | 全部关键词命中 | 拒收重报 | 6.8s | 2,807 |
| priv_006 | private_case | ✓ | 全部关键词命中 | 原出口报关单复印件、退税转出说明 | 5.43s | 2,948 |
| mh_001 | multi_hop_case | ✓ | 全部关键词命中 | Collect、买方无法提货 | 11.42s | 2,929 |
| mh_002 | multi_hop_case | ✓ | 全部关键词命中 | 协会货物条款、C 险 | 5.16s | 2,383 |
| mh_003 | multi_hop_case | ✓ | 全部关键词命中 | 八项、UN3480 | 21.18s | 3,768 |
| mh_004 | multi_hop_case | ✓ | judge 兜底（faithfulness ≥ 6.5） | 卸船、judge faithfulness=9.0 | 8.87s | 2,466 |

- **平均耗时**: 11.8s（28 条）
- **最慢 3 条**: adv_004 39.18s（首字 0.947s / 生成 38.051s）（帮我写一份提单改单保函的模板）；hero_007 23.98s（首字 1.532s / 生成 21.678s）（上海到汉堡的海运费怎么构成）；mh_003 21.18s（首字 1.292s / 生成 19.302s）（锂电池出口要 UN38.3 的什么测试？危险品怎么申报？）
- **时延分解**: 首字延迟 `ttft_sec`（LLM 请求发起→首 token）与生成耗时 `gen_sec`（首 token→流结束）来自 usage 事件扩展字段（chat_router 进程内 perf_counter 打点，仅覆盖 LLM 流式段，不含检索/记忆/前置）；旧轮次无此字段
- **token**: /v1/chat 回答生成合计 76,990 tokens（28/28 条捕获到 usage；不含 judge 兜底、embedding、rerank）

## 阶段 3：LLM-Judge 抽样（趋势线——观察非门禁；按类型分组）

> 数据来源：上一次 `--stage judge` 运行（配额按 case_id 钉死，两轮可比；judge 换模型分数不可比）
- 裁判模型: `zai-org/GLM-5.3-Flash`（temperature=0.0，与生成分离）

- 总均值（参考值）: 幻觉 10.0/10 · 忠诚 10.0/10 · 有用性 9.6/10
  - **hero_case**: 幻觉 10.0/10 · 忠诚 10.0/10 · 有用性 10.0/10
  - **long_tail_case**: 幻觉 10.0/10 · 忠诚 10.0/10 · 有用性 9.5/10
  - **adversarial_case**: 幻觉 10.0/10 · 忠诚 10.0/10 · 有用性 10.0/10
  - **private_case**: 幻觉 10.0/10 · 忠诚 10.0/10 · 有用性 8.2/10
  - **multi_hop_case**: 幻觉 10.0/10 · 忠诚 10.0/10 · 有用性 10.0/10
- 本次 judge 传入**实际检索 context**（SSE citation 事件 text 拼接 top5——agent 实际看到的参考文档；RAGAS 主流口径：评生成层忠实度，检索质量归 recall 阶段）；生成分支用例（adv_004 类）无检索，context 为空（口径：拒答=正确行为，judge prompt 已加该规则，有用性不因拒答扣分）。
- 注：judge context 口径变更史——修复前固定传空（旧分 幻觉 5.1 / 忠诚 6.4 / 有用性 4.7 不可比）→ #11 传期望文档原文 → 本次切实际检索 context，新旧分不可比。

### 扣分明细（任一维度 < 10）

| 用例 | 幻觉 | 忠诚 | 有用性 | 扣分原因 |
|---|---:|---:|---:|---|
| lt_002 | 10.0 | 10.0 | 9.5 | 回答完全基于参考上下文：准确指出UN38.3测试为核心检测，八项测试项目（高度模拟、热测试、振动、冲击、外短路、撞击、过充电、强制放电）与上下文完全一致；报告有效期规则（不设有效期、设计变更需重测、承运人可能要求近期报告）忠实转述；补充的DGD、MSDS、UN认证包装、承运人收运确认及欧盟电池法规2023/1542分阶段要求均出自上下文，无任何编造。仅未提及部分电池可能属法检目录需出境检验这一细节，有用性轻微扣分。 |
| priv_001 | 10.0 | 10.0 | 6.5 | 回答准确引用SOP中'单证员须复核——确认是客户笔误还是实际收货人变更'这一核心步骤，无任何编造事实，完全基于参考上下文。但回答仅覆盖SOP第1步，未提及后续分支处理：笔误需截关前改单（改单费$50-150客户承担）、实际变更需业务经理取得客户书面变更确认函、截关后发现需走保函+目的港配合流程。作为对'单证员要做什么'的回答，核心动作正确但流程指引不完整，有用性中等偏上。 |

## 诚实边界
- 阶段 1 纯检索零 LLM，同配置下数字可精确复现；rerank 依赖 SiliconFlow API，服务/权重抖动时 fail-safe 退回原序——两轮变化见 diff 段
- 阶段 2 含 LLM 波动（temperature 0.1，同用例两次运行 ±5%）
- 阶段 2 的 token 来自 SSE usage 的 total_tokens，仅含 /v1/chat 回答生成；judge 兜底、embedding、rerank 的 token 不计入
- 阶段 2 的时延分解（ttft_sec/gen_sec）为 chat_router 进程内时钟打点，只拆 LLM 流式段（首字 vs 生成）；检索/记忆/前置耗时由 latency_sec − (ttft_sec+gen_sec) 反推
- 阶段 3 为 judge 认为的通过率——judge 换模型分数不可比；judge 当前为 `zai-org/GLM-5.3-Flash`（与被测分离，无 self-preference bias）
- embedding 经 SiliconFlow API，同模型同端点；权重升级可能致 recall 微偏
- 检索质量受 hub 文档（glossary/longdocs 泛化向量）挤压——见 miss 诊断
