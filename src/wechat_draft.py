from __future__ import annotations

import hashlib
import io
import json
import re
import time
from pathlib import Path
from typing import Any
import httpx
from PIL import Image, ImageOps

from src.config import (
    BASE_DIR,
    DEFAULT_COVER_PATH,
    PREVIEW_DIR,
    get_wechat_api_base,
    is_dry_run,
)
from src.cover_gen import generate_article_cover, generate_square_cover
from src.db import (
    create_draft,
    get_account,
    get_cache,
    get_draft,
    get_topic,
    get_topics_by_ids,
    list_drafts,
    list_topics,
    log_api_call,
    replace_draft_regenerated,
    set_cache,
    update_draft_cover,
    update_draft_push_status,
)
from src.formatter import (
    build_standalone_preview_page,
    markdown_to_wechat_html_with_stats,
    pick_random_account_theme,
)
from src.writer import cook_dish_for_window

# ============================================================================
# 安全红线声明：本模块严格只允许调用微信「获取稳定版 token (stable_token)」
# 「上传封面图片素材」与「新增草稿 (cgi-bin/draft/add)」接口，严禁接入任何
# freepublish 或 mass 群发接口！
# ============================================================================

WECHAT_ERR_HINTS = {
    40001: "AppSecret 错误或 Token 已失效，请核对凭证（切勿与其他工具混用重置）",
    40013: "无效 AppID，请检查公众号开发者 ID",
    40125: "无效 AppSecret，请核对开发者密码",
    40164: "出口 IP 不在微信白名单中，请把本机/代理公网 IP 加入公众号后台",
    45009: "今日 API 调用额度已用尽，可明日恢复或在监控面板查配额",
    45011: "接口调用频率过快，请降低并发并稍后重试",
    48001: "该账号未获得此接口权限（请确认已完成微信年审认证）",
    61501: "日期跨度超出官方接口限制",
}


class WeChatAPIError(RuntimeError):
    def __init__(self, errcode: int, errmsg: str):
        self.errcode = int(errcode or -1)
        hint = WECHAT_ERR_HINTS.get(self.errcode, "")
        self.errmsg = f"{errmsg}（{hint}）" if hint else (errmsg or "微信接口调用失败")
        super().__init__(f"errcode {self.errcode}: {self.errmsg}")


def parse_wechat_errcode(exc: Exception) -> tuple[int, str]:
    if isinstance(exc, WeChatAPIError):
        return exc.errcode, exc.errmsg
    m = re.search(r"errcode\s*(-?\d+)\s*:\s*(.*)", str(exc))
    if m:
        code = int(m.group(1))
        msg = m.group(2).strip()
        hint = WECHAT_ERR_HINTS.get(code, "")
        if hint and hint not in msg:
            msg = f"{msg}（{hint}）"
        return code, msg
    return -1, str(exc)


def get_access_token(appid: str, secret: str, *, force_refresh: bool = False) -> str:
    """Fetch access_token via POST /cgi-bin/stable_token (safe for multi-process/multi-tool use)."""
    if not appid or not secret:
        raise ValueError("该公众号尚未配置 AppID 或 AppSecret")
    if appid.startswith("wx_demo_"):
        raise ValueError("当前账号使用的是演示 AppID（wx_demo_*），请先填入真实公众号凭证")

    cache_key = f"wx_stable_token:{appid}"
    if not force_refresh:
        cached = get_cache(cache_key)
        if cached:
            return cached

    api_base = get_wechat_api_base()
    url = f"{api_base}/cgi-bin/stable_token"
    payload = {
        "grant_type": "client_credential",
        "appid": appid,
        "secret": secret,
        "force_refresh": bool(force_refresh),
    }
    with httpx.Client(timeout=12.0) as client:
        resp = client.post(url, json=payload)
        resp.raise_for_status()
        data = resp.json()

    if "access_token" not in data:
        raise WeChatAPIError(int(data.get("errcode") or -1), str(data.get("errmsg") or "获取 stable_token 失败"))

    token = data["access_token"]
    ttl = max(300, int(data.get("expires_in", 7200)) - 300)
    set_cache(cache_key, token, ttl)
    return token


