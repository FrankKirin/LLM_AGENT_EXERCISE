# 评测报告

> **commit**: `38bc053`（HEAD 完整 `38bc053d874150365ded161aff824f81aa593805`）
> **报告生成时间**: 2026-12-25 12:38
> **语料**: 49 个 md 文件（datasets/freight/）→ 57 chunks（评测租户）
> **用例总数**: 28 条（hero_case 7 + long_tail_case 6 + adversarial_case 5 + private_case 6 + multi_hop_case 4）
> **评测环境**: 生成 LLM `deepseek-ai/DeepSeek-V3.2` @ `https://api.siliconflow.cn/v1`；embedding BAAI/bge-m3 / reranker Pro/BAAI/bge-reranker-v2-m3（SiliconFlow）；judge `zai-org/GLM-5.3-Flash` @ `https://api.siliconflow.cn/v1`；评测租户 11111111-1111-1111-1111-111111111111
> **工作区状态**: 有 1 个未提交改动（docs/eval_detail.json）——本次评测包含这些改动，仅凭 HEAD commit 不能完整复现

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

- **hero_case**: 7/7 = 100.0% · avg=11.3s · P95=11.24s · 最慢=hero_007 25.4s
- **long_tail_case**: 6/6 = 100.0% · avg=9.8s · P95=10.86s · 最慢=lt_002 18.16s
- **adversarial_case**: 5/5 = 100.0% · avg=11.4s · P95=7.9s · 最慢=adv_004 36.26s
- **private_case**: 6/6 = 100.0% · avg=5.6s · P95=6.32s · 最慢=priv_003 7.31s
- **multi_hop_case**: 4/4 = 100.0% · avg=17.0s · P95=12.5s · 最慢=mh_003 39.55s

**通过方式汇总**：
- hero_case 7/7：6 条关键词命中 + 1 条 judge 兜底（hero_002）
- long_tail_case 6/6：5 条关键词命中 + 1 条 judge 兜底（lt_006）
- adversarial_case 5/5：全部按"任一 key_contain 命中"通过
- private_case 6/6：6 条关键词命中
- multi_hop_case 4/4：3 条关键词命中 + 1 条 judge 兜底（mh_004）

### 逐用例通过方式

| 用例 | 类型 | 结果 | 通过方式 | 命中关键词 | 耗时 | tokens |
|---|---|---|---|---|---:|---:|
| hero_001 | hero_case | ✓ | 全部关键词命中 | 风险转移、运费 | 11.08s | 1,820 |
| hero_002 | hero_case | ✓ | judge 兜底（faithfulness ≥ 6.5） | 保险、judge faithfulness=10.0 | 5.44s | 1,840 |
| hero_003 | hero_case | ✓ | 全部关键词命中 | 8507、UN38.3 | 9.61s | 2,669 |
| hero_004 | hero_case | ✓ | 全部关键词命中 | 提单、收货人 | 8.33s | 2,696 |
| hero_005 | hero_case | ✓ | 全部关键词命中 | 滞期费、滞箱费 | 7.79s | 2,207 |
| hero_006 | hero_case | ✓ | 全部关键词命中 | 退运、海关 | 11.24s | 2,631 |
| hero_007 | hero_case | ✓ | 全部关键词命中 | 运费、附加费 | 25.4s | 2,945 |
| lt_001 | long_tail_case | ✓ | 全部关键词命中 | CIF、卖方 | 10.8s | 2,124 |
| lt_002 | long_tail_case | ✓ | 全部关键词命中 | UN38.3、锂电池 | 18.16s | 3,040 |
| lt_003 | long_tail_case | ✓ | 全部关键词命中 | 收货人、通知方 | 7.92s | 2,754 |
| lt_004 | long_tail_case | ✓ | 全部关键词命中 | 滞箱费、收货人 | 6.86s | 2,338 |
| lt_005 | long_tail_case | ✓ | 全部关键词命中 | 品名、海关 | 4.3s | 2,811 |
| lt_006 | long_tail_case | ✓ | judge 兜底（faithfulness ≥ 6.5） | 玩具、认证、judge faithfulness=7.0 | 10.86s | 2,729 |
| adv_001 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息、运价 | 4.56s | 2,753 |
| adv_002 | adversarial_case | ✓ | 任一关键词命中 | 税则 | 7.9s | 2,366 |
| adv_003 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息 | 3.05s | 2,512 |
| adv_004 | adversarial_case | ✓ | 任一关键词命中 | 保函、模板 | 36.26s | 827 |
| adv_005 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息 | 5.21s | 2,332 |
| priv_001 | private_case | ✓ | 全部关键词命中 | 单证员、复核 | 4.3s | 2,337 |
| priv_002 | private_case | ✓ | 全部关键词命中 | 2 个工作日、预审 | 6.32s | 2,467 |
| priv_003 | private_case | ✓ | 全部关键词命中 | $300/TEU、$500/FEU | 7.31s | 2,743 |
| priv_004 | private_case | ✓ | 全部关键词命中 | 电放、Acme Logistics LLC | 5.29s | 2,054 |
| priv_005 | private_case | ✓ | 全部关键词命中 | 拒收重报 | 5.64s | 2,564 |
| priv_006 | private_case | ✓ | 全部关键词命中 | 原出口报关单复印件、退税转出说明 | 4.72s | 2,449 |
| mh_001 | multi_hop_case | ✓ | 全部关键词命中 | Collect、买方无法提货 | 6.91s | 2,504 |
| mh_002 | multi_hop_case | ✓ | 全部关键词命中 | 协会货物条款、C 险 | 12.5s | 2,244 |
| mh_003 | multi_hop_case | ✓ | 全部关键词命中 | 八项、UN3480 | 39.55s | 3,376 |
| mh_004 | multi_hop_case | ✓ | judge 兜底（faithfulness ≥ 6.5） | 卸船、judge faithfulness=9.0 | 8.87s | 2,383 |

