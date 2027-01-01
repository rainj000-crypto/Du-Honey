import datetime
import email.utils
import hmac
import json
from pathlib import Path
import time
import urllib.parse
import xml.etree.ElementTree as ET

import FinanceDataReader as fdr
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import requests
import streamlit as st

st.set_page_config(page_title="국장/미장/코인", page_icon="📊", layout="wide")

# 상단 대형 통합 검색창 강조 스타일 (사이드바 제외, 상단 여백은 기본값 유지해 잘림 방지)
st.markdown(
    """
    <style>
    [data-testid="stMain"] [data-testid="stForm"],
    section.main [data-testid="stForm"] {
        border: 2px solid #2563EB !important;
        border-radius: 14px !important;
        padding: 14px 18px 16px 18px !important;
        background: rgba(37, 99, 235, 0.04) !important;
        box-shadow: 0 4px 14px rgba(37, 99, 235, 0.08) !important;
    }
    [data-testid="stMain"] [data-testid="stForm"] [data-baseweb="input"],
    section.main [data-testid="stForm"] [data-baseweb="input"] {
        min-height: 48px !important;
        border-radius: 10px !important;
    }
    [data-testid="stMain"] [data-testid="stForm"] input[type="text"],
    section.main [data-testid="stForm"] input[type="text"] {
        font-size: 1.08rem !important;
        min-height: 46px !important;
        padding-left: 12px !important;
    }
    [data-testid="stMain"] [data-testid="stForm"] [data-testid="stFormSubmitButton"] button,
    section.main [data-testid="stForm"] [data-testid="stFormSubmitButton"] button {
        min-height: 48px !important;
        font-size: 1.05rem !important;
        font-weight: 700 !important;
        border-radius: 10px !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

BASE_DIR = Path(__file__).resolve().parent
WATCHLIST_FILE = BASE_DIR / "watchlist.json"
HOLDINGS_FILE = BASE_DIR / "holdings.json"
DEFAULT_WATCHLIST = ["SOXL", "GLW", "SOLT", "KRW-BTC", "KRW-SOL"]

# 포트폴리오와 별개로 항상 고정 노출되는 관심 종목
PINNED_STOCKS = [
    {
        "symbol": "6324.T",
        "label": "하모닉 드라이브 시스템즈 (6324.T)",
        "short": "하모닉 드라이브 (6324.T)",
        "badge": "🇯🇵 일본주식 · 고정",
    }
]
PINNED_SYMBOLS = {p["symbol"] for p in PINNED_STOCKS}

LEVERAGED_TICKERS = {
    "SOXL", "SOXS", "TQQQ", "SQQQ", "SOLT", "NVDL", "TSLL", "CONL", "UPRO", "QLD", "USD", "FNGU", "TMF",
}

PAGES = [
    "🩺 차트 정밀 진단",
    "🚦 포트폴리오 신호판",
    "📰 뉴스 · 신기술 레이더",
    "🏛️ SEC 공시",
]

MODES = ["⚡ 스윙 모드 (추세·돌파)", "🐢 장투 모드 (눌림목·분할 매집)"]

MA_COLORS = {
    5: "#FF9800",
    10: "#AB47BC",
    20: "#26A69A",
    60: "#EC407A",
    120: "#78909C",
    200: "#3949AB",
    240: "#5D4037",
}

TIMEFRAME_CONFIG = {
    "일봉": {"default_days": 200, "days_per_bar": 1.6, "pad_days": 50},
    "주봉": {"default_days": 730, "days_per_bar": 7.0, "pad_days": 60},
    "월봉": {"default_days": 1825, "days_per_bar": 31.0, "pad_days": 90},
}

SEC_FORM_DESC = {
    "4": "내부자(임원·대주주) 주식 매매 내역",
    "4/A": "내부자 주식 매매 정정 공시",
    "144": "내부자 보유 주식 매도 예정 신고",
    "144/A": "내부자 매도 예정 정정 신고",
    "8-K": "주요 경영사항 수시공시 (계약·실적·인수 등)",
    "8-K/A": "주요 경영사항 수시공시 정정",
    "10-Q": "분기 실적 보고서",
    "10-K": "연간 사업·실적 보고서",
    "SC 13G": "5% 이상 지분 보유 신고 (패시브)",
    "SC 13D": "5% 이상 지분 보유 신고 (경영참여)",
}

NEWS_PRESETS = {
    "하모닉 드라이브 (6324.T) · 로봇감속기": {
        "ko": "하모닉 드라이브 시스템즈 OR 하모닉드라이브 OR 휴머노이드 감속기",
        "en": "Harmonic Drive Systems 6324 OR humanoid robot reducer",
        "hn": "Harmonic Drive OR humanoid robot actuator",
    },
    "코닝 (GLW) · 광통신": {
        "ko": "코닝 OR GLW OR 광통신 OR 광섬유",
        "en": "Corning GLW OR optical fiber AI data center",
        "hn": "Corning OR optical interconnect OR photonics",
    },
    "반도체 · AI 인프라 (SOXL)": {
        "ko": "반도체 호재 OR 필라델피아 반도체 OR 엔비디아 OR HBM",
        "en": "semiconductor AI chips OR NVIDIA OR TSMC OR HBM",
        "hn": "semiconductor OR NVIDIA OR TSMC OR HBM",
    },
    "비트코인 · 솔라나 · 코인": {
        "ko": "비트코인 OR 솔라나 OR 리플 OR 암호화폐 시황",
        "en": "Bitcoin OR Solana OR crypto market ETF",
        "hn": "Bitcoin OR Solana OR cryptocurrency",
    },
}

JP_KR_ALIASES = [
    ("6324.T", "하모닉 드라이브 시스템즈", ["하모닉", "하모니", "하모닉드라이브", "하모니드라이브", "하모닉드라이브시스템즈", "하모니드라이브시스템즈", "harmonic", "6324", "감속기", "로봇감속기"]),
    ("6268.T", "나브테스코", ["나브테스코", "nabtesco", "6268", "로봇감속기"]),
    ("6506.T", "야스카와전기", ["야스카와", "야스카와전기", "yaskawa", "6506", "로봇"]),
    ("6954.T", "화낙 (FANUC)", ["화낙", "파낙", "fanuc", "6954", "산업용로봇"]),
    ("6861.T", "키엔스", ["키엔스", "keyence", "6861"]),
    ("8035.T", "도쿄일렉트론", ["도쿄일렉트론", "tel", "tokyo electron", "8035"]),
    ("6857.T", "어드반테스트", ["어드반테스트", "advantest", "6857"]),
    ("7203.T", "도요타자동차", ["도요타", "토요타", "toyota", "7203"]),
    ("6758.T", "소니그룹", ["소니", "sony", "6758"]),
    ("9984.T", "소프트뱅크그룹", ["소프트뱅크", "softbank", "9984"]),
    ("7974.T", "닌텐도", ["닌텐도", "nintendo", "7974"]),
    ("7011.T", "미쓰비시중공업", ["미쓰비시중공업", "미쓰비시", "7011"]),
    ("^N225", "닛케이 225 지수", ["닛케이", "니케이", "nikkei", "일본지수"]),
]

KRX_FALLBACK_ALIASES = [
    ("005930", "삼성전자"),
    ("000660", "SK하이닉스"),
    ("373220", "LG에너지솔루션"),
    ("207940", "삼성바이오로직스"),
    ("005380", "현대차"),
    ("000270", "기아"),
    ("068270", "셀트리온"),
    ("035420", "NAVER"),
    ("035720", "카카오"),
    ("012450", "한화에어로스페이스"),
    ("034020", "두산에너빌리티"),
    ("196170", "알테오젠"),
    ("247540", "에코프로비엠"),
    ("086520", "에코프로"),
    ("005490", "POSCO홀딩스"),
    ("105560", "KB금융"),
    ("055550", "신한지주"),
    ("329180", "HD현대중공업"),
    ("006400", "삼성SDI"),
    ("259960", "크래프톤"),
    ("064350", "현대로템"),
    ("042700", "한미반도체"),
    ("003670", "포스코퓨처엠"),
    ("028260", "삼성물산"),
    ("051910", "LG화학"),
]

US_KR_ALIASES = [
    ("NVDA", "엔비디아", ["엔비디아", "nvidia", "지포스", "ai반도체"]),
    ("GLW", "코닝", ["코닝", "corning", "광통신", "광섬유", "유리"]),
    ("TSM", "TSMC (대만반도체)", ["tsmc", "대만반도체", "티에스엠씨", "파운드리"]),
    ("AVGO", "브로드컴", ["브로드컴", "broadcom", "주문형반도체"]),
    ("AMD", "AMD (에이엠디)", ["amd", "에이엠디", "암드"]),
    ("INTC", "인텔", ["인텔", "intel"]),
    ("QCOM", "퀄컴", ["퀄컴", "qualcomm"]),
    ("MU", "마이크론", ["마이크론", "micron", "hbm"]),
    ("ASML", "ASML", ["asml", "에이에스엠엘", "노광장비"]),
    ("ARM", "ARM (암홀딩스)", ["arm", "암홀딩스"]),
    ("SMCI", "슈퍼마이크로컴퓨터", ["슈퍼마이크로", "슈마컴", "smci"]),
    ("PLTR", "팔란티어", ["팔란티어", "palantir"]),
    ("ORCL", "오라클", ["오라클", "oracle"]),
    ("MRVL", "마벨테크놀로지", ["마벨", "marvell"]),
    ("ANET", "아리스타네트웍스", ["아리스타", "arista"]),
    ("VRT", "버티브홀딩스", ["버티브", "vertiv", "데이터센터냉각"]),
    ("AMAT", "어플라이드머티리얼즈", ["어플라이드", "어플라이드머티리얼즈", "amat"]),
    ("LRCX", "램리서치", ["램리서치", "lam research"]),
    ("IONQ", "아이온큐", ["아이온큐", "ionq", "양자컴퓨터"]),
    ("RGTI", "리게티컴퓨팅", ["리게티", "rigetti", "양자컴퓨터"]),
    ("QBTS", "디웨이브퀀텀", ["디웨이브", "dwave", "양자컴퓨터"]),
    ("AAPL", "애플", ["애플", "apple", "아이폰"]),
    ("MSFT", "마이크로소프트", ["마이크로소프트", "마소", "microsoft"]),
    ("GOOGL", "구글 (알파벳 A)", ["구글", "알파벳", "google", "alphabet"]),
    ("AMZN", "아마존", ["아마존", "amazon", "aws"]),
    ("META", "메타 (페이스북)", ["메타", "페이스북", "인스타그램", "meta"]),
    ("TSLA", "테슬라", ["테슬라", "tesla", "일론머스크", "전기차"]),
    ("NFLX", "넷플릭스", ["넷플릭스", "netflix"]),
    ("ADBE", "어도비", ["어도비", "adobe"]),
    ("CRM", "세일즈포스", ["세일즈포스", "salesforce"]),
    ("CRWD", "크라우드스트라이크", ["크라우드스트라이크", "crowdstrike", "보안"]),
    ("APP", "앱러빈", ["앱러빈", "applovin"]),
    ("RDDT", "레딧", ["레딧", "reddit"]),
    ("UBER", "우버", ["우버", "uber"]),
    ("SPOT", "스포티파이", ["스포티파이", "spotify"]),
    ("COIN", "코인베이스", ["코인베이스", "coinbase"]),
    ("MSTR", "스트래티지 (마이크로스트래티지)", ["마이크로스트래티지", "스트래티지", "mstr"]),
    ("HOOD", "로빈후드", ["로빈후드", "robinhood"]),
    ("SOFI", "소파이", ["소파이", "sofi"]),
    ("PYPL", "페이팔", ["페이팔", "paypal"]),
    ("V", "비자", ["비자", "visa"]),
    ("MA", "마스터카드", ["마스터카드", "mastercard"]),
    ("RKLB", "로켓랩", ["로켓랩", "rocket lab", "우주"]),
    ("ASTS", "AST 스페이스모바일", ["ast", "스페이스모바일", "위성"]),
    ("LMT", "록히드마틴", ["록히드마틴", "lockheed", "방산"]),
    ("BA", "보잉", ["보잉", "boeing"]),
    ("SMR", "뉴스케일파워", ["뉴스케일", "뉴스케일파워", "원전", "소형원전"]),
    ("OKLO", "오클로", ["오클로", "oklo", "원전"]),
    ("VST", "비스트라에너지", ["비스트라", "vistra", "전력"]),
    ("CEG", "컨스텔레이션에너지", ["컨스텔레이션", "constellation", "원전"]),
    ("JOBY", "조비에비에이션", ["조비", "joby", "도심항공", "uam"]),
    ("LLY", "일라이릴리", ["일라이릴리", "릴리", "lilly", "비만치료제"]),
    ("NVO", "노보노디스크", ["노보노디스크", "위고비", "novo"]),
    ("COST", "코스트코", ["코스트코", "costco"]),
    ("WMT", "월마트", ["월마트", "walmart"]),
    ("SBUX", "스타벅스", ["스타벅스", "starbucks"]),
    ("KO", "코카콜라", ["코카콜라", "coca cola"]),
    ("NKE", "나이키", ["나이키", "nike"]),
    ("BRK-B", "버크셔해서웨이 B", ["버크셔", "버크셔해서웨이", "워렌버핏"]),
    ("SOXL", "SOXL (반도체 3배 레버리지)", ["soxl", "속슬", "반도체3배", "반도체레버리지"]),
    ("SOXS", "SOXS (반도체 3배 인버스)", ["soxs", "속스", "반도체인버스"]),
    ("SOLT", "SOLT (솔라나 2배 ETF)", ["solt", "솔라나2배", "솔라나etf", "솔라나"]),
    ("TQQQ", "TQQQ (나스닥 3배 레버리지)", ["tqqq", "티큐", "나스닥3배"]),
    ("SQQQ", "SQQQ (나스닥 3배 인버스)", ["sqqq", "스큐", "나스닥인버스"]),
    ("QQQ", "QQQ (나스닥 100 ETF)", ["qqq", "큐큐큐", "나스닥100"]),
    ("SPY", "SPY (S&P 500 ETF)", ["spy", "스파이", "s&p500"]),
    ("VOO", "VOO (뱅가드 S&P 500)", ["voo", "부", "s&p500"]),
    ("SCHD", "SCHD (미국 배당다우존스)", ["schd", "슈드", "미국배당"]),
    ("JEPI", "JEPI (커버드콜 월배당)", ["jepi", "제피"]),
    ("JEPQ", "JEPQ (나스닥 커버드콜)", ["jepq", "제피큐"]),
    ("NVDL", "NVDL (엔비디아 2배)", ["nvdl", "엔비디아2배"]),
    ("TSLL", "TSLL (테슬라 2배)", ["tsll", "테슬라2배"]),
    ("CONL", "CONL (코인베이스 2배)", ["conl", "코인베이스2배"]),
    ("TLT", "TLT (미국 20년 장기채)", ["tlt", "미국국채", "장기채"]),
    ("TMF", "TMF (미국 장기채 3배)", ["tmf", "장기채3배"]),
    ("GLD", "GLD (금 ETF)", ["gld", "금etf", "골드"]),
    ("^SOX", "필라델피아 반도체 지수", ["필라델피아반도체", "반도체지수", "sox"]),
    ("^GSPC", "S&P 500 지수", ["s&p500지수", "에스앤피"]),
    ("^IXIC", "나스닥 종합 지수", ["나스닥지수", "나스닥"]),
    ("BTC-USD", "비트코인 (달러 시세)", ["비트코인달러", "btc-usd"]),
    ("SOL-USD", "솔라나 (달러 시세)", ["솔라나달러", "sol-usd"]),
]


# ── 웹 배포 시 비밀번호 잠금 & 방문자별 독립 세션 모드 ─────────
def get_configured_password() -> str:
    try:
        return str(st.secrets.get("APP_PASSWORD", "")).strip()
    except Exception:
        return ""


APP_PASSWORD = get_configured_password()
IS_SHARED_WEB = bool(APP_PASSWORD)


def require_password_if_set() -> None:
    if not APP_PASSWORD:
        return
    if st.session_state.get("auth_ok"):
        return

    _, center, _ = st.columns([1, 2, 1])
    with center:
        st.markdown("## 🔒 국장/미장/코인")
        st.caption("초대받은 분만 입장할 수 있습니다. 비밀번호를 입력해 주세요.")
        with st.form("pw_login_form"):
            pw_input = st.text_input("비밀번호", type="password", placeholder="비밀번호 입력")
            ok = st.form_submit_button("입장하기", type="primary", width="stretch")
        if ok:
            if hmac.compare_digest(pw_input, APP_PASSWORD):
                st.session_state["auth_ok"] = True
                st.rerun()
            else:
                st.error("비밀번호가 일치하지 않습니다.")
    st.stop()


require_password_if_set()


# ── 종목 타입 판별 & 가격 포맷 유틸 ────────────────────────────
def get_asset_info(symbol: str) -> dict:
    s = symbol.strip().upper()
    if s.startswith("KRW-"):
        return {"market": "crypto", "currency": "KRW", "is_upbit": True, "is_krx": False, "is_jp": False, "is_crypto": True}
    if "-USD" in s:
        return {"market": "crypto", "currency": "USD", "is_upbit": False, "is_krx": False, "is_jp": False, "is_crypto": True}
    if s.endswith(".T") or s == "^N225":
        return {"market": "jp", "currency": "JPY", "is_upbit": False, "is_krx": False, "is_jp": True, "is_crypto": False}
    if (s.isdigit() and len(s) == 6) or s.endswith((".KS", ".KQ")) or s in ("^KS11", "^KQ11"):
        return {"market": "krx", "currency": "KRW", "is_upbit": False, "is_krx": True, "is_jp": False, "is_crypto": False}
    return {"market": "us", "currency": "USD", "is_upbit": False, "is_krx": False, "is_jp": False, "is_crypto": False}


def fmt_price(val: float, currency: str = "USD") -> str:
    if pd.isna(val):
        return "-"
    abs_v = abs(float(val))
    if currency == "KRW":
        if abs_v >= 100:
            return f"{val:,.0f}원"
        if abs_v >= 1:
            return f"{val:,.2f}원"
        return f"{val:,.4f}원"
    if currency == "JPY":
        if abs_v >= 100:
            return f"¥{val:,.0f}"
        if abs_v >= 1:
            return f"¥{val:,.2f}"
        return f"¥{val:,.4f}"
    if abs_v >= 1:
        return f"${val:,.2f}"
    return f"${val:,.4f}"


def get_us_eastern_now(now_utc: datetime.datetime) -> datetime.datetime:
    """미국 동부시간(EST/EDT 서머타임 자동 반영)"""
    year = now_utc.year
    mar1 = datetime.datetime(year, 3, 1, tzinfo=datetime.timezone.utc)
    mar_first_sun = 1 + (6 - mar1.weekday()) % 7
    dst_start = datetime.datetime(year, 3, mar_first_sun + 7, 7, 0, tzinfo=datetime.timezone.utc)
    nov1 = datetime.datetime(year, 11, 1, tzinfo=datetime.timezone.utc)
    nov_first_sun = 1 + (6 - nov1.weekday()) % 7
    dst_end = datetime.datetime(year, 11, nov_first_sun, 6, 0, tzinfo=datetime.timezone.utc)
    offset_h = -4 if dst_start <= now_utc < dst_end else -5
    return now_utc.astimezone(datetime.timezone(datetime.timedelta(hours=offset_h)))


# ── 포트폴리오 & 평단가 저장 / 불러오기 ───────────────────────
def load_watchlist() -> list[str]:
    if WATCHLIST_FILE.exists():
        try:
            data = json.loads(WATCHLIST_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list) and data:
                return [str(x).strip().upper() for x in data if str(x).strip() and str(x).strip().upper() not in PINNED_SYMBOLS]
        except Exception:
            pass
    return DEFAULT_WATCHLIST.copy()


def save_watchlist(items: list[str]) -> None:
    if IS_SHARED_WEB:
        return
    try:
        WATCHLIST_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def load_holdings() -> dict:
    if IS_SHARED_WEB:
        return {"avg_prices": {}, "labels": {}}
    if HOLDINGS_FILE.exists():
        try:
            data = json.loads(HOLDINGS_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return {
                    "avg_prices": data.get("avg_prices", {}),
                    "labels": data.get("labels", {}),
                }
        except Exception:
            pass
    return {"avg_prices": {}, "labels": {}}


def save_holdings(holdings: dict) -> None:
    if IS_SHARED_WEB:
        return
    try:
        HOLDINGS_FILE.write_text(json.dumps(holdings, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def get_display_label(symbol: str) -> str:
    for p in PINNED_STOCKS:
        if p["symbol"] == symbol:
            return p["label"]
    saved = st.session_state.get("holdings", {}).get("labels", {}).get(symbol)
    if saved:
        return saved
    for sym, kr_name, _ in JP_KR_ALIASES:
        if sym == symbol:
            return f"{kr_name} ({sym})"
    for sym, kr_name, _ in US_KR_ALIASES:
        if sym == symbol:
            return f"{kr_name} ({sym})"
    for code, kr_name in KRX_FALLBACK_ALIASES:
        if code == symbol:
            return f"{kr_name} ({code})"
    return symbol


def set_display_label(symbol: str, label: str) -> None:
    if symbol and label and label != symbol:
        st.session_state["holdings"]["labels"][symbol] = label
        save_holdings(st.session_state["holdings"])


def get_avg_price(symbol: str) -> float:
    try:
        return float(st.session_state["holdings"]["avg_prices"].get(symbol, 0.0) or 0.0)
    except Exception:
        return 0.0


def set_avg_price(symbol: str, price: float) -> None:
    if price > 0:
        st.session_state["holdings"]["avg_prices"][symbol] = float(price)
    else:
        st.session_state["holdings"]["avg_prices"].pop(symbol, None)
    save_holdings(st.session_state["holdings"])


# ── 세션 상태 초기화 & 콜백 ───────────────────────────────────
if "watchlist" not in st.session_state:
    st.session_state["watchlist"] = load_watchlist()
if "holdings" not in st.session_state:
    st.session_state["holdings"] = load_holdings()
if "active_page" not in st.session_state:
    st.session_state["active_page"] = PAGES[0]
if "invest_mode" not in st.session_state:
    st.session_state["invest_mode"] = MODES[0]
if "diag_symbol" not in st.session_state:
    st.session_state["diag_symbol"] = st.session_state["watchlist"][0] if st.session_state["watchlist"] else "SOXL"
if "search_candidates" not in st.session_state:
    st.session_state["search_candidates"] = []


def open_diagnosis(ticker: str, label: str = ""):
    t = ticker.strip().upper()
    if t:
        st.session_state["diag_symbol"] = t
        if label:
            set_display_label(t, label)
        st.session_state["active_page"] = PAGES[0]


def add_specific_ticker(ticker: str, label: str = ""):
    t = ticker.strip().upper()
    if t and t not in PINNED_SYMBOLS:
        if label:
            set_display_label(t, label)
        if t not in st.session_state["watchlist"]:
            st.session_state["watchlist"].append(t)
            save_watchlist(st.session_state["watchlist"])


def remove_from_watchlist_cb(ticker: str):
    if ticker in st.session_state["watchlist"]:
        st.session_state["watchlist"].remove(ticker)
        save_watchlist(st.session_state["watchlist"])


# ── OHLCV 데이터 정화 (거래정지 0원 봉 · 이상치 방어) ─────────
def sanitize_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    out = df.copy()
    for col in ("Open", "High", "Low", "Close"):
        if col not in out.columns:
            return pd.DataFrame()
        out[col] = pd.to_numeric(out[col], errors="coerce")
    if "Volume" in out.columns:
        out["Volume"] = pd.to_numeric(out["Volume"], errors="coerce")

    out = out.dropna(subset=["Close"])
    out = out[out["Close"] > 0]
    if out.empty:
        return pd.DataFrame()

    out["Open"] = out["Open"].where(out["Open"] > 0, out["Close"])
    out["High"] = out["High"].where(out["High"] > 0, out["Close"])
    out["Low"] = out["Low"].where(out["Low"] > 0, out["Close"])
    out["High"] = out[["High", "Open", "Close"]].max(axis=1)
    out["Low"] = out[["Low", "Open", "Close"]].min(axis=1)

    out.index = pd.to_datetime(out.index).tz_localize(None)
    out = out[~out.index.duplicated(keep="last")]
    return out.sort_index()


# ── 업비트 / KRX / 일본 / 야후 데이터 조회 함수 ───────────────
@st.cache_data(ttl=86400)
def get_upbit_krw_markets() -> list[dict]:
    try:
        url = "https://api.upbit.com/v1/market/all?isDetails=false"
        resp = requests.get(url, headers={"Accept": "application/json"}, timeout=10)
        resp.raise_for_status()
        markets = []
        for m in resp.json():
            mkt = str(m.get("market", ""))
            if mkt.startswith("KRW-"):
                kr = str(m.get("korean_name", "")).strip()
                en = str(m.get("english_name", "")).strip()
                markets.append(
                    {
                        "symbol": mkt,
                        "code": mkt.replace("KRW-", ""),
                        "kr_name": kr,
                        "en_name": en,
                        "label": f"{kr} ({mkt})",
                    }
                )
        return markets
    except Exception:
        return []


@st.cache_data(ttl=600)
def load_upbit_candles(market: str, timeframe: str = "일봉", bars: int = 620) -> pd.DataFrame:
    endpoint_map = {"일봉": "days", "주봉": "weeks", "월봉": "months"}
    ep = endpoint_map.get(timeframe, "days")
    url = f"https://api.upbit.com/v1/candles/{ep}"

    all_rows = []
    to_param = None
    pages = max(1, (bars + 199) // 200)

    for _ in range(pages):
        params = {"market": market, "count": min(200, bars - len(all_rows))}
        if params["count"] <= 0:
            break
        if to_param:
            params["to"] = to_param
        resp = requests.get(url, params=params, headers={"Accept": "application/json"}, timeout=10)
        if resp.status_code == 429:
            time.sleep(0.35)
            resp = requests.get(url, params=params, headers={"Accept": "application/json"}, timeout=10)
        if resp.status_code != 200:
            break
        batch = resp.json()
        if not batch or not isinstance(batch, list):
            break
        all_rows.extend(batch)
        if len(batch) < params["count"]:
            break
        oldest_utc = batch[-1].get("candle_date_time_utc")
        if not oldest_utc:
            break
        try:
            dt = datetime.datetime.fromisoformat(oldest_utc) - datetime.timedelta(seconds=1)
            to_param = dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        except Exception:
            break
        time.sleep(0.12)

    if not all_rows:
        return pd.DataFrame()

    records = []
    for r in all_rows:
        kst_str = str(r.get("candle_date_time_kst", ""))[:10]
        if not kst_str:
            continue
        records.append(
            {
                "Date": pd.to_datetime(kst_str),
                "Open": float(r["opening_price"]),
                "High": float(r["high_price"]),
                "Low": float(r["low_price"]),
                "Close": float(r["trade_price"]),
                "Volume": float(r["candle_acc_trade_volume"]),
            }
        )
    if not records:
        return pd.DataFrame()

    df = pd.DataFrame(records).set_index("Date")
    df = df[~df.index.duplicated(keep="first")]
    return sanitize_ohlcv(df)


@st.cache_data(ttl=86400)
def get_krx_listing() -> pd.DataFrame:
    try:
        df = fdr.StockListing("KRX")
        code_col = "Code" if "Code" in df.columns else "Symbol"
        keep_cols = [c for c in [code_col, "Name", "Market"] if c in df.columns]
        df = df[keep_cols].rename(columns={code_col: "Code"}).dropna(subset=["Code", "Name"])
        df["Code"] = df["Code"].astype(str)
        df["Label"] = df["Name"] + " (" + df["Code"] + ")"
        return df.sort_values("Name").reset_index(drop=True)
    except Exception:
        return pd.DataFrame(columns=["Code", "Name", "Label"])


@st.cache_data(ttl=3600)
def search_yahoo_symbols(query: str) -> list[dict]:
    try:
        url = f"https://query2.finance.yahoo.com/v1/finance/search?q={urllib.parse.quote(query)}&quotesCount=8&newsCount=0"
        resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=6)
        resp.raise_for_status()
        out = []
        for q in resp.json().get("quotes", []):
            sym = str(q.get("symbol", "")).upper()
            qtype = str(q.get("quoteType", ""))
            if not sym or qtype not in {"EQUITY", "ETF", "CRYPTOCURRENCY", "INDEX"}:
                continue
            name = q.get("shortname") or q.get("longname") or sym
            out.append({"symbol": sym, "name": name, "type": qtype})
        return out
    except Exception:
        return []


def search_all_assets(raw_query: str) -> list[dict]:
    q = raw_query.strip()
    if not q:
        return []
    q_low = q.lower()
    q_up = q.upper()
    q_nospace = q_low.replace(" ", "")

    results = []
    seen = set()

    def add_item(symbol: str, label: str, badge: str, priority: int):
        if symbol in seen:
            return
        seen.add(symbol)
        results.append({"symbol": symbol, "label": label, "badge": badge, "priority": priority})

    for sym, kr_name, aliases in JP_KR_ALIASES:
        alias_norm = [a.lower().replace(" ", "") for a in aliases]
        kr_norm = kr_name.lower().replace(" ", "")
        code_only = sym.replace(".T", "")
        if q_up in (sym, code_only) or q_nospace == kr_norm or q_nospace in alias_norm:
            add_item(sym, f"{kr_name} ({sym})", "🇯🇵 일본주식", 101)
        elif q_nospace in kr_norm or any(q_nospace in a for a in alias_norm):
            add_item(sym, f"{kr_name} ({sym})", "🇯🇵 일본주식", 78)

    for m in get_upbit_krw_markets():
        kr_low = m["kr_name"].lower()
        en_low = m["en_name"].lower()
        code_up = m["code"].upper()
        sym_up = m["symbol"].upper()
        if q_up in (sym_up, code_up) or q_nospace == kr_low.replace(" ", "") or q_low == en_low:
            add_item(sym_up, m["label"], "🪙 업비트 코인", 100)
        elif q_nospace in kr_low.replace(" ", "") or q_low in en_low or q_up in sym_up:
            add_item(sym_up, m["label"], "🪙 업비트 코인", 75)

    for sym, kr_name, aliases in US_KR_ALIASES:
        alias_norm = [a.lower().replace(" ", "") for a in aliases]
        kr_norm = kr_name.lower().replace(" ", "")
        if q_up == sym or q_nospace == kr_norm or q_nospace in alias_norm:
            add_item(sym, f"{kr_name} ({sym})", "🇺🇸 미국주식/ETF", 98)
        elif q_nospace in kr_norm or any(q_nospace in a for a in alias_norm) or (len(q_up) >= 2 and q_up in sym):
            add_item(sym, f"{kr_name} ({sym})", "🇺🇸 미국주식/ETF", 72)

    krx_df = get_krx_listing()
    if not krx_df.empty:
        exact_krx = krx_df[(krx_df["Code"] == q_up) | (krx_df["Name"].str.lower() == q_low)]
        for _, row in exact_krx.head(5).iterrows():
            add_item(row["Code"], row["Label"], "🇰🇷 국내주식", 99)
        mask = krx_df["Name"].str.lower().str.contains(q_low, regex=False, na=False) | krx_df["Code"].str.contains(q_up, regex=False, na=False)
        for _, row in krx_df[mask].head(10).iterrows():
            add_item(row["Code"], row["Label"], "🇰🇷 국내주식", 70)
    else:
        for code, name in KRX_FALLBACK_ALIASES:
            name_low = name.lower()
            if q_up == code or q_nospace == name_low.replace(" ", ""):
                add_item(code, f"{name} ({code})", "🇰🇷 국내주식", 99)
            elif q_nospace in name_low.replace(" ", "") or q_up in code:
                add_item(code, f"{name} ({code})", "🇰🇷 국내주식", 70)

    if q_up.isdigit() and len(q_up) == 4 and f"{q_up}.T" not in seen:
        add_item(f"{q_up}.T", f"{q_up}.T (도쿄거래소)", "🇯🇵 일본주식", 85)

    is_ascii = all(ord(c) < 128 for c in q)
    if is_ascii and not q_up.startswith("KRW-") and not (q_up.isdigit() and len(q_up) == 6):
        for y in search_yahoo_symbols(q):
            sym = y["symbol"]
            if "-USD" in sym:
                badge = "🪙 달러 코인"
            elif sym.endswith(".T"):
                badge = "🇯🇵 일본주식"
            elif sym.endswith((".KS", ".KQ")):
                badge = "🇰🇷 국내주식"
            else:
                badge = "🇺🇸 미국주식/ETF"
            prio = 95 if sym == q_up else 60
            add_item(sym, f"{y['name']} ({sym})", badge, prio)

    if is_ascii and q_up not in seen and " " not in q_up:
        info = get_asset_info(q_up)
        if info["is_upbit"]:
            badge = "🪙 업비트 코인"
        elif info["is_jp"]:
            badge = "🇯🇵 일본주식"
        elif info["is_krx"]:
            badge = "🇰🇷 국내주식"
        else:
            badge = "🇺🇸 직접 티커"
        add_item(q_up, q_up, badge, 50)

    results.sort(key=lambda x: (-x["priority"], len(x["label"])))
    return results[:12]


def _load_from_yahoo_chart_api(
    symbol: str, fetch_start: datetime.date, end_date: datetime.date
) -> pd.DataFrame:
    """Yahoo v8 Chart API 직접 조회 (거래소 현지 시차 gmtoffset 보정 + query1/query2 이중화)"""
    p1 = int(datetime.datetime.combine(fetch_start, datetime.time.min, tzinfo=datetime.timezone.utc).timestamp())
    p2 = int(datetime.datetime.combine(end_date + datetime.timedelta(days=2), datetime.time.min, tzinfo=datetime.timezone.utc).timestamp())
    encoded = urllib.parse.quote(symbol)

    data = None
    for host in ("query1.finance.yahoo.com", "query2.finance.yahoo.com"):
        try:
            url = f"https://{host}/v8/finance/chart/{encoded}?period1={p1}&period2={p2}&interval=1d"
            resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            break
        except Exception:
            continue

    if not data:
        return pd.DataFrame()

    result = (data.get("chart", {}).get("result") or [None])[0]
    if not result or not result.get("timestamp"):
        return pd.DataFrame()

    gmtoffset = int((result.get("meta") or {}).get("gmtoffset") or 0)
    local_ts = [t + gmtoffset for t in result["timestamp"]]
    quote = (result.get("indicators", {}).get("quote") or [{}])[0]
    df = pd.DataFrame(
        {
            "Open": quote.get("open"),
            "High": quote.get("high"),
            "Low": quote.get("low"),
            "Close": quote.get("close"),
            "Volume": quote.get("volume"),
        },
        index=pd.to_datetime(local_ts, unit="s").normalize(),
    )
    df.index.name = "Date"
    df = sanitize_ohlcv(df)
    if df.empty:
        return df
    return df.loc[pd.Timestamp(fetch_start):pd.Timestamp(end_date)].copy()


@st.cache_data(ttl=600)
def load_stock_data(
    symbol: str, fetch_start: datetime.date, end_date: datetime.date
) -> pd.DataFrame:
    s = symbol.strip().upper()

    if s.startswith("KRW-"):
        days_needed = max(60, min(800, (end_date - fetch_start).days + 15))
        df = load_upbit_candles(s, timeframe="일봉", bars=days_needed)
        if df.empty:
            return pd.DataFrame()
        return df.loc[pd.Timestamp(fetch_start):pd.Timestamp(end_date)].copy()

    if s.endswith((".T", ".KS", ".KQ")) or "=X" in s or s.startswith("^"):
        df = _load_from_yahoo_chart_api(s, fetch_start, end_date)
        if not df.empty:
            return df

    df = pd.DataFrame()
    try:
        raw = fdr.DataReader(s, fetch_start.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d"))
        df = sanitize_ohlcv(raw)
    except Exception:
        df = pd.DataFrame()

    if df.empty and s.isdigit() and len(s) == 6:
        for suffix in (".KS", ".KQ"):
            cand = _load_from_yahoo_chart_api(f"{s}{suffix}", fetch_start, end_date)
            if not cand.empty:
                df = cand
                break

    if df.empty and not (s.isdigit() and len(s) == 6):
        df = _load_from_yahoo_chart_api(s, fetch_start, end_date)

    return df


def resample_ohlcv(df: pd.DataFrame, timeframe: str) -> pd.DataFrame:
    if timeframe == "일봉" or df.empty:
        return df.copy()
    period_code = "W" if timeframe == "주봉" else "M"
    agg_dict = {"Open": "first", "High": "max", "Low": "min", "Close": "last"}
    if "Volume" in df.columns and df["Volume"].notna().any():
        agg_dict["Volume"] = "sum"

    temp = df.copy()
    temp["_date"] = temp.index
    agg_dict["_date"] = "last"
    resampled = temp.groupby(temp.index.to_period(period_code), sort=True).agg(agg_dict)
    resampled.index = pd.DatetimeIndex(resampled.pop("_date"))
    resampled.index.name = df.index.name or "Date"
    return sanitize_ohlcv(resampled)


# ── 정통 기술적 지표 연산 (트레이딩뷰 ta.rma / ta.rsi / ta.atr / ta.dmi 표준) ──
def wilder_rma(series: pd.Series, period: int) -> pd.Series:
    """
    Wilder's RMA (트레이딩뷰 ta.rma와 동일):
    최초 period개 유효값의 단순평균(SMA)으로 시드 생성 후 재귀 평활 적용.
    """
    vals = pd.to_numeric(series, errors="coerce").to_numpy(dtype=float)
    n = len(vals)
    out = [float("nan")] * n

    valid_idx = [i for i, v in enumerate(vals) if not pd.isna(v)]
    if len(valid_idx) < period:
        return pd.Series(out, index=series.index, dtype=float)

    first_valid_slice = valid_idx[:period]
    seed_pos = first_valid_slice[-1]
    prev_rma = sum(vals[i] for i in first_valid_slice) / period
    out[seed_pos] = prev_rma

    alpha = 1.0 / period
    for i in range(seed_pos + 1, n):
        v = vals[i]
        if pd.isna(v):
            out[i] = prev_rma
        else:
            prev_rma = alpha * v + (1.0 - alpha) * prev_rma
            out[i] = prev_rma

    return pd.Series(out, index=series.index, dtype=float)


def calc_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = wilder_rma(gain, period)
    avg_loss = wilder_rma(loss, period)
    rs = avg_gain / avg_loss.replace(0.0, float("nan"))
    rsi = 100.0 - (100.0 / (1.0 + rs))
    rsi = rsi.where(avg_loss != 0.0, 100.0)
    rsi = rsi.where(~((avg_gain == 0.0) & (avg_loss == 0.0)), 50.0)
    rsi = rsi.where(avg_gain.notna() & avg_loss.notna(), float("nan"))
    return rsi


def calc_macd(
    close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9
) -> tuple[pd.Series, pd.Series, pd.Series]:
    ema_fast = close.ewm(span=fast, adjust=False).mean()
    ema_slow = close.ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    return macd_line, signal_line, macd_line - signal_line


def calc_true_range(df: pd.DataFrame) -> pd.Series:
    high_low = df["High"] - df["Low"]
    high_close = (df["High"] - df["Close"].shift(1)).abs()
    low_close = (df["Low"] - df["Close"].shift(1)).abs()
    return pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)


def calc_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    return wilder_rma(calc_true_range(df), period)


def calc_adx(df: pd.DataFrame, period: int = 14) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Wilder's ADX / +DI / -DI (14) — TR과 DM의 시드 시작 봉까지 100% 정렬"""
    up_move = df["High"].diff()
    down_move = -df["Low"].diff()
    plus_dm = up_move.where((up_move > down_move) & (up_move > 0.0), 0.0)
    minus_dm = down_move.where((down_move > up_move) & (down_move > 0.0), 0.0)
    tr_dm = calc_true_range(df).copy()
    if len(df) > 0:
        plus_dm.iloc[0] = float("nan")
        minus_dm.iloc[0] = float("nan")
        tr_dm.iloc[0] = float("nan")

    atr_dm = wilder_rma(tr_dm, period).replace(0.0, float("nan"))
    plus_di = 100.0 * wilder_rma(plus_dm, period) / atr_dm
    minus_di = 100.0 * wilder_rma(minus_dm, period) / atr_dm
    dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0.0, float("nan"))
    adx = wilder_rma(dx, period)
    return adx, plus_di, minus_di


