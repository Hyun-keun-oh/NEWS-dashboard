import streamlit as st
import feedparser
import urllib.parse
import yfinance as yf
from datetime import datetime
import os

# --------------------------------------------------------------------------------
# [기능 추가] 일일 방문자 수 카운터 (로컬 파일 사용)
# --------------------------------------------------------------------------------
def get_daily_visitors():
    """
    visitors_log.txt 파일에 'YYYY-MM-DD,Count' 형식으로 저장하여 관리
    """
    filename = "visitors_log.txt"
    today_str = datetime.now().strftime("%Y-%m-%d")
    
    count = 0
    file_date = ""

    # 1. 파일이 없으면 생성
    if not os.path.exists(filename):
        with open(filename, "w") as f:
            f.write(f"{today_str},0")
    
    # 2. 파일 읽기
    try:
        with open(filename, "r") as f:
            content = f.read().strip().split(",")
            if len(content) == 2:
                file_date, count = content[0], int(content[1])
    except:
        pass # 에러나면 무시하고 초기화

    # 3. 카운트 로직 (세션 스테이트 활용하여 중복 방지)
    if "has_visited" not in st.session_state:
        # 오늘 날짜가 맞으면 +1, 날짜가 바뀌었으면 1로 초기화
        if file_date == today_str:
            count += 1
        else:
            count = 1
            
        # 파일 업데이트
        with open(filename, "w") as f:
            f.write(f"{today_str},{count}")
        
        # 세션에 방문 기록 남김 (새로고침 전까지는 재카운트 안됨)
        st.session_state["has_visited"] = True
    
    # 만약 세션은 있는데 날짜가 바뀌어서 파일만 리셋된 경우 표시용 변수 업데이트
    if file_date != today_str and "has_visited" in st.session_state:
         # 아주 드문 케이스지만 켜놓고 자정 넘긴 경우 등 대비해 읽기 전용으로 한번 더 체크
         pass 

    return count

# --------------------------------------------------------------------------------
# [설정] 분야별 TOP 5 뉴스 사이트 리스트
# --------------------------------------------------------------------------------
SITE_GROUPS = {
    "MAJOR": [ # 종합
        {"name": "연합뉴스", "url": "yna.co.kr"},
        {"name": "조선일보", "url": "chosun.com"},
        {"name": "중앙일보", "url": "joongang.co.kr"},
        {"name": "동아일보", "url": "donga.com"},
        {"name": "한겨레", "url": "hani.co.kr"}
    ],
    "ECO": [ # 경제
        {"name": "한국경제", "url": "hankyung.com"},
        {"name": "매일경제", "url": "mk.co.kr"},
        {"name": "서울경제", "url": "sedaily.com"},
        {"name": "머니투데이", "url": "mt.co.kr"},
        {"name": "이데일리", "url": "edaily.co.kr"}
    ],
    "BIO": [ # 바이오 (속보성 강한 매체)
        {"name": "바이오스펙테이터", "url": "biospectator.com"},
        {"name": "히트뉴스", "url": "hitnews.co.kr"},
        {"name": "약업신문", "url": "yakup.com"},
        {"name": "메디파나뉴스", "url": "medipana.com"},
        {"name": "의학신문", "url": "bosa.co.kr"}
    ],
    "SEMI": [ # 반도체
        {"name": "디일렉", "url": "thelec.kr"},
        {"name": "지디넷코리아", "url": "zdnet.co.kr"},
        {"name": "전자신문", "url": "etnews.com"},
        {"name": "디지털데일리", "url": "ddaily.co.kr"},
        {"name": "블로터", "url": "bloter.net"}
    ],
    "AUTO": [ # 자동차
        {"name": "오토타임즈", "url": "autotimes.hankyung.com"},
        {"name": "오토헤럴드", "url": "autoherald.co.kr"},
        {"name": "데일리카", "url": "dailycar.co.kr"},
        {"name": "모터그래프", "url": "motorgraph.com"},
        {"name": "탑라이더", "url": "top-rider.com"}
    ],
    "AI": [ # AI
        {"name": "AI타임스", "url": "aitimes.com"},
        {"name": "인공지능신문", "url": "aitimes.kr"},
        {"name": "헬로DD", "url": "hellodd.com"},
        {"name": "테크M", "url": "techm.kr"},
        {"name": "MIT Tech Review", "url": "technologyreview.kr"}
    ]
}

# --------------------------------------------------------------------------------
# 1. 페이지 설정 및 CSS
# --------------------------------------------------------------------------------
st.set_page_config(
    page_title="Insight Hub",
    page_icon="📰",
    layout="wide",
    initial_sidebar_state="expanded"
)

