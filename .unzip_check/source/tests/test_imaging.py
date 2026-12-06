"""Tests for billdecoder.imaging (all images generated in memory)."""
from __future__ import annotations

import hashlib
import io

import pytest
from PIL import Image

from billdecoder.errors import ImageTooSmall, ImageUnreadable
from billdecoder.imaging import PreparedImage, prepare, zoom_tiles


def _encode(img: Image.Image, fmt: str, **kw) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format=fmt, **kw)
    return buf.getvalue()


def _striped(width: int = 800, height: int = 1200) -> Image.Image:
    """Image whose rows carry a gradient so each y position is distinguishable."""
    img = Image.new("RGB", (width, height))
    px = img.load()
    for y in range(height):
        for x in range(0, width, 4):
            for dx in range(4):
                px[x + dx, y] = (y % 256, (y // 256) * 60, 128)
    return img


def _decode(png: bytes) -> Image.Image:
    return Image.open(io.BytesIO(png))


def test_prepare_returns_png_with_sha_of_original():
    raw = _encode(_striped(), "JPEG")
    out = prepare(raw, "bill.jpg")
    assert isinstance(out, PreparedImage)
    assert out.sha256 == hashlib.sha256(raw).hexdigest()
    assert out.filename == "bill.jpg"
    assert (out.width, out.height) == (800, 1200)
    im = _decode(out.png_bytes)
    assert im.format == "PNG" and im.mode == "RGB"


def test_prepare_applies_exif_orientation_6():
    # Stored landscape 1200x800; tag 6 means "rotate 90 CW to view" -> portrait 800x1200.
    src = Image.new("RGB", (1200, 800), (255, 255, 255))
    for x in range(100):  # red block at stored top-left
        for y in range(100):
            src.putpixel((x, y), (255, 0, 0))
    exif = Image.Exif()
    exif[0x0112] = 6
    raw = _encode(src, "JPEG", exif=exif.tobytes(), quality=100)
    out = prepare(raw, "photo.jpeg")
    assert (out.width, out.height) == (800, 1200)
    im = _decode(out.png_bytes)
    assert im.size == (800, 1200)
    # After a 90deg CW rotation the stored top-left lands at the top-right.
    r, g, b = im.getpixel((780, 20))
    assert r > 200 and g < 60 and b < 60
    r, g, b = im.getpixel((20, 20))
    assert r > 200 and g > 200 and b > 200


def test_prepare_converts_rgba_and_webp():
    img = Image.new("RGBA", (600, 700), (10, 20, 30, 255))
    out = prepare(_encode(img, "WEBP", lossless=True), "x.webp")
    assert _decode(out.png_bytes).mode == "RGB"


def test_prepare_corrupt_file():
    with pytest.raises(ImageUnreadable):
        prepare(b"definitely not an image", "bad.png")


def test_prepare_truncated_file():
    raw = _encode(_striped(), "PNG")
    with pytest.raises(ImageUnreadable):
        prepare(raw[: len(raw) // 3], "cut.png")


def test_prepare_empty_bytes():
    with pytest.raises(ImageUnreadable):
        prepare(b"", "empty.jpg")


def test_prepare_tiny_image_rejected_with_size_in_detail():
    raw = _encode(Image.new("RGB", (300, 900), "white"), "PNG")
    with pytest.raises(ImageTooSmall) as ei:
        prepare(raw, "tiny.png")
    assert "300" in ei.value.tech_detail


def test_prepare_short_side_exactly_500_ok():
    raw = _encode(Image.new("RGB", (500, 900), "white"), "PNG")
    assert prepare(raw, "ok.png").width == 500


def test_prepare_is_deterministic():
    raw = _encode(_striped(), "JPEG")
    a, b = prepare(raw, "a.jpg"), prepare(raw, "a.jpg")
    assert a.sha256 == b.sha256
    assert a.png_bytes == b.png_bytes


def test_heic_round_trip():
    pillow_heif = pytest.importorskip("pillow_heif")
    pillow_heif.register_heif_opener()
    try:
        raw = _encode(_striped(), "HEIF")
    except Exception as exc:  # encoder missing
        pytest.skip(f"cannot encode HEIC here: {exc}")
    out = prepare(raw, "phone.heic")
    assert (out.width, out.height) == (800, 1200)
    assert _decode(out.png_bytes).format == "PNG"


# ---------------------------------------------------------------- zoom_tiles

@pytest.fixture(scope="module")
def prepared() -> PreparedImage:
    return prepare(_encode(_striped(800, 1200), "PNG"), "t.png")


def test_default_three_bands(prepared):
    tiles = zoom_tiles(prepared)
    assert len(tiles) == 3
    assert all(_decode(t).format == "PNG" for t in tiles)


def test_every_tile_at_least_min_width(prepared):
    for t in zoom_tiles(prepared):
        assert _decode(t).width >= 1600
    for t in zoom_tiles(prepared, min_width=2000):
        assert _decode(t).width >= 2000


def test_wide_image_not_downscaled():
    big = prepare(_encode(Image.new("RGB", (2400, 3000), "white"), "PNG"), "big.png")
    assert all(_decode(t).width == 2400 for t in zoom_tiles(big))


def test_overlap_is_fifteen_percent_of_band_height():
    # Unscaled (width already 1600) so tile pixel rows map 1:1 to source rows.
    img = Image.new("RGB", (1600, 2000))
    px = img.load()
    for y in range(2000):  # encode row index in pixel colour (16-bit across R,G)
        for x in range(0, 1600, 100):
            px[x, y] = (y >> 8, y & 255, 0)
    prep = prepare(_encode(img, "PNG"), "o.png")
    tiles = [_decode(t) for t in zoom_tiles(prep)]

    def row_of(im: Image.Image, y: int) -> int:
        r, g, _ = im.getpixel((0, y))
        return (r << 8) | g

    starts = [row_of(t, 0) for t in tiles]
    ends = [row_of(t, t.height - 1) + 1 for t in tiles]
    heights = [t.height for t in tiles]
    assert starts[0] == 0 and ends[-1] == 2000
    for i in range(2):
        overlap = ends[i] - starts[i + 1]
        assert overlap == pytest.approx(0.15 * heights[i], abs=2)


def test_grid_mode_count_and_width(prepared):
    tiles = zoom_tiles(prepared, grid=(2, 3))
    assert len(tiles) == 6
    assert all(_decode(t).width >= 1600 for t in tiles)


def test_grid_tiles_overlap_horizontally():
    img = Image.new("RGB", (4000, 1200))  # tiles stay >= 1600 wide, so no resampling
    px = img.load()
    for x in range(4000):
        for y in range(0, 1200, 100):
            px[x, y] = (x >> 8, x & 255, 0)
    prep = prepare(_encode(img, "PNG"), "g.png")
    tiles = [_decode(t) for t in zoom_tiles(prep, grid=(2, 3))]
    left, right = tiles[0], tiles[1]  # row-major

    def col_of(im, x):
        r, g, _ = im.getpixel((x, 0))
        return (r << 8) | g

    ov = (col_of(left, left.width - 1) + 1) - col_of(right, 0)
    assert ov == pytest.approx(0.15 * left.width, abs=2)


def test_zoom_tiles_accepts_raw_bytes(prepared):
    assert len(zoom_tiles(prepared.png_bytes)) == 3


def test_zoom_tiles_deterministic(prepared):
    assert zoom_tiles(prepared) == zoom_tiles(prepared)
