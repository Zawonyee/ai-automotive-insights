# 用户系统设计

用户系统的目标不是“有登录页面”这么简单，而是让每个用户的数据、上传资料、分析任务和报告互相隔离。对 RAG 项目来说，用户系统也是数据安全系统。

## 1. MVP 功能范围

第一版只做：

- 邮箱 + 密码注册。
- 登录获取 access token。
- 获取当前用户 `/api/auth/me`。
- 退出由前端清理 token。
- 用户创建项目。
- 项目 owner/member/viewer 权限。
- 所有 documents/chunks/analysis_runs/reports 都绑定 user_id 或 project_id。

第一版不做：

- 第三方 OAuth。
- 手机验证码。
- 复杂企业组织架构。
- 付费订阅。
- 多区域登录风控。

## 2. 推荐技术选择

- 密码哈希：`argon2` 或 `bcrypt`。
- Token：短期 access token + 后续可选 refresh token。
- 后端认证：FastAPI dependency。
- 数据库：PostgreSQL。
- ORM：SQLAlchemy 2.x。
- migration：Alembic。

## 3. 核心表设计

### users

```text
id              uuid primary key
email           varchar unique not null
password_hash   varchar not null
display_name    varchar
status          varchar not null default 'active'
created_at      timestamptz not null
updated_at      timestamptz not null
```

### projects

```text
id              uuid primary key
owner_id        uuid references users(id)
name            varchar not null
description     text
created_at      timestamptz not null
updated_at      timestamptz not null
```

### project_members

```text
project_id      uuid references projects(id)
user_id         uuid references users(id)
role            varchar not null -- owner/member/viewer
created_at      timestamptz not null
primary key (project_id, user_id)
```

### documents

```text
id              uuid primary key
project_id      uuid references projects(id)
uploaded_by     uuid references users(id)
filename        varchar not null
content_type    varchar
size_bytes      bigint
storage_path    varchar not null
status          varchar not null -- uploaded/parsed/indexed/failed
created_at      timestamptz not null
```

### document_chunks

```text
id              uuid primary key
document_id     uuid references documents(id)
project_id      uuid references projects(id)
chunk_index     int not null
text            text not null
score_meta      jsonb
created_at      timestamptz not null
```

### analysis_runs

```text
id              uuid primary key
project_id      uuid references projects(id)
created_by      uuid references users(id)
query           text not null
status          varchar not null -- queued/running/completed/failed
answer          text
evidence        jsonb
trace_id        varchar
created_at      timestamptz not null
completed_at    timestamptz
```

### reports

```text
id              uuid primary key
project_id      uuid references projects(id)
created_by      uuid references users(id)
title           varchar not null
markdown        text
pdf_path        varchar
status          varchar not null
created_at      timestamptz not null
```

## 4. API 设计

```text
POST /api/auth/register
POST /api/auth/login
GET  /api/auth/me

GET  /api/projects
POST /api/projects
GET  /api/projects/{project_id}

POST /api/projects/{project_id}/uploads
GET  /api/projects/{project_id}/documents
GET  /api/projects/{project_id}/knowledge/search

POST /api/projects/{project_id}/analyze
GET  /api/projects/{project_id}/analysis-runs
GET  /api/projects/{project_id}/analysis-runs/{run_id}
```

注意：后续所有业务接口都应该带 `project_id`，否则很容易出现用户 A 查到用户 B 资料的严重安全问题。

## 5. 认证流程

```text
注册:
email/password -> 校验 -> hash password -> 写 users -> 返回用户信息

登录:
email/password -> 查 user -> verify password -> 签发 JWT -> 前端保存 token

请求业务接口:
Authorization: Bearer <token>
  -> 解析 JWT
  -> 获取 current_user
  -> 校验 project membership
  -> 执行业务逻辑
```

## 6. JWT 还是 Session

JWT 优点：

- 无状态，适合前后端分离。
- API 网关和多服务场景容易扩展。
- 不需要每次查 session store。

JWT 缺点：

- token 签发后，在过期前不容易主动失效。
- 不能放敏感信息。
- 需要处理过期、刷新、泄露风险。

Session 优点：

- 服务端可主动失效。
- 更适合传统 Web。

Session 缺点：

- 需要 Redis/数据库存 session。
- 多实例部署要共享 session store。

本项目建议第一版用短期 JWT，后续如果要做更严格的退出和风控，再加 refresh token 或 server-side session。

## 7. 中间件和依赖边界

认证不建议写成全局中间件直接拦所有接口，因为有些接口不需要登录，比如 `/api/health`、`/docs`、`/api/auth/login`。

更推荐：

```text
get_current_user()
require_project_member()
require_project_role("owner")
```

这样每个路由显式声明权限，面试时也更容易解释。

## 8. 安全坑

- 不要明文存密码，只存 hash。
- 不要自己发明加密算法。
- 不要把 JWT secret 提交到 Git。
- 不要把 token 放 URL 参数里。
- 不要在前端保存 API key。
- 登录失败不要提示“邮箱存在但密码错”，避免用户枚举。
- 上传文件必须绑定项目和用户。
- 查询 chunks 时必须带 project_id 过滤。

## 9. 面试会怎么问

- 密码为什么要 hash，hash 和加密有什么区别？
- bcrypt/argon2 为什么比普通 SHA256 更适合密码？
- JWT 的组成是什么？header/payload/signature 分别做什么？
- JWT 为什么不能放敏感信息？
- RBAC 是什么？和 ABAC 有什么区别？
- FastAPI dependency 和 middleware 的区别是什么？
- 如何防止用户 A 访问用户 B 的文件？
- refresh token 为什么通常比 access token 有更长有效期？

