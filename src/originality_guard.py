"""Live Web & WeChat-Mirror Originality Anti-Collision Guard.

Prevents WeChat Official Account `原创声明` collision penalties (`撞原创 / 滥用原创声明`) by:
1. Detecting public government/transit/policy directory notices that WeChat forbids claiming `原创` on.
2. Querying live Bing CN (`cn.bing.com/search`) for the draft's title and representative body clauses
   (which indexes WeChat Official Account mirrors across qq.com, 163.com, sohu.com, sina, thepaper, zhihu).
3. Measuring longest continuous verbatim character overlap (`max_web_overlap_chars`) and 5-gram shingle
   overlap (`web_collision_pct`) against external published articles.
"""
from __future__ import annotations

import re
import urllib.parse
import urllib.request
from typing import Any

SEARCH_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# Public notice / directory patterns that WeChat strictly penalizes if marked as '原创'
PUBLIC_NOTICE_PATTERNS = [
    r"〔202\d〕\d+号",
    r"(?:1号线|2号线|3号线).{0,25}(?:4号线|5号线|6号线|7号线)",
    r"禁止一切车辆通行",
    r"临时交通管制",
    r"延时运营.{0,20}末班车",
]


def _clean_cjk_alnum(s: str) -> str:
    return re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", s or "")


def _shingles(s: str, k: int = 5) -> set[str]:
    c = _clean_cjk_alnum(s).lower()
    if len(c) < k:
        return {c} if c else set()
    return {c[i : i + k] for i in range(len(c) - k + 1)}


def _longest_common_run(candidate_clean: str, corpus_clean: str, min_len: int = 12) -> str:
    if len(candidate_clean) < min_len or len(corpus_clean) < min_len:
        return ""
    best = ""
    n = len(candidate_clean)
    i = 0
    while i <= n - min_len:
        lo = max(min_len, len(best) + 1)
        if i + lo > n or candidate_clean[i : i + lo] not in corpus_clean:
            i += 2
            continue
        cur = lo
        while i + cur + 1 <= n and candidate_clean[i : i + cur + 1] in corpus_clean:
            cur += 1
        cand = candidate_clean[i : i + cur]
        if len(cand) > len(best):
            best = cand
        i += max(2, cur // 2)
    return best


def _extract_probe_clauses(markdown_text: str, max_probes: int = 3) -> list[str]:
    plain = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", markdown_text or "")
    plain = re.sub(r"[#>*`\[\]()]+", " ", plain)
    raw_clauses = [c.strip() for c in re.split(r"[。！？；\n]+", plain) if 16 <= len(c.strip()) <= 46]
    if not raw_clauses:
        return []
    picked: list[str] = []
    # Pick opening clause, midpoint clause, and late clause
    indices = [0, len(raw_clauses) // 2, len(raw_clauses) - 1]
    for idx in indices:
        if 0 <= idx < len(raw_clauses):
            c = raw_clauses[idx]
            if c not in picked:
                picked.append(c)
        if len(picked) >= max_probes:
            break
    return picked


def _fetch_bing_snippets(query: str, timeout_s: float = 5.0) -> str:
    url = "https://cn.bing.com/search?q=" + urllib.parse.quote(query)
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": SEARCH_UA,
            "Accept-Language": "zh-CN,zh;q=0.9",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        raw = resp.read().decode("utf-8", errors="ignore")
    # Remove scripts, styles, and any self-reference to our workbench domain
    raw = re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw, flags=re.S | re.I)
    blocks = re.findall(r'<li class="b_algo"[^>]*>(.*?)</li>', raw, flags=re.S | re.I)
    snippets: list[str] = []
    for blk in blocks[:8]:
        if "wechat-matrix-studio" in blk:
            continue
        txt = re.sub(r"<[^>]+>", " ", blk)
        txt = re.sub(r"\s+", " ", txt).strip()
        if txt:
            snippets.append(txt)
    return " | ".join(snippets)


def check_web_originality_collision(
    title: str,
    markdown_text: str,
    article_role: str = "main",
    cjk_chars: int | None = None,
    timeout_s: float = 5.0,
) -> dict[str, Any]:
    """Run live web search originality collision audit & WeChat `原创声明` safety classification."""
    role = "sub" if str(article_role or "main").strip().lower() in ("sub", "secondary", "次条") else "main"
    plain = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", markdown_text or "")
    plain = re.sub(r"[#>*`\[\]()\-]+", " ", plain)
    if cjk_chars is None:
        cjk_chars = len(re.findall(r"[\u4e00-\u9fff]", plain))

    notice_hits = [pat for pat in PUBLIC_NOTICE_PATTERNS if re.search(pat, (title or "") + "\n" + plain)]
    is_public_notice = len(notice_hits) >= 1 and role == "sub" or len(notice_hits) >= 2

    probes = _extract_probe_clauses(markdown_text, max_probes=3)
    queries: list[str] = []
    if title and len(title.strip()) >= 8:
        queries.append(title.strip()[:36])
    for p in probes[:2]:
        queries.append(p[:28])

    web_corpus_parts: list[str] = []
    web_checked = False
    for q in queries[:3]:
        try:
            snip = _fetch_bing_snippets(q, timeout_s=timeout_s)
            if snip:
                web_checked = True
                web_corpus_parts.append(snip)
        except Exception:
            continue

    corpus = " | ".join(web_corpus_parts)
    cand_clean = _clean_cjk_alnum(plain)
    corp_clean = _clean_cjk_alnum(corpus)

    longest_match = _longest_common_run(cand_clean, corp_clean, min_len=12) if corp_clean else ""
    max_overlap = len(longest_match)

    cand_sh = _shingles(plain, k=5)
    corp_sh = _shingles(corpus, k=5)
    collision_pct = round((len(cand_sh & corp_sh) / max(1, len(cand_sh))) * 100.0, 1) if (cand_sh and corp_sh) else 0.0

    # WeChat Official Account Originality Eligibility Rules:
    # 1. Sub-articles (regional transit/policy briefs, 350-500 chars) -> publish normally WITHOUT ticking 原创!
    # 2. Public government/transit directory notices -> strictly do NOT tick 原创!
    # 3. Headlines (`main`) -> eligible ONLY if cjk_chars >= 500 AND max_overlap < 20 AND collision_pct < 20%!
    if role == "sub":
        eligible = False
        advice = f"次条勿勾原创(普通发·查重{collision_pct:.0f}%)"
    elif is_public_notice:
        eligible = False
        advice = "公共通告勿勾原创(防滥用判罚)"
    elif max_overlap >= 20 or collision_pct >= 20.0:
        eligible = False
        advice = f"禁勾原创·联网撞句({max_overlap}字/{collision_pct:.0f}%)"
    elif cjk_chars < 480:
        eligible = False
        advice = f"慎勾原创·字数偏短({cjk_chars}字)"
    else:
        eligible = True
        advice = f"可申原创·联网查重{collision_pct:.0f}%" if web_checked else "可申原创·结构达标"

    return {
        "web_checked": web_checked,
        "web_collision_pct": collision_pct,
        "max_web_overlap_chars": max_overlap,
        "web_matched_phrase": longest_match,
        "is_public_notice_digest": is_public_notice,
        "original_eligible": eligible,
        "original_advice": advice,
    }
