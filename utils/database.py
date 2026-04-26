from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from utils.config import DB_PATH
from utils.auth import hash_password, verify_password, validate_password
from utils.quiz_engine import exp_to_level


def get_connection() -> sqlite3.Connection:
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                exp INTEGER NOT NULL DEFAULT 0,
                level INTEGER NOT NULL DEFAULT 1,
                correct_count INTEGER NOT NULL DEFAULT 0,
                wrong_count INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                question_id TEXT NOT NULL,
                selected_option TEXT NOT NULL,
                correct_option TEXT NOT NULL,
                selected_rank INTEGER NOT NULL,
                earned_exp INTEGER NOT NULL,
                is_correct INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )
        conn.commit()


def create_user(username: str, password: str) -> tuple[bool, str]:
    username = username.strip()
    if len(username) < 3:
        return False, "아이디는 3자 이상이어야 합니다."

    ok, message = validate_password(password)
    if not ok:
        return False, message

    pw_hash = hash_password(password)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    try:
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO users (username, password_hash, exp, level, correct_count, wrong_count, created_at)
                VALUES (?, ?, 0, 1, 0, 0, ?)
                """,
                (username, pw_hash, now),
            )
            conn.commit()
        return True, "회원가입이 완료되었습니다. 이제 로그인하세요."
    except sqlite3.IntegrityError:
        return False, "이미 존재하는 아이디입니다."


def authenticate_user(username: str, password: str) -> tuple[bool, dict | str]:
    username = username.strip()
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()

    if row is None:
        return False, "존재하지 않는 아이디입니다."
    if not verify_password(password, row["password_hash"]):
        return False, "비밀번호가 올바르지 않습니다."

    return True, dict(row)


def get_user_by_id(user_id: int) -> Optional[dict]:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


def get_user_stats_summary(user_id: int) -> dict:
    user = get_user_by_id(user_id)
    if not user:
        return {
            "exp": 0,
            "level": 1,
            "correct_count": 0,
            "wrong_count": 0,
            "accuracy": 0.0,
        }
    total = user["correct_count"] + user["wrong_count"]
    accuracy = (user["correct_count"] / total * 100) if total else 0.0
    return {
        "exp": user["exp"],
        "level": user["level"],
        "correct_count": user["correct_count"],
        "wrong_count": user["wrong_count"],
        "accuracy": accuracy,
    }


def record_attempt(user_id: int, result: dict) -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO attempts (
                user_id, question_id, selected_option, correct_option, selected_rank,
                earned_exp, is_correct, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                result["question_id"],
                result["selected_option"],
                result["correct_option"],
                result["selected_rank"],
                result["earned_exp"],
                1 if result["is_correct"] else 0,
                now,
            ),
        )
        user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        new_exp = user["exp"] + result["earned_exp"]
        new_correct = user["correct_count"] + (1 if result["is_correct"] else 0)
        new_wrong = user["wrong_count"] + (0 if result["is_correct"] else 1)
        new_level = exp_to_level(new_exp)
        conn.execute(
            """
            UPDATE users
            SET exp = ?, level = ?, correct_count = ?, wrong_count = ?
            WHERE id = ?
            """,
            (new_exp, new_level, new_correct, new_wrong, user_id),
        )
        conn.commit()


def get_user_history(user_id: int, limit: int = 20) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT question_id, selected_option, correct_option, selected_rank,
                   earned_exp, is_correct, created_at
            FROM attempts
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
    return [dict(row) for row in rows]


def get_leaderboard(limit: int = 20) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT username, level, exp, correct_count, wrong_count
            FROM users
            ORDER BY exp DESC, correct_count DESC, username ASC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    results = []
    for row in rows:
        item = dict(row)
        total = item["correct_count"] + item["wrong_count"]
        item["accuracy"] = (item["correct_count"] / total * 100) if total else 0.0
        results.append(item)
    return results
