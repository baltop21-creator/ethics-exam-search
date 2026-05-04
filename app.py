import streamlit as st
import pandas as pd
import os
from PIL import Image

# --- [비밀번호 자물쇠 코드 시작 (담백한 버전)] ---
if "logged_in" not in st.session_state:
    st.session_state["logged_in"] = False

if not st.session_state["logged_in"]:
    # 크고 진한 title 대신, 작고 옅은 caption 사용
    st.caption("생활과윤리 평가원 기출검색기")
    
    # 안내 문구 단순화
    password = st.text_input("접속번호를 입력하세요.", type="password")
    
    if password == st.secrets["my_password"]:
        st.session_state["logged_in"] = True
        st.rerun() 
    elif password:
        # 에러 문구도 담백하게 수정
        st.error("접속번호가 일치하지 않습니다.")
        
    st.stop() 
# --- [비밀번호 자물쇠 코드 끝] ---

# 페이지 기본 설정
st.set_page_config(
    page_title="수능 생윤 기출문제 검색기",
    page_icon="📖",
    layout="wide"
)

# 깔끔한 UI를 위한 커스텀 CSS 적용
st.markdown("""
<style>
    @import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.css');
    
    /* 앱 전체 배경 및 기본 텍스트 색상 */
    [data-testid="stAppViewContainer"] {
        background-color: var(--background-color) !important;
    }
    /* 텍스트 색상 우선순위 적용 (Streamlit 테마 변수 활용) */
    .stMarkdown p, .stMarkdown h1, .stMarkdown h2, .stMarkdown h3, .stMarkdown h4, .stMarkdown span {
        color: var(--text-color) !important;
    }
    
    .main-title {
        font-family: 'Pretendard', 'Noto Sans KR', sans-serif;
        font-size: 2.8rem;
        font-weight: 500;
        color: var(--text-color) !important;
        text-align: center;
        margin-bottom: 0.5rem;
    }
    .sub-title {
        font-size: 1.1rem;
        color: var(--text-color) !important;
        opacity: 0.7;
        text-align: center;
        margin-bottom: 2rem;
    }
    
    /* 공통 태그 스타일 */
    .tag-common {
        padding: 0.3rem 0.8rem;
        border-radius: 20px;
        font-size: 0.9rem;
        font-weight: 600;
        margin-right: 0.4rem;
        display: inline-block;
        margin-bottom: 0.4rem;
        box-shadow: 0 1px 2px rgba(0,0,0,0.05);
    }
    .keyword-tag {
        background-color: #EEF2FF !important;
        color: #4F46E5 !important;
    }
    .year-tag {
        background-color: #ECFDF5 !important;
        color: #047857 !important;
    }
    .exam-tag {
        background-color: #FEF3C7 !important;
        color: #B45309 !important;
    }
    
    /* 이미지 스타일 */
    .stImage > img {
        border-radius: 8px;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06);
        border: 1px solid #E2E8F0 !important;
        margin-bottom: 1rem;
    }
    .streamlit-expanderHeader {
        font-weight: 600;
        border-radius: 6px;
    }
    
    /* 검색 박스 (Expander) 및 결과 카드 컨테이너 스타일 */
    div[data-testid="stExpander"],
    div[data-testid="stVerticalBlock"] > div > div[data-testid="stVerticalBlock"] {
        background-color: var(--secondary-background-color) !important;
        border: 1px solid #E2E8F0 !important;
        border-radius: 12px !important;
    }
    div[data-testid="stVerticalBlock"] > div > div[data-testid="stVerticalBlock"] {
        padding: 1.5rem;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05), 0 2px 4px -1px rgba(0, 0, 0, 0.03);
        margin-bottom: 1.5rem;
        border-left: 4px solid #2563EB !important;
    }
    
    /* 포인트 블루 (강조 및 포커스) */
    div[data-testid="stTextInput"] div[data-baseweb="input"]:focus-within,
    div[data-testid="stMultiSelect"] div[data-baseweb="select"]:focus-within {
        border-color: #2563EB !important;
        box-shadow: 0 0 0 1px #2563EB !important;
    }
    
    /* 연한 블루 박스 (안내 문구) */
    div[data-testid="stInfo"] {
        background-color: #EFF6FF !important;
        border: 1px solid #BFDBFE !important;
        color: #1E3A8A !important;
        border-radius: 8px;
    }
    div[data-testid="stInfo"] svg {
        fill: #2563EB !important;
        color: #2563EB !important;
    }
    
    /* 다크모드 대응 (OS 환경 설정 우선) */
    @media (prefers-color-scheme: dark) {
        .keyword-tag {
            background-color: #312E81 !important;
            color: #E0E7FF !important;
        }
        .year-tag {
            background-color: #064E3B !important;
            color: #D1FAE5 !important;
        }
        .exam-tag {
            background-color: #78350F !important;
            color: #FEF3C7 !important;
        }
        div[data-testid="stInfo"] {
            background-color: #1E3A8A !important;
            border: 1px solid #1D4ED8 !important;
            color: #DBEAFE !important;
        }
        div[data-testid="stExpander"],
        div[data-testid="stVerticalBlock"] > div > div[data-testid="stVerticalBlock"],
        .stImage > img {
            border-color: #334155 !important;
        }
    }
    
    @media print {
        /* 사이드바, 상단 메뉴바 등 인쇄에 불필요한 UI 숨기기 */
        header, .st-emotion-cache-1avcm0n {
            display: none !important;
        }
        
        /* 컨테이너 및 엘리먼트가 페이지 중간에 잘리거나 겹치지 않도록 강제 보호 */
        div[data-testid="stVerticalBlock"] > div, 
        div[data-testid="stExpander"], 
        .stImage {
            page-break-inside: avoid !important;
            break-inside: avoid !important;
            page-break-before: auto !important;
            page-break-after: auto !important;
            margin-bottom: 20px !important;
        }
    }
</style>
""", unsafe_allow_html=True)

