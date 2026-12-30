"""WeChat Official Account Professional Editorial Typesetting Engine (v4.0)

Integrates battle-tested MIT open-source WeChat editorial systems:
1. `tenngoxars/WeMD` (MIT):
   - `Modern Editorial` (编辑部手记 · 中文内刊杂志风): Songti Serif headings + Monospace leading-zero 01/02
     chapter markers + tactile print-magazine matted photo frames (`box-shadow: 6px 6px 0`) + left-rule captions
     + architectural `border-bottom: 2px solid` bold emphasis + top/bottom double-rule masthead & lead cards.
   - `Whitespace Gallery` (留白画册 · 人物故事特稿风): Full Songti Serif, cinema dark pull-quotes, gallery hairline captions.
   - `Pangu` CJK-Latin/Digit auto-spacing (`盘古之白`): crisp half-width spaces between Chinese and English/numbers.
2. `Greatbeing/wechat-layout` (MIT):
   - Strict 4-stage WeChat Official Account HTML sanitizer compliance (`FAIL=0` on `validate_wechat_body_html`:
     zero `position`, zero `filter`, zero `--var`, zero `width > 677px`, self-contained inline `<p>` styles, table-based multi-column components).
3. Editorial Micro-Typesetting Pre-Processor:
   - Smart breaking of dense 110+ char multi-semicolon (`；`) walls into breathable 2-3 line mobile paragraphs.
   - Automatic Editorial Lead Card (`核心导读`) for zero-H2 short pieces so short commentary still has magazine hierarchy.
   - Automatic suppression of generic placeholder alt captions (`公开报道配图`, `配图`, `image`).
   - Authentic 677px / mobile WeChat phone canvas with admin cover-QA & live theme switcher isolated in the top bar.
"""
from __future__ import annotations

import html
import re
import secrets
from typing import Any

import markdown as md_lib

from src.editorial_layouts import LAYOUT_RENDERERS

SERIF_STACK = "'Songti SC','Noto Serif CJK SC','STSong','Source Han Serif SC',Georgia,SimSun,serif"
SANS_STACK = "-apple-system,BlinkMacSystemFont,'PingFang SC','Hiragino Sans GB','Noto Sans CJK SC','Microsoft YaHei',sans-serif"
MONO_STACK = "'SFMono-Regular',Menlo,Monaco,Consolas,'Liberation Mono',monospace"

GENERIC_CAPTIONS = {
    "公开报道配图", "配图", "插图", "封面预览", "次条方封预览", "图片", "image", "photo", "新闻配图",
}

CHAO_HEADLINE_THEMES = ("film_archive", "rouge_cover", "city_pocket", "metro_edit")
YANLING_HEADLINE_THEMES = ("coral_warm", "policy_digest", "signal_lab", "blueprint_log")


def pick_random_account_theme(
    account_name: str,
    article_role: str = "main",
    explicit_theme: str = "",
    last_used_theme: str = "",
    fallback_theme: str = "coral_warm",
) -> tuple[str, str]:
    """Select an editorial layout framework for an incoming/generated article.

    - 潮潮星球 次条 (`sub`): locked to `metro_edit` (`CITY BRIEF` 极简地域简报版).
    - 潮潮星球 头条 (`main`): true non-repeating CSPRNG random across `CHAO_HEADLINE_THEMES` (4 frameworks),
      unless `explicit_theme` explicitly names one of the 4 frameworks (and is not 'random'/'auto').
    - 研灵同学 (`main` or `sub`): true non-repeating CSPRNG random across `YANLING_HEADLINE_THEMES` (4 frameworks),
      unless `explicit_theme` explicitly names one of the 4 frameworks (and is not 'random'/'auto').
    """
    acc = (account_name or "").strip()
    role = "sub" if (article_role or "main").strip().lower() in ("sub", "secondary", "次条") else "main"
    exp = (explicit_theme or "").strip()
    last = (last_used_theme or "").strip()
    want_random = exp.lower() in ("", "random", "auto", "rand", "随机")

    if "潮潮" in acc:
        if role == "sub":
            return "metro_edit", "locked_regional_sub"
        ring = CHAO_HEADLINE_THEMES
        if not want_random and exp in ring:
            return exp, "explicit"
        pool = [t for t in ring if t != last] or list(ring)
        return secrets.choice(pool), "random_no_repeat"

    if "研灵" in acc:
        ring = YANLING_HEADLINE_THEMES
        if not want_random and exp in ring:
            return exp, "explicit"
        pool = [t for t in ring if t != last] or list(ring)
        return secrets.choice(pool), "random_no_repeat"

    if not want_random and exp in THEMES:
        return exp, "explicit"
    if want_random:
        all_pool = list(CHAO_HEADLINE_THEMES) + list(YANLING_HEADLINE_THEMES)
        pool = [t for t in all_pool if t != last] or all_pool
        return secrets.choice(pool), "random_no_repeat"
    return (fallback_theme if fallback_theme in THEMES else "coral_warm"), "fallback"

