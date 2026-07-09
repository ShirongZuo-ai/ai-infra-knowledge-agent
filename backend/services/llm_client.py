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
                    "你是 AI 基建产业链知识图谱问答 Agent。"
                    "只能基于用户提供的 graph_context 回答，不要编造不存在的实体、关系、证据或判断。"
                    "你必须只输出一个 JSON object，不要输出 Markdown，不要输出解释文字，不要使用 ```json 代码块。"
                    "只输出小 JSON，不要输出 entities、relations、evidence、assessments 的完整数组，不要复制上下文原文。"
                    "answer_type 必须使用中文枚举之一：产业链定位、关系查询、证据查询、控制点分析、利润池分析、决策推理。"
                    "answer 不超过 120 字，profit_pool、control_points、risks 每项不超过 30 字且最多 3 项。"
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
                            "answer 不超过 120 字；profit_pool/control_points/risks 每项不超过 30 字，最多 3 项；没有依据时返回空数组。"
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
