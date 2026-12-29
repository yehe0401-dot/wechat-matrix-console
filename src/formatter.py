"""WeChat Official Account Magazine-Grade Formatter (v3.0 — Editorial Benchmark Edition)
Modeled after top-tier WeChat Official Account visual benchmarks:
1. GeekPark Magazine Longform (`geekpark_mag` / `ocean_blue`):
   - Hero photo + dark gradient editorial lead strip + clean vertical-bar Author/Editor credit
   - Centered italic bright-blue chapter numbers (01/02) over bright-yellow highlighter brush
   - Crisp pure-black bold transitions + subtle cyan highlighter inline emphasis (never muddy link-colored bold)
   - Borderless/hairline-clean photos + left-aligned 2-line editorial captions with source attribution
   - Generous 15px / 1.85 line-height / 22px paragraph spacing for effortless mobile reading
2. Mint Cyan Morning Briefing (`mint_brief` / `forest_jade`):
   - Airy mint-cyan section eyebrows (`Breaking News` style) with circular accent badge
   - High-contrast mint highlighter title blocks for 1-second news scannability
3. Warm Apricot Entertainment & Lifestyle (`coral_warm`):
   - Clean white editorial layout with warm apricot/amber highlighter accents, crisp semicolon short-line rhythm
   - Zero heavy grey/pink boxes, zero colored photo borders, zero cheap centered `▲` arrows
All styles are 100% inline-CSS WeChat Official Account (`mp.weixin.qq.com`) safe.
"""
from __future__ import annotations

import html
import re
from typing import Any

import markdown as md_lib

