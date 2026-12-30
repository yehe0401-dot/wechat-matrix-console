/* 微信矩阵工作台 v3.0 主逻辑 */

const MORNING_CHANNELS = [
  '36氪·8点1氪',
  'IT之家·早间科技',
  '虎嗅·早间深度',
  '财联社·早间电报',
];

function isMorningChannel(ch) {
  return MORNING_CHANNELS.includes(ch);
}

const CHANNEL_STYLE = {
  '36氪·8点1氪': { color: '#2563eb', short: '36氪', pool: '知乎', morning: true },
  'IT之家·早间科技': { color: '#059669', short: 'IT', pool: '知乎', morning: true },
  '虎嗅·早间深度': { color: '#ea580c', short: '虎嗅', pool: '知乎', morning: true },
  '财联社·早间电报': { color: '#dc2626', short: '财联', pool: '知乎', morning: true },
  '知乎热榜': { color: '#0066ff', short: '知乎', pool: '知乎' },
  '微博文娱榜': { color: '#ec4899', short: '文娱', pool: '微博' },
  '微博热搜': { color: '#e6162d', short: '微博', pool: '微博' },
  '少数派深度': { color: '#d7191a', short: '少数', pool: '小红书' },
  '小红书·生活精选': { color: '#ff2442', short: '小红', pool: '小红书' },
  '小红书热榜': { color: '#ff2442', short: '小红', pool: '小红书' },
  '抖音热榜': { color: '#111827', short: '抖音', pool: '抖音' },
  'B站热门': { color: '#fb7299', short: 'B站', pool: '抖音' },
  '腾讯深读': { color: '#1677ff', short: '腾讯', pool: '头条百度新浪' },
  '澎湃热榜': { color: '#0f172a', short: '澎湃', pool: '头条百度新浪' },
  '澎湃新闻': { color: '#0f172a', short: '澎湃', pool: '头条百度新浪' },
  '百度热搜': { color: '#2932e1', short: '百度', pool: '头条百度新浪' },
  '今日头条': { color: '#ed4040', short: '头条', pool: '头条百度新浪' },
  '贴吧民间热议': { color: '#2563eb', short: '贴吧', pool: '小红书' },
  '贴吧热议': { color: '#2563eb', short: '贴吧', pool: '小红书' },
  '华尔街商业': { color: '#d97706', short: '华尔', pool: '知乎' },
  '商业财经': { color: '#d97706', short: '财经', pool: '知乎' },
  'IT之家科技': { color: '#059669', short: 'IT', pool: '知乎' },
  '科技数码': { color: '#059669', short: '科技', pool: '知乎' },
};

const CHANNEL_PROFILES = {
  '36氪·8点1氪': {
    short: '创投/科技/职场中产 · 每日8:00公开早报与深度商业',
    gender: '男约 62% / 女约 38%（互联网与商业从业者为主）',
    age: '25-42 岁创业者、投资人、大厂及职场骨干',
    city: '高度集中北上广深、杭州、南京、苏州等一二线城市',
    focus: '《8点1氪》晨间必读、AI/科技巨头动向、融资商业拆解与消费趋势',
    us_benchmark: '对标美区：TechCrunch + Morning Brew（每日晨间商业科技精选）',
  },
  'IT之家·早间科技': {
    short: '男85%+ · 18-38岁 · 科技数码/AI/汽车/芯片早报',
    gender: '男约 85-90%（硬核数码与科技从业者）',
    age: '18-38 岁高校学生、工程师与数码消费主力',
    city: '一二线与高校聚集城市活跃度最高',
    focus: '每日早间科技要闻、手机/PC/新能源车发布、AI与国标新政（已去广告）',
    us_benchmark: '对标美区：The Verge + Ars Technica（高密度科技与硬件产业新闻）',
  },
  '虎嗅·早间深度': {
    short: '男女6:4 · 26-45岁 · 商业深挖/产业复盘/消费观察',
    gender: '男约 60% / 女约 40%',
    age: '26-45 岁企业中高层、商业分析师与内容创作者',
    city: '一二线商业核心城市为主',
    focus: '虎嗅早报、24小时快讯、反常识商业深度拆解与行业周期洞察',
    us_benchmark: '对标美区：Stratechery + Business Insider（观点犀利的商业产业深读）',
  },
  '财联社·早间电报': {
    short: '男70%+ · 25-50岁 · 宏观政策/A股美股/盘前早报',
    gender: '男约 70-78%（金融投资与企业决策人群）',
    age: '25-50 岁投资者、高净值个人与行业研究者',
    city: '北上广深及长三角、珠三角经济中心',
    focus: '7×24小时电报快讯、盘前早报、政策央行表态与龙头公司重大公告',
    us_benchmark: '对标美区：Bloomberg Terminal / Reuters Markets（高频财经快讯）',
  },
  '百度热搜': {
    short: '男53%/女47% · 25-45岁 · 全线城市 · 搜索刚需',
    gender: '男约 53% / 女约 47%（相对均衡）',
    age: '25-45 岁社会中坚为主，全龄段覆盖',
    city: '一二线与三线以下分布均衡，全民入口',
    focus: '突发民生、职场经济、生活实用决策与谣言核查',
    us_benchmark: '对标美区：Google Trends（全民搜索趋势，偏刚需事件与即时资讯）',
  },
  '微博文娱榜': {
    short: '女70%+ · 艺人/剧集/综艺/熟面孔 · 强娱乐情绪共鸣',
    gender: '女约 70-75% / 男约 25-30%（泛娱乐高活跃女性用户）',
    age: '18-45 岁全跨度（年轻追星 + 成熟熟面孔影视综艺观众）',
    city: '一二线与江浙沪/珠三角渗透极高',
    focus: '明星动态、热播剧集、综艺名场面、老牌熟面孔回忆杀与情感口碑',
    us_benchmark: '对标美区：Pop Crave / People / Entertainment Weekly（实时文娱热点）',
  },
  '微博热搜': {
    short: '女60-65% · 30岁以下主力 · 娱乐/社会热点',
    gender: '女约 60-65% / 男约 35-40%',
    age: '30 岁以下年轻群体为主（Z 世代互动最活跃）',
    city: '一二线为核心，社会热点强辐射下沉市场',
    focus: '文娱八卦、情感争议、社会舆论情绪与饭圈话题',
    us_benchmark: '对标美区：X / Twitter（Pew 调研偏男约 2/3、重政治新闻；微博则偏女性与泛娱乐）',
  },
  '小红书·生活精选': {
    short: '女67-74% · 18-34岁83%+ · 一/新一线60%+ · 种草决策',
    gender: '女约 67-74% / 男约 26-33%（男性增长快）',
    age: '18-34 岁占 83%+（消费决策核心人群）',
    city: '一线及新一线城市超 60%，高消费力集中',
    focus: '生活百科、消费避坑、穿搭/旅游/育儿攻略与情绪价值',
    us_benchmark: '对标美区：Pinterest + Instagram（视觉种草与生活方式决策，强于真实经验分享）',
  },
  '小红书热榜': {
    short: '女67-74% · 18-34岁83%+ · 一/新一线60%+ · 种草决策',
    gender: '女约 67-74% / 男约 26-33%（男性增长快）',
    age: '18-34 岁占 83%+（消费决策核心人群）',
    city: '一线及新一线城市超 60%，高消费力集中',
    focus: '生活百科、消费避坑、穿搭/旅游/育儿攻略与情绪价值',
    us_benchmark: '对标美区：Pinterest + Instagram（视觉种草与生活方式决策，强于真实经验分享）',
  },
  '知乎热榜': {
    short: '男60-65% · 25-40岁中产 · 一二线沿海 · 深度思辨',
    gender: '男约 60-65% / 女约 35-40%',
    age: '30 岁以下为基底，30-40 岁职场专业中产为创作主力',
    city: '高度集中北京、上海、广东、江苏等一二线沿海城市',
    focus: 'AI/科技拆解、职场跃迁、教育反思与社会底层逻辑',
    us_benchmark: '对标美区：Reddit + Quora（高学历、强思辨、反感硬广、崇尚硬核长文经验）',
  },
  '今日头条': {
    short: '男约60% · 30-50+岁 · 二三四线/县城 · 时政民生',
    gender: '男约 60% / 女约 40%',
    age: '30-50+ 岁成熟中青年与中老年占比高',
    city: '二、三、四线及县城/下沉市场渗透极深',
    focus: '时政国际、财经民生、历史怀旧与家庭生活资讯',
    us_benchmark: '对标美区：Facebook News Feed / Apple News（成熟受众占比高，重民生与大众新闻）',
  },
  '抖音热榜': {
    short: '男女~50% · 25-40岁主力/51+超20% · 全线普惠',
    gender: '男女趋近 50% / 50%',
    age: '25-40 岁消费主力，同时 51 岁以上银发群体超 20%',
    city: '全线普惠（三线及以下下沉市场 MAU 超 5 亿）',
    focus: '泛娱乐爆梗、本地生活、实用技巧与边看边买消费',
    us_benchmark: '对标美区：TikTok（美区 TikTok 仍高度集中在 18-29 岁，抖音已全龄化并深度电商化）',
  },
  'B站热门': {
    short: '男约55%/女稳增 · 19-35岁超60% · 一二线青年',
    gender: '男约 55% / 女约 45%（女性占比稳步上升）',
    age: '19-35 岁年轻群体超 60-70%，30-40 岁破圈增长快',
    city: '一线、新一线与二线高学历年轻用户为核心',
    focus: '二次元、数码知识、深度解读、播客与青年亚文化',
    us_benchmark: '对标美区：YouTube（长视频知识与兴趣社区，高粘性年轻创作者生态）',
  },
  '腾讯深读': {
    short: '男约55%/女45% · 26-45岁 · 全民大盘 · 权威时政',
    gender: '男约 55% / 女约 45%',
    age: '26-45 岁为主，35+ 成熟群体比例稳步上升',
    city: '依托微信/QQ 生态覆盖全线城市',
    focus: '央媒权威快讯、社会民生、国际局势与辟谣科普',
    us_benchmark: '对标美区：Apple News / CNN / AP（主流新闻聚合与权威信源分发）',
  },
  '澎湃新闻': {
    short: '男女均衡 · 20-40岁高学历 · 公共议题/深度调查',
    gender: '男女较均衡（女性在深度人文中占比上升）',
    age: '20-40 岁高学历青年与城市中产',
    city: '一二线城市为主，上海及长三角认知度极高',
    focus: '严肃调查报道、公共政策、事实核查与城市治理',
    us_benchmark: '对标美区：The Atlantic / ProPublica / NPR（高质量深度调查与理性公共议题）',
  },
  '少数派深度': {
    short: '男75-85% · 18-35岁 · 极客/效率控/高付费力',
    gender: '男约 75-85%（显著男性主导）',
    age: '18-35 岁程序员、设计师与互联网从业者',
    city: '一线及新一线城市高收入年轻职场人',
    focus: '效率工具、消费电子、工作流折腾与生活方式美学',
    us_benchmark: '对标美区：Hacker News + Product Hunt（高阶效率控与科技早鸟玩家）',
  },
  '贴吧热议': {
    short: '男女趋衡 · 18-30岁+老网民 · 圈层/玩梗/维权',
    gender: '整体趋衡（游戏/数码偏男，追星/情感偏女）',
    age: '18-30 岁 Z 世代学生与 30-40 岁老网民并存',
    city: '全国分布广，强兴趣圈层聚合',
    focus: '民间直白吐槽、热梗解构、游戏攻略与真实避坑经历',
    us_benchmark: '对标美区：Reddit Subreddits（强圈层归属、草根直率表达与民间经验互助）',
  },
  '商业财经': {
    short: '男70-80%+ · 25-50岁高净值 · 投资决策刚需',
    gender: '男约 70-80%+（机构与投资者为主）',
    age: '25-50 岁高净值个人、金融从业者与企业高管',
    city: '高度集中北上广深等金融中心',
    focus: '宏观经济、美股 A 股、汇率大宗与财报商业转向',
    us_benchmark: '对标美区：Bloomberg / WSJ（高频理性、强决策导向的专业财经读者）',
  },
  '科技数码': {
    short: '男85-90%+ · 18-35岁 · 硬核数码/芯片AI玩家',
    gender: '男约 85-90%+（极高男性集中度）',
    age: '18-35 岁技术爱好者与数码发烧友',
    city: '一二线与高校集中城市活跃度最高',
    focus: '手机/PC 评测、操作系统、AI/芯片动态与评论区吐槽',
    us_benchmark: '对标美区：The Verge / Ars Technica（重参数对比、技术演进与极客社区互动）',
  },
};

function getChannelProfile(ch) {
  return CHANNEL_PROFILES[ch] || {
    short: '全网泛人群 · 实时热度驱动',
    gender: '男女相对均衡',
    age: '18-45 岁活跃网民',
    city: '全国跨城市分布',
    focus: '热点资讯与大众议题讨论',
    us_benchmark: '参考美区泛资讯平台（Google News / X / Reddit）',
  };
}

function normalizeChannel(sourceName) {
  const s = String(sourceName || '热榜').trim();
  if (s === '36氪·8点1氪' || s.startsWith('36氪')) return '36氪·8点1氪';
  if (s === 'IT之家·早间科技') return 'IT之家·早间科技';
  if (s === '虎嗅·早间深度' || s.startsWith('虎嗅')) return '虎嗅·早间深度';
  if (s === '财联社·早间电报' || s.startsWith('财联社')) return '财联社·早间电报';
  if (s.startsWith('腾讯·') || s === '腾讯深读') return '腾讯深读';
  if (s === 'IT之家科技' || s === '科技数码') return '科技数码';
  if (s === '华尔街商业' || s === '商业财经') return '商业财经';
  if (s === '贴吧民间热议' || s === '贴吧热议') return '贴吧热议';
  if (s === '澎湃热榜' || s === '澎湃新闻') return '澎湃新闻';
  return s;
}

function getSubOutlet(sourceName) {
  const s = String(sourceName || '').trim();
  return s.startsWith('腾讯·') ? s.slice(3) : '';
}

const BASKET_COLORS = {
  '社会民生': '#2563eb',
  '职场商业': '#7c3aed',
  '科技趋势': '#059669',
  '消费生活': '#ea580c',
  '婚恋关系': '#db2777',
  '家庭教育': '#d97706',
};

const IS_MOBILE_INIT = window.matchMedia && window.matchMedia('(max-width: 900px)').matches;

const STATE = {
  tab: 'stream',
  status: {},
  topics: [],
  allTopics: [],
  channelCounts: {},
  basketCounts: {},
  accounts: [],
  drafts: [],
  draftMeta: { today: '', dates: [], today_total: 0, history_total: 0, all_total: 0 },
  draftScope: 'all', // 'all' | 'today' | 'history'
  draftDate: '',
  activeChannel: '',
  activeBasket: '',
  viewMode: IS_MOBILE_INIT ? 'feed' : 'board', // 'morning' | 'feed' | 'board' | 'wide'
  basketCollapsed: true,
  morningCollapsed: false,
  search: '',
  selectedIds: new Set(),
  expandedIds: new Set(),
  benchmarkArticles: [],
};

const DEFAULT_THEMES = {
  film_archive: '【潮潮①】暗房影志 · 拍立得胶片画报（首屏嵌图+分镜）',
  rouge_cover: '【潮潮②】红黑封面 · VOGUE/GQ大片风（黑底宣言+上置图注）',
  city_pocket: '【潮潮③】都市口袋刊 · 圆角岛屿与双栏旁注（轻杂志分栏）',
  metro_edit: '【潮潮④】都市夜刊 · 极简纯文（兼地域次条定版）',
  coral_warm: '【研灵①】暖陶内刊 · 编辑部手记（左01右宋+阴影画框）',
  policy_digest: '【研灵②】决策简报 · 财新/经济学人风（红黑报头+政策双栏表）',
  signal_lab: '【研灵③】信号实验室 · 极客仪表盘风（深色图舱+荧光指标）',
  blueprint_log: '【研灵④】工程手记 · MIT蓝图终端风（索引条+暗色图注栏）',
  ocean_blue: '板岩深蓝（通用深度 / 职场）',
  ink_minimal: '极简雅墨（知乎 / 人物特稿）',
  forest_jade: '板岩松青（生活 / 民生）',
  parchment_warm: '羊皮暖琥珀（书评 / 叙事）',
  sage_calm: '鼠尾草轻刊（效率 / 生活）',
  lavender_soft: '薰衣草随笔（人文 / 心理）',
  slate_tech: '科技灰蓝（AI / 数码）',
  crimson_press: '财经晚报（商业 / 宏观）',
  warm_neutral: '暖灰手账（消费 / 种草）',
};

const CHAO_THEME_KEYS = ['film_archive', 'rouge_cover', 'city_pocket', 'metro_edit'];
const YANLING_THEME_KEYS = ['coral_warm', 'policy_digest', 'signal_lab', 'blueprint_log'];

function getThemeMap() {
  return (STATE.status && STATE.status.themes && Object.keys(STATE.status.themes).length)
    ? STATE.status.themes
    : DEFAULT_THEMES;
}

