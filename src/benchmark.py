from __future__ import annotations

import csv
import html as html_lib
import io
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import Any
import httpx
import openpyxl
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from src.analyzer import infer_themes_locally
from src.config import get_gemini_api_key, get_gemini_model
from src.db import get_conn, now_str

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9",
}


class ArticleTeardownOut(BaseModel):
    themes: list[str] = Field(description="2-3个母题标签")
    title_formula: str = Field(description="30字以内提炼该标题的吸睛句式公式")
    opening_hook: str = Field(description="55字以内拆解前3段是如何留住读者防止跳出的")
    structure_skeleton: list[str] = Field(description="3-4步提炼全文行文推进骨架，供我方公众号借鉴")
    winning_reason: str = Field(description="50字以内总结该文成为爆款的核心原因")


def init_benchmark_tables() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS benchmark_accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                niche TEXT NOT NULL DEFAULT '综合观察',
                wechat_alias TEXT NOT NULL DEFAULT '',
                target_audience TEXT NOT NULL DEFAULT '',
                avg_reads INTEGER NOT NULL DEFAULT 0,
                hit_rate REAL NOT NULL DEFAULT 0.0,
                note TEXT NOT NULL DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS benchmark_articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bm_account_name TEXT NOT NULL,
                title TEXT NOT NULL,
                url TEXT NOT NULL DEFAULT '',
                cover_image TEXT NOT NULL DEFAULT '',
                pub_date TEXT NOT NULL,
                reads INTEGER NOT NULL DEFAULT 0,
                likes INTEGER NOT NULL DEFAULT 0,
                wows INTEGER NOT NULL DEFAULT 0,
                is_100k INTEGER NOT NULL DEFAULT 0,
                word_count INTEGER NOT NULL DEFAULT 0,
                themes TEXT NOT NULL DEFAULT '[]',
                title_formula TEXT NOT NULL DEFAULT '',
                opening_hook TEXT NOT NULL DEFAULT '',
                structure_skeleton TEXT NOT NULL DEFAULT '[]',
                winning_reason TEXT NOT NULL DEFAULT '',
                raw_opening TEXT NOT NULL DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS writing_instructions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        cnt_wi = conn.execute("SELECT COUNT(1) FROM writing_instructions").fetchone()[0]
        if cnt_wi == 0:
            from src.default_instructions import DEFAULT_WRITING_INSTRUCTIONS
            ts = now_str()
            for name, content in DEFAULT_WRITING_INSTRUCTIONS:
                conn.execute(
                    "INSERT INTO writing_instructions(name, content, created_at, updated_at) VALUES (?, ?, ?, ?)",
                    (name, content, ts, ts),
                )


