# erp-openclaw

基于 DeepAgent 的 ERP 智能采购助手全栈项目。

## 架构

```
Vue 前端 (3000) ────→ FastAPI Chat 后台 (8090) ────→ DeepAgent (LangGraph)
                         │                                    │
                    MCP Server (18000)                  opensandbox (8010)
                         │                              [代码执行/技能]
                    SpringBoot (8080)
                         │
                    MySQL (3306) motorparts_db
```

## 子项目

| 目录 | 说明 | 技术栈 |
|------|------|--------|
| `MotorcyclePartsProcurementSystem/` | 摩托车零部件采购管理 API 后端 | SpringBoot 3.1 + MyBatis Plus + MySQL |
| `ERP_OPENCLAW/` | AI 智能体 + MCP 工具 + 前端 | Python + DeepAgents + FastMCP + Vue 3 |

## 快速启动

参见各子项目目录下的文档，或参考部署手册。

## 端口一览

| 端口 | 服务 | 用途 |
|------|------|------|
| 8080 | SpringBoot API | 采购管理 REST API |
| 8099 | ecommerce-demo | 静态商城 |
| 18000 | MCP Server | REST API → MCP 工具封装 |
| 3000 | Vue 前端 | 智能体聊天界面 |
| 8090 | Chat API | DeepAgent 后台 |
| 27017 | MongoDB | 会话存储 |
| 8010 | opensandbox | 沙箱执行环境 |

## 部署文档

- `data/ERP_OPENCLAW_验收测试报告.md` — 完整验收报告（含问题与解决方案）
- `data/ERP_OPENCLAW_手工部署操作手册.md` — 面向学生的部署操作手册
- `data/GitHub_上传指南.md` — GitHub 上传操作说明
