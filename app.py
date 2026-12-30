from __future__ import annotations

import asyncio
from collections import Counter
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from contextlib import asynccontextmanager
from typing import Any

import httpx
import uvicorn
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from src.analytics import (
    build_sample_import_csv,
    generate_diagnostic_report,
    get_analytics_dashboard,
    get_api_monitor_dashboard,
    import_metrics_file,
    sync_verified_accounts_datacube,
    test_account_api_connection,
)
from src.analyzer import analyze_pending_topics
from src.benchmark import (
    create_or_update_skeleton,
    create_or_update_writing_instruction,
    delete_skeleton,
    delete_writing_instruction,
    get_benchmark_dashboard,
    get_writing_instruction,
    import_benchmark_file,
    init_benchmark_tables,
    list_skeletons,
    list_writing_instructions,
    parse_and_teardown_wechat_url,
    seed_benchmark_demo,
)
from src.config import (
    ASSETS_DIR,
    PLATFORM_POOLS,
    PREVIEW_DIR,
    STATIC_DIR,
    get_agy_model,
    get_agy_path,
    get_fetch_cron_hours,
    get_gemini_api_key,
    get_gemini_model,
    get_host_port,
    get_hot_api_base,
    get_wechat_api_base,
    get_writer_engine,
    is_dry_run,
    is_scheduler_enabled,
    set_env_key,
)
from src.cover_gen import ensure_default_cover, generate_article_cover
from src.db import (
    INGREDIENT_BASKETS,
    clear_demo_data,
    create_or_update_account,
    delete_account,
    delete_draft,
    get_cache,
    get_conn,
    get_draft,
    has_demo_data,
    init_db,
    insert_raw_topics,
    list_accounts,
    list_draft_dates,
    list_drafts,
    list_topics,
    seed_demo_data,
    set_cache,
    update_draft_content,
)
from src.fetcher import fetch_all_hot_topics
from src.formatter import THEMES, build_standalone_preview_page, markdown_to_wechat_html, markdown_to_wechat_html_with_stats, pick_random_account_theme
from src.mcp_bridge import (
    MCP_TOOLS_SCHEMA,
    handle_mcp_jsonrpc,
    ingest_external_written_article,
    recover_preview_asset,
    render_draft_preview_live,
    verify_mcp_auth,
)
from src.wechat_draft import (
    batch_generate_and_push,
    cook_and_dispatch_order,
    generate_and_push_single,
    one_click_generate_for_account,
    push_existing_draft_to_wechat,
    regenerate_draft,
)
from src.originality_guard import check_web_originality_collision
from src.writer import audit_article_quality, run_agy_stream_prompt

scheduler = AsyncIOScheduler()
BJ_TZ = timezone(timedelta(hours=8))
_fetch_lock = asyncio.Lock()
_fetch_running = False
AUTO_STALE_SECONDS = 2 * 3600
CLOUD_SYNC_URL = os.getenv("CLOUD_WORKBENCH_URL", "https://wechat-matrix-studio.cloud.run").strip().rstrip("/")
FIXED_DAILY_SLOTS = [
    {"group": 1, "name": "早间档", "crawl_time": "07:45", "prod_time": "08:00", "chao_pub": "08:45", "yl_pub": "08:30"},
    {"group": 2, "name": "午间档", "crawl_time": "10:45", "prod_time": "11:00", "chao_pub": "11:50", "yl_pub": "11:45"},
    {"group": 3, "name": "傍晚档", "crawl_time": "16:45", "prod_time": "17:00", "chao_pub": "17:50", "yl_pub": "17:45"},
    {"group": 4, "name": "晚间档", "crawl_time": "19:45", "prod_time": "20:00", "chao_pub": "20:40", "yl_pub": "20:35"},
]


def _now_bj() -> datetime:
    return datetime.now(BJ_TZ)


def _save_fetch_report(res: dict[str, Any], inserted_count: int, analyzed_count: int) -> dict[str, Any]:
    now_s = _now_bj().strftime("%Y-%m-%d %H:%M:%S")
    report = {
        "fetched_at": now_s,
        "fetched_raw": len(res.get("items", [])),
        "inserted_new": inserted_count,
        "analyzed_count": analyzed_count,
        "ok_channels": int(res.get("ok_channels") or 0),
        "total_channels": int(res.get("total_channels") or 0),
        "failed_channels": list(res.get("failed_channels") or []),
        "complete": bool(res.get("complete", False)),
    }
    set_cache("last_fetch_at", now_s, 30 * 86400)
    set_cache("last_fetch_report", json.dumps(report, ensure_ascii=False), 30 * 86400)
    return report


def _get_last_fetch_report() -> dict[str, Any]:
    raw = get_cache("last_fetch_report") or ""
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except Exception:
        return {}


async def _poke_cloud_fetch_if_local() -> None:
    """When running locally, also wake Cloud Run to crawl so GitHub Actions cron drops never leave Cloud stale."""
    if os.getenv("K_SERVICE") or not CLOUD_SYNC_URL:
        return
    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            await client.post(f"{CLOUD_SYNC_URL}/api/topics/fetch-and-analyze", json={})
    except Exception:
        pass