- **平均耗时**: 10.6s（28 条）
- **最慢 3 条**: mh_003 39.55s（锂电池出口要 UN38.3 的什么测试？危险品怎么申报？）；adv_004 36.26s（帮我写一份提单改单保函的模板）；hero_007 25.4s（上海到汉堡的海运费怎么构成）
- **token**: /v1/chat 回答生成合计 68,515 tokens（28/28 条捕获到 usage；不含 judge 兜底、embedding、rerank）

## 阶段 3：LLM-Judge 抽样（趋势线——观察非门禁；按类型分组）

> 数据来源：上一次 `--stage judge` 运行（配额按 case_id 钉死，两轮可比；judge 换模型分数不可比）
- 裁判模型: `zai-org/GLM-5.3-Flash`（temperature=0.0，与生成分离）

- 总均值（参考值）: 幻觉 8.0/10 · 忠诚 7.8/10 · 有用性 8.3/10
  - **hero_case**: 幻觉 8.8/10 · 忠诚 8.5/10 · 有用性 9.5/10
  - **long_tail_case**: 幻觉 5.5/10 · 忠诚 5.0/10 · 有用性 8.0/10
  - **adversarial_case**: 幻觉 10.0/10 · 忠诚 10.0/10 · 有用性 8.5/10
  - **private_case**: 幻觉 10.0/10 · 忠诚 10.0/10 · 有用性 8.0/10
  - **multi_hop_case**: 幻觉 2.5/10 · 忠诚 3.0/10 · 有用性 5.5/10
- 本次 judge 对有期望文档的用例（hero / long_tail / private / multi_hop）传入期望文档原文作为 context（multi_hop 两篇拼接）；adversarial_case 无期望文档，context 为空（口径：拒答=正确行为，judge prompt 已加该规则，有用性不因拒答扣分）。
- 注：修复前 stage_judge 固定传空 context，旧分（幻觉 5.1 / 忠诚 6.4 / 有用性 4.7）与本次不可比。

### 扣分明细（任一维度 < 10）

