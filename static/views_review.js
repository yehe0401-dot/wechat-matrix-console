/* 本号矩阵复盘 & 对标账号复盘 */

let LAST_DIAGNOSTIC = null;

async function loadAnalytics() {
  const box = document.getElementById('analyticsContainer');
  const days = document.getElementById('analyticsDays')?.value || 30;
  const acctId = document.getElementById('analyticsAccount')?.value || '';
  box.innerHTML = '<div class="empty-state">正在汇总本号留存与完读数据…</div>';
  try {
    const qs = `days=${days}${acctId ? `&account_id=${encodeURIComponent(acctId)}` : ''}`;
    const data = await api(`/api/analytics/dashboard?${qs}`);
    const k = data.kpis || {};
    const ac = data.account_chart || {};
    const tc = data.theme_chart || {};
    const articles = data.top_articles || [];

    const pct = (v) => (v == null ? '—' : `${Number(v).toFixed(1)}%`);
    const num = (v) => (v == null ? '0' : Number(v).toLocaleString());

    const accRows = (ac.labels || []).map((name, i) => ({
      name,
      comp: Number((ac.completion_rates || [])[i] ?? 0),
      bounce: Number((ac.bounce_rates || [])[i] ?? 0),
      reads: Number((ac.reads || [])[i] ?? 0),
    }));

    const themeRows = (tc.labels || []).map((theme, i) => ({
      theme,
      comp: Number((tc.completion_rates || [])[i] ?? 0),
      bounce: Number((tc.bounce_rates || [])[i] ?? 0),
      avgReads: Number((tc.avg_reads || [])[i] ?? 0),
    }));

    const toneToTag = (tone) => {
      if (tone === 'emerald') return 'tag-green';
      if (tone === 'rose') return 'tag-red';
      if (tone === 'sky') return 'tag-blue';
      return 'tag-orange';
    };

    const diagHtml = LAST_DIAGNOSTIC && LAST_DIAGNOSTIC.overview ? `
      <div class="panel" style="background:linear-gradient(180deg,#f0f7ff,#fff);border-color:rgba(0,113,227,.18)">
        <div style="font-size:12px;font-weight:700;color:var(--accent);margin-bottom:5px">AI 复盘诊断（${esc(LAST_DIAGNOSTIC.mode === 'gemini' ? 'Gemini' : '本地规则分析')}）</div>
        <div style="font-size:13.5px;color:var(--text);line-height:1.55;margin-bottom:10px">${esc(LAST_DIAGNOSTIC.overview)}</div>
        <div class="grid-3">
          ${(LAST_DIAGNOSTIC.advices || []).map(ad => `
            <div style="padding:11px 12px;border-radius:12px;background:#fff;border:1px solid var(--line)">
              <span class="tag tag-blue">${esc(ad.tag || '建议')}</span>
              <div style="font-weight:700;font-size:13px;color:var(--text);margin:6px 0 4px">${esc(ad.headline || '')}</div>
              <div style="font-size:12px;color:var(--text-2);line-height:1.5">${esc(ad.detail || '')}</div>
            </div>
          `).join('')}
        </div>
      </div>
    ` : `
      <div class="panel" style="background:linear-gradient(180deg,#f0f7ff,#fff);border-color:rgba(0,113,227,.16);display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap">
        <div>
          <div style="font-size:12px;font-weight:700;color:var(--accent);margin-bottom:3px">矩阵编辑诊断提示</div>
          <div style="font-size:13px;color:var(--text);line-height:1.5">高完读率（≥62%）且低前屏跳出率（≤25%）说明开头与正文匹配度高；点击右侧“AI 诊断报告”可自动定位掉量稿件与高留存母题。</div>
        </div>
        <button class="btn btn-sm btn-primary" onclick="runDiagnosticReport()">生成 AI 诊断</button>
      </div>
    `;

    box.innerHTML = `
      <div class="summary-strip">
        <div class="metric-card">
          <div class="metric-label">累计阅读人次</div>
          <div class="metric-val">${num(k.total_reads)}</div>
          <div class="metric-sub">近 ${days} 天 · 共 ${num(k.total_articles)} 篇 · 净增 ${num(k.net_fans)} 粉</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">平均完读率（是否看完）</div>
          <div class="metric-val" style="color:var(--green)">${pct(k.avg_completion_rate)}</div>
          <div class="metric-sub up">优质 ${num(k.signature_count)} 篇 · 目标 ≥ 60%</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">前屏跳出率</div>
          <div class="metric-val" style="color:var(--orange)">${pct(k.avg_bounce_rate)}</div>
          <div class="metric-sub warn">高跳出预警 ${num(k.flop_count)} 篇</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">打开率 / 平均停留</div>
          <div class="metric-val">${pct(k.avg_open_rate)}</div>
          <div class="metric-sub">停留 ${Math.round(k.avg_read_sec || 0)} 秒 · 分享率 ${pct(k.share_rate)}</div>
        </div>
      </div>

      ${diagHtml}

      <div class="grid-2">
        <div class="panel">
          <div class="panel-head">
            <div><h3 class="panel-title">旗下账号留存排行</h3><div class="panel-sub">按完读率对比，识别哪个号读者真正看完</div></div>
          </div>
          ${accRows.length ? accRows.map(a => `
            <div class="bar-row bar-row-stat">
              <div style="font-weight:600;color:var(--text);overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(a.name)}</div>
              <div class="bar-track"><div class="bar-fill green" style="width:${Math.min(100, a.comp)}%"></div></div>
              <div style="text-align:right;font-variant-numeric:tabular-nums;color:var(--text-2)">完读 ${pct(a.comp)} / 跳 ${pct(a.bounce)}</div>
            </div>
          `).join('') : '<div class="empty-state">暂无账号统计数据</div>'}
        </div>

        <div class="panel">
          <div class="panel-head">
            <div><h3 class="panel-title">母题完读表现</h3><div class="panel-sub">哪类选题读者愿意看到底</div></div>
          </div>
          ${themeRows.length ? themeRows.map(t => `
            <div class="bar-row bar-row-stat">
              <div style="font-weight:600;color:var(--text);overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(t.theme)}</div>
              <div class="bar-track"><div class="bar-fill" style="width:${Math.min(100, t.comp)}%"></div></div>
              <div style="text-align:right;font-variant-numeric:tabular-nums;color:var(--text-2)">完读 ${pct(t.comp)} / ${num(t.avgReads)}</div>
            </div>
          `).join('') : '<div class="empty-state">暂无母题留存数据</div>'}
        </div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <div><h3 class="panel-title">近期发文留存明细</h3><div class="panel-sub">同时看打开率、完读率与跳出率，区分“高开高跳”和“口碑长尾爆文”</div></div>
        </div>
        <div class="table-scroll-hint">← 左右滑动查看更多列 →</div>
        <div class="table-scroll-wrap">
          <table class="data-table">
            <thead><tr><th>文章标题 / 日期</th><th>账号</th><th>母题</th><th>阅读</th><th>打开率</th><th>完读率</th><th>跳出率</th><th>停留</th><th>判定</th></tr></thead>
            <tbody>
              ${articles.length ? articles.map(r => `
                <tr>
                  <td style="max-width:300px">
                    <div style="font-weight:600;color:var(--text)">${esc(r.article_title || r.title || '')}</div>
                    <div style="font-size:11px;color:var(--text-3);margin-top:2px">${esc(r.stat_date || '')} · ${esc(r.data_source === 'api' ? '官方接口' : (r.data_source === 'import' ? '表格导入' : '演示'))}</div>
                  </td>
                  <td>${esc(r.account_name || '')}</td>
                  <td>${(Array.isArray(r.themes) ? r.themes : []).slice(0,2).map(tg => `<span class="tag tag-blue" style="margin-right:3px">${esc(tg)}</span>`).join('') || '<span class="tag">综合</span>'}</td>
                  <td style="font-variant-numeric:tabular-nums">${num(r.reads)}</td>
                  <td>${pct(r.open_rate)}</td>
                  <td><span class="tag ${Number(r.completion_rate||0)>=60?'tag-green':'tag-orange'}">${pct(r.completion_rate)}</span></td>
                  <td>${pct(r.bounce_rate)}</td>
                  <td>${Math.round(r.avg_read_sec || 0)}s</td>
                  <td><span class="tag ${toneToTag(r.verdict_tone)}">${esc(r.verdict_label || '稳健')}</span></td>
                </tr>
              `).join('') : '<tr><td colspan="9" class="empty-state">暂无文章明细</td></tr>'}
            </tbody>
          </table>
        </div>
      </div>
    `;
  } catch (e) {
    box.innerHTML = `<div class="panel empty-state">加载本号复盘失败：${esc(e.message)}</div>`;
  }
}

