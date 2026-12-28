"""WeChat Official Account Article Writer (v2.0)
Integrates free MIT open-source editorial rules:
- op7418/Humanizer-zh (MIT): Preservation First + anti-AI structural cliché governance
- MrGeDiao/shuorenhua (MIT): Natural conversational Chinese voice
- Pre-write primary-source deep fetching + 5 formula headline candidates
- Per-account style sample voice cloning + optional benchmark skeleton adaptation
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from src.config import get_agy_model, get_agy_path, get_gemini_api_key, get_gemini_model, get_writer_engine
from src.deep_fetch import enrich_topics_for_writing


class TitleCandidateItem(BaseModel):
    formula: str = Field(description="标题公式标签，如：数字反差 / 痛点提问 / 生活账单 / 情绪共鸣 / 热点借势")
    title: str = Field(description="16-28字高打开率公众号标题，拒绝低俗标题党")


class ArticleDraftOut(BaseModel):
    title: str = Field(description="最推荐的主标题（16-28字）")
    title_candidates: list[TitleCandidateItem] = Field(
        default_factory=list,
        description="5个不同公式的备选标题（含主标题在内共5条，每条写清 formula 与 title）",
    )
    digest: str = Field(description="微信卡片导语摘要，35-55字，直接点出读者最关心的利益点或情绪痛点")
    markdown: str = Field(description="原创正文 Markdown，前三句抓人防跳出，中段有料保完读率，不含一级标题 #")


# Deterministic post-scrubbing for high-frequency AI clichés (complementing structural prompt rules)
BANNED_PHRASES: list[tuple[str, str]] = [
    ("总而言之，", ""),
    ("总而言之", ""),
    ("综上所述，", ""),
    ("综上所述", ""),
    ("值得注意的是，", ""),
    ("值得注意的是", ""),
    ("需要指出的是，", ""),
    ("不可否认的是，", ""),
    ("不可否认，", ""),
    ("毋庸置疑，", ""),
    ("不难发现，", ""),
    ("由此可见，", ""),
    ("归根结底，", ""),
    ("在这个快节奏的时代，", ""),
    ("在这个信息爆炸的时代，", ""),
    ("让我们拭目以待", "后续怎么落地，还得看执行"),
    ("拭目以待", "接着观察"),
    ("是一把双刃剑", "既有红利也有代价"),
    ("双刃剑", "两面性"),
    ("接下来让我们深入看看", ""),
    ("以下是你需要知道的", ""),
    ("不要误会，我并不是", "我不是"),
    ("说白了，", ""),
    ("你品，你细品。", ""),
    ("你品，你细品", ""),
]

# Structural AI-tone patterns flagged in quality audit (Humanizer-zh MIT categories)
AI_STRUCTURE_PATTERNS: list[tuple[str, str]] = [
    (r"不仅(?:仅)?是[^。！？\n]{2,26}[，,]?\s*更是", "「不仅是…更是…」假对比"),
    (r"不是[^。！？\n]{2,18}[，,]?\s*而是[^。！？\n]{2,24}[。！]", "「不是…而是…」套路句"),
    (r"(?:赋能|抓手|沉淀|闭环|全链路|生态位|颗粒度)", "互联网空话黑话"),
    (r"——[^。！？\n]{2,18}——", "连续破折号悬念"),
]

# Distilled MIT rules from op7418/Humanizer-zh + MrGeDiao/shuorenhua
HUMANIZER_ZH_RULES = """【去 AI 味与真实人声铁律（融合 MIT 开源 Humanizer-zh + 说人话规范）】
1. 事实与确定度优先（Preservation First）：严禁编造任何未出现在素材或原报道里的具体数字、人名、日期、机构名或“我身边某朋友”的虚构经历；原素材没有的细节宁可克制概括，不把“可能/据称”写成绝对结论。
2. 干掉“铺垫代替陈述”：
   - 禁写假对比抬语气（如“这不仅是一次调整，更是通往新时代的入口”），直接说真实影响；
   - 禁写起跑式预告（如“接下来让我们深入看看”“以下是你需要知道的”）；
   - 禁写假想敌辩护（如“不要误会，我并不是在制造焦虑”）；
   - 禁写格言伪深度和单句碎片排比（如“崩了。彻底崩了。没人能幸免。”）。