def detect_rsi_divergence(df: pd.DataFrame) -> tuple[str, str]:
    if len(df) < 35 or df["RSI14"].tail(30).isna().any():
        return "none", ""

    recent = df.tail(5)
    prior = df.iloc[-30:-5]

    rec_low_idx = recent["Low"].idxmin()
    pri_low_idx = prior["Low"].idxmin()
    rec_low_p = float(recent.loc[rec_low_idx, "Low"])
    pri_low_p = float(prior.loc[pri_low_idx, "Low"])
    rec_low_rsi = float(recent.loc[rec_low_idx, "RSI14"])
    pri_low_rsi = float(prior.loc[pri_low_idx, "RSI14"])

    if pri_low_p > 0 and rec_low_p <= pri_low_p * 0.99 and rec_low_rsi >= pri_low_rsi + 4.0 and pri_low_rsi < 45.0:
        return (
            "bullish",
            f"🟢 **RSI 상승 다이버전스 감지:** 주가 저점은 낮아졌으나 RSI 저점은 높아져({pri_low_rsi:.1f} → {rec_low_rsi:.1f}) 하락 힘 약화·반등 조짐이 포착됩니다.",
        )

    rec_high_idx = recent["High"].idxmax()
    pri_high_idx = prior["High"].idxmax()
    rec_high_p = float(recent.loc[rec_high_idx, "High"])
    pri_high_p = float(prior.loc[pri_high_idx, "High"])
    rec_high_rsi = float(recent.loc[rec_high_idx, "RSI14"])
    pri_high_rsi = float(prior.loc[pri_high_idx, "RSI14"])

    if pri_high_p > 0 and rec_high_p >= pri_high_p * 1.01 and rec_high_rsi <= pri_high_rsi - 4.0 and pri_high_rsi > 55.0:
        return (
            "bearish",
            f"⚠️ **RSI 하락 다이버전스 경고:** 주가 고점은 높아졌으나 RSI 고점은 낮아져({pri_high_rsi:.1f} → {rec_high_rsi:.1f}) 상승 탄력 피로·단기 조정 가능성이 커졌습니다.",
        )

    return "none", ""


