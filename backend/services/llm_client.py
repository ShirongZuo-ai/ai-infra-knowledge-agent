import os
import json
import re
from typing import Any, Dict

import httpx

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None


DEFAULT_PROVIDER = "deepseek"
DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-v4-pro"
DEFAULT_TIMEOUT_SECONDS = 90.0
DEFAULT_MAX_TOKENS = 2000

if load_dotenv:
    load_dotenv()


class LLMJSONParseError(ValueError):
    def __init__(self, content: str, finish_reason: str = ""):
        self.finish_reason = finish_reason
        self.raw_content_length = len(content or "")
        self.raw_content_preview_200 = _preview(content, 200)
        self.raw_content_preview_500 = _preview(content, 500)
        self.raw_content_tail_500 = _tail(content, 500)
        reason = "DeepSeek 输出被 max_tokens 截断。" if finish_reason == "length" else "DeepSeek 返回内容不是合法 JSON。"
        super().__init__(_format_parse_error(reason, self))


def get_llm_config() -> Dict[str, Any]:
    return {
        "provider": os.getenv("LLM_PROVIDER", DEFAULT_PROVIDER).strip(),
        "base_url": os.getenv("LLM_BASE_URL", DEFAULT_BASE_URL).strip().rstrip("/"),
        "model": os.getenv("LLM_MODEL", DEFAULT_MODEL).strip(),
        "api_key": os.getenv("LLM_API_KEY", "").strip(),
        "timeout_seconds": _get_timeout_seconds(),
        "max_tokens": _get_max_tokens(),
    }


def is_llm_configured() -> bool:
    config = get_llm_config()
    return bool(config["provider"] and config["base_url"] and config["model"] and config["api_key"])