3. 干掉“公式化节奏”：
   - 不要为了凑工整硬凑三段式或连续冒号清单；
   - 不要用破折号当万能悬念连接；
   - 禁止“总而言之、综上所述、值得注意的是、不难发现、毋庸置疑、双刃剑、赋能、抓手、闭环、说白了、你品”等 AI 腔或伪口语空壳；
   - 结尾不要强行鸡汤升华，用一句落地的现实提醒或留一个读者真愿意评论的日常问题收尾。
4. 说人话的节奏：像一个见多识广、说话直接的编辑跟熟人算账聊天，短段落（每段 2–4 句），先讲具体现象/账目再给判断，允许自然留白和克制的态度。
5. 人群画像只做“幕后定调”，严禁明着贴年龄标签：不要在标题或正文里直接喊“30多岁/35岁以后/40+/中年人/00后/女人们”去点名读者，通过真实生活细节自然引发共鸣。"""


def scrub_ai_cliches(text: str) -> tuple[str, int]:
    out = text or ""
    hits = 0
    for bad, rep in BANNED_PHRASES:
        if bad in out:
            hits += out.count(bad)
            out = out.replace(bad, rep)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip(), hits


# WeChat Official Account Compliance Rules (distilled from mp.weixin.qq.com / developers.weixin.qq.com / kf.qq.com)
WECHAT_OFFICIAL_COMPLIANCE_RULES = """【微信公众平台官方规范硬红线（防「标题优化提醒 / 过时信息仅自己可见 / 滥用原创 / 推荐降权」）】
1. 标题必须符合 WWH 清晰原则（严禁触发「文章标题优化提醒」）：
   - 必须交代清楚「谁（Who）+ 发生了什么具体事或核心结果（What）」，让读者与推荐算法只看标题就能判断全文内容；
   - 严禁空悬念标题党（禁止只写“XXX突然官宣”“XXX终于回应了”“原因曝光了”“竟然发生这种事”“看完即删”等藏掉关键信息的写法）；
   - 严禁模仿官方红头文件通知语气、严禁对公众人物负面做含糊混淆、严禁恐吓夸大或用空格/特殊符号拆字；
   - 正文前 3 段必须直接回应标题承诺的核心事实，严禁文不对题。
2. 时效真实性（严禁触发「过时信息被处理为仅自己可见」）：
   - 明确以当前日期为时间基准，绝不把往年旧闻、过期活动或已失效政策写成“刚刚突发”；
   - 如引用历史背景或旧案例，必须写明具体年份/月份，与当前事件明确区分。
