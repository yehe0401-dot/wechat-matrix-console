"""Pre-write deep source fetcher (zero-cost local httpx extractor).
Fetches public article body text from topic source_url so the writer receives
concrete facts, timelines, quotes, and numbers instead of thin headlines.
Strictly respects HTTP errors / anti-bot gates (graceful skip, never bypasses)."""
from __future__ import annotations

import hashlib
import html
import re
from typing import Any

import httpx

from src.db import get_cache, set_cache

MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_6 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.6 Mobile/15E148 Safari/604.1"
)

SKIP_HOSTS = (
    "douyin.com",
    "v.douyin.com",
    "bilibili.com",
    "b23.tv",
    "s.weibo.com",
    "m.weibo.cn",
    "baidu.com/s",
    "m.baidu.com/s",
)

BOILERPLATE_HINTS = (
    "版权所有",
    "免责声明",
    "ICP备",
    "下载客户端",
    "打开APP",
    "扫描二维码",
    "点击关注",
    "登录后查看",
    "请输入验证码",
    "人机验证",
    "安全验证",
    "相关推荐",
    "猜你喜欢",
    "举报反馈",
)


def _strip_html_to_paragraphs(raw_html: str) -> list[str]:
    if not raw_html:
        return []
    # Remove non-content blocks
    cleaned = re.sub(r"(?is)<(script|style|noscript|svg|iframe|header|footer|nav|aside)[^>]*>.*?</\1>", "\n", raw_html)
    # Extract paragraph/article chunks first
    chunks = re.findall(r"(?is)<(?:p|div|li|blockquote|h2|h3)[^>]*>(.*?)</(?:p|div|li|blockquote|h2|h3)>", cleaned)
    paras: list[str] = []
    seen: set[str] = set()
    for ch in chunks:
        # Skip chunks that still hold nested block tags (outer wrapper divs)
        if re.search(r"(?i)<(?:div|table|ul|ol|section|article)\b", ch):
            continue
        text = re.sub(r"(?is)<[^>]+>", "", ch)
        text = html.unescape(text)
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) < 20 or len(text) > 500:
            continue
        if any(bad in text for bad in BOILERPLATE_HINTS):
            continue
        # Must contain meaningful Chinese or alphanumeric content
        if len(re.findall(r"[\u4e00-\u9fff]", text)) < 10:
            continue
        norm = text[:40]
        if norm in seen:
            continue
        seen.add(norm)
        paras.append(text)
        if len(paras) >= 14:
            break
    return paras


def fetch_source_article_text(url: str, max_chars: int = 1600) -> dict[str, Any]:
    """Fetch and extract clean body paragraphs from a public news/article URL (cached 6h)."""
    url = (url or "").strip()
    if not url or not url.startswith(("http://", "https://")):
        return {"ok": False, "url": url, "text": "", "chars": 0, "reason": "no_url"}
    low = url.lower()
    if any(h in low for h in SKIP_HOSTS):
        return {"ok": False, "url": url, "text": "", "chars": 0, "reason": "search_or_video_page"}

    ckey = "deep_src:" + hashlib.md5(url.encode("utf-8")).hexdigest()
    cached = get_cache(ckey)
    if cached is not None:
        return {"ok": bool(cached), "url": url, "text": cached, "chars": len(cached), "cached": True}

    try:
        with httpx.Client(
            timeout=8.0,
            follow_redirects=True,
            headers={
                "User-Agent": MOBILE_UA,
                "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh;q=0.9",
            },
        ) as client:
            resp = client.get(url)
            if resp.status_code != 200:
                set_cache(ckey, "", 3600)
                return {"ok": False, "url": url, "text": "", "chars": 0, "reason": f"http_{resp.status_code}"}
            ct = (resp.headers.get("content-type") or "").lower()
            if "html" not in ct and "text" not in ct:
                set_cache(ckey, "", 3600)
                return {"ok": False, "url": url, "text": "", "chars": 0, "reason": "non_html"}
            raw = resp.text[:350_000]
            if any(k in raw[:4000] for k in ("验证码", "人机验证", "安全验证", "wappass.baidu.com")):
                set_cache(ckey, "", 3600)
                return {"ok": False, "url": url, "text": "", "chars": 0, "reason": "verification_gate"}
    except Exception as exc:
        return {"ok": False, "url": url, "text": "", "chars": 0, "reason": str(exc)[:80]}

    paras = _strip_html_to_paragraphs(raw)
    joined = "\n".join(paras)[:max_chars].strip()
    set_cache(ckey, joined, 6 * 3600)
    return {"ok": bool(joined), "url": url, "text": joined, "chars": len(joined), "cached": False}


def enrich_topics_for_writing(topics: list[dict[str, Any]], max_per_topic: int = 1200) -> dict[str, Any]:
    """Fetch primary source snippets for selected topics to enrich writer context."""
    blocks: list[str] = []
    fetched_count = 0
    total_chars = 0
    for t in topics[:3]:
        url = (t.get("source_url") or "").strip()
        if not url:
            continue
        res = fetch_source_article_text(url, max_chars=max_per_topic)
        if res.get("ok") and res.get("text"):
            fetched_count += 1
            total_chars += res["chars"]
            blocks.append(f"【原报道摘录｜{t.get('title', '')[:28]}｜来源：{url}】\n{res['text']}")
    return {
        "fetched_count": fetched_count,
        "total_chars": total_chars,
        "context_text": "\n\n".join(blocks),
    }
