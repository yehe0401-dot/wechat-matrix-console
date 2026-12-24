from __future__ import annotations

import asyncio
import re
from datetime import datetime
from typing import Any
from urllib.parse import quote
import httpx

from src.config import get_hot_api_base
from src.db import get_cache, set_cache

MOBILE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9",
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9",
}


async def _get_mobile_first(
    client: httpx.AsyncClient,
    mobile_url: str,
    pc_url: str | None = None,
    timeout: float = 7.0,
) -> tuple[httpx.Response, str]:
    """Try mobile endpoint/headers first; fall back to PC endpoint/headers if unavailable."""
    try:
        r = await client.get(mobile_url, headers=MOBILE_HEADERS, timeout=timeout)
        if r.status_code == 200 and r.text.strip():
            # Guard against JSON APIs returning parameter error with HTTP 200
            if '"parameter err"' not in r.text and '"status":"fail"' not in r.text:
                return r, "mobile"
    except Exception:
        pass
    target = pc_url or mobile_url
    r2 = await client.get(target, headers=HEADERS, timeout=timeout)
    r2.raise_for_status()
    return r2, "pc_fallback"


def _strip_html(raw: str) -> str:
    if not raw:
        return ""
    txt = re.sub(r"<[^>]+>", " ", str(raw))
    return re.sub(r"\s+", " ", txt).strip()


def _fix_img(url: Any) -> str:
    s = str(url or "").strip()
    if not s:
        return ""
    if s.startswith("//"):
        return "https:" + s
    if s.startswith("http://"):
        return "https://" + s[7:]
    return s if s.startswith("https://") else ""


def _fmt_heat(val: Any) -> str:
    if val is None or val == "":
        return "热议"
    try:
        n = int(float(str(val).replace(",", "").strip()))
        return f"{n / 10000:.1f}万" if n >= 10000 else f"{n}"
    except Exception:
        return str(val).strip()[:18]


async def _enrich_zhihu_answers(client: httpx.AsyncClient, qid: Any) -> str:
    if not qid:
        return ""
    try:
        r = await client.get(
            f"https://api.zhihu.com/questions/{qid}/answers?limit=2&include=content,voteup_count",
            headers=HEADERS,
            timeout=4.5,
        )
        if r.status_code != 200:
            return ""
        snippets = []
        for a in (r.json().get("data") or [])[:2]:
            votes = a.get("voteup_count", 0)
            txt = _strip_html(a.get("content") or a.get("excerpt") or "")[:200]
            if txt:
                snippets.append(f"高赞回答({votes}赞)：{txt}")
        return " || ".join(snippets)
    except Exception:
        return ""


async def _fetch_zhihu(client: httpx.AsyncClient) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    src_name = "知乎热榜"
    try:
        resp, mode = await _get_mobile_first(
            client,
            "https://api.zhihu.com/topstory/hot-list?limit=16",
            "https://api.zhihu.com/topstory/hot-list?limit=16",
            timeout=7.0,
        )
        rows = resp.json().get("data") or []
        items: list[dict[str, Any]] = []
        for idx, r in enumerate(rows[:12]):
            target = r.get("target") or {}
            title = (target.get("title") or "").strip()
            if not title:
                continue
            qid = target.get("id")
            q_desc = _strip_html(target.get("excerpt") or "")
            children = r.get("children") or []
            thumb = _fix_img(children[0].get("thumbnail")) if children and isinstance(children[0], dict) else ""
            ans_text = await _enrich_zhihu_answers(client, qid) if idx < 6 else ""
            combined = " || ".join(x for x in [q_desc, ans_text] if x)
            items.append({
                "title": title,
                "platform_pool": "知乎",
                "source_name": src_name,
                "source_url": f"https://www.zhihu.com/question/{qid}" if qid else "https://www.zhihu.com/billboard",
                "cover_image": thumb,
                "raw_heat": (r.get("detail_text") or "热议").replace("热度", "").strip(),
                "raw_excerpt": combined[:1200],
                "board_rank": len(items) + 1,
            })
        return {"source": src_name, "ok": len(items) > 0, "count": len(items), "note": "含高赞回答"}, items
    except Exception as exc:
        return {"source": src_name, "ok": False, "count": 0, "note": str(exc)[:40]}, []


