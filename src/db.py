from __future__ import annotations

import json
import re
try:
    import sqlite3
except ImportError:  # Cloud Run minimal Python base image fallback
    import pysqlite3 as sqlite3  # type: ignore[no-redef]
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from src.config import DB_PATH
from src.formatter import markdown_to_wechat_html

BJ_TZ = timezone(timedelta(hours=8))

INGREDIENT_BASKETS = [
    "社会民生",
    "职场商业",
    "科技趋势",
    "消费生活",
    "婚恋关系",
    "家庭教育",
]


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=20.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def now_str() -> str:
    return datetime.now(BJ_TZ).strftime("%Y-%m-%d %H:%M:%S")


def normalize_title(title: str) -> str:
    return re.sub(r"[\s\W_]+", "", (title or "").lower())[:64]


def _ensure_column(conn: sqlite3.Connection, table: str, col_def: str) -> None:
    col_name = col_def.split()[0]
    cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if col_name not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {col_def}")


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                platform_pool TEXT NOT NULL DEFAULT '知乎',
                appid TEXT NOT NULL DEFAULT '',
                secret TEXT NOT NULL DEFAULT '',
                is_verified INTEGER NOT NULL DEFAULT 0,
                persona TEXT NOT NULL DEFAULT '',
                preferred_themes TEXT NOT NULL DEFAULT '[]',
                theme_color TEXT NOT NULL DEFAULT 'ocean_blue',
                cover_path TEXT NOT NULL DEFAULT 'assets/default_cover.jpg',
                enabled INTEGER NOT NULL DEFAULT 1,
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS hot_topics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                title_norm TEXT NOT NULL,
                platform_pool TEXT NOT NULL,
                source_name TEXT NOT NULL,
                source_url TEXT NOT NULL DEFAULT '',
                cover_image TEXT NOT NULL DEFAULT '',
                raw_heat TEXT NOT NULL DEFAULT '',
                raw_excerpt TEXT NOT NULL DEFAULT '',
                category_basket TEXT NOT NULL DEFAULT '社会民生',
                themes TEXT NOT NULL DEFAULT '[]',
                fact_summary TEXT NOT NULL DEFAULT '',
                comment_summary TEXT NOT NULL DEFAULT '',
                main_ingredients TEXT NOT NULL DEFAULT '[]',
                seasoning_voices TEXT NOT NULL DEFAULT '{}',
                cooking_angles TEXT NOT NULL DEFAULT '[]',
                weight_score INTEGER NOT NULL DEFAULT 0,
                score_breakdown TEXT NOT NULL DEFAULT '{}',
                recommended_accounts TEXT NOT NULL DEFAULT '[]',
                analyzed INTEGER NOT NULL DEFAULT 0,
                is_demo INTEGER NOT NULL DEFAULT 0,
                fetched_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_hot_topics_norm ON hot_topics(title_norm, created_at);

            CREATE TABLE IF NOT EXISTS drafts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic_id INTEGER,
                account_id INTEGER NOT NULL,
                account_name TEXT NOT NULL,
                title TEXT NOT NULL,
                digest TEXT NOT NULL DEFAULT '',
                markdown TEXT NOT NULL,
                html_content TEXT NOT NULL,
                themes TEXT NOT NULL DEFAULT '[]',
                recipe_note TEXT NOT NULL DEFAULT '',
                theme_style TEXT NOT NULL DEFAULT 'ocean_blue',
                status TEXT NOT NULL DEFAULT 'pending',
                is_dry_run INTEGER NOT NULL DEFAULT 1,
                wechat_media_id TEXT NOT NULL DEFAULT '',
                preview_file TEXT NOT NULL DEFAULT '',
                error_msg TEXT NOT NULL DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS article_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id INTEGER NOT NULL,
                account_name TEXT NOT NULL,
                stat_date TEXT NOT NULL,
                article_title TEXT NOT NULL DEFAULT '',
                themes TEXT NOT NULL DEFAULT '[]',
                article_count INTEGER NOT NULL DEFAULT 1,
                int_page_read_count INTEGER NOT NULL DEFAULT 0,
                open_rate REAL NOT NULL DEFAULT 0.0,
                completion_rate REAL NOT NULL DEFAULT 0.0,
                bounce_rate REAL NOT NULL DEFAULT 0.0,
                avg_read_sec INTEGER NOT NULL DEFAULT 0,
                like_count INTEGER NOT NULL DEFAULT 0,
                wow_count INTEGER NOT NULL DEFAULT 0,
                share_count INTEGER NOT NULL DEFAULT 0,
                net_gain_fans INTEGER NOT NULL DEFAULT 0,
                data_source TEXT NOT NULL DEFAULT 'demo',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                UNIQUE(account_id, stat_date, article_title)
            );

            CREATE TABLE IF NOT EXISTS wechat_cache (
                cache_key TEXT PRIMARY KEY,
                cache_value TEXT NOT NULL,
                expires_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS api_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id INTEGER,
                account_name TEXT NOT NULL DEFAULT '',
                action TEXT NOT NULL DEFAULT '',
                endpoint TEXT NOT NULL DEFAULT '',
                ok INTEGER NOT NULL DEFAULT 1,
                errcode INTEGER NOT NULL DEFAULT 0,
                errmsg TEXT NOT NULL DEFAULT '',
                records INTEGER NOT NULL DEFAULT 0,
                latency_ms INTEGER NOT NULL DEFAULT 0,
                is_dry_run INTEGER NOT NULL DEFAULT 1,
                quota_limit INTEGER,
                quota_used INTEGER,
                quota_remain INTEGER,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_api_logs_acct ON api_logs(account_id, id DESC);
            """
        )
        _ensure_column(conn, "hot_topics", "cover_image TEXT NOT NULL DEFAULT ''")
        _ensure_column(conn, "hot_topics", "category_basket TEXT NOT NULL DEFAULT '社会民生'")
        _ensure_column(conn, "hot_topics", "main_ingredients TEXT NOT NULL DEFAULT '[]'")
        _ensure_column(conn, "hot_topics", "seasoning_voices TEXT NOT NULL DEFAULT '{}'")
        _ensure_column(conn, "hot_topics", "cooking_angles TEXT NOT NULL DEFAULT '[]'")
        _ensure_column(conn, "drafts", "recipe_note TEXT NOT NULL DEFAULT ''")
        _ensure_column(conn, "article_metrics", "open_rate REAL NOT NULL DEFAULT 0.0")
        _ensure_column(conn, "article_metrics", "completion_rate REAL NOT NULL DEFAULT 0.0")
        _ensure_column(conn, "article_metrics", "bounce_rate REAL NOT NULL DEFAULT 0.0")
        _ensure_column(conn, "article_metrics", "avg_read_sec INTEGER NOT NULL DEFAULT 0")
        _ensure_column(conn, "accounts", "prompt_template TEXT NOT NULL DEFAULT ''")
        _ensure_column(conn, "accounts", "audience_profile TEXT NOT NULL DEFAULT ''")
        _ensure_column(conn, "accounts", "region_focus TEXT NOT NULL DEFAULT ''")
        _ensure_column(conn, "accounts", "main_article_rule TEXT NOT NULL DEFAULT '正常采集热点新闻深度改写'")
        _ensure_column(conn, "accounts", "sub_enabled INTEGER NOT NULL DEFAULT 1")
        _ensure_column(conn, "accounts", "sub_category TEXT NOT NULL DEFAULT '地域类别'")
        _ensure_column(conn, "accounts", "sub_article_rule TEXT NOT NULL DEFAULT '结合本号地域倾向抓取本地生活或地域话题生成副稿'")
        _ensure_column(conn, "accounts", "style_samples TEXT NOT NULL DEFAULT ''")
        _ensure_column(conn, "drafts", "article_role TEXT NOT NULL DEFAULT 'main'")
        _ensure_column(conn, "drafts", "title_candidates TEXT NOT NULL DEFAULT '[]'")
        _ensure_column(conn, "drafts", "cover_file TEXT NOT NULL DEFAULT ''")
        _ensure_column(conn, "drafts", "quality_report TEXT NOT NULL DEFAULT '{}'")
        _ensure_column(conn, "drafts", "author_comments TEXT NOT NULL DEFAULT '[]'")
        _ensure_column(conn, "drafts", "schedule_slot TEXT NOT NULL DEFAULT ''")
        _ensure_column(conn, "hot_topics", "board_rank INTEGER NOT NULL DEFAULT 999")
        _ensure_column(conn, "hot_topics", "is_live INTEGER NOT NULL DEFAULT 1")


def _loads(raw: str, default: Any) -> Any:
    try:
        return json.loads(raw) if raw else default
    except Exception:
        return default


def row_to_account(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    d["is_verified"] = bool(d["is_verified"])
    d["enabled"] = bool(d["enabled"])
    d["is_demo"] = bool(d["is_demo"])
    d["sub_enabled"] = bool(d.get("sub_enabled", 1))
    d["preferred_themes"] = _loads(d.get("preferred_themes", "[]"), [])
    return d


def row_to_topic(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    d["themes"] = _loads(d.get("themes", "[]"), [])
    d["main_ingredients"] = _loads(d.get("main_ingredients", "[]"), [])
    d["seasoning_voices"] = _loads(d.get("seasoning_voices", "{}"), {})
    d["cooking_angles"] = _loads(d.get("cooking_angles", "[]"), [])
    d["score_breakdown"] = _loads(d.get("score_breakdown", "{}"), {})
    d["recommended_accounts"] = _loads(d.get("recommended_accounts", "[]"), [])
    d["analyzed"] = bool(d["analyzed"])
    d["is_demo"] = bool(d["is_demo"])
    d["is_live"] = bool(d.get("is_live", 1))
    d["board_rank"] = int(d.get("board_rank") if d.get("board_rank") is not None else 999)
    return d


def row_to_draft(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    d["themes"] = _loads(d.get("themes", "[]"), [])
    d["title_candidates"] = _loads(d.get("title_candidates", "[]"), [])
    d["quality_report"] = _loads(d.get("quality_report", "{}"), {})
    d["author_comments"] = _loads(d.get("author_comments", "[]"), [])
    d["schedule_slot"] = d.get("schedule_slot") or ""
    d["cover_file"] = d.get("cover_file") or ""
    d["is_dry_run"] = bool(d["is_dry_run"])
    d["is_demo"] = bool(d["is_demo"])
    return d


def get_cache(key: str) -> str | None:
    with get_conn() as conn:
        row = conn.execute("SELECT cache_value, expires_at FROM wechat_cache WHERE cache_key = ?", (key,)).fetchone()
        if not row:
            return None
        if row["expires_at"] < time.time():
            conn.execute("DELETE FROM wechat_cache WHERE cache_key = ?", (key,))
            return None
        return row["cache_value"]


def set_cache(key: str, value: str, ttl_seconds: int) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO wechat_cache(cache_key, cache_value, expires_at) VALUES (?, ?, ?) "
            "ON CONFLICT(cache_key) DO UPDATE SET cache_value=excluded.cache_value, expires_at=excluded.expires_at",
            (key, value, time.time() + ttl_seconds),
        )


def list_accounts(only_enabled: bool = False) -> list[dict[str, Any]]:
    sql = "SELECT * FROM accounts" + (" WHERE enabled = 1" if only_enabled else "") + " ORDER BY id ASC"
    with get_conn() as conn:
        return [row_to_account(r) for r in conn.execute(sql).fetchall()]


def get_account(account_id: int) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM accounts WHERE id = ?", (account_id,)).fetchone()
    return row_to_account(row) if row else None


def create_or_update_account(payload: dict[str, Any], account_id: int | None = None) -> dict[str, Any]:
    ts = now_str()
    themes_raw = payload.get("preferred_themes", [])
    if isinstance(themes_raw, str):
        themes_list = [x.strip() for x in re.split(r"[,，、\s]+", themes_raw) if x.strip()]
    else:
        themes_list = [str(x).strip() for x in themes_raw if str(x).strip()]

    fields = (
        payload.get("name", "").strip(),
        payload.get("platform_pool", "知乎").strip() or "知乎",
        payload.get("appid", "").strip(),
        payload.get("secret", "").strip(),
        1 if payload.get("is_verified") else 0,
        payload.get("persona", "").strip(),
        json.dumps(themes_list, ensure_ascii=False),
        payload.get("theme_color", "ocean_blue").strip() or "ocean_blue",
        payload.get("cover_path", "assets/default_cover.jpg").strip() or "assets/default_cover.jpg",
        1 if payload.get("enabled", True) else 0,
        (payload.get("prompt_template") or "").strip(),
        (payload.get("audience_profile") or "").strip(),
        (payload.get("region_focus") or "").strip(),
        (payload.get("main_article_rule") or "正常采集热点新闻深度改写").strip(),
        1 if payload.get("sub_enabled", True) else 0,
        (payload.get("sub_category") or "地域类别").strip(),
        (payload.get("sub_article_rule") or "结合本号地域倾向抓取本地生活或地域话题生成副稿").strip(),
        (payload.get("style_samples") or "").strip(),
    )
    with get_conn() as conn:
        if account_id:
            conn.execute(
                "UPDATE accounts SET name=?, platform_pool=?, appid=?, secret=?, is_verified=?, "
                "persona=?, preferred_themes=?, theme_color=?, cover_path=?, enabled=?, "
                "prompt_template=?, audience_profile=?, region_focus=?, main_article_rule=?, "
                "sub_enabled=?, sub_category=?, sub_article_rule=?, style_samples=?, updated_at=? WHERE id=?",
                (*fields, ts, account_id),
            )
            target_id = account_id
        else:
            cur = conn.execute(
                "INSERT INTO accounts(name, platform_pool, appid, secret, is_verified, persona, preferred_themes, "
                "theme_color, cover_path, enabled, prompt_template, audience_profile, region_focus, "
                "main_article_rule, sub_enabled, sub_category, sub_article_rule, style_samples, is_demo, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)",
                (*fields, ts, ts),
            )
            target_id = int(cur.lastrowid)
    acc = get_account(target_id)
    assert acc is not None
    return acc


def delete_account(account_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM accounts WHERE id = ?", (account_id,))


def mask_appid(appid: str) -> str:
    s = (appid or "").strip()
    if not s:
        return "未填写"
    if s.startswith("wx_demo_"):
        return s
    if len(s) <= 8:
        return s[:3] + "***"
    return f"{s[:5]}***{s[-4:]}"


def log_api_call(
    *,
    account_id: int | None,
    account_name: str,
    action: str,
    endpoint: str,
    ok: bool,
    errcode: int = 0,
    errmsg: str = "",
    records: int = 0,
    latency_ms: int = 0,
    is_dry_run: bool = True,
    quota_limit: int | None = None,
    quota_used: int | None = None,
    quota_remain: int | None = None,
) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO api_logs(
                account_id, account_name, action, endpoint, ok, errcode, errmsg,
                records, latency_ms, is_dry_run, quota_limit, quota_used, quota_remain, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                account_id,
                account_name or "",
                action,
                endpoint,
                1 if ok else 0,
                int(errcode or 0),
                (errmsg or "")[:400],
                int(records or 0),
                int(latency_ms or 0),
                1 if is_dry_run else 0,
                quota_limit,
                quota_used,
                quota_remain,
                now_str(),
            ),
        )
        return int(cur.lastrowid)


def list_api_logs(account_id: int | None = None, limit: int = 60) -> list[dict[str, Any]]:
    clauses = ["1=1"]
    params: list[Any] = []
    if account_id:
        clauses.append("account_id = ?")
        params.append(int(account_id))
    params.append(max(1, min(300, int(limit))))
    sql = f"SELECT * FROM api_logs WHERE {' AND '.join(clauses)} ORDER BY id DESC LIMIT ?"
    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["ok"] = bool(d["ok"])
        d["is_dry_run"] = bool(d["is_dry_run"])
        out.append(d)
    return out


def get_recent_topic_norms(days: int = 7) -> set[str]:
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    with get_conn() as conn:
        rows = conn.execute("SELECT title_norm FROM hot_topics WHERE created_at >= ?", (cutoff,)).fetchall()
    return {r["title_norm"] for r in rows if r["title_norm"]}


def insert_raw_topics(items: list[dict[str, Any]]) -> list[int]:
    cutoff = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
    inserted_ids: list[int] = []
    ts = now_str()
    seen_norms_this_batch: set[str] = set()
    sources_in_batch = {item.get("source_name", "热榜") for item in items if (item.get("title") or "").strip()}

    with get_conn() as conn:
        # Mark previously live rows from refreshed sources as off-board (archived, still searchable)
        for src in sources_in_batch:
            conn.execute("UPDATE hot_topics SET is_live = 0 WHERE source_name = ?", (src,))

        existing_rows = conn.execute(
            "SELECT id, title_norm, raw_excerpt, cover_image, raw_heat FROM hot_topics WHERE created_at >= ?",
            (cutoff,),
        ).fetchall()
        existing_map = {r["title_norm"]: dict(r) for r in existing_rows if r["title_norm"]}

        for item in items:
            title = (item.get("title") or "").strip()
            if not title or len(title) < 4:
                continue
            norm = normalize_title(title)
            if not norm or norm in seen_norms_this_batch:
                continue
            seen_norms_this_batch.add(norm)

            rank_val = int(item.get("board_rank") or 999)
            new_heat = str(item.get("raw_heat", "")).strip()
            new_img = (item.get("cover_image") or "").strip()
            new_exc = (item.get("raw_excerpt") or "")[:1400].strip()
            new_url = (item.get("source_url") or "").strip()

            if norm in existing_map:
                ex = existing_map[norm]
                gain_richer = (len(new_exc) > len(ex["raw_excerpt"] or "") + 10) or (bool(new_img) and not ex["cover_image"])
                conn.execute(
                    "UPDATE hot_topics SET board_rank=?, is_live=1, fetched_at=?, source_name=?, "
                    "raw_heat=CASE WHEN ? NOT IN ('', '热议', '实时热议') THEN ? ELSE raw_heat END, "
                    "cover_image=CASE WHEN ? != '' THEN ? ELSE cover_image END, "
                    "raw_excerpt=CASE WHEN length(?) > length(raw_excerpt) THEN ? ELSE raw_excerpt END, "
                    "source_url=CASE WHEN ? != '' THEN ? ELSE source_url END, "
                    "analyzed=CASE WHEN ? THEN 0 ELSE analyzed END "
                    "WHERE id=?",
                    (
                        rank_val, ts, item.get("source_name", "热榜"),
                        new_heat, new_heat,
                        new_img, new_img,
                        new_exc, new_exc,
                        new_url, new_url,
                        1 if gain_richer else 0,
                        ex["id"],
                    ),
                )
                continue

            cur = conn.execute(
                "INSERT INTO hot_topics(title, title_norm, platform_pool, source_name, source_url, cover_image, "
                "raw_heat, raw_excerpt, board_rank, is_live, analyzed, is_demo, fetched_at, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0, 0, ?, ?)",
                (
                    title,
                    norm,
                    item.get("platform_pool", "头条百度新浪"),
                    item.get("source_name", "热榜"),
                    new_url,
                    new_img,
                    new_heat,
                    new_exc,
                    rank_val,
                    ts,
                    ts,
                ),
            )
            tid = int(cur.lastrowid)
            inserted_ids.append(tid)
            existing_map[norm] = {"id": tid, "raw_excerpt": new_exc, "cover_image": new_img, "raw_heat": new_heat}
    return inserted_ids


def update_topic_analysis(topic_id: int, analysis: dict[str, Any]) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE hot_topics SET category_basket=?, themes=?, fact_summary=?, comment_summary=?, "
            "main_ingredients=?, seasoning_voices=?, cooking_angles=?, weight_score=?, score_breakdown=?, "
            "recommended_accounts=?, analyzed=1 WHERE id=?",
            (
                analysis.get("category_basket", "社会民生"),
                json.dumps(analysis.get("themes", []), ensure_ascii=False),
                analysis.get("fact_summary", ""),
                analysis.get("comment_summary", ""),
                json.dumps(analysis.get("main_ingredients", []), ensure_ascii=False),
                json.dumps(analysis.get("seasoning_voices", {}), ensure_ascii=False),
                json.dumps(analysis.get("cooking_angles", []), ensure_ascii=False),
                int(analysis.get("weight_score", 60)),
                json.dumps(analysis.get("score_breakdown", {}), ensure_ascii=False),
                json.dumps(analysis.get("recommended_accounts", []), ensure_ascii=False),
                topic_id,
            ),
        )


def list_topics(
    category_basket: str = "",
    platform_pool: str = "",
    search: str = "",
    min_weight: int = 0,
    limit: int = 160,
) -> list[dict[str, Any]]:
    clauses = ["weight_score >= ?"]
    params: list[Any] = [min_weight]
    if category_basket and category_basket != "全部":
        clauses.append("category_basket = ?")
        params.append(category_basket)
    if platform_pool and platform_pool != "全部":
        clauses.append("platform_pool = ?")
        params.append(platform_pool)
    if search.strip():
        q = f"%{search.strip()}%"
        clauses.append("(title LIKE ? OR themes LIKE ? OR fact_summary LIKE ? OR comment_summary LIKE ? OR main_ingredients LIKE ?)")
        params.extend([q, q, q, q, q])
    sql = f"SELECT * FROM hot_topics WHERE {' AND '.join(clauses)} ORDER BY is_live DESC, board_rank ASC, weight_score DESC, id DESC LIMIT ?"
    params.append(limit)
    with get_conn() as conn:
        return [row_to_topic(r) for r in conn.execute(sql, params).fetchall()]


def get_topics_by_ids(topic_ids: list[int]) -> list[dict[str, Any]]:
    if not topic_ids:
        return []
    placeholders = ",".join("?" for _ in topic_ids)
    with get_conn() as conn:
        rows = conn.execute(f"SELECT * FROM hot_topics WHERE id IN ({placeholders})", [int(x) for x in topic_ids]).fetchall()
    by_id = {r["id"]: row_to_topic(r) for r in rows}
    return [by_id[int(tid)] for tid in topic_ids if int(tid) in by_id]


def get_topic(topic_id: int) -> dict[str, Any] | None:
    res = get_topics_by_ids([topic_id])
    return res[0] if res else None


def get_unanalyzed_topics(limit: int = 80) -> list[dict[str, Any]]:
    with get_conn() as conn:
        return [row_to_topic(r) for r in conn.execute("SELECT * FROM hot_topics WHERE analyzed = 0 ORDER BY id DESC LIMIT ?", (limit,)).fetchall()]


def create_draft(data: dict[str, Any]) -> dict[str, Any]:
    ts = now_str()
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO drafts(topic_id, account_id, account_name, title, digest, markdown, html_content, "
            "themes, recipe_note, theme_style, article_role, title_candidates, cover_file, quality_report, "
            "author_comments, schedule_slot, "
            "status, is_dry_run, wechat_media_id, preview_file, error_msg, "
            "is_demo, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                data.get("topic_id"), int(data["account_id"]), data["account_name"], data["title"], data.get("digest", ""),
                data["markdown"], data["html_content"], json.dumps(data.get("themes", []), ensure_ascii=False),
                data.get("recipe_note", ""), data.get("theme_style", "ocean_blue"), data.get("article_role", "main") or "main",
                json.dumps(data.get("title_candidates", []), ensure_ascii=False),
                data.get("cover_file", ""),
                json.dumps(data.get("quality_report", {}), ensure_ascii=False),
                json.dumps(data.get("author_comments", []), ensure_ascii=False),
                data.get("schedule_slot", ""),
                data.get("status", "pending"),
                1 if data.get("is_dry_run", True) else 0, data.get("wechat_media_id", ""), data.get("preview_file", ""),
                data.get("error_msg", ""), 1 if data.get("is_demo", False) else 0, ts, ts,
            ),
        )
        draft_id = int(cur.lastrowid)
    d = get_draft(draft_id)
    assert d is not None
    return d


def get_draft(draft_id: int) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM drafts WHERE id = ?", (draft_id,)).fetchone()
    return row_to_draft(row) if row else None


def update_draft_content(
    draft_id: int,
    title: str,
    digest: str,
    markdown_text: str,
    theme_style: str | None = None,
    cover_file: str | None = None,
    quality_report: dict[str, Any] | None = None,
    title_candidates: list[Any] | None = None,
    recipe_note: str | None = None,
    author_comments: list[str] | None = None,
    schedule_slot: str | None = None,
) -> dict[str, Any]:
    existing = get_draft(draft_id)
    if not existing:
        raise ValueError(f"草稿 #{draft_id} 不存在")
    style = theme_style or existing.get("theme_style", "ocean_blue")
    role = str(existing.get("article_role") or "main")
    comments_final = author_comments if author_comments is not None else (existing.get("author_comments") or [])
    first_q = str(comments_final[0]).strip() if comments_final else ""
    html_content = markdown_to_wechat_html(
        markdown_text,
        style,
        existing["account_name"],
        article_role=role,
        interaction_question=first_q,
    )
    cov = cover_file if cover_file is not None else (existing.get("cover_file") or "")
    qr = quality_report if quality_report is not None else (existing.get("quality_report") or {})
    cands_final = title_candidates if title_candidates is not None else (existing.get("title_candidates") or [])
    note_final = recipe_note if recipe_note is not None else (existing.get("recipe_note") or "")
    slot_final = schedule_slot if schedule_slot is not None else (existing.get("schedule_slot") or "")
    with get_conn() as conn:
        conn.execute(
            "UPDATE drafts SET title=?, digest=?, markdown=?, html_content=?, theme_style=?, cover_file=?, quality_report=?, title_candidates=?, recipe_note=?, author_comments=?, schedule_slot=?, updated_at=? WHERE id=?",
            (
                title.strip(),
                digest.strip(),
                markdown_text,
                html_content,
                style,
                cov,
                json.dumps(qr, ensure_ascii=False),
                json.dumps(cands_final, ensure_ascii=False),
                note_final,
                json.dumps(comments_final, ensure_ascii=False),
                slot_final,
                now_str(),
                draft_id,
            ),
        )
    updated = get_draft(draft_id)
    assert updated is not None
    return updated


def update_draft_cover(draft_id: int, cover_file: str) -> None:
    with get_conn() as conn:
        conn.execute("UPDATE drafts SET cover_file=?, updated_at=? WHERE id=?", (cover_file, now_str(), draft_id))


def update_draft_push_status(draft_id: int, status: str, is_dry_run: bool, wechat_media_id: str = "", preview_file: str = "", error_msg: str = "") -> dict[str, Any]:
    with get_conn() as conn:
        conn.execute(
            "UPDATE drafts SET status=?, is_dry_run=?, wechat_media_id=?, preview_file=?, error_msg=?, updated_at=? WHERE id=?",
            (status, 1 if is_dry_run else 0, wechat_media_id, preview_file, error_msg, now_str(), draft_id),
        )
    updated = get_draft(draft_id)
    assert updated is not None
    return updated


def list_drafts(
    account_id: int | None = None,
    status: str = "",
    date_str: str = "",
    scope: str = "all",
    limit: int = 200,
) -> list[dict[str, Any]]:
    clauses = ["1=1"]
    params: list[Any] = []
    now_bj = datetime.now(BJ_TZ)
    today_str = now_bj.strftime("%Y-%m-%d")
    tomorrow_str = (now_bj + timedelta(days=1)).strftime("%Y-%m-%d")
    if account_id:
        clauses.append("account_id = ?")
        params.append(account_id)
    if status and status != "all":
        clauses.append("status = ?")
        params.append(status)
    if date_str:
        clauses.append("(created_at LIKE ? OR schedule_slot LIKE ?)")
        params.extend([f"{date_str}%", f"%{date_str}%"])
    elif scope == "tomorrow":
        clauses.append("(schedule_slot LIKE ? OR schedule_slot LIKE '%明日%' OR schedule_slot LIKE '%明天%')")
        params.append(f"%{tomorrow_str}%")
    elif scope == "today":
        clauses.append("((created_at LIKE ? OR schedule_slot LIKE ?) AND schedule_slot NOT LIKE ?)")
        params.extend([f"{today_str}%", f"%{today_str}%", f"%{tomorrow_str}%"])
    elif scope == "history":
        clauses.append("(substr(created_at, 1, 10) < ? AND schedule_slot NOT LIKE ? AND schedule_slot NOT LIKE ?)")
        params.extend([today_str, f"%{today_str}%", f"%{tomorrow_str}%"])
    sql = f"SELECT * FROM drafts WHERE {' AND '.join(clauses)} ORDER BY id DESC LIMIT ?"
    params.append(limit)
    with get_conn() as conn:
        return [row_to_draft(r) for r in conn.execute(sql, params).fetchall()]


def list_draft_dates() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT substr(created_at, 1, 10) AS d,
                   COUNT(1) AS total,
                   SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) AS pending,
                   SUM(CASE WHEN status = 'pushed' THEN 1 ELSE 0 END) AS pushed,
                   SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) AS failed
            FROM drafts
            GROUP BY d
            ORDER BY d DESC
            """
        ).fetchall()
    return [
        {
            "date": r["d"],
            "total": int(r["total"] or 0),
            "pending": int(r["pending"] or 0),
            "pushed": int(r["pushed"] or 0),
            "failed": int(r["failed"] or 0),
        }
        for r in rows
        if r["d"]
    ]


