"""Zero-cost local WeChat 900x383 (2.35:1) cover generator with strict 383x383 centered safe zone.
Prefers SIL Open Font License Noto Sans SC (100% free commercial font) installed on the host."""
from __future__ import annotations

import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from src.config import DEFAULT_COVER_PATH
from src.formatter import THEMES

# Prefer SIL Open Font License free commercial fonts first (zero font copyright risk)
FONT_BOLD_CANDIDATES = (
    "C:/Windows/Fonts/Noto Sans SC Bold (TrueType).otf",
    "C:/Windows/Fonts/NotoSansSC-VF.ttf",
    "C:/Windows/Fonts/Noto Sans SC Medium (TrueType).otf",
    "C:/Windows/Fonts/msyhbd.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
)
FONT_REG_CANDIDATES = (
    "C:/Windows/Fonts/Noto Sans SC Medium (TrueType).otf",
    "C:/Windows/Fonts/Noto Sans SC (TrueType).otf",
    "C:/Windows/Fonts/NotoSansSC-VF.ttf",
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)


def _hex_to_rgb(hex_color: str, fallback: tuple[int, int, int]) -> tuple[int, int, int]:
    s = (hex_color or "").strip().lstrip("#")
    if len(s) != 6:
        return fallback
    try:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except ValueError:
        return fallback