## 10. 本次落地：前后端认证闭环 MVP

本轮已经把“后端有认证接口”接成了“前端能注册、登录、保存 token、带 token 调 `/api/auth/me`”的闭环。

### 已落地代码

- 后端：`POST /api/auth/register`、`POST /api/auth/login`、`GET /api/auth/me`。
- 数据库：`users`、`projects` 表，注册时自动创建默认项目。
- 密码：`passlib[bcrypt]` 哈希存储，绝不保存明文密码。
- Token：`python-jose` 签发 JWT，前端以 `Authorization: Bearer <token>` 携带。
- 前端：`frontend/src/api.js` 统一注入 token，`frontend/src/App.jsx` 增加登录/注册弹窗和退出登录。

### 为什么先用 localStorage

这是 MVP 取舍，不是最终上线最优解。`localStorage` 实现简单，方便面试现场演示和本地开发，但它容易受到 XSS 影响。真正上线后更推荐：

- 短期 access token。
- refresh token 放 httpOnly Cookie。
- 后端支持 token 轮换和退出失效。
- 前端严格做 XSS 防护，避免第三方脚本读取 token。

### 依赖版本坑

`passlib 1.7.4` 与较新的 `bcrypt 4.1+`/`5.x` 存在兼容噪声甚至行为变化。本项目把 bcrypt 收窄为：

```text
bcrypt>=4.0.1,<4.1
```

这类问题面试时可以这样讲：

> 认证依赖不能只追最新版。密码哈希链路属于安全关键路径，我会用测试和冒烟验证锁定兼容版本，避免上线日志噪声和潜在行为变更。

### 下一步升级

- 让上传、检索、分析接口都必须绑定 `current_user` 和 `project_id`。
- 把 JSONL 知识库升级为数据库文档表 + 向量索引表。
- 增加 refresh token、退出失效、密码重置。
- 增加限流，防止登录接口被爆破。
- 增加审计日志，记录谁在什么时候访问了哪个项目。

## 11. 本次落地：项目级 RAG 数据隔离

本轮把上传、知识库调试、知识库检索和分析接口都接入了项目级隔离：

- `POST /api/uploads` 必须登录，上传文件写入当前用户项目目录。
- `GET /api/knowledge/chunks` 必须登录，只返回当前用户项目的 chunks。
- `GET /api/knowledge/search` 必须登录，只在当前用户项目内召回 evidence。
- `POST /api/analyze` 必须登录，分析时只注入当前用户项目的 evidence。
- `GET /api/projects/current` 未登录时返回 demo 项目，登录后返回当前用户默认项目。

核心原则是：RAG 权限必须在召回阶段过滤，不能等 LLM 生成后再过滤。如果模型已经看到了用户无权访问的 chunk，即使最终答案不展示原文，也已经发生了数据泄露。

### 这一步为什么重要

多用户系统最危险的 bug 不是页面报错，而是“用户 A 能看见用户 B 的资料”。竞品分析项目包含公司内部报告、产品规划、营销策略、价格表，这些都属于高敏感数据。上线前必须保证：

- 每条文档 chunk 都带 `project_id`。
- 每次查询都带当前登录用户。
- 后端用 `owner_id + project_id` 校验归属。
- 检索器只读取当前项目的数据目录或索引分区。

### 当前 MVP 和生产版区别

当前为了保持实现简单，使用目录隔离：

```text
data/uploads/<project_id>/
data/knowledge_base/<project_id>/
```

生产版更推荐：

- PostgreSQL 存 `documents`、`chunks`、`analysis_runs`。
- 向量库记录 `project_id` metadata。
- 查询向量库时强制加 metadata filter。
- 对象存储路径也按 `tenant/project/document` 分区。
- 所有访问写审计日志。

### 面试会怎么问

- 多租户系统如何防止越权访问？
- 为什么 RAG 要在 retrieval 阶段做权限过滤？
- 如果使用向量数据库，怎么保证只召回当前项目的数据？
- 前端传来的 `project_id` 为什么不能直接相信？
- 目录隔离和数据库行级权限各有什么优缺点？

## 12. 本次落地：documents/chunks 数据库化与 Alembic

本轮把知识库从“只写 JSONL 文件”升级为“双写 JSONL + 数据库主读”：

- `knowledge_documents`：保存上传文件的项目归属、文件名、解析器、原始路径、大小、分块数。
- `knowledge_chunks`：保存每个 chunk 的文本、顺序、所属文档、所属项目。
- 检索接口优先读取数据库，JSONL 保留为兼容旧数据的 fallback。
- 新增 Alembic 配置和 `20260618_0001` 初始迁移，记录 users/projects/documents/chunks 表结构。

### 为什么不能一直用 JSONL

JSONL 适合 MVP，因为它简单、直观、方便调试。但一旦上线，多用户项目会遇到几个问题：

- 权限过滤难：只能靠目录分区，缺少数据库级查询约束。
- 分页和筛选难：按文件时间扫目录不适合大量数据。
- 删除难：删除一个项目时要手动清理多个文件和索引。
- 审计难：很难回答“谁上传了什么、什么时候被检索过”。
- 迁移难：字段变更没有版本记录。

数据库化以后，后续可以自然演进到：

- `documents` 表记录上传和解析状态。
- `chunks` 表记录文本分块。
- `embeddings` 或向量库 metadata 记录 `project_id`、`document_id`。
- `analysis_runs` 表记录每次分析任务。
- `audit_logs` 表记录用户访问行为。

### Alembic 的底层意义