# 헤더 영역
st.markdown('<div class="main-title">수능 생활과 윤리 기출문제 검색기</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-title">사상가 또는 개념, 연도, 시험(6월,9월,수능)으로 기출문제를 빠르게 찾아보세요.</div>', unsafe_allow_html=True)

# 데이터 로딩 및 전처리 (캐시 적용)
@st.cache_data(ttl=3600)
def load_data():
    csv_path = 'keyword_mapping.csv'
    if not os.path.exists(csv_path):
        return pd.DataFrame()
    
    # utf-8-sig 인코딩으로 불러오기
    try:
        df = pd.read_csv(csv_path, encoding='utf-8-sig')
    except Exception:
        df = pd.read_csv(csv_path)
        
    # 문항 번호(예: 20261101) 파싱
    df['문항 번호 문자열'] = df['문항 번호'].astype(str)
    
    # 길이가 8이 아닌 잘못된 데이터가 있을 경우를 대비하여 패딩
    df['문항 번호 문자열'] = df['문항 번호 문자열'].str.zfill(8)
    
    df['Year'] = df['문항 번호 문자열'].str[:4]
    df['Month'] = df['문항 번호 문자열'].str[4:6]
    df['QNum'] = df['문항 번호 문자열'].str[6:8]
    
    # 이미지 파일 1:1 매칭 (문제출력결과_300dpi/{문항번호}.png)
    image_dir = '문제출력결과_300dpi'
    df['image_path'] = df['문항 번호 문자열'].apply(lambda x: os.path.join(image_dir, f"{x}.png"))
    
    return df

# 데이터 로드
df = load_data()

# 화면 구성
if df.empty:
    st.warning("⚠️ **데이터를 불러올 수 없습니다.**\n\n'keyword_mapping.csv' 파일이 아직 생성되지 않았거나 경로에 없습니다.")