def generate_structured_answer(
    question: str,
    context: Dict[str, Any],
) -> Dict[str, Any]:
    config = get_llm_config()
    if config["provider"].lower() != "deepseek":
        raise ValueError(f"Unsupported LLM_PROVIDER: {config['provider']}")
    if not config["base_url"]:
        raise ValueError("LLM_BASE_URL is not configured.")
    if not config["model"]:
        raise ValueError("LLM_MODEL is not configured.")
    if not config["api_key"]:
        raise ValueError("LLM_API_KEY is not configured. Set it in your local .env or shell environment.")

    payload = {
        "model": config["model"],
        "messages": [
            {
                "role": "system",
                "content": (
                    "你不是普通聊天机器人，而是一个依赖产业知识图谱进行分析的 AI 基建产业链 Agent。"
                    "你的价值不在于复述常识，而在于识别产业链位置、解释实体关系、使用证据支撑判断，"
                    "并在有 assessments 支持时分析利润池、控制点和风险。"
                    "所有事实判断必须依据用户提供的 graph_context 中的 entities、relations、evidence 和 assessments。"
                    "利润池和控制点分析必须优先依据 assessments；如果 assessments 不足，不得依靠常识编造确定性结论。"
                    "market_opportunity 表示市场空间或机会，不等同于严格利润池；entry_barriers、domestic_substitution、cooperation_value 也不能统称为控制点。"
                    "scope=segment 表示该分析判断来自产业环节继承，不是目标节点的直接评估，回答中要区分。"
                    "business_value 是后端基于 assessments 计算出的商业价值评分对象；不得修改其中的 score、grade、confidence，不得重新计算分数。"
                    "profit_pool 只能使用 graph_context.profit_pool 中后端返回的结构化结果；不得新增利润池节点，不得把 upstream_profit_pool 或 related_profit_pool 写成当前企业自身利润池。"
                    "不得修改 value_level、scope、inherited_from、status；不得将 NVIDIA、GPU、Blackwell、Rubin 的利润直接归属于戴尔等下游企业。"
                    "技术性能、融资、部署数量、估值或主体集中度不能单独证明高利润池；若 status 不是已验证，只能使用候选、初步判断、待验证等措辞。"
                    "不要编造不存在的实体、关系、证据、市场规模、市场份额或毛利率。"
                    "不得编造 ROI、投资收益率、未来三年准确市场份额、利润率或具体市场规模；上下文没有就必须说明信息不足。"
                    "你必须只输出一个 JSON object，不要输出 Markdown，不要输出解释文字，不要使用 ```json 代码块。"
                    "只输出小 JSON，不要输出 entities、relations、evidence、assessments 的完整数组，不要复制上下文原文。"
                    "answer_type 必须使用中文枚举之一：产业链定位、关系查询、证据查询、控制点分析、利润池分析、综合产业分析、商业价值分析、决策推理。"
                    "简单定位问题直接回答即可，不要强行输出利润池或控制点。"
                    "当问题要求综合分析、商业价值、战略价值、投资价值、进入机会、为什么重要、竞争优势、控制点或利润池时，应综合使用定位、上下游、证据和 assessments。"
                    "普通 answer 不超过 180 字；综合产业分析 answer 控制在 250 到 450 个汉字。"
                    "profit_pool、control_points、risks 每项不超过 30 字且最多 3 项。"
                    "profit_pool、control_points、risks 没有上下文依据时必须返回空数组。"
                    "JSON 字段只能包含 answer_type、answer、profit_pool、control_points、risks、limitations。"
                    "如果上下文缺少证据，必须在 limitations 中说明。"
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "question": question,
                        "graph_context": context,
                        "output_requirement": (
                            "最终答案必须是可直接 json.loads 解析的 JSON 对象。"
                            "只返回 answer_type、answer、profit_pool、control_points、risks、limitations。"
                            "不要返回 entities、relations、evidence、assessments。"
                            "如果 graph_context.business_value 存在，必须引用其 score、grade、confidence 组织结论，但不得改写这些数值。"
                            "如果 graph_context.profit_pool 存在，必须保持其中 scope、inherited_from、status 语义；没有返回的利润池不得自行补充。"
                            "简单问题 answer 不超过 180 字；综合产业分析 answer 控制在 250 到 450 个汉字。"
                            "profit_pool/control_points/risks 每项不超过 30 字，最多 3 项；没有依据时返回空数组。"
                        ),
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        "temperature": 0.2,
        "max_tokens": config["max_tokens"],
        "thinking": {"type": "disabled"},
        "response_format": {"type": "json_object"},
    }

    try:
        response = httpx.post(
            f"{config['base_url']}/chat/completions",
            headers={
                "Authorization": f"Bearer {config['api_key']}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=config["timeout_seconds"],
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise RuntimeError(f"DeepSeek request failed: {exc}") from exc

    data = response.json()
    choice = data.get("choices", [{}])[0]
    finish_reason = choice.get("finish_reason", "")
    content = choice.get("message", {}).get("content", "")
    if not content:
        raise RuntimeError(
            "DeepSeek response did not include message content. "
            f"finish_reason={finish_reason} raw_content_length=0 raw_content_preview= raw_content_tail="
        )
    if finish_reason == "length":
        raise LLMJSONParseError(content, finish_reason=finish_reason)

    parsed = parse_json_from_llm_content(content, finish_reason=finish_reason)

    if not isinstance(parsed, dict):
        raise RuntimeError("DeepSeek response JSON must be an object.")
    return parsed


def parse_json_from_llm_content(content: str, finish_reason: str = "") -> Dict[str, Any]:
    if not content or not content.strip():
        raise LLMJSONParseError(content, finish_reason=finish_reason)

    stripped = content.strip()
    try:
        parsed = json.loads(stripped)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    unfenced = _strip_json_fence(stripped)
    if unfenced != stripped:
        try:
            parsed = json.loads(unfenced)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

    parsed = _raw_decode_first_json_object(stripped)
    if isinstance(parsed, dict):
        return parsed

    raise LLMJSONParseError(content, finish_reason=finish_reason)


def _strip_json_fence(content: str) -> str:
    match = re.fullmatch(r"```(?:json|JSON)?\s*(.*?)\s*```", content, re.DOTALL)
    if match:
        return match.group(1).strip()
    return content


def _raw_decode_first_json_object(content: str) -> Any:
    start = content.find("{")
    if start == -1:
        return None
    decoder = json.JSONDecoder()
    while start != -1:
        try:
            parsed, _ = decoder.raw_decode(content[start:])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            start = content.find("{", start + 1)
    return None


def _preview(content: str, limit: int) -> str:
    return (content or "").replace("\n", "\\n")[:limit]


def _tail(content: str, limit: int) -> str:
    return (content or "").replace("\n", "\\n")[-limit:]


def _format_parse_error(reason: str, error: LLMJSONParseError) -> str:
    return (
        f"{reason}"
        f" finish_reason={error.finish_reason or 'unknown'}"
        f" raw_content_length={error.raw_content_length}"
        f" raw_content_preview={error.raw_content_preview_500}"
        f" raw_content_tail={error.raw_content_tail_500}"
    )


def _get_timeout_seconds() -> float:
    raw_value = os.getenv("LLM_TIMEOUT_SECONDS", str(DEFAULT_TIMEOUT_SECONDS)).strip()
    try:
        return float(raw_value)
    except ValueError:
        return DEFAULT_TIMEOUT_SECONDS


def _get_max_tokens() -> int:
    raw_value = os.getenv("LLM_MAX_TOKENS", str(DEFAULT_MAX_TOKENS)).strip()
    try:
        return int(raw_value)
    except ValueError:
        return DEFAULT_MAX_TOKENS
