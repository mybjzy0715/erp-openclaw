# ERP_OPENCLAW 完整部署与使用配置文档



## 0. 项目路径存放规范（请先读这里）

本文档里的所有路径是**作者机器**的实际路径，你的机器路径**很可能不同**。请按以下规范把路径替换成你自己的：

1. **项目根目录**（记为 `${ROOT}`）：包含两个并列子项目
   ```
   E:\agent项目\erp_openclaw/MotorcyclePartsProcurementSystem   # Java SpringBoot 项目（API 后端 + ecommerce-demo 静态页）
   E:\agent项目\erp_openclaw/ERP_OPENCLAW                        # Python 项目（MCP server + Vue 前端 + DeepAgent 后台）
   ```
   

2. **必须替换的具体路径清单**：
   | 本文档写死的路径 | 说明 | 替换规则 |
   |---|---|--|
   | `E:\agent项目\erp_openclaw` | 项目根 | 替换为你的项目父目录 |
   | `${ERP}=E:\agent项目\erp_openclaw\ERP_OPENCLAW` | ERP_OPENCLAW 根 | `find ${ROOT} -maxdepth 1 -type d` 确认 |
   | `${MP}=E:\agent项目\erp_openclaw\MotorcyclePartsProcurementSystem` | 采购系统根 | 同上 |
   | `D:\env_py\new_langgraph_env\Scripts\python.exe` | Python 虚拟环境 | 按你自己的建，见 §3 |
   | `${DATA}` | 工作目录（日志/DB/沙箱配置） | 建议单独目录，如 `/data` 或 `~/workspace/data`，**不要用 /tmp** |
   | `${DATA}/opensandbox/sandbox.toml` | opensandbox 服务端配置 | 见 §8 |
   | `MONGODB_URI` | 会话存储 | 见 §7 |

3. **端口约定**（如被占用，按 §10 调整）：
   | 端口 | 服务 |
   |---|---|
   | 8080 | SpringBoot API 后端 |
   | 8099 | ecommerce-demo 静态页 |
   | 18000 | MCP server（原 8000 被本机 docservice 占用） |
   | 8090 | FastAPI 聊天后台 |
   | 3000 | Vue 前端 |
   | 8010 | opensandbox 本地服务 |
   | 27017 | 本地 MongoDB |

4. **通用铁律**：不要使用 `/tmp` 存放任何工作文件；统一放 `${DATA}`；删除不再需要的中间文件。

---

## 1. 目标架构

```
Vue 前端 (3000) ─ proxy /api → FastAPI 聊天后台 (8090) ─ Agent(LangGraph DeepAgent)
                                                               │
                                                ┌──────────────┼─────────────────┐
                                          opensandbox(8010)   ERP MCP(18000)   魔塔社区 MCP(外部)
                                          [代码执行/技能]         │               [图表工具]
                                                                  ▼
                                                        SpringBoot (8080) → MySQL motorparts_db
```

- **SpringBoot**：摩托车零部件采购管理系统，REST API 在 `/api/*`。
- **MCP server**：把 SpringBoot 接口封装成 MCP 工具（`part_query`/`inventory_warning`/`order_create`…）。
- **Agent**：读取 MCP 工具 + 沙箱技能，通过 SSE 与前端对话。
- **opensandbox**：本地沙箱服务（Docker 运行时），提供代码执行与文件读写。
- **MongoDB**：Agent 会话 checkpoint 与展示消息存储。

---

## 2. 环境要求

| 依赖 | 版本（实测） | 说明 |
|---|---|---|
| JDK | 17 | SpringBoot 3.1.10 要求 |
| Maven | 3.8.x | 构建 SpringBoot jar |
| MySQL | 8.0 | `motorparts_db` 库（可自动建） |
| Python | 3.12 | 虚拟环境 |
| Node.js / npm | v24 / 11 | Vue 前端 |
| Docker | 29.x | opensandbox 运行时 + 本地 MongoDB |
| 网络 | 可访问 `api.deepseek.com`、`mcp.api-inference.modelscope.net`、Docker 镜像仓库 | 大模型与图表 MCP 是外部依赖 |

---

