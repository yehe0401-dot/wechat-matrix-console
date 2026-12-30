from __future__ import annotations

import asyncio
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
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


ITHOME_AD_KEYWORDS = (
    "大促",
    "领券",
    "低过多多",
    "券后",
    "立减",
    "包邮",
    "京东京造",
    "卤蛋",
    "咸蛋",
    "好价",
    "元起：",
    "元入手",
    "直降",
    "补贴后",
    "天猫超市",
    "拼多多百亿补贴",
)


def _extract_first_img_from_html(raw: str) -> str:
    if not raw:
        return ""
    m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', raw, re.I)
    return _fix_img(m.group(1)) if m else ""


def _fmt_rss_time(pub_date: str) -> str:
    if not pub_date:
        return "早间"
    m = re.search(r"(\d{2}:\d{2})", pub_date)
    return m.group(1) if m else "早间"


async def _fetch_36kr_morning(client: httpx.AsyncClient) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """36Kr 《8点1氪》 + 早间商业科技深度 & 快讯 (public web gateway)."""
    src_name = "36氪·8点1氪"
    ts = int(time.time() * 1000)
    items: list[dict[str, Any]] = []
    seen_titles: set[str] = set()
    try:
        r_news, r_flash = await asyncio.gather(
            client.post(
                "https://gateway.36kr.com/api/mis/nav/ifm/subNav/flow",
                headers=HEADERS,
                json={
                    "partner_id": "web",
                    "timestamp": ts,
                    "param": {"subnavType": 1, "subnavNick": "web_news", "pageSize": 25, "pageEvent": 0, "siteId": 1, "platformId": 2},
                },
                timeout=8.0,
            ),
            client.post(
                "https://gateway.36kr.com/api/mis/nav/newsflash/flow",
                headers=HEADERS,
                json={
                    "partner_id": "web",
                    "timestamp": ts,
                    "param": {"pageSize": 18, "pageEvent": 0, "siteId": 1, "platformId": 2},
                },
                timeout=8.0,
            ),
            return_exceptions=True,
        )

        morning_hits: list[dict[str, Any]] = []
        regular_hits: list[dict[str, Any]] = []

        if not isinstance(r_news, Exception) and r_news.status_code == 200:
            for row in ((r_news.json().get("data") or {}).get("itemList") or []):
                tm = row.get("templateMaterial") or row
                title = (tm.get("widgetTitle") or "").strip()
                if not title or title in seen_titles:
                    continue
                seen_titles.add(title)
                iid = tm.get("itemId") or row.get("itemId") or ""
                summary = _strip_html(tm.get("summary") or tm.get("widgetContent") or "")
                img = _fix_img(tm.get("widgetImage") or "")
                pub_ms = tm.get("publishTime") or 0
                pub_tag = "8点1氪" if ("8点1氪" in title or "早报" in title) else "深度资讯"
                if pub_ms:
                    try:
                        dt = datetime.fromtimestamp(int(pub_ms) / 1000, tz=timezone(timedelta(hours=8)))
                        pub_tag = f"{'8点1氪 · ' if '8点1氪' in title else ''}{dt.strftime('%H:%M')}"
                    except Exception:
                        pass
                rec = {
                    "title": title,
                    "platform_pool": "知乎",
                    "source_name": src_name,
                    "source_url": f"https://36kr.com/p/{iid}" if iid else "https://36kr.com",
                    "cover_image": img,
                    "raw_heat": pub_tag,
                    "raw_excerpt": summary[:600],
                    "board_rank": 1,
                }
                if "8点1氪" in title or "早报" in title or "氪星晚报" in title:
                    morning_hits.append(rec)
                else:
                    regular_hits.append(rec)

        if not isinstance(r_flash, Exception) and r_flash.status_code == 200:
            for row in ((r_flash.json().get("data") or {}).get("itemList") or [])[:12]:
                tm = row.get("templateMaterial") or row
                title = (tm.get("widgetTitle") or "").strip()
                if not title or title in seen_titles:
                    continue
                seen_titles.add(title)
                iid = tm.get("itemId") or row.get("itemId") or ""
                content = _strip_html(tm.get("widgetContent") or "")
                pub_ms = tm.get("publishTime") or 0
                pub_tag = "早间快讯"
                if pub_ms:
                    try:
                        dt = datetime.fromtimestamp(int(pub_ms) / 1000, tz=timezone(timedelta(hours=8)))
                        pub_tag = f"快讯 {dt.strftime('%H:%M')}"
                    except Exception:
                        pass
                regular_hits.append({
                    "title": title,
                    "platform_pool": "知乎",
                    "source_name": src_name,
                    "source_url": f"https://36kr.com/newsflashes/{iid}" if iid else "https://36kr.com/newsflashes",
                    "cover_image": "",
                    "raw_heat": pub_tag,
                    "raw_excerpt": content[:600],
                    "board_rank": 1,
                })

        combined = (morning_hits + regular_hits)[:16]
        for idx, it in enumerate(combined):
            it["board_rank"] = idx + 1
            items.append(it)
        return {"source": src_name, "ok": len(items) > 0, "count": len(items), "note": "早间资讯·公开网页版"}, items
    except Exception as exc:
        return {"source": src_name, "ok": False, "count": 0, "note": str(exc)[:40]}, []