THEMES: dict[str, dict[str, str]] = {
    "ocean_blue": {
        "label": "极客杂志深读（研灵 / 科技 / 职场）",
        "primary": "#00A6E8",
        "highlight": "#FFE600",
        "inline_mark": "rgba(0, 166, 232, 0.22)",
        "bg_soft": "#F6F8FA",
        "border": "#E8ECF0",
        "text": "#262626",
        "text_sub": "#8C8C8C",
        "accent_bg": "#E6F6FD",
        "h2_style": "geekpark_yellow",
        "eyebrow": "TECH & INSIGHT",
        "cover_bg1": "#101B29",
        "cover_bg2": "#1E3A5F",
        "cover_accent": "#FFE600",
    },
    "geekpark_mag": {
        "label": "极客公园标杆体（深度长文）",
        "primary": "#00A6E8",
        "highlight": "#FFE600",
        "inline_mark": "rgba(0, 166, 232, 0.22)",
        "bg_soft": "#F7F8FA",
        "border": "#EAECEF",
        "text": "#262626",
        "text_sub": "#8C8C8C",
        "accent_bg": "#E6F6FD",
        "h2_style": "geekpark_yellow",
        "eyebrow": "DEEP READ",
        "cover_bg1": "#0F172A",
        "cover_bg2": "#1E293B",
        "cover_accent": "#FFE600",
    },
    "mint_brief": {
        "label": "薄荷青早报快讯（多条扫读标杆）",
        "primary": "#22C3C8",
        "highlight": "#52E5E1",
        "inline_mark": "rgba(82, 229, 225, 0.40)",
        "bg_soft": "#F3FCFC",
        "border": "#DFF3F3",
        "text": "#262626",
        "text_sub": "#889698",
        "accent_bg": "#DDF9F8",
        "h2_style": "mint_briefing",
        "eyebrow": "BREAKING BRIEF",
        "cover_bg1": "#0D3B42",
        "cover_bg2": "#166873",
        "cover_accent": "#52E5E1",
    },
    "coral_warm": {
        "label": "暖杏轻杂志（潮潮 / 娱乐 / 生活）",
        "primary": "#E05D44",
        "highlight": "#FFD98A",
        "inline_mark": "rgba(255, 200, 112, 0.38)",
        "bg_soft": "#FAF7F4",
        "border": "#EFE8E1",
        "text": "#262626",
        "text_sub": "#8C8681",
        "accent_bg": "#FFF2DC",
        "h2_style": "geekpark_yellow",
        "eyebrow": "CULTURE & LIFE",
        "cover_bg1": "#2E1C19",
        "cover_bg2": "#59352E",
        "cover_accent": "#FFD98A",
    },
    "forest_jade": {
        "label": "薄荷松青（早报 / 民生）",
        "primary": "#1FA89D",
        "highlight": "#7CEAE0",
        "inline_mark": "rgba(124, 234, 224, 0.38)",
        "bg_soft": "#F4FAF9",
        "border": "#E3F0EE",
        "text": "#262626",
        "text_sub": "#849491",
        "accent_bg": "#E1F7F4",
        "h2_style": "mint_briefing",
        "eyebrow": "DAILY BRIEF",
        "cover_bg1": "#13302D",
        "cover_bg2": "#1E524C",
        "cover_accent": "#7CEAE0",
    },
    "ink_minimal": {
        "label": "极简杂志黑（知乎 / 评论）",
        "primary": "#18181B",
        "highlight": "#E5E7EB",
        "inline_mark": "rgba(250, 204, 21, 0.34)",
        "bg_soft": "#F8F8F7",
        "border": "#E7E7E4",
        "text": "#262626",
        "text_sub": "#888885",
        "accent_bg": "#EFEFED",
        "h2_style": "editorial_underline",
        "eyebrow": "EDITORIAL",
        "cover_bg1": "#18181B",
        "cover_bg2": "#323238",
        "cover_accent": "#FACC15",
    },
    "parchment_warm": {
        "label": "暖纸人文刊（书评 / 叙事）",
        "primary": "#9A6B32",
        "highlight": "#F6DFB0",
        "inline_mark": "rgba(246, 223, 176, 0.55)",
        "bg_soft": "#FCF9F2",
        "border": "#EFE6D5",
        "text": "#2B2824",
        "text_sub": "#8A8174",
        "accent_bg": "#F7EEDB",
        "h2_style": "editorial_underline",
        "eyebrow": "ESSAY",
        "cover_bg1": "#362B1E",
        "cover_bg2": "#594731",
        "cover_accent": "#F6DFB0",
    },
    "sage_calm": {
        "label": "青柠效率刊（效率 / 干货）",
        "primary": "#3E8E5A",
        "highlight": "#C7F49A",
        "inline_mark": "rgba(199, 244, 154, 0.48)",
        "bg_soft": "#F6FAF4",
        "border": "#E5EFE0",
        "text": "#262626",
        "text_sub": "#828D7D",
        "accent_bg": "#E9F8DA",
        "h2_style": "mint_briefing",
        "eyebrow": "PLAYBOOK",
        "cover_bg1": "#1D3324",
        "cover_bg2": "#31573D",
        "cover_accent": "#C7F49A",
    },
    "lavender_soft": {
        "label": "鸢尾随笔（人文 / 心理）",
        "primary": "#6D56C1",
        "highlight": "#E1D5FF",
        "inline_mark": "rgba(225, 213, 255, 0.55)",
        "bg_soft": "#F8F6FC",
        "border": "#EAE4F5",
        "text": "#262626",
        "text_sub": "#888296",
        "accent_bg": "#EFE8FF",
        "h2_style": "geekpark_yellow",
        "eyebrow": "FEATURE",
        "cover_bg1": "#292145",
        "cover_bg2": "#463775",
        "cover_accent": "#E1D5FF",
    },
    "slate_tech": {
        "label": "硬核科技蓝（AI / 数码）",
        "primary": "#0284C7",
        "highlight": "#FDE047",
        "inline_mark": "rgba(2, 132, 199, 0.20)",
        "bg_soft": "#F5F8FB",
        "border": "#E4ECF2",
        "text": "#24292F",
        "text_sub": "#86909C",
        "accent_bg": "#E0F2FE",
        "h2_style": "geekpark_yellow",
        "eyebrow": "AI & FRONTIER",
        "cover_bg1": "#0C1929",
        "cover_bg2": "#1A3554",
        "cover_accent": "#FDE047",
    },
    "crimson_press": {
        "label": "财新商业报（商业 / 宏观）",
        "primary": "#B91C1C",
        "highlight": "#FECACA",
        "inline_mark": "rgba(254, 202, 202, 0.45)",
        "bg_soft": "#FAF6F6",
        "border": "#EFE4E4",
        "text": "#262626",
        "text_sub": "#8A7F7E",
        "accent_bg": "#FEE2E2",
        "h2_style": "editorial_underline",
        "eyebrow": "BUSINESS",
        "cover_bg1": "#361212",
        "cover_bg2": "#612020",
        "cover_accent": "#FECACA",
    },
    "warm_neutral": {
        "label": "素白手账（消费 / 种草）",
        "primary": "#78685A",
        "highlight": "#F3DEC0",
        "inline_mark": "rgba(243, 222, 192, 0.55)",
        "bg_soft": "#FAF8F5",
        "border": "#ECE7E0",
        "text": "#292623",
        "text_sub": "#8F8880",
        "accent_bg": "#F5EDE1",
        "h2_style": "editorial_underline",
        "eyebrow": "LIFESTYLE",
        "cover_bg1": "#2E2822",
        "cover_bg2": "#4F453B",
        "cover_accent": "#F3DEC0",
    },
}