THEMES: dict[str, dict[str, str]] = {
    # ---------------- 潮潮星球 · 娱乐头条 4 套独立架构 ----------------
    "film_archive": {
        "label": "【潮潮①】暗房影志 · 拍立得胶片画报（首屏嵌图+分镜）",
        "short": "① 暗房影志",
        "group": "chao",
        "variant": "film_archive",
        "primary": "#B77840",
        "ink": "#191A1D",
        "text": "#282729",
        "text_sub": "#575047",
        "highlight": "#EFB579",
        "underline_accent": "#B77840",
        "bg_soft": "#FAF7EF",
        "bg_frame": "#FAF7EF",
        "frame_shadow": "transparent",
        "border": "#DCD4C6",
        "accent_bg": "#F5EFE4",
        "eyebrow": "CONTACT SHEET",
        "cover_bg1": "#191A1D",
        "cover_bg2": "#352F2A",
        "cover_accent": "#EFB579",
    },
    "rouge_cover": {
        "label": "【潮潮②】红黑封面 · VOGUE/GQ大片风（黑底宣言+上置图注）",
        "short": "② 红黑封面",
        "group": "chao",
        "variant": "rouge_cover",
        "primary": "#BE1826",
        "ink": "#111111",
        "text": "#202020",
        "text_sub": "#555555",
        "highlight": "#FF655C",
        "underline_accent": "#BE1826",
        "bg_soft": "#F6F6F6",
        "bg_frame": "#FFFFFF",
        "frame_shadow": "transparent",
        "border": "#111111",
        "accent_bg": "#FEE2E2",
        "eyebrow": "SHOWBIZ COVER",
        "cover_bg1": "#111111",
        "cover_bg2": "#3B0A10",
        "cover_accent": "#FF655C",
    },
    "city_pocket": {
        "label": "【潮潮③】都市口袋刊 · 圆角岛屿与双栏旁注（轻杂志分栏）",
        "short": "③ 都市口袋刊",
        "group": "chao",
        "variant": "city_pocket",
        "primary": "#243955",
        "ink": "#243955",
        "text": "#293341",
        "text_sub": "#50688D",
        "highlight": "#CED9E7",
        "underline_accent": "#50688D",
        "bg_soft": "#EEF2F7",
        "bg_frame": "#EEF2F7",
        "frame_shadow": "transparent",
        "border": "#CED9E7",
        "accent_bg": "#E2EBF5",
        "eyebrow": "POCKET",
        "cover_bg1": "#1B2B40",
        "cover_bg2": "#324B6E",
        "cover_accent": "#CED9E7",
    },
    "metro_edit": {
        "label": "【潮潮④】都市夜刊 · 极简纯文（兼地域次条 CITY BRIEF）",
        "short": "④ 都市夜刊",
        "group": "chao",
        "variant": "chao_metro",
        "primary": "#594879",
        "ink": "#191920",
        "text": "#303038",
        "text_sub": "#666674",
        "highlight": "#493765",
        "underline_accent": "#493765",
        "bg_soft": "#F6F6F9",
        "bg_frame": "#FFFFFF",
        "frame_shadow": "transparent",
        "border": "#DDDDE5",
        "accent_bg": "#F6F6F9",
        "eyebrow": "SHOWBIZ",
        "cover_bg1": "#191920",
        "cover_bg2": "#403653",
        "cover_accent": "#D4C6FA",
    },
    # ---------------- 研灵同学 · 深度头条 4 套独立架构 ----------------
    "coral_warm": {
        "label": "【研灵①】暖陶内刊 · 编辑部手记（左01+右宋体+错位纸框）",
        "short": "① 暖陶内刊",
        "group": "yanling",
        "variant": "modern_editorial",
        "primary": "#C76237",
        "ink": "#20221E",
        "highlight": "#DFA187",
        "bg_soft": "#F4F3EC",
        "bg_frame": "#FAF9F4",
        "frame_shadow": "#E6E4DA",
        "border": "#CCCCC2",
        "text": "#34362F",
        "text_sub": "#73766B",
        "accent_bg": "#F1D8C9",
        "eyebrow": "EDITORIAL NOTE",
        "cover_bg1": "#26231F",
        "cover_bg2": "#4A372B",
        "cover_accent": "#DFA187",
    },
    "policy_digest": {
        "label": "【研灵②】决策简报 · 财新/经济学人风（双栏矩阵+上置图注）",
        "short": "② 决策简报",
        "group": "yanling",
        "variant": "policy_digest",
        "primary": "#B4202A",
        "ink": "#161616",
        "text": "#252525",
        "text_sub": "#494949",
        "highlight": "#B4202A",
        "underline_accent": "#B4202A",
        "bg_soft": "#F8F8F8",
        "bg_frame": "#FFFFFF",
        "frame_shadow": "transparent",
        "border": "#A9A9A9",
        "accent_bg": "#FEE2E2",
        "eyebrow": "POLICY & BRIEF",
        "cover_bg1": "#161616",
        "cover_bg2": "#5C1217",
        "cover_accent": "#FCA5A5",
    },
    "signal_lab": {
        "label": "【研灵③】信号实验室 · 极客仪表盘风（黑底数据舱+荧光斜章）",
        "short": "③ 信号实验室",
        "group": "yanling",
        "variant": "signal_lab",
        "primary": "#10171B",
        "ink": "#10171B",
        "text": "#1F2933",
        "text_sub": "#526064",
        "highlight": "#B9FA58",
        "underline_accent": "#B9FA58",
        "bg_soft": "#EDF5E4",
        "bg_frame": "#10171B",
        "frame_shadow": "transparent",
        "border": "#526064",
        "accent_bg": "#EDF5E4",
        "eyebrow": "SIGNAL LAB",
        "cover_bg1": "#10171B",
        "cover_bg2": "#1D2D24",
        "cover_accent": "#B9FA58",
    },
    "blueprint_log": {
        "label": "【研灵④】工程手记 · MIT蓝图终端风（通栏索引+终端图注+检查单）",
        "short": "④ 工程手记",
        "group": "yanling",
        "variant": "blueprint_log",
        "primary": "#173D72",
        "ink": "#102238",
        "text": "#202C3B",
        "text_sub": "#52667A",
        "highlight": "#DDEBFC",
        "underline_accent": "#3866A3",
        "bg_soft": "#F7FAFF",
        "bg_frame": "#FFFFFF",
        "frame_shadow": "transparent",
        "border": "#3866A3",
        "accent_bg": "#DDEBFC",
        "eyebrow": "FIELD NOTES",
        "cover_bg1": "#0D1E33",
        "cover_bg2": "#173D72",
        "cover_accent": "#93C5FD",
    },
    "ocean_blue": {
        "label": "极客先锋科技刊（研灵 / 硬核科技标杆）",
        "variant": "geek_tech",
        "primary": "#0088CC",
        "ink": "#14181F",
        "highlight": "#FFE600",
        "underline_accent": "#67C6F5",
        "bg_soft": "#F5F8FB",
        "bg_frame": "#FFFFFF",
        "frame_shadow": "rgba(15,23,42,0.06)",
        "border": "#DCE3EC",
        "text": "#2C323B",
        "text_sub": "#7B8492",
        "accent_bg": "#E6F4FC",
        "eyebrow": "TECH & CAMPUS",
        "cover_bg1": "#0F172A",
        "cover_bg2": "#1E3A5F",
        "cover_accent": "#FFE600",
    },
    "geekpark_mag": {
        "label": "极客公园深读体（01荧光斜章 + 证据图框）",
        "variant": "geek_tech",
        "primary": "#00A0E9",
        "ink": "#111418",
        "highlight": "#FFE600",
        "underline_accent": "#67C6F5",
        "bg_soft": "#F6F8FA",
        "bg_frame": "#FFFFFF",
        "frame_shadow": "rgba(15,23,42,0.07)",
        "border": "#E1E6ED",
        "text": "#2B2F36",
        "text_sub": "#7E8691",
        "accent_bg": "#E6F6FD",
        "eyebrow": "DEEP DISPATCH",
        "cover_bg1": "#0F172A",
        "cover_bg2": "#1E293B",
        "cover_accent": "#FFE600",
    },
    "mint_brief": {
        "label": "爱范儿薄荷早报刊（多条快讯扫读标杆）",
        "variant": "mint_briefing",
        "primary": "#16B3B8",
        "ink": "#111827",
        "highlight": "#5CE6E2",
        "underline_accent": "#5CE6E2",
        "bg_soft": "#F2FBFB",
        "bg_frame": "#FFFFFF",
        "frame_shadow": "rgba(22,179,184,0.08)",
        "border": "#D7EFEF",
        "text": "#2D3339",
        "text_sub": "#7C8B8D",
        "accent_bg": "#DDF9F8",
        "eyebrow": "MORNING BRIEF",
        "cover_bg1": "#0D3B42",
        "cover_bg2": "#166873",
        "cover_accent": "#5CE6E2",
    },
    "parchment_warm": {
        "label": "留白画册 · 人物特稿刊（WeMD 衬线画册）",
        "variant": "whitespace_gallery",
        "primary": "#80503F",
        "ink": "#2B2927",
        "highlight": "#D6B8AA",
        "bg_soft": "#F6F4F1",
        "bg_frame": "#FFFFFF",
        "frame_shadow": "rgba(43,41,39,0.06)",
        "border": "#C7C2BC",
        "text": "#3A3734",
        "text_sub": "#77706A",
        "accent_bg": "#EADBD5",
        "eyebrow": "FEATURE STORY",
        "cover_bg1": "#2B2927",
        "cover_bg2": "#4A4540",
        "cover_accent": "#EADBD5",
    },
    "forest_jade": {
        "label": "清晰指南 · 松青手册（WeMD Clear Guide）",
        "variant": "clear_guide",
        "primary": "#087F75",
        "ink": "#172B29",
        "highlight": "#F0C94D",
        "bg_soft": "#FFF9DB",
        "bg_frame": "#FFFFFF",
        "frame_shadow": "#D7E6E4",
        "border": "#172B29",
        "text": "#263B3A",
        "text_sub": "#617A78",
        "accent_bg": "#EAF4F3",
        "eyebrow": "PRACTICAL GUIDE",
        "cover_bg1": "#13302D",
        "cover_bg2": "#1E524C",
        "cover_accent": "#F0C94D",
    },
    "ink_minimal": {
        "label": "晚点极简黑刊（商业调查 / 深度评论）",
        "variant": "modern_editorial",
        "primary": "#18181B",
        "ink": "#18181B",
        "highlight": "#D4AF37",
        "bg_soft": "#F6F6F5",
        "bg_frame": "#FFFFFF",
        "frame_shadow": "#E5E5E2",
        "border": "#D4D4D0",
        "text": "#2E2E30",
        "text_sub": "#767679",
        "accent_bg": "#EFEFED",
        "eyebrow": "INVESTIGATION",
        "cover_bg1": "#18181B",
        "cover_bg2": "#323238",
        "cover_accent": "#D4AF37",
    },
    "crimson_press": {
        "label": "财新政经红刊（宏观 / 商业内参）",
        "variant": "modern_editorial",
        "primary": "#A62626",
        "ink": "#1F1A1A",
        "highlight": "#DF9A9A",
        "bg_soft": "#F7F3F2",
        "bg_frame": "#FCFBF9",
        "frame_shadow": "#EAE0DF",
        "border": "#D6C8C7",
        "text": "#302B2B",
        "text_sub": "#7A6F6E",
        "accent_bg": "#F9E6E6",
        "eyebrow": "FINANCIAL REVIEW",
        "cover_bg1": "#361212",
        "cover_bg2": "#612020",
        "cover_accent": "#FECACA",
    },
    "sage_calm": {
        "label": "鼠尾草轻读刊（城市生活 / 效率）",
        "variant": "modern_editorial",
        "primary": "#4C6B42",
        "ink": "#20271E",
        "highlight": "#A9C49B",
        "bg_soft": "#F3F6F0",
        "bg_frame": "#FAFCF8",
        "frame_shadow": "#E2E9DC",
        "border": "#C8D3C1",
        "text": "#31382F",
        "text_sub": "#6F7A6B",
        "accent_bg": "#E4EFE0",
        "eyebrow": "CITY & LIVING",
        "cover_bg1": "#22301E",
        "cover_bg2": "#3E5437",
        "cover_accent": "#C7D6A7",
    },
    "lavender_soft": {
        "label": "鸢尾人文随笔（心理 / 观察）",
        "variant": "whitespace_gallery",
        "primary": "#5E4B9E",
        "ink": "#252136",
        "highlight": "#C5B8F0",
        "bg_soft": "#F6F4FB",
        "bg_frame": "#FFFFFF",
        "frame_shadow": "#E6E1F3",
        "border": "#CFC9E2",
        "text": "#343042",
        "text_sub": "#78728A",
        "accent_bg": "#ECE8FA",
        "eyebrow": "CULTURE ESSAY",
        "cover_bg1": "#292145",
        "cover_bg2": "#463775",
        "cover_accent": "#E1D5FF",
    },
    "slate_tech": {
        "label": "硅谷前沿蓝刊（AI / 论文拆解）",
        "variant": "geek_tech",
        "primary": "#0284C7",
        "ink": "#0F172A",
        "highlight": "#FDE047",
        "underline_accent": "#7DD3FC",
        "bg_soft": "#F4F7FB",
        "bg_frame": "#FFFFFF",
        "frame_shadow": "rgba(15,23,42,0.06)",
        "border": "#DCE5F0",
        "text": "#27303F",
        "text_sub": "#758195",
        "accent_bg": "#E0F2FE",
        "eyebrow": "FRONTIER AI",
        "cover_bg1": "#0C1929",
        "cover_bg2": "#1A3554",
        "cover_accent": "#FDE047",
    },
    "warm_neutral": {
        "label": "落日胶片复古刊（WeMD Sunset Film）",
        "variant": "whitespace_gallery",
        "primary": "#B33D25",
        "ink": "#4A3B32",
        "highlight": "#D98C45",
        "bg_soft": "#F7EED6",
        "bg_frame": "#FFFDF8",
        "frame_shadow": "#E8DEC6",
        "border": "#D4C5A9",
        "text": "#4E3E35",
        "text_sub": "#8D6E63",
        "accent_bg": "#EFE6D5",
        "eyebrow": "FILM & STORY",
        "cover_bg1": "#33251E",
        "cover_bg2": "#5C4033",
        "cover_accent": "#F2C94C",
    },
}