async def _fetch_ithome_morning(client: httpx.AsyncClient) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """IT之家早报与科技要闻 (RSS + NewsNow, filters out e-commerce coupon ads)."""
    src_name = "IT之家·早间科技"
    items: list[dict[str, Any]] = []
    seen_titles: set[str] = set()
    morning_hits: list[dict[str, Any]] = []
    regular_hits: list[dict[str, Any]] = []
    try:
        r_rss, r_nn = await asyncio.gather(
            client.get("https://www.ithome.com/rss/", headers=HEADERS, timeout=8.0),
            client.get("https://newsnow.busiyi.world/api/s?id=ithome&latest", headers=MOBILE_HEADERS, timeout=7.0),
            return_exceptions=True,
        )

        if not isinstance(r_rss, Exception) and r_rss.status_code == 200 and "<rss" in r_rss.text:
            try:
                root = ET.fromstring(r_rss.text)
                for node in root.findall(".//item"):
                    title = (node.findtext("title") or "").strip()
                    if not title or title in seen_titles:
                        continue
                    if any(k in title for k in ITHOME_AD_KEYWORDS):
                        continue
                    seen_titles.add(title)
                    link = (node.findtext("link") or "").strip()
                    desc_raw = node.findtext("description") or ""
                    img = _extract_first_img_from_html(desc_raw)
                    excerpt = _strip_html(desc_raw)[:600]
                    pub_t = _fmt_rss_time(node.findtext("pubDate") or "")
                    rec = {
                        "title": title,
                        "platform_pool": "知乎",
                        "source_name": src_name,
                        "source_url": link or "https://www.ithome.com",
                        "cover_image": img,
                        "raw_heat": "IT之家早报" if "早报" in title else f"科技 {pub_t}",
                        "raw_excerpt": excerpt,
                        "board_rank": 1,
                    }
                    if "早报" in title:
                        morning_hits.append(rec)
                    else:
                        regular_hits.append(rec)
            except Exception:
                pass

        if not isinstance(r_nn, Exception) and r_nn.status_code == 200:
            try:
                for r in (r_nn.json().get("items") or []):
                    title = (r.get("title") or "").strip()
                    if not title or title in seen_titles or any(k in title for k in ITHOME_AD_KEYWORDS):
                        continue
                    seen_titles.add(title)
                    extra = r.get("extra") or {}
                    rec = {
                        "title": title,
                        "platform_pool": "知乎",
                        "source_name": src_name,
                        "source_url": r.get("mobileUrl") or r.get("url") or "https://www.ithome.com",
                        "cover_image": "",
                        "raw_heat": "IT之家早报" if "早报" in title else str(extra.get("info") or "科技热闻")[:16],
                        "raw_excerpt": _strip_html(extra.get("hover") or "")[:600],
                        "board_rank": 1,
                    }
                    if "早报" in title:
                        morning_hits.append(rec)
                    else:
                        regular_hits.append(rec)
            except Exception:
                pass

        combined = (morning_hits + regular_hits)[:16]
        for idx, it in enumerate(combined):
            it["board_rank"] = idx + 1
            items.append(it)
        return {"source": src_name, "ok": len(items) > 0, "count": len(items), "note": "早间科技·去广告版"}, items
    except Exception as exc:
        return {"source": src_name, "ok": False, "count": 0, "note": str(exc)[:40]}, []