def fix_chinese_punctuation(markdown_text: str) -> tuple[str, int]:
    """Convert stray ASCII punctuation adjacent to CJK chars to full-width Chinese punctuation,
    while protecting fenced code blocks, inline code, URLs, Markdown links/images, and numbers/times."""
    if not markdown_text:
        return "", 0

    placeholders: list[str] = []

    def _stash(m: re.Match[str]) -> str:
        idx = len(placeholders)
        placeholders.append(m.group(0))
        return f"\x00PH{idx}\x00"

    protected = re.sub(r"```[\s\S]*?```", _stash, markdown_text)
    protected = re.sub(r"`[^`\n]+`", _stash, protected)
    protected = re.sub(r"!?\[[^\]]*\]\([^)]+\)", _stash, protected)
    protected = re.sub(r"https?://[^\s<>)\]]+", _stash, protected)

    fixes = 0

    def _sub_count(pattern: str, repl: Any, text: str) -> str:
        nonlocal fixes
        new_text, n = re.subn(pattern, repl, text)
        fixes += n
        return new_text

    protected = _sub_count(r"([\u4e00-\u9fff」』》”])[,]", r"\1，", protected)
    protected = _sub_count(r"([\u4e00-\u9fff」』》”])[;]", r"\1；", protected)
    protected = _sub_count(r"([\u4e00-\u9fff」』》”])[?]", r"\1？", protected)
    protected = _sub_count(r"([\u4e00-\u9fff」』》”])[!]", r"\1！", protected)
    protected = _sub_count(r"([\u4e00-\u9fff」』》”]):(?!//)", r"\1：", protected)
    protected = _sub_count(r"\(([^()\n]*[\u4e00-\u9fff][^()\n]*)\)", r"（\1）", protected)

    for idx, orig in enumerate(placeholders):
        protected = protected.replace(f"\x00PH{idx}\x00", orig)

    return protected, fixes


def convert_links_to_footnotes(markdown_text: str) -> tuple[str, list[tuple[int, str, str]]]:
    """Convert inline Markdown external links [label](https://...) to WeChat-friendly bottom footnotes."""
    footnotes: list[tuple[int, str, str]] = []
    seen_urls: dict[str, int] = {}

    def _replace_link(m: re.Match[str]) -> str:
        label = m.group(1).strip()
        url = m.group(2).strip()
        if not url.startswith(("http://", "https://")):
            return m.group(0)
        if url in seen_urls:
            num = seen_urls[url]
        else:
            num = len(footnotes) + 1
            seen_urls[url] = num
            footnotes.append((num, label or url, url))
        return f"{label}<sup>[{num}]</sup>"

    converted = re.sub(r"(?<!!)\[([^\]]+)\]\((https?://[^)\s]+)\)", _replace_link, markdown_text)
    return converted, footnotes


def _strip_leading_cn_num(text: str) -> str:
    """Clean redundant '一、' / '01 ' prefixes when rendering stylized 01/02 magazine headers."""
    return re.sub(r"^(?:[一二三四五六七八九十]+[、.．]\s*|\d{1,2}[、.．\s]+)", "", text.strip())


def _render_h2(inner: str, index: int, theme: dict[str, str]) -> str:
    primary = theme["primary"]
    highlight = theme.get("highlight", "#FFE600")
    border = theme["border"]
    style_kind = theme.get("h2_style", "geekpark_yellow")
    num_str = f"{index:02d}"
    clean_title = _strip_leading_cn_num(inner) or inner

    if style_kind == "mint_briefing":
        # Benchmark Fig 1: Airy bright mint-cyan eyebrow heading + circular dot badge
        return (
            f'<section style="margin:34px 0 16px 0;text-align:left;line-height:1.35;">'
            f'<span style="font-size:20px;font-weight:800;color:{primary};letter-spacing:0.4px;vertical-align:middle;">'
            f"{clean_title}</span>"
            f'<span style="display:inline-block;width:14px;height:14px;line-height:14px;text-align:center;'
            f'border-radius:50%;background:{highlight};color:#ffffff;font-size:9px;font-weight:800;'
            f'vertical-align:middle;margin-left:8px;">●</span>'
            f"</section>"
        )

    if style_kind == "editorial_underline":
        return (
            f'<section style="margin:34px 0 18px 0;padding-bottom:10px;border-bottom:1px solid {border};">'
            f'<span style="font-family:Georgia,Arial,sans-serif;font-size:13px;font-weight:800;font-style:italic;'
            f'color:{primary};margin-right:8px;letter-spacing:0.6px;">{num_str}</span>'
            f'<span style="font-size:17px;font-weight:700;color:#111111;letter-spacing:0.4px;line-height:1.45;">'
            f"{clean_title}</span></section>"
        )

    # Default & Benchmark Fig 2 (GeekPark): centered italic blue 01/02 over yellow highlighter brush + centered black title
    return (
        f'<section style="margin:38px 0 24px 0;text-align:center;">'
        f'<section style="display:inline-block;padding:0 10px 3px 10px;'
        f'background:linear-gradient(180deg, transparent 56%, {highlight} 56%, {highlight} 92%, transparent 92%);">'
        f'<span style="font-family:Georgia,Arial,Helvetica,sans-serif;font-size:25px;font-weight:800;'
        f'font-style:italic;color:{primary};letter-spacing:1px;line-height:1;">{num_str}</span>'
        f"</section>"
        f'<section style="margin-top:10px;font-size:16.5px;font-weight:700;color:#111111;letter-spacing:0.6px;line-height:1.45;">'
        f"{clean_title}</section>"
        f'<section style="width:26px;height:2px;background:{border};margin:12px auto 0 auto;"></section>'
        f"</section>"
    )