## 3. 创建 Python 虚拟环境并安装依赖

```bash
# 创建虚拟环境（作者机器：/data/deepagent_venv）
python3 -m venv ${VENV}
${VENV}/bin/pip install --upgrade pip

# 安装核心依赖（与 ERP_OPENCLAW/requirements-tested.txt 对应的实测版本）
${VENV}/bin/pip install fastmcp httpx deepagents dotenv langchain-openai \
  langchain-mcp-adapters langgraph-checkpoint-mongodb fastapi uvicorn pymongo \
  opensandbox opensandbox-code-interpreter opensandbox-server "langgraph-cli[inmem]"

# 验证关键包
${VENV}/bin/pip list | grep -Ei 'deepagents|fastmcp|opensandbox|langgraph|langchain-openai'
```

> 实测版本：deepagents 0.6.12 / fastmcp 3.4.4 / opensandbox 0.1.7 / opensandbox-server 0.2.1 / langgraph 1.2.9 / langchain-openai 1.3.5。

---

## 4. SpringBoot 后端（8080）

### 4.1 数据库

MySQL 需可连接：`jdbc:mysql://localhost:3306/motorparts_db?useUnicode=true&characterEncoding=utf8&serverTimezone=Asia/Shanghai&useSSL=false&allowPublicKeyRetrieval=true`，账号 `root/123456`（`${MP}/src/main/resources/application.yml`）。库/表会在启动时自动创建并插入示例数据（`motorparts.init.insert-sample-data: true`）。

### 4.2 构建与启动

```bash
cd ${MP}
mvn -DskipTests package                 # 生成 target/MotorcyclePartsProcurementSystem-1.0.0.jar
nohup java -jar target/MotorcyclePartsProcurementSystem-1.0.0.jar \
    --server.port=8080 > ${DATA}/logs/springboot.log 2>&1 &

# 就绪检查
curl -sS -o /dev/null -w "%{http_code}\n" "http://localhost:8080/api/parts/page?current=1&size=1"   # 200
```

> 若共享目录（vboxsf）构建失败（重命名 jar 报 `Text file busy`），先停掉占用 jar 的 Java 进程再构建；或把项目复制到本地磁盘构建。

### 4.3 静态网页（8099）

```bash
cd ${MP}/ecommerce-demo
nohup python3 -m http.server 8099 --bind 0.0.0.0 > ${DATA}/logs/ecommerce-static.log 2>&1 &
curl -sS -o /dev/null -w "%{http_code}\n" http://localhost:8099/index.html   # 200
```

---

## 5. ERP_OPENCLAW 环境变量与模型配置

模型统一走 DeepSeek 官方端点。**key 与模型名取自 `/root/.bashrc`**，url 用官方端点：

```bash
# /root/.bashrc 中的配置（示例）
export ANTHROPIC_AUTH_TOKEN="sk-xxxx..."   # 即大模型 key
export ANTHROPIC_MODEL="deepseek-v4-flash" # 即模型名
```

`${ERP}/.env` 中已配置（注意 url 用 DeepSeek 官方 OpenAI 兼容端点）：

```ini
DEEPSEEK_API_KEY=sk-xxxx...
DEEPSEEK_BASE_URL=https://api.deepseek.com/v1
OPENAI_API_KEY=sk-xxxx...
OPENAI_BASE_URL=https://api.deepseek.com/v1
```

`${ERP}/src/agent/config.py` 中模型实例：

```python
MAIN_MODEL = ChatOpenAI(model="deepseek-v4-flash", api_key=DEEPSEEK_API_KEY,
                        base_url=DEEPSEEK_BASE_URL, max_tokens=8000,
                        extra_body={"enable_thinking": False})
```

> 2026-08-07 实测：`api.deepseek.com/v1` 下 `deepseek-v4-flash`、`deepseek-v4-pro` 均有效（`/v1/models` 可列出）。

---

## 6. MCP server（18000，关联 SpringBoot）

- 代码：`${ERP}/src/mcp_server/`（`server_main.py` 启动，`server_config.py` 配置，`tools/` 定义工具）。
- **关键配置** `server_config.py`：

