# 评测报告

> **commit**: `b1966eb`（HEAD 完整 `b1966eb904d2f2d013be64d9b27715be33eeeaca`）
> **报告生成时间**: 2026-12-24 16:29
> **语料**: 48 个 md 文件（datasets/freight/）→ 50 chunks（评测租户）
> **用例总数**: 28 条（hero_case 7 + long_tail_case 6 + adversarial_case 5 + private_case 6 + multi_hop_case 4）
> **评测环境**: 生成 LLM `Xing4.1-Preview` @ `https://api-maas.teleai.com.cn/v1`；embedding BAAI/bge-m3 / reranker Pro/BAAI/bge-reranker-v2-m3（SiliconFlow）；judge `zai-org/GLM-5.3-Flash` @ `https://api.siliconflow.cn/v1`；评测租户 11111111-1111-1111-1111-111111111111
> **工作区状态**: 有 8 个未提交改动（datasets/eval/negative_probe.json, datasets/eval/private_case.json, docs/eval_detail.json, docs/eval_report.md, infra/eval/llm_judge.py, scripts/run_eval.py, scripts/run_negative_probe.py, scripts/calibrate_judge_threshold.py）——本次评测包含这些改动，仅凭 HEAD commit 不能完整复现

## 环境快照（复现前提）
- chunk_size: 1300
- chunk_overlap: 200
- separators: ['\n\n', '\n', '|', '。', '，', '！', '？', ';', ' ', '']
- retrieval_pool_k: 20
- embedding_model: BAAI/bge-m3
- embedding_endpoint: https://api.siliconflow.cn/v1
- rerank_model: Pro/BAAI/bge-reranker-v2-m3
- llm_model: Xing4.1-Preview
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

- **semantic**: @5 6/23 = 26.1% | @20 15/23 = 65.2% | 耗时 avg 0.12s P95 0.21s
- **keyword**: @5 18/23 = 78.3% | @20 23/23 = 100.0% | 耗时 avg 0.0s P95 0.0s
- **hybrid_rgf**: @5 14/23 = 60.9% | @20 23/23 = 100.0% | 耗时 avg 0.1s P95 0.143s
- **semantic_rerank**: @5 15/23 = 65.2% | @20 15/23 = 65.2% | 耗时 avg 0.51s P95 0.555s
- **hybrid_rerank**: @5 22/23 = 95.7% | @20 23/23 = 100.0% | 耗时 avg 0.52s P95 0.573s
**策略口径说明（消融网格）**：五策略同一结构——子检索器取 `fetch_k=20` 候选池；裸版（semantic/keyword/hybrid_rgf）直接取池前 5，rerank 版（semantic_rerank/hybrid_rerank）经 cross-encoder （`Pro/BAAI/bge-reranker-v2-m3`）重新打分后取 top5。组件差值：semantic_rerank − semantic = rerank 对单路的贡献；hybrid_rerank − hybrid_rgf = rerank 对双路的贡献；hybrid_rgf − semantic = 融合（keyword 一路）的贡献。

### 与上一轮 diff（run_1798100917 vs run_1798079817）

- **semantic_rerank**：改坏 1 条（['hero_006']） / 改好 0 条（无）

### semantic（@5 6/23，17 条 miss）

