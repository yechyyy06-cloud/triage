"""多模态消息构造。

豆包和 Gemini 都走 OpenAI 兼容接口，图片格式也一样：
纯文本时 content 是字符串，带图片时是一个内容块列表。

这一层单独抽出来，是为了让"带图"这件事只在两个适配器里各写一行，
而不是每个后端复制一份拼接逻辑。
"""

from __future__ import annotations

from typing import Any

MAX_IMAGES = 4
MAX_TOTAL_BYTES = 12 * 1024 * 1024  # 12MB，超过大多数模型的单请求上限


class ImageTooLarge(ValueError):
    pass


def check_images(images: list[str]) -> None:
    """数量和体积的粗检查。宁可在这里拒绝，也不要让请求发出去再被服务端打回。"""
    if len(images) > MAX_IMAGES:
        raise ImageTooLarge(f"最多 {MAX_IMAGES} 张图，现在有 {len(images)} 张")

    total = sum(len(x) for x in images)
    if total > MAX_TOTAL_BYTES:
        raise ImageTooLarge(
            f"图片总大小约 {total / 1024 / 1024:.1f} MB，超过上限 "
            f"{MAX_TOTAL_BYTES / 1024 / 1024:.0f} MB。请压缩或减少张数。"
        )


def build_user_content(prompt: str, images: list[str] | None = None) -> Any:
    """返回 OpenAI 格式的 content。

    - 没有图片：返回字符串（最省事，也兼容不支持多模态的模型）
    - 有图片：返回 [{"type":"text"}, {"type":"image_url"}, ...]
    """
    if not images:
        return prompt

    check_images(images)
    parts: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
    for img in images:
        parts.append({"type": "image_url", "image_url": {"url": img}})
    return parts


def from_path(path) -> str:
    """读本地图片文件 → data URL。命令行 --image 用。"""
    from pathlib import Path

    p = Path(path).expanduser()
    if not p.exists():
        raise FileNotFoundError(f"找不到图片: {p}")
    ext = p.suffix.lower().lstrip(".")
    mime = {
        "png": "image/png",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "webp": "image/webp",
        "gif": "image/gif",
    }.get(ext, "image/png")
    return to_data_url(p.read_bytes(), mime)


def to_data_url(raw: bytes, mime: str = "image/png") -> str:
    """文件字节 → data URL。网页上传和命令行读文件都走这里。"""
    import base64

    return f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"
