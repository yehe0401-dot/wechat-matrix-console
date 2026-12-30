"""Six Structurally Distinct WeChat Headline Layout Engines (v5.0 — Multi-Architecture Edition).

Co-architected with Codex (gpt-6.3-astra) + top editorial media benchmarks so that even in 100%
grayscale with theme names hidden, every single layout has a distinct spatial & DOM architecture
(never a mere color swap), while passing WeChat's 4-stage HTML sanitizer with FAIL=0.

Chaochao Planet (潮潮星球 · Entertainment Headlines — alongside existing `metro_edit`):
  1. `film_archive` (暗房影志): Darkroom contact-sheet hero (lifts Photo #1 into dark hero card in an
     asymmetric-bottom Polaroid paper frame + F.01 stamp + darkroom lead), `FRAME 02` dashed film
     breakers at semantic intervals for zero-H2 short commentary, Polaroid frames for body photos.
  2. `rouge_cover` (红黑封面): Heavy 7px black masthead + centered wide-tracked display title, full-bleed
     `#111111` manifesto lead block (`THE EDIT`), `CUT 02` right-aligned fashion breakers, top-mounted
     `PLATE 01` captions above sharp borderless photos, 32px crimson numbers for 01/02/03 items.
  3. `city_pocket` (都市口袋刊): Rounded 20px slate-mist island hero with capsule badge, table-based
     64%/36% side-by-side photo + side-note two-column spread (auto-falls back to bottom caption when
     caption is long or empty), `● ○ ○` progress breakers, rounded card pods for 01/02/03 items.

Yanling Classmate (研灵同学 · Academic / Tech / Policy Headlines — alongside existing `coral_warm`):
  4. `signal_lab` (信号实验室): `#10171B` dark telemetry header pod + `#B9FA58` lime eyebrow + auto-extracted
     real data metrics bar (hidden if fewer than 2 real numbers), centered `/// 01 ///` lime slash
     chapter badge, dark image pods with embedded bottom captions, lime inline data highlights.
  5. `policy_digest` (决策简报): 8px Economist-crimson + 2px ink double newspaper masthead, `摘要` editorial
     abstract rule, unnumbered top/bottom double-rule horizontal chapter banners, academic top-mounted
     `图 1` captions above borderless images, and automatic two-column `[01 事项 | 具体影响]` dark/light
     matrix table for bulleted/numbered lists!
  6. `blueprint_log` (工程手记): Hollow 2px engineering-blue rectangular nameplate `[ FIELD NOTES ]`,
     dashed `[ ABSTRACT ]` research box, two-tier `[ 01 / SECTION ]` full-width index bar + left-bordered
     chapter block, 1px blueprint photo border + `#102238` dark terminal `> fig_01` caption bar, and
     `■` engineering checklist cards.
"""
from __future__ import annotations

import html
import re
from typing import Any, Callable

SERIF_STACK = "'Songti SC','Noto Serif CJK SC','STSong','Source Han Serif SC',Georgia,SimSun,serif"
SANS_STACK = "-apple-system,BlinkMacSystemFont,'PingFang SC','Hiragino Sans GB','Noto Sans CJK SC','Microsoft YaHei',sans-serif"
MONO_STACK = "'SFMono-Regular',Menlo,Monaco,Consolas,'Liberation Mono',monospace"

GENERIC_CAPTIONS = {
    "公开报道配图", "配图", "插图", "封面预览", "次条方封预览", "图片", "image", "photo", "新闻配图", "图",
}


def _strip_leading_cn_num(text: str) -> str:
    return re.sub(r"^(?:[一二三四五六七八九十]+[、.．]\s*|\d{1,2}[、.．\s]+)", "", text.strip())


def _quote_safe_cut(s: str, threshold: int = 76) -> list[str]:
    """Split dense semicolon paragraphs at balanced midpoint (bold & quote safe) without mutating punctuation."""
    if len(s) <= threshold or "；" not in s or any(x in s for x in ("[", "http", "`")):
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
    return _quote_safe_cut(s[:n].strip(), threshold) + _quote_safe_cut(s[n:].strip(), threshold)


def _make_inline_formatter(strong_style: str, code_style: str, sup_color: str) -> Callable[[str], str]:
    esc = html.escape

    def _fmt(s: str) -> str:
        tokens: list[str] = []

        def _stash(val: str) -> str:
            idx = len(tokens)
            tokens.append(val)
            return f"\x00TK{idx}\x00"

        s_work = re.sub(
            r"`([^`\n]+)`",
            lambda m: _stash(f'<code style="{code_style}">{esc(m.group(1))}</code>'),
            s,
        )
        s_work = re.sub(
            r"\*\*(.+?)\*\*",
            lambda m: _stash(f'<strong style="{strong_style}">{esc(m.group(1))}</strong>'),
            s_work,
        )
        s_esc = esc(s_work)
        s_esc = re.sub(
            r"&lt;sup&gt;(\[\d+\])&lt;/sup&gt;",
            lambda m: f'<sup style="color:{sup_color};font-size:11px;font-weight:700;margin-left:1px;">{m.group(1)}</sup>',
            s_esc,
        )
        for idx, val in enumerate(tokens):
            s_esc = s_esc.replace(f"\x00TK{idx}\x00", val)
        return s_esc

    return _fmt


def _parse_structured_blocks(
    markdown_text: str,
    punct_fn: Callable[[str], tuple[str, int]],
    footnote_fn: Callable[[str], tuple[str, list[tuple[int, str, str]]]],
    interaction_question: str = "",
) -> tuple[list[dict[str, Any]], int, list[tuple[int, str, str]], str]:
    """Parse Markdown into clean typed blocks (image, h2, h3, ul, ol, gossip_num, quote, standalone_bold, p, hr)."""
    md = re.sub(r"^#\s+[^\n]+\n+", "", (markdown_text or "").strip(), count=1)
    md, fixes = punct_fn(md)
    md, refs = footnote_fn(md)
    md = re.sub(r"^(0[1-9])\n(?=\S)", r"\1 ", md, flags=re.M)

    lines = md.splitlines()
    blocks: list[dict[str, Any]] = []
    i = 0
    n = len(lines)

    while i < n:
        ln = lines[i].strip()
        if not ln:
            i += 1
            continue

        # Fenced code block
        if ln.startswith("```"):
            code_lines: list[str] = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            blocks.append({"type": "code", "text": "\n".join(code_lines)})
            continue

        # Embedded raw HTML / SVG infographic block (pass through intact, never html.escape!)
        raw_tag_m = re.match(r"^<(svg|table|section|figure|div)\b", ln, re.I)
        if raw_tag_m:
            tname = raw_tag_m.group(1).lower()
            close_pat = re.compile(rf"</{tname}\s*>", re.I)
            raw_lines = [lines[i]]
            has_close = bool(close_pat.search(ln))
            i += 1
            while i < n and not has_close:
                raw_lines.append(lines[i])
                if close_pat.search(lines[i]):
                    has_close = True
                i += 1
            blocks.append({"type": "raw_html", "html": "\n".join(raw_lines)})
            continue

        # Horizontal rule
        if re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", ln):
            blocks.append({"type": "hr"})
            i += 1
            continue

        # Standalone image
        pic = re.fullmatch(r"!\[([^\]]*)\]\(([^)\s]+)\)", ln)
        if pic:
            blocks.append({"type": "img", "alt": pic.group(1).strip(), "src": pic.group(2).strip()})
            i += 1
            continue

        # Headings
        hm = re.match(r"^(#{2,4})\s+(.+)$", ln)
        if hm:
            lvl = len(hm.group(1))
            blocks.append({"type": "h2" if lvl == 2 else "h3", "text": hm.group(2).strip()})
            i += 1
            continue

        # Blockquote
        if ln.startswith(">"):
            q_lines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                q_lines.append(lines[i].strip().lstrip(">").strip())
                i += 1
            blocks.append({"type": "quote", "text": " ".join(q for q in q_lines if q)})
            continue

        # Bullet or Ordered list group
        if re.match(r"^(?:[-*+]|\d+[.．、])\s+", ln):
            is_ol = bool(re.match(r"^\d+[.．、]\s+", ln))
            items: list[str] = []
            while i < n:
                cur = lines[i].strip()
                m_item = re.match(r"^(?:[-*+]|\d+[.．、])\s+(.+)$", cur)
                if m_item:
                    items.append(m_item.group(1).strip())
                    i += 1
                elif cur and items and not cur.startswith(("#", "!", ">", "```")):
                    items[-1] += " " + cur
                    i += 1
                else:
                    break
            blocks.append({"type": "ol" if is_ol else "ul", "items": items})
            continue

        # Gossip numbered short item (01 / 02 / 03)
        gm = re.match(r"^(0[1-9])(?:[.．、｜|：:\s]+)(.+)$", ln)
        if gm:
            num_tok = gm.group(1)
            body_parts = [gm.group(2).strip()]
            i += 1
            while i < n:
                nxt = lines[i].strip()
                if not nxt or nxt.startswith(("#", "!", ">", "```")) or re.match(r"^(?:0[1-9][.．、｜|：:\s]|[-*+]\s|\d+[.．、]\s)", nxt):
                    break
                body_parts.append(nxt)
                i += 1
            blocks.append({"type": "gossip", "num": num_tok, "text": "".join(body_parts)})
            continue

        # Regular paragraph (preserve explicit author sentence breaks after ；。！？ so short lines stay airy!)
        p_parts = [ln]
        i += 1
        while i < n:
            cur_joined = "".join(p_parts)
            # If the current line already ends a complete clause/sentence (including trailing quote/bold), do NOT glue next line!
            if len(cur_joined) >= 16 and re.search(r"[。！？；](?:[”’」』）》】*]|\*\*)*$", cur_joined) and cur_joined.count("**") % 2 == 0:
                break
            nxt = lines[i].strip()
            if (
                not nxt
                or nxt.startswith(("#", "!", ">", "```"))
                or re.match(r"^(?:0[1-9][.．、｜|：:\s]|[-*+]\s|\d+[.．、]\s)", nxt)
            ):
                break
            p_parts.append(nxt)
            i += 1
        joined = "".join(p_parts)
        if re.fullmatch(r"\*\*[^*]+\*\*", joined):
            blocks.append({"type": "bold_p", "text": joined[2:-2].strip()})
        else:
            blocks.append({"type": "p", "text": joined})

    question = (interaction_question or "").strip()
    if blocks and blocks[-1]["type"] == "p" and re.fullmatch(r"[^。！？!?\n]{4,68}[？?]", blocks[-1]["text"]):
        popped = blocks.pop()["text"]
        if not question:
            question = popped

    return blocks, fixes, refs, question


