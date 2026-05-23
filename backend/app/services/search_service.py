from duckduckgo_search import DDGS


def search_web(query: str, max_results: int = 5) -> list[dict]:
    """使用 DuckDuckGo 搜索，返回结果列表"""
    try:
        with DDGS() as ddgs:
            results = []
            for r in ddgs.text(query, max_results=max_results):
                results.append({
                    "title": r.get("title", ""),
                    "url": r.get("href", ""),
                    "snippet": r.get("body", ""),
                })
            return results
    except Exception:
        return [{"title": "搜索失败", "url": "", "snippet": "DuckDuckGo 搜索不可用，请检查网络"}]
