from __future__ import annotations

import random
import time
from collections import Counter
from copy import deepcopy
from typing import Callable

import streamlit as st

from utils.quiz_engine import calc_ev

SUIT_TILES = [f"{n}{s}" for s in "mps" for n in range(1, 10)]
HONOR_TILES = ["E", "S", "W", "N", "P", "F", "C"]
ALL_TILES = SUIT_TILES + HONOR_TILES
LABELS = ["A", "B", "C", "D"]
WINDS = ["동", "남", "서", "북"]


# -----------------------------
# Basic tile helpers
# -----------------------------

def parse_compact_tiles(text: str) -> list[str]:
    codes: list[str] = []
    for token in text.split():
        token = token.strip()
        if not token:
            continue
        if len(token) >= 2 and token[-1] in "mps" and token[:-1].isdigit():
            codes.extend([f"{d}{token[-1]}" for d in token[:-1]])
        elif token in {"E", "S", "W", "N", "P", "F", "C"}:
            codes.append(token)
        else:
            codes.extend(list(token))
    return codes


def compact_tiles(codes: list[str]) -> str:
    if not codes:
        return ""
    # preserve input order but group same suits compactly for display
    out: list[str] = []
    buffer_digits = ""
    buffer_suit = None
    for code in codes:
        if len(code) == 2 and code[1] in "mps":
            digit, suit = code[0], code[1]
            if buffer_suit == suit:
                buffer_digits += digit
            else:
                if buffer_suit is not None:
                    out.append(f"{buffer_digits}{buffer_suit}")
                buffer_digits = digit
                buffer_suit = suit
        else:
            if buffer_suit is not None:
                out.append(f"{buffer_digits}{buffer_suit}")
                buffer_digits = ""
                buffer_suit = None
            out.append(code)
    if buffer_suit is not None:
        out.append(f"{buffer_digits}{buffer_suit}")
    return " ".join(out)


def meld_to_tiles(meld: str) -> list[str]:
    meld = meld.strip()
    parts = meld.split(maxsplit=1)
    if len(parts) == 1:
        return parse_compact_tiles(parts[0])
    meld_type, tile_text = parts
    base = parse_compact_tiles(tile_text)
    if meld_type == "Chi":
        return base
    if meld_type == "Pon":
        return [base[0]] * 3 if base else []
    if meld_type == "Kan":
        return [base[0]] * 4 if base else []
    return parse_compact_tiles(meld)


def option_visible_counter(option: dict) -> Counter:
    counter = Counter()
    counter.update(parse_compact_tiles(option["hand"]))
    for meld in option.get("self_melds", []):
        counter.update(meld_to_tiles(meld))
    for seat_melds in option.get("other_melds", []):
        for meld in seat_melds:
            counter.update(meld_to_tiles(meld))
    counter.update(option.get("self_discards", []))
    for seat_discards in option.get("other_discards", []):
        counter.update(seat_discards)
    counter.update(option.get("dora_indicators", []))
    return counter


def recalc_waits(option: dict) -> None:
    visible = option_visible_counter(option)
    waits: list[dict] = []
    furiten = option.get("is_furiten", False)
    for tile in option["wait_tiles"]:
        remaining = max(0, 4 - visible[tile])
        waits.append({"tile": tile, "remaining": remaining, "furiten": furiten})
    option["waits"] = waits


# -----------------------------
# Hand templates (rule-based)
# -----------------------------

def _safe_seq_start(rng: random.Random) -> int:
    return rng.randint(1, 7)


def _random_pair(rng: random.Random, honor_ok: bool = True) -> str:
    if honor_ok and rng.random() < 0.35:
        return rng.choice(HONOR_TILES)
    suit = rng.choice("mps")
    num = rng.randint(1, 9)
    return f"{num}{suit}"


def _seq_text(rng: random.Random, suit: str) -> str:
    start = _safe_seq_start(rng)
    return f"{start}{start+1}{start+2}{suit}"