async def _fetch_huxiu_morning(client: httpx.AsyncClient) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """虎嗅早报、深度商业观察与 24 小时快讯 (public RSS + moment API)."""
    src_name = "虎嗅·早间深度"
    items: list[dict[str, Any]] = []
    seen_titles: set[str] = set()
    morning_hits: list[dict[str, Any]] = []
    regular_hits: list[dict[str, Any]] = []
    try:
        r_rss, r_mom = await asyncio.gather(
            client.get("https://www.huxiu.com/rss/0.xml", headers=HEADERS, timeout=10.0),
            client.get("https://moment-api.huxiu.com/web-v3/moment/feed?platform=www", headers=HEADERS, timeout=8.0),
            return_exceptions=True,
        )

        if not isinstance(r_rss, Exception) and r_rss.status_code == 200 and "<rss" in r_rss.text:
            try:
                root = ET.fromstring(r_rss.text)
                for node in root.findall(".//item")[:40]:
                    title = (node.findtext("title") or "").strip()
                    if not title or title in seen_titles:
                        continue
                    seen_titles.add(title)
                    link = (node.findtext("link") or "").strip()
                    desc_raw = node.findtext("description") or ""
                    img = _extract_first_img_from_html(desc_raw)
                    excerpt = _strip_html(desc_raw)[:600]
                    pub_t = _fmt_rss_time(node.findtext("pubDate") or "")
                    rec = {
                        "title": title,
                        "platform_pool": "知乎",
                        "source_name": src_name,
                        "source_url": link or "https://www.huxiu.com",
                        "cover_image": img,
                        "raw_heat": "虎嗅早报" if "早报" in title else f"深度 {pub_t}",
                        "raw_excerpt": excerpt,
                        "board_rank": 1,
                    }
                    if "早报" in title:
                        morning_hits.append(rec)
                    else:
                        regular_hits.append(rec)
            except Exception:
                pass

        if not isinstance(r_mom, Exception) and r_mom.status_code == 200:
            try:
                datalist = (((r_mom.json().get("data") or {}).get("moment_list") or {}).get("datalist")) or []
                for m in datalist[:10]:
                    content = _strip_html(m.get("content") or "")
                    if not content:
                        continue
                    # First sentence as punchy headline
                    parts = re.split(r"[。！？\n]", content, maxsplit=1)
                    title = (parts[0] or content[:42]).strip()[:60]
                    if not title or title in seen_titles:
                        continue
                    seen_titles.add(title)
                    oid = m.get("object_id") or ""
                    regular_hits.append({
                        "title": title,
                        "platform_pool": "知乎",
                        "source_name": src_name,
                        "source_url": f"https://www.huxiu.com/moment/{oid}.html" if oid else "https://www.huxiu.com/moment/",
                        "cover_image": "",
                        "raw_heat": "虎嗅24h",
                        "raw_excerpt": content[:600],
                        "board_rank": 1,
                    })
            except Exception:
                pass

        combined = (morning_hits + regular_hits)[:16]
        for idx, it in enumerate(combined):
            it["board_rank"] = idx + 1
            items.append(it)
        return {"source": src_name, "ok": len(items) > 0, "count": len(items), "note": "早间商业·深度+快讯"}, items
    except Exception as exc:
        return {"source": src_name, "ok": False, "count": 0, "note": str(exc)[:40]}, []