function getThemeOptionsHtml(selectedKey, includeRandom = false) {
  const map = getThemeMap();
  const cur = selectedKey || 'coral_warm';
  const randOpt = includeRandom
    ? `<option value="random" ${cur==='random'?'selected':''}>🎲 随机抽取该号专属 4 款框架（不与上篇重复）</option>`
    : '';
  const renderOpt = (k) => map[k] ? `<option value="${esc(k)}" ${cur===k?'selected':''}>${esc(map[k])}</option>` : '';
  const chaoOpts = CHAO_THEME_KEYS.map(renderOpt).join('');
  const ylOpts = YANLING_THEME_KEYS.map(renderOpt).join('');
  const used = new Set([...CHAO_THEME_KEYS, ...YANLING_THEME_KEYS]);
  const otherOpts = Object.keys(map).filter(k => !used.has(k)).map(renderOpt).join('');
  return [
    randOpt,
    chaoOpts ? `<optgroup label="潮潮星球 · 娱乐头条 4 套独立架构">${chaoOpts}</optgroup>` : '',
    ylOpts ? `<optgroup label="研灵同学 · 深度头条 4 套独立架构">${ylOpts}</optgroup>` : '',
    otherOpts ? `<optgroup label="其他通用版式">${otherOpts}</optgroup>` : '',
  ].join('');
}

async function ensureBenchmarkArticlesLoaded(force = false) {
  if (!force && STATE.benchmarkArticles && STATE.benchmarkArticles.length) return STATE.benchmarkArticles;
  try {
    let items = [];
    if (window.STATIC_SNAPSHOT_MODE) {
      const data = await api('/api/benchmark/skeletons');
      items = data.items || [];
    } else {
      const data = await api('/api/benchmark/skeletons');
      items = data.items || [];
    }
    STATE.benchmarkArticles = items;
    const badge = document.getElementById('badgeSkeletons');
    if (badge) badge.textContent = items.length;
  } catch (_) {
    STATE.benchmarkArticles = [];
  }
  return STATE.benchmarkArticles;
}

const TAB_TITLES = {
  stream: '信息流',
  drafts: '草稿与历史',
  analytics: '本号复盘',
  benchmark: '对标复盘',
  accounts: '旗下公众号',
  apimonitor: 'API 监控',
  skeletons: '写作指令库',
};

function syncMobileHeader() {
  const titleEl = document.getElementById('mCenterTitle');
  const feedLbl = document.getElementById('mFeedLabel');
  if (titleEl) {
    titleEl.textContent = (STATE.tab === 'stream' && STATE.activeChannel)
      ? STATE.activeChannel
      : (TAB_TITLES[STATE.tab] || '微信矩阵');
  }
  if (feedLbl) {
    feedLbl.textContent = STATE.activeChannel || '实时贴图';
  }
  document.body.classList.toggle('m-feed-clean', STATE.tab === 'stream' && STATE.viewMode === 'feed');
}

function onMobileBack() {
  if (STATE.tab === 'stream') {
    if (STATE.activeChannel || STATE.activeBasket || STATE.search) {
      STATE.activeChannel = '';
      STATE.activeBasket = '';
      STATE.search = '';
      const s1 = document.getElementById('searchInput');
      const s2 = document.getElementById('mSearchInput');
      if (s1) s1.value = '';
      if (s2) s2.value = '';
      document.getElementById('mSearchDrawer')?.classList.remove('open');
      renderSidebar();
      renderStream();
      syncMobileHeader();
      return;
    }
  }
  switchTab('stream');
}

function toggleMobileSearch() {
  const drawer = document.getElementById('mSearchDrawer');
  if (!drawer) return;
  const open = drawer.classList.toggle('open');
  if (open) {
    setTimeout(() => document.getElementById('mSearchInput')?.focus(), 50);
  }
}

function onMobileSearchInput(val) {
  const desk = document.getElementById('searchInput');
  if (desk) desk.value = val;
  if (STATE.tab !== 'stream') switchTab('stream');
  onSearchInput(val);
}