def _load_font(candidates: tuple[str, ...], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for cand in candidates:
        if Path(cand).exists():
            try:
                return ImageFont.truetype(cand, size)
            except Exception:
                continue
    return ImageFont.load_default()


_NO_START_CHARS = set("，。、：；！？,.:;!?）)】》」』”’+-")


def _wrap_cjk(text: str, max_chars_per_line: int, max_lines: int = 3) -> list[str]:
    raw = (text or "").strip()
    if not raw:
        return ["深度观察"]
    # Respect caller-supplied explicit line breaks first
    if "\n" in raw:
        explicit = [ln.strip() for ln in raw.splitlines() if ln.strip()]
        if explicit:
            return explicit[:max_lines]
    clean = " ".join(raw.split())
    lines: list[str] = []
    cur = ""
    width_units = 0.0
    i = 0
    while i < len(clean):
        ch = clean[i]
        w = 1.0 if ord(ch) > 127 else 0.56
        if width_units + w > max_chars_per_line and cur:
            # Avoid starting next line with punctuation or '+' (e.g., "A+" or "，苏州")
            if ch in _NO_START_CHARS:
                if ch in ("，", ",", "、", "：", ":"):
                    lines.append(cur)
                    cur = ""
                    width_units = 0.0
                    i += 1
                    continue
                if cur[-1].isalnum() and ch == "+":
                    # Move trailing token char + '+' together to next line
                    tail = cur[-1]
                    cur = cur[:-1].rstrip("，,、 ")
                    lines.append(cur)
                    cur = tail + ch
                    width_units = 1.12
                    i += 1
                    if len(lines) >= max_lines - 1:
                        break
                    continue
            lines.append(cur.rstrip("，,、"))
            cur = ch.lstrip("，,、 ")
            width_units = (1.0 if ord(cur) > 127 else 0.56) if cur else 0.0
            i += 1
            if len(lines) >= max_lines - 1:
                break
        else:
            cur += ch
            width_units += w
            i += 1
    rest = clean[i:]
    if rest:
        rem = (cur + rest).lstrip("，,、 ")
        trimmed = ""
        wu = 0.0
        for ch in rem:
            w = 1.0 if ord(ch) > 127 else 0.56
            if wu + w > max_chars_per_line - 1.0:
                trimmed += "…"
                break
            trimmed += ch
            wu += w
        lines.append(trimmed)
    elif cur:
        lines.append(cur)
    return [ln for ln in lines if ln][:max_lines]


def generate_article_cover(
    title: str,
    account_name: str,
    target_path: Path,
    theme_key: str = "ocean_blue",
    subtitle: str = "原创专栏 · 深度观察",
    bg_image_path: Path | None = None,
) -> Path:
    """Render a crisp 900x383 (2.35:1) cover with ALL focal typography inside the centered 383x383 safe square."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    theme = THEMES.get(theme_key, THEMES["ocean_blue"])
    c1 = _hex_to_rgb(theme.get("cover_bg1", "#1F3347"), (31, 51, 71))
    c2 = _hex_to_rgb(theme.get("cover_bg2", "#35536E"), (53, 83, 110))
    accent = _hex_to_rgb(theme.get("cover_accent", "#93C5DF"), (147, 197, 223))

    W, H = 900, 383
    ring_col = (
        min(255, int(c2[0] + (accent[0] - c2[0]) * 0.35)),
        min(255, int(c2[1] + (accent[1] - c2[1]) * 0.35)),
        min(255, int(c2[2] + (accent[2] - c2[2]) * 0.35)),
    )
    if bg_image_path and Path(bg_image_path).exists():
        from PIL import ImageEnhance
        src = Image.open(bg_image_path).convert("RGB")
        sw, sh = src.size
        target_r = W / H
        if (sw / sh) < target_r:
            nh = int(sw / target_r)
            top = max(0, (sh - nh) // 2)
            cropped = src.crop((0, top, sw, top + nh))
        else:
            nw = int(sh * target_r)
            left = max(0, (sw - nw) // 2)
            cropped = src.crop((left, 0, left + nw, sh))
        bg = ImageEnhance.Brightness(cropped.resize((W, H), Image.Resampling.LANCZOS)).enhance(0.56)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        od.rounded_rectangle([266, 30, 634, H - 30], radius=18, fill=(20, 28, 38, 198), outline=(*accent, 235), width=2)
        od.rounded_rectangle([W // 2 - 28, 52, W // 2 + 28, 57], radius=3, fill=(*accent, 255))
        img = Image.alpha_composite(bg.convert("RGBA"), ov).convert("RGB")
        draw = ImageDraw.Draw(img)
    else:
        img = Image.new("RGB", (W, H), c1)
        draw = ImageDraw.Draw(img)

        # Diagonal editorial gradient
        for y in range(H):
            ry = y / H
            r = int(c1[0] + (c2[0] - c1[0]) * ry)
            g = int(c1[1] + (c2[1] - c1[1]) * ry)
            b = int(c1[2] + (c2[2] - c1[2]) * ry)
            draw.line([(0, y), (W, y)], fill=(r, g, b))

        # Subtle decorative geometry on outer wings (0..258 & 642..900) so 2.35:1 looks lush while 1:1 stays pure
        draw.ellipse([-90, -70, 210, 230], outline=ring_col, width=2)
        draw.ellipse([-45, -25, 165, 185], outline=ring_col, width=1)
        draw.ellipse([700, 140, 1020, 460], outline=ring_col, width=2)
        draw.ellipse([745, 185, 975, 415], outline=ring_col, width=1)
        draw.rounded_rectangle([24, 22, W - 24, H - 22], radius=16, outline=ring_col, width=1)

        # Centered 383x383 safe zone card backdrop (x: 258..642)
        safe_x1, safe_x2 = 266, 634
        safe_fill = (
            max(0, int(c1[0] * 0.86)),
            max(0, int(c1[1] * 0.86)),
            max(0, int(c1[2] * 0.86)),
        )
        draw.rounded_rectangle([safe_x1, 30, safe_x2, H - 30], radius=18, fill=safe_fill, outline=accent, width=2)

        # Top accent bar inside safe square
        draw.rounded_rectangle([W // 2 - 28, 52, W // 2 + 28, 57], radius=3, fill=accent)

    font_tag = _load_font(FONT_REG_CANDIDATES, 17)
    font_title = _load_font(FONT_BOLD_CANDIDATES, 32)
    font_sub = _load_font(FONT_REG_CANDIDATES, 15)

    # Account pill centered at top of safe square
    acc_txt = (account_name or "原创专栏")[:10]
    acc_box = draw.textbbox((0, 0), acc_txt, font=font_tag)
    acc_w = acc_box[2] - acc_box[0]
    draw.text(((W - acc_w) / 2, 72), acc_txt, fill=accent, font=font_tag)

    # Wrapped focal title strictly inside 340px centered width (max 9 CJK chars/line, 3 lines)
    lines = _wrap_cjk(title, max_chars_per_line=9, max_lines=3)
    line_h = 46
    total_h = len(lines) * line_h
    start_y = 116 + max(0, (158 - total_h) // 2)
    for idx, line in enumerate(lines):
        bb = draw.textbbox((0, 0), line, font=font_title)
        lw = bb[2] - bb[0]
        draw.text(((W - lw) / 2, start_y + idx * line_h), line, fill=(248, 250, 252), font=font_title)

    # Bottom hairline + subtle subtitle inside safe square
    draw.line([(W // 2 - 70, 306), (W // 2 + 70, 306)], fill=ring_col, width=1)
    sub_txt = (subtitle or "原创专栏 · 深度观察")[:16]
    sub_box = draw.textbbox((0, 0), sub_txt, font=font_sub)
    sub_w = sub_box[2] - sub_box[0]
    draw.text(((W - sub_w) / 2, 318), sub_txt, fill=accent, font=font_sub)

    img.save(target_path, format="JPEG", quality=92)
    return target_path


def generate_square_cover(
    title: str,
    account_name: str,
    target_path: Path,
    theme_key: str = "ocean_blue",
    subtitle: str = "次条精选 · 实时拆解",
    bg_image_path: Path | None = None,
) -> Path:
    """Render a crisp 500x500 (1:1) WeChat secondary article square cover."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    theme = THEMES.get(theme_key, THEMES["ocean_blue"])
    c1 = _hex_to_rgb(theme.get("cover_bg1", "#1F3347"), (31, 51, 71))
    c2 = _hex_to_rgb(theme.get("cover_bg2", "#35536E"), (53, 83, 110))
    accent = _hex_to_rgb(theme.get("cover_accent", "#93C5DF"), (147, 197, 223))

    S = 500
    if bg_image_path and Path(bg_image_path).exists():
        from PIL import ImageEnhance
        src = Image.open(bg_image_path).convert("RGB")
        sw, sh = src.size
        side = min(sw, sh)
        left, top = (sw - side) // 2, (sh - side) // 2
        img = src.crop((left, top, left + side, top + side)).resize((S, S), Image.Resampling.LANCZOS)
        img = ImageEnhance.Brightness(img).enhance(0.55)
        overlay = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        od.rounded_rectangle([36, 36, S - 36, S - 36], radius=22, fill=(20, 28, 38, 196), outline=(*accent, 235), width=2)
        od.rounded_rectangle([S // 2 - 30, 68, S // 2 + 30, 74], radius=3, fill=(*accent, 255))
        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(img)
    else:
        img = Image.new("RGB", (S, S), c1)
        draw = ImageDraw.Draw(img)
        for y in range(S):
            ry = y / S
            draw.line(
                [(0, y), (S, y)],
                fill=(
                    int(c1[0] + (c2[0] - c1[0]) * ry),
                    int(c1[1] + (c2[1] - c1[1]) * ry),
                    int(c1[2] + (c2[2] - c1[2]) * ry),
                ),
            )
        draw.rounded_rectangle([32, 32, S - 32, S - 32], radius=22, outline=accent, width=2)
        draw.rounded_rectangle([S // 2 - 30, 68, S // 2 + 30, 74], radius=3, fill=accent)

    font_tag = _load_font(FONT_REG_CANDIDATES, 20)
    font_title = _load_font(FONT_BOLD_CANDIDATES, 38)
    font_sub = _load_font(FONT_REG_CANDIDATES, 18)

    acc_txt = (account_name or "原创专栏")[:12]
    ab = draw.textbbox((0, 0), acc_txt, font=font_tag)
    draw.text(((S - (ab[2] - ab[0])) / 2, 92), acc_txt, fill=accent, font=font_tag)

    lines = _wrap_cjk(title, max_chars_per_line=9, max_lines=3)
    line_h = 56
    start_y = 152 + max(0, (190 - len(lines) * line_h) // 2)
    for idx, ln in enumerate(lines):
        bb = draw.textbbox((0, 0), ln, font=font_title)
        draw.text(((S - (bb[2] - bb[0])) / 2, start_y + idx * line_h), ln, fill=(252, 250, 245), font=font_title)

    draw.line([(S // 2 - 80, 382), (S // 2 + 80, 382)], fill=accent, width=1)
    sub_txt = (subtitle or "次条精选")[:16]
    sb = draw.textbbox((0, 0), sub_txt, font=font_sub)
    draw.text(((S - (sb[2] - sb[0])) / 2, 400), sub_txt, fill=accent, font=font_sub)

    img.save(target_path, format="JPEG", quality=93)
    return target_path


def ensure_default_cover(target_path: Path = DEFAULT_COVER_PATH, force: bool = False) -> Path:
    """Generate default 900x383 cover image if missing."""
    if target_path.exists() and not force:
        return target_path
    return generate_article_cover(
        title="热点母题研判与真实生活账单",
        account_name="微信矩阵工作台",
        target_path=target_path,
        theme_key="ocean_blue",
        subtitle="独立人文视角 · 深度观察",
    )


if __name__ == "__main__":
    p = ensure_default_cover(force=True)
    print(f"Generated cover: {p} ({p.stat().st_size} bytes)")