async def _fetch_cls_morning(client: httpx.AsyncClient) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """财联社早间电报、热门头条与深度报道."""
    src_name = "财联社·早间电报"
    items: list[dict[str, Any]] = []
    seen_titles: set[str] = set()
    try:
        r_hot, r_depth, r_tel = await asyncio.gather(
            client.get("https://newsnow.busiyi.world/api/s?id=cls-hot&latest", headers=MOBILE_HEADERS, timeout=7.0),
            client.get("https://newsnow.busiyi.world/api/s?id=cls-depth&latest", headers=MOBILE_HEADERS, timeout=7.0),
            client.get("https://newsnow.busiyi.world/api/s?id=cls-telegraph&latest", headers=MOBILE_HEADERS, timeout=7.0),
            return_exceptions=True,
        )

        morning_hits: list[dict[str, Any]] = []
        regular_hits: list[dict[str, Any]] = []

        for resp, tag in ((r_hot, "财联社头条"), (r_depth, "财联社深度"), (r_tel, "早间电报")):
            if isinstance(resp, Exception) or resp.status_code != 200:
                continue
            try:
                rows = resp.json().get("items") or []
            except Exception:
                continue
            for r in rows[:10]:
                title = (r.get("title") or "").strip()
                if not title or title in seen_titles:
                    continue
                seen_titles.add(title)
                extra = r.get("extra") or {}
                rec = {
                    "title": title,
                    "platform_pool": "知乎",
                    "source_name": src_name,
                    "source_url": r.get("mobileUrl") or r.get("url") or "https://www.cls.cn/telegraph",
                    "cover_image": "",
                    "raw_heat": "财联社早报" if ("早报" in title or "盘前" in title) else tag,
                    "raw_excerpt": _strip_html(extra.get("hover") or "")[:600],
                    "board_rank": 1,
                }
                if "早报" in title or "盘前" in title or "九点" in title:
                    morning_hits.append(rec)
                else:
                    regular_hits.append(rec)

        combined = (morning_hits + regular_hits)[:16]
        for idx, it in enumerate(combined):
            it["board_rank"] = idx + 1
            items.append(it)
        return {"source": src_name, "ok": len(items) > 0, "count": len(items), "note": "早间财经·电报+深度"}, items
    except Exception as exc:
        return {"source": src_name, "ok": False, "count": 0, "note": str(exc)[:40]}, []


WEIBO_ENT_CATS = ("艺人", "综艺", "剧集", "电影", "音乐", "演出", "娱乐", "明星", "网红", "时尚", "CP")


