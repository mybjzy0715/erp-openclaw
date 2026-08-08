# ERP OpenClaw — 摩托车零部件智能采购助手

一个技术同构于“携程 AI 助手”架构的摩托车零部件采购管理系统。

项目采用 **DeepAgent + MCP + SpringBoot + Vue 3** 全栈架构，前端提供类 ChatGPT 的对话式交互界面，后端通过 LangGraph 编排多个采购子助手，经由 MCP 协议调用 SpringBoot REST API 完成供应商查询、零部件搜索、库存预警、采购订单创建等业务操作。

## 技术栈

| 层 | 技术 | 说明 |
|---|------|------|
| AI 编排 | LangGraph + DeepAgents | 主助手分派 + 子助手处理（采购分析、订单管理） |
| MCP 协议 | FastMCP 3.4 | 将 REST API 封装为 8 个 MCP 工具 |
| 后台 API | FastAPI + Uvicorn | SSE 流式对话接口 + 会话管理 |
| 业务后端 | SpringBoot 3.1 + MyBatis Plus | 零部件采购管理 REST API |
| 数据库 | MySQL 8.0 + MongoDB 7.0 | 业务数据 + Agent 会话 checkpoint |
| 沙箱 | OpenSandbox (Docker) | 代码执行与技能文件隔离 |
| 前端 | Vue 3 + Vite | 聊天界面 + 历史会话管理 |
| 大模型 | DeepSeek V4 | api.deepseek.com |

## 架构

```
Vue 前端 (3000) ────→ FastAPI Chat 后台 (8090) ────→ DeepAgent (LangGraph)
                         │                                    │
                    MCP Server (18000)                  opensandbox (8010)
                         │                              [代码执行 / 技能]
                    SpringBoot (8080)
                         │
                    MySQL motorparts_db
```

## 快速开始

### 环境要求

| 依赖 | 版本 | 说明 |
|------|------|------|
| JDK | 17+ | SpringBoot 3.1 要求 |
| Maven | 3.8+ | 构建 SpringBoot jar |
| MySQL | 8.0 | 业务数据库 motorparts_db |
| Python | 3.11+ | 虚拟环境 |
| Node.js / npm | v20+ / 10+ | Vue 前端 |
| Docker | 24+ | MongoDB + opensandbox 运行时 |

### 本地运行

完整部署共 7 个服务，详见 [手工部署操作手册](data/ERP_OPENCLAW_手工部署操作手册.md)。

**快速启动（假设已按手册完成环境准备）**：

```bash
# 1. 构建 SpringBoot
cd MotorcyclePartsProcurementSystem
mvn -DskipTests package
nohup java -jar target/MotorcyclePartsProcurementSystem-1.0.0.jar --server.port=8080 > ../data/logs/springboot.log 2>&1 &

# 2. 启动基础设施
docker run -d --name motorparts-mongo -p 27017:27017 \
  -e MONGO_INITDB_ROOT_USERNAME=root -e MONGO_INITDB_ROOT_PASSWORD=123456 mongo:7
# opensandbox 启动见部署手册

# 3. 安装 Python 依赖
python -m venv /d/data/deepagent_venv
/d/data/deepagent_venv/Scripts/pip install -r requirements.txt

# 4. 启动 MCP Server
cd ERP_OPENCLAW
PYTHONPATH=src /d/data/deepagent_venv/Scripts/python -m mcp_server.server_main &

# 5. 启动 Chat API
PYTHONPATH=src /d/data/deepagent_venv/Scripts/python -m uvicorn api_view.web_main:app \
  --host 0.0.0.0 --port 8090 &

# 6. 启动 Vue 前端
cd frontend && npm install && npm run dev
```

启动后访问：

- 智能体前端：http://localhost:3000/
- 静态商城：http://localhost:8099/index.html
- API 文档（SpringBoot）：http://localhost:8080/swagger-ui.html
- Chat API 文档：http://localhost:8090/docs
- 健康检查：http://localhost:8090/health

### 大模型配置

复制 `.env.example` 为 `.env`（或在 `ERP_OPENCLAW/.env` 中配置）：

```env
DEEPSEEK_API_KEY=你的 DeepSeek API Key
DEEPSEEK_BASE_URL=https://api.deepseek.com/v1
OPENAI_API_KEY=你的 DeepSeek API Key
OPENAI_BASE_URL=https://api.deepseek.com/v1
```

