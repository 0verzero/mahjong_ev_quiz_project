from __future__ import annotations

import html
import re
from collections import Counter
from itertools import chain

import streamlit as st

TILE_UNICODE = {
    "E": "🀀",
    "S": "🀁",
    "W": "🀂",
    "N": "🀃",
    "C": "🀄",
    "F": "🀅",
    "P": "🀆",
}

for i, ch in enumerate("🀇🀈🀉🀊🀋🀌🀍🀎🀏", start=1):
    TILE_UNICODE[f"{i}m"] = ch
for i, ch in enumerate("🀙🀚🀛🀜🀝🀞🀟🀠🀡", start=1):
    TILE_UNICODE[f"{i}p"] = ch
for i, ch in enumerate("🀐🀑🀒🀓🀔🀕🀖🀗🀘", start=1):
    TILE_UNICODE[f"{i}s"] = ch

HONOR_ALIASES = {
    "E": "E",
    "S": "S",
    "W": "W",
    "N": "N",
    "C": "C",
    "R": "C",
    "D": "C",
    "DD": "C",
    "F": "F",
    "G": "F",
    "GG": "F",
    "P": "P",
    "H": "P",
    "HH": "P",
    "RR": "C",
}

Z_TO_HONOR = {
    "1": "E",
    "2": "S",
    "3": "W",
    "4": "N",
    "5": "P",
    "6": "F",
    "7": "C",
}

SIZE_CLASS = {"lg": "tile-lg", "md": "tile-md", "sm": "tile-sm"}


def _normalize_code(code: str) -> str:
    code = code.strip()
    if not code:
        return code
    if re.fullmatch(r"[1-9][mps]", code):
        return code
    if re.fullmatch(r"[1-7]z", code):
        return Z_TO_HONOR[code[0]]
    if re.fullmatch(r"0[mps]", code):
        return f"5{code[1]}"
    if code in HONOR_ALIASES:
        return HONOR_ALIASES[code]
    return code


def _tile_kind(code: str) -> str:
    code = _normalize_code(code)
    if re.fullmatch(r"[1-9]m", code):
        return "m"
    if re.fullmatch(r"[1-9]p", code):
        return "p"
    if re.fullmatch(r"[1-9]s", code):
        return "s"
    if code in TILE_UNICODE:
        return "z"
    return "x"


@st.cache_resource
def tile_css() -> str:
    return """
    <style>
    .tile-row {
        display: flex;
        flex-wrap: wrap;
        gap: 0.16rem;
        align-items: center;
        margin: 0.02rem 0 0.08rem 0;
    }
    .tile-group { margin-bottom: 0.14rem; }
    .tile {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        line-height: 1;
        font-family: "Noto Sans Symbols 2", "Segoe UI Symbol", "Apple Symbols", sans-serif;
        filter: drop-shadow(0 0.4px 0.4px rgba(0,0,0,0.15));
    }
    .tile-lg { font-size: 2.05rem; }
    .tile-md { font-size: 1.6rem; }
    .tile-sm { font-size: 1.22rem; }
    .muted-text { color: #6b7280; font-size: 0.92rem; }
    .wait-block {
        display: inline-flex;
        align-items: center;
        gap: 0.34rem;
        padding: 0.16rem 0.4rem;
        margin: 0.08rem 0.22rem 0.08rem 0;
        border-radius: 0.55rem;
        background: rgba(49, 51, 63, 0.045);
    }
    .wait-note { font-size: 0.88rem; color: #374151; }
    .furiten-note { color: #b02a37; font-weight: 700; }
    .status-chip {
        display: inline-block;
        padding: 0.18rem 0.55rem;
        border-radius: 999px;
        background: rgba(49, 51, 63, 0.08);
        font-size: 0.85rem;
        font-weight: 700;
        margin: 0 0.3rem 0.4rem 0;
    }
    .result-line { margin: 0.1rem 0; }
    </style>
    """


@st.cache_resource
def inject_tile_css() -> None:
    st.markdown(tile_css(), unsafe_allow_html=True)


def _tile_span(code: str, size: str = "md") -> str:
    code = _normalize_code(code)
    glyph = TILE_UNICODE.get(code)
    size_class = SIZE_CLASS.get(size, "tile-md")
    if glyph:
        return f'<span class="tile {size_class}" title="{html.escape(code)}">{glyph}</span>'
    return f'<span class="muted-text">{html.escape(code)}</span>'