def seed_benchmark_demo(force: bool = False) -> None:
    init_benchmark_tables()
    with get_conn() as conn:
        cnt = conn.execute("SELECT COUNT(1) FROM benchmark_accounts").fetchone()[0]
        if cnt > 0 and not force:
            return
        if force:
            conn.execute("DELETE FROM benchmark_articles WHERE is_demo = 1")
            conn.execute("DELETE FROM benchmark_accounts WHERE is_demo = 1")

        ts = now_str()
        rivals = [
            ("冰点周刊", "社会民生 / 深度纪实", "bingdianweekly", "关注时代切片与普通人命运的深度读者", 86000, 42.0, "极擅长用一个小人物的具体账单或一天作息切入宏大议题"),
            ("晚点LatePost", "职场商业 / 科技一线", "latepost", "互联网大厂员工、创业者与商业关注者", 92000, 55.0, "首段必抛独家核心数字与人事/业务反差，零废话密度极高"),
            ("真实故事计划", "婚恋关系 / 城市青年", "zhenshigushi1", "22-38岁一二线都市男女", 74000, 36.0, "第一人称细节叙事极抓人，前150字必出生活冲突悬念"),
            ("果壳", "家庭教育 / 科学生活", "Guokr42", "理性中产父母与青年群体", 68000, 31.0, "反常识设问标题 + 破除焦虑误区，转发家族群比例极高"),
            ("三联生活实验室", "消费生活 / 城市趋势", "LIFELAB2020", "一二线年轻白领", 79000, 45.0, "造词与现象归纳能力极强（如县城贵妇、反向消费、脆皮打工人）"),
        ]
        for name, niche, alias, aud, avgr, hitr, note in rivals:
            conn.execute(
                "INSERT OR IGNORE INTO benchmark_accounts(name, niche, wechat_alias, target_audience, avg_reads, hit_rate, note, is_demo, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)",
                (name, niche, alias, aud, avgr, hitr, note, ts),
            )

        today = datetime.now().date()
        samples = [
            (
                "三联生活实验室",
                "第一批不买大牌包的上海白领，开始流行背帆布袋去社区食堂拼桌",
                100000, 2840, 1620, 1, 2150,
                ["消费", "平替", "生活方式"],
                "【人群标签】+【反差行为A】+【具象新趋势B】",
                "第一句直接写陆家嘴白领中午12点脱下西装在12元社区食堂排队的反差画面，3秒建立画面感。",
                ["1. 现场切片：写字楼白领涌入12元现炒社区食堂的真实午休场景", "2. 算账祛魅：对比过去65元轻食外卖与如今去溢价消费的心理转变", "3. 身份认同：点破年轻人不是变穷了，而是把面子预算收回来取悦自己"],
                "精准捕捉一线白领对高溢价消费的疲惫感，创造‘去精致化羞耻’情绪共鸣，转发率极高。",
            ),
            (
                "真实故事计划",
                "31岁只领证不办婚礼：省下28万酒席钱后，我和伴侣提前还清了车贷",
                100000, 3420, 2190, 1, 2680,
                ["结婚", "极简婚礼", "家庭账单"],
                "【具体年龄+反传统动作】+【省下的精确金额】+【爽感结果】",
                "开篇直接晒出双方父母原本列出的32桌酒席预算单（28.6万元），紧接着写两人如何用一顿家宴化解博弈。",
                ["1. 账单冲突：摆出28.6万传统婚庆预算表与小家庭现金流压力", "2. 谈判实录：如何说服双方父母接受‘两桌至亲家宴+旅行领证’", "3. 婚后体感：把面子钱变成家庭安全垫后的松弛婚姻状态"],
                "具体金额数字极具视觉冲击力，完读率与评论区晒同款经历互动爆棚。",
            ),
            (
                "晚点LatePost",
                "大厂春招的隐秘转向：初级岗砍掉四成，一个人加一套AI流顶一个组",
                100000, 2150, 1890, 1, 3100,
                ["职场", "AI", "裁员"],
                "【行业隐秘转向】+【残酷缩招比例】+【新型用人公式】",
                "首段不谈技术概念，直接给出三家大厂业务线HC对比表与一位总监的原话：‘不再招只会出60分初稿的人’。",
                ["1. 硬核数据破题：一线业务部门HC结构与薪酬向复合岗集中的实况", "2. 内部案例对比：同一个营销需求在去年与今年的工时人员对比", "3. 个体出路判断：哪些能力正在溢价、哪些苦劳彻底归零"],
                "独家一手体感强，直击职场人饭碗焦虑，朋友圈行业转发率极高。",
            ),
            (
                "冰点周刊",
                "在云南小城花1500元包月过冬的60后父母：不想回北方，也不想带孙子",
                94500, 1980, 1340, 0, 2890,
                ["养老", "代际关系", "旅居"],
                "【低成本数字反差】+【新银发族群体】+【打破传统的真实态度】",
                "从早上八点云南弥勒菜市场五块钱一筐草莓写起，引出三位结伴租房过冬的退休教师。",
                ["1. 烟火气开篇：南方小城低物价与暖阳下的60后退休日常", "2. 算账与边界：1500元包月成本账，以及与独生子女保持体面距离的共识", "3. 现实隐忧：75岁分水岭后的医疗半径与只租不买铁律"],
                "既满足年轻人对理想退休的向往，又精准切中代际边界痛点。",
            ),
            (
                "果壳",
                "停掉一年三万的少儿才艺班后，神经科学告诉你孩子的大脑发生了什么",
                82000, 1650, 1120, 0, 2300,
                ["家庭教育", "育儿", "脑科学"],
                "【热门减负动作】+【科学权威背书】+【好奇心悬念】",
                "先用上海家长退课省3万的热帖切入，随即抛出儿童自由玩耍时间与前额叶执行功能的实验数据。",
                ["1. 热点引入：中产家庭密集停掉高溢价非刚需兴趣班现象", "2. 科学拆解：日程排满为什么反而摧毁孩子的内驱力与专注度", "3. 替代清单：三项几乎不花钱却真正重塑大脑的户外与生活实践"],
                "为想给孩子减负却心怀内疚的父母提供了硬核科学定心丸，收藏率极高。",
            ),
            (
                "三联生活实验室",
                "县城相亲市场的新硬通货：不看大厂Title，只看下班能不能六点到家",
                100000, 2690, 1580, 1, 2240,
                ["结婚", "相亲", "县城民生"],
                "【场景新硬通货】+【否定旧光环】+【肯定具体生活细节】",
                "对比年薪40万常年出差的互联网产品经理与月薪6500六点准时买菜回家的小城事业编在相亲桌上的冷暖反差。",
                ["1. 相亲桌反差现场：大厂高薪光环在小城婚恋市场失灵", "2. 情绪与时间账：为什么‘能搭把手过日子’权重压倒了账面高薪", "3. 两种人生底色：留在一线还是回县城的真实代价对比"],
                "双城生活与婚恋价值碰撞，评论区两派争论极其激烈。",
            ),
        ]

        for idx, (acc, title, reads, likes, wows, is100k, wc, themes, tf, hook, skel, reason) in enumerate(samples):
            pdate = (today - timedelta(days=idx * 2 + 1)).strftime("%Y-%m-%d")
            conn.execute(
                """
                INSERT INTO benchmark_articles(
                    bm_account_name, title, url, cover_image, pub_date, reads, likes, wows,
                    is_100k, word_count, themes, title_formula, opening_hook, structure_skeleton,
                    winning_reason, raw_opening, is_demo, created_at
                ) VALUES (?, ?, 'https://mp.weixin.qq.com/', '', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', 1, ?)
                """,
                (
                    acc, title, pdate, reads, likes, wows, is100k, wc,
                    json.dumps(themes, ensure_ascii=False), tf, hook,
                    json.dumps(skel, ensure_ascii=False), reason, ts,
                ),
            )