def build_menzen_ryanmen(rng: random.Random) -> dict:
    wait_suit = rng.choice("mps")
    wait_start = rng.randint(2, 6)
    seqs = [_seq_text(rng, "m"), _seq_text(rng, "p"), _seq_text(rng, "s")]
    pair = _random_pair(rng)
    hand = f"{seqs[0]} {seqs[1]} {seqs[2]} {wait_start}{wait_start+1}{wait_suit} {pair}{pair}"
    waits = [f"{wait_start-1}{wait_suit}", f"{wait_start+2}{wait_suit}"]
    return {
        "shape": "ryanmen",
        "hand": hand,
        "is_menzen": True,
        "self_melds": [],
        "other_melds": [[], [], []],
        "wait_tiles": waits,
        "avg_ron": rng.choice([3900, 5200, 6400, 7700, 8000]),
        "avg_tsumo": rng.choice([2000, 2600, 3200, 3900, 4000]),
        "ron_share": 0.48,
        "notes": "양면 대기 중심의 멘젠 텐파이",
    }


def build_menzen_shanpon(rng: random.Random) -> dict:
    pair1 = _random_pair(rng)
    pair2 = _random_pair(rng)
    while pair2 == pair1:
        pair2 = _random_pair(rng)
    hand = f"123m 456p 789s {pair1}{pair1} {pair2}{pair2}"
    return {
        "shape": "shanpon",
        "hand": hand,
        "is_menzen": True,
        "self_melds": [],
        "other_melds": [[], [], []],
        "wait_tiles": [pair1, pair2],
        "avg_ron": rng.choice([5200, 6400, 7700, 8000]),
        "avg_tsumo": rng.choice([2600, 3200, 3900, 4000]),
        "ron_share": 0.44,
        "notes": "샹퐁 대기 멘젠 텐파이",
    }


def build_menzen_kanchan(rng: random.Random) -> dict:
    suit = rng.choice("mps")
    middle = rng.randint(2, 8)
    hand = f"123m 456p 789s {middle-1}{middle+1}{suit} EE"
    return {
        "shape": "kanchan",
        "hand": hand,
        "is_menzen": True,
        "self_melds": [],
        "other_melds": [[], [], []],
        "wait_tiles": [f"{middle}{suit}"],
        "avg_ron": rng.choice([3900, 5200, 6400]),
        "avg_tsumo": rng.choice([2000, 2600, 3200]),
        "ron_share": 0.42,
        "notes": "칸짱 대기 멘젠 텐파이",
    }


def build_menzen_penchan(rng: random.Random) -> dict:
    suit = rng.choice("mps")
    use_low = rng.random() < 0.5
    shape = f"12{suit}" if use_low else f"89{suit}"
    wait = f"3{suit}" if use_low else f"7{suit}"
    hand = f"123m 456p 789s {shape} FF"
    return {
        "shape": "penchan",
        "hand": hand,
        "is_menzen": True,
        "self_melds": [],
        "other_melds": [[], [], []],
        "wait_tiles": [wait],
        "avg_ron": rng.choice([2600, 3900, 5200]),
        "avg_tsumo": rng.choice([1300, 2000, 2600]),
        "ron_share": 0.4,
        "notes": "펜짱 대기 멘젠 텐파이",
    }


def build_tanki(rng: random.Random) -> dict:
    pair = _random_pair(rng)
    hand = f"123m 456p 789s 234s {pair}"
    return {
        "shape": "tanki",
        "hand": hand,
        "is_menzen": True,
        "self_melds": [],
        "other_melds": [[], [], []],
        "wait_tiles": [pair],
        "avg_ron": rng.choice([3900, 5200, 6400, 8000]),
        "avg_tsumo": rng.choice([2000, 2600, 3200, 4000]),
        "ron_share": 0.38,
        "notes": "단기 대기 멘젠 텐파이",
    }


def build_open_pon(rng: random.Random) -> dict:
    pon_tile = rng.choice(ALL_TILES)
    hand = "123m 456p 67s EE"
    return {
        "shape": "open_pon",
        "hand": hand,
        "is_menzen": False,
        "self_melds": [f"Pon {pon_tile}"],
        "other_melds": [[], [], []],
        "wait_tiles": ["5s", "8s"],
        "avg_ron": rng.choice([2000, 2600, 3900, 5200]),
        "avg_tsumo": rng.choice([1000, 1300, 2000, 2600]),
        "ron_share": 0.5,
        "notes": "후로로 속도는 좋지만 리치 이점은 없음",
    }


