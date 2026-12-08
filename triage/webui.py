"""工作台的界面（HTML/CSS/JS 全在这一个文件里）。

单独放一个文件是为了改样式时不用碰服务端代码。
服务端只负责 /api/*，界面通过它们取数据和发任务。
"""

HTML = r"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>triage</title>
<style>
:root{
  --bg:#f7f6f3; --side:#efece5; --card:#ffffff; --line:#e6e2d9;
  --fg:#2a2a28; --dim:#8f8b82; --accent:#e8794a; --accent-soft:#f6e7df;
  --ok:#35a35f; --bad:#d9534f;
}
*{box-sizing:border-box}
html,body{height:100%}
body{margin:0;background:var(--bg);color:var(--fg);
  font:14px/1.65 -apple-system,"Segoe UI",system-ui,"Microsoft YaHei",sans-serif;
  overflow:hidden}
.app{display:flex;height:100vh}

/* ---------- 左栏 ---------- */
.side{width:272px;flex:0 0 272px;background:var(--side);
  border-right:1px solid var(--line);display:flex;flex-direction:column}
.side-h{padding:20px 18px 10px;display:flex;align-items:center;gap:8px}
.side-h b{font-size:19px;letter-spacing:.01em}
.side-h .plus{margin-left:auto;width:26px;height:26px;border-radius:7px;
  border:1px solid var(--line);background:var(--card);cursor:pointer;
  line-height:23px;text-align:center;color:var(--dim);font-size:16px}