async def _fetch_qq_news(client: httpx.AsyncClient) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    src_name = "腾讯深读"
    try:
        resp, mode = await _get_mobile_first(
            client,
            "https://i.news.qq.com/gw/event/hot_ranking_list?offset=0&page_size=18",
            "https://i.news.qq.com/gw/event/pc_hot_ranking_list?offset=0&page_size=18",
            timeout=7.0,
        )
        idlist = resp.json().get("idlist") or []
        newslist = idlist[0].get("newslist", []) if idlist else []
        items: list[dict[str, Any]] = []
        for r in newslist[1:13]:
            title = (r.get("title") or r.get("longtitle") or "").strip()
            if not title:
                continue
            abstract = _strip_html(r.get("nlpContentAbstract") or r.get("abstract") or r.get("shareDoc") or "")
            thumbs = r.get("thumbnails_big") or r.get("thumbnails_qqnews") or r.get("thumbnails") or []
            img = _fix_img(r.get("miniProShareImage") or (thumbs[0] if isinstance(thumbs, list) and thumbs else ""))
            reads = r.get("readCount") or (r.get("hotEvent") or {}).get("hotScore") or ""
            items.append({
                "title": title,
                "platform_pool": "头条百度新浪",
                "source_name": src_name,
                "source_url": r.get("url") or r.get("surl") or "",
                "cover_image": img,
                "raw_heat": f"{_fmt_heat(reads)}阅读" if reads else "热点",
                "raw_excerpt": abstract[:1200],
                "board_rank": len(items) + 1,
            })
        return {"source": src_name, "ok": len(items) > 0, "count": len(items), "note": "含全文摘要"}, items
    except Exception as exc:
        return {"source": src_name, "ok": False, "count": 0, "note": str(exc)[:40]}, []


async def _fetch_thepaper(client: httpx.AsyncClient) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    src_name = "澎湃新闻"
    try:
        resp, mode = await _get_mobile_first(
            client,
            "https://cache.thepaper.cn/contentapi/wwwIndex/rightSidebar",
            timeout=7.0,
        )
        rows = (resp.json().get("data") or {}).get("hotNews") or []
        items: list[dict[str, Any]] = []
        for r in rows[:10]:
            title = (r.get("name") or "").strip()
            if not title:
                continue
            cid = r.get("contId")
            tags = " / ".join(t.get("tag", "") for t in (r.get("tagList") or []) if t.get("tag"))
            praise = r.get("praiseTimes") or r.get("interactionNum") or ""
            node_name = ((r.get("nodeInfo") or {}).get("name") or "").strip()
            desc = " · ".join(x for x in [f"栏目：{node_name}" if node_name else "", f"看点：{tags}" if tags else ""] if x)
            items.append({
                "title": title,
                "platform_pool": "头条百度新浪",
                "source_name": src_name,
                "source_url": f"https://www.thepaper.cn/newsDetail_forward_{cid}" if cid else "",
                "cover_image": _fix_img(r.get("pic") or r.get("sharePic")),
                "raw_heat": f"{_fmt_heat(praise)}赞" if praise else "深度",
                "raw_excerpt": desc,
                "board_rank": len(items) + 1,
            })
        return {"source": src_name, "ok": len(items) > 0, "count": len(items), "note": "民生深度"}, items
    except Exception as exc:
        return {"source": src_name, "ok": False, "count": 0, "note": str(exc)[:40]}, []


