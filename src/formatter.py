"""WeChat Official Account Magazine-Grade Formatter (v2.0)
Integrates free MIT open-source design standards:
- TanShilongMario/WXLayoutSkill (MIT): Low-saturation dual light/dark-mode safe palettes + 4-level text hierarchy
- JimLiu/baoyu-skills (MIT): Automatic external-link to bottom reference footnote conversion
- Automatic Chinese punctuation QA (ASCII -> full-width adjacent to CJK, protecting code/URLs/numbers)
- Numbered magazine section headers, editorial pull-quotes, tables, code blocks, image captions & copy-to-WeChat preview
"""
from __future__ import annotations

import html
import re
from typing import Any

import markdown as md_lib

# 10 dual-mode safe magazine themes (keeping legacy 4 keys for backwards compatibility)
THEMES: dict[str, dict[str, str]] = {
    "ocean_blue": {
        "label": "板岩深蓝（深度 / 职场）",
        "primary": "#3A5A78",
        "bg_soft": "#EDF2F7",
        "border": "#B8C7D6",
        "text": "#2B2B2B",
        "text_sub": "#5C646C",
        "accent_bg": "#DCE6F0",
        "h2_style": "numbered_bar",
        "cover_bg1": "#1F3347",
        "cover_bg2": "#35536E",
        "cover_accent": "#93C5DF",
    },
    "coral_warm": {
        "label": "尘粉暖刊（情感 / 育儿）",
        "primary": "#8C5252",
        "bg_soft": "#F6ECEC",
        "border": "#D4B6B6",
        "text": "#2E2A2A",
        "text_sub": "#6E5F5F",
        "accent_bg": "#EEDCDC",
        "h2_style": "magazine_pill",
        "cover_bg1": "#4E2E30",
        "cover_bg2": "#78484A",
        "cover_accent": "#E8C6C6",
    },
    "ink_minimal": {
        "label": "极简雅墨（知乎 / 评论）",
        "primary": "#2F3136",
        "bg_soft": "#F3F3F1",
        "border": "#CFCFC9",
        "text": "#262626",
        "text_sub": "#626262",
        "accent_bg": "#E6E6E2",
        "h2_style": "editorial_underline",
        "cover_bg1": "#1E2024",
        "cover_bg2": "#363940",
        "cover_accent": "#D4D4CE",
    },
    "forest_jade": {
        "label": "板岩松青（生活 / 民生）",
        "primary": "#3F5E56",
        "bg_soft": "#E9F1EE",
        "border": "#AFC4BD",
        "text": "#272C2A",
        "text_sub": "#586662",
        "accent_bg": "#D6E5E0",
        "h2_style": "numbered_bar",
        "cover_bg1": "#203530",
        "cover_bg2": "#38574F",
        "cover_accent": "#A6CBC0",
    },
    "parchment_warm": {
        "label": "羊皮暖琥珀（书评 / 叙事）",
        "primary": "#6E5D43",
        "bg_soft": "#FAF6EC",
        "border": "#D9CEB0",
        "text": "#302C26",
        "text_sub": "#6B6256",
        "accent_bg": "#F2EAD6",
        "h2_style": "editorial_underline",
        "cover_bg1": "#3F3526",
        "cover_bg2": "#66553E",
        "cover_accent": "#E5D5B2",
    },
    "sage_calm": {
        "label": "鼠尾草轻刊（效率 / 生活）",
        "primary": "#586843",
        "bg_soft": "#EEF2E3",
        "border": "#BAC6A0",
        "text": "#2A2E26",
        "text_sub": "#5D6554",
        "accent_bg": "#DFE7CE",
        "h2_style": "magazine_pill",
        "cover_bg1": "#2E3824",
        "cover_bg2": "#4D5D3B",
        "cover_accent": "#C7D6A7",
    },
    "lavender_soft": {
        "label": "薰衣草随笔（人文 / 心理）",
        "primary": "#5B4E72",
        "bg_soft": "#EFEBF5",
        "border": "#C2B8D4",
        "text": "#2B2830",
        "text_sub": "#645E70",
        "accent_bg": "#E2DAF0",
        "h2_style": "minimal_dot",
        "cover_bg1": "#322A42",
        "cover_bg2": "#53476B",
        "cover_accent": "#CEC4E2",
    },
    "slate_tech": {
        "label": "科技灰蓝（AI / 数码）",
        "primary": "#385069",
        "bg_soft": "#EEF2F5",
        "border": "#B2C1CF",
        "text": "#242A30",
        "text_sub": "#55616E",
        "accent_bg": "#DDE6EE",
        "h2_style": "numbered_bar",
        "cover_bg1": "#182430",
        "cover_bg2": "#2F455C",
        "cover_accent": "#98BDD9",
    },
    "crimson_press": {
        "label": "财经晚报（商业 / 宏观）",
        "primary": "#7F3B3B",
        "bg_soft": "#F7EFEF",
        "border": "#D4B4B4",
        "text": "#292524",
        "text_sub": "#665A58",
        "accent_bg": "#EFE0E0",
        "h2_style": "editorial_underline",
        "cover_bg1": "#421E1E",
        "cover_bg2": "#6E3232",
        "cover_accent": "#E6BEBE",
    },
    "warm_neutral": {
        "label": "暖灰手账（消费 / 种草）",
        "primary": "#5C5348",
        "bg_soft": "#F4F2EE",
        "border": "#D4CEC4",
        "text": "#2C2926",
        "text_sub": "#6E6860",
        "accent_bg": "#E8E4DE",
        "h2_style": "minimal_dot",
        "cover_bg1": "#332E28",
        "cover_bg2": "#544C42",
        "cover_accent": "#DED6CA",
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

    # Protect fenced code, inline code, markdown images/links, and bare URLs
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

    # CJK followed by half-width , ; ? !
    protected = _sub_count(r"([\u4e00-\u9fff」』》”])[,]", r"\1，", protected)
    protected = _sub_count(r"([\u4e00-\u9fff」』》”])[;]", r"\1；", protected)
    protected = _sub_count(r"([\u4e00-\u9fff」』》”])[?]", r"\1？", protected)
    protected = _sub_count(r"([\u4e00-\u9fff」』》”])[!]", r"\1！", protected)
    # Colon after CJK (not URLs since URLs are stashed, not timestamps like 12:30)
    protected = _sub_count(r"([\u4e00-\u9fff」』》”]):(?!//)", r"\1：", protected)
    # Parentheses wrapping Chinese content
    protected = _sub_count(r"\(([^()\n]*[\u4e00-\u9fff][^()\n]*)\)", r"（\1）", protected)

    for idx, orig in enumerate(placeholders):
        protected = protected.replace(f"\x00PH{idx}\x00", orig)

    return protected, fixes


def convert_links_to_footnotes(markdown_text: str) -> tuple[str, list[tuple[int, str, str]]]:
    """Convert inline Markdown external links [label](https://...) to WeChat-friendly
    bottom reference footnotes (inspired by JimLiu/baoyu-skills MIT)."""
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

    # Match [label](url) but NOT image ![alt](url)
    converted = re.sub(r"(?<!!)\[([^\]]+)\]\((https?://[^)\s]+)\)", _replace_link, markdown_text)
    return converted, footnotes


def _render_h2(inner: str, index: int, theme: dict[str, str]) -> str:
    primary = theme["primary"]
    bg_soft = theme["bg_soft"]
    border = theme["border"]
    accent_bg = theme["accent_bg"]
    style_kind = theme.get("h2_style", "numbered_bar")
    num_str = f"{index:02d}"

    if style_kind == "magazine_pill":
        return (
            f'<section style="margin:30px 0 16px 0;text-align:left;">'
            f'<span style="display:inline-block;padding:4px 10px;border-radius:999px;background:{accent_bg};'
            f'color:{primary};font-size:12px;font-weight:700;letter-spacing:1px;vertical-align:middle;margin-right:8px;">'
            f"{num_str}</span>"
            f'<span style="font-size:17px;font-weight:700;color:{primary};letter-spacing:0.4px;vertical-align:middle;line-height:1.45;">'
            f"{inner}</span></section>"
        )
    if style_kind == "editorial_underline":
        return (
            f'<section style="margin:30px 0 16px 0;padding-bottom:8px;border-bottom:1px solid {border};">'
            f'<span style="font-size:12px;font-weight:700;color:{primary};opacity:0.75;letter-spacing:1.2px;margin-right:8px;">'
            f"{num_str} /</span>"
            f'<span style="font-size:17px;font-weight:700;color:{primary};letter-spacing:0.4px;line-height:1.45;">'
            f"{inner}</span></section>"
        )
    if style_kind == "minimal_dot":
        return (
            f'<section style="margin:30px 0 16px 0;padding:8px 12px;background:{bg_soft};border-radius:8px;">'
            f'<span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:{primary};'
            f'vertical-align:middle;margin-right:8px;"></span>'
            f'<span style="font-size:16.5px;font-weight:700;color:{primary};letter-spacing:0.4px;vertical-align:middle;line-height:1.45;">'
            f"{inner}</span></section>"
        )
    # Default: numbered_bar
    return (
        f'<section style="margin:30px 0 16px 0;padding-left:12px;border-left:3.5px solid {primary};line-height:1.45;">'
        f'<span style="font-size:12px;font-weight:700;color:{primary};opacity:0.72;letter-spacing:1px;margin-right:7px;">'
        f"{num_str}</span>"
        f'<span style="font-size:17px;font-weight:700;color:{primary};letter-spacing:0.4px;">'
        f"{inner}</span></section>"
    )


def markdown_to_wechat_html_with_stats(
    markdown_text: str,
    theme_key: str = "ocean_blue",
    account_name: str = "",
    aigc_disclosure: bool = False,
) -> tuple[str, dict[str, int]]:
    """Convert Markdown to dual-mode safe WeChat magazine HTML and return (html, stats)."""
    theme = THEMES.get(theme_key, THEMES["ocean_blue"])
    primary = theme["primary"]
    bg_soft = theme["bg_soft"]
    border = theme["border"]
    text_color = theme["text"]
    text_sub = theme.get("text_sub", "#5c646c")
    accent_bg = theme.get("accent_bg", bg_soft)

    cleaned = (markdown_text or "").strip()
    # Strip top H1 if writer repeated title at line 1
    cleaned = re.sub(r"^#\s+.+?\n+", "", cleaned, count=1)

    # 1. Chinese punctuation QA
    cleaned, punct_fixes = fix_chinese_punctuation(cleaned)
    # 2. Convert inline external links to WeChat-safe bottom footnotes
    cleaned, footnotes = convert_links_to_footnotes(cleaned)

    raw_html = md_lib.markdown(
        cleaned,
        extensions=["extra", "sane_lists"],
    )

    # Numbered H2 sections
    h2_counter = {"n": 0}

    def _h2_repl(m: re.Match[str]) -> str:
        h2_counter["n"] += 1
        return _render_h2(m.group(1), h2_counter["n"], theme)

    raw_html = re.sub(r"<h2>(.*?)</h2>", _h2_repl, raw_html, flags=re.DOTALL)

    raw_html = re.sub(
        r"<h3>(.*?)</h3>",
        lambda m: (
            f'<p style="margin:22px 0 10px 0;font-size:15.5px;font-weight:700;color:{text_color};line-height:1.5;">'
            f'<span style="display:inline-block;width:6px;height:6px;border-radius:50%;'
            f'background:{primary};vertical-align:middle;margin-right:8px;"></span>'
            f"{m.group(1)}</p>"
        ),
        raw_html,
        flags=re.DOTALL,
    )

    # Pull-quote blockquotes (clean nested <p> margins inside)
    def _bq_repl(m: re.Match[str]) -> str:
        inner = m.group(1).strip()
        inner = re.sub(
            r"<p>(.*?)</p>",
            lambda pm: f'<p style="margin:0 0 8px 0;font-size:14.5px;line-height:1.8;color:{text_sub};letter-spacing:0.4px;">{pm.group(1)}</p>',
            inner,
            flags=re.DOTALL,
        )
        return (
            f'<section style="margin:20px 0;padding:14px 16px 10px 16px;background:{bg_soft};'
            f'border-left:3px solid {primary};border-radius:0 8px 8px 0;">'
            f'<section style="font-family:Georgia,serif;font-size:22px;line-height:0.8;color:{primary};opacity:0.45;margin-bottom:4px;">“</section>'
            f"{inner}</section>"
        )

    raw_html = re.sub(r"<blockquote>(.*?)</blockquote>", _bq_repl, raw_html, flags=re.DOTALL)

    # Images with automatic figcaption from alt text
    def _img_repl(m: re.Match[str]) -> str:
        attrs = m.group(1)
        alt_m = re.search(r'alt="([^"]*)"', attrs)
        alt_txt = (alt_m.group(1) if alt_m else "").strip()
        cap = (
            f'<section style="text-align:center;font-size:12px;color:{text_sub};margin-top:6px;line-height:1.5;">▲ {html.escape(alt_txt)}</section>'
            if alt_txt
            else ""
        )
        return (
            f'<section style="margin:20px 0;text-align:center;">'
            f'<img {attrs} style="max-width:100%;height:auto;border-radius:8px;display:block;margin:0 auto;border:1px solid {border};" />'
            f"{cap}</section>"
        )

    raw_html = re.sub(r"<p>\s*<img\s+([^>]+?)/?>\s*</p>", _img_repl, raw_html, flags=re.DOTALL)

    # Paragraphs (skip already-styled paragraphs inside blockquotes)
    raw_html = re.sub(
        r"<p>(.*?)</p>",
        lambda m: (
            f'<p style="margin:0 0 17px 0;font-size:15.5px;line-height:1.88;'
            f'color:{text_color};letter-spacing:0.6px;text-align:justify;">{m.group(1)}</p>'
        ),
        raw_html,
        flags=re.DOTALL,
    )

    raw_html = re.sub(
        r"<strong>(.*?)</strong>",
        lambda m: f'<strong style="color:{primary};font-weight:700;">{m.group(1)}</strong>',
        raw_html,
        flags=re.DOTALL,
    )
    raw_html = re.sub(
        r"<em>(.*?)</em>",
        lambda m: f'<em style="color:{text_sub};font-style:italic;">{m.group(1)}</em>',
        raw_html,
        flags=re.DOTALL,
    )
    raw_html = re.sub(
        r"<pre><code>(.*?)</code></pre>",
        lambda m: (
            f'<section style="margin:18px 0;padding:12px 14px;background:{bg_soft};border:1px solid {border};'
            f'border-radius:8px;overflow-x:auto;font-family:Menlo,Consolas,monospace;font-size:12.5px;'
            f'line-height:1.65;color:{text_color};white-space:pre-wrap;">{m.group(1)}</section>'
        ),
        raw_html,
        flags=re.DOTALL,
    )
    raw_html = re.sub(
        r"<code>(.*?)</code>",
        lambda m: (
            f'<code style="padding:1px 5px;border-radius:4px;background:{accent_bg};color:{primary};'
            f'font-family:Menlo,Consolas,monospace;font-size:13.5px;">{m.group(1)}</code>'
        ),
        raw_html,
        flags=re.DOTALL,
    )
    raw_html = re.sub(
        r"<table>",
        f'<table style="width:100%;border-collapse:collapse;margin:18px 0;font-size:13.5px;border:1px solid {border};">',
        raw_html,
    )
    raw_html = re.sub(
        r"<th>(.*?)</th>",
        lambda m: f'<th style="padding:8px 10px;background:{bg_soft};color:{primary};font-weight:700;border:1px solid {border};text-align:left;">{m.group(1)}</th>',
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
        f'<ul style="margin:8px 0 18px 0;padding-left:20px;color:{text_color};">',
        raw_html,
    )
    raw_html = re.sub(
        r"<ol>",
        f'<ol style="margin:8px 0 18px 0;padding-left:20px;color:{text_color};">',
        raw_html,
    )
    raw_html = re.sub(
        r"<li>(.*?)</li>",
        lambda m: (
            f'<li style="margin-bottom:9px;font-size:15px;line-height:1.82;color:{text_color};letter-spacing:0.4px;">'
            f"{m.group(1)}</li>"
        ),
        raw_html,
        flags=re.DOTALL,
    )
    raw_html = re.sub(
        r"<hr\s*/?>",
        f'<section style="margin:26px auto;width:36%;height:1px;background:{border};"></section>',
        raw_html,
    )
    raw_html = re.sub(
        r"<sup>(.*?)</sup>",
        lambda m: f'<sup style="color:{primary};font-size:11px;font-weight:600;margin-left:1px;">{m.group(1)}</sup>',
        raw_html,
        flags=re.DOTALL,
    )

    header_badge = ""
    if account_name:
        safe_acc = html.escape(account_name)
        header_badge = (
            f'<section style="margin:0 0 22px 0;padding:9px 14px;background:{bg_soft};'
            f'border-radius:8px;border:1px solid {border};display:flex;align-items:center;justify-content:space-between;">'
            f'<span style="font-size:12.5px;font-weight:700;color:{primary};letter-spacing:0.6px;">✦ {safe_acc}</span>'
            f'<span style="font-size:11px;color:{text_sub};letter-spacing:0.5px;">原创专栏 · 深度观察</span>'
            f"</section>"
        )

    footnote_block = ""
    if footnotes:
        items_html = "".join(
            f'<p style="margin:0 0 6px 0;font-size:12px;line-height:1.6;color:{text_sub};word-break:break-all;">'
            f'<strong style="color:{primary};">[{num}]</strong> {html.escape(lbl)}：{html.escape(url)}</p>'
            for num, lbl, url in footnotes
        )
        footnote_block = (
            f'<section style="margin-top:26px;padding:12px 14px;background:{bg_soft};border-radius:8px;border:1px solid {border};">'
            f'<section style="font-size:12px;font-weight:700;color:{primary};margin-bottom:8px;letter-spacing:0.5px;">参考资料</section>'
            f"{items_html}</section>"
        )

    aigc_note = ""
    if aigc_disclosure:
        aigc_note = (
            f'<section style="margin-top:14px;font-size:11.5px;color:{text_sub};text-align:center;">'
            f"注：本文由人工选题审校并借助 AI 辅助梳理结构，涉及数据以公开信源为准。</section>"
        )

    footer = (
        f'<section style="margin-top:28px;padding:14px 12px 6px 12px;border-top:1px dashed {border};text-align:center;">'
        f'<section style="font-size:12.5px;color:{text_sub};letter-spacing:0.8px;">— 点个在看，把好内容留给同频的人 —</section>'
        f"{aigc_note}</section>"
    )

    wrapper = (
        '<section style="max-width:100%;box-sizing:border-box;padding:4px 2px;'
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
    """Generate a mobile-first standalone preview page with cover safe-zone check, 4 author comments & 1-click WeChat copy."""
    safe_title = html.escape(title)
    safe_digest = html.escape(digest)
    safe_acc = html.escape(account_name)
    theme_label = html.escape(THEMES.get(theme_key, THEMES["ocean_blue"])["label"])
    # Make /previews/ image paths relative inside standalone preview HTML so both localhost and GitHub Pages load cleanly
    preview_body_html = re.sub(r'src="/previews/([^"]+)"', r'src="\1"', wechat_html or "")
    is_sub = (article_role == "sub")
    cover_block = ""
    if cover_url:
        cover_name = cover_url.split("/")[-1]
        if is_sub:
            cover_block = f"""
    <div style="margin:0 0 18px 0;">
      <div style="font-size:11.5px;color:#6b7280;margin-bottom:6px;">次条方封 500×500（1:1）</div>
      <div style="width:200px;aspect-ratio:1/1;border-radius:12px;overflow:hidden;border:1px solid rgba(15,23,42,0.08);">
        <img src="{html.escape(cover_name)}" alt="次条方封预览" style="width:100%;height:100%;object-fit:cover;display:block;" />
      </div>
    </div>"""
        else:
            cover_block = f"""
    <div style="margin:0 0 18px 0;">
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px;font-size:11.5px;color:#6b7280;">
        <span>头条封面 900×383（2.35:1）</span>
        <label style="cursor:pointer;display:inline-flex;align-items:center;gap:4px;">
          <input type="checkbox" onchange="document.getElementById('safeBox').style.display=this.checked?'block':'none'"> 显示 1:1 安全区
        </label>
      </div>
      <div style="position:relative;width:100%;aspect-ratio:900/383;border-radius:10px;overflow:hidden;border:1px solid rgba(15,23,42,0.08);">
        <img src="{html.escape(cover_name)}" alt="封面预览" style="width:100%;height:100%;object-fit:cover;display:block;" />
        <div id="safeBox" style="display:none;position:absolute;top:0;bottom:0;left:28.72%;width:42.56%;border:2px dashed #f59e0b;box-sizing:border-box;background:rgba(245,158,11,0.08);pointer-events:none;">
          <span style="position:absolute;top:4px;left:50%;transform:translateX(-50%);background:#f59e0b;color:#fff;font-size:10px;padding:1px 6px;border-radius:999px;white-space:nowrap;">1:1 居中安全区 (383×383)</span>
        </div>
      </div>
    </div>"""

    sub_checklist = ""
    if is_sub:
        sub_checklist = """
    <div style="margin-top:16px;padding:10px 12px;border-radius:10px;background:#fff7ed;border:1px solid #fed7aa;font-size:12px;color:#9a3412;line-height:1.6;">
      <b>次条核对提醒：</b>所属账号固定动图（待补） · 阅读原文链接（待补）；确认后再存草稿或预约。
    </div>"""

    comments_block = ""
    if author_comments:
        items_li = "".join(
            f'<div style="padding:8px 10px;background:#fff;border:1px solid rgba(15,23,42,0.07);border-radius:8px;margin-bottom:6px;font-size:12.5px;line-height:1.6;color:#374151;">'
            f'<span style="color:#6b7280;font-weight:700;margin-right:6px;">作者互动 {i+1}：</span>{html.escape(str(c))}</div>'
            for i, c in enumerate(author_comments[:4])
        )
        comments_block = f"""
    <div style="margin-top:20px;padding:14px;border-radius:12px;background:#f8fafc;border:1px solid rgba(15,23,42,0.08);">
      <div style="font-size:12.5px;font-weight:700;color:#111827;margin-bottom:8px;">配套 4 条作者互动评论（仅作者口吻，不冒充读者）</div>
      {items_li}
    </div>"""

    slot_badge = f'<span style="color:#b45309;font-weight:600;margin-left:8px;">{html.escape(schedule_slot)}</span>' if schedule_slot else ""

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
<title>{safe_title} - 微信排版预览</title>
<style>
  body {{ background:#f2f3f5; margin:0; padding:16px 10px 44px; font-family:-apple-system,BlinkMacSystemFont,'PingFang SC','Noto Sans SC','Microsoft YaHei',sans-serif; color:#262626; }}
  .toolbar {{ max-width:440px; margin:0 auto 12px; display:flex; align-items:center; justify-content:space-between; gap:8px; flex-wrap:wrap; }}
  .copy-btn {{ border:none; background:#191919; color:#fff; padding:8px 14px; border-radius:999px; font-size:12.5px; font-weight:600; cursor:pointer; }}
  .copy-btn:active {{ opacity:.8; }}
  .card {{ max-width:440px; margin:0 auto; background:#ffffff; border-radius:16px; box-shadow:0 8px 28px rgba(15,23,42,0.07); padding:22px 18px 26px; box-sizing:border-box; }}
</style>
</head>
<body>
  <div class="toolbar">
    <span style="font-size:12px;color:#6b7280;">主题：{theme_label}</span>
    <button class="copy-btn" id="copyWxBtn" onclick="copyForWeChat()">一键复制微信富文本</button>
  </div>
  <div class="card">
    {cover_block}
    <h1 style="font-size:21px;line-height:1.42;color:#111827;margin:0 0 10px 0;font-weight:700;letter-spacing:-0.01em;">{safe_title}</h1>
    <div style="font-size:13px;color:#6b7280;margin-bottom:14px;">
      <span style="color:#576b95;font-weight:600;margin-right:8px;">{safe_acc}</span>
      <span>微信排版预览（未群发）</span>{slot_badge}
    </div>
    <div style="background:#f8f9fa;border-radius:8px;padding:10px 12px;font-size:13px;color:#595959;line-height:1.6;margin-bottom:18px;border:1px solid rgba(15,23,42,0.05);">
      摘要：{safe_digest}
    </div>
    <div id="wechatArticleBody">{preview_body_html}</div>
    {sub_checklist}
    {comments_block}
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