THEME_COLORS = {
    "HEADLINE": "#6c5ce7", 
    "ECO": "#0984e3",
    "BIO": "#00b894", 
    "SEMI": "#2d3436", 
    "AUTO": "#d63031", 
    "AI": "#6c5ce7",   
    "SPT": "#e17055", 
    "ENT": "#fd79a8"
}

st.markdown("""
    <style>
    [data-testid="stAppViewContainer"] { background-color: #f4f6f9; color: #2d3436; font-family: 'Pretendard', sans-serif; }
    [data-testid="stSidebar"] { background-color: #ffffff; border-right: 1px solid #e0e0e0; }
    a.news-link { text-decoration: none; color: inherit; display: block; height: 100%; }
    
    .news-card {
        background-color: #ffffff; border-radius: 8px;
        box-shadow: 0 2px 5px rgba(0,0,0,0.03); margin-bottom: 16px;
        transition: transform 0.2s, box-shadow 0.2s; height: 160px;
        display: flex; flex-direction: column; justify-content: space-between;
        padding: 20px; border: 1px solid #edf2f7; position: relative; overflow: hidden;
    }
    .news-card:hover { transform: translateY(-3px); box-shadow: 0 8px 15px rgba(0,0,0,0.08); border-color: #b2bec3; }
    .news-card::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 6px; background-color: var(--card-color, #333); }
    
    .card-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
    .source-badge { font-size: 11px; font-weight: 700; color: #636e72; background-color: #dfe6e9; padding: 3px 8px; border-radius: 4px; }
    .news-title { font-size: 17px; font-weight: 700; color: #2d3436; line-height: 1.45; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
    .news-date { font-size: 12px; color: #b2bec3; text-align: right; margin-top: auto; }
    
    div[data-testid="stPopoverBody"] { padding: 15px; }
    </style>
""", unsafe_allow_html=True)

# --------------------------------------------------------------------------------
# 2. 데이터 처리
# --------------------------------------------------------------------------------
@st.cache_data(ttl=300)
def get_real_news(query, count=6, is_headline=False):
    if is_headline:
        rss_url = "https://news.google.com/rss?hl=ko&gl=KR&ceid=KR:ko"
    else:
        encoded_query = urllib.parse.quote(query)
        rss_url = f"https://news.google.com/rss/search?q={encoded_query}&hl=ko&gl=KR&ceid=KR:ko"
    
    feed = feedparser.parse(rss_url)
    news_data = []
    
    for entry in feed.entries:
        if len(news_data) >= count:
            break
        
        if len(entry.title) < 10:
            continue
            
        try:
            if hasattr(entry, 'published_parsed') and entry.published_parsed:
                dt = entry.published_parsed
                date_str = f"{dt.tm_mon}/{dt.tm_mday} {dt.tm_hour}:{dt.tm_min:02}"
            else:
                date_str = ""
        except:
            date_str = ""

        news_item = {
            "title": entry.title,
            "link": entry.link,
            "source": entry.source.title if 'source' in entry else "News",
            "date": date_str
        }
        news_data.append(news_item)
        
    return news_data

@st.cache_data(ttl=60) 
def get_market_data():
    tickers = {
        "USD/KRW": "KRW=X", "JPY/KRW": "JPYKRW=X", "GBP/KRW": "GBPKRW=X",
        "Bitcoin": "BTC-KRW", "Ethereum": "ETH-KRW",
        "KOSPI": "^KS11", "KOSDAQ": "^KQ11", "S&P 500": "^GSPC", "Dow Jones": "^DJI"
    }
    data = {}
    for name, ticker_symbol in tickers.items():
        try:
            ticker = yf.Ticker(ticker_symbol)
            hist = ticker.history(period="5d")
            if len(hist) > 1:
                current_price = hist['Close'].iloc[-1]
                prev_price = hist['Close'].iloc[-2]
                change = ((current_price - prev_price) / prev_price) * 100
                data[name] = {"price": current_price, "change": change, "status": "ok"}
            else:
                data[name] = {"price": 0, "change": 0, "status": "no_data"}
        except:
            data[name] = {"price": 0, "change": 0, "status": "error"}
    return data

# --------------------------------------------------------------------------------
# 3. UI 컴포넌트
# --------------------------------------------------------------------------------
def display_news_grid(news_list, theme_key):
    if not news_list:
        st.info("조건에 맞는 최신 기사가 없습니다.")
        return

    color_code = THEME_COLORS.get(theme_key, "#333")
    cols = st.columns(3)
    for idx, news in enumerate(news_list):
        with cols[idx % 3]:
            html_content = f"""
            <a href="{news['link']}" target="_blank" class="news-link">
                <div class="news-card" style="--card-color: {color_code};">
                    <div class="card-top">
                        <span class="source-badge">{news['source']}</span>
                    </div>
                    <div class="news-title">{news['title']}</div>
                    <div class="news-date">{news['date']}</div>
                </div>
            </a>
            """
            st.markdown(html_content, unsafe_allow_html=True)

