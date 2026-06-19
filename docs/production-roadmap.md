# 生产化路线图

这份文档用于把当前竞品分析 demo 推进到可上线、可面试讲解、可长期维护的工程项目。核心原则是：先做稳定闭环，再加中间件；先做可解释的架构，再追求复杂度。

## 1. 当前项目状态

当前已经具备：

- React 前端工作台，包含资料舱、Agent 工作流、竞品矩阵、洞察看板、报告中心。
- FastAPI API 门面，提供项目、竞品、工作流、上传、知识库 chunks、数据源、分析接口。
- 文件上传解析 pipeline，支持 txt、md、csv、pdf、docx、xlsx。
- 本地 JSONL 知识库，上传文件会落到 `data/uploads` 和 `data/knowledge_base`。
- 轻量 lexical retrieval，`/api/knowledge/search` 可以返回 RAG evidence。
- `analyze` 接口可以返回 `evidence` 字段，为后续 evidence-based generation 铺路。

当前还不具备：

- 用户注册、登录、权限隔离。
- 持久化业务数据库。
- 后台任务队列。
- 真正的 embedding/vector store。
- 文件对象存储。
- 报告导出后端。
- Docker Compose 一键部署。
- 生产环境日志、限流、监控和告警。

## 2. 路线优先级

### P0：上线最小闭环

目标：能让真实用户登录、上传资料、检索证据、生成分析。

- 用户系统 MVP。
- PostgreSQL 业务库。
- 项目级数据隔离。
- 文档、chunk、analysis run 入库。
- API 鉴权中间件。
- 基础错误处理和请求日志。

### P1：异步任务和可靠性

目标：文件解析、embedding、报告生成不阻塞 HTTP 请求。

- Redis。
- Worker。
- 任务表和任务状态。
- 上传后返回 task_id。
- 任务重试、失败原因、幂等处理。

### P2：RAG 能力升级

目标：从关键词检索升级到 Hybrid RAG。

- Embedding 模型接入。
- FAISS/Chroma 或 pgvector。
- 关键词检索 + 向量检索融合。
- rerank。
- evidence 注入 prompt。
- 引用来源输出。

### P3：可部署和可运维

目标：一台云服务器可以稳定跑起来。

- Dockerfile。
- docker-compose。
- Nginx/Caddy 反向代理。
- HTTPS。
- 环境变量模板。
- 健康检查。
- 日志持久化。

### P4：团队化和云原生

目标：当项目开始多人协作或流量增长时再做。

- CI/CD。
- 对象存储 MinIO/S3/OSS/COS。
- Prometheus/Grafana。
- K8s Deployment/Service/Ingress。
- Secret/ConfigMap。
- 水平扩容。

## 3. 不要过早做的事

- 不要一开始上 K8s。当前项目单机 Docker Compose 足够，K8s 会显著增加学习和排障成本。
- 不要一开始做复杂 RBAC。先做 owner/member/viewer 三档。
- 不要一开始接太多数据源采集器。先把上传资料 + 汽车之家 + Tavily + 本地检索闭环做稳。
- 不要把所有任务都塞进 HTTP 请求。超过 3-5 秒的任务应进入队列。
- 不要把 API key 写进前端或仓库。所有密钥只放后端环境变量。

## 4. 目标架构

```text
Browser
  |
  | HTTPS
  v
Nginx / Caddy
  |
  +--> React static assets
  |
  +--> FastAPI API
         |
         +--> PostgreSQL: users/projects/documents/chunks/runs/reports
         +--> Redis: cache/rate limit/task broker
         +--> Worker: parsing/embedding/report generation
         +--> Object Storage: uploaded files/generated reports
         +--> LLM Provider: analysis generation
         +--> LangSmith: tracing and debugging
```

## 5. 面试讲法

可以这样回答：

> 这个项目最初是一个 LangGraph 汽车竞品分析 demo。我做生产化时没有一上来堆 K8s，而是先把系统拆成 API 门面、用户系统、知识库、检索层、异步任务和部署层。文件上传、解析、检索、分析生成这些重任务会进入 worker；业务数据放 PostgreSQL；缓存、限流和队列使用 Redis；部署先用 Docker Compose，后续流量增长再迁移到 K8s。

面试官追问时，要强调：

- K8s 是扩容和治理工具，不是 MVP 的必需品。
- 队列解决的是慢任务和失败重试，不是为了显得高级。
- 中间件要围绕明确问题引入，比如认证、限流、日志、CORS、异常处理。
- RAG 项目必须做 evidence、权限隔离和审计，不然上线风险很高。