`Base.metadata.create_all()` 只能“没有表时创建表”，不擅长表达 schema 变更，比如加字段、改索引、数据回填。Alembic migration 的价值是把数据库结构变更变成代码：

```text
代码版本 A -> migration 001 -> 数据库结构 A
代码版本 B -> migration 002 -> 数据库结构 B
```

面试可以这样讲：

> 本地 MVP 可以用 create_all 降低启动门槛，但上线部署要使用 Alembic 管理 schema。这样 CI/CD 或服务器部署时可以显式执行 `alembic upgrade head`，避免多人环境出现表结构不一致。

### 常见坑

- 只改 ORM model，不写 migration，线上表结构不会自动变。
- migration 里忘记建索引，后续按 `project_id` 查询会越来越慢。
- 向量库只存 embedding，不存 `project_id` metadata，会导致权限过滤失效。
- 删除项目时只删数据库，不删对象存储和向量索引，会产生脏数据。
- 在请求中直接相信前端传来的 `project_id`，而不是用 `owner_id + project_id` 校验。

## 13. 本次落地：Redis 异步摄取队列

本轮新增了 Redis-backed ingestion queue：

- `POST /api/uploads/async`：保存上传文件，创建 `ingestion_jobs` 和 `ingestion_job_files`，把 `job_id` 推入 Redis。
- `GET /api/ingestion-jobs/{job_id}`：查询当前用户项目内的任务状态。
- `python -m api.worker`：后台 worker 从 Redis 队列取 job，解析文件、写入 documents/chunks。
- `docker-compose.yml`：提供 Redis 容器化依赖；本机也可以用已有 Redis 服务。

### 本地启动方式

如果 Docker Desktop 已启动：

```bash
docker compose up -d redis
```

如果用当前 Windows 本机已有 Redis：

```powershell
Start-Process -FilePath "G:\Redis\redis-server.exe" -WorkingDirectory "G:\Redis" -WindowStyle Hidden
```

启动 worker：

```bash
python -m api.worker
```

只处理一个任务并退出，适合测试：

```bash
python -m api.worker --once
```

### 为什么要异步队列

上传 PDF/Word/Excel 后同步解析会阻塞 HTTP 请求。如果文件大、解析慢、LLM 或 embedding 调用慢，用户会一直等，甚至触发网关超时。异步队列把流程拆成：

```text
HTTP 上传 -> 保存原始文件 -> 创建 job -> Redis 入队 -> worker 解析 -> DB 更新状态 -> 前端轮询 job
```

这样 API 进程负责轻量请求，worker 进程负责重任务，系统更稳定，也更容易横向扩容。

### 这一步的工程坑

- worker 不能复用 FastAPI 请求里的 DB session；请求结束后 session 会关闭。
- Redis 只适合存队列信号，job 的事实状态要落数据库，否则 Redis 重启会丢可追踪状态。
- 入队成功不等于处理成功，前端必须查 job 状态。
- worker 失败要写 `failed + error_message`，否则用户只会看到任务永远卡住。
- 真正生产要加重试、死信队列、幂等处理和任务超时。

### 面试会怎么问

- 为什么大文件上传后不直接同步解析？
- Redis list、RabbitMQ、Kafka、Celery 分别适合什么场景？
- worker 为什么不能用请求里的数据库连接？
- 如何避免用户重复点击导致重复解析？
- 如果 worker 执行到一半崩溃，任务状态怎么恢复？

## 14. 本次落地：前端异步上传状态

本轮把前端资料上传从“只弹 toast”升级为可见任务状态：

- 前端默认调用 `POST /api/uploads/async`。
- 上传成功后保存 `job_id`。
- 轮询 `GET /api/ingestion-jobs/{job_id}`。
- 首页和资料舱都展示 queued/running/completed/failed 状态。
- 未登录上传会先弹出登录面板，避免资料进入匿名项目。

### 为什么先用轮询

轮询的优点是简单、稳定、容易部署，不需要额外连接层。资料解析任务通常不是毫秒级实时交互，1 到 3 秒轮询一次足够。等以后任务量大、状态更新频繁时，再升级：

- SSE：服务端单向推送任务状态，适合进度流。
- WebSocket：双向实时通信，适合协同编辑或实时对话。
- 消息通知表：适合离线通知和历史记录。

### 面试会怎么问

- 前端如何展示异步任务进度？
- 轮询、SSE、WebSocket 怎么选？
- 为什么上传后不能马上假装“解析完成”？
- 用户刷新页面后，如何恢复正在运行的 job 状态？

## 15. 本次落地：刷新后恢复任务历史

本轮把异步上传状态从“当前页面内存状态”升级为“可恢复任务历史”：

- 新增 `GET /api/ingestion-jobs`，按当前用户项目返回最近 job。
- job schema 返回 `filenames`，前端刷新后仍能显示文件名。
- 前端登录后自动加载最近 10 个任务。
- 对 queued/running 任务继续轮询，completed/failed 任务只展示结果。
- 退出登录时清空本地 job state 和轮询集合。

### 为什么要做这个

异步任务天然跨越多个时间点：用户上传后可能刷新页面、切换路由、关闭浏览器再回来。如果任务状态只存在 React state，刷新就丢；如果只存在 Redis，队列消费后也不适合做历史查询。因此：

```text
Redis = 待执行信号
Database = 可恢复事实记录
Frontend state = 当前页面展示缓存
```

这个分层是工程项目和 demo 的明显区别。

### 下一步可以怎么升级

- 增加 job detail 页面，展示每个文件的解析状态。
- 增加“重新执行失败任务”按钮。
- 增加自动清理历史 job 的后台任务。
- 用 SSE 替代轮询，减少重复请求。