async def _fetch_baidu(client: httpx.AsyncClient) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    src_name = "百度热搜"
    try:
        def _extract_rows(resp_json: dict[str, Any]) -> list[dict[str, Any]]:
            cards = (resp_json.get("data") or {}).get("cards") or []
            content = cards[0].get("content", []) if cards else []
            return content[0]["content"] if (content and isinstance(content[0], dict) and isinstance(content[0].get("content"), list)) else content

        # Fetch mobile (wise) as authoritative ranking order; fall back cleanly to pc if wise fails
        wise_res, pc_res = await asyncio.gather(
            client.get("https://top.baidu.com/api/board?platform=wise&tab=realtime", headers=MOBILE_HEADERS, timeout=7.0),
            client.get("https://top.baidu.com/api/board?platform=pc&tab=realtime", headers=HEADERS, timeout=7.0),
            return_exceptions=True,
        )
        use_pc_only = isinstance(wise_res, Exception) or wise_res.status_code != 200
        if use_pc_only:
            if isinstance(pc_res, Exception):
                raise pc_res
            pc_res.raise_for_status()
            wise_rows = _extract_rows(pc_res.json())
        else:
            wise_rows = _extract_rows(wise_res.json())

        pc_by_title: dict[str, dict[str, Any]] = {}
        if not isinstance(pc_res, Exception) and pc_res.status_code == 200:
            for pr in _extract_rows(pc_res.json()):
                w = (pr.get("word") or pr.get("query") or "").strip()
                if w:
                    pc_by_title[w] = pr

        items: list[dict[str, Any]] = []
        for r in wise_rows[:20]:
            if r.get("isTop"):
                continue
            title = (r.get("word") or r.get("query") or "").strip()
            if not title:
                continue
            pc_match = pc_by_title.get(title) or {}
            hot_score = r.get("hotScore") or pc_match.get("hotScore")
            img_url = _fix_img(r.get("img") or pc_match.get("img"))
            desc_txt = _strip_html(r.get("desc") or pc_match.get("desc") or "")
            items.append({
                "title": title,
                "platform_pool": "头条百度新浪",
                "source_name": src_name,
                "source_url": r.get("url") or r.get("rawUrl") or pc_match.get("url") or "https://top.baidu.com/board?tab=realtime",
                "cover_image": img_url,
                "raw_heat": _fmt_heat(hot_score) if hot_score else "实时热议",
                "raw_excerpt": desc_txt,
                "board_rank": len(items) + 1,
            })
            if len(items) >= 15:
                break
        note = "PC兜底" if use_pc_only else "移动榜+摘要补全"
        return {"source": src_name, "ok": len(items) > 0, "count": len(items), "note": note}, items
    except Exception as exc:
        return {"source": src_name, "ok": False, "count": 0, "note": str(exc)[:40]}, []


async def _fetch_toutiao(client: httpx.AsyncClient) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    src_name = "今日头条"
    try:
        resp, mode = await _get_mobile_first(
            client,
            "https://www.toutiao.com/hot-event/hot-board/?origin=toutiao_m",
            "https://www.toutiao.com/hot-event/hot-board/?origin=toutiao_pc",
            timeout=7.0,
        )
        rows = resp.json().get("data") or []
        items: list[dict[str, Any]] = []
        for r in rows[:12]:
            title = (r.get("Title") or "").strip()
            if not title:
                continue
            img = _fix_img((r.get("Image") or {}).get("url"))
            items.append({
                "title": title,
                "platform_pool": "头条百度新浪",
                "source_name": src_name,
                "source_url": r.get("Url") or "",
                "cover_image": img,
                "raw_heat": _fmt_heat(r.get("HotValue")),
                "raw_excerpt": _strip_html(r.get("LabelDesc") or ""),
                "board_rank": len(items) + 1,
            })
        return {"source": src_name, "ok": len(items) > 0, "count": len(items), "note": "含热点配图"}, items
    except Exception as exc:
        return {"source": src_name, "ok": False, "count": 0, "note": str(exc)[:40]}, []


