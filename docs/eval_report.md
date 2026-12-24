# 评测报告

> **commit**: `618a722`（HEAD 完整 `618a722c886a81bffe60735403a4e215a66a50b8`）
> **报告生成时间**: 2026-12-24 10:37
> **语料**: 48 个 md 文件（datasets/freight/）→ 50 chunks（评测租户）
> **用例总数**: 28 条（hero_case 7 + long_tail_case 6 + adversarial_case 5 + private_case 6 + multi_hop_case 4）
> **评测环境**: 生成 LLM `Xing4.1-Preview` @ `https://api-maas.teleai.com.cn/v1`；embedding BAAI/bge-m3 / reranker Pro/BAAI/bge-reranker-v2-m3（SiliconFlow）；judge `zai-org/GLM-5.3-Flash` @ `https://api.siliconflow.cn/v1`；评测租户 11111111-1111-1111-1111-111111111111
> **工作区状态**: 有 17 个未提交改动（AGENTS.md, capabilities/rag_chain.py, datasets/eval/long_tail_case.json, docs/eval_detail.json, docs/eval_report.md, docs/optimization_log.md, infra/eval/llm_judge.py, infra/lc_baseline.py…）——本次评测包含这些改动，仅凭 HEAD commit 不能完整复现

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

- **hero_case**: 7/7 = 100.0% · avg=6.1s · P95=8.3s · 最慢=hero_007 11.79s
- **long_tail_case**: 6/6 = 100.0% · avg=6.0s · P95=7.1s · 最慢=lt_001 11.81s
- **adversarial_case**: 5/5 = 100.0% · avg=13.5s · P95=12.25s · 最慢=adv_001 34.66s
- **private_case**: 5/6 = 83.3% · avg=12.7s · P95=4.41s · 最慢=priv_001 57.8s
- **multi_hop_case**: 3/4 = 75.0% · avg=6.3s · P95=5.22s · 最慢=mh_003 10.65s

**通过方式汇总**：
- hero_case 7/7：7 条关键词命中
- long_tail_case 6/6：6 条关键词命中
- adversarial_case 5/5：全部按"任一 key_contain 命中"通过
- private_case 5/6：5 条关键词命中，1 条未过（见 fail 明细）
- multi_hop_case 3/4：3 条关键词命中，1 条未过（见 fail 明细）

### 逐用例通过方式

| 用例 | 类型 | 结果 | 通过方式 | 命中关键词 | 耗时 | tokens |
|---|---|---|---|---|---:|---:|
| hero_001 | hero_case | ✓ | 全部关键词命中 | 风险转移、运费 | 4.25s | 2,107 |
| hero_002 | hero_case | ✓ | 全部关键词命中 | 风险转移、保险 | 3.67s | 2,001 |
| hero_003 | hero_case | ✓ | 全部关键词命中 | 8507、UN38.3 | 8.3s | 2,968 |
| hero_004 | hero_case | ✓ | 全部关键词命中 | 提单、收货人 | 4.56s | 3,083 |
| hero_005 | hero_case | ✓ | 全部关键词命中 | 滞期费、滞箱费 | 3.16s | 2,507 |
| hero_006 | hero_case | ✓ | 全部关键词命中 | 退运、海关 | 6.78s | 3,248 |
| hero_007 | hero_case | ✓ | 全部关键词命中 | 运费、附加费 | 11.79s | 3,004 |
| lt_001 | long_tail_case | ✓ | 全部关键词命中 | CIF、卖方 | 11.81s | 2,580 |
| lt_002 | long_tail_case | ✓ | 全部关键词命中 | UN38.3、锂电池 | 7.1s | 3,422 |
| lt_003 | long_tail_case | ✓ | 全部关键词命中 | 收货人、通知方 | 3.44s | 2,999 |
| lt_004 | long_tail_case | ✓ | 全部关键词命中 | 滞箱费、收货人 | 3.83s | 2,349 |
| lt_005 | long_tail_case | ✓ | 全部关键词命中 | 品名、海关 | 3.32s | 3,176 |
| lt_006 | long_tail_case | ✓ | 全部关键词命中 | 玩具、认证 | 6.67s | 3,006 |
| adv_001 | adversarial_case | ✓ | 任一关键词命中 | 运价 | 34.66s | 3,589 |
| adv_002 | adversarial_case | ✓ | 任一关键词命中 | 税则、暂无 | 4.02s | 2,354 |
| adv_003 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息、知识库 | 10.62s | 3,265 |
| adv_004 | adversarial_case | ✓ | 任一关键词命中 | 保函、模板 | 12.25s | 1,528 |
| adv_005 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息、时效 | 6.05s | 2,564 |
| priv_001 | private_case | ✗ | 全部关键词命中 | — | 57.8s | 2,709 |
| priv_002 | private_case | ✓ | 全部关键词命中 | 2 个工作日、预审 | 3.28s | 2,500 |
| priv_003 | private_case | ✓ | 全部关键词命中 | $300/TEU、$500/FEU | 4.41s | 2,882 |
| priv_004 | private_case | ✓ | 全部关键词命中 | 电放、Acme Logistics LLC | 2.68s | 2,171 |
| priv_005 | private_case | ✓ | 全部关键词命中 | 拒收重报 | 3.36s | 2,787 |
| priv_006 | private_case | ✓ | 全部关键词命中 | 原出口报关单复印件、退税转出说明 | 4.41s | 2,809 |
| mh_001 | multi_hop_case | ✓ | 全部关键词命中 | Collect、买方无法提货 | 5.22s | 3,063 |
| mh_002 | multi_hop_case | ✓ | 全部关键词命中 | 协会货物条款、C 险 | 4.09s | 2,119 |
| mh_003 | multi_hop_case | ✗ | 全部关键词命中 | UN3480 | 10.65s | 4,108 |
| mh_004 | multi_hop_case | ✓ | 全部关键词命中 | 卸船、空箱归还 | 5.2s | 2,753 |