## 16. 本次落地：文件级任务明细与失败重试

本轮把异步摄取从“job 级状态”升级为“job + file 级状态”：

- `IngestionJobPublic.file_details` 返回每个文件的 `queued/running/parsed/failed` 状态。
- worker 解析文件前会把单文件标记为 `running`，成功后标记为 `parsed`。
- 如果某个文件解析失败，只把该文件标记为 `failed`，并保存 `error_message`。
- `POST /api/ingestion-jobs/{job_id}/retry-failed` 只重置失败文件，不重复解析已成功文件。
- 前端资料舱展示每个文件的明细状态，并在 job 失败时提供“重试失败文件”按钮。

### 为什么要做到文件级

批量上传时，一个 job 里可能有 5 个文件。真实生产里经常出现“4 个成功，1 个 PDF 损坏”的情况。如果只记录 job failed，用户不知道哪个文件坏了；如果重试整个 job，又会重复写入已成功文件的 chunks，导致 RAG 检索里出现重复证据。文件级状态可以把失败范围收窄到最小。

### 状态机设计

```text
job queued
  -> worker pickup
  -> job running
  -> file queued/running/parsed
  -> all parsed: job completed
  -> any failed: job failed + failed file error_message
  -> retry failed: failed file queued, parsed file untouched
```

这里的核心原则是幂等性：同一个重试操作不应该让已经成功的数据重复入库。当前实现通过跳过 `parsed` 文件做到基础幂等，后续还可以在 `knowledge_documents` 上增加 `(project_id, source_hash)` 去重约束。

### 面试会怎么问

- 为什么不直接重试整个 job？
- worker 处理中途崩溃，怎么恢复 `running` 状态的文件？
- 如何避免用户连续点击重试导致重复入队？
- Redis 入队成功但 worker 没消费，前端怎么判断？
- 为什么 job 状态存数据库，而不是只存在 Redis？

## 17. 本次落地：并发点击保护与 Worker 崩溃恢复

本轮继续补齐异步任务的可靠性：

- 前端用 `retryingJobIds` 禁用正在重试的按钮，避免用户连续点击造成重复请求。
- 同时用 `retryingJobsRef` 做同步锁，挡住同一帧内的快速双击。
- 后端新增 `mark_stale_running_ingestion_jobs_failed()`，把超时停留在 `running` 的 job 标记为 `failed`。
- worker 启动时和空闲时都会扫描一次 stale job，让崩溃后的任务回到“可见、可重试”的状态。

### 为什么只靠前端禁用不够

前端禁用按钮只能改善正常浏览器交互，不能防止：

- 用户开两个页面同时点。
- 脚本直接调用 API。
- 网络抖动导致请求重放。
- 服务端在提交状态前崩溃。

所以真正的可靠性要后端兜底。当前后端通过“第一次重试后 failed 文件变 queued，第二次请求发现没有 failed 文件返回 400”实现基础幂等。后续如果要更严谨，可以在数据库里增加 job transition 乐观锁，或者使用 Redis distributed lock。

### Worker 崩溃为什么会卡住

Redis list 的 `BRPOP` 会把 job 从队列里取走。如果 worker 取出后进程崩溃：

```text
Redis 队列里没了这个 job
DB 里 job 还停在 running
前端一直看到 running
用户也无法知道该不该重试
```

本轮的恢复策略是：新 worker 启动或空闲时扫描长时间 running 的 job，把它们标记为 failed。这样用户可以看到失败原因，并点击重试失败文件。

### 生产级还可以怎么进化

- 给 job 增加 `heartbeat_at` 字段，worker 处理长任务时定期续约。
- 使用 Redis Stream / RabbitMQ 的 ack 机制，避免 list pop 后任务丢失。
- 增加死信队列，把多次失败的任务单独归档。
- 给 retry 接口增加幂等键，避免客户端重放请求。
- 给 job 状态流转加版本号，防止并发更新覆盖。

## 18. 本次落地：任务事件日志与可观测性

本轮给异步摄取任务增加了事件流：

- 新增 `ingestion_job_events` 表，按 job 追加记录生命周期事件。
- 新增 `GET /api/ingestion-jobs/{job_id}/events`，只允许查询当前用户项目内的任务事件。
- worker 会记录 `job_started`、`file_started`、`file_parsed`、`file_failed`、`job_completed` 等事件。
- 重试会记录 `job_retried`。
- stale sweep 会记录 `file_timeout` 和 `job_timeout`。
- 前端资料舱在 job 卡片底部展示最近事件，形成轻量时间线。

### 为什么事件日志要进数据库

Redis 适合做“待处理信号”，但不适合做长期事实记录。任务事件属于审计和排障信息，需要能刷新后恢复、能按用户项目隔离、能被后续分析，所以应该落数据库。

```text
Redis queue = 下一步该处理谁
Database job = 当前任务事实状态
Database events = 任务状态为什么变成这样
Frontend timeline = 给用户看的最近过程
```

### 日志不能随便记什么

日志很容易变成隐私泄漏点。这里事件只记录文件名、事件类型、状态消息，不记录文件正文、不记录 token、不记录 API key。生产系统还应该对错误信息做脱敏，避免第三方 SDK 把请求参数原样写进异常。

### 面试会怎么问

- 你怎么定位异步任务为什么失败？
- 日志、指标、链路追踪分别解决什么问题？
- 为什么不把任务日志只放在 Redis？
- 任务事件表会不会无限增长，怎么清理？
- 错误日志里如何避免泄露用户上传内容？

## 19. 本次落地：Redis Stream 可靠队列语义

本轮把异步摄取队列从 Redis list 升级为 Redis Stream：

