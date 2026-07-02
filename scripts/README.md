# 图谱数据脚本说明

本目录包含图谱数据处理脚本，主要用于把四张 CSV 转换为后端可读取的知识图谱 JSON。

当前数据源以最新 `main` 分支中的 `data/*.csv` 为准，不使用历史 PR 中的旧版样例数据。

## 1. 生成 graph.json

脚本：

```bash
python scripts/convert_csv_to_graph.py --output backend/data/graph.json --overwrite-graph
```

输入文件：

```text
data/entities.csv
data/relations.csv
data/evidence.csv
data/assessments.csv
```

输出文件：

```text
backend/data/graph.json
```

生成后的 JSON 默认包含三类数据：

```text
nodes        图谱节点，来自 entities.csv
edges        节点关系，来自 relations.csv
evidence     证据来源，来自 evidence.csv
```

`data/assessments.csv` 当前单独保留，不写入默认 `graph.json`。后续 Agent 需要读取分析判断时，可以再接入该表。

脚本会自动检查：

```text
必要字段是否存在
ID 是否重复
关系 source / target 是否存在于 entities.csv
证据 related_entity_ids 是否存在于 entities.csv
所有 evidence_ids 是否存在于 evidence.csv
```

如果后续需要临时验证 `assessments.csv` 并写入 JSON，可以使用：

```bash
python scripts/convert_csv_to_graph.py --output backend/data/graph.json --overwrite-graph --include-assessments
```

如果数据有问题，脚本会输出中文错误，例如：

```text
错误：证据表关联了不存在的实体：
证据 ev_027 第 28 行：related_entity_id segment_switch 不存在于 entities.csv
```

## 2. 导出图谱 SVG

脚本：

```bash
python scripts/render_graph_svg.py
```

默认读取：

```text
backend/data/graph.json
```

默认输出：

```text
docs/graph_overview.svg
```

该 SVG 是基于 `graph.json` 的静态导出，便于快速查看当前图谱结构。前端页面仍然可以使用 `backend/data/graph.json` 做交互式展示。

## 推荐运行顺序

```bash
python scripts/convert_csv_to_graph.py --output backend/data/graph.json --overwrite-graph
python scripts/render_graph_svg.py
```
