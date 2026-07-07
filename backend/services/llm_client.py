import os
from typing import Any, Dict, List


def get_llm_config() -> Dict[str, str]:
    return {
        "provider": os.getenv("LLM_PROVIDER", "").strip(),
        "model": os.getenv("LLM_MODEL", "").strip(),
        "api_key": os.getenv("LLM_API_KEY", "").strip(),
    }


def is_llm_configured() -> bool:
    config = get_llm_config()
    return bool(config["provider"] and config["model"] and config["api_key"])


def generate_structured_answer(
    question: str,
    context: Dict[str, List[Dict[str, Any]]],
) -> Dict[str, Any]:
    raise NotImplementedError(
        "LLM integration is not enabled yet. Use rule_agent_answer for now."
    )