- `XADD` 写入 `automotive:ingestion-jobs:stream`，避免和旧 list key 冲突。
- worker 通过 consumer group 读取消息。
- worker 处理完成后显式 `XACK`。
- 如果 worker 取走消息后崩溃，消息会留在 pending list。
- 空闲 worker 会 reclaim 超时 pending 消息。
- 超过最大投递次数的消息会进入 dead-letter stream。

### 为什么 Redis list 不够

Redis list 的 `BRPOP` 是“取走即删除”。如果 worker 取到 job 后进程崩溃，Redis 里已经没有这条消息，DB 里可能还停在 `running`，系统只能靠额外扫描恢复。

Redis Stream + consumer group 则更像生产消息队列：

```text
XADD -> 消息进入 stream
XREADGROUP -> worker 收到消息，但消息进入 pending
业务处理成功/可控失败 -> XACK
worker 崩溃未 ack -> pending 保留
其他 worker reclaim -> 继续处理或 dead-letter
```

### Ack 的边界

不是所有失败都不 ack。这里按失败类型区分：

- 文件解析失败：属于业务失败，DB 已经写入 `failed` 和事件日志，所以原消息可以 ack，等待用户手动重试。
- worker 崩溃：属于消费失败，消息没有 ack，后续由 pending reclaim 恢复。
- 多次 reclaim 仍失败：进入 dead-letter queue，避免无限重试拖垮系统。

### 面试会怎么问

- Redis list 和 Redis Stream 在可靠性上有什么区别？
- 什么是 consumer group、pending list、ack？
- 为什么业务失败可以 ack，但进程崩溃不能 ack？
- 什么是死信队列，什么时候需要？
- 如果同一个 job 被重复投递，怎么保证幂等？

## 20. 本次落地：内容哈希去重与幂等摄取

本轮给知识库摄取增加了内容级幂等键：

- 上传文件后计算 `SHA-256`，作为 `source_hash`。
- `knowledge_documents` 增加 `source_hash` 字段。
- 数据库增加 `(project_id, source_hash)` 唯一约束。
- 同一个项目内重复上传同一份内容时，直接复用已有文档和 chunks。
- API 返回 `duplicate_of_document_id`，前端或调用方可以知道这次上传是复用结果。
- worker 发现重复文件时记录 `file_deduplicated` 事件，而不是假装重新解析。

### 为什么不用文件名去重

文件名不是稳定身份。同一份报告可能叫：

```text
竞品分析.pdf
竞品分析-最终版.pdf
面试演示资料.pdf
```

但内容完全一样。用文件名去重会漏掉这些重复资料；用内容哈希能更准确地识别“同一份输入”。

### 为什么要数据库唯一约束

应用层先查重只能解决大多数正常请求，但并发情况下可能出现两个 worker 同时判断“不存在”，然后一起写入。唯一约束是最后一道一致性防线：

```text
应用层查重 = 体验优化
数据库唯一约束 = 一致性兜底
```

### 面试会怎么问

- 什么是幂等性，为什么异步任务一定要考虑幂等？
- 为什么用内容哈希而不是文件名？
- SHA-256 会不会碰撞，工程上怎么评估风险？
- 应用层查重和数据库唯一约束分别解决什么问题？
- 如果两个 worker 同时处理同一份文件，如何避免重复 chunks？

## 21. 本次落地：本地向量索引抽象与检索层去重

本轮给检索层增加了一个本地 deterministic vector index：

- 新增 `src/api/vector_index.py`。
- 新增 `data/vector_index/{project_id}.json` 本地索引文件。
- 每个 chunk 会计算 `text_hash`，索引构建时按 chunk 文本去重。
- 写入新 chunks 后自动重建当前项目索引。
- 查询时融合 lexical retrieval 和 hashing-vector retrieval。
- hybrid merge 会按 `chunk_id` 去重，避免同一个 chunk 重复出现在结果里。

### 为什么不用它冒充真正 embedding

当前实现用 hashing vector，不是 BGE/OpenAI embedding，也没有真正语义理解能力。它的价值是工程抽象：

```text
DB chunks -> VectorIndexEntry -> search_project_vector_index() -> RetrievalHit
```

这条接口稳定后，后续替换成 FAISS/Chroma/Milvus/pgvector 时，只需要替换索引实现，不需要重写上传、权限、任务队列和前端。

### 真实向量库要怎么升级

- Embedding 模型：BGE-M3、text-embedding-3-small、gte 等。
- 向量库：FAISS 适合本地 demo；Chroma 适合快速原型；Milvus/pgvector 更适合服务化部署。
- Metadata 必须包含 `project_id`、`document_id`、`chunk_id`、`text_hash`。
- upsert 时用 `chunk_id` 作为主键，避免重复插入。
- 删除文档时要同步删除向量库里的对应 vectors。
- 重建索引时要能从 DB truth source 全量恢复。

### 面试会怎么问

- 你的 RAG 数据从哪里来，怎么进入向量库？
- 向量库和数据库谁是真源？
- 为什么向量库要存 metadata？
- 如果重复 embedding 进入向量库，会造成什么问题？
- FAISS、Chroma、Milvus、pgvector 怎么选？

## 22. 本次落地：向量存储 Provider 抽象与 Chroma 后端

本轮把检索层从“只能用本地 JSON 向量文件”升级为可替换的 Provider 架构：

- `EmbeddingProvider` 负责把文本变成向量。
- `VectorStore` 负责存储、重建和检索向量。
- `LocalJsonVectorStore` 作为默认本地后端，适合无外部服务的开发环境。
- `ChromaVectorStore` 作为真实向量库后端，适合竞赛演示、原型和后续部署。
- `get_vector_store()` 通过 `VECTOR_STORE_PROVIDER` 选择实现，默认仍是 `local_json`。
- Chroma 持久化目录由 `CHROMA_PERSIST_DIR` 控制，默认是 `data/chroma`。