def market_indicator_button():
    with st.popover("💹", help="실시간 시장지표"):
        st.markdown("##### 🌍 Market Watch")
        with st.spinner('Loading...'):
            data = get_market_data()
        
        def show_row(label, key, is_currency=False):
            info = data.get(key, {"price": 0, "change": 0, "status": "error"})
            if info["status"] != "ok":
                st.write(f"**{label}**: -")
                return
            price = info['price']
            val_str = f"{price:,.0f}원" if (is_currency and price > 1000) else (f"{price:.2f}원" if is_currency else f"{price:,.2f}")
            color = "red" if info['change'] >= 0 else "blue"
            arrow = "▲" if info['change'] >= 0 else "▼"
            st.markdown(
                f"""<div style="display:flex; justify-content:space-between; margin-bottom:5px;">
                    <span style="font-weight:500;">{label}</span>
                    <span>{val_str} <span style='color:{color}; font-size:0.9em;'>({arrow} {info['change']:.2f}%)</span></span>
                </div>""", unsafe_allow_html=True
            )

        st.caption("💱 주요 환율")
        show_row("🇺🇸 달러", "USD/KRW", True)
        show_row("🇯🇵 엔화(100엔)", "JPY/KRW", True)
        st.markdown("---")
        st.caption("🪙 코인")
        show_row("비트코인", "Bitcoin", True)
        st.markdown("---")
        st.caption("📈 증시")
        show_row("🇰🇷 코스피", "KOSPI")
        show_row("🇰🇷 코스닥", "KOSDAQ")
        show_row("🇺🇸 S&P500", "S&P 500")

def display_specialist_news(group_key, theme_key):
    st.caption("주요 언론사별 최신 뉴스 모아보기")
    sites = SITE_GROUPS.get(group_key, [])
    for site_info in sites:
        st.markdown(f"**🔗 {site_info['name']}**")
        
        if group_key == "BIO":
            query = f"site:{site_info['url']} (바이오 OR 제약 OR 신약 OR 임상 OR FDA)"
        elif group_key == "ECO":
            query = f"site:{site_info['url']} (경제 OR 증시 OR 기업 OR 금융)"
        elif group_key == "SEMI":
            query = f"site:{site_info['url']} (반도체 OR 칩 OR 삼성 OR 하이닉스)"
        elif group_key == "AUTO":
            query = f"site:{site_info['url']} (자동차 OR 전기차 OR 신차)"
        elif group_key == "AI":
            query = f"site:{site_info['url']} (AI OR 인공지능 OR 로봇)"
        elif group_key == "MAJOR":
            query = f"site:{site_info['url']} (뉴스 OR 속보 OR 정치 OR 사회)"
        else:
            query = f"site:{site_info['url']}"

        news = get_real_news(query, 3)
        display_news_grid(news, theme_key)
        st.divider()

