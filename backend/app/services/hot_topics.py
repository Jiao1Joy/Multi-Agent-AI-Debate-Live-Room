import asyncio
import json
import traceback
import httpx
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
    except Exception as e:
        print(f"[hot_topics] fetch_weibo_hot error: {e}")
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
    except Exception as e:
        print(f"[hot_topics] fetch_zhihu_hot error: {e}")
        return []


async def fetch_all_hot_topics() -> list[dict]:
    """并行抓取所有平台热点"""
    weibo, zhihu = await asyncio.gather(
        fetch_weibo_hot(),
        fetch_zhihu_hot(),
    )
    return weibo + zhihu


FALLBACK_TOPIC_PROMPT = """你是一个辩论议题策划人。请生成3个适合大众辩论的有争议性话题。
话题应涵盖科技、社会、文化等不同领域。

只需输出JSON数组，格式：
[{"title": "...", "background": "...", "pro_position": "...", "con_position": "..."}]

要求：
- title: 辩论标题（20字以内）
- background: 背景摘要（100字以内）
- pro_position: 正方立场（一句话）
- con_position: 反方立场（一句话）"""


async def generate_debate_topics() -> list[dict]:
    """抓取热点 + AI筛选生成辩论议题；如果抓取失败，LLM直接生成"""
    hot_list = await fetch_all_hot_topics()
    llm = llm_client.get_llm(temperature=0.7)

    if hot_list:
        hot_text = "\n".join([
            f"- [{i['source']}] {i['title']}" for i in hot_list[:30]
        ])
        prompt = TOPIC_FILTER_PROMPT.format(hot_list=hot_text)
    else:
        print("[hot_topics] No hot topics from web, using fallback prompt")
        prompt = FALLBACK_TOPIC_PROMPT

    try:
        response = await llm.ainvoke([
            SystemMessage(content="你是一个专业的辩论议题策划人，只输出JSON，不输出其他内容。"),
            HumanMessage(content=prompt),
        ])
    except Exception as e:
        print(f"[hot_topics] LLM ainvoke error: {e}")
        traceback.print_exc()
        return []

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
        except json.JSONDecodeError as e:
            print(f"[hot_topics] JSON parse error: {e}")
            print(f"[hot_topics] Raw content: {content[:500]}")
    else:
        print(f"[hot_topics] No JSON array found in response: {content[:500]}")

    return []
