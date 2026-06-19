# 基础设施与中间件设计

这份文档回答：项目上线前到底需要哪些中间件，Docker/K8s 要学到什么程度，以及并发和队列在这个项目里解决什么问题。

## 1. 推荐生产化组件

第一版推荐：

```text
Frontend: React build + Nginx/Caddy
Backend: FastAPI + Uvicorn/Gunicorn
Database: PostgreSQL
Cache/Broker: Redis
Worker: RQ/Celery/Arq
Object Storage: local volume first, later MinIO/S3/OSS/COS
Reverse Proxy: Nginx or Caddy
Tracing: LangSmith
Deployment: Docker Compose
```

暂不推荐第一版直接上：

```text
Kubernetes
Service Mesh
Kafka
Elasticsearch
Distributed tracing stack
Multi-region deployment
```

## 2. 每个中间件解决什么问题

### PostgreSQL

解决：

- 用户、项目、文档、分析任务、报告的持久化。
- 多用户数据隔离。
- 事务一致性。
- 结构化查询。

为什么不是只用 JSONL：

- JSONL 适合 MVP 和调试，不适合多用户权限、复杂查询和事务。
- 用户删除项目、查询历史任务、分页报告列表，这些都更适合数据库。

### Redis

解决：

- 缓存汽车之家查询结果。
- 登录/限流状态。
- 后台任务 broker。
- 短期幂等 key。

不要滥用：

- Redis 不是主数据库。
- 重要业务数据不能只放 Redis。
- Redis 重启后数据可能丢失，除非配置持久化。

### Worker 队列

解决：

- 文件解析慢。
- PDF/Word/Excel 处理慢。
- embedding 费用高且耗时。
- LLM 报告生成慢。
- 失败任务需要重试。

典型流程：

```text
POST /uploads
  -> 保存原始文件
  -> 创建 task
  -> 返回 task_id

Worker
  -> 解析文件
  -> 清洗文本
  -> 分块
  -> embedding/index
  -> 更新 task 状态
```

为什么不能都放 HTTP 请求里：

- 浏览器和网关有超时。
- 用户会重复点击。
- 服务重启会丢任务状态。
- 慢任务会占满 API worker。

### Nginx / Caddy

解决：

- HTTPS。
- 静态前端托管。
- 反向代理 `/api` 到 FastAPI。
- 只暴露 80/443，不直接暴露 8000、2024、PostgreSQL、Redis。
- 上传大小限制。

Caddy 优点：

- 自动 HTTPS，配置更简单。

Nginx 优点：

- 工业界更常见，资料多，面试更常问。

### Object Storage

解决：

- 原始上传文件不能长期只放容器内部。
- PDF 报告、导出文件需要可持久化。
- 多实例部署时本地磁盘不共享。

MVP 可以先用本机 volume：

```text
data/uploads
data/reports
```

后续再换：

```text
MinIO / 阿里云 OSS / 腾讯云 COS / AWS S3
```

## 3. 并发要考虑什么

### FastAPI 并发

FastAPI 基于 ASGI，适合处理 I/O 密集任务，比如：

- 调数据库。
- 调 LLM API。
- 调外部搜索。
- 读写对象存储。

但 CPU 密集任务不适合直接放 API 进程里，比如：

- 大 PDF 解析。
- OCR。
- 大量 embedding。
- 大文件转换。

这些应该进 worker。

### Uvicorn worker 数

开发环境：

```text
uvicorn api.app:app --app-dir src --host 127.0.0.1 --port 8000
```

生产环境可以考虑：

```text
gunicorn api.app:app -k uvicorn.workers.UvicornWorker -w 2
```

不要盲目开很多 worker：

- 每个 worker 都会占内存。
- LLM/API key 限流不是 worker 越多越好。
- 数据库连接池要配合 worker 数量。

### 典型并发风险

- 多用户同时上传大文件，磁盘和 CPU 被打满。
- 同一用户重复点击“生成报告”，产生重复扣费。
- 多个 worker 同时处理同一任务，导致重复写入。
- LLM API 返回慢，API 请求堆积。
- Redis/PostgreSQL 连接数耗尽。

解决方式：

- 上传大小限制。
- 用户级 rate limit。
- task_id 幂等。
- 数据库唯一约束。
- worker concurrency 限制。
- 超时和重试策略。

## 4. Docker 学习路线

需要掌握：

- 镜像 image。
- 容器 container。
- Dockerfile。
- volume。
- network。
- environment variables。
- healthcheck。
- docker compose。

本项目第一版 Compose 应包含：

```text
services:
  frontend
  backend
  worker
  postgres
  redis
  reverse-proxy
```

面试重点：

- Docker 解决环境一致性问题。
- volume 解决数据持久化问题。
- network 解决容器间通信问题。
- compose 解决多服务本地编排问题。

## 5. K8s 学习路线

K8s 等项目有稳定 Docker Compose 之后再学。

需要掌握：

- Pod：最小运行单元。
- Deployment：声明副本和滚动更新。
- Service：给 Pod 提供稳定访问入口。
- Ingress：HTTP/HTTPS 入口。
- ConfigMap：非敏感配置。
- Secret：敏感配置。
- PersistentVolume：持久化存储。
- HPA：自动扩缩容。

本项目迁移到 K8s 时的映射：

```text
backend -> Deployment + Service
worker -> Deployment
frontend -> Nginx Deployment or static hosting
postgres -> managed database preferred
redis -> managed redis preferred
ingress -> domain + HTTPS
secrets -> LLM API keys / DB password
```

不要在一开始自建 K8s 数据库，除非你明确要学习运维。真实上线更推荐托管 PostgreSQL 和托管 Redis。

## 6. 中间件清单

### API 中间件

- CORS：允许前端域名访问后端。
- Auth：解析用户身份。
- Request ID：每个请求一个追踪 ID。
- Error Handler：统一错误格式。
- Rate Limit：防刷接口和防 LLM 成本失控。
- Logging：记录请求路径、耗时、用户、项目、run_id。

### 业务中间件/服务

- PostgreSQL：业务数据。
- Redis：缓存、限流、队列 broker。
- Worker：异步任务。
- Object Storage：上传文件和报告文件。
- LangSmith：Agent trace。

## 7. 建议落地顺序

```text
1. PostgreSQL + SQLAlchemy + Alembic
2. User/Auth MVP
3. Project-level data isolation
4. documents/chunks 入库
5. Redis + worker
6. Upload task async
7. Report generation task async
8. Docker Compose
9. Nginx/Caddy + HTTPS
10. Observability and rate limit
11. K8s learning/demo manifests
```

## 8. 面试会怎么问

- Docker 和虚拟机有什么区别？
- Dockerfile 里 `COPY`、`RUN`、`CMD`、`ENTRYPOINT` 区别是什么？
- docker compose 的 network 是怎么让服务互相访问的？
- Redis 在你的项目里到底做缓存还是队列？
- 为什么文件解析要异步？
- FastAPI 的 async 能不能解决 CPU 密集任务？
- 什么是反向代理？Nginx 为什么放在 FastAPI 前面？
- K8s 的 Deployment、Service、Ingress 分别解决什么问题？
- 为什么生产环境不应该直接暴露数据库端口？