function clearMobileSearch() {
  const s1 = document.getElementById('searchInput');
  const s2 = document.getElementById('mSearchInput');
  if (s1) s1.value = '';
  if (s2) s2.value = '';
  document.getElementById('mSearchDrawer')?.classList.remove('open');
  STATE.search = '';
  renderStream();
  syncMobileHeader();
}

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, c => ({ '&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;' }[c]));
}
function escAttr(s) {
  return String(s ?? '').replace(/[\\'"]/g, c => '\\' + c);
}

function showToast(msg) {
  const el = document.getElementById('toast');
  if (!el) return;
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => el.classList.remove('show'), 2800);
}

async function api(url, opts = {}) {
  if (window.STATIC_SNAPSHOT_MODE) {
    const method = String(opts.method || 'GET').toUpperCase();
    if (method !== 'GET') {
      throw new Error('当前为 GitHub Pages 外网预览版（只读快照）；实时刷新/派号创作需在电脑端后端执行');
    }
    const u = new URL(url, window.location.origin);
    const p = u.pathname;
    const map = {
      '/api/system/status': './data/status.json',
      '/api/topics': './data/topics.json',
      '/api/accounts': './data/accounts.json',
      '/api/drafts': './data/drafts.json',
      '/api/analytics/dashboard': './data/analytics.json',
      '/api/benchmark/dashboard': './data/benchmark.json',
      '/api/benchmark/skeletons': './data/skeletons.json',
      '/api/wechat-api/monitor': './data/monitor.json',
    };
    const staticFile = map[p];
    if (!staticFile) throw new Error('外网静态快照暂不支持该接口：' + p);
    const res = await fetch(staticFile);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    // Apply lightweight client-side filters for drafts & benchmark in snapshot mode
    if (p === '/api/drafts' && Array.isArray(data.items)) {
      let items = data.items;
      const acct = u.searchParams.get('account_id');
      const st = u.searchParams.get('status');
      const dStr = u.searchParams.get('date_str');
      const scope = u.searchParams.get('scope');
      const today = data.today || '';
      if (acct) items = items.filter(x => String(x.account_id) === String(acct));
      if (st && st !== 'all') items = items.filter(x => x.status === st);
      if (dStr) items = items.filter(x => String(x.created_at || '').startsWith(dStr));
      else if (scope === 'today' && today) items = items.filter(x => String(x.created_at || '').startsWith(today));
      else if (scope === 'history' && today) items = items.filter(x => String(x.created_at || '').slice(0, 10) < today);
      return { ...data, items, total: items.length };
    }
    if (p === '/api/benchmark/dashboard' && Array.isArray(data.articles)) {
      const an = u.searchParams.get('account_name');
      if (an) {
        return { ...data, articles: data.articles.filter(x => x.bm_account_name === an) };
      }
    }
    return data;
  }
  const res = await fetch(url, opts);
  let data = null;
  try { data = await res.json(); } catch (_) {}
  if (!res.ok) throw new Error((data && (data.detail || data.message)) || `HTTP ${res.status}`);
  return data;
}

function safeJson(val, fallback) {
  if (val == null) return fallback;
  if (typeof val === 'object') return val;
  try { return JSON.parse(val); } catch (_) { return fallback; }
}

function getChannelMeta(name) {
  if (CHANNEL_STYLE[name]) return CHANNEL_STYLE[name];
  for (const [k, v] of Object.entries(CHANNEL_STYLE)) {
    if (name && (name.includes(k.slice(0,2)) || k.includes(name.slice(0,2)))) return v;
  }
  return { color: '#475569', short: (name || '热榜').slice(0,2) };
}

function switchTab(tab) {
  STATE.tab = tab;
  document.querySelectorAll('#topNav .topnav-btn').forEach(b => b.classList.toggle('active', b.dataset.tab === tab));
  ['stream', 'drafts', 'analytics', 'benchmark', 'accounts', 'apimonitor', 'skeletons'].forEach(t => {
    document.getElementById(`tab-${t}`)?.classList.toggle('hidden', t !== tab);
  });
  document.getElementById('leftSidebar')?.classList.toggle('hidden', tab !== 'stream');
  document.getElementById('topSearchWrap')?.classList.toggle('hidden', tab !== 'stream');
  syncMobileHeader();
  window.scrollTo({ top: 0, behavior: 'instant' });

  if (tab === 'drafts') loadDrafts();
  if (tab === 'analytics') loadAnalytics();
  if (tab === 'benchmark') loadBenchmark();
  if (tab === 'accounts') loadAccounts().then(renderAccounts);
  if (tab === 'apimonitor') loadApiMonitor();
  if (tab === 'skeletons') loadSkeletons();
}

function setViewMode(mode) {
  STATE.viewMode = mode;
  if (mode === 'morning' && STATE.activeChannel && !isMorningChannel(STATE.activeChannel)) {
    STATE.activeChannel = '';
  }
  document.querySelectorAll('#viewModeToggle .seg-btn').forEach(b => b.classList.toggle('active', b.dataset.mode === mode));
  document.querySelectorAll('#mModeTabs .m-tab-link').forEach(b => b.classList.toggle('active', b.dataset.mode === mode));
  syncMobileHeader();
  renderSidebar();
  renderStream();
}

function selectChannel(ch) {
  STATE.activeChannel = ch;
  const isMob = window.matchMedia && window.matchMedia('(max-width: 900px)').matches;
  if (ch && !isMob) {
    STATE.viewMode = 'wide';
  } else if (!ch && !isMob && STATE.viewMode !== 'feed' && STATE.viewMode !== 'morning') {
    STATE.viewMode = 'board';
  }
  document.querySelectorAll('#viewModeToggle .seg-btn').forEach(b => b.classList.toggle('active', b.dataset.mode === STATE.viewMode));
  document.querySelectorAll('#mModeTabs .m-tab-link').forEach(b => b.classList.toggle('active', b.dataset.mode === STATE.viewMode));
  syncMobileHeader();
  renderSidebar();
  renderStream();
}

function toggleBasketFold() {
  STATE.basketCollapsed = !STATE.basketCollapsed;
  renderSidebar();
}

function toggleMorningFold() {
  STATE.morningCollapsed = !STATE.morningCollapsed;
  try { localStorage.setItem('wmc_morning_collapsed', STATE.morningCollapsed ? '1' : '0'); } catch (_) {}
  renderStream();
}

function selectMorningTopForCompose() {
  const picked = [];
  MORNING_CHANNELS.forEach(ch => {
    const list = STATE.allTopics
      .filter(t => normalizeChannel(t.source_name) === ch)
      .sort(compareTopicRank);
    if (list.length) {
      picked.push(list[0].id);
      STATE.selectedIds.add(list[0].id);
    }
  });
  if (!picked.length) {
    showToast('暂未抓到早间资讯，请先点“刷新全网实时热榜”');
    return;
  }
  updateTray();
  openDispatchModal(picked);
}

function selectBasket(b) {
  STATE.activeBasket = STATE.activeBasket === b ? '' : b;
  renderSidebar();
  renderStream();
}

let _searchTimer = null;
function onSearchInput(val) {
  clearTimeout(_searchTimer);
  _searchTimer = setTimeout(() => {
    STATE.search = val.trim();
    renderStream();
  }, 160);
}

function toggleSidebar() {
  const collapsed = document.body.classList.toggle('sidebar-collapsed');
  try { localStorage.setItem('wmc_sidebar_collapsed', collapsed ? '1' : '0'); } catch (_) {}
}

function restoreSidebarState() {
  try {
    if (localStorage.getItem('wmc_sidebar_collapsed') === '1') {
      document.body.classList.add('sidebar-collapsed');
    }
    if (localStorage.getItem('wmc_morning_collapsed') === '1') {
      STATE.morningCollapsed = true;
    }
  } catch (_) {}
}

function formatCountdown(targetStr) {
  if (!targetStr) return '';
  const target = new Date(targetStr.replace(' ', 'T'));
  const diffSec = Math.floor((target - new Date()) / 1000);
  if (isNaN(diffSec) || diffSec <= 0) return '即将执行';
  const h = Math.floor(diffSec / 3600);
  const m = Math.floor((diffSec % 3600) / 60);
  return h > 0 ? `${h}小时${m}分钟后` : `${m}分钟后`;
}

function renderAutoRefreshPill() {
  const dot = document.getElementById('autoRefreshDot');
  const txt = document.getElementById('autoRefreshText');
  if (!dot || !txt) return;
  const st = STATE.status || {};
  const rep = st.last_fetch_report || {};
  const chBadge = rep.total_channels
    ? (rep.complete ? ` · ${rep.ok_channels}/${rep.total_channels}渠道全` : ` · ⚠仅${rep.ok_channels}/${rep.total_channels}渠道`)
    : '';
  const last = st.last_fetch_at ? ` · 上次 ${st.last_fetch_at.slice(11, 16)}${chBadge}` : '';
  if (st.scheduler_enabled) {
    dot.classList.add('on');
    const next = st.next_auto_fetch_at || '';
    if (next) {
      const cd = formatCountdown(next);
      txt.textContent = `预计自动更新：${next.slice(5, 16)}（${cd}）${last}`;
    } else {
      txt.textContent = `自动更新已开启（点数 ${st.fetch_cron_hours || '0..22'} 时 + 出稿前15分）${last}`;
    }
  } else {
    dot.classList.remove('on');
    txt.textContent = `预计自动更新：未开启（点此开启）${last}`;
  }
}

function openChannelProfileModal(ch) {
  const p = getChannelProfile(ch);
  const meta = getChannelMeta(ch);
  openModal(`用户属性画像：${ch}`, `
    <div style="display:flex;flex-direction:column;gap:11px;font-size:13px;line-height:1.6">
      <div style="display:flex;align-items:center;gap:10px;padding:10px 12px;border-radius:12px;background:var(--surface-soft);border:1px solid var(--line)">
        <div class="ch-badge" style="background:${meta.color}">${esc(meta.short.slice(0,2))}</div>
        <div>
          <div style="font-weight:700;font-size:14px">${esc(ch)}</div>
          <div style="font-size:12px;color:var(--text-3)">参考公开行业报告：QuestMobile / 官方年度通案 / Pew Research（仅作选题人群倾向参考）</div>
        </div>
      </div>
      <div class="grid-2" style="gap:10px">
        <div class="panel" style="margin:0;padding:11px 13px"><div class="metric-label">性别分布</div><div style="font-weight:600;margin-top:4px">${esc(p.gender)}</div></div>
        <div class="panel" style="margin:0;padding:11px 13px"><div class="metric-label">核心年龄层</div><div style="font-weight:600;margin-top:4px">${esc(p.age)}</div></div>
        <div class="panel" style="margin:0;padding:11px 13px"><div class="metric-label">城市能级 / 地域</div><div style="font-weight:600;margin-top:4px">${esc(p.city)}</div></div>
        <div class="panel" style="margin:0;padding:11px 13px"><div class="metric-label">内容偏好</div><div style="font-weight:600;margin-top:4px">${esc(p.focus)}</div></div>
      </div>
      <div class="panel" style="margin:0;padding:11px 13px;background:#f5f3ff;border-color:rgba(124,58,237,.18)">
        <div style="font-size:11.5px;font-weight:700;color:var(--purple);margin-bottom:3px">中美社媒用户属性对照</div>
        <div style="color:var(--text)">${esc(p.us_benchmark)}</div>
      </div>
      <div style="font-size:11.5px;color:var(--text-3)">提示：如果想让某个公众号按自己真实的后台粉丝画像（比如“女多、江浙沪多”）生成文章，请去顶部「旗下公众号 → 设置」单独配置人群倾向与地域规则。</div>
    </div>
  `, `<button class="btn btn-primary" onclick="closeModal()">关闭</button>`);
}

async function loadStatus() {
  try {
    STATE.status = await api('/api/system/status');
    const dry = !!STATE.status.dry_run;
    document.getElementById('dryRunLabel').textContent = dry ? '安全演练模式' : '实盘草稿箱模式';
    const eng = STATE.status.writer_engine || 'agy';
    const engLabel = eng === 'agy'
      ? (STATE.status.agy_installed ? 'agy 订阅写作' : 'agy 未安装')
      : (eng === 'gemini' ? (STATE.status.gemini_configured ? 'Gemini API' : '未配 Key') : '本地模板');
    document.getElementById('dryRunHint').textContent = `${engLabel} · ${dry ? '不群发/本地预览' : '直写草稿箱'}`;
    document.getElementById('dryRunDot')?.classList.toggle('live', !dry);
    renderAutoRefreshPill();
  } catch (_) {}
}

async function loadAccounts() {
  try {
    const data = await api('/api/accounts');
    STATE.accounts = data.items || data.accounts || (Array.isArray(data) ? data : []);
    document.getElementById('badgeAccounts').textContent = STATE.accounts.length;
    const sel = document.getElementById('analyticsAccount');
    if (sel) {
      const cur = sel.value;
      sel.innerHTML = `<option value="">全部旗下公众号</option>` + STATE.accounts.map(a => `<option value="${a.id}">${esc(a.name)}</option>`).join('');
      sel.value = cur;
    }
    const msel = document.getElementById('apiMonAccountFilter');
    if (msel) {
      const cur2 = msel.value;
      msel.innerHTML = `<option value="">全部公众号日志</option>` + STATE.accounts.map(a => `<option value="${a.id}">${esc(a.name)}</option>`).join('');
      msel.value = cur2;
    }
    const dsel = document.getElementById('draftAccountFilter');
    if (dsel) {
      const cur3 = dsel.value;
      dsel.innerHTML = `<option value="">全部公众号</option>` + STATE.accounts.map(a => `<option value="${a.id}">${esc(a.name)}</option>`).join('');
      dsel.value = cur3;
    }
  } catch (_) { STATE.accounts = []; }
}

async function loadTopics() {
  try {
    const data = await api('/api/topics?limit=350');
    const items = data.items || data.topics || [];
    STATE.allTopics = items;
    const chCounts = {};
    const bCounts = {};
    items.forEach(x => {
      const ch = normalizeChannel(x.source_name);
      chCounts[ch] = (chCounts[ch] || 0) + 1;
      const b = x.category_basket || '社会民生';
      bCounts[b] = (bCounts[b] || 0) + 1;
    });
    STATE.channelCounts = chCounts;
    STATE.basketCounts = bCounts;
    document.getElementById('badgeTopics').textContent = items.length;
    document.getElementById('brandSub').textContent = `${Object.keys(chCounts).length} 渠道实时聚合 · 仅存草稿`;
    renderSidebar();
    renderStream();
  } catch (e) {
    document.getElementById('streamContainer').innerHTML = `<div class="panel empty-state">加载实时信息流失败：${esc(e.message)}</div>`;
  }
}

function setDraftScope(scope) {
  STATE.draftScope = scope;
  STATE.draftDate = '';
  const picker = document.getElementById('draftDatePicker');
  if (picker) picker.value = '';
  const clr = document.getElementById('draftClearDateBtn');
  if (clr) clr.style.display = 'none';
  document.querySelectorAll('#draftScopeToggle .seg-btn').forEach(b => b.classList.toggle('active', b.dataset.scope === scope));
  loadDrafts();
}

function onDraftDateChange(dateStr) {
  STATE.draftDate = (dateStr || '').trim();
  const picker = document.getElementById('draftDatePicker');
  if (picker && picker.value !== STATE.draftDate) picker.value = STATE.draftDate;
  const clr = document.getElementById('draftClearDateBtn');
  if (clr) clr.style.display = STATE.draftDate ? 'inline-flex' : 'none';
  if (STATE.draftDate) {
    document.querySelectorAll('#draftScopeToggle .seg-btn').forEach(b => b.classList.remove('active'));
  } else {
    document.querySelectorAll('#draftScopeToggle .seg-btn').forEach(b => b.classList.toggle('active', b.dataset.scope === STATE.draftScope));
  }
  loadDrafts();
}

function formatDraftDateLabel(dateStr, todayStr) {
  if (!dateStr) return '未知日期';
  if (dateStr === todayStr) return `今天 (${dateStr.slice(5)})`;
  if (todayStr) {
    const t = new Date(todayStr + 'T00:00:00');
    const d = new Date(dateStr + 'T00:00:00');
    const diff = Math.round((t - d) / 86400000);
    if (diff === 1) return `昨天 (${dateStr.slice(5)})`;
    if (diff === 2) return `前天 (${dateStr.slice(5)})`;
  }
  return dateStr;
}

async function loadDrafts() {
  const box = document.getElementById('draftsContainer');
  if (box && STATE.tab === 'drafts') box.innerHTML = '<div class="empty-state">正在加载草稿与历史内容…</div>';
  try {
    const acct = document.getElementById('draftAccountFilter')?.value || '';
    const status = document.getElementById('draftStatusFilter')?.value || 'all';
    const qs = new URLSearchParams();
    if (acct) qs.set('account_id', acct);
    if (status && status !== 'all') qs.set('status', status);
    if (STATE.draftDate) qs.set('date_str', STATE.draftDate);
    else qs.set('scope', STATE.draftScope || 'all');

    const data = await api(`/api/drafts?${qs.toString()}`);
    STATE.drafts = data.items || data.drafts || [];
    STATE.draftMeta = {
      today: data.today || '',
      tomorrow: data.tomorrow || '',
      dates: data.dates || [],
      tomorrow_total: data.tomorrow_total ?? 0,
      today_total: data.today_total ?? STATE.drafts.length,
      history_total: data.history_total ?? 0,
      all_total: data.all_total ?? STATE.drafts.length,
    };
    document.getElementById('badgeDrafts').textContent = STATE.draftMeta.all_total;
    const cAll = document.getElementById('draftCntAll');
    const cTmr = document.getElementById('draftCntTomorrow');
    const cToday = document.getElementById('draftCntToday');
    const cHist = document.getElementById('draftCntHistory');
    if (cAll) cAll.textContent = STATE.draftMeta.all_total;
    if (cTmr) cTmr.textContent = STATE.draftMeta.tomorrow_total;
    if (cToday) cToday.textContent = STATE.draftMeta.today_total;
    if (cHist) cHist.textContent = STATE.draftMeta.history_total;
    renderDraftDateChips();
    loadScheduleOverview();
    if (STATE.tab === 'drafts') renderDrafts();
  } catch (e) {
    if (box) box.innerHTML = `<div class="panel empty-state">加载草稿失败：${esc(e.message)}</div>`;
  }
}

STATE.scheduleDayTab = STATE.scheduleDayTab || 'tomorrow';
STATE.scheduleOverview = null;

function setScheduleDayTab(tab) {
  STATE.scheduleDayTab = tab === 'today' ? 'today' : 'tomorrow';
  renderScheduleOverview();
}

async function loadScheduleOverview() {
  const box = document.getElementById('scheduleOverviewBox');
  if (!box || window.STATIC_SNAPSHOT_MODE) return;
  try {
    STATE.scheduleOverview = await api('/api/schedule/overview');
    renderScheduleOverview();
  } catch (_) {}
}

function renderScheduleOverview() {
  const box = document.getElementById('scheduleOverviewBox');
  const ov = STATE.scheduleOverview;
  if (!box || !ov) return;
  const fh = ov.fetch_health || {};
  const rep = fh.report || {};
  const ps = ov.publish_safety || {};
  const activeTab = STATE.scheduleDayTab || 'tomorrow';
  const slots = activeTab === 'today' ? (ov.today_slots || []) : (ov.tomorrow_slots || []);
  const crawlTag = rep.total_channels
    ? (rep.complete
        ? `<span class="tag tag-green">采集完整 ${rep.ok_channels}/${rep.total_channels} 渠道</span>`
        : `<span class="tag tag-red" title="${esc((rep.failed_channels || []).join('、'))}">⚠ 漏采 ${(rep.failed_channels || []).length} 渠道</span>`)
    : `<span class="tag">上次采集 ${esc((fh.last_fetch_at || '未知').slice(5, 16))}</span>`;
  const boundText = (ps.accounts || []).map(a => `${a.name}:${a.wechat_bound ? '已绑AppID' : '未绑AppID'}`).join(' · ');

  box.innerHTML = `
  <div class="panel" style="padding:14px 16px;margin-bottom:14px;border-left:3px solid var(--accent)">
    <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:10px">
      <div>
        <div style="font-size:14.5px;font-weight:700;color:var(--text);display:flex;align-items:center;gap:8px;flex-wrap:wrap">
          <span>定时采集与今/明日推文排期</span>
          ${crawlTag}
          <span class="tag ${ps.dry_run ? 'tag-orange' : 'tag-blue'}">${ps.dry_run ? '安全演练模式 · 仅工作台草稿' : '微信草稿箱模式 · 严禁自动群发'}</span>
        </div>
        <div style="font-size:12px;color:var(--text-3);margin-top:4px">
          北京时间 ${esc(ov.beijing_now || '')} · 下次自动采集 ${esc((fh.next_auto_fetch_at || '').slice(5, 16))}（每2h + 出稿前15分：${esc(fh.pre_slot_crawl_times_bj || '')}）${boundText ? ` · ${esc(boundText)}` : ''}
        </div>
      </div>
      <div class="form-row" style="gap:6px">
        <div class="segmented">
          <button class="seg-btn ${activeTab === 'today' ? 'active' : ''}" onclick="setScheduleDayTab('today')">今日4档 (${esc((ov.today || '').slice(5))})</button>
          <button class="seg-btn ${activeTab === 'tomorrow' ? 'active' : ''}" onclick="setScheduleDayTab('tomorrow')">明日排期 (${esc((ov.tomorrow || '').slice(5))})</button>
        </div>
        <button class="btn btn-xs btn-soft" onclick="syncAllChannels().then(loadScheduleOverview)">立即补采全渠道</button>
      </div>
    </div>
    <div style="font-size:12px;color:var(--text-2);background:var(--surface-soft);padding:8px 11px;border-radius:8px;border:1px solid var(--line);margin-bottom:10px">
      ${esc(ov.fixed_daily_policy || '')}
    </div>
    <div class="grid-2" style="gap:10px">
      ${slots.map(s => {
        const badgeCls = s.state === 'ready' ? 'tag-green' : (s.state === 'missing' || s.state === 'partial' ? 'tag-red' : 'tag-purple');
        return `
        <div style="border:1px solid var(--line);border-radius:10px;padding:10px 12px;background:var(--surface)">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;margin-bottom:7px;flex-wrap:wrap">
            <div style="font-weight:700;font-size:13px;color:var(--text)">第 ${s.group} 组 · ${esc(s.name)}（${esc(s.crawl_time)} 补采 → ${esc(s.prod_time)} 出稿）</div>
            <span class="tag ${badgeCls}">${esc(s.state_label)}</span>
          </div>
          <div style="display:flex;flex-direction:column;gap:5px;font-size:12px">
            ${(s.items || []).map(it => {
              if (it.draft) {
                return `<div style="display:flex;justify-content:space-between;align-items:center;gap:6px;padding:4px 7px;border-radius:6px;background:var(--surface-soft)">
                  <span style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">
                    <b>${esc(it.account_name)}·${esc(it.role_label)}</b>（建议 ${esc(it.suggested_publish_time)}）：${esc(it.draft.title)}
                  </span>
                  <a class="btn btn-xs btn-soft" style="flex-shrink:0" href="${esc(it.draft.preview_url)}" target="_blank">预览 #${it.draft.id}</a>
                </div>`;
              }
              return `<div style="display:flex;justify-content:space-between;align-items:center;gap:6px;padding:4px 7px;border-radius:6px;background:var(--surface-soft);color:var(--text-3)">
                <span><b>${esc(it.account_name)}·${esc(it.role_label)}</b>（建议发送 ${esc(it.suggested_publish_time)}）</span>
                <span>${activeTab === 'tomorrow' ? `待今日 14:00 预写 / 明日 ${esc(s.prod_time)} 补缺` : `待 ${esc(s.prod_time)} 触发`}</span>
              </div>`;
            }).join('')}
          </div>
        </div>`;
      }).join('')}
    </div>
  </div>`;
}

function renderDraftDateChips() {
  const wrap = document.getElementById('draftDateChips');
  if (!wrap) return;
  const dates = STATE.draftMeta.dates || [];
  if (!dates.length) {
    wrap.innerHTML = '<span style="font-size:12px;color:var(--text-3)">暂无按日期存档的草稿记录</span>';
    return;
  }
  const todayStr = STATE.draftMeta.today || '';
  wrap.innerHTML = `<span style="font-size:11.5px;color:var(--text-3);margin-right:2px">快速点选：</span>` + dates.map(d => {
    const active = STATE.draftDate === d.date;
    return `<button class="date-chip ${active ? 'active' : ''}" onclick="onDraftDateChange('${escAttr(active ? '' : d.date)}')">
      <span>${esc(formatDraftDateLabel(d.date, todayStr))}</span>
      <span class="chip-cnt">${d.total}篇${d.pending ? ` · ${d.pending}未用` : ''}</span>
    </button>`;
  }).join('');
}

function getFilteredTopics() {
  return STATE.allTopics.filter(t => {
    if (STATE.activeChannel && normalizeChannel(t.source_name) !== STATE.activeChannel) return false;
    if (STATE.activeBasket && (t.category_basket || '') !== STATE.activeBasket) return false;
    if (STATE.search) {
      const q = STATE.search.toLowerCase();
      const hay = `${t.title || ''} ${t.fact_summary || ''} ${t.category_basket || ''} ${t.source_name || ''} ${JSON.stringify(t.themes || [])}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

function renderSidebar() {
  const chList = document.getElementById('channelSideList');
  const bList = document.getElementById('basketSideList');
  const total = STATE.allTopics.length;
  const morningTotal = MORNING_CHANNELS.reduce((acc, ch) => acc + (STATE.channelCounts[ch] || 0), 0);
  const realtimeTotal = Math.max(0, total - morningTotal);

  // Left sidebar: Morning Briefing board controls (old 12-channel vertical list removed per user request)
  chList.innerHTML = `
    <button class="side-item ${!STATE.activeChannel && STATE.viewMode === 'morning' ? 'active' : ''}" onclick="STATE.activeChannel='';setViewMode('morning')">
      <span class="side-dot" style="background:#d97706"></span>
      <span class="side-label">全部早间资讯</span>
      <span class="side-count">${morningTotal}</span>
    </button>
    ${MORNING_CHANNELS.map(name => {
      const m = getChannelMeta(name);
      return `
        <button class="side-item ${STATE.activeChannel === name ? 'active' : ''}" onclick="selectChannel('${escAttr(name)}')">
          <span class="side-dot" style="background:${m.color}"></span>
          <span class="side-label">${esc(name)}</span>
          <span class="side-count">${STATE.channelCounts[name] || 0}</span>
        </button>`;
    }).join('')}
    <div style="height:6px"></div>
    <button class="side-item ${!STATE.activeChannel && STATE.viewMode !== 'morning' ? 'active' : ''}" onclick="STATE.activeChannel='';setViewMode('board')">
      <span class="side-dot" style="background:var(--green)"></span>
      <span class="side-label">全部实时热榜</span>
      <span class="side-count">${realtimeTotal}</span>
    </button>
  `;

  // Topic Basket Cross-Filter: retained and collapsed by default
  const baskets = ['社会民生', '科技趋势', '消费生活', '职场商业', '家庭教育', '婚恋关系'];
  const foldArrow = document.getElementById('basketFoldArrow');
  const foldTag = document.getElementById('basketFoldTag');
  if (foldArrow) foldArrow.textContent = STATE.basketCollapsed ? '▸' : '▾';
  if (foldTag) {
    if (STATE.activeBasket) {
      foldTag.textContent = STATE.activeBasket;
      foldTag.classList.add('active');
    } else {
      foldTag.textContent = STATE.basketCollapsed ? '已折叠' : `${baskets.length}类`;
      foldTag.classList.remove('active');
    }
  }
  if (bList) {
    bList.classList.toggle('collapsed', STATE.basketCollapsed);
    bList.innerHTML = baskets.map(b => `
      <button class="side-item ${STATE.activeBasket === b ? 'active' : ''}" onclick="selectBasket('${escAttr(b)}')">
        <span class="side-dot" style="background:${BASKET_COLORS[b] || '#64748b'}"></span>
        <span class="side-label">${esc(b)}</span>
        <span class="side-count">${STATE.basketCounts[b] || 0}</span>
      </button>
    `).join('');
  }

  // Mobile horizontal swipeable channel & basket pill bars (Morning 4 first, then realtime)
  const realtimeNames = Object.keys(STATE.channelCounts)
    .filter(c => !isMorningChannel(c))
    .sort((a, b) => (STATE.channelCounts[b] || 0) - (STATE.channelCounts[a] || 0));
  const mChBar = document.getElementById('mobileChannelBar');
  if (mChBar) {
    mChBar.innerHTML = `
      <button type="button" class="m-chip ${!STATE.activeChannel && STATE.viewMode === 'morning' ? 'active' : ''}" onclick="STATE.activeChannel='';setViewMode('morning')">早间 ${morningTotal}</button>
      <button type="button" class="m-chip ${!STATE.activeChannel && STATE.viewMode !== 'morning' ? 'active' : ''}" onclick="selectChannel('')">全部 ${total}</button>
      ${[...MORNING_CHANNELS, ...realtimeNames].map(name => {
        const m = getChannelMeta(name);
        const shortLbl = name.length > 5 ? m.short : name;
        return `<button type="button" class="m-chip ${STATE.activeChannel === name ? 'active' : ''}" onclick="selectChannel('${escAttr(name)}')">
          <span class="m-chip-dot" style="background:${m.color}"></span>${esc(shortLbl)}
        </button>`;
      }).join('')}
    `;
  }
  const mBBar = document.getElementById('mobileBasketBar');
  if (mBBar) {
    mBBar.innerHTML = `
      <button type="button" class="m-chip ${!STATE.activeBasket ? 'active' : ''}" onclick="if(STATE.activeBasket) selectBasket(STATE.activeBasket)">全部母题</button>
      ${baskets.map(b => `<button type="button" class="m-chip ${STATE.activeBasket === b ? 'active' : ''}" onclick="selectBasket('${escAttr(b)}')">${esc(b)} ${STATE.basketCounts[b] || 0}</button>`).join('')}
    `;
  }
}

function renderStream() {
  const filteredAll = getFilteredTopics();
  const filtered = (STATE.viewMode === 'morning' && !STATE.activeChannel)
    ? filteredAll.filter(x => isMorningChannel(normalizeChannel(x.source_name)))
    : filteredAll;
  const heading = document.getElementById('streamHeading');
  const sub = document.getElementById('streamSub');
  const strip = document.getElementById('streamSummaryStrip');
  const container = document.getElementById('streamContainer');

  const chCount = Object.keys(STATE.channelCounts).length;
  const morningCount = filteredAll.filter(x => isMorningChannel(normalizeChannel(x.source_name))).length;
  const imgCount = filtered.filter(x => x.cover_image).length;
  const highScore = filtered.filter(x => Number(x.weight_score || 0) >= 85).length;

  if (STATE.activeChannel) {
    heading.textContent = STATE.activeChannel;
  } else if (STATE.viewMode === 'morning') {
    heading.textContent = '早间资讯爬取看板（每日 8:00）';
  } else {
    heading.textContent = '全渠道实时看板';
  }
  sub.textContent = STATE.viewMode === 'morning'
    ? `聚焦 36氪《8点1氪》、IT之家、虎嗅、财联社公开网页版早间内容 · 共 ${filtered.length} 条，支持一键合写深度早报`
    : (STATE.activeBasket
      ? `当前母题筛选：${STATE.activeBasket} · 共 ${filtered.length} 条真实内容`
      : `早间 4 大深度源（可折叠）+ ${Math.max(0, chCount - 4)} 个实时热榜渠道，共 ${filtered.length} 条内容`);

  strip.innerHTML = `
    <div class="metric-card"><div class="metric-label">早间资讯源 (8:00)</div><div class="metric-val" style="color:#d97706">${morningCount}</div><div class="metric-sub">36氪 / IT之家 / 虎嗅 / 财联社</div></div>
    <div class="metric-card"><div class="metric-label">当前展示素材</div><div class="metric-val">${filtered.length}</div><div class="metric-sub">在线 ${chCount} 渠道 · 含图 ${imgCount} 条</div></div>
    <div class="metric-card"><div class="metric-label">高潜力选题 (≥85)</div><div class="metric-val" style="color:var(--green)">${highScore}</div><div class="metric-sub up">可直接派号或合写深度稿</div></div>
    <div class="metric-card"><div class="metric-label">复盘联动</div><div class="metric-val" style="font-size:16px;padding-top:4px"><a href="javascript:void(0)" onclick="switchTab('analytics')">本号完读</a> · <a href="javascript:void(0)" style="color:var(--purple)" onclick="switchTab('benchmark')">对标爆文</a></div><div class="metric-sub">顶部横列随时切换复盘</div></div>
  `;

  if (!filtered.length) {
    container.innerHTML = '<div class="panel empty-state">当前筛选下暂无素材，可点击“刷新全网实时热榜”或清除筛选条件。</div>';
    return;
  }

  if (STATE.viewMode === 'morning' && !STATE.activeChannel) {
    renderMorningDedicatedBoard(container, filtered);
  } else if (STATE.viewMode === 'feed') {
    renderMobileFeed(container, filtered);
  } else if (STATE.viewMode === 'board' && !STATE.activeChannel) {
    renderChannelBoard(container, filtered);
  } else {
    renderWideCards(container, filtered);
  }
}

function buildPosterHtml(title, ch, meta) {
  const safeCh = esc(ch);
  const t = String(title || '').trim();
  const punct = t.search(/[：:，,！!？?]/);
  const splitAt = (punct >= 2 && punct <= 6) ? punct : ((t.startsWith('《') || t.startsWith('“')) ? 0 : Math.min(4, t.length > 8 ? 3 : 0));
  const head = splitAt > 0 && splitAt < t.length ? t.slice(0, splitAt) : '';
  const rest = head ? t.slice(splitAt) : t;
  const tintMap = {
    '#0066ff': '#f4f8ff',
    '#e6162d': '#fff6f6',
    '#d7191a': '#fff6f6',
    '#ff2442': '#fff5f7',
    '#111827': '#f5f6f8',
    '#fb7299': '#fff6f9',
    '#1677ff': '#f2f7ff',
    '#0f172a': '#f4f5f7',
    '#2932e1': '#f4f5ff',
    '#ed4040': '#fff5f5',
    '#2563eb': '#f3f7ff',
    '#d97706': '#fffaf2',
    '#059669': '#f3fbf7',
  };
  const bg = tintMap[meta.color] || '#f6f8fb';
  return `<div class="m-poster" style="background:${bg}">
    <div class="m-poster-q-open" style="color:${meta.color}">“</div>
    <div class="m-poster-text">${head ? `<span class="m-poster-accent" style="color:${meta.color}">${esc(head)}</span>` : ''}${esc(rest)}</div>
    <div class="m-poster-q-close" style="color:${meta.color}">”</div>
    <div class="m-poster-chip">${safeCh}</div>
  </div>`;
}

function onFeedImgError(imgEl, id) {
  const t = STATE.allTopics.find(x => x.id === id);
  const ch = t ? normalizeChannel(t.source_name) : '热榜';
  const meta = getChannelMeta(ch);
  if (imgEl && imgEl.parentElement) {
    const rankPill = t && t.board_rank && t.board_rank <= 3 && t.is_live !== false ? `<span class="m-feed-rank-pill">#${t.board_rank}</span>` : '';
    const selDot = t && STATE.selectedIds.has(t.id) ? '<span class="m-feed-sel-dot">已选</span>' : '';
    imgEl.parentElement.innerHTML = buildPosterHtml(t ? t.title : '', ch, meta) + rankPill + selDot;
  }
}

function renderMobileFeed(container, items) {
  const sortedItems = [...items].sort(compareTopicRank);
  container.innerHTML = `<div class="m-feed-grid">${sortedItems.map((t, idx) => {
    const ch = normalizeChannel(t.source_name);
    const meta = getChannelMeta(ch);
    const selected = STATE.selectedIds.has(t.id);
    const rankPill = t.board_rank && t.board_rank <= 3 && t.is_live !== false ? `<span class="m-feed-rank-pill">#${t.board_rank}</span>` : '';
    const selDot = selected ? '<span class="m-feed-sel-dot">已选</span>' : '';
    const heatShort = t.raw_heat && t.raw_heat !== '96阅读' && String(t.raw_heat).length <= 8 ? esc(t.raw_heat) : (t.board_rank && t.board_rank < 900 && t.is_live !== false ? `#${t.board_rank}` : '');
    const poster = buildPosterHtml(t.title, ch, meta);
    const lazyAttr = idx >= 6 ? 'loading="lazy"' : 'loading="eager"';
    const visual = t.cover_image
      ? `${poster}<img class="m-feed-img" referrerpolicy="no-referrer" src="${esc(t.cover_image)}" ${lazyAttr} alt="" onload="this.style.opacity='1'" onerror="this.remove()">`
      : poster;
    return `
      <article class="m-feed-card ${selected ? 'is-selected' : ''}" onclick="openTopicDrawer(${t.id})">
        <div class="m-feed-media">${visual}${rankPill}${selDot}</div>
        <div class="m-feed-body">
          <div class="m-feed-title">${esc(t.title)}</div>
          <div class="m-feed-meta">
            <span class="m-feed-avatar" style="background:${meta.color}">${esc(meta.short.slice(0, 1))}</span>
            <span class="m-feed-src">${esc(ch)}</span>
            ${heatShort ? `<span class="m-feed-heat">${heatShort}</span>` : ''}
          </div>
        </div>
      </article>`;
  }).join('')}</div>`;
  container.querySelectorAll('img.m-feed-img').forEach(img => {
    if (img.complete && img.naturalWidth > 0) img.style.opacity = '1';
  });
}

function compareTopicRank(a, b) {
  const la = a.is_live === false ? 0 : 1;
  const lb = b.is_live === false ? 0 : 1;
  if (la !== lb) return lb - la;
  const ra = Number(a.board_rank || 999);
  const rb = Number(b.board_rank || 999);
  if (ra !== rb) return ra - rb;
  return Number(b.weight_score || 0) - Number(a.weight_score || 0);
}

function buildChannelCardHtml(ch, list) {
  const sorted = [...list].sort(compareTopicRank);
  const meta = getChannelMeta(ch);
  const prof = getChannelProfile(ch);
  const lead = sorted[0];
  const rest = sorted.slice(1, 15);
  const leadSum = (lead.fact_summary || lead.comment_summary || '').slice(0, 90);
  const leadSub = getSubOutlet(lead.source_name);
  const leadSelected = STATE.selectedIds.has(lead.id);

  return `
    <article class="channel-card">
      <div class="ch-head">
        <div class="ch-head-left">
          <div class="ch-badge" style="background:${meta.color}">${esc(meta.short.slice(0,2))}</div>
          <div>
            <div class="ch-name">${esc(ch)}</div>
            <div class="ch-meta">共 ${sorted.length} 条 · 头条评分 ${lead.weight_score || 80}</div>
          </div>
        </div>
        <button class="ch-more" onclick="selectChannel('${escAttr(ch)}')">横屏展开 →</button>
      </div>

      <div class="ch-persona-bar" onclick="openChannelProfileModal('${escAttr(ch)}')" title="点击查看完整用户属性与中美对照">
        <span class="ch-persona-text"><b>用户属性：</b>${esc(prof.short)}</span>
        <span class="ch-persona-link">画像</span>
      </div>

      <div class="ch-lead" onclick="openTopicDrawer(${lead.id})">
        ${lead.cover_image
          ? `<img class="ch-lead-img" referrerpolicy="no-referrer" src="${esc(lead.cover_image)}" loading="lazy" onerror="this.outerHTML='<div class=ch-lead-placeholder style=background:${meta.color}>${esc(meta.short)}</div>'">`
          : `<div class="ch-lead-placeholder" style="background:${meta.color}">${esc(meta.short)}</div>`}
        <div style="min-width:0">
          <div class="ch-lead-title">${esc(lead.title)}</div>
          <div class="ch-lead-sum">${esc(leadSum || '点击查看要点摘要、观点争议与切入角度')}</div>
          <div class="ch-lead-foot" onclick="event.stopPropagation()">
            <div style="display:flex;gap:4px;align-items:center;min-width:0;overflow:hidden">
              <span class="tag tag-blue">${esc(lead.category_basket || '综合')}</span>
              ${leadSub ? `<span class="sub-outlet">${esc(leadSub)}</span>` : ''}
            </div>
            <div style="display:flex;gap:4px;flex-shrink:0">
              <button class="btn btn-xs ${leadSelected ? 'btn-dark' : 'btn-soft'}" onclick="toggleSelectTopic(${lead.id})">${leadSelected ? '已选' : '+合写'}</button>
              <button class="btn btn-xs btn-primary" onclick="openDispatchModal([${lead.id}])">派号</button>
            </div>
          </div>
        </div>
      </div>

      <div class="ch-list">
        ${rest.map((item, idx) => {
          const expanded = STATE.expandedIds.has(item.id);
          const selected = STATE.selectedIds.has(item.id);
          const subOutlet = getSubOutlet(item.source_name);
          return `
            <div class="ch-row ${expanded ? 'expanded' : ''}" id="row-${item.id}">
              <div class="ch-row-main">
                <span class="ch-rank ${idx < 2 ? 'top' : ''}">${idx + 2}</span>
                <div class="ch-row-body">
                  <div class="ch-row-title" onclick="toggleRowExpand(${item.id})">${esc(item.title)}</div>
                  <div class="ch-row-meta">
                    <span class="tag">${esc(item.category_basket || '综合')}</span>
                    ${item.is_live === false ? '<span class="sub-outlet">已下榜</span>' : ''}
                    ${subOutlet ? `<span class="sub-outlet">${esc(subOutlet)}</span>` : ''}
                    ${item.raw_heat && item.raw_heat !== '96阅读' ? `<span style="font-size:11px;color:var(--text-3)">${esc(item.raw_heat)}</span>` : ''}
                    <div class="ch-row-actions">
                      <button class="btn btn-xs btn-soft" onclick="openTopicDrawer(${item.id})">详情</button>
                      <button class="btn btn-xs ${selected ? 'btn-dark' : 'btn-soft'}" onclick="toggleSelectTopic(${item.id})">${selected ? '已选' : '+合写'}</button>
                      <button class="btn btn-xs btn-ghost-accent" onclick="openDispatchModal([${item.id}])">派号</button>
                    </div>
                  </div>
                </div>
              </div>
              <div class="ch-row-detail">${esc(item.fact_summary || item.comment_summary || '暂无额外摘要，点击“详情”查看全部切入角度。')}</div>
            </div>`;
        }).join('')}
      </div>
    </article>
  `;
}

function renderMorningDedicatedBoard(container, items) {
  const groups = {};
  items.forEach(item => {
    const ch = normalizeChannel(item.source_name);
    if (!groups[ch]) groups[ch] = [];
    groups[ch].push(item);
  });
  const ordered = MORNING_CHANNELS.filter(ch => groups[ch] && groups[ch].length);
  container.innerHTML = `
    <section class="morning-section">
      <div class="morning-section-head">
        <div class="morning-head-left">
          <span class="morning-badge-pill">每日 8:00 早间资讯</span>
          <span class="morning-title">36氪《8点1氪》· IT之家 · 虎嗅 · 财联社</span>
          <span class="morning-sub">公开网页版直采，共 ${items.length} 条深度早间素材</span>
        </div>
        <div class="morning-head-actions">
          <button class="btn btn-xs btn-primary" onclick="selectMorningTopForCompose()">一键合写今日深度早报</button>
          <button class="btn btn-xs btn-soft" onclick="setViewMode('board')">切回全部实时看板</button>
        </div>
      </div>
      <div class="morning-section-body">
        <div class="morning-board-grid">
          ${ordered.map(ch => buildChannelCardHtml(ch, groups[ch])).join('')}
        </div>
      </div>
    </section>
  `;
}

function renderChannelBoard(container, items) {
  const morningGroups = {};
  const realtimeGroups = {};
  let morningTotal = 0;
  let realtimeTotal = 0;

  items.forEach(item => {
    const ch = normalizeChannel(item.source_name);
    if (isMorningChannel(ch)) {
      if (!morningGroups[ch]) morningGroups[ch] = [];
      morningGroups[ch].push(item);
      morningTotal += 1;
    } else {
      if (!realtimeGroups[ch]) realtimeGroups[ch] = [];
      realtimeGroups[ch].push(item);
      realtimeTotal += 1;
    }
  });

  const orderedMorning = MORNING_CHANNELS.filter(ch => morningGroups[ch] && morningGroups[ch].length);
  const orderedRealtime = Object.keys(realtimeGroups).sort((a, b) => {
    if (a === '微博文娱榜') return -1;
    if (b === '微博文娱榜') return 1;
    return realtimeGroups[b].length - realtimeGroups[a].length;
  });

  const morningHtml = orderedMorning.length ? `
    <section class="morning-section ${STATE.morningCollapsed ? 'is-collapsed' : ''}">
      <div class="morning-section-head">
        <div class="morning-head-left">
          <span class="morning-badge-pill">早间资讯 · 8:00</span>
          <span class="morning-title">36氪《8点1氪》/ IT之家 / 虎嗅 / 财联社</span>
          <span class="morning-sub">共 ${morningTotal} 条 · 每日 8:00 公开网页同步</span>
        </div>
        <div class="morning-head-actions">
          <button class="btn btn-xs btn-primary" onclick="selectMorningTopForCompose()">一键合写深度早报</button>
          <button class="btn btn-xs btn-soft" onclick="setViewMode('morning')">专注早报</button>
          <button class="btn btn-xs btn-soft" onclick="toggleMorningFold()">${STATE.morningCollapsed ? '展开早间看板 ▾' : '折叠早间看板 ▴'}</button>
        </div>
      </div>
      <div class="morning-section-body">
        <div class="morning-board-grid">
          ${orderedMorning.map(ch => buildChannelCardHtml(ch, morningGroups[ch])).join('')}
        </div>
      </div>
    </section>
  ` : '';

  const realtimeHtml = orderedRealtime.length ? `
    <div class="realtime-section-head">
      <div class="realtime-section-title"><span class="realtime-live-dot"></span>其他实时热榜渠道（每 2 小时自动采集）</div>
      <div class="realtime-section-sub">共 ${orderedRealtime.length} 个实时渠道 · ${realtimeTotal} 条动态热点</div>
    </div>
    <div class="channel-board">
      ${orderedRealtime.map(ch => buildChannelCardHtml(ch, realtimeGroups[ch])).join('')}
    </div>
  ` : '';

  container.innerHTML = morningHtml + realtimeHtml;
}

function renderWideCards(container, items) {
  const sortedItems = [...items].sort(compareTopicRank);
  const chBanner = STATE.activeChannel ? (() => {
    const p = getChannelProfile(STATE.activeChannel);
    return `<div class="wide-persona-banner">
      <div><b style="color:var(--text)">${esc(STATE.activeChannel)} · 用户属性：</b>${esc(p.short)} <span style="color:var(--text-3)">｜ ${esc(p.us_benchmark)}</span></div>
      <button class="btn btn-xs btn-soft" onclick="openChannelProfileModal('${escAttr(STATE.activeChannel)}')">完整画像</button>
    </div>`;
  })() : '';
  container.innerHTML = chBanner + `<div class="wide-list">${sortedItems.map(t => {
    const ch = normalizeChannel(t.source_name);
    const subOutlet = getSubOutlet(t.source_name);
    const meta = getChannelMeta(ch);
    const selected = STATE.selectedIds.has(t.id);
    const themes = safeJson(t.themes, []);
    const recs = safeJson(t.recommended_accounts, []);
    const sum = t.fact_summary || t.comment_summary || '点击查看核心要点、争议焦点与可写角度。';

    return `
      <article class="wide-card">
        ${t.cover_image
          ? `<img class="wide-thumb" referrerpolicy="no-referrer" src="${esc(t.cover_image)}" loading="lazy" onerror="this.outerHTML='<div class=wide-thumb-ph style=background:${meta.color}>${esc(meta.short)}</div>'">`
          : `<div class="wide-thumb-ph" style="background:${meta.color}">${esc(meta.short)}</div>`}
        <div class="wide-body">
          <div style="display:flex;align-items:center;gap:7px;flex-wrap:wrap">
            ${t.board_rank && t.board_rank < 900 && t.is_live !== false ? `<span class="tag" style="background:#111827;color:#fff">#${t.board_rank}</span>` : ''}
            ${t.is_live === false ? '<span class="tag">已下榜</span>' : ''}
            <span class="tag" style="background:${meta.color}18;color:${meta.color}">${esc(ch)}</span>
            ${subOutlet ? `<span class="sub-outlet">${esc(subOutlet)}</span>` : ''}
            <span class="tag tag-blue">${esc(t.category_basket || '综合')}</span>
            ${(Array.isArray(themes) ? themes : []).slice(0,2).map(tg => `<span class="tag">#${esc(tg)}</span>`).join('')}
            ${t.raw_heat && t.raw_heat !== '96阅读' ? `<span style="font-size:11.5px;color:var(--text-3)">${esc(t.raw_heat)}</span>` : ''}
          </div>
          <div class="wide-title" onclick="openTopicDrawer(${t.id})">${esc(t.title)}</div>
          <div class="wide-sum">${esc(sum)}</div>
          <div class="wide-foot">
            ${(Array.isArray(recs) ? recs : []).slice(0,2).map(r => `<span class="tag tag-green">适配 ${esc(r.account_name)} ${r.match_score || ''}%</span>`).join('')}
            <button class="btn btn-xs btn-soft" style="margin-left:auto" onclick="openTopicDrawer(${t.id})">查看详情与角度</button>
          </div>
        </div>
        <div class="wide-side">
          <div class="score-pill">评分 ${t.weight_score || 80}</div>
          <div style="display:flex;flex-direction:column;gap:7px;width:100%">
            <button class="btn btn-sm btn-primary" style="width:100%" onclick="openDispatchModal([${t.id}])">派号创作</button>
            <button class="btn btn-sm ${selected ? 'btn-dark' : 'btn-soft'}" style="width:100%" onclick="toggleSelectTopic(${t.id})">${selected ? '已加入合写' : '+ 加入合写'}</button>
          </div>
        </div>
      </article>
    `;
  }).join('')}</div>`;
}

function toggleRowExpand(id) {
  if (STATE.expandedIds.has(id)) STATE.expandedIds.delete(id);
  else STATE.expandedIds.add(id);
  document.getElementById(`row-${id}`)?.classList.toggle('expanded');
}

function toggleSelectTopic(id) {
  if (STATE.selectedIds.has(id)) STATE.selectedIds.delete(id);
  else STATE.selectedIds.add(id);
  const tray = document.getElementById('combineTray');
  const txt = document.getElementById('combineTrayText');
  tray.classList.toggle('hidden', STATE.selectedIds.size === 0);
  txt.textContent = `已选 ${STATE.selectedIds.size} 条素材用于合并创作`;
  renderStream();
}

function clearSelectedTopics() {
  STATE.selectedIds.clear();
  document.getElementById('combineTray').classList.add('hidden');
  renderStream();
}

async function syncAllChannels() {
  const btn = document.getElementById('btnSync');
  btn.disabled = true;
  btn.textContent = '同步中…';
  try {
    showToast('正在并发抓取 12 个实时渠道…');
    const res = await api('/api/topics/fetch-and-analyze', { method: 'POST' });
    await loadTopics();
    showToast(`同步完成：抓取 ${res.fetched_raw ?? 0} 条，新增 ${res.inserted_new ?? 0} 条`);
  } catch (e) {
    showToast('同步失败：' + e.message);
  } finally {
    btn.disabled = false;
    btn.textContent = '同步全网实时热榜';
  }
}

function openTopicDrawer(id) {
  const t = STATE.allTopics.find(x => x.id === id);
  if (!t) return;
  const facts = safeJson(t.main_ingredients, []);
  const voices = safeJson(t.seasoning_voices, {});
  const angles = safeJson(t.cooking_angles, []);
  const meta = getChannelMeta(t.source_name || '');

  document.getElementById('drawerTitle').textContent = t.source_name || '素材详情';
  document.getElementById('drawerBody').innerHTML = `
    ${t.cover_image ? `<img referrerpolicy="no-referrer" src="${esc(t.cover_image)}" style="width:100%;max-height:220px;object-fit:cover;border-radius:14px;margin-bottom:14px;border:1px solid var(--line)" onerror="this.remove()">` : ''}
    <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px">
      <span class="tag" style="background:${meta.color}18;color:${meta.color}">${esc(t.source_name || '')}</span>
      <span class="tag tag-blue">${esc(t.category_basket || '综合')}</span>
      <span class="tag">评分 ${t.weight_score || 80}</span>
    </div>
    <h2 style="font-size:18px;margin:0 0 10px;line-height:1.4">${esc(t.title)}</h2>
    ${t.source_url ? `<div style="margin-bottom:14px"><a href="${esc(t.source_url)}" target="_blank" style="font-size:12.5px">查看原始出处 ↗</a></div>` : ''}

    <div class="panel" style="padding:12px 14px;background:var(--surface-soft)">
      <div style="font-size:12px;font-weight:700;color:var(--text-3);margin-bottom:5px">核心事实摘要</div>
      <div style="font-size:13px;line-height:1.6">${esc(t.fact_summary || '暂无摘要')}</div>
    </div>

    ${Array.isArray(facts) && facts.length ? `
      <div style="margin-bottom:14px">
        <div style="font-size:12.5px;font-weight:700;margin-bottom:6px">关键数据与要点</div>
        <ul style="margin:0;padding-left:18px;font-size:13px;line-height:1.65;color:var(--text-2)">
          ${facts.map(f => `<li>${esc(f)}</li>`).join('')}
        </ul>
      </div>` : ''}

    ${(voices.pro || voices.con || voices.pain_point) ? `
      <div class="panel" style="padding:12px 14px">
        <div style="font-size:12.5px;font-weight:700;margin-bottom:6px">舆论共识与争议</div>
        ${voices.pro ? `<div style="font-size:12.5px;margin-bottom:4px"><b style="color:var(--green)">共鸣点：</b>${esc(voices.pro)}</div>` : ''}
        ${voices.con ? `<div style="font-size:12.5px;margin-bottom:4px"><b style="color:var(--orange)">争议点：</b>${esc(voices.con)}</div>` : ''}
        ${voices.pain_point ? `<div style="font-size:12.5px"><b style="color:var(--accent)">情绪痛点：</b>${esc(voices.pain_point)}</div>` : ''}
      </div>` : ''}

    ${Array.isArray(angles) && angles.length ? `
      <div>
        <div style="font-size:12.5px;font-weight:700;margin-bottom:6px">可选写作切入角度</div>
        ${angles.map(a => `
          <div style="padding:9px 12px;border:1px solid var(--line);border-radius:10px;margin-bottom:8px;background:#fff">
            <div style="font-weight:700;font-size:13px">${esc(a.name || '')}</div>
            <div style="font-size:12px;color:var(--text-2);margin-top:2px">${esc(a.desc || '')}</div>
          </div>
        `).join('')}
      </div>` : ''}
  `;
  document.getElementById('drawerFoot').innerHTML = `
    <button class="btn btn-soft" onclick="toggleSelectTopic(${t.id});closeDrawer()">${STATE.selectedIds.has(t.id) ? '移出合写篮' : '+ 加入合写'}</button>
    <button class="btn btn-primary" onclick="closeDrawer();openDispatchModal([${t.id}])">派发到公众号创作</button>
  `;
  document.getElementById('drawerMask').classList.add('open');
}

function closeDrawer() { document.getElementById('drawerMask').classList.remove('open'); }
function openModal(title, body, foot) {
  document.getElementById('modalTitle').textContent = title;
  document.getElementById('modalBody').innerHTML = body;
  document.getElementById('modalFoot').innerHTML = foot;
  document.getElementById('modalMask').classList.add('open');
}
function closeModal() { document.getElementById('modalMask').classList.remove('open'); }

let _dispatchReturnTopicIds = null;

function selectDispatchSkeleton(val) {
  const hidden = document.getElementById('dispatchBenchmarkId');
  if (hidden) hidden.value = val ? String(val) : '';
  document.querySelectorAll('#dispatchSkelPicker .skel-opt').forEach(el => {
    const isSel = String(el.dataset.skelId || '') === String(val || '');
    el.classList.toggle('selected', isSel);
    const pv = el.querySelector('.skel-opt-preview');
    if (pv) pv.style.display = isSel ? 'block' : 'none';
  });
}

async function openDispatchModal(topicIds, preselectBenchId = '') {
  if (!topicIds || !topicIds.length) return showToast('请先选择素材');
  _dispatchReturnTopicIds = topicIds;
  const first = STATE.allTopics.find(x => x.id === topicIds[0]);
  const angles = first ? safeJson(first.cooking_angles, []) : [];
  const benchList = await ensureBenchmarkArticlesLoaded(true);
  const themeMap = getThemeMap();
  const selId = preselectBenchId ? String(preselectBenchId) : '';

  const skelCardsHtml = [
    `<div class="skel-opt ${!selId ? 'selected' : ''}" data-skel-id="" onclick="selectDispatchSkeleton('')">
      <div class="skel-opt-top">
        <div class="skel-opt-title">不套用自定义指令（按所选公众号默认人设创作）</div>
        <span class="tag">默认</span>
      </div>
    </div>`,
    ...benchList.map(ar => {
      const idStr = String(ar.id);
      const isSel = selId === idStr;
      const name = ar.name || ar.title || '未命名指令';
      const content = String(ar.content || '');
      const charCnt = ar.char_count || content.length;
      const preview = ar.preview || content.slice(0, 160);
      return `
        <div class="skel-opt ${isSel ? 'selected' : ''}" data-skel-id="${idStr}" onclick="selectDispatchSkeleton('${idStr}')">
          <div class="skel-opt-top">
            <div style="min-width:0">
              <div class="skel-opt-title">${esc(name)}</div>
              <div style="font-size:11px;color:var(--text-3);margin-top:2px">全文 ${charCnt} 字 · 选中后整篇写作指令直接生效</div>
            </div>
            <button type="button" class="btn btn-xs btn-soft" style="flex-shrink:0" onclick="event.stopPropagation();openSkeletonEditorModal(${ar.id}, true)">修改</button>
          </div>
          <div class="skel-opt-preview" style="display:${isSel ? 'block' : 'none'};white-space:pre-wrap;max-height:140px;overflow-y:auto">${esc(content.slice(0, 420))}${content.length > 420 ? '…' : ''}</div>
          ${!isSel && preview ? `<div style="font-size:11.5px;color:var(--text-3);margin-top:4px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(preview)}</div>` : ''}
        </div>
      `;
    }),
  ].join('');

  openModal(`派号创作（已选 ${topicIds.length} 条素材）`, `
    <div style="display:flex;flex-direction:column;gap:12px">
      <div>
        <div style="font-size:12.5px;font-weight:700;margin-bottom:6px">选择目标公众号（可多选，单号失败不影响其他账号）</div>
        <div class="grid-2" style="gap:8px">
          ${STATE.accounts.map((a, i) => `
            <label style="display:flex;align-items:center;gap:8px;padding:9px 11px;border:1px solid var(--line);border-radius:10px;cursor:pointer;font-size:13px">
              <input type="checkbox" name="dispatchAcct" value="${a.id}" ${i===0?'checked':''}>
              <span><b>${esc(a.name)}</b> <span style="color:var(--text-3);font-size:11px">${esc((themeMap[a.theme_color] || a.theme_color || '').split('（')[0])}</span></span>
            </label>
          `).join('')}
        </div>
      </div>
      <label style="font-size:12.5px;font-weight:700">切入角度 / 补充要求（可选）
        <select id="dispatchAnglePreset" class="select" style="margin-top:5px" onchange="if(this.value) document.getElementById('dispatchPrompt').value=this.value">
          <option value="">使用默认高完读叙事结构</option>
          ${(Array.isArray(angles) ? angles : []).map(a => `<option value="${esc(a.name + '：' + a.desc)}">${esc(a.name)} — ${esc(a.desc)}</option>`).join('')}
        </select>
        <textarea id="dispatchPrompt" class="textarea" rows="2" style="margin-top:7px" placeholder="也可输入你想强调的观点、开头钩子或避坑提示…"></textarea>
      </label>
      <div>
        <div class="skel-picker-head">
          <div style="font-size:12.5px;font-weight:700">选择我的写作指令（全文生效 · 可随时录入/修改）</div>
          <div style="display:flex;gap:6px">
            <button type="button" class="btn btn-xs btn-primary" onclick="openSkeletonEditorModal(null, true)">+ 录入新指令</button>
            <button type="button" class="btn btn-xs btn-soft" onclick="closeModal();switchTab('skeletons')">管理指令库 ↗</button>
          </div>
        </div>
        <input type="hidden" id="dispatchBenchmarkId" value="${esc(selId)}">
        <div class="skel-picker-list" id="dispatchSkelPicker">${skelCardsHtml}</div>
      </div>
      <div style="display:flex;flex-direction:column;gap:7px;padding:10px 12px;border-radius:10px;background:var(--surface-soft);border:1px solid var(--line);font-size:12.5px">
        <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
          <input id="dispatchDeepFetch" type="checkbox" checked> <b>写前深采原报道正文</b>（0 元补一手事实、数字与原话，减少 AI 编造）
        </label>
        <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
          <input id="dispatchDeepPolish" type="checkbox"> <b>开启二轮 Humanizer-zh 精细去 AI 味</b>（旗舰爆文推荐；多消耗 1 次额度）
        </label>
      </div>
    </div>
  `, `
    <button class="btn btn-soft" onclick="closeModal()">取消</button>
    <button class="btn btn-soft" onclick='copyWebTaskPrompt(${JSON.stringify(topicIds)})' title="把所选素材与完整写作指令打包，发给网页版任务模式(Neon)写稿并通过MCP回传排版">📋 复制网页任务包</button>
    <button class="btn btn-primary" onclick='submitDispatch(${JSON.stringify(topicIds)})'>本机直接生成（不群发）</button>
  `);
}

function copyWebTaskPrompt(topicIds) {
  const topics = (topicIds || []).map(id => STATE.allTopics.find(x => x.id === id)).filter(Boolean);
  const checkedAcctIds = Array.from(document.querySelectorAll('input[name="dispatchAcct"]:checked')).map(el => Number(el.value));
  const targetAccts = STATE.accounts.filter(a => checkedAcctIds.includes(a.id));
  const acctName = (targetAccts[0] && targetAccts[0].name) || '潮潮星球';
  const angleNote = (document.getElementById('dispatchPrompt')?.value || '').trim();
  const instrId = document.getElementById('dispatchBenchmarkId')?.value || '';
  const instr = instrId ? (STATE.benchmarkArticles || []).find(x => String(x.id) === String(instrId)) : null;

  const topicLines = topics.map((t, i) =>
    `${i + 1}. [${t.source_name || '热榜'}] ${t.title}\n   摘要：${t.fact_summary || ''}\n   原链接：${t.source_url || ''}`
  ).join('\n');

  const promptText = [
    `请帮我完成以下公众号原创深度稿件（目标公众号：${acctName}），联网核验一手事实并抓取真实配图（严禁 AI 生图）：`,
    '',
    '【选定热点素材】',
    topicLines,
    angleNote ? `\n【补充切入要求】\n${angleNote}` : '',
    instr ? `\n【严格遵守的写作指令：${instr.name || instr.title}】\n（你也可直接调用 MCP 工具 get_writing_instructions(instruction_id=${instr.id}) 读取完整指令）\n${(instr.content || '').slice(0, 6000)}` : '',
    '',
    '【写完后自动交稿步骤（自动随机抽选专属 4 款框架）】',
    `请直接调用已连接的 MCP 工具 submit_written_article，把最终标题、digest 摘要、完整 Markdown 正文（内嵌你抓到的真实配图 URL）、cover_image_url（真实封面原图 URL）、account_name="${acctName}"、theme_style="random"、author_comments（4条作者视角互动评论）提交到工作台！`,
    '注意：theme_style 请传 "random" 或留空，工作台会自动在该号专属的 4 款独立排版框架中不重复随机抽选（潮潮星球地域次条自动锁定 CITY BRIEF）。',
  ].filter(Boolean).join('\n');

  navigator.clipboard.writeText(promptText).then(() => {
    showToast('已复制网页任务包！直接粘贴到网页版「任务模式(Neon)」即可自动写稿并通过 MCP 回传排版');
  }).catch(() => {
    openModal('网页任务包（请全选复制）', `<textarea class="textarea" rows="16">${esc(promptText)}</textarea>`, `<button class="btn btn-primary" onclick="closeModal()">关闭</button>`);
  });
}

function openMcpGuideModal() {
  const cloudUrl = 'https://wechat-matrix-studio.cloud.run/mcp';
  const curUrl = `${window.location.origin}/mcp`;
  openModal('远程 MCP 接入（网页版任务模式直连排版）', `
    <div style="display:flex;flex-direction:column;gap:12px;font-size:13px;line-height:1.65">
      <div class="panel" style="margin:0;padding:12px 14px;background:#f0f6ff;border-color:rgba(37,99,235,0.2)">
        <div style="font-weight:700;color:#1e40af;margin-bottom:4px">云端 Streamable HTTP MCP 地址（填到网页版任务模式 MCP 配置）</div>
        <div style="display:flex;align-items:center;gap:8px;margin-top:6px">
          <input id="mcpUrlCopy" class="input" readonly value="${esc(cloudUrl)}" style="font-family:monospace;font-size:12.5px">
          <button class="btn btn-sm btn-primary" onclick="navigator.clipboard.writeText('${escAttr(cloudUrl)}').then(()=>showToast('已复制云端 MCP 地址'))">复制</button>
        </div>
        <div style="font-size:11.5px;color:var(--text-3);margin-top:6px">当前访问地址：<code>${esc(curUrl)}</code></div>
      </div>
      <div>
        <div style="font-weight:700;margin-bottom:4px">网页版任务模式可直接调用的 5 个 MCP 工具：</div>
        <ul style="margin:0;padding-left:18px;color:var(--text-2);font-size:12.5px">
          <li><code>get_morning_and_realtime_topics</code>：拉取早间 4 源（36氪/IT之家/虎嗅/财联社）、微博文娱榜与实时热榜</li>
          <li><code>get_writing_instructions</code>：读取你在「写作指令库」录入的 2 篇完整写作指示全文</li>
          <li><code>list_target_accounts</code>：读取旗下公众号画像（自动脱敏，不暴露密钥）</li>
          <li><code>submit_written_article</code>：<b>核心交稿工具</b>——提交成稿与真实配图 URL（<code>theme_style</code> 留空或传 <code>"random"</code>），系统自动在<b>潮潮星球 4 款头条框架 / 研灵同学 4 款深度框架</b>中每次不重复随机抽取（地域次条自动锁定 <code>CITY BRIEF</code>）并存入草稿队列</li>
          <li><code>list_pending_layout_drafts</code>：查看待推草稿列表与预览链接</li>
        </ul>
      </div>
      <div class="panel" style="margin:0;padding:10px 12px;background:var(--surface-soft)">
        <div style="font-weight:700;font-size:12.5px;margin-bottom:4px">给 Gemini 网页端「任务模式」的一句话交稿指令（可直接复制）：</div>
        <div style="font-size:12px;color:var(--text-2);background:#fff;padding:8px 10px;border-radius:6px;border:1px solid var(--line)">写完后请调用 MCP 工具 <code>submit_written_article</code> 推送到工作台，标明 <code>account_name</code>（潮潮星球 或 研灵同学）和 <code>article_role</code>（main 或 sub），<code>theme_style</code> 传 <code>"random"</code> 让工作台每次在 4 款专属排版框架中自动不重复随机抽取。</div>
      </div>
    </div>
  `, `<button class="btn btn-primary" onclick="closeModal()">知道了</button>`);
}

function openPasteWebArticleModal() {
  const acctOpts = STATE.accounts.map(a => `<option value="${a.id}">${esc(a.name)}</option>`).join('');
  openModal('粘贴网页版成稿 → 一键公众号杂志排版', `
    <div style="display:flex;flex-direction:column;gap:10px">
      <div class="grid-2" style="gap:10px">
        <label style="font-size:12.5px;font-weight:700">目标公众号
          <select id="ingAcctId" class="select" style="margin-top:4px">${acctOpts}</select>
        </label>
        <label style="font-size:12.5px;font-weight:700">位置与封面规格
          <select id="ingRole" class="select" style="margin-top:4px">
            <option value="main">头条（900×383 横封）</option>
            <option value="sub">次条（500×500 方封）</option>
          </select>
        </label>
      </div>
      <label style="font-size:12.5px;font-weight:700">排版框架（默认每次自动随机抽取该号专属 4 款框架，不与上一篇重复）
        <select id="ingTheme" class="select" style="margin-top:4px">${getThemeOptionsHtml('random', true)}</select>
      </label>
      <label style="font-size:12.5px;font-weight:700">文章标题（留空自动取正文第一行）
        <input id="ingTitle" class="input" style="margin-top:4px" placeholder="粘贴标题…">
      </label>
      <label style="font-size:12.5px;font-weight:700">真实封面原图 URL（可选，自动生成安全区封面；严禁 AI 生图）
        <input id="ingCoverUrl" class="input" style="margin-top:4px" placeholder="https://...（留空则自动用正文第一张实拍图）">
      </label>
      <label style="font-size:12.5px;font-weight:700">完整 Markdown 正文 *（直接粘贴网页版写完的成稿，含配图链接）
        <textarea id="ingMarkdown" class="textarea" rows="11" style="margin-top:4px;font-size:12.5px" placeholder="直接整篇粘贴网页版任务模式写好的 Markdown 正文…"></textarea>
      </label>
    </div>
  `, `
    <button class="btn btn-soft" onclick="closeModal()">取消</button>
    <button class="btn btn-primary" onclick="submitPasteWebArticle()">一键完成公众号排版并入库</button>
  `);
}

async function submitPasteWebArticle() {
  const markdown = (document.getElementById('ingMarkdown')?.value || '').trim();
  if (!markdown) return showToast('请先粘贴正文内容');
  const payload = {
    account_id: Number(document.getElementById('ingAcctId')?.value || 0) || null,
    article_role: document.getElementById('ingRole')?.value || 'main',
    theme_style: document.getElementById('ingTheme')?.value || 'random',
    title: (document.getElementById('ingTitle')?.value || '').trim(),
    cover_image_url: (document.getElementById('ingCoverUrl')?.value || '').trim(),
    markdown,
    origin: '网页任务粘贴导入',
  };
  showToast('正在抓取缓存实拍图并生成公众号杂志排版…');
  try {
    const res = await api('/api/drafts/ingest', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    closeModal();
    await loadDrafts();
    switchTab('drafts');
    showToast(`排版完成！草稿 #${res.draft_id} 已入库（缓存实图 ${res.cached_image_count || 0} 张）`);
  } catch (e) {
    showToast('导入排版失败：' + e.message);
  }
}

async function loadSkeletons() {
  const box = document.getElementById('skeletonsContainer');
  if (box) box.innerHTML = '<div class="empty-state">正在加载写作指令库…</div>';
  const items = await ensureBenchmarkArticlesLoaded(true);
  renderSkeletons(items);
}

function renderSkeletons(items) {
  const box = document.getElementById('skeletonsContainer');
  if (!box) return;
  const list = items || STATE.benchmarkArticles || [];
  if (!list.length) {
    box.innerHTML = '<div class="panel empty-state">还没有录入写作指令，点击右上角「+ 录入新写作指令」直接整篇粘贴即可。</div>';
    return;
  }
  box.innerHTML = `<div class="skel-grid">${list.map(ar => {
    const name = ar.name || ar.title || '未命名写作指令';
    const content = String(ar.content || '');
    const charCnt = ar.char_count || content.length;
    const preview = content.slice(0, 260);
    return `
      <article class="skel-card">
        <div class="skel-card-head">
          <div style="min-width:0">
            <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
              <span class="tag tag-blue">指令 #${ar.id}</span>
              <span class="tag tag-green">全文 ${charCnt} 字</span>
              ${ar.updated_at ? `<span style="font-size:11px;color:var(--text-3)">更新于 ${esc(String(ar.updated_at).slice(0, 16))}</span>` : ''}
            </div>
            <div class="skel-card-title">${esc(name)}</div>
          </div>
        </div>
        <div style="padding:10px 12px;border-radius:10px;background:var(--surface-soft);border:1px solid var(--line);font-size:12.5px;color:var(--text-2);line-height:1.6;white-space:pre-wrap">${esc(preview)}${content.length > 260 ? '…' : ''}</div>
        <details style="font-size:12px">
          <summary style="cursor:pointer;color:var(--accent);font-weight:600;user-select:none">展开查看完整指令全文（${charCnt} 字）</summary>
          <pre style="margin:8px 0 0;padding:12px;border-radius:10px;background:#0f172a;color:#e2e8f0;font-size:12px;line-height:1.65;white-space:pre-wrap;word-break:break-word;max-height:380px;overflow-y:auto;font-family:inherit">${esc(content)}</pre>
        </details>
        <div class="skel-card-foot">
          <span style="font-size:11.5px;color:var(--text-3)">派号创作时选中即整篇注入</span>
          <div style="display:flex;gap:6px">
            <button class="btn btn-xs btn-primary" onclick="openSkeletonEditorModal(${ar.id}, false)">编辑全文</button>
            <button class="btn btn-xs btn-soft" style="color:var(--red)" onclick="deleteSkeletonItem(${ar.id})">删除</button>
          </div>
        </div>
      </article>
    `;
  }).join('')}</div>`;
}

function openSkeletonEditorModal(id, returnToDispatch = false) {
  const existing = id ? (STATE.benchmarkArticles || []).find(x => x.id === id) : null;
  openModal(existing ? `编辑写作指令 #${existing.id}` : '录入新写作指令（直接整篇粘贴）', `
    <div style="display:flex;flex-direction:column;gap:12px">
      <label style="font-size:13px;font-weight:700">指令名称（简短好认即可，留空自动取首行）
        <input id="skelName" class="input" style="margin-top:5px" value="${esc(existing?.name || existing?.title || '')}" placeholder="如：海外硬核科技爆款 V3.0 / 娱乐爆姐直给陈述双图文">
      </label>
      <label style="font-size:13px;font-weight:700">完整写作指令正文 *（直接整篇复制粘贴进来）
        <textarea id="skelContent" class="textarea" rows="16" style="margin-top:5px;font-size:12.5px;line-height:1.65" placeholder="直接整篇粘贴你的写作指令、格式规范、禁用词、配图要求等完整内容…">${esc(existing?.content || '')}</textarea>
      </label>
    </div>
  `, `
    <button class="btn btn-soft" onclick="${returnToDispatch ? 'openDispatchModal(_dispatchReturnTopicIds)' : 'closeModal()'}">${returnToDispatch ? '返回派号弹窗' : '取消'}</button>
    <button class="btn btn-primary" onclick="saveSkeletonForm(${existing ? existing.id : 'null'}, ${returnToDispatch ? 'true' : 'false'})">${existing ? '保存修改' : '确认录入'}</button>
  `);
}

async function saveSkeletonForm(id, returnToDispatch = false) {
  const content = (document.getElementById('skelContent')?.value || '').trim();
  if (!content) return showToast('请粘贴写作指令内容');
  const name = (document.getElementById('skelName')?.value || '').trim();
  try {
    const saved = await api(id ? `/api/benchmark/skeletons/${id}` : '/api/benchmark/skeletons', {
      method: id ? 'PUT' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, content }),
    });
    await ensureBenchmarkArticlesLoaded(true);
    if (STATE.tab === 'skeletons') renderSkeletons(STATE.benchmarkArticles);
    showToast(id ? '写作指令已保存更新' : '新写作指令已录入');
    if (returnToDispatch && _dispatchReturnTopicIds) {
      openDispatchModal(_dispatchReturnTopicIds, saved.id);
    } else {
      closeModal();
    }
  } catch (e) {
    showToast('保存失败：' + e.message);
  }
}

async function deleteSkeletonItem(id) {
  if (!confirm('确认删除这条写作指令吗？')) return;
  try {
    await api(`/api/benchmark/skeletons/${id}`, { method: 'DELETE' });
    await ensureBenchmarkArticlesLoaded(true);
    renderSkeletons(STATE.benchmarkArticles);
    showToast('已删除写作指令');
  } catch (e) {
    showToast('删除失败：' + e.message);
  }
}

async function submitDispatch(topicIds) {
  const checked = Array.from(document.querySelectorAll('input[name="dispatchAcct"]:checked')).map(el => Number(el.value));
  if (!checked.length) return showToast('请至少选择一个公众号');
  const angleNote = (document.getElementById('dispatchPrompt')?.value || '').trim();
  const benchVal = document.getElementById('dispatchBenchmarkId')?.value || '';
  const useDeepFetch = !!document.getElementById('dispatchDeepFetch')?.checked;
  const deepPolish = !!document.getElementById('dispatchDeepPolish')?.checked;
  closeModal();
  const eng = STATE.status?.writer_engine || 'agy';
  showToast(eng === 'agy' ? '正在深采原文并调用 agy 撰写稿件（含 5 备选标题与封面），约需 30～90 秒…' : '正在为所选公众号生成杂志排版草稿…');
  try {
    const res = await api('/api/drafts/cook', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        topic_ids: topicIds,
        account_ids: checked,
        chosen_ingredients: [],
        cooking_angle: angleNote,
        chef_note: '',
        push_to_draft_box: true,
        use_deep_fetch: useDeepFetch,
        deep_polish: deepPolish,
        benchmark_article_id: benchVal ? Number(benchVal) : null,
      }),
    });
    await loadDrafts();
    if ((res.success_count ?? 0) > 0) {
      clearSelectedTopics();
      switchTab('drafts');
    }
    if ((res.failed_count ?? 0) > 0) {
      const errLines = (res.failed || []).map(f => `• ${f.account_name || '公众号'}：${f.error || '未知错误'}`).join('\n');
      openModal(
        `生成异常（成功 ${res.success_count ?? 0} 篇 / 失败 ${res.failed_count ?? 0} 篇）`,
        `<div style="font-size:13px;line-height:1.65;color:var(--red);white-space:pre-wrap">${esc(errLines)}</div>`,
        `<button class="btn btn-primary" onclick="closeModal()">知道了</button>`
      );
    } else {
      showToast(`完成：已生成 ${res.success_count ?? 0} 篇草稿（仅草稿箱/预览）`);
    }
  } catch (e) {
    openModal(
      '派号创作失败',
      `<div style="font-size:13px;line-height:1.65;color:var(--red);white-space:pre-wrap">${esc(e.message)}</div>`,
      `<button class="btn btn-primary" onclick="closeModal()">知道了</button>`
    );
  }
}

