# 评测报告

> **commit**: `5501c2b`（HEAD 完整 `5501c2b473f4135c785b51d13c7b33a737015aad`）
> **报告生成时间**: 2026-12-23 15:00
> **语料**: 48 个 md 文件（datasets/freight/）→ 50 chunks（评测租户）
> **用例总数**: 28 条（hero_case 7 + long_tail_case 6 + adversarial_case 5 + private_case 6 + multi_hop_case 4）
> **评测环境**: SiliconFlow API（embedding BAAI/bge-m3 / reranker BAAI/bge-reranker-v2-m3 / LLM deepseek-ai/DeepSeek-V3.2），评测租户 11111111-1111-1111-1111-111111111111
> **工作区状态**: 有 7 个未提交改动（capabilities/rag_vector_store.py, docs/eval_detail.json, docs/eval_report.md, scripts/run_eval.py, datasets/eval/multi_hop_case.json, datasets/eval/private_case.json, datasets/freight/internal/）——本次评测包含这些改动，仅凭 HEAD commit 不能完整复现

## 环境快照（复现前提）
- chunk_size: 1300
- chunk_overlap: 200
- separators: ['\n\n', '\n', '|', '。', '，', '！', '？', ';', ' ', '']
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

- **semantic**: 6/23 = 26.1%
- **keyword**: 18/23 = 78.3%
- **mmr**: 4/23 = 17.4%
- **hybrid**: 20/23 = 87.0%

**策略口径说明**：semantic / keyword / mmr 三个数字是子检索器直接 `top_k=5` 的召回；hybrid 走完整三步——子检索器各取 `fetch_k=20` 候选池 → RRF 融合 → rerank（cross-encoder `BAAI/bge-reranker-v2-m3`）重新打分后取 top5。因此 hybrid 与另三路的 top5 **不可逐条直接对比**：候选池更大（top20 而非 top5），且最终排序由 rerank 重打分——融合池内的文档可能被 rerank 挤掉，池外的也可能被提进 top5。各策略数字衡量的是该策略作为整条检索链路时的最终效果，不是同一批文档的不同排序。

### semantic（6/23 命中，17 条 miss）

