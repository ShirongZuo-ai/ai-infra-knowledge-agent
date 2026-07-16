import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from dataclasses import dataclass
from datetime import datetime, timezone
from html import unescape
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, quote, quote_plus, urlparse

import httpx

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None


DEFAULT_WEB_SEARCH_MAX_RESULTS = 5
DEFAULT_WEB_SEARCH_CONNECT_TIMEOUT_SECONDS = 5.0
DEFAULT_WEB_SEARCH_REQUEST_TIMEOUT_SECONDS = 8.0
DEFAULT_WEB_SEARCH_TOTAL_TIMEOUT_SECONDS = 12.0
DEFAULT_WEB_SEARCH_MIN_RESULTS = 3

if load_dotenv:
    load_dotenv()


class WebSearchError(RuntimeError):
    pass


@dataclass
class WebSearchRunResult:
    sources: List[Dict[str, Any]]
    status: str
    attempts: List[Dict[str, Any]]
    elapsed_ms: int
    timed_out: bool = False


class WebSearchProvider:
    name = "base"

    def search(self, query: str, max_results: int = DEFAULT_WEB_SEARCH_MAX_RESULTS) -> List[Dict[str, Any]]:
        raise NotImplementedError


class WebSearchProviderChain(WebSearchProvider):
    name = "fallback_chain"

    def __init__(self, providers: List[WebSearchProvider]) -> None:
        self.providers = providers

    def search(self, query: str, max_results: int = DEFAULT_WEB_SEARCH_MAX_RESULTS) -> List[Dict[str, Any]]:
        result = self.search_many([query], max_results=max_results)
        if result.sources:
            return result.sources
        raise WebSearchError(_attempts_summary(result.attempts) or "all providers failed")

    def search_many(
        self,
        queries: List[str],
        max_results: int = DEFAULT_WEB_SEARCH_MAX_RESULTS,
        min_results: Optional[int] = None,
        total_timeout_seconds: Optional[float] = None,
    ) -> WebSearchRunResult:
        return search_with_budget(
            self.providers,
            queries,
            max_results=max_results,
            min_results=min_results,
            total_timeout_seconds=total_timeout_seconds,
        )