function openAddTopicModal() {
  openModal('手动录入自定义素材', `
    <div style="display:flex;flex-direction:column;gap:11px">
      <label style="font-size:12.5px;font-weight:600">标题（支持多行批量录入）<textarea id="addTitle" class="textarea" rows="2" style="margin-top:4px" placeholder="每行一条标题"></textarea></label>
      <div class="grid-2" style="gap:10px">
        <label style="font-size:12.5px;font-weight:600">所属池
          <select id="addPool" class="select" style="margin-top:4px">
            <option value="知乎">知乎</option>
            <option value="小红书" selected>小红书</option>
            <option value="抖音">抖音</option>
            <option value="微博">微博</option>
            <option value="头条百度新浪">头条百度新浪</option>
          </select>
        </label>
        <label style="font-size:12.5px;font-weight:600">来源渠道<input id="addSource" class="input" style="margin-top:4px" value="小红书·生活精选"></label>
      </div>
      <label style="font-size:12.5px;font-weight:600">摘要 / 核心事实<textarea id="addSum" class="textarea" rows="4" style="margin-top:4px"></textarea></label>
    </div>
  `, `
    <button class="btn btn-soft" onclick="closeModal()">取消</button>
    <button class="btn btn-primary" onclick="submitAddTopic()">保存入库</button>
  `);
}

