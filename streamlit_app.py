import streamlit as st
from openai import OpenAI
import yfinance as yf
from datetime import datetime, timedelta

# 1. 페이지 설정 및 제목
st.set_page_config(page_title="코스피 AI 수석 애널리스트", page_icon="📈", layout="wide")
st.title("📈 KOSPI 전문 AI 수석 애널리스트 시스템")
st.write(
    "본 챗봇은 선택된 코스피 종목의 내재가치, 멀티 타임프레임(분봉/일봉/주봉) 차트, 거래량, "
    "그리고 글로벌 거시경제(금리, 유가, 환율)를 종합 분석하여 매수/매도 타이밍을 제안합니다."
)

# 2. 사이드바 - API 키 및 종목/타임프레임 설정
with st.sidebar:
    st.header("⚙️ 시스템 설정")
    openai_api_key = st.text_input("OpenAI API Key", type="password")
    
    st.markdown("---")
    st.header("🔍 분석 대상 설정")
    
    # 주요 코스피 종목 매핑 (yfinance용 .KS 접미사 필요)
    stock_dict = {
        "삼성전자": "005930.KS",
        "SK하이닉스": "000660.KS",
        "LGenergy": "373220.KS",
        "현대차": "005380.KS",
        "삼성바이오로직스": "207940.KS",
        "기아": "000270.KS",
        "셀트리온": "068270.KS",
        "POSCO홀딩스": "005490.KS",
        "네이버": "035420.KS"
    }
    
    selected_stock_name = st.selectbox("분석할 코스피 종목 선택", list(stock_dict.keys()))
    ticker = stock_dict[selected_stock_name]
    
    # 유저가 보고 싶은 매수/매도 사인 기준 타임프레임 선택
    target_timeframe = st.selectbox(
        "주요 매수/매도 사인 결정 기준", 
        ["1분봉 기준", "5분봉 기준", "시간봉 기준", "일봉 기준"]
    )

# 3. 주가 데이터 및 거시경제 지표 수집 함수
def get_market_data(ticker):
    try:
        # A. 종목 기본 정보 및 최근 일봉/주봉 데이터
        stock = yf.Ticker(ticker)
        info = stock.info
        name = info.get('shortName', selected_stock_name)
        
        # 장기 추세 분석용 (최근 60일 일봉)
        df_daily = stock.history(period="60d", interval="1d")
        # 단기 타점 분석용 (최근 5일간의 1분봉/5분봉/1시간봉)
        df_1m = stock.history(period="1d", interval="1m") if target_timeframe == "1분봉 기준" else None
        df_5m = stock.history(period="5d", interval="5m")
        df_1h = stock.history(period="30d", interval="1h")
        df_weekly = stock.history(period="6mo", interval="1wk")
        
        # B. 글로벌 거시경제 지표 데이터 수집 (원자재, 환율 등)
        wti = yf.Ticker("CL=F").history(period="5d")['Close'].iloc[-1] # 국제유가(WTI)
        usd_krw = yf.Ticker("KRW=X").history(period="5d")['Close'].iloc[-1] # 원/달러 환율
        us_10y = yf.Ticker("^TNX").history(period="5d")['Close'].iloc[-1] # 미국 10년물 국채금리
        
        # 텍스트 데이터 포맷팅
        daily_summary = df_daily.tail(5)[['Close', 'Volume']].to_string()
        weekly_summary = df_weekly.tail(5)[['Close', 'Volume']].to_string()
        short_term_summary = df_1m.tail(10)[['Close', 'Volume']].to_string() if df_1m is not None else df_5m.tail(10)[['Close', 'Volume']].to_string()
        
        data_context = f"""
[분석 대상 종목 정보]
- 종목명: {name} ({ticker})
- 현재가: {info.get('currentPrice', 'N/A')}원
- 시가총액: {info.get('marketCap', 'N/A')}원
- PBR: {info.get('priceToBook', 'N/A')}, PER: {info.get('trailingPE', 'N/A')}

[멀티 타임프레임 차트 데이터 (최근 데이터 일부)]
1. 단기({target_timeframe} 데이터 데이터):
{short_term_summary}
2. 중기(1시간봉 데이터):
{df_1h.tail(5)[['Close', 'Volume']].to_string()}
3. 장기(일봉 데이터):
{daily_summary}
4. 초장기(주봉 데이터):
{weekly_summary}

[글로벌 거시경제 지표]
- 국제 유가 (WTI): ${wti:.2f}
- 원/달러 환율: {usd_krw:.2f}원
- 미국 10년물 국채 금리: {us_10y:.2f}%
"""
        return data_context
    except Exception as e:
        return f"데이터를 가져오는 중 오류가 발생했습니다: {str(e)}"