class BraveSearchProvider(WebSearchProvider):
    name = "brave"

    def __init__(self, api_key: str, timeout_seconds: Optional[float] = None) -> None:
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds or _web_search_request_timeout()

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
                timeout=httpx.Timeout(
                    self.timeout_seconds,
                    connect=_web_search_connect_timeout(self.timeout_seconds),
                ),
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
        self.timeout_seconds = timeout_seconds or _web_search_request_timeout()

    def search(self, query: str, max_results: int = DEFAULT_WEB_SEARCH_MAX_RESULTS) -> List[Dict[str, Any]]:
        if not query.strip():
            return []

        try:
            response = httpx.get(
                "https://duckduckgo.com/html/",
                params={"q": query},
                headers={"User-Agent": "ai-infra-knowledge-agent/1.0"},
                timeout=httpx.Timeout(
                    self.timeout_seconds,
                    connect=_web_search_connect_timeout(self.timeout_seconds),
                ),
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
        self.timeout_seconds = timeout_seconds or _web_search_request_timeout()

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
                timeout=httpx.Timeout(
                    self.timeout_seconds,
                    connect=_web_search_connect_timeout(self.timeout_seconds),
                ),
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


def search_with_budget(
    providers: List[WebSearchProvider],
    queries: List[str],
    max_results: int = DEFAULT_WEB_SEARCH_MAX_RESULTS,
    min_results: Optional[int] = None,
    total_timeout_seconds: Optional[float] = None,
) -> WebSearchRunResult:
    start = time.monotonic()
    min_needed = min_results if min_results is not None else _web_search_min_results()
    total_budget = total_timeout_seconds if total_timeout_seconds is not None else _web_search_total_timeout()
    clean_queries = [query.strip() for query in queries if query.strip()]
    if not providers or not clean_queries or total_budget <= 0:
        return WebSearchRunResult([], "degraded", [], 0, timed_out=total_budget <= 0)

    primary = providers[:1]
    fallback = providers[1:]
    attempts: List[Dict[str, Any]] = []
    sources: List[Dict[str, Any]] = []
    timed_out = False

    primary_result = _run_provider_group(
        primary,
        clean_queries,
        max_results=max_results,
        deadline=start + total_budget,
        stop_after_results=max(min_needed, 1),
    )
    attempts.extend(primary_result.attempts)
    sources = _dedupe_sources(sources + primary_result.sources)[:max_results]
    timed_out = timed_out or primary_result.timed_out

    if len(sources) < min_needed and fallback and not timed_out:
        fallback_result = _run_provider_group(
            fallback,
            clean_queries,
            max_results=max_results,
            deadline=start + total_budget,
            stop_after_results=max_results,
        )
        attempts.extend(fallback_result.attempts)
        sources = _dedupe_sources(sources + fallback_result.sources)[:max_results]
        timed_out = timed_out or fallback_result.timed_out

    elapsed_ms = int((time.monotonic() - start) * 1000)
    if timed_out and not sources:
        status = "timeout"
    elif len(sources) >= min_needed:
        status = "success"
    elif sources:
        status = "partial"
    else:
        status = "degraded"
    return WebSearchRunResult(sources, status, attempts, elapsed_ms, timed_out=timed_out)


def _run_provider_group(
    providers: List[WebSearchProvider],
    queries: List[str],
    max_results: int,
    deadline: float,
    stop_after_results: int,
) -> WebSearchRunResult:
    attempts: List[Dict[str, Any]] = []
    sources: List[Dict[str, Any]] = []
    pending = {}
    timed_out = False
    cancelled_pending = False
    started = time.monotonic()
    max_workers = max(1, min(len(providers) * len(queries), 8))
    executor = ThreadPoolExecutor(max_workers=max_workers)
    try:
        for provider in providers:
            for query in queries:
                pending[executor.submit(_search_provider_once, provider, query, max_results)] = (
                    _provider_label(provider),
                    query,
                )

        while pending:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                timed_out = True
                break
            done, _ = wait(pending, timeout=remaining, return_when=FIRST_COMPLETED)
            if not done:
                timed_out = True
                break
            for future in done:
                pending.pop(future, None)
                try:
                    attempt, results = future.result()
                except Exception as exc:
                    provider_name, query = pending.get(future, ("unknown", ""))
                    attempt = _attempt(provider_name, query, "error", 0, 0, exc)
                    results = []
                attempts.append(attempt)
                sources = _dedupe_sources(sources + results)[:max_results]
            if len(sources) >= stop_after_results:
                cancelled_pending = bool(pending)
                break
    finally:
        for future in pending:
            future.cancel()
        executor.shutdown(wait=False, cancel_futures=True)

    pending_status = "timeout" if timed_out else "cancelled" if cancelled_pending else "cancelled"
    for future, (provider_name, query) in pending.items():
        attempts.append(_attempt(provider_name, query, pending_status, 0, int((time.monotonic() - started) * 1000)))
    elapsed_ms = int((time.monotonic() - started) * 1000)
    status = "timeout" if timed_out and not sources else "partial" if sources else "degraded"
    if len(sources) >= stop_after_results:
        status = "success"
    return WebSearchRunResult(sources, status, attempts, elapsed_ms, timed_out=timed_out)


def _search_provider_once(
    provider: WebSearchProvider,
    query: str,
    max_results: int,
) -> tuple:
    start = time.monotonic()
    provider_name = _provider_label(provider)
    try:
        results = _dedupe_sources(provider.search(query, max_results=max_results))[:max_results]
    except Exception as exc:
        elapsed_ms = int((time.monotonic() - start) * 1000)
        status = "timeout" if _is_timeout_error(exc) else "error"
        return _attempt(provider_name, query, status, 0, elapsed_ms, exc), []
    elapsed_ms = int((time.monotonic() - start) * 1000)
    status = "success" if results else "empty"
    return _attempt(provider_name, query, status, len(results), elapsed_ms), results


def _provider_label(provider: WebSearchProvider) -> str:
    name = getattr(provider, "name", provider.__class__.__name__)
    language = getattr(provider, "language", "")
    return f"{name}_{language}" if language else str(name)


def _attempt(
    provider_name: str,
    query: str,
    status: str,
    result_count: int,
    elapsed_ms: int,
    error: Optional[BaseException] = None,
) -> Dict[str, Any]:
    item: Dict[str, Any] = {
        "provider": provider_name,
        "status": status,
        "result_count": result_count,
        "elapsed_ms": elapsed_ms,
        "query": query[:160],
    }
    if error:
        item["error_type"] = error.__class__.__name__
        item["error"] = _safe_error_message(error)
    return item


def _safe_error_message(error: BaseException) -> str:
    message = str(error)
    brave_key = os.getenv("BRAVE_SEARCH_API_KEY", "").strip()
    if brave_key:
        message = message.replace(brave_key, "[redacted]")
    return message[:240]


def _is_timeout_error(error: BaseException) -> bool:
    text = f"{error.__class__.__name__} {error}".lower()
    return "timeout" in text or "timed out" in text


def _attempts_summary(attempts: List[Dict[str, Any]]) -> str:
    parts = []
    for item in attempts[:8]:
        provider = item.get("provider", "provider")
        status = item.get("status", "error")
        count = item.get("result_count", 0)
        elapsed = item.get("elapsed_ms", 0)
        error_type = item.get("error_type")
        suffix = f", {error_type}" if error_type else ""
        parts.append(f"{provider}: {status}, results={count}, elapsed_ms={elapsed}{suffix}")
    return " | ".join(parts)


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
        title = str(item.get("title") or "").strip()
        if not _is_real_http_url(url) or url in seen:
            continue
        if not title and not str(url).strip():
            continue
        seen.add(url)
        results.append(item)
    return results


def _clean_html(value: str) -> str:
    text = re.sub(r"<.*?>", "", value, flags=re.DOTALL)
    return re.sub(r"\s+", " ", unescape(text)).strip()


def _web_search_request_timeout() -> float:
    raw_value = os.getenv(
        "WEB_SEARCH_REQUEST_TIMEOUT_SECONDS",
        os.getenv("WEB_SEARCH_TIMEOUT_SECONDS", str(DEFAULT_WEB_SEARCH_REQUEST_TIMEOUT_SECONDS)),
    ).strip()
    try:
        return float(raw_value)
    except ValueError:
        return DEFAULT_WEB_SEARCH_REQUEST_TIMEOUT_SECONDS


def _web_search_connect_timeout(total_timeout_seconds: float) -> float:
    raw_value = os.getenv(
        "WEB_SEARCH_CONNECT_TIMEOUT_SECONDS",
        str(DEFAULT_WEB_SEARCH_CONNECT_TIMEOUT_SECONDS),
    ).strip()
    try:
        connect_timeout = float(raw_value)
    except ValueError:
        connect_timeout = DEFAULT_WEB_SEARCH_CONNECT_TIMEOUT_SECONDS
    return min(connect_timeout, total_timeout_seconds)


def _web_search_total_timeout() -> float:
    raw_value = os.getenv(
        "WEB_SEARCH_TOTAL_TIMEOUT_SECONDS",
        str(DEFAULT_WEB_SEARCH_TOTAL_TIMEOUT_SECONDS),
    ).strip()
    try:
        return float(raw_value)
    except ValueError:
        return DEFAULT_WEB_SEARCH_TOTAL_TIMEOUT_SECONDS


def _web_search_min_results() -> int:
    raw_value = os.getenv("WEB_SEARCH_MIN_RESULTS", str(DEFAULT_WEB_SEARCH_MIN_RESULTS)).strip()
    try:
        return max(1, int(raw_value))
    except ValueError:
        return DEFAULT_WEB_SEARCH_MIN_RESULTS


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