async function submitAddTopic() {
  const lines = (document.getElementById('addTitle')?.value || '').split(/\r?\n/).map(s => s.trim()).filter(Boolean);
  if (!lines.length) return showToast('请输入至少一条标题');
  try {
    const res = await api('/api/topics/manual', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        platform_pool: document.getElementById('addPool')?.value || '小红书',
        source_name: document.getElementById('addSource')?.value || '小红书·生活精选',
        raw_excerpt: document.getElementById('addSum')?.value || '',
        lines,
      }),
    });
    closeModal();
    await loadTopics();
    showToast(`已入库并归类 ${res.inserted_new ?? lines.length} 条素材`);
  } catch (e) { showToast('录入失败：' + e.message); }
}

function renderDrafts() {
  const box = document.getElementById('draftsContainer');
  if (!STATE.drafts.length) {
    const emptyMsg = STATE.draftDate
      ? `${STATE.draftDate} 这一天暂无留存草稿，可点上方日期胶囊切换其他日期。`
      : (STATE.draftScope === 'history'
          ? '暂无往期历史内容。以后预生成但当天没用上的文章放着不管，次日就会自动出现在这里供随时回看。'
          : '当前筛选下暂无草稿。请在「实时信息流」中选中素材点击「派号」。');
    box.innerHTML = `<div class="panel empty-state">${esc(emptyMsg)}</div>`;
    return;
  }
  const todayStr = STATE.draftMeta.today || '';
  const themeMap = getThemeMap();
  box.innerHTML = `<div class="grid-2">${STATE.drafts.map(d => {
    const dDate = (d.created_at || '').slice(0, 10);
    const isHistory = todayStr && dDate && dDate < todayStr;
    const statusText = d.status === 'pushed'
      ? (d.is_dry_run ? '已演练预览' : '已入草稿箱')
      : (d.status === 'failed' ? '失败' : '待推送');
    const statusCls = d.status === 'pushed' ? 'tag-green' : (d.status === 'failed' ? 'tag-red' : 'tag-orange');
    const cands = Array.isArray(d.title_candidates) ? d.title_candidates : [];
    const qr = (d.quality_report && typeof d.quality_report === 'object') ? d.quality_report : {};
    const coverSrc = d.cover_file || '';
    const isSubRole = d.article_role === 'sub';
    const comments = Array.isArray(d.author_comments) ? d.author_comments : [];
    const qTags = [];
    if (d.schedule_slot) qTags.push(`<span class="tag tag-purple">${esc(d.schedule_slot)}</span>`);
    if (qr.human_score) qTags.push(`<span class="tag tag-green">人声度 ${qr.human_score}</span>`);
    if (qr.cjk_chars) qTags.push(`<span class="tag">${qr.cjk_chars} 字</span>`);
    if (qr.title_ok === true) qTags.push(`<span class="tag tag-green">标题合规</span>`);
    else if (Array.isArray(qr.title_warnings) && qr.title_warnings.length) qTags.push(`<span class="tag tag-red" title="${esc(qr.title_warnings.join('；'))}">⚠ 标题提醒</span>`);
    if (qr.original_advice) qTags.push(`<span class="tag ${qr.original_eligible ? 'tag-green' : 'tag-orange'}" title="${esc(qr.original_advice)}">${qr.original_eligible ? '可申原创' : esc(qr.original_advice.slice(0, 16))}</span>`);
    if (qr.freshness_warning) qTags.push(`<span class="tag tag-orange" title="${esc(qr.freshness_warning)}">⚠ 核对时效</span>`);
    if (qr.punctuation_fixes) qTags.push(`<span class="tag tag-blue">标点纠错 ${qr.punctuation_fixes}</span>`);
    if (qr.deep_source_chars) qTags.push(`<span class="tag tag-purple">深采原文 ${qr.deep_source_chars}字</span>`);
    if (qr.deep_polished) qTags.push(`<span class="tag tag-green">二轮去AI味</span>`);
    return `
    <div class="panel" style="margin-bottom:0;display:flex;flex-direction:column;gap:8px">
      ${coverSrc ? `<div class="draft-cover-wrap ${isSubRole ? 'is-square' : ''}" onclick="window.open('${escAttr(d.preview_file || coverSrc)}','_blank')" title="点击打开完整排版预览"><img src="${esc(coverSrc)}" loading="lazy" alt="${isSubRole ? '500×500 方封' : '900×383 横封'}" onerror="this.parentElement.remove()"></div>` : ''}
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
        <div style="display:flex;gap:5px;align-items:center;flex-wrap:wrap">
          <span class="tag tag-blue">${esc(d.account_name || '公众号')}</span>
          <span class="tag ${isSubRole?'tag-purple':''}">${isSubRole?'次条 · 方封':'头条 · 横封'}</span>
          <span class="tag">${esc(formatDraftDateLabel(dDate, todayStr))}</span>
          ${isHistory && d.status === 'pending' ? '<span class="tag tag-orange">往期未用</span>' : ''}
        </div>
        <span class="tag ${statusCls}">${esc(statusText)}</span>
      </div>
      <div style="font-size:15px;font-weight:700;line-height:1.42;color:var(--text)">${esc(d.title)}</div>
      ${d.digest ? `<div style="font-size:12.5px;color:var(--text-2);line-height:1.5">${esc(d.digest)}</div>` : ''}
      ${qTags.length ? `<div style="display:flex;gap:5px;flex-wrap:wrap">${qTags.join('')}</div>` : ''}
      ${comments.length ? `
        <details style="background:var(--surface-soft);border:1px solid var(--line);border-radius:10px;padding:7px 10px;font-size:12px;color:var(--text-2)">
          <summary style="cursor:pointer;font-weight:600;color:var(--text)">配套 ${comments.length} 条作者互动评论（点击展开）</summary>
          <div style="margin-top:6px;display:flex;flex-direction:column;gap:5px">
            ${comments.slice(0, 4).map((c, idx) => `<div style="line-height:1.5"><b>${idx+1}.</b> ${esc(c)}</div>`).join('')}
          </div>
        </details>` : ''}
      ${cands.length > 1 ? `
        <div class="title-cands-box">
          <div style="font-size:11px;font-weight:700;color:var(--text-3)">备选标题（点击一键切换主标题并重绘封面）：</div>
          ${cands.slice(0, 5).map(c => {
            const active = c.title === d.title;
            return `<button type="button" class="title-cand-btn ${active ? 'active' : ''}" onclick="applyDraftTitle(${d.id}, '${escAttr(c.title)}')">
              <span class="title-cand-tag">${esc(c.formula || '备选')}</span>
              <span>${esc(c.title)}</span>
            </button>`;
          }).join('')}
        </div>` : ''}
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;font-size:11.5px;color:var(--text-3)">
        <span>生成于 ${esc(d.created_at || '')}${d.updated_at && d.updated_at !== d.created_at ? ` · 更新 ${esc(d.updated_at.slice(5, 16))}` : ''}</span>
        <select class="draft-theme-select" title="一键切换或随机抽取杂志排版框架并重绘封面" onchange="quickSwitchDraftTheme(${d.id}, this.value)">
          ${getThemeOptionsHtml(d.theme_style || 'coral_warm', true)}
        </select>
      </div>
      ${d.recipe_note ? `<div style="font-size:11.5px;color:var(--text-3);background:var(--surface-soft);padding:6px 9px;border-radius:8px;border:1px solid var(--line)">${esc(d.recipe_note)}</div>` : ''}
      ${d.error_msg ? `<div style="font-size:12px;color:var(--red)">${esc(d.error_msg)}</div>` : ''}
      <div class="form-row draft-actions" style="margin-top:auto;padding-top:4px;gap:6px">
        ${(d.preview_file || !window.STATIC_SNAPSHOT_MODE) ? `<a class="btn btn-sm btn-soft" href="${esc(window.STATIC_SNAPSHOT_MODE ? d.preview_file : `/api/drafts/${d.id}/preview`)}" target="_blank">打开预览</a>` : ''}
        <button class="btn btn-sm btn-soft" onclick="openEditDraftModal(${d.id})">改内容</button>
        <button class="btn btn-sm btn-soft" onclick="openRegenerateModal(${d.id})">重新生成</button>
        <button class="btn btn-sm btn-primary" onclick="pushDraft(${d.id})">推送到草稿箱</button>
        <button class="btn btn-sm btn-danger-soft" style="margin-left:auto" onclick="deleteDraftItem(${d.id}, '${escAttr(d.title)}')">删除</button>
      </div>
    </div>`;
  }).join('')}</div>`;
}

