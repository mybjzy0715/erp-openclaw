import os

# Java 后端 API 地址（可从环境变量读取）
JAVA_API_BASE_URL = os.environ.get("JAVA_API_BASE_URL", "http://localhost:8080/api")

# MCP 服务监听配置
MCP_HOST = "127.0.0.1"
MCP_PORT = int(os.environ.get("MCP_PORT", "18000"))
MCP_PATH = "/mcp"