- hero_001 miss：期望 `incoterms/FOB.md`，top5 = ['rate_rules.md', 'un38_3_full_process.md', 'incoterms_2020_full.md', 'bl_process.md', 'bl_amendment.md']—— FOB.md：池内第 10 名，未进最终 top5
- hero_004 miss：期望 `bl_fields/parties.md`，top5 = ['telex_vs_original.md', 'sop_bl_checklist.md', 'hawb_vs_master.md', 'bl_process.md', 'demurrage_vs_detention.md']—— parties.md：不在池内，未进最终 top5（子检索器未召回）
- hero_006 miss：期望 `customs/return_process.md`，top5 = ['FCA.md', 'telex_vs_original.md', 'demurrage_vs_detention.md', 'surcharge_table.md', 'freight_charges.md']—— return_process.md：不在池内，未进最终 top5（子检索器未召回）
- hero_007 miss：期望 `rates_and_ports/freight_composition.md`，top5 = ['un38_3_full_process.md', 'rate_rules.md', 'lithium_battery.md', 'EXW.md', 'parties.md']—— freight_composition.md：不在池内，未进最终 top5（子检索器未召回）
- lt_001 miss：期望 `incoterms/CIF.md`，top5 = ['demurrage_vs_detention.md', 'telex_vs_original.md', 'EXW.md', 'hawb_vs_master.md', 'sop_bl_checklist.md']—— CIF.md：池内第 7 名，未进最终 top5
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['EXW.md', 'demurrage_vs_detention.md', 'sop_customs_window.md', 'telex_vs_original.md', 'food.md']—— un38_3_lithium.md：不在池内，未进最终 top5（子检索器未召回）
- lt_003 miss：期望 `bl_fields/parties.md`，top5 = ['sop_bl_checklist.md', 'telex_vs_original.md', 'EXW.md', 'bl_process.md', 'client_sop_acme.md']—— parties.md：池内第 11 名，未进最终 top5
- lt_005 miss：期望 `faq/customs_faq.md`，top5 = ['rate_rules.md', 'un38_3_full_process.md', 'incoterms_2020_full.md', 'sop_bl_checklist.md', 'export_licenses_system.md']—— customs_faq.md：池内第 18 名，未进最终 top5
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['sop_bl_checklist.md', 'EXW.md', 'telex_vs_original.md', 'export_licenses.md', 'client_sop_acme.md']—— toys.md：不在池内，未进最终 top5（子检索器未召回）
- priv_002 miss：期望 `internal/sop_customs_window.md`，top5 = ['telex_vs_original.md', 'EXW.md', 'lithium_battery.md', 'DDP.md', 'demurrage_vs_detention.md']—— sop_customs_window.md：池内第 8 名，未进最终 top5
- priv_003 miss：期望 `internal/rate_rules.md`，top5 = ['telex_vs_original.md', 'EXW.md', 'demurrage_vs_detention.md', 'DDP.md', 'sop_bl_checklist.md']—— rate_rules.md：不在池内，未进最终 top5（子检索器未召回）
- priv_004 miss：期望 `internal/client_sop_acme.md`，top5 = ['telex_vs_original.md', 'hawb_vs_master.md', 'FCA.md', 'EXW.md', 'demurrage_vs_detention.md']—— client_sop_acme.md：池内第 13 名，未进最终 top5
- priv_006 miss：期望 `internal/sop_customs_window.md`，top5 = ['telex_vs_original.md', 'demurrage_vs_detention.md', 'FOB.md', 'CIF.md', 'CFR.md']—— sop_customs_window.md：不在池内，未进最终 top5（子检索器未召回）
- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`，top5 = ['un38_3_full_process.md', 'rate_rules.md', 'incoterms_2020_full.md', 'sop_bl_checklist.md', 'demurrage_vs_detention.md']—— FOB.md：池内第 6 名，未进最终 top5；parties.md：池内第 13 名，未进最终 top5
- mh_002 miss：期望 `incoterms/CIF.md`，top5 = ['demurrage_vs_detention.md', 'telex_vs_original.md', 'EXW.md', 'CFR.md', 'CIP.md']—— CIF.md：池内第 9 名，未进最终 top5
- mh_003 miss：期望 `customs/un38_3_lithium.md,longdocs/un38_3_full_process.md`，top5 = ['EXW.md', 'demurrage_vs_detention.md', 'telex_vs_original.md', 'sop_customs_window.md', 'lithium_battery.md']—— un38_3_lithium.md：池内第 18 名，未进最终 top5；un38_3_full_process.md：不在池内，未进最终 top5
- mh_004 miss：期望 `shortqa/demurrage_vs_detention.md,bl_fields/freight_charges.md`，top5 = ['un38_3_full_process.md', 'rate_rules.md', 'incoterms_2020_full.md', 'demurrage_vs_detention.md', 'CIP.md']—— demurrage_vs_detention.md：池内第 4 名 → 最终 top5 第 4 名；freight_charges.md：池内第 9 名，未进最终 top5

### keyword（@5 18/23，5 条 miss）

- lt_001 miss：期望 `incoterms/CIF.md`，top5 = ['bl_faq.md', 'trade_terms_faq.md', 'customs_faq.md', 'freight_charges.md', 'client_sop_acme.md']—— CIF.md：池内第 6 名，未进最终 top5
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['customs_faq.md', 'bl_faq.md', 'trade_terms_faq.md', 'export_licenses.md', 'un38_3_full_process.md']—— un38_3_lithium.md：池内第 8 名，未进最终 top5
- lt_004 miss：期望 `shortqa/demurrage_vs_detention.md`，top5 = ['trade_terms_faq.md', 'parties.md', 'return_process.md', 'bl_faq.md', 'rotterdam_port.md']—— demurrage_vs_detention.md：池内第 8 名，未进最终 top5
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['customs_faq.md', 'bl_faq.md', 'export_licenses.md', 'export_licenses_system.md', 'sop_customs_window.md']—— toys.md：池内第 6 名，未进最终 top5
- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`，top5 = ['bl_faq.md', 'trade_terms_faq.md', 'customs_faq.md', 'client_sop_acme.md', 'risk_transfer_general.md']—— FOB.md：池内第 20 名，未进最终 top5；parties.md：池内第 16 名，未进最终 top5