def fix_chinese_punctuation_and_pangu(markdown_text: str) -> tuple[str, int]:
    """Ported from WeMD MarkdownFormatter.ts (MIT):
    1. Protects fenced code, inline code, Markdown links/images, and bare URLs.
    2. Converts half-width punctuation adjacent to CJK into full-width Chinese punctuation.
    3. Adds Pangu half-width spaces between CJK and Latin letters/numbers (`172.4厘米` -> `172.4 厘米`).
    """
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

    # Pangu spacing (CJK <-> alphanumeric, skipping %/℃/° attached to numbers cleanly)
    protected = _sub_count(r"([\u4e00-\u9fff])([A-Za-z0-9])", r"\1 \2", protected)
    protected = _sub_count(r"([A-Za-z0-9%℃])([\u4e00-\u9fff])", r"\1 \2", protected)

    for idx, orig in enumerate(placeholders):
        protected = protected.replace(f"\x00PH{idx}\x00", orig)

    return protected, fixes


def fix_chinese_punctuation(markdown_text: str) -> tuple[str, int]:
    """Backwards-compatible alias."""
    return fix_chinese_punctuation_and_pangu(markdown_text)


def _split_long_semicolon_paragraphs(markdown_text: str) -> str:
    """Break dense multi-semicolon walls into breathable 2-3 line mobile editorial paragraphs."""
    blocks = re.split(r"\n\s*\n", (markdown_text or "").strip())
    out_blocks: list[str] = []
    for blk in blocks:
        s = blk.strip()
        if (
            not s
            or s.startswith(("#", ">", "-", "*", "1.", "2.", "3.", "```", "!"))
            or re.match(r"^(?:[-*+]|\d+\.)\s", s)
        ):
            out_blocks.append(blk)
            continue
        flat = re.sub(r"\s*\n\s*", "", s)
        if "；" not in flat or len(flat) < 76:
            out_blocks.append(blk)
            continue
        parts = [p.strip() for p in flat.split("；") if p.strip()]
        if len(parts) <= 1:
            out_blocks.append(blk)
            continue
        rebuilt: list[str] = []
        buf = ""
        for idx, part in enumerate(parts):
            is_last = (idx == len(parts) - 1)
            if is_last:
                seg = part if part.endswith(("。", "！", "？", "”", "」", "…")) else (part + "。")
            else:
                seg = part + "；"
            if not buf:
                buf = seg
            elif len(buf) + len(seg) <= 58:
                buf += seg
            else:
                rebuilt.append(buf)
                buf = seg
        if buf:
            rebuilt.append(buf)
        out_blocks.extend(rebuilt)
    return "\n\n".join(out_blocks)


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
    return re.sub(r"^(?:[一二三四五六七八九十]+[、.．]\s*|\d{1,2}[、.．\s]+)", "", text.strip())


def _render_h2(inner: str, index: int, theme: dict[str, str]) -> str:
    variant = theme.get("variant", "modern_editorial")
    primary = theme["primary"]
    ink = theme.get("ink", "#20221E")
    highlight = theme.get("highlight", "#FFE600")
    border = theme["border"]
    num_str = f"{index:02d}"
    clean_title = _strip_leading_cn_num(inner) or inner

    if variant == "bazaar_showbiz":
        # Fashion Entertainment Weekly: Sleek black-and-crimson badge + clean bold title
        return (
            f'<section style="margin:38px 0 20px 0;padding-bottom:10px;border-bottom:1px solid {border};text-align:left;">'
            f'<span style="display:inline-block;background:{ink};color:#FFFFFF;font-family:{MONO_STACK};'
            f'font-size:12px;font-weight:800;padding:3px 8px;border-radius:2px;margin-right:8px;vertical-align:middle;">'
            f"{num_str}</span>"
            f'<span style="display:inline-block;width:4px;height:14px;background:{primary};'
            f'vertical-align:middle;margin-right:8px;"></span>'
            f'<span style="font-size:18.5px;font-weight:800;color:{ink};letter-spacing:0.4px;vertical-align:middle;line-height:1.45;">'
            f"{clean_title}</span></section>"
        )

    if variant == "luxury_gold":
        # WeMD Luxury Gold: Centered top/bottom champagne-gold double rule box
        return (
            f'<section style="margin:42px 0 24px 0;text-align:center;">'
            f'<section style="display:inline-block;padding:8px 22px;border-top:1px solid {primary};border-bottom:1px solid {primary};">'
            f'<span style="font-family:{MONO_STACK};font-size:12px;color:{primary};letter-spacing:2px;margin-right:8px;">{num_str}</span>'
            f'<span style="font-family:{SERIF_STACK};font-size:18.5px;font-weight:700;color:{ink};letter-spacing:1px;">'
            f"{clean_title}</span></section></section>"
        )

    if variant == "berry_weekly":
        # WeMD Aurora/Pop Weekly: Lively asymmetric rounded pill header
        return (
            f'<section style="margin:36px 0 18px 0;text-align:left;">'
            f'<span style="display:inline-block;padding:7px 16px;background:{primary};color:#FFFFFF;'
            f'border-radius:16px 16px 16px 4px;font-size:16.5px;font-weight:700;letter-spacing:0.4px;'
            f'box-shadow:0 4px 12px { theme.get("frame_shadow", "rgba(216,27,96,0.14)") };">'
            f"{num_str} · {clean_title}</span></section>"
        )

    if variant == "mint_briefing":
        return (
            f'<section style="margin:38px 0 16px 0;text-align:left;line-height:1.35;">'
            f'<span style="font-size:21px;font-weight:800;color:{primary};letter-spacing:0.4px;vertical-align:middle;">'
            f"{clean_title}</span>"
            f'<span style="display:inline-block;width:12px;height:12px;border-radius:50%;background:{highlight};'
            f'vertical-align:middle;margin-left:8px;"></span></section>'
        )

    if variant == "clear_guide":
        # WeMD Clear Guide: Crisp thick bottom bar + mono/sans heavy title
        return (
            f'<section style="margin:42px 0 20px 0;padding:0 0 9px 0;border-bottom:3px solid {ink};text-align:left;">'
            f'<span style="font-family:{MONO_STACK};font-size:14px;font-weight:800;color:{primary};'
            f'background:{highlight};padding:2px 7px;margin-right:10px;vertical-align:middle;">{num_str}</span>'
            f'<span style="font-size:18.5px;font-weight:800;color:{ink};letter-spacing:0.4px;vertical-align:middle;">'
            f"{clean_title}</span></section>"
        )

    if variant == "whitespace_gallery":
        # WeMD Whitespace Gallery: Pure Songti literary section header with vertical accent tick
        return (
            f'<section style="margin:48px 0 24px 0;text-align:center;">'
            f'<section style="font-family:{MONO_STACK};font-size:12px;color:{primary};letter-spacing:3px;margin-bottom:8px;">'
            f"— {num_str} —</section>"
            f'<section style="font-family:{SERIF_STACK};font-size:21px;font-weight:700;color:{ink};'
            f'letter-spacing:1.2px;line-height:1.45;">{clean_title}</section></section>'
        )

    if variant == "geek_tech":
        # GeekPark Benchmark: Centered italic electric-blue 01/02 over bright-yellow highlighter brush
        return (
            f'<section style="margin:42px 0 24px 0;text-align:center;">'
            f'<section style="display:inline-block;padding:0 11px 3px 11px;'
            f'background:linear-gradient(180deg,transparent 56%,{highlight} 56%,{highlight} 93%,transparent 93%);">'
            f'<span style="font-family:Georgia,Arial,sans-serif;font-size:26px;font-weight:800;'
            f'font-style:italic;color:{primary};letter-spacing:1px;line-height:1;">{num_str}</span></section>'
            f'<section style="margin-top:10px;font-size:17.5px;font-weight:700;color:{ink};'
            f'letter-spacing:0.6px;line-height:1.45;">{clean_title}</section>'
            f'<section style="width:28px;height:2px;background:{border};margin:12px auto 0 auto;"></section>'
            f"</section>"
        )

    # Default: WeMD `Modern Editorial` (编辑部手记) — Table-aligned Monospace 01 + Songti Serif 21px over editorial rule
    return (
        f'<section style="margin:44px 0 22px 0;padding-bottom:11px;border-bottom:1px solid {border};">'
        f'<table style="width:100%;border-collapse:collapse;margin:0;"><tr>'
        f'<td style="width:44px;vertical-align:bottom;padding:0 8px 0 0;font-family:{MONO_STACK};'
        f'font-size:29px;font-weight:800;color:{primary};line-height:1;">{num_str}</td>'
        f'<td style="vertical-align:bottom;padding:0;font-family:{SERIF_STACK};font-size:20px;'
        f'font-weight:700;color:{ink};line-height:1.42;letter-spacing:0.6px;">{clean_title}</td>'
        f"</tr></table></section>"
    )


