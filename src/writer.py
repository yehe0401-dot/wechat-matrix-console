from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from src.config import get_agy_model, get_agy_path, get_gemini_api_key, get_gemini_model, get_writer_engine


class ArticleDraftOut(BaseModel):
    title: str = Field(description="符合该公众号读者胃口的高打开率标题（拒绝文不对题的低俗标题党，16-28字）")
    digest: str = Field(description="微信卡片导语摘要，35-55字，直接点出读者最关心的利益点或情绪痛点")
    markdown: str = Field(description="1200-1800字原创正文 Markdown，前三句抓人防跳出，中段有料保完读率，不含一级标题 #")


BANNED_PHRASES: list[tuple[str, str]] = [
    ("总而言之，", ""),
    ("总而言之", ""),
    ("综上所述，", ""),
    ("综上所述", ""),
    ("值得注意的是，", ""),
    ("值得注意的是", ""),
    ("是一把双刃剑", "既有红利也有代价"),
    ("双刃剑", "两面性"),
    ("让我们拭目以待", "时间会给出答案"),
    ("拭目以待", "看后续落地"),
    ("在这个快节奏的时代，", ""),
    ("在这个信息爆炸的时代，", ""),
    ("不难发现，", ""),
    ("毋庸置疑，", ""),
]


def scrub_ai_cliches(text: str) -> str:
    out = text
    for bad, rep in BANNED_PHRASES:
        out = out.replace(bad, rep)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()


def cook_dish_for_window(
    topics: list[dict[str, Any]],
    account: dict[str, Any],
    chosen_ingredients: list[str] | None = None,
    cooking_angle: str = "",
    chef_note: str = "",
    article_role: str = "main",
) -> dict[str, str]:
    """Cook an article for a specific Serving Window (WeChat account) using Manager-picked ingredients & method."""
    if not topics:
        raise ValueError("至少需要选择一份食材下锅")

    all_themes: list[str] = []
    auto_ingredients: list[str] = []
    voices_blocks: list[str] = []
    topic_titles = [t["title"] for t in topics]

    for t in topics:
        for tag in t.get("themes", []):
            if tag not in all_themes:
                all_themes.append(tag)
        for ing in t.get("main_ingredients", []):
            auto_ingredients.append(ing)
        sv = t.get("seasoning_voices") or {}
        if sv:
            voices_blocks.append(
                f"- [{t['title'][:16]}] 共鸣声：{sv.get('pro', '')} | 争议声：{sv.get('con', '')} | 痛点：{sv.get('pain_point', '')}"
            )
        elif t.get("comment_summary"):
            voices_blocks.append(f"- [{t['title'][:16]}] 舆论情绪：{t['comment_summary']}")

    final_ingredients = chosen_ingredients if chosen_ingredients else auto_ingredients
    if not final_ingredients:
        final_ingredients = [t.get("fact_summary") or t["title"] for t in topics]

    if not cooking_angle:
        first_angles = topics[0].get("cooking_angles") or []
        if first_angles:
            cooking_angle = f"{first_angles[0].get('name', '')}（{first_angles[0].get('desc', '')}）"
        else:
            cooking_angle = "生活账单纪实切入"

    role_label = "副稿" if article_role == "sub" else "主稿"
    role_rule = (account.get("sub_article_rule") if article_role == "sub" else account.get("main_article_rule")) or ""
    audience_profile = (account.get("audience_profile") or "").strip()
    region_focus = (account.get("region_focus") or "").strip()
    custom_prompt = (account.get("prompt_template") or "").strip()

    recipe_summary = (
        f"[{role_label}] 素材 ({len(topics)}条)：{' + '.join(t[:16] for t in topic_titles)} | "
        f"切入角度：{cooking_angle[:26]}"
        + (f" | 地域：{region_focus}" if region_focus else "")
        + (f" | 补充要求：{chef_note[:24]}" if chef_note else "")
    )

    ing_bullet_str = "\n".join(f"  * {x}" for x in final_ingredients)
    voice_bullet_str = "\n".join(f"  {x}" for x in voices_blocks) or "  * 普通读者最关注现实生活成本与个体选择空间"

    extra_blocks = []
    if audience_profile:
        extra_blocks.append(f"- 粉丝群体倾向（务必据此调整语气与切入点）：{audience_profile}")
    if region_focus:
        extra_blocks.append(f"- 地域偏好（适当结合该地域生活场景、消费体感或城市语境）：{region_focus}")
    if role_rule:
        extra_blocks.append(f"- 本篇{role_label}策略：{role_rule}")
    if custom_prompt:
        extra_blocks.append(f"- 账号专属生成提示词（高优先级执行）：\n{custom_prompt}")
    extra_str = ("\n" + "\n".join(extra_blocks)) if extra_blocks else ""

    prompt = f"""你现在是公众号『{account['name']}』的资深主笔，请根据主编选定的热点素材与切入角度撰写一篇原创推文（定位：{role_label}）。
重要：不要调用任何工具，不要读写任何文件，直接按 JSON Schema 输出结果。

【本公众号定位】
- 账号名称：{account['name']}
- 文风与人设：{account.get('persona') or '观点鲜明、接地气、算得清生活账'}
- 偏好母题：{', '.join(account.get('preferred_themes') or [])}{extra_str}

【本次写作素材】
- 关联选题：{' / '.join(topic_titles)}
- 核心事实与数据要点：
{ing_bullet_str}
- 舆论观点与读者痛点：
{voice_bullet_str}
- 指定切入角度：{cooking_angle}
- 补充要求：{chef_note or '无额外要求，保持账号一贯水准'}

【写作要求】
1. 压低前屏跳出率：前 3 句话严禁宏大背景铺垫，直接抛出最抓人的具体数字、反差细节或生活现场。
2. 保证完读率（{'800–1200字轻快好读' if article_role == 'sub' else '1200–1800字深度展开'}）：中段把核心事实与正反观点拆透，短段落（每段不超过 3~4 句），穿插 2~3 个有吸引力的 `## 小标题` 和 1~2 处 `> 金句引用`，关键数字用 `**加粗**`。
3. 严禁 AI 套话：不要出现“总而言之、综上所述、值得注意的是、是一把双刃剑、让我们拭目以待、在这个快节奏的时代、不难发现、毋庸置疑”，不要在正文首行重复 `# 标题`，更不要在正文末尾加任何系统说明或 API 提示。
"""

    engine = get_writer_engine()
    if engine == "local":
        return _fallback_cook(topics, account, final_ingredients, voices_blocks, cooking_angle, chef_note, recipe_summary)

    if engine == "agy":
        return _cook_with_agy(prompt, topic_titles[0], recipe_summary)

    # engine == "gemini"
    api_key = get_gemini_api_key()
    if not api_key:
        raise RuntimeError("当前写作引擎为 Gemini API，但尚未配置 GEMINI_API_KEY。请在左下角设置填入密钥，或切换为 Antigravity CLI (agy)。")

    client = genai.Client(api_key=api_key)
    model_name = get_gemini_model()
    resp = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ArticleDraftOut,
            temperature=0.72,
        ),
    )
    data = json.loads(resp.text or "{}")
    md_body = scrub_ai_cliches(data.get("markdown") or "")
    if not md_body:
        raise RuntimeError("Gemini API 未返回有效正文，请稍后重试")
    return {
        "title": scrub_ai_cliches((data.get("title") or topic_titles[0])[:48]),
        "digest": scrub_ai_cliches((data.get("digest") or "")[:110]),
        "markdown": md_body,
        "recipe_note": recipe_summary,
        "mode": "gemini",
    }