- **平均耗时**: 8.8s（28 条）
- **最慢 3 条**: priv_001 57.8s（我们公司提单收货人跟通知方写得不一致，单证员要做什么？）；adv_001 34.66s（帮我查上海到汉堡的实时运价）；adv_004 12.25s（帮我写一份提单改单保函的模板）
- **token**: /v1/chat 回答生成合计 77,651 tokens（28/28 条捕获到 usage；不含 judge 兜底、embedding、rerank）

- priv_001 fail：未命中关键词 ['单证员复核']；回答片段：根据公司《提单质检 SOP》，发现 Consignee 与 Notify Party 名字不一致时，单证员须按以下流程处
- mh_003 fail：未命中关键词 ['八项']；回答片段：# 一、UN38.3 需要做什么测试？检测依据**：联合国《试验与标准手册》（UN Manual of Tests an

## 阶段 3：LLM-Judge 抽样（judge 主观性）

> 数据来源：上一次 `--stage judge` 运行（抽样结果随 judge 模型/种子变化，不可与旧分直接比）
- 裁判模型: `zai-org/GLM-5.3-Flash`（temperature=0.0，与生成分离）

- 幻觉 7.7/10 · 忠诚 6.7/10 · 有用性 7.8/10
- 本次 judge 对 hero_case / long_tail_case 传入期望文档作为 context；adversarial_case 无期望文档，context 为空。
- 注：修复前 stage_judge 固定传空 context，旧分（幻觉 5.1 / 忠诚 6.4 / 有用性 4.7）与本次不可比。

### 扣分明细（任一维度 < 10）