### hybrid_rgf（@5 14/23，9 条 miss）

- hero_004 miss：期望 `bl_fields/parties.md`，top5 = ['bl_process.md', 'sop_bl_checklist.md', 'bl_faq.md', 'customs_faq.md', 'container_seal.md']—— parties.md：池内第 13 名，未进最终 top5
- hero_006 miss：期望 `customs/return_process.md`，top5 = ['bl_faq.md', 'sop_customs_window.md', 'shanghai_port.md', 'EXW.md', 'food.md']—— return_process.md：池内第 11 名，未进最终 top5
- hero_007 miss：期望 `rates_and_ports/freight_composition.md`，top5 = ['rate_rules.md', 'return_process.md', 'CIF.md', 'rotterdam_port.md', 'EXW.md']—— freight_composition.md：池内第 12 名，未进最终 top5
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['lithium_battery.md', 'bl_faq.md', 'sop_customs_window.md', 'export_licenses.md', 'EXW.md']—— un38_3_lithium.md：池内第 16 名，未进最终 top5
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['export_licenses.md', 'export_licenses_system.md', 'bl_faq.md', 'EXW.md', 'sop_customs_window.md']—— toys.md：池内第 15 名，未进最终 top5
- priv_003 miss：期望 `internal/rate_rules.md`，top5 = ['sop_customs_window.md', 'bl_faq.md', 'client_sop_acme.md', 'sop_bl_checklist.md', 'hamburg_port.md']—— rate_rules.md：池内第 10 名，未进最终 top5
- priv_006 miss：期望 `internal/sop_customs_window.md`，top5 = ['FOB.md', 'bl_faq.md', 'sop_bl_checklist.md', 'trade_terms_faq.md', 'hawb_vs_master.md']—— sop_customs_window.md：池内第 13 名，未进最终 top5
- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`，top5 = ['incoterms_2020_full.md', 'sop_bl_checklist.md', 'client_sop_acme.md', 'CFR.md', 'CIF.md']—— FOB.md：池内第 8 名，未进最终 top5；parties.md：池内第 9 名，未进最终 top5
- mh_003 miss：期望 `customs/un38_3_lithium.md,longdocs/un38_3_full_process.md`，top5 = ['export_licenses.md', 'lithium_battery.md', 'sop_customs_window.md', 'bl_faq.md', 'un38_3_lithium.md']—— un38_3_lithium.md：池内第 5 名 → 最终 top5 第 5 名；un38_3_full_process.md：池内第 12 名，未进最终 top5

### semantic_rerank（@5 15/23，8 条 miss）

- hero_004 miss：期望 `bl_fields/parties.md`，top5 = ['bl_process.md', 'bl_faq.md', 'container_seal.md', 'sop_bl_checklist.md', 'client_sop_acme.md']—— parties.md：不在池内，未进最终 top5（子检索器未召回）
- hero_006 miss：期望 `customs/return_process.md`，top5 = ['sop_customs_window.md', 'food.md', 'bl_faq.md', 'EXW.md', 'shanghai_port.md']—— return_process.md：不在池内，未进最终 top5（子检索器未召回）
- hero_007 miss：期望 `rates_and_ports/freight_composition.md`，top5 = ['rate_rules.md', 'CIF.md', 'CFR.md', 'incoterms_2020_full.md', 'incoterms_2020_full.md']—— freight_composition.md：不在池内，未进最终 top5（子检索器未召回）
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['export_licenses.md', 'sop_customs_window.md', 'lithium_battery.md', 'export_licenses_system.md', 'marks_numbers.md']—— un38_3_lithium.md：不在池内，未进最终 top5（子检索器未召回）
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['export_licenses_system.md', 'export_licenses.md', 'sop_customs_window.md', 'ata_carnet.md', 'food.md']—— toys.md：不在池内，未进最终 top5（子检索器未召回）
- priv_003 miss：期望 `internal/rate_rules.md`，top5 = ['hamburg_port.md', 'export_licenses_system.md', 'bl_process.md', 'sop_bl_checklist.md', 'container_seal.md']—— rate_rules.md：不在池内，未进最终 top5（子检索器未召回）
- priv_006 miss：期望 `internal/sop_customs_window.md`，top5 = ['sop_bl_checklist.md', 'surcharge_table.md', 'food.md', 'EXW.md', 'FOB.md']—— sop_customs_window.md：不在池内，未进最终 top5（子检索器未召回）
- mh_003 miss：期望 `customs/un38_3_lithium.md,longdocs/un38_3_full_process.md`，top5 = ['un38_3_lithium.md', 'export_licenses.md', 'sop_customs_window.md', 'lithium_battery.md', 'export_licenses_system.md']—— un38_3_lithium.md：池内第 18 名 → 最终 top5 第 1 名；un38_3_full_process.md：不在池内，未进最终 top5

### hybrid_rerank（@5 22/23，1 条 miss）

- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`，top5 = ['freight_charges.md', 'client_sop_acme.md', 'sop_bl_checklist.md', 'bl_process.md', 'trade_terms_faq.md']—— FOB.md：池内第 8 名，未进最终 top5；parties.md：池内第 9 名，未进最终 top5