def delete_draft(draft_id: int) -> dict[str, Any] | None:
    existing = get_draft(draft_id)
    if not existing:
        return None
    with get_conn() as conn:
        conn.execute("DELETE FROM drafts WHERE id = ?", (draft_id,))
    return existing


def replace_draft_regenerated(
    draft_id: int,
    title: str,
    digest: str,
    markdown_text: str,
    html_content: str,
    recipe_note: str,
    theme_style: str,
    is_dry_run: bool,
    preview_file: str = "",
    title_candidates: list[dict[str, str]] | None = None,
    cover_file: str = "",
    quality_report: dict[str, Any] | None = None,
) -> dict[str, Any]:
    with get_conn() as conn:
        conn.execute(
            "UPDATE drafts SET title=?, digest=?, markdown=?, html_content=?, recipe_note=?, theme_style=?, "
            "title_candidates=?, cover_file=?, quality_report=?, "
            "status='pending', is_dry_run=?, wechat_media_id='', preview_file=?, error_msg='', updated_at=? WHERE id=?",
            (
                title.strip(),
                digest.strip(),
                markdown_text,
                html_content,
                recipe_note,
                theme_style,
                json.dumps(title_candidates or [], ensure_ascii=False),
                cover_file or "",
                json.dumps(quality_report or {}, ensure_ascii=False),
                1 if is_dry_run else 0,
                preview_file,
                now_str(),
                draft_id,
            ),
        )
    updated = get_draft(draft_id)
    assert updated is not None
    return updated


