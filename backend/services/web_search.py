import os
import re
from datetime import datetime, timezone
from html import unescape
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, quote_plus, urlparse

import httpx


DEFAULT_WEB_SEARCH_MAX_RESULTS = 5
DEFAULT_WEB_SEARCH_TIMEOUT_SECONDS = 8.0


class WebSearchError(RuntimeError):
    pass


class WebSearchProvider:
    def search(self, query: str, max_results: int = DEFAULT_WEB_SEARCH_MAX_RESULTS) -> List[Dict[str, Any]]:
        raise NotImplementedError


class DuckDuckGoLiteSearchProvider(WebSearchProvider):
    """Small no-key search provider used only as optional web supplement."""

    def __init__(self, timeout_seconds: Optional[float] = None) -> None:
        self.timeout_seconds = timeout_seconds or _web_search_timeout()

    def search(self, query: str, max_results: int = DEFAULT_WEB_SEARCH_MAX_RESULTS) -> List[Dict[str, Any]]:
        if not query.strip():
            return []

        try:
            response = httpx.get(
                "https://duckduckgo.com/html/",
                params={"q": query},
                headers={"User-Agent": "ai-infra-knowledge-agent/1.0"},
                timeout=httpx.Timeout(self.timeout_seconds, connect=min(3.0, self.timeout_seconds)),
                follow_redirects=True,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise WebSearchError(f"web search failed: {exc}") from exc

        return _parse_duckduckgo_html(response.text, query, max_results)


def get_default_web_search_provider() -> WebSearchProvider:
    return DuckDuckGoLiteSearchProvider()


def _parse_duckduckgo_html(html: str, query: str, max_results: int) -> List[Dict[str, Any]]:
    accessed_at = datetime.now(timezone.utc).isoformat()
    blocks = re.findall(
        r'<a[^>]+class="result__a"[^>]+href="(?P<href>[^"]+)"[^>]*>(?P<title>.*?)</a>.*?'
        r'<a[^>]+class="result__snippet"[^>]*>(?P<snippet>.*?)</a>',
        html,
        flags=re.DOTALL,
    )
    results: List[Dict[str, Any]] = []
    seen_urls = set()
    for href, title, snippet in blocks:
        url = _normalize_result_url(unescape(href))
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)
        parsed = urlparse(url)
        results.append(
            {
                "title": _clean_html(title)[:180],
                "url": url,
                "domain": parsed.netloc,
                "snippet": _clean_html(snippet)[:500],
                "published_at": None,
                "accessed_at": accessed_at,
                "query": query,
            }
        )
        if len(results) >= max_results:
            break
    return results


def _normalize_result_url(href: str) -> str:
    parsed = urlparse(href)
    if parsed.path == "/l/":
        target = parse_qs(parsed.query).get("uddg", [""])[0]
        return target
    if parsed.scheme in {"http", "https"}:
        return href
    return ""


def _clean_html(value: str) -> str:
    text = re.sub(r"<.*?>", "", value, flags=re.DOTALL)
    return re.sub(r"\s+", " ", unescape(text)).strip()


def _web_search_timeout() -> float:
    raw_value = os.getenv("WEB_SEARCH_TIMEOUT_SECONDS", str(DEFAULT_WEB_SEARCH_TIMEOUT_SECONDS)).strip()
    try:
        return float(raw_value)
    except ValueError:
        return DEFAULT_WEB_SEARCH_TIMEOUT_SECONDS


def build_market_entry_search_queries(limitations: List[str], candidate_names: List[str]) -> List[str]:
    candidates = " ".join(candidate_names[:3])
    base = [
        f"AI 基建 新进入者 {candidates} 市场 进入壁垒 风险",
        f"AI infrastructure market entry {quote_plus(candidates)} profit pool control points",
    ]
    if any("利润池" in item for item in limitations):
        base.append(f"AI 基建 {candidates} 利润池 毛利 控制点")
    if any("上游" in item or "依赖" in item for item in limitations):
        base.append(f"AI 基建 {candidates} 供应链 依赖 风险")
    return base[:5]