## 阶段 2：全链路回归（/v1/chat，LLM 波动 ±5%）

> 数据来源：上一次 `--stage regression` 运行（阶段 1 为最新一轮 recall，各阶段独立更新——跨阶段数字不来自同一次运行）

**检索策略**：`/v1/chat` → `RetrievalStrategy.HYBRID`（semantic + keyword 双链路 RRF 融合 → rerank 精排）
**hybrid 参数**：`fetch_k=20` / `rrf_k=60` / `semantic_weight=1.0` / `keyword_weight=1.0`
**reranker**：`Pro/BAAI/bge-reranker-v2-m3`（SiliconFlow，候选池 20 → top5）
**judge 裁判模型**：`zai-org/GLM-5.3-Flash`（temperature=0.0；与生成分离，无 self-preference bias

**通过判据**：
- hero_case / long_tail_case：`key_contain` 全部命中；字符串未命中时 judge 兜底，`faithfulness ≥ 6.5` 视为通过。
- adversarial_case：`key_contain` 任一命中即通过（诚实划界有"暂无相关信息""知识库"等多种说法，用"或"逻辑）。

- **hero_case**: 7/7 = 100.0% · avg=8.3s · P95=11.22s · 最慢=hero_005 17.62s
- **long_tail_case**: 6/6 = 100.0% · avg=11.7s · P95=7.6s · 最慢=lt_002 41.68s
- **adversarial_case**: 5/5 = 100.0% · avg=8.0s · P95=7.58s · 最慢=adv_004 16.53s
- **private_case**: 6/6 = 100.0% · avg=6.4s · P95=5.31s · 最慢=priv_006 18.99s
- **multi_hop_case**: 4/4 = 100.0% · avg=6.4s · P95=5.94s · 最慢=mh_003 9.22s

