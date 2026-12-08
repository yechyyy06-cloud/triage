"""把附件变成模型能读的文字。

为什么需要这一层：
  模型没有硬盘。`Task.files` 里存的路径对"派给另一个 agent"是有意义的
  （它自己能去读），但直接问模型时，路径等于什么都没给。
  所以要在发出去之前，把文件内容抽成文字，拼进 prompt。

支持的格式：
  - 纯文本：.txt .md .py .json .csv .log .yaml .toml
  - PDF：用 pypdf 抽文字（扫描件抽不出来，那需要 OCR）
"""

from __future__ import annotations

from pathlib import Path

# 单个文件最多塞多少字；超了截断，否则长文档会烧掉整个额度
MAX_CHARS_PER_FILE = 60_000
# 所有附件加起来的上限
MAX_TOTAL_CHARS = 120_000

TEXT_SUFFIXES = {
    ".txt", ".md", ".markdown", ".py", ".js", ".ts", ".json", ".csv",
    ".log", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".html", ".css",
    ".java", ".c", ".cpp", ".h", ".go", ".rs", ".sql", ".sh", ".bat",
}


class UnsupportedFile(ValueError):
    pass


def _read_pdf_stream(data: bytes) -> str:
    import io

    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    chunks: list[str] = []
    for i, page in enumerate(reader.pages, 1):
        try:
            t = page.extract_text() or ""
        except Exception:
            t = ""
        if t.strip():
            chunks.append(f"[第 {i} 页]\n{t.strip()}")
    if not chunks:
        raise UnsupportedFile("这个 PDF 抽不出文字（可能是扫描件），需要 OCR 才能读")
    return "\n\n".join(chunks)


def _decode(raw: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "gbk"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def extract(path: str | Path) -> tuple[str, str]:
    """返回 (文件名, 正文)。失败抛 UnsupportedFile 或 FileNotFoundError。"""
    p = Path(path).expanduser()
    if not p.exists():
        raise FileNotFoundError(f"找不到文件: {p}")

    suffix = p.suffix.lower()
    if suffix == ".pdf":
        return p.name, _read_pdf_stream(p.read_bytes())
    if suffix in TEXT_SUFFIXES:
        return p.name, _decode(p.read_bytes())

    raise UnsupportedFile(
        f"暂不支持 {suffix or '(无后缀)'} 格式；目前支持 PDF 和文本类文件"
    )


def extract_bytes(name: str, data: bytes) -> tuple[str, str]:
    """网页上传走这条路：浏览器给的是字节，不是路径。"""
    suffix = Path(name).suffix.lower()
    if suffix == ".pdf":
        return name, _read_pdf_stream(data)
    if suffix in TEXT_SUFFIXES:
        return name, _decode(data)
    raise UnsupportedFile(
        f"暂不支持 {suffix or '(无后缀)'} 格式；目前支持 PDF 和文本类文件"
    )


def _render(prompt: str, blocks: list[str], skipped: list[str]) -> str:
    if not blocks:
        note = "；".join(skipped) if skipped else "没有可读取的附件"
        return f"{prompt}\n\n（附注：{note}）"
    parts = [prompt, "", *blocks]
    if skipped:
        parts.append("（以下附件未能读取：" + "；".join(skipped) + "）")
    return "\n\n".join(parts)


def _clip(name: str, text: str, budget: int) -> tuple[str, int]:
    if len(text) > budget:
        text = text[:budget] + "\n…（内容过长，已截断）"
    return f"--- 附件：{name}（{len(text)} 字）---\n{text}", len(text)


def build_prompt(prompt: str, files: list[str | Path] | None = None) -> str:
    """把附件正文拼到问题后面。没有可用附件时原样返回。"""
    if not files:
        return prompt

    blocks: list[str] = []
    skipped: list[str] = []
    total = 0

    for f in files:
        try:
            name, text = extract(f)
        except (UnsupportedFile, FileNotFoundError) as e:
            skipped.append(f"{Path(str(f)).name}: {e}")
            continue
        block, n = _clip(name, text, min(MAX_CHARS_PER_FILE,
                                        max(0, MAX_TOTAL_CHARS - total)))
        total += n
        blocks.append(block)

    return _render(prompt, blocks, skipped)


def build_prompt_from_uploads(prompt: str, uploads: list[tuple[str, bytes]]) -> str:
    """网页上传的附件：(文件名, 字节) 列表 → 拼好的 prompt。"""
    if not uploads:
        return prompt

    blocks: list[str] = []
    skipped: list[str] = []
    total = 0

    for name, data in uploads:
        try:
            fname, text = extract_bytes(name, data)
        except (UnsupportedFile, FileNotFoundError) as e:
            skipped.append(f"{name}: {e}")
            continue
        block, n = _clip(fname, text, min(MAX_CHARS_PER_FILE,
                                          max(0, MAX_TOTAL_CHARS - total)))
        total += n
        blocks.append(block)

    return _render(prompt, blocks, skipped)
