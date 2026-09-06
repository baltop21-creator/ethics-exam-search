from __future__ import annotations

import base64
import hmac
import html
import math
from pathlib import Path

import pandas as pd
import streamlit as st

from archive_content import format_answer, format_explanation, split_explanation, split_tags
from archive_search import filter_questions, prepare_search_data

ROOT = Path(__file__).resolve().parent
MONTHS = {"06": "6월 모의평가", "09": "9월 모의평가", "11": "수능"}
DEFAULTS = {
    "query": "", "years": [], "months": [], "include_explanations": False,
    "page": 1, "sort": "최신순", "page_size": 10,
}

st.set_page_config(
    page_title="생활과 윤리 기출 아카이브 · BALTOP",
    page_icon=str(ROOT / "assets" / "kwon-pink-glasses.jpg"), layout="wide",
)
st.html("<style>" + (ROOT / "assets" / "archive.css").read_text(encoding="utf-8") + "</style>")


@st.cache_data(show_spinner=False, max_entries=96)
def image_data(path: str, modified: int) -> str:
    source = Path(path)
    mime = {".webp": "image/webp", ".png": "image/png", ".jpg": "image/jpeg"}[source.suffix]
    return f"data:{mime};base64," + base64.b64encode(source.read_bytes()).decode("ascii")


def image_uri(path: Path) -> str:
    return image_data(str(path), path.stat().st_mtime_ns)


def brand() -> None:
    portrait = image_uri(ROOT / "assets" / "kwon-pink-glasses.jpg")
    st.html(
        '<div class="brandbar"><a class="wordmark" href="https://baltop.kr" target="_self">BALTOP</a>'
        '<span class="brand-label">권선생의 윤리 수업</span>'
        f'<img class="portrait" src="{portrait}" alt="분홍 안경을 쓴 권선생 브랜드 사진"></div>'
    )


def reset_search() -> None:
    for key, value in DEFAULTS.items():
        st.session_state[key] = value.copy() if isinstance(value, list) else value


def quick_search(word: str) -> None:
    reset_search()
    st.session_state["query"] = word


def move_page(amount: int) -> None:
    st.session_state["page"] += amount


def logout() -> None:
    st.session_state.clear()


brand()
if not st.session_state.get("logged_in", False):
    with st.container(key="access"):
        st.html('<h1 class="access-title">생활과 윤리<br>기출 아카이브</h1>')
        st.write("수업에서 만난 질문을, 기출에서 다시 찾아보세요.")
        with st.form("access_form", clear_on_submit=True):
            password = st.text_input("접속번호", type="password")
            entered = st.form_submit_button("아카이브 들어가기", type="primary", width="stretch")
        if entered:
            try:
                expected = str(st.secrets["my_password"])
            except (KeyError, FileNotFoundError):
                expected = ""
            if expected and hmac.compare_digest(password.encode(), expected.encode()):
                st.session_state["logged_in"] = True
                st.rerun()
            elif not expected:
                st.error("접속 설정을 확인 중입니다. 선생님께 알려 주세요.")
            else:
                st.error("접속번호를 다시 확인해 주세요.")
        st.caption("담당 학생을 위한 수업 자료입니다. 접속번호와 자료는 외부에 공유하지 말아 주세요.")
    st.stop()


@st.cache_data(show_spinner=False)
def load_archive(modified: int) -> pd.DataFrame:
    return prepare_search_data(pd.read_csv(ROOT / "keyword_mapping.csv", encoding="utf-8-sig"))


try:
    data = load_archive((ROOT / "keyword_mapping.csv").stat().st_mtime_ns)
except (OSError, ValueError, KeyError, pd.errors.ParserError):
    st.error("기출 자료를 불러오지 못했습니다. 잠시 후 다시 접속해 주세요.")
    st.stop()
if data.empty:
    st.info("등록된 기출 자료가 없습니다.")
    st.stop()
for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value.copy() if isinstance(value, list) else value

