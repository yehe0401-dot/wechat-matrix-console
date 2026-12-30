"""Remote Streamable HTTP MCP Server & External Article Ingest Pipeline.

Allows Gemini / Antigravity Web Tasks (Neon) to connect directly via MCP
(`https://wechat-matrix-studio.cloud.run/mcp`) to:
  1. Read morning briefing (36Kr / ITHome / Huxiu / CLS), Weibo Entertainment & realtime topics
  2. Read the user's verbatim full-text writing instructions
  3. Read target Official Account personas (strictly without AppID/AppSecret)
  4. Submit finished articles (with real images found by Gemini) straight into the
     WeChat magazine layout & draft-box pipeline (`submit_written_article`)
  5. Inspect pending layout drafts ready for final review & WeChat Draft Box push
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any

import httpx
from PIL import Image, ImageOps

from src.benchmark import get_writing_instruction, list_writing_instructions
from src.config import PREVIEW_DIR, is_dry_run
from src.cover_gen import generate_article_cover, generate_square_cover
from src.db import (
    create_draft,
    get_cache,
    get_draft,
    list_accounts,
    list_drafts,
    list_topics,
    set_cache,
    update_draft_push_status,
)
from src.fetcher import fetch_all_hot_topics
from src.formatter import (
    CHAO_HEADLINE_THEMES,
    THEMES,
    YANLING_HEADLINE_THEMES,
    build_standalone_preview_page,
    markdown_to_wechat_html_with_stats,
    pick_random_account_theme,
)
from src.originality_guard import check_web_originality_collision
from src.writer import audit_article_quality

MORNING_SOURCES = ("36氪·8点1氪", "IT之家·早间科技", "虎嗅·早间深度", "财联社·早间电报")
IMG_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def _smart_img_headers(url: str) -> dict[str, str]:
    hdrs = {"User-Agent": IMG_UA, "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8"}
    low = (url or "").lower()
    if "sinaimg.cn" in low or "weibo." in low:
        hdrs["Referer"] = "https://weibo.com/"
    elif "qpic.cn" in low or "weixin.qq.com" in low:
        hdrs["Referer"] = "https://mp.weixin.qq.com/"
    elif "zhimg.com" in low:
        hdrs["Referer"] = "https://www.zhihu.com/"
    elif "hdslb.com" in low:
        hdrs["Referer"] = "https://www.bilibili.com/"
    elif "byteimg.com" in low or "toutiao" in low:
        hdrs["Referer"] = "https://www.toutiao.com/"
    return hdrs


def _download_image_to_previews(url: str, prefix: str = "ext") -> str:
    """Download an external real image URL into PREVIEW_DIR as clean JPEG; return `/previews/<name>` or original URL."""
    clean = (url or "").strip()
    if not clean:
        return ""
    if clean.startswith("/previews/"):
        return clean
    if not clean.startswith(("http://", "https://")):
        return clean
    h = hashlib.md5(clean.encode("utf-8")).hexdigest()[:12]
    fname = f"{prefix}_{h}.jpg"
    out_path = PREVIEW_DIR / fname
    try:
        set_cache(f"img_src:{fname}", clean, 90 * 86400)
    except Exception:
        pass
    if out_path.exists() and out_path.stat().st_size > 2000:
        return f"/previews/{fname}"
    try:
        with httpx.Client(follow_redirects=True, verify=False, timeout=12.0) as client:
            resp = client.get(clean, headers=_smart_img_headers(clean))
            resp.raise_for_status()
            raw = resp.content
        if len(raw) < 1500:
            return clean
        img = Image.open(io.BytesIO(raw))
        img = ImageOps.exif_transpose(img).convert("RGB")
        if img.width > 1280:
            nh = int(img.height * (1280 / img.width))
            img = img.resize((1280, nh), Image.Resampling.LANCZOS)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(out_path, format="JPEG", quality=90, optimize=True)
        return f"/previews/{fname}"
    except Exception:
        return clean


def _normalize_bare_image_lines(markdown_text: str) -> str:
    """Convert `[https://...jpg]` or standalone image URL lines written by LLM into standard `![](url)` Markdown."""
    img_ext = r"(?:jpg|jpeg|png|webp|gif|bmp)(?:\?[^\s\]\)]*)?"
    out_lines: list[str] = []
    for ln in (markdown_text or "").splitlines():
        s = ln.strip()
        # Case 1: `[https://.../foo.jpg]` (missing `!` and `()`)
        m1 = re.fullmatch(rf"\[(https?://[^\s\]]+\.{img_ext})\]", s, re.I)
        if m1:
            out_lines.append(f"![公开报道配图]({m1.group(1)})")
            continue
        # Case 2: bare standalone image URL on its own line
        m2 = re.fullmatch(rf"(https?://\S+\.{img_ext})", s, re.I)
        if m2:
            out_lines.append(f"![公开报道配图]({m2.group(1)})")
            continue
        out_lines.append(ln)
    return "\n".join(out_lines)


def _cache_markdown_images(markdown_text: str) -> tuple[str, list[str]]:
    """Locally cache external Markdown images into /previews/ so WeChat previews & uploads never 403."""
    normalized = _normalize_bare_image_lines(markdown_text or "")
    cached_paths: list[str] = []

    def _repl(match: re.Match[str]) -> str:
        alt = match.group(1) or "公开报道配图"
        url = match.group(2).strip()
        local_url = _download_image_to_previews(url, prefix="webimg")
        if local_url.startswith("/previews/"):
            cached_paths.append(local_url)
        return f"![{alt}]({local_url})"

    updated = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", _repl, normalized)
    return updated, cached_paths


def _resolve_target_account(account_name: str = "", account_id: int | None = None) -> dict[str, Any]:
    accounts = list_accounts(only_enabled=False)
    if not accounts:
        raise ValueError("当前工作台尚无可用公众号，请先在「旗下公众号」中添加账号")
    if account_id:
        for a in accounts:
            if int(a["id"]) == int(account_id):
                return a
    if account_name:
        qn = account_name.strip().lower()
        for a in accounts:
            if a["name"].strip().lower() == qn or qn in a["name"].strip().lower():
                return a
    enabled = [a for a in accounts if a.get("enabled")]
    return enabled[0] if enabled else accounts[0]


def _normalize_title_candidates(raw: Any, fallback_title: str) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    if isinstance(raw, list):
        for idx, item in enumerate(raw[:6]):
            if isinstance(item, dict) and item.get("title"):
                out.append({"formula": str(item.get("formula") or f"备选{idx+1}"), "title": str(item["title"]).strip()})
            elif isinstance(item, str) and item.strip():
                out.append({"formula": f"备选{idx+1}", "title": item.strip()})
    if not out and fallback_title:
        out.append({"formula": "主标题", "title": fallback_title})
    return out


def ingest_external_written_article(payload: dict[str, Any]) -> dict[str, Any]:
    """Receive an article written by Gemini Web Tasks (or pasted manually), apply WeChat magazine layout,
    cache real images, generate 900x383 / 500x500 cover, audit compliance, and save to the pending layout queue."""
    title = (payload.get("title") or "").strip()
    markdown_raw = (payload.get("markdown") or "").strip()
    if not markdown_raw:
        raise ValueError("正文 Markdown 内容不能为空")
    if not title:
        # Derive title from first non-empty heading or line
        for ln in markdown_raw.splitlines():
            s = ln.strip().lstrip("#* ").strip()
            if len(s) >= 6:
                title = s[:64]
                break
        title = title or "网页任务来稿"

    account = _resolve_target_account(
        account_name=str(payload.get("account_name") or ""),
        account_id=payload.get("account_id"),
    )
    role = "sub" if str(payload.get("article_role") or "main").strip().lower() in ("sub", "secondary", "次条") else "main"
    explicit_theme = (payload.get("theme_style") or "").strip()
    acc_name = str(account.get("name") or "")
    # Prevent legacy static account.theme_color from blocking automatic 4-framework random selection
    if explicit_theme and explicit_theme == str(account.get("theme_color") or "").strip() and not payload.get("force_theme"):
        explicit_theme = "random"
    prev_same_role = [
        d for d in list_drafts(account_id=int(account["id"]))
        if str(d.get("article_role") or "main") == role
    ]
    last_theme = str(prev_same_role[0].get("theme_style") or "") if prev_same_role else ""
    theme_style, theme_pick_mode = pick_random_account_theme(
        account_name=acc_name,
        article_role=role,
        explicit_theme=explicit_theme,
        last_used_theme=last_theme,
        fallback_theme=str(account.get("theme_color") or "coral_warm").strip(),
    )
    schedule_slot = (payload.get("schedule_slot") or ("次条 · 待排版" if role == "sub" else "头条 · 待排版")).strip()

    # Cache Gemini-fetched real images into /previews/ (strictly zero AI image generation)
    markdown_clean, cached_imgs = _cache_markdown_images(markdown_raw)

    # Auto-derive digest if omitted
    digest = (payload.get("digest") or "").strip()
    if not digest:
        plain = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", markdown_clean)
        plain = re.sub(r"[#>*`\[\]()]+", " ", plain)
        plain = re.sub(r"\s+", " ", plain).strip()
        digest = plain[:58] + ("…" if len(plain) > 58 else "")

    # Prepare bespoke cover (900x383 for main, 500x500 for sub) using Gemini's cover image or first real image
    cover_input = (payload.get("cover_image_url") or "").strip()
    cover_bg_local = _download_image_to_previews(cover_input, prefix="covbg") if cover_input else ""
    if not cover_bg_local.startswith("/previews/") and cached_imgs:
        cover_bg_local = cached_imgs[0]
    bg_disk = (PREVIEW_DIR / cover_bg_local.split("/previews/", 1)[1]) if cover_bg_local.startswith("/previews/") else None
    if bg_disk and not bg_disk.exists():
        bg_disk = None

    ts = int(time.time())
    cover_fname = f"cover_web_{role}_{ts}.jpg"
    cover_disk = PREVIEW_DIR / cover_fname
    try:
        if bg_disk is not None:
            # When a REAL cover photo is supplied by Gemini, crop cleanly to WeChat 900x383 / 500x500
            # keeping upper-third faces completely clear (NO dark text box blocking faces or Linux tofu glyphs!)
            src_img = ImageOps.exif_transpose(Image.open(bg_disk)).convert("RGB")
            sw, sh = src_img.size
            if role == "sub":
                side = min(sw, sh)
                left = (sw - side) // 2
                top = max(0, int((sh - side) * 0.22))
                cropped = src_img.crop((left, top, left + side, min(sh, top + side))).resize((500, 500), Image.Resampling.LANCZOS)
            else:
                CW, CH = 900, 383
                target_r = CW / CH
                if (sw / sh) < target_r:
                    nh = int(sw / target_r)
                    # Upper-head bias (0.08) so portrait faces & eyes stay cleanly inside 2.35:1 frame
                    top = max(0, min(sh - nh, int((sh - nh) * 0.08)))
                    cropped = src_img.crop((0, top, sw, top + nh)).resize((CW, CH), Image.Resampling.LANCZOS)
                else:
                    nw = int(sh * target_r)
                    left = (sw - nw) // 2
                    cropped = src_img.crop((left, 0, left + nw, sh)).resize((CW, CH), Image.Resampling.LANCZOS)
            cropped.save(cover_disk, format="JPEG", quality=92, optimize=True)
        elif role == "sub":
            generate_square_cover(
                title=title[:22],
                account_name=account["name"],
                target_path=cover_disk,
                theme_key=theme_style,
                subtitle="次条精选",
            )
        else:
            generate_article_cover(
                title=title[:24],
                account_name=account["name"],
                target_path=cover_disk,
                theme_key=theme_style,
                subtitle="原创专栏 · 实时观察",
            )
        cover_url = f"/previews/{cover_fname}"
        try:
            set_cache(
                f"cov_meta:{cover_fname}",
                json.dumps(
                    {
                        "bg_url": cover_input or (cached_imgs[0] if cached_imgs else ""),
                        "role": role,
                        "title": title[:24],
                        "account_name": account["name"],
                        "theme_style": theme_style,
                    },
                    ensure_ascii=False,
                ),
                90 * 86400,
            )
        except Exception:
            pass
    except Exception:
        cover_url = cover_bg_local if cover_bg_local.startswith("/previews/") else ""

    author_comments = payload.get("author_comments") or []
    if isinstance(author_comments, str):
        author_comments = [x.strip() for x in author_comments.splitlines() if x.strip()]
    author_comments = [str(x).strip() for x in author_comments if str(x).strip()][:6]

    # Format into dual-mode safe WeChat magazine HTML (zero AI disclosure badge since zero AI images)
    html_out, fmt_stats = markdown_to_wechat_html_with_stats(
        markdown_clean,
        theme_key=theme_style,
        account_name=account["name"],
        aigc_disclosure=False,
        article_role=role,
        interaction_question=(author_comments[0] if author_comments else ""),
    )
    qr = audit_article_quality(
        markdown_clean,
        cliche_removed=0,
        deep_chars=len(markdown_clean),
        title=title,
        topic_is_live=True,
    )
    qr.update(fmt_stats)
    try:
        orig_check = check_web_originality_collision(
            title=title,
            markdown_text=markdown_clean,
            article_role=role,
            cjk_chars=int(qr.get("cjk_chars") or 0),
        )
        qr.update(orig_check)
    except Exception:
        pass

    themes = payload.get("themes") or []
    if isinstance(themes, str):
        themes = [x.strip() for x in re.split(r"[,，、/\s]+", themes) if x.strip()]
    themes = [str(x).strip() for x in themes if str(x).strip()][:6]

    source_notes = (payload.get("source_notes") or "").strip()
    origin_tag = (payload.get("origin") or "网页任务模式(MCP)").strip()
    short_theme = THEMES.get(theme_style, {}).get("short") or THEMES.get(theme_style, {}).get("label") or theme_style
    mode_tag = "随机抽选框架" if theme_pick_mode == "random_no_repeat" else ("地域锁定框架" if theme_pick_mode == "locked_regional_sub" else "指定框架")
    recipe_note = f"[{origin_tag} · {mode_tag}：{short_theme}] {schedule_slot}"
    if source_notes:
        recipe_note += f" ｜ 核验备注：{source_notes[:160]}"

    draft = create_draft(
        {
            "topic_id": payload.get("topic_id"),
            "account_id": account["id"],
            "account_name": account["name"],
            "title": title,
            "digest": digest,
            "markdown": markdown_clean,
            "html_content": html_out,
            "themes": themes,
            "recipe_note": recipe_note,
            "theme_style": theme_style,
            "article_role": role,
            "title_candidates": _normalize_title_candidates(payload.get("title_candidates"), title),
            "cover_file": cover_url,
            "quality_report": qr,
            "author_comments": author_comments,
            "schedule_slot": schedule_slot,
            "status": "pending",
            "is_dry_run": is_dry_run(),
        }
    )

    pf_name = f"draft_{draft['id']}_{ts}.html"
    pf_path = PREVIEW_DIR / pf_name
    standalone = build_standalone_preview_page(
        title=draft["title"],
        digest=draft["digest"],
        account_name=account["name"],
        wechat_html=html_out,
        cover_url=cover_url,
        theme_key=theme_style,
        article_role=role,
        author_comments=author_comments,
        schedule_slot=schedule_slot,
    )
    pf_path.write_text(standalone, encoding="utf-8")
    pv_url = f"/previews/{pf_name}"

    updated = update_draft_push_status(
        draft_id=draft["id"],
        status="pending",
        is_dry_run=is_dry_run(),
        wechat_media_id=f"WEB_TASK_{draft['id']}",
        preview_file=pv_url,
        error_msg="",
    )
    return {
        "ok": True,
        "draft_id": updated["id"],
        "account_name": account["name"],
        "title": updated["title"],
        "article_role": role,
        "theme_style": theme_style,
        "theme_label": THEMES.get(theme_style, {}).get("label", theme_style),
        "theme_selection_mode": theme_pick_mode,
        "preview_file": pv_url,
        "cover_file": cover_url,
        "cached_image_count": len(cached_imgs),
        "cjk_chars": qr.get("cjk_chars", 0),
        "human_score": qr.get("human_score", 90),
        "title_ok": qr.get("title_ok", True),
        "original_advice": qr.get("original_advice", ""),
        "status": "pending",
        "message": f"已完成公众号杂志排版并存入待推草稿队列（#{updated['id']}，{account['name']}），等待 agy 或人工一键推送微信草稿箱。",
    }


def _crop_real_cover_image(bg_disk: Path, cover_disk: Path, role: str) -> None:
    src_img = ImageOps.exif_transpose(Image.open(bg_disk)).convert("RGB")
    sw, sh = src_img.size
    if role == "sub":
        side = min(sw, sh)
        left = (sw - side) // 2
        top = max(0, int((sh - side) * 0.22))
        cropped = src_img.crop((left, top, left + side, min(sh, top + side))).resize((500, 500), Image.Resampling.LANCZOS)
    else:
        CW, CH = 900, 383
        target_r = CW / CH
        if (sw / sh) < target_r:
            nh = int(sw / target_r)
            top = max(0, min(sh - nh, int((sh - nh) * 0.08)))
            cropped = src_img.crop((0, top, sw, top + nh)).resize((CW, CH), Image.Resampling.LANCZOS)
        else:
            nw = int(sh * target_r)
            left = (sw - nw) // 2
            cropped = src_img.crop((left, 0, left + nw, sh)).resize((CW, CH), Image.Resampling.LANCZOS)
    cover_disk.parent.mkdir(parents=True, exist_ok=True)
    cropped.save(cover_disk, format="JPEG", quality=92, optimize=True)


def render_draft_preview_live(draft_id: int, theme_override: str = "") -> str:
    """Dynamically render a draft preview HTML from DB (100% immune to Cloud Run ephemeral disk resets)."""
    draft = get_draft(draft_id)
    if not draft:
        raise ValueError(f"草稿 #{draft_id} 不存在")
    md_raw = str(draft.get("markdown") or "")
    acct_name = str(draft.get("account_name") or "公众号")
    role = str(draft.get("article_role") or "main")
    raw_ovr = (theme_override or "").strip()
    if raw_ovr.lower() in ("random", "auto", "rand", "随机"):
        theme_style, _ = pick_random_account_theme(
            account_name=acct_name,
            article_role=role,
            explicit_theme="random",
            last_used_theme=str(draft.get("theme_style") or ""),
        )
    else:
        theme_style = raw_ovr or str(draft.get("theme_style") or "coral_warm")
    cover_url = str(draft.get("cover_file") or "")

    # Always render fresh HTML from markdown so formatter v4.0 magazine upgrades apply to all existing drafts immediately
    md_fixed, cached_imgs = _cache_markdown_images(md_raw)
    comments_list = draft.get("author_comments") or []
    first_q = str(comments_list[0]).strip() if comments_list else ""
    html_out, _ = markdown_to_wechat_html_with_stats(
        md_fixed,
        theme_key=theme_style,
        account_name=acct_name,
        aigc_disclosure=False,
        article_role=role,
        interaction_question=first_q,
    )

    # Ensure cover file exists on disk (re-crop from first real photo or regenerate if missing after Cloud Run restart)
    if cover_url.startswith("/previews/"):
        cov_name = cover_url.split("/previews/", 1)[1]
        cov_path = PREVIEW_DIR / cov_name
        if not cov_path.exists():
            recover_preview_asset(cov_name)
    elif cached_imgs:
        cover_url = cached_imgs[0]

    standalone = build_standalone_preview_page(
        title=str(draft.get("title") or ""),
        digest=str(draft.get("digest") or ""),
        account_name=acct_name,
        wechat_html=html_out,
        cover_url=cover_url,
        theme_key=theme_style,
        article_role=role,
        author_comments=draft.get("author_comments") or [],
        schedule_slot=str(draft.get("schedule_slot") or ""),
    )
    # When served at /api/drafts/{id}/preview, keep /previews/... absolute so images resolve cleanly!
    return standalone


def recover_preview_asset(filename: str) -> Path | None:
    """Serve existing preview file or dynamically rebuild missing HTML/cover/image after Cloud Run restart."""
    safe_name = Path(filename).name
    if not safe_name or safe_name != filename:
        return None
    target = (PREVIEW_DIR / safe_name).resolve()
    if target.parent != PREVIEW_DIR.resolve():
        return None
    if target.exists() and target.stat().st_size > 100:
        return target

    # 1. Missing standalone HTML preview (`draft_<id>_*.html`)
    m_html = re.match(r"^draft_(\d+)_.*\.html$", safe_name)
    if m_html:
        try:
            html_txt = render_draft_preview_live(int(m_html.group(1)))
            target.write_text(html_txt, encoding="utf-8")
            return target
        except Exception:
            return None

    # 2. Missing cached external image (`webimg_*.jpg` / `covbg_*.jpg` / `ext_*.jpg`)
    if re.match(r"^(webimg|covbg|ext)_[a-f0-9]+\.jpg$", safe_name):
        orig_url = (get_cache(f"img_src:{safe_name}") or "").strip()
        if orig_url:
            _download_image_to_previews(orig_url, prefix=safe_name.split("_", 1)[0])
            if target.exists():
                return target
        return None

    # 3. Missing cover JPG (`cover_*.jpg`)
    if re.match(r"^cover_.*\.jpg$", safe_name):
        meta_raw = get_cache(f"cov_meta:{safe_name}")
        meta: dict[str, Any] = {}
        if meta_raw:
            try:
                meta = json.loads(meta_raw)
            except Exception:
                meta = {}
        if not meta:
            # Find matching draft in DB by cover_file
            for d in list_drafts(limit=120):
                if str(d.get("cover_file") or "") == f"/previews/{safe_name}":
                    md_fixed, imgs = _cache_markdown_images(str(d.get("markdown") or ""))
                    meta = {
                        "bg_url": imgs[0] if imgs else "",
                        "role": d.get("article_role") or "main",
                        "title": str(d.get("title") or "")[:24],
                        "account_name": str(d.get("account_name") or "公众号"),
                        "theme_style": str(d.get("theme_style") or "ocean_blue"),
                    }
                    break
        if meta:
            bg_ref = str(meta.get("bg_url") or "")
            bg_local = _download_image_to_previews(bg_ref, prefix="covbg") if bg_ref.startswith(("http://", "https://")) else bg_ref
            bg_disk = (PREVIEW_DIR / bg_local.split("/previews/", 1)[1]) if bg_local.startswith("/previews/") else None
            if bg_disk and not bg_disk.exists():
                recover_preview_asset(bg_disk.name)
            try:
                if bg_disk and bg_disk.exists():
                    _crop_real_cover_image(bg_disk, target, str(meta.get("role") or "main"))
                elif str(meta.get("role") or "main") == "sub":
                    generate_square_cover(
                        title=str(meta.get("title") or "次条精选"),
                        account_name=str(meta.get("account_name") or "公众号"),
                        target_path=target,
                        theme_key=str(meta.get("theme_style") or "ocean_blue"),
                    )
                else:
                    generate_article_cover(
                        title=str(meta.get("title") or "深度观察"),
                        account_name=str(meta.get("account_name") or "公众号"),
                        target_path=target,
                        theme_key=str(meta.get("theme_style") or "ocean_blue"),
                    )
                if target.exists():
                    return target
            except Exception:
                return None
    return None


# ---------------- MCP Streamable HTTP (JSON-RPC 2.0) ----------------

MCP_TOOLS_SCHEMA: list[dict[str, Any]] = [
    {
        "name": "get_morning_and_realtime_topics",
        "description": (
            "获取微信矩阵工作台最新采集的实时素材，包括每日8:00早间资讯（36氪·8点1氪、IT之家·早间科技、虎嗅·早间深度、财联社·早间电报）、"
            "微博文娱榜及全网实时热榜。"
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "category": {
                    "type": "string",
                    "enum": ["morning", "weibo_ent", "realtime", "all"],
                    "description": "morning=早间4大源(36氪/IT之家/虎嗅/财联社); weibo_ent=微博文娱榜; realtime=其他实时热榜; all=全部",
                    "default": "morning",
                },
                "source_name": {
                    "type": "string",
                    "description": "可选，精确按单个渠道名筛选，如 '36氪·8点1氪'、'微博文娱榜'、'知乎热榜'",
                },
                "limit": {
                    "type": "integer",
                    "description": "返回条数上限（默认20，最大60）",
                    "default": 20,
                },
            },
        },
    },
    {
        "name": "get_writing_instructions",
        "description": "读取用户在「写作指令库」中录入的完整写作指示原文（如海外硬核科技V3.0、娱乐爆姐直给陈述双图文范式）。写稿前必须调用以严格遵守用户全部规范。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "instruction_id": {
                    "type": "integer",
                    "description": "可选，指定指令编号；不传则返回全部写作指令的完整原文。",
                },
            },
        },
    },
    {
        "name": "list_target_accounts",
        "description": "列出当前启用的目标公众号档案（账号名、人设、地域侧重、头次条规则、主题色；不含敏感密钥）。",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "submit_written_article",
        "description": (
            "将写完的成稿（含你抓取的真实配图 Markdown URL 与封面图 URL）提交到工作台自动完成微信公众号杂志排版、"
            "横封/方封生成与合规体检，并放入待推送草稿箱队列（严禁自动群发）。"
        ),
        "inputSchema": {
            "type": "object",
            "required": ["title", "markdown"],
            "properties": {
                "title": {"type": "string", "description": "最终文章标题"},
                "markdown": {"type": "string", "description": "完整正文 Markdown（含真实配图 ![说明](https://...)，不含一级 # 标题）"},
                "account_name": {"type": "string", "description": "目标公众号名称，如 '潮潮星球' 或 '研灵同学'"},
                "digest": {"type": "string", "description": "微信卡片摘要（35-60字）"},
                "article_role": {"type": "string", "enum": ["main", "sub"], "default": "main", "description": "main=头条(900x383横封), sub=次条(500x500方封)"},
                "schedule_slot": {"type": "string", "description": "建议排期槽位，如 '第 1 组 · 08:45 · 头条'"},
                "cover_image_url": {"type": "string", "description": "你抓到的真实封面原图 URL（严禁 AI 生图）"},
                "title_candidates": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "可选，3-5个备选标题",
                },
                "author_comments": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "可选，4条作者视角互动评论（不冒充读者）",
                },
                "themes": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "可选，2-4个主题标签",
                },
                "theme_style": {
                    "type": "string",
                    "default": "random",
                    "description": (
                        "排版框架键名。默认请留空或传 'random'！系统会自动在该账号专属的 4 款独立排版框架中不重复随机抽取："
                        "潮潮星球头条随机抽取 film_archive(暗房影志) / rouge_cover(红黑封面) / city_pocket(都市口袋刊) / metro_edit(都市夜刊)，"
                        "潮潮星球地域次条自动锁定 metro_edit(CITY BRIEF)；"
                        "研灵同学随机抽取 coral_warm(暖陶内刊) / policy_digest(决策简报) / signal_lab(信号实验室) / blueprint_log(工程手记)。"
                        "仅当用户明确点名指定某一款时才传具体键名。"
                    ),
                },
                "source_notes": {"type": "string", "description": "可选，发稿前核验来源与版权备注（不混入正文）"},
            },
        },
    },
    {
        "name": "list_pending_layout_drafts",
        "description": "查看工作台「待推送/已排版」的最新草稿列表，确认成稿编号、预览链接与合规评分。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "default": 15},
            },
        },
    },
]


def verify_mcp_auth(auth_header: str, query_token: str = "") -> bool:
    expected = (os.getenv("MCP_AUTH_TOKEN") or "").strip()
    if not expected:
        return True
    if query_token and query_token.strip() == expected:
        return True
    if auth_header:
        parts = auth_header.strip().split(None, 1)
        if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip() == expected:
            return True
    return False


async def _execute_mcp_tool(name: str, args: dict[str, Any], base_url: str) -> dict[str, Any]:
    if name == "get_morning_and_realtime_topics":
        category = str(args.get("category") or "morning").strip().lower()
        source_name = str(args.get("source_name") or "").strip()
        limit = max(1, min(60, int(args.get("limit") or 20)))
        all_items = list_topics(limit=350)
        filtered = []
        for it in all_items:
            sn = str(it.get("source_name") or "")
            if source_name and sn != source_name:
                continue
            if not source_name:
                if category == "morning" and sn not in MORNING_SOURCES:
                    continue
                if category == "weibo_ent" and sn != "微博文娱榜":
                    continue
                if category == "realtime" and sn in MORNING_SOURCES:
                    continue
            filtered.append(
                {
                    "id": it.get("id"),
                    "source_name": sn,
                    "title": it.get("title"),
                    "raw_heat": it.get("raw_heat"),
                    "board_rank": it.get("board_rank"),
                    "category_basket": it.get("category_basket"),
                    "weight_score": it.get("weight_score"),
                    "fact_summary": (it.get("fact_summary") or "")[:240],
                    "source_url": it.get("source_url") or "",
                    "cover_image": it.get("cover_image") or "",
                }
            )
            if len(filtered) >= limit:
                break
        return {"category": category, "count": len(filtered), "items": filtered}

    if name == "get_writing_instructions":
        iid = args.get("instruction_id")
        if iid is not None:
            one = get_writing_instruction(int(iid))
            if not one:
                raise ValueError(f"未找到编号为 {iid} 的写作指令")
            return {"count": 1, "items": [one]}
        items = list_writing_instructions()
        return {"count": len(items), "items": items}

    if name == "list_target_accounts":
        safe = []
        for a in list_accounts(only_enabled=True):
            aname = str(a.get("name") or "")
            if "潮潮" in aname:
                fw_info = {
                    "headline_frameworks": list(CHAO_HEADLINE_THEMES),
                    "sub_framework": "metro_edit (locked CITY BRIEF)",
                    "selection_mode": "random_no_repeat (pass theme_style='random' or omit)",
                }
            elif "研灵" in aname:
                fw_info = {
                    "headline_frameworks": list(YANLING_HEADLINE_THEMES),
                    "sub_framework": "random across YANLING_HEADLINE_THEMES",
                    "selection_mode": "random_no_repeat (pass theme_style='random' or omit)",
                }
            else:
                fw_info = {"selection_mode": "random_no_repeat"}
            safe.append(
                {
                    "id": a.get("id"),
                    "name": aname,
                    "platform_pool": a.get("platform_pool"),
                    "persona": a.get("persona"),
                    "region_focus": a.get("region_focus"),
                    "audience_profile": a.get("audience_profile"),
                    "theme_color": "random",
                    "layout_frameworks": fw_info,
                    "main_article_rule": a.get("main_article_rule"),
                    "sub_article_rule": a.get("sub_article_rule"),
                }
            )
        return {"count": len(safe), "accounts": safe}

    if name == "submit_written_article":
        res = ingest_external_written_article({**args, "origin": "Gemini网页任务(MCP)"})
        did = res.get("draft_id")
        if base_url and did:
            res["preview_url"] = f"{base_url.rstrip('/')}/api/drafts/{did}/preview"
        elif base_url and res.get("preview_file"):
            res["preview_url"] = base_url.rstrip("/") + res["preview_file"]
        return res

    if name == "list_pending_layout_drafts":
        limit = max(1, min(40, int(args.get("limit") or 15)))
        rows = list_drafts(limit=limit)
        out = []
        for d in rows:
            did = d.get("id")
            pf = d.get("preview_file") or ""
            out.append(
                {
                    "id": did,
                    "account_name": d.get("account_name"),
                    "title": d.get("title"),
                    "article_role": d.get("article_role"),
                    "theme_style": d.get("theme_style"),
                    "schedule_slot": d.get("schedule_slot"),
                    "status": d.get("status"),
                    "created_at": d.get("created_at"),
                    "preview_url": f"{base_url.rstrip('/')}/api/drafts/{did}/preview" if (base_url and did) else pf,
                }
            )
        return {"count": len(out), "drafts": out}

    raise ValueError(f"未知 MCP 工具: {name}")


async def handle_mcp_jsonrpc(body: Any, base_url: str, session_id: str | None = None) -> tuple[int, dict[str, Any] | None, dict[str, str]]:
    """Process one JSON-RPC 2.0 MCP message (Streamable HTTP)."""
    headers: dict[str, str] = {}
    if not isinstance(body, dict):
        return 400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}, headers

    req_id = body.get("id")
    method = str(body.get("method") or "")
    params = body.get("params") if isinstance(body.get("params"), dict) else {}

    # Notifications (no id) -> 202 Accepted
    if req_id is None and method.startswith("notifications/"):
        return 202, None, headers

    if method == "initialize":
        proto = str(params.get("protocolVersion") or "2025-03-26")
        sid = session_id or uuid.uuid4().hex
        headers["Mcp-Session-Id"] = sid
        return (
            200,
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": proto,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "wechat-matrix-console", "version": "1.0.0"},
                    "instructions": (
                        "这是微信矩阵工作台远程 MCP 服务。写稿前请先调用 get_writing_instructions 读取用户的完整写作指令，"
                        "并调用 get_morning_and_realtime_topics 获取今日早间资讯或微博文娱榜素材；写完后调用 submit_written_article 提交成稿与真实配图。"
                        "提交时 theme_style 请默认留空或传 'random'，工作台会自动在潮潮星球的 4 款专属框架与研灵同学的 4 款专属框架中每次不重复随机抽取完成排版（潮潮地域次条自动锁定 metro_edit）。"
                    ),
                },
            },
            headers,
        )

    if method == "ping":
        return 200, {"jsonrpc": "2.0", "id": req_id, "result": {}}, headers

    if method == "tools/list":
        return 200, {"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS_SCHEMA}}, headers

    if method == "tools/call":
        tool_name = str(params.get("name") or "")
        tool_args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        try:
            result_obj = await _execute_mcp_tool(tool_name, tool_args, base_url=base_url)
            return (
                200,
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(result_obj, ensure_ascii=False, indent=2)}],
                        "isError": False,
                    },
                },
                headers,
            )
        except Exception as exc:
            return (
                200,
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)}],
                        "isError": True,
                    },
                },
                headers,
            )

    return (
        200,
        {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}},
        headers,
    )