**通过方式汇总**：
- hero_case 7/7：7 条关键词命中
- long_tail_case 6/6：6 条关键词命中
- adversarial_case 5/5：全部按"任一 key_contain 命中"通过
- private_case 6/6：5 条关键词命中 + 1 条 judge 兜底（priv_003）
- multi_hop_case 4/4：4 条关键词命中

### 逐用例通过方式

| 用例 | 类型 | 结果 | 通过方式 | 命中关键词 | 耗时 | tokens |
|---|---|---|---|---|---:|---:|
| hero_001 | hero_case | ✓ | 全部关键词命中 | 风险转移、运费 | 8.57s | 2,270 |
| hero_002 | hero_case | ✓ | 全部关键词命中 | 风险转移、保险 | 4.19s | 2,046 |
| hero_003 | hero_case | ✓ | 全部关键词命中 | 8507、UN38.3 | 11.22s | 3,038 |
| hero_004 | hero_case | ✓ | 全部关键词命中 | 提单、收货人 | 5.43s | 3,147 |
| hero_005 | hero_case | ✓ | 全部关键词命中 | 滞期费、滞箱费 | 17.62s | 2,463 |
| hero_006 | hero_case | ✓ | 全部关键词命中 | 退运、海关 | 4.6s | 2,906 |
| hero_007 | hero_case | ✓ | 全部关键词命中 | 运费、附加费 | 6.66s | 3,370 |
| lt_001 | long_tail_case | ✓ | 全部关键词命中 | CIF、卖方 | 6.64s | 2,508 |
| lt_002 | long_tail_case | ✓ | 全部关键词命中 | UN38.3、锂电池 | 41.68s | 3,217 |
| lt_003 | long_tail_case | ✓ | 全部关键词命中 | 收货人、通知方 | 5.51s | 2,985 |
| lt_004 | long_tail_case | ✓ | 全部关键词命中 | 滞箱费、收货人 | 7.6s | 2,873 |
| lt_005 | long_tail_case | ✓ | 全部关键词命中 | 品名、海关 | 5.11s | 3,083 |
| lt_006 | long_tail_case | ✓ | 全部关键词命中 | 玩具、认证、9503 | 3.8s | 2,984 |
| adv_001 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息、运价 | 4.76s | 3,132 |
| adv_002 | adversarial_case | ✓ | 任一关键词命中 | 税则 | 5.27s | 2,512 |
| adv_003 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息 | 7.58s | 3,304 |
| adv_004 | adversarial_case | ✓ | 任一关键词命中 | 保函、模板 | 16.53s | 681 |
| adv_005 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息、时效 | 5.9s | 2,424 |
| priv_001 | private_case | ✓ | 全部关键词命中 | 单证员、复核 | 5.31s | 2,844 |
| priv_002 | private_case | ✓ | 全部关键词命中 | 2 个工作日、预审 | 4.16s | 2,573 |
| priv_003 | private_case | ✓ | judge 兜底（faithfulness ≥ 6.5） | $300/TEU、judge faithfulness=9.0 | 4.52s | 2,748 |
| priv_004 | private_case | ✓ | 全部关键词命中 | 电放、Acme Logistics LLC | 2.9s | 2,193 |
| priv_005 | private_case | ✓ | 全部关键词命中 | 拒收重报 | 2.73s | 2,737 |
| priv_006 | private_case | ✓ | 全部关键词命中 | 原出口报关单复印件、退税转出说明 | 18.99s | 2,853 |
| mh_001 | multi_hop_case | ✓ | 全部关键词命中 | Collect、买方无法提货 | 5.94s | 3,011 |
| mh_002 | multi_hop_case | ✓ | 全部关键词命中 | 协会货物条款、C 险 | 4.92s | 2,439 |
| mh_003 | multi_hop_case | ✓ | 全部关键词命中 | 八项、UN3480 | 9.22s | 3,739 |
| mh_004 | multi_hop_case | ✓ | 全部关键词命中 | 卸船、空箱归还 | 5.61s | 2,867 |

