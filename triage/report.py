"""静态看板生成器：把 runs/index.jsonl 变成一个单文件 HTML。

设计原则：
  1. 只读，绝不写 runs/ —— UI 不能改变实验数据
  2. 单文件、零依赖、内联 CSS —— 双击就能开，能直接截图进 README
  3. 数据多了也不卡 —— 表格只显示最近 N 条
"""

from __future__ import annotations

import json
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

CSS = """
:root{
  --bg:#0e1116; --panel:#161b22; --line:#232a33; --fg:#e6edf3;
  --dim:#8b949e; --ok:#3fb950; --bad:#f85149; --accent:#58a6ff;
}
*{box-sizing:border-box}
body{margin:0;padding:32px;background:var(--bg);color:var(--fg);
  font:14px/1.6 -apple-system,"Segoe UI",system-ui,sans-serif}
h1{font-size:22px;margin:0 0 4px}
.sub{color:var(--dim);font-size:13px;margin-bottom:28px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));
  gap:12px;margin-bottom:28px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:16px}
.card .k{color:var(--dim);font-size:12px;margin-bottom:6px}
.card .v{font-size:26px;font-weight:600;font-variant-numeric:tabular-nums}
.card .v.ok{color:var(--ok)}
.card .v.bad{color:var(--bad)}
section{margin-bottom:28px}
h2{font-size:14px;color:var(--dim);font-weight:500;margin:0 0 10px;
  text-transform:uppercase;letter-spacing:.06em}
table{width:100%;border-collapse:collapse;background:var(--panel);
  border:1px solid var(--line);border-radius:10px;overflow:hidden}
th,td{padding:9px 12px;text-align:left;border-bottom:1px solid var(--line);
  font-size:13px;white-space:nowrap}
th{color:var(--dim);font-weight:500;background:#12171e}
tr:last-child td{border-bottom:none}
td.num{font-variant-numeric:tabular-nums}
.tag{display:inline-block;padding:1px 7px;border-radius:20px;font-size:12px;
  border:1px solid var(--line)}
.tag.ok{color:var(--ok);border-color:#1f4429;background:#0d1f14}
.tag.bad{color:var(--bad);border-color:#4a1f1e;background:#1f0d0d}
.bar{display:flex;align-items:center;gap:10px;margin-bottom:8px}
.bar .name{width:110px;color:var(--dim);font-size:13px}
.bar .track{flex:1;height:20px;background:var(--panel);
  border:1px solid var(--line);border-radius:5px;overflow:hidden}
.bar .fill{height:100%;background:linear-gradient(90deg,#1f6feb,#58a6ff);
  border-radius:4px 0 0 4px}
.bar .cnt{width:70px;text-align:right;font-variant-numeric:tabular-nums;
  color:var(--dim);font-size:12px}
.empty{color:var(--dim);padding:24px;text-align:center}
"""


def _load(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue  # 坏行直接跳过，别让看板因为一行崩掉
    return rows


def _esc(s: Any) -> str:
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _bar_block(title: str, counter: dict[str, int]) -> str:
    if not counter:
        return ""
    peak = max(counter.values()) or 1
    total = sum(counter.values())
    rows = []
    for name, n in sorted(counter.items(), key=lambda kv: -kv[1]):
        pct = round(n / peak * 100, 1)
        rows.append(
            f'<div class="bar"><div class="name">{_esc(name)}</div>'
            f'<div class="track"><div class="fill" style="width:{pct}%"></div></div>'
            f'<div class="cnt">{n} ({n / total * 100:.0f}%)</div></div>'
        )
    return f"<section><h2>{_esc(title)}</h2>{''.join(rows)}</section>"


def build_report(runs_file: str = "runs/index.jsonl", out: str = "report.html",
                 limit: int = 30) -> Path:
    rows = _load(Path(runs_file))
    out_path = Path(out)

    total = len(rows)
    ok_n = sum(1 for r in rows if r.get("ok"))
    cost = sum(float(r.get("cost_usd") or 0) for r in rows)
    lat = sorted(int(r.get("latency_ms") or 0) for r in rows if r.get("latency_ms"))
    # 用中位数而不是平均值：一次 126 秒的冷启动会把均值拉高 5 倍，
    # 而中位数才反映"你实际感受到的"速度。
    med_lat = int(statistics.median(lat)) if lat else 0

    by_agent: dict[str, int] = defaultdict(int)
    by_kind: dict[str, int] = defaultdict(int)
    for r in rows:
        by_agent[str(r.get("agent") or "(失败)")] += 1
        by_kind[str(r.get("kind") or "未知")] += 1

    rec = list(reversed(rows))[:limit]
    trs = []
    for r in rec:
        ok = r.get("ok")
        badge = '<span class="tag ok">成功</span>' if ok else '<span class="tag bad">失败</span>'
        usage = r.get("usage") or {}
        trs.append(
            "<tr>"
            f'<td class="num">{_esc(str(r.get("run_id", ""))[-8:])}</td>'
            f"<td>{_esc(r.get('agent') or '-')}</td>"
            f"<td>{_esc(r.get('kind') or '-')}</td>"
            f"<td>{badge}</td>"
            f'<td class="num">{usage.get("in", 0)} / {usage.get("out", 0)}</td>'
            f'<td class="num">{int(r.get("latency_ms") or 0)}</td>'
            f'<td class="num">${float(r.get("cost_usd") or 0):.4f}</td>'
            f"<td>{_esc(r.get('policy') or '-')}</td>"
            "</tr>"
        )
    table = (
        "<section><h2>最近运行</h2><table><thead><tr>"
        "<th>run</th><th>后端</th><th>类型</th><th>结果</th>"
        "<th>token 入/出</th><th>耗时 ms</th><th>成本</th><th>策略</th>"
        "</tr></thead><tbody>"
        + ("".join(trs) if trs else '<tr><td colspan="8" class="empty">还没有运行记录</td></tr>')
        + "</tbody></table></section>"
    )

    ok_cls = "ok" if total and ok_n == total else ""
    rate = f"{ok_n}/{total}" if total else "0/0"

    html = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>triage · 运行看板</title><style>{CSS}</style></head>
<body>
<h1>triage · 运行看板</h1>
<div class="sub">数据来源：{_esc(runs_file)} · 共 {total} 次运行</div>

<div class="cards">
  <div class="card"><div class="k">总运行</div><div class="v">{total}</div></div>
  <div class="card"><div class="k">成功率</div><div class="v {ok_cls}">{rate}</div></div>
  <div class="card"><div class="k">累计成本</div><div class="v">${cost:.4f}</div></div>
  <div class="card"><div class="k">中位耗时</div><div class="v">{med_lat}<span style="font-size:13px;color:var(--dim)"> ms</span></div></div>
</div>

{_bar_block("后端分布", by_agent)}
{_bar_block("任务类型分布", by_kind)}
{table}

<div class="sub" style="margin-top:28px">
  由 <code>triage report</code> 生成 · 单文件、离线可看、零依赖
</div>
</body></html>"""

    out_path.write_text(html, encoding="utf-8")
    return out_path