# --------------------------------------------------------------------------------
# 4. 메인 실행 함수
# --------------------------------------------------------------------------------
def main():
    # [방문자 수 로직 실행]
    today_visitors = get_daily_visitors()

    with st.sidebar:
        st.title("Insight Hub")
        st.markdown("---")
        menu = st.radio("카테고리", [
            "📰 종합 헤드라인", 
            "📈 국내 경제", 
            "🌏 세계 경제", 
            "💾 반도체", 
            "🚘 자동차", 
            "🧠 인공지능(AI)", 
            "🧬 바이오/제약", 
            "⚽ 스포츠/문화" 
        ], index=3) 
        st.markdown("---")
        
        # [NEW] 방문자 수 표시 (사이드바 하단)
        st.container().markdown(
            f"""
            <div style="background-color:#f1f3f5; padding:10px; border-radius:8px; text-align:center; border:1px solid #e9ecef;">
                <span style="font-size:12px; color:#495057;">📅 오늘 접속자</span><br>
                <span style="font-size:20px; font-weight:bold; color:#212529;">{today_visitors}명</span>
            </div>
            """, 
            unsafe_allow_html=True
        )
        st.markdown("---")
        st.info("💡 카드를 클릭하면 원문으로 이동합니다.")

    col_header, col_btn = st.columns([0.9, 0.1]) 
    with col_header:
        st.header(f"{menu}")
    with col_btn:
        st.write("") 
        market_indicator_button()

    # 1. 종합 헤드라인
    if "종합 헤드라인" in menu:
        tab1, tab2 = st.tabs(["⭐️ 5대 일간지", "주요뉴스"])
        with tab1:
            display_specialist_news("MAJOR", "HEADLINE")
        with tab2:
            display_news_grid(get_real_news("", 15, is_headline=True), "HEADLINE")

    # 2. 국내 경제
    elif "국내 경제" in menu:
        tab1, tab2, tab3 = st.tabs(["⭐️ 5대 경제지", "부동산/금융", "산업/기업"])
        with tab1:
            display_specialist_news("ECO", "ECO")
        with tab2:
            display_news_grid(get_real_news("부동산 OR 금리 OR 금융", 6), "ECO")
        with tab3:
            display_news_grid(get_real_news("삼성전자 OR 반도체 OR 현대차", 6), "ECO")
            
    # 3. 세계 경제
    elif "세계 경제" in menu:
        tab1, tab2 = st.tabs(["🇺🇸 미국 증시/빅테크", "🛢 국제 유가/거시경제"])
        with tab1:
            display_news_grid(get_real_news("미국 증시 OR 나스닥 OR 엔비디아 OR 테슬라 OR 애플 -한국 -국내 -삼성", 9), "ECO")
        with tab2:
            display_news_grid(get_real_news("연준 금리 OR 국제유가 OR 달러 환율 OR ECB OR 중국 경제 -한국 -국내", 9), "ECO")

    # 4. 반도체
    elif "반도체" in menu:
        tab1, tab2, tab3, tab4 = st.tabs(["⭐️ 전문지", "메모리(D램/낸드)", "시스템/파운드리", "소부장"])
        with tab1:
            display_specialist_news("SEMI", "SEMI")
        with tab2:
            display_news_grid(get_real_news("D램 OR 낸드플래시 OR HBM OR SK하이닉스", 6), "SEMI")
        with tab3:
            display_news_grid(get_real_news("파운드리 OR TSMC OR 시스템반도체 OR 팹리스", 6), "SEMI")
        with tab4:
            display_news_grid(get_real_news("반도체 장비 OR 소재 OR 부품", 6), "SEMI")

    # 5. 자동차
    elif "자동차" in menu:
        tab1, tab2, tab3, tab4 = st.tabs(["⭐️ 전문지", "전기차/배터리", "현대기아/국산", "수입차/해외"])
        with tab1:
            display_specialist_news("AUTO", "AUTO")
        with tab2:
            display_news_grid(get_real_news("전기차 OR 배터리 OR 2차전지 OR 테슬라", 6), "AUTO")
        with tab3:
            display_news_grid(get_real_news("현대차 OR 기아 OR 제네시스 OR 신차", 6), "AUTO")
        with tab4:
            display_news_grid(get_real_news("수입차 OR BMW OR 벤츠 OR 토요타", 6), "AUTO")

    # 6. 인공지능
    elif "인공지능(AI)" in menu:
        tab1, tab2, tab3, tab4 = st.tabs(["⭐️ 전문지", "생성형 AI/LLM", "AI 하드웨어", "로봇/자율주행"])
        with tab1:
            display_specialist_news("AI", "AI")
        with tab2:
            display_news_grid(get_real_news("ChatGPT OR 생성형 AI OR LLM OR 오픈AI", 6), "AI")
        with tab3:
            display_news_grid(get_real_news("AI 반도체 OR NPU OR 엔비디아 OR GPU", 6), "AI")
        with tab4:
            display_news_grid(get_real_news("휴머노이드 OR 로봇 OR 자율주행", 6), "AI")

    # 7. 바이오/제약
    elif "바이오/제약" in menu:
        tab1, tab2, tab3, tab4, tab5 = st.tabs(["⭐️ 전문지", "바이오시밀러", "신약/항암", "건기식", "화장품"])
        with tab1:
            display_specialist_news("BIO", "BIO")
        with tab2:
            display_news_grid(get_real_news("바이오시밀러 OR 셀트리온", 6), "BIO")
        with tab3:
            display_news_grid(get_real_news("신약개발 OR 항암제", 6), "BIO")
        with tab4:
            display_news_grid(get_real_news("건강기능식품 OR 비타민", 6), "BIO")
        with tab5:
            display_news_grid(get_real_news("K뷰티 OR 화장품 수출", 6), "BIO")

    # 8. 스포츠/문화
    elif "스포츠/문화" in menu:
        st.subheader("⚽ 스포츠 News")
        display_news_grid(get_real_news("손흥민 OR 프로야구 OR 김민재 OR 류현진", 3), "SPT")
        
        st.divider()
        
        st.subheader("🎬 연예/문화 News")
        display_news_grid(get_real_news("K-POP OR 드라마 OR 아이돌 OR 영화", 3), "ENT")

if __name__ == "__main__":
    main()