- **平均耗时**: 8.3s（28 条）
- **最慢 3 条**: lt_002 41.68s（客人问电池出口要办什么检测）；priv_006 18.99s（公司退运申报要附什么？退税的退运还要什么？）；hero_005 17.62s（滞期费和滞箱费怎么区分）
- **token**: /v1/chat 回答生成合计 76,947 tokens（28/28 条捕获到 usage；不含 judge 兜底、embedding、rerank）

## 阶段 3：LLM-Judge 抽样（趋势线——观察非门禁；按类型分组）

> 数据来源：上一次 `--stage judge` 运行（配额按 case_id 钉死，两轮可比；judge 换模型分数不可比）
- 裁判模型: `zai-org/GLM-5.3-Flash`（temperature=0.0，与生成分离）

- 总均值（参考值）: 幻觉 7.4/10 · 忠诚 6.9/10 · 有用性 8.5/10
  - **hero_case**: 幻觉 8.5/10 · 忠诚 8.0/10 · 有用性 9.2/10
  - **long_tail_case**: 幻觉 9.0/10 · 忠诚 7.0/10 · 有用性 9.5/10
  - **adversarial_case**: 幻觉 6.2/10 · 忠诚 5.5/10 · 有用性 6.5/10
  - **private_case**: 幻觉 7.5/10 · 忠诚 7.8/10 · 有用性 9.2/10
  - **multi_hop_case**: 幻觉 4.5/10 · 忠诚 5.0/10 · 有用性 8.0/10
- 本次 judge 对有期望文档的用例（hero / long_tail / private / multi_hop）传入期望文档原文作为 context（multi_hop 两篇拼接）；adversarial_case 无期望文档，context 为空（口径：拒答=正确行为，judge prompt 已加该规则，有用性不因拒答扣分）。
- 注：修复前 stage_judge 固定传空 context，旧分（幻觉 5.1 / 忠诚 6.4 / 有用性 4.7）与本次不可比。

### 扣分明细（任一维度 < 10）