def _token_to_codes(token: str) -> list[str]:
    token = token.strip()
    if not token:
        return []

    # 234m / 77p / 123z 같은 compact 형식
    compact = re.fullmatch(r"([0-9]+)([mpsz])", token)
    if compact:
        digits, suit = compact.groups()
        return [_normalize_code(f"{digit}{suit}") for digit in digits]

    # 단일 타일 코드
    if re.fullmatch(r"[1-9][mps]", token):
        return [_normalize_code(token)]

    # honor alias
    if token in HONOR_ALIASES:
        return [_normalize_code(token)]

    # 대문자 연속 (EES, HH 등)
    if re.fullmatch(r"[A-Z]+", token):
        # 긴 alias를 먼저 처리
        aliases = sorted(HONOR_ALIASES.keys(), key=len, reverse=True)
        out = []
        i = 0
        while i < len(token):
            matched = False
            for alias in aliases:
                if token.startswith(alias, i):
                    out.append(_normalize_code(alias))
                    i += len(alias)
                    matched = True
                    break
            if not matched:
                out.append(_normalize_code(token[i]))
                i += 1
        return out

    return [_normalize_code(token)]


def parse_compact_tiles(text: str) -> list[str]:
    text = (text or "").strip()
    if not text:
        return []

    # 7m7m, 3p4p5p, HH7mE 같은 연속 표기를 잡기 위한 토큰 패턴
    aliases = sorted(HONOR_ALIASES.keys(), key=len, reverse=True)
    alias_pattern = "|".join(re.escape(a) for a in aliases)

    pattern = re.compile(
        rf"""
        ([0-9]+[mpsz])      |   # 234m / 77p / 123z
        ([1-9][mps])        |   # 7m / 4p / 9s
        ({alias_pattern})       # E / S / HH / GG / RR / DD ...
        """,
        re.VERBOSE,
    )

    codes: list[str] = []
    for match in pattern.finditer(text):
        piece = match.group(0)
        codes.extend(_token_to_codes(piece))

    # 아무것도 못 찾았으면 기존 공백 분리 fallback
    if not codes:
        for token in text.split():
            codes.extend(_token_to_codes(token))

    return codes


def _group_rows(codes: list[str]) -> list[list[str]]:
    if not codes:
        return []
    rows = [[codes[0]]]
    prev_kind = _tile_kind(codes[0])
    for code in codes[1:]:
        kind = _tile_kind(code)
        if kind != prev_kind:
            rows.append([code])
            prev_kind = kind
        else:
            rows[-1].append(code)
    return rows


def render_tile_row(codes: list[str], size: str = "md") -> str:
    spans = "".join(_tile_span(code, size=size) for code in codes)
    return f'<div class="tile-row">{spans}</div>' if spans else '<div class="muted-text">없음</div>'


def render_grouped_tiles(codes: list[str], size: str = "md") -> str:
    if not codes:
        return '<div class="muted-text">없음</div>'
    rows = _group_rows(codes)
    return "".join(f'<div class="tile-group">{render_tile_row(row, size=size)}</div>' for row in rows)


def render_compact_tiles(text: str, size: str = "md", grouped: bool = False) -> str:
    codes = parse_compact_tiles(text)
    return render_grouped_tiles(codes, size=size) if grouped else render_tile_row(codes, size=size)


def render_discards(codes: list[str], size: str = "sm", grouped: bool = True) -> str:
    normalized = [_normalize_code(code) for code in codes]
    return render_grouped_tiles(normalized, size=size) if grouped else render_tile_row(normalized, size=size)


def render_dora_indicators(codes: list[str], size: str = "md") -> str:
    return render_grouped_tiles([_normalize_code(code) for code in codes], size=size)


def _normalize_wait_for_display(wait: dict) -> dict:
    remaining = wait.get("remaining")
    if remaining is None:
        remaining = max(wait.get("ron_left", 0), wait.get("tsumo_left", 0))
    return {
        "tile": _normalize_code(wait["tile"]),
        "remaining": int(remaining),
        "furiten": bool(wait.get("furiten", False)),
    }


