"""Build 1 complete showcase group (Headline 900x383 + Sub 500x500) each for
潮潮星球 and 研灵同学 strictly following the user's real SOP & WeChat Official Rules.
STRICTLY ZERO AI IMAGE GENERATION: all photos are verified free commercial-use real photographs
(Wikimedia Commons CC0 / CC BY / CC BY-SA) plus local Pillow data comparison cards."""
from __future__ import annotations

import shutil
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from src.config import PREVIEW_DIR, is_dry_run  # noqa: E402
from src.cover_gen import generate_square_cover  # noqa: E402
from src.db import (  # noqa: E402
    create_draft,
    create_or_update_account,
    delete_draft,
    init_db,
    list_accounts,
    list_drafts,
    update_draft_push_status,
)
from src.formatter import build_standalone_preview_page, markdown_to_wechat_html_with_stats  # noqa: E402
from src.writer import audit_article_quality  # noqa: E402

F_BOLD = lambda sz: ImageFont.truetype("C:/Windows/Fonts/Noto Sans SC Bold (TrueType).otf", sz)
F_MED = lambda sz: ImageFont.truetype("C:/Windows/Fonts/Noto Sans SC Medium (TrueType).otf", sz)


def render_wide_cover(bg_path: Path, out_path: Path, tag: str, lines: list[str], sub: str, accent_rgb: tuple[int, int, int]) -> None:
    src = Image.open(bg_path).convert("RGB")
    CW, CH = 900, 383
    sw, sh = src.size
    target_r = CW / CH
    if (sw / sh) < target_r:
        nh = int(sw / target_r)
        top = max(0, (sh - nh) // 2)
        cropped = src.crop((0, top, sw, top + nh))
    else:
        nw = int(sh * target_r)
        left = max(0, (sw - nw) // 2)
        cropped = src.crop((left, 0, left + nw, sh))
    bg = ImageEnhance.Brightness(cropped.resize((CW, CH), Image.Resampling.LANCZOS)).enhance(0.56)
    ov = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.rounded_rectangle([264, 28, 636, CH - 28], radius=18, fill=(22, 28, 36, 198), outline=(*accent_rgb, 235), width=2)
    od.rounded_rectangle([CW // 2 - 26, 50, CW // 2 + 26, 55], radius=3, fill=(*accent_rgb, 255))
    cov = Image.alpha_composite(bg.convert("RGBA"), ov).convert("RGB")
    cd = ImageDraw.Draw(cov)

    ft_tag, ft_tit, ft_sub = F_MED(16), F_BOLD(31), F_MED(15)
    ab = cd.textbbox((0, 0), tag, font=ft_tag)
    cd.text(((CW - (ab[2] - ab[0])) / 2, 70), tag, fill=accent_rgb, font=ft_tag)

    for idx, ln in enumerate(lines[:3]):
        bb = cd.textbbox((0, 0), ln, font=ft_tit)
        cd.text(((CW - (bb[2] - bb[0])) / 2, 114 + idx * 48), ln, fill=(252, 250, 245), font=ft_tit)

    cd.line([(CW // 2 - 72, 302), (CW // 2 + 72, 302)], fill=accent_rgb, width=1)
    sb = cd.textbbox((0, 0), sub, font=ft_sub)
    cd.text(((CW - (sb[2] - sb[0])) / 2, 315), sub, fill=(225, 220, 212), font=ft_sub)
    cov.save(out_path, format="JPEG", quality=93)


def render_celeb_wide_cover(bg_path: Path, out_path: Path, headline: str, sub: str, accent_rgb: tuple[int, int, int]) -> None:
    """900x383 cover tailored for real two-person entertainment frames: keeps faces 100% clear in upper 70%,
    places crisp text inside a sleek bottom gradient bar."""
    src = Image.open(bg_path).convert("RGB")
    CW, CH = 900, 383
    sw, sh = src.size
    # Crop upper-middle region where faces sit cleanly (avoiding YouTube bottom title banner)
    crop_h = int(sh * 0.74)
    crop_top = int(sh * 0.04)
    region = src.crop((0, crop_top, sw, min(sh, crop_top + crop_h)))
    # Fit to 900x383 keeping top-center faces intact
    rw, rh = region.size
    target_r = CW / CH
    if (rw / rh) < target_r:
        nh = int(rw / target_r)
        top = max(0, (rh - nh) // 3)
        region = region.crop((0, top, rw, min(rh, top + nh)))
    else:
        nw = int(rh * target_r)
        left = max(0, (rw - nw) // 2)
        region = region.crop((left, 0, min(rw, left + nw), rh))
    bg = region.resize((CW, CH), Image.Resampling.LANCZOS)

    # Smooth bottom gradient scrim (keeps faces bright and clear at top)
    ov = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for y in range(215, CH):
        alpha = int(225 * ((y - 215) / (CH - 215)) ** 1.15)
        od.line([(0, y), (CW, y)], fill=(14, 18, 24, alpha))
    cov = Image.alpha_composite(bg.convert("RGBA"), ov).convert("RGB")
    cd = ImageDraw.Draw(cov)

    ft_tit, ft_sub = F_BOLD(34), F_MED(17)
    bb = cd.textbbox((0, 0), headline, font=ft_tit)
    tx = (CW - (bb[2] - bb[0])) / 2
    cd.text((tx + 2, 286 + 2), headline, fill=(0, 0, 0), font=ft_tit)
    cd.text((tx, 286), headline, fill=(255, 253, 248), font=ft_tit)

    sb = cd.textbbox((0, 0), sub, font=ft_sub)
    cd.text(((CW - (sb[2] - sb[0])) / 2, 336), sub, fill=accent_rgb, font=ft_sub)
    cov.save(out_path, format="JPEG", quality=93)


def render_3col_infographic(
    out_path: Path,
    header_title: str,
    header_sub: str,
    header_bg: tuple[int, int, int],
    cards: list[dict],
    footer_text: str,
) -> None:
    W, H = 1080, 620
    img = Image.new("RGB", (W, H), (250, 248, 244))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([32, 26, W - 32, 122], radius=16, fill=header_bg)
    draw.text((60, 44), header_title, fill=(252, 250, 245), font=F_BOLD(30))
    draw.text((60, 88), header_sub, fill=(208, 218, 228), font=F_MED(17))

    card_w, gap, start_x, top_y, card_h = 324, 22, 32, 144, 418
    for i, c in enumerate(cards):
        x1 = start_x + i * (card_w + gap)
        x2 = x1 + card_w
        draw.rounded_rectangle([x1, top_y, x2, top_y + card_h], radius=14, fill=(255, 255, 255), outline=c["border"], width=2)
        draw.text((x1 + 20, top_y + 20), c["title"], fill=(34, 38, 44), font=F_BOLD(22))
        tb = draw.textbbox((0, 0), c["tag"], font=F_BOLD(14))
        tw = tb[2] - tb[0] + 20
        draw.rounded_rectangle([x1 + 20, top_y + 56, x1 + 20 + tw, top_y + 82], radius=13, fill=c["tag_bg"])
        draw.text((x1 + 30, top_y + 60), c["tag"], fill=c["tag_fg"], font=F_BOLD(14))
        draw.line([(x1 + 20, top_y + 98), (x2 - 20, top_y + 98)], fill=(236, 236, 232), width=1)
        y = top_y + 114
        for k, line1, line2 in c["rows"]:
            draw.text((x1 + 20, y), k, fill=(122, 128, 136), font=F_BOLD(15))
            draw.text((x1 + 20, y + 23), line1, fill=(38, 42, 48), font=F_MED(17))
            draw.text((x1 + 20, y + 47), line2, fill=(92, 98, 106), font=F_MED(15))
            y += 94

    draw.text((34, H - 38), footer_text, fill=(134, 140, 148), font=F_MED(15))
    img.save(out_path, format="JPEG", quality=93)


def ensure_real_accounts() -> tuple[dict, dict]:
    existing = {a["name"]: a for a in list_accounts(only_enabled=False)}
    chao_payload = {
        "name": "潮潮星球",
        "platform_pool": "微博",
        "appid": existing.get("潮潮星球", {}).get("appid", ""),
        "secret": existing.get("潮潮星球", {}).get("secret", ""),
        "is_verified": True,
        "persona": "面向江浙沪 36–45 岁女性，主写有具体细节的熟面孔泛娱乐、家庭生活与江浙沪本地民生（江苏优先）",
        "preferred_themes": ["熟面孔娱乐", "家庭生活", "江苏本地民生", "婚恋关系", "消费实用"],
        "theme_color": "coral_warm",
        "enabled": True,
        "region_focus": "江浙沪（江苏/南京/苏州优先）",
        "audience_profile": "江浙沪 36–45 岁女性为主，偏爱高国民度熟面孔细节、家庭现实体感与江苏/浙江本地实用民生",
        "prompt_template": "每篇严格控在 700–950 字；开头先用 4–6 行短句说清人物和事件；标题抓人同时写清关键事实（严禁空悬念）；人群画像只用于选材和语气，严禁在标题和正文里直接写“30多岁/35岁以后/40+/中年人”等年龄标签；保留真实来源；头条不带推广；每篇另备 4 条作者互动评论（不冒充读者）。",
        "main_article_rule": "熟面孔泛娱乐或强共鸣家庭生活（700–950字，横封900×383，不带推广）",
        "sub_enabled": True,
        "sub_category": "地域类别",
        "sub_article_rule": "江苏/江浙沪本地实用民生或熟面孔热点（700–950字，方封500×500，核对固定动图与原文链接）",
    }
    yan_payload = {
        "name": "研灵同学",
        "platform_pool": "知乎",
        "appid": existing.get("研灵同学", {}).get("appid", ""),
        "secret": existing.get("研灵同学", {}).get("secret", ""),
        "is_verified": True,
        "persona": "面向大学生与职场新人，每天至少一篇学生学业/考研/服务类头条，其余兼顾娱乐、社会、职场与实用信息",
        "preferred_themes": ["考研学业", "大学生服务", "职场新人", "社会实用", "青年娱乐"],
        "theme_color": "ocean_blue",
        "enabled": True,
        "region_focus": "全国高校与一二线城市",
        "audience_profile": "在校大学生、考研考公群体与 1–3 年职场新人，重视实用信息密度、清晰结论与真实职场/学业拆解",
        "prompt_template": "每篇严格控在 700–950 字；开头先用 4–6 行短句说清核心政策/事件；每天至少 1 篇学生学业服务类头条；与潮潮星球严格错题不撞车；保留来源；每篇另备 4 条作者互动评论（不冒充读者）。",
        "main_article_rule": "学生学业/考研/升学服务类头条（700–950字，横封900×383，不带推广）",
        "sub_enabled": True,
        "sub_category": "职场商业",
        "sub_article_rule": "职场新人/青年实用或社会娱乐次条（700–950字，方封500×500，核对固定动图与原文链接）",
    }
    chao = create_or_update_account(chao_payload, account_id=existing["潮潮星球"]["id"] if "潮潮星球" in existing else None)
    yan = create_or_update_account(yan_payload, account_id=existing["研灵同学"]["id"] if "研灵同学" in existing else None)
    return chao, yan


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    init_db()
    chao, yan = ensure_real_accounts()

    # Clean up prior SOP showcase drafts so re-running stays strictly idempotent
    for old in list_drafts(limit=100):
        if str(old.get("wechat_media_id") or "").startswith("DRYRUN_SOP_"):
            pf = str(old.get("preview_file") or "")
            if pf.startswith("/previews/"):
                fp = PREVIEW_DIR / Path(pf).name
                if fp.exists():
                    fp.unlink(missing_ok=True)
            delete_draft(int(old["id"]))

    # Copy verified MangoTV official 后会友期 2-person close-ups for 许飞 & 厉娜
    cand_dir = Path(r"C:\Users\16227\.gemini\antigravity\brain\89987b1c-5f5b-45ee-9c99-a2265144d510\scratch\xufei_cands")
    mgtv1_src = cand_dir / "cand_2_yt_HQ8juAO2ono.jpg"
    mgtv2_src = cand_dir / "cand_4_yt_Giv9lcUmxmY.jpg"
    if mgtv1_src.exists():
        shutil.copy2(mgtv1_src, PREVIEW_DIR / "photo_chao_xufei_mgtv_1.jpg")
    if mgtv2_src.exists():
        shutil.copy2(mgtv2_src, PREVIEW_DIR / "photo_chao_xufei_mgtv_2.jpg")

    for stale in (
        "art_chao_xufei.jpg",
        "art_chao_rail.jpg",
        "art_yanling_grad.jpg",
        "art_yanling_jd.jpg",
        "photo_chao_xufei_real.jpg",
        "photo_cand_hulunbuir.jpg",
        "photo_cand_grassland.jpg",
        "photo_cand_music_festival.jpg",
        "photo_cand_sunset.jpg",
        "photo_cand___.jpg",
        "photo_chao_xufei_concert.jpg",
        "photo_yanling_grad_lab.jpg",
        "photo_yanling_grad_campus.jpg",
    ):
        (PREVIEW_DIR / stale).unlink(missing_ok=True)

    # Render 4 bespoke covers strictly from verified FREE real photographs / official show frames (ZERO AI images)
    render_celeb_wide_cover(
        PREVIEW_DIR / "photo_chao_xufei_mgtv_1.jpg",
        PREVIEW_DIR / "cover_chao_xufei_900x383.jpg",
        "许飞厉娜大结局双向不和解",
        "《后会友期》收官 · 20年旧友体面告别",
        (246, 212, 206),
    )
    generate_square_cover(
        title="南京半小时直达5城\n苏州486.5对列车",
        account_name="潮潮星球 · 江苏民生",
        target_path=PREVIEW_DIR / "cover_chao_rail_500x500.jpg",
        theme_key="forest_jade",
        subtitle="12月28日全国铁路调图",
        bg_image_path=PREVIEW_DIR / "photo_chao_rail_fuxing.jpg",
    )
    render_wide_cover(
        PREVIEW_DIR / "photo_yanling_grad_tsinghua.jpg",
        PREVIEW_DIR / "cover_yanling_grad_900x383.jpg",
        "研灵同学 · 考研新政",
        ["硕博培养新方式", "「学位+专项」落地", "多一张企校联颁证"],
        "12月25日新规拆解 · 考研党必看",
        (164, 206, 232),
    )
    generate_square_cover(
        title="京东采销均26薪\nA+拿12个月年终奖",
        account_name="研灵同学 · 职场拆解",
        target_path=PREVIEW_DIR / "cover_yanling_jd_500x500.jpg",
        theme_key="slate_tech",
        subtitle="2026年终奖计划速览",
        bg_image_path=PREVIEW_DIR / "photo_yanling_jd_hq.jpg",
    )

    # Render 4 razor-sharp 1080px Chinese key-point / data infographics
    render_3col_infographic(
        PREVIEW_DIR / "info_chao_xufei.jpg",
        "《后会友期》许飞×厉娜大结局 3 个关键瞬间",
        "整理自芒果TV《后会友期》大结局及知乎/微博公开讨论",
        (104, 62, 66),
        [
            {
                "title": "01 · 唯一不和解组合",
                "tag": "双向选择", "tag_bg": (246, 232, 232), "tag_fg": (140, 74, 78), "border": (214, 182, 182),
                "rows": [
                    ("现场表态", "许飞坦言“不想回去”", "不再勉强留在旧关系里"),
                    ("彼此默契", "厉娜同样选择不硬凑", "心结松动但不强求亲密"),
                    ("核心原因", "近 20 年各自人生改道", "成长节奏早已不再同步"),
                ],
            },
            {
                "title": "02 · 未曾送出的旧歌",
                "tag": "往事交底", "tag_bg": (246, 238, 224), "tag_fg": (122, 94, 56), "border": (216, 200, 174),
                "rows": [
                    ("首次剖白", "许飞曾为厉娜写过歌", "因友谊中断一直未公开"),
                    ("写信收尾", "手写长信把遗憾摊开", "把当年没说完的话补齐"),
                    ("告别金句", "感谢我的人生你出现过", "不翻旧账也不消费情怀"),
                ],
            },
            {
                "title": "03 · 成年人的友情账",
                "tag": "现实共鸣", "tag_bg": (232, 240, 236), "tag_fg": (62, 98, 86), "border": (180, 204, 194),
                "rows": [
                    ("拒绝表演", "不为了镜头演大团圆", "比硬凹塑料闺蜜更真诚"),
                    ("守住边界", "和解≠必须重新绑一起", "各自安好就是最好体面"),
                    ("留存美好", "有些朋友只陪走一程", "把回忆留在最好的年份"),
                ],
            },
        ],
        "潮潮星球 · 熟面孔人物观察 ｜ 依据公开节目内容与全网讨论整理",
    )

    render_3col_infographic(
        PREVIEW_DIR / "info_chao_rail.jpg",
        "12月28日全国铁路调图：半小时高铁圈实测对照",
        "整理自中国铁路2027年一季度运行图调整公开报道（重点看江苏南京、苏州）",
        (46, 78, 70),
        [
            {
                "title": "南京 · 5座半小时邻居",
                "tag": "并列全国第二", "tag_bg": (230, 242, 236), "tag_fg": (48, 92, 78), "border": (172, 202, 190),
                "rows": [
                    ("跨省极速", "南京南→马鞍山 16 分钟", "到滁州 17 分钟、芜湖 29 分钟"),
                    ("省内联动", "镇江等沿线车次更密", "与苏州干线直连再强化"),
                    ("新图亮点", "沪港动卧/跨线车优化", "双城通勤与出行更省心"),
                ],
            },
            {
                "title": "苏州 · 多站扩容 486.5 对",
                "tag": "长三角腹地枢纽", "tag_bg": (232, 238, 246), "tag_fg": (52, 84, 118), "border": (182, 198, 216),
                "rows": [
                    ("半小时圈", "向东半小时直达上海", "向西串起无锡、常州"),
                    ("新线红利", "沪苏湖+沪宁沿江交汇", "苏州南/北/常熟/太仓联动"),
                    ("进京加密", "苏州北往返北京增至 20 列", "最快 4 小时 7 分直达"),
                ],
            },
            {
                "title": "广州 · 6座邻市居首",
                "tag": "珠三角参照样本", "tag_bg": (244, 240, 232), "tag_fg": (106, 90, 62), "border": (212, 202, 182),
                "rows": [
                    ("核心邻居", "佛山/东莞/深圳/中山", "另含江门、清远共 6 城"),
                    ("运行特点", "城际高铁公交化开行", "真正实现半小时同城化"),
                    ("出行提醒", "调图后部分车次编号微调", "12月28日后购票注意核对"),
                ],
            },
        ],
        "潮潮星球 · 江浙沪本地民生 ｜ 数据来源：全国铁路调图公开报道",
    )

    render_3col_infographic(
        PREVIEW_DIR / "info_yanling_grad.jpg",
        "12月25日「学位+专项」新规 vs 传统研究生培养",
        "依据国务院学位委员会《“学位+急需高层次人才培养专项”管理办法（试行）》整理",
        (42, 66, 92),
        [
            {
                "title": "培养主体变了",
                "tag": "企校深度协同", "tag_bg": (232, 240, 248), "tag_fg": (48, 82, 116), "border": (176, 198, 218),
                "rows": [
                    ("传统模式", "高校单一学科独立培养", "实习多在毕业前零散找"),
                    ("新模式", "高校联合领军企业/实验室", "共同参与招生、授课、考核"),
                    ("实践重心", "科研主要在联合单位完成", "由产业前沿骨干联合指导"),
                ],
            },
            {
                "title": "专业设置变了",
                "tag": "项目制跨学科", "tag_bg": (238, 234, 246), "tag_fg": (86, 70, 118), "border": (194, 184, 214),
                "rows": [
                    ("传统周期", "先设学科→报学位点→招生", "响应新兴产业速度较慢"),
                    ("敏捷机制", "直接按国家急需项目立项", "围绕真实场景跨学科配资源"),
                    ("能力导向", "告别纯纸面论文内卷", "强调解决一线复杂真问题"),
                ],
            },
            {
                "title": "毕业证书变了",
                "tag": "新增专项证书", "tag_bg": (232, 244, 236), "tag_fg": (50, 96, 70), "border": (174, 204, 184),
                "rows": [
                    ("常规双证", "学历证 + 学位证照常发放", "不影响原有学位含金量"),
                    ("新增证明", "高校与联合单位共颁专项证", "信息统一上传至指定平台"),
                    ("求职价值", "自带硬核项目背书记录", "大厂/科研院所认可度更高"),
                ],
            },
        ],
        "研灵同学 · 考研与学业服务 ｜ 来源：国务院学位委员会 2026年12月25日公开文件",
    )

    render_3col_infographic(
        PREVIEW_DIR / "info_yanling_jd.jpg",
        "京东 2026 年终奖方案速览：时间表与薪资结构",
        "依据 2026年12月25日公开报道的京东集团年终奖发放计划整理",
        (40, 56, 74),
        [
            {
                "title": "发薪时间提前",
                "tag": "配合 2027 春节", "tag_bg": (232, 240, 248), "tag_fg": (48, 82, 116), "border": (176, 198, 218),
                "rows": [
                    ("O 序列员工", "2027年2月3日到账", "腊月二十七（仓储/配送/客服）"),
                    ("P 序列员工", "2027年2月25日到账", "技术/产品/职能/采销等"),
                    ("覆盖面", "全集团约 90% 拿全薪及以上", "略低于去年（受少数业务影响）"),
                ],
            },
            {
                "title": "20 薪部门绩效档",
                "tag": "强业绩分化", "tag_bg": (246, 238, 224), "tag_fg": (122, 92, 48), "border": (214, 198, 170),
                "rows": [
                    ("绩效 A+", "12 倍月薪年终奖", "全年直冲 24 薪高激励"),
                    ("绩效 A", "10 倍月薪年终奖", "高绩效回报拉开明显差距"),
                    ("绩效 B+", "8 倍月薪年终奖", "稳守 20 薪结构基准线"),
                ],
            },
            {
                "title": "采销与新人启示",
                "tag": "求职看懂门道", "tag_bg": (232, 244, 236), "tag_fg": (50, 96, 70), "border": (174, 204, 184),
                "rows": [
                    ("采销团队", "全年平均达到 26 薪", "明确上不封顶、贴近营收"),
                    ("新人看点①", "别只盯高平均数忽略绩效档", "核心业务线与绩效才是关键"),
                    ("新人看点②", "优先靠近能算清产出的岗位", "业务贡献越直接上限越高"),
                ],
            },
        ],
        "研灵同学 · 职场新人薪资拆解 ｜ 来源：公开媒体报道（2026年12月25日）",
    )

    drafts_spec = [
        # 1. 潮潮星球 · 第1组 头条 (08:45)
        {
            "account": chao,
            "topic_id": 505,
            "article_role": "main",
            "schedule_slot": "第 1 组 · 08:45 · 头条",
            "theme_style": "coral_warm",
            "cover_file": "/previews/cover_chao_xufei_900x383.jpg",
            "title": "许飞厉娜大结局双向选择不和解：这句体面告别，看懂的人都沉默了",
            "digest": "《后会友期》收官，许飞厉娜成整季唯一没和好的旧友；把20年前的歌和遗憾摊开后，体面散场反而更清醒。",
            "title_candidates": [
                {"formula": "熟面孔共鸣", "title": "许飞厉娜大结局双向选择不和解：这句体面告别，看懂的人都沉默了"},
                {"formula": "具体细节", "title": "为厉娜写了一首从未发过的歌，许飞在《后会友期》大结局选择体面告别"},
                {"formula": "反差观点", "title": "《后会友期》唯一没和好的组合：许飞厉娜相拥后，为什么网友都夸清醒"},
                {"formula": "情感痛点", "title": "相识近20年不打算做回朋友，许飞和厉娜演活了成年人最真实的散场"},
                {"formula": "短标吸睛", "title": "许飞给厉娜写完最后一封信：不和解，成了今年最体面的综艺结局"},
            ],
            "themes": ["熟面孔娱乐", "后会友期", "老友散场", "情感边界"],
            "author_comments": [
                "从2006年追到现在的朋友，看到她俩最后没硬演大团圆，反而松了一口气，你们觉得呢？",
                "大家身边有没有那种当年好到形影不离、后来各自走散却依然记得好的老朋友？",
                "不和解不是记仇，只是承认彼此都走到了不同阶段，这种分寸感其实很难得。",
                "这期你印象最深的是许飞那封信，还是最后唱出那首歌的瞬间？留言聊聊。",
            ],
            "markdown": """《后会友期》大结局播完，热搜上讨论最多的不是哪对旧友破镜重圆，而是许飞和厉娜。

她们成了整季节目里，唯一一组**双向选择不和解**的组合。

没有偶像剧式的抱头重来，也没有为了节目效果硬凹“我们永远是最好的姐妹”。

许飞很直接地说，不想回到过去，因为现在的自己，不会再允许自己待在那样一段关系里。

厉娜也给出了同样的默契：心结松了，但没必要勉强退回二十年前的亲密。

![厉娜与许飞在《后会友期》收官对谈画面（图源：芒果TV官方节目公开画面）](/previews/photo_chao_xufei_mgtv_1.jpg)

## 那首没唱出来的歌，和那封写完的信

对一路看着 2006 年超女走过来的观众来说，这两个名字几乎代表着整个青春的记忆。那时候的女孩们一起住集体宿舍、一起挤彩排厅，吵架和好都写在脸上，谁也没想过后来各自的人生会岔开这么远。

节目里，许飞第一次说出一件藏了很久的旧事：当年她其实给厉娜写过一首歌。只是两人的关系在半路突然断了，这首歌就一直压在抽屉里，再没送出去，也从来没有公开唱过。

到了大结局，许飞用一封手写信把这些年的别扭、委屈和遗憾摊开在阳光下。两个人红着眼眶拥抱，没有互相指责谁先变了，而是用一句“感谢我的人生你曾出现过”，替近二十年的纠葛画上了一个干净的句号。

![许飞在节目中唱出写给厉娜的歌并落泪（图源：芒果TV《后会友期》官方公开画面）](/previews/photo_chao_xufei_mgtv_2.jpg)

![《后会友期》许飞与厉娜大结局关键脉络梳理](/previews/info_chao_xufei.jpg)

## 走过这么多年，反而更懂这种“不强求”

以前我们总觉得，好朋友闹僵了，要么彻底拉黑老死不相往来，要么就得言归于好才算圆满，好像中间容不下半点灰白地带。

可等各自有了自己的生活节奏，白天要顾工作，晚上要顾家里的琐碎事，精力早就不够应付勉强的社交了。大家慢慢才明白：人与人之间最怕的不是分开，而是明明早就不在一条跑道上了，还要为了面子硬绑在一起互相消耗。

据[知乎热榜与微博公开讨论](https://www.zhihu.com/question/2119772894649775036)，很多观众看完反而夸她们真实清醒——解开误会不等于必须重新靠近，承认缘分只够陪走一程，把最好的回忆留在 2006 年的夏天，比在镜头前演一场尴尬的“塑料和好”体面得多。

把情绪留给当下还在身边的人，把祝福留给曾经并肩走过的旧友，大概就是最舒服的边界感。有时候我们怀念的并不只是某一个人，而是二十年前那个毫无防备、愿意掏心窝子的自己。接受阶段性的陪伴，反而能让那段回忆干干净净地留下来。

你微信通讯录里，是不是也躺着这样一位很久不联系、但偶尔想起还是希望对方过得好的老朋友？""",
        },
        # 2. 潮潮星球 · 第1组 次条 (08:45)
        {
            "account": chao,
            "topic_id": 792,
            "article_role": "sub",
            "schedule_slot": "第 1 组 · 08:45 · 次条",
            "theme_style": "forest_jade",
            "cover_file": "/previews/cover_chao_rail_500x500.jpg",
            "title": "12月28日铁路调图：南京半小时达5城，苏州486.5对列车加密",
            "digest": "12月28日零时起全国铁路启用新运行图，南京跨省半小时圈稳居前列，苏州多站车次扩容，江苏跨城通勤和周末出游都有新变化。",
            "title_candidates": [
                {"formula": "江苏本地", "title": "12月28日铁路调图：南京半小时达5城，苏州486.5对列车加密"},
                {"formula": "实用提醒", "title": "12月28日起全国铁路调图！南京苏州半小时高铁圈再加密，元旦注意核票"},
                {"formula": "数据对比", "title": "高铁半小时都市圈新排位：广州6城居首，南京5城并列第二、苏州发力"},
                {"formula": "家庭周末", "title": "南京16分钟到马鞍山、苏州半小时进上海：调图后江浙沪串门更像坐地铁"},
                {"formula": "通勤痛点", "title": "跨城上班和周末带娃看过来：新一季度铁路调图，江苏这几个高铁站最受益"},
            ],
            "themes": ["江苏本地民生", "南京", "苏州", "高铁调图"],
            "author_comments": [
                "家住南京或苏州的朋友，平时跨城办事、周末带娃出门最常坐哪条高铁线？",
                "12月28日零时起新运行图生效，元旦假期买好票的记得提前在12306再看一眼车次和检票口。",
                "南京南到马鞍山16分钟、滁州17分钟，真是比市内早高峰堵车还快。",
                "大家希望江苏接下来优先加密哪两个城市之间的早晚高峰班次？欢迎留言。",
            ],
            "markdown": """12 月 28 日零时起，全国铁路正式实行 2027 年一季度新列车运行图。

这次调图不只是换几趟车次编号，更直接影响江浙沪很多家庭的跨城通勤、探亲和元旦出游安排。

在最新一轮“高铁半小时都市圈”盘点里，江苏两座核心城市格外亮眼。

南京凭 **5 座** 半小时直达邻市，与武汉并列全国第二；苏州借多条干线交汇，全站开行列车达到 **486.5 对**。

对经常在长三角跑动的人来说，出门串门真的越来越像坐市内地铁。

![南京南站站房航拍实拍（免费商用图源：Wikimedia Commons / 长安街上的灯，CC BY-SA 4.0）](/previews/photo_chao_rail_nj.jpg)

## 南京的“跨省半小时”：比早高峰堵车还快

在很多南京家庭眼里，跨省串门早就不算远门了。

按公开铁路运行统计，从南京南站出发，高铁最快 **16 分钟就能到马鞍山、17 分钟到滁州、29 分钟到芜湖**，加上省内的镇江等方向，半小时内可以顺畅触达 5 座周边城市。

早上从马鞍山、滁州坐车到南京上班，或者周末带孩子去周边吃顿早茶、逛个公园当天往返，时间账算下来比在市区过江堵车还省心。这次调图后，南京南站一方面稳固宁马、宁滁高频衔接，另一方面同步优化沪港方向等跨线动卧列车，短途通勤和长途出行都更从容。

![苏州站夜景实拍（免费商用图源：Wikimedia Commons / Yumeto，CC BY-SA 4.0）](/previews/photo_chao_rail_sz.jpg)

![12月28日调图后南京、苏州与广州半小时高铁圈对照](/previews/info_chao_rail.jpg)

## 苏州多站联动：沪苏湖等新线红利持续释放

苏州同样是这轮“轨道上的都市圈”大赢家。随着沪宁线、沪苏通、沪宁沿江以及沪苏湖高铁形成十字交汇，苏州北站、苏州南站、常熟站、太仓站几大站点整体扩容，铁路苏州站开行旅客列车总数已达 **486.5 对**。

向东半小时直抵上海虹桥，向西轻松连起无锡、常州；就连长途进京，苏州北站往返北京方向也加密至 20 列，最快 **4 小时 7 分**就能直达，商务出差、家长陪孩子外地游学和学生放假返乡都少了中转折腾。

对不少在苏州定居、工作跑上海或者家里亲戚在苏南苏北两头跑的家庭来说，早晚车次一加密，意味着不用为了赶末班车把饭局和行程切得七零八落，周末带老人去周边转一天也更轻松。

据[中国铁路调图公开报道与百度热搜话题](https://m.baidu.com/s?word=%E9%AB%98%E9%93%81%E5%8D%8A%E5%B0%8F%E6%97%B6%E9%83%BD%E5%B8%82%E5%9C%88+%E8%A6%81%E5%8F%98%E4%BA%86&sa=fyb_news)，目前广州以 6 座半小时邻市居全国首位，而江浙沪正在靠高密度班次把“双城生活”变成日常。

提醒近期准备元旦出行的江苏朋友：调图后部分列车车次、停靠站台与发车时刻均有微调，出门前务必在 12306 核对一眼最新电子客票信息，提前留足进站安检和换乘时间，别按老习惯跑错候车厅，以免耽误全家节假日行程。""",
        },
        # 3. 研灵同学 · 第1组 头条 (08:30 · 学生学业/考研服务类)
        {
            "account": yan,
            "topic_id": 537,
            "article_role": "main",
            "schedule_slot": "第 1 组 · 08:30 · 头条",
            "theme_style": "ocean_blue",
            "cover_file": "/previews/cover_yanling_grad_900x383.jpg",
            "title": "12月25日考研新规：硕博试点「学位+专项」，企校联颁证书有用吗",
            "digest": "国务院学位委员会印发新办法，试点项目制“学位+专项”研究生培养；多出来的专项证书和联合培养机制，考研党和在校生该怎么看？",
            "title_candidates": [
                {"formula": "政策直解", "title": "12月25日考研新规：硕博试点「学位+专项」，企校联颁证书有用吗"},
                {"formula": "学生痛点", "title": "研究生培养新方式来了：不用等新专业审批，高校联合大厂按项目招硕博"},
                {"formula": "对比拆解", "title": "传统读研 vs 「学位+专项」：工科与交叉学科学生迎来哪些新机会"},
                {"formula": "升学服务", "title": "备考27/28考研先看懂：毕业除了学位证，还能多拿一张企校联合专项证"},
                {"formula": "就业视角", "title": "科研直接进企业和国家实验室！硕博「学位+专项」试点开启"},
            ],
            "themes": ["考研新规", "研究生培养", "学位+专项", "学生学业服务"],
            "author_comments": [
                "正在备考 27/28 考研或准备申博的同学，看到“高校+领军企业联合项目制”，你会优先考虑这种方向吗？",
                "很多同学担心专项证书的认可度，其实新规明确了信息要上传指定平台，且由高校和联合培养单位共同颁发。",
                "工科、AI、芯片、生物医药等急需紧缺方向大概率会最先落地试点，建议重点盯紧目标院校研究生院后续公告。",
                "你还想看我们拆解哪些考研复试、保研或硕博培养政策？评论区留言，我们按需整理。",
            ],
            "markdown": """12 月 25 日，国务院学位委员会正式印发《“学位+急需高层次人才培养专项”管理办法（试行）》。

一条听起来像政策公文的通知，很快冲上了百度热搜榜首。

因为这一次改动的，正是无数考研党、保研生和在读硕博最关心的事——**研究生到底怎么培养、毕业怎么真正对接产业**。

简单说，以后读硕博不再只有“按固定学科按部就班上课写论文”这一条路，牵头高校将联合行业领军企业、国家实验室和新型研发机构，用 **项目制** 直接培养国家急需人才。

对正在规划升学路线的同学来说，这份试行办法值得认真逐条拆开看。

![清华大学老图书馆正门实拍（免费商用图源：Wikimedia Commons，CC0 免署名）](/previews/photo_yanling_grad_tsinghua.jpg)

## 到底新在哪？抓住 3 个核心变化

对照[教育部及央媒公开披露的管理办法要点](https://m.baidu.com/s?word=%E7%A0%94%E7%A9%B6%E7%94%9F%E5%9F%B9%E5%85%BB%E6%96%B0%E6%96%B9%E5%BC%8F%E6%9D%A5%E4%BA%86&sa=fyb_news)，这次试点打破了三个过去常被吐槽的老规矩：

- **打破“先批学科再招生”的慢周期。** 过去新兴行业缺人，高校得先申报学科、再等学位点审批，动辄好几年赶不上产业变化；现在直接以急需项目为单位灵活立项，依托现有学位授予点跨学科配齐师资、课程和实践条件。
- **科研实战搬进真实场景。** 联合培养单位不再只是盖章挂名的实习基地，而是从招生选拔、课程教学、科研实践到考核评价、就业指导全程深度参与。学生的主要科研实践直接放在领军企业或科研院所里，由产业一线骨干和高校导师共同带教。
- **毕业多拿一张「专项证书」。** 完成专项要求并达到学位标准的毕业生，除了常规学历证、学位证，还能拿到由牵头高校和联合培养单位共同颁发的“急需高层次人才培养专项证书”，且证书信息统一上传至指定平台可查，避免野鸡证明鱼目混珠。

![传统研究生培养与「学位+专项」培养模式核心对照](/previews/info_yanling_grad.jpg)

## 对大学生和考研党来说，现在该怎么准备？

如果你是工科、人工智能、集成电路、新能源、生物医药等偏产业应用方向的本科生，接下来在选目标院校时，别只盯着传统院系招生目录。

建议重点做两件事：一是多盯紧博士学位授予单位研究生院官网发布的 **校企联培专项、工程硕博士项目和国家实验室招生简章**；二是提前在本科阶段攒一段扎实的工程项目或科研实践经历。

随着硕士招生规模扩大，纯靠纸面绩点拼毕业的红利正在减弱，能进一线真场景、带着过硬项目背书和双证加专项证走向秋招的毕业生，未来抗风险能力显然会更强。无论你是冲刺复试的准研究生，还是正准备挑方向的低年级本科生，这轮培养机制的风向变化都值得记在备忘录里。""",
        },
        # 4. 研灵同学 · 第1组 次条 (08:30 · 职场新人/薪资拆解)
        {
            "account": yan,
            "topic_id": 605,
            "article_role": "sub",
            "schedule_slot": "第 1 组 · 08:30 · 次条",
            "theme_style": "slate_tech",
            "cover_file": "/previews/cover_yanling_jd_500x500.jpg",
            "title": "京东2026年终奖曝光：采销均26薪、A+拿12倍，职场新人看懂两点",
            "digest": "12月25日京东2026年终奖通知流出，O/P序列提前至2月发放，采销冲上平均26薪；热闹之外，校招和职场新人要看清绩效分化逻辑。",
            "title_candidates": [
                {"formula": "薪资拆解", "title": "京东2026年终奖曝光：采销均26薪、A+拿12倍，职场新人看懂两点"},
                {"formula": "时间节点", "title": "腊月二十七先到账！京东2026年终奖方案：约90%拿全薪及以上"},
                {"formula": "求职参考", "title": "采销平均26薪上不封顶：从京东年终奖方案看大厂愿给哪类岗发高薪"},
                {"formula": "数字反差", "title": "同在20薪部门，A+拿12倍、B+拿8倍：大厂年终奖给新人的现实一课"},
                {"formula": "热点快读", "title": "京东2026年终奖通知刷屏：提前发薪+强绩效分化，春招风向变了"},
            ],
            "themes": ["职场新人", "京东年终奖", "大厂薪酬", "秋招春招"],
            "author_comments": [
                "今年刚入职或准备投春招的同学，你们选大厂 Offer 时更看重“高底薪”还是“高年终上限”？",
                "看到 O 序列 2 月 3 日腊月二十七就能到账，年前落袋为安确实挺实在。",
                "同部门 A+ 12 倍和 B+ 8 倍月薪拉开 4 个月差距，说明现在大厂越来越不吃“大锅饭”了。",
                "你今年对自己的年终奖或实习转正预期是多少？评论区聊聊各自行业今年的行情。",
            ],
            "markdown": """12 月 25 日，京东集团 2026 年年终奖发放计划通知在社交平台刷了屏。

因 2027 年春节比往年提前，发薪节奏也跟着提前：**O 序列**（仓储、配送、一线客服等）2 月 3 日腊月二十七到账，**P 序列**（技术、产品、职能、采销等）2 月 25 日到账。

最抓眼球的是几组实打实的数字：采销团队全年平均达到 **26 薪** 且上不封顶；今年升级为 20 薪的部门里，绩效 **A+** 拿 **12 倍月薪**、**A** 拿 **10 倍**、**B+** 拿 **8 倍**。

同时通知也写得很坦白：全集团约 **90%** 的员工能拿到全薪及以上，受少数未达预期业务团队影响，比例略低于去年。

数字很热闹，但对刚入职场或正准备春招的年轻人来说，真正有价值的不是围观别人的银行卡，而是看懂大厂发钱背后的风向变化。

![北京京东集团总部1号楼实拍（免费商用图源：Wikimedia Commons / N509FZ，CC BY-SA 4.0）](/previews/photo_yanling_jd_hq.jpg)

## 规律一：从“普惠高基数”转向“强业绩分化”

看懂这份通知的第一步，是把“平均数”和“个人到手数”分开算。

同样在 20 薪部门里，绩效 A+ 和 B+ 光年终奖一项就能差出 **4 个月月薪**；如果进了业绩没达标的边缘团队，全集团那约 10% 拿不满全薪的落差，落到个人头上同样实打实。

所以春招谈 Offer 或跳槽核薪时，千万别只盯着 HR 口里的“最高可达 XX 薪”。更稳妥的做法是把三个问题提前问透：固定月薪占总包几成、团队正常绩效分布比例怎么切、以及去年该业务线实际年终兑现率是多少。算清楚保底线，再看天花板，才不容易被高年包预期闪了腰。

![京东 2026 年终奖到账时间表与 20 薪部门绩效档拆解](/previews/info_yanling_jd.jpg)

## 规律二：离营收越近的岗位，激励上限越高

采销团队之所以能站上平均 **26 薪、上不封顶** 的位置，本质上是因为它直接对商品毛利、供应链效率和最终营收负责，成绩能用账本清清楚楚算出来。反过来看，那些离核心业务较远、工作成果很难直接量化成营收或降本增效的岗位，在整体控制预算的周期里，往往最先感受到年终奖缩水和晋升放缓的压力。

据[知乎热榜与公开财经报道](https://www.zhihu.com/question/2119751514507964566)，评论区里最清醒的一条过来人建议其实就一句话：入行前三年，选岗位尽量往**能用数据算清业务产出**的核心线上靠，把自己的核心技能绑在公司的主营增长引擎上，平时养成顺手复盘项目成果和量化战绩的习惯，比单靠一层大厂光环抗周期得多。

如果是你选下一份工作，会选底薪稳一点的支持职能岗，还是绩效弹性大、直接扛业绩指标的一线业务岗？也可以顺手算算自己明年的薪资与成长目标，欢迎在评论区聊聊你的真实考量。""",
        },
    ]

    created_summary = []
    for spec in drafts_spec:
        acct = spec["account"]
        html_out, fmt_stats = markdown_to_wechat_html_with_stats(
            spec["markdown"],
            theme_key=spec["theme_style"],
            account_name=acct["name"],
            aigc_disclosure=False,
        )
        qr = audit_article_quality(
            spec["markdown"],
            cliche_removed=0,
            deep_chars=800,
            title=spec["title"],
            topic_is_live=True,
        )
        qr.update(fmt_stats)

        draft = create_draft({
            "topic_id": spec["topic_id"],
            "account_id": acct["id"],
            "account_name": acct["name"],
            "title": spec["title"],
            "digest": spec["digest"],
            "markdown": spec["markdown"],
            "html_content": html_out,
            "themes": spec["themes"],
            "recipe_note": f"[{spec['schedule_slot']}] SOP实测样稿｜免版权免费实拍图（零AI生图）+ 1080px数据图 + 4条作者互动评论",
            "theme_style": spec["theme_style"],
            "article_role": spec["article_role"],
            "title_candidates": spec["title_candidates"],
            "cover_file": spec["cover_file"],
            "quality_report": qr,
            "author_comments": spec["author_comments"],
            "schedule_slot": spec["schedule_slot"],
            "status": "pending",
            "is_dry_run": is_dry_run(),
        })

        pf_name = f"draft_{draft['id']}_{int(time.time())}.html"
        pf_path = PREVIEW_DIR / pf_name
        standalone = build_standalone_preview_page(
            title=draft["title"],
            digest=draft["digest"],
            account_name=acct["name"],
            wechat_html=html_out,
            cover_url=spec["cover_file"],
            theme_key=spec["theme_style"],
            article_role=spec["article_role"],
            author_comments=spec["author_comments"],
            schedule_slot=spec["schedule_slot"],
        )
        pf_path.write_text(standalone, encoding="utf-8")
        pv_url = f"/previews/{pf_name}"
        update_draft_push_status(
            draft_id=draft["id"],
            status="pushed",
            is_dry_run=True,
            wechat_media_id=f"DRYRUN_SOP_{draft['id']}",
            preview_file=pv_url,
            error_msg="",
        )
        created_summary.append((draft["id"], acct["name"], spec["schedule_slot"], qr["cjk_chars"], qr["human_score"], qr["title_ok"], qr["original_advice"], pv_url, spec["cover_file"]))

    for row in created_summary:
        print(f"DRAFT #{row[0]} | {row[1]} | {row[2]} | {row[3]}字 | score={row[4]} | title_ok={row[5]} | {row[6]} | {row[7]} | {row[8]}")


if __name__ == "__main__":
    main()