3. 远离「低质/不推荐」雷区：
   - 严禁正文夹带任何微信号、二维码、强制关注/转发才能看全文等违规导流话术；
   - 保证信息增量与完整论证结构，不做无观点的短快讯拼凑。"""

CLICKBAIT_TITLE_PATTERNS: list[tuple[str, str]] = [
    (r"(?:突然官宣|终于回应了|原因曝光了|真相曝光了|最新回应来了)$", "结尾留空悬念、缺少关键结果信息"),
    (r"(?:看完即删|马上删除|内部流出|绝密通知|紧急通知|全网震惊|惊呆了|太吓人了)", "涉嫌煽动夸大或混淆官方通知语气"),
    (r"(?:竟然发生这种事|千万别错过|不看后悔|所有人注意)", "缺少具体主体与事件核心信息"),
    (r"[!！?？]{2,}", "标点连续堆砌易触发低质标题降权"),
]

NON_ORIGINAL_HINTS = (
    "招募任务",
    "包邮送到家",
    "点击下方链接",
    "扫码领取",
    "限时特惠",
    "立即抢购",
    "免责声明：本文转自",
)


def audit_wechat_compliance(
    title: str,
    markdown_text: str,
    human_score: int = 85,
    cjk_chars: int = 0,
    h2_count: int = 0,
    ai_patterns: list[str] | None = None,
    topic_is_live: bool = True,
) -> dict[str, Any]:
    """Audit a draft against official WeChat Official Account rules (title clarity, originality safety, freshness)."""
    t = (title or "").strip()
    md = markdown_text or ""
    title_warnings: list[str] = []

    if len(t) < 10:
        title_warnings.append("标题过短（<10字），可能缺少关键信息")
    if len(t) > 36:
        title_warnings.append("标题偏长（>36字），移动端易折行截断")
    for pat, reason in CLICKBAIT_TITLE_PATTERNS:
        if re.search(pat, t):
            title_warnings.append(reason)

    # Originality safety check (prevents triggering '滥用原创声明' penalty)
    orig_risks: list[str] = []
    if cjk_chars < 800:
        orig_risks.append(f"字数偏短({cjk_chars}字)")
    if h2_count < 2:
        orig_risks.append("结构层次较少")
    if human_score < 80:
        orig_risks.append(f"人声度偏低({human_score})")
    if ai_patterns and len(ai_patterns) >= 2:
        orig_risks.append("AI句式偏多")
    if any(k in md or k in t for k in NON_ORIGINAL_HINTS):
        orig_risks.append("含推广/搬运特征词")

    original_eligible = len(orig_risks) == 0
    original_advice = (
        "可申原创（建议人工终审事实后勾选）"
        if original_eligible
        else "慎勾原创：" + "、".join(orig_risks)
    )

    freshness_warning = "" if topic_is_live else "关联素材已下榜，发文前请核实事件时间防「过时信息」处理"

    return {
        "title_ok": len(title_warnings) == 0,
        "title_warnings": title_warnings,
        "original_eligible": original_eligible,
        "original_advice": original_advice,
        "freshness_warning": freshness_warning,
    }


def audit_article_quality(
    markdown_text: str,
    cliche_removed: int = 0,
    deep_chars: int = 0,
    title: str = "",
    topic_is_live: bool = True,
) -> dict[str, Any]:
    """Compute transparent editorial quality, AI-tone & WeChat official compliance diagnostics (0-cost local audit)."""
    plain = re.sub(r"[#>*`\[\]()\-]+", "", markdown_text or "")
    cjk_chars = len(re.findall(r"[\u4e00-\u9fff]", plain))
    paras = [p.strip() for p in re.split(r"\n\s*\n", (markdown_text or "").strip()) if p.strip()]
    h2_count = len(re.findall(r"(?m)^##\s+", markdown_text or ""))
    quote_count = len(re.findall(r"(?m)^>\s+", markdown_text or ""))
    long_paras = sum(1 for p in paras if not p.startswith(("#", ">", "-", "*", "1.")) and len(p) > 190)

    structure_hits: list[str] = []
    for pat, label in AI_STRUCTURE_PATTERNS:
        cnt = len(re.findall(pat, markdown_text or ""))
        if cnt > 0:
            structure_hits.append(f"{label}×{cnt}")

    # Score out of 100 for quick visual feedback
    score = 92
    score -= min(18, len(structure_hits) * 5)
    score -= min(12, long_paras * 4)
    if cjk_chars < 650:
        score -= 10
    if h2_count == 0:
        score -= 6
    if deep_chars > 200:
        score = min(99, score + 4)
    score = max(55, min(99, score))

    comp = audit_wechat_compliance(
        title=title,
        markdown_text=markdown_text,
        human_score=score,
        cjk_chars=cjk_chars,
        h2_count=h2_count,
        ai_patterns=structure_hits,
        topic_is_live=topic_is_live,
    )

    return {
        "cjk_chars": cjk_chars,
        "paragraph_count": len(paras),
        "h2_count": h2_count,
        "quote_count": quote_count,
        "long_para_count": long_paras,
        "cliche_removed": cliche_removed,
        "ai_patterns_remaining": structure_hits,
        "deep_source_chars": deep_chars,
        "human_score": score,
        **comp,
    }


def _normalize_title_candidates(raw_list: Any, main_title: str) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    if isinstance(raw_list, list):
        for item in raw_list:
            if isinstance(item, dict):
                t = str(item.get("title") or "").strip()[:48]
                f = str(item.get("formula") or "推荐标题").strip()[:12]
            elif isinstance(item, str):
                t = item.strip()[:48]
                f = "备选标题"
            else:
                continue
            t, _ = scrub_ai_cliches(t)
            if t and t not in seen:
                seen.add(t)
                out.append({"formula": f, "title": t})
    if main_title and main_title not in seen:
        out.insert(0, {"formula": "首选主标", "title": main_title})
    return out[:6]


def cook_dish_for_window(
    topics: list[dict[str, Any]],
    account: dict[str, Any],
    chosen_ingredients: list[str] | None = None,
    cooking_angle: str = "",
    chef_note: str = "",
    article_role: str = "main",
    use_deep_fetch: bool = True,
    deep_polish: bool = False,
    benchmark_article: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate a high-retention WeChat article with pre-write deep facts, 5 title candidates & de-AI rules."""
    if not topics:
        raise ValueError("至少需要选择一条热点素材")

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
                f"- [{t['title'][:18]}] 共鸣声：{sv.get('pro', '')} | 争议声：{sv.get('con', '')} | 痛点：{sv.get('pain_point', '')}"
            )
        elif t.get("comment_summary"):
            voices_blocks.append(f"- [{t['title'][:18]}] 舆论情绪：{t['comment_summary']}")

    final_ingredients = chosen_ingredients if chosen_ingredients else auto_ingredients
    if not final_ingredients:
        final_ingredients = [t.get("fact_summary") or t["title"] for t in topics]

    if not cooking_angle:
        first_angles = topics[0].get("cooking_angles") or []
        if first_angles:
            cooking_angle = f"{first_angles[0].get('name', '')}（{first_angles[0].get('desc', '')}）"
        else:
            cooking_angle = "生活账单纪实切入"

    # Step 1: Zero-cost pre-write deep source extraction
    deep_info = {"fetched_count": 0, "total_chars": 0, "context_text": ""}
    if use_deep_fetch:
        try:
            deep_info = enrich_topics_for_writing(topics)
        except Exception:
            pass

    role_label = "副稿" if article_role == "sub" else "主稿"
    role_rule = (account.get("sub_article_rule") if article_role == "sub" else account.get("main_article_rule")) or ""
    audience_profile = (account.get("audience_profile") or "").strip()
    region_focus = (account.get("region_focus") or "").strip()
    custom_prompt = (account.get("prompt_template") or "").strip()
    style_samples = (account.get("style_samples") or "").strip()

    recipe_parts = [
        f"[{role_label}] 素材 ({len(topics)}条)：{' + '.join(t[:16] for t in topic_titles)}",
        f"切入：{cooking_angle[:24]}",
    ]
    if deep_info["fetched_count"] > 0:
        recipe_parts.append(f"深采原文 {deep_info['fetched_count']} 篇({deep_info['total_chars']}字)")
    if benchmark_article:
        recipe_parts.append(f"借骨架：{str(benchmark_article.get('title', ''))[:16]}")
    if region_focus:
        recipe_parts.append(f"地域：{region_focus}")
    if deep_polish:
        recipe_parts.append("二轮Humanizer精修")
    if chef_note:
        recipe_parts.append(f"备注：{chef_note[:20]}")
    recipe_summary = " | ".join(recipe_parts)

    ing_bullet_str = "\n".join(f"  * {x}" for x in final_ingredients)
    voice_bullet_str = "\n".join(f"  {x}" for x in voices_blocks) or "  * 普通读者最关注现实生活成本与个体选择空间"

    extra_blocks: list[str] = []
    if audience_profile:
        extra_blocks.append(f"- 粉丝群体倾向（务必据此调整语气与切入点）：{audience_profile}")
    if region_focus:
        extra_blocks.append(f"- 地域偏好（自然贴合该地域生活场景、消费体感或城市语境）：{region_focus}")
    if role_rule:
        extra_blocks.append(f"- 本篇{role_label}策略：{role_rule}")
    if custom_prompt:
        extra_blocks.append(f"- 账号专属生成提示词（高优先级执行）：\n{custom_prompt}")
    if style_samples:
        extra_blocks.append(
            "- 【本号风格参考样文（重要：仅模仿它的句长节奏、标点习惯、口吻和过渡方式，严禁照抄样文里的旧事实/旧故事/原句）】：\n"
            + style_samples[:1800]
        )
    extra_str = ("\n" + "\n".join(extra_blocks)) if extra_blocks else ""

    deep_block = ""
    if deep_info["context_text"]:
        deep_block = f"\n\n【写前深采一手原文肉料（请优先引用其中的真实细节、时间线与原话，严禁篡改数字）】\n{deep_info['context_text']}"

    bench_block = ""
    if benchmark_article:
        full_instr = (benchmark_article.get("content") or "").strip()
        if full_instr:
            bench_block = (
                f"\n\n【主笔自定义写作指令：《{benchmark_article.get('name') or benchmark_article.get('title') or '自定义指令'}》（最高优先级，请严格按以下完整要求执行）】\n"
                f"{full_instr}\n"
                "【重要提醒：以上为完整写作规范，请基于本次选定的真实热点素材 100% 原创写作，严禁照抄指令中的旧示例案例。】"
            )
        else:
            skel = benchmark_article.get("structure_skeleton") or []
            skel_str = " → ".join(skel) if isinstance(skel, list) else str(skel)
            bench_block = (
                "\n\n【对标爆文结构仿写参考（仅借鉴以下结构节奏与钩子写法，内容100%用本次新热点重写，确保原创）】\n"
                f"- 标题公式：{benchmark_article.get('title_formula') or '反差陈述'}\n"
                f"- 开头钩子思路：{benchmark_article.get('opening_hook') or '直给具体冲突或数字现场'}\n"
                f"- 段落推进骨架：{skel_str or '现场切入 → 拆解账目与底层原因 → 正反声音 → 落地建议'}"
            )

    today_str = datetime.now().strftime("%Y-%m-%d")
    any_live = any(t.get("is_live", True) is not False for t in topics)

    prompt = f"""你现在是公众号『{account['name']}』的资深主笔，请根据主编选定的热点素材与一手原文肉料撰写一篇原创推文（定位：{role_label}，当前日期：{today_str}）。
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
- 补充要求：{chef_note or '无额外要求，保持账号一贯水准'}{deep_block}{bench_block}

{HUMANIZER_ZH_RULES}

{WECHAT_OFFICIAL_COMPLIANCE_RULES}

【结构与交付要求】
1. **5 个不同公式的备选标题**（写入 `title_candidates`）：分别采用「数字反差」「痛点提问」「生活账单」「情绪共鸣」「热点借势」5 种思路，每条 16–28 字，**必须写清 Who+What 核心信息，拒绝空悬念标题党**；再选出最优 1 条填到 `title`。
2. **前 3 句抓人防跳出**：严禁宏大背景开场，第一段直接落到本次事件最扎眼的具体细节、时间线或现实账目上，立刻兑现标题。
3. **高完读正文**（{'850–1200字轻快好读' if article_role == 'sub' else '1250–1850字扎实展开'}）：短段落（每段不超过 3–4 句），穿插 3 个有信息增量而非空话的 `## 小标题`、1–2 处 `> 金句或关键数据摘录`，关键数字/结论用 `**加粗**`；不要在首行重复 `# 标题`，不要加任何系统说明。
"""

    engine = get_writer_engine()
    if engine == "local":
        return _fallback_cook(
            topics, account, final_ingredients, voices_blocks, cooking_angle, chef_note, recipe_summary, deep_info["total_chars"], any_live
        )

    if engine == "agy":
        out = _cook_with_agy(prompt, topic_titles[0], recipe_summary, deep_info["total_chars"], any_live)
    else:
        out = _cook_with_gemini(prompt, topic_titles[0], recipe_summary, deep_info["total_chars"], any_live)

    # Optional 2nd-pass Humanizer-zh refinement (only when user toggles deep_polish ON to preserve quota)
    if deep_polish and engine in ("agy", "gemini") and out.get("markdown"):
        try:
            polished_md = _run_humanizer_second_pass(out["markdown"], account, engine)
            if polished_md and len(polished_md) >= int(len(out["markdown"]) * 0.65):
                cleaned_md, extra_hits = scrub_ai_cliches(polished_md)
                out["markdown"] = cleaned_md
                prev_hits = int((out.get("quality_report") or {}).get("cliche_removed", 0))
                out["quality_report"] = audit_article_quality(
                    cleaned_md,
                    cliche_removed=prev_hits + extra_hits,
                    deep_chars=deep_info["total_chars"],
                    title=out.get("title", ""),
                    topic_is_live=any_live,
                )
                out["quality_report"]["deep_polished"] = True
        except Exception:
            pass

    return out


