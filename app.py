from pathlib import Path
import sqlite3

import pandas as pd
import streamlit as st

from grading.data import load_or_create_records

BASE_DIR = Path(__file__).resolve().parent
SOURCE_FILE = BASE_DIR / "data" / "scr.csv"
SOURCE_FILES = [
    SOURCE_FILE,
    BASE_DIR / "data" / "scr.xls",
    BASE_DIR / "data" / "scr.xlsx",
    BASE_DIR / "data" / "scr.xlsm",
]
DATABASE_FILE = BASE_DIR / "stat2030.db"
GRADE_ORDER = ["A", "B", "C", "F"]

st.set_page_config(page_title="STAT2030 성적 조회", page_icon="📚", layout="wide")
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Gowun+Dodum&display=swap');
    html, body, [class*="css"] { font-family: 'DM Sans', 'Gowun Dodum', sans-serif; }
    .stApp { background: #f5f6f4; }
    .block-container { max-width: 1100px; padding-top: 4.5rem; padding-bottom: 4rem; }
    .eyebrow { color: #637269; font-size: .78rem; letter-spacing: .14em; font-weight: 700; text-transform: uppercase; }
    .result-card { background: white; border: 1px solid #e2e7e2; border-radius: 18px; padding: 22px 24px; margin: 12px 0; }
    div[data-testid="stMetric"] { background: white; border: 1px solid #e2e7e2; padding: 14px 16px; border-radius: 14px; }
    </style>
    """,
    unsafe_allow_html=True,
)


def initialize_records() -> pd.DataFrame:
    return load_or_create_records(SOURCE_FILES, DATABASE_FILE)


def clear_lookup() -> None:
    st.session_state["sid_input"] = ""
    st.session_state["name_input"] = ""
    st.session_state["lookup_result"] = None


try:
    students = initialize_records()
except (ValueError, OSError, sqlite3.Error) as error:
    st.error(f"성적 데이터를 준비하지 못했습니다: {error}")
    st.info("data/scr.csv 또는 data/scr.xls 파일의 컬럼과 입력값을 확인한 뒤 앱을 새로고침해 주세요.")
    st.stop()

st.markdown('<div class="eyebrow">STAT2030 · STUDENT PORTAL</div>', unsafe_allow_html=True)
st.title("성적 조회 시스템")
st.write("성적 분포를 확인하고, 학번과 이름으로 개인 성적을 안전하게 조회하세요.")

if students.empty:
    st.warning("아직 등록된 성적 데이터가 없습니다. `data/scr.csv`에 성적 파일을 넣고 앱을 새로고침하세요.")
    st.caption("필수 컬럼: sid, name, dept, mid, fin, absent, hw")
else:
    top_left, top_right = st.columns(2, gap="large")
    with top_left:
        st.subheader("등급별 학생 수")
        grade_counts = (
            students["grade"].value_counts()
            .reindex(GRADE_ORDER, fill_value=0)
            .rename_axis("등급")
            .reset_index(name="학생 수")
        )
        st.bar_chart(grade_counts, x="등급", y="학생 수", color="#52745d")
    with top_right:
        st.subheader("총점 분포")
        histogram = pd.cut(students["total"], bins=10, include_lowest=True).value_counts(sort=False)
        histogram.index = histogram.index.map(lambda interval: f"{interval.left:.0f}–{interval.right:.0f}")
        chart_data = histogram.rename_axis("총점 구간").rename("학생 수")
        st.bar_chart(chart_data, color="#78917d")

    st.divider()
    st.subheader("내 성적 조회")
    st.caption("학번과 이름을 모두 입력해야 조회할 수 있습니다.")
    with st.form("student_lookup", clear_on_submit=False):
        input_cols = st.columns([1, 1, 0.45], vertical_alignment="bottom")
        input_cols[0].text_input("학번", key="sid_input", placeholder="예: 20240001")
        input_cols[1].text_input("이름", key="name_input", placeholder="등록된 이름")
        submitted = input_cols[2].form_submit_button("성적 조회", type="primary", use_container_width=True)

    if submitted:
        sid = st.session_state["sid_input"].strip()
        name = st.session_state["name_input"].strip()
        matched = students[
            (students["sid"].astype(str).str.strip() == sid)
            & (students["name"].astype(str).str.strip() == name)
        ]
        st.session_state["lookup_result"] = matched.iloc[0].to_dict() if not matched.empty else False

    result = st.session_state.get("lookup_result")
    if result is False:
        st.error("입력한 학번과 이름에 해당하는 학생을 찾을 수 없습니다. 정보를 다시 확인해 주세요.")
    elif isinstance(result, dict):
        st.markdown('<div class="result-card">', unsafe_allow_html=True)
        st.markdown(f"### {result['name']} 학생의 성적")
        st.caption(f"학번 {result['sid']}　·　{result['dept'] or '학과 정보 없음'}")
        marks = st.columns(5)
        marks[0].metric("중간", f"{result['mid']:g} / 40")
        marks[1].metric("기말", f"{result['fin']:g} / 40")
        marks[2].metric("출석", f"{result['att']} / 10")
        marks[3].metric("과제", f"{result['hw']:g} / 10")
        marks[4].metric("총점", f"{result['total']:g} / 100")
        st.markdown(f"**순위:** {int(result['rank'])}등　　**등급:** {result['grade']}")
        st.markdown('</div>', unsafe_allow_html=True)

        messages = {
            "A": ("success", "훌륭한 성과예요! 꾸준히 쌓아온 노력이 좋은 결과로 이어졌습니다. 지금의 자신감을 바탕으로 다음 목표에도 도전해 보세요."),
            "B": ("success", "탄탄하게 잘해냈어요! 지금의 학습 리듬을 이어가고, 조금 어려웠던 부분을 다듬으면 더 큰 성장을 기대할 수 있습니다."),
            "C": ("info", "한 학기 동안 수고 많았어요. 이번 결과는 다음 도약을 위한 출발점입니다. 취약했던 단원을 하나씩 정리하며 다시 도전해 봅시다."),
            "F": ("warning", "이번 결과가 여러분의 가능성을 정하는 것은 아니에요. 출석과 과제부터 작은 목표를 세워 다시 시작해 봐요. 다음 도전을 응원합니다!"),
        }
        message_type, message = messages[result["grade"]]
        getattr(st, message_type)(message)
        st.button("조회 완료", on_click=clear_lookup, type="primary")

st.caption(f"데이터베이스: {DATABASE_FILE.name} · 등록 학생 {len(students):,}명")