def compute_adjusted_volume_ratio(df: pd.DataFrame, info: dict) -> tuple[float | None, str, int]:
    """
    직전 20일 평균(shift(1)) 대비 거래량 비율 + 평가 봉 인덱스(-1 또는 -2) 반환.
    업비트(24h) · 국내장(KRX) · 일본장(TSE, 점심휴장 반영) · 미국장(NYSE/NASDAQ) 장중 시간 보정.
    """
    if "Volume" not in df.columns or df["Volume"].isna().all() or df["Volume"].tail(20).sum() <= 0:
        return None, "", -1

    vol20_prev = df["Volume"].shift(1).rolling(20).mean()
    last_vol = df["Volume"].iloc[-1]
    base_avg = vol20_prev.iloc[-1]
    if pd.isna(last_vol) or pd.isna(base_avg) or base_avg <= 0:
        return None, "", -1

    last_dt = df.index[-1].date()
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    now_kst = now_utc.astimezone(datetime.timezone(datetime.timedelta(hours=9)))
    now_et = get_us_eastern_now(now_utc)

    if info["is_upbit"] and last_dt == now_utc.date():
        elapsed_h = now_utc.hour + now_utc.minute / 60.0
        if elapsed_h < 2.0 and len(df) >= 22:
            prev_base = vol20_prev.iloc[-2]
            if pd.notna(prev_base) and prev_base > 0:
                return float(df["Volume"].iloc[-2] / prev_base), "전일 완성봉", -2
        elif 2.0 <= elapsed_h < 23.5:
            return (float(last_vol) * (24.0 / elapsed_h)) / float(base_avg), "진행중 일환산", -1

    if info["is_krx"] and last_dt == now_kst.date() and now_kst.weekday() < 5:
        cur_min = now_kst.hour * 60 + now_kst.minute
        if 540 <= cur_min < 930:
            elapsed_m = cur_min - 540
            if elapsed_m < 30 and len(df) >= 22:
                prev_base = vol20_prev.iloc[-2]
                if pd.notna(prev_base) and prev_base > 0:
                    return float(df["Volume"].iloc[-2] / prev_base), "장초반·전일기준", -2
            elif elapsed_m >= 30:
                return (float(last_vol) * (390.0 / elapsed_m)) / float(base_avg), "장중 환산", -1

    if info["is_jp"] and last_dt == now_kst.date() and now_kst.weekday() < 5:
        cur_min = now_kst.hour * 60 + now_kst.minute
        if 540 <= cur_min < 930:
            if cur_min <= 690:
                elapsed_m = cur_min - 540
            elif cur_min < 750:
                elapsed_m = 150
            else:
                elapsed_m = 150 + (cur_min - 750)
            if elapsed_m < 30 and len(df) >= 22:
                prev_base = vol20_prev.iloc[-2]
                if pd.notna(prev_base) and prev_base > 0:
                    return float(df["Volume"].iloc[-2] / prev_base), "장초반·전일기준", -2
            elif elapsed_m >= 30:
                return (float(last_vol) * (330.0 / elapsed_m)) / float(base_avg), "일본장 장중환산", -1

    if info["market"] == "us" and last_dt == now_et.date() and now_et.weekday() < 5:
        cur_min = now_et.hour * 60 + now_et.minute
        if 570 <= cur_min < 960:
            elapsed_m = cur_min - 570
            if elapsed_m < 30 and len(df) >= 22:
                prev_base = vol20_prev.iloc[-2]
                if pd.notna(prev_base) and prev_base > 0:
                    return float(df["Volume"].iloc[-2] / prev_base), "장초반·전일기준", -2
            elif elapsed_m >= 30:
                return (float(last_vol) * (390.0 / elapsed_m)) / float(base_avg), "미국장 장중환산", -1

    return float(last_vol / base_avg), "마감 기준", -1


# ── 실시간 환율 (원/달러 + 원/100엔) & 시장 날씨 ──────────────
@st.cache_data(ttl=600)
def fetch_fx_rates(end_date: datetime.date) -> dict:
    start = end_date - datetime.timedelta(days=45)
    fx = {}

    krw_df = load_stock_data("KRW=X", start, end_date)
    if krw_df is not None and len(krw_df) >= 2:
        c = float(krw_df["Close"].iloc[-1])
        p = float(krw_df["Close"].iloc[-2])
        fx["usdkrw"] = {
            "title": "원/달러",
            "close": c,
            "chg": (c - p) / p * 100.0 if p else 0.0,
            "is_fx": True,
        }

    jpykrw_df = load_stock_data("JPYKRW=X", start, end_date)
    if jpykrw_df is not None and len(jpykrw_df) >= 2:
        raw_c = float(jpykrw_df["Close"].iloc[-1])
        raw_p = float(jpykrw_df["Close"].iloc[-2])
        mult = 100.0 if raw_c < 30.0 else 1.0
        c = raw_c * mult
        p = raw_p * mult
        fx["jpykrw100"] = {
            "title": "원/100엔",
            "close": c,
            "chg": (c - p) / p * 100.0 if p else 0.0,
            "is_fx": True,
        }
    elif krw_df is not None and len(krw_df) >= 2:
        usdjpy_df = load_stock_data("JPY=X", start, end_date)
        if usdjpy_df is not None and len(usdjpy_df) >= 2:
            joined = pd.concat(
                [krw_df["Close"].rename("krw"), usdjpy_df["Close"].rename("jpy")],
                axis=1,
            ).dropna()
            if len(joined) >= 2:
                series_100 = (joined["krw"] / joined["jpy"]) * 100.0
                c = float(series_100.iloc[-1])
                p = float(series_100.iloc[-2])
                fx["jpykrw100"] = {
                    "title": "원/100엔",
                    "close": c,
                    "chg": (c - p) / p * 100.0 if p else 0.0,
                    "is_fx": True,
                }

    return fx