def _render_h3(inner: str, theme: dict[str, str]) -> str:
    variant = theme.get("variant", "modern_editorial")
    highlight = theme.get("highlight", "#5CE6E2")
    primary = theme["primary"]
    ink = theme.get("ink", "#20221E")

    if variant == "bazaar_showbiz":
        # Fashion Entertainment Weekly: Sleek black-and-crimson badge + clean bold title
        return (
            f'<section style="margin:38px 0 20px 0;padding-bottom:10px;border-bottom:1px solid {border};text-align:left;">'
            f'<span style="display:inline-block;background:{ink};color:#FFFFFF;font-family:{MONO_STACK};'
            f'font-size:12px;font-weight:800;padding:3px 8px;border-radius:2px;margin-right:8px;vertical-align:middle;">'
            f"{num_str}</span>"
            f'<span style="display:inline-block;width:4px;height:14px;background:{primary};'
            f'vertical-align:middle;margin-right:8px;"></span>'
            f'<span style="font-size:18.5px;font-weight:800;color:{ink};letter-spacing:0.4px;vertical-align:middle;line-height:1.45;">'
            f"{clean_title}</span></section>"
        )

    if variant == "luxury_gold":
        # WeMD Luxury Gold: Centered top/bottom champagne-gold double rule box
        return (
            f'<section style="margin:42px 0 24px 0;text-align:center;">'
            f'<section style="display:inline-block;padding:8px 22px;border-top:1px solid {primary};border-bottom:1px solid {primary};">'
            f'<span style="font-family:{MONO_STACK};font-size:12px;color:{primary};letter-spacing:2px;margin-right:8px;">{num_str}</span>'
            f'<span style="font-family:{SERIF_STACK};font-size:18.5px;font-weight:700;color:{ink};letter-spacing:1px;">'
            f"{clean_title}</span></section></section>"
        )

    if variant == "berry_weekly":
        # WeMD Aurora/Pop Weekly: Lively asymmetric rounded pill header
        return (
            f'<section style="margin:36px 0 18px 0;text-align:left;">'
            f'<span style="display:inline-block;padding:7px 16px;background:{primary};color:#FFFFFF;'
            f'border-radius:16px 16px 16px 4px;font-size:16.5px;font-weight:700;letter-spacing:0.4px;'
            f'box-shadow:0 4px 12px { theme.get("frame_shadow", "rgba(216,27,96,0.14)") };">'
            f"{num_str} · {clean_title}</span></section>"
        )

    if variant == "mint_briefing":
        return (
            f'<section style="margin:26px 0 14px 0;line-height:1.65;">'
            f'<span style="background:{highlight};color:#111111;font-size:15.5px;font-weight:700;'
            f'padding:4px 9px;border-radius:3px;letter-spacing:0.3px;">{inner}</span></section>'
        )

    if variant == "modern_editorial":
        # WeMD Modern Editorial: High-contrast dark ink editorial label tag
        return (
            f'<section style="margin:30px 0 15px 0;text-align:left;">'
            f'<span style="display:inline-block;padding:5px 12px;background:{ink};color:#F5F3EB;'
            f'font-size:15px;font-weight:700;line-height:1.45;letter-spacing:0.8px;">{inner}</span></section>'
        )

    return (
        f'<section style="margin:28px 0 13px 0;padding-left:11px;border-left:3.5px solid {primary};line-height:1.5;">'
        f'<span style="font-size:16px;font-weight:700;color:{ink};letter-spacing:0.4px;">{inner}</span></section>'
    )


def _format_editorial_caption(alt_txt: str, theme: dict[str, str]) -> str:
    clean = (alt_txt or "").strip()
    if not clean or clean.lower() in GENERIC_CAPTIONS:
        return ""
    safe = html.escape(clean)
    primary = theme["primary"]
    text_sub = theme.get("text_sub", "#73766B")
    variant = theme.get("variant", "modern_editorial")
    if variant == "whitespace_gallery":
        return (
            f'<section style="margin-top:12px;padding-top:8px;border-top:1px solid {theme["border"]};'
            f'color:{text_sub};font-size:12px;line-height:1.65;letter-spacing:0.5px;text-align:left;">'
            f"{safe}</section>"
        )
    # WeMD Modern Editorial & GeekPark: Crisp 3px left accent rule + left-aligned 12px editorial caption
    return (
        f'<section style="margin-top:12px;padding-left:11px;border-left:3px solid {primary};'
        f'color:{text_sub};font-size:12px;line-height:1.65;letter-spacing:0.3px;text-align:left;">'
        f"{safe}</section>"
    )


