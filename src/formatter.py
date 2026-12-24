from __future__ import annotations

import html
import re
import markdown as md_lib

THEMES: dict[str, dict[str, str]] = {
    "ocean_blue": {
        "label": "墨韵深蓝（深度/职场）",
        "primary": "#1d4ed8",
        "bg_soft": "#eff6ff",
        "border": "#93c5fd",
        "text": "#262626",
        "accent_bg": "#dbeafe",
    },
    "coral_warm": {
        "label": "珊瑚暖橙（情感/母婴）",
        "primary": "#e11d48",
        "bg_soft": "#fff1f2",
        "border": "#fda4af",
        "text": "#292524",
        "accent_bg": "#ffe4e6",
    },
    "ink_minimal": {
        "label": "极简雅黑（知乎/人文）",
        "primary": "#18181b",
        "bg_soft": "#f4f4f5",
        "border": "#d4d4d8",
        "text": "#27272a",
        "accent_bg": "#e4e4e7",
    },
    "forest_jade": {
        "label": "松石森绿（生活/养生）",
        "primary": "#0f766e",
        "bg_soft": "#f0fdfa",
        "border": "#5eead4",
        "text": "#1f2937",
        "accent_bg": "#ccfbf1",
    },
}


def markdown_to_wechat_html(markdown_text: str, theme_key: str = "ocean_blue", account_name: str = "") -> str:
    """Convert Markdown to WeChat Official Account compatible inline-CSS HTML."""
    theme = THEMES.get(theme_key, THEMES["ocean_blue"])
    primary = theme["primary"]
    bg_soft = theme["bg_soft"]
    border = theme["border"]
    text_color = theme["text"]

    cleaned = (markdown_text or "").strip()
    # Strip top H1 if writer repeated title at line 1
    cleaned = re.sub(r"^#\s+.+?\n+", "", cleaned, count=1)

    raw_html = md_lib.markdown(
        cleaned,
        extensions=["extra", "nl2br", "sane_lists"],
    )

    # Inject WeChat-compatible inline styles on tags
    raw_html = re.sub(
        r"<h2>(.*?)</h2>",
        lambda m: (
            f'<section style="margin:26px 0 14px 0;padding-left:12px;'
            f'border-left:4px solid {primary};line-height:1.45;">'
            f'<span style="font-size:17px;font-weight:700;color:{primary};letter-spacing:0.5px;">'
            f"{m.group(1)}</span></section>"
        ),
        raw_html,
        flags=re.DOTALL,
    )
    raw_html = re.sub(
        r"<h3>(.*?)</h3>",
        lambda m: (
            f'<p style="margin:20px 0 10px 0;font-size:16px;font-weight:700;color:{text_color};">'
            f'<span style="display:inline-block;width:6px;height:6px;border-radius:50%;'
            f'background:{primary};vertical-align:middle;margin-right:8px;"></span>'
            f"{m.group(1)}</p>"
        ),
        raw_html,
        flags=re.DOTALL,
    )
    raw_html = re.sub(
        r"<blockquote>(.*?)</blockquote>",
        lambda m: (
            f'<section style="margin:18px 0;padding:14px 16px;background:{bg_soft};'
            f'border-radius:8px;border:1px solid {border};color:#4b5563;font-size:14.5px;line-height:1.75;">'
            f"{m.group(1)}</section>"
        ),
        raw_html,
        flags=re.DOTALL,
    )
    raw_html = re.sub(
        r"<p>(.*?)</p>",
        lambda m: (
            f'<p style="margin:0 0 16px 0;font-size:15.5px;line-height:1.85;'
            f'color:{text_color};letter-spacing:0.4px;text-align:justify;">{m.group(1)}</p>'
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
        r"<ul>",
        '<ul style="margin:10px 0 18px 0;padding-left:20px;color:#374151;">',
        raw_html,
    )
    raw_html = re.sub(
        r"<ol>",
        '<ol style="margin:10px 0 18px 0;padding-left:20px;color:#374151;">',
        raw_html,
    )
    raw_html = re.sub(
        r"<li>(.*?)</li>",
        lambda m: (
            f'<li style="margin-bottom:8px;font-size:15px;line-height:1.8;color:{text_color};">'
            f"{m.group(1)}</li>"
        ),
        raw_html,
        flags=re.DOTALL,
    )
    raw_html = re.sub(
        r"<hr\s*/?>",
        f'<section style="margin:24px auto;width:45%;height:1px;background:{border};"></section>',
        raw_html,
    )

    header_badge = ""
    if account_name:
        safe_acc = html.escape(account_name)
        header_badge = (
            f'<section style="margin-bottom:20px;padding:8px 12px;background:{bg_soft};'
            f'border-radius:6px;font-size:12.5px;color:{primary};display:inline-block;">'
            f"✦ {safe_acc} · 原创专栏</section>"
        )

    footer = (
        f'<section style="margin-top:28px;padding-top:14px;border-top:1px dashed {border};'
        f'font-size:12.5px;color:#9ca3af;text-align:center;">'
        f"— 点赞与在看，是最好的共鸣 —</section>"
    )

    wrapper = (
        '<section style="max-width:100%;box-sizing:border-box;padding:6px 4px;'
        'font-family:-apple-system,BlinkMacSystemFont,PingFang SC,Hiragino Sans GB,Microsoft YaHei,sans-serif;">'
        f"{header_badge}{raw_html}{footer}</section>"
    )
    return wrapper


def build_standalone_preview_page(title: str, digest: str, account_name: str, wechat_html: str) -> str:
    """Generate a complete standalone local HTML preview file for DRY_RUN mode."""
    safe_title = html.escape(title)
    safe_digest = html.escape(digest)
    safe_acc = html.escape(account_name)
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{safe_title} - 微信排版预览</title>
</head>
<body style="background:#f3f4f6;margin:0;padding:24px 12px;font-family:-apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif;">
  <div style="max-width:420px;margin:0 auto;background:#ffffff;border-radius:16px;box-shadow:0 10px 30px rgba(0,0,0,0.08);padding:24px 20px;">
    <h1 style="font-size:21px;line-height:1.4;color:#111827;margin:0 0 10px 0;font-weight:700;">{safe_title}</h1>
    <div style="font-size:13px;color:#6b7280;margin-bottom:14px;">
      <span style="color:#576b95;font-weight:600;margin-right:8px;">{safe_acc}</span>
      <span>Dry-Run 本地预览（未群发）</span>
    </div>
    <div style="background:#f9fafb;border-radius:8px;padding:10px 12px;font-size:13px;color:#6b7280;margin-bottom:18px;">
      摘要：{safe_digest}
    </div>
    {wechat_html}
  </div>
</body>
</html>"""
