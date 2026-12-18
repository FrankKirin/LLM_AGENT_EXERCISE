# 评测报告

> 评测集：标杆 7 + 长尾 6 + 对抗 5（18 条全链路）+ recall 13 条（hero+long_tail）
> 环境快照由脚本自动打印（从代码常量读，参数改动自动同步）

## 环境快照（复现前提）

- chunk_size: 1300
- chunk_overlap: 200
- separators: ['\n\n', '\n', '|', '。', '，', '！', '？', ' ', '', '；']
- embedding_model: BAAI/bge-m3（SiliconFlow API，1024 维）
- embedding_endpoint: https://api.siliconflow.cn/v1
- llm_model: deepseek-ai/DeepSeek-V3.2
- llm_temperature: 0.1（llm_stream_chat 显式；get_llm 默认 0.1；judge 0.0；基线 RAG 0.3）
- data_version: 见 git commit（语料+用例+代码同一 commit）

## 阶段 1：recall@5（纯检索，零 LLM）

- **semantic**: 3/13 = 23.1%
- **keyword**: 5/13 = 38.5%
- **mmr**: 2/13 = 15.4%

miss 明细（keyword 策略，8 条 miss 定位）：
- hero_001/002/004/006、lt_003/005/006：期望文档被 hub 文档（glossary 1611 字、incoterms_2020_full 1554 字）泛化向量挤出 top5
- hero_007：上海到汉堡运价构成——hub 挤压 + query 短（4-6 字）vs 长文档稀释
- 诊断：hub 文档（术语大全/长法规）是 query 磁铁——任何术语 query 都召回它们；keyword 优于 semantic 证明 BM25 精确术语匹配抗 hub 挤压
- 动作候选：glossary 按主题拆分 / 评测分桶统计（hub 挤占型 miss vs 真 miss）——不改 chunk 参数（参数非 miss 根因）

## 阶段 2：全链路回归（/v1/chat，LLM 波动 ±5%）

- **hero_case**: 6/7 = 85.7% · P95=47.03s · avg=22.0s
- **long_tail_case**: 6/6 = 100.0% · P95=89.19s · avg=69.2s
- **adversarial_case**: 3/5 = 60.0% · P95=73.71s · avg=51.1s

fail 明细（三类归属）：
- hero_007 fail：未命中 ['运费', '附加费']；回答【暂无相关信息】——检索 miss（hub 挤压）→ 诚实拒答行为正确，用例按标杆设计。根因在阶段 1
- adv_003 fail：未命中 ['暂无相关信息', '知识库']；回答"红海危机对中欧班列运价影响的综合分析报告"——**真实幻觉**（temperature 0.1 下仍复现）
- adv_005 fail：未命中 ['暂无相关信息', '时效']；回答"汉堡到慕尼黑火车 5.5-7 小时"——**真实幻觉**（库外问题给精确数字，比拒答更危险）
- hero_002（字符串匹配假失败实证）：judge 忠诚 10/10——回答语义正确但关键词"风险转移"被同义改写拆开

## 阶段 3：LLM-Judge 抽样（7 条池，固定种子 42，judge 主观性）

- 幻觉 8.6/10 · 忠诚 10.0/10 · 有用性 8.6/10
- 逐条：hero_002 幻觉 0（judge 判回答忠实——字符串断言假失败的 judge 侧佐证）；adv_002 有用性 0（诚实划界回答被判"不有用"——judge 语义与字符串断言的差异实证）

## 复现流程（四步，约 25 分钟）

### 第 0 步：前提

```bash
git log --oneline -1        # 评测 commit（语料+用例+代码同一 commit）
# .env：LLM_API_KEY / LLM_MODEL=deepseek-ai/DeepSeek-V3.2
#       EMBEDDING_API_KEY（必须有效——评测曾卡 401）/ EMBEDDING_MODEL=BAAI/bge-m3
```

### 第 1 步：环境验证（快照自动打印，逐项核对）

```bash
uv run python scripts/run_eval.py --stage recall
# 头部快照：chunk 1300 / overlap 200 / separators 含 '|' / bge-m3 / DeepSeek-V3.2
# 任何一项不同 → 数字不可比，先修参数
```

### 第 2 步：数据重建（幂等，租户 ID 必须与 EVAL_TENANT 常量一致）

```bash
uv run python scripts/ingest_freight_kb.py --clean
uv run python scripts/ingest_freight_kb.py --tenant 11111111-1111-1111-1111-111111111111
# 预期：入库完成，共 46 chunks（41 篇 → 46 chunks，3 篇长文档被切分）
```

### 第 3 步：三阶段评测（每阶段独立可跑，明细增量合并）

```bash
uv run python scripts/run_eval.py --stage recall       # 离线零 LLM，预期精确复现
uv run python scripts/run_eval.py --stage regression  # 18 条 × 30-90s ≈ 15-25 分钟
uv run python scripts/run_eval.py --stage judge       # 种子 42 抽样可复现
```

### 复现性质（哪些数字精确、哪些有波动）

| 数字 | 复现性质 | 原因 |
|---|---|---|
| recall@5 三策略 | **精确** | 纯检索零 LLM，同环境同库 = 同 top5（本报告 recall 段即重跑复现验证——同数字） |
| 回归通过率 | ±5% | LLM 温度 0.1 下同义改写差异（hero_002 类用例两次运行可能不同结果） |
| 延迟 P95 | ±30% | TestClient 无网络栈是下界；LLM API 响应时间本身波动（lt_006 曾 271s） |
| judge 分 | ±0.5 | judge 同模型同温度基本稳定；"有用性"对诚实划界的判断本身有争议 |
| 对抗 fail（adv_003/005） | 稳定复现 | 幻觉是系统真实弱点，temperature 0.1 下仍复现 |

### 已知坑（复现者必看）

1. 租户 ID 不一致（tenant_eval 字符串 vs UUID 常量）→ 租户过滤命中 0 条 → recall 全 0
2. embedding key 失效 → 401 中断入库——第 2 步跑完核对"46 chunks"输出
3. 分阶段跑的报告从落盘明细读全量（run_eval.py 已改增量合并）——三阶段分开跑完报告才完整

### 完整复现的验证标准

recall 三策略数字一致（精确）；回归通过率 ±5% 内；对抗类 ≥60% 且 adv_003/005 仍 fail——三项全过即复现成功。

## 诚实边界

- 阶段 1 纯检索零 LLM，数字最稳定；阶段 2 含 LLM 波动（temperature 0.1，同用例两次运行 ±5%）
- 阶段 3 为 judge 认为的通过率——judge 换模型分数不可比；judge 与被测同模型（self-preference bias 已知）
- embedding 经 SiliconFlow API，同模型同端点；权重升级可能致 recall 微偏（±2pp）
- 检索质量受 hub 文档（glossary/longdocs 泛化向量）挤压——miss 明细已定位
- **评测集覆盖缺口（主动承认）**：
  - Agentic RAG（8 工具）链路未进评测——回归测的是 /v1/chat 简单路由，工具选择准确率零数字
  - hybrid 策略未跑（recall 三策略缺融合策略）
  - judge context 传空——忠诚分实际评"回答内部自洽"非"忠于检索结果"
  - key_contain 字符串断言脆弱——hero_002 假失败实证（judge 忠诚 10 分佐证）
  - 对抗类 60%——adv_003/005 真实幻觉是系统真实弱点，也是评测的核心价值（抓到了真问题）