def fetch_api_quota(appid: str, secret: str, cgi_path: str = "/datacube/getarticletotaldetail") -> dict[str, Any]:
    """Query daily API quota via POST /cgi-bin/openapi/quota/get."""
    token = get_access_token(appid, secret)
    api_base = get_wechat_api_base()
    with httpx.Client(timeout=12.0) as client:
        resp = client.post(
            f"{api_base}/cgi-bin/openapi/quota/get",
            params={"access_token": token},
            json={"cgi_path": cgi_path},
        )
        resp.raise_for_status()
        data = resp.json()
    if data.get("errcode", 0) not in (0, None):
        raise WeChatAPIError(int(data.get("errcode") or -1), str(data.get("errmsg") or "查询配额失败"))
    quota = data.get("quota") or {}
    return {
        "cgi_path": cgi_path,
        "daily_limit": quota.get("daily_limit"),
        "used": quota.get("used"),
        "remain": quota.get("remain"),
    }


def get_or_upload_thumb_media_id(appid: str, secret: str, cover_rel_path: str) -> str:
    cover_path = Path(cover_rel_path)
    if not cover_path.is_absolute():
        cover_path = BASE_DIR / cover_rel_path
    if not cover_path.exists():
        cover_path = DEFAULT_COVER_PATH
    if not cover_path.exists():
        raise FileNotFoundError(f"找不到默认封面图片: {cover_path}")

    mtime = int(cover_path.stat().st_mtime)
    cache_key = f"wx_thumb:{appid}:{cover_path.name}:{mtime}"
    cached = get_cache(cache_key)
    if cached:
        return cached

    token = get_access_token(appid, secret)
    api_base = get_wechat_api_base()
    url = f"{api_base}/cgi-bin/material/add_material"
    mime = "image/png" if cover_path.suffix.lower() == ".png" else "image/jpeg"

    with httpx.Client(timeout=20.0) as client:
        with cover_path.open("rb") as fp:
            resp = client.post(
                url,
                params={"access_token": token, "type": "image"},
                files={"media": (cover_path.name, fp, mime)},
            )
            resp.raise_for_status()
            data = resp.json()

    media_id = data.get("media_id")
    if not media_id:
        raise RuntimeError(f"上传封面素材失败 errcode {data.get('errcode')}: {data.get('errmsg')}")
    set_cache(cache_key, media_id, 30 * 86400)
    return media_id


def _upload_inline_images_to_wechat(appid: str, token: str, html_content: str) -> str:
    """Upload all non-WeChat <img src=...> images in HTML to WeChat CDN via /cgi-bin/media/uploadimg."""
    api_base = get_wechat_api_base()
    upload_url = f"{api_base}/cgi-bin/media/uploadimg"
    img_pat = re.compile(r'(<img\b[^>]*\bsrc=["\'])([^"\']+)(["\'])', re.I)

    def _to_jpeg_bytes(raw: bytes) -> bytes:
        img = Image.open(io.BytesIO(raw))
        img = ImageOps.exif_transpose(img).convert("RGB")
        if img.width > 1280:
            nh = int(img.height * (1280 / img.width))
            img = img.resize((1280, nh), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=88, optimize=True)
        return buf.getvalue()

    def _replace_one(match: re.Match[str]) -> str:
        prefix, src, suffix = match.group(1), match.group(2).strip(), match.group(3)
        if not src or "mmbiz.qpic.cn" in src or "mmbiz.qlogo.cn" in src:
            return match.group(0)
        ck = f"wx_inline_img:{appid}:{hashlib.md5(src.encode('utf-8')).hexdigest()[:16]}"
        cached_url = get_cache(ck)
        if cached_url:
            return f"{prefix}{cached_url}{suffix}"
        try:
            raw: bytes | None = None
            if src.startswith("/previews/"):
                fp = PREVIEW_DIR / src.split("/previews/", 1)[1]
                if fp.exists():
                    raw = fp.read_bytes()
            elif src.startswith(("http://", "https://")):
                with httpx.Client(follow_redirects=True, verify=False, timeout=12.0) as c:
                    r = c.get(src, headers={"User-Agent": "Mozilla/5.0"})
                    r.raise_for_status()
                    raw = r.content
            if not raw:
                return match.group(0)
            jpg_bytes = _to_jpeg_bytes(raw)
            with httpx.Client(timeout=20.0) as c:
                resp = c.post(
                    upload_url,
                    params={"access_token": token},
                    files={"media": ("inline.jpg", jpg_bytes, "image/jpeg")},
                )
                resp.raise_for_status()
                wx_url = (resp.json() or {}).get("url") or ""
            if wx_url:
                set_cache(ck, wx_url, 30 * 86400)
                return f"{prefix}{wx_url}{suffix}"
        except Exception:
            pass
        return match.group(0)

    return img_pat.sub(_replace_one, html_content or "")