else:
    # 검색 UI 구성 (메인 화면 상단)
    with st.expander(":material/search: 기출문제 검색", expanded=True):
        # 첫 번째 줄: 사상가 또는 개념 검색 (가로 전체 차지)
        search_query = st.text_input(":material/person_search: 사상가 또는 개념 검색", placeholder="예: 칸트, 롤스, 해외원조...")
        
        # 두 번째 줄: 연도 선택, 시험 선택 (2단 레이아웃)
        col1, col2 = st.columns(2)
        
        with col1:
            years = sorted(df['Year'].unique().tolist(), reverse=True)
            selected_years = st.multiselect(
                ":material/calendar_today: 연도 선택", 
                options=years, 
                default=[],
                placeholder="연도를 선택하세요."
            )
            
        with col2:
            month_mapping = {"06": "6월 모의평가", "09": "9월 모의평가", "11": "수능"}
            available_months = sorted(df['Month'].unique().tolist())
            selected_months = st.multiselect(
                ":material/edit_document: 시험 선택", 
                options=available_months, 
                format_func=lambda x: month_mapping.get(x, f"{x}월"), 
                default=[],
                placeholder="시험을 선택하세요."
            )

    # 필터링 로직 적용
    filtered_df = df.copy()
    
    if search_query:
        # 키워드 태그 열에서 검색어 필터링 (결측치 및 대소문자 무시)
        mask = filtered_df['키워드 태그'].str.contains(search_query, na=False, case=False)
        filtered_df = filtered_df[mask]
        
    if selected_years:
        filtered_df = filtered_df[filtered_df['Year'].isin(selected_years)]
        
    if selected_months:
        filtered_df = filtered_df[filtered_df['Month'].isin(selected_months)]
        
    # 상단 검색 결과 수 안내
    conditions = []
    if search_query:
        conditions.append(f"'{search_query}'")
    if selected_years:
        for y in selected_years:
            conditions.append(f"'{y}학년도'")
    if selected_months:
        for m in selected_months:
            m_name = month_mapping.get(m, f"{m}월")
            conditions.append(f"'{m_name}'")
            
    if not conditions:
        pass  # 초기 화면에서 안내 문구 없이 빈 화면 유지 (전체 출력 방지)
    else:
        conditions_str = ", ".join(conditions)
        result_msg = f"{conditions_str} 조건으로 총 <b>{len(filtered_df)}</b>개의 문항이 검색되었습니다."
        
        st.markdown(f"<h3 style='text-align: center; color: var(--text-color); margin-top: 1rem; margin-bottom: 2rem; font-size: 1.3rem;'>{result_msg}</h3>", unsafe_allow_html=True)
        
        if len(filtered_df) > 0:
            # 화면을 2단 레이아웃으로 분할
            cols = st.columns(2)
            
            for idx, (_, row) in enumerate(filtered_df.iterrows()):
                col = cols[idx % 2] # 0번, 1번 컬럼 번갈아가며 배치
                
                with col:
                    # 카드 느낌의 컨테이너를 위해 st.container 사용 (CSS 연동)
                    with st.container():
                        img_path = row['image_path']
                        q_num_full = row.get('문항 번호', '알 수 없음')
                        year = row.get('Year', '')
                        month = row.get('Month', '')
                        q_num = row.get('QNum', '')
                        keywords = row.get('키워드 태그', '')
                        
                        exam_name = month_mapping.get(month, f"{month}월")
                        st.markdown(f"<h4 style='color: var(--text-color); margin-bottom: 0.8rem; font-weight: 500;'>{year}학년도 {exam_name} {int(q_num)}번</h4>", unsafe_allow_html=True)
                        
                        # 태그 렌더링 (연도, 시험, 사상가/개념)
                        tags_html = ""
                        tags_html += f'<span class="tag-common year-tag">#{year}학년도</span>'
                        tags_html += f'<span class="tag-common exam-tag">#{exam_name}</span>'
                        
                        if pd.notna(keywords):
                            tags = [t.strip() for t in str(keywords).split() if t.strip()]
                            for tag in tags:
                                display_tag = tag if tag.startswith('#') else f"#{tag}"
                                tags_html += f'<span class="tag-common keyword-tag">{display_tag}</span>'
                        
                        st.markdown(f"<div style='margin-bottom: 1.5rem;'>{tags_html}</div>", unsafe_allow_html=True)
                        
                        # 이미지 렌더링
                        if os.path.exists(img_path):
                            img = Image.open(img_path)
                            st.image(img, width='stretch')
                        else:
                            st.error(f"이미지 파일을 찾을 수 없습니다: {os.path.basename(img_path)}")
                            st.caption("해당 문항에 매칭되는 이미지가 '문제출력결과_300dpi' 폴더에 존재하지 않습니다.")
                        
                        # 정답, 해설, 오답피하기 아코디언 (expander)
                        with st.expander(":material/check_circle: 정답 및 해설 보기"):
                            ans = row.get('정답', '')
                            st.markdown(f"**정답:** {ans}")
                            
                            exp = row.get('정답 해설', '')
                            if pd.notna(exp) and str(exp).strip():
                                st.markdown(f"**해설:**\n{exp}")
                            
                            wrong_avoid = row.get('오답피하기', '')
                            if pd.notna(wrong_avoid) and str(wrong_avoid).strip():
                                st.markdown("---")
                                st.markdown(f"**:material/lightbulb: 오답 피하기:**\n{wrong_avoid}")
        
        else:
            st.info("입력하신 검색 조건과 일치하는 기출문제가 없습니다. 필터를 조정하거나 다른 키워드(예: 칸트, 벤담)로 검색해 보세요.")

# 푸터 (저작권 명시)
st.markdown("""
<div style="font-size: 11px; color: #a0a0a0; line-height: 1.4; margin-top: 30px; text-align: center;">
ⓒ 2026. 윤리는권선생 All rights reserved. <span style="font-size: 0.8em; color: #c0c0c0;">v1.0</span><br>
* 본 프로그램의 기획 및 개발 저작권은 제작자에게, 수록된 기출문제의 저작권은 한국교육과정평가원에, 문항 해설의 원저작권은 EBSi 등 원작성자에게 있습니다.<br>
<br>
💡 오류 신고 및 개선 건의: <a href="https://www.youtube.com/channel/UCs1C89ggIPZXfD8_cAdaDSg/community" target="_blank" style="color: #a0a0a0; text-decoration: underline;">여기</a>를 눌러 남겨주세요.
</div>
""", unsafe_allow_html=True)