启用 Chroma：

```env
VECTOR_STORE_PROVIDER=chroma
CHROMA_PERSIST_DIR=data/chroma
```

核心调用路径是：

```text
上传资料
-> 文档解析与分块
-> KnowledgeChunk 入库
-> rebuild_project_vector_index()
-> EmbeddingProvider 生成 embedding
-> Chroma PersistentClient 写入 collection
-> search_project_vector_index() 查询相似 chunk
-> retrieval.py 与关键词检索做 hybrid merge
```

### 为什么要先做 Provider 抽象

不要把 Chroma、FAISS、Milvus、pgvector 的 SDK 调用直接散落在业务代码里。业务真正关心的是：

```text
给定 project_id 和 query，返回一组 RetrievalHit
```

因此向量库应该被封装在 `VectorStore` 后面。这样后续要从 Chroma 切到 Milvus，或者把 hashing embedding 换成 BGE/OpenAI embedding，只需要换实现，不需要重写上传、权限、任务队列、报告生成和前端展示。

这对应 SOLID 里的依赖倒置原则：上层业务依赖抽象，不依赖具体向量库 SDK。

### Chroma 的几个工程坑

第一，Chroma collection 的 embedding 维度是固定的。同一个 collection 里第一次写入的是 16 维，后面再写入 256 维会报错。真实项目里一旦更换 embedding 模型，必须重建 collection 或做迁移。

第二，Windows 上用临时目录跑 Chroma smoke test 时，可能遇到文件句柄未释放导致目录删除失败。所以本项目把 Chroma 数据放到 `data/chroma`，并加入 `.gitignore`，避免把本地索引提交到仓库。

第三，依赖版本必须收紧。本轮 `langchain-mcp-adapters>=0.1.11` 一度解析到 `0.2.0`，但它要求更新的 `langchain-core` API，导致导入失败。最终钉到 `langchain-mcp-adapters==0.1.11`，保证和现有 LangChain 版本兼容。

### 面试会怎么问

- 为什么要抽象 `VectorStore`，而不是直接在 retrieval 里调用 Chroma？
- Chroma、FAISS、Milvus、pgvector 分别适合什么场景？
- 向量库里为什么必须存 metadata？
- 数据库和向量库谁是真源，为什么？
- embedding 模型从 256 维换到 1024 维，线上索引要怎么迁移？
- 本地 demo 为什么默认保留 `local_json`，而不是强制所有人安装 Chroma？
- 依赖版本为什么不能随便写 `>=`？

## 23. 本次落地：RAG 评测体系

本轮给知识库检索增加了一个可执行的 RAG evaluation baseline：

- 新增 `src/api/rag_evaluation.py`。
- 新增 `POST /api/evaluations/rag`。
- 新增 `RagEvaluationCase`、`RagEvaluationRequest`、`RagEvaluationResponse` 等 API schema。
- 新增 `tests/unit_tests/test_rag_evaluation.py`。
- 评测接口绑定当前登录用户项目，避免跨用户评测别人的知识库。

### 为什么先做确定性评测，而不是直接上 Ragas / DeepEval

RAG 评测通常分两层：

```text
确定性评测 = 低成本、可复现、适合 CI
LLM-as-judge = 更接近语义判断，但成本高、稳定性差、需要 prompt 和模型版本治理
```

本项目当前阶段先落地确定性评测，因为它能回答面试官最关心的工程问题：

- 有没有黄金评测集？
- 每次改 chunk、embedding、rerank 后有没有回归测试？
- 指标能不能自动跑？
- 指标是否能定位问题，而不是只给一个总分？

### 当前支持的指标

每个 case 输入：

```json
{
  "query": "新能源 SUV 竞品分析看什么",
  "expected_chunk_ids": [],
  "expected_terms": ["智能驾驶", "补能效率"]
}
```

返回指标：

- `hit_rate`：是否至少命中一个相关证据。
- `precision_at_k`：召回结果里相关证据占比。
- `recall_at_k`：黄金证据或期望术语被覆盖的比例。
- `mrr_at_k`：第一个相关证据排得越靠前，分越高。
- `context_relevance`：query token 与召回上下文 token 的重合度。
- `context_coverage`：期望证据术语在召回上下文里的覆盖率。

### 如何调用

```http
POST /api/evaluations/rag
Authorization: Bearer <token>
Content-Type: application/json
```

```json
{
  "retrieval_limit": 5,
  "min_recall_threshold": 0.8,
  "min_context_relevance": 0.2,
  "cases": [
    {
      "query": "新能源 SUV 竞品分析看什么",
      "expected_terms": ["智能驾驶", "补能效率"]
    }
  ]
}
```

### 面试里怎么讲

RAG 不是“接个向量库就完了”，完整工程链路应该是：

```text
构造黄金问题集
-> 标注 expected_chunk_ids / expected_terms
-> 跑 retrieval baseline
-> 对比 precision@k / recall@k / MRR
-> 调整 chunk / embedding / rerank / query rewrite
-> 进入 CI 防止回归
-> 再引入 LLM-as-judge 评估 faithfulness 和 answer relevance
```

### 面试会怎么问

