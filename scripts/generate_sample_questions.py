from __future__ import annotations

import json
import random
from pathlib import Path


OUTPUT = Path(__file__).resolve().parents[1] / "data" / "questions.json"
random.seed(42)

# 이 스크립트는 예시 데이터 재생성용입니다.
# 실제 제출 시에는 본인만의 질문 콘텐츠로 수정하는 것을 권장합니다.

sample_question = {
    "id": "Q001",
    "title": "동1국 5순",
    "draws_left": 10,
    "live_tiles": 64,
    "prompt": "가장 기대값이 높은 텐파이를 고르세요.",
    "options": [
        {
            "label": "A",
            "hand": "123m 456m 789p 45s EE",
            "is_menzen": True,
            "self_melds": [],
            "other_melds": [["Pon 5p"], [], []],
            "self_discards": ["1p", "9s", "E"],
            "other_discards": [["3m", "4m"], ["7p"], ["N", "2s"]],
            "dora_indicators": ["4m"],
            "avg_ron": 7700,
            "avg_tsumo": 3900,
            "waits": [
                {"tile": "3s", "ron_left": 2, "tsumo_left": 2, "furiten": False},
                {"tile": "6s", "ron_left": 3, "tsumo_left": 3, "furiten": False},
            ],
            "notes": "예시 문제입니다."
        }
    ]
}

with open(OUTPUT, "w", encoding="utf-8") as f:
    json.dump([sample_question], f, ensure_ascii=False, indent=2)

print(f"Saved: {OUTPUT}")