```python
JAVA_API_BASE_URL = os.environ.get("JAVA_API_BASE_URL", "http://localhost:8080/api")
MCP_HOST = "127.0.0.1"
MCP_PORT = int(os.environ.get("MCP_PORT", "18000"))
MCP_PATH = "/mcp"
```

> 如果你的 SpringBoot 端口不是 8080，用环境变量 `JAVA_API_BASE_URL` 覆盖；如果 18000 被占用，用 `MCP_PORT` 覆盖，并同步修改 `${ERP}/src/agent/tools/mcp_client.py` 的 erp-api url。

启动：

```bash
cd ${ERP}
PYTHONPATH=${ERP}/src ${VENV}/bin/python -m mcp_server.server_main \
    > ${DATA}/logs/mcp_server.log 2>&1 &
```

验证（MCP streamable-http）：

```bash
# initialize（返回 serverInfo，并拿到响应头 Mcp-Session-Id）
curl -sS -D - -X POST http://127.0.0.1:18000/mcp \
  -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"curl","version":"1"}}}'

# tools/list（带上 Mcp-Session-Id 请求头）
curl -sS -X POST http://127.0.0.1:18000/mcp \
  -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" \
  -H "Mcp-Session-Id: <上一步的SessionId>" \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}'
```

应看到 8 个工具：`supplier_query` `part_query` `part_search` `part_by_supplier` `order_create` `order_update` `order_search_details` `inventory_warning`。

---

## 7. 本地 MongoDB（会话 checkpoint）

`config.py` 与 `web_config.py` 原指向不可达的外部 IP `39.100.100.28`，请改成本地：

```bash
docker run -d --name motorparts-mongo -p 27017:27017 \
  -e MONGO_INITDB_ROOT_USERNAME=root -e MONGO_INITDB_ROOT_PASSWORD=123456 mongo:7
```

`MONGODB_URI = "mongodb://root:123456@127.0.0.1:27017/?authSource=admin"`

> 如果 Docker 不可用，至少把两处 `MONGODB_URI` 指向一个可达的 MongoDB；否则 Agent 会退化为无 checkpoint（部分会话功能不可用）。

---

## 8. opensandbox 本地自建（8010）

### 8.1 准备镜像

```bash
docker pull sandbox-registry.cn-zhangjiakou.cr.aliyuncs.com/opensandbox/execd:v1.0.20
docker pull sandbox-registry.cn-zhangjiakou.cr.aliyuncs.com/opensandbox/egress:v1.1.3
docker pull opensandbox/code-interpreter:v1.1.0     # 约 10.5GB，首次拉取较慢，可续传
```

### 8.2 服务端配置 `${DATA}/opensandbox/sandbox.toml`

用模板生成后按需修改：

```bash
mkdir -p ${DATA}/opensandbox
cd ${DATA}/opensandbox
${VENV}/bin/opensandbox-server init-config sandbox.toml --example docker-zh --force
```

关键项（作者机器实测值）：

```toml
[server]
host = "127.0.0.1"
port = 8010                        # 不要用 8080（与 SpringBoot 冲突）
max_sandbox_timeout_seconds = 86400

[runtime]
type = "docker"
execd_image = "sandbox-registry.cn-zhangjiakou.cr.aliyuncs.com/opensandbox/execd:v1.0.20"

[store]
type = "sqlite"
path = "${DATA}/opensandbox/opensandbox.db"
```

> 不配置 `api_key` 时，非交互环境需 `export OPENSANDBOX_INSECURE_SERVER=YES` 才能启动。

### 8.3 启动服务端

```bash
export OPENSANDBOX_INSECURE_SERVER=YES
${VENV}/bin/opensandbox-server --config ${DATA}/opensandbox/sandbox.toml \
    > ${DATA}/logs/opensandbox_server.log 2>&1 &
```

日志出现 `Uvicorn running on http://127.0.0.1:8010` 即就绪。

### 8.4 客户端配置 `${ERP}/src/agent/config.py`

```python
SANDBOX_CONFIG = ConnectionConfigSync(
    domain="http://127.0.0.1:8010",
    use_server_proxy=True,
    request_timeout=timedelta(seconds=60),
    transport=httpx.HTTPTransport(limits=httpx.Limits(max_connections=20)),
)
```

