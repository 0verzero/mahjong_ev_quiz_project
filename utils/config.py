from __future__ import annotations

from pathlib import Path

APP_TITLE = "마작 텐파이 EV 퀴즈"
STUDENT_ID = "2021204095"
STUDENT_NAME = "김선규"

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
DB_PATH = BASE_DIR / "db" / "quiz.db"
QUESTIONS_PATH = DATA_DIR / "questions.json"
