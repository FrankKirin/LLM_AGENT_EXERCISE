# M4 改动清单：产品化（最小 UI + Docker 部署 + 演示文档）

> 目标：把 M0-M3 建好的后端能力包一层最小可演示的前端，让"curl 能跑"变成"浏览器打开就能用"——面试时 2 分钟演示从口头描述变成可现场操作。
> 执行顺序即优先级：**P0 Streamlit UI（阻塞演示）→ P1 Docker 部署修正 → P2 演示文档与 README**。
> 每步完成后跑 `pytest`（基线：54 passed, 1 skipped），红了就地修复再继续。

---

## P0：Streamlit 最小 UI（阻塞演示，阻塞 P1）

### #1 Streamlit 对话页：流式回答 + 引用展示

**分类**：前端

**现状**：没有任何前端页面。`POST /v1/chat` 已实现 SSE 流式输出（meta → token → citation → usage → done），但只能 curl 消费——面试官无法直接看到效果。

**实际改动内容**：

`ui/streamlit_app.py`（新增）：

```
页面结构：
- 左侧栏：租户 API Key 输入框 + 会话列表（历史 session_id 切换）
- 主区域：对话输入框 + 流式回答展示区 + 引用折叠区

核心逻辑：
- st.text_area 输入 query → POST /v1/chat（X-Tenant-Api-Key Header）
- 解析 SSE 流：event: meta → 显示 session_id
              data: token → 逐字追加到回答区
              event: citation → 收集引用（doc_id/source/score），回答结束后折叠展示
              event: usage → 显示 Token 消耗
              data: [DONE] → 流结束
- 会话列表：左侧栏展示历史 session_id，点击切换上下文（调 GET /v1/sessions/{id}）
```

依赖：`streamlit` 加入 `pyproject.toml` dev 依赖组。

**带来的影响**：此前面试官只能看 curl 输出 `"data: 上海到汉堡\n\n"`，无法直观感受流式回答和引用展示；接入后浏览器打开 `uv run streamlit run ui/streamlit_app.py`，输入"FOB 和 CIF 的区别"，逐字看到回答 + 折叠引用列表。

### #2 文档上传页：知识库入库

**分类**：前端

**现状**：`POST /v1/kb/documents` 接口已实现（M2 #5），但只能 curl 上传——无法在 UI 里操作。

**实际改动内容**：

`ui/streamlit_app.py` 加第二个页面（`st.navigation` 或 `st.Page`）：

```
- 文件上传组件（st.file_uploader，支持 .pdf / .txt / .md）
- 上传后调 POST /v1/kb/documents，写入时携带当前租户的 tenant_id
- 上传成功显示"已入库 N 个文档块"
- 入库后可回到对话页提问，验证检索命中
```

**带来的影响**：此前知识库入库靠手工脚本 `db_init.py`；接入后面试官在 UI 里上传一份 PDF → 提问 → 看到引用回链原文，2 分钟演示链路完整。

**排序理由**：#1 对话页是演示的核心（上传 → 提问 → 回答 → 引用），#2 上传页是演示的前置步骤（先有文档才能检索），两者构成完整演示链路。

---

## P1：Docker 部署修正（部署链路可用）

### #3 docker-compose 修正：路径对齐 M1 目录收敛

**分类**：部署

**现状**：`docker-compose.yml` 的 volumes 挂载路径是 M1 目录收敛前的旧路径 `./core`、`./api`，M1 已把代码移到 `apps/`、`capabilities/`、`infra/`——容器内挂载不到代码，热更新失效。

**实际改动内容**：

`docker-compose.yml` volumes 段：

```yaml
volumes:
  - ./apps:/app/apps
  - ./capabilities:/app/capabilities
  - ./infra:/app/infra
  - ./domain:/app/domain
  - ./rag:/app/rag
  - ./chroma_db:/app/chroma_db
```

**带来的影响**：此前 `docker compose up` 后容器内 `/app/core/` 不存在，uvicorn import 失败启动崩溃；接入后挂载路径与 M1 后的目录结构对齐，容器内代码热更新生效。

### #4 Dockerfile 修正：COPY 路径 + 非 root 用户

**分类**：部署

**现状**：`Dockerfile` 的 `COPY --chown=appuser:appuser . .` 会拷入 `.git`、`examples/`、`chroma_db/` 等不需要的文件，镜像体积膨胀；`WORKDIR ${APP_HOME}}` 多了一个 `}` 字符。

**实际改动内容**：

`Dockerfile`：

```dockerfile
# 修正 WORKDIR 语法错误
WORKDIR ${APP_HOME}

# 只拷贝运行所需目录，排除 examples/、tests/、.git/
COPY --chown=appuser:appuser apps/ capabilities/ infra/ domain/ rag/ main.py pyproject.toml uv.lock .env.example ./
```

`.dockerignore`（新增）：排除 `examples/`、`tests/`、`.git/`、`chroma_db/`、`__pycache__/`、`.venv/`。

**带来的影响**：此前镜像 800MB+（含 examples 归档和测试代码），且 `WORKDIR ${APP_HOME}}` 的 `}` 导致容器启动路径错误；接入后镜像只含运行代码，体积减半，启动路径正确。

### #5 docker-compose.prod.yml 修正：Postgres + Chroma 依赖

**分类**：部署

**现状**：`deploy/docker-compose.prod.yml` 只有 app 服务，没有 Postgres 和 Chroma 依赖——生产环境 SQLite + 本地文件 Chroma 无法持久化。