### 8.5 快速自测（可选）

```bash
cat > ${DATA}/test_sandbox.py <<'EOF'
import asyncio, httpx
from datetime import timedelta
from opensandbox import SandboxSync
from opensandbox.config import ConnectionConfigSync
cfg = ConnectionConfigSync(domain="http://127.0.0.1:8010", use_server_proxy=True,
    request_timeout=timedelta(seconds=60),
    transport=httpx.HTTPTransport(limits=httpx.Limits(max_connections=20)))
sb = SandboxSync.create("opensandbox/code-interpreter:v1.1.0",
    entrypoint=["/opt/code-interpreter/code-interpreter.sh"], env={"PYTHON_VERSION":"3.11"},
    resource={"cpu":"2","memory":"4Gi"}, timeout=timedelta(hours=2), connection_config=cfg)
print("sandbox id:", sb.id)
print(sb.commands.run("echo OK && python3 --version").logs.stdout)
sb.kill()
EOF
${VENV}/bin/python ${DATA}/test_sandbox.py
```

---

## 9. Vue 前端（3000）

```bash
cd ${ERP}/frontend
npm install
npm run dev            # vite，端口 3000，/api 代理到 8090
```

> **务必在 `vite.config.js` 的 `server` 里加 `host: '0.0.0.0'`**：vite 默认只监听 `127.0.0.1`，别的机器/浏览器会**打不开 localhost:3000**。加了之后局域网用 `http://<本机IP>:3000/` 即可访问（作者机器 IP 例：`10.0.2.15`）。

> **重要**：如果项目在 VirtualBox 共享目录（vboxsf）上，`npm install` 会因不支持符号链接而报 `EPERM symlink`。此时把前端同步到本地磁盘再跑：
>
> ```bash
> rsync -a --delete --exclude=node_modules ${ERP}/frontend/ ${DATA}/erp_frontend/
> cd ${DATA}/erp_frontend && npm install && npm run dev
> ```

验证：`curl -sS -o /dev/null -w "%{http_code}\n" http://localhost:3000/` → 200。

---

## 10. FastAPI 聊天后台（8090）

启动（会自动初始化 Agent，含建沙箱 + 加载 MCP 工具，约 30-60 秒）：

```bash
cd ${ERP}
PYTHONPATH=${ERP}/src ${VENV}/bin/python -m uvicorn api_view.web_main:app \
    --host 0.0.0.0 --port 8090 > ${DATA}/logs/chat_api.log 2>&1 &
```

就绪检查：

```bash
curl -sS http://localhost:8090/health    # {"status":"healthy",...}
curl -sS http://localhost:8090/          # API 基本信息
```

接口一览（`api_view/api/chat.py` / `history.py`）：

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/chat/stream` | SSE 流式对话，body `{"message","thread_id"}` |
| POST | `/api/chat/{thread_id}/resume` | 中断恢复，body `{"resume":{...}}` |
| GET | `/api/chat/{thread_id}` | 会话状态 |
| GET | `/api/chat/{thread_id}/history` | 会话历史 |
| GET | `/api/history?page=&limit=` | 会话列表 |
| GET | `/api/history/{thread_id}/messages` | 会话消息 |
| DELETE | `/api/history/{thread_id}` | 删除会话 |

---

## 11. 复现 3×2 个基本典型例子

### 11.1 SpringBoot 侧 3 例（curl 直连 8080）

```bash
# 例1 分页查零部件
curl -sS "http://localhost:8080/api/parts/page?current=1&size=3"

# 例2 库存预警
curl -sS "http://localhost:8080/api/inventory/warning"

# 例3 创建采购订单
curl -sS -X POST "http://localhost:8080/api/orders/create" \
  -H "Content-Type: application/json" \
  -d '{"orderNumber":"PO20260807STU","totalAmount":1682,"status":1,
       "orderTime":"2026-08-07T12:00:00.000","expectedDeliveryDate":"2026-08-20",
       "remark":"学生复现","orderDetail":[{"partId":2,"quantity":2,"unitPrice":841}]}'