years = sorted(data["year"].unique().tolist(), reverse=True)
exam_count = data[["year", "month"]].drop_duplicates().shape[0]
st.html(
    '<h1 class="archive-title">생활과 윤리 기출 아카이브</h1>'
    '<div class="archive-summary">사상가와 개념으로 찾는 평가원 기출'
    f'<span>{years[-1]}–{years[0]}학년도 · {exam_count}회 · {len(data):,}문항</span></div>'
)
with st.container(key="search"):
    with st.form("search_form", border=False):
        st.text_input(
            "사상가·개념·문항 번호", key="query", max_chars=160,
            placeholder="예: 해외 원조",
        )
        left, right = st.columns(2)
        left.multiselect("학년도", years, key="years", placeholder="전체 학년도")
        right.multiselect(
            "시험", list(MONTHS), key="months", format_func=lambda code: MONTHS[code],
            placeholder="전체 시험",
        )
        st.checkbox("해설까지 검색", key="include_explanations",
                    help="기본 검색은 키워드와 문항 번호를 찾습니다. 선택하면 정답·오답 해설도 함께 찾습니다.")
        search_col, reset_col = st.columns([3, 1])
        if search_col.form_submit_button("기출 검색", type="primary", icon=":material/search:", width="stretch"):
            st.session_state["page"] = 1
        reset_col.form_submit_button("초기화", on_click=reset_search, width="stretch")
    st.caption("띄어쓰기는 달라도 괜찮아요. ‘칸트, 사형’처럼 쉼표로 나누면 두 조건을 모두 찾습니다.")
    with st.container(horizontal=True, key="quick"):
        for keyword in ["칸트", "롤스", "공리주의", "해외 원조"]:
            st.button(keyword, on_click=quick_search, args=(keyword,), key=f"quick_{keyword}")

results = filter_questions(
    data, st.session_state["query"], years=st.session_state["years"] or None,
    months=st.session_state["months"] or None,
    include_explanations=st.session_state["include_explanations"],
)
active = bool(st.session_state["query"].strip() or st.session_state["years"] or st.session_state["months"])
st.html(f'<h2 class="results-title">{"검색 결과" if active else "전체 기출"} <span>{len(results):,}문항</span></h2>')


def question_title(row: dict) -> str:
    return f'{row["year"]}학년도 · {MONTHS[row["month"]]} · {row["qnum"]}번'


def render_explanation(row: dict) -> None:
    correct, wrong = split_explanation(row)
    st.html(f'<div class="answer">정답 {html.escape(format_answer(row.get("정답", "")))}</div>')
    for label, value in [("정답 해설", correct), ("오답피하기", wrong)]:
        if value:
            st.html(
                f'<div class="explanation-label">{label}</div>'
                f'<div class="explanation">{html.escape(format_explanation(value))}</div>'
            )


def question_image(row: dict, original: bool = False, zoom: bool = False) -> None:
    source = ROOT / "문제출력결과_300dpi" / f'{row["id"]}.png'
    preview = ROOT / "문제출력결과_web" / f'{row["id"]}.webp'
    path = source if original or not preview.exists() else preview
    if not path.is_file():
        st.warning("문제 이미지를 불러오지 못했습니다. 문항 번호를 선생님께 알려 주세요.")
        return
    label = html.escape(question_title(row) + " 문제 이미지")
    css_class = "original-image" if zoom else "question-image"
    markup = f'<img class="{css_class}" src="{image_uri(path)}" alt="{label}">'
    if zoom:
        markup = '<div class="image-zoom">' + markup + "</div>"
    st.html(markup)


@st.dialog("문제 크게 보기", width="large")
def show_question(row: dict) -> None:
    if not st.session_state.get("logged_in", False):
        st.stop()
    st.subheader(question_title(row))
    zoom = st.toggle("원본 크기로 확대", key=f'zoom_{row["id"]}')
    if zoom:
        st.caption("이미지를 좌우로 움직여 볼 수 있습니다.")
    question_image(row, original=True, zoom=zoom)
    with st.expander("정답 및 해설 보기"):
        render_explanation(row)
    if st.button("닫기", key="close_question"):
        st.rerun()


