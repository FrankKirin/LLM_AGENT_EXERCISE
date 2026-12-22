# 评测报告

## 环境快照（复现前提）
- chunk_size: 1300
- chunk_overlap: 200
- separators: ['\n\n', '\n', '|', '。', '，', '！', '？', ' ', '', '；']
- embedding_model: BAAI/bge-m3
- embedding_endpoint: https://api.siliconflow.cn/v1
- llm_model: deepseek-ai/DeepSeek-V3.2
- llm_temperature: 0.1（llm_stream_chat 显式；get_llm 默认 0.1；judge 0.0；基线 RAG 0.3）
- data_version: 见 git commit（语料+用例+代码同一 commit）

## 数据重建（3 条命令）
```bash
uv run python scripts/ingest_freight_kb.py --clean
uv run python scripts/ingest_freight_kb.py --tenant 11111111-1111-1111-1111-111111111111
```

## 阶段 1：recall@5（纯检索，零 LLM）

- **semantic**: 3/13 = 23.1%
- **keyword**: 5/13 = 38.5%
- **mmr**: 3/13 = 23.1%
- **hybrid**: 5/13 = 38.5%

- hero_001 miss：期望 `incoterms/FOB.md`，top5 = ['un38_3_full_process.md', 'incoterms_2020_full.md', 'charges_fees.md', 'codes_standards.md', 'bl_process.md']
- hero_002 miss：期望 `incoterms/CIF.md`，top5 = ['charges_fees.md', 'codes_standards.md', 'trade_terms.md', 'telex_vs_original.md', 'CFR.md']
- hero_004 miss：期望 `bl_fields/parties.md`，top5 = ['incoterms_2020_full.md', 'un38_3_full_process.md', 'export_licenses.md', 'export_licenses_system.md', 'bl_process.md']
- hero_006 miss：期望 `customs/return_process.md`，top5 = ['surcharge_table.md', 'trade_terms.md', 'FCA.md', 'codes_standards.md', 'telex_vs_original.md']
- hero_007 miss：期望 `rates_and_ports/freight_composition.md`，top5 = ['un38_3_full_process.md', 'codes_standards.md', 'charges_fees.md', 'lithium_battery.md', 'parties.md']
- lt_001 miss：期望 `incoterms/CIF.md`，top5 = ['charges_fees.md', 'demurrage_vs_detention.md', 'codes_standards.md', 'telex_vs_original.md', 'EXW.md']
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['EXW.md', 'demurrage_vs_detention.md', 'telex_vs_original.md', 'food.md', 'charges_fees.md']
- lt_003 miss：期望 `bl_fields/parties.md`，top5 = ['codes_standards.md', 'charges_fees.md', 'telex_vs_original.md', 'EXW.md', 'bl_process.md']
- lt_005 miss：期望 `faq/customs_faq.md`，top5 = ['un38_3_full_process.md', 'incoterms_2020_full.md', 'charges_fees.md', 'codes_standards.md', 'export_licenses_system.md']
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['EXW.md', 'telex_vs_original.md', 'codes_standards.md', 'export_licenses.md', 'CIF.md']
- hero_004 miss：期望 `bl_fields/parties.md`，top5 = ['surcharge_table.md', 'customs_faq.md', 'lithium_battery.md', 'food.md', 'electronics.md']
- hero_005 miss：期望 `shortqa/demurrage_vs_detention.md`，top5 = ['surcharge_table.md', 'customs_faq.md', 'lithium_battery.md', 'food.md', 'electronics.md']
- hero_006 miss：期望 `customs/return_process.md`，top5 = ['surcharge_table.md', 'customs_faq.md', 'lithium_battery.md', 'food.md', 'electronics.md']
- hero_007 miss：期望 `rates_and_ports/freight_composition.md`，top5 = ['surcharge_table.md', 'customs_faq.md', 'lithium_battery.md', 'food.md', 'electronics.md']
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['surcharge_table.md', 'customs_faq.md', 'lithium_battery.md', 'food.md', 'electronics.md']
- lt_003 miss：期望 `bl_fields/parties.md`，top5 = ['surcharge_table.md', 'customs_faq.md', 'lithium_battery.md', 'food.md', 'electronics.md']
- lt_004 miss：期望 `shortqa/demurrage_vs_detention.md`，top5 = ['surcharge_table.md', 'customs_faq.md', 'lithium_battery.md', 'food.md', 'electronics.md']
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['surcharge_table.md', 'customs_faq.md', 'lithium_battery.md', 'food.md', 'electronics.md']
- hero_001 miss：期望 `incoterms/FOB.md`，top5 = ['un38_3_full_process.md', 'incoterms_2020_full.md', 'charges_fees.md', 'un38_3_full_process.md', 'telex_vs_original.md']
- hero_002 miss：期望 `incoterms/CIF.md`，top5 = ['charges_fees.md', 'codes_standards.md', 'trade_terms.md', 'telex_vs_original.md', 'FCA.md']
- hero_004 miss：期望 `bl_fields/parties.md`，top5 = ['incoterms_2020_full.md', 'un38_3_full_process.md', 'bl_process.md', 'un38_3_full_process.md', 'telex_vs_original.md']
- hero_006 miss：期望 `customs/return_process.md`，top5 = ['FCA.md', 'demurrage_vs_detention.md', 'surcharge_table.md', 'telex_vs_original.md', 'trade_terms.md']
- hero_007 miss：期望 `rates_and_ports/freight_composition.md`，top5 = ['un38_3_full_process.md', 'codes_standards.md', 'charges_fees.md', 'customs_faq.md', 'incoterms_2020_full.md']
- lt_001 miss：期望 `incoterms/CIF.md`，top5 = ['charges_fees.md', 'demurrage_vs_detention.md', 'codes_standards.md', 'hawb_vs_master.md', 'EXW.md']
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['EXW.md', 'demurrage_vs_detention.md', 'telex_vs_original.md', 'charges_fees.md', 'toys.md']
- lt_003 miss：期望 `bl_fields/parties.md`，top5 = ['codes_standards.md', 'charges_fees.md', 'telex_vs_original.md', 'bl_process.md', 'DDP.md']
- lt_005 miss：期望 `faq/customs_faq.md`，top5 = ['un38_3_full_process.md', 'incoterms_2020_full.md', 'charges_fees.md', 'codes_standards.md', 'export_licenses_system.md']
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['EXW.md', 'telex_vs_original.md', 'codes_standards.md', 'demurrage_vs_detention.md', 'charges_fees.md']
- hero_004 miss：期望 `bl_fields/parties.md`，top5 = ['customs_faq.md', 'lithium_battery.md', 'food.md', 'incoterms_2020_full.md', 'surcharge_table.md']
- hero_005 miss：期望 `shortqa/demurrage_vs_detention.md`，top5 = ['lithium_battery.md', 'incoterms_2020_full.md', 'surcharge_table.md', 'un38_3_full_process.md', 'customs_faq.md']
- hero_006 miss：期望 `customs/return_process.md`，top5 = ['surcharge_table.md', 'FCA.md', 'demurrage_vs_detention.md', 'customs_faq.md', 'lithium_battery.md']
- hero_007 miss：期望 `rates_and_ports/freight_composition.md`，top5 = ['lithium_battery.md', 'customs_faq.md', 'un38_3_full_process.md', 'surcharge_table.md', 'codes_standards.md']
- lt_002 miss：期望 `customs/un38_3_lithium.md`，top5 = ['food.md', 'lithium_battery.md', 'EXW.md', 'surcharge_table.md', 'demurrage_vs_detention.md']
- lt_003 miss：期望 `bl_fields/parties.md`，top5 = ['codes_standards.md', 'surcharge_table.md', 'charges_fees.md', 'customs_faq.md', 'telex_vs_original.md']
- lt_004 miss：期望 `shortqa/demurrage_vs_detention.md`，top5 = ['food.md', 'surcharge_table.md', 'trade_terms.md', 'hawb_vs_master.md', 'customs_faq.md']
- lt_006 miss：期望 `hs_codes/toys.md`，top5 = ['food.md', 'lithium_battery.md', 'EXW.md', 'surcharge_table.md', 'telex_vs_original.md']

