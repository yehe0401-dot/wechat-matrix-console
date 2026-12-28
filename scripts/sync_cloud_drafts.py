"""Pull pending articles submitted by Gemini Web Tasks from Cloud Run
(https://wechat-matrix-studio.cloud.run), apply local WeChat magazine layout,
cache all real images locally, save into local workbench, and optionally push
to WeChat Official Account Draft Box (cgi-bin/draft/add, NEVER auto-publish)."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import httpx

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from src.db import init_db, list_drafts  # noqa: E402
from src.mcp_bridge import ingest_external_written_article  # noqa: E402
from src.wechat_draft import push_existing_draft_to_wechat  # noqa: E402


def sync_from_cloud(cloud_base: str, push_wechat: bool = False, limit: int = 10) -> list[dict]:
    init_db()
    cloud = cloud_base.rstrip("/")
    resp = httpx.get(f"{cloud}/api/drafts?status=pending&limit={limit}", timeout=20.0)
    resp.raise_for_status()
    cloud_items = (resp.json() or {}).get("items") or []

    local_titles = {str(d.get("title") or "").strip() for d in list_drafts(limit=200)}
    synced: list[dict] = []

    for item in cloud_items:
        title = str(item.get("title") or "").strip()
        if not title or title in local_titles:
            continue
        md = str(item.get("markdown") or "").strip()
        if not md:
            continue
        # Fix relative /previews/ URLs from cloud into absolute cloud URLs so local cache downloads them
        md_abs = md.replace("](/previews/", f"]({cloud}/previews/")
        cov = str(item.get("cover_file") or "").strip()
        if cov.startswith("/previews/"):
            cov = f"{cloud}{cov}"
        res = ingest_external_written_article(
            {
                "title": title,
                "markdown": md_abs,
                "account_name": item.get("account_name") or "",
                "digest": item.get("digest") or "",
                "article_role": item.get("article_role") or "main",
                "schedule_slot": item.get("schedule_slot") or "",
                "cover_image_url": cov,
                "title_candidates": item.get("title_candidates") or [],
                "author_comments": item.get("author_comments") or [],
                "themes": item.get("themes") or [],
                "theme_style": item.get("theme_style") or "",
                "origin": "云端网页任务同步",
            }
        )
        local_titles.add(title)
        if push_wechat:
            pushed = push_existing_draft_to_wechat(res["draft_id"])
            res["push_status"] = pushed.get("status")
            res["wechat_media_id"] = pushed.get("wechat_media_id")
        synced.append(res)
    return synced


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--cloud", default="https://wechat-matrix-studio.cloud.run")
    ap.add_argument("--push", action="store_true", help="Push synced drafts to WeChat Draft Box (or Dry-Run preview)")
    ap.add_argument("--limit", type=int, default=10)
    args = ap.parse_args()
    out = sync_from_cloud(args.cloud, push_wechat=args.push, limit=args.limit)
    print(f"SYNCED_FROM_CLOUD: {len(out)} drafts")
    for r in out:
        print(f"  #{r['draft_id']} | {r['account_name']} | {r['title']} | {r['preview_file']} | imgs={r['cached_image_count']}")