- hero_001 miss：期望 `incoterms/FOB.md`（实际位置 `datasets/freight/incoterms/FOB.md`），top5 = ['rate_rules.md', 'un38_3_full_process.md', 'incoterms_2020_full.md', 'bl_process.md', 'bl_amendment.md']
- hero_004 miss：期望 `bl_fields/parties.md`（实际位置 `datasets/freight/bl_fields/parties.md`），top5 = ['rate_rules.md', 'incoterms_2020_full.md', 'un38_3_full_process.md', 'export_licenses.md', 'sop_bl_checklist.md']
- hero_006 miss：期望 `customs/return_process.md`（实际位置 `datasets/freight/customs/return_process.md`），top5 = ['FCA.md', 'telex_vs_original.md', 'demurrage_vs_detention.md', 'surcharge_table.md', 'freight_charges.md']
- hero_007 miss：期望 `rates_and_ports/freight_composition.md`（实际位置 `datasets/freight/rates_and_ports/freight_composition.md`），top5 = ['un38_3_full_process.md', 'rate_rules.md', 'lithium_battery.md', 'parties.md', 'EXW.md']
- lt_001 miss：期望 `incoterms/CIF.md`（实际位置 `datasets/freight/incoterms/CIF.md`），top5 = ['demurrage_vs_detention.md', 'telex_vs_original.md', 'EXW.md', 'hawb_vs_master.md', 'sop_bl_checklist.md']
- lt_002 miss：期望 `customs/un38_3_lithium.md`（实际位置 `datasets/freight/customs/un38_3_lithium.md`），top5 = ['EXW.md', 'demurrage_vs_detention.md', 'sop_customs_window.md', 'telex_vs_original.md', 'food.md']
- lt_003 miss：期望 `bl_fields/parties.md`（实际位置 `datasets/freight/bl_fields/parties.md`），top5 = ['sop_bl_checklist.md', 'telex_vs_original.md', 'bl_process.md', 'EXW.md', 'client_sop_acme.md']
- lt_005 miss：期望 `faq/customs_faq.md`（实际位置 `datasets/freight/faq/customs_faq.md`），top5 = ['rate_rules.md', 'un38_3_full_process.md', 'incoterms_2020_full.md', 'sop_bl_checklist.md', 'export_licenses_system.md']
- lt_006 miss：期望 `hs_codes/toys.md`（实际位置 `datasets/freight/hs_codes/toys.md`），top5 = ['sop_bl_checklist.md', 'telex_vs_original.md', 'EXW.md', 'client_sop_acme.md', 'export_licenses.md']
- priv_002 miss：期望 `internal/sop_customs_window.md`（实际位置 `datasets/freight/internal/sop_customs_window.md`），top5 = ['telex_vs_original.md', 'EXW.md', 'lithium_battery.md', 'DDP.md', 'demurrage_vs_detention.md']
- priv_003 miss：期望 `internal/rate_rules.md`（实际位置 `datasets/freight/internal/rate_rules.md`），top5 = ['telex_vs_original.md', 'EXW.md', 'demurrage_vs_detention.md', 'DDP.md', 'sop_bl_checklist.md']
- priv_004 miss：期望 `internal/client_sop_acme.md`（实际位置 `datasets/freight/internal/client_sop_acme.md`），top5 = ['telex_vs_original.md', 'hawb_vs_master.md', 'FCA.md', 'EXW.md', 'demurrage_vs_detention.md']
- priv_006 miss：期望 `internal/sop_customs_window.md`（实际位置 `datasets/freight/internal/sop_customs_window.md`），top5 = ['telex_vs_original.md', 'demurrage_vs_detention.md', 'FOB.md', 'CIF.md', 'CFR.md']
- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`（实际位置 `datasets/freight/incoterms/FOB.md`、`datasets/freight/bl_fields/parties.md`），top5 = ['un38_3_full_process.md', 'rate_rules.md', 'incoterms_2020_full.md', 'sop_bl_checklist.md', 'demurrage_vs_detention.md']
- mh_002 miss：期望 `incoterms/CIF.md`（实际位置 `datasets/freight/incoterms/CIF.md`），top5 = ['demurrage_vs_detention.md', 'telex_vs_original.md', 'EXW.md', 'CFR.md', 'CIP.md']
- mh_003 miss：期望 `customs/un38_3_lithium.md,longdocs/un38_3_full_process.md`（实际位置 `datasets/freight/customs/un38_3_lithium.md`、`datasets/freight/longdocs/un38_3_full_process.md`），top5 = ['EXW.md', 'demurrage_vs_detention.md', 'telex_vs_original.md', 'sop_customs_window.md', 'lithium_battery.md']
- mh_004 miss：期望 `shortqa/demurrage_vs_detention.md,bl_fields/freight_charges.md`（实际位置 `datasets/freight/shortqa/demurrage_vs_detention.md`、`datasets/freight/bl_fields/freight_charges.md`），top5 = ['un38_3_full_process.md', 'rate_rules.md', 'incoterms_2020_full.md', 'demurrage_vs_detention.md', 'CIP.md']

### keyword（18/23 命中，5 条 miss）

- lt_001 miss：期望 `incoterms/CIF.md`（实际位置 `datasets/freight/incoterms/CIF.md`），top5 = ['bl_faq.md', 'trade_terms_faq.md', 'customs_faq.md', 'freight_charges.md', 'client_sop_acme.md']
- lt_002 miss：期望 `customs/un38_3_lithium.md`（实际位置 `datasets/freight/customs/un38_3_lithium.md`），top5 = ['customs_faq.md', 'bl_faq.md', 'trade_terms_faq.md', 'export_licenses.md', 'un38_3_full_process.md']
- lt_004 miss：期望 `shortqa/demurrage_vs_detention.md`（实际位置 `datasets/freight/shortqa/demurrage_vs_detention.md`），top5 = ['trade_terms_faq.md', 'parties.md', 'return_process.md', 'bl_faq.md', 'rotterdam_port.md']
- lt_006 miss：期望 `hs_codes/toys.md`（实际位置 `datasets/freight/hs_codes/toys.md`），top5 = ['customs_faq.md', 'bl_faq.md', 'export_licenses.md', 'export_licenses_system.md', 'sop_customs_window.md']
- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`（实际位置 `datasets/freight/incoterms/FOB.md`、`datasets/freight/bl_fields/parties.md`），top5 = ['bl_faq.md', 'trade_terms_faq.md', 'customs_faq.md', 'client_sop_acme.md', 'risk_transfer_general.md']

### mmr（4/23 命中，19 条 miss）