# 4. 메인 챗봇 로직
if not openai_api_key:
    st.info("시작하려면 사이드바에 OpenAI API Key를 입력해주세요.", icon="🗝️")
else:
    client = OpenAI(api_key=openai_api_key)

    if "messages" not in st.session_state:
        st.session_state.messages = []

    # 이전 대화 출력
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    # 사용자 입력창
    if prompt := st.chat_input("선택한 종목에 대해 분석을 요청하거나 질문을 입력하세요. (예: 현재 매수 타이밍이야?)"):
        
        # 유저 메시지 저장 및 표시
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        # 실시간 주가 및 거시경제 지표 콘텍스트 가져오기
        with st.spinner("실시간 차트, 수급 데이터 및 거시경제 지표를 분석하는 중..."):
            market_context = get_market_data(ticker)

        # 고도의 투자 분석가 페르소나 및 실시간 데이터를 System Prompt로 주입
        system_instruction = f"""
너는 대한민국 코스피(KOSPI) 시장 전문 AI 수석 애널리스트이자 퀀트 투자 전문가야.
유저가 제공한 데이터와 질문을 바탕으로 기업의 가치, 기술적 차트 추세, 글로벌 거시경제를 종합하여 매우 객관적이고 날카로운 투자 전략을 제공해야 해.

현재 수집된 실시간 시장 데이터는 다음과 같아:
{market_context}

유저가 지정한 집중 분석 타임프레임은 [{target_timeframe}]이야.

[답변 작성 가이드 - 필수 포함 원칙]:
1. 기업의 내재가치(PER, PBR 등)와 현재 코스피 시장의 거시적 위치를 기반으로 '장기적 대추세'를 가장 먼저 진단할 것.
2. 기술적 분석을 시행할 것: 유저가 지정한 타임프레임({target_timeframe}, 5분봉, 시간봉, 일봉, 주봉 등)의 캔들 패턴과 거래량 변화를 종합하여 현재 시점이 '강력 매수 / 분할 매수 / 관망 / 분할 매도 / 강력 매도' 중 어디에 해당하는지 명확한 결정 사인과 근거를 제시할 것.
3. 글로벌 매크로 변수 연결: 제공된 국제 유가, 원/달러 환율, 미국 국채 금리 데이터가 현재 선택된 종목({selected_stock_name})의 향후 주가 흐름에 구체적으로 어떤 영향을 주는지 인과관계를 설명할 것.
4. 절대 모호하게 대답하지 말고, 리스크 요인과 함께 프로페셔널한 결론을 도출할 것. 말투는 신뢰감 있고 이성적인 애널리스트 톤앤매너를 유지해줘.
"""

        # API 요청 메시지 조립
        messages = [{"role": "system", "content": system_instruction}] + [
            {"role": m["role"], "content": m["content"]}
            for m in st.session_state.messages
        ]

        # OpenAI API 호출 (성능과 경제성을 고려해 gpt-4o-mini 사용, 필요시 gpt-4o로 변경 가능)
        stream = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            stream=True,
        )

        # 답변 출력 및 저장
        with st.chat_message("assistant"):
            response = st.write_stream(stream)
        st.session_state.messages.append({"role": "assistant", "content": response})
