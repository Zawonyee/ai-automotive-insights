# AI Automotive Insights

面向汽车行业的 AI 竞品分析系统。项目把资料上传、文档解析、向量检索、Agent 工作流、结构化报告、可视化看板和 RAG 评测串成一个完整产品闭环，适合用于 AI 项目赛、面试作品集和企业内部竞品分析 Demo。

## 项目能力

- 资料上传：支持 PDF、Word、Excel、纯文本和网页资料入口，后端会解析、清洗、分块、向量化并写入知识库。
- RAG 问答：支持基于项目知识库的检索增强回答，并在答案中附带证据引用。
- 竞品分析：围绕价格、功能、目标用户、差异化卖点、痛点和风险输出结构化分析结果。
- 报告生成：支持生成面向业务汇报的 Markdown 竞品分析报告。
- 可视化看板：前端展示上传队列、竞品对比、能力雷达、RAG 评测和系统状态。
- 评测体系：内置 Golden Set、检索评测、答案评测、可选 LLM-as-judge，便于量化 RAG 质量。
- 工程底座：包含用户系统、Redis 队列、Chroma 向量库、Docker Compose、CI 检查链路。

## 架构概览

```mermaid
flowchart LR
    U["用户/面试官"] --> F["React + Vite 前端"]
    F --> A["FastAPI API"]
    A --> Auth["用户认证/JWT"]
    A --> DB["SQLite/SQLAlchemy"]
    A --> Q["Redis 任务队列"]
    Q --> W["Worker 文档处理"]
    W --> P["解析/清洗/分块"]
    P --> V["Chroma 向量库"]
    A --> R["RAG 检索与重排"]
    R --> L["LLM/Agent 工作流"]
    L --> S["结构化报告/可视化数据"]
    A --> E["RAG Evaluation"]
```

后端仍保留原有 LangGraph 汽车分析工作流，新增的产品 API 位于 `src/api`，用于承载用户系统、资料库、RAG、评测和前端应用。

## Docker 一键启动

前置条件：安装 Docker Desktop，并确保 Docker Engine 正在运行。

```powershell
copy .env.example .env
docker compose up --build -d
docker compose --profile seed run --rm seed
```

启动后访问：

- 前端：http://127.0.0.1:5173
- API 文档：http://127.0.0.1:8000/docs
- 健康检查：http://127.0.0.1:8000/api/health

Demo 账号：

```text
邮箱：demo@example.com
密码：DemoPass123!
```

如果 Docker Hub 拉取基础镜像很慢，可以在 `.env` 里把 `PYTHON_IMAGE`、`NODE_IMAGE`、`NGINX_IMAGE` 改成公司内网或云厂商镜像源。默认值仍然使用官方镜像，保证 CI 和海外服务器环境最少惊喜。

如果部署到服务器域名，把 `.env` 里的 `VITE_API_BASE_URL` 改成后端公网地址，例如 `https://api.example.com`。Vite 会在构建前端镜像时把这个地址写入静态资源。

默认 Docker 服务：

- `frontend`：Nginx 托管的前端静态站点。
- `api`：FastAPI 后端服务。
- `worker`：异步处理上传资料和知识库入库。
- `redis`：任务队列中间件。
- `seed`：一次性初始化 Demo 用户、项目和知识库资料。

## 本地开发

后端：

```powershell
copy .env.example .env
uv sync --all-groups
uv run python scripts/seed_demo.py
uv run uvicorn api.app:app --app-dir src --reload --port 8000
```

Worker 另开一个终端：

```powershell
docker compose up -d redis
uv run python -m api.worker
```

前端：

```powershell
cd frontend
npm ci
npm run dev
```

## RAG 与 Chroma 配置

`.env.example` 默认使用 Chroma：

```env
VECTOR_STORE_PROVIDER=chroma
EMBEDDING_PROVIDER=hashing
CHROMA_PERSIST_DIR=data/chroma
```

这里的 `hashing` embedding 是本地可复现的低成本方案，适合 Demo、CI 和教学。正式比赛或线上展示可以切到 OpenAI-compatible embedding：

```env
EMBEDDING_PROVIDER=openai
OPENAI_API_KEY=your_key
OPENAI_BASE_URL=
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
```

如果通过 Docker Compose 传入 OpenAI-compatible key，请使用项目专用变量，避免宿主机全局 `OPENAI_API_KEY` 被 Compose 误注入到配置输出：

```env
AI_INSIGHTS_OPENAI_API_KEY=your_key
AI_INSIGHTS_OPENAI_BASE_URL=
AI_INSIGHTS_OPENAI_EMBEDDING_MODEL=text-embedding-3-small
```

面试讲法：Chroma 负责向量持久化和相似度检索，Redis 负责异步任务解耦，FastAPI 负责同步 API，Worker 负责耗时文档处理。这样上传大文件不会阻塞用户请求，也方便横向扩展。

## RAG 评测

运行 API 后可以执行：

```powershell
uv run python scripts/run_rag_evaluation.py --base-url http://127.0.0.1:8000 --cases evals/rag/automotive_competitor_cases.jsonl
```

评测覆盖：

- 检索命中率：看正确证据是否被召回。
- MRR / Top-K：看关键证据排序是否靠前。
- 答案覆盖度：看回答是否覆盖标准答案要点。
- 引用质量：看回答是否能落到具体资料片段。
- 可选 LLM-as-judge：配置 `OPENAI_API_KEY` 后可用模型评估答案相关性和可信度。

## CI 检查

GitHub Actions 会执行：

```powershell
uv run ruff check src/api scripts tests/unit_tests migrations
uv run pytest tests/unit_tests -q
uv run python -m compileall src/api scripts migrations tests/unit_tests
cd frontend
npm ci
npm run build
docker build -t ai-automotive-insights-api .
docker build -t ai-automotive-insights-frontend ./frontend
```

这条链路验证了后端质量、单元测试、Python 编译、前端构建和 Docker 镜像构建。Live LLM、LangSmith、外部搜索等付费/外部依赖测试保留为手动触发，避免 CI 因密钥或额度不稳定而失败。

## 关键目录

- `src/api`：产品化 API、用户系统、上传、RAG、评测、队列。
- `src/react_agent`：原 LangGraph 汽车分析工作流。
- `frontend`：React + Vite 前端应用。
- `migrations`：数据库迁移脚本。
- `evals/rag`：RAG Golden Set。
- `scripts/seed_demo.py`：Demo 账号和资料初始化。
- `scripts/run_rag_evaluation.py`：RAG 评测 CLI。
- `docker-compose.yml`：本地一键启动编排。

## 上线提醒

- 不要把真实 `.env`、API Key、LangSmith Key、数据库密码提交到仓库。
- 上线前必须修改 `JWT_SECRET_KEY`。
- 如果接入真实用户，建议把 SQLite 切到云数据库或托管 PostgreSQL/MySQL。
- 如果上传量增大，建议把本地 `data` 改成对象存储，并把 Worker 独立扩容。
- 对外展示时建议只提供 Demo 账号，不要给出自己的 LangSmith 管理账号。