@st.cache_data(ttl=600)
def fetch_market_weather(end_date: datetime.date, market_kind: str = "us") -> dict:
    start = end_date - datetime.timedelta(days=100)
    fx = fetch_fx_rates(end_date)
    items = {}

    def _add_fx():
        if "usdkrw" in fx:
            items["usdkrw"] = fx["usdkrw"]
        if "jpykrw100" in fx:
            items["jpykrw100"] = fx["jpykrw100"]

    if market_kind == "crypto":
        targets = [("btc", "KRW-BTC", "비트코인"), ("eth", "KRW-ETH", "이더리움")]
        for key, sym, title in targets:
            try:
                d = load_stock_data(sym, start, end_date)
                if d is not None and len(d) >= 21:
                    last_c = float(d["Close"].iloc[-1])
                    prev_c = float(d["Close"].iloc[-2])
                    sma20 = float(d["Close"].rolling(20).mean().iloc[-1])
                    atr_series = calc_atr(d, 14)
                    atr_val = float(atr_series.iloc[-1]) if pd.notna(atr_series.iloc[-1]) else last_c * 0.04
                    atr_p = (atr_val / last_c * 100.0) if last_c > 0 else 4.0
                    items[key] = {
                        "title": title,
                        "close": last_c,
                        "chg": (last_c - prev_c) / prev_c * 100.0 if prev_c else 0.0,
                        "above20": last_c > sma20,
                        "atr_pct": atr_p,
                        "currency": "KRW",
                    }
            except Exception:
                pass
        _add_fx()
        btc = items.get("btc")
        eth = items.get("eth")
        if not btc:
            return {"status": "unknown", "label": "☁️ 코인 시장 날씨 조회 지연", "desc": "비트코인 시세를 잠시 불러오지 못했습니다.", "items": items, "kind": "crypto"}
        btc_up = btc["above20"]
        eth_up = eth["above20"] if eth else btc_up
        if not btc_up:
            status = "storm"
            label = "⛈️ 코인 약세 · 주의장 (비트코인 20일선 하회)"
            desc = "대장주 비트코인이 20일선 아래에 있습니다. 알트코인은 변동성이 훨씬 크니 보수적으로 대응하세요."
        elif not eth_up or btc["atr_pct"] >= 6.0:
            status = "cloudy"
            label = "⛅ 코인 혼조 · 변동성 장세"
            desc = "비트코인은 버티고 있으나 변동성이 크거나 수급이 엇갈립니다. 추격 매수는 피하고 분할로 접근하세요."
        else:
            status = "sunny"
            label = "☀️ 코인 강세 · 우호장 (비트코인 20일선 안착)"
            desc = "비트코인과 이더리움이 모두 20일선 위에서 안정적입니다. 스윙·분할 대응에 유리한 환경입니다."
        return {"status": status, "label": label, "desc": desc, "items": items, "kind": "crypto"}

    if market_kind == "jp":
        for key, sym, title in [("nikkei", "^N225", "닛케이 225"), ("nasdaq", "^IXIC", "나스닥")]:
            try:
                d = load_stock_data(sym, start, end_date)
                if d is not None and len(d) >= 21:
                    last_c = float(d["Close"].iloc[-1])
                    prev_c = float(d["Close"].iloc[-2])
                    sma20 = float(d["Close"].rolling(20).mean().iloc[-1])
                    items[key] = {
                        "title": title,
                        "close": last_c,
                        "chg": (last_c - prev_c) / prev_c * 100.0 if prev_c else 0.0,
                        "above20": last_c > sma20,
                    }
            except Exception:
                pass
        _add_fx()
        try:
            d = load_stock_data("^VIX", start, end_date)
            if d is not None and len(d) >= 2:
                last_c = float(d["Close"].iloc[-1])
                prev_c = float(d["Close"].iloc[-2])
                items["vix"] = {"title": "VIX", "close": last_c, "chg": (last_c - prev_c) / prev_c * 100.0 if prev_c else 0.0, "above20": False}
        except Exception:
            pass
        nk = items.get("nikkei")
        nq = items.get("nasdaq")
        vix_val = items["vix"]["close"] if "vix" in items else 18.0
        if not nk:
            return {"status": "unknown", "label": "☁️ 일본 시장 날씨 조회 지연", "desc": "닛케이 지수를 잠시 불러오지 못했습니다.", "items": items, "kind": "jp"}
        nk_up = nk["above20"]
        nq_up = nq["above20"] if nq else True
        if (not nk_up) or vix_val >= 25.0:
            status = "storm"
            label = "⛈️ 일본장 약세 주의 (닛케이 20일선 하회)"
            desc = "닛케이 225가 20일선 아래이거나 글로벌 변동성이 높습니다. 엔화 환율 흐름과 함께 보수적으로 대응하세요."
        elif (not nq_up) or vix_val >= 20.0:
            status = "cloudy"
            label = "⛅ 일본장 혼조 (선별적 분할 접근)"
            desc = "닛케이는 버티고 있으나 글로벌 변동성이 다소 있습니다. 추격 매수는 피하고 눌림목 위주로 접근하세요."
        else:
            status = "sunny"
            label = "☀️ 일본장 맑음 (닛케이 20일선 안착)"
            desc = "닛케이 225와 나스닥 모두 20일선 위에서 양호한 흐름입니다. 정상적인 스윙·분할 진입 환경입니다."
        return {"status": status, "label": label, "desc": desc, "items": items, "kind": "jp"}

    if market_kind == "krx":
        for key, sym, title in [("kospi", "^KS11", "코스피"), ("kosdaq", "^KQ11", "코스닥"), ("nasdaq", "^IXIC", "나스닥")]:
            try:
                d = load_stock_data(sym, start, end_date)
                if d is not None and len(d) >= 21:
                    last_c = float(d["Close"].iloc[-1])
                    prev_c = float(d["Close"].iloc[-2])
                    sma20 = float(d["Close"].rolling(20).mean().iloc[-1])
                    items[key] = {
                        "title": title,
                        "close": last_c,
                        "chg": (last_c - prev_c) / prev_c * 100.0 if prev_c else 0.0,
                        "above20": last_c > sma20,
                    }
            except Exception:
                pass
        _add_fx()
        kp = items.get("kospi")
        kq = items.get("kosdaq")
        if not kp and not kq:
            return {"status": "unknown", "label": "☁️ 국내 시장 날씨 조회 지연", "desc": "코스피/코스닥 지수를 잠시 불러오지 못했습니다.", "items": items, "kind": "krx"}
        kp_up = kp["above20"] if kp else True
        kq_up = kq["above20"] if kq else True
        if not kp_up and not kq_up:
            status = "storm"
            label = "⛈️ 국내장 약세 주의 (코스피·코스닥 20일선 하회)"
            desc = "국내 양대 지수가 모두 20일선 아래입니다. 비중을 줄이고 분할 간격을 넓혀 보수적으로 대응하세요."
        elif kp_up != kq_up:
            status = "cloudy"
            label = "⛅ 국내장 혼조 (지수 차별화)"
            desc = "코스피와 코스닥 방향이 엇갈리는 장세입니다. 추격 매수는 피하고 강한 추세 종목만 선별하세요."
        else:
            status = "sunny"
            label = "☀️ 국내장 맑음 (코스피·코스닥 20일선 상회)"
            desc = "코스피와 코스닥 모두 20일선 위에서 양호한 흐름입니다. 정상적인 스윙·분할 진입 환경입니다."
        return {"status": status, "label": label, "desc": desc, "items": items, "kind": "krx"}

    # 미국장 (기본): S&P 500, 나스닥, 원/달러, 원/100엔, VIX
    for key, sym, title in [("sp500", "^GSPC", "S&P 500"), ("nasdaq", "^IXIC", "나스닥")]:
        try:
            d = load_stock_data(sym, start, end_date)
            if d is not None and len(d) >= 21:
                last_c = float(d["Close"].iloc[-1])
                prev_c = float(d["Close"].iloc[-2])
                sma20 = float(d["Close"].rolling(20).mean().iloc[-1])
                items[key] = {
                    "title": title,
                    "close": last_c,
                    "chg": (last_c - prev_c) / prev_c * 100.0 if prev_c else 0.0,
                    "above20": last_c > sma20,
                }
        except Exception:
            pass
    _add_fx()
    try:
        d = load_stock_data("^VIX", start, end_date)
        if d is not None and len(d) >= 2:
            last_c = float(d["Close"].iloc[-1])
            prev_c = float(d["Close"].iloc[-2])
            items["vix"] = {"title": "VIX", "close": last_c, "chg": (last_c - prev_c) / prev_c * 100.0 if prev_c else 0.0, "above20": False}
    except Exception:
        pass

    sp = items.get("sp500")
    nq = items.get("nasdaq")
    if not sp and not nq:
        return {"status": "unknown", "label": "☁️ 미국 시장 날씨 조회 지연", "desc": "미국 지수 데이터를 잠시 불러오지 못했습니다.", "items": items, "kind": "us"}

    vix_val = items["vix"]["close"] if "vix" in items else 18.0
    sp_up = sp["above20"] if sp else True
    nq_up = nq["above20"] if nq else True

    if vix_val >= 25.0 or (not sp_up and not nq_up):
        status = "storm"
        label = "⛈️ 미국장 폭풍 주의 (지수 약세 · 변동성 경계)"
        desc = "미국 주요 지수가 20일선 아래이거나 공포지수(VIX)가 높습니다. 신규 진입·추가 매수 모두 보수적으로 대응하세요."
    elif vix_val >= 20.0 or (sp_up != nq_up):
        status = "cloudy"
        label = "⛅ 미국장 흐림 · 혼조 (선별적 분할 접근)"
        desc = "시장 방향이 엇갈리거나 변동성이 다소 커졌습니다. 추격 매수는 피하고 확실한 눌림목 위주로 접근하세요."
    else:
        status = "sunny"
        label = "☀️ 미국장 맑음 (시장 우호적)"
        desc = "S&P500·나스닥 모두 20일선 위에서 안정적이고 VIX도 차분합니다. 정상적인 스윙·분할 진입 환경입니다."
    return {"status": status, "label": label, "desc": desc, "items": items, "kind": "us"}


# ── 보유 평단가 대응 분석 ──────────────────────────────────────
def analyze_holding(diag: dict, avg_price: float) -> dict:
    close = diag["close"]
    cur = diag["currency"]
    pnl_pct = (close - avg_price) / avg_price * 100.0
    is_loss = close < avg_price
    needed_pct = ((avg_price / close) - 1.0) * 100.0 if is_loss and close > 0 else 0.0

    sma20 = diag["sma20"]
    sma60 = diag["sma60"]
    bb_up = diag["bb_upper"]
    high_60 = diag["high_60"]
    atr14 = diag["atr14"]

    if is_loss:
        if diag["overheated"]:
            action_verdict = "🟠 단기 과열 · 추격 물타기 주의"
            action_type = "warning"
            action_msg = (
                f"반등이 빠르게 나와 단기 과열 신호가 떴습니다. 지금 급하게 물타면 다시 눌릴 수 있으니 "
                f"20일선({fmt_price(sma20, cur)}) 부근까지 식을 때를 기다리세요."
            )
        elif (not diag["is_above_20"]) and (diag["weekly_state"] == "bear" or diag["adx_bear"] or diag["is_heavy_dump"]):
            action_verdict = "🚫 물타기 금지 (하락 칼날 구간)"
            action_type = "error"
            action_msg = (
                f"아직 하락 추세나 대량 매도세가 멈추지 않았습니다. 지금 물타면 비중만 커져 더 힘들어질 수 있으니 "
                f"최소 일봉 20일선({fmt_price(sma20, cur)}) 회복·안착을 확인할 때까지 현금을 아끼세요."
            )
        elif diag["is_above_20"] and (diag["weekly_state"] in ("bull", "rebound") or diag["macd_bull"]):
            action_verdict = "🟢 분할 물타기 검토 (추세 전환 신호)"
            action_type = "success"
            action_msg = (
                "20일선 위로 올라오며 바닥을 다지고 추세가 돌아서는 신호가 확인됩니다. "
                "여유 자금이 있다면 한 번에 다 넣지 말고 2~3회 소액 분할로 평단가를 낮추는 전략을 검토해 보세요."
            )
        elif diag["oversold"] or diag["hist_improving"] or diag["is_above_20"] or diag["div_state"] == "bullish":
            action_verdict = "🟡 관망 · 조건부 소액 물타기"
            action_type = "warning"
            action_msg = (
                f"과매도권이거나 하락 속도가 둔화되는 조짐이 보이지만 완전한 상승 전환 전입니다. "
                f"20일선({fmt_price(sma20, cur)}) 돌파·안착을 확인하거나 아주 소액으로만 분할 대응하세요."
            )
        else:
            action_verdict = "🟡 물타기 보류 (바닥 확인 대기)"
            action_type = "warning"
            action_msg = (
                f"뚜렷한 반전 신호가 아직 부족합니다. 성급히 평단가를 낮추려 하기보다 "
                f"20일선({fmt_price(sma20, cur)}) 회복과 수급 유입 여부를 먼저 지켜보세요."
            )

        res_cands = [p for p in [sma20, sma60, bb_up, high_60] if pd.notna(p) and close * 1.02 < p < avg_price * 0.99]
        res_cands.sort()
        exit1 = res_cands[0] if res_cands else min(avg_price, close + 2.0 * atr14)
        exit1_label = "반등 시 1차 비중 축소(저항선)"
        exit2 = avg_price
        exit2_label = "본전 탈출 가격 (내 평단가)"

        sim_avg = (avg_price + close) / 2.0
        sim_needed = ((sim_avg / close) - 1.0) * 100.0 if close > 0 else 0.0
        sim_note = f"참고: 동일 금액 1:1 물타기 시 예상 평단가 **{fmt_price(sim_avg, cur)}** (본전 필요 상승률 `{needed_pct:.1f}%` → `{sim_needed:.1f}%`)"
    else:
        if diag["overheated"]:
            action_verdict = "🟠 수익 중 단기 과열 · 분할 익절 고려"
            action_type = "warning"
            action_msg = "수익 구간이면서 단기 과열 신호가 떴습니다. 30~50% 일부 익절로 수익을 확정하고 나머지는 추세를 따라가세요."
        elif not diag["is_above_20"]:
            action_verdict = "🟡 수익 보호 점검 (20일선 이탈)"
            action_type = "warning"
            action_msg = f"아직 수익 구간이지만 20일선({fmt_price(sma20, cur)})이 깨졌습니다. 수익이 손실로 바뀌기 전에 비중 축소나 수익 보호선을 점검하세요."
        else:
            action_verdict = "🟢 추세 홀딩 (수익 극대화 구간)"
            action_type = "success"
            action_msg = "수익 중이며 20일선 위에서 건강한 흐름을 유지하고 있습니다. 수익 보호선을 지키며 추세를 이어가셔도 좋은 자리입니다."

        up_cands = [p for p in [bb_up, high_60] if pd.notna(p) and p > close * 1.02]
        up_cands.sort()
        exit1 = up_cands[0] if up_cands else close + 2.0 * atr14
        exit1_label = "1차 부분 익절 고려 저항선"
        exit2 = max(avg_price, sma20 if (pd.notna(sma20) and sma20 < close) else diag["stop_price"])
        exit2_label = "수익 보호선 (트레일링 스탑 참고)"
        sim_note = f"내 평단가({fmt_price(avg_price, cur)}) 대비 현재 **+{pnl_pct:.1f}%** 수익 중입니다."

    return {
        "avg_price": avg_price,
        "pnl_pct": pnl_pct,
        "is_loss": is_loss,
        "needed_pct": needed_pct,
        "action_verdict": action_verdict,
        "action_type": action_type,
        "action_msg": action_msg,
        "exit1": exit1,
        "exit1_label": exit1_label,
        "exit2": exit2,
        "exit2_label": exit2_label,
        "sim_note": sim_note,
    }


