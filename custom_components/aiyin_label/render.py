"""Render text or an image to a 96 px wide 1-bit raster (blocking, run in executor)."""

from __future__ import annotations

import base64
import io

from PIL import Image, ImageDraw, ImageFont, ImageOps

from .const import HEAD_WIDTH_PX


def _canvas_size(length_px: int, rotate: int) -> tuple[int, int]:
    # rotate 90/270: design in landscape (length x 96) and rotate onto the head
    return (length_px, HEAD_WIDTH_PX) if rotate in (90, 270) else (HEAD_WIDTH_PX, length_px)


def _load_image(path: str | None, b64: str | None) -> Image.Image:
    raw = base64.b64decode(b64) if b64 else open(path, "rb").read()  # noqa: SIM115
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw)))
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
        img = Image.alpha_composite(bg, img)
    return img.convert("L")


def _fit_font(draw: ImageDraw.ImageDraw, text: str, box: tuple[int, int], size: int | None):
    if size:
        return ImageFont.load_default(size=size)
    for s in range(box[1], 7, -1):
        font = ImageFont.load_default(size=s)
        l, t, r, b = draw.multiline_textbbox((0, 0), text, font=font, align="center")
        if r - l <= box[0] and b - t <= box[1]:
            return font
    return ImageFont.load_default(size=8)


def render(
    *,
    text: str | None,
    image_path: str | None,
    image_b64: str | None,
    length_px: int,
    rotate: int,
    font_size: int | None,
    margin_px: int = 4,
) -> tuple[bytes, int]:
    """Return (raster bytes, rows). 1 bit per pixel, MSB first, 1 = black."""
    size = _canvas_size(length_px, rotate)
    canvas = Image.new("L", size, 255)

    if image_path or image_b64:
        img = _load_image(image_path, image_b64)
        img = ImageOps.contain(img, size)
        canvas.paste(img, ((size[0] - img.width) // 2, (size[1] - img.height) // 2))
        dither = Image.Dither.FLOYDSTEINBERG
    else:
        draw = ImageDraw.Draw(canvas)
        box = (size[0] - 2 * margin_px, size[1] - 2 * margin_px)
        font = _fit_font(draw, text or "", box, font_size)
        draw.multiline_text(
            (size[0] / 2, size[1] / 2), text or "", font=font, fill=0, anchor="mm", align="center"
        )
        canvas = canvas.point(lambda p: 255 if p > 140 else 0)
        dither = Image.Dither.NONE

    if rotate:
        canvas = canvas.rotate(rotate, expand=True)

    bw = canvas.convert("1", dither=dither)  # 1 = white in PIL
    data = bytes(b ^ 0xFF for b in bw.tobytes())  # printer: 1 = black
    return data, bw.height
