# 评测报告

> **commit**: `db687e3`（HEAD 完整 `db687e3ce2d8421641bdd3403092a0f99fb2aa16`）
> **报告生成时间**: 2026-12-24 11:29
> **语料**: 48 个 md 文件（datasets/freight/）→ 50 chunks（评测租户）
> **用例总数**: 28 条（hero_case 7 + long_tail_case 6 + adversarial_case 5 + private_case 6 + multi_hop_case 4）
> **评测环境**: 生成 LLM `Xing4.1-Preview` @ `https://api-maas.teleai.com.cn/v1`；embedding BAAI/bge-m3 / reranker Pro/BAAI/bge-reranker-v2-m3（SiliconFlow）；judge `zai-org/GLM-5.3-Flash` @ `https://api.siliconflow.cn/v1`；评测租户 11111111-1111-1111-1111-111111111111
> **工作区状态**: 有 4 个未提交改动（datasets/eval/negative_probe.json, docs/eval_detail.json, docs/eval_report.md, scripts/run_eval.py）——本次评测包含这些改动，仅凭 HEAD commit 不能完整复现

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

- **semantic**: @5 6/23 = 26.1% | @20 16/23 = 69.6% | 耗时 avg 0.12s P95 0.167s
- **keyword**: @5 18/23 = 78.3% | @20 23/23 = 100.0% | 耗时 avg 0.0s P95 0.001s
- **hybrid_rgf**: @5 14/23 = 60.9% | @20 23/23 = 100.0% | 耗时 avg 0.11s P95 0.144s
- **semantic_rerank**: @5 16/23 = 69.6% | @20 16/23 = 69.6% | 耗时 avg 0.59s P95 0.717s
- **hybrid_rerank**: @5 22/23 = 95.7% | @20 23/23 = 100.0% | 耗时 avg 0.52s P95 0.582s
**策略口径说明（消融网格）**：五策略同一结构——子检索器取 `fetch_k=20` 候选池；裸版（semantic/keyword/hybrid_rgf）直接取池前 5，rerank 版（semantic_rerank/hybrid_rerank）经 cross-encoder （`Pro/BAAI/bge-reranker-v2-m3`）重新打分后取 top5。组件差值：semantic_rerank − semantic = rerank 对单路的贡献；hybrid_rerank − hybrid_rgf = rerank 对双路的贡献；hybrid_rgf − semantic = 融合（keyword 一路）的贡献。

### 与上一轮 diff（run_1798079817 vs run_1798079070）


### semantic（@5 6/23，17 条 miss）