def _run_humanizer_second_pass(markdown_text: str, account: dict[str, Any], engine: str) -> str:
    polish_prompt = f"""你是中文深度编辑，请严格按照以下 Humanizer-zh 规则对下面这篇公众号初稿做一轮“去 AI 味精修”。
不要调用任何工具，直接输出润色后的完整 Markdown 正文（不要附修改说明或评分）。

{HUMANIZER_ZH_RULES}

【硬性边界】
- 保留全部真实数字、专有名词、引用事实与 `##` 小标题层级，绝不凭空编造新案例。
- 只改空泛铺垫、假对比、公式化三段论、腔调生硬的句子；本来通顺的句子原样保留。
- 目标账号语气：{account.get('persona') or '自然直接、算得清生活账'}

【待润色初稿】
{markdown_text}
"""
    if engine == "agy":
        res = run_agy_stream_prompt(polish_prompt, schema=None, timeout_sec=150)
        return (res.get("response") or "").strip()
    api_key = get_gemini_api_key()
    if not api_key:
        return markdown_text
    client = genai.Client(api_key=api_key)
    resp = client.models.generate_content(
        model=get_gemini_model(),
        contents=polish_prompt,
        config=types.GenerateContentConfig(temperature=0.45),
    )
    return (resp.text or "").strip()