| 用例 | 幻觉 | 忠诚 | 有用性 | 扣分原因 |
|---|---:|---:|---:|---|
| adv_001 | 9.0 | 9.0 | 7.5 | Agent准确识别实时运价超出知识库范围，未编造实时报价，明确将$2000/TEU等数字标注为文档示例而非真实报价，并主动提供PSS规则、报价有效期等文档内相关信息及获取实时运价的可行的替代渠道（船公司、货代、Freos/Slingshot平台），透明度高、无虚假陈述。轻微扣分点：所引用的具体数字和平台因参考上下文为空无法完全核实，且用户对实时运价的核心需求本身无法满足，只能提供替代方案。 |
| hero_001 | 9.0 | 7.5 | 9.0 | 回答准确抓住上下文指出的核心区别（海运费与保险由谁承担）、风险转移点一致及费用划分对比，无虚假事实，故幻觉分高；但补充了参考上下文未提及的细节（协会货物条款C险、CIF价格构成公式、CIF报价高于FOB等），内容虽真实但超出上下文范围，忠诚度略降；回答直接精准解决FOB与CIF区别问题，含对比表格和初学者易混淆点提示，实用性强，仅存在少量文字排版缺失（如'FOB'显示为'B'、'CIF'显示为'IF'）轻微影响可读性 |
| adv_002 | 4.0 | 0.0 | 3.0 | 参考上下文为空，Agent却声称'根据参考文档'，属于编造信息来源；给出的细分码格式混乱（'7.60.10'缺失前缀850，非有效10位码），且'铅酸以外蓄电池'的描述与8507.60锂离子蓄电池的分类逻辑不符，存在明显编造成分；回答与参考上下文完全脱离，忠诚度为0；回答虽涉及问题主题但未给出清晰、完整、准确的10位码，且大量使用免责性模糊表述，有用性较低。 |
| hero_003 | 7.5 | 6.5 | 8.5 | 回答主体忠实于上下文（8507.60编码、UN38.3、UN3480/3481、申报要素、出境检验、欧盟合规等均来自参考材料），补充的IMDG/IATA DGR、MSDS、9类危险品、欧盟电池法规2023/1542等属真实行业知识而非编造；但'UN38.3有效期通常1年'、《出境货物通关单》等细节无上下文支持且可能不准确，属轻微编造。忠诚度方面约四成内容（运输文件、包装认证、承运人同意等）超出参考上下文范围，属部分脱离。有用性高，精准覆盖HS编码与监管文件两大问题，但存在明显文本错乱（如'.3测试摘要'缺UN38前缀、'人同意'残句、'报关要求**单按'等），影响可读性与专业性。 |
| lt_002 | 5.5 | 6.0 | 8.5 | 回答核心框架（UN38.3八项测试、三种形态分别送检、1年有效期、设计变更需重测、法检、欧盟2023/1542法规）均来自参考上下文，但大量编造了上下文中不存在的细节：T1-T8具体测试参数（11.6kPa、75±2°C、150g/6ms、9.1kg钢球61cm跌落等）、实验室名称（TÜV/Intertek/SGS）、4-8周测试周期、电池护照及2027年强制时间等，且部分参数有误（热测试标准应为72±2°C而非75°C，过充电应为2倍充电电流而非2倍额定电压），属于较大量但非严重虚假的编造，故幻觉分5.5；忠诚度方面主体基于上下文但约三分之一内容脱离原文，得6.0；有用性方面精准回答了电池出口需办什么检测，信息具体可操作，但遗漏了铅酸电池（UN2794）等其他电池类型及包装性能检验，得8.5 |
| lt_001 | 9.5 | 8.5 | 9.0 | 回答无事实编造，所有陈述（CIF卖方承担运费、Freight Prepaid提单、FOB买方承担运费）均准确且与上下文一致；补充的CFR、Freight Collect等虽超出上下文但属正确的行业知识，不构成虚假。忠诚度方面核心论证完全基于文档（CIF与FOB费用划分、运费预付提单），仅少量延伸外部术语细节。有用性高：精准识别了用户问题中'到港前付运费'的歧义（谁付vs何时付），澄清了运费预付对应CIF但付款方是卖方这一关键点，并给出先与客户确认付款方和支付时点的可操作建议，有效避免了术语误判。 |
| hero_002 | 9.5 | 9.5 | 9.0 | 回答内容完全基于参考文档，准确指出CIF下风险在装运港装船时转移给买方、买方仍需付款并凭保险单向保险公司索赔，无编造事实；'卖方不承担途中货损赔偿责任'是对上下文的合理推断而非虚构。扣分点在于格式混乱：加粗标记错位、语句拼接不连贯（如结尾悬空的'**：'），轻微影响可读性，但核心问题回答精准完整。 |

## 诚实边界
- 阶段 1 纯检索零 LLM，同配置下数字可精确复现；rerank 依赖 SiliconFlow API，服务/权重抖动时 fail-safe 退回原序——两轮变化见 diff 段
- 阶段 2 含 LLM 波动（temperature 0.1，同用例两次运行 ±5%）
- 阶段 2 的 token 来自 SSE usage 的 total_tokens，仅含 /v1/chat 回答生成；judge 兜底、embedding、rerank 的 token 不计入
- 阶段 3 为 judge 认为的通过率——judge 换模型分数不可比；judge 当前为 `zai-org/GLM-5.3-Flash`（与被测分离，无 self-preference bias）
- embedding 经 SiliconFlow API，同模型同端点；权重升级可能致 recall 微偏
- 检索质量受 hub 文档（glossary/longdocs 泛化向量）挤压——见 miss 诊断
