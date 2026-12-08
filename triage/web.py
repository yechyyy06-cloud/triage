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

from .webui import HTML  # noqa: E402  界面单独一个文件，改样式不用碰服务端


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

        task = Task(prompt=_prompt_with_docs(payload, prompt),
                    kind=payload.get("kind") or "general",
                    images=images, thinking=_thinking_of(payload))
        job_id = uuid.uuid4().hex[:12]
        with Handler.jobs_lock:
            Handler.jobs[job_id] = {"results": [], "total": 0, "expected": 0,
                                    "done": False}
            # 只留最近 20 个任务，避免长跑之后内存里堆一堆
            for old in list(Handler.jobs)[:-20]:
                Handler.jobs.pop(old, None)

        registry, recorder = self.registry, self.recorder

        def work() -> None:
            from .core.fanout import run_many

            def start(names: list[str]) -> None:
                with Handler.jobs_lock:
                    Handler.jobs[job_id]["expected"] = len(names)

            def add(rec: dict) -> None:
                with Handler.jobs_lock:
                    job = Handler.jobs[job_id]
                    job["results"].append(rec)
                    job["total"] = len(job["results"])

            try:
                run_many(task, registry, recorder, targets=targets,
                         policy="fanout", on_result=add, on_start=start)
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
        task = Task(prompt=_prompt_with_docs(payload, prompt),
                    kind=payload.get("kind") or "general",
                    images=images, thinking=_thinking_of(payload))
        # 敏感任务：界面上的"强制指定"也要让路给路由，只可能落到本地
        from .core.router import classify
        if to and classify(task) == "sensitive" and to != "ollama":
            to = None

        rec = dispatch(task, self.registry, self.recorder, force=to, policy="web")
        self._json(rec)

def _prompt_with_docs(payload: dict, prompt: str) -> str:
    """把网页上传的附件（base64）抽成文字拼进 prompt。

    浏览器不能直接把 PDF 变成文字，所以传字节上来，服务端解析。
    """
    import base64 as _b64

    docs = payload.get("documents") or []
    uploads: list[tuple[str, bytes]] = []
    for d in docs[:3]:
        if not isinstance(d, dict):
            continue
        name = str(d.get("name") or "附件")
        data = str(d.get("data") or "")
        if "base64," not in data:
            continue
        try:
            uploads.append((name, _b64.b64decode(data.split("base64,", 1)[1])))
        except Exception:
            continue

    if not uploads:
        return prompt

    from .core.documents import build_prompt_from_uploads

    try:
        return build_prompt_from_uploads(prompt, uploads)
    except Exception as e:
        return f"{prompt}\n\n（附件读取失败：{e}）"


def _thinking_of(payload: dict) -> bool | None:
    """界面上的「深度思考」开关 → Task.thinking。

    None 表示"跟随后端默认"，这样不勾也不取消时行为和以前完全一样。
    """
    v = payload.get("thinking")
    if v is True:
        return True
    if v is False:
        return False
    return None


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