def build_open_kan(rng: random.Random) -> dict:
    kan_tile = rng.choice(ALL_TILES)
    hand = "234m 678p 45s NN"
    return {
        "shape": "open_kan",
        "hand": hand,
        "is_menzen": False,
        "self_melds": [f"Kan {kan_tile}"],
        "other_melds": [[], [], []],
        "wait_tiles": ["3s", "6s"],
        "avg_ron": rng.choice([2600, 3900, 5200, 6400]),
        "avg_tsumo": rng.choice([1300, 2000, 2600, 3200]),
        "ron_share": 0.5,
        "notes": "깡이 있어 패는 보이지만 도라 기대가 있음",
    }


def build_chiitoi(rng: random.Random) -> dict:
    honors = rng.sample(HONOR_TILES, 5)
    hand = f"11m 99m 22p 88p {honors[0]}{honors[0]} {honors[1]}{honors[1]} {honors[2]}"
    return {
        "shape": "chiitoi",
        "hand": hand,
        "is_menzen": True,
        "self_melds": [],
        "other_melds": [[], [], []],
        "wait_tiles": [honors[2]],
        "avg_ron": rng.choice([6400, 8000, 12000]),
        "avg_tsumo": rng.choice([3200, 4000, 6000]),
        "ron_share": 0.36,
        "notes": "치또이츠 계열의 단기 대기",
    }


BUILDERS: list[Callable[[random.Random], dict]] = [
    build_menzen_ryanmen,
    build_menzen_shanpon,
    build_menzen_kanchan,
    build_menzen_penchan,
    build_tanki,
    build_open_pon,
    build_open_kan,
    build_chiitoi,
]


# -----------------------------
# Visibility / state generation
# -----------------------------

def _pick_exposure_slots(rng: random.Random, max_count: int) -> list[str]:
    slots: list[str] = []
    for _ in range(max_count):
        slots.append(rng.choice(["other_discard", "other_discard", "other_meld", "dora"]))
    return slots


def _append_tile_to_other_discards(other_discards: list[list[str]], tile: str, rng: random.Random) -> None:
    other_discards[rng.randrange(3)].append(tile)


def _append_tile_to_other_melds(other_melds: list[list[str]], tile: str, rng: random.Random) -> None:
    meld_type = rng.choice(["Pon", "Kan"])
    other_melds[rng.randrange(3)].append(f"{meld_type} {tile}")


def _allocate_visibility(option: dict, rng: random.Random) -> dict:
    option = deepcopy(option)
    option.setdefault("self_discards", [])
    option.setdefault("other_discards", [[], [], []])
    option.setdefault("dora_indicators", [])
    option.setdefault("other_melds", [[], [], []])

    hand_counts = Counter(parse_compact_tiles(option["hand"]))
    self_meld_counts = Counter()
    for meld in option["self_melds"]:
        self_meld_counts.update(meld_to_tiles(meld))

    # Decide furiten at option level.
    option["is_furiten"] = rng.random() < 0.18

    for wait_tile in option["wait_tiles"]:
        base_visible = hand_counts[wait_tile] + self_meld_counts[wait_tile]
        available_to_expose = max(0, 4 - base_visible)
        if available_to_expose == 0:
            continue

        # keep at least one tile alive unless forced by concealed/open tiles
        desired_min_remaining = 1
        if option["shape"] == "ryanmen":
            desired_min_remaining = rng.choice([2, 2, 3])
        elif option["shape"] in {"kanchan", "penchan", "tanki", "chiitoi"}:
            desired_min_remaining = rng.choice([1, 1, 2])
        elif option["shape"] == "shanpon":
            desired_min_remaining = rng.choice([1, 2])

        max_extra_visible = max(0, available_to_expose - desired_min_remaining)
        extra_visible = rng.randint(0, max_extra_visible) if max_extra_visible > 0 else 0

        # furiten: expose one wait in own discards if possible
        if option["is_furiten"] and wait_tile not in option["self_discards"] and available_to_expose - extra_visible > 0:
            option["self_discards"].append(wait_tile)
            available_to_expose -= 1

        for slot in _pick_exposure_slots(rng, min(extra_visible, available_to_expose)):
            if slot == "other_discard":
                _append_tile_to_other_discards(option["other_discards"], wait_tile, rng)
            elif slot == "other_meld":
                _append_tile_to_other_melds(option["other_melds"], wait_tile, rng)
            elif slot == "dora" and wait_tile not in option["dora_indicators"]:
                option["dora_indicators"].append(wait_tile)
            else:
                _append_tile_to_other_discards(option["other_discards"], wait_tile, rng)

    # add non-wait dora indicators for realism
    while len(option["dora_indicators"]) < rng.choice([1, 1, 2]):
        tile = rng.choice(ALL_TILES)
        if tile not in option["dora_indicators"]:
            option["dora_indicators"].append(tile)

    # maybe add unrelated public melds for texture
    if rng.random() < 0.45:
        tile = rng.choice([t for t in ALL_TILES if t not in option["wait_tiles"]])
        option["other_melds"][rng.randrange(3)].append(f"Pon {tile}")
    if rng.random() < 0.22:
        tile = rng.choice([t for t in ALL_TILES if t not in option["wait_tiles"]])
        option["other_melds"][rng.randrange(3)].append(f"Chi 234{tile[-1]}" if len(tile) == 2 else "Chi 234m")

    recalc_waits(option)
    return option