def paginator(position: str, pages: int) -> None:
    with st.container(key=f"paginator_{position}"):
        previous, indicator, following = st.columns([1, 2, 1])
    previous.button(
        "이전", icon=":material/chevron_left:", key=f"prev_{position}",
        disabled=st.session_state["page"] <= 1, on_click=move_page, args=(-1,), width="stretch",
    )
    indicator.html(f'<div class="page-indicator">{st.session_state["page"]} / {pages} 페이지</div>')
    following.button(
        "다음", icon=":material/chevron_right:", key=f"next_{position}",
        disabled=st.session_state["page"] >= pages, on_click=move_page, args=(1,), width="stretch",
    )


if results.empty:
    st.info("조건에 맞는 문항이 없습니다. 검색어를 줄이거나 학년도·시험 범위를 넓혀 보세요.")
    if not st.session_state["include_explanations"]:
        st.caption("해설에 나온 표현을 찾고 있다면 ‘해설까지 검색’을 선택해 보세요.")
    st.button("검색 조건 초기화", on_click=reset_search)
else:
    with st.container(key="result_options"):
        order_col, size_col = st.columns(2)
    order_col.selectbox("정렬", ["최신순", "오래된순"], key="sort")
    size_col.selectbox("페이지당 문항", [10, 20], key="page_size", format_func=lambda n: f"{n}문항")
    signature = (
        st.session_state["query"], tuple(st.session_state["years"]), tuple(st.session_state["months"]),
        st.session_state["include_explanations"], st.session_state["sort"], st.session_state["page_size"],
    )
    if signature != st.session_state.get("_search_signature"):
        st.session_state["page"] = 1
        st.session_state["_search_signature"] = signature
    latest = st.session_state["sort"] == "최신순"
    results = results.sort_values(["year", "month", "qnum"], ascending=[not latest, not latest, True])
    page_size = st.session_state["page_size"]
    pages = math.ceil(len(results) / page_size)
    st.session_state["page"] = max(1, min(st.session_state["page"], pages))
    start = (st.session_state["page"] - 1) * page_size
    selected = results.iloc[start:start + page_size]
    st.caption(f"{start + 1}–{start + len(selected)}번째 문항 · 같은 시험 안에서는 문항 번호순")
    paginator("top", pages)
    records = selected.to_dict("records")
    for offset in range(0, len(records), 2):
        for column, row in zip(st.columns(2, gap="large"), records[offset:offset + 2]):
            with column, st.container(key=f'question_{row["id"]}'):
                st.html(f'<h3 class="question-title">{question_title(row)}</h3>')
                tags = "".join(f"<span>{html.escape(tag)}</span>" for tag in split_tags(row.get("키워드 태그", "")))
                st.html('<div class="question-tags">' + tags + "</div>")
                if st.button("문제 크게 보기", icon=":material/zoom_in:", key=f'open_{row["id"]}', width="stretch"):
                    show_question(row)
                question_image(row)
                with st.expander("정답 및 해설 보기"):
                    render_explanation(row)
    paginator("bottom", pages)

st.divider()
st.html(
    '<div class="archive-footer"><strong>권선생의 생활과 윤리 수업</strong>'
    '<p>담당 학생을 위한 수업 자료입니다. 접속번호와 자료는 외부에 공유하지 말아 주세요.</p>'
    '<p>문제 출처: 한국교육과정평가원 · 해설 출처: EBSi 등 원작성자<br>자료 정리: 권선생 · BALTOP</p></div>'
)
with st.container(horizontal=True, key="footer_actions"):
    st.link_button("BALTOP 홈", "https://baltop.kr")
    st.link_button("오류·개선 의견", "https://www.youtube.com/channel/UCs1C89ggIPZXfD8_cAdaDSg/community")
    st.button("나가기", on_click=logout)