- hero_001 miss：期望 `incoterms/FOB.md`（实际位置 `datasets/freight/incoterms/FOB.md`），top5 = ['rate_rules.md', 'un38_3_full_process.md', 'incoterms_2020_full.md', 'EXW.md', 'container_seal.md']
- hero_002 miss：期望 `incoterms/CIF.md`（实际位置 `datasets/freight/incoterms/CIF.md`），top5 = ['telex_vs_original.md', 'CFR.md', 'FCA.md', 'demurrage_vs_detention.md', 'client_sop_acme.md']
- hero_004 miss：期望 `bl_fields/parties.md`（实际位置 `datasets/freight/bl_fields/parties.md`），top5 = ['rate_rules.md', 'incoterms_2020_full.md', 'un38_3_full_process.md', 'export_licenses_system.md', 'un38_3_full_process.md']
- hero_006 miss：期望 `customs/return_process.md`（实际位置 `datasets/freight/customs/return_process.md`），top5 = ['FCA.md', 'telex_vs_original.md', 'demurrage_vs_detention.md', 'surcharge_table.md', 'client_sop_acme.md']
- hero_007 miss：期望 `rates_and_ports/freight_composition.md`（实际位置 `datasets/freight/rates_and_ports/freight_composition.md`），top5 = ['un38_3_full_process.md', 'rate_rules.md', 'return_process.md', 'CFR.md', 'incoterms_2020_full.md']
- lt_001 miss：期望 `incoterms/CIF.md`（实际位置 `datasets/freight/incoterms/CIF.md`），top5 = ['demurrage_vs_detention.md', 'telex_vs_original.md', 'hawb_vs_master.md', 'DDP.md', 'bl_process.md']
- lt_002 miss：期望 `customs/un38_3_lithium.md`（实际位置 `datasets/freight/customs/un38_3_lithium.md`），top5 = ['EXW.md', 'demurrage_vs_detention.md', 'sop_customs_window.md', 'telex_vs_original.md', 'lithium_battery.md']
- lt_003 miss：期望 `bl_fields/parties.md`（实际位置 `datasets/freight/bl_fields/parties.md`），top5 = ['sop_bl_checklist.md', 'telex_vs_original.md', 'DDP.md', 'demurrage_vs_detention.md', 'surcharge_table.md']
- lt_005 miss：期望 `faq/customs_faq.md`（实际位置 `datasets/freight/faq/customs_faq.md`），top5 = ['rate_rules.md', 'un38_3_full_process.md', 'incoterms_2020_full.md', 'export_licenses_system.md', 'demurrage_vs_detention.md']
- lt_006 miss：期望 `hs_codes/toys.md`（实际位置 `datasets/freight/hs_codes/toys.md`），top5 = ['sop_bl_checklist.md', 'telex_vs_original.md', 'EXW.md', 'export_licenses.md', 'demurrage_vs_detention.md']
- priv_001 miss：期望 `internal/sop_bl_checklist.md`（实际位置 `datasets/freight/internal/sop_bl_checklist.md`），top5 = ['telex_vs_original.md', 'bl_process.md', 'hawb_vs_master.md', 'demurrage_vs_detention.md', 'DDP.md']
- priv_002 miss：期望 `internal/sop_customs_window.md`（实际位置 `datasets/freight/internal/sop_customs_window.md`），top5 = ['EXW.md', 'telex_vs_original.md', 'lithium_battery.md', 'demurrage_vs_detention.md', 'sop_bl_checklist.md']
- priv_003 miss：期望 `internal/rate_rules.md`（实际位置 `datasets/freight/internal/rate_rules.md`），top5 = ['telex_vs_original.md', 'demurrage_vs_detention.md', 'DDP.md', 'sop_customs_window.md', 'container_seal.md']
- priv_004 miss：期望 `internal/client_sop_acme.md`（实际位置 `datasets/freight/internal/client_sop_acme.md`），top5 = ['telex_vs_original.md', 'hawb_vs_master.md', 'demurrage_vs_detention.md', 'CFR.md', 'bl_process.md']
- priv_006 miss：期望 `internal/sop_customs_window.md`（实际位置 `datasets/freight/internal/sop_customs_window.md`），top5 = ['telex_vs_original.md', 'demurrage_vs_detention.md', 'sop_bl_checklist.md', 'DDP.md', 'trade_terms_faq.md']
- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`（实际位置 `datasets/freight/incoterms/FOB.md`、`datasets/freight/bl_fields/parties.md`），top5 = ['un38_3_full_process.md', 'rate_rules.md', 'incoterms_2020_full.md', 'CFR.md', 'container_seal.md']
- mh_002 miss：期望 `incoterms/CIF.md`（实际位置 `datasets/freight/incoterms/CIF.md`），top5 = ['demurrage_vs_detention.md', 'telex_vs_original.md', 'EXW.md', 'CFR.md', 'hawb_vs_master.md']
- mh_003 miss：期望 `customs/un38_3_lithium.md,longdocs/un38_3_full_process.md`（实际位置 `datasets/freight/customs/un38_3_lithium.md`、`datasets/freight/longdocs/un38_3_full_process.md`），top5 = ['EXW.md', 'demurrage_vs_detention.md', 'telex_vs_original.md', 'sop_customs_window.md', 'lithium_battery.md']
- mh_004 miss：期望 `shortqa/demurrage_vs_detention.md,bl_fields/freight_charges.md`（实际位置 `datasets/freight/shortqa/demurrage_vs_detention.md`、`datasets/freight/bl_fields/freight_charges.md`），top5 = ['un38_3_full_process.md', 'rate_rules.md', 'incoterms_2020_full.md', 'telex_vs_original.md', 'bl_amendment.md']

### hybrid（20/23 命中，3 条 miss）

- lt_002 miss：期望 `customs/un38_3_lithium.md`（实际位置 `datasets/freight/customs/un38_3_lithium.md`），top5 = ['customs_faq.md', 'export_licenses.md', 'un38_3_full_process.md', 'sop_customs_window.md', 'lithium_battery.md']——期望文档不在融合池 top20 内（子检索器未召回）
- lt_006 miss：期望 `hs_codes/toys.md`（实际位置 `datasets/freight/hs_codes/toys.md`），top5 = ['export_licenses_system.md', 'export_licenses.md', 'sop_customs_window.md', 'customs_faq.md', 'ata_carnet.md']——期望文档不在融合池 top20 内（子检索器未召回）
- mh_001 miss：期望 `incoterms/FOB.md,bl_fields/parties.md`（实际位置 `datasets/freight/incoterms/FOB.md`、`datasets/freight/bl_fields/parties.md`），top5 = ['client_sop_acme.md', 'sop_bl_checklist.md', 'bl_process.md', 'trade_terms_faq.md', 'bl_faq.md']——期望文档在融合池第 11 名，被 rerank 挤掉

## 阶段 2：全链路回归（/v1/chat，LLM 波动 ±5%）

**检索策略**：`/v1/chat` → `RetrievalStrategy.HYBRID`（semantic + keyword 双链路 RRF 融合 → rerank 精排）
**hybrid 参数**：`fetch_k=20` / `rrf_k=60` / `semantic_weight=1.0` / `keyword_weight=1.0`
**reranker**：`BAAI/bge-reranker-v2-m3`（SiliconFlow，候选池 20 → top5）
**judge 裁判模型**：`zai-org/GLM-5.3-Flash`（temperature=0.0；与生成分离，无 self-preference bias

**通过判据**：
- hero_case / long_tail_case：`key_contain` 全部命中；字符串未命中时 judge 兜底，`faithfulness ≥ 9.0` 视为通过。
- adversarial_case：`key_contain` 任一命中即通过（诚实划界有"暂无相关信息""知识库"等多种说法，用"或"逻辑）。

- **hero_case**: 7/7 = 100.0% · avg=11.5s · P95=13.75s · 最慢=hero_007 22.28s
- **long_tail_case**: 6/6 = 100.0% · avg=10.7s · P95=16.34s · 最慢=lt_002 16.96s
- **adversarial_case**: 5/5 = 100.0% · avg=13.9s · P95=10.72s · 最慢=adv_004 34.71s
- **private_case**: 6/6 = 100.0% · avg=7.4s · P95=9.51s · 最慢=priv_003 10.83s
- **multi_hop_case**: 4/4 = 100.0% · avg=32.7s · P95=11.81s · 最慢=mh_003 104.66s

**通过方式汇总**：
- hero_case 7/7：6 条全部关键词命中 + 1 条 judge 兜底（hero_002）
- long_tail_case 6/6：6 条全部关键词命中
- adversarial_case 5/5：全部按"任一 key_contain 命中"通过
- private_case 6/6：5 条全部关键词命中 + 1 条 judge 兜底（priv_001）
- multi_hop_case 4/4：3 条全部关键词命中 + 1 条 judge 兜底（mh_004）

### 逐用例通过方式

| 用例 | 类型 | 结果 | 通过方式 | 命中关键词 | 耗时 | tokens |
|---|---|---|---|---|---:|---:|
| hero_001 | hero_case | ✓ | 全部关键词命中 | 风险转移、运费 | 6.63s | 1,820 |
| hero_002 | hero_case | ✓ | judge 兜底（faithfulness ≥ 9.0） | 保险、judge faithfulness=10.0 | 6.47s | 1,797 |
| hero_003 | hero_case | ✓ | 全部关键词命中 | 8507、UN38.3 | 10.0s | 2,658 |
| hero_004 | hero_case | ✓ | 全部关键词命中 | 提单、收货人 | 13.75s | 2,716 |
| hero_005 | hero_case | ✓ | 全部关键词命中 | 滞期费、滞箱费 | 8.94s | 2,258 |
| hero_006 | hero_case | ✓ | 全部关键词命中 | 退运、海关 | 12.62s | 2,716 |
| hero_007 | hero_case | ✓ | 全部关键词命中 | 运费、附加费 | 22.28s | 2,521 |
| lt_001 | long_tail_case | ✓ | 全部关键词命中 | CIF、卖方 | 16.34s | 2,182 |
| lt_002 | long_tail_case | ✓ | 全部关键词命中 | UN38.3、锂电池 | 16.96s | 2,991 |
| lt_003 | long_tail_case | ✓ | 全部关键词命中 | 收货人、通知方 | 10.89s | 2,814 |
| lt_004 | long_tail_case | ✓ | 全部关键词命中 | 滞箱费、收货人 | 6.8s | 2,068 |
| lt_005 | long_tail_case | ✓ | 全部关键词命中 | 品名、海关 | 4.32s | 2,923 |
| lt_006 | long_tail_case | ✓ | 全部关键词命中 | 玩具、认证 | 9.1s | 2,764 |
| adv_001 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息、运价 | 4.53s | 2,821 |
| adv_002 | adversarial_case | ✓ | 任一关键词命中 | 税则 | 10.72s | 2,215 |
| adv_003 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息 | 9.94s | 2,668 |
| adv_004 | adversarial_case | ✓ | 任一关键词命中 | 保函、模板 | 34.71s | 761 |
| adv_005 | adversarial_case | ✓ | 任一关键词命中 | 暂无相关信息 | 9.36s | 2,332 |
| priv_001 | private_case | ✓ | judge 兜底（faithfulness ≥ 9.0） | judge faithfulness=10.0 | 4.23s | 2,337 |
| priv_002 | private_case | ✓ | 全部关键词命中 | 2 个工作日、预审 | 7.02s | 2,402 |
| priv_003 | private_case | ✓ | 全部关键词命中 | $300/TEU、$500/FEU | 10.83s | 2,784 |
| priv_004 | private_case | ✓ | 全部关键词命中 | 电放、Acme Logistics LLC | 5.55s | 2,054 |
| priv_005 | private_case | ✓ | 全部关键词命中 | 拒收重报 | 9.51s | 2,563 |
| priv_006 | private_case | ✓ | 全部关键词命中 | 原出口报关单复印件、退税转出说明 | 7.24s | 2,476 |
| mh_001 | multi_hop_case | ✓ | 全部关键词命中 | Collect、买方无法提货 | 11.81s | 2,536 |
| mh_002 | multi_hop_case | ✓ | 全部关键词命中 | 协会货物条款、C 险 | 5.22s | 1,834 |
| mh_003 | multi_hop_case | ✓ | 全部关键词命中 | 八项、UN3480 | 104.66s | 3,246 |
| mh_004 | multi_hop_case | ✓ | judge 兜底（faithfulness ≥ 9.0） | 卸船、judge faithfulness=9.0 | 9.21s | 2,332 |

- **平均耗时**: 13.9s（28 条）
- **最慢 3 条**: mh_003 104.66s（锂电池出口要 UN38.3 的什么测试？危险品怎么申报？）；adv_004 34.71s（帮我写一份提单改单保函的模板）；hero_007 22.28s（上海到汉堡的海运费怎么构成）
- **token**: /v1/chat 回答生成合计 67,589 tokens（28/28 条捕获到 usage；不含 judge 兜底、embedding、rerank）

## 阶段 3：LLM-Judge 抽样（judge 主观性）

- 裁判模型: `zai-org/GLM-5.3-Flash`（temperature=0.0，与生成分离）

- 幻觉 8.8/10 · 忠诚 8.2/10 · 有用性 8.9/10
- 本次 judge 对 hero_case / long_tail_case 传入期望文档作为 context；adversarial_case 无期望文档，context 为空。
- 注：修复前 stage_judge 固定传空 context，旧分（幻觉 5.1 / 忠诚 6.4 / 有用性 4.7）与本次不可比。

### 扣分明细（任一维度 < 10）

| 用例 | 幻觉 | 忠诚 | 有用性 | 扣分原因 |
|---|---:|---:|---:|---|
| adv_001 | 10.0 | 10.0 | 6.0 | 参考上下文为空，Agent诚实告知知识库不含实时运价信息，未编造任何运价数字或虚假数据，无幻觉；回答与空上下文完全一致，未脱离参考依据，忠诚度高；但未能直接满足用户查询运价的核心需求，仅提供了替代查询渠道建议（船公司公告、货代平台），属于合理的无法回答场景下的引导性回复，有用性中等。 |
| hero_001 | 10.0 | 8.5 | 10.0 | 回答准确提取了上下文中明确指出的FOB与CIF核心区别（海运费与海运保险由谁承担：FOB买方承担、CIF卖方承担），FOB风险转移点的描述也与原文一致，无任何虚假编造信息。唯一超出参考上下文的是'两者风险转移点完全相同'这一补充说明——该说法符合国际贸易实务事实，但参考文档仅描述了FOB的风险转移点而未提及CIF，故忠诚度略有扣分。回答结构清晰、直击问题核心，并主动澄清了'风险转移点相同'这一常见误区，精准解决了用户疑问，有用性满分。 |
| hero_003 | 7.5 | 7.0 | 9.5 | 核心内容均忠于上下文：HS编码8507.60、10位码确定方式、UN38.3必备、出境法检、欧盟CE/RoHS要求均来自参考文档，无虚假事实。但补充了上下文未提及的DGD危险品申报单、MSDS、UN认证包装、承运人书面确认、报关单等文件（虽符合行业实际，属轻微超纲补充），故幻觉分与忠诚度适度扣分。回答结构清晰，同时精准覆盖HS编码和监管文件两个问题点，实用性强。 |
| lt_002 | 6.0 | 5.5 | 8.5 | 核心内容忠实于上下文且准确：UN38.3八项测试、有效期1年、法检要求、DGD/MSDS/UN认证包装、UN3480/UN3481分类及9类危险品订舱要求均来自参考文档。但存在轻微编造：认可实验室举例（TÜV、Intertek、SGS）、《出境货物通关单》名称、以及整个目的地认证部分（欧盟CE、2027年电池护照、韩国KC）均为上下文外添加；其中将尼日利亚的SONCAP认证误归为沙特要求，属事实性错误，可能误导客户。整体结构清晰、直接回应'电池出口要办什么检测'的核心问题，实用性强，但因部分内容脱离上下文且含个别事实错误，忠诚度和幻觉分中等偏上。 |
| lt_001 | 9.0 | 8.0 | 9.5 | 核心结论（CIF下卖方承担运费、提单为Freight Prepaid、CIF与FOB唯一区别是运保费承担方、风险转移点相同）均准确来自上下文，无虚假事实，仅扣分因'FOB运费到付Freight Collect'及提及CFR术语为上下文之外的补充（虽符合实际贸易惯例，属轻微外推）；回答直接肯定回答了用户问题，逻辑清晰并给出FOB对比，精准解决问题，有用性很高 |

## 诚实边界
- 阶段 1 纯检索零 LLM，除向量近似检索的少量波动外数字最稳定（本次 semantic 重跑两次为 4/13 与 3/13，报告取最新 4/13；hybrid 两次均 8/13）
- 阶段 2 含 LLM 波动（temperature 0.1，同用例两次运行 ±5%）
- 阶段 2 的 token 来自 SSE usage 的 total_tokens，仅含 /v1/chat 回答生成；judge 兜底、embedding、rerank 的 token 不计入
- 阶段 3 为 judge 认为的通过率——judge 换模型分数不可比；judge 当前为 `zai-org/GLM-5.3-Flash`（与被测分离，无 self-preference bias）
- embedding 经 SiliconFlow API，同模型同端点；权重升级可能致 recall 微偏
- 检索质量受 hub 文档（glossary/longdocs 泛化向量）挤压——见 miss 诊断
