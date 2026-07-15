import os
import re
from datetime import datetime, timezone
from html import unescape
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, quote, quote_plus, urlparse

import httpx


DEFAULT_WEB_SEARCH_MAX_RESULTS = 5
DEFAULT_WEB_SEARCH_TIMEOUT_SECONDS = 8.0


class WebSearchError(RuntimeError):
    pass


class WebSearchProvider:
    name = "base"

    def search(self, query: str, max_results: int = DEFAULT_WEB_SEARCH_MAX_RESULTS) -> List[Dict[str, Any]]:
        raise NotImplementedError


class WebSearchProviderChain(WebSearchProvider):
    name = "fallback_chain"

    def __init__(self, providers: List[WebSearchProvider]) -> None:
        self.providers = providers

    def search(self, query: str, max_results: int = DEFAULT_WEB_SEARCH_MAX_RESULTS) -> List[Dict[str, Any]]:
        failures = []
        for provider in self.providers:
            provider_name = getattr(provider, "name", provider.__class__.__name__)
            try:
                results = provider.search(query, max_results=max_results)
            except Exception as exc:
                failures.append(f"{provider_name}: {exc}")
                continue
            if results:
                return _dedupe_sources(results)[:max_results]
            failures.append(f"{provider_name}: returned 0 results")
        raise WebSearchError("all providers failed: " + " | ".join(failures))


class BraveSearchProvider(WebSearchProvider):
    name = "brave"

    def __init__(self, api_key: str, timeout_seconds: Optional[float] = None) -> None:
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds or _web_search_timeout()

    def search(self, query: str, max_results: int = DEFAULT_WEB_SEARCH_MAX_RESULTS) -> List[Dict[str, Any]]:
        if not query.strip():
            return []
        try:
            response = httpx.get(
                "https://api.search.brave.com/res/v1/web/search",
                params={"q": query, "count": min(max_results, 10), "search_lang": "zh-hans"},
                headers={
                    "Accept": "application/json",
                    "Accept-Encoding": "gzip",
                    "X-Subscription-Token": self.api_key,
                },
                timeout=httpx.Timeout(self.timeout_seconds, connect=min(3.0, self.timeout_seconds)),
                follow_redirects=True,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise WebSearchError(f"brave request failed: {exc}") from exc

        accessed_at = datetime.now(timezone.utc).isoformat()
        items = response.json().get("web", {}).get("results", [])
        results = []
        for item in items:
            url = item.get("url")
            if not _is_real_http_url(url):
                continue
            parsed = urlparse(url)
            results.append(
                {
                    "title": str(item.get("title") or parsed.netloc)[:180],
                    "url": url,
                    "domain": parsed.netloc,
                    "snippet": _clean_html(str(item.get("description") or ""))[:500],
                    "published_at": item.get("age"),
                    "accessed_at": accessed_at,
                    "query": query,
                    "provider": self.name,
                }
            )
            if len(results) >= max_results:
                break
        return results


class DuckDuckGoLiteSearchProvider(WebSearchProvider):
    """Small no-key search provider used only as optional web supplement."""

    name = "duckduckgo_lite"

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


class WikipediaSearchProvider(WebSearchProvider):
    """No-key fallback provider that returns stable article URLs instead of fabricating sources."""

    name = "wikipedia"

    def __init__(self, language: str = "zh", timeout_seconds: Optional[float] = None) -> None:
        self.language = language
        self.timeout_seconds = timeout_seconds or _web_search_timeout()

    def search(self, query: str, max_results: int = DEFAULT_WEB_SEARCH_MAX_RESULTS) -> List[Dict[str, Any]]:
        if not query.strip():
            return []
        endpoint = f"https://{self.language}.wikipedia.org/w/api.php"
        try:
            response = httpx.get(
                endpoint,
                params={
                    "action": "query",
                    "list": "search",
                    "srsearch": query,
                    "format": "json",
                    "utf8": 1,
                    "srlimit": min(max_results, 10),
                },
                headers={"User-Agent": "ai-infra-knowledge-agent/1.0"},
                timeout=httpx.Timeout(self.timeout_seconds, connect=min(3.0, self.timeout_seconds)),
                follow_redirects=True,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise WebSearchError(f"wikipedia {self.language} request failed: {exc}") from exc

        accessed_at = datetime.now(timezone.utc).isoformat()
        results = []
        for item in response.json().get("query", {}).get("search", []):
            title = str(item.get("title") or "").strip()
            if not title:
                continue
            url = f"https://{self.language}.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}"
            parsed = urlparse(url)
            results.append(
                {
                    "title": title[:180],
                    "url": url,
                    "domain": parsed.netloc,
                    "snippet": _clean_html(str(item.get("snippet") or ""))[:500],
                    "published_at": None,
                    "accessed_at": accessed_at,
                    "query": query,
                    "provider": self.name,
                }
            )
            if len(results) >= max_results:
                break
        return results


def get_default_web_search_provider() -> WebSearchProvider:
    providers: List[WebSearchProvider] = []
    brave_key = os.getenv("BRAVE_SEARCH_API_KEY", "").strip()
    if brave_key:
        providers.append(BraveSearchProvider(brave_key))
    providers.extend(
        [
            DuckDuckGoLiteSearchProvider(),
            WikipediaSearchProvider("zh"),
            WikipediaSearchProvider("en"),
        ]
    )
    return WebSearchProviderChain(providers)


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
                "provider": "duckduckgo_lite",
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


def _is_real_http_url(url: Any) -> bool:
    if not isinstance(url, str):
        return False
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _dedupe_sources(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen = set()
    results = []
    for item in items:
        url = item.get("url")
        if not _is_real_http_url(url) or url in seen:
            continue
        seen.add(url)
        results.append(item)
    return results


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