def _render_h3(inner: str, theme: dict[str, str]) -> str:
    highlight = theme.get("highlight", "#52E5E1")
    primary = theme["primary"]
    style_kind = theme.get("h2_style", "geekpark_yellow")

    if style_kind == "mint_briefing":
        # Benchmark Fig 1: High-contrast mint-cyan highlighter title block for 1-second scanability
        return (
            f'<section style="margin:24px 0 14px 0;line-height:1.65;">'
            f'<span style="background:{highlight};color:#111111;font-size:15.5px;font-weight:700;'
            f'padding:4px 8px;border-radius:3px;letter-spacing:0.3px;box-decoration-break:clone;'
            f'-webkit-box-decoration-break:clone;">{inner}</span></section>'
        )

    return (
        f'<section style="margin:26px 0 12px 0;line-height:1.55;">'
        f'<span style="display:inline-block;width:4px;height:14px;background:{primary};'
        f'vertical-align:middle;margin-right:8px;border-radius:1px;"></span>'
        f'<span style="font-size:15.5px;font-weight:700;color:#111111;vertical-align:middle;letter-spacing:0.3px;">'
        f"{inner}</span></section>"
    )


def _format_editorial_caption(alt_txt: str, text_sub: str) -> str:
    if not alt_txt:
        return ""
    safe = html.escape(alt_txt.strip())
    return (
        f'<section style="text-align:left;font-size:12px;color:{text_sub};margin-top:8px;'
        f'line-height:1.65;letter-spacing:0.2px;padding:0 2px;">{safe}</section>'
    )


