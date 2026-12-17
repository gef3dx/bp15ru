"""Stateless image captcha based on a signed token.

No external service is required: the code is drawn into a small PNG image
(embedded as a data URI) and its answer is stored inside a signed token.
"""

from __future__ import annotations

import base64
import io
import re
import secrets

from django.core import signing
from PIL import Image, ImageDraw, ImageFont

CAPTCHA_SALT = "buro.captcha.v1"
CAPTCHA_MAX_AGE = 2 * 60 * 60
CAPTCHA_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
CAPTCHA_LENGTH = 5
IMAGE_WIDTH = 190
IMAGE_HEIGHT = 64


def _font(size=44):
    candidates = (
        "DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    )
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _render_png(code: str) -> str:
    img = Image.new("RGB", (IMAGE_WIDTH, IMAGE_HEIGHT), (244, 241, 234))
    draw = ImageDraw.Draw(img)
    for _ in range(7):
        x1 = secrets.randbelow(IMAGE_WIDTH)
        y1 = secrets.randbelow(IMAGE_HEIGHT)
        x2 = secrets.randbelow(IMAGE_WIDTH)
        y2 = secrets.randbelow(IMAGE_HEIGHT)
        color = (
            150 + secrets.randbelow(70),
            160 + secrets.randbelow(65),
            160 + secrets.randbelow(65),
        )
        draw.line((x1, y1, x2, y2), fill=color, width=2)
    for _ in range(140):
        x = secrets.randbelow(IMAGE_WIDTH)
        y = secrets.randbelow(IMAGE_HEIGHT)
        gray = 130 + secrets.randbelow(100)
        draw.point((x, y), fill=(gray, gray, gray))

    font = _font()
    step = (IMAGE_WIDTH - 24) // CAPTCHA_LENGTH
    for index, char in enumerate(code):
        tile = Image.new("RGBA", (48, 58), (0, 0, 0, 0))
        tile_draw = ImageDraw.Draw(tile)
        color = (
            20 + secrets.randbelow(70),
            35 + secrets.randbelow(65),
            45 + secrets.randbelow(70),
            255,
        )
        bbox = tile_draw.textbbox((0, 0), char, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        tile_draw.text(
            ((48 - text_width) / 2 - bbox[0], (58 - text_height) / 2 - bbox[1]),
            char, font=font, fill=color,
        )
        angle = secrets.randbelow(29) - 14
        tile = tile.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
        x = int(8 + index * step + (48 - tile.width) / 2 + secrets.randbelow(5) - 2)
        y = int((IMAGE_HEIGHT - tile.height) / 2 + secrets.randbelow(7) - 3)
        img.paste(tile, (x, y), tile)

    draw = ImageDraw.Draw(img)
    wave_y = IMAGE_HEIGHT // 2 + secrets.randbelow(9) - 4
    draw.line([(0, wave_y), (IMAGE_WIDTH, wave_y + secrets.randbelow(11) - 5)],
              fill=(27, 99, 138), width=2)

    buffer = io.BytesIO()
    img.save(buffer, format="PNG", optimize=True)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def make_captcha() -> dict:
    code = "".join(secrets.choice(CAPTCHA_ALPHABET) for _ in range(CAPTCHA_LENGTH))
    token = signing.dumps(
        {"code": code, "nonce": secrets.token_hex(6)},
        salt=CAPTCHA_SALT,
    )
    return {
        "image": _render_png(code),
        "token": token,
        "answer": code,
    }


def verify_captcha(token: str, answer: str) -> bool:
    if not token or answer is None:
        return False
    try:
        payload = signing.loads(token, salt=CAPTCHA_SALT, max_age=CAPTCHA_MAX_AGE)
    except (signing.BadSignature, signing.SignatureExpired, ValueError, TypeError):
        return False
    expected = str(payload.get("code", "")).strip().upper()
    given = re.sub(r"\s+", "", str(answer)).strip().upper()
    return bool(expected) and given == expected