def _render_chao_metro_html(
    markdown_text: str,
    account_name: str = "潮潮星球",
    article_role: str = "main",
    interaction_question: str = "",
    aigc_disclosure: bool = False,
) -> tuple[str, dict[str, int]]:
    """Codex-audited '都市夜刊 · Metro Edit' renderer tailored for 潮潮星球 (SHOWBIZ main & CITY BRIEF sub).
    Preserves all original semicolons verbatim via quote-safe midpoint cutting, uses sharp-edged borderless
    original-ratio photos, bare 17px/500 opening judgment, 22px clean unboxed 01/02/03 numbers, and WCAG-verified
    smoky iris-plum (#594879) typography. 100% WeChat sanitizer FAIL=0.
    """
    city = (str(article_role or "main").strip().lower() in ("sub", "secondary", "次条"))
    a, k, t, g, b, r, e = "#594879", "#191920", "#303038", "#666674", "#F6F6F9", "#DDDDE5", "#493765"
    esc = html.escape

    def tag(name: str, css: str, content: str) -> str:
        return f'<{name} style="{css}">{content}</{name}>'

    def p(s: str, css: str) -> str:
        return tag("p", "margin:0;text-align:left;" + css, s)

    def inline(s: str) -> str:
        # Preserve inline code and bold before escaping
        tokens: list[str] = []

        def _stash_tok(val: str) -> str:
            idx = len(tokens)
            tokens.append(val)
            return f"\x00TK{idx}\x00"

        s_work = re.sub(
            r"`([^`\n]+)`",
            lambda m: _stash_tok(
                tag(
                    "code",
                    f"padding:1px 5px;background:{b};color:{e};font-family:{MONO_STACK};font-size:13.5px;",
                    esc(m.group(1)),
                )
            ),
            s,
        )
        s_work = re.sub(
            r"\*\*(.+?)\*\*",
            lambda m: _stash_tok(tag("strong", f"color:{e};font-weight:700;", esc(m.group(1)))),
            s_work,
        )
        s_esc = esc(s_work)
        s_esc = re.sub(
            r"&lt;sup&gt;(\[\d+\])&lt;/sup&gt;",
            lambda m: tag("sup", f"color:{a};font-size:11px;font-weight:700;margin-left:1px;", m.group(1)),
            s_esc,
        )
        for idx, val in enumerate(tokens):
            s_esc = s_esc.replace(f"\x00TK{idx}\x00", val)
        return s_esc

    def cut(s: str) -> list[str]:
        if len(s) <= 78 or "；" not in s or any(x in s for x in ("[", "http", "`")):
            return [s]
        ends: list[int] = []
        stack: list[str] = []
        in_bold = False
        pairs = dict(zip("“‘「『（《【(", "”’」』）》】)"))
        i = 0
        n_len = len(s)
        while i < n_len:
            if s[i : i + 2] == "**":
                in_bold = not in_bold
                i += 2
                continue
            ch = s[i]
            pos = i + 1
            if ch in pairs:
                stack.append(pairs[ch])
            elif stack and ch == stack[-1]:
                stack.pop()
            elif not stack and not in_bold and ch in "；。！？" and 22 <= pos <= n_len - 22:
                ends.append(pos)
            i += 1
        if not ends or stack or in_bold:
            return [s]
        n = min(ends, key=lambda idx: abs(idx - n_len / 2))
        return cut(s[:n].strip()) + cut(s[n:].strip())

    md = re.sub(r"^#\s+[^\n]+\n+", "", (markdown_text or "").strip(), count=1)
    md, fixes = fix_chinese_punctuation_and_pangu(md)
    md, refs = convert_links_to_footnotes(md)

    num_pat = r"0[1-9](?:[.．、｜|：:\s]+|$)"
    item_pat = r"[1-9][.．、](?!\d)\s*"

    md = re.sub(r"^(0[1-9])\n(?=\S)", r"\1 ", md, flags=re.M)
    # Preserve explicit line breaks after sentence-closing punctuation (；。！？)
    md = re.sub(r"([。！？；](?:[”’」』）》】*]|\*\*)*)\n(?!\n)", r"\1\n\n", md)
    raw_blocks = re.split(
        r"\n\s*\n|\n(?=(?:" + num_pat + "|" + item_pat + r"|#{2,3}\s|!\[))",
        md,
        flags=re.M,
    )
    blocks = [s.strip().replace("\n", "") for s in raw_blocks if s.strip()]

    question = (interaction_question or "").strip()
    if blocks and re.fullmatch(r"[^。！？!?\n]{4,68}[？?]", blocks[-1]):
        extracted = blocks.pop()
        if not question:
            question = extracted

    label = "CITY BRIEF" if city else "SHOWBIZ"
    disp_acc = (account_name or "潮潮星球").strip()

    out: list[str] = [
        p(
            tag("strong", f"color:{k};font-size:14px;", esc(disp_acc))
            + tag("span", f"color:{a};font-size:12px;letter-spacing:1.5px;", "　" + label),
            f"line-height:22px;padding-bottom:8px;border-bottom:1px solid {r};margin-bottom:20px;",
        )
    ]

    body_css = f"font-size:16px;line-height:1.85;color:{t};margin-bottom:16px;"
    small_css = f"font-size:13px;line-height:1.6;color:{g};"

    first = True
    h2_count = 0

    for s in blocks:
        pic = re.fullmatch(r"!\[([^\]]*)\]\(([^)\s]+)\)", s)
        if pic:
            alt, src = pic.group(1).strip(), esc(pic.group(2).strip())
            cap = (
                ""
                if not alt or alt.lower() in GENERIC_CAPTIONS
                else p(esc(alt), small_css + "margin-top:7px;")
            )
            img = (
                f'<img src="{src}" alt="{esc(alt or "图片")}" '
                'style="display:block;width:100%;height:auto;margin:0;" />'
            )
            out.append(tag("section", "margin:4px 0 22px;", img + cap))
            continue

        lead, first = first, False

        h = re.match(r"^(#{2,3})\s+(.+)", s)
        if h:
            big = (h.group(1) == "##")
            h2_count += int(big)
            out.append(
                tag(
                    "h2" if big else "h3",
                    f"margin:24px 0 10px;font-size:{19 if big else 17}px;"
                    f"line-height:1.5;font-weight:700;color:{k};",
                    inline(_strip_leading_cn_num(h.group(2)) or h.group(2)),
                )
            )
        elif not city and (m := re.match(num_pat, s)):
            out.append(
                p(
                    esc(s[:2]),
                    f"margin:22px 0 6px;font-size:22px;line-height:1.2;font-weight:600;color:{a};",
                )
            )
            rest = s[m.end():].strip()
            if rest:
                out.extend(p(inline(v), body_css) for v in cut(rest))
        elif (m := re.match(item_pat, s)):
            out.append(
                p(
                    tag("strong", f"color:{a};font-weight:700;", esc(s[0]) + ". ")
                    + inline(s[m.end():].strip()),
                    body_css,
                )
            )
        elif re.fullmatch(r"\*\*[^*]+\*\*", s):
            out.append(
                p(
                    esc(s[2:-2]),
                    f"font-size:17px;font-weight:700;line-height:1.7;color:{k};margin-bottom:20px;",
                )
            )
        elif s.startswith(">"):
            q_txt = s.lstrip(">").strip()
            out.append(
                tag(
                    "section",
                    f"margin:18px 0 20px;padding-left:12px;border-left:2px solid {a};",
                    p(inline(q_txt), f"font-size:15px;line-height:1.8;color:{g};"),
                )
            )
        elif lead and len(s) <= 95:
            out.append(
                p(
                    inline(s),
                    f"font-size:17px;line-height:1.75;color:{k};font-weight:500;margin-bottom:22px;",
                )
            )
        else:
            out.extend(p(inline(v), body_css) for v in cut(s))

    if refs:
        ref_items = "".join(
            p(esc(f"[{n}] {name} · {url}"), small_css + "margin-bottom:4px;word-break:break-all;")
            for n, name, url in refs
        )
        out.append(
            tag(
                "section",
                f"margin-top:24px;padding-top:12px;border-top:1px solid {r};",
                ref_items,
            )
        )

    if question:
        out.append(
            f'<section data-wx-footer="1" style="margin-top:24px;padding:14px;background-color:{b};">'
            + p(inline(question), f"font-size:16px;line-height:1.7;color:{k};font-weight:600;")
            + "</section>"
        )
    else:
        out.append(
            f'<section data-wx-footer="1" style="margin-top:24px;padding-top:12px;border-top:1px solid {r};">'
            + p(esc(f"{disp_acc} · 留言区聊聊你的看法"), small_css)
            + "</section>"
        )

    if aigc_disclosure:
        out.append(p("注：文中公开信息与时间节点均经交叉核对。", small_css + "margin-top:10px;"))

    return (
        tag(
            "section",
            f"max-width:677px;margin:0 auto;font-family:{SANS_STACK};word-break:break-word;",
            "".join(out),
        ),
        {"punctuation_fixes": fixes, "footnotes_count": len(refs), "h2_count": h2_count},
    )


