from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

from src.config import DEFAULT_COVER_PATH


def ensure_default_cover(target_path: Path = DEFAULT_COVER_PATH, force: bool = False) -> Path:
    """Generate a clean editorial 900x383 (2.35:1) WeChat default cover image."""
    if target_path.exists() and not force:
        return target_path

    target_path.parent.mkdir(parents=True, exist_ok=True)
    width, height = 900, 383
    img = Image.new("RGB", (width, height), (15, 23, 42))
    draw = ImageDraw.Draw(img)

    # Smooth horizontal-diagonal gradient background (deep slate -> royal indigo)
    for x in range(width):
        ratio = x / width
        r = int(17 + ratio * 30)
        g = int(28 + ratio * 52)
        b = int(58 + ratio * 108)
        draw.line([(x, 0), (x, height)], fill=(r, g, b))

    # Subtle editorial geometric accents
    draw.ellipse([640, -90, 980, 250], outline=(96, 165, 250), width=2)
    draw.ellipse([690, -40, 950, 220], outline=(59, 130, 246), width=1)
    draw.rounded_rectangle([48, 42, 852, 341], radius=18, outline=(96, 165, 250), width=2)
    draw.rectangle([84, 96, 92, 286], fill=(56, 189, 248))

    # Load Windows Chinese font if available, else fallback gracefully
    font_large = None
    font_sub = None
    for font_candidate in (
        "C:/Windows/Fonts/msyhbd.ttc",
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
    ):
        if Path(font_candidate).exists():
            try:
                font_large = ImageFont.truetype(font_candidate, 44)
                font_sub = ImageFont.truetype(font_candidate, 22)
                break
            except Exception:
                continue

    if font_large and font_sub:
        draw.text((118, 122), "深度观察 · 原创专栏", fill=(248, 250, 252), font=font_large)
        draw.text((120, 198), "热点母题研判  |  真实生活账单  |  独立人文视角", fill=(186, 230, 253), font=font_sub)
        draw.text((120, 250), "WECHAT MATRIX EDITORIAL WORKBENCH", fill=(148, 163, 184), font=font_sub)
    else:
        draw.text((118, 155), "WECHAT MATRIX ORIGINAL COLUMN", fill=(248, 250, 252))

    img.save(target_path, format="JPEG", quality=92)
    return target_path


if __name__ == "__main__":
    p = ensure_default_cover(force=True)
    print(f"Generated cover: {p} ({p.stat().st_size} bytes)")
