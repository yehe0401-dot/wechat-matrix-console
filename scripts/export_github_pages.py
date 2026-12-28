"""Export a sanitized static GitHub Pages bundle into docs/ so the mobile UI
can be viewed anywhere via HTTPS (without exposing .env, API keys, or AppSecret)."""
from __future__ import annotations

import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from src.analytics import get_analytics_dashboard, get_api_monitor_dashboard  # noqa: E402
from src.benchmark import get_benchmark_dashboard, list_writing_instructions  # noqa: E402
from src.config import PREVIEW_DIR, STATIC_DIR  # noqa: E402
from src.db import (  # noqa: E402
    INGREDIENT_BASKETS,
    get_cache,
    list_accounts,
    list_draft_dates,
    list_drafts,
    list_topics,
)
from src.formatter import THEMES  # noqa: E402

DOCS_DIR = BASE_DIR / "docs"


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    if DOCS_DIR.exists():
        shutil.rmtree(DOCS_DIR)
    (DOCS_DIR / "static").mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / "data").mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / "previews").mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / ".nojekyll").write_text("", encoding="utf-8")

    # 1. Copy static frontend assets
    for fname in ("styles.css", "app.js", "views_review.js"):
        src = STATIC_DIR / fname
        if src.exists():
            shutil.copy2(src, DOCS_DIR / "static" / fname)

    # 2. Rewrite index.html with relative paths + STATIC_SNAPSHOT_MODE flag
    idx_html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    idx_html = idx_html.replace('href="/static/', 'href="./static/')
    idx_html = idx_html.replace('src="/static/', 'src="./static/')
    idx_html = idx_html.replace('href="/api/', 'href="./data/')
    idx_html = idx_html.replace(
        "<head>",
        "<head>\n  <script>window.STATIC_SNAPSHOT_MODE = true;</script>",
        1,
    )
    (DOCS_DIR / "index.html").write_text(idx_html, encoding="utf-8")

    # 3. Copy local draft preview HTML and cover JPG files
    if PREVIEW_DIR.exists():
        for pf in list(PREVIEW_DIR.glob("*.html")) + list(PREVIEW_DIR.glob("*.jpg")) + list(PREVIEW_DIR.glob("*.png")):
            shutil.copy2(pf, DOCS_DIR / "previews" / pf.name)

    # 4. Export sanitized JSON snapshots
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    today_str = datetime.now().strftime("%Y-%m-%d")

    status_payload = {
        "dry_run": True,
        "writer_engine": "agy",
        "agy_installed": True,
        "agy_path": "GitHub Pages 静态快照",
        "agy_model": "",
        "gemini_configured": False,
        "gemini_model": "gemini-2.5-flash",
        "wechat_api_base": "https://api.weixin.qq.com",
        "hot_api_base": "",
        "scheduler_enabled": True,
        "fetch_cron_hours": "0,8,12,14,18,20,22",
        "next_auto_fetch_at": "",
        "last_fetch_at": get_cache("last_fetch_at") or now_str,
        "has_demo_data": True,
        "themes": {k: v["label"] for k, v in THEMES.items()},
        "ingredient_baskets": INGREDIENT_BASKETS,
        "snapshot_exported_at": now_str,
    }
    write_json(DOCS_DIR / "data" / "status.json", status_payload)

    topics = list_topics(limit=350)
    write_json(DOCS_DIR / "data" / "topics.json", {"items": topics, "total": len(topics)})

    # Strip all AppID / AppSecret before exporting
    accounts_safe = []
    for a in list_accounts(only_enabled=False):
        clean = dict(a)
        clean["appid"] = ""
        clean["secret"] = ""
        accounts_safe.append(clean)
    write_json(DOCS_DIR / "data" / "accounts.json", {"items": accounts_safe, "total": len(accounts_safe)})

    drafts = list_drafts(limit=200)
    for d in drafts:
        pf = (d.get("preview_file") or "").strip()
        if pf.startswith("/previews/"):
            d["preview_file"] = "." + pf
        cf = (d.get("cover_file") or "").strip()
        if cf.startswith("/previews/"):
            d["cover_file"] = "." + cf
    dates = list_draft_dates()
    today_total = sum(x["total"] for x in dates if x["date"] == today_str)
    history_total = sum(x["total"] for x in dates if x["date"] < today_str)
    write_json(
        DOCS_DIR / "data" / "drafts.json",
        {
            "items": drafts,
            "total": len(drafts),
            "today": today_str,
            "today_total": today_total,
            "history_total": history_total,
            "all_total": today_total + history_total,
            "dates": dates,
        },
    )

    write_json(DOCS_DIR / "data" / "analytics.json", get_analytics_dashboard(days=30))
    write_json(DOCS_DIR / "data" / "benchmark.json", get_benchmark_dashboard())
    insts = list_writing_instructions()
    write_json(DOCS_DIR / "data" / "skeletons.json", {"items": insts, "total": len(insts)})
    write_json(DOCS_DIR / "data" / "monitor.json", get_api_monitor_dashboard(limit=60))

    # Sanity check: ensure no secrets leaked into docs/
    blob = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in (DOCS_DIR / "data").glob("*.json"))
    if re.search(r"AIzaSy[0-9A-Za-z_-]{20,}", blob):
        raise RuntimeError("Refusing to export: detected potential Gemini API key in docs/data!")

    print(
        f"Exported GitHub Pages bundle to {DOCS_DIR} "
        f"(topics={len(topics)}, drafts={len(drafts)}, accounts={len(accounts_safe)})"
    )


if __name__ == "__main__":
    main()
