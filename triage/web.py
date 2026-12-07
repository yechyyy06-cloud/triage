"""本地 Web 工作台。零依赖：只用标准库 http.server。

设计原则（ROADMAP 里定的铁律）：
  UI 只能读数据、只能调 dispatch()，不能自己写业务逻辑。
  所有能力都必须是 core 里已有的东西，UI 只是一层壳。

安全：
  只监听 127.0.0.1，不对外。没有鉴权，因为本机单用户。
  如果你要改成 0.0.0.0，先加 token 校验。
"""

from __future__ import annotations

import json
import os
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .adapters.claude_code import ClaudeCodeAdapter
from .adapters.codex import CodexAdapter
from .adapters.doubao import DoubaoAdapter
from .adapters.gemini import GeminiAdapter
from .adapters.mock import MockAdapter
from .adapters.ollama import OllamaAdapter
from .core.recorder import Recorder
from .core.router import ROUTES
from .core.runner import dispatch
from .core.types import Task

HTML = r"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>triage · 工作台</title>
<style>
:root{
  --bg:#0b0e13; --panel:#141922; --panel2:#1a212c; --line:#242c38;
  --fg:#e8eef6; --dim:#8794a5; --ok:#3ddc84; --bad:#ff5c5c;
  --accent:#5aa9ff; --accent2:#7b6cff;
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);
  font:14px/1.65 -apple-system,"Segoe UI",system-ui,"Microsoft YaHei",sans-serif}
.wrap{max-width:1080px;margin:0 auto;padding:28px 20px 60px}
header{display:flex;align-items:center;gap:12px;margin-bottom:6px}
h1{font-size:20px;margin:0;letter-spacing:.02em}
.dot{width:8px;height:8px;border-radius:50%;background:var(--ok);
  box-shadow:0 0 8px var(--ok)}
.sub{color:var(--dim);font-size:13px;margin:0 0 24px 20px}
h2{font-size:12px;color:var(--dim);font-weight:600;letter-spacing:.1em;
  text-transform:uppercase;margin:0 0 12px}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));
  gap:10px;margin-bottom:26px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:12px;
  padding:14px 16px;cursor:pointer;transition:.15s;position:relative}