async def _fetch_sspai(client: httpx.AsyncClient) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    src_name = "小红书·生活精选"
    try:
        resp, mode = await _get_mobile_first(
            client,
            "https://sspai.com/api/v1/article/tag/page/get?limit=12&offset=0&tag=%E7%83%AD%E9%97%A8%E6%96%87%E7%AB%A0&released=false",
            timeout=7.0,
        )
        rows = resp.json().get("data") or []
        items: list[dict[str, Any]] = []
        for r in rows[:10]:
            title = (r.get("title") or "").strip()
            if not title:
                continue
            banner = (r.get("banner") or "").strip()
            img = banner if banner.startswith("http") else (f"https://cdn.sspai.com/{banner}" if banner else "")
            aid = r.get("id")
            items.append({
                "title": title,
                "platform_pool": "小红书",
                "source_name": src_name,
                "source_url": f"https://sspai.com/post/{aid}" if aid else "https://sspai.com",
                "cover_image": _fix_img(img),
                "raw_heat": f"{r.get('like_count', 0)}赞 · {r.get('comment_count', 0)}评",
                "raw_excerpt": _strip_html(r.get("summary") or ""),
                "board_rank": len(items) + 1,
            })
        return {"source": src_name, "ok": len(items) > 0, "count": len(items), "note": "长文导语与封面"}, items
    except Exception as exc:
        return {"source": src_name, "ok": False, "count": 0, "note": str(exc)[:40]}, []


async def _fetch_bilibili(client: httpx.AsyncClient) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    src_name = "B站热门"
    try:
        resp, mode = await _get_mobile_first(
            client,
            "https://api.bilibili.com/x/web-interface/popular?ps=12&pn=1",
            timeout=7.0,
        )
        rows = ((resp.json().get("data") or {}).get("list")) or []
        items: list[dict[str, Any]] = []
        for r in rows[:10]:
            title = (r.get("title") or "").strip()
            if not title:
                continue
            stat = r.get("stat") or {}
            rcmd = ((r.get("rcmd_reason") or {}).get("content") or "").strip()
            desc = _strip_html(r.get("desc") or "")
            tname = (r.get("tname") or "").strip()
            bvid = r.get("bvid") or ""
            excerpt = " · ".join(x for x in [f"分区：{tname}" if tname else "", f"热评看点：{rcmd}" if rcmd else "", desc if desc and desc != "-" else ""] if x)
            items.append({
                "title": title,
                "platform_pool": "抖音",
                "source_name": src_name,
                "source_url": f"https://www.bilibili.com/video/{bvid}" if bvid else "https://www.bilibili.com",
                "cover_image": _fix_img(r.get("pic")),
                "raw_heat": f"{_fmt_heat(stat.get('view', 0))}播放",
                "raw_excerpt": excerpt[:600],
                "board_rank": len(items) + 1,
            })
        return {"source": src_name, "ok": len(items) > 0, "count": len(items), "note": "青年文化"}, items
    except Exception as exc:
        return {"source": src_name, "ok": False, "count": 0, "note": str(exc)[:40]}, []