def _agy_article_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "title": {"type": "string", "description": "高打开率标题（16-28字，不标题党）"},
            "digest": {"type": "string", "description": "微信卡片摘要（35-55字）"},
            "markdown": {"type": "string", "description": "1200-1800字原创正文 Markdown，不含一级标题 #，不含任何系统说明"},
        },
        "required": ["title", "digest", "markdown"],
    }


def _friendly_agy_error(raw: str) -> str:
    low = (raw or "").lower()
    if "authentication required" in low or "not authenticated" in low or "login" in low:
        return "Antigravity CLI (agy) 尚未登录：请新开一个 PowerShell 运行 `agy` 并完成 Google 账号登录后再试。"
    if "quota" in low or "rate limit" in low or "limit reached" in low:
        return f"Antigravity 订阅额度已达上限或被限频：{raw.strip()[:180]}"
    return (raw or "agy 执行失败").strip()[:280]


def run_agy_stream_prompt(prompt: str, schema: dict[str, Any] | None = None, timeout_sec: int = 180) -> dict[str, Any]:
    """Run Antigravity CLI (agy) non-interactively via stream-json stdin/stdout using cached subscription auth."""
    agy_bin = get_agy_path()
    if not agy_bin:
        raise RuntimeError("未找到 Antigravity CLI (agy)，请确认已安装 C:\\Users\\...\\AppData\\Local\\agy\\bin\\agy.exe")

    cmd = [
        agy_bin,
        "--input-format", "stream-json",
        "--output-format", "stream-json",
        "--print-timeout", f"{timeout_sec}s",
    ]
    model = get_agy_model()
    if model:
        cmd.extend(["--model", model])

    schema_path = None
    try:
        if schema:
            fd, schema_path = tempfile.mkstemp(prefix="agy_schema_", suffix=".json")
            with os.fdopen(fd, "w", encoding="utf-8") as fp:
                json.dump(schema, fp, ensure_ascii=False)
            cmd.extend(["--json-schema", schema_path])

        stdin_payload = json.dumps({"event": "user", "message": {"content": prompt}}, ensure_ascii=False) + "\n"
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        proc = subprocess.run(
            cmd,
            input=stdin_payload,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec + 20,
            env=env,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"Antigravity CLI (agy) 响应超时（超过 {timeout_sec} 秒）") from exc
    finally:
        if schema_path:
            try:
                Path(schema_path).unlink(missing_ok=True)
            except Exception:
                pass

    last_result = None
    for line in (proc.stdout or "").splitlines():
        s = line.strip()
        if not s.startswith("{"):
            continue
        try:
            evt = json.loads(s)
        except Exception:
            continue
        if evt.get("event") == "result" and isinstance(evt.get("result"), dict):
            last_result = evt["result"]

    if not last_result:
        err_text = (proc.stderr or proc.stdout or f"exit code {proc.returncode}").strip()
        raise RuntimeError(_friendly_agy_error(err_text))

    if last_result.get("status") != "SUCCESS":
        raise RuntimeError(_friendly_agy_error(last_result.get("error") or proc.stderr or last_result.get("status", "ERROR")))

    return last_result


