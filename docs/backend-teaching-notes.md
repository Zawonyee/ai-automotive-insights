# 后端补全教学笔记

## 1. FastAPI API 门面

本阶段先补 `src/api`，让前端通过稳定的 HTTP API 调后端，而不是直接暴露 LangGraph 内部结构。

### 工程上解决什么问题

- 前端只依赖 `/api/projects/current`、`/api/competitors`、`/api/workflow/nodes`、`/api/uploads`、`/api/analyze`。
- LangGraph、数据库、向量库都藏在 Service 层后面，后续替换实现时不用重写前端。
- API schema 使用 Pydantic 明确定义，避免自然语言结果直接污染前端状态。

### 底层原理

- `uvicorn` 是 ASGI server，负责监听 TCP 端口、解析 HTTP、把请求交给 ASGI app。
- `FastAPI` 是 Web framework，负责路由匹配、参数解析、依赖注入、Pydantic 校验和 OpenAPI 文档。
- 浏览器上传文件时通常使用 `multipart/form-data`，每个文件是一个 part，后端通过 `UploadFile` 流式接收。
- CORS 是浏览器安全策略，不是后端之间的网络限制。前端 `5173` 调后端 `8000` 属于跨源请求，需要后端返回允许的 CORS 响应头。

### 这一步常见坑

- 不要把 LangGraph 内部 state 直接作为 API response。内部状态会演进，外部契约要稳定。
- 不要在 health check 里调用大模型、数据库或外部搜索。探活接口应便宜、稳定、无副作用。
- 文件上传不要直接信任文件名和 content-type。生产环境要限制大小、扩展名、MIME、存储路径，并做病毒/敏感信息扫描。
- CORS 不要在生产环境写 `allow_origins=["*"]` 再配 `allow_credentials=True`，这会带来安全问题。

### 面试会怎么问

- FastAPI 和 Uvicorn 分别是什么？
- WSGI 和 ASGI 的区别是什么？为什么异步接口要用 ASGI？
- Pydantic 在 FastAPI 里起什么作用？
- 为什么 API schema 不应该直接复用数据库模型或 LangGraph state？
- 文件上传为什么是 `multipart/form-data`，和 JSON 请求有什么区别？
- CORS 是谁拦的？浏览器、前端服务器还是后端服务器？

### 运行方式

首次同步依赖：

```powershell
uv sync
```

如果当前 `.venv` 没有 `pip`，不要慌；本项目可以用 `uv pip install --python ".venv/Scripts/python.exe" ...` 安装到指定虚拟环境。

```powershell
.\.venv\Scripts\uvicorn.exe api.app:app --app-dir src --host 127.0.0.1 --port 8000
```

然后访问：

```text
http://127.0.0.1:8000/docs
http://127.0.0.1:8000/api/health
```

## 2. 前后端联调

前端现在通过 `frontend/src/api.js` 访问 FastAPI：

- `GET /api/projects/current` 获取项目概览。
- `GET /api/competitors` 获取竞品矩阵。
- `GET /api/workflow/nodes` 获取工作流节点。
- `POST /api/uploads` 使用 `FormData` 上传文件。
- `POST /api/analyze` 使用 JSON 创建分析任务。

### 底层原理

- JSON 请求需要显式设置 `Content-Type: application/json`，浏览器会把对象序列化成字符串发给后端。
- 文件上传不要手动设置 `Content-Type`。使用 `FormData` 时，浏览器会自动生成 `multipart/form-data; boundary=...`，手动设置反而容易丢 boundary。
- `fetch` 默认只会在网络层失败时 reject；HTTP 400/500 不会自动 throw，所以前端 API client 需要检查 `response.ok`。
- 前端 `5173` 调后端 `8000` 是跨源请求，需要后端 CORS 明确允许。生产环境更推荐用 Nginx 反向代理到同一域名。

### 常见坑

- 把后端 URL 写死在组件里，后面部署必炸。应该集中放在 API client，通过 `VITE_API_BASE_URL` 覆盖。
- 只写 happy path，不处理后端断开。现在前端会回退到本地演示数据，保证面试演示不中断。
- 前端直接解析 LLM 自然语言。正确做法是让后端返回稳定 schema，前端只消费字段。

### 面试会怎么问

