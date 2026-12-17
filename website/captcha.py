"""Simple stateless captcha based on a signed arithmetic question.

No external service or extra dependency is required. The answer is stored
inside a signed token (not in the answer field), so bots cannot simply read it
from the HTML without solving the question.
"""

from __future__ import annotations

import re
import secrets

from django.core import signing

CAPTCHA_SALT = "buro.captcha.v1"
CAPTCHA_MAX_AGE = 2 * 60 * 60


def make_captcha() -> dict:
    a = secrets.randbelow(8) + 2  # 2..9
    b = secrets.randbelow(7) + 2  # 2..8
    if secrets.randbelow(2) and a > b:
        question = f"{a} − {b}"
        answer = a - b
    else:
        question = f"{a} + {b}"
        answer = a + b
    token = signing.dumps(
        {"answer": answer, "nonce": secrets.token_hex(6)},
        salt=CAPTCHA_SALT,
    )
    return {
        "question": f"{question} = ?",
        "token": token,
        "answer": str(answer),
    }


def verify_captcha(token: str, answer: str) -> bool:
    if not token or answer is None:
        return False
    try:
        payload = signing.loads(token, salt=CAPTCHA_SALT, max_age=CAPTCHA_MAX_AGE)
    except (signing.BadSignature, signing.SignatureExpired, ValueError, TypeError):
        return False
    expected = str(payload.get("answer", "")).strip()
    given = re.sub(r"\s+", "", str(answer)).strip()
    return bool(expected) and given == expected