def _cook_with_gemini(prompt: str, fallback_title: str, recipe_summary: str, deep_chars: int, topic_is_live: bool = True) -> dict[str, Any]:
    api_key = get_gemini_api_key()
    if not api_key:
        raise RuntimeError("当前写作引擎为 Gemini API，但尚未配置 GEMINI_API_KEY。请在设置填入密钥，或切换为 Antigravity CLI (agy)。")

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
    md_body, md_hits = scrub_ai_cliches(data.get("markdown") or "")
    if not md_body:
        raise RuntimeError("Gemini API 未返回有效正文，请稍后重试")
    main_title, t_hits = scrub_ai_cliches((data.get("title") or fallback_title)[:48])
    digest, d_hits = scrub_ai_cliches((data.get("digest") or "")[:110])
    cands = _normalize_title_candidates(data.get("title_candidates"), main_title)
    return {
        "title": main_title,
        "title_candidates": cands,
        "digest": digest,
        "markdown": md_body,
        "recipe_note": recipe_summary,
        "quality_report": audit_article_quality(
            md_body,
            cliche_removed=md_hits + t_hits + d_hits,
            deep_chars=deep_chars,
            title=main_title,
            topic_is_live=topic_is_live,
        ),
        "mode": "gemini",
    }


def _agy_article_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "title": {"type": "string", "description": "最推荐的主标题（16-28字，不标题党）"},
            "title_candidates": {
                "type": "array",
                "description": "5个不同公式的备选标题（数字反差/痛点提问/生活账单/情绪共鸣/热点借势）",
                "items": {
                    "type": "object",
                    "properties": {
                        "formula": {"type": "string"},
                        "title": {"type": "string"},
                    },
                    "required": ["formula", "title"],
                },
            },
            "digest": {"type": "string", "description": "微信卡片摘要（35-55字）"},
            "markdown": {"type": "string", "description": "1250-1850字原创正文 Markdown，不含一级标题 #，不含任何系统说明"},
        },
        "required": ["title", "title_candidates", "digest", "markdown"],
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