def markdown_to_wechat_html_with_stats(
    markdown_text: str,
    theme_key: str = "ocean_blue",
    account_name: str = "",
    aigc_disclosure: bool = False,
) -> tuple[str, dict[str, int]]:
    """Convert Markdown to benchmark-grade WeChat magazine inline HTML and return (html, stats)."""
    theme = THEMES.get(theme_key, THEMES["ocean_blue"])
    primary = theme["primary"]
    highlight = theme.get("highlight", "#FFE600")
    inline_mark = theme.get("inline_mark", "rgba(0,166,232,0.22)")
    bg_soft = theme["bg_soft"]
    border = theme["border"]
    text_color = theme["text"]
    text_sub = theme.get("text_sub", "#8C8C8C")
    accent_bg = theme.get("accent_bg", bg_soft)

    cleaned = (markdown_text or "").strip()
    cleaned = re.sub(r"^#\s+.+?\n+", "", cleaned, count=1)

    cleaned, punct_fixes = fix_chinese_punctuation(cleaned)
    cleaned, footnotes = convert_links_to_footnotes(cleaned)

    raw_html = md_lib.markdown(
        cleaned,
        extensions=["extra", "sane_lists"],
    )

    h2_counter = {"n": 0}

    def _h2_repl(m: re.Match[str]) -> str:
        h2_counter["n"] += 1
        return _render_h2(m.group(1), h2_counter["n"], theme)

    raw_html = re.sub(r"<h2>(.*?)</h2>", _h2_repl, raw_html, flags=re.DOTALL)
    raw_html = re.sub(r"<h3>(.*?)</h3>", lambda m: _render_h3(m.group(1), theme), raw_html, flags=re.DOTALL)

    # Editorial pull-quote blockquotes (clean minimal left accent, high airiness)
    def _bq_repl(m: re.Match[str]) -> str:
        inner = m.group(1).strip()
        inner = re.sub(
            r"<p>(.*?)</p>",
            lambda pm: (
                f'<p style="margin:0 0 8px 0;font-size:14.5px;line-height:1.8;color:#4B5563;'
                f'letter-spacing:0.4px;">{pm.group(1)}</p>'
            ),
            inner,
            flags=re.DOTALL,
        )
        return (
            f'<section style="margin:24px 0;padding:14px 16px 8px 16px;background:{bg_soft};'
            f'border-left:3px solid {primary};border-radius:0 6px 6px 0;">{inner}</section>'
        )

    raw_html = re.sub(r"<blockquote>(.*?)</blockquote>", _bq_repl, raw_html, flags=re.DOTALL)

    # Clean borderless/hairline images + left-aligned editorial caption (NO colored borders, NO cheap ▲ arrows)
    def _img_repl(m: re.Match[str]) -> str:
        attrs = m.group(1)
        alt_m = re.search(r'alt="([^"]*)"', attrs)
        alt_txt = (alt_m.group(1) if alt_m else "").strip()
        cap = _format_editorial_caption(alt_txt, text_sub)
        return (
            f'<section style="margin:26px 0;text-align:center;">'
            f'<img {attrs} style="max-width:100%;height:auto;border-radius:6px;display:block;margin:0 auto;'
            f'border:1px solid rgba(0,0,0,0.06);" />'
            f"{cap}</section>"
        )

    raw_html = re.sub(r"<p>\s*<img\s+([^>]+?)/?>\s*</p>", _img_repl, raw_html, flags=re.DOTALL)

    # Paragraphs:
    # 1. Full-paragraph standalone bold (<p><strong>...</strong></p>) -> GeekPark pure-black heavy transition
    # 2. Semicolon-ending rhythmic lines (爆姐体) -> crisp 14px cadence spacing so short lines flow smoothly
    # 3. Standard paragraphs -> airy 15px, line-height 1.85, 22px bottom breathing margin
    def _p_repl(m: re.Match[str]) -> str:
        inner = m.group(1).strip()
        standalone_bold = re.fullmatch(r"<strong>([\s\S]+?)</strong>", inner)
        if standalone_bold:
            return (
                f'<p style="margin:0 0 22px 0;font-size:15px;line-height:1.85;font-weight:700;'
                f'color:#111111;letter-spacing:0.6px;text-align:justify;">{standalone_bold.group(1)}</p>'
            )
        plain_tail = re.sub(r"<[^>]+>", "", inner).strip()
        mb = "14px" if plain_tail.endswith(("；", ";")) else "22px"
        return (
            f'<p style="margin:0 0 {mb} 0;font-size:15px;line-height:1.85;'
            f'color:{text_color};letter-spacing:0.6px;text-align:justify;">{inner}</p>'
        )

    raw_html = re.sub(r"<p>(.*?)</p>", _p_repl, raw_html, flags=re.DOTALL)

    # Inline strong: pure crisp black bold + subtle highlighter underline (GeekPark Fig 2 aesthetic, never link-colored)
    raw_html = re.sub(
        r"<strong>(.*?)</strong>",
        lambda m: (
            f'<strong style="color:#111111;font-weight:700;padding:0 2px;'
            f'background:linear-gradient(180deg, transparent 66%, {inline_mark} 66%);">{m.group(1)}</strong>'
        ),
        raw_html,
        flags=re.DOTALL,
    )
    raw_html = re.sub(
        r"<em>(.*?)</em>",
        lambda m: f'<em style="color:#595959;font-style:italic;">{m.group(1)}</em>',
        raw_html,
        flags=re.DOTALL,
    )
    raw_html = re.sub(
        r"<pre><code>(.*?)</code></pre>",
        lambda m: (
            f'<section style="margin:20px 0;padding:12px 14px;background:{bg_soft};border:1px solid {border};'
            f'border-radius:6px;overflow-x:auto;font-family:Menlo,Consolas,monospace;font-size:12.5px;'
            f'line-height:1.65;color:{text_color};white-space:pre-wrap;">{m.group(1)}</section>'
        ),
        raw_html,
        flags=re.DOTALL,
    )
    raw_html = re.sub(
        r"<code>(.*?)</code>",
        lambda m: (
            f'<code style="padding:1px 5px;border-radius:3px;background:{accent_bg};color:#111111;'
            f'font-family:Menlo,Consolas,monospace;font-size:13px;">{m.group(1)}</code>'
        ),
        raw_html,
        flags=re.DOTALL,
    )
    raw_html = re.sub(
        r"<table>",
        f'<table style="width:100%;border-collapse:collapse;margin:22px 0;font-size:13.5px;border:1px solid {border};">',
        raw_html,
    )
    raw_html = re.sub(
        r"<th>(.*?)</th>",
        lambda m: f'<th style="padding:8px 10px;background:{bg_soft};color:#111111;font-weight:700;border:1px solid {border};text-align:left;">{m.group(1)}</th>',
        raw_html,
        flags=re.DOTALL,
    )
    raw_html = re.sub(
        r"<td>(.*?)</td>",
        lambda m: f'<td style="padding:8px 10px;color:{text_color};border:1px solid {border};line-height:1.6;">{m.group(1)}</td>',
        raw_html,
        flags=re.DOTALL,
    )
    raw_html = re.sub(
        r"<ul>",
        f'<ul style="margin:6px 0 22px 0;padding-left:20px;color:{text_color};">',
        raw_html,
    )
    raw_html = re.sub(
        r"<ol>",
        f'<ol style="margin:6px 0 22px 0;padding-left:20px;color:{text_color};">',
        raw_html,
    )
    raw_html = re.sub(
        r"<li>(.*?)</li>",
        lambda m: (
            f'<li style="margin-bottom:12px;font-size:15px;line-height:1.82;color:{text_color};letter-spacing:0.5px;">'
            f"{m.group(1)}</li>"
        ),
        raw_html,
        flags=re.DOTALL,
    )
    raw_html = re.sub(
        r"<hr\s*/?>",
        f'<section style="margin:28px auto;width:32px;height:2px;background:{highlight};"></section>',
        raw_html,
    )
    raw_html = re.sub(
        r"<sup>(.*?)</sup>",
        lambda m: f'<sup style="color:{primary};font-size:11px;font-weight:700;margin-left:1px;">{m.group(1)}</sup>',
        raw_html,
        flags=re.DOTALL,
    )

    # Benchmark Fig 2 clean credit line (replaces clunky grey/pink header box)
    header_badge = ""
    if account_name:
        safe_acc = html.escape(account_name)
        eyebrow = html.escape(theme.get("eyebrow", "EDITORIAL"))
        if theme.get("h2_style") == "mint_briefing":
            header_badge = (
                f'<section style="margin:0 0 24px 0;padding:12px 14px;background:{bg_soft};'
                f'border-radius:8px;border-left:4px solid {primary};">'
                f'<section style="font-size:11px;font-weight:800;color:{primary};letter-spacing:1.2px;">{eyebrow}</section>'
                f'<section style="font-size:13px;font-weight:700;color:#111111;margin-top:3px;">{safe_acc} · 实时资讯精选</section>'
                f"</section>"
            )
        else:
            header_badge = (
                f'<section style="margin:0 0 26px 0;padding:0;line-height:1.65;">'
                f'<section style="font-size:12.5px;color:#262626;font-weight:700;letter-spacing:0.4px;">'
                f'<span style="display:inline-block;width:3px;height:11px;background:{primary};'
                f'vertical-align:middle;margin-right:7px;border-radius:1px;"></span>作者 ｜ {safe_acc}</section>'
                f'<section style="font-size:11.5px;color:{text_sub};letter-spacing:0.5px;margin-top:2px;padding-left:10px;">'
                f"{eyebrow} · 原创采编</section>"
                f"</section>"
            )

    footnote_block = ""
    if footnotes:
        items_html = "".join(
            f'<p style="margin:0 0 6px 0;font-size:12px;line-height:1.6;color:{text_sub};word-break:break-all;">'
            f'<strong style="color:#555555;">[{num}]</strong> {html.escape(lbl)}：{html.escape(url)}</p>'
            for num, lbl, url in footnotes
        )
        footnote_block = (
            f'<section style="margin-top:28px;padding:12px 14px;background:{bg_soft};border-radius:6px;">'
            f'<section style="font-size:12px;font-weight:700;color:#555555;margin-bottom:8px;letter-spacing:0.5px;">参考资料</section>'
            f"{items_html}</section>"
        )

    aigc_note = ""
    if aigc_disclosure:
        aigc_note = (
            f'<section style="margin-top:8px;font-size:11px;color:#A3A3A3;">'
            f"注：本文由人工选题审校并借助辅助工具梳理结构，事实以公开信源为准。</section>"
        )

    footer = (
        f'<section data-wx-footer="1" style="margin-top:34px;padding-top:16px;border-top:1px solid #EFEFEF;text-align:left;">'
        f'<section style="font-size:12px;color:#999999;letter-spacing:0.4px;">'
        f'<span style="display:inline-block;width:6px;height:6px;border-radius:50%;background:{highlight};'
        f'vertical-align:middle;margin-right:6px;"></span>'
        f'{html.escape(account_name or "原创专栏")} · 欢迎在评论区聊聊你的看法</section>'
        f"{aigc_note}</section>"
    )

    wrapper = (
        '<section style="max-width:100%;box-sizing:border-box;padding:2px 2px;'
        'font-family:-apple-system,BlinkMacSystemFont,PingFang SC,Hiragino Sans GB,Noto Sans SC,Microsoft YaHei,sans-serif;">'
        f"{header_badge}{raw_html}{footnote_block}{footer}</section>"
    )
    return wrapper, {"punctuation_fixes": punct_fixes, "footnotes_count": len(footnotes), "h2_count": h2_counter["n"]}


