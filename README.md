# ai-infra-knowledge-agent
AI Infra Knowledge Agent 项目文件说明

README.md
用于说明项目的基本结构、各文件夹和文件的作用，方便组员了解仓库内容。

backend/
后端代码文件夹，主要存放后端接口、Agent 问答逻辑、图谱数据读取和搜索功能相关代码。

backend/app.py
后端主程序入口。后续会在这里启动 FastAPI 服务，并提供图谱查询、搜索、Agent 问答等接口。

backend/requirements.txt
后端 Python 依赖文件。后续如果需要安装 FastAPI、uvicorn 等依赖，会写在这个文件里。

backend/data/
后端运行时直接读取的数据文件夹。这里的数据一般是整理好的、可以被后端程序直接使用的数据。

backend/data/graph.json
后端直接读取的知识图谱数据文件。它通常由 entities.csv、relations.csv、evidence.csv 整理生成，供后端接口和 Agent 使用。

backend/services/
后端功能模块文件夹。用于把不同功能拆分成独立文件，避免所有代码都写在 app.py 里。

backend/services/graph_loader.py
图谱数据读取模块。负责加载 graph.json，并向其他后端功能提供 nodes、edges、evidence 等数据。

backend/services/search_service.py
搜索功能模块。负责根据关键词搜索企业、技术、产业环节、关系等内容。

backend/services/qa_service.py
Agent 问答模块。负责根据用户问题，从图谱数据和证据中查找相关内容，并生成结构化回答。

frontend/
前端代码文件夹。后续用于存放网页 Demo，包括知识图谱可视化、搜索框、节点详情面板、Agent 问答界面等。

data/
项目原始结构化数据文件夹。主要用于存放团队整理出来的实体、关系、证据三类数据。

data/entities.csv
实体表。用于记录产业链中的企业、技术、产品、产业环节、政策、资本、客户等实体。

data/relations.csv
关系表。用于记录实体之间的关系，例如供应、依赖、合作、竞争、投资、政策影响等。

data/evidence.csv
证据表。用于记录每条实体或关系对应的资料来源，例如官网、年报、新闻、研报、政策文件等。

data/assessments.csv
分析表。存放分析判断，如利润池、进入壁垒、控制点强度。

docs/
项目文档文件夹。用于存放接口说明、Agent 技术方案、阶段总结、汇报材料等文档。

docs/API接口说明.md
后端 API 接口说明文档。用于说明前端如何调用后端接口、需要传什么参数、后端返回什么格式。

docs/Agent技术方案.md
Agent 技术方案文档。用于说明 Agent 的整体流程、输入输出格式、如何检索图谱、如何引用证据、后续如何扩展。
docs/schema说明_v2.md
数据表字段说明。本文档用于统一 AI 基建产业链知识图谱的数据结构、实体颗粒度、关系定义、证据支撑和分析判断方式。

## 第三周：新进入者战略决策分析

本周新增聚焦场景：企业新进入 AI 基建产业链时，判断优先进入哪个细分环节、为什么、进入条件、关键控制点、主要风险和下一步行动。

### 后端运行

```bash
python3 -m pip install -r backend/requirements.txt
python3 scripts/convert_csv_to_graph.py
python3 -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

健康检查：

```bash
curl http://127.0.0.1:8000/api/health
```

第三周接口：

```bash
curl -X POST http://127.0.0.1:8000/api/decision-analysis \
  -H "Content-Type: application/json" \
  -d '{
    "question": "一家具有软件开发和系统集成能力、预算中等的企业，准备进入 AI 基建产业链，应该优先进入哪个环节？",
    "retrieval_mode": "graph_only",
    "constraints": {
      "company_capabilities": ["软件开发", "系统集成"],
      "budget_level": "medium",
      "risk_preference": "balanced",
      "time_horizon": "medium"
    }
  }'
```

`retrieval_mode` 可选：

| 值 | 含义 |
|---|---|
| `graph_only` | 只使用本地图谱、关系、evidence 和 assessments |
| `graph_web` | 先使用图谱生成决策骨架，再检索互联网补充；失败时自动降级为 `graph_only` |

### 前端运行

```bash
cd frontend
npm install
npm run dev
```

打开 Vite 输出的本地地址后，在主工作台选择“战略决策”tab。默认演示问题为：

> 一家具有软件开发和系统集成能力、预算中等的企业，准备进入 AI 基建产业链，应该优先进入哪个环节？

### 配置

`.env.example` 提供本地配置模板。不要提交真实 API Key。

| 配置 | 用途 |
|---|---|
| `LLM_*` | 可选 DeepSeek 结构化生成，未配置或失败时使用后端 fallback |
| `BRAVE_SEARCH_API_KEY` | 可选 Brave Search Key；配置后 `graph_web` 优先使用 Brave |
| `WEB_SEARCH_CONNECT_TIMEOUT_SECONDS` | `graph_web` 单个 provider 连接/TLS 握手超时，默认 5 秒 |
| `WEB_SEARCH_REQUEST_TIMEOUT_SECONDS` | `graph_web` 单个 provider 请求/读取超时，默认 8 秒 |
| `WEB_SEARCH_TOTAL_TIMEOUT_SECONDS` | `graph_web` 外部检索阶段全局时间预算，默认 12 秒 |
| `WEB_SEARCH_MIN_RESULTS` | Brave 结果达到该数量时跳过 fallback，默认 3 |
| `VITE_API_BASE_URL` | 前端请求后端地址，见 `frontend/.env.example` |

### 验证命令

```bash
python3 -m compileall backend
python3 -m unittest discover backend/tests
cd frontend && npm run type-check && npm run build
```
