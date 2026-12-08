"""命令行入口。三个命令就够：

  triage doctor      看每个后端现在能不能用
  triage run "..."   跑一件事
  triage kinds       看有哪些任务类型、分别派给谁
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .adapters.claude_code import ClaudeCodeAdapter
from .adapters.codex import CodexAdapter
from .adapters.doubao import DoubaoAdapter
from .adapters.gemini import GeminiAdapter
from .adapters.mock import MockAdapter
from .adapters.ollama import OllamaAdapter
from .core.adapter import Registry
from .core.recorder import Recorder
from .core.router import ROUTES
from .core.runner import dispatch
from .core.types import Task


def build_registry() -> Registry:
    # 在这里加载 .env，而不是在 main() 里。
    # 因为 main() 只是一个入口，脚本、测试、将来的 Web 服务都是别的入口——
    # 加载逻辑放在入口里，就一定会漏掉某一个。放在"所有入口都会经过的地方"才不会漏。
    # _load_dotenv 是幂等的：已存在的环境变量不会被覆盖。
    _load_dotenv(_home() / ".env")

    reg = Registry()
    for cls in (
        MockAdapter, OllamaAdapter, DoubaoAdapter,
        GeminiAdapter, ClaudeCodeAdapter, CodexAdapter,
    ):
        reg.register(cls())
    return reg


def _load_dotenv(path: Path = Path(".env")) -> None:
    """极简 .env 读取。不引入 python-dotenv，20 行足够。"""
    if not path.exists():
        return
    # utf-8-sig：记事本存 UTF-8 时会加 BOM，不处理的话第一个 key 会读不到
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip().lstrip("\ufeff")
        value = value.strip().strip('"').strip("'")
        if key and value and key not in os.environ:
            os.environ[key] = value


def cmd_doctor(_args: argparse.Namespace) -> int:
    reg = build_registry()
    print(f"{'后端':<14}{'可用':<8}{'单次成本':<12}说明")
    print("-" * 78)
    for ad in reg.all():
        ok, why = ad.available()
        mark = "✔" if ok else "✘"
        print(f"{ad.name:<14}{mark:<8}${ad.unit_cost_usd:<11.3f}{why}")
    print()
    print("提示：✘ 是正常的，说明还没配。只要有一个 ✔ 就能跑。")
    return 0


def cmd_kinds(_args: argparse.Namespace) -> int:
    for kind, chain in ROUTES.items():
        print(f"{kind:<20} -> {' > '.join(chain)}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    from .report import build_report

    out = args.home / "report.html"
    build_report(args.runs_dir / "index.jsonl", str(out))
    print(f"看板已生成: {out}")
    print("双击打开，或运行:  start report.html")
    return 0


def cmd_chat(args: argparse.Namespace) -> int:
    """交互模式：进去之后只管问，路由和记录都自动做。"""
    reg = build_registry()
    recorder = Recorder(args.runs_dir)
    kind, force = args.kind, args.to

    print("triage chat —— 直接问，Ctrl+C 或 /exit 退出")
    print("可用指令: /to <后端>  /kind <类型>  /doctor  /last  /help")
    print("-" * 60)

    while True:
        try:
            line = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见。")
            return 0

        if not line:
            continue
        if line in ("/exit", "/quit"):
            return 0
        if line == "/help":
            print("  /to <后端>   强制指定后端（如 /to gemini）；/to auto 恢复自动")
            print("  /kind <类型> 指定任务类型（如 /kind bulk_zh）")
            print("  /doctor      检查后端状态")
            print("  /last        看上一次的完整记录")
            continue
        if line == "/doctor":
            cmd_doctor(args)
            continue
        if line.startswith("/to "):
            v = line[4:].strip()
            force = None if v in ("auto", "自动") else v
            print(f"  后端 -> {force or '自动路由'}")
            continue
        if line.startswith("/kind "):
            kind = line[6:].strip()
            print(f"  类型 -> {kind}")
            continue
        if line == "/last":
            idx = args.runs_dir / "index.jsonl"
            if idx.exists():
                last = idx.read_text(encoding="utf-8").strip().splitlines()[-1]
                print(json.dumps(json.loads(last), ensure_ascii=False, indent=2))
            continue

        task = Task(prompt=line, kind=kind, tags=args.tag or [])
        rec = dispatch(
            task, reg, recorder, force=force, policy=args.policy,
            on_attempt=_attempt_printer,
        )
        print()
        print(rec["text"] or "(无输出)")
        print(
            f"\n[{rec['agent'] or '失败'} · {rec['kind']} · "
            f"{rec['latency_ms']} ms · ${rec['cost_usd']:.4f}]"
        )
        if rec.get("attempts"):
            for a in rec["attempts"]:
                print(f"  跳过 {a['agent']}: {a.get('skipped') or a.get('error')}")


def _attempt_printer(name: str, msg: str) -> None:
    """告诉用户"现在正在试谁"。没有这一行，后端卡住时用户面对的是黑屏。"""
    if msg == "start":
        print(f"  → 正在试 {name} ...", file=sys.stderr, flush=True)
    elif msg.startswith("skip "):
        print(f"  · 跳过 {name}：{msg[5:]}", file=sys.stderr, flush=True)


def cmd_usage(args: argparse.Namespace) -> int:
    """汇总本地记录里的调用次数和 token 用量。

    注意口径：这是"我发出去的请求"，不等于"平台扣的费用"。
    平台可能命中缓存、重试、或者扣在免费额度里，两边对不上是正常的。
    要核对真实花费，去各家的控制台看账单。
    """
    idx = args.runs_dir / "index.jsonl"
    if not idx.exists():
        print("还没有运行记录。")
        return 1

    rows = []
    for line in idx.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue

    if args.days:
        from datetime import datetime, timedelta

        cut = (datetime.now() - timedelta(days=args.days)).isoformat()
        rows = [r for r in rows if (r.get("started_at") or "") >= cut]

    if not rows:
        print("这个时间范围内没有记录。")
        return 1

    def agg(rs):
        n = len(rs)
        ok = sum(1 for r in rs if r.get("ok"))
        tin = sum((r.get("usage") or {}).get("in", 0) for r in rs)
        tout = sum((r.get("usage") or {}).get("out", 0) for r in rs)
        return n, ok, tin, tout

    print(f"数据来源: {idx}")
    print(f"记录条数: {len(rows)}\n")

    by_agent: dict[str, list] = {}
    for r in rows:
        by_agent.setdefault(r.get("agent") or "(失败)", []).append(r)

    print(f"{'后端':<14}{'次数':>6}{'成功':>7}{'输入token':>12}{'输出token':>12}")
    print("-" * 52)
    for name, rs in sorted(by_agent.items(), key=lambda kv: -len(kv[1])):
        n, ok, tin, tout = agg(rs)
        print(f"{name:<14}{n:>6}{ok:>7}{tin:>12}{tout:>12}")

    n, ok, tin, tout = agg(rows)
    print("-" * 52)
    print(f"{'合计':<14}{n:>6}{ok:>7}{tin:>12}{tout:>12}")

    # 按天
    by_day: dict[str, list] = {}
    for r in rows:
        day = (r.get("started_at") or "")[:10] or "(无日期)"
        by_day.setdefault(day, []).append(r)

    print(f"\n{'日期':<14}{'次数':>6}{'输入token':>12}{'输出token':>12}")
    print("-" * 46)
    for day in sorted(by_day):
        rs = by_day[day]
        _, _, tin, tout = agg(rs)
        print(f"{day:<14}{len(rs):>6}{tin:>12}{tout:>12}")

    print("\n提示：这是本地发出的请求量，不等于平台扣费。")
    print("     真实花费请去各平台控制台核对：")
    print("     豆包 → https://console.volcengine.com/ark  （费用中心）")
    print("     Gemini → https://aistudio.google.com/apikey （配额）")
    return 0


def cmd_panel(args: argparse.Namespace) -> int:
    """把同一个问题同时发给多个后端，谁先答谁先出。"""
    import threading
    import time

    from .core.fanout import run_many

    reg = build_registry()
    task = Task(prompt=args.prompt, kind=args.kind, tags=args.tag or [])
    targets = args.to or None

    lock = threading.Lock()
    stats = {"ok": 0, "total": 0}

    def show(rec: dict) -> None:
        with lock:
            stats["total"] += 1
            if rec["ok"]:
                stats["ok"] += 1
            head = f"{rec['agent'] or '?'}  ·  {rec['latency_ms']} ms"
            if not rec["ok"]:
                why = (rec.get("attempts") or [{}])[0]
                print(f"\n【{head}】 ✘ {why.get('skipped') or why.get('error') or '失败'}",
                      flush=True)
                return
            print(f"\n【{head}】", flush=True)
            print("-" * 72, flush=True)
            print((rec["text"] or "").strip() or "(空)", flush=True)

    print(f"广播给: {', '.join(targets) if targets else '所有可用后端'}")
    print("=" * 72, flush=True)
    t0 = time.time()
    run_many(task, reg, Recorder(args.runs_dir), targets=targets,
             policy=args.policy, on_result=show)
    elapsed = int((time.time() - t0) * 1000)

    print("\n" + "=" * 72)
    print(f"{stats['ok']}/{stats['total']} 个后端作答，总耗时 {elapsed} ms")
    return 0 if stats["ok"] else 1


def cmd_serve(args: argparse.Namespace) -> int:
    from .web import serve

    serve(host=args.host, port=args.port, home=args.home,
          open_browser=not args.no_browser)
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    reg = build_registry()
    images: list[str] = []
    for img_path in args.image or []:
        from .core.messages import from_path

        try:
            images.append(from_path(img_path))
        except FileNotFoundError as e:
            print(f"跳过图片: {e}", file=sys.stderr)

    if images:
        from .core.messages import ImageTooLarge, check_images

        try:
            check_images(images)
        except ImageTooLarge as e:
            print(f"图片太大: {e}", file=sys.stderr)
            return 2

    # --file 不只是给路由猜类型用的：内容要真的读出来塞进 prompt，
    # 否则模型看到的是一个它根本打不开的路径。
    from .core.documents import build_prompt

    prompt_text = build_prompt(args.prompt, args.file or [])

    task = Task(
        prompt=prompt_text,
        kind=args.kind,
        tags=args.tag or [],
        files=args.file or [],
        images=images,
        thinking=True if args.thinking else None,
        budget_usd=args.budget,
        timeout_s=args.timeout,
    )
    rec = dispatch(
        task, reg, Recorder(args.runs_dir), force=args.to, policy=args.policy,
        on_attempt=_attempt_printer,
    )

    if args.json:
        print(json.dumps(rec, ensure_ascii=False, indent=2))
    else:
        print(f"任务   {rec['task_id']}")
        print(f"类型   {rec['kind']}")
        print(f"后端   {rec['agent'] or '(全部失败)'}")
        print(f"结果   {'成功' if rec['ok'] else '失败'}")
        print(f"耗时   {rec['latency_ms']} ms")
        print(f"成本   ${rec['cost_usd']:.4f}")
        print(f"记录   {rec['trace_dir'] or '-'}")
        print("-" * 60)
        print(rec["text"] or "(无输出)")
        if rec.get("attempts"):
            print("-" * 60)
            print("尝试过的后端：")
            for a in rec["attempts"]:
                why = a.get("skipped") or a.get("error") or "?"
                print(f"  - {a['agent']}: {why}")

    return 0 if rec["ok"] else 1


def _home() -> Path:
    """项目根目录。所有文件（.env / runs / report.html）都以它为基准。

    这样你可以在任意目录敲 triage，不用先 cd 过来。
    想换个数据目录就设环境变量 TRIAGE_HOME。
    """
    env = os.getenv("TRIAGE_HOME")
    if env:
        return Path(env).expanduser().resolve()
    return Path(__file__).resolve().parents[1]


def main(argv: list[str] | None = None) -> int:
    home = _home()
    _load_dotenv(home / ".env")

    p = argparse.ArgumentParser(
        prog="triage", description="按任务类型把活派给合适的 AI 后端"
    )
    p.add_argument(
        "--runs-dir", default=None,
        help="记录输出目录（默认 <项目根>/runs）",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doctor", help="检查每个后端能不能用").set_defaults(func=cmd_doctor)
    sub.add_parser("kinds", help="查看任务类型与路由表").set_defaults(func=cmd_kinds)

    pn = sub.add_parser("panel", help="同题广播：同时发给多个后端")
    pn.add_argument("prompt", help="要问的问题")
    pn.add_argument("--kind", default="general", help="任务类型")
    pn.add_argument("--tag", action="append", help="标签，可重复")
    pn.add_argument("--to", action="append", help="指定后端，可重复；不填=所有可用后端")
    pn.add_argument("--policy", default="fanout", help="写进记录的策略名")
    pn.set_defaults(func=cmd_panel)
    u = sub.add_parser("usage", help="查看调用次数与 token 用量")
    u.add_argument("--days", type=int, default=None, help="只看最近 N 天")
    u.set_defaults(func=cmd_usage)

    sub.add_parser("report", help="生成静态 HTML 看板").set_defaults(func=cmd_report)

    s = sub.add_parser("serve", help="启动本地可视化工作台")
    s.add_argument("--host", default="127.0.0.1", help="监听地址，默认只本机")
    s.add_argument("--port", type=int, default=8765, help="端口")
    s.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")
    s.set_defaults(func=cmd_serve)

    c = sub.add_parser("chat", help="交互模式：进去只管问")
    c.add_argument("--kind", default="general", help="默认任务类型")
    c.add_argument("--to", default=None, help="固定后端，跳过路由")
    c.add_argument("--tag", action="append", help="给每条消息打的标签")
    c.add_argument("--policy", default="auto", help="策略名，写进记录")
    c.set_defaults(func=cmd_chat)

    r = sub.add_parser("run", help="派一件事出去")
    r.add_argument("prompt", help="要做的事，一句话")
    r.add_argument("--kind", default="general", help="任务类型（见 triage kinds）")
    r.add_argument("--tag", action="append", help="标签，可重复：--tag edit --tag zh")
    r.add_argument("--file", action="append",
                   help="附件路径，可重复（PDF/文本，内容会读出来发给模型）")
    r.add_argument("--image", action="append", help="图片路径，可重复（豆包/Gemini 支持看图）")
    r.add_argument("--thinking", action="store_true",
                   help="对这条任务开启深度思考（默认跟随后端设置）")
    r.add_argument("--to", default=None, help="强制指定后端，跳过路由")
    r.add_argument("--policy", default="auto", help="策略名，写进记录用于分组对比")
    r.add_argument("--budget", type=float, default=0.50, help="预算上限（美元）")
    r.add_argument("--timeout", type=int, default=120, help="超时（秒），API 后端最多按 120 算")
    r.add_argument("--json", action="store_true", help="输出完整 JSON 记录")
    r.set_defaults(func=cmd_run)

    args = p.parse_args(argv)
    args.home = home
    args.runs_dir = Path(args.runs_dir) if args.runs_dir else home / "runs"
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