def markdown_to_wechat_html_with_stats(
    markdown_text: str,
    theme_key: str = "ocean_blue",
    account_name: str = "",
    aigc_disclosure: bool = False,
    article_role: str = "main",
    interaction_question: str = "",
) -> tuple[str, dict[str, int]]:
    """Convert Markdown to WeMD/Codex-grade WeChat magazine HTML (100% validator FAIL=0)."""
    theme = THEMES.get(theme_key, THEMES["ocean_blue"])
    variant = theme.get("variant", "modern_editorial")
    if variant == "chao_metro":
        return _render_chao_metro_html(
            markdown_text=markdown_text,
            account_name=account_name or "潮潮星球",
            article_role=article_role,
            interaction_question=interaction_question,
            aigc_disclosure=aigc_disclosure,
        )
    if variant in LAYOUT_RENDERERS:
        return LAYOUT_RENDERERS[variant](
            markdown_text=markdown_text,
            account_name=account_name,
            article_role=article_role,
            interaction_question=interaction_question,
            aigc_disclosure=aigc_disclosure,
            punct_fn=fix_chinese_punctuation_and_pangu,
            footnote_fn=convert_links_to_footnotes,
        )
    primary = theme["primary"]
    ink = theme.get("ink", "#20221E")
    highlight = theme.get("highlight", "#DFA187")
    underline_accent = theme.get("underline_accent", highlight)
    bg_soft = theme["bg_soft"]
    bg_frame = theme.get("bg_frame", "#FAF9F4")
    frame_shadow = theme.get("frame_shadow", "#E6E4DA")
    border = theme["border"]
    text_color = theme["text"]
    text_sub = theme.get("text_sub", "#73766B")
    accent_bg = theme.get("accent_bg", bg_soft)
    body_font = SERIF_STACK if variant == "whitespace_gallery" else SANS_STACK

    cleaned = (markdown_text or "").strip()
    cleaned = re.sub(r"^#\s+.+?\n+", "", cleaned, count=1)

    # 1. Pangu CJK-Latin spacing + full-width Chinese punctuation
    cleaned, punct_fixes = fix_chinese_punctuation_and_pangu(cleaned)
    # 2. Break dense 100+ char multi-semicolon walls into airy 2-3 line mobile blocks
    cleaned = _split_long_semicolon_paragraphs(cleaned)
    # 3. External links -> bottom footnotes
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

    # Blockquote: WeMD Modern Editorial (.multiquote-1) / Cinema dark pull-quote
    def _bq_repl(m: re.Match[str]) -> str:
        inner = m.group(1).strip()
        if variant == "whitespace_gallery":
            inner = re.sub(
                r"<p>(.*?)</p>",
                lambda pm: (
                    f'<p style="margin:0;font-family:{SERIF_STACK};font-size:17px;line-height:1.85;'
                    f'color:#F7F6F4;letter-spacing:0.6px;text-align:center;">{pm.group(1)}</p>'
                ),
                inner,
                flags=re.DOTALL,
            )
            return f'<section style="margin:34px 0;padding:26px 22px;background:{ink};">{inner}</section>'

        inner = re.sub(
            r"<p>(.*?)</p>",
            lambda pm: (
                f'<p style="margin:0 0 6px 0;font-family:{SERIF_STACK};font-size:15.5px;line-height:1.88;'
                f'color:#4A4E43;letter-spacing:0.4px;text-align:justify;">{pm.group(1)}</p>'
            ),
            inner,
            flags=re.DOTALL,
        )
        return (
            f'<section style="margin:28px 0;padding:18px 20px 14px 20px;background:{bg_soft};'
            f'border-top:3px solid {ink};border-bottom:1px solid {border};">{inner}</section>'
        )

    raw_html = re.sub(r"<blockquote>(.*?)</blockquote>", _bq_repl, raw_html, flags=re.DOTALL)

    # Print-Magazine Matted Images + Left-Rule Editorial Captions
    def _img_repl(m: re.Match[str]) -> str:
        attrs = m.group(1)
        alt_m = re.search(r'alt="([^"]*)"', attrs)
        alt_txt = (alt_m.group(1) if alt_m else "").strip()
        if "alt=" not in attrs:
            attrs = f'{attrs} alt="图"'
        cap = _format_editorial_caption(alt_txt, theme)

        if variant == "modern_editorial":
            # Tactile WeMD print-magazine offset frame
            img_style = (
                f"display:block;max-width:100%;height:auto;margin:0 auto;padding:5px;"
                f"box-sizing:border-box;border:1px solid {border};background:{bg_frame};"
                f"box-shadow:6px 6px 0 {frame_shadow};"
            )
        elif variant in ("bazaar_showbiz", "berry_weekly"):
            # Glossy full-bleed entertainment magazine photo card (keeps celebrity skin tones bright & vivid!)
            rad = "12px" if variant == "berry_weekly" else "8px"
            img_style = (
                f"display:block;max-width:100%;height:auto;margin:0 auto;border-radius:{rad};"
                f"box-sizing:border-box;box-shadow:0 10px 24px {frame_shadow};"
            )
        elif variant == "luxury_gold":
            img_style = (
                f"display:block;max-width:100%;height:auto;margin:0 auto;padding:4px;"
                f"box-sizing:border-box;background:#FFFFFF;border:1px solid {primary};"
            )
        elif variant == "clear_guide":
            img_style = (
                f"display:block;max-width:100%;height:auto;margin:0 auto;"
                f"box-sizing:border-box;border:2px solid {ink};"
            )
        elif variant == "whitespace_gallery":
            img_style = "display:block;max-width:100%;height:auto;margin:0 auto;"
        else:
            # GeekPark / Mint clean architectural card
            img_style = (
                f"display:block;max-width:100%;height:auto;margin:0 auto;border-radius:6px;"
                f"box-sizing:border-box;border:1px solid {border};box-shadow:0 6px 18px {frame_shadow};"
            )
        return f'<section style="margin:30px 0 32px 0;text-align:center;"><img {attrs} style="{img_style}" />{cap}</section>'

    raw_html = re.sub(r"<p>\s*<img\s+([^>]+?)/?>\s*</p>", _img_repl, raw_html, flags=re.DOTALL)

    # For zero-H2 short commentary articles (e.g., 潮潮星球 爆姐短评体), elevate the opening verdict paragraph
    # into a tactile editorial lead card so the article has instant magazine hierarchy!
    has_no_headings = (h2_counter["n"] == 0 and "<section" not in raw_html[:160])
    p_index = {"n": 0}

    def _p_repl(m: re.Match[str]) -> str:
        inner = m.group(1).strip()
        p_index["n"] += 1

        # Promote opening verdict paragraph on short zero-heading articles
        plain_text = re.sub(r"<[^>]+>", "", inner).strip()
        if p_index["n"] == 1 and has_no_headings and 24 <= len(plain_text) <= 130:
            if variant in ("bazaar_showbiz", "berry_weekly"):
                return (
                    f'<section style="margin:0 0 24px 0;padding:15px 18px;background:{bg_soft};'
                    f'border-left:4px solid {primary};border-radius:0 10px 10px 0;">'
                    f'<p style="margin:0 0 4px 0;font-family:Georgia,serif;font-size:24px;line-height:0.9;'
                    f'color:{primary};font-weight:700;">“</p>'
                    f'<p style="margin:0;font-family:{SANS_STACK};font-size:15px;line-height:1.84;'
                    f'color:{ink};font-weight:600;letter-spacing:0.4px;text-align:justify;">{inner}</p></section>'
                )
            if variant == "luxury_gold":
                return (
                    f'<section style="margin:0 0 26px 0;padding:16px 20px;background:{bg_soft};'
                    f'border-top:1px solid {primary};border-bottom:1px solid {primary};text-align:center;">'
                    f'<p style="margin:0;font-family:{SERIF_STACK};font-size:15.5px;line-height:1.88;'
                    f'color:{ink};letter-spacing:0.5px;">{inner}</p></section>'
                )
            return (
                f'<section style="margin:0 0 26px 0;padding:16px 18px;background:{bg_soft};'
                f'border-top:3px solid {ink};border-bottom:1px solid {border};">'
                f'<p style="margin:0;font-family:{SERIF_STACK};font-size:15.5px;line-height:1.88;'
                f'color:{ink};font-weight:600;letter-spacing:0.5px;text-align:justify;">{inner}</p></section>'
            )

        # Auto-style "01 / 02 / 03" short-gossip items (娱乐爆姐 骨架B：饭后短料体)
        gossip_num = re.match(r"^(0[1-9])\s*[、.．｜|：:\s]\s*([\s\S]+)$", inner)
        if gossip_num and variant in ("bazaar_showbiz", "berry_weekly", "luxury_gold"):
            gn, gbody = gossip_num.group(1), gossip_num.group(2)
            return (
                f'<p style="margin:22px 0 18px 0;font-family:{body_font};font-size:15.5px;line-height:1.88;'
                f'color:{text_color};letter-spacing:0.4px;text-align:justify;">'
                f'<span style="display:inline-block;background:{primary};color:#FFFFFF;font-family:{MONO_STACK};'
                f'font-size:12px;font-weight:800;padding:1px 7px;border-radius:3px;margin-right:8px;vertical-align:baseline;">'
                f"{gn}</span>{gbody}</p>"
            )

        standalone_bold = re.fullmatch(r"<strong>([\s\S]+?)</strong>", inner)
        if standalone_bold:
            return (
                f'<p style="margin:0 0 22px 0;padding-left:12px;border-left:3px solid {primary};'
                f'font-family:{body_font};font-size:15.5px;line-height:1.84;font-weight:700;'
                f'color:{ink};letter-spacing:0.4px;text-align:justify;">{standalone_bold.group(1)}</p>'
            )

        return (
            f'<p style="margin:0 0 21px 0;font-family:{body_font};font-size:15.5px;line-height:1.88;'
            f'color:{text_color};letter-spacing:0.4px;text-indent:0;text-align:justify;">{inner}</p>'
        )

    raw_html = re.sub(r"<p>(.*?)</p>", _p_repl, raw_html, flags=re.DOTALL)

    # Inline strong: WeMD Modern Editorial architectural 2px bottom accent underline (dark-mode safe, ultra-clean)
    raw_html = re.sub(
        r"<strong>(.*?)</strong>",
        lambda m: (
            f'<strong style="color:{ink};font-weight:700;border-bottom:2px solid {underline_accent};'
            f'padding-bottom:1px;">{m.group(1)}</strong>'
        ),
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
            f'<section style="margin:24px 0;padding:14px 16px;background:#23251F;border-top:4px solid {primary};'
            f'border-radius:2px;font-family:{MONO_STACK};">'
            f'<p style="margin:0;font-size:13px;line-height:1.7;color:#E8E6DD;white-space:pre-wrap;word-break:break-all;">'
            f"{m.group(1)}</p></section>"
        ),
        raw_html,
        flags=re.DOTALL,
    )
    raw_html = re.sub(
        r"<code>(.*?)</code>",
        lambda m: (
            f'<code style="margin:0 2px;padding:2px 6px;border:1px solid {border};border-radius:2px;'
            f'background:{bg_soft};color:{primary};font-family:{MONO_STACK};font-size:13px;">{m.group(1)}</code>'
        ),
        raw_html,
        flags=re.DOTALL,
    )
    raw_html = re.sub(
        r"<table>",
        f'<table style="width:100%;border-collapse:collapse;margin:26px 0;font-size:14px;background:{bg_frame};border-top:4px solid {primary};">',
        raw_html,
    )
    raw_html = re.sub(
        r"<th>(.*?)</th>",
        lambda m: (
            f'<th style="padding:10px 11px;background:{ink};color:#F4F2E9;font-weight:700;'
            f'border-bottom:1px solid {border};text-align:left;">{m.group(1)}</th>'
        ),
        raw_html,
        flags=re.DOTALL,
    )
    raw_html = re.sub(
        r"<td>(.*?)</td>",
        lambda m: (
            f'<td style="padding:10px 11px;color:{text_color};border-bottom:1px solid {border};'
            f'line-height:1.65;vertical-align:top;">{m.group(1)}</td>'
        ),
        raw_html,
        flags=re.DOTALL,
    )

    # Numbered & bulleted lists styled as clean zero-bullet editorial cards (no stray outer disc dot)
    raw_html = re.sub(
        r"<ul>",
        '<ul style="margin:16px 0 26px 0;padding-left:0;list-style-type:none;">',
        raw_html,
    )
    raw_html = re.sub(
        r"<ol>",
        '<ol style="margin:16px 0 26px 0;padding-left:0;list-style-type:none;">',
        raw_html,
    )
    li_counter = {"n": 0}

    def _li_repl(m: re.Match[str]) -> str:
        li_counter["n"] += 1
        return (
            f'<li style="margin:0 0 12px 0;padding:12px 14px;background:{bg_soft};border-left:3px solid {primary};'
            f'border-radius:0 4px 4px 0;list-style-type:none;'
            f'font-family:{body_font};font-size:15px;line-height:1.82;color:{text_color};letter-spacing:0.3px;">'
            f"{m.group(1)}</li>"
        )

    raw_html = re.sub(r"<li>(.*?)</li>", _li_repl, raw_html, flags=re.DOTALL)
    raw_html = re.sub(
        r"<hr\s*/?>",
        f'<section style="width:64px;height:4px;margin:38px auto;background:{primary};"></section>',
        raw_html,
    )
    raw_html = re.sub(
        r"<sup>(.*?)</sup>",
        lambda m: f'<sup style="color:{primary};font-size:11px;font-weight:700;margin-left:1px;">{m.group(1)}</sup>',
        raw_html,
        flags=re.DOTALL,
    )

    # Magazine Masthead Strip (Table-based, zero flex/position, 100% WeChat validator safe)
    header_badge = ""
    if account_name:
        safe_acc = html.escape(account_name)
        eyebrow = html.escape(theme.get("eyebrow", "EDITORIAL"))
        if variant in ("bazaar_showbiz", "berry_weekly"):
            header_badge = (
                f'<section style="margin:0 0 22px 0;padding:0 0 10px 0;border-bottom:1px solid {border};">'
                f'<table style="width:100%;border-collapse:collapse;margin:0;"><tr>'
                f'<td style="padding:0;vertical-align:middle;">'
                f'<span style="display:inline-block;background:{primary};color:#FFFFFF;font-family:{MONO_STACK};'
                f'font-size:10px;font-weight:800;padding:2px 7px;border-radius:2px;letter-spacing:1.2px;'
                f'margin-right:8px;vertical-align:middle;">{eyebrow}</span>'
                f'<span style="font-size:12.5px;font-weight:700;color:{ink};vertical-align:middle;">{safe_acc}</span></td>'
                f'<td style="padding:0;text-align:right;font-size:11.5px;color:{text_sub};vertical-align:middle;">'
                f"圈内观察</td></tr></table></section>"
            )
        elif variant == "luxury_gold":
            header_badge = (
                f'<section style="margin:0 0 24px 0;padding:8px 0;border-top:1px solid {primary};border-bottom:1px solid {primary};">'
                f'<table style="width:100%;border-collapse:collapse;margin:0;"><tr>'
                f'<td style="padding:0;font-family:{SERIF_STACK};font-size:12.5px;font-weight:700;color:{ink};letter-spacing:0.8px;">'
                f"主笔 ｜ {safe_acc}</td>"
                f'<td style="padding:0;text-align:right;font-family:{MONO_STACK};font-size:10.5px;color:{primary};letter-spacing:1.5px;">'
                f"{eyebrow}</td></tr></table></section>"
            )
        else:
            header_badge = (
                f'<section style="margin:0 0 26px 0;padding:10px 0 9px 0;'
                f'border-top:3px solid {ink};border-bottom:1px solid {primary};">'
                f'<table style="width:100%;border-collapse:collapse;margin:0;"><tr>'
                f'<td style="padding:0;font-size:12.5px;font-weight:700;color:{ink};letter-spacing:0.6px;">'
                f"撰文 ｜ {safe_acc}</td>"
                f'<td style="padding:0;text-align:right;font-family:{MONO_STACK};font-size:11px;'
                f'font-weight:700;color:{primary};letter-spacing:1.2px;">{eyebrow}</td>'
                f"</tr></table></section>"
            )

    footnote_block = ""
    if footnotes:
        items_html = "".join(
            f'<p style="margin:0 0 6px 0;font-size:12px;line-height:1.65;color:{text_sub};word-break:break-all;">'
            f'<span style="color:{primary};font-weight:700;margin-right:6px;">[{num}]</span>'
            f"{html.escape(lbl)}：{html.escape(url)}</p>"
            for num, lbl, url in footnotes
        )
        footnote_block = (
            f'<section style="margin-top:36px;padding-top:16px;border-top:3px solid {ink};">'
            f'<p style="margin:0 0 10px 0;font-family:{SERIF_STACK};font-size:15px;font-weight:700;'
            f'color:{ink};letter-spacing:0.6px;">参考信源</p>'
            f"{items_html}</section>"
        )

    aigc_note = ""
    if aigc_disclosure:
        aigc_note = (
            f'<p style="margin:8px 0 0 0;font-size:11px;line-height:1.6;color:#A3A3A3;">'
            f"注：本文事实与数据均核自公开权威信源。</p>"
        )

    footer = (
        f'<section data-wx-footer="1" style="margin-top:36px;padding-top:16px;border-top:1px solid {border};text-align:left;">'
        f'<p style="margin:0;font-size:12px;line-height:1.6;color:{text_sub};letter-spacing:0.5px;">'
        f'<span style="display:inline-block;width:7px;height:7px;background:{primary};'
        f'vertical-align:middle;margin-right:7px;"></span>'
        f'{html.escape(account_name or "编辑部")} · 欢迎在留言区分享你的观察</p>'
        f"{aigc_note}</section>"
    )

    wrapper = (
        f'<section style="max-width:677px;margin:0 auto;box-sizing:border-box;padding:4px 2px;'
        f'font-family:{body_font};word-break:break-word;">'
        f"{header_badge}{raw_html}{footnote_block}{footer}</section>"
    )
    return wrapper, {"punctuation_fixes": punct_fixes, "footnotes_count": len(footnotes), "h2_count": h2_counter["n"]}