def _clean_caption(alt: str) -> str:
    c = (alt or "").strip()
    return "" if (not c or c.lower() in GENERIC_CAPTIONS) else c


def _render_refs(refs: list[tuple[int, str, str]], border_color: str, num_color: str, text_color: str) -> str:
    if not refs:
        return ""
    esc = html.escape
    rows = "".join(
        f'<p style="margin:0 0 5px 0;font-size:12px;line-height:1.65;color:{text_color};word-break:break-all;text-align:left;">'
        f'<strong style="color:{num_color};">[{n}]</strong> {esc(lbl)} · {esc(url)}</p>'
        for n, lbl, url in refs
    )
    return f'<section style="margin-top:28px;padding-top:14px;border-top:1px solid {border_color};">{rows}</section>'


# ==============================================================================
# 1. CHAOCHAO HEADLINE #2: `film_archive` (暗房影志 · 胶片拍立得画报风)
# ==============================================================================
def render_film_archive(
    markdown_text: str,
    account_name: str,
    article_role: str,
    interaction_question: str,
    aigc_disclosure: bool,
    punct_fn: Callable[[str], tuple[str, int]],
    footnote_fn: Callable[[str], tuple[str, list[tuple[int, str, str]]]],
) -> tuple[str, dict[str, int]]:
    esc = html.escape
    blocks, fixes, refs, question = _parse_structured_blocks(markdown_text, punct_fn, footnote_fn, interaction_question)
    inline = _make_inline_formatter(
        strong_style="color:#815224;font-weight:700;",
        code_style=f"padding:1px 5px;background:#F5EFE4;color:#815224;font-family:{MONO_STACK};font-size:13px;",
        sup_color="#B77840",
    )

    has_h2 = any(b["type"] == "h2" for b in blocks)
    has_gossip = any(b["type"] == "gossip" for b in blocks)

    # Extract lead paragraph and first image for Darkroom Contact-Sheet Hero!
    lead_text = ""
    if blocks and blocks[0]["type"] in ("p", "bold_p") and len(blocks[0]["text"]) <= 125:
        lead_text = blocks.pop(0)["text"]

    hero_img: dict[str, Any] | None = None
    for idx, b in enumerate(blocks[:4]):
        if b["type"] == "img":
            hero_img = blocks.pop(idx)
            break

    acc = esc(account_name or "潮潮星球")
    out: list[str] = []

    # Darkroom Hero Card: Masthead -> Polaroid Photo F.01 -> Darkroom Lead
    hero_parts = [
        f'<table style="width:100%;border-collapse:collapse;margin:0;"><tr>'
        f'<td style="padding:0;color:#EFB579;font-size:11.5px;font-weight:700;letter-spacing:2.5px;">{acc}</td>'
        f'<td style="padding:0;text-align:right;font-family:{MONO_STACK};color:#A39B8B;font-size:10.5px;letter-spacing:2px;">CONTACT SHEET</td>'
        f"</tr></table>"
    ]
    img_idx = 0
    if hero_img:
        img_idx += 1
        cap_txt = _clean_caption(hero_img["alt"]) or "现场影像记录"
        hero_parts.append(
            f'<section style="margin:14px 0 14px 0;background:#FAF7EF;padding:8px 8px 14px 8px;border:1px solid #353330;">'
            f'<img src="{esc(hero_img["src"])}" alt="{esc(cap_txt)}" style="display:block;width:100%;height:auto;margin:0;" />'
            f'<p style="margin:10px 2px 0 2px;font-family:{MONO_STACK};color:#575047;font-size:11.5px;line-height:1.5;text-align:left;">'
            f"F.0{img_idx}　{esc(cap_txt)}</p></section>"
        )
    if lead_text:
        hero_parts.append(
            f'<p style="margin:10px 2px 2px 2px;color:#FAF7EF;font-size:17px;line-height:1.75;font-weight:500;text-align:left;">'
            f"{esc(lead_text)}</p>"
        )
    out.append(
        f'<section style="margin:0 0 24px 0;background:#191A1D;padding:16px 15px 18px 15px;">'
        + "".join(hero_parts)
        + "</section>"
    )

    # Expand semicolon paragraphs so we can place FRAME 02 / FRAME 03 breakers cleanly on zero-H2 articles
    expanded: list[dict[str, Any]] = []
    for b in blocks:
        if b["type"] == "p":
            for seg in _quote_safe_cut(b["text"], 92):
                expanded.append({"type": "p", "text": seg})
        else:
            expanded.append(b)

    p_total = sum(1 for b in expanded if b["type"] == "p")
    p_seen = 0
    frame_no = 2
    h2_count = 0
    body_css = "margin:0 0 17px 0;font-size:16px;line-height:1.86;color:#282729;text-align:left;"

    for idx, b in enumerate(expanded):
        bt = b["type"]
        if bt == "img":
            img_idx += 1
            cap_txt = _clean_caption(b["alt"])
            cap_line = (
                f'<p style="margin:10px 2px 0 2px;font-family:{MONO_STACK};color:#575047;font-size:11.5px;line-height:1.55;text-align:left;">'
                f"F.0{img_idx}" + (f"　{esc(cap_txt)}" if cap_txt else "　ARCHIVE FRAME") + "</p>"
            )
            out.append(
                f'<section style="margin:22px 0 24px 0;background:#FAF7EF;padding:8px 8px 14px 8px;border:1px solid #DCD4C6;">'
                f'<img src="{esc(b["src"])}" alt="{esc(cap_txt or "影像")}" style="display:block;width:100%;height:auto;margin:0;" />'
                f"{cap_line}</section>"
            )
        elif bt == "h2":
            h2_count += 1
            clean_t = _strip_leading_cn_num(b["text"]) or b["text"]
            out.append(
                f'<section style="margin:30px 0 14px 0;border-top:2px dashed #91877C;padding-top:10px;">'
                f'<p style="margin:0 0 4px 0;font-family:{MONO_STACK};font-size:11px;color:#815224;letter-spacing:2px;">SCENE 0{h2_count}</p>'
                f'<h2 style="margin:0;font-size:19px;font-weight:700;color:#191A1D;line-height:1.45;">{inline(clean_t)}</h2></section>'
            )
        elif bt == "h3":
            out.append(
                f'<h3 style="margin:22px 0 10px 0;font-size:16.5px;font-weight:700;color:#815224;line-height:1.5;">'
                f"{inline(b['text'])}</h3>"
            )
        elif bt == "gossip":
            for seg_i, seg in enumerate(_quote_safe_cut(b["text"], 92)):
                if seg_i == 0:
                    out.append(
                        f'<section style="margin:20px 0 16px 0;border-left:3px solid #B77840;padding:2px 0 2px 14px;">'
                        f'<p style="margin:0 0 6px 0;font-family:{MONO_STACK};font-size:13px;font-weight:700;color:#815224;letter-spacing:1.5px;">'
                        f"TAKE {esc(b['num'])}</p>"
                        f'<p style="margin:0;font-size:16px;line-height:1.85;color:#282729;text-align:left;">{inline(seg)}</p></section>'
                    )
                else:
                    out.append(f'<p style="{body_css}padding-left:17px;">{inline(seg)}</p>')
        elif bt in ("ul", "ol"):
            for li_i, it in enumerate(b["items"], 1):
                out.append(
                    f'<p style="{body_css}"><strong style="color:#815224;font-family:{MONO_STACK};">0{li_i} / </strong>{inline(it)}</p>'
                )
        elif bt == "quote":
            out.append(
                f'<section style="margin:22px 0;padding:14px 16px;background:#FAF7EF;border-left:3px solid #B77840;">'
                f'<p style="margin:0;font-size:15px;line-height:1.82;color:#48443F;text-align:left;">{inline(b["text"])}</p></section>'
            )
        elif bt == "bold_p":
            out.append(
                f'<p style="margin:20px 0;padding:10px 14px;background:#191A1D;color:#FAF7EF;font-size:16px;font-weight:700;line-height:1.72;text-align:left;">'
                f"{esc(b['text'])}</p>"
            )
        elif bt == "raw_html":
            out.append(f'<section style="margin:22px 0;">{b["html"]}</section>')
        elif bt == "p":
            p_seen += 1
            prev_is_img = (idx > 0 and expanded[idx - 1]["type"] == "img")
            if not has_h2 and not has_gossip and p_total >= 3 and frame_no <= 3 and not prev_is_img:
                if (frame_no == 2 and p_seen == max(2, p_total // 3 + 1)) or (frame_no == 3 and p_seen == max(4, (p_total * 2) // 3 + 1)):
                    out.append(
                        f'<p style="margin:24px 0 12px 0;border-top:1px dashed #B5AA9A;padding-top:6px;'
                        f'font-family:{MONO_STACK};font-size:11px;color:#815224;letter-spacing:2px;text-align:left;">'
                        f"FRAME　0{frame_no}</p>"
                    )
                    frame_no += 1
            if not has_h2 and "**" in b["text"]:
                out.append(
                    f'<section style="margin:18px 0;padding:12px 14px;background:#FAF7EF;border-left:3px solid #B77840;">'
                    f'<p style="margin:0;font-size:16px;line-height:1.82;color:#191A1D;text-align:left;">{inline(b["text"])}</p></section>'
                )
            else:
                out.append(f'<p style="{body_css}">{inline(b["text"])}</p>')

    out.append(_render_refs(refs, "#DCD4C6", "#815224", "#6B645C"))

    q_final = question or f"{account_name or '潮潮星球'} · 你怎么看这组镜头背后的细节？"
    out.append(
        f'<section data-wx-footer="1" style="margin-top:26px;padding:15px 16px;background:#FAF7EF;border-top:2px solid #191A1D;">'
        f'<p style="margin:0 0 4px 0;font-family:{MONO_STACK};font-size:10.5px;color:#815224;letter-spacing:2px;">AFTER CUT</p>'
        f'<p style="margin:0;font-size:15.5px;line-height:1.72;color:#191A1D;font-weight:600;text-align:left;">{esc(q_final)}</p></section>'
    )

    return (
        f'<section style="max-width:677px;margin:0 auto;font-family:{SANS_STACK};word-break:break-word;">'
        + "".join(out)
        + "</section>",
        {"punctuation_fixes": fixes, "footnotes_count": len(refs), "h2_count": h2_count},
    )


# ==============================================================================
# 2. CHAOCHAO HEADLINE #3: `rouge_cover` (红黑封面 · VOGUE/GQ 时尚大片宣言风)
# ==============================================================================
def render_rouge_cover(
    markdown_text: str,
    account_name: str,
    article_role: str,
    interaction_question: str,
    aigc_disclosure: bool,
    punct_fn: Callable[[str], tuple[str, int]],
    footnote_fn: Callable[[str], tuple[str, list[tuple[int, str, str]]]],
) -> tuple[str, dict[str, int]]:
    esc = html.escape
    blocks, fixes, refs, question = _parse_structured_blocks(markdown_text, punct_fn, footnote_fn, interaction_question)
    inline = _make_inline_formatter(
        strong_style="color:#BE1826;font-weight:700;",
        code_style=f"padding:1px 5px;background:#F4F4F5;color:#111111;font-family:{MONO_STACK};font-size:13px;",
        sup_color="#BE1826",
    )

    has_h2 = any(b["type"] == "h2" for b in blocks)
    has_gossip = any(b["type"] == "gossip" for b in blocks)

    lead_text = ""
    if blocks and blocks[0]["type"] in ("p", "bold_p") and len(blocks[0]["text"]) <= 130:
        lead_text = blocks.pop(0)["text"]

    acc = esc(account_name or "潮潮星球")
    out: list[str] = [
        # Heavy Fashion Cover Masthead
        f'<section style="margin:0 0 14px 0;border-top:6px solid #111111;border-bottom:1px solid #111111;padding:12px 0 10px 0;text-align:center;">'
        f'<p style="margin:0;font-size:24px;font-weight:800;color:#111111;letter-spacing:5px;line-height:1.25;">{acc}</p>'
        f'<p style="margin:4px 0 0 0;font-family:{MONO_STACK};font-size:10px;color:#BE1826;letter-spacing:3px;font-weight:700;">SHOWBIZ COVER EDIT</p>'
        f"</section>"
    ]

    if lead_text:
        out.append(
            f'<section style="margin:0 0 24px 0;background:#111111;padding:20px 18px;">'
            f'<p style="margin:0 0 8px 0;font-family:{MONO_STACK};font-size:11px;font-weight:800;color:#FF655C;letter-spacing:2px;">THE VERDICT</p>'
            f'<p style="margin:0;font-size:18px;line-height:1.68;color:#FFFFFF;font-weight:600;text-align:left;">{esc(lead_text)}</p>'
            f"</section>"
        )

    expanded: list[dict[str, Any]] = []
    for b in blocks:
        if b["type"] == "p":
            for seg in _quote_safe_cut(b["text"], 92):
                expanded.append({"type": "p", "text": seg})
        else:
            expanded.append(b)

    p_total = sum(1 for b in expanded if b["type"] == "p")
    p_seen = 0
    cut_no = 2
    plate_no = 0
    h2_count = 0
    body_css = "margin:0 0 17px 0;font-size:16px;line-height:1.86;color:#202020;text-align:left;"

    for idx, b in enumerate(expanded):
        bt = b["type"]
        if bt == "img":
            plate_no += 1
            cap_txt = _clean_caption(b["alt"])
            top_bar = (
                f'<p style="margin:0 0 6px 0;padding-bottom:5px;border-bottom:1px solid #111111;'
                f'font-family:{MONO_STACK};font-size:11.5px;color:#555555;text-align:left;">'
                f'<strong style="color:#111111;">PLATE 0{plate_no}</strong>'
                + (f"　/　{esc(cap_txt)}" if cap_txt else "")
                + "</p>"
            )
            out.append(
                f'<section style="margin:24px 0 26px 0;">{top_bar}'
                f'<img src="{esc(b["src"])}" alt="{esc(cap_txt or "大片")}" style="display:block;width:100%;height:auto;margin:0;" />'
                f"</section>"
            )
        elif bt == "h2":
            h2_count += 1
            clean_t = _strip_leading_cn_num(b["text"]) or b["text"]
            out.append(
                f'<section style="margin:32px 0 16px 0;border-top:3px solid #111111;padding-top:10px;">'
                f'<p style="margin:0 0 4px 0;font-family:{MONO_STACK};font-size:11.5px;font-weight:800;color:#BE1826;letter-spacing:2px;">ACT 0{h2_count}</p>'
                f'<h2 style="margin:0;font-size:20px;font-weight:800;color:#111111;line-height:1.42;">{inline(clean_t)}</h2></section>'
            )
        elif bt == "h3":
            out.append(
                f'<h3 style="margin:24px 0 10px 0;font-size:17px;font-weight:800;color:#111111;line-height:1.45;">'
                f'<span style="color:#BE1826;margin-right:6px;">■</span>{inline(b["text"])}</h3>'
            )
        elif bt == "gossip":
            segs = _quote_safe_cut(b["text"], 92)
            inner_ps = "".join(f'<p style="margin:0 0 10px 0;font-size:16px;line-height:1.85;color:#202020;text-align:left;">{inline(sg)}</p>' for sg in segs)
            out.append(
                f'<section style="margin:24px 0 18px 0;padding:0 0 10px 0;border-bottom:3px solid #111111;">'
                f'<p style="margin:0 0 6px 0;font-family:Georgia,Arial,sans-serif;font-size:32px;font-weight:800;color:#BE1826;line-height:1;">{esc(b["num"])}</p>'
                f"{inner_ps}</section>"
            )
        elif bt in ("ul", "ol"):
            for li_i, it in enumerate(b["items"], 1):
                out.append(
                    f'<p style="{body_css}"><strong style="color:#BE1826;font-weight:800;">0{li_i}. </strong>{inline(it)}</p>'
                )
        elif bt == "quote":
            out.append(
                f'<section style="margin:24px 0;padding:14px 0;border-top:2px solid #111111;border-bottom:1px solid #111111;">'
                f'<p style="margin:0;font-size:16.5px;font-weight:700;line-height:1.75;color:#111111;text-align:left;">{inline(b["text"])}</p></section>'
            )
        elif bt == "bold_p":
            out.append(
                f'<p style="margin:20px 0;font-size:18px;font-weight:800;line-height:1.68;color:#BE1826;text-align:left;">'
                f"{esc(b['text'])}</p>"
            )
        elif bt == "raw_html":
            out.append(f'<section style="margin:22px 0;">{b["html"]}</section>')
        elif bt == "p":
            p_seen += 1
            prev_is_img = (idx > 0 and expanded[idx - 1]["type"] == "img")
            if not has_h2 and not has_gossip and p_total >= 3 and cut_no <= 3 and not prev_is_img:
                if (cut_no == 2 and p_seen == max(2, p_total // 3 + 1)) or (cut_no == 3 and p_seen == max(4, (p_total * 2) // 3 + 1)):
                    out.append(
                        f'<p style="margin:24px 0 12px 0;border-top:3px solid #111111;padding-top:5px;'
                        f'text-align:right;font-family:{MONO_STACK};color:#BE1826;font-size:11.5px;font-weight:800;letter-spacing:2px;">'
                        f"CUT　0{cut_no}</p>"
                    )
                    cut_no += 1
            if not has_h2 and "**" in b["text"]:
                out.append(
                    f'<section style="margin:18px 0;padding:10px 0 10px 14px;border-left:4px solid #BE1826;background:#FAFAFA;">'
                    f'<p style="margin:0;font-size:16px;line-height:1.82;color:#111111;font-weight:600;text-align:left;">{inline(b["text"])}</p></section>'
                )
            else:
                out.append(f'<p style="{body_css}">{inline(b["text"])}</p>')

    out.append(_render_refs(refs, "#111111", "#BE1826", "#555555"))

    q_final = question or f"看完这波操作，你更认可哪一边的表现？"
    out.append(
        f'<section data-wx-footer="1" style="margin-top:28px;border-top:4px solid #111111;padding:14px 0 4px 0;">'
        f'<p style="margin:0 0 6px 0;font-family:{MONO_STACK};font-size:11px;font-weight:800;color:#BE1826;letter-spacing:2px;">TALK BACK</p>'
        f'<p style="margin:0;font-size:16.5px;line-height:1.68;color:#111111;font-weight:700;text-align:left;">{esc(q_final)}</p></section>'
    )

    return (
        f'<section style="max-width:677px;margin:0 auto;font-family:{SANS_STACK};word-break:break-word;">'
        + "".join(out)
        + "</section>",
        {"punctuation_fixes": fixes, "footnotes_count": len(refs), "h2_count": h2_count},
    )


# ==============================================================================
# 3. CHAOCHAO HEADLINE #4: `city_pocket` (都市口袋刊 · 圆角岛屿与双栏旁注风)
# ==============================================================================
def render_city_pocket(
    markdown_text: str,
    account_name: str,
    article_role: str,
    interaction_question: str,
    aigc_disclosure: bool,
    punct_fn: Callable[[str], tuple[str, int]],
    footnote_fn: Callable[[str], tuple[str, list[tuple[int, str, str]]]],
) -> tuple[str, dict[str, int]]:
    esc = html.escape
    blocks, fixes, refs, question = _parse_structured_blocks(markdown_text, punct_fn, footnote_fn, interaction_question)
    inline = _make_inline_formatter(
        strong_style="background:#EEF2F7;color:#243955;font-weight:700;padding:1px 6px;border-radius:5px;",
        code_style=f"padding:2px 6px;background:#EEF2F7;color:#243955;border-radius:5px;font-family:{MONO_STACK};font-size:13px;",
        sup_color="#50688D",
    )

    has_h2 = any(b["type"] == "h2" for b in blocks)
    has_gossip = any(b["type"] == "gossip" for b in blocks)

    lead_text = ""
    if blocks and blocks[0]["type"] in ("p", "bold_p") and len(blocks[0]["text"]) <= 130:
        lead_text = blocks.pop(0)["text"]

    acc = esc(account_name or "潮潮星球")
    out: list[str] = []

    if lead_text:
        out.append(
            f'<section style="margin:0 0 24px 0;padding:18px;background:#EEF2F7;border-radius:18px;">'
            f'<p style="margin:0 0 12px 0;text-align:left;">'
            f'<span style="display:inline-block;background:#243955;color:#FFFFFF;border-radius:999px;padding:4px 12px;font-size:11.5px;font-weight:700;letter-spacing:0.8px;">'
            f"{acc} · POCKET</span></p>"
            f'<p style="margin:0;font-size:17px;line-height:1.74;color:#243955;font-weight:600;text-align:left;">{esc(lead_text)}</p>'
            f"</section>"
        )
    else:
        out.append(
            f'<p style="margin:0 0 20px 0;text-align:left;">'
            f'<span style="display:inline-block;background:#243955;color:#FFFFFF;border-radius:999px;padding:4px 12px;font-size:11.5px;font-weight:700;letter-spacing:0.8px;">'
            f"{acc} · POCKET</span></p>"
        )

    expanded: list[dict[str, Any]] = []
    for b in blocks:
        if b["type"] == "p":
            for seg in _quote_safe_cut(b["text"], 92):
                expanded.append({"type": "p", "text": seg})
        else:
            expanded.append(b)

    p_total = sum(1 for b in expanded if b["type"] == "p")
    p_seen = 0
    dot_stage = 1
    img_no = 0
    h2_count = 0
    body_css = "margin:0 0 16px 0;font-size:16px;line-height:1.85;color:#293341;text-align:left;"

    idx = 0
    n_exp = len(expanded)
    while idx < n_exp:
        b = expanded[idx]
        bt = b["type"]
        if bt == "img":
            img_no += 1
            cap_txt = _clean_caption(b["alt"])
            # Pair uncaptioned photo + concise 28..76 char editorial paragraph into a balanced 58%/42% spread;
            # NEVER squeeze horizontal photos into a narrow column just for a 10-char alt caption (avoids huge empty gray box!).
            if (
                not cap_txt
                and idx + 1 < n_exp
                and expanded[idx + 1]["type"] == "p"
                and 28 <= len(expanded[idx + 1]["text"]) <= 76
            ):
                side_p = expanded[idx + 1]["text"]
                p_seen += 1
                idx += 1  # consume paired side paragraph
                out.append(
                    f'<table style="width:100%;border-collapse:separate;border-spacing:0;table-layout:fixed;margin:20px 0 22px 0;"><tr>'
                    f'<td style="width:58%;padding:0 10px 0 0;vertical-align:top;">'
                    f'<img src="{esc(b["src"])}" alt="现场配图" style="display:block;width:100%;height:auto;border-radius:14px;margin:0;" /></td>'
                    f'<td style="width:42%;padding:14px 13px;vertical-align:middle;background:#EEF2F7;border-radius:14px;">'
                    f'<p style="margin:0 0 8px 0;font-family:{MONO_STACK};font-size:10.5px;font-weight:700;color:#50688D;letter-spacing:1px;">FOCUS 0{img_no}</p>'
                    f'<p style="margin:0;font-size:14.5px;line-height:1.75;color:#243955;font-weight:600;text-align:left;">{inline(side_p)}</p></td>'
                    f"</tr></table>"
                )
            else:
                cap_bottom = (
                    f'<p style="margin:10px 4px 2px 4px;font-size:12.5px;line-height:1.6;color:#50688D;text-align:left;">'
                    f'<span style="display:inline-block;background:#243955;color:#FFFFFF;border-radius:999px;padding:1px 8px;'
                    f'font-family:{MONO_STACK};font-size:10px;font-weight:700;margin-right:7px;vertical-align:middle;">SHOT 0{img_no}</span>'
                    f'<span style="vertical-align:middle;">{esc(cap_txt)}</span></p>'
                    if cap_txt
                    else ""
                )
                out.append(
                    f'<section style="margin:20px 0 24px 0;padding:8px;background:#EEF2F7;border-radius:16px;">'
                    f'<img src="{esc(b["src"])}" alt="{esc(cap_txt or "配图")}" style="display:block;width:100%;height:auto;border-radius:12px;margin:0;" />'
                    f"{cap_bottom}</section>"
                )
        elif bt == "h2":
            h2_count += 1
            clean_t = _strip_leading_cn_num(b["text"]) or b["text"]
            out.append(
                f'<section style="margin:28px 0 14px 0;padding:10px 14px;background:#EEF2F7;border-radius:14px;">'
                f'<span style="display:inline-block;background:#243955;color:#FFFFFF;border-radius:999px;padding:2px 9px;font-family:{MONO_STACK};font-size:11.5px;font-weight:700;margin-right:8px;">0{h2_count}</span>'
                f'<span style="font-size:17.5px;font-weight:700;color:#243955;">{inline(clean_t)}</span></section>'
            )
        elif bt == "h3":
            out.append(
                f'<h3 style="margin:22px 0 10px 0;font-size:16.5px;font-weight:700;color:#243955;">{inline(b["text"])}</h3>'
            )
        elif bt == "gossip":
            segs = _quote_safe_cut(b["text"], 92)
            inner_ps = "".join(f'<p style="margin:0 0 8px 0;font-size:15.5px;line-height:1.82;color:#293341;text-align:left;">{inline(sg)}</p>' for sg in segs)
            out.append(
                f'<section style="margin:18px 0;padding:16px;border:1px solid #CED9E7;border-radius:18px;background:#FFFFFF;">'
                f'<p style="margin:0 0 8px 0;"><span style="display:inline-block;background:#EEF2F7;color:#243955;border-radius:999px;padding:2px 10px;font-family:{MONO_STACK};font-size:12px;font-weight:700;">'
                f"ITEM {esc(b['num'])}</span></p>{inner_ps}</section>"
            )
        elif bt in ("ul", "ol"):
            cards = "".join(
                f'<section style="margin:0 0 10px 0;padding:12px 14px;background:#F7F9FC;border:1px solid #DCE5F0;border-radius:14px;">'
                f'<p style="margin:0;font-size:15.5px;line-height:1.8;color:#293341;text-align:left;">'
                f'<strong style="color:#243955;">0{li_i} · </strong>{inline(it)}</p></section>'
                for li_i, it in enumerate(b["items"], 1)
            )
            out.append(f'<section style="margin:16px 0 20px 0;">{cards}</section>')
        elif bt == "quote":
            out.append(
                f'<section style="margin:20px 0;padding:15px 16px;background:#EEF2F7;border-radius:16px;">'
                f'<p style="margin:0;font-size:15px;line-height:1.82;color:#384F70;text-align:left;">{inline(b["text"])}</p></section>'
            )
        elif bt == "bold_p":
            out.append(
                f'<section style="margin:18px 0;padding:13px 16px;border:1px solid #CED9E7;border-radius:14px;background:#F8FAFC;">'
                f'<p style="margin:0;font-size:16px;font-weight:700;line-height:1.74;color:#243955;text-align:left;">{esc(b["text"])}</p></section>'
            )
        elif bt == "raw_html":
            out.append(f'<section style="margin:22px 0;">{b["html"]}</section>')
        elif bt == "p":
            p_seen += 1
            prev_is_img = (idx > 0 and expanded[idx - 1]["type"] == "img")
            if not has_h2 and not has_gossip and p_total >= 3 and dot_stage <= 2 and not prev_is_img:
                if (dot_stage == 1 and p_seen == max(2, p_total // 3 + 1)) or (dot_stage == 2 and p_seen == max(4, (p_total * 2) // 3 + 1)):
                    dots = "●　○　○" if dot_stage == 1 else "○　●　○"
                    out.append(
                        f'<p style="margin:22px 0 16px 0;text-align:center;color:#50688D;font-size:11px;letter-spacing:4px;">{dots}</p>'
                    )
                    dot_stage += 1
            # Elevate bold-verdict sentences into rounded pocket insight pods on zero-H2 short articles!
            if not has_h2 and "**" in b["text"]:
                out.append(
                    f'<section style="margin:16px 0 18px 0;padding:13px 15px;background:#F4F7FB;border-left:4px solid #243955;border-radius:4px 14px 14px 4px;">'
                    f'<p style="margin:0;font-size:15.5px;line-height:1.82;color:#1E2E45;text-align:left;">{inline(b["text"])}</p></section>'
                )
            else:
                out.append(f'<p style="{body_css}">{inline(b["text"])}</p>')
        idx += 1

    out.append(_render_refs(refs, "#CED9E7", "#243955", "#64748B"))

    q_final = question or f"今天聊到的这个细节，你怎么看？"
    out.append(
        f'<section data-wx-footer="1" style="margin-top:24px;padding:16px 18px;background:#EEF2F7;border-radius:18px;">'
        f'<p style="margin:0 0 6px 0;font-size:11.5px;font-weight:700;color:#50688D;letter-spacing:1px;">○ ○ ●　POCKET TALK</p>'
        f'<p style="margin:0;font-size:15.5px;line-height:1.72;color:#243955;font-weight:600;text-align:left;">{esc(q_final)}</p></section>'
    )

    return (
        f'<section style="max-width:677px;margin:0 auto;font-family:{SANS_STACK};word-break:break-word;">'
        + "".join(out)
        + "</section>",
        {"punctuation_fixes": fixes, "footnotes_count": len(refs), "h2_count": h2_count},
    )


# ==============================================================================
# 4. YANLING HEADLINE #2: `signal_lab` (信号实验室 · 极客数据仪表盘与深色图舱风)
# ==============================================================================
def _extract_real_metrics(text: str) -> list[str]:
    """Extract up to 2 genuine quantitative phrases from text (never fabricates numbers)."""
    matches = re.findall(
        r"(?:\d+(?:\.\d+)?\s*(?:%|倍|亿元|亿美元|万元|万亿|万|公里|小时|分钟|天|年|℃|Wh|mAh|个|家|座|对)[^\s，。；！？,.;!?]{0,8})",
        text,
    )
    cleaned: list[str] = []
    for m in matches:
        s = m.strip()
        # Skip plain calendar dates like "12 月" or "2026 年" unless paired with an action
        if re.fullmatch(r"202\d\s*年|\d{1,2}\s*[月日号]", s):
            continue
        if 3 <= len(s) <= 16 and s not in cleaned:
            cleaned.append(s)
        if len(cleaned) >= 2:
            break
    return cleaned


def render_signal_lab(
    markdown_text: str,
    account_name: str,
    article_role: str,
    interaction_question: str,
    aigc_disclosure: bool,
    punct_fn: Callable[[str], tuple[str, int]],
    footnote_fn: Callable[[str], tuple[str, list[tuple[int, str, str]]]],
) -> tuple[str, dict[str, int]]:
    esc = html.escape
    blocks, fixes, refs, question = _parse_structured_blocks(markdown_text, punct_fn, footnote_fn, interaction_question)
    inline = _make_inline_formatter(
        strong_style="background:#B9FA58;color:#10171B;font-weight:700;padding:1px 5px;border-radius:2px;",
        code_style=f"padding:1px 6px;background:#10171B;color:#B9FA58;font-family:{MONO_STACK};font-size:13px;border-radius:2px;",
        sup_color="#2E6B12",
    )

    full_plain = " ".join(b.get("text", "") for b in blocks if isinstance(b.get("text"), str))
    metrics = _extract_real_metrics(full_plain)

    lead_text = ""
    if blocks and blocks[0]["type"] in ("p", "bold_p") and len(blocks[0]["text"]) <= 140:
        lead_text = blocks.pop(0)["text"]

    acc = esc(account_name or "研灵同学")
    metrics_row = ""
    if len(metrics) == 2:
        metrics_row = (
            f'<table style="width:100%;border-collapse:collapse;margin:14px 0 0 0;border-top:1px solid #334148;"><tr>'
            f'<td style="padding:10px 6px 0 0;font-family:{MONO_STACK};font-size:11.5px;color:#B9FA58;">SIGNAL A · <strong style="color:#FFFFFF;">{esc(metrics[0])}</strong></td>'
            f'<td style="padding:10px 0 0 6px;text-align:right;font-family:{MONO_STACK};font-size:11.5px;color:#B9FA58;">SIGNAL B · <strong style="color:#FFFFFF;">{esc(metrics[1])}</strong></td>'
            f"</tr></table>"
        )

    out: list[str] = [
        f'<section style="margin:0 0 26px 0;background:#10171B;color:#FFFFFF;padding:18px 18px 16px 18px;border-radius:4px;">'
        f'<table style="width:100%;border-collapse:collapse;margin:0 0 10px 0;"><tr>'
        f'<td style="padding:0;font-family:{MONO_STACK};color:#B9FA58;font-size:11.5px;font-weight:700;letter-spacing:1.5px;">● {acc} / SIGNAL LAB</td>'
        f'<td style="padding:0;text-align:right;font-family:{MONO_STACK};color:#8FA3AD;font-size:10.5px;">BRIEFING</td>'
        f"</tr></table>"
        + (f'<p style="margin:0;font-size:17.5px;line-height:1.68;color:#F8FAFC;font-weight:600;text-align:left;">{esc(lead_text)}</p>' if lead_text else "")
        + metrics_row
        + "</section>"
    ]

    h2_count = 0
    pod_no = 0
    body_css = "margin:0 0 18px 0;font-size:16px;line-height:1.85;color:#1F2933;text-align:left;"

    for b in blocks:
        bt = b["type"]
        if bt == "img":
            pod_no += 1
            cap_txt = _clean_caption(b["alt"])
            cap_bar = (
                f'<p style="margin:8px 6px 4px 6px;font-size:12px;line-height:1.6;color:#D6E0E4;text-align:left;">'
                f'<span style="color:#B9FA58;font-family:{MONO_STACK};font-weight:700;margin-right:6px;">[POD 0{pod_no}]</span>{esc(cap_txt)}</p>'
                if cap_txt
                else ""
            )
            out.append(
                f'<section style="margin:26px 0 28px 0;background:#10171B;padding:6px;border-radius:4px;">'
                f'<img src="{esc(b["src"])}" alt="{esc(cap_txt or "实测图")}" style="display:block;width:100%;height:auto;margin:0;" />'
                f"{cap_bar}</section>"
            )
        elif bt == "h2":
            h2_count += 1
            clean_t = _strip_leading_cn_num(b["text"]) or b["text"]
            out.append(
                f'<section style="margin:36px 0 18px 0;text-align:center;">'
                f'<span style="display:inline-block;background:#B9FA58;color:#10171B;font-family:{MONO_STACK};font-size:12.5px;font-weight:800;padding:3px 14px;letter-spacing:1.5px;">'
                f"///　0{h2_count}　///</span>"
                f'<h2 style="margin:11px 0 0 0;font-size:20px;font-weight:800;color:#10171B;line-height:1.42;">{inline(clean_t)}</h2></section>'
            )
        elif bt == "h3":
            out.append(
                f'<h3 style="margin:24px 0 10px 0;font-size:16.5px;font-weight:800;color:#10171B;">'
                f'<span style="display:inline-block;background:#10171B;color:#B9FA58;font-family:{MONO_STACK};font-size:11px;padding:1px 6px;margin-right:7px;vertical-align:middle;">SIG</span>'
                f"{inline(b['text'])}</h3>"
            )
        elif bt in ("ul", "ol"):
            for li_i, it in enumerate(b["items"], 1):
                out.append(
                    f'<section style="margin:0 0 12px 0;padding:13px 15px;background:#EDF5E4;border-left:4px solid #10171B;">'
                    f'<p style="margin:0 0 4px 0;font-family:{MONO_STACK};font-size:11px;font-weight:800;color:#2E5A1C;">KEY POINT 0{li_i}</p>'
                    f'<p style="margin:0;font-size:15.5px;line-height:1.8;color:#182718;text-align:left;">{inline(it)}</p></section>'
                )
        elif bt == "quote":
            out.append(
                f'<section style="margin:24px 0;padding:14px 16px;background:#F3F6F8;border-left:4px solid #10171B;">'
                f'<p style="margin:0;font-size:15px;line-height:1.82;color:#334155;text-align:left;">{inline(b["text"])}</p></section>'
            )
        elif bt == "bold_p":
            out.append(
                f'<p style="margin:20px 0;padding:12px 14px;background:#10171B;color:#B9FA58;font-size:16px;font-weight:700;line-height:1.72;text-align:left;">'
                f"{esc(b['text'])}</p>"
            )
        elif bt == "code":
            out.append(
                f'<section style="margin:22px 0;padding:14px;background:#10171B;border-top:3px solid #B9FA58;font-family:{MONO_STACK};">'
                f'<p style="margin:0;font-size:12.5px;line-height:1.7;color:#E2E8F0;white-space:pre-wrap;word-break:break-all;">{esc(b["text"])}</p></section>'
            )
        elif bt == "raw_html":
            out.append(f'<section style="margin:22px 0;">{b["html"]}</section>')
        elif bt == "p":
            for seg in _quote_safe_cut(b["text"], 115):
                out.append(f'<p style="{body_css}">{inline(seg)}</p>')

    out.append(_render_refs(refs, "#CBD5E1", "#10171B", "#64748B"))

    q_final = question or "对于这项新变化，你最关注哪一个落地细节？"
    out.append(
        f'<section data-wx-footer="1" style="margin-top:28px;padding:15px 16px;background:#10171B;color:#FFFFFF;border-radius:4px;">'
        f'<p style="margin:0 0 6px 0;font-family:{MONO_STACK};font-size:11px;font-weight:800;color:#B9FA58;letter-spacing:1.5px;">OPEN SIGNAL · 讨论</p>'
        f'<p style="margin:0;font-size:15.5px;line-height:1.72;color:#FFFFFF;font-weight:600;text-align:left;">{esc(q_final)}</p></section>'
    )

    return (
        f'<section style="max-width:677px;margin:0 auto;font-family:{SANS_STACK};word-break:break-word;">'
        + "".join(out)
        + "</section>",
        {"punctuation_fixes": fixes, "footnotes_count": len(refs), "h2_count": h2_count},
    )


# ==============================================================================
# 5. YANLING HEADLINE #3: `policy_digest` (决策简报 · 财新/经济学人双栏矩阵风)
# ==============================================================================
def _split_matrix_item(raw_item: str, idx: int) -> tuple[str, str]:
    """Split a list item like '**打破慢周期。** 过去新兴行业...' into (Left Matrix Key, Right Detail)."""
    m_bold = re.match(r"^\*\*(.+?)\*\*[：:。，,\s]*(.+)$", raw_item.strip())
    if m_bold and len(m_bold.group(1)) <= 22:
        lbl = m_bold.group(1).rstrip("。：:，,")
        return f"0{idx}　{lbl}", m_bold.group(2).strip()
    m_colon = re.match(r"^([^：:。]{2,16})[：:](.+)$", raw_item.strip())
    if m_colon:
        return f"0{idx}　{m_colon.group(1).strip()}", m_colon.group(2).strip()
    return f"要点 0{idx}", raw_item.strip()


def render_policy_digest(
    markdown_text: str,
    account_name: str,
    article_role: str,
    interaction_question: str,
    aigc_disclosure: bool,
    punct_fn: Callable[[str], tuple[str, int]],
    footnote_fn: Callable[[str], tuple[str, list[tuple[int, str, str]]]],
) -> tuple[str, dict[str, int]]:
    esc = html.escape
    blocks, fixes, refs, question = _parse_structured_blocks(markdown_text, punct_fn, footnote_fn, interaction_question)
    inline = _make_inline_formatter(
        strong_style="color:#B4202A;font-weight:700;border-bottom:1px solid #B4202A;padding-bottom:1px;",
        code_style=f"padding:1px 5px;background:#F4F4F4;color:#B4202A;font-family:{MONO_STACK};font-size:13px;",
        sup_color="#B4202A",
    )

    lead_text = ""
    if blocks and blocks[0]["type"] in ("p", "bold_p") and len(blocks[0]["text"]) <= 150:
        lead_text = blocks.pop(0)["text"]

    acc = esc(account_name or "研灵同学")
    out: list[str] = [
        # Economist Red-Black Heavy Newspaper Masthead
        f'<section style="margin:0 0 18px 0;border-top:8px solid #B4202A;border-bottom:2px solid #161616;padding:9px 0;">'
        f'<table style="width:100%;border-collapse:collapse;margin:0;"><tr>'
        f'<td style="padding:0;font-family:{SERIF_STACK};font-size:20px;font-weight:700;color:#161616;letter-spacing:0.8px;">{acc} ｜ 简报</td>'
        f'<td style="padding:0;text-align:right;font-family:{MONO_STACK};font-size:11px;font-weight:700;color:#B4202A;letter-spacing:1.5px;">POLICY &amp; BRIEF</td>'
        f"</tr></table></section>"
    ]

    if lead_text:
        out.append(
            f'<p style="margin:0 0 24px 0;padding-bottom:16px;border-bottom:1px solid #A9A9A9;font-size:16.5px;line-height:1.82;color:#161616;text-align:left;">'
            f'<strong style="color:#B4202A;font-weight:800;margin-right:8px;">摘要</strong>{esc(lead_text)}</p>'
        )

    h2_count = 0
    fig_no = 0
    body_css = "margin:0 0 18px 0;font-size:16px;line-height:1.86;color:#252525;text-align:left;"

    for b in blocks:
        bt = b["type"]
        if bt == "img":
            fig_no += 1
            cap_txt = _clean_caption(b["alt"])
            top_cap = (
                f'<p style="margin:0 0 7px 0;padding-top:7px;border-top:1px solid #161616;font-size:12.5px;line-height:1.6;color:#494949;text-align:left;">'
                f'<strong style="color:#161616;">图 {fig_no}　</strong>{esc(cap_txt or "资料实拍与图表")}</p>'
            )
            out.append(
                f'<section style="margin:24px 0 26px 0;">{top_cap}'
                f'<img src="{esc(b["src"])}" alt="{esc(cap_txt or "图表")}" style="display:block;width:100%;height:auto;margin:0;" />'
                f"</section>"
            )
        elif bt == "h2":
            h2_count += 1
            clean_t = _strip_leading_cn_num(b["text"]) or b["text"]
            # Unnumbered Horizontal Double-Rule Newspaper Banner
            out.append(
                f'<h2 style="margin:34px 0 16px 0;padding:10px 0;border-top:2px solid #161616;border-bottom:1px solid #A9A9A9;'
                f'font-family:{SERIF_STACK};font-size:19.5px;font-weight:700;color:#161616;line-height:1.42;text-align:left;">'
                f"{inline(clean_t)}</h2>"
            )
        elif bt == "h3":
            out.append(
                f'<h3 style="margin:24px 0 10px 0;font-size:16.5px;font-weight:700;color:#B4202A;line-height:1.45;">'
                f"{inline(b['text'])}</h3>"
            )
        elif bt in ("ul", "ol"):
            # Two-column Dark/Light Policy Matrix Table!
            trs: list[str] = []
            for li_i, it in enumerate(b["items"], 1):
                k_lbl, v_txt = _split_matrix_item(it, li_i)
                trs.append(
                    f"<tr>"
                    f'<td style="width:30%;background:#161616;color:#FFFFFF;padding:11px 10px;border-bottom:1px solid #3A3A3A;'
                    f'font-size:13.5px;font-weight:700;line-height:1.55;vertical-align:top;">{esc(k_lbl)}</td>'
                    f'<td style="width:70%;background:#F9F9F9;color:#252525;padding:11px 12px;border-bottom:1px solid #D4D4D4;'
                    f'font-size:15px;line-height:1.75;vertical-align:top;">{inline(v_txt)}</td>'
                    f"</tr>"
                )
            out.append(
                f'<table style="width:100%;border-collapse:collapse;margin:20px 0 24px 0;border-top:2px solid #161616;">'
                + "".join(trs)
                + "</table>"
            )
        elif bt == "quote":
            out.append(
                f'<section style="margin:24px 0;padding:14px 16px;border-left:4px solid #B4202A;background:#F8F8F8;">'
                f'<p style="margin:0;font-family:{SERIF_STACK};font-size:15.5px;line-height:1.85;color:#333333;text-align:left;">{inline(b["text"])}</p></section>'
            )
        elif bt == "bold_p":
            out.append(
                f'<p style="margin:20px 0;font-size:16.5px;font-weight:700;line-height:1.78;color:#161616;text-align:left;">'
                f'<span style="color:#B4202A;margin-right:6px;">▍</span>{esc(b["text"])}</p>'
            )
        elif bt == "raw_html":
            out.append(f'<section style="margin:22px 0;">{b["html"]}</section>')
        elif bt == "p":
            for seg in _quote_safe_cut(b["text"], 115):
                out.append(f'<p style="{body_css}">{inline(seg)}</p>')

    out.append(_render_refs(refs, "#A9A9A9", "#B4202A", "#555555"))

    q_final = question or "这项政策或趋势落到你所在的专业与行业，你觉得影响最大的是哪一点？"
    out.append(
        f'<section data-wx-footer="1" style="margin-top:28px;border-top:3px solid #B4202A;border-bottom:1px solid #161616;padding:14px 0;">'
        f'<p style="margin:0 0 5px 0;font-size:12px;font-weight:800;color:#B4202A;letter-spacing:1px;">读者研判</p>'
        f'<p style="margin:0;font-size:15.5px;line-height:1.74;color:#161616;font-weight:700;text-align:left;">{esc(q_final)}</p></section>'
    )

    return (
        f'<section style="max-width:677px;margin:0 auto;font-family:{SANS_STACK};word-break:break-word;">'
        + "".join(out)
        + "</section>",
        {"punctuation_fixes": fixes, "footnotes_count": len(refs), "h2_count": h2_count},
    )


# ==============================================================================
# 6. YANLING HEADLINE #4: `blueprint_log` (工程手记 · MIT/少数派蓝图终端风)
# ==============================================================================
def render_blueprint_log(
    markdown_text: str,
    account_name: str,
    article_role: str,
    interaction_question: str,
    aigc_disclosure: bool,
    punct_fn: Callable[[str], tuple[str, int]],
    footnote_fn: Callable[[str], tuple[str, list[tuple[int, str, str]]]],
) -> tuple[str, dict[str, int]]:
    esc = html.escape
    blocks, fixes, refs, question = _parse_structured_blocks(markdown_text, punct_fn, footnote_fn, interaction_question)
    inline = _make_inline_formatter(
        strong_style="background:#DDEBFC;color:#173D72;font-weight:700;padding:1px 6px;border-radius:2px;",
        code_style=f"padding:1px 6px;border:1px solid #93B4DF;background:#F0F6FF;color:#173D72;font-family:{MONO_STACK};font-size:13px;",
        sup_color="#173D72",
    )

    lead_text = ""
    if blocks and blocks[0]["type"] in ("p", "bold_p") and len(blocks[0]["text"]) <= 150:
        lead_text = blocks.pop(0)["text"]

    acc = esc(account_name or "研灵同学")
    out: list[str] = [
        # Hollow 2px Engineering Nameplate
        f'<section style="margin:0 0 16px 0;border:2px solid #173D72;padding:10px 12px;">'
        f'<table style="width:100%;border-collapse:collapse;margin:0;"><tr>'
        f'<td style="padding:0;font-size:13.5px;font-weight:800;color:#173D72;letter-spacing:0.8px;">{acc}</td>'
        f'<td style="padding:0;text-align:right;font-family:{MONO_STACK};font-size:11.5px;font-weight:700;color:#173D72;">[ FIELD NOTES ]</td>'
        f"</tr></table></section>"
    ]

    if lead_text:
        out.append(
            f'<section style="margin:0 0 24px 0;border:1px dashed #3866A3;background:#F7FAFF;padding:14px 16px;">'
            f'<p style="margin:0 0 6px 0;font-family:{MONO_STACK};font-size:11px;font-weight:700;color:#173D72;letter-spacing:1px;">[ ABSTRACT / 核心切口 ]</p>'
            f'<p style="margin:0;font-size:16px;line-height:1.78;color:#173D72;font-weight:600;text-align:left;">{esc(lead_text)}</p>'
            f"</section>"
        )

    h2_count = 0
    fig_no = 0
    body_css = "margin:0 0 18px 0;font-size:16px;line-height:1.85;color:#202C3B;text-align:left;"

    for b in blocks:
        bt = b["type"]
        if bt == "img":
            fig_no += 1
            cap_txt = _clean_caption(b["alt"]) or "技术现场与原始记录"
            out.append(
                f'<section style="margin:24px 0 26px 0;">'
                f'<section style="border:1px solid #173D72;padding:0;">'
                f'<img src="{esc(b["src"])}" alt="{esc(cap_txt)}" style="display:block;width:100%;height:auto;margin:0;" /></section>'
                f'<p style="margin:0;background:#102238;color:#DBEAFE;padding:8px 11px;font-family:{MONO_STACK};font-size:12px;line-height:1.6;text-align:left;">'
                f"&gt; fig_0{fig_no}　{esc(cap_txt)}</p></section>"
            )
        elif bt == "h2":
            h2_count += 1
            clean_t = _strip_leading_cn_num(b["text"]) or b["text"]
            # Two-tier [ 01 / SECTION ] Full-width Index Bar + Left-Bordered Chapter Pod
            out.append(
                f'<section style="margin:32px 0 16px 0;">'
                f'<p style="margin:0;background:#DDEBFC;color:#173D72;padding:6px 10px;font-family:{MONO_STACK};font-size:11.5px;font-weight:700;letter-spacing:1px;">'
                f"[ 0{h2_count} / SECTION ]</p>"
                f'<h2 style="margin:0;background:#F8FAFC;border-left:4px solid #173D72;border-bottom:1px solid #CBD5E1;padding:10px 12px;font-size:18.5px;font-weight:800;color:#102238;line-height:1.42;">'
                f"{inline(clean_t)}</h2></section>"
            )
        elif bt == "h3":
            out.append(
                f'<h3 style="margin:24px 0 10px 0;font-family:{MONO_STACK};font-size:16px;font-weight:700;color:#173D72;">'
                f"// {inline(b['text'])}</h3>"
            )
        elif bt in ("ul", "ol"):
            rows = "".join(
                f'<p style="margin:0 0 10px 0;font-size:15.5px;line-height:1.8;color:#202C3B;text-align:left;">'
                f'<span style="color:#173D72;font-family:{MONO_STACK};font-weight:700;margin-right:8px;">[0{li_i}]</span>{inline(it)}</p>'
                for li_i, it in enumerate(b["items"], 1)
            )
            out.append(
                f'<section style="margin:18px 0 22px 0;border:1px solid #3866A3;background:#F8FBFF;padding:14px 15px 6px 15px;">'
                f'<p style="margin:0 0 10px 0;font-family:{MONO_STACK};font-size:11.5px;font-weight:800;color:#173D72;letter-spacing:1px;">CHECKLIST · 核心拆解清单</p>'
                f"{rows}</section>"
            )
        elif bt == "quote":
            out.append(
                f'<section style="margin:22px 0;padding:13px 15px;border:1px dashed #3866A3;background:#F8FBFF;">'
                f'<p style="margin:0;font-size:15px;line-height:1.8;color:#334E68;text-align:left;">{inline(b["text"])}</p></section>'
            )
        elif bt == "bold_p":
            out.append(
                f'<p style="margin:20px 0;padding:10px 12px;border-left:4px solid #173D72;background:#EBF3FE;font-size:16px;font-weight:700;line-height:1.74;color:#102238;text-align:left;">'
                f"{esc(b['text'])}</p>"
            )
        elif bt == "code":
            out.append(
                f'<section style="margin:22px 0;padding:14px;background:#102238;border:1px solid #173D72;font-family:{MONO_STACK};">'
                f'<p style="margin:0;font-size:12.5px;line-height:1.7;color:#DBEAFE;white-space:pre-wrap;word-break:break-all;">{esc(b["text"])}</p></section>'
            )
        elif bt == "raw_html":
            out.append(f'<section style="margin:22px 0;">{b["html"]}</section>')
        elif bt == "p":
            for seg in _quote_safe_cut(b["text"], 115):
                out.append(f'<p style="{body_css}">{inline(seg)}</p>')

    out.append(_render_refs(refs, "#93B4DF", "#173D72", "#52667A"))

    q_final = question or "如果把这个方案放到你的实际学习或工作场景里，你会先从哪一步试起？"
    out.append(
        f'<section data-wx-footer="1" style="margin-top:26px;border:2px solid #173D72;background:#F7FAFF;padding:14px 16px;">'
        f'<p style="margin:0 0 5px 0;font-family:{MONO_STACK};font-size:11px;font-weight:800;color:#173D72;letter-spacing:1.2px;">[ OPEN LOG · 交流 ]</p>'
        f'<p style="margin:0;font-size:15.5px;line-height:1.74;color:#102238;font-weight:600;text-align:left;">{esc(q_final)}</p></section>'
    )

    return (
        f'<section style="max-width:677px;margin:0 auto;font-family:{SANS_STACK};word-break:break-word;">'
        + "".join(out)
        + "</section>",
        {"punctuation_fixes": fixes, "footnotes_count": len(refs), "h2_count": h2_count},
    )


LAYOUT_RENDERERS: dict[str, Callable[..., tuple[str, dict[str, int]]]] = {
    "film_archive": render_film_archive,
    "rouge_cover": render_rouge_cover,
    "city_pocket": render_city_pocket,
    "signal_lab": render_signal_lab,
    "policy_digest": render_policy_digest,
    "blueprint_log": render_blueprint_log,
}