- 浏览器跨域到底是谁拦截的？CORS 预检请求什么时候发生？
- JSON 请求和 `multipart/form-data` 请求有什么区别？
- `fetch` 遇到 500 会不会进入 `catch`？
- 为什么要把 API 请求集中封装，而不是每个组件里直接写 `fetch`？

## 3. 文件解析 Pipeline

上传接口现在不只是返回文件名，而是执行：

```text
UploadFile -> 保存原始文件 -> 解析文本 -> 清洗 -> overlap 分块 -> JSONL 知识库
```

### 为什么先分块

Embedding 模型有上下文长度限制，也不适合把整份报告当成一个向量。分块后，每个 chunk 代表局部语义，向量检索才能按问题召回最相关片段。

### 为什么要 overlap

如果一个关键信息刚好跨在两个 chunk 的边界，没有 overlap 就可能被切断。适当重叠能提升召回稳定性，但 overlap 太大又会增加存储和检索成本。

### 为什么写 JSONL

JSONL 是一行一个 JSON，适合追加、调试和后续批量导入向量库。生产环境可以替换为数据库或对象存储，但 MVP 阶段 JSONL 足够透明。

### 常见坑

- 文件名不能直接信任，要用 `Path(filename).name` 去掉路径，再做字符清洗，避免路径穿越。
- 文本编码不一定是 UTF-8，中文 Windows 文档可能是 GBK/GB18030。
- PDF 提取不等于 OCR，扫描版 PDF 可能没有文本层，需要额外 OCR。
- `content_type` 是客户端声明的，不可信，生产环境要结合扩展名、MIME sniffing 和安全扫描。
- 上传目录和知识库目录不要提交到 Git，里面可能有隐私资料。

### 面试会怎么问

- RAG 为什么要分块？chunk size 和 overlap 怎么取？
- PDF、Word、Excel 解析分别有什么坑？
- 为什么上传文件要限制大小？
- 什么是路径穿越攻击？如何避免？
- JSONL、数据库、对象存储分别适合什么阶段？
## 4. 多数据源治理

本轮新增 `GET /api/data-sources`，它不是直接去爬所有网站，而是先把“哪些来源可以进入 RAG/Agentic RAG”做成稳定的 API 契约。

### 为什么先做数据源目录

竞品分析的数据源天然异构：PDF 报告、Excel 竞品表、车企官网、汽车之家参数、工信部公告、中汽协统计、用户论坛、实时搜索，更新频率、可信度、权限和采集方式都不一样。如果直接把所有文本扔进向量库，后面会遇到来源不可追踪、事实冲突、数据过期和合规风险。

数据源目录解决的是“数据治理”问题：
- 哪些源已经接入，哪些只是规划；
- 哪些适合向量化，哪些更适合作为 Agent 工具实时查询；
- 哪些可信度高但更新慢，哪些新鲜但需要二次校验；
- 哪些可能涉及平台条款、版权、隐私或反爬风险。

### RAG 数据源不等于都要向量化

- 用户上传报告、Word、PDF、产品介绍适合做文档 RAG，因为它们是非结构化文本，需要语义检索。
- Excel 竞品表、车型价格、配置参数更适合结构化存储，查询时走 SQL/JSON/filter，比纯向量更准。
- 汽车之家、NHTSA、FuelEconomy 这类接口更适合作为工具数据源，由 Agent 按需调用。
- 新闻、政策、发布会报道适合实时搜索，但必须带引用和时间戳，避免把旧信息当最新结论。
- 用户论坛和社媒适合做口碑洞察，但噪声高，必须做去重、情感聚类和脱敏。

### 常见坑

- 把“能访问的网页”说成“公开 API”。网页接口可能只是前端内部接口，不代表官方授权开放。
- 只做向量检索，不保留 `source_url`、时间、可信度和版本，导致报告无法审计。
- 把品牌官网文案当客观事实。品牌源可信但偏营销，需要和用户口碑、第三方参数、官方公告交叉验证。
- 对价格、续航、配置这类精确字段只用 embedding。精确字段要优先结构化抽取和规则校验。
- 忽略 robots、版权和隐私。比赛/面试 demo 可以做“合规接入计划”，生产环境必须确认授权和条款。

### 面试会怎么问

- 为什么数据源目录要单独建模，而不是写死在前端？
- 哪些数据适合放向量库，哪些适合放关系型数据库？
- Agentic RAG 里的工具调用和普通 RAG 检索有什么区别？
- 如果两个来源的数据冲突，比如官网价格和汽车之家价格不一致，你怎么处理？
- 如何设计数据可信度、更新时间和引用溯源？
- 爬虫、开放 API、人工上传三种接入方式的工程风险分别是什么？