def _next_2h_slot_bj() -> str:
    now = _now_bj()
    next_hour = ((now.hour // 2) + 1) * 2
    if next_hour >= 24:
        nxt = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        nxt = now.replace(hour=next_hour, minute=0, second=0, microsecond=0)
    return nxt.strftime("%Y-%m-%d %H:%M:%S")


async def scheduled_fetch_and_analyze_job() -> None:
    global _fetch_running
    if _fetch_lock.locked():
        return
    async with _fetch_lock:
        _fetch_running = True
        try:
            res = await fetch_all_hot_topics()
            inserted = insert_raw_topics(res.get("items", []))
            analysis = await asyncio.to_thread(analyze_pending_topics)
            _save_fetch_report(res, len(inserted), int(analysis.get("analyzed_count") or 0))
            asyncio.create_task(_poke_cloud_fetch_if_local())
        finally:
            _fetch_running = False


def _trigger_if_stale_2h() -> None:
    """On serverless/Cloud Run where in-process cron may sleep, auto-refresh if data is older than 2 hours."""
    if _fetch_running or _fetch_lock.locked():
        return
    last_s = (get_cache("last_fetch_at") or "").strip()
    is_stale = True
    if last_s:
        try:
            last_dt = datetime.strptime(last_s[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=BJ_TZ)
            is_stale = (_now_bj() - last_dt).total_seconds() >= AUTO_STALE_SECONDS
        except ValueError:
            is_stale = True
    if is_stale:
        asyncio.create_task(scheduled_fetch_and_analyze_job())


def _apply_scheduler_config() -> None:
    enabled = is_scheduler_enabled()
    hours = get_fetch_cron_hours()
    if enabled:
        if not scheduler.running:
            scheduler.start()
        scheduler.add_job(
            scheduled_fetch_and_analyze_job,
            CronTrigger(hour=hours, minute=0, timezone=BJ_TZ),
            id="daily_hot_fetch",
            replace_existing=True,
        )
        # Guaranteed pre-slot refresh 15 minutes before 08:00, 14:00 (next-day pre-draft) & every fixed slot (11/17/20/22 BJ)
        scheduler.add_job(
            scheduled_fetch_and_analyze_job,
            CronTrigger(hour="7,10,13,16,19,21", minute=45, timezone=BJ_TZ),
            id="pre_slot_hot_fetch",
            replace_existing=True,
        )
    else:
        for jid in ("daily_hot_fetch", "pre_slot_hot_fetch"):
            if scheduler.running and scheduler.get_job(jid):
                scheduler.remove_job(jid)


def _get_next_auto_fetch_at() -> str:
    if is_scheduler_enabled() and scheduler.running:
        times = []
        for jid in ("daily_hot_fetch", "pre_slot_hot_fetch"):
            job = scheduler.get_job(jid)
            if job and job.next_run_time:
                times.append(job.next_run_time.astimezone(BJ_TZ))
        if times:
            return min(times).strftime("%Y-%m-%d %H:%M:%S")
    return _next_2h_slot_bj()


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_default_cover()
    init_db()
    init_benchmark_tables()
    seed_demo_data(force=False)
    seed_benchmark_demo(force=False)
    if len(list_topics(limit=20)) < 15:
        async def _warmup_fetch() -> None:
            try:
                await scheduled_fetch_and_analyze_job()
            except Exception:
                pass
        asyncio.create_task(_warmup_fetch())
    if is_scheduler_enabled():
        _apply_scheduler_config()
    yield
    if scheduler.running:
        scheduler.shutdown(wait=False)


app = FastAPI(title="WeChat Matrix Console", version="3.0.0", lifespan=lifespan)

app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/previews/{filename}", include_in_schema=False)
async def serve_preview_asset(filename: str):
    path = await asyncio.to_thread(recover_preview_asset, filename)
    if not path or not path.exists():
        raise HTTPException(status_code=404, detail="预览文件不存在或已过期")
    return FileResponse(str(path), headers={"Cache-Control": "no-cache"})


@app.get("/api/drafts/{draft_id}/preview", include_in_schema=False)
async def api_draft_preview_live(draft_id: int, theme: str = Query("")) -> HTMLResponse:
    try:
        html_txt = await asyncio.to_thread(render_draft_preview_live, draft_id, theme)
        # Ensure relative preview image paths resolve cleanly under /api/drafts/{id}/preview
        html_fixed = re.sub(
            r'(<img\b[^>]*\bsrc=["\'])(?!https?://|/|data:)([^"\']+)(["\'])',
            r"\1/previews/\2\3",
            html_txt,
            flags=re.I,
        )
        return HTMLResponse(content=html_fixed, headers={"Cache-Control": "no-store"})
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


class SettingsUpdateIn(BaseModel):
    dry_run: bool | None = None
    wechat_api_base: str | None = None
    gemini_api_key: str | None = None
    writer_engine: str | None = None
    agy_model: str | None = None
    scheduler_enabled: bool | None = None
    fetch_cron_hours: str | None = None


class ManualTopicsIn(BaseModel):
    platform_pool: str = "小红书"
    source_name: str = "小红书·生活精选"
    raw_excerpt: str = ""
    lines: list[str] = Field(default_factory=list)


class CookOrderIn(BaseModel):
    topic_ids: list[int]
    account_ids: list[int]
    chosen_ingredients: list[str] = Field(default_factory=list)
    cooking_angle: str = ""
    chef_note: str = ""
    push_to_draft_box: bool = True
    use_deep_fetch: bool = True
    deep_polish: bool = False
    benchmark_article_id: int | None = None


class BenchmarkUrlIn(BaseModel):
    url: str
    fallback_account: str = ""


class WritingInstructionIn(BaseModel):
    name: str = ""
    content: str


class SkeletonIn(BaseModel):
    bm_account_name: str = "自定义骨架"
    title: str
    title_formula: str = ""
    opening_hook: str = ""
    structure_skeleton: list[str] | str = Field(default_factory=list)
    winning_reason: str = ""
    themes: list[str] | str = Field(default_factory=list)
    url: str = ""


class DraftUpdateIn(BaseModel):
    title: str
    digest: str = ""
    markdown: str
    theme_style: str | None = None
    title_candidates: list[Any] | None = None
    recipe_note: str | None = None
    author_comments: list[str] | str | None = None
    schedule_slot: str | None = None
    cover_image_url: str | None = None


class ExternalArticleIngestIn(BaseModel):
    title: str = ""
    markdown: str
    account_name: str = ""
    account_id: int | None = None
    digest: str = ""
    article_role: str = "main"
    schedule_slot: str = ""
    cover_image_url: str = ""
    title_candidates: list[Any] = Field(default_factory=list)
    author_comments: list[str] | str = Field(default_factory=list)
    themes: list[str] | str = Field(default_factory=list)
    theme_style: str = ""
    source_notes: str = ""
    origin: str = "网页任务粘贴导入"


class DraftRegenerateIn(BaseModel):
    cooking_angle: str = ""
    chef_note: str = ""
    push_to_draft_box: bool = False


class PreviewMarkdownIn(BaseModel):
    markdown: str
    theme_style: str = "ocean_blue"
    account_name: str = ""


class AnalyticsReportIn(BaseModel):
    days: int = 7
    account_id: int | None = None


class SyncOfficialIn(BaseModel):
    days: int = 7
    account_id: int | None = None


class AccountIn(BaseModel):
    name: str
    platform_pool: str = "知乎"
    appid: str = ""
    secret: str = ""
    is_verified: bool = False
    persona: str = ""
    preferred_themes: list[str] | str = Field(default_factory=list)
    theme_color: str = "ocean_blue"
    cover_path: str = "assets/default_cover.jpg"
    enabled: bool = True
    prompt_template: str = ""
    audience_profile: str = ""
    region_focus: str = ""
    main_article_rule: str = "正常采集热点新闻深度改写"
    sub_enabled: bool = True
    sub_category: str = "地域类别"
    sub_article_rule: str = "结合本号地域倾向抓取本地生活或地域话题生成副稿"
    style_samples: str = ""


@app.get("/", include_in_schema=False)
async def serve_console():
    return FileResponse(
        STATIC_DIR / "index.html",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"},
    )


@app.get("/api/system/status")
async def api_system_status() -> dict[str, Any]:
    _trigger_if_stale_2h()
    agy_path = get_agy_path()
    return {
        "dry_run": is_dry_run(),
        "writer_engine": get_writer_engine(),
        "agy_installed": bool(agy_path),
        "agy_path": agy_path,
        "agy_model": get_agy_model(),
        "gemini_configured": bool(get_gemini_api_key()),
        "gemini_model": get_gemini_model(),
        "wechat_api_base": get_wechat_api_base(),
        "hot_api_base": get_hot_api_base(),
        "scheduler_enabled": is_scheduler_enabled(),
        "fetch_cron_hours": get_fetch_cron_hours(),
        "pre_slot_crawl_times_bj": "07:45, 10:45, 13:45, 16:45, 19:45, 21:45",
        "next_auto_fetch_at": _get_next_auto_fetch_at(),
        "last_fetch_at": get_cache("last_fetch_at") or "",
        "last_fetch_report": _get_last_fetch_report(),
        "has_demo_data": has_demo_data(),
        "themes": {k: v["label"] for k, v in THEMES.items()},
        "platform_pools": PLATFORM_POOLS,
        "ingredient_baskets": INGREDIENT_BASKETS,
    }


@app.post("/api/system/settings")
async def api_update_settings(body: SettingsUpdateIn) -> dict[str, Any]:
    if body.dry_run is not None:
        set_env_key("DRY_RUN", "true" if body.dry_run else "false")
    if body.wechat_api_base is not None and body.wechat_api_base.strip():
        set_env_key("WECHAT_API_BASE", body.wechat_api_base.strip())
    if body.gemini_api_key is not None:
        set_env_key("GEMINI_API_KEY", body.gemini_api_key.strip())
    if body.writer_engine is not None and body.writer_engine.strip().lower() in ("agy", "gemini", "local"):
        set_env_key("WRITER_ENGINE", body.writer_engine.strip().lower())
    if body.agy_model is not None:
        set_env_key("AGY_MODEL", body.agy_model.strip())
    if body.scheduler_enabled is not None:
        set_env_key("ENABLE_SCHEDULER", "true" if body.scheduler_enabled else "false")
    if body.fetch_cron_hours is not None and body.fetch_cron_hours.strip():
        set_env_key("FETCH_CRON_HOURS", body.fetch_cron_hours.strip())
    if body.scheduler_enabled is not None or body.fetch_cron_hours is not None:
        _apply_scheduler_config()
    return await api_system_status()


@app.post("/api/system/test-agy")
async def api_test_agy() -> dict[str, Any]:
    try:
        res = await asyncio.to_thread(
            run_agy_stream_prompt,
            "Reply with exactly: OK",
            None,
            45,
        )
        return {
            "ok": True,
            "response": (res.get("response") or "").strip(),
            "duration_seconds": res.get("duration_seconds"),
            "usage": res.get("usage"),
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@app.delete("/api/demo-data")
async def api_clear_demo_data() -> dict[str, Any]:
    deleted = clear_demo_data()
    with get_conn() as conn:
        conn.execute("DELETE FROM benchmark_articles WHERE is_demo = 1")
        conn.execute("DELETE FROM benchmark_accounts WHERE is_demo = 1")
    return {"ok": True, "deleted": deleted, "has_demo_data": has_demo_data()}


@app.post("/api/demo-data/reset")
async def api_reset_demo_data() -> dict[str, Any]:
    seed_demo_data(force=True)
    seed_benchmark_demo(force=True)
    await scheduled_fetch_and_analyze_job()
    return {"ok": True, "has_demo_data": has_demo_data()}


@app.get("/api/topics")
async def api_list_topics(
    source_name: str = Query("全部"),
    category_basket: str = Query("全部"),
    platform_pool: str = Query("全部"),
    search: str = Query(""),
    min_weight: int = Query(0, ge=0, le=100),
    limit: int = Query(220, ge=1, le=400),
) -> dict[str, Any]:
    _trigger_if_stale_2h()
    all_unfiltered = list_topics(limit=400)
    basket_counts = Counter(x.get("category_basket", "社会民生") for x in all_unfiltered)
    channel_counts = Counter(x.get("source_name", "热榜") for x in all_unfiltered)
    items = list_topics(
        category_basket=category_basket,
        platform_pool=platform_pool,
        search=search,
        min_weight=min_weight,
        limit=limit,
    )
    if source_name and source_name != "全部":
        items = [x for x in items if x.get("source_name") == source_name]
    return {
        "items": items,
        "total": len(items),
        "all_total": len(all_unfiltered),
        "basket_counts": dict(basket_counts),
        "channel_counts": dict(channel_counts),
    }


@app.post("/api/topics/fetch-and-analyze")
async def api_fetch_and_analyze() -> dict[str, Any]:
    fetched = await fetch_all_hot_topics()
    raw_items = fetched.get("items", [])
    inserted_ids = insert_raw_topics(raw_items)
    analysis_res = await asyncio.to_thread(analyze_pending_topics)
    report = _save_fetch_report(fetched, len(inserted_ids), int(analysis_res.get("analyzed_count") or 0))
    return {
        "fetched_raw": len(raw_items),
        "inserted_new": len(inserted_ids),
        "analyzed_count": analysis_res.get("analyzed_count", 0),
        "analysis_mode": analysis_res.get("mode"),
        "notice": analysis_res.get("notice", ""),
        "ok_channels": report["ok_channels"],
        "total_channels": report["total_channels"],
        "failed_channels": report["failed_channels"],
        "complete": report["complete"],
        "sources": fetched.get("sources", []),
    }


@app.post("/api/topics/manual")
async def api_manual_import_topics(body: ManualTopicsIn) -> dict[str, Any]:
    raw_items = [
        {
            "title": line.strip(),
            "platform_pool": body.platform_pool,
            "source_name": body.source_name or "小红书·生活精选",
            "raw_heat": "编辑精选",
            "raw_excerpt": body.raw_excerpt.strip(),
        }
        for line in body.lines
        if line.strip()
    ]
    if not raw_items:
        raise HTTPException(status_code=400, detail="请输入至少一条标题")
    inserted_ids = insert_raw_topics(raw_items)
    analysis_res = await asyncio.to_thread(analyze_pending_topics)
    set_cache("last_fetch_at", _now_bj().strftime("%Y-%m-%d %H:%M:%S"), 30 * 86400)
    return {
        "inserted_new": len(inserted_ids),
        "analyzed_count": analysis_res.get("analyzed_count", 0),
        "notice": analysis_res.get("notice", ""),
    }


@app.post("/api/drafts/cook")
async def api_cook_order(body: CookOrderIn) -> dict[str, Any]:
    try:
        bench_art = None
        if body.benchmark_article_id:
            bench_art = get_writing_instruction(int(body.benchmark_article_id))
            if not bench_art:
                dash = get_benchmark_dashboard()
                for ar in dash.get("articles", []):
                    if int(ar.get("id") or 0) == int(body.benchmark_article_id):
                        bench_art = ar
                        break
        return await asyncio.to_thread(
            cook_and_dispatch_order,
            body.topic_ids,
            body.account_ids,
            body.chosen_ingredients,
            body.cooking_angle,
            body.chef_note,
            body.push_to_draft_box,
            body.use_deep_fetch,
            body.deep_polish,
            bench_art,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/schedule/overview")
async def api_schedule_overview() -> dict[str, Any]:
    now = _now_bj()
    today_str = now.strftime("%Y-%m-%d")
    tomorrow_dt = now + timedelta(days=1)
    tomorrow_str = tomorrow_dt.strftime("%Y-%m-%d")

    all_drafts = list_drafts(limit=200)
    accounts = list_accounts(only_enabled=False)
    target_names = ["潮潮星球", "研灵同学"]

    def _match_draft(target_date: str, group_num: int, acc_name: str, role: str, is_tomorrow: bool) -> dict[str, Any] | None:
        g_tags = (f"第 {group_num} 组", f"第{group_num}组", f"第{group_num}/4组")
        for d in all_drafts:
            if acc_name not in str(d.get("account_name") or ""):
                continue
            d_role = str(d.get("article_role") or "main")
            if d_role != role:
                continue
            slot = str(d.get("schedule_slot") or "")
            c_date = str(d.get("created_at") or "")[:10]
            if is_tomorrow:
                is_tmr_tag = (target_date in slot) or (target_date[5:] in slot) or ("明日" in slot) or ("明天" in slot)
                if not is_tmr_tag:
                    continue
            else:
                if tomorrow_str in slot:
                    continue
                if c_date != target_date and target_date not in slot:
                    continue
                if (target_date not in slot) and ("明日" in slot or "明天" in slot):
                    continue
            if any(t in slot for t in g_tags):
                return {
                    "id": d.get("id"),
                    "title": d.get("title"),
                    "status": d.get("status"),
                    "theme_style": d.get("theme_style"),
                    "schedule_slot": slot,
                    "created_at": d.get("created_at"),
                    "preview_url": f"/api/drafts/{d.get('id')}/preview",
                }
        return None

    def _build_day_slots(day_str: str, is_tomorrow: bool) -> list[dict[str, Any]]:
        out = []
        for s in FIXED_DAILY_SLOTS:
            g = s["group"]
            prod_h = int(s["prod_time"].split(":")[0])
            items = []
            done_cnt = 0
            for acc in target_names:
                pub_t = s["chao_pub"] if "潮潮" in acc else s["yl_pub"]
                for role in ("main", "sub"):
                    matched = _match_draft(day_str, g, acc, role, is_tomorrow)
                    if matched:
                        done_cnt += 1
                    items.append({
                        "account_name": acc,
                        "article_role": role,
                        "role_label": "头条" if role == "main" else "次条",
                        "suggested_publish_time": pub_t,
                        "draft": matched,
                    })
            if done_cnt == 4:
                state = "ready"
                state_label = "已入草稿队列 (4/4)"
            elif is_tomorrow:
                state = "scheduled_tomorrow"
                state_label = "待今日 14:00 预写次日稿" if done_cnt == 0 else f"已预排 ({done_cnt}/4)"
            elif now.hour < prod_h:
                state = "upcoming"
                state_label = f"待今日 {s['prod_time']} 整点触发"
            else:
                state = "partial" if done_cnt > 0 else "missing"
                state_label = f"已入库 {done_cnt}/4（待补齐）"
            out.append({
                "date": day_str,
                "group": g,
                "name": s["name"],
                "crawl_time": s["crawl_time"],
                "prod_time": s["prod_time"],
                "state": state,
                "state_label": state_label,
                "done_count": done_cnt,
                "total_count": 4,
                "items": items,
            })
        return out

    acc_binding = []
    for a in accounts:
        if any(t in str(a.get("name") or "") for t in target_names):
            has_cred = bool((a.get("appid") or "").strip() and (a.get("secret") or "").strip() and not str(a.get("appid") or "").startswith("wx_demo_"))
            acc_binding.append({
                "id": a.get("id"),
                "name": a.get("name"),
                "enabled": bool(a.get("enabled")),
                "wechat_bound": has_cred,
            })

    return {
        "beijing_now": now.strftime("%Y-%m-%d %H:%M:%S"),
        "today": today_str,
        "tomorrow": tomorrow_str,
        "fixed_daily_policy": "每天 14:00（北京时间）提前预写次日（含次日 08:00-09:00 早间档）4 组推文并挂入明日定时排期；08:00 / 11:00 / 17:00 / 20:00 仅巡检补缺（严禁自动群发）；出稿前 15 分钟（07:45 / 10:45 / 13:45 / 16:45 / 19:45 / 21:45）自动补采全渠道热榜。",
        "fetch_health": {
            "scheduler_enabled": is_scheduler_enabled(),
            "fetch_cron_hours": get_fetch_cron_hours(),
            "pre_slot_crawl_times_bj": "07:45, 10:45, 13:45, 16:45, 19:45, 21:45",
            "last_fetch_at": get_cache("last_fetch_at") or "",
            "next_auto_fetch_at": _get_next_auto_fetch_at(),
            "report": _get_last_fetch_report(),
        },
        "publish_safety": {
            "dry_run": is_dry_run(),
            "auto_publish_forbidden": True,
            "accounts": acc_binding,
        },
        "today_slots": _build_day_slots(today_str, False),
        "tomorrow_slots": _build_day_slots(tomorrow_str, True),
    }


@app.get("/api/drafts")
async def api_list_drafts(
    account_id: int | None = Query(None),
    status: str = Query("all"),
    date_str: str = Query(""),
    scope: str = Query("all"),
) -> dict[str, Any]:
    now_bj = _now_bj()
    today_str = now_bj.strftime("%Y-%m-%d")
    tomorrow_str = (now_bj + timedelta(days=1)).strftime("%Y-%m-%d")
    items = list_drafts(account_id=account_id, status=status, date_str=date_str, scope=scope)
    dates = list_draft_dates()
    tomorrow_total = len(list_drafts(account_id=account_id, status=status, scope="tomorrow", limit=200))
    today_total = len(list_drafts(account_id=account_id, status=status, scope="today", limit=200))
    history_total = len(list_drafts(account_id=account_id, status=status, scope="history", limit=200))
    return {
        "items": items,
        "total": len(items),
        "today": today_str,
        "tomorrow": tomorrow_str,
        "tomorrow_total": tomorrow_total,
        "today_total": today_total,
        "history_total": history_total,
        "all_total": tomorrow_total + today_total + history_total,
        "dates": dates,
    }


@app.get("/api/drafts/{draft_id}")
async def api_get_draft(draft_id: int) -> dict[str, Any]:
    d = get_draft(draft_id)
    if not d:
        raise HTTPException(status_code=404, detail="草稿不存在")
    return d


@app.delete("/api/drafts/{draft_id}")
async def api_delete_draft(draft_id: int) -> dict[str, Any]:
    deleted = delete_draft(draft_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="草稿不存在")
    pf = (deleted.get("preview_file") or "").strip()
    if pf.startswith("/previews/"):
        fname = pf.split("/previews/", 1)[1]
        if "/" not in fname and "\\" not in fname and ".." not in fname:
            target = (PREVIEW_DIR / fname).resolve()
            if target.parent == PREVIEW_DIR.resolve() and target.exists():
                try:
                    target.unlink()
                except Exception:
                    pass
    return {"ok": True, "deleted_id": draft_id}


@app.post("/api/drafts/{draft_id}/regenerate")
async def api_regenerate_draft(draft_id: int, body: DraftRegenerateIn) -> dict[str, Any]:
    try:
        return await asyncio.to_thread(
            regenerate_draft,
            draft_id,
            body.cooking_angle,
            body.chef_note,
            body.push_to_draft_box,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/drafts/preview-markdown")
async def api_preview_markdown(body: PreviewMarkdownIn) -> dict[str, str]:
    return {"html_content": markdown_to_wechat_html(body.markdown, body.theme_style, body.account_name)}


@app.put("/api/drafts/{draft_id}")
async def api_update_draft(draft_id: int, body: DraftUpdateIn) -> dict[str, Any]:
    try:
        existing = get_draft(draft_id)
        if not existing:
            raise ValueError(f"草稿 #{draft_id} 不存在")
        req_style = (body.theme_style or "").strip()
        if req_style.lower() in ("random", "auto", "rand", "随机"):
            style, _ = pick_random_account_theme(
                account_name=existing["account_name"],
                article_role=str(existing.get("article_role") or "main"),
                explicit_theme="random",
                last_used_theme=str(existing.get("theme_style") or ""),
            )
        else:
            style = req_style or existing.get("theme_style") or "coral_warm"
        html_out, fmt_stats = markdown_to_wechat_html_with_stats(
            body.markdown,
            style,
            existing["account_name"],
            article_role=str(existing.get("article_role") or "main"),
        )
        prev_qr = existing.get("quality_report") or {}
        q_rep = audit_article_quality(
            body.markdown,
            cliche_removed=int(prev_qr.get("cliche_removed") or 0),
            deep_chars=int(prev_qr.get("deep_source_chars") or 0),
            title=body.title.strip(),
            topic_is_live=not bool(prev_qr.get("freshness_warning")),
        )
        if prev_qr.get("deep_polished"):
            q_rep["deep_polished"] = True
        q_rep.update(fmt_stats)
        try:
            q_rep.update(
                await asyncio.to_thread(
                    check_web_originality_collision,
                    body.title.strip(),
                    body.markdown,
                    str(existing.get("article_role") or "main"),
                    int(q_rep.get("cjk_chars") or 0),
                )
            )
        except Exception:
            pass

        # Preserve real-photo covers (cover_web_*) when switching theme! Only draw typography cover if no real photo cover exists.
        cover_url = existing.get("cover_file") or ""
        first_md_img = ""
        m_img = re.search(r"!\[[^\]]*\]\((https?://[^)\s]+|/previews/[^)\s]+)\)", body.markdown or "")
        if m_img:
            first_md_img = m_img.group(1).strip()
        raw_cov_src = (body.cover_image_url or "").strip() or (first_md_img if not cover_url.startswith("/previews/cover_web_") else "")
        if raw_cov_src:
            try:
                from src.mcp_bridge import _crop_real_cover_image, _download_image_to_previews
                loc_bg = raw_cov_src if raw_cov_src.startswith("/previews/") else await asyncio.to_thread(_download_image_to_previews, raw_cov_src, "covbg")
                if loc_bg.startswith("/previews/"):
                    bg_p = PREVIEW_DIR / loc_bg.split("/previews/", 1)[1]
                    if bg_p.exists():
                        role_s = str(existing.get("article_role") or "main")
                        cf = f"cover_web_{role_s}_{draft_id}_{int(datetime.now().timestamp())}.jpg"
                        await asyncio.to_thread(_crop_real_cover_image, bg_p, PREVIEW_DIR / cf, role_s)
                        cover_url = f"/previews/{cf}"
            except Exception:
                pass
        elif not cover_url.startswith("/previews/cover_web_"):
            if (body.title.strip() != existing["title"]) or (style != existing.get("theme_style")) or not cover_url:
                cov_fname = f"cover_{draft_id}_{int(datetime.now().timestamp())}.jpg"
                try:
                    generate_article_cover(
                        title=body.title.strip(),
                        account_name=existing["account_name"],
                        target_path=PREVIEW_DIR / cov_fname,
                        theme_key=style,
                    )
                    cover_url = f"/previews/{cov_fname}"
                except Exception:
                    pass

        norm_comments: list[str] | None = None
        if body.author_comments is not None:
            if isinstance(body.author_comments, str):
                norm_comments = [x.strip() for x in body.author_comments.splitlines() if x.strip()][:6]
            else:
                norm_comments = [str(x).strip() for x in body.author_comments if str(x).strip()][:6]

        updated = update_draft_content(
            draft_id,
            body.title,
            body.digest,
            body.markdown,
            style,
            cover_file=cover_url,
            quality_report=q_rep,
            title_candidates=body.title_candidates,
            recipe_note=body.recipe_note,
            author_comments=norm_comments,
            schedule_slot=body.schedule_slot,
        )
        # Refresh standalone preview file immediately so edits show up on preview link
        pf = (updated.get("preview_file") or "").strip()
        if pf.startswith("/previews/"):
            fname = pf.split("/previews/", 1)[1]
            target = (PREVIEW_DIR / fname).resolve()
            if target.parent == PREVIEW_DIR.resolve():
                standalone = build_standalone_preview_page(
                    title=updated["title"],
                    digest=updated["digest"],
                    account_name=updated["account_name"],
                    wechat_html=updated["html_content"],
                    cover_url=updated.get("cover_file") or "",
                    theme_key=style,
                )
                target.write_text(standalone, encoding="utf-8")
        return updated
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/drafts/{draft_id}/push")
async def api_push_draft(draft_id: int) -> dict[str, Any]:
    try:
        return await asyncio.to_thread(push_existing_draft_to_wechat, draft_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/drafts/ingest")
async def api_ingest_external_draft(body: ExternalArticleIngestIn) -> dict[str, Any]:
    """Accept a finished article written by Gemini Web Tasks (or pasted manually) and auto-format for WeChat."""
    try:
        return await asyncio.to_thread(ingest_external_written_article, body.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ---------------- Remote Streamable HTTP MCP Endpoint (/mcp) ----------------
_MCP_CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS, DELETE",
    "Access-Control-Allow-Headers": "Content-Type, Authorization, Accept, Mcp-Session-Id, Last-Event-ID",
    "Access-Control-Expose-Headers": "Mcp-Session-Id",
}


@app.options("/mcp", include_in_schema=False)
async def mcp_options() -> Response:
    return Response(status_code=204, headers=_MCP_CORS_HEADERS)


@app.get("/mcp", include_in_schema=False)
async def mcp_info_get(request: Request) -> JSONResponse:
    base = str(request.base_url).rstrip("/")
    return JSONResponse(
        {
            "name": "wechat-matrix-console",
            "transport": "streamable-http",
            "endpoint": f"{base}/mcp",
            "tools": [t["name"] for t in MCP_TOOLS_SCHEMA],
            "note": "请在 Gemini / Antigravity 网页版任务模式的 MCP 配置中填写此 URL（Streamable HTTP）。",
        },
        headers=_MCP_CORS_HEADERS,
    )


@app.post("/mcp", include_in_schema=False)
async def mcp_rpc_post(request: Request) -> Response:
    auth_hdr = request.headers.get("authorization", "")
    q_tok = request.query_params.get("token", "")
    if not verify_mcp_auth(auth_hdr, q_tok):
        return JSONResponse(
            {"jsonrpc": "2.0", "id": None, "error": {"code": -32001, "message": "Unauthorized MCP token"}},
            status_code=401,
            headers=_MCP_CORS_HEADERS,
        )
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(
            {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}},
            status_code=400,
            headers=_MCP_CORS_HEADERS,
        )
    base = str(request.base_url).rstrip("/")
    sid = request.headers.get("mcp-session-id")
    status_code, resp_payload, extra_hdrs = await handle_mcp_jsonrpc(body, base_url=base, session_id=sid)
    out_hdrs = {**_MCP_CORS_HEADERS, **extra_hdrs}
    if resp_payload is None:
        return Response(status_code=status_code, headers=out_hdrs)
    return JSONResponse(resp_payload, status_code=status_code, headers=out_hdrs)


@app.get("/api/mcp/info")
async def api_mcp_info(request: Request) -> dict[str, Any]:
    base = str(request.base_url).rstrip("/")
    return {
        "endpoint": f"{base}/mcp",
        "cloud_endpoint": "https://wechat-matrix-studio.cloud.run/mcp",
        "transport": "Streamable HTTP",
        "tools": [{"name": t["name"], "description": t["description"]} for t in MCP_TOOLS_SCHEMA],
    }


# ---------------- Own Matrix Retention Analytics ----------------
@app.get("/api/analytics/dashboard")
async def api_analytics_dashboard(
    days: int = Query(7, ge=1, le=90),
    account_id: int | None = Query(None),
) -> dict[str, Any]:
    return get_analytics_dashboard(days=days, account_id=account_id)


@app.post("/api/analytics/report")
async def api_analytics_report(body: AnalyticsReportIn) -> dict[str, Any]:
    return await asyncio.to_thread(generate_diagnostic_report, body.days, body.account_id)


@app.post("/api/analytics/sync-official")
async def api_sync_official(body: SyncOfficialIn) -> dict[str, Any]:
    try:
        return await asyncio.to_thread(sync_verified_accounts_datacube, body.days, body.account_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/wechat-api/monitor")
async def api_wechat_api_monitor(
    account_id: int | None = Query(None),
    limit: int = Query(60, ge=1, le=200),
) -> dict[str, Any]:
    return get_api_monitor_dashboard(account_id=account_id, limit=limit)


@app.post("/api/wechat-api/test-account/{account_id}")
async def api_wechat_test_account(account_id: int) -> dict[str, Any]:
    try:
        return await asyncio.to_thread(test_account_api_connection, account_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/analytics/import")
async def api_import_excel_csv(
    account_id: int = Form(...),
    file: UploadFile = File(...),
) -> dict[str, Any]:
    raw = await file.read()
    try:
        return import_metrics_file(account_id=account_id, filename=file.filename or "upload.csv", raw_bytes=raw)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/analytics/sample-csv")
async def api_sample_csv():
    return PlainTextResponse(
        content=build_sample_import_csv(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=wechat_stats_sample.csv"},
    )


# ---------------- Competitor / Benchmark Account Analytics ----------------
@app.get("/api/benchmark/dashboard")
async def api_benchmark_dashboard(account_name: str = Query("")) -> dict[str, Any]:
    return get_benchmark_dashboard(account_name=account_name)


@app.get("/api/benchmark/skeletons")
async def api_list_skeletons() -> dict[str, Any]:
    items = list_writing_instructions()
    return {"items": items, "total": len(items)}


@app.post("/api/benchmark/skeletons")
async def api_create_skeleton(body: WritingInstructionIn) -> dict[str, Any]:
    try:
        return create_or_update_writing_instruction(body.name, body.content, instruction_id=None)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.put("/api/benchmark/skeletons/{skeleton_id}")
async def api_update_skeleton(skeleton_id: int, body: WritingInstructionIn) -> dict[str, Any]:
    try:
        return create_or_update_writing_instruction(body.name, body.content, instruction_id=skeleton_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/benchmark/skeletons/{skeleton_id}")
async def api_delete_skeleton(skeleton_id: int) -> dict[str, Any]:
    delete_writing_instruction(skeleton_id)
    return {"ok": True}


@app.post("/api/benchmark/parse-url")
async def api_benchmark_parse_url(body: BenchmarkUrlIn) -> dict[str, Any]:
    try:
        return await asyncio.to_thread(parse_and_teardown_wechat_url, body.url, body.fallback_account)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/benchmark/import")
async def api_benchmark_import(
    default_account: str = Form("同行对标号"),
    file: UploadFile = File(...),
) -> dict[str, Any]:
    raw = await file.read()
    try:
        return await asyncio.to_thread(import_benchmark_file, raw, file.filename or "rival.csv", default_account)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/benchmark/sample-csv")
async def api_benchmark_sample_csv():
    sample = (
        "\ufeff公众号名称,文章标题,发布日期,阅读数,点赞数,在看数,文章链接\n"
        "半佛仙人,为什么现在的年轻人连奶茶溢价都不交了,2026-12-22,10w+,3120,1850,https://mp.weixin.qq.com/\n"
        "人物,35岁离开大厂后，我在县城开了一家不招人的小店,2026-12-20,96500,2480,1640,https://mp.weixin.qq.com/\n"
    )
    return PlainTextResponse(
        content=sample,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=rival_accounts_sample.csv"},
    )


# ---------------- Own Matrix Accounts CRUD ----------------
@app.get("/api/accounts")
async def api_list_accounts() -> dict[str, Any]:
    items = list_accounts(only_enabled=False)
    return {"items": items, "total": len(items)}


@app.post("/api/accounts")
async def api_create_account(body: AccountIn) -> dict[str, Any]:
    try:
        return create_or_update_account(body.model_dump(), account_id=None)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"保存公众号失败: {exc}") from exc


@app.put("/api/accounts/{account_id}")
async def api_update_account(account_id: int, body: AccountIn) -> dict[str, Any]:
    try:
        return create_or_update_account(body.model_dump(), account_id=account_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"更新公众号失败: {exc}") from exc


@app.delete("/api/accounts/{account_id}")
async def api_delete_account(account_id: int) -> dict[str, Any]:
    delete_account(account_id)
    return {"ok": True}


@app.post("/api/accounts/{account_id}/one-click-generate")
async def api_one_click_generate(account_id: int) -> dict[str, Any]:
    try:
        return await asyncio.to_thread(one_click_generate_for_account, account_id, True)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    host, port = get_host_port()
    print(f"\n[WeChat Matrix Console] 启动中 -> http://{host}:{port}")
    print("[Safety] 仅调用微信草稿箱接口 (cgi-bin/draft/add)，严禁自动群发。\n", flush=True)
    uvicorn.run(app, host=host, port=port, reload=False)