async def _fetch_newsnow_source(
    client: httpx.AsyncClient,
    source_id: str,
    pool: str,
    display_name: str,
    limit: int = 12,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    try:
        resp, mode = await _get_mobile_first(
            client,
            f"https://newsnow.busiyi.world/api/s?id={source_id}&latest",
            timeout=7.0,
        )
        rows = resp.json().get("items") or []
        items: list[dict[str, Any]] = []
        for r in rows[:limit]:
            title = (r.get("title") or "").strip()
            if not title:
                continue
            extra = r.get("extra") or {}
            info = _strip_html(extra.get("hover") or "")
            items.append({
                "title": title,
                "platform_pool": pool,
                "source_name": display_name,
                "source_url": r.get("mobileUrl") or r.get("url") or "",
                "cover_image": "",
                "raw_heat": str(extra.get("info") or "热议")[:18],
                "raw_excerpt": info[:600],
                "board_rank": len(items) + 1,
            })
        return {"source": display_name, "ok": len(items) > 0, "count": len(items), "note": "实时热榜"}, items
    except Exception as exc:
        return {"source": display_name, "ok": False, "count": 0, "note": str(exc)[:40]}, []


async def _fetch_zhihu_topsearch_once_daily(client: httpx.AsyncClient) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Optional once-per-day unauthenticated supplement from Zhihu top_search. Never retries on verification."""
    src_name = "知乎热榜·热搜词"
    today_str = datetime.now().strftime("%Y-%m-%d")
    if get_cache("zhihu_topsearch_last_date") == today_str:
        return {"source": src_name, "ok": True, "count": 0, "note": "今日已抓取一次（低频保护跳过）"}, []

    # Mark today's attempt BEFORE requesting so verification/40352 is never retried the same day.
    set_cache("zhihu_topsearch_last_date", today_str, 86400)
    try:
        resp = await client.get("https://api.zhihu.com/search/top_search", headers=HEADERS, timeout=6.0)
        if resp.status_code != 200:
            return {"source": src_name, "ok": False, "count": 0, "note": f"HTTP {resp.status_code}（今日不再重试）"}, []
        data = resp.json()
        if data.get("error"):
            code = (data.get("error") or {}).get("code", "")
            return {"source": src_name, "ok": False, "count": 0, "note": f"触发验证({code})，今日已跳过不重试"}, []
        words = ((data.get("top_search") or {}).get("words")) or []
        items: list[dict[str, Any]] = []
        for w in words[:10]:
            q = (w.get("display_query") or w.get("query") or "").strip()
            if not q or len(q) < 2:
                continue
            items.append({
                "title": q,
                "platform_pool": "知乎",
                "source_name": "知乎热榜",
                "source_url": f"https://www.zhihu.com/search?type=content&q={quote(q)}",
                "cover_image": "",
                "raw_heat": "热搜词",
                "raw_excerpt": f"知乎每日热搜词补充（{today_str}），点击查看原文搜索结果。",
                "board_rank": 20 + len(items),
            })
        return {"source": src_name, "ok": len(items) > 0, "count": len(items), "note": "每日1次补充"}, items
    except Exception as exc:
        return {"source": src_name, "ok": False, "count": 0, "note": f"{str(exc)[:30]}（今日不再重试）"}, []


async def fetch_all_hot_topics() -> dict[str, Any]:
    hot_api_base = get_hot_api_base()
    async with httpx.AsyncClient(follow_redirects=True, verify=False) as client:
        tasks = [
            _fetch_zhihu(client),
            _fetch_zhihu_topsearch_once_daily(client),
            _fetch_newsnow_source(client, "weibo", "微博", "微博热搜", limit=12),
            _fetch_sspai(client),
            _fetch_newsnow_source(client, "douyin", "抖音", "抖音热榜", limit=12),
            _fetch_bilibili(client),
            _fetch_qq_news(client),
            _fetch_thepaper(client),
            _fetch_baidu(client),
            _fetch_toutiao(client),
            _fetch_newsnow_source(client, "tieba", "小红书", "贴吧热议", limit=10),
            _fetch_newsnow_source(client, "wallstreetcn-hot", "知乎", "商业财经", limit=10),
            _fetch_newsnow_source(client, "ithome", "知乎", "科技数码", limit=10),
        ]
        if hot_api_base:
            tasks.append(_fetch_newsnow_source(client, "xiaohongshu", "小红书", "小红书热榜", limit=10))
        results = await asyncio.gather(*tasks, return_exceptions=True)

    all_items: list[dict[str, Any]] = []
    statuses: list[dict[str, Any]] = []
    for res in results:
        if isinstance(res, Exception):
            continue
        st, arr = res
        statuses.append(st)
        all_items.extend(arr)

    return {"items": all_items, "sources": statuses, "mode": "multi_channel_12"}