async function applyDraftTitle(draftId, newTitle) {
  const d = STATE.drafts.find(x => x.id === draftId);
  if (!d || d.title === newTitle) return;
  try {
    showToast('正在切换主标题并重绘 900×383 封面…');
    await api(`/api/drafts/${draftId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        title: newTitle,
        digest: d.digest || '',
        markdown: d.markdown || '',
        theme_style: d.theme_style || 'ocean_blue',
      }),
    });
    await loadDrafts();
    showToast('已切换标题并刷新预览与封面');
  } catch (e) {
    showToast('切换失败：' + e.message);
  }
}

async function quickSwitchDraftTheme(draftId, newTheme) {
  const d = STATE.drafts.find(x => x.id === draftId);
  if (!d) return;
  try {
    showToast('正在切换杂志主题并重绘封面…');
    await api(`/api/drafts/${draftId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        title: d.title || '',
        digest: d.digest || '',
        markdown: d.markdown || '',
        theme_style: newTheme,
      }),
    });
    await loadDrafts();
    showToast('已更新杂志排版与 900×383 封面');
  } catch (e) {
    showToast('切换主题失败：' + e.message);
  }
}

function openEditDraftModal(id) {
  const d = STATE.drafts.find(x => x.id === id);
  if (!d) return showToast('未找到该草稿');
  openModal(`编辑草稿内容：${d.account_name}`, `
    <div style="display:flex;flex-direction:column;gap:11px">
      <label style="font-size:12.5px;font-weight:600">文章标题
        <input id="editDraftTitle" class="input" style="margin-top:4px" value="${esc(d.title || '')}">
      </label>
      <div class="grid-2" style="gap:10px">
        <label style="font-size:12.5px;font-weight:600">摘要 / 导语
          <input id="editDraftDigest" class="input" style="margin-top:4px" value="${esc(d.digest || '')}">
        </label>
        <label style="font-size:12.5px;font-weight:600">杂志排版主题（浅/深双模式安全色）
          <select id="editDraftTheme" class="select" style="margin-top:4px">
            ${getThemeOptionsHtml(d.theme_style || 'ocean_blue')}
          </select>
        </label>
      </div>
      <label style="font-size:12.5px;font-weight:600">正文（Markdown）
        <textarea id="editDraftMd" class="textarea" rows="12" style="margin-top:4px;font-family:monospace;font-size:12.5px;line-height:1.55">${esc(d.markdown || '')}</textarea>
      </label>
    </div>
  `, `
    <button class="btn btn-soft" onclick="closeModal()">取消</button>
    <button class="btn btn-primary" onclick="submitEditDraft(${id})">保存并刷新预览</button>
  `);
}