# ── 핵심: 스윙 / 장투 정밀 진단 엔진 (트레이딩뷰 표준 연산) ───
def diagnose_stock(
    symbol: str,
    end_date: datetime.date,
    mode: str = MODES[0],
    market_status: str = "sunny",
) -> dict:
    info = get_asset_info(symbol)
    currency = info["currency"]
    is_long_term = "장투" in mode
    fetch_start = end_date - datetime.timedelta(days=620)
    df = load_stock_data(symbol, fetch_start, end_date)
    if df.empty or len(df) < 25:
        return {"symbol": symbol, "error": "데이터를 불러오지 못했거나 상장 기간이 너무 짧습니다."}

    df = df.copy()
    df["SMA5"] = df["Close"].rolling(5).mean()
    df["SMA10"] = df["Close"].rolling(10).mean()
    df["SMA20"] = df["Close"].rolling(20).mean()
    df["SMA60"] = df["Close"].rolling(60).mean()
    df["SMA200"] = df["Close"].rolling(200).mean()

    bb_std = df["Close"].rolling(20).std(ddof=0)
    df["BB_Upper"] = df["SMA20"] + 2.0 * bb_std
    df["BB_Lower"] = df["SMA20"] - 2.0 * bb_std
    df["BB_Width"] = (df["BB_Upper"] - df["BB_Lower"]) / df["SMA20"].replace(0.0, float("nan")) * 100.0

    df["RSI14"] = calc_rsi(df["Close"], 14)
    df["MACD"], df["MACD_Sig"], df["MACD_Hist"] = calc_macd(df["Close"], 12, 26, 9)
    df["ATR14"] = calc_atr(df, 14)
    df["ADX14"], df["PLUS_DI"], df["MINUS_DI"] = calc_adx(df, 14)

    latest = df.iloc[-1]
    prev = df.iloc[-2]
    last_date = df.index[-1].strftime("%Y-%m-%d")

    close = float(latest["Close"])
    prev_close = float(prev["Close"])
    chg_pct = (close - prev_close) / prev_close * 100.0 if prev_close else 0.0

    sma5 = latest["SMA5"]
    sma10 = latest["SMA10"]
    sma20 = latest["SMA20"]
    prev_sma20 = prev["SMA20"]
    sma60 = latest["SMA60"]
    sma200 = latest["SMA200"]
    rsi = latest["RSI14"]
    prev_rsi = prev["RSI14"]
    macd = latest["MACD"]
    macd_sig = latest["MACD_Sig"]
    macd_hist = latest["MACD_Hist"]
    prev_hist = prev["MACD_Hist"]

    atr14 = float(latest["ATR14"]) if pd.notna(latest["ATR14"]) and latest["ATR14"] > 0 else close * 0.03
    atr_pct = (atr14 / close * 100.0) if close > 0 else 3.0
    if atr_pct >= 8.0:
        vol_grade = "초고변동성 (레버리지·알트급)"
    elif atr_pct >= 4.5:
        vol_grade = "고변동성"
    elif atr_pct >= 2.2:
        vol_grade = "보통 변동성"
    else:
        vol_grade = "안정적"

    vol_ratio, vol_basis, vol_bar_idx = compute_adjusted_volume_ratio(df, info)

    v_row = df.iloc[vol_bar_idx]
    v_prev_close = float(df.iloc[vol_bar_idx - 1]["Close"]) if len(df) >= abs(vol_bar_idx) + 1 else float(v_row["Open"])
    v_open = float(v_row["Open"])
    v_high = float(v_row["High"])
    v_low = float(v_row["Low"])
    v_close = float(v_row["Close"])
    v_chg = (v_close - v_prev_close) / v_prev_close * 100.0 if v_prev_close else 0.0
    v_atr = float(v_row["ATR14"]) if pd.notna(v_row["ATR14"]) and v_row["ATR14"] > 0 else atr14

    v_range = max(v_high - v_low, 1e-9)
    upper_wick_ratio = (v_high - max(v_open, v_close)) / v_range
    lower_wick_ratio = (min(v_open, v_close) - v_low) / v_range

    is_shooting_star = (upper_wick_ratio >= 0.55) and (v_range >= v_atr * 0.65)
    is_hammer = (lower_wick_ratio >= 0.55) and (v_range >= v_atr * 0.65)
    is_true_bull = (v_close >= v_open) and (v_chg > 0.0) and (not is_shooting_star)

    is_heavy_dump = (
        vol_ratio is not None
        and vol_ratio >= 1.5
        and ((v_chg <= -1.0 and v_close < v_open) or (is_shooting_star and v_chg < 2.0))
    )

    bbw_recent = df["BB_Width"].dropna().tail(60)
    is_bb_squeeze = False
    if len(bbw_recent) >= 25 and pd.notna(latest["BB_Width"]):
        is_bb_squeeze = float(latest["BB_Width"]) <= float(bbw_recent.quantile(0.15))

    div_state, div_msg = detect_rsi_divergence(df)

    disparity20 = (close / sma20 - 1.0) * 100.0 if pd.notna(sma20) and sma20 > 0 else 0.0
    atr_dist_20 = (close - sma20) / atr14 if pd.notna(sma20) and atr14 > 0 else 0.0

    adx = float(latest["ADX14"]) if pd.notna(latest["ADX14"]) else 20.0
    plus_di = float(latest["PLUS_DI"]) if pd.notna(latest["PLUS_DI"]) else 20.0
    minus_di = float(latest["MINUS_DI"]) if pd.notna(latest["MINUS_DI"]) else 20.0
    is_choppy = adx < 20.0
    adx_bull = (adx >= 20.0) and (plus_di > minus_di)
    adx_bear = (adx >= 20.0) and (minus_di > plus_di)

    if is_choppy:
        adx_short = f"{adx:.1f} (횡보·혼조)"
    elif adx >= 35 and plus_di > minus_di:
        adx_short = f"{adx:.1f} (강한 상승추세)"
    elif adx >= 35 and minus_di > plus_di:
        adx_short = f"{adx:.1f} (강한 하락추세)"
    elif plus_di > minus_di:
        adx_short = f"{adx:.1f} (상승추세)"
    else:
        adx_short = f"{adx:.1f} (하락추세)"

    recent_52w = df.tail(365 if info["is_crypto"] else 252)
    high_52w = float(recent_52w["High"].max())
    dd_52w = ((close / high_52w) - 1.0) * 100.0 if high_52w > 0 else 0.0

    w_df = resample_ohlcv(df, "주봉")
    weekly_state = "neutral"
    if len(w_df) >= 22:
        w_sma20 = w_df["Close"].rolling(20).mean()
        w_last = float(w_df["Close"].iloc[-1])
        w_ma = float(w_sma20.iloc[-1])
        w_ma_prev = float(w_sma20.iloc[-4]) if len(w_df) >= 24 else float(w_sma20.iloc[-2])
        w_slope_up = w_ma >= w_ma_prev
        w_above = w_last > w_ma
        if w_above and w_slope_up:
            weekly_state = "bull"
            weekly_short = "🟢 주봉 상승추세"
            weekly_desc = f"큰 파도(주봉)가 20주선({fmt_price(w_ma, currency)}) 위에서 우상향 중이라 중기 추세가 든든합니다."
        elif w_above and not w_slope_up:
            weekly_state = "rebound"
            weekly_short = "🟡 주봉 반등 전환"
            weekly_desc = f"주봉이 20주선({fmt_price(w_ma, currency)}) 위로 올라오며 바닥 탈출을 시도 중입니다."
        elif not w_above and w_slope_up:
            weekly_state = "neutral"
            weekly_short = "🟡 주봉 눌림 조정"
            weekly_desc = f"주봉 20주선({fmt_price(w_ma, currency)}) 기울기는 살아 있으나 현재 주가는 아래로 눌린 조정 구간입니다."
        else:
            weekly_state = "bear"
            weekly_short = "🔴 주봉 하락추세"
            weekly_desc = f"큰 파도(주봉)가 20주선({fmt_price(w_ma, currency)}) 아래에서 우하향 중입니다. 일봉 반등이 나와도 속임수(데드캣 바운스) 가능성이 높으니 조심해야 합니다."
    elif len(w_df) >= 12:
        w_sma10 = w_df["Close"].rolling(10).mean()
        w_last = float(w_df["Close"].iloc[-1])
        w_ma = float(w_sma10.iloc[-1])
        if w_last > w_ma:
            weekly_state = "rebound"
            weekly_short = "🟡 단기 주봉 강세"
            weekly_desc = f"상장 기간이 짧아 10주선({fmt_price(w_ma, currency)}) 기준으로 점검했으며, 현재 10주선 위를 유지 중입니다."
        else:
            weekly_state = "bear"
            weekly_short = "🔴 단기 주봉 약세"
            weekly_desc = f"상장 기간이 짧아 10주선({fmt_price(w_ma, currency)}) 기준으로 점검했으며, 현재 10주선 아래에 머물러 있습니다."
    else:
        weekly_short = "⚪ 주봉 데이터 짧음"
        weekly_desc = "상장 기간이 짧아 주봉 추세는 참고 수준이며 일봉 기준으로 판독했습니다."

    above_series = (df["Close"] > df["SMA20"]).dropna()
    is_above_20 = bool(above_series.iloc[-1]) if not above_series.empty else False
    streak = 0
    for val in reversed(above_series.tolist()):
        if bool(val) == is_above_20:
            streak += 1
        else:
            break

    just_crossed_up = pd.notna(prev_sma20) and prev_close <= prev_sma20 and close > sma20
    just_crossed_dn = pd.notna(prev_sma20) and prev_close >= prev_sma20 and close < sma20

    if just_crossed_up:
        ma20_short = "🟢 오늘 돌파"
    elif just_crossed_dn:
        ma20_short = "🔴 오늘 이탈"
    elif is_above_20:
        ma20_short = f"🟢 상회 ({streak}일째)"
    else:
        ma20_short = f"⚪ 하회 ({streak}일째)"

    sma20_5ago = df["SMA20"].iloc[-6] if len(df) >= 6 else sma20
    slope_pct = ((sma20 / sma20_5ago) - 1.0) * 100.0 if pd.notna(sma20_5ago) and sma20_5ago > 0 else 0.0
    slope_label = "상승 ↗" if slope_pct > 0.3 else ("하락 ↘" if slope_pct < -0.3 else "보합 →")

    short_aligned = pd.notna(sma5) and pd.notna(sma10) and sma5 > sma20 and sma10 > sma20
    macd_bull = pd.notna(macd) and pd.notna(macd_sig) and macd > macd_sig
    macd_above_zero = pd.notna(macd) and macd > 0
    macd_gc = pd.notna(prev["MACD"]) and prev["MACD"] <= prev["MACD_Sig"] and macd > macd_sig
    macd_dc = pd.notna(prev["MACD"]) and prev["MACD"] >= prev["MACD_Sig"] and macd < macd_sig
    hist_improving = pd.notna(macd_hist) and pd.notna(prev_hist) and macd_hist > prev_hist

    overheated = (atr_dist_20 >= 2.8) or (pd.notna(rsi) and rsi >= 75.0 and atr_dist_20 > 0.5)
    oversold = (atr_dist_20 <= -2.3) or (pd.notna(rsi) and rsi <= 32.0)
    above_200 = pd.notna(sma200) and close > sma200

    if not is_long_term:
        s_trend = 12 if weekly_state == "bull" else (8 if weekly_state == "rebound" else (5 if weekly_state == "neutral" else 0))
        if is_above_20:
            s_trend += 10 + (3 if streak >= 3 else (2 if (streak == 2 or just_crossed_up) else 0))
        s_trend += 5 if slope_pct > 0.3 else (2 if slope_pct >= -0.3 else 0)

        s_mom = 7 if adx_bull else (2 if is_choppy else 0)
        s_mom += 6 if short_aligned else (3 if pd.notna(sma5) and sma5 > sma20 else 0)
        if macd_bull and macd_above_zero:
            s_mom += 7
        elif macd_bull:
            s_mom += 5
        elif hist_improving:
            s_mom += 3
        if pd.notna(rsi) and 50 <= rsi < 68:
            s_mom += 5
        elif pd.notna(rsi) and (42 <= rsi < 50 or 68 <= rsi < 75):
            s_mom += 2

        if vol_ratio is None:
            s_vol = 8
        elif is_heavy_dump:
            s_vol = 0
        elif is_true_bull and vol_ratio >= 1.5:
            s_vol = 15
        elif is_true_bull and vol_ratio >= 1.0:
            s_vol = 11
        elif is_hammer and vol_ratio >= 1.2:
            s_vol = 12
        else:
            s_vol = 7

        if overheated:
            s_pos = 5
        elif -0.3 <= atr_dist_20 <= 1.8 and (pd.isna(rsi) or rsi < 70):
            s_pos = 30
        elif 1.8 < atr_dist_20 < 2.8:
            s_pos = 18
        elif oversold:
            s_pos = 14
        else:
            s_pos = 10

        div_adj = 4 if div_state == "bullish" else (-5 if div_state == "bearish" else 0)
        total_score = int(min(100, max(0, s_trend + s_mom + s_vol + s_pos + div_adj)))
    else:
        l_health = 0
        if pd.notna(sma200):
            l_health += 13 if above_200 else (7 if close >= sma200 * 0.93 else 0)
        else:
            l_health += 8
        l_health += 12 if weekly_state == "bull" else (8 if weekly_state in ("rebound", "neutral") else 2)

        if overheated:
            l_value = 5
        elif (-25.0 <= dd_52w <= -7.0) and (-1.8 <= atr_dist_20 <= 1.2):
            l_value = 35
        elif -1.2 <= atr_dist_20 <= 1.5:
            l_value = 28
        elif oversold and (above_200 or weekly_state != "bear"):
            l_value = 26
        elif atr_dist_20 > 1.5:
            l_value = 15
        else:
            l_value = 16

        l_turn = 8 if (macd_bull and macd_above_zero) else (6 if macd_bull else (4 if hist_improving else 0))
        l_turn += 6 if is_above_20 else (3 if slope_pct >= -0.5 else 0)
        l_turn += 6 if (pd.notna(rsi) and 35 <= rsi <= 62) else (4 if (pd.notna(rsi) and rsi < 35) else 0)

        l_safe = 10 if not (adx >= 30 and minus_di > plus_di) else 0
        if vol_ratio is None:
            l_safe += 6
        elif is_heavy_dump:
            l_safe += 0
        elif (is_true_bull or is_hammer) and vol_ratio >= 1.2:
            l_safe += 10
        else:
            l_safe += 7

        div_adj = 4 if div_state == "bullish" else (-4 if div_state == "bearish" else 0)
        total_score = int(min(100, max(0, l_health + l_value + l_turn + l_safe + div_adj)))

    storm_penalty_note = ""
    if market_status == "storm":
        total_score = max(0, total_score - 10)
        storm_penalty_note = " (시장 날씨 '약세·폭풍 주의'로 보수적 10점 차감)"

    low_20 = float(df["Low"].tail(20).min())
    low_60 = float(df["Low"].tail(60).min())
    high_60 = float(df["High"].tail(60).max())
    bb_up = float(latest["BB_Upper"]) if pd.notna(latest["BB_Upper"]) else float("nan")

    if overheated:
        base_pullback = max(sma20, close - 1.0 * atr14) if pd.notna(sma20) else close - 1.0 * atr14
        entry1_price = min(close * 0.985, base_pullback)
        entry1_note = "지금 추격 금지 → 눌림목 대기 가격"
    elif (not is_long_term) and (not is_above_20):
        entry1_price = float(sma20) if pd.notna(sma20) else close
        entry1_note = "20일선 회복·안착 확인 후 진입 가격"
    else:
        entry1_price = close
        entry1_note = "현재가 부근 1차 분할(30~40%) 검토"

    min_gap_2 = max(0.8 * atr14, entry1_price * 0.02)
    max_entry2 = entry1_price - min_gap_2
    cand_2 = []
    if pd.notna(sma20) and sma20 <= max_entry2:
        cand_2.append(float(sma20))
    if pd.notna(sma60) and sma60 <= max_entry2:
        cand_2.append(float(sma60))
    atr_entry2 = entry1_price - (1.8 * atr14 if is_long_term else 1.2 * atr14)
    cand_2.append(min(atr_entry2, max_entry2))
    entry2_price = max(1e-6, max(cand_2))
    entry2_note = "돌파 후 재눌림 분할 구간" if entry2_price > close else "ATR 비례 2차 분할 매수 구간"

    min_gap_stop = max(0.7 * atr14, entry2_price * 0.015)
    max_stop = entry2_price - min_gap_stop
    if is_long_term:
        base_stop = float(sma200) if (pd.notna(sma200) and sma200 <= max_stop) else min(low_60, entry2_price - 1.6 * atr14)
        stop_label = "장기 추세 훼손 점검선"
    else:
        base_stop = min(low_20 * 0.99, entry2_price - 1.1 * atr14)
        stop_label = "스윙 추세 이탈 경고선"
    stop_price = max(1e-6, min(base_stop, max_stop))

    res_pool = [p for p in [bb_up, high_60, high_52w] if pd.notna(p) and p >= entry1_price * 1.03]
    res_pool.sort()
    if res_pool:
        target_price = float(res_pool[0])
        target_note = "최근 전고점·상단 저항선 기준"
    else:
        target_price = entry1_price + (3.2 * atr14 if is_long_term else 2.5 * atr14)
        target_note = "신고가 돌파 구간 (ATR 기준 목표)"

    risk_amt = max(entry1_price - stop_price, 1e-9)
    reward_amt = max(target_price - entry1_price, 0.0)
    rr_ratio = reward_amt / risk_amt
    if rr_ratio >= 2.0:
        rr_badge = f"1 : {rr_ratio:.1f} (손익비 우수)"
    elif rr_ratio >= 1.2:
        rr_badge = f"1 : {rr_ratio:.1f} (보통)"
    else:
        rr_badge = f"1 : {rr_ratio:.1f} (손익비 낮음·저항 근접)"

    rsi_disp = f"{rsi:.1f}" if pd.notna(rsi) else "-"
    if overheated:
        verdict = "🟠 과열 · 추격 금지 (눌림목 대기)"
        verdict_type = "warning"
        action_summary = (
            f"종목 변동성(ATR) 대비 단기 급등이 지나쳐 과열 구간입니다(20일선 대비 +{atr_dist_20:.1f} ATR, RSI {rsi_disp}). "
            f"추격 매수하지 말고 1차 눌림목({fmt_price(entry1_price, currency)}) 부근까지 식을 때를 기다리세요."
        )
    elif (not is_long_term) and (weekly_state == "bear") and (not is_above_20):
        verdict = "🔴 진입 보류 (주봉·일봉 동반 하락)"
        verdict_type = "error"
        action_summary = (
            f"큰 파도(주봉)와 일봉이 모두 하락 추세입니다({total_score}점){storm_penalty_note}. "
            f"떨어지는 칼날 구간이니 최소 20일선({fmt_price(sma20, currency)}) 회복을 확인하고 들어가세요."
        )
    elif (not is_long_term) and (weekly_state == "bear") and is_above_20:
        verdict = "🟡 반등 주의 (주봉 하락 속 일봉 반등)"
        verdict_type = "warning"
        action_summary = (
            f"일봉은 20일선 위에 올라왔지만 큰 파도(주봉)가 아직 하락 추세입니다({total_score}점){storm_penalty_note}. "
            f"가짜 반등(데드캣 바운스)일 수 있으니 소액만 접근하거나 주봉 안착을 더 확인하세요."
        )
    elif total_score >= 75:
        verdict = "🟢 차트 양호 (분할 진입 검토)" if not is_long_term else "🟢 장투 매집 양호 (분할 진입)"
        verdict_type = "success"
        core_reason = (
            "주봉·일봉 추세와 진입 위치가 고르게 건강한 자리"
            if not is_long_term
            else "장기 추세가 무너지지 않았고 가격 부담도 적은 분할 매집 자리"
        )
        action_summary = (
            f"{core_reason}입니다({total_score}점){storm_penalty_note}. "
            f"1차({fmt_price(entry1_price, currency)})·2차({fmt_price(entry2_price, currency)}) 분할과 손익비({rr_badge})를 함께 참고하세요."
        )
    elif total_score >= 55:
        verdict = "🟡 조건부 · 소액 분할/관망"
        verdict_type = "warning"
        action_summary = (
            f"아주 나쁘진 않지만 추세 강도나 시장 환경에서 1~2가지가 아쉽습니다({total_score}점){storm_penalty_note}. "
            f"한 번에 들어가지 말고 소액 분할하거나 2차 눌림목({fmt_price(entry2_price, currency)})·확실한 돌파를 기다리세요."
        )
    else:
        verdict = "🔴 진입 보류 (약세 · 추세 미확인)"
        verdict_type = "error"
        action_summary = (
            f"아직 매도 압력이 크거나 바닥 다지기가 끝나지 않았습니다({total_score}점){storm_penalty_note}. "
            f"관심 목록에 두고 20일선({fmt_price(sma20, currency)}) 안착과 수급 유입을 기다리시는 편이 안전합니다."
        )

    daily_trend_msg = (
        f"일봉은 **20일선({fmt_price(sma20, currency)}) 위 {streak}일째** (기울기 {slope_label})"
        if is_above_20
        else f"일봉은 **20일선({fmt_price(sma20, currency)}) 아래 {streak}일째** (기울기 {slope_label})"
    )
    ma200_pos = "위" if above_200 else "아래"
    ma200_msg = f", 장기 200일선({fmt_price(sma200, currency)}) **{ma200_pos}**" if pd.notna(sma200) else ""
    trend_detail = f"{weekly_desc} {daily_trend_msg}{ma200_msg}입니다."

    squeeze_msg = (
        " ⚡ **볼린저밴드 스퀴즈(최근 60일 하위 15% 응축)**가 감지되어 조만간 큰 방향성 분출 가능성이 높습니다."
        if is_bb_squeeze
        else ""
    )
    vol_detail = (
        f"하루 평균 변동폭(ATR)이 약 **±{atr_pct:.1f}%({fmt_price(atr14, currency)})**인 **{vol_grade}** 자산입니다. "
        f"현재가는 20일선 대비 **{disparity20:+.1f}%({atr_dist_20:+.1f} ATR)**, 52주 고점({fmt_price(high_52w, currency)}) 대비 **{dd_52w:+.1f}%** 위치입니다.{squeeze_msg}"
    )

    if is_choppy:
        adx_detail = f"ADX가 **{adx:.1f}(20 미만)**로 방향이 뚜렷하지 않은 **횡보장**입니다. 20일선 돌파·이탈 속임수가 잦으니 성급한 진입을 피하세요."
    elif adx_bull:
        adx_detail = f"ADX가 **{adx:.1f}**이고 상승 힘(+DI {plus_di:.0f})이 하락 힘(-DI {minus_di:.0f})을 앞서 **신뢰도 높은 상승 추세**가 살아 있습니다."
    else:
        adx_detail = f"ADX가 **{adx:.1f}**이고 하락 힘(-DI {minus_di:.0f})이 상승 힘(+DI {plus_di:.0f})보다 강해 **하락 압력이 아직 우세**합니다."

    zero_zone = "0선 위 강세권" if macd_above_zero else "0선 아래 반등 구간"
    zero_tag = "0선↑" if macd_above_zero else "0선↓"
    if macd_gc:
        macd_short = f"🟢 골든크로스 ({zero_tag})"
        macd_desc = f"MACD가 **{zero_zone}에서 골든크로스**를 만들었습니다."
    elif macd_dc:
        macd_short = "🔴 데드크로스"
        macd_desc = f"MACD가 **{zero_zone}에서 데드크로스**로 꺾였습니다."
    elif macd_bull:
        macd_short = f"시그널 상회 ({zero_tag})"
        macd_desc = f"MACD가 **{zero_zone}**에서 시그널선 위 탄력을 유지 중입니다."
    else:
        macd_short = f"시그널 하회 ({zero_tag})"
        macd_desc = f"MACD가 **{zero_zone}**에서 시그널선 아래에 있어 아직 탄력이 약합니다."
    align_desc = (
        "5·10일 단기선도 20일선 위 정배열 상태입니다."
        if short_aligned
        else "단기 이평선(5·10일)이 아직 완전히 정배열되지 않았습니다."
    )
    div_tail = f" {div_msg}" if div_msg else ""
    mom_detail = (
        f"RSI(14)는 **{rsi:.1f}**이며, {macd_desc} {align_desc}{div_tail}"
        if pd.notna(rsi)
        else f"{macd_desc} {align_desc}{div_tail}"
    )

    candle_note = ""
    if is_shooting_star:
        candle_note = " ⚠️ **긴 윗꼬리(고점 매물 출회)** 캔들이 나타나 단기 저항을 주의해야 합니다."
    elif is_hammer:
        candle_note = " 🟢 **긴 아래꼬리(저가 매수세 유입)** 캔들이 확인되었습니다."

    if vol_ratio is None:
        vol_short = "-"
        vol_supply_detail = f"거래량 데이터가 제공되지 않는 지수·자산이라 가격·변동성 지표 위주로 판독했습니다.{candle_note}"
    else:
        basis_tag = f" ({vol_basis})" if vol_basis and vol_basis != "마감 기준" else ""
        vol_short = f"{vol_ratio:.2f}x 🔥{basis_tag}" if vol_ratio >= 1.5 else f"{vol_ratio:.2f}x{basis_tag}"
        if is_heavy_dump:
            vol_supply_detail = f"⚠️ 거래량이 직전 20일 평균의 **{vol_ratio:.2f}배{basis_tag}**로 터지며 하락·매물 출회가 발생했습니다. 투매/고점 매도 압력 주의 구간입니다.{candle_note}"
        elif is_true_bull and vol_ratio >= 1.5:
            vol_supply_detail = f"거래량이 직전 20일 평균의 **{vol_ratio:.2f}배{basis_tag}**로 터지며 전일 대비 상승 양봉을 만들었습니다. 신뢰도 높은 매수세 유입 신호입니다.{candle_note}"
        elif vol_ratio >= 1.0:
            vol_supply_detail = f"거래량이 직전 20일 평균 수준(**{vol_ratio:.2f}배{basis_tag}**)으로 무난합니다.{candle_note}"
        else:
            vol_supply_detail = f"거래량이 평소보다 한산한 편(**{vol_ratio:.2f}배{basis_tag}**)이라 강한 수급 돌파로 보기는 이릅니다.{candle_note}"

    if pd.notna(rsi):
        if pd.notna(prev_rsi) and prev_rsi <= 50 < rsi:
            rsi_short = f"{rsi:.1f} (50 돌파)"
        elif rsi >= 70:
            rsi_short = f"{rsi:.1f} (과매수)"
        elif rsi <= 30:
            rsi_short = f"{rsi:.1f} (과매도)"
        elif rsi >= 50:
            rsi_short = f"{rsi:.1f} (강세)"
        else:
            rsi_short = f"{rsi:.1f} (약세)"
    else:
        rsi_short = "-"

    return {
        "symbol": symbol,
        "market": info["market"],
        "currency": currency,
        "is_krx": info["is_krx"],
        "is_jp": info["is_jp"],
        "is_crypto": info["is_crypto"],
        "is_upbit": info["is_upbit"],
        "last_date": last_date,
        "close": close,
        "price_str": fmt_price(close, currency),
        "chg_pct": chg_pct,
        "chg_str": f"{chg_pct:+.2f}%",
        "score": total_score,
        "verdict": verdict,
        "verdict_type": verdict_type,
        "action_summary": action_summary,
        "weekly_state": weekly_state,
        "weekly_short": weekly_short,
        "is_above_20": is_above_20,
        "ma20_short": ma20_short,
        "sma20": float(sma20) if pd.notna(sma20) else float("nan"),
        "sma60": float(sma60) if pd.notna(sma60) else float("nan"),
        "sma200": float(sma200) if pd.notna(sma200) else float("nan"),
        "bb_upper": bb_up,
        "is_bb_squeeze": is_bb_squeeze,
        "div_state": div_state,
        "disparity_str": f"{disparity20:+.1f}%",
        "slope_label": slope_label,
        "atr14": atr14,
        "atr_str": f"±{atr_pct:.1f}%",
        "vol_grade": vol_grade,
        "adx_short": adx_short,
        "adx_bear": adx_bear,
        "dd_52w_str": f"{dd_52w:+.1f}%",
        "rsi_short": rsi_short,
        "macd_short": macd_short,
        "macd_bull": macd_bull,
        "hist_improving": hist_improving,
        "overheated": overheated,
        "oversold": oversold,
        "is_heavy_dump": is_heavy_dump,
        "vol_ratio": vol_ratio,
        "vol_short": vol_short,
        "entry1_price": entry1_price,
        "entry1_note": entry1_note,
        "entry2_price": entry2_price,
        "entry2_note": entry2_note,
        "stop_price": stop_price,
        "stop_label": stop_label,
        "target_price": target_price,
        "target_note": target_note,
        "rr_badge": rr_badge,
        "high_60": high_60,
        "details": [
            ("🌊 주봉 + 일봉 2중 추세", trend_detail),
            ("📏 변동성(ATR) · 가격 위치 · 스퀴즈", vol_detail),
            ("🧭 추세 강도 · 횡보장 체크 (ADX)", adx_detail),
            ("⚡ 상승 탄력 (RSI · MACD · 다이버전스)", mom_detail),
            ("🔥 수급 · 거래량 · 캔들 패턴", vol_supply_detail),
        ],
        "is_leveraged": symbol in LEVERAGED_TICKERS,
        "is_long_term": is_long_term,
    }