.card:hover{background:var(--panel2);border-color:#33415a}
.card.sel{border-color:var(--accent);background:#16233a;
  box-shadow:0 0 0 1px var(--accent) inset}
.card.off{opacity:.42;cursor:not-allowed}
.card .nm{font-weight:600;font-size:15px;display:flex;align-items:center;gap:7px}
.card .st{font-size:11px;margin-top:5px}
.card .st.on{color:var(--ok)} .card .st.no{color:var(--bad)}
.card .ct{color:var(--dim);font-size:11px;margin-top:2px;
  font-variant-numeric:tabular-nums}
.pill{font-size:10px;padding:1px 6px;border-radius:20px;border:1px solid var(--line);
  color:var(--dim)}
.composer{background:var(--panel);border:1px solid var(--line);border-radius:14px;
  padding:14px;margin-bottom:14px}
textarea{width:100%;min-height:88px;resize:vertical;background:#0e131b;
  border:1px solid var(--line);border-radius:9px;color:var(--fg);
  padding:11px 13px;font:inherit;outline:none}
textarea:focus{border-color:var(--accent)}
.row{display:flex;gap:10px;align-items:center;margin-top:11px;flex-wrap:wrap}
select,button{font:inherit;border-radius:8px;border:1px solid var(--line);
  background:#0e131b;color:var(--fg);padding:7px 12px;outline:none}
button{cursor:pointer;transition:.15s}
button.go{background:linear-gradient(90deg,var(--accent),var(--accent2));
  border:none;color:#fff;font-weight:600;padding:8px 22px}
button.go:disabled{opacity:.5;cursor:wait}
.spacer{flex:1}
.out{background:var(--panel);border:1px solid var(--line);border-radius:12px;
  padding:16px;margin-bottom:22px;display:none}
.out.show{display:block}
.out .meta{color:var(--dim);font-size:12px;margin-bottom:10px;
  display:flex;gap:14px;flex-wrap:wrap}
.out .meta b{color:var(--accent);font-weight:600}
.bub{background:#0e131b;border:1px solid var(--line);border-radius:10px;
  padding:10px 13px;margin-bottom:9px}
.bub .bh{color:var(--accent);font-size:11px;margin-bottom:6px;
  letter-spacing:.04em}
.bub .bb{white-space:pre-wrap;font-size:13.5px;line-height:1.7}
.bub.bad .bh{color:var(--bad)}
.bub.wait{color:var(--dim);font-size:12px;text-align:center}
.fanbox{display:flex;align-items:center;gap:6px;font-size:13px;
  color:var(--dim);cursor:pointer;user-select:none}
.fanbox input{accent-color:var(--accent)}
.out pre{margin:0;white-space:normal}
.hist{display:flex;flex-direction:column;gap:6px}
.h{background:var(--panel);border:1px solid var(--line);border-radius:9px;
  padding:9px 13px;font-size:12.5px;display:flex;gap:12px;align-items:center;
  cursor:pointer}
.h:hover{background:var(--panel2)}
.h .t{color:var(--dim);flex:1;overflow:hidden;text-overflow:ellipsis;
  white-space:nowrap}
.h .a{color:var(--accent);font-size:11px}
.h .ok{color:var(--ok);font-size:11px}
.h .no{color:var(--bad);font-size:11px}
.imgs{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}
.imgs:empty{display:none}
.thumb{position:relative;width:74px;height:74px;border-radius:9px;overflow:hidden;
  border:1px solid var(--line)}
.thumb img{width:100%;height:100%;object-fit:cover;display:block}
.thumb span{position:absolute;top:2px;right:2px;width:18px;height:18px;
  border-radius:50%;background:rgba(0,0,0,.65);color:#fff;font-size:12px;
  line-height:18px;text-align:center;cursor:pointer}
.filebtn{border:1px solid var(--line);border-radius:8px;padding:7px 12px;
  cursor:pointer;color:var(--dim);font-size:13px}
.filebtn:hover{background:var(--panel2);color:var(--fg)}
.err{color:var(--bad);font-size:13px;margin-top:10px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));
  gap:10px;margin-bottom:14px}
.stat{background:var(--panel);border:1px solid var(--line);border-radius:10px;
  padding:12px 14px}
.stat .k{color:var(--dim);font-size:11px;margin-bottom:4px}
.stat .v{font-size:21px;font-weight:600;font-variant-numeric:tabular-nums}
table{width:100%;border-collapse:collapse;background:var(--panel);
  border:1px solid var(--line);border-radius:10px;overflow:hidden;font-size:12.5px}
th,td{padding:8px 12px;text-align:left;border-bottom:1px solid var(--line)}
th{color:var(--dim);font-weight:500;background:#12171e;font-size:11px}
tr:last-child td{border-bottom:none}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
.foot{color:var(--dim);font-size:12px;margin-top:36px;text-align:center}
</style></head><body><div class="wrap">
<header><h1>triage</h1><span class="dot"></span></header>
<p class="sub">点一个后端，或者留空自动路由。每条都会记录。</p>

<h2>后端</h2>
<div class="cards" id="cards"></div>

<h2>任务</h2>
<div class="composer">
  <div class="imgs" id="imgs"></div>
  <textarea id="p" placeholder="想做点什么？可以直接 Ctrl+V 粘贴截图。Ctrl+Enter 发送"></textarea>
  <div class="row">
    <select id="kind"></select>
    <label class="filebtn">选择图片<input type="file" id="f" accept="image/*" multiple hidden></label>
    <label class="fanbox"><input type="checkbox" id="fan"> 群发（问所有可用后端）</label>
    <span class="spacer"></span>
    <button class="go" id="go">发送</button>
  </div>
  <div class="err" id="err"></div>
</div>

<div class="out" id="out">
  <div class="meta" id="meta"></div>
  <pre id="text"></pre>
</div>

<h2>用量</h2>
<div class="stats" id="stats"></div>
<div id="utable"></div>

<h2>最近</h2>
<div class="hist" id="hist"></div>

<div class="foot">
  <a href="#" id="quit">退出工作台</a>
  &nbsp;·&nbsp; 本地运行 · 数据不出这台机器（除非你选了云端后端）
</div>
</div>
<script>
let SEL = null, KINDS = [], IMGS = [];

function renderImgs(){
  const box = document.getElementById('imgs');
  box.innerHTML = '';
  IMGS.forEach((src, i) => {
    const d = document.createElement('div');
    d.className = 'thumb';
    const im = document.createElement('img'); im.src = src;
    const x = document.createElement('span'); x.textContent = '×';
    x.onclick = () => { IMGS.splice(i, 1); renderImgs(); };
    d.appendChild(im); d.appendChild(x); box.appendChild(d);
  });
}

function addFile(f){
  if(!f || !f.type.startsWith('image/')) return;
  if(IMGS.length >= 4){ document.getElementById('err').textContent = '最多 4 张图'; return; }
  const r = new FileReader();
  r.onload = () => { IMGS.push(r.result); renderImgs(); };
  r.readAsDataURL(f);
}

document.getElementById('p').addEventListener('paste', e => {
  const items = [...((e.clipboardData && e.clipboardData.items) || [])];
  const files = items.filter(x => x.type && x.type.startsWith('image/'))
                     .map(x => x.getAsFile()).filter(Boolean);
  if(!files.length) return;      // 纯文本粘贴，走默认行为
  e.preventDefault();
  files.forEach(addFile);
});

document.getElementById('f').addEventListener('change', e => {
  [...e.target.files].forEach(addFile);
  e.target.value = '';
});

async function j(u, o){ const r = await fetch(u, o); if(!r.ok) throw new Error(await r.text()); return r.json(); }

function renderCards(list){
  const box = document.getElementById('cards');
  box.innerHTML = '';
  const auto = document.createElement('div');
  auto.className = 'card' + (SEL === null ? ' sel' : '');
  auto.innerHTML = '<div class="nm">自动路由</div><div class="st on">按任务类型选</div><div class="ct">见下方类型</div>';
  auto.onclick = () => { SEL = null; renderCards(list); };
  box.appendChild(auto);

  for(const a of list){
    const d = document.createElement('div');
    d.className = 'card' + (SEL === a.name ? ' sel' : '') + (a.available ? '' : ' off');
    d.innerHTML = `<div class="nm">${a.name}</div>` +
      `<div class="st ${a.available ? 'on' : 'no'}">${a.available ? '可用' : '不可用'}</div>` +
      `<div class="ct">$${a.unit_cost_usd.toFixed(3)} / 次</div>` +
      (a.available ? '' : `<div class="ct">${a.why}</div>`);
    if(a.available) d.onclick = () => { SEL = a.name; renderCards(list); };
    box.appendChild(d);
  }
}

async function loadBackends(){
  const d = await j('/api/backends');
  KINDS = d.kinds;
  const sel = document.getElementById('kind');
  sel.innerHTML = '<option value="general">general（自动）</option>';
  for(const k of d.kinds) if(k !== 'general'){
    const o = document.createElement('option'); o.value = k; o.textContent = k; sel.appendChild(o);
  }
  renderCards(d.backends);
}

function fmtTok(n){
  if(n >= 1000000) return (n/1000000).toFixed(2) + 'M';
  if(n >= 10000) return (n/1000).toFixed(1) + 'k';
  return String(n);
}

async function loadUsage(){
  const u = await j('/api/usage');
  document.getElementById('stats').innerHTML =
    `<div class="stat"><div class="k">今日调用</div><div class="v">${u.today.n}</div></div>` +
    `<div class="stat"><div class="k">今日输出 token</div><div class="v">${fmtTok(u.today.tout)}</div></div>` +
    `<div class="stat"><div class="k">累计调用</div><div class="v">${u.total.n}</div></div>` +
    `<div class="stat"><div class="k">累计输出 token</div><div class="v">${fmtTok(u.total.tout)}</div></div>` +
    (u.total.failed ? `<div class="stat"><div class="k">失败（无 agent）</div><div class="v" style="color:var(--dim)">${u.total.failed}</div></div>` : '');
  const rows = u.by_agent.map(a =>
    `<tr><td>${a.name}</td><td class="n">${a.n}</td><td class="n">${a.ok}</td>` +
    `<td class="n">${fmtTok(a.tin)}</td><td class="n">${fmtTok(a.tout)}</td></tr>`).join('');
  document.getElementById('utable').innerHTML =
    '<table><thead><tr><th>后端</th><th class="n">次数</th><th class="n">成功</th>' +
    '<th class="n">输入</th><th class="n">输出</th></tr></thead><tbody>' + rows + '</tbody></table>';
}

async function loadHist(){
  const rows = await j('/api/history?limit=12');
  const box = document.getElementById('hist');
  box.innerHTML = rows.length ? '' : '<div class="h"><span class="t">还没有记录</span></div>';
  for(const r of rows){
    const d = document.createElement('div');
    d.className = 'h';
    d.innerHTML = `<span class="${r.ok ? 'ok' : 'no'}">${r.ok ? '✓' : '✗'}</span>` +
      `<span class="a">${r.agent || '-'}</span>` +
      `<span class="t">${(r.prompt || '').replace(/</g,'&lt;').slice(0, 70)}</span>` +
      `<span class="a">${r.latency_ms}ms</span>`;
    d.onclick = () => show(r);
    box.appendChild(d);
  }
}

function show(r){
  document.getElementById('out').classList.add('show');
  document.getElementById('meta').innerHTML =
    `<span>后端 <b>${r.agent || '失败'}</b></span><span>类型 ${r.kind}</span>` +
    `<span>${r.latency_ms} ms</span><span>$${(r.cost_usd||0).toFixed(4)}</span>` +
    `<span>${r.usage ? r.usage.in + '/' + r.usage.out + ' tok' : ''}</span>`;
  document.getElementById('text').textContent = r.text || '(无输出)';
}

function esc(s){
  return String(s == null ? '' : s)
    .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

function renderFanout(st){
  const parts = st.results.map(r => {
    if(!r.ok){
      const a = (r.attempts && r.attempts[0]) || {};
      return `<div class="bub bad"><div class="bh">${esc(r.agent || '?')} · 失败</div>` +
             `<div class="bb">${esc(a.skipped || a.error || '')}</div></div>`;
    }
    return `<div class="bub"><div class="bh">${esc(r.agent)} · ${r.latency_ms} ms</div>` +
           `<div class="bb">${esc(r.text)}</div></div>`;
  }).join('');
  const wait = st.done ? '' : '<div class="bub wait">其他后端还在答…</div>';
  document.getElementById('meta').innerHTML = `<span>已完成 <b>${st.results.length}</b> 个</span>`;
  document.getElementById('text').innerHTML = parts + wait;
}

async function sendFanout(p){
  document.getElementById('out').classList.add('show');
  document.getElementById('text').innerHTML = '<div class="bub wait">已发出，等待回答…</div>';
  const {job_id} = await j('/api/fanout', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({prompt:p, kind:document.getElementById('kind').value, images:IMGS})
  });
  while(true){
    await new Promise(r => setTimeout(r, 700));
    const st = await j('/api/fanout/' + job_id);
    renderFanout(st);
    if(st.done) break;
  }
  IMGS = []; renderImgs();
  loadHist(); loadUsage();
}

async function send(){
  const p = document.getElementById('p').value.trim();
  if(!p) return;
  const btn = document.getElementById('go');
  const err = document.getElementById('err');
  btn.disabled = true; btn.textContent = '运行中…'; err.textContent = '';
  try{
    if(document.getElementById('fan').checked){
      await sendFanout(p);
    } else {
      const r = await j('/api/run', {
        method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({prompt:p, to:SEL, kind:document.getElementById('kind').value, images:IMGS})
      });
      show(r);
      if(r.attempts && r.attempts.length)
        err.textContent = r.attempts.map(a => `${a.agent}: ${a.skipped || a.error}`).join(' | ');
      IMGS = []; renderImgs();
      loadHist();
      loadUsage();
    }
  }catch(e){ err.textContent = String(e); }
  btn.disabled = false; btn.textContent = '发送';
}

document.getElementById('go').onclick = send;
document.getElementById('quit').onclick = async e => {
  e.preventDefault();
  if(!confirm('关闭工作台？之后网页就打不开了，下次用桌面快捷方式重新启动。')) return;
  try{ await fetch('/api/shutdown', {method:'POST'}); }catch(_){}
  document.body.innerHTML = '<div style="padding:80px;text-align:center;color:#8794a5">' +
    '工作台已关闭。可以关掉这个标签页了。</div>';
};
document.getElementById('p').addEventListener('keydown', e => {
  if(e.key === 'Enter' && (e.ctrlKey || e.metaKey)) send();
});
loadBackends().then(() => { loadHist(); loadUsage(); })
  .catch(e => document.getElementById('err').textContent = String(e));
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    registry = None
    recorder = None
    home: Path = Path(".")
    # 广播任务的结果暂存：job_id -> {"results": [...], "total": n, "done": bool}
    jobs: dict[str, dict] = {}
    jobs_lock = threading.Lock()

    def log_message(self, *_args) -> None:  # 别把访问日志打到终端里
        pass

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def do_GET(self) -> None:
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            self._send(200, HTML.encode("utf-8"), "text/html; charset=utf-8")
            return
        if path == "/api/backends":
            backends = []
            for a in self.registry.all():
                ok, why = a.available()
                backends.append({
                    "name": a.name,
                    "available": ok,
                    "why": why,
                    "unit_cost_usd": a.unit_cost_usd,
                    "capabilities": sorted(a.capabilities),
                })
            self._json({"backends": backends, "kinds": list(ROUTES)})
            return
        if path == "/api/history":
            idx = Path(self.recorder.index)
            rows = []
            if idx.exists():
                for line in idx.read_text(encoding="utf-8").splitlines()[-40:]:
                    line = line.strip()
                    if line:
                        try:
                            rows.append(json.loads(line))
                        except json.JSONDecodeError:
                            pass
            rows = list(reversed(rows))[:12]
            self._json(rows)
            return

        if path == "/api/usage":
            self._json(_usage(self.recorder.index))
            return

        if path.startswith("/api/fanout/"):
            job_id = path.rsplit("/", 1)[-1]
            with Handler.jobs_lock:
                job = Handler.jobs.get(job_id)
            if not job:
                self._json({"error": "没有这个任务"}, 404)
                return
            self._json(job)
            return
        self._json({"error": "not found"}, 404)

    def _handle_fanout(self, payload: dict) -> None:
        """把一个任务同时发给多个后端。

        立刻返回 job_id，结果在后台累积；界面轮询拿已完成的部分，
        这样"谁先答谁先出"，而不是等最慢的那个。
        """
        import uuid

        prompt = (payload.get("prompt") or "").strip()
        if not prompt:
            self._json({"error": "prompt 为空"}, 400)
            return

        raw_images = payload.get("images") or []
        images = [x for x in raw_images
                  if isinstance(x, str) and x.startswith("data:image/")][:4]

        targets = payload.get("targets") or None
        if isinstance(targets, list):
            targets = [t for t in targets if isinstance(t, str)] or None

        task = Task(prompt=prompt, kind=payload.get("kind") or "general",
                    images=images)
        job_id = uuid.uuid4().hex[:12]
        with Handler.jobs_lock:
            Handler.jobs[job_id] = {"results": [], "total": 0, "done": False}
            # 只留最近 20 个任务，避免长跑之后内存里堆一堆
            for old in list(Handler.jobs)[:-20]:
                Handler.jobs.pop(old, None)

        registry, recorder = self.registry, self.recorder

        def work() -> None:
            from .core.fanout import run_many

            def add(rec: dict) -> None:
                with Handler.jobs_lock:
                    job = Handler.jobs[job_id]
                    job["results"].append(rec)
                    job["total"] = len(job["results"])

            try:
                run_many(task, registry, recorder, targets=targets,
                         policy="fanout", on_result=add)
            finally:
                with Handler.jobs_lock:
                    Handler.jobs[job_id]["done"] = True

        threading.Thread(target=work, daemon=True).start()
        self._json({"job_id": job_id})

    def do_POST(self) -> None:
        path = self.path.split("?")[0]
        if path == "/api/shutdown":
            # 让网页能体面地关掉服务，就不需要用户去找那个黑窗口
            self._json({"ok": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return

        try:
            n = int(self.headers.get("Content-Length") or 0)
            payload = json.loads(self.rfile.read(n) or b"{}")
        except Exception as e:
            self._json({"error": f"bad request: {e}"}, 400)
            return

        if path == "/api/fanout":
            self._handle_fanout(payload)
            return

        if path != "/api/run":
            self._json({"error": "not found"}, 404)
            return

        prompt = (payload.get("prompt") or "").strip()
        if not prompt:
            self._json({"error": "prompt 为空"}, 400)
            return

        # 只接受 data:image/ 开头的，别让请求里塞进任意 URL 或路径
        raw_images = payload.get("images") or []
        images = [
            x for x in raw_images
            if isinstance(x, str) and x.startswith("data:image/")
        ][:4]

        from .core.messages import ImageTooLarge, check_images

        try:
            check_images(images)
        except ImageTooLarge as e:
            self._json({"error": str(e)}, 400)
            return

        to = payload.get("to")
        task = Task(prompt=prompt, kind=payload.get("kind") or "general",
                    images=images)
        # 敏感任务：界面上的"强制指定"也要让路给路由，只可能落到本地
        from .core.router import classify
        if to and classify(task) == "sensitive" and to != "ollama":
            to = None

        rec = dispatch(task, self.registry, self.recorder, force=to, policy="web")
        self._json(rec)

def _usage(index_path) -> dict:
    """把记录汇总成用量面板要的形状。和 CLI 的 triage usage 口径一致。"""
    import datetime as _dt

    idx = Path(index_path)
    rows: list[dict] = []
    if idx.exists():
        for line in idx.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                pass

    def agg(rs: list[dict]) -> dict:
        return {
            "n": len(rs),
            "ok": sum(1 for r in rs if r.get("ok")),
            "tin": sum((r.get("usage") or {}).get("in", 0) for r in rs),
            "tout": sum((r.get("usage") or {}).get("out", 0) for r in rs),
        }

    by_agent: dict[str, list[dict]] = {}
    for r in rows:
        name = r.get("agent")
        if not name:      # 全失败的记录没有 agent，不占一个后端名额
            continue
        by_agent.setdefault(name, []).append(r)

    by_day: dict[str, list[dict]] = {}
    for r in rows:
        by_day.setdefault((r.get("started_at") or "")[:10] or "-", []).append(r)

    today = _dt.date.today().isoformat()
    total = agg(rows)
    total["failed"] = sum(1 for r in rows if not r.get("agent"))

    return {
        "total": total,
        "today": agg(by_day.get(today, [])),
        "by_agent": [
            {"name": k, **agg(v)}
            for k, v in sorted(by_agent.items(), key=lambda kv: -len(kv[1]))
        ],
        "by_day": [
            {"day": k, **agg(v)}
            for k, v in sorted(by_day.items())[-7:]
        ],
    }


def _browser_running() -> bool:
    """粗查一下有没有浏览器进程。用 tasklist，避免引入 psutil。"""
    import subprocess

    try:
        out = subprocess.run(
            ["tasklist"], capture_output=True, text=True, timeout=8
        ).stdout.lower()
    except Exception:
        return True  # 查不出来就当能用，别用弹窗烦用户
    return any(n in out for n in ("msedge.exe", "chrome.exe", "firefox.exe"))


def _open_browser(url: str) -> bool:
    """打开浏览器，并确认它真的起来了。

    只判断"调用没报错"是不够的：Windows 上默认浏览器关联损坏时，
    调用会返回成功，但浏览器根本没启动——用户看到的就是"双击没反应"。
    """
    import subprocess

    candidates = [
        os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%ProgramFiles%\Mozilla Firefox\firefox.exe"),
    ]
    launched = False
    for exe in candidates:
        if os.path.exists(exe):
            try:
                subprocess.Popen([exe, url])
                launched = True
                break
            except Exception:
                continue
    if not launched:
        try:
            webbrowser.open(url)
            launched = True
        except Exception:
            pass
    if not launched:
        return False

    # 等一会儿，再看浏览器是不是真的活着
    import time

    for _ in range(6):
        time.sleep(0.8)
        if _browser_running():
            return True
    return False


def _say(msg: str) -> None:
    """有控制台就打印，没有就静默。

    注意：启动时不弹窗。MessageBox 是阻塞的，弹出来会卡住 serve_forever——
    "启动成功"的提示反而导致启动不了。
    """
    try:
        if sys.stdout is not None:
            print(msg, flush=True)
    except Exception:
        pass


def _warn(msg: str) -> None:
    """出错时才弹窗：pythonw 没有控制台，不弹窗用户就完全看不到。"""
    try:
        if sys.stdout is not None:
            print(msg, flush=True)
            return
    except Exception:
        pass
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(0, msg, "triage 工作台", 0x30)
    except Exception:
        pass


def _port_busy(host: str, port: int) -> bool:
    """能连上就说明有人已经在用了。"""
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex((host, port)) == 0


def serve(host: str = "127.0.0.1", port: int = 8765,
          home: Path = Path("."), open_browser: bool = True) -> None:
    from .cli import build_registry

    registry = build_registry()
    recorder = Recorder(home / "runs")

    Handler.registry = registry
    Handler.recorder = recorder
    Handler.home = home

    # 端口可能被上一次没关的窗口占着。自动往后找一个空的，否则双击会闪退。
    #
    # 注意不能用"试着 bind，失败就换"：HTTPServer 默认带 SO_REUSEADDR，
    # 而 Windows 上它允许重复绑定同一个端口——bind 会"成功"，但请求发不到你。
    # 所以先主动探测：能连通 = 有人在服务，直接跳过。
    httpd = None
    for p in range(port, port + 10):
        if _port_busy(host, p):
            continue
        try:
            httpd = ThreadingHTTPServer((host, p), Handler)
            port = p
            break
        except OSError:
            continue
    if httpd is None:
        print(f"{host}:{port}~{port + 9} 全被占用，换一个端口吧：triage serve --port 9000")
        return

    url = f"http://{host}:{port}"
    _say(f"triage 工作台已启动：{url}")
    _say("点网页底部的「退出工作台」可停止服务。")

    if open_browser:
        def _open() -> None:
            if not _open_browser(url):
                _warn(f"没能自动打开浏览器，请手动访问：{url}")

        threading.Timer(0.8, _open).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        httpd.shutdown()

    # 用 os._exit 而不是 return：ThreadingHTTPServer 有时会留下 daemon 线程，
    # 进程退不干净，用户会在任务管理器里看到残留的 pythonw。
    # 这里没有任何需要清理的资源（记录都已落盘），直接退出最干净。
    print("已停止。")
    import sys

    sys.stdout.flush()
    os._exit(0)