def push_existing_draft_to_wechat(draft_id: int) -> dict[str, Any]:
    draft = get_draft(draft_id)
    if not draft:
        raise ValueError(f"稿件草稿 #{draft_id} 不存在")
    account = get_account(draft["account_id"])
    if not account:
        raise ValueError(f"公众号 #{draft['account_id']} 不存在")

    dry_run = is_dry_run()
    theme_style = draft.get("theme_style") or account.get("theme_color") or "ocean_blue"
    cover_url = (draft.get("cover_file") or "").strip()
    cover_disk_path: Path | None = None
    if cover_url.startswith("/previews/"):
        cand = PREVIEW_DIR / cover_url.split("/previews/", 1)[1]
        if cand.exists():
            cover_disk_path = cand
    if not cover_disk_path:
        cover_fname = f"cover_{draft_id}_{int(time.time())}.jpg"
        cover_disk_path = PREVIEW_DIR / cover_fname
        try:
            if (draft.get("article_role") or "main") == "sub":
                generate_square_cover(
                    title=draft["title"],
                    account_name=account["name"],
                    target_path=cover_disk_path,
                    theme_key=theme_style,
                )
            else:
                generate_article_cover(
                    title=draft["title"],
                    account_name=account["name"],
                    target_path=cover_disk_path,
                    theme_key=theme_style,
                )
            cover_url = f"/previews/{cover_fname}"
            update_draft_cover(draft_id, cover_url)
        except Exception:
            cover_disk_path = None

    preview_filename = f"draft_{draft_id}_{int(time.time())}.html"
    preview_path = PREVIEW_DIR / preview_filename
    standalone_html = build_standalone_preview_page(
        title=draft["title"],
        digest=draft["digest"],
        account_name=account["name"],
        wechat_html=draft["html_content"],
        cover_url=cover_url,
        theme_key=theme_style,
        article_role=draft.get("article_role") or "main",
        author_comments=draft.get("author_comments") or [],
        schedule_slot=draft.get("schedule_slot") or "",
    )
    preview_path.write_text(standalone_html, encoding="utf-8")
    preview_url = f"/previews/{preview_filename}"

    t0 = time.perf_counter()
    if dry_run:
        sim_media_id = f"DRYRUN_DRAFT_{draft_id}_{int(time.time())}"
        updated = update_draft_push_status(
            draft_id=draft_id,
            status="pushed",
            is_dry_run=True,
            wechat_media_id=sim_media_id,
            preview_file=preview_url,
            error_msg="",
        )
        log_api_call(
            account_id=account["id"],
            account_name=account["name"],
            action="draft_add",
            endpoint="/cgi-bin/draft/add",
            ok=True,
            errcode=0,
            errmsg="Dry-Run 演练：已生成本地草稿预览（未调真实微信接口）",
            records=1,
            latency_ms=int((time.perf_counter() - t0) * 1000),
            is_dry_run=True,
        )
        return updated

    try:
        token = get_access_token(account["appid"], account["secret"])
        thumb_source = str(cover_disk_path) if cover_disk_path and cover_disk_path.exists() else account.get("cover_path", "assets/default_cover.jpg")
        thumb_media_id = get_or_upload_thumb_media_id(account["appid"], account["secret"], thumb_source)
        wechat_ready_html = _upload_inline_images_to_wechat(account["appid"], token, draft["html_content"])
        api_base = get_wechat_api_base()
        draft_add_url = f"{api_base}/cgi-bin/draft/add"
        article_payload = {
            "articles": [
                {
                    "title": draft["title"][:64],
                    "author": account["name"][:16],
                    "digest": (draft["digest"] or "")[:120],
                    "content": wechat_ready_html,
                    "thumb_media_id": thumb_media_id,
                    "need_open_comment": 1,
                    "only_fans_can_comment": 0,
                }
            ]
        }
        raw_bytes = json.dumps(article_payload, ensure_ascii=False).encode("utf-8")
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(
                draft_add_url,
                params={"access_token": token},
                content=raw_bytes,
                headers={"Content-Type": "application/json; charset=utf-8"},
            )
            resp.raise_for_status()
            res_json = resp.json()

        media_id = res_json.get("media_id")
        if not media_id:
            raise WeChatAPIError(int(res_json.get("errcode") or -1), str(res_json.get("errmsg") or "新增草稿失败"))

        updated = update_draft_push_status(
            draft_id=draft_id,
            status="pushed",
            is_dry_run=False,
            wechat_media_id=media_id,
            preview_file=preview_url,
            error_msg="",
        )
        log_api_call(
            account_id=account["id"],
            account_name=account["name"],
            action="draft_add",
            endpoint="/cgi-bin/draft/add",
            ok=True,
            errcode=0,
            errmsg=f"已写入草稿箱 media_id={media_id[:16]}…",
            records=1,
            latency_ms=int((time.perf_counter() - t0) * 1000),
            is_dry_run=False,
        )
        return updated
    except Exception as exc:
        code, msg = parse_wechat_errcode(exc)
        log_api_call(
            account_id=account["id"],
            account_name=account["name"],
            action="draft_add",
            endpoint="/cgi-bin/draft/add",
            ok=False,
            errcode=code,
            errmsg=msg,
            records=0,
            latency_ms=int((time.perf_counter() - t0) * 1000),
            is_dry_run=False,
        )
        return update_draft_push_status(
            draft_id=draft_id,
            status="failed",
            is_dry_run=False,
            wechat_media_id="",
            preview_file=preview_url,
            error_msg=str(exc),
        )