def build_gemini_prompt(diag: dict, display_title: str, mode: str, holding: dict | None) -> str:
    cur = diag["currency"]
    lines = [
        f"[차트 검증 요청 · {mode}] {display_title} ({diag['last_date']} 기준 {diag['price_str']}, 전일비 {diag['chg_str']})",
        f"- 자동 차트 판정: {diag['verdict']} ({diag['score']}/100점)",
        f"- 주봉/일봉: {diag['weekly_short']} / 일봉 20일선 {fmt_price(diag['sma20'], cur)} ({diag['ma20_short']}, 이격 {diag['disparity_str']})",
        f"- 변동성/추세강도: ATR {diag['atr_str']} ({diag['vol_grade']}) / ADX {diag['adx_short']} / 52주 고점비 {diag['dd_52w_str']}",
        f"- 모멘텀/수급: RSI {diag['rsi_short']} / MACD {diag['macd_short']} / 거래량 {diag['vol_short']}",
        f"- 가격 계획: 1차 {fmt_price(diag['entry1_price'], cur)} / 2차 {fmt_price(diag['entry2_price'], cur)} / 목표 {fmt_price(diag['target_price'], cur)} / 경고선 {fmt_price(diag['stop_price'], cur)} (손익비 {diag['rr_badge']})",
    ]
    if holding:
        lines.append(
            f"- 내 보유 평단가: {fmt_price(holding['avg_price'], cur)} (손익 {holding['pnl_pct']:+.1f}%) / {holding['action_verdict']}"
        )
    lines.append("- 관심 이유: (여기에 왜 이 종목이 끌리는지 한 줄 적어주세요)")
    lines.append("-> 이 정밀 지표와 최신 뉴스·실적·리스크를 종합해서 지금 대응 전략을 솔직하게 판독해 줘.")
    return "\n".join(lines)


# ── 뉴스 · 신기술 · SEC 공시 함수 ─────────────────────────────
@st.cache_data(ttl=900)
def fetch_google_news(query: str, lang: str = "ko", limit: int = 12) -> list[dict]:
    encoded = urllib.parse.quote(query)
    url = (
        f"https://news.google.com/rss/search?q={encoded}&hl=ko&gl=KR&ceid=KR:ko"
        if lang == "ko"
        else f"https://news.google.com/rss/search?q={encoded}&hl=en-US&gl=US&ceid=US:en"
    )
    resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
    resp.raise_for_status()
    root = ET.fromstring(resp.content)
    items = []
    kst = datetime.timezone(datetime.timedelta(hours=9))
    for item in root.findall("./channel/item")[:limit]:
        pub_raw = (item.findtext("pubDate") or "").strip()
        pub_str = pub_raw
        if pub_raw:
            try:
                pub_str = email.utils.parsedate_to_datetime(pub_raw).astimezone(kst).strftime("%Y-%m-%d %H:%M")
            except Exception:
                pass
        items.append(
            {
                "title": (item.findtext("title") or "").strip(),
                "link": (item.findtext("link") or "").strip(),
                "date": pub_str,
                "source": (item.findtext("source") or "").strip(),
            }
        )
    return items


@st.cache_data(ttl=900)
def fetch_hacker_news(query: str, sort_by_date: bool = True, limit: int = 12) -> list[dict]:
    endpoint = "search_by_date" if sort_by_date else "search"
    url = f"https://hn.algolia.com/api/v1/{endpoint}?{urllib.parse.urlencode({'query': query, 'tags': 'story', 'hitsPerPage': limit})}"
    resp = requests.get(url, timeout=10)
    resp.raise_for_status()
    kst = datetime.timezone(datetime.timedelta(hours=9))
    results = []
    for h in resp.json().get("hits", []):
        created = h.get("created_at", "")
        date_str = created[:10]
        try:
            date_str = datetime.datetime.fromisoformat(created.replace("Z", "+00:00")).astimezone(kst).strftime("%Y-%m-%d %H:%M")
        except Exception:
            pass
        obj_id = h.get("objectID", "")
        results.append(
            {
                "title": h.get("title") or "(제목 없음)",
                "url": h.get("url") or f"https://news.ycombinator.com/item?id={obj_id}",
                "hn_url": f"https://news.ycombinator.com/item?id={obj_id}",
                "points": h.get("points") or 0,
                "comments": h.get("num_comments") or 0,
                "date": date_str,
            }
        )
    return results


@st.cache_data(ttl=86400)
def get_sec_ticker_map(user_agent: str) -> dict[str, dict]:
    resp = requests.get("https://www.sec.gov/files/company_tickers.json", headers={"User-Agent": user_agent}, timeout=12)
    resp.raise_for_status()
    return {
        str(e.get("ticker", "")).upper(): {"cik": str(e.get("cik_str", "")).zfill(10), "name": e.get("title", "")}
        for e in resp.json().values()
    }


@st.cache_data(ttl=1800)
def fetch_sec_filings(ticker: str, user_agent: str, limit: int = 80) -> tuple[str, str, pd.DataFrame]:
    ticker = ticker.strip().upper()
    tmap = get_sec_ticker_map(user_agent)
    if ticker not in tmap:
        return "", "", pd.DataFrame()
    cik = tmap[ticker]["cik"]
    company_name = tmap[ticker]["name"]
    resp = requests.get(f"https://data.sec.gov/submissions/CIK{cik}.json", headers={"User-Agent": user_agent}, timeout=12)
    resp.raise_for_status()
    recent = resp.json().get("filings", {}).get("recent", {})
    cik_int = int(cik)
    rows = []
    for form, fdate, acc, pdoc, desc in zip(
        recent.get("form", [])[:limit],
        recent.get("filingDate", [])[:limit],
        recent.get("accessionNumber", [])[:limit],
        recent.get("primaryDocument", [])[:limit],
        recent.get("primaryDocDescription", [])[:limit],
    ):
        acc_clean = acc.replace("-", "")
        doc_url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_clean}/{pdoc}" if pdoc else f"https://www.sec.gov/edgar/browse/?CIK={cik}"
        rows.append({"공시일": fdate, "양식": form, "핵심 내용": SEC_FORM_DESC.get(form, desc or "-"), "원문 링크": doc_url})
    return company_name, cik, pd.DataFrame(rows)


def render_clean_card(title: str, value: str, subtitle: str = ""):
    with st.container(border=True):
        st.caption(title)
        st.markdown(f"### {value}")
        if subtitle:
            st.caption(subtitle)


def render_market_weather_bar(weather: dict):
    """위줄 상태/설명 + 아래줄 전체 폭 지수·환율 배치 (숫자 '...' 잘림 방지)"""
    with st.container(border=True):
        st.markdown(f"**{weather['label']}** — {weather['desc']}")
        items = weather.get("items", {})
        if items:
            cols = st.columns(len(items))
            for col, (k, it) in zip(cols, items.items()):
                if it.get("is_fx"):
                    col.metric(it["title"], f"{it['close']:,.1f}원", f"{it['chg']:+.2f}%")
                elif k == "vix":
                    col.metric(it["title"], f"{it['close']:.2f}", f"{it['chg']:+.2f}%", delta_color="inverse")
                elif weather.get("kind") == "crypto":
                    above_txt = "20선↑" if it.get("above20") else "20선↓"
                    val_str = fmt_price(it["close"], it.get("currency", "KRW"))
                    col.metric(it["title"], val_str, f"{it['chg']:+.2f}% ({above_txt})")
                else:
                    above_txt = "20선↑" if it.get("above20") else "20선↓"
                    col.metric(it["title"], f"{it['close']:,.1f}", f"{it['chg']:+.2f}% ({above_txt})")


# ── 사이드바: 고정 관심 종목(일본) + 내 포트폴리오 + 차트 옵션 ──
today = datetime.date.today()

st.sidebar.markdown("### 📌 고정 관심 종목")
st.sidebar.caption("포트폴리오와 별도 고정")
for pin in PINNED_STOCKS:
    avg_p = get_avg_price(pin["symbol"])
    prefix = "🩹 " if avg_p > 0 else "🇯🇵 "
    st.sidebar.button(
        f"{prefix}{pin['short']}",
        key=f"sb_pin_{pin['symbol']}",
        on_click=open_diagnosis,
        args=(pin["symbol"], pin["label"]),
        type="secondary",
        width="stretch",
    )

st.sidebar.divider()
st.sidebar.markdown("### 💼 내 포트폴리오")
st.sidebar.caption("방문자별 독립 세션 모드" if IS_SHARED_WEB else "한·미·일·코인 추가 가능 (자동 저장)")

if st.sidebar.button("🔄 최신 데이터 새로고침", width="stretch"):
    st.cache_data.clear()
    st.rerun()

with st.sidebar.form("sb_add_form", clear_on_submit=True):
    sb_c1, sb_c2 = st.columns([3, 1])
    sb_input = sb_c1.text_input("빠른 종목 추가", placeholder="예: 삼성전자, 리플, NVDA", label_visibility="collapsed")
    sb_ok = sb_c2.form_submit_button("추가", width="stretch")
if sb_ok and sb_input.strip():
    found = search_all_assets(sb_input.strip())
    if found:
        top = found[0]
        if top["symbol"] in PINNED_SYMBOLS:
            open_diagnosis(top["symbol"], top["label"])
        else:
            add_specific_ticker(top["symbol"], top["label"])
        st.rerun()

if st.session_state["watchlist"]:
    for t in st.session_state["watchlist"]:
        lbl = get_display_label(t)
        short_lbl = lbl if len(lbl) <= 20 else lbl[:19] + "…"
        avg_p = get_avg_price(t)
        badge_prefix = "🩹 " if avg_p > 0 else "🩺 "
        r1, r2 = st.sidebar.columns([4, 1])
        r1.button(f"{badge_prefix}{short_lbl}", key=f"sb_open_{t}", on_click=open_diagnosis, args=(t, lbl), width="stretch")
        r2.button("✕", key=f"sb_del_{t}", on_click=remove_from_watchlist_cb, args=(t,), width="stretch")
else:
    st.sidebar.info("위 칸에 관심 종목이나 코인을 추가해 보세요.")

st.sidebar.divider()
with st.sidebar.expander("⚙️ 차트 세부 옵션 (필요할 때만 변경)", expanded=False):
    timeframe = st.radio("봉 주기", ["일봉", "주봉", "월봉"], horizontal=True)
    tf_cfg = TIMEFRAME_CONFIG[timeframe]
    default_start = today - datetime.timedelta(days=tf_cfg["default_days"])
    start_date = st.date_input("조회 시작일", value=default_start, max_value=today, key=f"start_{timeframe}")
    end_date = st.date_input("조회 종료일", value=today, max_value=today, key=f"end_{timeframe}")
    ma_type = st.radio("이동평균선 종류", ["SMA", "EMA"], horizontal=True)
    selected_mas = st.multiselect("이평선 기간", options=[5, 10, 20, 60, 120, 200, 240], default=[5, 20, 60, 200])
    color_theme = st.selectbox("캔들 색상", ["한국식 (상승 빨강 / 하락 파랑)", "해외식 (상승 초록 / 하락 빨강)"])
    use_log_scale = st.checkbox("가격 로그 스케일 (장투·코인용)", value=False)
    show_markers = st.checkbox("20일선 돌파/이탈 · 골든크로스 표시", value=True)
    show_plan_lines = st.checkbox("차트에 목표선 · 눌림목 · 경고선 표시", value=True)
    show_volume = st.checkbox("거래량 (20일 평균선 포함)", value=True)
    show_bb = st.checkbox("볼린저밴드 (20, 2)", value=True)
    show_rsi = st.checkbox("RSI (14)", value=True)
    show_macd = st.checkbox("MACD (12, 26, 9)", value=True)

