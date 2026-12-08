"""路由和记录的单元测试。

刻意不依赖 pytest：`python tests/test_router.py` 就能跑。
入门阶段，少一个依赖就少一个卡住你的理由。
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from triage.core.adapter import Registry  # noqa: E402
from triage.core.recorder import Recorder  # noqa: E402
from triage.core.router import ROUTES, classify  # noqa: E402
from triage.core.runner import dispatch  # noqa: E402
from triage.core.types import Task  # noqa: E402
from triage.adapters.mock import MockAdapter  # noqa: E402


def test_classify_by_tag():
    assert classify(Task(prompt="x", tags=["mock"])) == "mock"
    assert classify(Task(prompt="x", tags=["edit"])) == "single_file_patch"
    assert classify(Task(prompt="x", tags=["edit"], files=[f"f{i}.py" for i in range(9)])) == "repo_refactor"
    assert classify(Task(prompt="x", files=["paper.pdf"])) == "multimodal_long"
    assert classify(Task(prompt="x", tags=["zh", "bulk"])) == "bulk_zh"
    assert classify(Task(prompt="x", tags=["translate"])) == "translate"
    assert classify(Task(prompt="x")) == "general"


def test_explicit_kind_wins():
    assert classify(Task(prompt="x", kind="repo_refactor", tags=["mock"])) == "mock"
    assert classify(Task(prompt="x", kind="repo_refactor")) == "repo_refactor"


def test_build_user_content_plain():
    """没有图片时返回纯字符串——最省事，也兼容不支持多模态的模型。"""
    from triage.core.messages import build_user_content

    assert build_user_content("你好") == "你好"
    assert build_user_content("你好", []) == "你好"


def test_build_user_content_with_images():
    """有图片时返回内容块列表，图片走 image_url。"""
    from triage.core.messages import build_user_content

    img = "data:image/png;base64,AAAA"
    content = build_user_content("这是什么", [img])
    assert isinstance(content, list)
    assert content[0] == {"type": "text", "text": "这是什么"}
    assert content[1]["type"] == "image_url"
    assert content[1]["image_url"]["url"] == img


def test_image_limits():
    """图片数量和体积要有上限，别等请求发出去被服务端打回。"""
    from triage.core.messages import MAX_IMAGES, ImageTooLarge, check_images

    check_images([])  # 空列表不报错
    check_images(["data:image/png;base64,AA"] * MAX_IMAGES)

    try:
        check_images(["x"] * (MAX_IMAGES + 1))
        raise AssertionError("超过数量上限应该报错")
    except ImageTooLarge:
        pass

    try:
        check_images(["x" * (13 * 1024 * 1024)])
        raise AssertionError("超过体积上限应该报错")
    except ImageTooLarge:
        pass


def test_documents_text():
    """文本附件要真的读进 prompt，而不是只把路径塞进去。"""
    import tempfile
    from pathlib import Path

    from triage.core.documents import build_prompt

    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "note.txt"
        p.write_text("准确率 92.3%，样本 1200", encoding="utf-8")

        out = build_prompt("准确率是多少", [p])
        assert "准确率 92.3%" in out, "文件内容没被读进来"
        assert "准确率是多少" in out, "原问题丢了"
        assert "note.txt" in out, "没标出附件名"


def test_documents_unsupported_is_skipped():
    """不支持的格式不能让整条请求炸掉，跳过并注明。"""
    import tempfile
    from pathlib import Path

    from triage.core.documents import build_prompt

    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "x.docx"
        p.write_bytes(b"not a real docx")

        out = build_prompt("看看这个", [p])
        assert "看看这个" in out
        assert "未能读取" in out or "附注" in out


def test_documents_truncation():
    """超长附件要截断，别一篇文章把额度烧穿。"""
    import tempfile
    from pathlib import Path

    from triage.core.documents import MAX_CHARS_PER_FILE, build_prompt

    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "big.txt"
        p.write_text("啊" * (MAX_CHARS_PER_FILE + 5000), encoding="utf-8")

        out = build_prompt("总结", [p])
        assert "已截断" in out
        assert len(out) < MAX_CHARS_PER_FILE + 2000


def test_sensitive_beats_everything():
    """敏感任务必须只走本地，不能被 .pdf 这类特征抢走。"""
    assert classify(Task(prompt="x", tags=["sensitive"])) == "sensitive"
    assert classify(Task(prompt="x", tags=["private"], files=["a.pdf"])) == "sensitive"
    assert ROUTES["sensitive"] == ["ollama"], "敏感类型的候选链必须只有一项"


def test_every_kind_has_a_route():
    for kind in ROUTES:
        assert ROUTES[kind], f"{kind} 没有候选后端"


def test_dispatch_records_and_succeeds():
    reg = Registry()
    reg.register(MockAdapter())
    with tempfile.TemporaryDirectory() as tmp:
        rec = dispatch(Task(prompt="跑一下", tags=["mock"]), reg, Recorder(tmp))
        assert rec["ok"] is True
        assert rec["agent"] == "mock"
        assert Path(tmp, "index.jsonl").exists()


def test_dispatch_falls_back_when_unavailable():
    """所有真后端都没配，只有 mock —— 但路由表里 mock 只在 mock 类型出现。
    所以要验证：一个都不可用时，必须干净地失败而不是抛异常。
    """
    reg = Registry()
    reg.register(MockAdapter())
    with tempfile.TemporaryDirectory() as tmp:
        # general 类型不会路由到 mock，真后端又全都不可用
        rec = dispatch(Task(prompt="x", kind="general"), reg, Recorder(tmp))
        if rec["ok"]:
            return  # 本机恰好配了某个真后端，跳过
        assert rec["text"] == ""
        assert isinstance(rec["attempts"], list)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"\n{len(fns)} 个测试全部通过")