async function syncAnalytics() {
  const days = Number(document.getElementById('analyticsDays')?.value || 7);
  const acctVal = document.getElementById('analyticsAccount')?.value || '';
  try {
    showToast('正在同步已认证账号官方只读数据…');
    const res = await api('/api/analytics/sync-official', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ days: Math.min(15, days), account_id: acctVal ? Number(acctVal) : null }),
    });
    await loadAnalytics();
    if (typeof refreshApiMonitorBadge === 'function') refreshApiMonitorBadge();
    showToast(res.notice || `同步完成：成功 ${res.synced_accounts ?? 0} 个`);
  } catch (e) {
    showToast('同步失败：' + e.message);
  }
}

async function runDiagnosticReport() {
  const days = Number(document.getElementById('analyticsDays')?.value || 30);
  const acctVal = document.getElementById('analyticsAccount')?.value || '';
  try {
    showToast('正在生成矩阵留存诊断报告…');
    LAST_DIAGNOSTIC = await api('/api/analytics/report', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ days, account_id: acctVal ? Number(acctVal) : null }),
    });
    await loadAnalytics();
    showToast('诊断报告已生成');
  } catch (e) {
    showToast('生成诊断失败：' + e.message);
  }
}

function openAnalyticsImportModal() {
  const opts = (STATE.accounts || []).map(a => `<option value="${a.id}">${esc(a.name)}</option>`).join('');
  openModal('导入本号统计表（Excel / CSV）', `
    <div style="display:flex;flex-direction:column;gap:12px">
      <div style="font-size:12.5px;color:var(--text-2);line-height:1.55">适用于微信后台导出的 <b>.xlsx / .csv</b> 报表，自动识别日期、标题、阅读、打开率、完读率、跳出率、停留时长与净增粉丝。</div>
      <label style="font-size:12.5px;font-weight:600">归属公众号
        <select id="impAccountId" class="select" style="margin-top:5px">${opts}</select>
      </label>
      <label style="font-size:12.5px;font-weight:600">选择文件
        <input id="impFileInput" class="input" type="file" accept=".csv,.xlsx,.xlsm" style="margin-top:5px">
      </label>
    </div>
  `, `
    <button class="btn btn-soft" onclick="closeModal()">取消</button>
    <button class="btn btn-primary" onclick="submitAnalyticsImport()">开始导入</button>
  `);
}