.search{margin:6px 14px 12px;padding:8px 12px;border-radius:9px;
  background:#e7e3da;color:var(--dim);font-size:13px}
.list{flex:1;overflow-y:auto;padding:0 8px 16px}
.item{display:flex;gap:10px;align-items:center;padding:10px 10px;border-radius:10px;
  cursor:pointer;margin-bottom:2px}
.item:hover{background:#e9e5dc}
.item.on{background:#e4dfd4}
.item .meta{flex:1;min-width:0}
.item .nm{font-size:14px;font-weight:500;display:flex;align-items:center;gap:6px}
.item .pv{font-size:12px;color:var(--dim);white-space:nowrap;overflow:hidden;
  text-overflow:ellipsis;margin-top:1px}
.item .tm{font-size:11px;color:#b3aea4}
.dot{width:7px;height:7px;border-radius:50%;flex:0 0 7px}
.dot.on{background:var(--ok)} .dot.off{background:#c9c4b9}

/* ---------- 头像 ---------- */
.av{width:34px;height:34px;border-radius:50%;flex:0 0 34px;display:flex;
  align-items:center;justify-content:center;color:#fff;font-size:14px;
  font-weight:600;letter-spacing:0}
.av.sm{width:26px;height:26px;flex:0 0 26px;font-size:12px}

/* ---------- 右栏 ---------- */
.main{flex:1;display:flex;flex-direction:column;min-width:0}
.top{padding:14px 26px;border-bottom:1px solid var(--line);background:rgba(255,255,255,.6);
  display:flex;align-items:center;gap:10px}
.top b{font-size:15px}
.top .sub{color:var(--dim);font-size:12px;margin-left:auto}

.feed{flex:1;overflow-y:auto;padding:22px 26px 12px}
.row{display:flex;gap:9px;margin-bottom:16px;align-items:flex-start}
.row.me{justify-content:flex-end}
.bub{max-width:min(640px,72%);padding:10px 14px;border-radius:13px;
  background:var(--card);border:1px solid var(--line);white-space:pre-wrap;
  font-size:13.5px;line-height:1.75;box-shadow:0 1px 1px rgba(0,0,0,.02)}
.row.me .bub{background:var(--accent-soft);border-color:#eed9cd}
.who{display:flex;align-items:center;gap:7px;margin-bottom:5px}
.who .nm{font-size:12px;color:var(--dim)}
.who .lat{font-size:11px;color:#bdb8ad;margin-left:auto}
.col{min-width:0}
.err{color:var(--bad);font-size:12.5px}
.sys{text-align:center;color:#b3aea4;font-size:12px;margin:10px 0 18px}

/* ---------- 输入区 ---------- */
.compose{border-top:1px solid var(--line);background:var(--bg);padding:12px 26px 18px}
.imgs{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px}
.imgs:empty{display:none}
.thumb{position:relative;width:62px;height:62px;border-radius:9px;overflow:hidden;
  border:1px solid var(--line)}
.thumb img{width:100%;height:100%;object-fit:cover;display:block}
.thumb span{position:absolute;top:2px;right:2px;width:17px;height:17px;
  border-radius:50%;background:rgba(0,0,0,.6);color:#fff;font-size:11px;
  line-height:17px;text-align:center;cursor:pointer}
.box{background:var(--card);border:1px solid var(--line);border-radius:13px;
  padding:10px 12px}
textarea{width:100%;min-height:44px;max-height:180px;resize:none;border:none;
  outline:none;font:inherit;background:transparent;color:var(--fg)}
.bar{display:flex;align-items:center;gap:10px;margin-top:6px}
.chip{font-size:12px;color:var(--dim);border:1px solid var(--line);
  background:#faf9f6;border-radius:7px;padding:5px 9px;cursor:pointer}
.chip:hover{background:#f1efe9}
.spacer{flex:1}
.go{width:34px;height:34px;border-radius:50%;border:none;cursor:pointer;
  background:var(--accent);color:#fff;font-size:16px;line-height:1}
.go:disabled{opacity:.45;cursor:wait}
.docs{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px}
.docs:empty{display:none}
.doc{display:flex;gap:7px;align-items:center;background:#fff;
  border:1px solid var(--line);border-radius:8px;padding:5px 10px;font-size:12px;
  color:var(--dim);max-width:280px}
.doc b{color:var(--fg);font-weight:500;overflow:hidden;text-overflow:ellipsis;
  white-space:nowrap}
.doc span{cursor:pointer;color:#b3aea4;flex:0 0 auto}
.hint{font-size:11.5px;color:#b3aea4;margin-top:6px}

/* ---------- 右侧统计抽屉 ---------- */
.drawer{width:0;flex:0 0 0;background:#fbfaf7;border-left:1px solid var(--line);
  overflow:hidden;display:flex;flex-direction:column;
  transition:flex-basis .16s ease,width .16s ease}
.drawer.open{width:344px;flex:0 0 344px}
.dh{padding:14px 16px 8px;font-size:13px;color:var(--dim);
  display:flex;align-items:center}
.dh .x{margin-left:auto;cursor:pointer;color:#b3aea4}
.dbody{padding:0 14px 18px;overflow-y:auto;flex:1}
.stats2{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:14px}
.st{background:#fff;border:1px solid var(--line);border-radius:9px;padding:9px 11px}
.st .k{font-size:11px;color:var(--dim)}
.st .v{font-size:18px;font-weight:600;font-variant-numeric:tabular-nums}
.rtab{width:100%;border-collapse:collapse;font-size:12px}
.rtab th{color:var(--dim);font-weight:500;text-align:left;padding:6px 4px;
  border-bottom:1px solid var(--line)}
.rtab td{padding:6px 4px;border-bottom:1px solid #f1ede5;cursor:pointer}
.rtab tr:hover td{background:#f4f1ea}
.rtab td.n,.rtab th.n{text-align:right;font-variant-numeric:tabular-nums}
.detail{margin-top:12px;background:#fff;border:1px solid var(--line);
  border-radius:9px;padding:11px;font-size:12px;line-height:1.7}
.detail .lbl{color:var(--dim);font-size:11px;margin-top:9px}
.detail .val{white-space:pre-wrap;margin-top:3px;max-height:200px;overflow:auto}
.detail .val.mono{font-family:Consolas,monospace;font-size:11px;color:#666}
</style></head><body>
<div class="app">
  <aside class="side">
    <div class="side-h"><b>triage</b><span class="plus" id="plus">+</span></div>
    <div class="search">搜索会话</div>
    <div class="list" id="list"></div>
  </aside>

  <main class="main">
    <div class="top">
      <b id="title">全部后端</b>
      <span class="chip" id="statsBtn">统计</span>
      <span class="sub" id="sub"></span>
    </div>
    <div class="feed" id="feed"></div>
    <div class="compose">
      <div class="docs" id="docs"></div>
      <div class="imgs" id="imgs"></div>
      <div class="box">
        <textarea id="p" placeholder="发消息给 全部后端…（Ctrl+V 可粘贴截图，Ctrl+Enter 发送）"></textarea>
        <div class="bar">
          <span class="chip" id="pick">选择图片</span>
          <input type="file" id="f" accept="image/*" multiple hidden>
          <span class="chip" id="pickDoc">添加附件</span>
          <input type="file" id="fd" accept=".pdf,.txt,.md,.csv,.json,.log,.py,.yaml,.yml,.toml" multiple hidden>
          <label class="chip" id="thinkChip"><input type="checkbox" id="think"
            style="margin-right:5px;vertical-align:-1px">深度思考</label>
          <span class="spacer"></span>
          <button class="go" id="go">↑</button>
        </div>
      </div>
      <div class="hint" id="hint">选左边的某个后端只问它；不选就是全部一起问。</div>
    </div>
  </main>

  <aside class="drawer" id="drawer">
    <div class="dh">用量与明细<span class="x" id="drawerClose">✕</span></div>
    <div class="dbody" id="dbody"></div>
  </aside>
</div>
<script>
let AGENTS = [], SEL = null, IMGS = [], BUSY = false;

const COLORS = ['#e8794a','#3f7fbf','#6aa84f','#9b6bd4','#c9a227','#c2557a','#4aa3a3','#8a8f98'];
function colorOf(name){
  let h = 0;
  for(const ch of String(name)) h = (h*31 + ch.charCodeAt(0)) >>> 0;
  return COLORS[h % COLORS.length];
}
function initial(name){
  const s = String(name || '?');
  return s === 'mock' ? 'M' : s.charAt(0).toUpperCase();
}
function esc(s){
  return String(s == null ? '' : s)
    .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}
function hhmm(ts){
  if(!ts) return '';
  const t = ts.slice(11,16);
  return t || '';
}

async function j(u, o){
  const r = await fetch(u, o);
  if(!r.ok){ throw new Error((await r.text()).slice(0,300)); }
  return r.json();
}

/* ---------- 左栏 ---------- */
function renderSide(){
  const box = document.getElementById('list');
  const all = document.createElement('div');
  all.className = 'item' + (SEL === null ? ' on' : '');
  all.innerHTML = `<div class="av" style="background:#8a8f98">全</div>
    <div class="meta"><div class="nm">全部后端</div>
    <div class="pv">一个问题，所有人一起答</div></div>`;
  all.onclick = () => { SEL = null; renderSide(); updateTitle(); };
  box.innerHTML = '';
  box.appendChild(all);

  AGENTS.forEach(a => {
    const d = document.createElement('div');
    d.className = 'item' + (SEL === a.name ? ' on' : '');
    d.innerHTML = `
      <div class="av" style="background:${colorOf(a.name)}">${esc(initial(a.name))}</div>
      <div class="meta">
        <div class="nm">${esc(a.name)}
          <span class="dot ${a.available ? 'on' : 'off'}"></span></div>
        <div class="pv">${a.available ? '可用' : esc(a.why || '不可用')}</div>
      </div>`;
    if(a.available) d.onclick = () => { SEL = a.name; renderSide(); updateTitle(); };
    box.appendChild(d);
  });
}

function updateTitle(){
  document.getElementById('title').textContent = SEL ? SEL : '全部后端';
  document.getElementById('p').placeholder =
    (SEL ? `发消息给 ${SEL}…` : '发消息给 全部后端…') + '（Ctrl+V 可粘贴截图，Ctrl+Enter 发送）';
}

/* ---------- 消息流 ---------- */
function bubbleAgent(rec){
  const color = colorOf(rec.agent || '?');
  const body = rec.ok
    ? esc(rec.text)
    : `<span class="err">${esc(((rec.attempts||[])[0]||{}).skipped || ((rec.attempts||[])[0]||{}).error || '失败')}</span>`;
  return `<div class="row">
    <div class="av" style="background:${color}">${esc(initial(rec.agent))}</div>
    <div class="col">
      <div class="who"><span class="nm">${esc(rec.agent || '?')}</span>
        <span class="lat">${rec.latency_ms ? rec.latency_ms + ' ms' : ''}</span></div>
      <div class="bub">${body}</div>
    </div>
  </div>`;
}
function bubbleMe(text){
  return `<div class="row me"><div class="bub">${esc(text)}</div></div>`;
}

function renderFeed(recs){
  const feed = document.getElementById('feed');
  if(!recs.length){
    feed.innerHTML = '<div class="sys">还没有记录。在下面问点什么吧。</div>';
    return;
  }
  let html = '';
  let lastPrompt = null;
  for(const r of recs){
    const p = r.prompt || '';
    if(p !== lastPrompt){ html += bubbleMe(p); lastPrompt = p; }
    html += bubbleAgent(r);
  }
  feed.innerHTML = html;
  feed.scrollTop = feed.scrollHeight;
}

async function loadHistory(){
  const rows = await j('/api/history?limit=40');
  renderFeed(rows.slice().reverse());
}

/* ---------- 图片 ---------- */
function renderImgs(){
  const box = document.getElementById('imgs');
  box.innerHTML = '';
  IMGS.forEach((src, i) => {
    const d = document.createElement('div');
    d.className = 'thumb';
    const im = document.createElement('img'); im.src = src;
    const x = document.createElement('span'); x.textContent = '×';
    x.onclick = () => { IMGS.splice(i,1); renderImgs(); };
    d.appendChild(im); d.appendChild(x); box.appendChild(d);
  });
}
function addFile(f){
  if(!f || !f.type.startsWith('image/')) return;
  if(IMGS.length >= 4){ document.getElementById('hint').textContent = '最多 4 张图'; return; }
  const r = new FileReader();
  r.onload = () => { IMGS.push(r.result); renderImgs(); };
  r.readAsDataURL(f);
}
document.getElementById('p').addEventListener('paste', e => {
  const items = [...((e.clipboardData && e.clipboardData.items) || [])];
  const files = items.filter(x => x.type && x.type.startsWith('image/'))
                     .map(x => x.getAsFile()).filter(Boolean);
  if(!files.length) return;
  e.preventDefault();
  files.forEach(addFile);
});
document.getElementById('f').addEventListener('change', e => {
  [...e.target.files].forEach(addFile);
  e.target.value = '';
});
document.getElementById('pick').onclick = () => document.getElementById('f').click();

function fmtTok(n){
  n = Number(n) || 0;
  if(n >= 1000000) return (n/1000000).toFixed(2) + 'M';
  if(n >= 10000) return (n/1000).toFixed(1) + 'k';
  return String(n);
}

let HIST = [];

function showDetail(r){
  const m = r.meta || {};
  const u = r.usage || {};
  let h = `<div class="detail"><b>${esc(r.agent || '失败')}</b> · ${r.latency_ms || 0} ms · ` +
          `${u.in || 0} → ${u.out || 0} tok`;
  h += `<div class="lbl">问题</div><div class="val">${esc(r.prompt)}</div>`;
  if(r.ok){
    h += `<div class="lbl">回答</div><div class="val">${esc(r.text)}</div>`;
  } else {
    const a = (r.attempts || [{}])[0] || {};
    h += `<div class="lbl">失败原因</div><div class="val">${esc(a.skipped || a.error || '')}</div>`;
  }
  if(m.reasoning){
    h += `<div class="lbl">思考过程（thinking=${esc(m.thinking || '?')}）</div>` +
         `<div class="val">${esc(m.reasoning)}</div>`;
  }
  if(m.model){
    h += `<div class="lbl">模型</div><div class="val">${esc(m.model)}</div>`;
  }
  if(r.started_at){
    h += `<div class="lbl">时间</div><div class="val">${esc(r.started_at)}</div>`;
  }
  h += '</div>';
  document.getElementById('detail').innerHTML = h;
}

async function loadStats(){
  const [u, hist] = await Promise.all([
    j('/api/usage'), j('/api/history?limit=40')
  ]);
  HIST = hist;

  let html = `<div class="stats2">
    <div class="st"><div class="k">今日调用</div><div class="v">${u.today.n}</div></div>
    <div class="st"><div class="k">今日输出</div><div class="v">${fmtTok(u.today.tout)}</div></div>
    <div class="st"><div class="k">累计调用</div><div class="v">${u.total.n}</div></div>
    <div class="st"><div class="k">累计输出</div><div class="v">${fmtTok(u.total.tout)}</div></div>
  </div>`;

  html += '<table class="rtab"><thead><tr><th>时间</th><th>后端</th>' +
          '<th class="n">耗时</th><th class="n">出tok</th></tr></thead><tbody>';
  hist.slice(0, 20).forEach((r, i) => {
    html += `<tr data-i="${i}"><td>${esc(hhmm(r.started_at))}</td>` +
            `<td>${esc(r.agent || '✗')}</td>` +
            `<td class="n">${r.latency_ms || 0}</td>` +
            `<td class="n">${(r.usage || {}).out || 0}</td></tr>`;
  });
  html += '</tbody></table><div id="detail"><div class="detail" style="color:#b3aea4">' +
          '点上面任意一行看详情</div></div>';

  document.getElementById('dbody').innerHTML = html;
  document.getElementById('dbody').querySelectorAll('tr[data-i]').forEach(tr => {
    tr.onclick = () => showDetail(HIST[Number(tr.dataset.i)]);
  });
}

document.getElementById('statsBtn').onclick = async () => {
  const d = document.getElementById('drawer');
  const open = d.classList.toggle('open');
  if(open){ try{ await loadStats(); }catch(e){ /* 静默 */ } }
};
document.getElementById('drawerClose').onclick = () =>
  document.getElementById('drawer').classList.remove('open');

/* ---------- 附件 ---------- */
let DOCS = [];

function renderDocs(){
  const box = document.getElementById('docs');
  box.innerHTML = '';
  DOCS.forEach((d, i) => {
    const el = document.createElement('div');
    el.className = 'doc';
    const size = d.size > 1048576
      ? (d.size/1048576).toFixed(1) + ' MB'
      : Math.max(1, Math.round(d.size/1024)) + ' KB';
    el.innerHTML = `<b>${esc(d.name)}</b><i style="font-style:normal">${size}</i>`;
    const x = document.createElement('span'); x.textContent = '×';
    x.onclick = () => { DOCS.splice(i,1); renderDocs(); };
    el.appendChild(x);
    box.appendChild(el);
  });
}

function addDoc(file){
  if(!file) return;
  if(DOCS.length >= 3){ document.getElementById('hint').textContent = '最多 3 个附件'; return; }
  const r = new FileReader();
  r.onload = () => {
    DOCS.push({name:file.name, size:file.size, data:r.result});
    renderDocs();
  };
  r.readAsDataURL(file);
}

document.getElementById('pickDoc').onclick = () => document.getElementById('fd').click();
document.getElementById('fd').addEventListener('change', e => {
  [...e.target.files].forEach(addDoc);
  e.target.value = '';
});

/* ---------- 发送 ---------- */
function setBusy(b){
  BUSY = b;
  const btn = document.getElementById('go');
  btn.disabled = b;
  btn.textContent = b ? '…' : '↑';
}

async function sendSingle(p, imgs, docs){
  const r = await j('/api/run', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({prompt:p, to:SEL, kind:'general', images:imgs,
                          documents:docs,
                          thinking:document.getElementById('think').checked})
  });
  const feed = document.getElementById('feed');
  feed.insertAdjacentHTML('beforeend', bubbleMe(p) + bubbleAgent(r));
  feed.scrollTop = feed.scrollHeight;
}

async function sendAll(p, imgs, docs){
  const feed = document.getElementById('feed');
  feed.insertAdjacentHTML('beforeend', bubbleMe(p) +
    '<div class="sys" id="waiting">已发给所有后端，等待回答…</div>');
  feed.scrollTop = feed.scrollHeight;

  const {job_id} = await j('/api/fanout', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({prompt:p, kind:'general', images:imgs,
                          documents:docs,
                          thinking:document.getElementById('think').checked})
  });

  const waiting = () => document.getElementById('waiting');
  let shown = 0;
  while(true){
    await new Promise(r => setTimeout(r, 600));
    const st = await j('/api/fanout/' + job_id);
    const w = waiting();
    for(const rec of st.results.slice(shown)){
      if(w) w.insertAdjacentHTML('beforebegin', bubbleAgent(rec));
      shown++;
    }
    // 该来的都来了就去掉提示，不必等 done（慢的那个可能还在超时里）
    if(w && st.expected && st.results.length >= st.expected) w.remove();
    feed.scrollTop = feed.scrollHeight;
    if(st.done) break;
  }
  const w = waiting();
  if(w) w.remove();
}

async function send(){
  if(BUSY) return;
  const el = document.getElementById('p');
  const p = el.value.trim();
  if(!p) return;

  // 先把输入框清空，让用户能马上打下一条；失败时再还原
  const imgs = IMGS.slice();
  const docs = DOCS.map(d => ({name: d.name, data: d.data}));
  el.value = '';
  IMGS = []; renderImgs();
  DOCS = []; renderDocs();

  const hint = document.getElementById('hint');
  hint.textContent = '';
  setBusy(true);
  try{
    if(SEL) await sendSingle(p, imgs, docs); else await sendAll(p, imgs, docs);
  }catch(e){
    el.value = p;
    hint.innerHTML = '<span class="err">' + esc(String(e)) + '</span>';
  }
  setBusy(false);
  if(document.getElementById('drawer').classList.contains('open')){
    loadStats().catch(() => {});
  }
}

document.getElementById('go').onclick = send;
document.getElementById('p').addEventListener('keydown', e => {
  if(e.key === 'Enter' && (e.ctrlKey || e.metaKey)){ e.preventDefault(); send(); }
});

/* ---------- 启动 ---------- */
async function boot(){
  const d = await j('/api/backends');
  AGENTS = d.backends;
  renderSide();
  updateTitle();
  await loadHistory();
  const n = AGENTS.filter(a => a.available).length;
  document.getElementById('sub').textContent = `${n} 个后端可用`;
  document.getElementById('plus').onclick = () => location.reload();
}
boot().catch(e => {
  document.getElementById('feed').innerHTML =
    '<div class="sys err">加载失败：' + esc(String(e)) + '</div>';
});
</script></body></html>
"""
