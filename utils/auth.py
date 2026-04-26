from __future__ import annotations

import hashlib
import hmac
import os


def validate_password(password: str) -> tuple[bool, str]:
    if len(password) < 4:
        return False, "비밀번호는 4자 이상이어야 합니다."
    return True, "OK"


def password_policy_message() -> str:
    return "비밀번호는 4자 이상으로 입력하세요."


def hash_password(password: str, salt: bytes | None = None) -> str:
    if salt is None:
        salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
    return f"{salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt_hex, hash_hex = stored_hash.split("$", 1)
        salt = bytes.fromhex(salt_hex)
    except ValueError:
        return False

    recalculated = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000).hex()
    return hmac.compare_digest(recalculated, hash_hex)
