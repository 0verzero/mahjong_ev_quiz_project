from __future__ import annotations

import pandas as pd


def exp_to_level(exp: int) -> int:
    return exp // 1000 + 1


def _normalize_wait(wait: dict) -> dict:
    remaining = wait.get("remaining")
    if remaining is None:
        remaining = max(wait.get("ron_left", 0), wait.get("tsumo_left", 0))
    return {
        "tile": wait["tile"],
        "remaining": int(remaining),
        "furiten": bool(wait.get("furiten", False)),
    }


def _normalize_waits(waits: list[dict]) -> list[dict]:
    return [_normalize_wait(w) for w in waits]


def _is_option_furiten(option: dict) -> bool:
    waits = _normalize_waits(option["waits"])
    return any(w["furiten"] for w in waits)


def calc_probabilities(draws_left: int, live_tiles: int, option: dict) -> tuple[float, float]:
    waits = _normalize_waits(option["waits"])
    total_remaining = sum(w["remaining"] for w in waits)

    if live_tiles <= 0 or draws_left <= 0 or total_remaining <= 0:
        return 0.0, 0.0

    hit_rate = min(total_remaining, live_tiles) / live_tiles
    p_win = 1 - (1 - hit_rate) ** draws_left

    if _is_option_furiten(option):
        return 0.0, p_win

    ron_share = float(option.get("ron_share", 0.45))
    ron_share = max(0.0, min(1.0, ron_share))
    p_ron = p_win * ron_share
    p_tsumo = p_win * (1 - ron_share)
    return p_ron, p_tsumo


def calc_ev(draws_left: int, live_tiles: int, option: dict) -> float:
    p_ron, p_tsumo = calc_probabilities(draws_left, live_tiles, option)
    ev = p_ron * option["avg_ron"] + p_tsumo * option["avg_tsumo"]
    return round(ev, 1)


def rank_options(question: dict) -> list[dict]:
    ranked = []
    for option in question["options"]:
        option_copy = dict(option)
        option_copy["normalized_waits"] = _normalize_waits(option["waits"])
        option_copy["is_furiten"] = _is_option_furiten(option)
        option_copy["p_ron"], option_copy["p_tsumo"] = calc_probabilities(
            question["draws_left"], question["live_tiles"], option
        )
        option_copy["ev"] = calc_ev(question["draws_left"], question["live_tiles"], option)
        ranked.append(option_copy)

    ranked.sort(key=lambda x: x["ev"], reverse=True)
    for idx, option in enumerate(ranked, start=1):
        option["rank"] = idx
    return ranked


def exp_by_rank(rank: int) -> int:
    return {1: 200, 2: 50, 3: 10, 4: 0}.get(rank, 0)


def grade_question(question: dict, selected_label: str) -> dict:
    ranked = rank_options(question)
    best = ranked[0]
    selected = next(item for item in ranked if item["label"] == selected_label)

    return {
        "question_id": question["id"],
        "selected_option": selected_label,
        "correct_option": best["label"],
        "selected_rank": selected["rank"],
        "earned_exp": exp_by_rank(selected["rank"]),
        "is_correct": selected["label"] == best["label"],
        "ranked_options": ranked,
    }


def format_wait_summary(option: dict) -> str:
    waits = option.get("normalized_waits") or _normalize_waits(option["waits"])
    parts = [f"{w['tile']} (잔여 {w['remaining']}장)" for w in waits]
    if option.get("is_furiten") or any(w["furiten"] for w in waits):
        parts.append("후리텐: 론 불가 / 쯔모만 가능")
    return ", ".join(parts)


def option_result_table(ranked_options: list[dict]) -> pd.DataFrame:
    rows = []
    for option in ranked_options:
        rows.append(
            {
                "선지": option["label"],
                "기대값(EV)": option["ev"],
                "론 확률": round(option["p_ron"] * 100, 2),
                "쯔모 확률": round(option["p_tsumo"] * 100, 2),
                "평균 론 점수": option["avg_ron"],
                "평균 쯔모 점수": option["avg_tsumo"],
                "랭크": option["rank"],
                "획득 EXP": exp_by_rank(option["rank"]),
                "요구패 요약": format_wait_summary(option),
            }
        )
    return pd.DataFrame(rows)
