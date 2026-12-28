"""Picture files for the review site pages.

Write a picture as PNG. When lossless WebP is at least 30% smaller and has the same
pixels, write WebP instead. The resolution stays as it is.
"""
from __future__ import annotations

import io
from pathlib import Path

from PIL import Image


def write_picture(data: Path | bytes, out_dir: Path, base: str) -> tuple[str, int, int]:
    from pathlib import Path as _Path
    if isinstance(data, _Path):
        raw = data.read_bytes()
    else:
        raw = data
    im = Image.open(io.BytesIO(raw))
    w, h = im.size
    webp = None
    buf = io.BytesIO()
    im.save(buf, "WEBP", lossless=True, method=6)
    candidate = buf.getvalue()
    if len(candidate) <= int(len(raw) * 0.70):
        rgba = im.convert("RGBA")
        with Image.open(io.BytesIO(candidate)) as check:
            if check.size == (w, h) and check.convert("RGBA").tobytes() == rgba.tobytes():
                webp = candidate
    if webp is not None:
        dest = out_dir / (base + ".webp")
        dest.write_bytes(webp)
    else:
        dest = out_dir / (base + ".png")
        dest.write_bytes(raw)
    return dest.name, w, h