def _extract_meta(html_text: str, prop: str) -> str:
    pat1 = r'<meta[^>]+(?:property|name)=["\']' + re.escape(prop) + r'["\'][^>]+content=["\']([^"\']*)["\']'
    pat2 = r'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name)=["\']' + re.escape(prop) + r'["\']'
    m = re.search(pat1, html_text, re.I) or re.search(pat2, html_text, re.I)
    return html_lib.unescape(m.group(1)).strip() if m else ""


def parse_and_teardown_wechat_url(url: str, fallback_account: str = "") -> dict[str, Any]:
    """Fetch a real public WeChat Official Account article URL (mp.weixin.qq.com/s/...) and teardown its hook & skeleton."""
    init_benchmark_tables()
    clean_url = (url or "").strip()
    if not clean_url.startswith("http"):
        raise ValueError("请输入完整的微信公众号文章链接（如 https://mp.weixin.qq.com/s/...）")

    with httpx.Client(headers=HEADERS, follow_redirects=True, verify=False, timeout=15.0) as client:
        resp = client.get(clean_url)
        resp.raise_for_status()
        page_html = resp.text

    title = _extract_meta(page_html, "og:title")
    if not title:
        m_t = re.search(r"<title>(.*?)</title>", page_html, re.S | re.I)
        title = html_lib.unescape(m_t.group(1)).strip() if m_t else ""
    if not title or "验证" in title and len(page_html) < 5000:
        raise ValueError("该链接触发了微信环境验证或已失效，请确认是公开可访问的公众号图文链接")

    desc = _extract_meta(page_html, "og:description")
    cover = _extract_meta(page_html, "og:image")
    author = _extract_meta(page_html, "og:article:author")
    if not author:
        m_nick = re.search(r'var\s+nickname\s*=\s*htmlDecode\("([^"]+)"\)|id="js_name"[^>]*>([^<]+)<', page_html)
        if m_nick:
            author = html_lib.unescape(m_nick.group(1) or m_nick.group(2) or "").strip()
    author = author or fallback_account or "外部对标公众号"

    # Extract #js_content paragraphs & subheadings
    m_body = re.search(r'id="js_content"[^>]*>([\s\S]*?)</div>\s*<script', page_html)
    body_raw = m_body.group(1) if m_body else page_html
    # Split blocks before stripping tags
    block_html = re.sub(r"</(p|section|h1|h2|h3|blockquote|li)>", "\n", body_raw, flags=re.I)
    plain_text = html_lib.unescape(re.sub(r"<[^>]+>", "", block_html))
    paragraphs = [re.sub(r"\s+", " ", ln).strip() for ln in plain_text.splitlines() if len(ln.strip()) >= 8]
    full_clean = "\n".join(paragraphs)
    word_count = len(re.sub(r"\s+", "", full_clean))
    opening_text = " / ".join(paragraphs[:4])[:280]

    teardown = _run_ai_or_local_teardown(title, desc, paragraphs, word_count)

    ts = now_str()
    today_str = datetime.now().strftime("%Y-%m-%d")
    with get_conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO benchmark_accounts(name, niche, avg_reads, hit_rate, note, is_demo, created_at) "
            "VALUES (?, ?, 50000, 35.0, '通过文章链接自动收录的对标公众号', 0, ?)",
            (author, " / ".join(teardown["themes"][:2]), ts),
        )
        cur = conn.execute(
            """
            INSERT INTO benchmark_articles(
                bm_account_name, title, url, cover_image, pub_date, reads, likes, wows,
                is_100k, word_count, themes, title_formula, opening_hook, structure_skeleton,
                winning_reason, raw_opening, is_demo, created_at
            ) VALUES (?, ?, ?, ?, ?, 100000, 1200, 680, 1, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                author, title, clean_url, cover, today_str, word_count,
                json.dumps(teardown["themes"], ensure_ascii=False),
                teardown["title_formula"], teardown["opening_hook"],
                json.dumps(teardown["structure_skeleton"], ensure_ascii=False),
                teardown["winning_reason"], opening_text, ts,
            ),
        )
        art_id = int(cur.lastrowid)
        row = conn.execute("SELECT * FROM benchmark_articles WHERE id = ?", (art_id,)).fetchone()
    return _row_to_bm_article(row)


def _run_ai_or_local_teardown(title: str, desc: str, paragraphs: list[str], word_count: int) -> dict[str, Any]:
    api_key = get_gemini_api_key()
    sample_body = "\n".join(paragraphs[:25])[:2200]
    if api_key and sample_body:
        try:
            client = genai.Client(api_key=api_key)
            prompt = (
                f"请作为资深新媒体主编，拆解这篇对标公众号爆文的写作技法：\n"
                f"标题：{title}\n摘要：{desc}\n全文字数：约{word_count}字\n正文前中段节选：\n{sample_body}\n\n"
                "请精准提炼其标题公式、前3段防跳出开篇钩子、3-4步全文行文推进骨架，以及值得我方借鉴的核心亮点。"
            )
            resp = client.models.generate_content(
                model=get_gemini_model(),
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=ArticleTeardownOut,
                    temperature=0.35,
                ),
            )
            return json.loads(resp.text or "{}")
        except Exception:
            pass

    themes = infer_themes_locally(f"{title} {desc}")
    has_num = bool(re.search(r"\d+", title))
    formula = "【具象数字/人群锚点】+【反常识动作或冲突结果】" if has_num else "【痛点场景切入】+【情绪反差结论】"
    hook_preview = paragraphs[0][:75] if paragraphs else (desc[:75] or "开门见山直接切入核心议题")
    short_p = [p for p in paragraphs[2:18] if 6 <= len(p) <= 26][:3]
    skel = [
        f"1. 开篇立钩：{hook_preview}…",
        f"2. 中段展开：{short_p[0] if short_p else '摆出核心事实对比与现实痛点账单'}",
        f"3. 纵深递进：{short_p[1] if len(short_p) > 1 else '拆解多方利益冲突与普通人的真实处境'}",
        "4. 收束共鸣：给出清醒取舍判断，留出评论区互动话题",
    ]
    return {
        "themes": themes,
        "title_formula": formula,
        "opening_hook": f"首段仅 {len(paragraphs[0]) if paragraphs else 30} 字即直入具体情境（「{hook_preview[:36]}…」），节奏紧凑压低跳出率。",
        "structure_skeleton": skel,
        "winning_reason": f"全篇约 {word_count} 字、共 {len(paragraphs)} 个短自然段，手机屏阅读呼吸感好，观点与细节密度均衡。",
    }


def import_benchmark_file(raw_bytes: bytes, filename: str, default_account: str = "同行对标号") -> dict[str, Any]:
    """Import competitor stats exported from NewRank / Xigua / WeChat Search (.xlsx / .csv)."""
    init_benchmark_tables()
    rows_2d: list[list[Any]] = []
    if filename.lower().endswith((".xlsx", ".xlsm")):
        wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), data_only=True)
        rows_2d = [list(r) for r in wb.active.iter_rows(values_only=True)]
    else:
        text = ""
        for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
            try:
                text = raw_bytes.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        rows_2d = [list(r) for r in csv.reader(io.StringIO(text))]

    if len(rows_2d) < 2:
        raise ValueError("表格内容为空")

    headers = [str(c or "").strip().lower() for c in rows_2d[0]]

    def _find_col(kws: list[str]) -> int:
        for kw in kws:
            for i, h in enumerate(headers):
                if kw in h:
                    return i
        return -1

    c_acc = _find_col(["公众号", "账号", "作者", "名称", "account"])
    c_title = _find_col(["标题", "文章", "title"])
    c_date = _find_col(["时间", "日期", "date"])
    c_read = _find_col(["阅读", "read"])
    c_like = _find_col(["点赞", "赞", "like"])
    c_wow = _find_col(["在看", "wow"])
    c_url = _find_col(["链接", "网址", "url"])

    if c_title < 0:
        raise ValueError("未识别到「标题/文章标题」列")

    ts = now_str()
    imported = 0
    acc_reads: dict[str, list[int]] = defaultdict(list)
    with get_conn() as conn:
        for r in rows_2d[1:]:
            if not r or c_title >= len(r) or not str(r[c_title] or "").strip():
                continue
            title = str(r[c_title]).strip()
            acc_name = str(r[c_acc]).strip() if (c_acc >= 0 and c_acc < len(r) and r[c_acc]) else default_account
            raw_r = str(r[c_read] if c_read >= 0 and c_read < len(r) else "0")
            is_100k = 1 if ("10w" in raw_r.lower() or "10万" in raw_r or "100000" in raw_r) else 0
            m_num = re.search(r"\d+(\.\d+)?", raw_r.replace(",", ""))
            reads = 100000 if is_100k else (int(float(m_num.group(0)) * (10000 if "万" in raw_r or "w" in raw_r.lower() else 1)) if m_num else 0)
            if reads >= 100000:
                is_100k = 1
            likes = int(re.sub(r"\D", "", str(r[c_like])) or 0) if (c_like >= 0 and c_like < len(r) and r[c_like]) else 0
            wows = int(re.sub(r"\D", "", str(r[c_wow])) or 0) if (c_wow >= 0 and c_wow < len(r) and r[c_wow]) else 0
            pdate = str(r[c_date] or datetime.now().strftime("%Y-%m-%d"))[:10] if (c_date >= 0 and c_date < len(r)) else datetime.now().strftime("%Y-%m-%d")
            url = str(r[c_url] or "") if (c_url >= 0 and c_url < len(r)) else ""

            td = _run_ai_or_local_teardown(title, "", [], 1800)
            conn.execute(
                """
                INSERT INTO benchmark_articles(
                    bm_account_name, title, url, cover_image, pub_date, reads, likes, wows,
                    is_100k, word_count, themes, title_formula, opening_hook, structure_skeleton,
                    winning_reason, raw_opening, is_demo, created_at
                ) VALUES (?, ?, ?, '', ?, ?, ?, ?, ?, 1800, ?, ?, ?, ?, ?, '', 0, ?)
                """,
                (
                    acc_name, title, url, pdate, reads, likes, wows, is_100k,
                    json.dumps(td["themes"], ensure_ascii=False), td["title_formula"],
                    td["opening_hook"], json.dumps(td["structure_skeleton"], ensure_ascii=False),
                    td["winning_reason"], ts,
                ),
            )
            acc_reads[acc_name].append(reads)
            imported += 1

        for aname, rlist in acc_reads.items():
            avg_r = int(sum(rlist) / len(rlist)) if rlist else 0
            hit_r = round(sum(1 for x in rlist if x >= 80000) / len(rlist) * 100, 1) if rlist else 0.0
            conn.execute(
                "INSERT INTO benchmark_accounts(name, niche, avg_reads, hit_rate, note, is_demo, created_at) "
                "VALUES (?, '表格导入同行', ?, ?, '从外部同行统计表导入', 0, ?) "
                "ON CONFLICT(name) DO UPDATE SET avg_reads=excluded.avg_reads, hit_rate=excluded.hit_rate",
                (aname, avg_r, hit_r, ts),
            )
    return {"imported_rows": imported, "accounts": list(acc_reads.keys())}


def _row_to_bm_article(row: Any) -> dict[str, Any]:
    d = dict(row)
    d["is_100k"] = bool(d["is_100k"])
    d["themes"] = json.loads(d["themes"] or "[]")
    d["structure_skeleton"] = json.loads(d["structure_skeleton"] or "[]")
    d["like_rate"] = round((d["likes"] + d["wows"]) / max(1, d["reads"]) * 100, 2)
    return d


def get_benchmark_dashboard(account_name: str = "") -> dict[str, Any]:
    init_benchmark_tables()
    seed_benchmark_demo(force=False)
    with get_conn() as conn:
        accs = [dict(r) for r in conn.execute("SELECT * FROM benchmark_accounts ORDER BY avg_reads DESC").fetchall()]
        cnt_rows = conn.execute(
            "SELECT bm_account_name, COUNT(1) AS cnt, ROUND(AVG(reads)) AS avg_r "
            "FROM benchmark_articles GROUP BY bm_account_name"
        ).fetchall()
        cnt_map = {r["bm_account_name"]: (int(r["cnt"]), int(r["avg_r"] or 0)) for r in cnt_rows}
        for a in accs:
            c, ar = cnt_map.get(a["name"], (0, a.get("avg_reads", 0)))
            a["article_count"] = c
            if not a.get("avg_reads"):
                a["avg_reads"] = ar
        if account_name:
            art_rows = conn.execute(
                "SELECT * FROM benchmark_articles WHERE bm_account_name = ? ORDER BY reads DESC, id DESC", (account_name,)
            ).fetchall()
        else:
            art_rows = conn.execute("SELECT * FROM benchmark_articles ORDER BY reads DESC, id DESC LIMIT 50").fetchall()

        # Compare rival hot themes vs our matrix's recent themes
        our_rows = conn.execute("SELECT themes, AVG(completion_rate) AS avg_comp FROM article_metrics GROUP BY themes ORDER BY stat_date DESC LIMIT 60").fetchall()

    articles = [_row_to_bm_article(r) for r in art_rows]
    rival_theme_counter: Counter[str] = Counter()
    rival_theme_reads: dict[str, list[int]] = defaultdict(list)
    formula_counter: Counter[str] = Counter()
    for a in articles:
        if a.get("title_formula"):
            formula_counter[a["title_formula"]] += 1
        for t in a["themes"]:
            rival_theme_counter[t] += 1
            rival_theme_reads[t].append(int(a.get("reads") or 0))

    our_theme_comp: dict[str, list[float]] = defaultdict(list)
    for r in our_rows:
        try:
            for t in json.loads(r["themes"] or "[]"):
                our_theme_comp[t].append(float(r["avg_comp"] or 0.0))
        except Exception:
            pass

    theme_gaps = []
    for tag, cnt in rival_theme_counter.most_common(8):
        covered = tag in our_theme_comp
        r_list = rival_theme_reads.get(tag) or [0]
        o_list = our_theme_comp.get(tag) or []
        theme_gaps.append({
            "theme": tag,
            "rival_hits": cnt,
            "rival_avg_reads": int(sum(r_list) / len(r_list)),
            "our_covered": covered,
            "own_completion_rate": round(sum(o_list) / len(o_list), 1) if o_list else None,
        })

    title_formulas = [{"formula": f, "count": c} for f, c in formula_counter.most_common(6)]

    total_100k = sum(1 for a in articles if a["is_100k"])
    avg_like_rate = round(sum(a["like_rate"] for a in articles) / len(articles), 2) if articles else 0.0
    avg_reads = int(round(sum(int(a["reads"] or 0) for a in articles) / len(articles))) if articles else 0
    hit_rate = round(total_100k / len(articles) * 100, 1) if articles else 0.0

    return {
        "kpis": {
            "tracked_accounts": len(accs),
            "sample_articles": len(articles),
            "hit_100k_count": total_100k,
            "hit_rate": hit_rate,
            "avg_reads": avg_reads,
            "avg_like_rate": avg_like_rate,
        },
        "accounts": accs,
        "articles": articles,
        "theme_gaps": theme_gaps,
        "title_formulas": title_formulas,
    }


def list_skeletons() -> list[dict[str, Any]]:
    init_benchmark_tables()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM benchmark_articles ORDER BY is_demo ASC, id DESC LIMIT 100"
        ).fetchall()
    return [_row_to_bm_article(r) for r in rows]


def create_or_update_skeleton(payload: dict[str, Any], skeleton_id: int | None = None) -> dict[str, Any]:
    init_benchmark_tables()
    bm_account = (payload.get("bm_account_name") or "自定义骨架").strip() or "自定义骨架"
    title = (payload.get("title") or "").strip()
    if not title:
        raise ValueError("骨架名称 / 示例标题不能为空")
    title_formula = (payload.get("title_formula") or "").strip()
    opening_hook = (payload.get("opening_hook") or "").strip()
    winning_reason = (payload.get("winning_reason") or "").strip()
    url = (payload.get("url") or "").strip()

    raw_skel = payload.get("structure_skeleton")
    if isinstance(raw_skel, str):
        skel_list = [ln.strip() for ln in raw_skel.splitlines() if ln.strip()]
    elif isinstance(raw_skel, list):
        skel_list = [str(x).strip() for x in raw_skel if str(x).strip()]
    else:
        skel_list = []

    raw_themes = payload.get("themes")
    if isinstance(raw_themes, str):
        themes_list = [x.strip() for x in re.split(r"[,，、/\s]+", raw_themes) if x.strip()][:6]
    elif isinstance(raw_themes, list):
        themes_list = [str(x).strip() for x in raw_themes if str(x).strip()][:6]
    else:
        themes_list = infer_themes_locally(title, opening_hook)

    pub_date = (payload.get("pub_date") or datetime.now().strftime("%Y-%m-%d")).strip()
    ts = now_str()

    with get_conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO benchmark_accounts(name, niche, wechat_alias, target_audience, avg_reads, hit_rate, note, is_demo, created_at) "
            "VALUES (?, ?, '', '', 0, 0.0, '用户自定义骨架来源', 0, ?)",
            (bm_account, " / ".join(themes_list[:2]) or "自定义模板", ts),
        )
        if skeleton_id is not None:
            existing = conn.execute("SELECT id FROM benchmark_articles WHERE id = ?", (skeleton_id,)).fetchone()
            if not existing:
                raise ValueError(f"骨架模板 #{skeleton_id} 不存在")
            conn.execute(
                """
                UPDATE benchmark_articles
                SET bm_account_name = ?, title = ?, url = ?, themes = ?,
                    title_formula = ?, opening_hook = ?, structure_skeleton = ?,
                    winning_reason = ?, is_demo = 0
                WHERE id = ?
                """,
                (
                    bm_account,
                    title,
                    url,
                    json.dumps(themes_list, ensure_ascii=False),
                    title_formula,
                    opening_hook,
                    json.dumps(skel_list, ensure_ascii=False),
                    winning_reason,
                    skeleton_id,
                ),
            )
            target_id = skeleton_id
        else:
            cur = conn.execute(
                """
                INSERT INTO benchmark_articles(
                    bm_account_name, title, url, cover_image, pub_date,
                    reads, likes, wows, is_100k, word_count, themes,
                    title_formula, opening_hook, structure_skeleton, winning_reason,
                    raw_opening, is_demo, created_at
                ) VALUES (?, ?, ?, '', ?, 0, 0, 0, 0, 0, ?, ?, ?, ?, ?, '', 0, ?)
                """,
                (
                    bm_account,
                    title,
                    url,
                    pub_date,
                    json.dumps(themes_list, ensure_ascii=False),
                    title_formula,
                    opening_hook,
                    json.dumps(skel_list, ensure_ascii=False),
                    winning_reason,
                    ts,
                ),
            )
            target_id = int(cur.lastrowid)
        row = conn.execute("SELECT * FROM benchmark_articles WHERE id = ?", (target_id,)).fetchone()
    return _row_to_bm_article(row)


def _row_to_instruction(r: Any) -> dict[str, Any]:
    d = dict(r)
    txt = str(d.get("content") or "")
    lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
    preview = " ".join(lines[:4])[:180]
    d["char_count"] = len(txt)
    d["preview"] = preview
    # Keep title alias for seamless writer/UI compatibility
    d["title"] = d.get("name") or ""
    return d


def list_writing_instructions() -> list[dict[str, Any]]:
    init_benchmark_tables()
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM writing_instructions ORDER BY id ASC").fetchall()
    return [_row_to_instruction(r) for r in rows]


def get_writing_instruction(instruction_id: int) -> dict[str, Any] | None:
    init_benchmark_tables()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM writing_instructions WHERE id = ?", (instruction_id,)).fetchone()
    return _row_to_instruction(row) if row else None


def create_or_update_writing_instruction(
    name: str,
    content: str,
    instruction_id: int | None = None,
) -> dict[str, Any]:
    init_benchmark_tables()
    clean_content = (content or "").strip()
    if not clean_content:
        raise ValueError("写作指令内容不能为空")
    clean_name = (name or "").strip()
    if not clean_name:
        first_ln = next((ln.lstrip("# ").strip() for ln in clean_content.splitlines() if ln.strip()), "自定义写作指令")
        clean_name = first_ln[:40]
    ts = now_str()
    with get_conn() as conn:
        if instruction_id is not None:
            exists = conn.execute("SELECT id FROM writing_instructions WHERE id = ?", (instruction_id,)).fetchone()
            if not exists:
                raise ValueError(f"写作指令 #{instruction_id} 不存在")
            conn.execute(
                "UPDATE writing_instructions SET name = ?, content = ?, updated_at = ? WHERE id = ?",
                (clean_name, clean_content, ts, instruction_id),
            )
            tid = instruction_id
        else:
            cur = conn.execute(
                "INSERT INTO writing_instructions(name, content, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (clean_name, clean_content, ts, ts),
            )
            tid = int(cur.lastrowid)
        row = conn.execute("SELECT * FROM writing_instructions WHERE id = ?", (tid,)).fetchone()
    return _row_to_instruction(row)


def delete_writing_instruction(instruction_id: int) -> None:
    init_benchmark_tables()
    with get_conn() as conn:
        conn.execute("DELETE FROM writing_instructions WHERE id = ?", (instruction_id,))


def delete_skeleton(skeleton_id: int) -> None:
    init_benchmark_tables()
    with get_conn() as conn:
        conn.execute("DELETE FROM benchmark_articles WHERE id = ?", (skeleton_id,))
