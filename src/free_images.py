"""Free commercial-use real photography fetcher (STRICTLY NO AI IMAGE GENERATION).
Sources (all free for commercial editorial use):
1. Optional free-tier Pexels API (if PEXELS_API_KEY is configured in .env)
2. Zero-key Openverse API (CC0 / PDM / CC-BY / CC-BY-SA commercial-safe photos)
3. Zero-key Wikimedia Commons / Wikipedia verified free-license photos
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

USER_AGENT = "WeChatMatrixConsole/1.0 (https://github.com/yehe0401-dot/wechat-matrix-console; contact=local)"
COMMERCIAL_LICENSES = {"cc0", "pdm", "by", "by-sa"}


def _http_get_json(url: str, headers: dict[str, str] | None = None, timeout: int = 15) -> dict[str, Any]:
    hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def _download_bytes(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "image/avif,image/webp,image/apng,image/jpeg,image/png,*/*;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def search_pexels_free(query: str, limit: int = 6) -> list[dict[str, Any]]:
    api_key = os.getenv("PEXELS_API_KEY", "").strip()
    if not api_key:
        return []
    url = "https://api.pexels.com/v1/search?" + urllib.parse.urlencode(
        {"query": query, "orientation": "landscape", "per_page": limit}
    )
    try:
        data = _http_get_json(url, headers={"Authorization": api_key})
    except Exception:
        return []
    out: list[dict[str, Any]] = []
    for p in data.get("photos", []):
        src = p.get("src") or {}
        img_url = src.get("large2x") or src.get("large") or src.get("original")
        if not img_url:
            continue
        out.append(
            {
                "provider": "pexels",
                "title": (p.get("alt") or query)[:80],
                "url": img_url,
                "fallback_url": src.get("large") or img_url,
                "width": int(p.get("width") or 0),
                "height": int(p.get("height") or 0),
                "license": "Pexels Free Commercial",
                "creator": (p.get("photographer") or "").strip(),
                "source_page": p.get("url") or "",
                "priority": 0,
            }
        )
    return out


def search_openverse_free(
    query: str,
    limit: int = 12,
    prefer_cc0: bool = True,
) -> list[dict[str, Any]]:
    """Query Openverse (Creative Commons official search) for commercial-allowed landscape photos."""
    params: dict[str, Any] = {
        "q": query,
        "license_type": "commercial",
        "aspect_ratio": "wide",
        "category": "photograph",
        "page_size": min(20, max(5, limit)),
    }
    url = "https://api.openverse.org/v1/images/?" + urllib.parse.urlencode(params)
    try:
        data = _http_get_json(url)
    except Exception:
        return []

    items: list[dict[str, Any]] = []
    for it in data.get("results", []):
        lic = str(it.get("license") or "").lower()
        if lic not in COMMERCIAL_LICENSES:
            continue
        w = int(it.get("width") or 0)
        h = int(it.get("height") or 0)
        if w < 720 or h < 400 or w <= h:
            continue
        ratio = w / max(1, h)
        if ratio < 1.15 or ratio > 2.6:
            continue
        raw_url = str(it.get("url") or "")
        ext = raw_url.lower().split("?")[0]
        if any(ext.endswith(bad) for bad in (".svg", ".gif", ".tif", ".tiff", ".pdf")):
            continue
        lic_ver = str(it.get("license_version") or "").strip()
        lic_label = "CC0 免费商用" if lic in ("cc0", "pdm") else f"CC {lic.upper()} {lic_ver}".strip()
        priority = 1 if (prefer_cc0 and lic in ("cc0", "pdm")) else 2
        items.append(
            {
                "provider": str(it.get("source") or "openverse"),
                "title": (it.get("title") or query)[:80],
                "url": raw_url,
                "fallback_url": str(it.get("thumbnail") or raw_url),
                "width": w,
                "height": h,
                "license": lic_label,
                "creator": (it.get("creator") or "").strip()[:40],
                "source_page": str(it.get("foreign_landing_url") or ""),
                "priority": priority,
            }
        )
    items.sort(key=lambda x: (x["priority"], -min(x["width"], 2400)))
    return items


def search_wikipedia_page_photos(titles: list[str], lang: str = "en") -> list[dict[str, Any]]:
    """Fetch verified real photographs from Wikipedia pages (bypasses Commons search throttle)."""
    if not titles:
        return []
    base = f"https://{lang}.wikipedia.org/w/api.php"
    url = base + "?" + urllib.parse.urlencode(
        {
            "action": "query",
            "titles": "|".join(titles),
            "prop": "pageimages",
            "piprop": "original|thumbnail|name",
            "pithumbsize": 1280,
            "format": "json",
        }
    )
    try:
        data = _http_get_json(url)
    except Exception:
        return []
    out: list[dict[str, Any]] = []
    pages = (data.get("query") or {}).get("pages") or {}
    for _, p in pages.items():
        orig = p.get("original") or {}
        thumb = p.get("thumbnail") or {}
        img_url = thumb.get("source") or orig.get("source")
        w = int(thumb.get("width") or orig.get("width") or 0)
        h = int(thumb.get("height") or orig.get("height") or 0)
        if not img_url or w < 640 or h < 360 or w <= h:
            continue
        out.append(
            {
                "provider": "wikimedia",
                "title": p.get("title") or "",
                "url": img_url,
                "fallback_url": orig.get("source") or img_url,
                "width": w,
                "height": h,
                "license": "Wikimedia Commons 自由授权",
                "creator": "Wikimedia Commons",
                "source_page": f"https://{lang}.wikipedia.org/wiki/{urllib.parse.quote(str(p.get('title') or ''))}",
                "priority": 2,
            }
        )
    return out


def format_photo_credit(item: dict[str, Any]) -> str:
    lic = item.get("license") or "CC0 免费商用"
    creator = (item.get("creator") or "").strip()
    provider = (item.get("provider") or "Openverse").strip()
    if "CC0" in lic or "Pexels" in lic:
        return f"免费实拍图源：{provider}（{lic}）"
    if creator and creator.lower() != provider.lower():
        return f"实拍图源：{provider} / {creator}（{lic}）"
    return f"实拍图源：{provider}（{lic}）"


def download_and_prepare_photo(
    item: dict[str, Any],
    target_path: Path,
    max_width: int = 1200,
    target_ratio: float | None = 16 / 9,
) -> dict[str, Any]:
    """Download a verified free photo, validate via Pillow, strip EXIF, crop cleanly, and save JPEG."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    last_err: Exception | None = None
    raw_bytes: bytes | None = None
    for cand_url in (item.get("url"), item.get("fallback_url")):
        if not cand_url:
            continue
        try:
            raw_bytes = _download_bytes(str(cand_url))
            if raw_bytes and len(raw_bytes) > 8000:
                break
        except Exception as exc:
            last_err = exc
    if not raw_bytes:
        raise RuntimeError(f"Failed to download photo {item.get('url')}: {last_err}")

    img = Image.open(io.BytesIO(raw_bytes))
    img = ImageOps.exif_transpose(img).convert("RGB")
    w, h = img.size
    if w < 560 or h < 320:
        raise RuntimeError(f"Photo too small: {w}x{h}")

    # Optional center-crop to clean editorial 16:9 ratio without stretching
    if target_ratio:
        cur_r = w / h
        if cur_r > target_ratio * 1.12:
            nw = int(h * target_ratio)
            left = (w - nw) // 2
            img = img.crop((left, 0, left + nw, h))
        elif cur_r < target_ratio * 0.88:
            nh = int(w / target_ratio)
            top = (h - nh) // 2
            img = img.crop((0, top, w, top + nh))

    if img.width > max_width:
        nh = int(img.height * (max_width / img.width))
        img = img.resize((max_width, nh), Image.Resampling.LANCZOS)

    img.save(target_path, format="JPEG", quality=90, optimize=True)
    return {
        "path": str(target_path),
        "width": img.width,
        "height": img.height,
        "bytes": target_path.stat().st_size,
        "license": item.get("license"),
        "provider": item.get("provider"),
        "creator": item.get("creator"),
        "credit": format_photo_credit(item),
        "source_page": item.get("source_page"),
    }


def search_free_photos(query: str, limit: int = 8) -> list[dict[str, Any]]:
    """Unified zero-AI free commercial photo search."""
    results = search_pexels_free(query, limit=limit)
    results.extend(search_openverse_free(query, limit=limit))
    return results


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    test_queries = [
        ("RAIL_NJ", "Nanjing South Railway Station CR400"),
        ("RAIL_FUXING", "Fuxing high speed train China"),
        ("STAGE_FRIENDS", "concert stage warm light acoustic guitar"),
        ("FRIENDS_SUNSET", "two women friends walking sunset"),
        ("GRAD_UNI", "university campus library students study"),
        ("GRAD_LAB", "engineering laboratory university research"),
        ("OFFICE_NIGHT", "modern office laptop night window city"),
        ("WAREHOUSE_BIZ", "modern business district skyline dusk"),
    ]
    for tag, q in test_queries:
        hits = search_free_photos(q, limit=10)
        print(f"\n=== {tag} ({q}) -> {len(hits)} hits ===")
        for idx, h in enumerate(hits[:4]):
            print(f"  [{idx}] {h['width']}x{h['height']} | {h['license']} | {h['provider']} | {h['title'][:45]} | {h['url']}")