def upsert_article_metric(record: dict[str, Any]) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO article_metrics(
                account_id, account_name, stat_date, article_title, themes,
                article_count, int_page_read_count, open_rate, completion_rate,
                bounce_rate, avg_read_sec, like_count, wow_count,
                share_count, net_gain_fans, data_source, is_demo, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(account_id, stat_date, article_title) DO UPDATE SET
                account_name=excluded.account_name,
                themes=CASE WHEN excluded.themes != '[]' THEN excluded.themes ELSE article_metrics.themes END,
                article_count=excluded.article_count,
                int_page_read_count=excluded.int_page_read_count,
                open_rate=excluded.open_rate,
                completion_rate=excluded.completion_rate,
                bounce_rate=excluded.bounce_rate,
                avg_read_sec=excluded.avg_read_sec,
                like_count=excluded.like_count,
                wow_count=excluded.wow_count,
                share_count=excluded.share_count,
                net_gain_fans=excluded.net_gain_fans,
                data_source=excluded.data_source
            """,
            (
                int(record["account_id"]), record["account_name"], record["stat_date"], record.get("article_title", ""),
                json.dumps(record.get("themes", []), ensure_ascii=False), int(record.get("article_count", 1)),
                int(record.get("int_page_read_count", 0)), round(float(record.get("open_rate", 0.0)), 1),
                round(float(record.get("completion_rate", 0.0)), 1), round(float(record.get("bounce_rate", 0.0)), 1),
                int(record.get("avg_read_sec", 0)), int(record.get("like_count", 0)), int(record.get("wow_count", 0)),
                int(record.get("share_count", 0)), int(record.get("net_gain_fans", 0)), record.get("data_source", "import"),
                1 if record.get("is_demo", False) else 0, now_str(),
            ),
        )


def has_demo_data() -> bool:
    with get_conn() as conn:
        for table in ("accounts", "hot_topics", "drafts", "article_metrics"):
            row = conn.execute(f"SELECT COUNT(1) AS c FROM {table} WHERE is_demo = 1").fetchone()
            if row and row["c"] > 0:
                return True
    return False


def clear_demo_data() -> dict[str, int]:
    deleted: dict[str, int] = {}
    with get_conn() as conn:
        for table in ("article_metrics", "drafts", "hot_topics", "accounts"):
            cur = conn.execute(f"DELETE FROM {table} WHERE is_demo = 1")
            deleted[table] = cur.rowcount
    return deleted


def seed_demo_data(force: bool = False) -> bool:
    init_db()
    with get_conn() as conn:
        if conn.execute("SELECT COUNT(1) AS c FROM accounts").fetchone()["c"] > 0 and not force:
            return False
    if force:
        clear_demo_data()

    ts = now_str()
    demo_accounts = [
        {"name": "都市情感观察", "platform_pool": "微博", "appid": "wx_demo_01", "secret": "demo_01", "is_verified": 1, "persona": "聚焦25-38岁都市人群婚恋与亲密关系，细腻算清情绪与生活底线，克制不鸡汤。", "preferred_themes": ["结婚", "恋爱", "亲密关系"], "theme_color": "coral_warm"},
        {"name": "松弛育儿记", "platform_pool": "小红书", "appid": "wx_demo_02", "secret": "demo_02", "is_verified": 1, "persona": "面向一二线年轻父母，反过度教育焦虑，重家庭教育投入产出比与高质量陪伴。", "preferred_themes": ["母婴", "教育", "家庭账单"], "theme_color": "coral_warm"},
        {"name": "职场进化论", "platform_pool": "知乎", "appid": "wx_demo_03", "secret": "demo_03", "is_verified": 1, "persona": "面向一线白领与技术业务骨干，前三句直指利益本质，拆解行业趋势与个人护城河。", "preferred_themes": ["职场", "AI", "商业", "科技"], "theme_color": "ocean_blue"},
        {"name": "民生深一度", "platform_pool": "头条百度新浪", "appid": "wx_demo_04", "secret": "demo_04", "is_verified": 0, "persona": "关注普通家庭收支、养老医疗与城市民生，用真实账本和纪实细节解读趋势。", "preferred_themes": ["民生", "养老", "房价"], "theme_color": "ink_minimal"},
        {"name": "新消费生活志", "platform_pool": "抖音", "appid": "wx_demo_05", "secret": "demo_05", "is_verified": 0, "persona": "面向年轻读者，倡导去溢价理性消费、好物测评与周末城市生活方式。", "preferred_themes": ["消费", "生活方式", "数码"], "theme_color": "forest_jade"},
    ]

    acc_map: dict[str, dict[str, Any]] = {}
    with get_conn() as conn:
        for a in demo_accounts:
            conn.execute(
                "INSERT OR IGNORE INTO accounts(name, platform_pool, appid, secret, is_verified, persona, "
                "preferred_themes, theme_color, cover_path, enabled, is_demo, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'assets/default_cover.jpg', 1, 1, ?, ?)",
                (a["name"], a["platform_pool"], a["appid"], a["secret"], a["is_verified"], a["persona"], json.dumps(a["preferred_themes"], ensure_ascii=False), a["theme_color"], ts, ts),
            )
            acc_map[a["name"]] = row_to_account(conn.execute("SELECT * FROM accounts WHERE name = ?", (a["name"],)).fetchone())

    sample_md_1 = (
        "上周和在民政窗口工作的老同学吃晚饭，她提到一个很有意思的变化。\n\n"
        "五年前来领证的年轻人大多二十四五岁；如今坐到登记台前的，十对里有六七对跨过了30.6岁，省掉了二十多万的接亲车队与流水席，领完证顺路买两杯美式赶回公司开下午的例会。\n\n"
        "## 推迟进场不是冷漠，是不再拿凑合赌余生\n\n"
        "> 真正在一二线城市独立交过房租、算过每月托育支出的成年人都明白：慢一点领证，恰恰是因为太把婚姻当回事了。"
    )
    sample_md_2 = (
        "季度复盘会上有两组数字放在一起格外刺眼：春招初级执行岗HC缩减了40%，而营销组人均周产方案从2套拉升到了7套。\n\n"
        "## 最先贬值的，是没有判断力的重复熟练工\n\n"
        "> 当生成60分标准答案的边际成本趋近于零，职场上真正稀缺的只剩下把60分改到90分的业务体感与担责能力。"
    )
    for acc_key, title, digest, md, themes, note, st, dry, err in [
        ("都市情感观察", "初婚年龄跨过30.6岁，省掉25万酒席：年轻人不是恐婚，是夺回了生活主导权", "省下二十万面子支出留作小家庭安全垫，慢一点进场是为了不将就。", sample_md_1, ["结婚", "恋爱"], "角度：两本婚礼账单对比", "pending", True, ""),
        ("职场进化论", "初级岗缩招40%，周产方案翻三倍却不涨薪：普通人靠什么守住议价权？", "当60分标准答案不再稀缺，真正拉开差距的是业务判断力与第二收入闭环。", sample_md_2, ["职场", "AI"], "角度：职场议价权清单", "pushed", True, ""),
    ]:
        acc = acc_map[acc_key]
        create_draft({
            "topic_id": None, "account_id": acc["id"], "account_name": acc["name"], "title": title, "digest": digest,
            "markdown": md, "html_content": markdown_to_wechat_html(md, acc["theme_color"], acc["name"]),
            "themes": themes, "recipe_note": note, "theme_style": acc["theme_color"], "status": st,
            "is_dry_run": dry, "wechat_media_id": "DRYRUN_20261224_01" if st == "pushed" else "", "error_msg": err, "is_demo": True,
        })

    today = datetime.now().date()
    window_profiles = [
        ("都市情感观察", "结婚", ["结婚", "恋爱"], 19200, 440, 285, 650, 152, "api"),
        ("职场进化论", "职场", ["职场", "AI"], 16500, 370, 225, 580, 126, "api"),
        ("民生深一度", "养老", ["养老", "民生"], 11800, 285, 190, 390, 86, "import"),
        ("松弛育儿记", "母婴", ["母婴", "教育"], 10600, 190, 115, 240, 54, "api"),
        ("新消费生活志", "消费", ["消费", "生活方式"], 9400, 240, 150, 310, 68, "import"),
    ]
    article_samples = {
        "结婚": [("30岁不办酒席只领证：省下22万后小家庭过得有多从容", 10.8, 73.4, 17.5, 178), ("相亲桌上最加分的三种分寸感，比家境更见人品", 9.2, 66.8, 22.0, 152), ("近十年人口结构与婚姻登记率演变宏观综述", 8.5, 31.2, 58.6, 42)],
        "职场": [("初级岗缩减40%背后：正在快速贬值的三种职场苦劳", 9.6, 69.1, 19.8, 164), ("下班后两小时跑通个人副业闭环的真实复盘", 8.8, 64.5, 23.4, 146), ("科技行业年度全赛道趋势汇编与政策盘点", 4.1, 35.0, 53.4, 51)],
        "养老": [("人均1400元包吃住：第一批60后云南旅居养老实测账本", 8.9, 71.2, 18.4, 172), ("75岁养老分水岭：为什么异地康养坚持只租不买", 8.1, 66.0, 21.9, 155)],
        "母婴": [("停掉一年3.4万兴趣班后，孩子周末眼里重新有了光", 9.8, 67.5, 21.2, 158), ("再不给孩子做这件事就晚了！所有家长务必警惕", 11.4, 26.8, 64.5, 31), ("儿童成长阶段理论汇总与家庭引导十条建议", 6.2, 38.4, 49.8, 63)],
        "消费": [("逛完产业带服装档口，我戒掉了商场899元的品牌溢价", 8.4, 62.6, 25.1, 134), ("12元社区食堂现炒两荤一素走红：年轻人的理性消费账", 7.9, 60.4, 26.8, 125)],
    }
    for day_offset in range(1, 29):
        stat_day = (today - timedelta(days=day_offset)).strftime("%Y-%m-%d")
        for idx, (w_name, key_tag, themes, b_read, b_like, b_wow, b_share, b_fans, src) in enumerate(window_profiles):
            if (day_offset + idx) % 2 != 0:
                continue
            acc = acc_map[w_name]
            d_title, o_rate, c_rate, bnc_rate, r_sec = article_samples[key_tag][(day_offset // 2 + idx) % len(article_samples[key_tag])]
            jitter = ((day_offset * 5 + idx * 7) % 11 - 5) * 0.4
            final_comp = max(18.0, min(85.0, c_rate + jitter))
            final_bounce = max(12.0, min(75.0, bnc_rate - jitter * 0.8))
            reads = int(b_read * (0.7 + final_comp / 100.0) * (1.06 if day_offset <= 7 else 0.96))
            mult = 0.35 if final_bounce >= 48 else (1.15 if final_comp >= 65 else 0.85)
            upsert_article_metric({
                "account_id": acc["id"], "account_name": w_name, "stat_date": stat_day, "article_title": f"{d_title}（{stat_day[5:]}）",
                "themes": themes, "article_count": 1, "int_page_read_count": reads, "open_rate": max(2.5, o_rate + jitter * 0.2),
                "completion_rate": final_comp, "bounce_rate": final_bounce, "avg_read_sec": max(22, int(r_sec + jitter * 3)),
                "like_count": int(b_like * mult), "wow_count": int(b_wow * mult), "share_count": int(b_share * mult),
                "net_gain_fans": int(b_fans * mult), "data_source": src, "is_demo": True,
            })
    return True