def _cook_with_agy(prompt: str, fallback_title: str, recipe_summary: str, deep_chars: int, topic_is_live: bool = True) -> dict[str, Any]:
    result = run_agy_stream_prompt(prompt, schema=_agy_article_schema(), timeout_sec=180)
    data = result.get("structured_output")
    if not isinstance(data, dict):
        raw_resp = (result.get("response") or "").strip()
        if raw_resp.startswith("```"):
            raw_resp = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_resp, flags=re.S).strip()
        data = json.loads(raw_resp or "{}")

    md_body, md_hits = scrub_ai_cliches(str(data.get("markdown") or ""))
    if not md_body:
        raise RuntimeError("Antigravity CLI (agy) 未返回有效正文，请重试")
    main_title, t_hits = scrub_ai_cliches(str(data.get("title") or fallback_title)[:48])
    digest, d_hits = scrub_ai_cliches(str(data.get("digest") or "")[:110])
    cands = _normalize_title_candidates(data.get("title_candidates"), main_title)
    return {
        "title": main_title,
        "title_candidates": cands,
        "digest": digest,
        "markdown": md_body,
        "recipe_note": recipe_summary,
        "quality_report": audit_article_quality(
            md_body,
            cliche_removed=md_hits + t_hits + d_hits,
            deep_chars=deep_chars,
            title=main_title,
            topic_is_live=topic_is_live,
        ),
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
    deep_chars: int = 0,
    topic_is_live: bool = True,
) -> dict[str, Any]:
    lead_title = topics[0]["title"][:18]
    combo_suffix = f"等{len(topics)}条热点串联解读" if len(topics) > 1 else "背后的真实账本"
    title = f"从「{lead_title}」聊起：普通人最该算清的一笔账"
    cands = [
        {"formula": "生活账单", "title": title},
        {"formula": "痛点提问", "title": f"「{lead_title}」刷屏后，为什么普通人反应这么大？"},
        {"formula": "热点借势", "title": f"盯完「{lead_title}」的细节，我才看懂背后的现实规律"},
        {"formula": "情绪共鸣", "title": f"热搜上「{lead_title}」吵翻了，真正扎心的是这 2 点"},
        {"formula": "数字反差", "title": f"别只看热闹：拆开「{lead_title}」这笔账，差距一目了然"},
    ]
    digest = f"围绕「{cooking_angle[:18]}」拆解核心事实与普通人的现实关切，写清关键取舍。"
    ing_md = "\n".join(f"- {x}" for x in ingredients[:5])
    voice_md = "\n\n".join(voices[:2]) if voices else "大家真正计较的从来不是宏大概念，而是落到自己头上的生活性价比。"

    md = (
        f"先看今天最值得留意的几组核心事实与现场细节——这也是话题一出来，评论区立刻吵起来的原因：\n\n"
        f"{ing_md}\n\n"
        f"## 为什么大家对这件事反应这么大？\n\n"
        f"从**「{account['name']}」**一直关注的视角来看，这次选取的切入角度是**「{cooking_angle}」**" + (f"（重点：{chef_note}）" if chef_note else "") + "。\n\n"
        f"> {voice_md}\n\n"
        f"## 两条可以直接照着做的建议\n\n"
        f"1. **先护住自己的核心基本盘**：不管外面风向怎么吹，算清自己的时间成本和兜底底线永远排在第一位。\n"
        f"2. **拒绝为别人的眼光买高溢价单**：日子是自己关起门来过的，适不适合自己，自己心里最清楚。"
    )
    cleaned_md, hits = scrub_ai_cliches(md)
    return {
        "title": title,
        "title_candidates": cands,
        "digest": digest,
        "markdown": cleaned_md,
        "recipe_note": recipe_summary,
        "quality_report": audit_article_quality(
            cleaned_md, cliche_removed=hits, deep_chars=deep_chars, title=title, topic_is_live=topic_is_live
        ),
        "mode": "local_fallback",
    }


def write_original_article(topic: dict[str, Any], account: dict[str, Any], custom_angle: str = "") -> dict[str, Any]:
    return cook_dish_for_window([topic], account, cooking_angle=custom_angle)
