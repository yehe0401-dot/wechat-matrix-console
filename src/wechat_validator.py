"""Zero-dependency WeChat Official Account HTML Sanitizer Validator.
Adapted from Greatbeing/wechat-layout (MIT License) against WeChat's 4-stage HTML sanitizer rules
(《微信公众平台编辑器插件开发规范》). Ensures FAIL=0 before pushing or copying to mp.weixin.qq.com.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser
from typing import Any

VOID_TAGS = {"br", "img", "hr", "meta", "link", "input", "source", "wbr", "area", "base", "col"}
BLOCK_TAGS = {
    "section", "div", "p", "ul", "ol", "li", "table", "thead", "tbody", "tr",
    "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "pre", "figure", "figcaption",
}
DELETE_TAGS = {"script", "link", "base"}
UNWRAP_TAGS = {"iframe", "video", "audio", "form", "input", "button", "textarea", "object", "marquee"}
WX_HOSTS = ("mmbiz.qpic.cn", "mmecoa.qpic.cn", "wx.qlogo.cn", "res.wx.qq.com")
PLACEHOLDER_RE = re.compile(r"\b(PRIMARY|SECONDARY|ACCENT|TEXTCOLOR|TEXT|MUTED|QBG|QUOTEBG|BORDER)\b")
PX_RE = re.compile(r"^(\d+(?:\.\d+)?)px$")
CALC_BAD = (
    re.compile(r"calc\([^)]*\*"),
    re.compile(r"calc\([^)]*\s[+-]\s"),
    re.compile(r"(?<![\d.])-\d+%"),
)


def _parse_style(style: str):
    for decl in (style or "").split(";"):
        if ":" not in decl:
            continue
        k, v = decl.split(":", 1)
        k, v = k.strip().lower(), v.strip()
        if k and v:
            yield k, v


class _WeChatHTMLChecker(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.issues: list[dict[str, Any]] = []
        self.stack: list[str] = []

    def _add(self, level: str, code: str, line: int, detail: str = "") -> None:
        self.issues.append({"level": level, "code": code, "line": line, "detail": detail})

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        line = self.getpos()[0]
        t = tag.lower()
        adict = {k.lower(): (v or "") for k, v in attrs}

        if t in DELETE_TAGS:
            self._add("FAIL", "F01", line, f"<{t}> forbidden in WeChat body")
        if t in UNWRAP_TAGS:
            self._add("FAIL", "F02", line, f"<{t}> unwrapped by WeChat")
        for k in adict:
            if k.startswith("on"):
                self._add("FAIL", "F03", line, f"event handler {k}")

        if t in BLOCK_TAGS and "span" in self.stack:
            self._add("FAIL", "F13", line, f"block <{t}> nested inside <span>")

        depth = 1 + sum(1 for s in self.stack if s == t)
        if depth > 10:
            self._add("FAIL", "F12", line, f"<{t}> nested >10 levels")

        style = adict.get("style", "")
        for k, v in _parse_style(style):
            if PLACEHOLDER_RE.search(v):
                self._add("FAIL", "F14", line, f"{k}: {v}")
            if k == "position":
                self._add("FAIL", "F04", line, f"position: {v}")
            elif k == "filter":
                self._add("FAIL", "F05", line, f"filter: {v}")
            elif k.startswith("--"):
                self._add("FAIL", "F06", line, f"css var {k}")
            elif k == "text-align" and v.lower() in ("start", "end"):
                self._add("FAIL", "F07", line, f"text-align: {v}")
            elif k in ("width", "min-width"):
                m = PX_RE.match(v)
                if m and float(m.group(1)) > 677:
                    self._add("FAIL", "F08", line, f"{k}: {v} > 677px")
            if any(r.search(v) for r in CALC_BAD):
                self._add("FAIL", "F09", line, f"unsafe calc in {k}: {v}")
            um = re.search(r"url\(\s*[\"']?([^\"')]+)", v)
            if um:
                inner = um.group(1).strip().lower()
                if not any(h in inner for h in WX_HOSTS):
                    self._add("FAIL", "F10", line, f"non-WeChat url() background: {inner[:50]}")

        if t not in VOID_TAGS:
            self.stack.append(t)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i] == t:
                del self.stack[i:]
                break


def validate_wechat_body_html(html_fragment: str) -> dict[str, Any]:
    """Validate an inner WeChat article HTML fragment (#wechatArticleBody) against F01-F14 rules."""
    checker = _WeChatHTMLChecker()
    checker.feed(html_fragment or "")
    fails = [x for x in checker.issues if x["level"] == "FAIL"]
    warns = [x for x in checker.issues if x["level"] == "WARN"]
    return {
        "ok": len(fails) == 0,
        "fail_count": len(fails),
        "warn_count": len(warns),
        "fails": fails,
        "warns": warns,
    }
