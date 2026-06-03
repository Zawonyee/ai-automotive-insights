# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

这是一个基于 LangGraph 的汽车行业智能分析系统，实现了 ReAct Agent 模式。系统可以根据用户查询自动进行意图识别、数据收集和专业分析，提供两种主要分析路径：
1. 产品分析 - 专注于汽车产品参数亮点分析、技术特性评估、配置对比
2. 消费洞察 - 专注于市场竞品分析、消费趋势、市场定位洞察、卖点包装

## 代码架构

### 核心组件

1. **src/react_agent/graph.py** - 定义 LangGraph 工作流的核心逻辑
   - `graph` 对象：运行汽车分析的主要接口
   - 状态图定义：创建完整的汽车分析工作流（意图识别 → 数据收集 → 分析处理）

2. **src/react_agent/state.py** - 定义对话状态管理
   - `AutomotiveState` 类：管理汽车分析的完整状态，包括路由决策、数据存储、分析结果等

3. **src/react_agent/agent/automotive_analysis_workflow.py** - 定义完整的分析工作流
   - 包含路由节点、数据收集节点、产品分析节点、营销包装节点
   - 实现条件路由逻辑，根据用户意图选择不同的分析路径
   - `build_graph()` 方法：构建LangGraph工作流图

4. **src/react_agent/agent/** - 各类专业分析 Agent
   - `agent_router.py` - 路由智能体，负责用户意图分析和路径决策
   - `agent_product.py` - 产品分析智能体，负责产品力对比分析
   - `agent_marking.py` - 营销包装智能体，负责生成营销卖点包装方案
   - `agent_data.py` - 数据智能体，负责查询数据库和市场数据
   - `agent_base.py` - 基础智能体，处理通用问答和网络搜索

5. **src/react_agent/tools.py** - 定义可用工具
   - `search_car_autohome` - 从汽车之家搜索汽车信息
   - `get_car_detail_config` - 获取汽车之家车型详细配置信息
   - `search` - 通用网络搜索工具

6. **src/core/prompt/** - 系统提示词模板
   - 各类 Agent 的专用提示词模板

## 常用开发命令

### 代码格式化和检查
```bash
# 格式化代码
make format

# 运行代码检查
make lint

# 运行代码检查（仅检查差异文件）
make lint_diff

# 拼写检查
make spell_check

# 修复拼写错误
make spell_fix
```

### 测试
```bash
# 运行单元测试
make test

# 运行特定测试文件
make test TEST_FILE=tests/unit_tests/test_example.py

# 监视模式运行测试
make test_watch

# 运行性能分析测试
make test_profile
```

## 开发工作流

1. **自定义工具**：在 `src/react_agent/tools.py` 中添加新工具函数
2. **修改提示词**：更新 `src/core/prompt/` 目录下的相关提示词文件
3. **调整模型**：通过配置修改使用的 LLM 模型
4. **扩展图逻辑**：修改 `src/react_agent/agent/automotive_analysis_workflow.py` 来调整分析工作流逻辑

## 项目依赖

主要依赖包括：
- langgraph: LangGraph 框架
- langchain: LangChain 核心库
- langchain-openai: OpenAI 集成
- langchain-anthropic: Anthropic 集成
- langchain-tavily: Tavily 搜索工具
- pydantic-settings: 配置管理
- mcp: MCP协议支持
- langchain-mcp-adapters: MCP适配器

## 环境配置

项目使用 `.env` 文件进行环境配置，主要配置项包括：
- API密钥（ANTHROPIC_API_KEY, OPENAI_API_KEY等）
- 数据库连接信息（MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASS, MYSQL_DB）
- Redis缓存配置（REDIS_HOST, REDIS_PORT等）
- 模型配置（MODEL_TEMPERATURE等）

## LangGraph Studio 集成

项目支持 LangGraph Studio，可以通过 Studio 进行可视化调试和开发：
1. 安装 LangGraph Studio
2. 配置 `.env` 文件中的 API 密钥
3. 在 Studio 中打开项目文件夹
4. 使用 Studio 的可视化界面调试工作流

## LangSmith 集成

项目集成了 LangSmith 进行追踪和协作：
- 配置 LANGSMITH_TRACING, LANGSMITH_ENDPOINT, LANGSMITH_API_KEY 环境变量
- 在 LangSmith 中查看详细的执行轨迹和调试信息

## 编码规范

### Python 代码标准
- 使用类型提示（typing hints）为所有函数参数和返回值
- 遵循 Google 风格的文档字符串格式
- 使用 Pydantic 数据模型进行数据结构定义
- 类名使用 PascalCase，函数名使用 snake_case
- 私有方法使用前导下划线

### 代码质量检查
项目配置了 ruff 进行代码质量检查，支持：
- pycodestyle (E)
- pyflakes (F)
- isort (I)
- pydocstyle (D)
- mypy 严格模式类型检查

### 文件组织原则
- 保持文件小而专注（建议 350 行以内）
- 单一职责原则，每个文件有明确目的
- 分离关注点：工具、常量、类型、组件分别存放
- 优先使用组合而非继承

## 环境变量说明

必需的环境变量：
```bash
# LLM API 密钥
ANTHROPIC_API_KEY=your_anthropic_key
OPENAI_API_KEY=your_openai_key

# 搜索工具
TAVILY_API_KEY=your_tavily_key

# 数据库配置
MYSQL_HOST=your_mysql_host
MYSQL_PORT=3306
MYSQL_USER=your_username
MYSQL_PASS=your_password
MYSQL_DB=your_database

# Redis 缓存
REDIS_HOST=localhost
REDIS_PORT=6379

# LangSmith 追踪（可选）
LANGSMITH_TRACING=true
LANGSMITH_ENDPOINT=https://api.smith.langchain.com
LANGSMITH_API_KEY=your_langsmith_key

# 模型配置
MODEL_TEMPERATURE=0.0
```