async function submitAnalyticsImport() {
  const acctId = document.getElementById('impAccountId')?.value;
  const file = document.getElementById('impFileInput')?.files?.[0];
  if (!acctId || !file) return showToast('请选择公众号和文件');
  const fd = new FormData();
  fd.append('account_id', acctId);
  fd.append('file', file);
  try {
    showToast('正在解析导入表格…');
    const res = await fetch('/api/analytics/import', { method: 'POST', body: fd });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || '导入失败');
    closeModal();
    await loadAnalytics();
    showToast(`导入成功：写入 ${data.imported_rows ?? 0} 条记录`);
  } catch (e) {
    showToast('导入失败：' + e.message);
  }
}

/* ---------------- 对标账号复盘 (别人账号数据) ---------------- */
let BENCH_FILTER_ACCOUNT = '';

async function loadBenchmark(accountName = BENCH_FILTER_ACCOUNT) {
  BENCH_FILTER_ACCOUNT = accountName;
  const box = document.getElementById('benchmarkContainer');
  box.innerHTML = '<div class="empty-state">正在加载对标账号数据与爆款拆解…</div>';
  try {
    const q = accountName ? `?account_name=${encodeURIComponent(accountName)}` : '';
    const data = await api(`/api/benchmark/dashboard${q}`);
    const k = data.kpis || {};
    const accounts = data.accounts || [];
    const articles = data.articles || [];
    const gaps = data.theme_gaps || [];
    const formulas = data.title_formulas || [];

    box.innerHTML = `
      <div class="panel" style="background:linear-gradient(180deg,#f5f3ff,#fff);border-color:rgba(124,58,237,.18)">
        <div style="font-size:12px;font-weight:700;color:var(--purple);margin-bottom:6px">一键拆解别人公众号文章（支持真实 mp.weixin.qq.com/s/... 公开链接）</div>
        <div class="form-row">
          <input id="benchUrlInput" class="input bench-url-input" placeholder="粘贴公众号公开文章链接，自动提取标题公式、开头钩子与结构骨架…">
          <button class="btn btn-dark" onclick="parseBenchmarkUrl()">立即拆解入库</button>
        </div>
      </div>

      <div class="summary-strip">
        <div class="metric-card">
          <div class="metric-label">追踪对标账号</div>
          <div class="metric-val">${k.tracked_accounts ?? accounts.length}</div>
          <div class="metric-sub">覆盖多赛道头部对标</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">已拆解爆文样本</div>
          <div class="metric-val" style="color:var(--purple)">${k.sample_articles ?? articles.length}</div>
          <div class="metric-sub">10w+ 样本 ${k.hit_100k_count ?? 0} 篇</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">10w+ 占比</div>
          <div class="metric-val" style="color:var(--green)">${k.hit_rate != null ? Number(k.hit_rate).toFixed(0) + '%' : '—'}</div>
          <div class="metric-sub">平均赞看比 ${k.avg_like_rate ?? 0}%</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">对标均读</div>
          <div class="metric-val">${Number(k.avg_reads || 0).toLocaleString()}</div>
          <div class="metric-sub">点击下方账号卡片单独复盘</div>
        </div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <div><h3 class="panel-title">对标账号库</h3><div class="panel-sub">点击某账号只看它的爆款与风格规律</div></div>
          ${BENCH_FILTER_ACCOUNT ? `<button class="btn btn-xs btn-soft" onclick="loadBenchmark('')">显示全部对标账号</button>` : ''}
        </div>
        <div class="grid-auto">
          ${accounts.map(a => {
            const name = a.name || a.account_name || '';
            const active = BENCH_FILTER_ACCOUNT === name;
            return `
            <div onclick="loadBenchmark('${escAttr(name)}')" style="cursor:pointer;padding:13px 14px;border-radius:14px;border:1px solid ${active?'var(--purple)':'var(--line)'};background:${active?'var(--purple-soft)':'var(--surface-soft)'}">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px">
                <div style="font-weight:700;font-size:14px;color:var(--text)">${esc(name)}</div>
                <span class="tag tag-purple">${esc(a.niche || a.category || '综合')}</span>
              </div>
              <div style="font-size:12px;color:var(--text-2);margin-top:5px;line-height:1.45">${esc(a.note || a.target_audience || '高传播对标样本')}</div>
              <div style="display:flex;gap:12px;margin-top:8px;font-size:11.5px;color:var(--text-3)">
                <span>样本 ${a.article_count ?? 0} 篇</span>
                <span>均读 ${Number(a.avg_reads || 0).toLocaleString()}</span>
                <span>爆文率 ${Number(a.hit_rate || 0).toFixed(0)}%</span>
              </div>
            </div>`;
          }).join('')}
        </div>
      </div>

      <div class="grid-2">
        <div class="panel">
          <div class="panel-head"><h3 class="panel-title">对标 vs 本号 母题缺口对比</h3></div>
          ${gaps.length ? gaps.map(g => `
            <div style="margin-bottom:10px">
              <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:4px;gap:8px">
                <span style="font-weight:600">#${esc(g.theme)} <span class="tag ${g.our_covered?'tag-green':'tag-orange'}" style="margin-left:4px">${g.our_covered?'本号已覆盖':'待补缺口'}</span></span>
                <span style="color:var(--text-2)">对标 ${g.rival_hits || 0} 篇 · 均读 ${Number(g.rival_avg_reads||0).toLocaleString()} · 本号完读 ${g.own_completion_rate!=null?Number(g.own_completion_rate).toFixed(1)+'%':'—'}</span>
              </div>
              <div class="bar-track"><div class="bar-fill ${g.our_covered?'green':'purple'}" style="width:${Math.min(100, (g.rival_hits || 1) * 28)}%"></div></div>
            </div>
          `).join('') : '<div class="empty-state">暂无母题缺口对比数据</div>'}
        </div>

        <div class="panel">
          <div class="panel-head"><h3 class="panel-title">高频爆款标题公式</h3></div>
          ${formulas.length ? formulas.map(f => `
            <div class="bar-row bar-row-formula">
              <div style="font-weight:600;color:var(--text);overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc(f.formula)}">${esc(f.formula)}</div>
              <div class="bar-track"><div class="bar-fill orange" style="width:${Math.min(100, (f.count || 1) * 32)}%"></div></div>
              <div style="text-align:right;color:var(--text-2)">${f.count || 0} 篇</div>
            </div>
          `).join('') : '<div class="empty-state">暂无标题公式统计</div>'}
        </div>
      </div>

      <div class="panel">
        <div class="panel-head"><h3 class="panel-title">别人爆款拆解样本库</h3></div>
        <div class="table-scroll-hint">← 左右滑动查看更多列 →</div>
        <div class="table-scroll-wrap">
          <table class="data-table">
            <thead><tr><th>标题 / 账号</th><th>母题</th><th>阅读 / 点赞 / 在看</th><th>标题公式</th><th>开头钩子 & 行文骨架</th></tr></thead>
            <tbody>
              ${articles.length ? articles.map(ar => {
                const skel = Array.isArray(ar.structure_skeleton) ? ar.structure_skeleton : [];
                const themes = Array.isArray(ar.themes) ? ar.themes : [];
                return `
                <tr>
                  <td style="max-width:290px">
                    <div style="font-weight:700;color:var(--text)">${ar.url ? `<a href="${esc(ar.url)}" target="_blank" style="color:inherit">${esc(ar.title)}</a>` : esc(ar.title)}</div>
                    <div style="font-size:11.5px;color:var(--text-3);margin-top:3px">${esc(ar.bm_account_name || '')} · ${esc(ar.pub_date || '')} · ${ar.word_count ? ar.word_count + '字' : ''}</div>
                  </td>
                  <td>${themes.slice(0,2).map(tg => `<span class="tag tag-blue" style="margin-right:3px">${esc(tg)}</span>`).join('') || '<span class="tag">综合</span>'}</td>
                  <td style="white-space:nowrap">读 ${Number(ar.reads||0).toLocaleString()}${ar.is_100k ? ' <span class="tag tag-red">10w+</span>' : ''}<br><span style="font-size:11.5px;color:var(--text-3)">赞 ${Number(ar.likes||0).toLocaleString()} · 在看 ${Number(ar.wows||0).toLocaleString()}</span></td>
                  <td style="max-width:190px"><span class="tag tag-orange" style="white-space:normal;line-height:1.35">${esc(ar.title_formula || '反差陈述')}</span></td>
                  <td style="max-width:360px;font-size:12px;line-height:1.5">
                    <div><b>钩子：</b>${esc(ar.opening_hook || '—')}</div>
                    <div style="color:var(--text-3);margin-top:3px"><b>骨架：</b>${esc(skel.join(' → ') || ar.winning_reason || '—')}</div>
                  </td>
                </tr>`;
              }).join('') : '<tr><td colspan="5" class="empty-state">暂无对标爆文样本</td></tr>'}
            </tbody>
          </table>
        </div>
      </div>
    `;
  } catch (e) {
    box.innerHTML = `<div class="panel empty-state">加载对标账号复盘失败：${esc(e.message)}</div>`;
  }
}