def render_waits(waits: list[dict]) -> str:
    if not waits:
        return '<div class="muted-text">요구패 정보가 없습니다.</div>'
    normalized = [_normalize_wait_for_display(w) for w in waits]
    blocks = []
    for wait in normalized:
        tile_html = _tile_span(wait["tile"], size="md")
        note = f'<span class="wait-note">잔여 {wait["remaining"]}장</span>'
        blocks.append(f'<div class="wait-block">{tile_html}{note}</div>')
    furiten_note = ""
    if any(w["furiten"] for w in normalized):
        furiten_note = (
            '<div class="furiten-note" style="margin: 0.05rem 0 0.35rem 0;">'
            '후리텐 · 현재 모든 요구패에 대해 론 불가 / 쯔모만 가능'
            '</div>'
        )
    return furiten_note + "".join(blocks)


def _expand_meld_tiles(meld: str) -> list[str]:
    meld = meld.strip()
    m = re.fullmatch(r"(Chi|Pon|Kan)\s+(.+)", meld)
    if not m:
        return parse_compact_tiles(meld)
    meld_type, tile_text = m.groups()
    base = parse_compact_tiles(tile_text)
    if not base:
        return []
    if meld_type == "Chi":
        return base
    if meld_type == "Pon":
        return [base[0]] * 3
    if meld_type == "Kan":
        return [base[0]] * 4
    return base


def render_meld_list(melds: list[str], size: str = "sm") -> str:
    if not melds:
        return '<div class="muted-text">없음</div>'
    blocks = [render_grouped_tiles(_expand_meld_tiles(meld), size=size) for meld in melds]
    return "".join(blocks)


def render_flattened_melds(self_melds: list[str], other_melds: list[list[str]], size: str = "sm") -> str:
    all_melds = list(self_melds)
    for meld_group in other_melds:
        all_melds.extend(meld_group)
    return render_meld_list(all_melds, size=size)


def _flatten_other_discards(other_discards: list[list[str]]) -> list[str]:
    return list(chain.from_iterable(other_discards))


def _flatten_all_meld_tiles(self_melds: list[str], other_melds: list[list[str]]) -> list[str]:
    flat: list[str] = []
    for meld in self_melds:
        flat.extend(_expand_meld_tiles(meld))
    for seat_melds in other_melds:
        for meld in seat_melds:
            flat.extend(_expand_meld_tiles(meld))
    return flat


def render_relevant_visible_info(option: dict) -> str:
    waits = [_normalize_wait_for_display(w) for w in option.get("waits", [])]
    if not waits:
        return '<div class="muted-text">표시할 화료 관련 공개 정보가 없습니다.</div>'

    wait_tiles = [w["tile"] for w in waits]
    wait_set = set(wait_tiles)

    self_discards = Counter(_normalize_code(tile) for tile in option.get("self_discards", []))
    other_discards = Counter(_normalize_code(tile) for tile in _flatten_other_discards(option.get("other_discards", [])))
    meld_tiles = Counter(_normalize_code(tile) for tile in _flatten_all_meld_tiles(option.get("self_melds", []), option.get("other_melds", [])))
    dora_tiles = Counter(_normalize_code(tile) for tile in option.get("dora_indicators", []))

    blocks = []
    for wait in waits:
        tile = wait["tile"]
        reasons = []
        if self_discards[tile]:
            reasons.append(f"자기 버림 {self_discards[tile]}장")
        if other_discards[tile]:
            reasons.append(f"상대 버림 {other_discards[tile]}장")
        if meld_tiles[tile]:
            reasons.append(f"공개 멘츠 {meld_tiles[tile]}장")
        if dora_tiles[tile]:
            reasons.append(f"도라표시 {dora_tiles[tile]}장")
        if not reasons:
            reasons.append("공개 정보 없음")

        tile_html = _tile_span(tile, size="md")
        note_html = f'<span class="wait-note">잔여 {wait["remaining"]}장</span>'
        reason_html = f'<div class="muted-text" style="margin-top:0.15rem">{" / ".join(reasons)}</div>'
        blocks.append(f'<div class="wait-block">{tile_html}{note_html}</div>{reason_html}')

    furiten_note = ""
    if any(w["furiten"] for w in waits):
        furiten_note = (
            '<div class="furiten-note" style="margin: 0.05rem 0 0.35rem 0;">'
            '후리텐 · 현재 모든 요구패에 대해 론 불가 / 쯔모만 가능'
            '</div>'
        )
    return furiten_note + "".join(blocks)