def cook_and_dispatch_order(
    topic_ids: list[int],
    account_ids: list[int],
    chosen_ingredients: list[str] | None = None,
    cooking_angle: str = "",
    chef_note: str = "",
    push_to_draft_box: bool = True,
    use_deep_fetch: bool = True,
    deep_polish: bool = False,
    benchmark_article: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Manager order execution: cook selected topics for 1 or multiple accounts with fault isolation."""
    topics = get_topics_by_ids(topic_ids)
    if not topics:
        raise ValueError("未找到所选热点记录")
    if not account_ids:
        raise ValueError("请至少勾选 1 个公众号")

    merged_themes: list[str] = []
    for t in topics:
        for tag in t.get("themes", []):
            if tag not in merged_themes:
                merged_themes.append(tag)

    succeeded: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []

    for aid in account_ids:
        account = get_account(int(aid))
        if not account:
            failed.append({"account_id": aid, "account_name": f"#{aid}", "error": "公众号不存在"})
            continue
        try:
            cooked = cook_dish_for_window(
                topics=topics,
                account=account,
                chosen_ingredients=chosen_ingredients,
                cooking_angle=cooking_angle,
                chef_note=chef_note,
                use_deep_fetch=use_deep_fetch,
                deep_polish=deep_polish,
                benchmark_article=benchmark_article,
            )
            prev_mains = [
                d for d in list_drafts(account_id=int(account["id"]))
                if str(d.get("article_role") or "main") == "main"
            ]
            last_theme = str(prev_mains[0].get("theme_style") or "") if prev_mains else ""
            theme_style, _ = pick_random_account_theme(
                account_name=account["name"],
                article_role="main",
                explicit_theme="random",
                last_used_theme=last_theme,
                fallback_theme=str(account.get("theme_color") or "coral_warm"),
            )
            html_content, fmt_stats = markdown_to_wechat_html_with_stats(
                cooked["markdown"],
                theme_key=theme_style,
                account_name=account["name"],
            )
            q_rep = dict(cooked.get("quality_report") or {})
            q_rep.update(fmt_stats)
            draft = create_draft(
                {
                    "topic_id": topics[0]["id"],
                    "account_id": account["id"],
                    "account_name": account["name"],
                    "title": cooked["title"],
                    "digest": cooked["digest"],
                    "markdown": cooked["markdown"],
                    "html_content": html_content,
                    "themes": merged_themes[:5],
                    "recipe_note": cooked.get("recipe_note", ""),
                    "theme_style": theme_style,
                    "title_candidates": cooked.get("title_candidates") or [],
                    "quality_report": q_rep,
                    "status": "pending",
                    "is_dry_run": is_dry_run(),
                }
            )
            if push_to_draft_box:
                draft = push_existing_draft_to_wechat(draft["id"])
            if draft["status"] == "failed":
                failed.append(
                    {
                        "account_id": account["id"],
                        "account_name": account["name"],
                        "draft_id": draft["id"],
                        "error": draft["error_msg"],
                    }
                )
            else:
                succeeded.append(draft)
        except Exception as exc:
            failed.append({"account_id": account["id"], "account_name": account["name"], "error": str(exc)})

    return {
        "total_windows": len(account_ids),
        "success_count": len(succeeded),
        "failed_count": len(failed),
        "dry_run": is_dry_run(),
        "succeeded": succeeded,
        "failed": failed,
    }


def generate_and_push_single(
    topic_id: int,
    account_id: int,
    push_to_draft_box: bool = True,
    custom_angle: str = "",
) -> dict[str, Any]:
    res = cook_and_dispatch_order(
        topic_ids=[topic_id],
        account_ids=[account_id],
        cooking_angle=custom_angle,
        push_to_draft_box=push_to_draft_box,
    )
    if res["succeeded"]:
        return res["succeeded"][0]
    if res["failed"] and "draft_id" in res["failed"][0]:
        d = get_draft(res["failed"][0]["draft_id"])
        if d:
            return d
    raise RuntimeError(res["failed"][0]["error"] if res["failed"] else "出餐失败")


def regenerate_draft(
    draft_id: int,
    cooking_angle: str = "",
    chef_note: str = "",
    push_to_draft_box: bool = False,
) -> dict[str, Any]:
    """Regenerate a draft in place using its linked topic or synthesized context from the draft itself."""
    existing = get_draft(draft_id)
    if not existing:
        raise ValueError(f"草稿 #{draft_id} 不存在")
    account = get_account(existing["account_id"])
    if not account:
        raise ValueError(f"关联公众号 #{existing['account_id']} 不存在")

    topic = get_topic(int(existing["topic_id"])) if existing.get("topic_id") else None
    if not topic:
        plain_md = re.sub(r"[#>*_`]+", "", existing.get("markdown") or "")
        snippets = [ln.strip() for ln in plain_md.splitlines() if len(ln.strip()) >= 10][:3]
        topic = {
            "id": None,
            "title": existing["title"],
            "themes": existing.get("themes") or [],
            "fact_summary": existing.get("digest") or (snippets[0][:80] if snippets else existing["title"]),
            "main_ingredients": snippets or [existing.get("digest") or existing["title"]],
            "seasoning_voices": {},
            "cooking_angles": [],
        }

    cooked = cook_dish_for_window(
        topics=[topic],
        account=account,
        chosen_ingredients=None,
        cooking_angle=cooking_angle or "",
        chef_note=chef_note or "重新生成版本，优化开头前三句并换一种表达节奏",
        use_deep_fetch=True,
    )
    theme_style, _ = pick_random_account_theme(
        account_name=account["name"],
        article_role=str(existing.get("article_role") or "main"),
        explicit_theme="random",
        last_used_theme=str(existing.get("theme_style") or ""),
        fallback_theme=str(account.get("theme_color") or "coral_warm"),
    )
    html_content, fmt_stats = markdown_to_wechat_html_with_stats(
        cooked["markdown"],
        theme_key=theme_style,
        account_name=account["name"],
        article_role=str(existing.get("article_role") or "main"),
    )
    q_rep = dict(cooked.get("quality_report") or {})
    q_rep.update(fmt_stats)

    cover_fname = f"cover_{draft_id}_{int(time.time())}.jpg"
    cover_url = ""
    try:
        generate_article_cover(
            title=cooked["title"],
            account_name=account["name"],
            target_path=PREVIEW_DIR / cover_fname,
            theme_key=theme_style,
        )
        cover_url = f"/previews/{cover_fname}"
    except Exception:
        cover_url = existing.get("cover_file") or ""

    # Refresh local standalone preview immediately
    preview_filename = f"draft_{draft_id}_{int(time.time())}.html"
    preview_path = PREVIEW_DIR / preview_filename
    standalone_html = build_standalone_preview_page(
        title=cooked["title"],
        digest=cooked["digest"],
        account_name=account["name"],
        wechat_html=html_content,
        cover_url=cover_url,
        theme_key=theme_style,
    )
    preview_path.write_text(standalone_html, encoding="utf-8")
    preview_url = f"/previews/{preview_filename}"

    updated = replace_draft_regenerated(
        draft_id=draft_id,
        title=cooked["title"],
        digest=cooked["digest"],
        markdown_text=cooked["markdown"],
        html_content=html_content,
        recipe_note=cooked.get("recipe_note", ""),
        theme_style=theme_style,
        is_dry_run=is_dry_run(),
        preview_file=preview_url,
        title_candidates=cooked.get("title_candidates") or [],
        cover_file=cover_url,
        quality_report=q_rep,
    )
    if push_to_draft_box:
        updated = push_existing_draft_to_wechat(draft_id)
    return updated


REGION_KEYWORDS: dict[str, list[str]] = {
    "江浙沪": ["上海", "浙江", "杭州", "江苏", "南京", "苏州", "宁波", "无锡", "温州", "江浙沪", "长三角", "外滩", "徐汇", "浦东"],
    "广东": ["广东", "广州", "深圳", "东莞", "佛山", "珠海", "大湾区", "粤"],
    "北京": ["北京", "京城", "海淀", "朝阳", "通州"],
    "川渝": ["四川", "成都", "重庆", "川渝"],
    "山东": ["山东", "青岛", "济南", "烟台"],
    "北方": ["东北", "北京", "河北", "天津", "河南", "山东", "辽宁", "吉林", "黑龙江", "哈尔滨"],
    "南方": ["广东", "浙江", "江苏", "上海", "福建", "湖南", "湖北", "海南", "云南"],
}


def _match_region_hits(text: str, region_focus: str) -> int:
    if not region_focus:
        return 0
    kws: list[str] = []
    for k, v in REGION_KEYWORDS.items():
        if k in region_focus:
            kws.extend(v)
    if not kws:
        import re
        kws = [x.strip() for x in re.split(r"[,，、/\s]+", region_focus) if len(x.strip()) >= 2]
    return sum(1 for kw in kws if kw in text)


def one_click_generate_for_account(account_id: int, push_to_draft_box: bool = True) -> dict[str, Any]:
    """Generate main draft (and optional sub draft based on region/category rules) for one account."""
    account = get_account(int(account_id))
    if not account:
        raise ValueError(f"公众号 #{account_id} 不存在")

    all_topics = list_topics(limit=220)
    if not all_topics:
        raise ValueError("当前信息流为空，请先点击「刷新全网实时热榜」抓取热点后再一键生成")

    # Avoid picking topics already used by this account recently
    recent_drafts = list_drafts(account_id=account["id"], limit=30)
    used_topic_ids = {int(d["topic_id"]) for d in recent_drafts if d.get("topic_id")}
    unused_pool = [t for t in all_topics if t["id"] not in used_topic_ids] or all_topics

    pref_themes = account.get("preferred_themes") or []
    region_focus = (account.get("region_focus") or "").strip()

    def _score_main(t: dict[str, Any]) -> float:
        blob = f"{t.get('title','')} {t.get('fact_summary','')} {' '.join(t.get('themes') or [])}"
        s = float(t.get("weight_score") or 70)
        if t.get("platform_pool") == account.get("platform_pool"):
            s += 10
        s += sum(8 for pt in pref_themes if pt in blob)
        s += min(6, _match_region_hits(blob, region_focus) * 3)
        return s

    main_topic = max(unused_pool, key=_score_main)
    generated: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []

    def _run_role(role: str, topic: dict[str, Any], rule_note: str) -> None:
        try:
            cooked = cook_dish_for_window(
                topics=[topic],
                account=account,
                chosen_ingredients=None,
                cooking_angle=rule_note[:60] if rule_note else "",
                chef_note=rule_note,
                article_role=role,
            )
            prev_role = [
                d for d in list_drafts(account_id=int(account["id"]))
                if str(d.get("article_role") or "main") == role
            ]
            last_theme = str(prev_role[0].get("theme_style") or "") if prev_role else ""
            theme_style, _ = pick_random_account_theme(
                account_name=account["name"],
                article_role=role,
                explicit_theme="random",
                last_used_theme=last_theme,
                fallback_theme=str(account.get("theme_color") or "coral_warm"),
            )
            html_content, fmt_stats = markdown_to_wechat_html_with_stats(
                cooked["markdown"],
                theme_key=theme_style,
                account_name=account["name"],
                article_role=role,
            )
            q_rep = dict(cooked.get("quality_report") or {})
            q_rep.update(fmt_stats)
            draft = create_draft({
                "topic_id": topic["id"],
                "account_id": account["id"],
                "account_name": account["name"],
                "title": cooked["title"],
                "digest": cooked["digest"],
                "markdown": cooked["markdown"],
                "html_content": html_content,
                "themes": (topic.get("themes") or [])[:5],
                "recipe_note": cooked.get("recipe_note", ""),
                "theme_style": theme_style,
                "article_role": role,
                "title_candidates": cooked.get("title_candidates") or [],
                "quality_report": q_rep,
                "status": "pending",
                "is_dry_run": is_dry_run(),
            })
            if push_to_draft_box:
                draft = push_existing_draft_to_wechat(draft["id"])
            if draft["status"] == "failed":
                failed.append({"role": role, "draft_id": draft["id"], "error": draft["error_msg"]})
            else:
                generated.append(draft)
        except Exception as exc:
            failed.append({"role": role, "error": str(exc)})

    _run_role("main", main_topic, account.get("main_article_rule") or "正常采集热点新闻深度改写")

    if account.get("sub_enabled"):
        sub_cat = (account.get("sub_category") or "地域类别").strip()
        sub_pool = [t for t in unused_pool if t["id"] != main_topic["id"]] or all_topics

        def _score_sub(t: dict[str, Any]) -> float:
            blob = f"{t.get('title','')} {t.get('fact_summary','')} {' '.join(t.get('themes') or [])}"
            s = float(t.get("weight_score") or 70) * 0.5
            if sub_cat == "地域类别":
                hits = _match_region_hits(blob, region_focus)
                s += hits * 35
                if t.get("category_basket") in ("社会民生", "消费生活"):
                    s += 10
            elif t.get("category_basket") == sub_cat:
                s += 35
            return s

        sub_topic = max(sub_pool, key=_score_sub)
        sub_rule = (account.get("sub_article_rule") or "").strip() or (
            f"副稿定位：{sub_cat}" + (f"（重点结合{region_focus}本地生活视角）" if region_focus else "")
        )
        _run_role("sub", sub_topic, sub_rule)

    return {
        "account_id": account["id"],
        "account_name": account["name"],
        "success_count": len(generated),
        "failed_count": len(failed),
        "generated": generated,
        "failed": failed,
    }


def batch_generate_and_push(tasks: list[dict[str, Any]], push_to_draft_box: bool = True) -> dict[str, Any]:
    succeeded: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []
    for item in tasks:
        try:
            d = generate_and_push_single(
                int(item["topic_id"]),
                int(item["account_id"]),
                push_to_draft_box=push_to_draft_box,
                custom_angle=item.get("angle", ""),
            )
            if d["status"] == "failed":
                failed.append({"account_name": d["account_name"], "draft_id": d["id"], "error": d["error_msg"]})
            else:
                succeeded.append(d)
        except Exception as exc:
            failed.append({"topic_id": item.get("topic_id"), "error": str(exc)})
    return {
        "total": len(tasks),
        "success_count": len(succeeded),
        "failed_count": len(failed),
        "dry_run": is_dry_run(),
        "succeeded": succeeded,
        "failed": failed,
    }