async function parseBenchmarkUrl() {
  const input = document.getElementById('benchUrlInput');
  const url = (input?.value || '').trim();
  if (!url) return showToast('请先粘贴公众号文章链接');
  try {
    showToast('正在抓取并拆解文章结构…');
    await api('/api/benchmark/parse-url', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url }),
    });
    input.value = '';
    await loadBenchmark('');
    showToast('已拆解并入库对标复盘');
  } catch (e) {
    showToast('拆解失败：' + e.message);
  }
}

function openBenchmarkImportModal() {
  openModal('导入对标账号 CSV / Excel 数据', `
    <div style="display:flex;flex-direction:column;gap:12px">
      <div style="font-size:12.5px;color:var(--text-2);line-height:1.55">支持新榜、西瓜数据等导出的 <b>.csv / .xlsx</b> 表格，自动识别账号名、标题、阅读量、点赞、在看、发布时间与链接。</div>
      <label style="font-size:12.5px;font-weight:600">默认归属对标账号（表内无账号列时使用）
        <input id="benchDefaultAcct" class="input" style="margin-top:5px" placeholder="例如：某某商业观察">
      </label>
      <label style="font-size:12.5px;font-weight:600">选择文件
        <input id="benchFileInput" class="input" type="file" accept=".csv,.xlsx,.xlsm" style="margin-top:5px">
      </label>
    </div>
  `, `
    <button class="btn btn-soft" onclick="closeModal()">取消</button>
    <button class="btn btn-primary" onclick="submitBenchmarkImport()">开始导入并拆解</button>
  `);
}

