# AI 基建产业链知识图谱前端

基于 Vite、Vue 3、TypeScript、Element Plus 和 ECharts 的企业级 Demo 工作台。前端只通过后端 API 获取数据，不直接读取 `backend/data/graph.json`。

## 技术栈

- Vite：开发服务器和构建工具
- Vue 3：组合式 API
- TypeScript：类型约束
- Element Plus：基础 UI 组件
- ECharts：关系网络图谱展示

## 目录结构

```text
src/api/          后端接口封装
src/components/   可复用业务组件
src/composables/  页面状态与业务组合逻辑
src/config/       应用配置和枚举映射
src/styles/       全局样式
src/types/        接口与图谱类型定义
src/utils/        数据格式化和图谱工具
src/views/        页面级组件
```

## 本地启动

先启动后端：

```bash
cd ..
python3 -m uvicorn backend.app:app --host 127.0.0.1 --port 8000 --reload
```

再启动前端：

```bash
cd frontend
npm install
npm run dev
```

默认前端地址是 `http://127.0.0.1:5173`。

## 接口配置

默认通过 Vite 代理访问 `/api`，代理目标是 `http://127.0.0.1:8000`。如需修改后端地址，复制 `.env.example` 为 `.env.local`：

```bash
VITE_API_BASE_URL=http://127.0.0.1:8000
```

## 已接入接口

- `GET /api/health`：后端状态和数据数量
- `GET /api/graph`：完整图谱数据
- `GET /api/node/{node_id}`：节点详情、上下游、证据
- `GET /api/search?q=关键词`：关键词搜索
- `POST /api/ask`：规则版 Agent 问答

## 构建检查

```bash
npm run type-check
npm run build
```