## 5. 轻量 Hybrid Retrieval

本轮新增 `src/api/retrieval.py` 和 `GET /api/knowledge/search`，把已经落盘的 JSONL chunks 真正接进“可检索证据”链路。

### 为什么先不用向量库

真正的生产 RAG 通常会用 embedding + vector store，比如 BGE + FAISS/Chroma。但当前阶段更重要的是先跑通闭环：

```text
用户上传资料 -> 文档解析 -> 文本分块 -> 本地检索 -> 返回证据 -> 分析接口携带 evidence
```

如果一开始就上向量库，会同时引入 embedding 模型、索引持久化、相似度参数、重建索引、依赖安装和部署复杂度。对比赛/面试 demo 来说，先做一个无外部依赖的检索 seam 更稳，后续替换实现也容易。

### BM25-ish 检索的底层直觉

本项目当前检索不是完整 BM25，但借鉴了三个核心思想：

- TF：query 里的词在 chunk 中出现越多，相关性越高。
- IDF：越少见的词越重要，比如“800V”通常比“产品”更有区分度。
- 长度归一：长 chunk 更容易命中词，所以要用长度因子抑制“长文本天然高分”。

这类关键词检索特别适合车型名、价格、续航、配置、法规条款这类精确字段；向量检索更适合“用户痛点”“家庭场景”“品牌定位”这类语义表达。二者结合就是 Hybrid RAG。

### 当前还不是完整 Hybrid RAG

现在完成的是 lexical retrieval，也就是关键词侧。下一步升级路线是：

- 加 embedding 字段和向量索引；
- 同时跑关键词检索和向量检索；
- 合并候选结果并去重；
- 用 reranker 或规则按可信度、时间、来源类型重排；
- 把 evidence 注入 prompt，并要求 LLM 引用来源。

### 常见坑

- 只看 top-k 分数，不看来源质量。低可信来源即使相似度高，也不能直接压过官方公告。
- 检索接口返回全文，容易泄露隐私且浪费 token。应该返回 snippet、source、score。
- 中文没有分词就直接按空格切，会完全失效。MVP 可用单字/短词，生产建议接 jieba、HanLP 或 embedding。
- 不做 chunk 去重，overlap 会导致多个相邻片段重复挤占 top-k。
- 把检索和 LLM 调用写死在一个函数里，后续无法替换检索器或做单元测试。

### 面试会怎么问

- BM25 和向量检索分别擅长什么？
- 为什么精确字段不适合只靠 embedding？
- 什么是 top-k、召回率、准确率和 rerank？
- RAG 里 evidence 应该返回哪些字段？
- 如果用户上传资料很多，JSONL 检索怎么升级到生产架构？

## 6. 前端 Evidence Preview

本轮把 `GET /api/knowledge/search` 接到了资料舱页面，形成“输入问题 -> 召回证据 -> 展示来源、片段和分数”的可视化闭环。

### 为什么要把 evidence 展示出来

如果前端只展示一段 AI 生成报告，面试官很难判断项目是不是“prompt 包装”。Evidence Preview 解决的是可信度问题：用户可以看到模型回答之前到底找到了哪些资料、命中了哪个文件、分数是多少、片段内容是什么。

这也是 RAG 产品和普通聊天机器人的关键差异：

- 普通聊天机器人更关注回答是否流畅；
- RAG 产品更关注回答是否有证据；
- 面向企业的 Agentic RAG 还要关注证据来源、权限、时间、可信度和审计链路。

### 常见坑

- 不要把完整 chunk 全量展示，容易泄露敏感信息，也会让页面很吵；展示 snippet 更合适。
- score 不是绝对真理，只能表达排序信号；真实产品还需要来源可信度、更新时间和人工审核状态共同决定。
- 前端不要直接读 `data/knowledge_base`，必须走 API。否则部署后浏览器根本访问不到服务器文件系统，也绕过了权限控制。
- 检索失败不能让页面崩溃，要有空状态和错误提示。

### 面试会怎么问

- 为什么 RAG 前端要展示 citation/evidence？
- snippet、chunk、document 三者是什么关系？
- 前端为什么不能直接读本地知识库文件？
- score 能不能直接等于可信度？