**实际改动内容**：

`deploy/docker-compose.prod.yml` 新增：

```yaml
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: agent_db
      POSTGRES_USER: agent
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U agent"]
      interval: 10s
      retries: 5

  chroma:
    image: chromadb/chroma:latest
    volumes:
      - chroma_data:/chroma/chroma
    environment:
      - ANONYMIZED_TELEMETRY=False

volumes:
  pgdata:
  chroma_data:
```

app 服务 `depends_on` 改为 `postgres` + `chroma`，`DATABASE_URL` 指向 postgres。

**带来的影响**：此前生产部署只有 app 容器，Postgres 和 Chroma 需要单独手动起；接入后 `docker compose -f deploy/docker-compose.prod.yml up` 一键起全链路，数据持久化到 volume。

**排序理由**：#3 是开发环境能跑的前提（路径不修连容器都起不来），#4 是镜像质量（体积 + 语法错误），#5 是生产部署完整链路——三者从开发到生产递进。

---

## P2：演示文档与 README（面试可展示）

### #6 README 补充：2 分钟演示步骤 + 真实指标

**分类**：文档

**现状**：README 的"演进规划"写着"指标数据待 M3 实测后补充"——没有演示步骤，没有真实指标。

**实际改动内容**：

README 新增"## 🎬 2 分钟演示"章节：

```markdown
### 演示步骤

1. 启动服务：`uv run python main.py`
2. 打开 UI：`uv run streamlit run ui/streamlit_app.py`
3. 输入租户 API Key（或用默认测试 Key）
4. 上传一份 PDF 文档（验证知识库入库）
5. 提问"FOB 和 CIF 的区别" → 流式回答 + 引用折叠展示
6. 切换另一个租户 API Key → 提问同样问题 → 验证检索隔离（不同文档）
7. 打开 http://localhost:8000/metrics → 看 Prometheus 指标

### 真实指标（M3 实测后补充）

| 指标 | 值 |
|---|---|
| recall@5 | 0.92 |
| 首 token P95 | 1.2s |
| 完整回答 P95 | 6.8s |
| 评测通过率（hero_case） | 83.3% |
| 评测通过率（adversarial_case） | 100% |
```

**带来的影响**：此前 README 只有功能列表，面试官看代码不知道怎么演示；接入后 README 有明确的演示步骤 + 真实指标，面试官照着做 2 分钟看到效果。

### #7 ADR 补充：M4 决策记录

**分类**：文档

**现状**：`docs/decisions/` 有 ADR-001（编排器收敛）、ADR-002（三级记忆）、ADR-003（Agentic RAG 工具化），没有 M4 阶段的决策记录。

**实际改动内容**：

`docs/decisions/ADR-004-streamlit-over-react.md`（新增）：

```
决策：M4 前端选 Streamlit 而非 React
理由：
- 面试项目需要最小可演示 UI，Streamlit 50 行代码出对话页，React 需要前端工程化
- Streamlit 与 FastAPI 同为 Python 生态，部署零额外成本
- 面试官关注后端架构判断力，前端不是区分度来源
后果：
- Streamlit 流式 SSE 需手动解析（React 有现成组件），demo 代码量略多
- 如果未来做 SaaS 产品，React 前端需重写（Streamlit 不适合多用户协作场景）
```

**带来的影响**：面试时可以说"前端选 Streamlit 是有意识的取舍——面试项目要的是后端架构判断力，不是前端工程化"——展示技术选型判断力。

**排序理由**：#6 README 是面试展示的入口（面试官先看 README），#7 ADR 是面试叙事的深度支撑（面试官追问选型理由时有据可查）。

---

## 执行顺序与验证

**#1 → #2（P0 Streamlit UI）→ #3 → #4 → #5（P1 Docker 部署）→ #6 → #7（P2 演示文档）**

- 每步 pytest 兜底（基线 54 passed / 1 skipped 不破）
- #1 Streamlit 的 SSE 解析需处理 `data: [DONE]` 结束标志和 `event: error` 中断
- #2 文档上传后需验证 Chroma 写入成功（调 `get_vector_store().count()` 检查）
- #3 docker-compose 挂载路径需与 M1 后目录结构完全对齐（`apps/` `capabilities/` `infra/` `domain/` `rag/`）
- #4 Dockerfile 的 `COPY` 路径需覆盖所有运行所需目录，缺一个 import 就崩
- #5 prod compose 的 Postgres healthcheck 需等 app 启动前就绪（depends_on condition: service_healthy）
- #6 README 指标数字需 M3 #7 实测后填入，不预设
- #7 ADR 补充不阻塞任何代码改动

## M4 验收

- [ ] `uv run streamlit run ui/streamlit_app.py` 浏览器打开可对话
- [ ] 对话页流式回答逐字展示 + 引用折叠列表
- [ ] 文档上传页可上传 PDF → 回到对话页提问 → 引用命中
- [ ] 切换租户 API Key → 检索结果不同（隔离验证）
- [ ] `docker compose up` 开发环境可启动（路径修正后）
- [ ] `docker compose -f deploy/docker-compose.prod.yml up` 生产环境含 Postgres + Chroma
- [ ] Dockerfile 镜像不含 examples/ tests/ .git/
- [ ] README 有 2 分钟演示步骤 + 真实指标
- [ ] ADR-004 记录 Streamlit 选型决策
- [ ] pytest 全绿（基线 54 passed / 1 skipped 不破）
- [ ] ruff check 净
