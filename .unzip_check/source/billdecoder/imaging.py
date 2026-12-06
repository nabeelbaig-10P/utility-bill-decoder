"""Image intake: normalise uploads for the vision models and cut zoomed tiles for re-reads.

No deskew or binarisation: vision models cope with tilt better than naive preprocessing.
"""
from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

from .errors import ImageTooSmall, ImageUnreadable

try:  # HEIC support is optional at import time; absence just means HEIC uploads are unreadable.
    import pillow_heif

    pillow_heif.register_heif_opener()
except ImportError:  # pragma: no cover
    pass

MIN_SHORT_SIDE = 500


@dataclass(frozen=True)
class PreparedImage:
    sha256: str  # of the ORIGINAL bytes: the bill's identity
    filename: str
    png_bytes: bytes
    width: int
    height: int


def _to_png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=False, compress_level=6)
    return buf.getvalue()


def prepare(image_bytes: bytes, filename: str) -> PreparedImage:
    if not image_bytes:
        raise ImageUnreadable(f"{filename}: empty file")
    try:
        with Image.open(io.BytesIO(image_bytes)) as opened:
            opened.load()
            img = ImageOps.exif_transpose(opened)
            img = img.convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, EOFError) as exc:
        raise ImageUnreadable(f"{filename}: cannot decode image ({type(exc).__name__}: {exc})") from exc
    width, height = img.size
    if min(width, height) < MIN_SHORT_SIDE:
        raise ImageTooSmall(
            f"{filename}: image is {width}x{height}px; short side must be at least {MIN_SHORT_SIDE}px"
        )
    return PreparedImage(
        sha256=hashlib.sha256(image_bytes).hexdigest(),
        filename=filename,
        png_bytes=_to_png(img),
        width=width,
        height=height,
    )


def _spans(total: int, n: int, overlap: float) -> list[tuple[int, int]]:
    """n equal spans covering [0,total) where neighbours overlap by `overlap` of a span's length."""
    if n <= 1:
        return [(0, total)]
    length = total / (n - (n - 1) * overlap)
    step = length * (1 - overlap)
    spans = []
    for i in range(n):
        start = round(i * step)
        end = total if i == n - 1 else round(i * step + length)
        spans.append((start, min(end, total)))
    return spans


def _upscale(tile: Image.Image, min_width: int) -> Image.Image:
    if tile.width >= min_width:
        return tile
    scale = min_width / tile.width
    return tile.resize((min_width, max(1, round(tile.height * scale))), Image.Resampling.LANCZOS)


def zoom_tiles(
    img: PreparedImage | bytes,
    bands: int = 3,
    overlap: float = 0.15,
    min_width: int = 1600,
    grid: tuple[int, int] | None = None,
) -> list[bytes]:
    """Cut the image into overlapping tiles (row-major), each upscaled to >= min_width wide.

    Default: `bands` horizontal bands. `grid=(cols, rows)` overrides with a grid layout.
    """
    data = img.png_bytes if isinstance(img, PreparedImage) else img
    try:
        with Image.open(io.BytesIO(data)) as opened:
            im = opened.convert("RGB")
    except (UnidentifiedImageError, OSError) as exc:
        raise ImageUnreadable(f"cannot decode image for tiling ({exc})") from exc
    cols, rows = grid if grid is not None else (1, bands)
    out: list[bytes] = []
    for y0, y1 in _spans(im.height, rows, overlap):
        for x0, x1 in _spans(im.width, cols, overlap):
            out.append(_to_png(_upscale(im.crop((x0, y0, x1, y1)), min_width)))
    return out