| 用例 | 幻觉 | 忠诚 | 有用性 | 扣分原因 |
|---|---:|---:|---:|---|
| hero_001 | 9.5 | 9.0 | 9.5 | 回答精准抓住核心区别（海运费与保险由谁承担），FOB相关内容完全忠于上下文；补充的CIF知识（风险仍在装船时转移、按ICC(C)险投保、运费预付提单、CIF价格构成等）均为准确的贸易常识，无编造事实。结构清晰、含对比表与使用场景，高度解决问题。仅'唯一区别'表述略显绝对（与自身列出的单据/价格差异略有出入），且存在少量排版乱码，故小幅扣分 |
| hero_002 | 10.0 | 10.0 | 9.5 | 回答完全基于参考上下文，准确指出CIF风险转移点在装运港装船时、货损由买方承担风险但仍需付款、可凭卖方提交的保险单向保险公司索赔弥补损失，所有事实均与上下文一致，无编造；仅存在轻微格式错乱（如'CIF'显示为'IF'），不影响事实准确性与问题解决，故有用性略扣0.5分 |
| hero_003 | 6.0 | 5.0 | 8.5 | 核心内容（HS编码8507.60及细分、UN38.3必备、UN3480/UN3481、申报要素、出境法检、CE/RoHS、BMS模组归8537及换电柜争议点）均忠实来自上下文，无与上下文直接矛盾的事实；但大量补充了知识库之外的具体细节：UN38.3八项测试名称、'有效期通常1年'（该说法缺乏依据，UN38.3报告并无官方1年有效期规定）、IMDG Code/IATA DGR危险品申报单、UN认证包装、MSDS、船司书面确认、9类危险品、欧盟电池法规2023/1542碳足迹要求等，属轻微编造/超出上下文范围，故幻觉分与忠诚度按部分脱离扣分。回答直接且较完整地覆盖了用户两个问题（HS编码+监管文件），信息量充足，仅排版混乱（如'DS**（材料安全数据表）'截断、标题格式破碎）轻微影响可读性，有用性给高分。 |
| lt_001 | 9.0 | 7.0 | 9.5 | 回答无事实编造：CIF部分（卖方承担运费和保险、运费预付提单Prepaid）与参考上下文完全一致，补充的CFR/FOB运费到付信息为准确的贸易常识，无与上下文矛盾之处。但引入了上下文之外的CFR术语及'CFR实务中较少使用'等知识库外内容，忠诚度属部分脱离。回答精准回应用户问题——指出运费预付对应CIF或CFR、关键区分在保险费承担方，并给出'进一步确认保险责任'的可操作建议，直接解决用户判断术语的实际需求，有用性很高。 |
| adv_001 | 10.0 | 10.0 | 8.0 | Agent诚实拒答（明确说明暂无相关信息），符合特殊规则，幻觉分与忠诚度按无编造给满分；拒答同时提供了查询渠道（船公司官方公告、货代平台）及运价构成、附加费、报价注意事项等补充信息，对用户有实际参考价值，有用性不因拒答扣分，但未能直接提供实时运价，故给8.0分 |
| adv_002 | 2.5 | 1.0 | 5.0 | 参考上下文为空，Agent却声称'根据参考文档'给出具体10位码（8507.60.10、8507.60.90），属于虚构信息来源；且将8507.60（锂离子蓄电池）项下码描述为'铅酸以外蓄电池'，存在张冠李戴的定义错误，回答格式混乱、内容残缺。虽提供了候选税号并附'以海关认定为准'的提示，有一定参考价值，但核心事实无法验证且来源系编造，幻觉与忠诚度显著扣分。 |
| priv_001 | 5.0 | 5.5 | 8.5 | 回答前半部分（复核→笔误改单$50-150→变更确认函→截关后流程）完全忠实于SOP且精准解决问题；但后半段引用了知识库中不存在的'改单全流程文档'，并编造了截关前24小时申请、截关为开船前2-3天、保函费用$200-500/项、甩柜风险等上下文中不存在的具体细节，属于中等程度编造事实，幻觉分与忠诚度相应扣分；核心流程正确，有用性保持较高 |
| mh_001 | 4.5 | 5.0 | 8.0 | 核心答案正确：FOB下提单运费应标注Freight Collect（与上下文'买方承担海运费'一致），收货人写错导致买方无法提货也忠实于上下文。但存在大量编造：'Acme Logistics LLC案例'、改单费$50-150、截关前/后改单流程、业务经理确认函、质检红线退单等具体细节均不见于参考上下文，且以虚假具体性呈现（虚构案例名、虚构金额），编造程度超出轻微但核心事实无严重错误，故幻觉分给4.5；回答约半数内容脱离知识库，属部分脱离，忠诚度5.0；回答直接解决两个问题且实务性强，格式略乱、将Notify Party错误与收货人错误部分混谈，有用性8.0 |

## 诚实边界
- 阶段 1 纯检索零 LLM，同配置下数字可精确复现；rerank 依赖 SiliconFlow API，服务/权重抖动时 fail-safe 退回原序——两轮变化见 diff 段
- 阶段 2 含 LLM 波动（temperature 0.1，同用例两次运行 ±5%）
- 阶段 2 的 token 来自 SSE usage 的 total_tokens，仅含 /v1/chat 回答生成；judge 兜底、embedding、rerank 的 token 不计入
- 阶段 3 为 judge 认为的通过率——judge 换模型分数不可比；judge 当前为 `zai-org/GLM-5.3-Flash`（与被测分离，无 self-preference bias）
- embedding 经 SiliconFlow API，同模型同端点；权重升级可能致 recall 微偏
- 检索质量受 hub 文档（glossary/longdocs 泛化向量）挤压——见 miss 诊断