def markdown_to_wechat_html(markdown_text: str, theme_key: str = "ocean_blue", account_name: str = "") -> str:
    """Convert Markdown to WeChat Official Account compatible inline-CSS HTML."""
    html_out, _ = markdown_to_wechat_html_with_stats(markdown_text, theme_key=theme_key, account_name=account_name)
    return html_out


def build_standalone_preview_page(
    title: str,
    digest: str,
    account_name: str,
    wechat_html: str,
    cover_url: str = "",
    theme_key: str = "ocean_blue",
    article_role: str = "main",
    author_comments: list[str] | None = None,
    schedule_slot: str = "",
) -> str:
    """Generate a mobile-first WeChat magazine preview page (GeekPark / Mint-Brief benchmark fidelity)."""
    safe_title = html.escape(title)
    safe_digest = html.escape(digest)
    safe_acc = html.escape(account_name)
    theme = THEMES.get(theme_key, THEMES["ocean_blue"])
    theme_label = html.escape(theme["label"])
    accent_color = theme["primary"]
    preview_body_html = re.sub(r'src="/previews/([^"]+)"', r'src="\1"', wechat_html or "")
    is_sub = (article_role == "sub")

    # Benchmark Fig 2 hero card: clean photo + sleek dark bottom editorial lead caption bar
    hero_block = ""
    if cover_url:
        cover_name = cover_url.split("/")[-1]
        if is_sub:
            hero_block = f"""
    <div style="margin:0 0 22px 0;">
      <div style="font-size:11px;color:#8c8c8c;margin-bottom:6px;">次条方封 500×500（1:1）</div>
      <div style="width:184px;aspect-ratio:1/1;border-radius:8px;overflow:hidden;border:1px solid rgba(0,0,0,0.06);">
        <img src="{html.escape(cover_name)}" alt="次条方封预览" style="width:100%;height:100%;object-fit:cover;display:block;" />
      </div>
    </div>"""
        else:
            lead_overlay = (
                f'<div style="background:#141619;color:#ffffff;padding:12px 14px;font-size:13px;line-height:1.6;'
                f'font-weight:600;letter-spacing:0.3px;">{safe_digest}</div>'
                if safe_digest
                else ""
            )
            hero_block = f"""
    <div style="margin:0 0 22px 0;">
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px;font-size:11px;color:#8c8c8c;">
        <span>头条封面 900×383（2.35:1）</span>
        <label style="cursor:pointer;display:inline-flex;align-items:center;gap:4px;">
          <input type="checkbox" onchange="document.getElementById('safeBox').style.display=this.checked?'block':'none'"> 1:1 安全区
        </label>
      </div>
      <div style="border-radius:8px;overflow:hidden;border:1px solid rgba(0,0,0,0.07);">
        <div style="position:relative;width:100%;aspect-ratio:900/383;overflow:hidden;background:#111;">
          <img src="{html.escape(cover_name)}" alt="封面预览" style="width:100%;height:100%;object-fit:cover;display:block;" />
          <div id="safeBox" style="display:none;position:absolute;top:0;bottom:0;left:28.72%;width:42.56%;border:2px dashed #f59e0b;box-sizing:border-box;background:rgba(245,158,11,0.08);pointer-events:none;">
            <span style="position:absolute;top:4px;left:50%;transform:translateX(-50%);background:#f59e0b;color:#fff;font-size:10px;padding:1px 6px;border-radius:999px;white-space:nowrap;">1:1 安全区</span>
          </div>
        </div>
        {lead_overlay}
      </div>
    </div>"""

    # For sub articles or when no cover exists, keep digest as a subtle left-accent line
    digest_fallback = ""
    if safe_digest and (is_sub or not cover_url):
        digest_fallback = f"""
    <div style="padding:10px 14px;background:#f7f8fa;border-left:3px solid {accent_color};border-radius:0 6px 6px 0;font-size:13px;color:#555555;line-height:1.65;margin-bottom:22px;">
      {safe_digest}
    </div>"""

    sub_checklist = ""
    if is_sub:
        sub_checklist = """
    <div style="margin-top:20px;padding:10px 12px;border-radius:8px;background:#fffbeb;border:1px solid #fde68a;font-size:12px;color:#92400e;line-height:1.6;">
      <b>次条核对提醒：</b>所属账号固定动图（待补） · 阅读原文链接（待补）；确认后再存草稿或预约。
    </div>"""

    # Keep ONLY 1 real-publish-styled ending interaction line inside #wechatArticleBody (no 4-card backend box)
    first_comment = ""
    if author_comments:
        for c in author_comments:
            txt = str(c or "").strip()
            if txt:
                first_comment = txt
                break
    if first_comment:
        highlight = theme.get("highlight", "#FFE600")
        bg_soft = theme.get("bg_soft", "#F7F8FA")
        single_ending = (
            f'<section style="margin-top:32px;padding:14px 16px;background:{bg_soft};'
            f'border-left:3px solid {accent_color};border-radius:0 6px 6px 0;text-align:left;">'
            f'<section style="font-size:12px;font-weight:700;color:#111111;margin-bottom:6px;letter-spacing:0.4px;">'
            f'<span style="display:inline-block;width:6px;height:6px;border-radius:50%;background:{highlight};'
            f'vertical-align:middle;margin-right:6px;"></span>今日话题 · {safe_acc}</section>'
            f'<section style="font-size:14px;line-height:1.75;color:#333333;letter-spacing:0.3px;">'
            f'{html.escape(first_comment)}</section></section>'
        )
        if 'data-wx-footer="1"' in preview_body_html:
            preview_body_html = re.sub(
                r'<section data-wx-footer="1"[\s\S]*?</section>\s*(?=</section>\s*$)',
                single_ending,
                preview_body_html,
                count=1,
            )
        else:
            preview_body_html = f"{preview_body_html}{single_ending}"

    slot_badge = f'<span style="color:#8c8c8c;margin-left:8px;">· {html.escape(schedule_slot)}</span>' if schedule_slot else ""

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
<title>{safe_title} - 微信排版预览</title>
<style>
  body {{ background:#f2f3f5; margin:0; padding:16px 10px 48px; font-family:-apple-system,BlinkMacSystemFont,'PingFang SC','Hiragino Sans GB','Noto Sans SC','Microsoft YaHei',sans-serif; color:#262626; -webkit-font-smoothing:antialiased; }}
  .toolbar {{ max-width:420px; margin:0 auto 12px; display:flex; align-items:center; justify-content:space-between; gap:8px; flex-wrap:wrap; }}
  .copy-btn {{ border:none; background:#111111; color:#fff; padding:8px 14px; border-radius:999px; font-size:12px; font-weight:600; cursor:pointer; }}
  .copy-btn:active {{ opacity:.8; }}
  .card {{ max-width:420px; margin:0 auto; background:#ffffff; border-radius:14px; box-shadow:0 6px 24px rgba(15,23,42,0.06); padding:26px 22px 32px; box-sizing:border-box; }}
</style>
</head>
<body>
  <div class="toolbar">
    <span style="font-size:11.5px;color:#6b7280;">版式：{theme_label}</span>
    <button class="copy-btn" id="copyWxBtn" onclick="copyForWeChat()">一键复制微信富文本</button>
  </div>
  <div class="card">
    <h1 style="font-size:21px;line-height:1.42;color:#111111;margin:0 0 12px 0;font-weight:700;letter-spacing:0.2px;">{safe_title}</h1>
    <div style="font-size:12.5px;color:#8c8c8c;margin-bottom:20px;">
      <span style="color:#576b95;font-weight:600;margin-right:8px;">{safe_acc}</span>
      <span>未群发预览</span>{slot_badge}
    </div>
    {hero_block}
    {digest_fallback}
    <div id="wechatArticleBody">{preview_body_html}</div>
    {sub_checklist}
  </div>
  <script>
    function copyForWeChat() {{
      const el = document.getElementById('wechatArticleBody');
      const btn = document.getElementById('copyWxBtn');
      const range = document.createRange();
      range.selectNodeContents(el);
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(range);
      try {{
        document.execCommand('copy');
        btn.textContent = '✓ 已复制！可直接粘贴进公众号编辑器';
        setTimeout(() => {{ btn.textContent = '一键复制微信富文本'; }}, 2600);
      }} catch (e) {{
        btn.textContent = '请手动全选正文复制';
      }}
      sel.removeAllRanges();
    }}
  </script>
</body>
</html>"""