if "한국식" in color_theme:
    up_color, down_color = "#E53935", "#1E88E5"
    hist_up_color, hist_down_color = "rgba(229, 57, 53, 0.45)", "rgba(30, 136, 229, 0.45)"
else:
    up_color, down_color = "#26A69A", "#EF5350"
    hist_up_color, hist_down_color = "rgba(38, 166, 154, 0.45)", "rgba(239, 83, 80, 0.45)"


# ── 메인 타이틀 + 제목 바로 아래 대형 통합 검색창 ──────────────
st.title("국장/미장/코인")

with st.form("unified_search_form", clear_on_submit=False):
    st.markdown("**🔍 종목 · 코인 통합 검색** — 한글 회사명, 코인명, 티커, 종목코드로 바로 진단")
    sc1, sc2 = st.columns([4.2, 1.1])
    search_q = sc1.text_input(
        "종목 검색",
        placeholder="예: 하모닉드라이브, 코닝, 엔비디아, 삼성전자, 비트코인, 리플, 6324.T, SOXL",
        label_visibility="collapsed",
    )
    submitted = sc2.form_submit_button("🔍 검색 · 진단", type="primary", width="stretch")

if submitted and search_q.strip():
    cands = search_all_assets(search_q.strip())
    st.session_state["search_candidates"] = cands
    if cands:
        top = cands[0]
        st.session_state["diag_symbol"] = top["symbol"]
        set_display_label(top["symbol"], top["label"])
        st.session_state["active_page"] = PAGES[0]
        st.rerun()
    else:
        st.warning(f"'{search_q}'에 해당하는 종목이나 코인을 찾지 못했습니다. 정확한 티커나 한글명을 입력해 보세요.")

if len(st.session_state["search_candidates"]) > 1:
    st.caption("비슷한 검색 결과 (원하는 종목/시장을 클릭하세요):")
    cands_show = st.session_state["search_candidates"][:6]
    ccols = st.columns(min(len(cands_show), 3))
    for idx, cand in enumerate(cands_show):
        ccols[idx % 3].button(
            f"{cand['badge']} · {cand['label']}",
            key=f"cand_pick_{idx}_{cand['symbol']}",
            on_click=open_diagnosis,
            args=(cand["symbol"], cand["label"]),
            width="stretch",
        )

# ── 상단 메뉴 & 스윙/장투 스위치 ──────────────────────────────
nav_col, mode_col = st.columns([3, 2])
with nav_col:
    active_page = st.radio("메뉴 선택", PAGES, horizontal=True, key="active_page", label_visibility="collapsed")
with mode_col:
    invest_mode = st.radio("투자 스타일", MODES, horizontal=True, key="invest_mode", label_visibility="collapsed")

st.divider()


# ==============================================================
# 페이지 1: 차트 정밀 진단 + 선택형 평단가 + 차트
# ==============================================================
if active_page == PAGES[0]:
    cur_symbol = st.session_state["diag_symbol"]
    cur_info = get_asset_info(cur_symbol)
    market_weather = fetch_market_weather(today, cur_info["market"])
    render_market_weather_bar(market_weather)

    symbol = st.session_state["diag_symbol"]
    display_title = get_display_label(symbol)
    asset_info = get_asset_info(symbol)

    t_left, t_right = st.columns([3, 1])
    with t_left:
        if asset_info["is_upbit"]:
            mkt_tag = "🪙 업비트 원화 코인"
        elif asset_info["is_crypto"]:
            mkt_tag = "🪙 달러 코인"
        elif asset_info["is_jp"]:
            mkt_tag = "🇯🇵 일본주식 (도쿄거래소)"
        elif asset_info["is_krx"]:
            mkt_tag = "🇰🇷 국내주식"
        else:
            mkt_tag = "🇺🇸 미국주식/ETF"
        st.markdown(f"### 📋 {display_title} `{mkt_tag}`")
    with t_right:
        if symbol in PINNED_SYMBOLS:
            st.caption("📌 고정 관심 종목 (별도 관리)")
        elif symbol not in st.session_state["watchlist"]:
            st.button("⭐ 내 포트폴리오에 추가", on_click=add_specific_ticker, args=(symbol, display_title), width="stretch")
        else:
            st.caption("✅ 포트폴리오 등록됨")

    with st.spinner(f"`{display_title}` 주봉·일봉·ATR·ADX·수급·손익비 정밀 판독 중..."):
        diag = diagnose_stock(symbol, today, mode=invest_mode, market_status=market_weather["status"])

    if "error" in diag:
        st.error(f"`{display_title}` 진단 실패: {diag['error']}")
    else:
        cur = diag["currency"]
        if cur == "KRW":
            unit_label = "원 (KRW)"
        elif cur == "JPY":
            unit_label = "엔 (JPY · ¥)"
        else:
            unit_label = "달러 ($)"

        saved_avg = get_avg_price(symbol)
        holding = analyze_holding(diag, saved_avg) if saved_avg > 0 else None

        banner_msg = (
            f"**{diag['verdict']}**  |  정밀 차트 점수: **{diag['score']} / 100점** (`{diag['last_date']}` 기준)\n\n"
            f"{diag['action_summary']}"
        )
        if diag["verdict_type"] == "success":
            st.success(banner_msg)
        elif diag["verdict_type"] == "warning":
            st.warning(banner_msg)
        else:
            st.error(banner_msg)

        if diag["is_leveraged"]:
            if diag["is_long_term"]:
                st.warning("⚠️ **레버리지 ETF 장투 주의:** 횡보·하락장에서 음의 복리 부담이 크므로 **⚡ 스윙 모드**로 기초자산 추세와 함께 보시는 것을 권장합니다.")
            else:
                st.info("💡 **레버리지 ETF 체크:** 변동성이 커서 속임수 돌파가 잦습니다. 기초자산(`^SOX`, `KRW-SOL` 등) 추세를 꼭 같이 확인하세요.")

        m1, m2, m3, m4 = st.columns(4)
        with m1:
            render_clean_card("최근 가격 (전일비)", diag["price_str"], f"{diag['chg_str']} · 52주 고점비 {diag['dd_52w_str']}")
        with m2:
            render_clean_card("주봉 / 일봉 20일선", diag["weekly_short"], f"일봉 {diag['ma20_short']} (이격 {diag['disparity_str']})")
        with m3:
            render_clean_card("변동성(ATR) · 추세강도(ADX)", diag["atr_str"], f"{diag['vol_grade']} · ADX {diag['adx_short']}")
        with m4:
            render_clean_card("RSI · MACD · 거래량", diag["rsi_short"], f"{diag['macd_short']} · 거래량 {diag['vol_short']}")

        st.markdown(f"#### 🎯 분할 진입 · 목표 저항 · 손익비 설계 (`예상 손익비 {diag['rr_badge']}`)")
        p1, p2, p3, p4 = st.columns(4)
        with p1:
            render_clean_card("① 1차 진입 고려가", fmt_price(diag["entry1_price"], cur), diag["entry1_note"])
        with p2:
            render_clean_card("② 2차 눌림목 대기가", fmt_price(diag["entry2_price"], cur), diag["entry2_note"])
        with p3:
            render_clean_card("③ 1차 목표 저항선", fmt_price(diag["target_price"], cur), diag["target_note"])
        with p4:
            render_clean_card(f"④ {diag['stop_label']}", fmt_price(diag["stop_price"], cur), "종가 이탈 시 추세 훼손 점검")

        st.markdown("#### 🗣️ 차트 핵심 판독")
        with st.container(border=True):
            for title, desc in diag["details"]:
                st.markdown(f"- **{title}:** {desc}")

        expander_title = (
            f"🩹 보유 평단가 대응 진단 (손익 {holding['pnl_pct']:+.1f}%)"
            if holding
            else "🩹 보유 평단가 대응 진단 (선택 입력 · 미보유 시 안 써도 됨)"
        )
        with st.expander(expander_title, expanded=bool(holding)):
            h1, h2, h3 = st.columns([2, 1, 1])
            if cur in ("KRW", "JPY"):
                step_val = 100.0 if diag["close"] >= 1000 else 1.0
                price_fmt = "%.4f" if diag["close"] < 1 else ("%.2f" if diag["close"] < 100 else "%.0f")
            else:
                step_val = 0.1
                price_fmt = "%.4f" if diag["close"] < 1 else "%.2f"

            avg_val = h1.number_input(
                f"내 평균 매수가 ({unit_label})",
                min_value=0.0,
                value=float(saved_avg),
                step=step_val,
                format=price_fmt,
                key=f"avg_input_{symbol}",
                label_visibility="collapsed",
            )
            if h2.button("💾 평단가 진단", type="primary", width="stretch"):
                set_avg_price(symbol, avg_val)
                st.rerun()
            if h3.button("초기화", width="stretch"):
                set_avg_price(symbol, 0.0)
                st.rerun()

            if holding:
                msg = f"**{holding['action_verdict']}**\n\n{holding['action_msg']}"
                if holding["action_type"] == "success":
                    st.success(msg)
                elif holding["action_type"] == "warning":
                    st.warning(msg)
                else:
                    st.error(msg)
                hc1, hc2, hc3, hc4 = st.columns(4)
                with hc1:
                    render_clean_card("내 평단가 / 손익", f"{holding['pnl_pct']:+.1f}%", f"평단 {fmt_price(holding['avg_price'], cur)}")
                with hc2:
                    if holding["is_loss"]:
                        render_clean_card("본전 필요 상승률", f"+{holding['needed_pct']:.1f}%", f"현재가 {diag['price_str']}")
                    else:
                        render_clean_card("현재 상태", "수익 구간 🎉", f"현재가 {diag['price_str']}")
                with hc3:
                    render_clean_card(holding["exit1_label"], fmt_price(holding["exit1"], cur), "차트 저항 참고")
                with hc4:
                    render_clean_card(holding["exit2_label"], fmt_price(holding["exit2"], cur), "핵심 기준선")
                st.caption(f"💡 {holding['sim_note']}")

        with st.expander("💬 AI 채팅창에 보내서 뉴스·재료까지 최종 검증받기 (클릭해 복사)"):
            st.caption("오른쪽 위 복사 아이콘을 눌러 채팅창에 붙여넣고, 관심 이유만 한 줄 적어서 보내세요.")
            st.code(build_gemini_prompt(diag, display_title, invest_mode, holding), language="text")

        # ── 프로급 정밀 차트 (Wilder RMA + 240봉 워밍업 + 휴장일 갭 제거 + 한글 날짜) ──
        st.divider()
        log_suffix = " · 로그 스케일" if use_log_scale else ""
        st.markdown(f"#### 📊 {display_title} 차트 ({timeframe}{log_suffix})")

        if start_date >= end_date:
            st.error("조회 시작일은 종료일보다 이전이어야 합니다.")
        else:
            buffer_bars = max(selected_mas + [200]) + 40 if selected_mas else 240
            if asset_info["is_upbit"] and timeframe != "일봉":
                ohlcv_df = load_upbit_candles(symbol, timeframe=timeframe, bars=200)
            else:
                buffer_days = int(buffer_bars * tf_cfg["days_per_bar"]) + tf_cfg["pad_days"]
                fetch_start = max(start_date - datetime.timedelta(days=buffer_days), datetime.date(1990, 1, 1))
                raw_df = load_stock_data(symbol, fetch_start, end_date)
                ohlcv_df = resample_ohlcv(raw_df, timeframe) if not raw_df.empty else pd.DataFrame()

            if not ohlcv_df.empty:
                ohlcv_df = ohlcv_df.copy()
                ohlcv_df["_MA20_REF"] = (
                    ohlcv_df["Close"].rolling(20).mean()
                    if ma_type == "SMA"
                    else ohlcv_df["Close"].ewm(span=20, adjust=False).mean()
                )
                ma_cols = []
                for w in sorted(selected_mas):
                    col_name = f"{ma_type}{w}"
                    ohlcv_df[col_name] = (
                        ohlcv_df["Close"].rolling(w).mean()
                        if ma_type == "SMA"
                        else ohlcv_df["Close"].ewm(span=w, adjust=False).mean()
                    )
                    ma_cols.append((w, col_name))

                if "Volume" in ohlcv_df.columns and ohlcv_df["Volume"].notna().any():
                    ohlcv_df["VOL_MA20"] = ohlcv_df["Volume"].rolling(20).mean()
                if show_bb:
                    bb_mid = ohlcv_df["Close"].rolling(20).mean()
                    bb_s = ohlcv_df["Close"].rolling(20).std(ddof=0)
                    ohlcv_df["BB_Upper"] = bb_mid + 2.0 * bb_s
                    ohlcv_df["BB_Lower"] = bb_mid - 2.0 * bb_s
                if show_rsi:
                    ohlcv_df["RSI14"] = calc_rsi(ohlcv_df["Close"], 14)
                if show_macd:
                    ohlcv_df["MACD"], ohlcv_df["MACD_Signal"], ohlcv_df["MACD_Hist"] = calc_macd(ohlcv_df["Close"], 12, 26, 9)

                df = ohlcv_df.loc[pd.Timestamp(start_date):pd.Timestamp(end_date)].copy()
                if not df.empty:
                    has_vol = "Volume" in df.columns and df["Volume"].notna().any() and df["Volume"].sum() > 0
                    show_vol_panel = has_vol and show_volume

                    panels = ["price"]
                    if show_vol_panel:
                        panels.append("volume")
                    if show_rsi:
                        panels.append("rsi")
                    if show_macd:
                        panels.append("macd")

                    w_map = {
                        "price": 0.50 if len(panels) >= 3 else (0.72 if len(panels) == 2 else 1.0),
                        "volume": 0.14 if len(panels) >= 3 else 0.28,
                        "rsi": 0.18 if len(panels) >= 3 else 0.28,
                        "macd": 0.18 if len(panels) >= 3 else 0.28,
                    }
                    raw_h = [w_map[p] for p in panels]
                    row_heights = [h / sum(raw_h) for h in raw_h]
                    p_row = {p: i + 1 for i, p in enumerate(panels)}
                    fig_h = {1: 480, 2: 620, 3: 760, 4: 880}[len(panels)]

                    fig = make_subplots(
                        rows=len(panels), cols=1, shared_xaxes=True,
                        vertical_spacing=0.035, row_heights=row_heights,
                    )
                    fig.add_trace(
                        go.Candlestick(
                            x=df.index, open=df["Open"], high=df["High"], low=df["Low"], close=df["Close"],
                            name="캔들",
                            increasing=dict(line=dict(color=up_color, width=1.1), fillcolor=up_color),
                            decreasing=dict(line=dict(color=down_color, width=1.1), fillcolor=down_color),
                        ),
                        row=p_row["price"], col=1,
                    )
                    if show_bb:
                        fig.add_trace(
                            go.Scatter(
                                x=df.index, y=df["BB_Upper"], mode="lines", name="BB(20,2)",
                                legendgroup="BB", line=dict(color="rgba(100,149,237,0.7)", width=1),
                            ),
                            row=p_row["price"], col=1,
                        )
                        fig.add_trace(
                            go.Scatter(
                                x=df.index, y=df["BB_Lower"], mode="lines", name="BB하단",
                                legendgroup="BB", showlegend=False,
                                line=dict(color="rgba(100,149,237,0.7)", width=1),
                                fill="tonexty", fillcolor="rgba(100,149,237,0.08)",
                            ),
                            row=p_row["price"], col=1,
                        )
                    for w, col_name in ma_cols:
                        fig.add_trace(
                            go.Scatter(
                                x=df.index, y=df[col_name], mode="lines", name=f"{ma_type}{w}",
                                line=dict(color=MA_COLORS.get(w, "#333"), width=1.6),
                            ),
                            row=p_row["price"], col=1,
                        )

                    if show_plan_lines:
                        vis_min = float(df["Low"].min())
                        vis_max = float(df["High"].max())
                        plan_specs = [
                            (saved_avg if saved_avg > 0 else None, "dashdot", "#7B1FA2", 1.8, f"내 평단가 {fmt_price(saved_avg, cur)}", "top left"),
                            (diag["target_price"], "dot", "#1565C0", 1.3, f"목표 저항 {fmt_price(diag['target_price'], cur)}", "top right"),
                            (diag["entry2_price"], "dot", "#00897B", 1.3, f"2차 눌림목 {fmt_price(diag['entry2_price'], cur)}", "bottom left"),
                            (diag["stop_price"], "dash", "#E53935", 1.3, f"경고선 {fmt_price(diag['stop_price'], cur)}", "bottom right"),
                        ]
                        for lvl, dash_s, col_hex, lw, label_txt, pos in plan_specs:
                            if lvl is not None and pd.notna(lvl) and (vis_min * 0.55 <= lvl <= vis_max * 1.65):
                                fig.add_hline(
                                    y=lvl, line_dash=dash_s, line_color=col_hex, line_width=lw,
                                    annotation_text=label_txt,
                                    annotation_position=pos,
                                    annotation_bgcolor="rgba(255,255,255,0.82)",
                                    annotation_font=dict(size=11, color=col_hex),
                                    row=p_row["price"], col=1,
                                )

                    if show_markers:
                        pc, pm = df["Close"].shift(1), df["_MA20_REF"].shift(1)
                        up_df = df[(pc <= pm) & (df["Close"] > df["_MA20_REF"])]
                        dn_df = df[(pc >= pm) & (df["Close"] < df["_MA20_REF"])]
                        if not up_df.empty:
                            fig.add_trace(
                                go.Scatter(
                                    x=up_df.index, y=up_df["Low"] * 0.985, mode="markers", name="20선 돌파 ▲",
                                    marker=dict(symbol="triangle-up", size=10, color="#00C853"),
                                ),
                                row=p_row["price"], col=1,
                            )
                        if not dn_df.empty:
                            fig.add_trace(
                                go.Scatter(
                                    x=dn_df.index, y=dn_df["High"] * 1.015, mode="markers", name="20선 이탈 ▼",
                                    marker=dict(symbol="triangle-down", size=10, color="#D50000"),
                                ),
                                row=p_row["price"], col=1,
                            )

                    if show_vol_panel:
                        v_colors = [up_color if c >= o else down_color for o, c in zip(df["Open"], df["Close"])]
                        fig.add_trace(
                            go.Bar(x=df.index, y=df["Volume"], name="거래량", marker_color=v_colors, opacity=0.55),
                            row=p_row["volume"], col=1,
                        )
                        if "VOL_MA20" in df.columns:
                            fig.add_trace(
                                go.Scatter(
                                    x=df.index, y=df["VOL_MA20"], mode="lines", name="거래량 MA20",
                                    line=dict(color="#455A64", width=1.2),
                                ),
                                row=p_row["volume"], col=1,
                            )

                    if show_rsi:
                        r_row = p_row["rsi"]
                        fig.add_hrect(y0=30, y1=70, fillcolor="rgba(126,87,194,0.05)", line_width=0, row=r_row, col=1)
                        fig.add_hline(y=70, line_dash="dash", line_color="rgba(229,57,53,0.6)", line_width=1, row=r_row, col=1)
                        fig.add_hline(y=50, line_dash="dot", line_color="rgba(120,144,156,0.6)", line_width=1, row=r_row, col=1)
                        fig.add_hline(y=30, line_dash="dash", line_color="rgba(30,136,229,0.6)", line_width=1, row=r_row, col=1)
                        fig.add_trace(
                            go.Scatter(x=df.index, y=df["RSI14"], mode="lines", name="RSI(14)", line=dict(color="#7E57C2", width=1.6)),
                            row=r_row, col=1,
                        )

                    if show_macd:
                        m_row = p_row["macd"]
                        h_colors = [hist_up_color if pd.notna(v) and v >= 0 else hist_down_color for v in df["MACD_Hist"]]
                        fig.add_hline(y=0, line_color="rgba(120,144,156,0.6)", line_width=1, row=m_row, col=1)
                        fig.add_trace(go.Bar(x=df.index, y=df["MACD_Hist"], name="MACD Hist", marker_color=h_colors), row=m_row, col=1)
                        fig.add_trace(go.Scatter(x=df.index, y=df["MACD"], mode="lines", name="MACD", line=dict(color="#212121", width=1.5)), row=m_row, col=1)
                        fig.add_trace(go.Scatter(x=df.index, y=df["MACD_Signal"], mode="lines", name="Signal", line=dict(color="#FB8C00", width=1.5)), row=m_row, col=1)
                        if show_markers:
                            gc = df[(df["MACD"].shift(1) <= df["MACD_Signal"].shift(1)) & (df["MACD"] > df["MACD_Signal"])]
                            if not gc.empty:
                                fig.add_trace(
                                    go.Scatter(
                                        x=gc.index, y=gc["MACD"], mode="markers", name="골든크로스 ★",
                                        marker=dict(symbol="star", size=10, color="#FFD600", line=dict(color="#212121", width=0.8)),
                                    ),
                                    row=m_row, col=1,
                                )

                    max_p = float(df["High"].max())
                    if cur in ("KRW", "JPY"):
                        y_fmt = ",.0f" if max_p >= 100 else (",.2f" if max_p >= 1 else ",.4f")
                    else:
                        y_fmt = ",.2f" if max_p >= 1 else ",.4f"

                    if cur == "KRW":
                        price_y_title = "가격 (원)"
                    elif cur == "JPY":
                        price_y_title = "가격 (엔 · ¥)"
                    else:
                        price_y_title = "가격 ($)"

                    fig.update_layout(
                        height=fig_h,
                        hovermode="x unified",
                        template="plotly_white",
                        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1),
                        margin=dict(l=55, r=20, t=40, b=30),
                    )
                    x_kw = dict(
                        rangeslider_visible=False,
                        showspikes=True,
                        spikemode="across",
                        spikesnap="cursor",
                        spikethickness=1,
                        spikecolor="#9E9E9E",
                        spikedash="dot",
                        hoverformat="%Y년 %m월 %d일",
                        tickformatstops=[
                            dict(dtickrange=[None, 86400000 * 14], value="%m월 %d일"),
                            dict(dtickrange=[86400000 * 14, "M11"], value="%y년 %m월"),
                            dict(dtickrange=["M11", None], value="%Y년"),
                        ],
                    )
                    if timeframe == "일봉" and not diag["is_crypto"] and len(df) >= 5:
                        all_bdays = pd.date_range(df.index.min(), df.index.max(), freq="B")
                        holidays = all_bdays.difference(df.index)
                        rb = [dict(bounds=["sat", "mon"])]
                        if len(holidays) > 0:
                            rb.append(dict(values=holidays.strftime("%Y-%m-%d").tolist()))
                        x_kw["rangebreaks"] = rb

                    fig.update_xaxes(**x_kw)
                    fig.update_yaxes(
                        title_text=price_y_title,
                        tickformat=y_fmt,
                        type="log" if use_log_scale else "linear",
                        row=p_row["price"], col=1,
                    )
                    if show_vol_panel:
                        fig.update_yaxes(title_text="거래량", tickformat=",.0f", row=p_row["volume"], col=1)
                    if show_rsi:
                        fig.update_yaxes(title_text="RSI(14)", range=[0, 100], tickvals=[0, 30, 50, 70, 100], row=p_row["rsi"], col=1)
                    if show_macd:
                        fig.update_yaxes(title_text="MACD", tickformat=y_fmt, row=p_row["macd"], col=1)

                    st.plotly_chart(fig, width="stretch", config={"displaylogo": False})