当前使用 `deepseek-v4-pro` 作为主模型，`deepseek-v4-flash` 作为摘要模型。

注意：不要把真实 API Key 提交到 Git 仓库。

## MCP 工具清单

MCP Server (18000) 将 SpringBoot API 封装为 8 个标准 MCP 工具：

| 工具 | HTTP 映射 | 说明 |
|------|-----------|------|
| `supplier_query` | GET /suppliers/search | 模糊搜索供应商 |
| `part_query` | GET /parts/page | 分页查询零部件 |
| `part_search` | GET /parts/search | 按名称搜索零部件 |
| `part_by_supplier` | GET /parts/supplier/{id} | 按供应商查零部件 |
| `inventory_warning` | GET /inventory/warning | 库存预警列表 |
| `order_create` | POST /orders/create | 创建采购订单 |
| `order_update` | PUT /orders/update/{id} | 更新采购订单 |
| `order_search_details` | GET /orders/search-details | 搜索订单明细 |

## DeepAgent 子助手

| 子助手 | 配置 | 职责 |
|--------|------|------|
| procurement-analyst | `src/agent/subagents/configs/procurement_analyst.yaml` | 供应商比价、行情分析、报告生成 |
| procurement-order | `src/agent/subagents/configs/procurement_order.yaml` | 订单创建/修改/查询，含 HITL 审批 |

敏感工具（`order_create`、`order_update`）执行前会先进入人工确认节点，确认后才会执行。

## Chat API 接口

前端通过 SSE 流式对话接口与 Agent 交互：

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/chat/stream` | SSE 流式对话，body `{"message","thread_id"}` |
| POST | `/api/chat/{thread_id}/resume` | 中断恢复（HITL 审批） |
| GET | `/api/chat/{thread_id}` | 会话状态 |
| GET | `/api/chat/{thread_id}/history` | 会话历史状态 |
| GET | `/api/history?page=&limit=` | 会话列表 |
| GET | `/api/history/{thread_id}/messages` | 会话消息 |
| DELETE | `/api/history/{thread_id}` | 删除会话 |

SSE 事件类型：`token`（AI 文本）、`tool_start` / `tool_args` / `tool_result`（工具调用）、`interrupt`（HITL 中断）、`done`（流结束）。

## 本地测试

### SpringBoot 3 例

```bash
# 分页查零部件
curl -sS "http://localhost:8080/api/parts/page?current=1&size=3"

# 库存预警
curl -sS "http://localhost:8080/api/inventory/warning"

# 创建采购订单
curl -sS -X POST "http://localhost:8080/api/orders/create" \
  -H "Content-Type: application/json" \
  -d '{"orderNumber":"PO20260808TEST","totalAmount":1682,"status":1,
       "expectedDeliveryDate":"2026-08-20","remark":"测试",
       "orderDetail":[{"partId":2,"quantity":2,"unitPrice":841}]}'
```

### MCP 3 例

```bash
# 获取 MCP 会话
SESSION=$(curl -sS -D - -X POST http://127.0.0.1:18000/mcp \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize",
       "params":{"protocolVersion":"2025-03-26","capabilities":{},
       "clientInfo":{"name":"curl","version":"1"}}}' \
  | grep -i "mcp-session-id" | tr -d '\r' | sed 's/mcp-session-id: //I')

# part_query
curl -sS -X POST http://127.0.0.1:18000/mcp \
  -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" \
  -H "Mcp-Session-Id: $SESSION" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call",
       "params":{"name":"part_query","arguments":{"current":1,"size":2}}}'

# inventory_warning
curl -sS -X POST http://127.0.0.1:18000/mcp \
  -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" \
  -H "Mcp-Session-Id: $SESSION" \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/call",
       "params":{"name":"inventory_warning","arguments":{}}}'
```

### 冒烟测试

```bash
# 快速验证 Chat API 是否能正常对话
printf '{"message":"你好","thread_id":"test-1","user_id":"laoxiao"}' | \
  curl -sS -N -X POST http://localhost:8090/api/chat/stream \
  -H "Content-Type: application/json" -H "Accept: text/event-stream" --data-binary @-