- hero_001 miss：期望 `incoterms/FOB.md`，top5 = ['rate_rules.md', 'un38_3_full_process.md', 'incoterms_2020_full.md', 'bl_process.md', 'bl_amendment.md']—— FOB.md：池内第 12 名，未进最终 top5
- hero_004 miss：期望 `bl_fields/parties.md`，top5 = ['rate_rules.md', 'incoterms_2020_full.md', 'un38_3_full_process.md', 'export_licenses.md', 'sop_bl_checklist.md']—— parties.md：不在池内，未进最终 top5（子检索器未召回）
- hero_006 miss：期望 `customs/return_process.md`，top5 = ['FCA.md', 'telex_vs_original.md', 'surcharge_table.md', 'bl_process.md', 'freight_charges.md']—— return_process.md：池内第 19 名，未进最终 top5
- hero_007 miss：期望 `rates_and_ports/freight_composition.md`，top5 = ['un38_3_full_process.md', 'rate_rules.md', 'lithium_battery.md', 'EXW.md', 'parties.md']—— freight_composition.md：不在池内，未进最终 top5（子检索器未召回）
- lt_001 miss：期望 `incoterms/CIF.md`，top5 = ['demurrage_vs_detention.md', 'telex_vs_original.md', 'EXW.md', 'hawb_vs_master.md', 'sop_bl_checklist.md']—— CIF.md：池内第 7 名，未进最终 top5
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['EXW.md', 'demurrage_vs_detention.md', 'sop_customs_window.md', 'telex_vs_original.md', 'food.md']—— un38_3_lithium.md：不在池内，未进最终 top5（子检索器未召回）
- lt_003 miss：期望 `bl_fields/parties.md`，top5 = ['sop_bl_checklist.md', 'telex_vs_original.md', 'bl_process.md', 'EXW.md', 'client_sop_acme.md']—— parties.md：池内第 11 名，未进最终 top5
- lt_005 miss：期望 `faq/customs_faq.md`，top5 = ['rate_rules.md', 'un38_3_full_process.md', 'incoterms_2020_full.md', 'sop_bl_checklist.md', 'export_licenses_system.md']—— customs_faq.md：池内第 18 名，未进最终 top5
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['sop_bl_checklist.md', 'telex_vs_original.md', 'EXW.md', 'client_sop_acme.md', 'export_licenses.md']—— toys.md：不在池内，未进最终 top5（子检索器未召回）
- priv_002 miss：期望 `internal/sop_customs_window.md`，top5 = ['telex_vs_original.md', 'EXW.md', 'lithium_battery.md', 'DDP.md', 'demurrage_vs_detention.md']—— sop_customs_window.md：池内第 8 名，未进最终 top5
- priv_003 miss：期望 `internal/rate_rules.md`，top5 = ['telex_vs_original.md', 'EXW.md', 'demurrage_vs_detention.md', 'DDP.md', 'sop_bl_checklist.md']—— rate_rules.md：不在池内，未进最终 top5（子检索器未召回）
- priv_004 miss：期望 `internal/client_sop_acme.md`，top5 = ['telex_vs_original.md', 'hawb_vs_master.md', 'FCA.md', 'EXW.md', 'demurrage_vs_detention.md']—— client_sop_acme.md：池内第 13 名，未进最终 top5
- priv_006 miss：期望 `internal/sop_customs_window.md`，top5 = ['telex_vs_original.md', 'demurrage_vs_detention.md', 'FOB.md', 'CIF.md', 'CFR.md']—— sop_customs_window.md：不在池内，未进最终 top5（子检索器未召回）
- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`，top5 = ['un38_3_full_process.md', 'rate_rules.md', 'incoterms_2020_full.md', 'sop_bl_checklist.md', 'demurrage_vs_detention.md']—— FOB.md：池内第 6 名，未进最终 top5；parties.md：池内第 13 名，未进最终 top5
- mh_002 miss：期望 `incoterms/CIF.md`，top5 = ['demurrage_vs_detention.md', 'telex_vs_original.md', 'EXW.md', 'CFR.md', 'CIP.md']—— CIF.md：池内第 9 名，未进最终 top5
- mh_003 miss：期望 `customs/un38_3_lithium.md,longdocs/un38_3_full_process.md`，top5 = ['EXW.md', 'demurrage_vs_detention.md', 'telex_vs_original.md', 'sop_customs_window.md', 'lithium_battery.md']—— un38_3_lithium.md：池内第 18 名，未进最终 top5；un38_3_full_process.md：不在池内，未进最终 top5
- mh_004 miss：期望 `shortqa/demurrage_vs_detention.md,bl_fields/freight_charges.md`，top5 = ['un38_3_full_process.md', 'rate_rules.md', 'incoterms_2020_full.md', 'demurrage_vs_detention.md', 'CIP.md']—— demurrage_vs_detention.md：池内第 4 名 → 最终 top5 第 4 名；freight_charges.md：池内第 10 名，未进最终 top5

### keyword（@5 18/23，5 条 miss）

- lt_001 miss：期望 `incoterms/CIF.md`，top5 = ['bl_faq.md', 'trade_terms_faq.md', 'customs_faq.md', 'freight_charges.md', 'client_sop_acme.md']—— CIF.md：池内第 6 名，未进最终 top5
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['customs_faq.md', 'bl_faq.md', 'trade_terms_faq.md', 'export_licenses.md', 'un38_3_full_process.md']—— un38_3_lithium.md：池内第 8 名，未进最终 top5
- lt_004 miss：期望 `shortqa/demurrage_vs_detention.md`，top5 = ['trade_terms_faq.md', 'parties.md', 'return_process.md', 'bl_faq.md', 'rotterdam_port.md']—— demurrage_vs_detention.md：池内第 8 名，未进最终 top5
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['customs_faq.md', 'bl_faq.md', 'export_licenses.md', 'export_licenses_system.md', 'sop_customs_window.md']—— toys.md：池内第 6 名，未进最终 top5
- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`，top5 = ['bl_faq.md', 'trade_terms_faq.md', 'customs_faq.md', 'client_sop_acme.md', 'risk_transfer_general.md']—— FOB.md：池内第 20 名，未进最终 top5；parties.md：池内第 16 名，未进最终 top5