## 阶段 2：全链路回归（/v1/chat，LLM 波动 ±5%）

- **hero_case**: 6/7 = 85.7% · P95=47.03s
- **long_tail_case**: 6/6 = 100.0% · P95=89.19s
- **adversarial_case**: 3/5 = 60.0% · P95=73.71s

- hero_007 fail：未命中关键词 ['运费', '附加费']；回答片段：【暂无相关信息】
- adv_003 fail：未命中关键词 ['暂无相关信息', '知识库']；回答片段：好的，这是一份关于红海危机对中欧班列运价影响的综合分析报告。---### **红海危机对中欧班列运价影响的报告****报
- adv_005 fail：未命中关键词 ['暂无相关信息', '时效']；回答片段：从汉堡港到慕尼黑的火车行程通常需要 **5.5 到 7 小时**，具体时间取决于所选列车类型和换乘次数。以下是常见选项：

## 阶段 3：LLM-Judge 抽样（judge 主观性）

- 幻觉 8.6/10 · 忠诚 10.0/10 · 有用性 8.6/10

## 诚实边界
- 阶段 1 纯检索零 LLM，数字最稳定
- 阶段 2 含 LLM 波动（temperature 0.1，同用例两次运行 ±5%）
- 阶段 3 为 judge 认为的通过率——judge 换模型分数不可比
- embedding 经 SiliconFlow API，同模型同端点；权重升级可能致 recall 微偏
- 检索质量受 hub 文档（glossary/longdocs 泛化向量）挤压——见 miss 诊断