# ==============================================================
# 페이지 2: 포트폴리오 신호판 (고정 일본주 별도 + 포트폴리오)
# ==============================================================
elif active_page == PAGES[1]:
    weather_choice = st.radio("시장 날씨 기준", ["🇺🇸 미국장", "🇰🇷 국내장", "🇯🇵 일본장", "🪙 코인장"], horizontal=True)
    if "미국" in weather_choice:
        w_kind = "us"
    elif "국내" in weather_choice:
        w_kind = "krx"
    elif "일본" in weather_choice:
        w_kind = "jp"
    else:
        w_kind = "crypto"
    render_market_weather_bar(fetch_market_weather(today, w_kind))

    w_cache = {}

    def _get_mstatus(sym: str) -> str:
        mk = get_asset_info(sym)["market"]
        if mk not in w_cache:
            w_cache[mk] = fetch_market_weather(today, mk)["status"]
        return w_cache[mk]

    st.markdown(f"#### 📌 고정 관심 종목 (포트폴리오 별도 · {invest_mode})")
    for pin in PINNED_STOCKS:
        p_sym = pin["symbol"]
        with st.spinner(f"`{pin['label']}` 실시간 정밀 판독 중..."):
            pr = diagnose_stock(p_sym, today, mode=invest_mode, market_status=_get_mstatus(p_sym))
        if "error" in pr:
            st.warning(f"{pin['label']} 조회 실패: {pr['error']}")
        else:
            p_avg = get_avg_price(p_sym)
            p_hold = analyze_holding(pr, p_avg) if p_avg > 0 else None
            with st.container(border=True):
                pc1, pc2, pc3, pc4, pc5 = st.columns([1.8, 1.1, 1.5, 1.6, 1.1])
                with pc1:
                    st.markdown(f"**🇯🇵 {pin['label']}**")
                    st.markdown(f"{pr['verdict']} · **{pr['score']}점**")
                with pc2:
                    st.metric(pr["price_str"], pr["chg_str"])
                with pc3:
                    st.caption("주봉 / 일봉 20선")
                    st.markdown(f"{pr['weekly_short']} / {pr['ma20_short']}")
                with pc4:
                    if p_hold:
                        st.caption(f"내 평단 {fmt_price(p_hold['avg_price'], pr['currency'])}")
                        st.markdown(f"🩹 **{p_hold['pnl_pct']:+.1f}%** · {p_hold['action_verdict']}")
                    else:
                        st.caption(f"1차 목표 {fmt_price(pr['target_price'], pr['currency'])} · 2차 {fmt_price(pr['entry2_price'], pr['currency'])}")
                        st.markdown(f"ATR {pr['atr_str']} | 손익비 {pr['rr_badge']}")
                with pc5:
                    st.button(
                        "🩺 상세 진단",
                        key=f"pin_jump_{p_sym}",
                        on_click=open_diagnosis,
                        args=(p_sym, pin["label"]),
                        type="primary",
                        width="stretch",
                    )

    st.divider()
    st.markdown(f"#### 💼 내 포트폴리오 일괄 검진 ({invest_mode})")
    watchlist = st.session_state["watchlist"]
    if not watchlist:
        st.info("왼쪽 사이드바에서 관심 종목이나 코인을 먼저 추가해 주세요.")
    else:
        results = []
        with st.spinner("포트폴리오 전 종목(주식·코인)을 정밀 판독하는 중..."):
            for t in watchlist:
                r = diagnose_stock(t, today, mode=invest_mode, market_status=_get_mstatus(t))
                if "error" not in r:
                    avg_p = get_avg_price(t)
                    r["holding"] = analyze_holding(r, avg_p) if avg_p > 0 else None
                    r["display_label"] = get_display_label(t)
                results.append(r)

        valid = [r for r in results if "error" not in r]
        failed = [r for r in results if "error" in r]

        if valid:
            for i in range(0, len(valid), 4):
                chunk = valid[i:i + 4]
                cols = st.columns(len(chunk))
                for col, r in zip(cols, chunk):
                    with col:
                        with st.container(border=True):
                            st.markdown(f"**{r['display_label']}** · **{r['score']}점**")
                            st.markdown(f"{r['verdict']}")
                            st.metric(r["price_str"], r["chg_str"])
                            if r["holding"]:
                                h = r["holding"]
                                st.markdown(f"🩹 **내 손익 `{h['pnl_pct']:+.1f}%`** · {h['action_verdict']}")
                            else:
                                st.caption(f"{r['weekly_short']} | 손익비 {r['rr_badge']}")
                            st.caption(f"ATR {r['atr_str']} | 2차 대기 {fmt_price(r['entry2_price'], r['currency'])}")
                            st.button(
                                "🩺 상세 진단 보기",
                                key=f"jump_diag_{r['symbol']}",
                                on_click=open_diagnosis,
                                args=(r["symbol"], r["display_label"]),
                                width="stretch",
                            )

            st.divider()
            table_rows = []
            for r in valid:
                h = r["holding"]
                table_rows.append(
                    {
                        "종목": r["display_label"],
                        "기준일": r["last_date"],
                        "종가": r["price_str"],
                        "등락률": r["chg_str"],
                        "차트 판정": r["verdict"],
                        "점수": f"{r['score']}점",
                        "주봉": r["weekly_short"],
                        "일봉 20선": r["ma20_short"],
                        "1차 목표가": fmt_price(r["target_price"], r["currency"]),
                        "2차 눌림목": fmt_price(r["entry2_price"], r["currency"]),
                        "손익비": r["rr_badge"],
                        "내 손익률": f"{h['pnl_pct']:+.1f}%" if h else "-",
                    }
                )
            st.dataframe(pd.DataFrame(table_rows), width="stretch", hide_index=True)

        if failed:
            st.warning("조회 실패 종목: " + ", ".join(r["symbol"] for r in failed))


# ==============================================================
# 페이지 3: 뉴스 · 신기술 레이더
# ==============================================================
elif active_page == PAGES[2]:
    cur_sym = st.session_state["diag_symbol"]
    cur_lbl = get_display_label(cur_sym)
    clean_name = cur_lbl.split("(")[0].strip() if "(" in cur_lbl else cur_sym.replace("^", "").replace("KRW-", "").replace("-USD", "").replace(".T", "")
    clean_en = cur_sym.replace("^", "").replace("KRW-", "").replace("-USD", "").replace(".T", "")

    st.subheader("종목 · 코인 뉴스 & 글로벌 신기술 레이더")

    n_col1, n_col2, n_col3 = st.columns([2, 1, 1])
    mode_options = [f"현재 진단 종목 ({cur_lbl})"] + list(NEWS_PRESETS.keys()) + ["직접 검색"]
    preset_choice = n_col1.selectbox("검색 대상", mode_options)
    news_lang = n_col2.radio("뉴스 언어", ["한국어", "영어 (미국 현지)"], horizontal=True)
    hn_sort = n_col3.radio("신기술 정렬", ["최신순", "인기순"], horizontal=True)

    if preset_choice == mode_options[0]:
        news_query = f"{clean_name} OR {clean_en}" if news_lang == "한국어" else f"{clean_en} stock OR crypto news"
        hn_query = clean_name if all(ord(c) < 128 for c in clean_name) else clean_en
    elif preset_choice == "직접 검색":
        custom_kw = st.text_input("검색 키워드 입력", value=clean_name)
        news_query = custom_kw.strip()
        hn_query = custom_kw.strip()
    else:
        news_query = NEWS_PRESETS[preset_choice]["ko" if news_lang == "한국어" else "en"]
        hn_query = NEWS_PRESETS[preset_choice]["hn"]

    left_news, right_hn = st.columns(2)
    with left_news:
        st.markdown("#### 📰 Google 최신 뉴스")
        if news_query:
            try:
                with st.spinner("뉴스 불러오는 중..."):
                    articles = fetch_google_news(news_query, "ko" if news_lang == "한국어" else "en", limit=12)
                if not articles:
                    st.info("검색된 뉴스가 없습니다.")
                for art in articles:
                    with st.container(border=True):
                        st.markdown(f"**[{art['title']}]({art['link']})**")
                        st.caption(f"{art['source']} · {art['date']}")
            except Exception as e:
                st.error(f"뉴스 조회 실패: {e}")

    with right_hn:
        st.markdown("#### 🔬 Hacker News 신기술 · 개발자 동향")
        if hn_query:
            try:
                with st.spinner("신기술 동향 불러오는 중..."):
                    hn_posts = fetch_hacker_news(hn_query, sort_by_date=(hn_sort == "최신순"), limit=12)
                if not hn_posts:
                    st.info("관련 기술 게시글이 없습니다. 영문 키워드나 티커로 검색해 보세요.")
                for post in hn_posts:
                    with st.container(border=True):
                        st.markdown(f"**[{post['title']}]({post['url']})**")
                        st.caption(f"👍 {post['points']}점 · 💬 댓글 {post['comments']}개 · {post['date']} · [토론 보기]({post['hn_url']})")
            except Exception as e:
                st.error(f"Hacker News 조회 실패: {e}")


# ==============================================================
# 페이지 4: SEC 공시 (미국 개별주)
# ==============================================================
elif active_page == PAGES[3]:
    st.subheader("미국 기업 SEC EDGAR 공시 자동 조회")
    st.caption("미국 개별 상장사(예: GLW, NVDA, PLTR, AAPL)의 내부자 매매(Form 4), 매도 예정(Form 144), 수시공시(8-K), 실적(10-Q/10-K)을 확인합니다.")

    cur_sym = st.session_state["diag_symbol"]
    default_sec = cur_sym if (cur_sym.isalpha() and cur_sym not in LEVERAGED_TICKERS) else "GLW"

    s_col1, s_col2 = st.columns([1, 2])
    sec_ticker = s_col1.text_input("미국 개별주 티커 입력", value=default_sec).strip().upper()
    selected_forms = s_col2.multiselect(
        "공시 양식 필터 (비워두면 전체)",
        options=["4", "144", "8-K", "10-Q", "10-K", "SC 13G", "SC 13D"],
        default=["4", "144", "8-K", "10-Q", "10-K"],
    )

    sec_user_agent = "PersonalStockDashboard/1.0 (investor.dashboard@example.com)"
    if sec_ticker:
        try:
            with st.spinner(f"`{sec_ticker}` SEC 공시 조회 중..."):
                comp_name, cik_num, filings_df = fetch_sec_filings(sec_ticker, sec_user_agent)

            if filings_df.empty:
                st.warning(f"`{sec_ticker}` 공시를 찾지 못했습니다. 코인·국내주·일본주·ETF가 아닌 미국 개별 상장사 티커(예: GLW, NVDA, TSLA)로 조회해 주세요.")
            else:
                st.success(f"**{comp_name}** (티커: `{sec_ticker}` / CIK: `{cik_num}`)")
                filtered = filings_df[filings_df["양식"].isin(selected_forms)] if selected_forms else filings_df
                if filtered.empty:
                    st.info("선택한 공시 양식에 해당하는 최근 내역이 없습니다.")
                else:
                    st.dataframe(
                        filtered,
                        width="stretch",
                        hide_index=True,
                        column_config={"원문 링크": st.column_config.LinkColumn("원문 링크", display_text="SEC 원문 열기")},
                    )
        except Exception as e:
            st.error(f"SEC EDGAR 조회 오류: {e}")