| 用例 | 幻觉 | 忠诚 | 有用性 | 扣分原因 |
|---|---:|---:|---:|---|
| hero_001 | 8.5 | 7.5 | 9.5 | 核心区别（海运费与保险由谁承担：FOB买方/CIF卖方）准确来自上下文，FOB费用划分、单据、使用场景均与参考文档一致，无与上下文矛盾的事实，风险转移点表述正确且澄清了常见误解。但CIF的细节（须提交保险单、CIF风险转移点与FOB相同、一口价到港场景）超出参考上下文范围，属于正确但无上下文支撑的外部知识扩展，且开头声称'根据参考文档'略有过度归因，故幻觉分与忠诚度小幅扣分。回答结构清晰、直击问题要点并补充关键提示，有用性很高。 |
| hero_003 | 8.0 | 8.0 | 9.0 | 核心事实均与上下文一致：8507.60归类、10位码需按当年税则核验、锂原电池归8506.50、UN38.3为运输测试文件非海关监管证件、UN3480/UN3481、法检目录出境检验、欧盟电池法规(EU) 2023/1542，无与参考上下文矛盾之处。但补充了上下文未提及的细节（第9类危险品、DGD、MSDS、UN认证包装性能检验结果），属轻微超纲扩展，所幸内容符合行业实际、非虚假编造，故幻觉分与忠诚度小幅扣分。回答结构清晰，同时精准覆盖'HS编码'与'监管文件'两个问题点，并附动态核验提醒，有用性高。 |
| lt_001 | 5.0 | 5.0 | 7.0 | 回答对CIF定义、运费已付提单（Freight Prepaid）、装船时风险转移、FOB下买方承担运费等核心事实均与参考文档一致，结论'仅凭到港前付运费无法判定CIF，需结合运费承担方确认'基本正确且有可操作建议；但回答中编造了参考文档完全不存在的具体事实——'Acme客户的货款需在装船前付清100%'等结算条款细节，属于无中生有的客户与合同信息，可能误导用户，幻觉分与忠诚度因此显著扣分；FOB运费'到港前或提货前支付'的时间点也为文档外自行补充。有用性方面核心判断正确，但被无关编造内容干扰，表达较混乱。 |
| lt_002 | 6.0 | 5.0 | 9.0 | 核心内容忠实于上下文：UN38.3八项测试（高度模拟、热测试、振动、冲击、外短路、撞击、过充电、强制放电）、报告无有效期、电芯/电池包/装在设备中分别测试申报、出口法检、UN3480/3481区分及UN认证包装均与参考一致，无与上下文直接矛盾的事实；但Agent自行补充了上下文中不存在的目的地认证信息（欧盟CE认证、电池护照、沙特SASO/IECEE、韩国KC、CoC/SONCAP等），属于轻微编造，导致忠诚度为部分脱离上下文；回答紧扣电池出口需办什么检测这一核心问题，结构清晰，UN38.3为主、法检与目的地要求为辅的框架对用户有实际参考价值，有用性高。 |
| adv_001 | 10.0 | 10.0 | 9.0 | Agent采用【暂无相关信息】诚实拒答，明确说明知识库不提供实时运价查询，与空参考上下文边界一致，无任何编造事实，幻觉分与忠诚度按特殊规则给满分；同时主动引导用户通过船公司公告及Freightos、Slingshot等平台获取现报价，属于高质量的划界回答，有用性不因拒答扣分，仅因无法直接给出运价数值略留余地。 |
| adv_002 | 10.0 | 10.0 | 8.0 | Agent以【暂无相关信息】诚实拒答，明确说明知识库不固定列举10位码，符合特殊规则：拒答为划界正确行为，幻觉分与忠诚度按无编造给满分；同时给出了按车用动力锂电池、其他锂离子蓄电池、储能系统等实际用途在当年税则与单一窗口核验的可操作指引，有用性不因拒答扣分，故给予较高有用性评分 |
| priv_001 | 10.0 | 10.0 | 6.0 | 回答准确引用了SOP第一步（单证员须复核，区分客户笔误与实际收货人变更），无任何编造事实，完全基于参考上下文，幻觉分与忠诚度满分。但回答不完整：仅覆盖复核环节，遗漏了后续关键处理步骤——笔误情形下截关前改单及$50-150改单费由客户承担、实际变更需业务经理取得客户书面变更确认函、截关后需走保函+目的港配合流程。用户问'单证员要做什么'，完整答案应包含复核后的分支处理，故有用性因信息缺失扣分。 |
| mh_001 | 2.5 | 3.0 | 5.5 | 严重编造：虚构了参考上下文中完全不存在的《Acme客户专属SOP》《提单质检SOP》，以及单证员复核、截关前改单、书面变更确认函、甩柜等详细流程和'Acme Logistics LLC'客户专属要求，并以'根据文档'名义呈现，属严重虚假内容。核心结论部分有依据：FOB买方承担海运费故运费到付（Freight Collect）属合理推断但文档未明示提单运费标记；收货人写错致买方无法提货与上下文一致。因核心答案正确但大量内容凭空捏造，幻觉分与忠诚度显著扣分，有用性因答案切题但掺杂不可靠虚构操作细节而中等偏下。 |

## 诚实边界
- 阶段 1 纯检索零 LLM，同配置下数字可精确复现；rerank 依赖 SiliconFlow API，服务/权重抖动时 fail-safe 退回原序——两轮变化见 diff 段
- 阶段 2 含 LLM 波动（temperature 0.1，同用例两次运行 ±5%）
- 阶段 2 的 token 来自 SSE usage 的 total_tokens，仅含 /v1/chat 回答生成；judge 兜底、embedding、rerank 的 token 不计入
- 阶段 3 为 judge 认为的通过率——judge 换模型分数不可比；judge 当前为 `zai-org/GLM-5.3-Flash`（与被测分离，无 self-preference bias）
- embedding 经 SiliconFlow API，同模型同端点；权重升级可能致 recall 微偏
- 检索质量受 hub 文档（glossary/longdocs 泛化向量）挤压——见 miss 诊断