# -----------------------------
# Question assembly
# -----------------------------

def _make_option(rng: random.Random, label: str) -> dict:
    builder = rng.choice(BUILDERS)
    option = builder(rng)
    option["label"] = label
    option = _allocate_visibility(option, rng)

    # nudge points based on visible wait counts to create varied EVs
    total_remaining = sum(w["remaining"] for w in option["waits"])
    if total_remaining <= 2:
        option["avg_ron"] += rng.choice([1300, 2600])
        option["avg_tsumo"] += rng.choice([700, 1300])
    elif total_remaining >= 5:
        option["avg_ron"] = max(1000, option["avg_ron"] - rng.choice([0, 0, 1000]))

    return option


def _option_signature(option: dict) -> tuple:
    return (
        option["shape"],
        option["hand"],
        tuple(option["wait_tiles"]),
        bool(option["is_menzen"]),
        tuple(option["self_melds"]),
    )


def generate_one_question(rng: random.Random, index: int) -> dict:
    while True:
        draws_left = rng.randint(6, 14)
        live_tiles = rng.randint(48, 70)
        options: list[dict] = []
        seen_signatures = set()
        attempts = 0
        while len(options) < 4 and attempts < 60:
            attempts += 1
            option = _make_option(rng, LABELS[len(options)])
            sig = _option_signature(option)
            if sig in seen_signatures:
                continue
            seen_signatures.add(sig)
            ev = calc_ev(draws_left, live_tiles, option)
            # filter dead or extremely tiny waits
            if ev <= 0:
                continue
            options.append(option)

        if len(options) < 4:
            continue

        evs = [calc_ev(draws_left, live_tiles, option) for option in options]
        sorted_evs = sorted(evs, reverse=True)
        if len({round(v, 1) for v in evs}) < 4:
            continue
        if sorted_evs[0] - sorted_evs[1] < 120:
            continue

        round_name = rng.choice(["동1국", "동2국", "동3국", "남1국", "남2국"])
        question = {
            "id": f"GEN-{index:03d}-{rng.randint(1000, 9999)}",
            "title": f"{round_name} {rng.randint(4, 13)}순",
            "prompt": "가장 기대값이 높은 텐파이를 고르세요.",
            "draws_left": draws_left,
            "live_tiles": live_tiles,
            "options": options,
        }
        return question


@st.cache_data(show_spinner="룰베이스로 문제를 생성하는 중입니다...", ttl=3600, max_entries=20)
def generate_question_batch(seed: int, batch_size: int = 20) -> list[dict]:
    rng = random.Random(seed)
    return [generate_one_question(rng, i) for i in range(batch_size)]


def next_batch_seed() -> int:
    return int(time.time())