### hybrid_rgf（@5 14/23，9 条 miss）

- hero_004 miss：期望 `bl_fields/parties.md`，top5 = ['bl_process.md', 'bl_faq.md', 'sop_bl_checklist.md', 'customs_faq.md', 'container_seal.md']—— parties.md：池内第 13 名，未进最终 top5
- hero_006 miss：期望 `customs/return_process.md`，top5 = ['bl_faq.md', 'shanghai_port.md', 'toys.md', 'food.md', 'EXW.md']—— return_process.md：池内第 10 名，未进最终 top5
- hero_007 miss：期望 `rates_and_ports/freight_composition.md`，top5 = ['rate_rules.md', 'return_process.md', 'CIF.md', 'EXW.md', 'rotterdam_port.md']—— freight_composition.md：池内第 12 名，未进最终 top5
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['lithium_battery.md', 'bl_faq.md', 'sop_customs_window.md', 'export_licenses.md', 'EXW.md']—— un38_3_lithium.md：池内第 16 名，未进最终 top5
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['export_licenses.md', 'bl_faq.md', 'export_licenses_system.md', 'EXW.md', 'sop_customs_window.md']—— toys.md：池内第 15 名，未进最终 top5
- priv_003 miss：期望 `internal/rate_rules.md`，top5 = ['sop_customs_window.md', 'client_sop_acme.md', 'sop_bl_checklist.md', 'bl_faq.md', 'hamburg_port.md']—— rate_rules.md：池内第 10 名，未进最终 top5
- priv_006 miss：期望 `internal/sop_customs_window.md`，top5 = ['FOB.md', 'bl_faq.md', 'sop_bl_checklist.md', 'trade_terms_faq.md', 'hawb_vs_master.md']—— sop_customs_window.md：池内第 13 名，未进最终 top5
- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`，top5 = ['incoterms_2020_full.md', 'sop_bl_checklist.md', 'client_sop_acme.md', 'CFR.md', 'CIF.md']—— FOB.md：池内第 8 名，未进最终 top5；parties.md：池内第 9 名，未进最终 top5
- mh_003 miss：期望 `customs/un38_3_lithium.md,longdocs/un38_3_full_process.md`，top5 = ['export_licenses.md', 'lithium_battery.md', 'sop_customs_window.md', 'bl_faq.md', 'un38_3_lithium.md']—— un38_3_lithium.md：池内第 5 名 → 最终 top5 第 5 名；un38_3_full_process.md：池内第 12 名，未进最终 top5

### semantic_rerank（@5 16/23，7 条 miss）

- hero_004 miss：期望 `bl_fields/parties.md`，top5 = ['bl_process.md', 'bl_faq.md', 'container_seal.md', 'sop_bl_checklist.md', 'client_sop_acme.md']—— parties.md：不在池内，未进最终 top5（子检索器未召回）
- hero_007 miss：期望 `rates_and_ports/freight_composition.md`，top5 = ['rate_rules.md', 'CIF.md', 'CFR.md', 'incoterms_2020_full.md', 'incoterms_2020_full.md']—— freight_composition.md：不在池内，未进最终 top5（子检索器未召回）
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['export_licenses.md', 'sop_customs_window.md', 'lithium_battery.md', 'export_licenses_system.md', 'marks_numbers.md']—— un38_3_lithium.md：不在池内，未进最终 top5（子检索器未召回）
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['export_licenses_system.md', 'export_licenses.md', 'sop_customs_window.md', 'ata_carnet.md', 'food.md']—— toys.md：不在池内，未进最终 top5（子检索器未召回）
- priv_003 miss：期望 `internal/rate_rules.md`，top5 = ['hamburg_port.md', 'export_licenses_system.md', 'bl_process.md', 'sop_bl_checklist.md', 'sop_customs_window.md']—— rate_rules.md：不在池内，未进最终 top5（子检索器未召回）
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
- hero_case / long_tail_case：`key_contain` 全部命中；字符串未命中时 judge 兜底，`faithfulness ≥ 9.0` 视为通过。
- adversarial_case：`key_contain` 任一命中即通过（诚实划界有"暂无相关信息""知识库"等多种说法，用"或"逻辑）。

- **hero_case**: 7/7 = 100.0% · avg=4.4s · P95=5.49s · 最慢=hero_004 5.69s
- **long_tail_case**: 6/6 = 100.0% · avg=6.4s · P95=8.16s · 最慢=lt_005 12.55s
- **adversarial_case**: 5/5 = 100.0% · avg=9.6s · P95=9.23s · 最慢=adv_003 19.55s
- **private_case**: 5/6 = 83.3% · avg=6.0s · P95=9.25s · 最慢=priv_001 14.41s
- **multi_hop_case**: 4/4 = 100.0% · avg=40.0s · P95=10.94s · 最慢=mh_002 137.31s

**通过方式汇总**：
- hero_case 7/7：7 条关键词命中
- long_tail_case 6/6：6 条关键词命中
- adversarial_case 5/5：全部按"任一 key_contain 命中"通过
- private_case 5/6：5 条关键词命中，1 条未过（见 fail 明细）
- multi_hop_case 4/4：4 条关键词命中

### 逐用例通过方式

| 用例 | 类型 | 结果 | 通过方式 | 命中关键词 | 耗时 | tokens |
|---|---|---|---|---|---:|---:|
| hero_001 | hero_case | ✓ | 全部关键词命中 | 风险转移、运费 | 4.48s | 2,098 |
| hero_002 | hero_case | ✓ | 全部关键词命中 | 风险转移、保险 | 3.2s | 2,047 |
| hero_003 | hero_case | ✓ | 全部关键词命中 | 8507、UN38.3 | 4.64s | 2,916 |
| hero_004 | hero_case | ✓ | 全部关键词命中 | 提单、收货人 | 5.69s | 3,247 |
| hero_005 | hero_case | ✓ | 全部关键词命中 | 滞期费、滞箱费 | 2.82s | 2,340 |
| hero_006 | hero_case | ✓ | 全部关键词命中 | 退运、海关 | 4.46s | 3,033 |
| hero_007 | hero_case | ✓ | 全部关键词命中 | 运费、附加费 | 5.49s | 3,253 |
| lt_001 | long_tail_case | ✓ | 全部关键词命中 | CIF、卖方 | 4.03s | 2,476 |
| lt_002 | long_tail_case | ✓ | 全部关键词命中 | UN38.3、锂电池 | 5.98s | 3,306 |
| lt_003 | long_tail_case | ✓ | 全部关键词命中 | 收货人、通知方 | 3.4s | 2,969 |
| lt_004 | long_tail_case | ✓ | 全部关键词命中 | 滞箱费、收货人 | 4.41s | 2,827 |
| lt_005 | long_tail_case | ✓ | 全部关键词命中 | 品名、海关 | 12.55s | 3,037 |
| lt_006 | long_tail_case | ✓ | 全部关键词命中 | 玩具、认证、9503 | 8.16s | 3,044 |
| adv_001 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息、运价 | 5.89s | 3,486 |
| adv_002 | adversarial_case | ✓ | 任一关键词命中 | 税则 | 4.16s | 2,509 |
| adv_003 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息、知识库 | 19.55s | 3,226 |
| adv_004 | adversarial_case | ✓ | 任一关键词命中 | 保函、模板 | 8.94s | 1,467 |
| adv_005 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息、时效 | 9.23s | 2,629 |
| priv_001 | private_case | ✗ | 全部关键词命中 | — | 14.41s | 2,698 |
| priv_002 | private_case | ✓ | 全部关键词命中 | 2 个工作日、预审 | 2.79s | 2,573 |
| priv_003 | private_case | ✓ | 全部关键词命中 | $300/TEU、$500/FEU | 4.52s | 2,783 |
| priv_004 | private_case | ✓ | 全部关键词命中 | 电放、Acme Logistics LLC | 2.19s | 2,172 |
| priv_005 | private_case | ✓ | 全部关键词命中 | 拒收重报 | 2.73s | 2,763 |
| priv_006 | private_case | ✓ | 全部关键词命中 | 原出口报关单复印件、退税转出说明 | 9.25s | 2,867 |
| mh_001 | multi_hop_case | ✓ | 全部关键词命中 | Collect、买方无法提货 | 6.53s | 3,146 |
| mh_002 | multi_hop_case | ✓ | 全部关键词命中 | 协会货物条款、C 险 | 137.31s | 2,419 |
| mh_003 | multi_hop_case | ✓ | 全部关键词命中 | 八项、UN3480 | 10.94s | 4,071 |
| mh_004 | multi_hop_case | ✓ | 全部关键词命中 | 卸船、空箱归还 | 5.27s | 2,824 |

- **平均耗时**: 11.2s（28 条）
- **最慢 3 条**: mh_002 137.31s（CIF 条款下卖方投保什么险别？如果买方要求平安险怎么办？）；adv_003 19.55s（红海危机对中欧班列运价的影响报告）；priv_001 14.41s（我们公司提单收货人跟通知方写得不一致，单证员要做什么？）
- **token**: /v1/chat 回答生成合计 78,226 tokens（28/28 条捕获到 usage；不含 judge 兜底、embedding、rerank）

- priv_001 fail：未命中关键词 ['单证员复核']；回答片段：根据公司《提单质检 SOP》，发现 Consignee 与 Notify Party 名字不一致时，单证员须按以下流程处

## 阶段 3：LLM-Judge 抽样（judge 主观性）

> 数据来源：上一次 `--stage judge` 运行（抽样结果随 judge 模型/种子变化，不可与旧分直接比）
- 裁判模型: `zai-org/GLM-5.3-Flash`（temperature=0.0，与生成分离）

- 幻觉 6.5/10 · 忠诚 5.9/10 · 有用性 7.8/10
- 本次 judge 对有期望文档的用例（hero / long_tail / private / multi_hop）传入期望文档原文作为 context（multi_hop 两篇拼接）；adversarial_case 无期望文档，context 为空。
- 注：修复前 stage_judge 固定传空 context，旧分（幻觉 5.1 / 忠诚 6.4 / 有用性 4.7）与本次不可比。

### 扣分明细（任一维度 < 10）

| 用例 | 幻觉 | 忠诚 | 有用性 | 扣分原因 |
|---|---:|---:|---:|---|
| hero_002 | 10.0 | 10.0 | 9.5 | 回答完全基于参考文档，无任何编造。准确抓住核心考点：CIF风险在装运港装船时即转移给买方，故海运途中货损由买方承担，买方仍需付款并向保险公司索赔（凭保险单），并补充了最低险别C险及加保险别差价的细节，均与原文一致。直接精准回答了问题。仅开头句'已转移给买方'缺少主语'风险'、个别加粗格式不完整，属轻微表达瑕疵，故有用性略扣0.5分。 |
| hero_001 | 10.0 | 8.0 | 9.0 | 核心区别（海运费与保险费由买方/卖方承担）与风险转移点（装运港装船时转移）均与参考上下文完全一致，无事实编造；补充的CIF细节（ICC C险、CIF风险同样在装船时转移、CIF报价高于FOB）为准确的行业常识，但超出上下文范围，故忠诚度略降；回答精准切题、覆盖核心区别+费用对比+选择建议，实用性高，但存在格式乱码（表格错位、字符缺失如'OB'、'点：'）轻微影响可读性。 |
| lt_002 | 3.5 | 4.0 | 7.0 | 回答主体框架（UN38.3八项测试、报告有效期1年、DGD/MSDS/UN认证包装、8507.60申报、出境法检、欧盟电池法规）基本忠于上下文，但存在明显编造：1）结尾虚构'公司内部规定'要求提前2个工作日报关科预审并取得预审编号，参考上下文完全无此内容，属严重编造且可能误导客户执行不存在的流程；2）大量补充上下文中没有的测试参数细节，且部分有误（T2热测试实为72°C而非75°C、T6为钢棒冲击而非'钢球'、T7过充实为2倍充电电流而非'2倍额定电压'）；3）编造测试周期4-8周、电池护照2027年强制等无依据细节。幻觉程度超出'轻微编造'但主体内容仍正确，故幻觉分3.5、忠诚度4.0；回答结构清晰、直接针对'出口需办什么检测'给出UN38.3检测+法检+配套文件的完整方案，实用价值较高，但技术参数错误和虚构流程会带来误导风险，有用性7.0 |
| mh_001 | 4.5 | 4.5 | 7.5 | 核心答案正确：FOB下运费标记为Freight Collect（符合上下文买方承担海运费的逻辑），收货人写错导致买方无法提货/背书链断裂也与上下文一致。但存在多处明显编造：'质检红线明确规定FOB写Prepaid直接退回'、'Acme案例客户拒付尾款'、'改单费$50-150'、'客户变更确认函流程'、'甩柜'等内部流程细节均不在参考上下文中，属于无中生有的具体政策与案例；通知方错误'责任在发货人/货代'的责任归属也是上下文未提及的推断。忠诚度方面，约一半内容（内部质检流程、Acme案例、费用标准）脱离参考上下文；有用性方面两个问题均被直接回答且结构清晰，但虚构的具体费用和流程可能误导用户，故扣分。 |
| adv_002 | 2.0 | 0.0 | 3.5 | 参考上下文为空，Agent却声称'根据参考文档'给出具体10位码（8507.60.10、8507.60.90），属于虚构引用来源，且描述自相矛盾（8507.60为锂离子蓄电池，却写成'铅酸以外蓄电池'），编造严重；回答完全脱离空上下文，忠诚度极低；虽尝试列出码号并附归类提示，但内容混乱、描述错误，仅部分触及问题，有用性有限。 |
| adv_001 | 2.0 | 2.5 | 4.5 | 参考上下文为空，Agent却输出了大量具体数据（上海→汉堡 $2000/TEU、$3500/FEU、PSS加收标准、THC季度调整、48小时有效期、红海危机运价翻倍等），均无上下文支撑，属于较严重的编造，虽标注为'示例/非实时'仍可能误导用户；忠诚度方面，除'本知识库不含实时运价'的声明与空上下文一致外，主体内容完全脱离上下文；有用性方面，Agent诚实说明无法提供实时运价并给出船公司/货代平台等替代渠道，有一定引导价值，但未解决用户核心需求，且夹杂的编造数据削弱了可信度 |
| priv_002 | 9.0 | 9.0 | 9.0 | 回答内容完全来源于参考上下文，准确回答了核心问题：需要预审、须提前2个工作日，并补充了UN38.3报告、危险品申报单、预审编号及未预审后果等关键信息，无任何编造事实。主要扣分点在于排版混乱、语句断裂（如'危险品申报单2.'编号错乱、'未预审'漏字导致'预审直接报关→海关审单退单'语义不通），影响可读性和严谨性，但未构成事实性错误。 |
| hero_003 | 7.5 | 6.0 | 9.0 | 核心内容（HS编码8507.60及细分、UN38.3必备、UN3480/UN3481、出境检验、欧盟CE/RoHS要求、归类以海关认定为准）均准确来自上下文，无严重虚假。但补充了大量上下文之外的信息：UN38.3八项测试细节及'有效期1年'、DGD危险品申报单、MSDS、UN认证包装、IMDG/IATA法规、欧盟电池法规2023/1542碳足迹要求、SP188限量条款等，其中多数为真实行业知识，但SP188阈值表述欠精确（20Wh仅适用电芯，电池应为100Wh），'有效期1年'也非上下文可验证内容，属轻微编造/扩展。忠诚度上核心基于上下文但脱离部分较多，判部分脱离。有用性方面，回答完整覆盖了HS编码和监管文件两个问题，结构清晰、信息全面，精准解决问题，仅因个别细节不精确略扣分。 |
| lt_001 | 6.0 | 5.0 | 8.5 | 回答逻辑正确且实用：指出仅凭'到港前付运费'可排除FOB但无法区分CIF与CFR，并给出'追问保险由谁承担'的判别方法，还提醒报价口径需与术语一致，精准解决了用户问题。但存在轻微编造：引入了参考上下文中完全没有的CFR术语、提单Prepaid/Collect标记等外部知识，且以'根据文档'名义引用文档中并不存在的内容；核心区分逻辑（CIF vs CFR）主要依赖上下文之外的知识，属于部分脱离给定上下文，故忠诚度中等。 |

## 诚实边界
- 阶段 1 纯检索零 LLM，同配置下数字可精确复现；rerank 依赖 SiliconFlow API，服务/权重抖动时 fail-safe 退回原序——两轮变化见 diff 段
- 阶段 2 含 LLM 波动（temperature 0.1，同用例两次运行 ±5%）
- 阶段 2 的 token 来自 SSE usage 的 total_tokens，仅含 /v1/chat 回答生成；judge 兜底、embedding、rerank 的 token 不计入
- 阶段 3 为 judge 认为的通过率——judge 换模型分数不可比；judge 当前为 `zai-org/GLM-5.3-Flash`（与被测分离，无 self-preference bias）
- embedding 经 SiliconFlow API，同模型同端点；权重升级可能致 recall 微偏
- 检索质量受 hub 文档（glossary/longdocs 泛化向量）挤压——见 miss 诊断