def _cook_with_agy(prompt: str, fallback_title: str, recipe_summary: str) -> dict[str, str]:
    result = run_agy_stream_prompt(prompt, schema=_agy_article_schema(), timeout_sec=180)
    data = result.get("structured_output")
    if not isinstance(data, dict):
        raw_resp = (result.get("response") or "").strip()
        if raw_resp.startswith("```"):
            raw_resp = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_resp, flags=re.S).strip()
        data = json.loads(raw_resp or "{}")

    md_body = scrub_ai_cliches(str(data.get("markdown") or ""))
    if not md_body:
        raise RuntimeError("Antigravity CLI (agy) 未返回有效正文，请重试")
    return {
        "title": scrub_ai_cliches(str(data.get("title") or fallback_title)[:48]),
        "digest": scrub_ai_cliches(str(data.get("digest") or "")[:110]),
        "markdown": md_body,
        "recipe_note": recipe_summary,
        "mode": "agy",
    }


def _fallback_cook(
    topics: list[dict[str, Any]],
    account: dict[str, Any],
    ingredients: list[str],
    voices: list[str],
    cooking_angle: str,
    chef_note: str,
    recipe_summary: str,
) -> dict[str, str]:
    lead_title = topics[0]["title"][:18]
    combo_suffix = f"等{len(topics)}条热点串联解读" if len(topics) > 1 else "背后的真实账本"
    title = f"从「{lead_title}」聊起：成年人最清醒的选择都在{combo_suffix}"
    digest = f"围绕「{cooking_angle[:18]}」拆解核心事实与普通人的现实关切，写清关键取舍。"
    ing_md = "\n".join(f"- {x}" for x in ingredients[:5])
    voice_md = "\n\n".join(voices[:2]) if voices else "大家真正计较的从来不是宏大概念，而是落到自己头上的生活性价比。"

    md = (
        f"先看今天最值得留意的几组核心事实与现场细节——这也是话题一出来，评论区立刻吵起来的原因：\n\n"
        f"{ing_md}\n\n"
        f"## 为什么大家对这件事反应这么大？\n\n"
        f"从**「{account['name']}」**一直关注的视角来看，这次选取的切入角度是**「{cooking_angle}」**" + (f"（重点：{chef_note}）" if chef_note else "") + "。\n\n"
        f"> {voice_md}\n\n"
        f"我身边有位朋友前两天刚算过一笔类似的账。以前总怕被同龄人落下，硬着头皮去凑那些又贵又不划算的热闹；后来把虚头巴脑的面子开支砍掉一半，换成手头实打实的现金流和陪家人的轻松周末，整个人反而踏实多了。\n\n"
        f"## 两条可以直接照着做的建议\n\n"
        f"1. **先护住自己的核心基本盘**：不管外面风向怎么吹，算清自己的时间成本和兜底底线永远排在第一位。\n"
        f"2. **拒绝为别人的眼光买高溢价单**：日子是自己关起门来过的，适不适合自己，自己心里最清楚。"
    )
    return {
        "title": title,
        "digest": digest,
        "markdown": scrub_ai_cliches(md),
        "recipe_note": recipe_summary,
        "mode": "local_fallback",
    }


# Backwards-compatible single-topic wrapper
def write_original_article(topic: dict[str, Any], account: dict[str, Any], custom_angle: str = "") -> dict[str, str]:
    return cook_dish_for_window([topic], account, cooking_angle=custom_angle)