```

预期看到 `data: {"type":"token"...}` 流式输出，以及最后的 `data: {"type":"done"...}`。

## 端口一览

| 端口 | 服务 | 用途 |
|------|------|------|
| 8080 | SpringBoot API | 采购管理 REST API |
| 8099 | ecommerce-demo | 摩托车零部件商城静态页 |
| 18000 | MCP Server | REST API → MCP 工具封装 |
| 3000 | Vue 前端 | 智能体聊天界面 |
| 8090 | Chat API | DeepAgent 对话后台 |
| 27017 | MongoDB | Agent 会话 checkpoint 存储 |
| 8010 | opensandbox | 沙箱代码执行环境 |

## 项目结构

```
erp-openclaw/
├── ERP_OPENCLAW/                    # AI 智能体核心
│   ├── frontend/                    # Vue 3 前端
│   │   └── src/
│   │       ├── components/          # ChatArea, Sidebar, InputArea...
│   │       ├── api/                 # chat.js, history.js
│   │       └── styles/
│   ├── src/
│   │   ├── agent/                   # DeepAgent 主入口 + 配置
│   │   │   ├── main_agent.py        # create_deep_agent 工厂
│   │   │   ├── config.py            # 模型/沙箱/MongoDB 配置
│   │   │   ├── backends/            # OpenSandbox 后端 + 沙箱管理
│   │   │   ├── middlewares/         # 沙箱健康/技能同步/工具错误...
│   │   │   ├── subagents/           # YAML 子助手配置 + 加载器
│   │   │   ├── tools/               # MCP 客户端 / 图表 / HITL / Web搜索
│   │   │   └── memory/              # 系统提示词 + AGENTS.md
│   │   ├── api_view/                # FastAPI 应用
│   │   │   ├── api/                 # chat.py (SSE), history.py
│   │   │   └── web_main.py          # Uvicorn 入口
│   │   ├── mcp_server/              # FastMCP Server
│   │   │   ├── server_main.py       # MCP 入口
│   │   │   └── tools/               # parts/suppliers/orders/inventory
│   │   └── skills/                  # 沙箱技能文件
│   ├── requirements.txt
│   └── pyproject.toml
├── MotorcyclePartsProcurementSystem/ # Java SpringBoot 后端
│   ├── src/main/java/com/motorparts/
│   │   ├── controller/              # REST 控制器
│   │   ├── service/                 # 业务逻辑
│   │   ├── mapper/                  # MyBatis Plus
│   │   └── entity/                  # JPA 实体
│   ├── ecommerce-demo/              # 静态商城页面
│   └── pom.xml
├── data/                            # 部署文档（不提交 Git）
│   ├── ERP_OPENCLAW_手工部署操作手册.md
│   ├── ERP_OPENCLAW_验收测试报告.md
│   └── GitHub_上传指南.md
└── README.md
```

## 当前功能范围

- 供应商管理：模糊搜索、信用评级、合作状态
- 产品管理：零部件 CRUD、分页查询、按供应商查询
- 采购订单：创建/更新/删除/搜索，含 HITL 人工审批
- 库存管理：入库/出库/预警/盘点
- 统计分析：采购统计、库存预警报表
- DeepAgent 多助手编排：采购分析 + 订单管理
- MCP 协议标准工具封装
- SSE 流式对话 + 中断恢复
- OpenSandbox 沙箱代码执行与技能
- MongoDB 会话持久化
- 工具调用面板、Markdown 渲染
- 历史会话管理（MongoDB）

## DeepSeek 配置示例

```env
DEEPSEEK_API_KEY=sk-你的DeepSeek-API-Key
DEEPSEEK_BASE_URL=https://api.deepseek.com/v1
OPENAI_API_KEY=sk-你的DeepSeek-API-Key
OPENAI_BASE_URL=https://api.deepseek.com/v1
```

当前使用 `deepseek-v4-pro` 作为主模型，`deepseek-v4-flash` 作为上下文摘要模型。

注意：不要把真实 API Key 提交到 Git 仓库。

## 常见问题

| 症状 | 原因与处理 |
|------|-----------|
| Maven 编译报错 | 检查 `MotorpartsApplication.java` 第 14 行是否有多余字符 |
| Chat API 返回空错误 | MongoDB 中有旧沙箱残留，执行清库 + 清理 Docker 容器后重启 |
| MCP 工具 404 | `JAVA_API_BASE_URL` 与 SpringBoot 端口不一致 |
| opensandbox 沙箱创建失败 | 镜像未拉取或端口冲突 |
| 端口被占用 | 修改对应端口或关闭占用程序 |

---

*技术同构于携程 AI 助手架构 — DeepAgent + MCP + SpringBoot + Vue*