- RAG 怎么评测？只看最后答案对不对够不够？
- precision@k、recall@k、MRR 分别代表什么？
- 为什么 recall 高但答案仍然可能错？
- 为什么 LLM-as-judge 不能完全替代确定性评测？
- 黄金评测集怎么构造，怎么防止只对 demo query 过拟合？
- 改 chunk size、embedding 模型、reranker 后怎么判断是变好了还是变差了？
- 线上用户 query 没有标准答案，怎么做监控？

## 24. 本次落地：前端 RAG Evaluation Lab

本轮把后端 RAG 评测能力接到了前端资料舱页面：

- `frontend/src/api.js` 新增 `evaluateRag()`。
- `frontend/src/WorkspacePages.jsx` 的知识库页面新增 `RAG EVALUATION` 面板。
- 面板支持编辑黄金样本 JSON。
- 点击“运行评测”后调用 `POST /api/evaluations/rag`。
- 页面展示 `Hit Rate`、`Precision@K`、`Recall@K`、`MRR@K`、上下文相关性和覆盖率。
- 失败 case 会展示诊断说明，帮助定位是资料没入库、召回失败、排序差，还是期望证据没有覆盖。

### 面试演示顺序

推荐这样演示：

```text
1. 登录账号
2. 上传一份竞品资料
3. 在“本地知识库检索预览”里输入 query，证明能召回证据
4. 在“RAG Evaluation Lab”里填同一个 query 的 expected_terms
5. 点击运行评测
6. 解释 recall@k、precision@k、MRR 为什么能反映 RAG 检索质量
```

这比只展示“AI 回答了一段话”更像工程项目，因为你证明了系统有可观测、可回归、可优化的评测闭环。

## 25. 本次落地：黄金评测集与 CLI 回归评测

本轮把 RAG 评测从“页面手动运行”升级为“可以沉淀评测集、可以命令行回归”的形态：

- 新增 `evals/rag/automotive_competitor_cases.jsonl`。
- 新增 `scripts/run_rag_evaluation.py`。
- 新增 `tests/unit_tests/test_rag_evaluation_runner.py`。

### 为什么需要 CLI

前端评测适合演示，CLI 评测适合工程回归。两者职责不同：

```text
前端 Evaluation Lab = 给面试官/产品经理看，强调可视化和可解释
CLI golden-set runner = 给工程团队/CI 用，强调可复现和防回归
```

如果后续你改了：

- chunk size
- chunk overlap
- embedding 模型
- Chroma / FAISS / pgvector 后端
- reranker
- query rewrite

都应该重新跑同一份黄金评测集，看 `recall@k`、`precision@k`、`MRR` 和通过率有没有下降。

### 本地运行方式

先启动后端，然后执行：

```powershell
.\.venv\Scripts\python.exe scripts/run_rag_evaluation.py `
  --base-url http://127.0.0.1:8000 `
  --email your@email.com `
  --password your-password `
  --cases-file evals/rag/automotive_competitor_cases.jsonl `
  --min-pass-rate 0.8
```

如果已经有 token，也可以避免在命令行输入密码：

```powershell
.\.venv\Scripts\python.exe scripts/run_rag_evaluation.py `
  --token "<access_token>" `
  --cases-file evals/rag/automotive_competitor_cases.jsonl
```

脚本会输出摘要：

```text
RAG evaluation summary
- cases: 3/3
- pass_rate: 100.00%
- precision@k: ...
- recall@k: ...
- mrr@k: ...
```

当通过率低于 `--min-pass-rate` 时，脚本返回非 0 退出码。这个设计是为了后续接 GitHub Actions：

```text
指标达标 -> CI 通过
指标回退 -> CI 失败
```

### 面试会怎么问

- 你的 RAG 评测集放在哪里，怎么维护？
- 为什么要用 JSONL，而不是写死在代码里？
- 为什么 CLI 要返回非 0 退出码？
- 评测集会不会被过拟合，怎么扩充 case？
- 你怎么把 RAG 评测接入 CI/CD？

## 26. 本次落地：答案级 RAG 评测

前面的评测解决的是 retrieval quality，也就是“证据有没有被召回”。本轮补上 answer quality baseline，也就是“生成答案有没有被证据支撑”。

新增内容：

- `RagAnswerEvaluationRequest`
- `RagAnswerEvaluationResponse`
- `evaluate_rag_answer()`
- `POST /api/evaluations/rag/answer`

### 为什么只评检索不够

RAG 系统可能出现三种问题：

```text
召回失败：该找的证据没找回来
排序失败：证据找回来了，但排得太靠后
生成失败：证据是对的，但模型回答时编造、遗漏或跑题
```

所以完整评测至少要拆成两层：

```text
Retrieval Eval:
  hit_rate / precision@k / recall@k / MRR / context coverage

Answer Eval:
  faithfulness / answer relevance / expected term coverage / unsupported terms
```

### 当前答案评测指标

接口输入：

```json
{
  "query": "新能源 SUV 竞品分析看什么",
  "answer": "新能源 SUV 竞品分析应该重点关注智能驾驶和补能效率。",
  "contexts": [
    "智能驾驶能力和补能效率是新能源 SUV 竞品分析中的核心证据。"
  ],
  "expected_terms": ["智能驾驶", "补能效率"]
}
```

输出指标：

- `faithfulness`：答案内容被上下文支撑的程度。
- `answer_relevance`：答案和用户问题的相关性。
- `token_grounding`：答案 token 在上下文中的支撑比例。
- `expected_term_coverage`：答案是否覆盖期望关键术语。
- `grounded_expected_term_rate`：答案提到的期望术语是否也出现在上下文里。
- `unsupported_expected_terms`：答案提到了但上下文没支撑的关键术语。

### 这不是最终版 LLM-as-judge

当前实现是确定性 baseline，优点是：

