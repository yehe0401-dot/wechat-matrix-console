# WeChat Matrix Console · 微信公众号矩阵主编工作台

一个**极简、零前端构建、开箱即用**的 Python 3.10+ 微信公众号矩阵管理系统，专为一人或小团队统管十几个微信公众号设计，打通：

> **五大平台热榜抓取与母题/评论总结 → 权重评估与推荐适配账号 → Gemini 去 AI 味原创写作并仅推草稿箱 → 周度/月度矩阵数据复盘（免逐个登录后台）**

---

## 一、核心安全与设计准则

1. **绝对禁止自动群发**：微信侧代码（`src/wechat_draft.py`）严格**只调用新增草稿接口（`cgi-bin/draft/add`）**，未引入任何群发（`mass`）或发布（`freepublish`）接口，所有稿件必须由人工在公众号后台草稿箱确认群发。
2. **零 Node/npm 打包**：后端 `FastAPI + SQLite + google-genai`，前端原生单页托管（Tailwind CSS CDN + Chart.js CDN + 原生 JS），一行 `python app.py` 直接运行。
3. **Dry-Run 试跑 + 固定 IP 转发**：默认开启 `DRY_RUN=true`（生成本地微信手机端排版 HTML 预览而不调真实微信 API），支持通过 `.env` 中的 `WECHAT_API_BASE` 无缝对接免费固定 IP 转发代理。
4. **单号故障隔离**：批量抓取、批量写作推草稿箱、批量拉取 `datacube` 统计时，任意单源或单公众号报错均独立捕获记录，不影响其他账号。

---

## 二、三步快速启动

### 1. 安装依赖

在项目根目录下执行：

```bash
pip install -r requirements.txt
```

### 2. 启动控制台

```bash
python app.py
```

打开浏览器访问：**http://127.0.0.1:8000**

- 首次启动会自动生成 `assets/default_cover.jpg`（`900x383` 标准 2.35:1 封面）与 `data/console.db`。
- 默认内置 **5 个矩阵演示账号、带【结婚/母婴/恋爱】等母题标注的热点卡片、3 篇不同状态的审校稿件与 30 天模拟阅读数据**，一打开即可体验完整四大页面与周/月报图表；点击左下角 **「清空演示数据」** 即可一键切入正式生产。

---

## 三、免费 Gemini API Key 配置方式

1. 访问 Google AI Studio：**https://aistudio.google.com/apikey**
2. 登录 Google 账号，点击 **Create API key** 免费创建密钥（`gemini-2.5-flash` 拥有充裕的免费额度，非常适合日常热点批量结构化母题分析与 1500 字原创写作）。
3. 配置方式（二选一）：
   - **方式 A（界面直接配置）**：启动控制台后，点击左下角 **「Gemini 引擎 -> 点击配置」**，粘贴 API Key 保存即可即时写入 `.env` 生效。
   - **方式 B（编辑 `.env` 文件）**：
     ```env
     GEMINI_API_KEY=AIzaSyYourRealApiKeyHere
     GEMINI_MODEL=gemini-2.5-flash
     ```

> 💡 未配置 `GEMINI_API_KEY` 时，系统会自动降级到内置本地规则初筛与试跑写作模板，确保离线/无 Key 也能跑通全链路测试。

---

## 四、如何接入真实微信公众号

### 1. 获取公众号 AppID 与 AppSecret
1. 登录 [微信公众平台](https://mp.weixin.qq.com/) → 左侧菜单 **「设置与开发」 → 「基本配置」**。
2. 复制 **开发者ID (AppID)** 并启用生成 **开发者密码 (AppSecret)**。
3. 将你运行本程序的机器公网 IP（或固定 IP 转发代理服务器 IP）填入 **「IP白名单」**。

### 2. （可选）免买服务器配置免费固定 IP 转发 (`WECHAT_API_BASE`)
如果你在家庭宽带/动态公网 IP 下使用，微信接口会报 `errcode 40164: invalid ip not in whitelist`。你可以：
- 使用已有轻量云主机 Nginx / 云函数固定出口 IP 反向代理 `https://api.weixin.qq.com`；
- 将代理地址填入 `.env`（或在控制台左下角点击设置）：
  ```env
  WECHAT_API_BASE=[https://your-fixed-ip-proxy.example.com](https://your-fixed-ip-proxy.example.com)
  ```

### 3. 在控制台录入账号并关闭 Dry-Run
1. 打开控制台左侧 **「🗂️ 公众号与热点池」** → 点击 **「+ 新增公众号」**。
2. 填写公众号名称、所属热点池（知乎/小红书/抖音/微博/头条百度新浪）、`AppID`、`AppSecret`、是否已认证（`is_verified`）、账号人设（`persona`）与偏好母题标签（如 `结婚, 母婴, 恋爱`）。
3. 点击控制台左下角将 **「Dry-Run 试跑模式」** 切换为 **「真实推送」**（或修改 `.env` 中 `DRY_RUN=false`）。
4. 回到 **「📡 热点雷达与母题」** 点击 **「生成原创并推草稿箱」**，即可在对应微信公众号后台的 **草稿箱** 中看到排好内联 CSS 样式的图文草稿！

---

## 五、周报 / 月报双模式数据接入说明

- **已认证公众号（自动同步）**：在账号设置中勾选 `微信已认证账号`，进入 **「📊 周/月矩阵复盘」** 点击 **「🔄 同步已认证号官方数据」**，后台自动调用微信 `datacube`（`getarticlesummary`、`getarticletotal`、`getuserread`、`getusersummary`）拉取阅读、互动与净增粉丝数据。
- **未认证个人公众号（Excel/CSV 拖拽导入）**：从微信公众平台后台「统计 -> 内容分析 / 用户分析」导出 `.xlsx` 或 `.csv` 报表，点击控制台 **「📥 导入公众号数据 (Excel/CSV)」** 拖入文件并指定账号，系统自动识别中英文表头、自动打母题标签并合并生成 **「母题标签 × 篇均阅读」爆款排行图** 与 **Gemini 复盘诊断建议**。

---

## 六、目录结构

```text
wechat-matrix-console/
├── app.py                  # FastAPI 主入口 + APScheduler 定时调度 + REST API
├── requirements.txt        # Python 3.10+ 依赖清单
├── .env / .env.example     # 环境变量配置
├── assets/
│   └── default_cover.jpg   # 自动生成的 900x383 默认微信封面图
├── data/
│   ├── console.db          # SQLite 数据库
│   └── previews/           # Dry-Run 生成的独立微信排版 HTML 预览文件
├── static/
│   └── index.html          # 单页主编工作台前端（4 大核心 Tab）
└── src/
    ├── config.py           # 配置与环境变量管理
    ├── cover_gen.py        # Pillow 900x383 默认封面生成器
    ├── db.py               # SQLite 建表、CRUD 与演示数据管理
    ├── fetcher.py          # 5 大平台热榜抓取与优雅降级
    ├── analyzer.py         # Gemini 母题标注、评论总结、三维权重与账号推荐
    ├── writer.py           # Gemini 去 AI 味原创写作引擎
    ├── formatter.py        # Markdown 转微信兼容内联 CSS HTML（4套主题）
    ├── wechat_draft.py     # 微信 token/封面缓存与草稿箱安全推送（严禁群发）
    └── analytics.py        # 官方 datacube 同步 + Excel/CSV 解析 + Gemini 复盘报告
```