async function submitEditDraft(id) {
  const title = (document.getElementById('editDraftTitle')?.value || '').trim();
  const markdown = document.getElementById('editDraftMd')?.value || '';
  if (!title || !markdown.trim()) return showToast('标题和正文不能为空');
  try {
    await api(`/api/drafts/${id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        title,
        digest: (document.getElementById('editDraftDigest')?.value || '').trim(),
        markdown,
        theme_style: document.getElementById('editDraftTheme')?.value || 'ocean_blue',
      }),
    });
    closeModal();
    await loadDrafts();
    showToast('已保存修改并更新预览页');
  } catch (e) {
    showToast('保存失败：' + e.message);
  }
}

function openRegenerateModal(id) {
  const d = STATE.drafts.find(x => x.id === id);
  if (!d) return showToast('未找到该草稿');
  openModal(`重新生成草稿：${d.account_name}`, `
    <div style="display:flex;flex-direction:column;gap:12px">
      <div style="font-size:13px;font-weight:600;color:var(--text);line-height:1.45">原稿：《${esc(d.title)}》</div>
      <div style="font-size:12px;color:var(--text-3)">将基于原关联热点（若原热点已过期则基于当前稿件要点）原地重写标题、导语与正文，并刷新本地预览文件。</div>
      <label style="font-size:12.5px;font-weight:600">新切入角度（可选）
        <input id="regenAngle" class="input" style="margin-top:5px" placeholder="例如：反常识切入 / 两本账单对比 / 故事细节开场">
      </label>
      <label style="font-size:12.5px;font-weight:600">改写补充要求（可选）
        <textarea id="regenNote" class="textarea" rows="3" style="margin-top:5px" placeholder="例如：前三句更抓人，减少说教，多举具体生活数字…"></textarea>
      </label>
      <label style="display:flex;align-items:center;gap:8px;font-size:12.5px;cursor:pointer">
        <input id="regenPush" type="checkbox"> 生成后同时推送到草稿箱（演练模式下仅更新预览）
      </label>
    </div>
  `, `
    <button class="btn btn-soft" onclick="closeModal()">取消</button>
    <button class="btn btn-primary" onclick="submitRegenerateDraft(${id})">立即重新生成</button>
  `);
}

async function submitRegenerateDraft(id) {
  const body = {
    cooking_angle: (document.getElementById('regenAngle')?.value || '').trim(),
    chef_note: (document.getElementById('regenNote')?.value || '').trim(),
    push_to_draft_box: !!document.getElementById('regenPush')?.checked,
  };
  closeModal();
  showToast('正在重新生成稿件并更新预览…');
  try {
    const res = await api(`/api/drafts/${id}/regenerate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    await loadDrafts();
    showToast(res.status === 'failed' ? ('生成成功但推送失败：' + res.error_msg) : '已重新生成并刷新预览');
  } catch (e) {
    showToast('重新生成失败：' + e.message);
  }
}

async function deleteDraftItem(id, title) {
  if (!confirm(`确定删除草稿「${title}」吗？\n删除后将同时清理对应的本地预览文件。`)) return;
  try {
    await api(`/api/drafts/${id}`, { method: 'DELETE' });
    await loadDrafts();
    showToast('已删除草稿');
  } catch (e) {
    showToast('删除失败：' + e.message);
  }
}

async function pushDraft(id) {
  try {
    const res = await api(`/api/drafts/${id}/push`, { method: 'POST' });
    showToast(res.status === 'failed' ? ('推送失败：' + (res.error_msg || '未知错误')) : (res.is_dry_run ? '演练模式：已生成本地草稿预览' : '已写入公众号草稿箱'));
    await loadDrafts();
  } catch (e) { showToast('推送失败：' + e.message); }
}

function renderAccounts() {
  const box = document.getElementById('accountsContainer');
  if (!STATE.accounts.length) {
    box.innerHTML = '<div class="panel empty-state">暂无公众号账号，请点击右上角新增。</div>';
    return;
  }
  box.innerHTML = `<div class="grid-auto">${STATE.accounts.map(a => `
    <div class="panel" style="margin-bottom:0;display:flex;flex-direction:column">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px">
        <div style="font-size:15px;font-weight:700">${esc(a.name)}</div>
        <span class="tag ${a.is_verified ? 'tag-green' : 'tag-orange'}">${a.is_verified ? '已认证 API' : '未认证 导入'}</span>
      </div>
      <div style="font-size:12.5px;color:var(--text-2);margin-top:6px;line-height:1.5">${esc(a.persona || '通用矩阵号')}</div>
      ${a.audience_profile || a.region_focus ? `<div style="font-size:11.5px;color:var(--text-2);background:var(--surface-soft);border:1px solid var(--line);border-radius:8px;padding:6px 9px;margin-top:8px;line-height:1.45">${a.region_focus ? `<b>地域：</b>${esc(a.region_focus)} ` : ''}${a.audience_profile ? `<b>倾向：</b>${esc(a.audience_profile)}` : ''}</div>` : ''}
      <div style="display:flex;gap:5px;flex-wrap:wrap;margin-top:10px">
        <span class="tag tag-blue">${esc((getThemeMap()[a.theme_color] || a.theme_color || 'ocean_blue').split('（')[0])}</span>
        <span class="tag">${esc(a.platform_pool || '知乎')}</span>
        <span class="tag ${a.sub_enabled!==false ? 'tag-purple' : ''}">${a.sub_enabled!==false ? `主+副稿(${esc(a.sub_category || '地域类别')})` : '仅主稿'}</span>
        ${a.prompt_template ? '<span class="tag tag-green">已配提示词</span>' : ''}
        ${a.style_samples ? '<span class="tag tag-green">已配风格样文</span>' : ''}
      </div>
      <div class="acct-actions-primary">
        <button class="btn btn-sm btn-soft" onclick="viewAccountDrafts(${a.id})">查看草稿箱</button>
        <button class="btn btn-sm btn-primary" onclick="oneClickGenerate(${a.id}, '${escAttr(a.name)}')">一键生成</button>
        <button class="btn btn-sm btn-soft" onclick="openAccountStrategyModal(${a.id})" title="设置提示词、群体倾向、主稿与副稿规则">设置</button>
      </div>
      <div class="acct-actions-sub">
        <button class="btn btn-xs btn-soft" onclick="openAccountModal(${a.id})">基础信息 / AppID</button>
        <button class="btn btn-xs btn-danger-soft" onclick="removeAccount(${a.id}, '${escAttr(a.name)}')">删除</button>
      </div>
    </div>
  `).join('')}</div>`;
}

function viewAccountDrafts(accountId) {
  const sel = document.getElementById('draftAccountFilter');
  if (sel) sel.value = String(accountId);
  STATE.draftScope = 'all';
  STATE.draftDate = '';
  document.querySelectorAll('#draftScopeToggle .seg-btn').forEach(b => b.classList.toggle('active', b.dataset.scope === 'all'));
  switchTab('drafts');
}

async function oneClickGenerate(accountId, name) {
  const a = STATE.accounts.find(x => x.id === accountId);
  const subHint = a && a.sub_enabled !== false ? `（主稿 + 副稿：${a.sub_category || '地域类别'}）` : '（主稿）';
  const eng = STATE.status?.writer_engine || 'agy';
  showToast(`正在为「${name}」一键生成${subHint}…${eng==='agy' ? '（约 1～3 分钟）' : ''}`);
  try {
    const res = await api(`/api/accounts/${accountId}/one-click-generate`, { method: 'POST' });
    await loadDrafts();
    viewAccountDrafts(accountId);
    if ((res.failed_count ?? 0) > 0) {
      const errLines = (res.failed || []).map(f => `• ${f.role==='sub'?'副稿':'主稿'}：${f.error}`).join('\n');
      openModal(`「${name}」一键生成部分失败`, `<div style="font-size:13px;line-height:1.65;color:var(--red);white-space:pre-wrap">${esc(errLines)}</div>`, `<button class="btn btn-primary" onclick="closeModal()">知道了</button>`);
    } else {
      showToast(`「${name}」已生成 ${res.success_count ?? 0} 篇草稿${subHint}`);
    }
  } catch (e) {
    openModal('一键生成失败', `<div style="font-size:13px;color:var(--red);white-space:pre-wrap">${esc(e.message)}</div>`, `<button class="btn btn-primary" onclick="closeModal()">知道了</button>`);
  }
}

function openAccountStrategyModal(accountId) {
  const a = STATE.accounts.find(x => x.id === accountId);
  if (!a) return;
  const subCats = ['地域类别', '社会民生', '消费生活', '科技趋势', '职场商业', '家庭教育', '婚恋关系'];
  openModal(`生成策略与人群倾向设置：${a.name}`, `
    <div style="display:flex;flex-direction:column;gap:12px">
      <div class="grid-2" style="gap:10px">
        <label style="font-size:12.5px;font-weight:600">地域倾向（副稿优先抓取该地域内容）
          <input id="stratRegion" class="input" style="margin-top:4px" placeholder="例如：江浙沪 / 广东 / 北京 / 川渝 / 全国" value="${esc(a.region_focus || '')}">
        </label>
        <label style="font-size:12.5px;font-weight:600">粉丝群体倾向
          <input id="stratAudience" class="input" style="margin-top:4px" placeholder="例如：女性居多，江浙沪白领，重性价比" value="${esc(a.audience_profile || '')}">
        </label>
      </div>
      <label style="font-size:12.5px;font-weight:600">自定义生成提示词（高优先级执行，可留空）
        <textarea id="stratPrompt" class="textarea" rows="3" style="margin-top:4px" placeholder="例如：语气像闺蜜聊天，多用短句和生活细节数字，不要说教；结尾留一个江浙沪本地读者容易互动的问题…">${esc(a.prompt_template || '')}</textarea>
      </label>
      <label style="font-size:12.5px;font-weight:600">本号风格参考样文（贴 1–3 篇你喜欢的爆文/范文片段，AI 只学句长与口吻，严禁照抄旧事）
        <textarea id="stratStyleSamples" class="textarea" rows="4" style="margin-top:4px" placeholder="把该号历史高完读文章的开头、过渡段或代表性段落粘在这里（最多约 1800 字）…">${esc(a.style_samples || '')}</textarea>
      </label>
      <div class="panel" style="margin:0;padding:12px 14px;background:var(--surface-soft)">
        <div style="font-size:12.5px;font-weight:700;margin-bottom:8px">一键生成规则（主稿 + 副稿）</div>
        <label style="font-size:12px;font-weight:600;display:block;margin-bottom:10px">主稿策略
          <input id="stratMainRule" class="input" style="margin-top:4px" value="${esc(a.main_article_rule || '正常采集热点新闻深度改写')}">
        </label>
        <label style="display:flex;align-items:center;gap:8px;font-size:12.5px;font-weight:600;margin-bottom:8px;cursor:pointer">
          <input id="stratSubEnabled" type="checkbox" ${a.sub_enabled !== false ? 'checked' : ''}> 一键生成时同时产出副稿
        </label>
        <div class="grid-2" style="gap:10px">
          <label style="font-size:12px;font-weight:600">副稿内容类别
            <select id="stratSubCat" class="select" style="margin-top:4px">
              ${subCats.map(c => `<option value="${c}" ${(a.sub_category||'地域类别')===c?'selected':''}>${c}</option>`).join('')}
            </select>
          </label>
          <label style="font-size:12px;font-weight:600">副稿策略说明
            <input id="stratSubRule" class="input" style="margin-top:4px" value="${esc(a.sub_article_rule || '结合本号地域倾向抓取本地生活或地域话题生成副稿')}">
          </label>
        </div>
      </div>
    </div>
  `, `
    <button class="btn btn-soft" onclick="closeModal()">取消</button>
    <button class="btn btn-primary" onclick="submitAccountStrategy(${a.id})">保存策略</button>
  `);
}

async function submitAccountStrategy(accountId) {
  const a = STATE.accounts.find(x => x.id === accountId);
  if (!a) return;
  const payload = {
    name: a.name,
    platform_pool: a.platform_pool || '知乎',
    appid: a.appid || '',
    secret: a.secret || '',
    is_verified: !!a.is_verified,
    persona: a.persona || '',
    preferred_themes: a.preferred_themes || [],
    theme_color: a.theme_color || 'ocean_blue',
    cover_path: a.cover_path || 'assets/default_cover.jpg',
    enabled: a.enabled !== false,
    region_focus: (document.getElementById('stratRegion')?.value || '').trim(),
    audience_profile: (document.getElementById('stratAudience')?.value || '').trim(),
    prompt_template: (document.getElementById('stratPrompt')?.value || '').trim(),
    style_samples: (document.getElementById('stratStyleSamples')?.value || '').trim(),
    main_article_rule: (document.getElementById('stratMainRule')?.value || '').trim() || '正常采集热点新闻深度改写',
    sub_enabled: !!document.getElementById('stratSubEnabled')?.checked,
    sub_category: document.getElementById('stratSubCat')?.value || '地域类别',
    sub_article_rule: (document.getElementById('stratSubRule')?.value || '').trim() || '结合本号地域倾向抓取本地生活或地域话题生成副稿',
  };
  try {
    await api(`/api/accounts/${accountId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    closeModal();
    await loadAccounts();
    renderAccounts();
    showToast(`已保存「${a.name}」的生成策略与人群倾向`);
  } catch (e) {
    showToast('保存失败：' + e.message);
  }
}

function openAccountModal(accountId = null) {
  const a = accountId ? STATE.accounts.find(x => x.id === accountId) : null;
  const themesStr = a && Array.isArray(a.preferred_themes) ? a.preferred_themes.join(', ') : '';
  openModal(a ? `编辑公众号：${a.name}` : '新增旗下公众号', `
    <div style="display:flex;flex-direction:column;gap:10px">
      <div class="grid-2" style="gap:10px">
        <label style="font-size:12.5px;font-weight:600">账号名称<input id="acctName" class="input" style="margin-top:4px" value="${esc(a?.name || '')}"></label>
        <label style="font-size:12.5px;font-weight:600">关联热点池
          <select id="acctPool" class="select" style="margin-top:4px">
            ${['知乎','小红书','抖音','微博','头条百度新浪'].map(p => `<option value="${p}" ${a?.platform_pool===p?'selected':''}>${p}</option>`).join('')}
          </select>
        </label>
      </div>
      <div class="grid-2" style="gap:10px">
        <label style="font-size:12.5px;font-weight:600">AppID（可选）<input id="acctAppId" class="input" style="margin-top:4px" value="${esc(a?.appid || '')}"></label>
        <label style="font-size:12.5px;font-weight:600">AppSecret（可选）<input id="acctSecret" type="password" class="input" style="margin-top:4px" value="${esc(a?.secret || '')}"></label>
      </div>
      <label style="font-size:12.5px;font-weight:600">偏好母题（逗号分隔）<input id="acctThemes" class="input" style="margin-top:4px" placeholder="例如：民生, 养老, 影视怀旧" value="${esc(themesStr)}"></label>
      <label style="font-size:12.5px;font-weight:600">定位/人设<textarea id="acctPersona" class="textarea" rows="2" style="margin-top:4px" placeholder="例如：深耕职场效率与商业观察">${esc(a?.persona || '')}</textarea></label>
      <div class="grid-2" style="gap:10px;align-items:end">
        <label style="font-size:12.5px;font-weight:600">默认杂志排版主题（10 套双模式安全色）
          <select id="acctTheme" class="select" style="margin-top:4px">
            ${getThemeOptionsHtml(a?.theme_color || 'ocean_blue')}
          </select>
        </label>
        <label style="display:flex;align-items:center;gap:8px;padding:9px 11px;border:1px solid var(--line);border-radius:10px;cursor:pointer;font-size:12.5px;font-weight:600">
          <input id="acctVerified" type="checkbox" ${a?.is_verified ? 'checked' : ''}> 已完成微信年审认证（可调官方接口）
        </label>
      </div>
    </div>
  `, `
    <button class="btn btn-soft" onclick="closeModal()">取消</button>
    <button class="btn btn-primary" onclick="submitAccount(${a ? a.id : 'null'})">保存账号</button>
  `);
}

async function submitAccount(accountId) {
  const name = (document.getElementById('acctName')?.value || '').trim();
  if (!name) return showToast('请输入账号名称');
  const existingAcct = accountId ? STATE.accounts.find(x => x.id === accountId) : null;
  const payload = {
    name,
    platform_pool: document.getElementById('acctPool')?.value || '知乎',
    appid: (document.getElementById('acctAppId')?.value || '').trim(),
    secret: (document.getElementById('acctSecret')?.value || '').trim(),
    is_verified: !!document.getElementById('acctVerified')?.checked,
    preferred_themes: (document.getElementById('acctThemes')?.value || '').trim(),
    persona: (document.getElementById('acctPersona')?.value || '').trim(),
    theme_color: document.getElementById('acctTheme')?.value || 'ocean_blue',
    prompt_template: existingAcct?.prompt_template || '',
    style_samples: existingAcct?.style_samples || '',
    audience_profile: existingAcct?.audience_profile || '',
    region_focus: existingAcct?.region_focus || '',
    main_article_rule: existingAcct?.main_article_rule || '正常采集热点新闻深度改写',
    sub_enabled: existingAcct ? existingAcct.sub_enabled !== false : true,
    sub_category: existingAcct?.sub_category || '地域类别',
    sub_article_rule: existingAcct?.sub_article_rule || '结合本号地域倾向抓取本地生活或地域话题生成副稿',
  };
  try {
    await api(accountId ? `/api/accounts/${accountId}` : '/api/accounts', {
      method: accountId ? 'PUT' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    closeModal();
    await loadAccounts();
    renderAccounts();
    showToast(accountId ? '公众号已更新' : '公众号已添加');
  } catch (e) { showToast('保存失败：' + e.message); }
}

async function removeAccount(id, name) {
  if (!confirm(`确定删除公众号「${name}」吗？`)) return;
  try {
    await api(`/api/accounts/${id}`, { method: 'DELETE' });
    await loadAccounts();
    renderAccounts();
    showToast('已删除账号');
  } catch (e) { showToast('删除失败：' + e.message); }
}

function openSettingsModal() {
  const st = STATE.status || {};
  const eng = st.writer_engine || 'agy';
  openModal('系统与写作引擎设置', `
    <div style="display:flex;flex-direction:column;gap:12px">
      <div class="panel" style="padding:12px 14px;margin:0;background:var(--surface-soft)">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px">
          <div style="font-size:12.5px;font-weight:700">写作引擎选择</div>
          <span class="tag ${st.agy_installed?'tag-green':'tag-orange'}">${st.agy_installed ? 'agy CLI 已安装' : 'agy CLI 未安装'}</span>
        </div>
        <select id="setWriterEngine" class="select">
          <option value="agy" ${eng==='agy'?'selected':''}>Antigravity CLI (agy) — 直接走订阅额度，无需 API Key</option>
          <option value="gemini" ${eng==='gemini'?'selected':''}>Gemini API Key — 按量或 AI Studio 免费额度</option>
          <option value="local" ${eng==='local'?'selected':''}>本地纯规则模板（离线快速占位）</option>
        </select>
        <div style="display:flex;gap:8px;align-items:center;margin-top:8px">
          <input id="setAgyModel" class="input" style="flex:1" value="${esc(st.agy_model || '')}" placeholder="agy 可选指定模型（留空使用 CLI 默认模型）">
          <button type="button" class="btn btn-sm btn-soft" onclick="testAgyEngine()">测试 agy 连通</button>
        </div>
        <div id="agyTestResult" style="font-size:11.5px;color:var(--text-3);margin-top:6px">${st.agy_installed ? `路径：${esc(st.agy_path)}（首次使用若提示未登录，请在 PowerShell 执行一次 agy）` : '请先安装 Antigravity CLI'}</div>
      </div>

      <div class="panel" style="padding:12px 14px;margin:0;background:var(--surface-soft)">
        <label style="display:flex;align-items:center;gap:10px;cursor:pointer;font-size:13px">
          <input id="setSchedEnabled" type="checkbox" ${st.scheduler_enabled ? 'checked' : ''}>
          <div>
            <div style="font-weight:700">开启定时自动更新全网热榜</div>
            <div style="font-size:11.5px;color:var(--text-3)">开启后「预计自动更新时间」会实时倒计时</div>
          </div>
        </label>
        <label style="font-size:12px;font-weight:600;display:block;margin-top:8px">自动更新整点（逗号分隔 0-23，例如 8,12,18 或 0,4,8,12,16,20）
          <input id="setCronHours" class="input" style="margin-top:4px" value="${esc(st.fetch_cron_hours || '8,12,18')}">
        </label>
      </div>

      <label style="display:flex;align-items:center;gap:10px;padding:11px 13px;border:1px solid var(--line);border-radius:12px;background:var(--surface-soft);cursor:pointer;font-size:13px">
        <input id="setDryRun" type="checkbox" ${st.dry_run ? 'checked' : ''}>
        <div>
          <div style="font-weight:700">开启安全演练模式（Dry-Run）</div>
          <div style="font-size:11.5px;color:var(--text-3)">关闭后才会真实调用微信草稿箱 API（严禁自动群发）</div>
        </div>
      </label>
      <label style="font-size:12.5px;font-weight:600">Gemini API Key（仅切到 Gemini API 引擎时需要，留空不修改）
        <input id="setGeminiKey" type="password" class="input" style="margin-top:5px" placeholder="${st.gemini_configured ? '已配置密钥（输入新值可覆盖）' : 'AIzaSy...'}">
      </label>
      <label style="font-size:12.5px;font-weight:600">微信 API 转发地址（WECHAT_API_BASE）
        <input id="setWxBase" class="input" style="margin-top:5px" value="${esc(st.wechat_api_base || 'https://api.weixin.qq.com')}">
      </label>
    </div>
  `, `
    <button class="btn btn-soft" onclick="closeModal()">取消</button>
    <button class="btn btn-primary" onclick="submitSettings()">保存设置</button>
  `);
}

async function testAgyEngine() {
  const out = document.getElementById('agyTestResult');
  if (out) out.textContent = '正在测试 Antigravity CLI (agy) 订阅连通性…';
  try {
    const res = await api('/api/system/test-agy', { method: 'POST' });
    if (res.ok) {
      if (out) out.innerHTML = `<span style="color:var(--green);font-weight:600">✓ agy 连通正常</span>（耗时 ${Number(res.duration_seconds||0).toFixed(1)}s，返回：${esc(res.response || 'OK')}）`;
    } else {
      if (out) out.innerHTML = `<span style="color:var(--red);font-weight:600">✗ ${esc(res.error || '测试失败')}</span>`;
    }
  } catch (e) {
    if (out) out.innerHTML = `<span style="color:var(--red);font-weight:600">✗ ${esc(e.message)}</span>`;
  }
}

async function submitSettings() {
  const body = {
    dry_run: !!document.getElementById('setDryRun')?.checked,
    wechat_api_base: (document.getElementById('setWxBase')?.value || '').trim(),
    writer_engine: document.getElementById('setWriterEngine')?.value || 'agy',
    agy_model: (document.getElementById('setAgyModel')?.value || '').trim(),
    scheduler_enabled: !!document.getElementById('setSchedEnabled')?.checked,
    fetch_cron_hours: (document.getElementById('setCronHours')?.value || '8,12,18').trim(),
  };
  const gKey = (document.getElementById('setGeminiKey')?.value || '').trim();
  if (gKey) body.gemini_api_key = gKey;
  try {
    await api('/api/system/settings', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    closeModal();
    await loadStatus();
    showToast('设置已保存并立即生效');
  } catch (e) { showToast('保存失败：' + e.message); }
}

async function boot() {
  restoreSidebarState();
  document.querySelectorAll('#viewModeToggle .seg-btn').forEach(b => b.classList.toggle('active', b.dataset.mode === STATE.viewMode));
  document.querySelectorAll('#mModeTabs .m-tab-link').forEach(b => b.classList.toggle('active', b.dataset.mode === STATE.viewMode));
  syncMobileHeader();
  await Promise.all([loadStatus(), loadAccounts(), loadTopics(), loadDrafts(), ensureBenchmarkArticlesLoaded(true)]);
  if (typeof refreshApiMonitorBadge === 'function') refreshApiMonitorBadge();
  setInterval(renderAutoRefreshPill, 30000);
}
boot();