- 不需要 API key。
- 不花 token。
- 每次结果稳定。
- 能放进单元测试和 CI。

缺点也很明确：

- 对同义改写不敏感。
- 对否定句、复杂推理、跨句蕴含理解有限。
- 只能做第一道幻觉筛查，不能完全替代人工或 LLM judge。

后续如果接 LLM-as-judge，可以在这层之上增加：

- `faithfulness_judge`
- `answer_relevance_judge`
- `citation_support_judge`
- `hallucination_risk_judge`

并把 judge prompt、模型版本、温度、评分 rubric 固定下来，避免评测本身漂移。

### 面试会怎么问

- RAG 评测为什么要分 retrieval eval 和 answer eval？
- 召回率很高，为什么答案仍然可能幻觉？
- faithfulness 和 answer relevance 有什么区别？
- LLM-as-judge 有哪些风险？
- 为什么先做 deterministic baseline，再做 LLM judge？
- 如果答案说“没有提到 A”，但上下文里出现了 A，词面评测会不会误判？

## 27. 本次落地：前端答案级 RAG 评测

本轮把 `POST /api/evaluations/rag/answer` 接入到了前端资料舱：

- `frontend/src/api.js` 新增 `evaluateRagAnswer()`。
- `frontend/src/WorkspacePages.jsx` 在 `RAG EVALUATION` 面板下新增 `ANSWER FAITHFULNESS` 区域。
- 支持输入 `query`、`answer`、`contexts`、`expected_terms`。
- 页面展示 `Faithfulness`、答案相关性、token grounding、术语覆盖率、术语支撑率。
- 页面会列出缺失术语和未被上下文支撑的术语。

### 面试演示方式

推荐这样讲：

```text
第一层：Retrieval Evaluation
问题：证据有没有找回来？
指标：hit_rate / precision@k / recall@k / MRR

第二层：Answer Evaluation
问题：答案有没有基于证据？
指标：faithfulness / answer relevance / unsupported terms
```

这能回答面试官最常追问的一点：RAG 不只是“搜到资料”，还要证明“模型没有脱离资料乱编”。

## 28. 本次落地：第二阶段 RAG 专业化增强

本轮把“强化 RAG 专业度”的核心项落地到代码里：

- 真实 embedding provider：`OpenAIEmbeddingProvider`。
- Query rewrite：把汽车领域短词扩展为更适合检索的查询变体。
- Reranker baseline：对召回结果按 query/snippet overlap 和精确短语进行二次排序。
- Citation：每条 evidence 自动附加 `[1]`、`[2]` 形式的引用标签。
- 答案引用：`/api/analyze` 的回答会附上 evidence citation。
- LLM-as-judge：答案评测支持 `use_llm_judge=true`，无 key 时安全降级。

### 真实 embedding 怎么启用

默认仍然是本地 hashing embedding，适合离线开发和 CI。如果要启用 OpenAI-compatible embedding：

```env
VECTOR_STORE_PROVIDER=chroma
EMBEDDING_PROVIDER=openai
OPENAI_API_KEY=your_key
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
CHROMA_PERSIST_DIR=data/chroma
```

如果你使用 OpenAI 兼容网关：

```env
OPENAI_BASE_URL=https://your-compatible-endpoint/v1
```

注意：真实 dense embedding 建议配 Chroma 使用。本地 JSON store 仍保持 hashing sparse vector，避免把两种向量格式混在同一个文件里。

### Query Rewrite 和 Rerank

现在检索不会只拿用户原问题硬搜，会先做领域词扩展：

```text
智驾 -> 智能驾驶 / NOA / 辅助驾驶
补能效率 -> 充电效率 / 快充 / 续航 / 800V
座舱 -> 智能座舱 / 车机 / 语音交互
卖点 -> 优势 / 差异化 / 营销建议
```

召回后再做 rerank，优先把和 query overlap 更高、包含原始问题短语的 chunk 排到前面。

这不是最终 cross-encoder reranker，但它是可解释、零依赖、可测试的 baseline。后续可以替换成 BGE reranker 或 Cohere/Jina rerank。

### Citation 为什么重要

RAG 的答案不能只说“根据资料”。现在每条 evidence 都会有：

```text
[1] 文件名 · chunk 0
[2] 文件名 · chunk 3
```

`/api/analyze` 的回答会把这些 citation 拼到答案末尾。面试时可以强调：

```text
召回证据 -> 生成答案 -> 答案引用 -> 前端可追溯 -> 评测 faithfulness
```

这就是防幻觉和可审计的基础。

### LLM-as-judge 怎么启用

答案评测接口支持：

```json
{
  "query": "新能源 SUV 竞品分析看什么",
  "answer": "新能源 SUV 竞品分析应该重点关注智能驾驶和补能效率。",
  "contexts": ["智能驾驶能力和补能效率是新能源 SUV 竞品分析中的核心证据。"],
  "expected_terms": ["智能驾驶", "补能效率"],
  "use_llm_judge": true,
  "judge_model": "gpt-4o-mini"
}
```

如果没有 `OPENAI_API_KEY`，接口不会失败，而是返回：

```json
{
  "available": false,
  "error": "OPENAI_API_KEY is not configured"
}
```

这是生产设计里很重要的一点：评测增强能力不能拖垮主流程。

### 面试会怎么问

- 为什么真实 embedding 要和 Chroma 一起用？
- Query rewrite 解决什么问题，会不会引入噪声？
- Rerank 和向量召回的区别是什么？
- Citation 怎么防止 RAG 幻觉？
- LLM-as-judge 为什么要固定模型、温度和 rubric？
- 为什么无 key 时要 graceful degradation，而不是直接报错？