async function submitBenchmarkImport() {
  const file = document.getElementById('benchFileInput')?.files?.[0];
  if (!file) return showToast('请选择 CSV 或 Excel 文件');
  const fd = new FormData();
  fd.append('file', file);
  fd.append('default_account', document.getElementById('benchDefaultAcct')?.value || '同行对标号');
  try {
    showToast('正在导入对标表格…');
    const res = await fetch('/api/benchmark/import', { method: 'POST', body: fd });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || '导入失败');
    closeModal();
    await loadBenchmark('');
    showToast(`导入完成：新增 ${data.imported_rows ?? 0} 条对标文章`);
  } catch (e) {
    showToast('导入失败：' + e.message);
  }
}

/* ---------------- 认证 API 调用监控 ---------------- */
async function refreshApiMonitorBadge() {
  const badge = document.getElementById('badgeApiMonitor');
  if (!badge) return;
  try {
    const data = await api('/api/wechat-api/monitor?limit=5');
    const k = data.kpis || {};
    if ((k.fail_calls_24h || 0) > 0) {
      badge.textContent = `${k.fail_calls_24h}异常`;
      badge.className = 'topnav-badge red';
    } else {
      badge.textContent = `${k.real_cred_accounts ?? 0}/${k.total_accounts ?? 0}`;
      badge.className = 'topnav-badge green';
    }
  } catch (_) {}
}