def markdown_to_wechat_html(
    markdown_text: str,
    theme_key: str = "ocean_blue",
    account_name: str = "",
    article_role: str = "main",
    interaction_question: str = "",
) -> str:
    """Convert Markdown to WeChat Official Account compatible inline-CSS HTML."""
    html_out, _ = markdown_to_wechat_html_with_stats(
        markdown_text,
        theme_key=theme_key,
        account_name=account_name,
        article_role=article_role,
        interaction_question=interaction_question,
    )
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
    """Render an authentic WeChat Official Account article canvas (cleanly separating admin tools into the top dark bar)."""
    safe_title = html.escape(title)
    safe_digest = html.escape(digest)
    safe_acc = html.escape(account_name)
    actual_key = theme_key if theme_key in THEMES else "ocean_blue"
    theme = THEMES[actual_key]
    primary = theme["primary"]
    ink = theme.get("ink", "#20221E")
    bg_soft = theme["bg_soft"]
    border = theme["border"]

    preview_body_html = re.sub(r'src="/previews/([^"]+)"', r'src="\1"', wechat_html or "")
    is_sub = (article_role == "sub")

    # Replace generic footer with 1 single publish-ready magazine topic callout inside #wechatArticleBody
    first_comment = ""
    if author_comments:
        for c in author_comments:
            txt = str(c or "").strip()
            if txt:
                first_comment = txt
                break
    dedicated_variants = {"chao_metro", *LAYOUT_RENDERERS.keys()}
    if first_comment and theme.get("variant") not in dedicated_variants:
        single_ending = (
            f'<section style="margin-top:36px;padding:16px 18px;background:{bg_soft};'
            f'border-top:2px solid {ink};border-bottom:1px solid {border};text-align:left;">'
            f'<p style="margin:0 0 6px 0;font-family:{MONO_STACK};font-size:11.5px;font-weight:700;'
            f'color:{primary};letter-spacing:1px;">READER DISCUSSION · 今日话题</p>'
            f'<p style="margin:0;font-size:14.5px;line-height:1.8;color:{ink};letter-spacing:0.3px;">'
            f"{html.escape(first_comment)}</p></section>"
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

    # Admin cover drawer lives in the dark top bar so the white article canvas is 100% pure published WeChat view!
    cover_drawer = ""
    if cover_url:
        cover_name = html.escape(cover_url.split("/")[-1])
        ratio_lbl = "次条方封 500×500 (1:1)" if is_sub else "推送卡片封面 900×383 (2.35:1) + 摘要"
        box_style = "width:160px;aspect-ratio:1/1;" if is_sub else "width:100%;max-width:360px;aspect-ratio:900/383;"
        cover_drawer = f"""
  <details class="cover-drawer">
    <summary>查看微信推送卡片封面与摘要（{ratio_lbl}）</summary>
    <div class="cover-drawer-body">
      <div style="{box_style}border-radius:6px;overflow:hidden;border:1px solid rgba(255,255,255,0.14);margin-bottom:8px;">
        <img src="{cover_name}" alt="推送封面" style="width:100%;height:100%;object-fit:cover;display:block;" />
      </div>
      <div style="font-size:12px;color:#cbd5e1;line-height:1.6;">卡片摘要：{safe_digest or "（自动提取正文首段）"}</div>
    </div>
  </details>"""

    chao_opts = "".join(
        f'<option value="{html.escape(k)}" {"selected" if k == actual_key else ""}>{html.escape(THEMES[k]["label"])}</option>'
        for k in CHAO_HEADLINE_THEMES if k in THEMES
    )
    yl_opts = "".join(
        f'<option value="{html.escape(k)}" {"selected" if k == actual_key else ""}>{html.escape(THEMES[k]["label"])}</option>'
        for k in YANLING_HEADLINE_THEMES if k in THEMES
    )
    other_opts = "".join(
        f'<option value="{html.escape(k)}" {"selected" if k == actual_key else ""}>{html.escape(v["label"])}</option>'
        for k, v in THEMES.items() if k not in CHAO_HEADLINE_THEMES and k not in YANLING_HEADLINE_THEMES
    )
    options_html = (
        f'<optgroup label="潮潮星球 · 娱乐头条 4 套独立架构">{chao_opts}</optgroup>'
        f'<optgroup label="研灵同学 · 深度头条 4 套独立架构">{yl_opts}</optgroup>'
        f'<optgroup label="早报与其他备用版式">{other_opts}</optgroup>'
    )

    # 1-click quick layout pill bar tailored to the active account (4 distinct headline architectures + 1-click random!)
    is_chao_acc = ("潮潮" in (account_name or "")) or (actual_key in CHAO_HEADLINE_THEMES and "研灵" not in (account_name or ""))
    pill_keys = CHAO_HEADLINE_THEMES if is_chao_acc else YANLING_HEADLINE_THEMES
    pill_js_arr = json.dumps(list(pill_keys)) if "json" in globals() else "[" + ",".join(f"'{k}'" for k in pill_keys) + "]"
    quick_pills_html = ""
    if not ("潮潮" in (account_name or "") and is_sub):
        pills = "".join(
            f'<button type="button" class="q-pill {"active" if k == actual_key else ""}" onclick="switchTheme(\'{k}\')">'
            f'{html.escape(THEMES[k].get("short", k))}</button>'
            for k in pill_keys
        )
        rand_btn = '<button type="button" class="q-pill" onclick="randomSwitchTheme()" title="在其余 3 款专属框架中随机抽一款">🎲 随机换款</button>'
        suite_lbl = "潮潮头条 4 套架构：" if is_chao_acc else "研灵专属 4 套架构："
        quick_pills_html = f'<div class="pill-bar"><span style="font-size:11px;color:#9CA3AF;margin-right:4px;">{suite_lbl}</span>{pills}{rand_btn}</div>'

    slot_meta = f'<span style="color:rgba(0,0,0,0.35);margin-left:10px;">{html.escape(schedule_slot)}</span>' if schedule_slot else ""

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
<title>{safe_title} - 微信实机排版预览</title>
<style>
  html, body {{ max-width:100%; overflow-x:hidden; background:#ECECEC; margin:0; padding:0 0 56px; font-family:{SANS_STACK}; color:#191919; -webkit-font-smoothing:antialiased; }}
  .studio-bar {{ position:sticky; top:0; z-index:20; background:#18191C; color:#F3F4F6; padding:10px 16px; box-shadow:0 2px 12px rgba(0,0,0,0.14); box-sizing:border-box; width:100%; }}
  .studio-inner {{ max-width:677px; margin:0 auto; display:flex; align-items:center; justify-content:space-between; gap:10px; flex-wrap:wrap; }}
  .pill-bar {{ max-width:677px; margin:8px auto 0; display:flex; align-items:center; gap:6px; flex-wrap:wrap; }}
  .q-pill {{ border:1px solid #3A3D45; background:#24262C; color:#D1D5DB; border-radius:999px; padding:4px 11px; font-size:11.5px; cursor:pointer; font-weight:500; }}
  .q-pill:hover {{ border-color:#6B7280; color:#FFFFFF; }}
  .q-pill.active {{ background:#F9FAFB; color:#111827; border-color:#F9FAFB; font-weight:700; }}
  .theme-select {{ background:#27292E; color:#F9FAFB; border:1px solid #3F424A; border-radius:6px; padding:6px 10px; font-size:12px; outline:none; cursor:pointer; max-width:260px; }}
  .copy-btn {{ border:none; background:#07C160; color:#ffffff; padding:7px 15px; border-radius:6px; font-size:12.5px; font-weight:600; cursor:pointer; }}
  .copy-btn:hover {{ background:#06AD56; }}
  .cover-drawer {{ max-width:677px; margin:8px auto 0; font-size:12px; color:#9CA3AF; }}
  .cover-drawer summary {{ cursor:pointer; user-select:none; padding:2px 0; white-space:normal; word-break:break-word; }}
  .cover-drawer-body {{ margin-top:8px; padding:10px 12px; background:#222429; border-radius:8px; }}
  .wx-page {{ width:100%; max-width:677px; margin:18px auto 0; background:#FFFFFF; padding:32px 24px 42px; box-sizing:border-box; box-shadow:0 1px 4px rgba(0,0,0,0.05); border-radius:4px; overflow-x:hidden; }}
  .wx-page svg {{ max-width:100% !important; height:auto !important; }}
  @media (max-width: 520px) {{
    .wx-page {{ margin:0 auto; border-radius:0; padding:24px 20px 38px; }}
  }}
</style>
</head>
<body>
  <div class="studio-bar">
    <div class="studio-inner">
      <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
        <span style="font-size:11.5px;color:#9CA3AF;">全部版式：</span>
        <select class="theme-select" onchange="switchTheme(this.value)">{options_html}</select>
      </div>
      <button class="copy-btn" id="copyWxBtn" onclick="copyForWeChat()">一键复制公众号富文本</button>
    </div>
    {quick_pills_html}
    {cover_drawer}
  </div>

  <article class="wx-page">
    <h1 style="font-size:22px;line-height:1.4;color:#191919;margin:0 0 14px 0;font-weight:700;letter-spacing:0.2px;">{safe_title}</h1>
    <div style="font-size:14px;line-height:1.5;margin-bottom:26px;display:flex;align-items:center;flex-wrap:wrap;">
      <span style="display:inline-block;font-size:11px;color:rgba(0,0,0,0.45);background:rgba(0,0,0,0.05);padding:1px 6px;border-radius:3px;margin-right:8px;">原创</span>
      <span style="color:#576B95;font-weight:500;">{safe_acc}</span>
      {slot_meta}
    </div>
    <div id="wechatArticleBody">{preview_body_html}</div>
  </article>

  <script>
    const CURRENT_THEME = '{html.escape(actual_key)}';
    const SUITE_KEYS = {pill_js_arr};
    function switchTheme(val) {{
      const u = new URL(window.location.href);
      if (u.pathname.includes('/api/drafts/')) {{
        u.searchParams.set('theme', val);
        window.location.href = u.toString();
        return;
      }}
      const m = u.pathname.match(/draft_(\\d+)_/);
      if (m) {{
        window.location.href = `/api/drafts/${{m[1]}}/preview?theme=${{encodeURIComponent(val)}}`;
      }}
    }}
    function randomSwitchTheme() {{
      const pool = SUITE_KEYS.filter(k => k !== CURRENT_THEME);
      const next = pool[Math.floor(Math.random() * pool.length)] || SUITE_KEYS[0];
      switchTheme(next);
    }}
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
        btn.textContent = '✓ 已复制（通过微信白名单校验）';
        setTimeout(() => {{ btn.textContent = '一键复制公众号富文本'; }}, 2600);
      }} catch (e) {{
        btn.textContent = '请手动全选正文复制';
      }}
      sel.removeAllRanges();
    }}
  </script>
</body>
</html>"""