async def _fetch_weibo_entertainment(client: httpx.AsyncClient) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Official Weibo hot_band filtered strictly for Entertainment (艺人/综艺/剧集/电影/音乐/演出)."""
    src_name = "微博文娱榜"
    try:
        hdrs = {
            "User-Agent": HEADERS["User-Agent"],
            "Accept": "application/json, text/plain, */*",
            "Referer": "https://weibo.com/",
        }
        resp = await client.get("https://weibo.com/ajax/statuses/hot_band", headers=hdrs, timeout=8.0)
        resp.raise_for_status()
        band = ((resp.json().get("data") or {}).get("band_list")) or []
        items: list[dict[str, Any]] = []
        seen: set[str] = set()
        for row in band:
            word = (row.get("word") or row.get("note") or "").strip()
            if not word or word in seen:
                continue
            cat = str(row.get("category") or "").strip()
            stars = row.get("star_name") if isinstance(row.get("star_name"), list) else []
            fun_word = int(row.get("fun_word") or 0)
            is_ent = any(k in cat for k in WEIBO_ENT_CATS) or (fun_word == 1 and "电竞" not in cat) or (bool(stars) and "电竞" not in cat and "体育" not in cat)
            if not is_ent:
                continue
            seen.add(word)
            num = row.get("num") or 0
            label = (row.get("label_name") or row.get("small_icon_desc") or "").strip()
            star_txt = f"相关艺人：{'、'.join(str(s) for s in stars[:4])}" if stars else ""
            cat_txt = f"文娱分类：{cat}" if cat else "文娱热榜"
            excerpt = " · ".join(x for x in [cat_txt, star_txt, f"微博热搜实时排名 #{row.get('realpos', '')}" if row.get("realpos") else ""] if x)
            heat_str = _fmt_heat(num) if num else (label or "文娱热议")
            if label and num:
                heat_str = f"{label} · {_fmt_heat(num)}"
            items.append({
                "title": word,
                "platform_pool": "微博",
                "source_name": src_name,
                "source_url": f"https://m.weibo.cn/search?containerid=100103type%3D1%26q%3D{quote('#' + word + '#')}",
                "cover_image": "",
                "raw_heat": heat_str[:22],
                "raw_excerpt": excerpt[:400],
                "board_rank": len(items) + 1,
            })
            if len(items) >= 18:
                break
        return {"source": src_name, "ok": len(items) > 0, "count": len(items), "note": "微博文娱专榜·艺人/综艺/剧集"}, items
    except Exception as exc:
        return {"source": src_name, "ok": False, "count": 0, "note": str(exc)[:40]}, []


async def fetch_all_hot_topics() -> dict[str, Any]:
    hot_api_base = get_hot_api_base()
    async with httpx.AsyncClient(follow_redirects=True, verify=False) as client:
        named_jobs: list[tuple[str, Any]] = [
            # 4 Dedicated Morning Briefing Sources (~08:00 public web feeds)
            ("36氪·8点1氪", lambda: _fetch_36kr_morning(client)),
            ("IT之家·早间科技", lambda: _fetch_ithome_morning(client)),
            ("虎嗅·早间深度", lambda: _fetch_huxiu_morning(client)),
            ("财联社·早间电报", lambda: _fetch_cls_morning(client)),
            # Real-time Hot Channels (every 2 hours)
            ("微博文娱榜", lambda: _fetch_weibo_entertainment(client)),
            ("知乎热榜", lambda: _fetch_zhihu(client)),
            ("知乎热榜·热搜词", lambda: _fetch_zhihu_topsearch_once_daily(client)),
            ("微博热搜", lambda: _fetch_newsnow_source(client, "weibo", "微博", "微博热搜", limit=12)),
            ("小红书·生活精选", lambda: _fetch_sspai(client)),
            ("抖音热榜", lambda: _fetch_newsnow_source(client, "douyin", "抖音", "抖音热榜", limit=12)),
            ("B站热门", lambda: _fetch_bilibili(client)),
            ("腾讯深读", lambda: _fetch_qq_news(client)),
            ("澎湃新闻", lambda: _fetch_thepaper(client)),
            ("百度热搜", lambda: _fetch_baidu(client)),
            ("今日头条", lambda: _fetch_toutiao(client)),
            ("贴吧热议", lambda: _fetch_newsnow_source(client, "tieba", "小红书", "贴吧热议", limit=10)),
            ("商业财经", lambda: _fetch_newsnow_source(client, "wallstreetcn-hot", "知乎", "商业财经", limit=10)),
        ]
        if hot_api_base:
            named_jobs.append(("小红书热榜", lambda: _fetch_newsnow_source(client, "xiaohongshu", "小红书", "小红书热榜", limit=10)))

        results = await asyncio.gather(*(fn() for _, fn in named_jobs), return_exceptions=True)

        # Automatic 1-time retry for any failed channel (skipping once-daily Zhihu top_search)
        retry_indices: list[int] = []
        parsed: list[tuple[dict[str, Any], list[dict[str, Any]]]] = []
        for idx, ((name, _), res) in enumerate(zip(named_jobs, results)):
            if isinstance(res, Exception):
                parsed.append(({"source": name, "ok": False, "count": 0, "note": str(res)[:40]}, []))
                if name != "知乎热榜·热搜词":
                    retry_indices.append(idx)
            else:
                st, arr = res
                parsed.append((st, arr))
                if not st.get("ok") and name != "知乎热榜·热搜词":
                    retry_indices.append(idx)

        if retry_indices:
            await asyncio.sleep(1.5)
            retry_res = await asyncio.gather(*(named_jobs[i][1]() for i in retry_indices), return_exceptions=True)
            for idx, r2 in zip(retry_indices, retry_res):
                if not isinstance(r2, Exception):
                    st2, arr2 = r2
                    if st2.get("ok") and arr2:
                        st2["note"] = f"{st2.get('note', '')}（重试成功）".strip()
                        parsed[idx] = (st2, arr2)

    all_items: list[dict[str, Any]] = []
    statuses: list[dict[str, Any]] = []
    failed_channels: list[str] = []
    core_total = 0
    core_ok = 0
    for st, arr in parsed:
        statuses.append(st)
        all_items.extend(arr)
        if st.get("source") == "知乎热榜·热搜词":
            continue
        core_total += 1
        if st.get("ok"):
            core_ok += 1
        else:
            failed_channels.append(f"{st.get('source')}({st.get('note', '失败')})")

    return {
        "items": all_items,
        "sources": statuses,
        "mode": "morning4_plus_realtime",
        "ok_channels": core_ok,
        "total_channels": core_total,
        "failed_channels": failed_channels,
        "complete": len(failed_channels) == 0 and core_ok == core_total,
    }