async function loadApiMonitor() {
  const box = document.getElementById('apiMonitorContainer');
  if (!box) return;
  const acctFilter = document.getElementById('apiMonAccountFilter')?.value || '';
  box.innerHTML = '<div class="empty-state">正在加载认证 API 接入状态与调用日志…</div>';
  try {
    const qs = acctFilter ? `?account_id=${encodeURIComponent(acctFilter)}&limit=80` : '?limit=80';
    const data = await api(`/api/wechat-api/monitor${qs}`);
    const k = data.kpis || {};
    const accounts = data.accounts || [];
    const logs = data.logs || [];

    const badge = document.getElementById('badgeApiMonitor');
    if (badge) {
      if ((k.fail_calls_24h || 0) > 0) {
        badge.textContent = `${k.fail_calls_24h}异常`;
        badge.className = 'topnav-badge red';
      } else {
        badge.textContent = `${k.real_cred_accounts ?? 0}/${k.total_accounts ?? 0}`;
        badge.className = 'topnav-badge green';
      }
    }

    const actionMap = {
      datacube_sync: '数据同步',
      quota_test: '连通性/配额测试',
      draft_add: '推送草稿箱',
    };

    box.innerHTML = `
      <div class="panel" style="background:${data.dry_run ? 'linear-gradient(180deg,#f0fdf4,#fff)' : 'linear-gradient(180deg,#fff7ed,#fff)'};border-color:${data.dry_run ? 'rgba(22,163,74,.2)' : 'rgba(234,88,12,.25)'}">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
          <div style="font-size:12.5px;color:var(--text-2);line-height:1.6">
            <div><b>当前运行模式：</b><span class="tag ${data.dry_run?'tag-green':'tag-orange'}">${data.dry_run ? 'Dry-Run 演练（推草稿不写微信，实凭据仍可点“测试连通性”做只读体检）' : '实盘模式（真实调用微信草稿箱与新版 datacube）'}</span></div>
            <div style="margin-top:4px"><b>Token 接口：</b><code>POST ${esc(data.token_endpoint)}</code>（不覆盖其他系统 Token） · <b>出口网关：</b><code>${esc(data.wechat_api_base)}</code></div>
          </div>
          <div style="font-size:11.5px;color:var(--text-3);max-width:440px">
            新版接口：${(data.datacube_endpoints || []).map(p => `<span class="tag" style="margin:2px 2px 0 0">${esc(p.replace('/datacube/',''))}</span>`).join('')}
          </div>
        </div>
      </div>

      <div class="summary-strip">
        <div class="metric-card">
          <div class="metric-label">已配真实凭证账号</div>
          <div class="metric-val" style="color:var(--accent)">${k.real_cred_accounts ?? 0} <span style="font-size:14px;color:var(--text-3)">/ ${k.total_accounts ?? 0}</span></div>
          <div class="metric-sub">已填真实 AppID + AppSecret</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">勾选微信年审认证</div>
          <div class="metric-val">${k.verified_accounts ?? 0}</div>
          <div class="metric-sub">可自动调新版 datacube 接口</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">近 24 小时调用</div>
          <div class="metric-val" style="color:${(k.fail_calls_24h||0)>0?'var(--orange)':'var(--green)'}">${k.ok_calls_24h ?? 0} <span style="font-size:13px;color:var(--text-3)">成功 /</span> <span style="font-size:18px;color:${(k.fail_calls_24h||0)>0?'var(--red)':'var(--text-3)'}">${k.fail_calls_24h ?? 0} 失败</span></div>
          <div class="metric-sub">单号失败隔离，互不影响</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">累计调用日志</div>
          <div class="metric-val">${Number(k.total_logs || 0).toLocaleString()}</div>
          <div class="metric-sub">覆盖同步、配额体检与推草稿</div>
        </div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <div><h3 class="panel-title">各公众号 API 接入状态与每日配额</h3><div class="panel-sub">十几个/二十多个号统一体检：白名单(40164)、密钥(40001)、权限(48001)、配额一目了然</div></div>
        </div>
        <div class="table-scroll-hint">← 左右滑动查看更多列 →</div>
        <div class="table-scroll-wrap">
          <table class="data-table">
            <thead><tr><th>公众号</th><th>认证 / 凭证</th><th>最近状态与错误码</th><th>今日配额剩余</th><th>最后调用 / 耗时</th><th>操作</th></tr></thead>
            <tbody>
              ${accounts.length ? accounts.map(a => {
                const statusTag = a.last_ok === null
                  ? '<span class="tag">尚未调用</span>'
                  : (a.last_ok
                      ? `<span class="tag tag-green">${a.last_is_dry_run ? '演练正常' : '正常'} (0)</span>`
                      : `<span class="tag tag-red">异常 (${esc(a.last_errcode)})</span>`);
                const quotaStr = a.quota && a.quota.daily_limit != null
                  ? `<b>${Number(a.quota.remain ?? 0).toLocaleString()}</b> / ${Number(a.quota.daily_limit).toLocaleString()}`
                  : '<span style="color:var(--text-3)">未探测</span>';
                return `
                <tr>
                  <td><b>${esc(a.name)}</b></td>
                  <td>
                    <span class="tag ${a.is_verified?'tag-green':'tag-orange'}">${a.is_verified?'已认证':'未认证'}</span>
                    <span class="tag ${a.has_real_cred?'tag-blue':''}" style="margin-left:3px">${a.has_real_cred?'真实凭证':'演示凭证'}</span>
                    <div style="font-size:11px;color:var(--text-3);margin-top:3px">AppID: <code>${esc(a.appid_masked)}</code></div>
                  </td>
                  <td style="max-width:300px">
                    ${statusTag}
                    <div style="font-size:11.5px;color:var(--text-2);margin-top:3px;line-height:1.45">${esc(a.last_errmsg || '点击右侧“测试连通性”做一次只读体检')}</div>
                  </td>
                  <td style="white-space:nowrap;font-variant-numeric:tabular-nums">${quotaStr}</td>
                  <td style="white-space:nowrap;font-size:11.5px">
                    <div>${esc(a.last_sync_at || '—')}</div>
                    <div style="color:var(--text-3);margin-top:2px">${a.last_sync_at ? `条数 ${a.last_records} · ${a.last_latency_ms}ms · 累计 ${a.total_calls} 次` : ''}</div>
                  </td>
                  <td style="white-space:nowrap">
                    <div style="display:flex;gap:5px;flex-wrap:wrap">
                      <button class="btn btn-xs btn-soft" onclick="testAccountApi(${a.id}, '${escAttr(a.name)}')">测试连通性</button>
                      <button class="btn btn-xs btn-ghost-accent" onclick="syncSingleAccount(${a.id}, '${escAttr(a.name)}')">立即同步</button>
                      <button class="btn btn-xs btn-soft" onclick="openAccountModal(${a.id})">编辑</button>
                    </div>
                  </td>
                </tr>`;
              }).join('') : '<tr><td colspan="6" class="empty-state">暂无公众号，请先在「旗下公众号」添加</td></tr>'}
            </tbody>
          </table>
        </div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <div><h3 class="panel-title">API 调用日志明细</h3><div class="panel-sub">保留最近 80 条记录；出错会直接给出中文排障提示</div></div>
        </div>
        <div class="table-scroll-hint">← 左右滑动查看更多列 →</div>
        <div class="table-scroll-wrap">
          <table class="data-table">
            <thead><tr><th>时间</th><th>公众号</th><th>操作</th><th>接口路径</th><th>结果 / errcode</th><th>说明</th><th>条数 / 耗时</th></tr></thead>
            <tbody>
              ${logs.length ? logs.map(l => `
                <tr>
                  <td style="white-space:nowrap;font-size:11.5px">${esc(l.created_at)}</td>
                  <td><b>${esc(l.account_name)}</b></td>
                  <td style="white-space:nowrap"><span class="tag">${esc(actionMap[l.action] || l.action)}</span></td>
                  <td><code style="font-size:11.5px">${esc(l.endpoint)}</code></td>
                  <td style="white-space:nowrap">
                    <span class="tag ${l.ok ? 'tag-green' : 'tag-red'}">${l.ok ? 'OK' : 'FAIL'} ${l.errcode}</span>
                    ${l.is_dry_run ? '<span class="tag" style="margin-left:3px">演练</span>' : ''}
                  </td>
                  <td style="max-width:320px;font-size:12px;line-height:1.45">${esc(l.errmsg || '')}</td>
                  <td style="white-space:nowrap;font-size:11.5px">${l.records} 条 / ${l.latency_ms}ms</td>
                </tr>
              `).join('') : '<tr><td colspan="7" class="empty-state">暂无调用记录，点击上方「测试连通性」或「同步全部认证号」即可产生真实调用日志</td></tr>'}
            </tbody>
          </table>
        </div>
      </div>
    `;
  } catch (e) {
    box.innerHTML = `<div class="panel empty-state">加载 API 监控失败：${esc(e.message)}</div>`;
  }
}

async function testAccountApi(id, name) {
  showToast(`正在测试「${name}」stable_token 与配额连通性…`);
  try {
    const res = await api(`/api/wechat-api/test-account/${id}`, { method: 'POST' });
    await loadApiMonitor();
    showToast((res.ok ? '✓ ' : '✗ ') + (res.message || '测试完成'));
  } catch (e) {
    showToast('测试失败：' + e.message);
  }
}

async function syncSingleAccount(id, name) {
  showToast(`正在同步「${name}」近 7 天新版 datacube 数据…`);
  try {
    const res = await api('/api/analytics/sync-official', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ days: 7, account_id: id }),
    });
    await loadApiMonitor();
    showToast(res.notice || `「${name}」同步完成`);
  } catch (e) {
    showToast('同步失败：' + e.message);
  }
}

async function syncAllFromMonitor() {
  showToast('正在逐号同步所有已认证公众号官方数据…');
  try {
    const res = await api('/api/analytics/sync-official', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ days: 7 }),
    });
    await loadApiMonitor();
    showToast(res.notice || '同步完成');
  } catch (e) {
    showToast('同步失败：' + e.message);
  }
}
