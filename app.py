from __future__ import annotations

import pandas as pd
import streamlit as st

from utils.auth import password_policy_message
from utils.config import APP_TITLE, STUDENT_ID, STUDENT_NAME
from utils.database import (
    authenticate_user,
    create_user,
    get_leaderboard,
    get_user_history,
    get_user_stats_summary,
    init_db,
    record_attempt,
)
from utils.question_generator import generate_question_batch, next_batch_seed
from utils.quiz_engine import grade_question
from utils.tile_render import (
    inject_tile_css,
    render_compact_tiles,
    render_dora_indicators,
    render_flattened_melds,
    render_relevant_visible_info,
    render_waits,
)

st.set_page_config(page_title=APP_TITLE, page_icon="🀄", layout="wide")


def init_session_state() -> None:
    defaults = {
        "logged_in": False,
        "user_id": None,
        "username": None,
        "batch_seed": 20260416,
        "question_index": 0,
        "last_result": None,
        "solved_question_ids": [],
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def logout() -> None:
    for key in [
        "logged_in",
        "user_id",
        "username",
        "batch_seed",
        "question_index",
        "last_result",
        "solved_question_ids",
    ]:
        if key in st.session_state:
            del st.session_state[key]
    init_session_state()
    st.rerun()


def login_success(user: dict) -> None:
    st.session_state.logged_in = True
    st.session_state.user_id = user["id"]
    st.session_state.username = user["username"]
    st.session_state.last_result = None
    st.rerun()


def render_header() -> None:
    st.title(APP_TITLE)
    st.caption("중간고사 대체 과제용 Streamlit 프로젝트")
    col1, col2 = st.columns(2)
    with col1:
        st.info(f"학번: **{STUDENT_ID}**")
    with col2:
        st.info(f"이름: **{STUDENT_NAME}**")
    st.markdown(
        """
        마작 텐파이 EV 퀴즈  
        4개의 텐파이 선지 중 가장 기대값(EV)이 높은 패보를 고르시오.
        """
    )


def render_login() -> None:
    st.subheader("로그인 / 회원가입")
    tab1, tab2 = st.tabs(["로그인", "회원가입"])

    with tab1:
        with st.form("login_form"):
            username = st.text_input("아이디", key="login_username")
            password = st.text_input("비밀번호", type="password", key="login_password")
            submitted = st.form_submit_button("로그인")
        if submitted:
            ok, user_or_message = authenticate_user(username, password)
            if ok:
                st.success("로그인에 성공했습니다.")
                login_success(user_or_message)
            else:
                st.error(user_or_message)

    with tab2:
        st.caption(password_policy_message())
        with st.form("register_form"):
            username = st.text_input("새 아이디", key="register_username")
            password = st.text_input("새 비밀번호", type="password", key="register_password")
            password2 = st.text_input("비밀번호 확인", type="password", key="register_password2")
            submitted = st.form_submit_button("회원가입")
        if submitted:
            if password != password2:
                st.error("비밀번호 확인이 일치하지 않습니다.")
            else:
                ok, message = create_user(username, password)
                if ok:
                    st.success(message)
                else:
                    st.error(message)


def render_sidebar() -> str:
    with st.sidebar:
        st.header("메뉴")
        st.write(f"현재 로그인: **{st.session_state.username}**")
        menu = st.radio("이동", ["대시보드", "퀴즈", "기록", "랭킹"], label_visibility="collapsed")
        st.divider()
        if st.button("새 문제 세트 생성", use_container_width=True):
            st.session_state.batch_seed = next_batch_seed()
            st.session_state.question_index = 0
            st.session_state.last_result = None
            st.success("새 룰베이스 문제 세트를 만들었습니다.")
            st.rerun()
        if st.button("문제 생성 캐시 비우기", use_container_width=True):
            generate_question_batch.clear()
            st.success("문제 생성 캐시를 비웠습니다.")
        if st.button("로그아웃", use_container_width=True):
            logout()
    return menu


def render_dashboard() -> None:
    summary = get_user_stats_summary(st.session_state.user_id)
    st.subheader("대시보드")
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("레벨", summary["level"])
    c2.metric("경험치", summary["exp"])
    c3.metric("정답 수", summary["correct_count"])
    c4.metric("오답 수", summary["wrong_count"])
    c5.metric("정답률", f'{summary["accuracy"]:.1f}%')

    st.markdown(
        """
        **경험치 규칙**
        - EV 1위 선택: 200 EXP
        - EV 2위 선택: 50 EXP
        - EV 3위 선택: 10 EXP
        - EV 4위 선택: 0 EXP
        """
    )

  

    recent = get_user_history(st.session_state.user_id, limit=5)
    st.subheader("최근 풀이 기록")
    if recent:
        df = pd.DataFrame(recent)
        df = df.rename(
            columns={
                "question_id": "문항",
                "selected_option": "선택",
                "correct_option": "정답",
                "selected_rank": "선택 랭크",
                "earned_exp": "획득 EXP",
                "is_correct": "정답 여부",
                "created_at": "풀이 시각",
            }
        )
        df["정답 여부"] = df["정답 여부"].map({1: "O", 0: "X"})
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.caption("아직 풀이 기록이 없습니다.")


def _get_batch() -> list[dict]:
    return generate_question_batch(st.session_state.batch_seed, batch_size=20)


def _get_current_question() -> dict:
    batch = _get_batch()
    idx = st.session_state.question_index % len(batch)
    return batch[idx]


def _advance_question() -> None:
    current = _get_current_question()
    st.session_state.solved_question_ids.append(current["id"])
    st.session_state.question_index += 1


def render_option_card(option: dict) -> None:
    st.markdown(f"### {option['label']}")
    st.markdown("**손패**")
    st.markdown(render_compact_tiles(option["hand"], size="lg", grouped=True), unsafe_allow_html=True)

    status_parts = ["멘젠" if option["is_menzen"] else "후로"]
    if any(w.get("furiten", False) for w in option["waits"]):
        status_parts.append("후리텐")
    chips = "".join(f"<span class='status-chip'>{part}</span>" for part in status_parts)
    st.markdown(chips, unsafe_allow_html=True)

    if option["self_melds"] or any(option["other_melds"]):
        st.markdown("**공개 멘츠**")
        st.markdown(
            render_flattened_melds(option["self_melds"], option["other_melds"], size="sm"),
            unsafe_allow_html=True,
        )

    st.markdown("**도라표시패**")
    st.markdown(render_dora_indicators(option["dora_indicators"], size="md"), unsafe_allow_html=True)

    st.markdown("**요구패 요약**")
    st.markdown(render_waits(option["waits"]), unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    c1.write(f"평균 론 점수: {option['avg_ron']:,}점")
    c2.write(f"평균 쯔모 점수: {option['avg_tsumo']:,}점")

    with st.expander("화료 관련 공개 정보", expanded=False):
        st.markdown(render_relevant_visible_info(option), unsafe_allow_html=True)
        


def render_ranked_results(ranked_options: list[dict]) -> None:
    cols = st.columns(2)
    exp_map = {1: 200, 2: 50, 3: 10, 4: 0}
    for idx, option in enumerate(ranked_options):
        with cols[idx % 2]:
            with st.container(border=True):
                st.markdown(f"#### {option['label']} · {option['rank']}위")
                st.markdown(render_waits(option["waits"]), unsafe_allow_html=True)
                st.markdown(
                    f"<div class='result-line'><strong>EV</strong>: {option['ev']:,} / "
                    f"<strong>론 확률</strong>: {option['p_ron'] * 100:.2f}% / "
                    f"<strong>쯔모 확률</strong>: {option['p_tsumo'] * 100:.2f}%</div>",
                    unsafe_allow_html=True,
                )
                st.markdown(
                    f"<div class='result-line'><strong>평균 론</strong>: {option['avg_ron']:,}점 / "
                    f"<strong>평균 쯔모</strong>: {option['avg_tsumo']:,}점 / "
                    f"<strong>획득 EXP</strong>: {exp_map.get(option['rank'], 0)}</div>",
                    unsafe_allow_html=True,
                )


def render_quiz() -> None:
    st.subheader("퀴즈 풀기")
    question = _get_current_question()

    st.markdown(f"**문항 ID**: {question['id']} | **국면**: {question['title']}")
    st.write(question["prompt"])
    st.write(f"남은 순목: **{question['draws_left']}** / 남은 패 수 근사: **{question['live_tiles']}**")

    cols = st.columns(2)
    for idx, option in enumerate(question["options"]):
        with cols[idx % 2]:
            with st.container(border=True):
                render_option_card(option)

    labels = [option["label"] for option in question["options"]]
    selected = st.radio("가장 기대값이 높은 선지를 고르세요.", labels, horizontal=True)

    c1, c2 = st.columns([1, 1])
    with c1:
        if st.button("제출", type="primary", use_container_width=True):
            result = grade_question(question, selected)
            record_attempt(st.session_state.user_id, result)
            st.session_state.last_result = result
            _advance_question()
            st.rerun()
    with c2:
        if st.button("다음 문제", use_container_width=True):
            st.session_state.last_result = None
            _advance_question()
            st.rerun()

    if st.session_state.last_result:
        result = st.session_state.last_result
        st.divider()
        st.subheader("직전 풀이 결과")
        if result["is_correct"]:
            st.success(f"정답입니다. {result['earned_exp']} EXP를 얻었습니다.")
        else:
            st.warning(
                f"오답입니다. 선택 랭크는 {result['selected_rank']}위였고, "
                f"{result['earned_exp']} EXP를 얻었습니다."
            )
        st.write(f"정답 선지: **{result['correct_option']}** / 선택 선지: **{result['selected_option']}**")
        render_ranked_results(result["ranked_options"])


def render_history() -> None:
    st.subheader("전체 풀이 기록")
    history = get_user_history(st.session_state.user_id, limit=100)
    if not history:
        st.caption("아직 풀이 기록이 없습니다.")
        return
    df = pd.DataFrame(history)
    df = df.rename(
        columns={
            "question_id": "문항",
            "selected_option": "선택",
            "correct_option": "정답",
            "selected_rank": "선택 랭크",
            "earned_exp": "획득 EXP",
            "is_correct": "정답 여부",
            "created_at": "풀이 시각",
        }
    )
    df["정답 여부"] = df["정답 여부"].map({1: "O", 0: "X"})
    st.dataframe(df, use_container_width=True, hide_index=True)


def render_leaderboard() -> None:
    st.subheader("랭킹")
    leaderboard = get_leaderboard(limit=20)
    if not leaderboard:
        st.caption("랭킹 데이터가 없습니다.")
        return

    df = pd.DataFrame(leaderboard)
    df = df.rename(
        columns={
            "username": "아이디",
            "level": "레벨",
            "exp": "경험치",
            "correct_count": "정답 수",
            "wrong_count": "오답 수",
            "accuracy": "정답률",
        }
    )
    df["정답률"] = df["정답률"].map(lambda x: f"{x:.1f}%")
    st.dataframe(df, use_container_width=True, hide_index=True)


def main() -> None:
    init_db()
    init_session_state()
    inject_tile_css()
    render_header()

    if not st.session_state.logged_in:
        render_login()
        st.stop()

    menu = render_sidebar()
    if menu == "대시보드":
        render_dashboard()
    elif menu == "퀴즈":
        render_quiz()
    elif menu == "기록":
        render_history()
    elif menu == "랭킹":
        render_leaderboard()


if __name__ == "__main__":
    main()