```

### 11.2 聊天侧 3 例（curl 模拟前端对话）

**请求路径说明**：前端 `frontend/src/api/chat.js` 实际发的是 `POST /api/chat/stream`，浏览器经 Vite 代理到后端。
两种等价复现方式：
- 方式 A（推荐，**完全等同前端路径**）：`curl -N -X POST http://localhost:3000/api/chat/stream ...`（走 3000 前端代理）
- 方式 B（直连后端）：`curl -N -X POST http://localhost:8090/api/chat/stream ...`

**多轮对话**：第一次请求不带 `thread_id`（新建会话），后端返回的 `done` 事件里带 `thread_id`；后续轮次把该 `thread_id` 传回即在同一会话继续，Agent 保留前文上下文。

```bash
# 例1 查零部件（→ part_query → /api/parts/page）
curl -sS -N -X POST http://localhost:3000/api/chat/stream -H "Content-Type: application/json" \
  -d '{"message":"帮我查一下有哪些摩托车零部件，列出3个给我看看","thread_id":null}'

# 例2 库存预警（→ inventory_warning → /api/inventory/warning）
curl -sS -N -X POST http://localhost:8090/api/chat/stream -H "Content-Type: application/json" \
  -d '{"message":"请帮我查一下现在有哪些库存预警？","thread_id":null}'

# 例3 创建订单（→ order_create → /api/orders/create；含 HITL 审批）
# 阶段A：发起
curl -sS -N -X POST http://localhost:8090/api/chat/stream -H "Content-Type: application/json" \
  -d '{"message":"请帮我创建一个采购订单：采购发动机缸体（部件ID为2）2个，单价841元，供应商倍耐力轮胎，备注：紧急补货","thread_id":null}'
# 阶段B：从 SSE 响应中取 thread_id，前端"批准"后恢复
curl -sS -N -X POST http://localhost:8090/api/chat/<thread_id>/resume -H "Content-Type: application/json" \
  -d '{"resume":{"decisions":[{"type":"approve"}]}}'
```

SSE 事件类型：`token`（助手文本）、`tool_start/tool_args/tool_result`（工具调用）、`interrupt`（HITL 中断）、`done`（结束）。

---

## 12. 白盒日志说明（排查利器）

部署版本已内置三层白盒日志，排错时直接看：

| 层 | 标记 | 日志位置 |
|---|---|---|
| 聊天层 | `[WHITEBOX-CHAT]` | `${DATA}/logs/chat_api.log`；调试文件 `${DATA}/deepagent_debug/` |
| MCP 层 | `[WHITEBOX-MCP]` / `[WHITEBOX-MCP-TOOL]` | `${DATA}/logs/mcp_server.log` |
| Spring 层 | `[WHITEBOX-SPRING]` | `${DATA}/logs/springboot.log` |

日志逐层对齐，例如例3：

```
[WHITEBOX-CHAT]   ⚙ 工具调用: order_create
[WHITEBOX-MCP] POST /orders/create json={...} -> HTTP 200 (417ms) resp_len=544
[WHITEBOX-SPRING] POST /api/orders/create -> HTTP 200 (412ms) from=127.0.0.1
```

---

## 13. 常见问题与规避

| 症状 | 原因与处理 |
|---|---|
| MCP server 启动 `address already in use` | 端口被占，改 `MCP_PORT`，同步改 `mcp_client.py` |
| MCP 工具 404 | `JAVA_API_BASE_URL` 与 SpringBoot 端口不一致 |
| `npm install` EPERM symlink | vboxsf 共享目录不支持软链，改用本地磁盘目录 |
| opensandbox 沙箱创建失败 | 缺镜像：`docker pull opensandbox/code-interpreter:v1.1.0`；服务端未起或端口不一致 |
| MongoDB 连接失败 | 起本地 mongo 容器并把两处 `MONGODB_URI` 指向 127.0.0.1 |
| Agent 启动慢 | 每次创建沙箱 + 预装依赖，约 30-60s，属正常 |
| SpringBoot 构建 `Text file busy` | 旧 Java 进程仍占用 jar，`kill` 后重建；或换本地磁盘目录构建 |

---

*（配置文档完）*
