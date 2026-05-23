import asyncio
import json
import httpx
from bs4 import BeautifulSoup
from langchain_core.messages import HumanMessage, SystemMessage
from app.llm.client import llm_client
from app.llm.prompts import TOPIC_FILTER_PROMPT


async def fetch_weibo_hot() -> list[dict]:
    """抓取微博热搜"""
    url = "https://weibo.com/ajax/side/hotSearch"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    }
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(url, headers=headers, timeout=10)
            data = resp.json()
            items = []
            for item in data.get("data", {}).get("realtime", [])[:20]:
                word = item.get("word", "")
                if word:
                    items.append({
                        "title": word,
                        "source": "weibo",
                        "url": f"https://s.weibo.com/weibo?q={word}",
                        "hot_score": item.get("num", 0),
                    })
            return items
    except Exception:
        return []


async def fetch_zhihu_hot() -> list[dict]:
    """抓取知乎热榜"""
    url = "https://www.zhihu.com/api/v3/feed/topstory/hot-lists/total?limit=20"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(url, headers=headers, timeout=10)
            data = resp.json()
            items = []
            for item in data.get("data", [])[:20]:
                target = item.get("target", {})
                items.append({
                    "title": target.get("title", ""),
                    "source": "zhihu",
                    "url": target.get("url", ""),
                    "hot_score": target.get("hot", 0),
                })
            return items
    except Exception:
        return []


async def fetch_all_hot_topics() -> list[dict]:
    """并行抓取所有平台热点"""
    weibo, zhihu = await asyncio.gather(
        fetch_weibo_hot(),
        fetch_zhihu_hot(),
    )
    return weibo + zhihu


async def generate_debate_topics() -> list[dict]:
    """抓取热点 + AI筛选生成辩论议题"""
    hot_list = await fetch_all_hot_topics()
    if not hot_list:
        return []

    hot_text = "\n".join([
        f"- [{i['source']}] {i['title']}" for i in hot_list[:30]
    ])

    llm = llm_client.get_llm(temperature=0.7)
    prompt = TOPIC_FILTER_PROMPT.format(hot_list=hot_text)

    response = llm.invoke([
        SystemMessage(content="你是一个专业的辩论议题策划人，只输出JSON，不输出其他内容。"),
        HumanMessage(content=prompt),
    ])

    content = response.content.strip()
    json_start = content.find("[")
    json_end = content.rfind("]") + 1
    if json_start >= 0 and json_end > json_start:
        try:
            topics = json.loads(content[json_start:json_end])
            for t in topics:
                t["source"] = "ai_generated"
                t["source_url"] = ""
            return topics
        except json.JSONDecodeError:
            pass

    return []
