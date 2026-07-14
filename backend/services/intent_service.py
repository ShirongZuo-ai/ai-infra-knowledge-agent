"""LLM 意图识别与实体链接(问答管道 v2 的前置步骤)。

设计原则
- 一次轻量 DeepSeek 调用:输入问题+图谱实体名单,输出 {intent, entities, pair}。
  实体名单随 prompt 下发,让模型做"别名→图谱标准名"的链接(英伟达→NVIDIA)。
- 防幻觉:模型输出的实体必须能被 GraphAnalyzer.resolve 解析,解析不出的丢弃。
- 永不拖垮主流程:开关关闭 / 未配置 / 调用失败 / 输出不合法,一律返回 None,
  调用方回退到词表分类(现状行为),系统不会比 v1 更差。
- 结果按问题缓存:演示彩排过的问题第二次免调用。
"""

import json
import os
from functools import lru_cache
from typing import Any, Dict, List, Optional

import httpx

from backend.services.graph_analysis import get_analyzer
from backend.services.llm_client import get_llm_config, is_llm_configured

# 意图白名单:模型输出不在此列 → 视为解析失败,回退词表。
INTENT_VALUES = {
    "定位",
    "关系",
    "影响",
    "商业价值",
    "利润池",
    "控制点",
    "风险",
    "证据",
    "结构",
    "综合",
}

_SYSTEM_PROMPT = (
    "你是产业知识图谱问答系统的意图解析器,只做解析不做回答。"
    "只输出一个 JSON 对象,不要输出其他任何文字,格式:"
    '{"intent": "...", "entities": ["..."], "pair": ["...", "..."]}。'
    "intent 必须取以下之一:定位|关系|影响|商业价值|利润池|控制点|风险|证据|结构|综合。"
    "判断规则:问某主体是什么/在哪个环节→定位;问两个主体之间的关联→关系,并把两个主体填入 pair;"
    "问某主体出事/断供/停产/被制裁会波及谁→影响;问值不值得合作/收购/投资、商业价值→商业价值;"
    "问利润/赚钱/利润池→利润池;问卡脖子/垄断/话语权/控制点→控制点;问风险→风险;"
    "问资料来源/证据→证据;问产业链怎么划分/有哪些环节→结构;多维度综合评估→综合。"
    "entities:从 entity_catalog 名单中挑出问题涉及的主体名(必须原样照抄名单中的写法,最多3个);"
    "问题里是别名(如'英伟达')时,输出名单里的标准名(如'NVIDIA');名单里没有的不要输出。"
    "pair 仅在 intent=关系 且明确涉及两个主体时填写,否则为空数组。"
)


def _intent_enabled() -> bool:
    return os.getenv("QA_INTENT_LLM", "1").strip().lower() not in {"0", "false", "off"}


def _entity_catalog() -> List[str]:
    analyzer = get_analyzer()
    return sorted({n.get("name", "") for n in analyzer.nodes.values() if n.get("name")})


def _llm_parse(question: str) -> Dict[str, Any]:
    config = get_llm_config()
    payload = {
        "model": config["model"],
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {
                "role": "user",
                "content": json.dumps(
                    {"question": question, "entity_catalog": _entity_catalog()},
                    ensure_ascii=False,
                ),
            },
        ],
        "temperature": 0,
        "max_tokens": 200,
        "thinking": {"type": "disabled"},
        "response_format": {"type": "json_object"},
    }
    response = httpx.post(
        f"{config['base_url']}/chat/completions",
        headers={
            "Authorization": f"Bearer {config['api_key']}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=min(float(config["timeout_seconds"]), 30.0),
    )
    response.raise_for_status()
    content = response.json()["choices"][0]["message"]["content"]
    return json.loads(content)


@lru_cache(maxsize=256)
def analyze(question: str) -> Optional[Dict[str, Any]]:
    """解析问题意图与实体。失败/关闭时返回 None,调用方回退词表分类。

    返回:{"intent": str, "entity_ids": [id...], "pair_ids": [id, id] | []}
    """
    question = (question or "").strip()
    if not question or not _intent_enabled() or not is_llm_configured():
        return None
    try:
        raw = _llm_parse(question)
    except Exception:
        return None

    intent = str(raw.get("intent", "")).strip()
    if intent not in INTENT_VALUES:
        return None

    analyzer = get_analyzer()

    def link(names: Any, limit: int) -> List[str]:
        ids: List[str] = []
        if not isinstance(names, list):
            return ids
        for name in names[:limit]:
            node_id = analyzer.resolve(str(name))
            if node_id and node_id not in ids:
                ids.append(node_id)
        return ids

    entity_ids = link(raw.get("entities"), 3)
    pair_ids = link(raw.get("pair"), 2)
    return {
        "intent": intent,
        "entity_ids": entity_ids,
        "pair_ids": pair_ids if len(pair_ids) == 2 else [],
    }
