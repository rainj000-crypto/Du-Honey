import datetime as dt
import html
import json
import math
import re
import time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import quote

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
import streamlit.components.v1 as components
from plotly.subplots import make_subplots

try:
    import FinanceDataReader as fdr
except Exception:
    fdr = None

# ==============================================================================
# 1. 기본 설정 · 상수
# ==============================================================================
st.set_page_config(
    page_title="국장/미장/코인 · 차트 정밀 진단",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    )
}
SEC_HEADERS = {"User-Agent": "DuHoneyChartDashboard/4.0 contact@example.com"}

BASE_DIR = Path(__file__).resolve().parent
WATCHLIST_PATH = BASE_DIR / "watchlist.json"
HOLDINGS_PATH = BASE_DIR / "holdings.json"

DEFAULT_FIXED_WATCHLIST = [
    {"symbol": "6324.T", "label": "하모닉 드라이브", "market": "JP"},
]
DEFAULT_PORTFOLIO = [
    {"symbol": "SOXL", "label": "SOXL (반도체 3배 레버리지)", "market": "US"},
    {"symbol": "GLW", "label": "코닝 (GLW)", "market": "US"},
    {"symbol": "SOLT", "label": "SOLT (솔라나 2배 ETF)", "market": "US"},
    {"symbol": "KRW-SOL", "label": "솔라나 (KRW-SOL)", "market": "COIN"},
]

LEVERAGE_MAP = {
    "SOXL": ("^SOX", "필라델피아 반도체지수 (^SOX)"),
    "SOXS": ("^SOX", "필라델피아 반도체지수 (^SOX)"),
    "TQQQ": ("^IXIC", "나스닥 종합 (^IXIC)"),
    "SQQQ": ("^IXIC", "나스닥 종합 (^IXIC)"),
    "SOLT": ("KRW-SOL", "솔라나 현물 (KRW-SOL)"),
    "SOLZ": ("KRW-SOL", "솔라나 현물 (KRW-SOL)"),
    "NVDL": ("NVDA", "엔비디아 (NVDA)"),
    "NVDS": ("NVDA", "엔비디아 (NVDA)"),
    "TSLL": ("TSLA", "테슬라 (TSLA)"),
    "TSLQ": ("TSLA", "테슬라 (TSLA)"),
    "CONL": ("COIN", "코인베이스 (COIN)"),
    "MSTX": ("MSTR", "마이크로스트래티지 (MSTR)"),
    "UPRO": ("^GSPC", "S&P 500 (^GSPC)"),
    "SPXL": ("^GSPC", "S&P 500 (^GSPC)"),
    "SPXS": ("^GSPC", "S&P 500 (^GSPC)"),
    "BOIL": ("NG=F", "천연가스 선물 (NG=F)"),
    "KOLD": ("NG=F", "천연가스 선물 (NG=F)"),
    "TMF": ("^TNX", "미 10년물 금리 (^TNX)"),
}
INVERSE_ETFS = {"SOXS", "SQQQ", "SOLZ", "NVDS", "TSLQ", "SPXS", "KOLD"}

TICKER_ALIASES = {
    "하모닉드라이브": ("6324.T", "하모닉 드라이브", "JP"),
    "하모닉 드라이브": ("6324.T", "하모닉 드라이브", "JP"),
    "하모닉": ("6324.T", "하모닉 드라이브", "JP"),
    "6324": ("6324.T", "하모닉 드라이브", "JP"),
    "6324.T": ("6324.T", "하모닉 드라이브", "JP"),
    "코닝": ("GLW", "코닝 (GLW)", "US"),
    "GLW": ("GLW", "코닝 (GLW)", "US"),
    "엔비디아": ("NVDA", "엔비디아 (NVDA)", "US"),
    "NVDA": ("NVDA", "엔비디아 (NVDA)", "US"),
    "테슬라": ("TSLA", "테슬라 (TSLA)", "US"),
    "TSLA": ("TSLA", "테슬라 (TSLA)", "US"),
    "애플": ("AAPL", "애플 (AAPL)", "US"),
    "AAPL": ("AAPL", "애플 (AAPL)", "US"),
    "마이크로소프트": ("MSFT", "마이크로소프트 (MSFT)", "US"),
    "마소": ("MSFT", "마이크로소프트 (MSFT)", "US"),
    "MSFT": ("MSFT", "마이크로소프트 (MSFT)", "US"),
    "팔란티어": ("PLTR", "팔란티어 (PLTR)", "US"),
    "PLTR": ("PLTR", "팔란티어 (PLTR)", "US"),
    "브로드컴": ("AVGO", "브로드컴 (AVGO)", "US"),
    "AVGO": ("AVGO", "브로드컴 (AVGO)", "US"),
    "마이크론": ("MU", "마이크론 (MU)", "US"),
    "MU": ("MU", "마이크론 (MU)", "US"),
    "AMD": ("AMD", "AMD (AMD)", "US"),
    "에이엠디": ("AMD", "AMD (AMD)", "US"),
    "메타": ("META", "메타 (META)", "US"),
    "META": ("META", "메타 (META)", "US"),
    "구글": ("GOOGL", "알파벳 (GOOGL)", "US"),
    "알파벳": ("GOOGL", "알파벳 (GOOGL)", "US"),
    "아마존": ("AMZN", "아마존 (AMZN)", "US"),
    "코인베이스": ("COIN", "코인베이스 (COIN)", "US"),
    "SOXL": ("SOXL", "SOXL (반도체 3배 레버리지)", "US"),
    "쏙슬": ("SOXL", "SOXL (반도체 3배 레버리지)", "US"),
    "SOXS": ("SOXS", "SOXS (반도체 인버스 3배)", "US"),
    "SOLT": ("SOLT", "SOLT (솔라나 2배 ETF)", "US"),
    "TQQQ": ("TQQQ", "TQQQ (나스닥100 3배)", "US"),
    "SQQQ": ("SQQQ", "SQQQ (나스닥100 인버스 3배)", "US"),
    "삼성전자": ("005930", "삼성전자", "KR"),
    "삼전": ("005930", "삼성전자", "KR"),
    "SK하이닉스": ("000660", "SK하이닉스", "KR"),
    "하이닉스": ("000660", "SK하이닉스", "KR"),
    "현대차": ("005380", "현대차", "KR"),
    "기아": ("000270", "기아", "KR"),
    "네이버": ("035420", "NAVER", "KR"),
    "NAVER": ("035420", "NAVER", "KR"),
    "카카오": ("035720", "카카오", "KR"),
    "비트코인": ("KRW-BTC", "비트코인 (KRW-BTC)", "COIN"),
    "비트": ("KRW-BTC", "비트코인 (KRW-BTC)", "COIN"),
    "BTC": ("KRW-BTC", "비트코인 (KRW-BTC)", "COIN"),
    "KRW-BTC": ("KRW-BTC", "비트코인 (KRW-BTC)", "COIN"),
    "이더리움": ("KRW-ETH", "이더리움 (KRW-ETH)", "COIN"),
    "이더": ("KRW-ETH", "이더리움 (KRW-ETH)", "COIN"),
    "ETH": ("KRW-ETH", "이더리움 (KRW-ETH)", "COIN"),
    "리플": ("KRW-XRP", "리플 (KRW-XRP)", "COIN"),
    "XRP": ("KRW-XRP", "리플 (KRW-XRP)", "COIN"),
    "솔라나": ("KRW-SOL", "솔라나 (KRW-SOL)", "COIN"),
    "SOL": ("KRW-SOL", "솔라나 (KRW-SOL)", "COIN"),
    "KRW-SOL": ("KRW-SOL", "솔라나 (KRW-SOL)", "COIN"),
    "도지코인": ("KRW-DOGE", "도지코인 (KRW-DOGE)", "COIN"),
    "도지": ("KRW-DOGE", "도지코인 (KRW-DOGE)", "COIN"),
    "DOGE": ("KRW-DOGE", "도지코인 (KRW-DOGE)", "COIN"),
    "에이다": ("KRW-ADA", "에이다 (KRW-ADA)", "COIN"),
    "수이": ("KRW-SUI", "수이 (KRW-SUI)", "COIN"),
    "필라델피아반도체": ("^SOX", "필라델피아 반도체지수 (^SOX)", "INDEX"),
    "SOX": ("^SOX", "필라델피아 반도체지수 (^SOX)", "INDEX"),
    "^SOX": ("^SOX", "필라델피아 반도체지수 (^SOX)", "INDEX"),
    "나스닥": ("^IXIC", "나스닥 종합 (^IXIC)", "INDEX"),
    "S&P500": ("^GSPC", "S&P 500 (^GSPC)", "INDEX"),
    "코스피": ("^KS11", "코스피 (^KS11)", "INDEX"),
    "코스닥": ("^KQ11", "코스닥 (^KQ11)", "INDEX"),
}

STATIC_CIK_MAP = {
    "GLW": "0000024741", "NVDA": "0001045810", "AAPL": "0000320193",
    "TSLA": "0001318605", "MSFT": "0000789019", "PLTR": "0001321655",
    "AMZN": "0001018724", "META": "0001326801", "GOOGL": "0001652044",
    "AMD": "0000002488", "AVGO": "0001730168", "MU": "0000723125",
    "COIN": "0001679788", "MSTR": "0001050446",
}

NEWS_KEYWORDS_PRESETS = [
    ("반도체·AI", "semiconductor AI chip HBM news"),
    ("광통신·코닝", "Corning GLW optical fiber AI data center"),
    ("솔라나·코인", "Solana BTC crypto market news"),
    ("연준·금리", "Federal Reserve interest rate FOMC inflation"),
    ("로봇·하모닉", "Harmonic Drive robotics actuator"),
    ("리스크·악재", "stock market tariff risk bubble AI capex slowdown"),
]

NEWSPAPER_SECTIONS = [
    ("반도체 · AI", "SOXL · 엔비디아 · HBM · TSMC", "반도체 AI HBM 엔비디아 TSMC", "semiconductor AI chip HBM NVIDIA TSMC", False),
    ("광통신 · 코닝", "GLW · AI 데이터센터 광섬유 수주", "코닝 GLW 광통신 데이터센터", "Corning GLW optical fiber AI data center", False),
    ("솔라나 · 코인", "SOLT · BTC · 현물 ETF · 규제", "솔라나 비트코인 가상자산 ETF", "Solana BTC crypto ETF market", False),
    ("연준 · 금리 · 매크로", "FOMC · CPI · 고용 · 미 국채금리", "연준 FOMC 금리 CPI 미국증시", "Federal Reserve FOMC CPI Treasury yield", False),
    ("로봇 · 하모닉", "6324.T · 휴머노이드 · 감속기", "휴머노이드 로봇 하모닉드라이브 액추에이터", "Harmonic Drive robotics humanoid actuator", False),
    ("리스크 · 악재 경고", "확증 편향 방지 · 반대 신호 체크", "반도체 악재 관세 금리 급락 AI거품 리스크", "stock market tariff risk bubble AI capex slowdown", True),
]

# ==============================================================================
# 2. 심플 라이트 테마 CSS (스윙+장투 동시 카드 · 퀀트 배지 · 신문 지면)
# ==============================================================================
LIGHT_CSS = """
<style>
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.css');
:root {
  --bg:#F2F4F6; --surface:#FFFFFF; --border:#E5E8EB; --border-strong:#D1D6DB;
  --text:#191F28; --body:#333D4B; --sub:#4E5968; --muted:#6B7684;
  --up:#F04452; --down:#3182F6; --green:#0CA678; --blue:#3182F6; --blue-dark:#1B64DA; --blue-soft:#EBF3FF;
}
html, body, .stApp, [class*="css"] { font-family:'Pretendard',-apple-system,BlinkMacSystemFont,'Apple SD Gothic Neo','Noto Sans KR',sans-serif !important; color:var(--text); }
.stApp { background:var(--bg) !important; color:var(--text) !important; }
#MainMenu, footer, [data-testid="stDecoration"], .stDeployButton { display:none !important; }
header[data-testid="stHeader"] { background:rgba(242,244,246,0.92) !important; backdrop-filter:blur(8px); }
header[data-testid="stHeader"] button, [data-testid="collapsedControl"] button { color:var(--text) !important; }
.block-container { padding-top:1.9rem !important; padding-bottom:3.2rem !important; max-width:1180px !important; }
.stMarkdown p, .stMarkdown li { color:var(--body); }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color:var(--muted) !important; }

section[data-testid="stSidebar"] { background:#FFFFFF !important; border-right:1px solid var(--border) !important; }
section[data-testid="stSidebar"] .block-container { padding-top:1.3rem !important; }
section[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] { flex-direction:row !important; flex-wrap:nowrap !important; gap:6px !important; align-items:center !important; }
section[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] { min-width:0 !important; }
section[data-testid="stSidebar"] .stButton > button { padding:0.4rem 0.55rem !important; font-size:0.84rem !important; }

div[data-baseweb="input"] > div, div[data-baseweb="base-input"] > div, div[data-baseweb="select"] > div {
  background:#FFFFFF !important; border:1px solid var(--border-strong) !important; border-radius:12px !important; color:var(--text) !important;
}
div[data-baseweb="input"] input, div[data-baseweb="base-input"] input { color:var(--text) !important; -webkit-text-fill-color:var(--text) !important; font-weight:500 !important; }
div[data-baseweb="input"] input::placeholder { color:#8B95A1 !important; -webkit-text-fill-color:#8B95A1 !important; }
div[data-baseweb="input"] > div:focus-within { border-color:var(--blue) !important; box-shadow:0 0 0 2px rgba(49,130,246,0.14) !important; }

.stButton > button, div[data-testid="stFormSubmitButton"] > button {
  border-radius:12px !important; border:1px solid var(--border-strong) !important;
  background:#FFFFFF !important; color:var(--text) !important; font-weight:700 !important;
  box-shadow:0 1px 2px rgba(15,23,42,0.04) !important;
}
.stButton > button p, div[data-testid="stFormSubmitButton"] > button p { color:var(--text) !important; font-weight:700 !important; }
.stButton > button:hover, div[data-testid="stFormSubmitButton"] > button:hover { background:#F2F4F6 !important; border-color:#AEB5BD !important; }
.stButton > button[kind="primary"], div[data-testid="stFormSubmitButton"] > button[kind="primary"],
button[data-testid="stBaseButton-primary"], button[data-testid="stBaseButton-primaryFormSubmit"], button[data-testid="baseButton-primaryFormSubmit"] {
  background:var(--blue) !important; border-color:var(--blue) !important; color:#FFFFFF !important;
}
.stButton > button[kind="primary"] p, div[data-testid="stFormSubmitButton"] > button[kind="primary"] p,
button[data-testid="stBaseButton-primary"] p, button[data-testid="stBaseButton-primaryFormSubmit"] p, button[data-testid="baseButton-primaryFormSubmit"] p {
  color:#FFFFFF !important;
}

div[role="radiogroup"] { display:flex !important; flex-wrap:wrap !important; gap:7px !important; }
div[role="radiogroup"] > label {
  background:#FFFFFF !important; border:1px solid var(--border-strong) !important; border-radius:999px !important;
  padding:7px 14px !important; margin:0 !important; cursor:pointer !important;
}
div[role="radiogroup"] > label > div:first-child { display:none !important; }
div[role="radiogroup"] > label, div[role="radiogroup"] > label p, div[role="radiogroup"] > label span {
  font-size:0.85rem !important; font-weight:600 !important; color:var(--body) !important; margin:0 !important;
}
div[role="radiogroup"] > label[data-checked="true"], div[role="radiogroup"] > label[aria-checked="true"], div[role="radiogroup"] > label:has(input:checked) {
  background:var(--blue) !important; border-color:var(--blue) !important;
}
div[role="radiogroup"] > label[data-checked="true"] p, div[role="radiogroup"] > label[aria-checked="true"] p,
div[role="radiogroup"] > label:has(input:checked) p, div[role="radiogroup"] > label:has(input:checked) span { color:#FFFFFF !important; }

div[data-testid="stExpander"] { background:#FFFFFF !important; border:1px solid var(--border) !important; border-radius:16px !important; }
div[data-testid="stExpander"] summary, div[data-testid="stExpander"] summary p { color:var(--text) !important; font-weight:700 !important; }
div[data-testid="stAlert"] { border-radius:14px !important; }
div[data-testid="stAlert"] p { color:var(--text) !important; }

.app-brand { display:flex; align-items:center; justify-content:space-between; gap:12px; margin-bottom:10px; }
.app-title { font-size:1.68rem; font-weight:800; letter-spacing:-0.03em; color:var(--text); margin:0; }
.app-sub { font-size:0.83rem; color:var(--sub); margin-top:2px; }
.brand-pill { background:var(--blue-soft); color:var(--blue-dark); border:1px solid rgba(49,130,246,0.22); border-radius:999px; padding:5px 12px; font-size:0.76rem; font-weight:700; white-space:nowrap; }

.weather-banner { background:#FFFFFF; border:1px solid var(--border); border-radius:16px; padding:12px 15px; margin:10px 0; display:flex; align-items:center; gap:11px; }
.weather-dot { width:11px; height:11px; border-radius:50%; flex-shrink:0; }
.weather-title { font-size:0.93rem; font-weight:800; color:var(--text); }
.weather-desc { font-size:0.81rem; color:var(--sub); margin-top:2px; line-height:1.42; }

.ticker-grid { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:9px; margin-bottom:14px; }
.t-card { background:#FFFFFF; border:1px solid var(--border); border-radius:15px; padding:12px 14px; min-width:0; }
.t-label { font-size:0.77rem; color:var(--sub); font-weight:600; display:flex; justify-content:space-between; gap:4px; }
.t-price { font-size:1.18rem; font-weight:800; color:var(--text); margin-top:4px; letter-spacing:-0.02em; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.t-meta { font-size:0.75rem; margin-top:4px; display:flex; align-items:center; gap:5px; flex-wrap:wrap; }
.badge-up { color:#E03131; background:rgba(240,68,82,0.11); padding:2px 7px; border-radius:999px; font-weight:700; font-size:0.72rem; }
.badge-down { color:#1B64DA; background:rgba(49,130,246,0.11); padding:2px 7px; border-radius:999px; font-weight:700; font-size:0.72rem; }
.badge-flat { color:var(--sub); background:#F2F4F6; padding:2px 7px; border-radius:999px; font-weight:700; font-size:0.72rem; }
.t-note { color:var(--muted); font-size:0.72rem; font-weight:500; }

.hero-card { background:#FFFFFF; border:1px solid var(--border); border-radius:18px; padding:15px 18px; margin:6px 0 10px 0; }
.hero-top { display:flex; justify-content:space-between; align-items:flex-start; gap:10px; flex-wrap:wrap; }
.hero-name { font-size:1.34rem; font-weight:800; letter-spacing:-0.02em; color:var(--text); }
.mkt-pill { display:inline-block; font-size:0.71rem; font-weight:700; color:var(--blue-dark); background:var(--blue-soft); border-radius:999px; padding:3px 9px; margin-left:6px; vertical-align:middle; }
.hero-price-row { display:flex; align-items:baseline; gap:9px; margin-top:7px; flex-wrap:wrap; }
.hero-price { font-size:1.86rem; font-weight:800; letter-spacing:-0.03em; color:var(--text); }
.hero-date { font-size:0.78rem; color:var(--muted); }
.quant-strip { display:flex; gap:6px; flex-wrap:wrap; margin-top:10px; padding-top:9px; border-top:1px solid #F0F2F5; }
.q-chip { font-size:0.73rem; font-weight:700; padding:3px 9px; border-radius:999px; background:#F2F4F6; color:var(--body); }

/* 스윙 vs 장투 2단 동시 비교 카드 */
.dual-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:11px; margin:8px 0 14px 0; }
.mode-card { background:#FFFFFF; border:1px solid var(--border); border-radius:18px; padding:15px 17px; box-shadow:0 2px 8px rgba(15,23,42,0.03); }
.mode-head { display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; }
.mode-tag { font-size:0.77rem; font-weight:800; color:var(--sub); background:#F2F4F6; border-radius:999px; padding:3px 10px; }
.mode-score { font-size:1.02rem; font-weight:800; border-radius:999px; padding:4px 12px; }
.mode-verdict { font-size:1.04rem; font-weight:800; margin-top:8px; }
.mode-summary { font-size:0.84rem; color:var(--body); margin-top:5px; line-height:1.5; }
.mini-pillars { display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:5px; margin-top:11px; }
.mp-item { background:#F9FAFB; border:1px solid #EEF0F3; border-radius:10px; padding:6px 5px; text-align:center; }
.mp-lbl { font-size:0.68rem; color:var(--muted); font-weight:600; }
.mp-val { font-size:0.76rem; font-weight:800; color:var(--text); margin-top:2px; }
.mp-bar { width:100%; height:4px; border-radius:999px; background:#E5E8EB; margin-top:4px; overflow:hidden; }
.mp-fill { height:100%; border-radius:999px; }
.mode-prices { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:6px; margin-top:11px; padding-top:10px; border-top:1px solid #F0F2F5; }
.mp-box { background:#F9FAFB; border-radius:10px; padding:7px 8px; }
.mp-plbl { font-size:0.69rem; color:var(--muted); font-weight:600; }
.mp-pval { font-size:0.87rem; font-weight:800; color:var(--text); margin-top:2px; letter-spacing:-0.02em; }
.mp-psub { font-size:0.68rem; color:var(--muted); margin-top:1px; }
.mode-foot { display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; margin-top:9px; padding-top:8px; border-top:1px dashed #E5E8EB; font-size:0.75rem; color:var(--sub); }

.tech-grid { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin:10px 0 13px 0; }
.tech-card { background:#FFFFFF; border:1px solid var(--border); border-radius:14px; padding:11px 13px; }
.tech-lbl { font-size:0.75rem; color:var(--sub); font-weight:600; }
.tech-val { font-size:0.97rem; font-weight:800; color:var(--text); margin-top:3px; }
.tech-desc { font-size:0.76rem; color:var(--sub); margin-top:3px; line-height:1.38; }

.diag-card { background:#FFFFFF; border:1px solid var(--border); border-radius:16px; padding:14px 16px; margin:8px 0 12px 0; }
.diag-title { font-size:0.97rem; font-weight:800; color:var(--text); margin-bottom:8px; }
.diag-row { padding:8px 0; border-bottom:1px solid #F0F2F5; font-size:0.87rem; color:var(--body); line-height:1.52; }
.diag-row:last-child { border-bottom:none; padding-bottom:2px; }
.diag-key { color:var(--blue-dark); font-weight:800; margin-right:6px; }

.lev-warn { background:#FFFBEB; border:1px solid #FCD34D; border-radius:14px; padding:10px 14px; font-size:0.83rem; color:#92400E; margin-bottom:10px; line-height:1.48; }
.lev-ok { background:#ECFDF5; border:1px solid #6EE7B7; border-radius:14px; padding:10px 14px; font-size:0.83rem; color:#065F46; margin-bottom:10px; line-height:1.48; }
.item-card { background:#FFFFFF; border:1px solid var(--border); border-radius:14px; padding:12px 14px; margin-bottom:8px; }
.item-card a { color:var(--text) !important; text-decoration:none !important; font-weight:700; font-size:0.91rem; line-height:1.45; }
.item-card a:hover { color:var(--blue) !important; }
.item-meta { font-size:0.78rem; color:var(--sub); margin-top:4px; }
.form-badge { display:inline-block; border-radius:999px; padding:2px 9px; font-size:0.71rem; font-weight:700; margin-right:6px; }

.paper-masthead { background:#FFFFFF; border:1px solid var(--border); border-top:4px solid #191F28; border-bottom:2px solid #191F28; border-radius:14px; padding:15px 18px; margin:8px 0 10px 0; text-align:center; }
.paper-kicker { font-size:0.72rem; font-weight:800; letter-spacing:0.08em; color:var(--blue-dark); }
.paper-title { font-size:1.5rem; font-weight:900; letter-spacing:-0.03em; color:var(--text); margin:4px 0; }
.paper-meta { font-size:0.79rem; color:var(--sub); }
.news-rule-box { background:#F4F8FF; border:1px solid #C8DEFF; border-radius:14px; padding:11px 14px; margin:8px 0 12px 0; font-size:0.82rem; color:#1E3A5F; line-height:1.52; }
.paper-sec { background:#FFFFFF; border:1px solid var(--border); border-radius:15px; padding:13px 15px; margin-bottom:10px; }
.paper-sec-risk { background:#FFF9F9; border:1px solid #FECACA; border-left:4px solid #E03131; }
.paper-sec-hdr { display:flex; justify-content:space-between; align-items:baseline; gap:8px; border-bottom:1px solid var(--border); padding-bottom:7px; margin-bottom:7px; flex-wrap:wrap; }
.paper-sec-title { font-size:0.96rem; font-weight:800; color:var(--text); }
.paper-sec-sub { font-size:0.73rem; color:var(--muted); font-weight:600; }
.paper-row { padding:7px 0; border-bottom:1px dashed #E5E8EB; }
.paper-row:last-child { border-bottom:none; padding-bottom:2px; }
.paper-row a { color:var(--text) !important; text-decoration:none !important; font-weight:700; font-size:0.88rem; line-height:1.42; display:block; }
.paper-row a:hover { color:var(--blue) !important; }
.paper-row-meta { font-size:0.74rem; color:var(--muted); margin-top:2px; }

.sig-card { background:#FFFFFF; border:1px solid var(--border); border-radius:15px; padding:13px 15px; margin-bottom:8px; }
.sig-top { display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; }
.sig-name { font-size:0.98rem; font-weight:800; color:var(--text); }
.sig-scores { display:flex; gap:7px; flex-wrap:wrap; margin-top:7px; align-items:center; }
.sig-pill { font-size:0.77rem; font-weight:800; padding:4px 10px; border-radius:999px; }

.section-hdr { font-size:1.01rem; font-weight:800; color:var(--text); margin:12px 0 8px 0; }
.lock-box { max-width:380px; margin:76px auto 0 auto; background:#FFFFFF; border:1px solid var(--border); border-radius:20px; padding:26px 22px; text-align:center; }
.footer-note { text-align:center; color:var(--muted); font-size:0.75rem; margin-top:24px; }

@media (max-width: 768px) {
  .block-container { padding-top:1.5rem !important; padding-left:0.72rem !important; padding-right:0.72rem !important; }
  .app-title { font-size:1.4rem; }
  .ticker-grid { grid-template-columns:repeat(2,minmax(0,1fr)); gap:8px; }
  .dual-grid { grid-template-columns:1fr; }
  .mode-prices { grid-template-columns:repeat(2,minmax(0,1fr)); }
  .tech-grid { grid-template-columns:repeat(2,minmax(0,1fr)); }
  .hero-price { font-size:1.55rem; }
  div[role="radiogroup"] > label { padding:6px 11px !important; }
}
</style>
"""
st.markdown(LIGHT_CSS, unsafe_allow_html=True)


def check_password_gate() -> bool:
    try:
        app_pw = st.secrets.get("APP_PASSWORD", "")
    except Exception:
        app_pw = ""
    if not app_pw or st.session_state.get("auth_ok"):
        return True
    st.markdown(
        '<div class="lock-box"><div style="font-size:2rem;margin-bottom:6px;">🔒</div>'
        '<div style="font-size:1.2rem;font-weight:800;margin-bottom:6px;">국장/미장/코인</div>'
        '<div style="font-size:0.84rem;color:#4E5968;">비밀번호를 입력하면 접속할 수 있습니다.</div></div>',
        unsafe_allow_html=True,
    )
    _, mid, _ = st.columns([1, 2, 1])
    with mid:
        pw_in = st.text_input("비밀번호", type="password", placeholder="비밀번호 입력", label_visibility="collapsed")
        if st.button("잠금 해제", type="primary", use_container_width=True):
            if pw_in == str(app_pw):
                st.session_state["auth_ok"] = True
                st.rerun()
            else:
                st.error("비밀번호가 맞지 않습니다.")
    return False


if not check_password_gate():
    st.stop()


# ==============================================================================
# 3. 저장소 · 포맷팅 유틸
# ==============================================================================
def load_json_file(path: Path, default_data):
    try:
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return default_data


def save_json_file(path: Path, data) -> None:
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


def guess_market(symbol: str) -> str:
    s = str(symbol or "").strip().upper()
    if s.startswith("KRW-"):
        return "COIN"
    if re.fullmatch(r"\d{6}", s):
        return "KR"
    if s.endswith(".T") or re.fullmatch(r"\d{4}", s):
        return "JP"
    if s.startswith("^"):
        return "INDEX"
    if s.endswith("-USD"):
        return "CRYPTO"
    return "US"


def normalize_item(raw) -> Optional[Dict[str, str]]:
    if isinstance(raw, dict):
        sym = str(raw.get("symbol", "")).strip().upper()
        if not sym:
            return None
        return {
            "symbol": sym,
            "label": str(raw.get("label") or sym).strip(),
            "market": str(raw.get("market") or guess_market(sym)).strip().upper(),
        }
    if isinstance(raw, str) and raw.strip():
        sym = raw.strip().upper()
        return {"symbol": sym, "label": sym, "market": guess_market(sym)}
    return None


def normalize_portfolio(raw_list) -> List[Dict[str, str]]:
    if not isinstance(raw_list, list):
        return []
    out, seen = [], set()
    for r in raw_list:
        it = normalize_item(r)
        if it and it["symbol"] not in seen:
            out.append(it)
            seen.add(it["symbol"])
    return out


def show_toast_safe(msg: str) -> None:
    try:
        st.toast(msg)
    except Exception:
        pass


def add_to_portfolio(item: Dict[str, str]) -> bool:
    norm = normalize_item(item)
    if not norm:
        return False
    pf = normalize_portfolio(st.session_state.get("portfolio", []))
    if any(x["symbol"] == norm["symbol"] for x in pf):
        st.session_state["portfolio"] = pf
        return False
    pf.append(norm)
    st.session_state["portfolio"] = pf
    save_json_file(WATCHLIST_PATH, pf)
    return True


def remove_from_portfolio(symbol: str) -> bool:
    sym_up = str(symbol or "").strip().upper()
    pf = normalize_portfolio(st.session_state.get("portfolio", []))
    new_pf = [x for x in pf if x["symbol"] != sym_up]
    st.session_state["portfolio"] = new_pf
    save_json_file(WATCHLIST_PATH, new_pf)
    return len(new_pf) != len(pf)


def init_state() -> None:
    if "portfolio" not in st.session_state:
        saved = load_json_file(WATCHLIST_PATH, None)
        st.session_state["portfolio"] = normalize_portfolio(saved if isinstance(saved, list) else DEFAULT_PORTFOLIO)
    else:
        st.session_state["portfolio"] = normalize_portfolio(st.session_state["portfolio"])

    if "holdings" not in st.session_state:
        saved_h = load_json_file(HOLDINGS_PATH, {})
        st.session_state["holdings"] = saved_h if isinstance(saved_h, dict) else {}

    sel_norm = normalize_item(st.session_state.get("selected_item"))
    if not sel_norm:
        fb = st.session_state["portfolio"][0] if st.session_state["portfolio"] else DEFAULT_PORTFOLIO[0]
        sel_norm = normalize_item(fb)
    st.session_state["selected_item"] = sel_norm

    for k, v in (
        ("active_tab", "📊 차트 정밀 진단"),
        ("chart_tf", "일봉"),
        ("news_query", ""),
        ("paper_when", "최근 7일 (주간 신문)"),
        ("paper_lang", "한국어"),
    ):
        if k not in st.session_state:
            st.session_state[k] = v


init_state()

if "pending_nav_tab" in st.session_state:
    st.session_state["active_tab"] = st.session_state.pop("pending_nav_tab")
if "pending_select_item" in st.session_state:
    p_norm = normalize_item(st.session_state.pop("pending_select_item"))
    if p_norm:
        st.session_state["selected_item"] = p_norm
        st.session_state["news_query"] = ""
if "pending_toast" in st.session_state:
    show_toast_safe(st.session_state.pop("pending_toast"))


def is_finite(val) -> bool:
    try:
        return val is not None and math.isfinite(float(val))
    except Exception:
        return False


def fmt_price(val: Optional[float], currency: str = "USD") -> str:
    if not is_finite(val):
        return "-"
    v = float(val)
    cur = (currency or "USD").upper()
    if cur == "KRW":
        if abs(v) >= 1000:
            return f"{v:,.0f}원"
        if abs(v) >= 100:
            return f"{v:,.1f}원"
        return f"{v:,.2f}원" if abs(v) >= 1 else f"{v:,.4f}원"
    if cur == "JPY":
        return f"¥{v:,.0f}" if abs(v) >= 100 else f"¥{v:,.2f}"
    if cur == "INDEX":
        return f"{v:,.1f}" if abs(v) >= 1000 else f"{v:,.2f}"
    if abs(v) >= 1000:
        return f"${v:,.0f}"
    return f"${v:,.2f}" if abs(v) >= 1 else f"${v:,.4f}"


def fmt_plain_num(val: Optional[float], currency: str = "USD") -> str:
    if not is_finite(val):
        return "-"
    v = float(val)
    if currency in ("KRW", "JPY") and abs(v) >= 100:
        return f"{v:,.0f}"
    if abs(v) >= 1000:
        return f"{v:,.1f}"
    return f"{v:,.2f}" if abs(v) >= 1 else f"{v:,.4f}"


def market_badge_text(market: str) -> str:
    return {
        "KR": "KR 국내주식",
        "JP": "JP 일본주식",
        "COIN": "COIN 업비트",
        "CRYPTO": "CRYPTO 글로벌",
        "INDEX": "INDEX 지수",
    }.get((market or "US").upper(), "US 미국주식 / ETF")


def market_currency(market: str, symbol: str = "") -> str:
    m = (market or "US").upper()
    if m in ("KR", "COIN"):
        return "KRW"
    if m == "JP" or symbol.upper().endswith(".T"):
        return "JPY"
    if m == "INDEX" or symbol.startswith("^"):
        return "INDEX"
    return "USD"


def change_badge_html(pct: Optional[float], suffix: str = "") -> str:
    if not is_finite(pct):
        return '<span class="badge-flat">-</span>'
    p = float(pct)
    arrow = "▲" if p > 0 else ("▼" if p < 0 else "·")
    cls = "badge-up" if p > 0 else ("badge-down" if p < 0 else "badge-flat")
    txt = f"{arrow} {p:+.2f}%{html.escape(suffix)}"
    return f'<span class="{cls}">{txt}</span>'


def clean_ohlcv(df: pd.DataFrame, is_intraday: bool = False) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    out = df.copy()
    rmap = {}
    for c in out.columns:
        cl = str(c).strip().lower()
        if cl in ("open", "high", "low", "close", "volume"):
            rmap[c] = cl.capitalize()
    out = out.rename(columns=rmap)
    if not all(col in out.columns for col in ("Open", "High", "Low", "Close")):
        return pd.DataFrame()
    if "Volume" not in out.columns:
        out["Volume"] = 0.0
    out = out[["Open", "High", "Low", "Close", "Volume"]].apply(pd.to_numeric, errors="coerce")
    out.index = pd.to_datetime(out.index, errors="coerce")
    out = out[out.index.notna()]
    if getattr(out.index, "tz", None) is not None:
        out.index = out.index.tz_localize(None)
    out = out[(out["Open"] > 0) & (out["High"] > 0) & (out["Low"] > 0) & (out["Close"] > 0)]
    out["Volume"] = out["Volume"].fillna(0.0).clip(lower=0.0)
    if not is_intraday:
        out.index = out.index.normalize()
    return out[~out.index.duplicated(keep="last")].sort_index()


# ==============================================================================
# 4. 데이터 수집 (Yahoo + Upbit + FDR 폴백)
# ==============================================================================
@st.cache_data(ttl=86400, show_spinner=False)
def get_upbit_markets() -> List[Dict]:
    try:
        r = requests.get("https://api.upbit.com/v1/market/all", params={"isDetails": "false"}, headers=HEADERS, timeout=8)
        if r.ok:
            return [m for m in r.json() if str(m.get("market", "")).startswith("KRW-")]
    except Exception:
        pass
    return []


@st.cache_data(ttl=86400, show_spinner=False)
def get_krx_listing() -> pd.DataFrame:
    if fdr is None:
        return pd.DataFrame()
    try:
        df = fdr.StockListing("KRX")
        if df is not None and not df.empty and "Code" in df.columns and "Name" in df.columns:
            df = df[["Code", "Name"]].copy()
            df["Code"] = df["Code"].astype(str).str.zfill(6)
            return df
    except Exception:
        pass
    return pd.DataFrame()


def fetch_yahoo_chart(symbol: str, range_str: str = "2y", interval: str = "1d", include_prepost: bool = False) -> Tuple[pd.DataFrame, str]:
    enc = quote(symbol, safe="")
    is_intra = interval.endswith("m") or interval.endswith("h")
    for host in ("query1.finance.yahoo.com", "query2.finance.yahoo.com"):
        try:
            r = requests.get(
                f"https://{host}/v8/finance/chart/{enc}",
                params={"range": range_str, "interval": interval, "includePrePost": "true" if include_prepost else "false"},
                headers=HEADERS,
                timeout=10,
            )
            if not r.ok:
                continue
            res = r.json().get("chart", {}).get("result")
            if not res:
                continue
            r0 = res[0]
            meta = r0.get("meta", {})
            ts = r0.get("timestamp")
            q = r0.get("indicators", {}).get("quote", [{}])[0]
            if not ts or not q:
                continue
            tz_name = meta.get("exchangeTimezoneName") or "UTC"
            try:
                idx = pd.to_datetime(ts, unit="s", utc=True).tz_convert(tz_name).tz_localize(None)
            except Exception:
                idx = pd.to_datetime(ts, unit="s", utc=True).tz_localize(None)
            df = pd.DataFrame(
                {"Open": q.get("open"), "High": q.get("high"), "Low": q.get("low"), "Close": q.get("close"), "Volume": q.get("volume")},
                index=idx,
            )
            cleaned = clean_ohlcv(df, is_intraday=is_intra)
            if not cleaned.empty:
                return cleaned, str(meta.get("currency", "USD")).upper()
        except Exception:
            continue
    return pd.DataFrame(), ""


@st.cache_data(ttl=240, show_spinner=False)
def fetch_upbit_candles(market: str, ep: str = "days", max_bars: int = 600, is_intraday: bool = False) -> pd.DataFrame:
    url = f"https://api.upbit.com/v1/candles/{ep}"
    rows, cursor = [], None
    pages = max(1, (max_bars + 199) // 200)
    for page in range(pages):
        params = {"market": market.upper(), "count": 200}
        if cursor:
            params["to"] = cursor
        try:
            r = requests.get(url, params=params, headers=HEADERS, timeout=10)
            if not r.ok:
                break
            batch = r.json()
            if not isinstance(batch, list) or not batch:
                break
            rows.extend(batch)
            if len(batch) < 200:
                break
            cursor = batch[-1].get("candle_date_time_utc")
            if page < pages - 1:
                time.sleep(0.08)
        except Exception:
            break
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(
        [
            {
                "Date": x.get("candle_date_time_kst"),
                "Open": x.get("opening_price"),
                "High": x.get("high_price"),
                "Low": x.get("low_price"),
                "Close": x.get("trade_price"),
                "Volume": x.get("candle_acc_trade_volume"),
            }
            for x in rows
        ]
    ).set_index("Date")
    return clean_ohlcv(df, is_intraday=is_intraday)


def resample_ohlcv(df: pd.DataFrame, period: str) -> pd.DataFrame:
    if df.empty:
        return df
    rule = "W-FRI" if period == "W" else "ME"
    try:
        g = df.resample(rule)
    except ValueError:
        g = df.resample("M")
    out = pd.DataFrame(
        {"Open": g["Open"].first(), "High": g["High"].max(), "Low": g["Low"].min(), "Close": g["Close"].last(), "Volume": g["Volume"].sum()}
    ).dropna(subset=["Open", "High", "Low", "Close"])
    last_d = df.groupby(df.index.to_period(period)).apply(lambda x: x.index.max())
    if len(last_d) == len(out):
        out.index = pd.DatetimeIndex(last_d.values)
    return out.sort_index()


@st.cache_data(ttl=180, show_spinner=False)
def fetch_ohlcv(symbol: str, market: str, tf_code: str = "1d") -> Tuple[pd.DataFrame, str]:
    sym = symbol.strip().upper()
    mkt = (market or "US").upper()

    if tf_code == "5m":
        if mkt == "COIN" or sym.startswith("KRW-"):
            t_sym = sym if sym.startswith("KRW-") else f"KRW-{sym}"
            dfc = fetch_upbit_candles(t_sym, ep="minutes/5", max_bars=320, is_intraday=True)
            return (dfc.tail(288) if not dfc.empty else dfc), "KRW"
        cands = [f"{sym}.KS", f"{sym}.KQ"] if (mkt == "KR" and re.fullmatch(r"\d{6}", sym)) else ([f"{sym}.T"] if (mkt == "JP" and re.fullmatch(r"\d{4}", sym)) else [sym])
        for cand in cands:
            df, cur = fetch_yahoo_chart(cand, range_str="5d", interval="5m", include_prepost=False)
            if df.empty:
                df, cur = fetch_yahoo_chart(cand, range_str="5d", interval="5m", include_prepost=True)
            if not df.empty:
                fcur = "INDEX" if (mkt == "INDEX" or sym.startswith("^")) else (cur or market_currency(mkt, sym))
                if mkt == "CRYPTO" or sym.endswith("-USD"):
                    return df.tail(288), fcur
                ld = df.index[-1].date()
                day_df = df[df.index.date == ld]
                return (day_df if len(day_df) >= 10 else df.tail(78)), fcur
        return pd.DataFrame(), market_currency(mkt, sym)

    if mkt == "COIN" or sym.startswith("KRW-"):
        t_sym = sym if sym.startswith("KRW-") else f"KRW-{sym}"
        ep = {"1d": "days", "1wk": "weeks", "1mo": "months"}.get(tf_code, "days")
        max_b = 600 if tf_code == "1d" else 220
        return fetch_upbit_candles(t_sym, ep=ep, max_bars=max_b, is_intraday=False), "KRW"

    y_range = "3y" if tf_code == "1d" else ("5y" if tf_code == "1wk" else "max")
    y_int = tf_code if tf_code in ("1d", "1wk", "1mo") else "1d"
    cands = [f"{sym}.KS", f"{sym}.KQ"] if (mkt == "KR" and re.fullmatch(r"\d{6}", sym)) else ([f"{sym}.T"] if (mkt == "JP" and re.fullmatch(r"\d{4}", sym)) else [sym])
    for cand in cands:
        df, cur = fetch_yahoo_chart(cand, range_str=y_range, interval=y_int)
        if not df.empty:
            fcur = "INDEX" if (mkt == "INDEX" or sym.startswith("^")) else (cur or market_currency(mkt, sym))
            return df, fcur

    if fdr is not None:
        try:
            start_dt = (dt.date.today() - dt.timedelta(days=1100 if tf_code == "1d" else 3650)).isoformat()
            df = clean_ohlcv(fdr.DataReader(sym, start=start_dt), is_intraday=False)
            if not df.empty:
                if tf_code == "1wk":
                    df = resample_ohlcv(df, "W")
                elif tf_code == "1mo":
                    df = resample_ohlcv(df, "M")
                return df, market_currency(mkt, sym)
        except Exception:
            pass
    return pd.DataFrame(), market_currency(mkt, sym)


def resolve_symbol(raw_query: str) -> Dict[str, str]:
    q = raw_query.strip()
    if not q:
        return dict(DEFAULT_PORTFOLIO[0])
    q_up = q.upper()
    q_ns = re.sub(r"\s+", "", q).upper()

    for k, v in TICKER_ALIASES.items():
        if q_up == k.upper() or q_ns == re.sub(r"\s+", "", k).upper():
            return {"symbol": v[0], "label": v[1], "market": v[2]}
    if re.fullmatch(r"KRW-[A-Z0-9]+", q_up):
        return {"symbol": q_up, "label": q_up, "market": "COIN"}
    if re.fullmatch(r"\d{6}", q_up):
        krx = get_krx_listing()
        if not krx.empty:
            hit = krx[krx["Code"] == q_up]
            if not hit.empty:
                nm = str(hit.iloc[0]["Name"])
                return {"symbol": q_up, "label": f"{nm} ({q_up})", "market": "KR"}
        return {"symbol": q_up, "label": q_up, "market": "KR"}
    if re.fullmatch(r"\d{4}\.T", q_up):
        return {"symbol": q_up, "label": q_up, "market": "JP"}
    if re.fullmatch(r"\d{4}", q_up):
        return {"symbol": f"{q_up}.T", "label": f"{q_up}.T", "market": "JP"}
    if q_up.startswith("^"):
        return {"symbol": q_up, "label": q_up, "market": "INDEX"}

    upbit_mkts = get_upbit_markets()
    for m in upbit_mkts:
        code, kn, en = m.get("market", ""), m.get("korean_name", ""), m.get("english_name", "")
        if q == kn or q_ns == re.sub(r"\s+", "", kn).upper() or q_up == en.upper() or q_up == code.replace("KRW-", ""):
            return {"symbol": code, "label": f"{kn} ({code})", "market": "COIN"}

    krx = get_krx_listing()
    if not krx.empty:
        nu = krx["Name"].fillna("").astype(str).str.upper()
        ex = krx[nu == q_up]
        if not ex.empty:
            r0 = ex.iloc[0]
            return {"symbol": r0["Code"], "label": f"{r0['Name']} ({r0['Code']})", "market": "KR"}
        pt = krx[krx["Name"].fillna("").astype(str).str.contains(re.escape(q), case=False, na=False)]
        if not pt.empty:
            r0 = pt.iloc[0]
            return {"symbol": r0["Code"], "label": f"{r0['Name']} ({r0['Code']})", "market": "KR"}

    if len(q) >= 2:
        for m in upbit_mkts:
            kn = m.get("korean_name", "")
            if q in kn:
                mc = m.get("market", "")
                return {"symbol": mc, "label": f"{kn} ({mc})", "market": "COIN"}

    if re.fullmatch(r"[A-Z0-9.\-^=]{1,12}", q_up):
        mkt = "INDEX" if q_up.startswith("^") else ("JP" if q_up.endswith(".T") else "US")
        return {"symbol": q_up, "label": q_up, "market": mkt}

    try:
        r = requests.get("https://query1.finance.yahoo.com/v1/finance/search", params={"q": q, "quotesCount": 3, "newsCount": 0}, headers=HEADERS, timeout=6)
        if r.ok and r.json().get("quotes"):
            q0 = r.json()["quotes"][0]
            sym = str(q0.get("symbol", "")).upper()
            sn = str(q0.get("shortname") or q0.get("longname") or sym)
            if sym.endswith(".T"):
                mkt = "JP"
            elif sym.endswith(".KS") or sym.endswith(".KQ"):
                mkt, sym = "KR", sym.split(".")[0]
            elif sym.startswith("^"):
                mkt = "INDEX"
            elif sym.endswith("-USD"):
                mkt = "CRYPTO"
            else:
                mkt = "US"
            return {"symbol": sym, "label": f"{sn} ({sym})", "market": mkt}
    except Exception:
        pass
    return {"symbol": q_up, "label": q_up, "market": "US"}


# ==============================================================================
# 5. 글로벌 8대 시장 지표 · 벤치마크 20일 수익률(RS용) · 시장 날씨
# ==============================================================================
@st.cache_data(ttl=120, show_spinner=False)
def fetch_market_overview() -> Dict:
    specs = [
        ("sp500", "^GSPC", "S&P 500"), ("nasdaq", "^IXIC", "나스닥"),
        ("kospi", "^KS11", "코스피"), ("kosdaq", "^KQ11", "코스닥"),
        ("btc", "BTC-USD", "비트코인 ($)"), ("usdkrw", "KRW=X", "원/달러"),
        ("jpykrw", "JPYKRW=X", "원/100엔"), ("vix", "^VIX", "VIX 공포지수"),
    ]
    data = {}
    for key, sym, label in specs:
        df, _ = fetch_yahoo_chart(sym, range_str="3mo", interval="1d")
        if df.empty:
            data[key] = {"label": label, "value": None, "pct": None, "week_pct": None, "ret_20d": None, "above20": None, "date": ""}
            continue
        cl = df["Close"]
        curr = float(cl.iloc[-1])
        prev = float(cl.iloc[-2]) if len(cl) >= 2 else curr
        if key == "jpykrw" and curr < 30:
            curr *= 100.0
            prev *= 100.0
        pct = ((curr - prev) / prev * 100.0) if prev > 0 else 0.0
        wb = 7 if key == "btc" else 5
        if len(cl) > wb:
            wp = float(cl.iloc[-(wb + 1)])
            if key == "jpykrw" and wp < 30:
                wp *= 100.0
            week_pct = ((curr - wp) / wp * 100.0) if wp > 0 else pct
        else:
            week_pct = pct
        b20 = 20
        if len(cl) > b20:
            p20 = float(cl.iloc[-(b20 + 1)])
            if key == "jpykrw" and p20 < 30:
                p20 *= 100.0
            ret_20d = ((curr - p20) / p20 * 100.0) if p20 > 0 else None
        else:
            ret_20d = None
        ma20 = float(cl.rolling(20, min_periods=10).mean().iloc[-1]) if len(cl) >= 10 else None
        data[key] = {
            "label": label, "value": curr, "pct": pct, "week_pct": week_pct, "ret_20d": ret_20d,
            "above20": (curr >= ma20) if is_finite(ma20) else None, "date": df.index[-1].strftime("%m-%d"),
        }

    sp_ok, nq_ok, vix_v, kp_ok = data["sp500"]["above20"], data["nasdaq"]["above20"], data["vix"]["value"], data["kospi"]["above20"]
    if sp_ok is True and nq_ok is True and (vix_v is None or vix_v < 22):
        weather = {"level": "맑음", "color": "#0CA678", "title": "미국장 맑음 (시장 우호적)", "desc": "S&P500·나스닥 모두 20일선 위에서 안정적이고 VIX도 차분합니다. 정상적인 스윙·분할 진입 환경입니다.", "score_delta": 6}
    elif (is_finite(vix_v) and vix_v >= 28) or (sp_ok is False and nq_ok is False and is_finite(vix_v) and vix_v >= 23):
        weather = {"level": "폭풍 주의", "color": "#F04452", "title": "미국장 폭풍 주의 (방어 우선)", "desc": "주요 지수가 20일선 아래이고 변동성(VIX)도 높습니다. 공격적 추격 매수보다 현금 비중·지지 확인이 우선입니다.", "score_delta": -10}
    else:
        weather = {"level": "흐림", "color": "#D97706", "title": "미국장 흐림 (선별·분할 대응)", "desc": "지수와 공포지수가 엇갈리거나 단기 조정 구간입니다. 확실한 자리만 비중을 낮춰 분할 접근하세요.", "score_delta": -2}
    if kp_ok is False:
        weather["desc"] += " (참고: 코스피 20일선 하회)"

    bench_20d = {
        "US": data["sp500"]["ret_20d"],
        "JP": data["sp500"]["ret_20d"],
        "INDEX": data["sp500"]["ret_20d"],
        "KR": data["kospi"]["ret_20d"],
        "COIN": data["btc"]["ret_20d"],
        "CRYPTO": data["btc"]["ret_20d"],
    }
    return {"metrics": data, "weather": weather, "bench_20d": bench_20d}


# ==============================================================================
# 6. 고도화 퀀트 차트 분석 엔진 (스윙 + 장투 1회 동시 산출)
# ==============================================================================
def calc_indicators(
    df: pd.DataFrame,
    ma_periods: Tuple[int, ...] = (5, 10, 20, 60, 120, 200),
    bb_period: int = 20, bb_std: float = 2.0, rsi_period: int = 14,
    macd_fast: int = 12, macd_slow: int = 26, macd_signal: int = 9,
) -> pd.DataFrame:
    out = df.copy()
    c, h, l, v = out["Close"], out["High"], out["Low"], out["Volume"]
    for p in ma_periods:
        out[f"MA{p}"] = c.rolling(p, min_periods=p).mean()
    out["EMA9"] = c.ewm(span=9, adjust=False).mean()
    out["EMA20"] = c.ewm(span=20, adjust=False).mean()

    bb_m = c.rolling(bb_period, min_periods=bb_period).mean()
    bb_s = c.rolling(bb_period, min_periods=bb_period).std(ddof=0)
    out["BB_Mid"], out["BB_Up"], out["BB_Low"] = bb_m, bb_m + bb_std * bb_s, bb_m - bb_std * bb_s
    bw = out["BB_Up"] - out["BB_Low"]
    out["BB_PctB"] = np.where(bw > 0, (c - out["BB_Low"]) / bw * 100.0, np.nan)
    out["BB_BW"] = np.where(bb_m > 0, bw / bb_m * 100.0, np.nan)

    d = c.diff()
    ag = d.clip(lower=0.0).ewm(alpha=1.0 / rsi_period, min_periods=rsi_period, adjust=False).mean()
    al = (-d.clip(upper=0.0)).ewm(alpha=1.0 / rsi_period, min_periods=rsi_period, adjust=False).mean()
    rsi = 100.0 - (100.0 / (1.0 + ag / al.replace(0.0, np.nan)))
    out["RSI"] = rsi.where(al > 0, np.where(ag > 0, 100.0, 50.0))

    out["MACD"] = c.ewm(span=macd_fast, adjust=False).mean() - c.ewm(span=macd_slow, adjust=False).mean()
    out["MACD_Sig"] = out["MACD"].ewm(span=macd_signal, adjust=False).mean()
    out["MACD_Hist"] = out["MACD"] - out["MACD_Sig"]

    pc = c.shift(1)
    tr = pd.concat([(h - l), (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    out["ATR"] = tr.ewm(alpha=1.0 / 14, min_periods=14, adjust=False).mean()
    out["ATR_Pct"] = np.where(c > 0, out["ATR"] / c * 100.0, np.nan)

    # TTM Squeeze (볼린저밴드가 켈트너 채널 안으로 수축)
    kc_up = out["EMA20"] + 1.5 * out["ATR"]
    kc_low = out["EMA20"] - 1.5 * out["ATR"]
    out["TTM_Squeeze"] = (out["BB_Up"] < kc_up) & (out["BB_Low"] > kc_low)

    um, dm = h.diff(), -l.diff()
    pdm = np.where((um > dm) & (um > 0), um, 0.0)
    mdm = np.where((dm > um) & (dm > 0), dm, 0.0)
    trs = tr.ewm(alpha=1.0 / 14, min_periods=14, adjust=False).mean()
    pdi = 100.0 * pd.Series(pdm, index=out.index).ewm(alpha=1.0 / 14, min_periods=14, adjust=False).mean() / trs.replace(0.0, np.nan)
    mdi = 100.0 * pd.Series(mdm, index=out.index).ewm(alpha=1.0 / 14, min_periods=14, adjust=False).mean() / trs.replace(0.0, np.nan)
    out["Plus_DI"], out["Minus_DI"] = pdi, mdi
    out["ADX"] = (100.0 * (pdi - mdi).abs() / (pdi + mdi).replace(0.0, np.nan)).ewm(alpha=1.0 / 14, min_periods=14, adjust=False).mean()

    # 스마트머니 수급: OBV, CMF(20), 20일 롤링 VWAP
    obv_dir = np.sign(c.diff().fillna(0.0))
    out["OBV"] = (obv_dir * v).cumsum()
    out["OBV_MA20"] = out["OBV"].rolling(20, min_periods=10).mean()

    hl_rng = (h - l).replace(0.0, np.nan)
    mfm = (((c - l) - (h - c)) / hl_rng).fillna(0.0)
    v_sum20 = v.rolling(20, min_periods=10).sum().replace(0.0, np.nan)
    out["CMF"] = (mfm * v).rolling(20, min_periods=10).sum() / v_sum20

    tp = (h + l + c) / 3.0
    out["VWAP20"] = (tp * v).rolling(20, min_periods=10).sum() / v_sum20

    out["Vol_MA20_Prev"] = v.shift(1).rolling(20, min_periods=5).mean()
    tenkan = (h.rolling(9).max() + l.rolling(9).min()) / 2.0
    kijun = (h.rolling(26).max() + l.rolling(26).min()) / 2.0
    out["Ichi_A"] = ((tenkan + kijun) / 2.0).shift(26)
    out["Ichi_B"] = ((h.rolling(52).max() + l.rolling(52).min()) / 2.0).shift(26)

    if "MA20" in out.columns:
        pa, ca = c.shift(1) >= out["MA20"].shift(1), c >= out["MA20"]
        out["MA20_Break_Up"] = (~pa) & ca & out["MA20"].notna()
        out["MA20_Break_Dn"] = pa & (~ca) & out["MA20"].notna()
    else:
        out["MA20_Break_Up"], out["MA20_Break_Dn"] = False, False

    mp, mc = out["MACD"].shift(1) >= out["MACD_Sig"].shift(1), out["MACD"] >= out["MACD_Sig"]
    out["MACD_GC"], out["MACD_DC"] = (~mp) & mc, mp & (~mc)
    return out


def compute_volume_ratio(df: pd.DataFrame, market: str, tf_code: str) -> Tuple[Optional[float], str]:
    if len(df) < 6:
        return None, "데이터 부족"
    now_kst = dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))
    prev_avg = float(df["Vol_MA20_Prev"].iloc[-1]) if is_finite(df["Vol_MA20_Prev"].iloc[-1]) else 0.0
    if prev_avg <= 0:
        return None, "거래량 정보 없음"
    curr_vol = float(df["Volume"].iloc[-1])
    if tf_code == "1d" and df.index[-1].date() == now_kst.date():
        mkt = (market or "US").upper()
        if mkt == "COIN":
            st_today = now_kst.replace(hour=9, minute=0, second=0, microsecond=0)
            if now_kst < st_today:
                st_today -= dt.timedelta(days=1)
            eh = (now_kst - st_today).total_seconds() / 3600.0
            if eh < 1.0 and len(df) >= 3:
                pa = float(df["Vol_MA20_Prev"].iloc[-2]) if is_finite(df["Vol_MA20_Prev"].iloc[-2]) else 0.0
                if pa > 0:
                    return float(df["Volume"].iloc[-2]) / pa, "장초반 전일봉 기준"
            if 1.0 <= eh < 23.5:
                return (curr_vol / (eh / 24.0)) / prev_avg, f"진행봉 환산 ({eh:.1f}h/24h)"
        elif mkt == "KR" and now_kst.weekday() < 5:
            op = now_kst.replace(hour=9, minute=0, second=0, microsecond=0)
            cl = now_kst.replace(hour=15, minute=30, second=0, microsecond=0)
            if op <= now_kst < cl:
                em = (now_kst - op).total_seconds() / 60.0
                if em < 25 and len(df) >= 3:
                    pa = float(df["Vol_MA20_Prev"].iloc[-2]) if is_finite(df["Vol_MA20_Prev"].iloc[-2]) else 0.0
                    if pa > 0:
                        return float(df["Volume"].iloc[-2]) / pa, "장초반 전일봉 기준"
                return (curr_vol / max(em / 390.0, 0.08)) / prev_avg, f"장중 환산 ({int(em)}분/390분)"
    return curr_vol / prev_avg, "직전 20봉 평균 대비"


def compute_volume_profile_poc(df: pd.DataFrame, lookback: int = 120, bins: int = 24) -> Tuple[Optional[float], Optional[float], Optional[float]]:
    sub = df.tail(lookback)
    if len(sub) < 20 or float(sub["Volume"].sum()) <= 0:
        return None, None, None
    tp = ((sub["High"] + sub["Low"] + sub["Close"]) / 3.0).values
    vols = sub["Volume"].values
    lo, hi = float(np.min(sub["Low"].values)), float(np.max(sub["High"].values))
    if not (is_finite(lo) and is_finite(hi)) or hi <= lo:
        return None, None, None
    hist, edges = np.histogram(tp, bins=bins, range=(lo, hi), weights=vols)
    if np.sum(hist) <= 0:
        return None, None, None
    poc_idx = int(np.argmax(hist))
    poc_price = float((edges[poc_idx] + edges[poc_idx + 1]) / 2.0)
    # 70% Value Area 확장
    tot_v = float(np.sum(hist))
    acc_v = float(hist[poc_idx])
    li, ri = poc_idx, poc_idx
    while acc_v < tot_v * 0.70 and (li > 0 or ri < bins - 1):
        lv = hist[li - 1] if li > 0 else -1.0
        rv = hist[ri + 1] if ri < bins - 1 else -1.0
        if lv >= rv and li > 0:
            li -= 1
            acc_v += float(hist[li])
        elif ri < bins - 1:
            ri += 1
            acc_v += float(hist[ri])
        else:
            break
    return poc_price, float(edges[li]), float(edges[ri + 1])


def analyze_market_structure(df: pd.DataFrame, lookback: int = 90) -> Tuple[str, int, List[float], List[float]]:
    sub = df.tail(lookback)
    if len(sub) < 25:
        return "구조 형성 중", 0, [], []
    highs, lows = sub["High"].values, sub["Low"].values
    ph, pl = [], []
    for i in range(3, len(sub) - 3):
        if highs[i] == np.max(highs[i - 3 : i + 4]):
            ph.append(float(highs[i]))
        if lows[i] == np.min(lows[i - 3 : i + 4]):
            pl.append(float(lows[i]))
    if len(ph) >= 2 and len(pl) >= 2:
        hh = ph[-1] > ph[-2] * 1.003
        hl = pl[-1] > pl[-2] * 1.003
        lh = ph[-1] < ph[-2] * 0.997
        ll = pl[-1] < pl[-2] * 0.997
        if hh and hl:
            return "상승 파동 구조 (HH·HL)", 3, pl[-3:], ph[-3:]
        if lh and ll:
            return "하락 파동 구조 (LH·LL)", -3, pl[-3:], ph[-3:]
        if lh and hl:
            return "삼각 수렴 (에너지 응축)", 1, pl[-3:], ph[-3:]
        return "박스·혼조 파동", 0, pl[-3:], ph[-3:]
    return "구조 탐색 중", 0, pl[-3:], ph[-3:]


def detect_rsi_divergence(df: pd.DataFrame, lookback: int = 70) -> str:
    sub = df.tail(lookback)
    if len(sub) < 25 or sub["RSI"].isna().all():
        return "없음"
    lows, highs, rsis = sub["Low"].values, sub["High"].values, sub["RSI"].values
    pl, ph = [], []
    for i in range(3, len(sub) - 3):
        if is_finite(rsis[i]):
            if lows[i] == np.min(lows[i - 3 : i + 4]):
                pl.append((i, lows[i], rsis[i]))
            if highs[i] == np.max(highs[i - 3 : i + 4]):
                ph.append((i, highs[i], rsis[i]))
    if len(pl) >= 2 and (pl[-1][0] - pl[-2][0]) >= 6 and pl[-1][1] < pl[-2][1] * 0.995 and pl[-1][2] > pl[-2][2] + 2.5 and pl[-1][2] < 52:
        return "강세 다이버전스 (바닥 반등 신호)"
    if len(ph) >= 2 and (ph[-1][0] - ph[-2][0]) >= 6 and ph[-1][1] > ph[-2][1] * 1.005 and ph[-1][2] < ph[-2][2] - 2.5 and ph[-1][2] > 55:
        return "약세 다이버전스 (고점 둔화 주의)"
    return "뚜렷한 다이버전스 없음"


def detect_obv_signal(df: pd.DataFrame) -> Tuple[str, int]:
    if len(df) < 25 or df["OBV_MA20"].isna().iloc[-1]:
        return "OBV 데이터 축적 중", 0
    c_now, c_20 = float(df["Close"].iloc[-1]), float(df["Close"].iloc[-21])
    obv_now, obv_ma = float(df["OBV"].iloc[-1]), float(df["OBV_MA20"].iloc[-1])
    obv_20 = float(df["OBV"].iloc[-21])
    p_chg = (c_now - c_20) / c_20 * 100.0 if c_20 > 0 else 0.0
    if obv_now > obv_ma and obv_now > obv_20:
        if p_chg <= 1.0:
            return "OBV 선행 매집 (주가 대비 강한 수급)", 3
        return "OBV 상승 동행 (건전한 매수세)", 2
    if obv_now < obv_ma and obv_now < obv_20:
        if p_chg >= 2.5:
            return "OBV 약세 괴리 (거래량 빠진 상승 주의)", -3
        return "OBV 하락 추세 (매물 우위)", -2
    return "OBV 중립", 0


def run_historical_edge_backtest(df: pd.DataFrame) -> Dict:
    n = len(df)
    res = {
        "swing_n": 0, "swing_wr": None, "swing_avg": None,
        "long_n": 0, "long_wr": None, "long_avg": None,
    }
    if n < 90 or "MA20" not in df.columns or "RSI" not in df.columns:
        return res

    cl = df["Close"].values
    ma20 = df["MA20"].values
    rsi = df["RSI"].values
    bb_low = df["BB_Low"].values if "BB_Low" in df.columns else np.full(n, np.nan)
    op = df["Open"].values

    # 1) 스윙 유사 신호: 20일선 상향 돌파 + RSI 42~72 -> 10거래일 뒤
    sw_rets, last_i = [], -99
    for i in range(25, n - 11):
        if i - last_i < 10:
            continue
        if is_finite(ma20[i]) and is_finite(ma20[i - 1]) and is_finite(rsi[i]):
            if cl[i - 1] <= ma20[i - 1] and cl[i] > ma20[i] and 42.0 <= rsi[i] <= 72.0:
                sw_rets.append((cl[i + 10] - cl[i]) / cl[i] * 100.0)
                last_i = i
    if len(sw_rets) >= 3:
        arr = np.array(sw_rets)
        res["swing_n"] = int(len(arr))
        res["swing_wr"] = float(np.mean(arr > 0) * 100.0)
        res["swing_avg"] = float(np.mean(arr))

    # 2) 장투 눌림목 신호: RSI 42 이하 반등 or 볼린저 하단 양봉 -> 60거래일 뒤
    if n >= 120:
        lg_rets, last_j = [], -99
        for i in range(25, n - 61):
            if i - last_j < 25:
                continue
            if is_finite(rsi[i]) and is_finite(rsi[i - 1]):
                cond_rsi = (rsi[i - 1] <= 40.0) and (rsi[i] > rsi[i - 1] + 1.0)
                cond_bb = is_finite(bb_low[i]) and (cl[i] <= bb_low[i] * 1.02) and (cl[i] > op[i])
                if cond_rsi or cond_bb:
                    lg_rets.append((cl[i + 60] - cl[i]) / cl[i] * 100.0)
                    last_j = i
        if len(lg_rets) >= 3:
            arr = np.array(lg_rets)
            res["long_n"] = int(len(arr))
            res["long_wr"] = float(np.mean(arr > 0) * 100.0)
            res["long_avg"] = float(np.mean(arr))

    return res


def _score_mode(is_swing: bool, ctx: Dict) -> Dict:
    close, cur = ctx["close"], ctx["cur"]
    ma5, ma20, ma60, ma200 = ctx["ma5"], ctx["ma20"], ctx["ma60"], ctx["ma200"]
    above_ma20, streak, ma20_slope = ctx["above_ma20"], ctx["streak"], ctx["ma20_slope"]
    w_above20, w_macd_bull = ctx["w_above20"], ctx["w_macd_bull"]
    ichi_state, struct_score = ctx["ichi_state"], ctx["struct_score"]
    rsi, macd, macd_sig = ctx["rsi"], ctx["macd"], ctx["macd_sig"]
    macd_hist, macd_hist_prev = ctx["macd_hist"], ctx["macd_hist_prev"]
    macd_gc, macd_dc, div_msg = ctx["macd_gc"], ctx["macd_dc"], ctx["div_msg"]
    vol_ratio, chg_pct, tail_signal = ctx["vol_ratio"], ctx["chg_pct"], ctx["tail_signal"]
    obv_score, cmf, vwap20, poc = ctx["obv_score"], ctx["cmf"], ctx["vwap20"], ctx["poc"]
    ma20_disp, atr, atr_pct = ctx["ma20_disp"], ctx["atr"], ctx["atr_pct"]
    adx, plus_di, minus_di = ctx["adx"], ctx["plus_di"], ctx["minus_di"]
    ttm_squeeze, bb_squeeze = ctx["ttm_squeeze"], ctx["bb_squeeze"]
    dd_52w, rs_alpha, weather_delta = ctx["dd_52w"], ctx["rs_alpha"], ctx["weather_delta"]
    under_delta = ctx["under_delta"]
    is_strong_trend = bool(is_finite(adx) and adx >= 25 and is_finite(plus_di) and is_finite(minus_di) and plus_di > minus_di)

    # 1) 추세 · 구조 (30점)
    p_trend = 10
    if is_finite(ma20):
        if above_ma20:
            p_trend += (6 if is_swing else 4) + (2 if streak >= 2 else 0)
        else:
            p_trend -= 5 if is_swing else 2
    if ma20_slope > 0.3:
        p_trend += 3
    elif ma20_slope < -0.5:
        p_trend -= 3
    if w_above20 is True:
        p_trend += 5
    elif w_above20 is False:
        p_trend -= 4 if is_swing else 3
    if w_macd_bull is True:
        p_trend += 2
    elif w_macd_bull is False:
        p_trend -= 2
    if is_finite(ma20) and is_finite(ma60) and ma20 > ma60:
        p_trend += 2
    if is_finite(ma200):
        if close >= ma200:
            p_trend += 2
        elif (not is_swing) and dd_52w <= -25:
            p_trend += 1
    if ichi_state.startswith("구름대 위"):
        p_trend += 2
    elif ichi_state.startswith("구름대 아래"):
        p_trend -= 2
    p_trend += struct_score if is_swing else int(round(struct_score * 0.6))
    p_trend = int(np.clip(p_trend, 0, 30))

    # 2) 모멘텀 · 탄력 (25점) — 추세장/횡보장 동적 보정
    p_mom = 12
    if is_finite(macd) and is_finite(macd_sig):
        p_mom += (4 if macd >= macd_sig else -4) + (2 if macd > 0 else 0)
        if macd_gc:
            p_mom += 3
        elif macd_dc:
            p_mom -= 3
        if is_finite(macd_hist) and is_finite(macd_hist_prev) and macd_hist > macd_hist_prev:
            p_mom += 1
    if is_finite(rsi):
        if is_swing:
            if is_strong_trend:
                if 52 <= rsi <= 74:
                    p_mom += 5
                elif rsi > 80:
                    p_mom -= 5
            else:
                if 48 <= rsi <= 68:
                    p_mom += 4
                elif rsi > 74:
                    p_mom -= 5
                elif rsi < 32:
                    p_mom += 2
                elif rsi < 44:
                    p_mom -= 2
        else:
            if 30 <= rsi <= 50:
                p_mom += 6
            elif rsi < 30:
                p_mom += 4
            elif rsi > 72:
                p_mom -= 6
    if "강세 다이버전스" in div_msg:
        p_mom += 4
    elif "약세 다이버전스" in div_msg:
        p_mom -= 4
    p_mom = int(np.clip(p_mom, 0, 25))

    # 3) 스마트머니 수급 (20점) — 거래량 + OBV + CMF + VWAP + POC
    p_vol = 9
    if is_finite(vol_ratio):
        vr = float(vol_ratio)
        if vr >= 1.45 and chg_pct > 0 and "윗꼬리" not in tail_signal:
            p_vol += 4
        elif vr >= 1.15 and chg_pct > 0:
            p_vol += 2
        elif vr >= 1.45 and chg_pct < -1.0:
            p_vol -= 4
        elif vr < 0.7 and chg_pct < 0 and above_ma20:
            p_vol += 2
    if "대량 거래 (매물 출회" in tail_signal:
        p_vol -= 3
    elif "긴 아래꼬리" in tail_signal:
        p_vol += 3
    p_vol += obv_score
    if is_finite(cmf):
        if cmf >= 0.08:
            p_vol += 3
        elif cmf <= -0.08:
            p_vol -= 3
    if is_finite(vwap20):
        p_vol += 2 if close >= vwap20 else -1
    if is_finite(poc):
        if close >= poc:
            p_vol += 1
        elif (poc - close) / close * 100.0 <= 4.0:
            p_vol -= 1
    p_vol = int(np.clip(p_vol, 0, 20))

    # 4) 위치 · 변동성 · 응축 (15점)
    p_pos = 8
    overheat_limit = max(6.5, atr_pct * (2.6 if is_strong_trend else 2.2))
    if is_finite(ma20_disp):
        if is_swing:
            if -2.0 <= ma20_disp <= atr_pct * 1.4:
                p_pos += 4
            elif ma20_disp > overheat_limit:
                p_pos -= 5
            elif ma20_disp < -atr_pct * 2.2:
                p_pos -= 2
        else:
            if -65.0 <= dd_52w <= -20.0:
                p_pos += 5
            elif -20.0 < dd_52w <= -10.0:
                p_pos += 2
            elif ma20_disp > overheat_limit:
                p_pos -= 5
    if is_finite(adx):
        if adx < 18:
            p_pos -= 2 if is_swing else 0
        elif is_strong_trend:
            p_pos += 3
    if ttm_squeeze:
        p_pos += 3
    elif bb_squeeze:
        p_pos += 1
    p_pos = int(np.clip(p_pos, 0, 15))

    # 5) 시장환경 · 상대강도 RS · 기초자산 정합성 (10점)
    rs_pts = 0
    if is_finite(rs_alpha):
        if rs_alpha >= 5.0:
            rs_pts = 3 if is_swing else 2
        elif rs_alpha >= 1.5:
            rs_pts = 1
        elif rs_alpha <= -6.0:
            rs_pts = -3 if is_swing else -1
    p_mkt = int(np.clip(5 + round(weather_delta * 0.45) + rs_pts + round(under_delta * 0.5), 0, 10))

    raw_total = p_trend + p_mom + p_vol + p_pos + p_mkt + (int(round(under_delta * 0.5)) if is_swing else 0)
    total_score = int(np.clip(raw_total, 0, 100))

    # 판정 및 한줄 요약
    overheat_rsi = 78 if is_strong_trend else 70
    if is_finite(ma20_disp) and ma20_disp > max(8.5, atr_pct * 2.7) and (rsi or 50) > overheat_rsi:
        verdict, v_icon, v_color = "과열 · 추격 주의", "🟠", "#EA580C"
        v_summary = f"20일선 대비 +{ma20_disp:.1f}% 이격과 과매수가 겹쳤습니다. 추격 매수보다 2차 눌림목까지 조정을 기다리세요."
    elif total_score >= 72:
        verdict = "진입 검토 (추세·수급 양호)" if is_swing else "분할 매집 양호"
        v_icon, v_color = "🟢", "#0CA678"
        v_summary = (
            "주봉·일봉 구조와 스마트머니 수급(OBV/CMF)이 우호적입니다. 권장 비중 내 1차 진입 후 경고선을 지켜 대응하세요."
            if is_swing
            else "중장기 분할 매집에 유리한 자리입니다. 2차 눌림목과 매물대(POC) 구간까지 여유 있게 나눠 담으세요."
        )
    elif total_score >= 52:
        verdict, v_icon, v_color = "조건부 · 분할/관망", "🟡", "#D97706"
        v_summary = (
            "긍정·주의 신호가 혼재합니다. 20일선·VWAP 안착과 거래량 증가를 확인하며 소액 분할로 접근하세요."
            if is_swing
            else "장기 관점에선 소액 정찰병 수준만 가능하며, 본격 비중은 2차 눌림목 지지 확인 후 늘리는 편이 안전합니다."
        )
    else:
        verdict = "진입 보류 (추세 약화)" if is_swing else "관망 · 바닥 확인 필요"
        v_icon, v_color = "🔴", "#E03131"
        v_summary = f"하락 압력이 우세합니다({total_score}점). 최소 20일선({fmt_price(ma20, cur)}) 회복과 OBV/바닥 다지기를 먼저 확인하세요."

    # 스윙 vs 장투 맞춤 핵심 가격선 (피벗 + 매물대 POC + 피보나치 + 이평선 결합)
    min_gap = max(atr * (0.85 if is_swing else 1.50), close * (0.025 if is_swing else 0.055))
    below_gap = [x for x in ctx["sup_cands"] if (close - x) >= min_gap]
    entry2 = max(below_gap) if below_gap else max(close - max(atr * (1.4 if is_swing else 2.5), close * (0.04 if is_swing else 0.085)), close * 0.45)

    stop_mult = 1.25 if is_swing else 2.1
    stop_raw = min(entry2 - max(atr * stop_mult * 0.65, entry2 * (0.03 if is_swing else 0.05)), ctx["recent_lo20"] * 0.99)
    stop_loss = max(min(stop_raw, entry2 - max(atr * (0.8 if is_swing else 1.3), entry2 * 0.028)), close * 0.38)

    res_min_gap = max(atr * (1.3 if is_swing else 2.3), close * (0.04 if is_swing else 0.11))
    above_res = sorted([x for x in ctx["res_cands"] if is_finite(x) and x >= close + res_min_gap])
    target1 = above_res[0] if above_res else close + max(atr * (2.6 if is_swing else 4.4), close * (0.08 if is_swing else 0.18))

    rr_ratio = max(target1 - close, 0.0) / max(close - stop_loss, 1e-9)

    # 변동성(손절폭) 기반 권장 1회 진입 비중
    stop_dist_pct = max((close - stop_loss) / close * 100.0, 2.5)
    risk_budget = 1.5 if is_swing else 2.2
    raw_alloc = int(np.clip(round((risk_budget / stop_dist_pct) * 100.0), 3, 25))
    if v_icon == "🔴":
        alloc_txt = "0% (관망 우선)"
    elif v_icon == "🟠":
        alloc_txt = "추격 금지 · 눌림 대기"
    elif v_icon == "🟡":
        alloc_txt = f"최대 {max(3, raw_alloc // 2)}% 소액 분할"
    else:
        alloc_txt = f"1회 {raw_alloc}% 이내 권장"

    return {
        "score": total_score,
        "verdict": verdict,
        "v_icon": v_icon,
        "v_color": v_color,
        "v_summary": v_summary,
        "pillars": [
            ("추세", p_trend, 30, "#3182F6"),
            ("탄력", p_mom, 25, "#0CA678"),
            ("수급", p_vol, 20, "#D97706"),
            ("위치", p_pos, 15, "#7C3AED"),
            ("상대", p_mkt, 10, "#0284C7"),
        ],
        "entry1": close,
        "entry2": entry2,
        "target1": target1,
        "stop_loss": stop_loss,
        "rr_ratio": rr_ratio,
        "alloc_txt": alloc_txt,
    }


def analyze_symbol_dual(
    symbol: str, label: str, market: str,
    weather_delta: int = 0, weather_level: str = "맑음",
    bench_20d: Optional[Dict[str, Optional[float]]] = None,
    bb_period: int = 20, bb_std: float = 2.0, rsi_period: int = 14,
    macd_fast: int = 12, macd_slow: int = 26, macd_signal: int = 9,
    check_underlying: bool = True,
) -> Optional[Dict]:
    raw_daily, cur = fetch_ohlcv(symbol, market, tf_code="1d")
    if raw_daily.empty or len(raw_daily) < 25:
        return None
    df = calc_indicators(
        raw_daily, bb_period=bb_period, bb_std=bb_std, rsi_period=rsi_period,
        macd_fast=macd_fast, macd_slow=macd_slow, macd_signal=macd_signal,
    )
    raw_weekly, _ = fetch_ohlcv(symbol, market, tf_code="1wk")
    if raw_weekly.empty or len(raw_weekly) < 15:
        raw_weekly = resample_ohlcv(raw_daily, "W")
    wdf = calc_indicators(raw_weekly, ma_periods=(10, 20, 40), rsi_period=14) if len(raw_weekly) >= 12 else pd.DataFrame()

    close, open_p, high_p, low_p = float(df["Close"].iloc[-1]), float(df["Open"].iloc[-1]), float(df["High"].iloc[-1]), float(df["Low"].iloc[-1])
    prev_c = float(df["Close"].iloc[-2]) if len(df) >= 2 else close
    chg_pct = (close - prev_c) / prev_c * 100.0 if prev_c > 0 else 0.0
    wb = 7 if (market or "").upper() in ("COIN", "CRYPTO") else 5
    week_pct = ((close - float(df["Close"].iloc[-(wb + 1)])) / float(df["Close"].iloc[-(wb + 1)]) * 100.0) if len(df) > wb else chg_pct
    ret_20d = ((close - float(df["Close"].iloc[-21])) / float(df["Close"].iloc[-21]) * 100.0) if len(df) > 20 else None
    last_date_str = df.index[-1].strftime("%Y-%m-%d")

    # 상대강도 RS Alpha (벤치마크 20일 수익률 대비)
    bm_key = (market or "US").upper()
    bm_ret = bench_20d.get(bm_key) if isinstance(bench_20d, dict) else None
    rs_alpha = (ret_20d - bm_ret) if (is_finite(ret_20d) and is_finite(bm_ret)) else None
    bm_name = {"KR": "코스피", "COIN": "비트코인", "CRYPTO": "비트코인"}.get(bm_key, "S&P500")

    ma5 = float(df["MA5"].iloc[-1]) if is_finite(df["MA5"].iloc[-1]) else None
    ma20 = float(df["MA20"].iloc[-1]) if is_finite(df["MA20"].iloc[-1]) else None
    ma60 = float(df["MA60"].iloc[-1]) if is_finite(df["MA60"].iloc[-1]) else None
    ma200 = float(df["MA200"].iloc[-1]) if is_finite(df["MA200"].iloc[-1]) else None
    ma20_disp = ((close - ma20) / ma20 * 100.0) if is_finite(ma20) and ma20 > 0 else None
    ma20_prev5 = float(df["MA20"].iloc[-6]) if len(df) >= 26 and is_finite(df["MA20"].iloc[-6]) else None
    ma20_slope = ((ma20 - ma20_prev5) / ma20_prev5 * 100.0) if is_finite(ma20) and is_finite(ma20_prev5) and ma20_prev5 > 0 else 0.0
    above_ma20 = bool(is_finite(ma20) and close >= ma20)

    streak = 0
    if is_finite(ma20):
        ca, ma = df["Close"].values, df["MA20"].values
        for idx in range(len(df) - 1, -1, -1):
            if not is_finite(ma[idx]) or (ca[idx] >= ma[idx]) != above_ma20:
                break
            streak += 1

    w_trend, w_above20, w_rsi, w_macd_bull = "판별 불가", None, None, None
    if not wdf.empty and "MA20" in wdf.columns and is_finite(wdf["MA20"].iloc[-1]):
        wc, wm20 = float(wdf["Close"].iloc[-1]), float(wdf["MA20"].iloc[-1])
        wm20_p = float(wdf["MA20"].iloc[-4]) if len(wdf) >= 24 and is_finite(wdf["MA20"].iloc[-4]) else wm20
        w_rsi = float(wdf["RSI"].iloc[-1]) if is_finite(wdf["RSI"].iloc[-1]) else None
        if is_finite(wdf["MACD"].iloc[-1]) and is_finite(wdf["MACD_Sig"].iloc[-1]):
            w_macd_bull = bool(float(wdf["MACD"].iloc[-1]) >= float(wdf["MACD_Sig"].iloc[-1]))
        w_above20 = wc >= wm20
        if wc >= wm20 and wm20 >= wm20_p * 0.995:
            w_trend = "상승 추세"
        elif wc >= wm20:
            w_trend = "반등 전환 시도"
        elif wc < wm20 and wm20 < wm20_p:
            w_trend = "하락 추세"
        else:
            w_trend = "조정·횡보"

    rsi = float(df["RSI"].iloc[-1]) if is_finite(df["RSI"].iloc[-1]) else None
    macd = float(df["MACD"].iloc[-1]) if is_finite(df["MACD"].iloc[-1]) else None
    macd_sig = float(df["MACD_Sig"].iloc[-1]) if is_finite(df["MACD_Sig"].iloc[-1]) else None
    macd_hist = float(df["MACD_Hist"].iloc[-1]) if is_finite(df["MACD_Hist"].iloc[-1]) else None
    macd_hist_prev = float(df["MACD_Hist"].iloc[-2]) if len(df) >= 2 and is_finite(df["MACD_Hist"].iloc[-2]) else None
    bb_up = float(df["BB_Up"].iloc[-1]) if is_finite(df["BB_Up"].iloc[-1]) else None
    bb_low = float(df["BB_Low"].iloc[-1]) if is_finite(df["BB_Low"].iloc[-1]) else None
    bb_pctb = float(df["BB_PctB"].iloc[-1]) if is_finite(df["BB_PctB"].iloc[-1]) else None
    bb_bw = float(df["BB_BW"].iloc[-1]) if is_finite(df["BB_BW"].iloc[-1]) else None
    bb_squeeze = bool(is_finite(bb_bw) and df["BB_BW"].dropna().shape[0] >= 30 and bb_bw <= float(np.percentile(df["BB_BW"].dropna().tail(120), 25)))
    ttm_squeeze = bool(df["TTM_Squeeze"].iloc[-1]) if "TTM_Squeeze" in df.columns else False

    atr = float(df["ATR"].iloc[-1]) if is_finite(df["ATR"].iloc[-1]) else close * 0.03
    atr_pct = (atr / close * 100.0) if close > 0 else 3.0
    adx = float(df["ADX"].iloc[-1]) if is_finite(df["ADX"].iloc[-1]) else None
    plus_di = float(df["Plus_DI"].iloc[-1]) if is_finite(df["Plus_DI"].iloc[-1]) else None
    minus_di = float(df["Minus_DI"].iloc[-1]) if is_finite(df["Minus_DI"].iloc[-1]) else None
    vol_ratio, vol_note = compute_volume_ratio(df, market, "1d")

    # 스마트머니: OBV, CMF, VWAP20, 매물대 POC, 시장구조 HH/HL
    obv_msg, obv_score = detect_obv_signal(df)
    cmf = float(df["CMF"].iloc[-1]) if is_finite(df["CMF"].iloc[-1]) else None
    vwap20 = float(df["VWAP20"].iloc[-1]) if is_finite(df["VWAP20"].iloc[-1]) else None
    poc, va_low, va_high = compute_volume_profile_poc(df, lookback=120, bins=24)
    struct_msg, struct_score, pivot_lows, pivot_highs = analyze_market_structure(df, lookback=90)

    rng = max(high_p - low_p, 1e-9)
    uw = (high_p - max(open_p, close)) / rng
    lw = (min(open_p, close) - low_p) / rng
    if uw >= 0.45 and (vol_ratio or 0) >= 1.35:
        tail_signal = "긴 윗꼬리 대량 거래 (매물 출회 경고)"
    elif uw >= 0.50:
        tail_signal = "윗꼬리 저항 (차익 실현 압력)"
    elif lw >= 0.45 and (close >= open_p or chg_pct >= -1.0):
        tail_signal = "긴 아래꼬리 (저가 매수세 유입)"
    else:
        tail_signal = "일반 캔들"

    ia = float(df["Ichi_A"].iloc[-1]) if is_finite(df["Ichi_A"].iloc[-1]) else None
    ib = float(df["Ichi_B"].iloc[-1]) if is_finite(df["Ichi_B"].iloc[-1]) else None
    if is_finite(ia) and is_finite(ib):
        ichi_state = "구름대 위 (중기 강세)" if close > max(ia, ib) else ("구름대 아래 (저항 구간)" if close < min(ia, ib) else "구름대 내부 (방향 탐색)")
    else:
        ichi_state = "데이터 축적 중"

    div_msg = detect_rsi_divergence(df)
    hi_52w = float(df["High"].tail(252).max())
    dd_52w = (close - hi_52w) / hi_52w * 100.0 if hi_52w > 0 else 0.0
    f_sub = df.tail(120)
    f_hi, f_lo = float(f_sub["High"].max()), float(f_sub["Low"].min())
    fib_382, fib_500, fib_618 = f_hi - (f_hi - f_lo) * 0.382, f_hi - (f_hi - f_lo) * 0.500, f_hi - (f_hi - f_lo) * 0.618

    # 시장 국면 판별
    if ttm_squeeze:
        regime_tag = "⚡ TTM 스퀴즈 (변동성 폭발 임박)"
    elif is_finite(adx) and adx >= 25:
        regime_tag = "🚀 강한 상승 추세장" if (is_finite(plus_di) and is_finite(minus_di) and plus_di > minus_di) else "📉 강한 하락 추세장"
    elif is_finite(adx) and adx < 18:
        regime_tag = "↔️ 횡보·박스권 (돌파 속임수 주의)"
    else:
        regime_tag = "🔄 추세 전환 탐색 구간"

    # 레버리지 ETF 기초자산 자동 교차 검증
    under_info = None
    under_delta = 0
    sym_up = symbol.strip().upper()
    if check_underlying and sym_up in LEVERAGE_MAP:
        bsym, blbl = LEVERAGE_MAP[sym_up]
        bmkt = "INDEX" if bsym.startswith("^") else ("COIN" if bsym.startswith("KRW-") else "US")
        u_res = analyze_symbol_dual(
            bsym, blbl, bmkt, weather_delta=weather_delta, weather_level=weather_level,
            bench_20d=bench_20d, check_underlying=False,
        )
        if u_res:
            is_inv = sym_up in INVERSE_ETFS
            u_ok = (not u_res["above_ma20"]) if is_inv else u_res["above_ma20"]
            u_w_ok = (u_res["w_trend"] in ("하락 추세", "조정·횡보")) if is_inv else (u_res["w_trend"] in ("상승 추세", "반등 전환 시도"))
            if u_ok and u_w_ok:
                under_delta = 4
                u_status = "기초자산 추세 일치 (정상)"
                u_aligned = True
            elif not u_ok:
                under_delta = -7
                u_status = "기초자산 20일선 이탈 · 페이크 반등 주의" if (not is_inv) else "기초자산 강세 · 인버스 역추세 주의"
                u_aligned = False
            else:
                under_delta = -1
                u_status = "기초자산 주봉/일봉 혼조"
                u_aligned = False
            under_info = {
                "symbol": bsym, "label": blbl, "market": bmkt,
                "price": u_res["price"], "currency": u_res["currency"], "chg_pct": u_res["chg_pct"],
                "above_ma20": u_res["above_ma20"], "w_trend": u_res["w_trend"],
                "swing_score": u_res["swing"]["score"], "status": u_status, "aligned": u_aligned,
            }

    sup_cands = [x for x in ([ma20, ma60, ma200, bb_low, vwap20, poc, va_low, fib_382, fib_500, fib_618] + pivot_lows) if is_finite(x) and x < close]
    res_cands = [x for x in ([float(df["High"].tail(60).max()), float(df["High"].tail(120).max()), bb_up, poc, va_high, hi_52w] + pivot_highs) if is_finite(x) and x > close]

    ctx = {
        "close": close, "cur": cur, "ma5": ma5, "ma20": ma20, "ma60": ma60, "ma200": ma200,
        "above_ma20": above_ma20, "streak": streak, "ma20_slope": ma20_slope,
        "w_above20": w_above20, "w_macd_bull": w_macd_bull,
        "ichi_state": ichi_state, "struct_score": struct_score, "rsi": rsi,
        "macd": macd, "macd_sig": macd_sig, "macd_hist": macd_hist, "macd_hist_prev": macd_hist_prev,
        "macd_gc": bool(df["MACD_GC"].tail(3).any()), "macd_dc": bool(df["MACD_DC"].tail(3).any()),
        "div_msg": div_msg, "vol_ratio": vol_ratio, "chg_pct": chg_pct, "tail_signal": tail_signal,
        "obv_score": obv_score, "cmf": cmf, "vwap20": vwap20, "poc": poc,
        "ma20_disp": ma20_disp, "atr": atr, "atr_pct": atr_pct, "adx": adx,
        "plus_di": plus_di, "minus_di": minus_di, "ttm_squeeze": ttm_squeeze, "bb_squeeze": bb_squeeze,
        "dd_52w": dd_52w, "rs_alpha": rs_alpha, "weather_delta": weather_delta, "under_delta": under_delta,
        "sup_cands": sup_cands, "res_cands": res_cands,
        "recent_lo20": float(df["Low"].tail(20).min()),
    }
    swing = _score_mode(True, ctx)
    long_m = _score_mode(False, ctx)

    # 6대 독립 축 지표 합의도 (Conviction %)
    votes = []
    if w_above20 is not None:
        votes.append(1 if w_above20 else -1)
    votes.append(1 if above_ma20 else -1)
    if is_finite(macd) and is_finite(macd_sig):
        votes.append(1 if macd >= macd_sig else -1)
    sm_vote = (1 if obv_score > 0 else (-1 if obv_score < 0 else 0)) + (1 if (is_finite(cmf) and cmf > 0.02) else (-1 if (is_finite(cmf) and cmf < -0.02) else 0))
    if sm_vote != 0:
        votes.append(1 if sm_vote > 0 else -1)
    if is_finite(rs_alpha):
        votes.append(1 if rs_alpha >= 0 else -1)
    if under_info is not None:
        votes.append(1 if under_info["aligned"] else -1)
    else:
        votes.append(1 if weather_delta >= 0 else -1)

    if votes:
        maj = max(votes.count(1), votes.count(-1))
        conviction_pct = int(round(maj / len(votes) * 100))
        conv_dir = "상승 합의" if votes.count(1) > votes.count(-1) else ("하락 합의" if votes.count(-1) > votes.count(1) else "혼조")
    else:
        conviction_pct, conv_dir = 50, "혼조"

    bt = run_historical_edge_backtest(df)

    # 7단계 자연어 정밀 진단표
    disp_txt = f"{ma20_disp:+.1f}%" if is_finite(ma20_disp) else "-"
    w_rsi_part = f" (주봉 RSI {w_rsi:.1f})" if is_finite(w_rsi) else ""
    above_word = "위" if above_ma20 else "아래"
    rsi_txt = f"{rsi:.1f}" if is_finite(rsi) else "-"
    vol_txt = f"{vol_ratio:.2f}배" if is_finite(vol_ratio) else "-"
    adx_txt = f"{adx:.1f}" if is_finite(adx) else "-"
    cmf_txt = f"{cmf:+.2f}" if is_finite(cmf) else "-"
    vwap_txt = f"{fmt_price(vwap20, cur)} ({'상회' if (is_finite(vwap20) and close >= vwap20) else '하회'})" if is_finite(vwap20) else "-"
    poc_txt = fmt_price(poc, cur) if is_finite(poc) else "-"
    rs_txt = f"{bm_name} 대비 {rs_alpha:+.1f}%" if is_finite(rs_alpha) else "비교 데이터 없음"
    macd_st = "시그널 상회" if (macd or 0) >= (macd_sig or 0) else "시그널 하회"
    macd_z = "0선 위 강세권" if (macd or 0) >= 0 else "0선 아래 약세권"
    sw_bt_txt = f"승률 {bt['swing_wr']:.0f}% · 평균 {bt['swing_avg']:+.1f}% ({bt['swing_n']}회)" if bt["swing_n"] >= 3 else "표본 부족"
    lg_bt_txt = f"승률 {bt['long_wr']:.0f}% · 평균 {bt['long_avg']:+.1f}% ({bt['long_n']}회)" if bt["long_n"] >= 3 else "표본 부족"

    lines = [
        ("① 추세 · 시장 구조", f"주봉 <b>{w_trend}</b>{w_rsi_part} · 일봉 20일선 <b>{above_word} {streak}일째</b> (기울기 {ma20_slope:+.2f}%) · 파동 <b>{struct_msg}</b>."),
        ("② 스마트머니 수급 (OBV·CMF·VWAP)", f"<b>{obv_msg}</b> · CMF(20) <b>{cmf_txt}</b> · 20일 VWAP <b>{vwap_txt}</b>."),
        ("③ 매물대 POC · 가격 위치", f"120봉 최대 매물대(POC) <b>{poc_txt}</b> · 20일선 괴리 <b>{disp_txt}</b> · 52주 고점 대비 <b>{dd_52w:.1f}%</b>."),
        ("④ 탄력 · 다이버전스 · 거래량", f"RSI(14) <b>{rsi_txt}</b> · MACD <b>{macd_st}</b> ({macd_z}) · 다이버전스: <b>{div_msg}</b> · 거래량 <b>{vol_txt}</b> ({tail_signal})."),
        ("⑤ 시장 국면 · 스퀴즈 · 구름대", f"국면 <b>{regime_tag}</b> (ADX {adx_txt}) · 일목 <b>{ichi_state}</b> · 상대강도 <b>{rs_txt}</b>."),
        ("⑥ 3년 과거 유사신호 검증", f"스윙 20일선 돌파 10일 뒤 <b>{sw_bt_txt}</b> / 장투 눌림목 60일 뒤 <b>{lg_bt_txt}</b>."),
        ("⑦ 최종 대응 · 비중 가이드", f"지표 합의도 <b>{conviction_pct}% ({conv_dir})</b> · 스윙 <b>{swing['score']}점 ({swing['alloc_txt']})</b> / 장투 <b>{long_m['score']}점 ({long_m['alloc_txt']})</b>."),
    ]
    if under_info is not None:
        u_pos = "20일선 위" if under_info["above_ma20"] else "20일선 아래"
        lines.insert(0, ("★ 기초자산 교차 검증", f"<b>{under_info['label']}</b> 현재 {fmt_price(under_info['price'], under_info['currency'])} ({u_pos} · 주봉 {under_info['w_trend']}) → <b>{under_info['status']}</b>."))

    under_prompt = f"\n- 기초자산 검증: {under_info['label']} ({under_info['status']}, 스윙 {under_info['swing_score']}점)" if under_info else ""
    gemini_prompt = (
        f"[차트 퀀트 정밀 진단 · 스윙/장투 통합]\n"
        f"- 종목: {label} ({symbol}, {market}) / 기준일: {last_date_str}\n"
        f"- 현재가: {fmt_price(close, cur)} (전일 {chg_pct:+.2f}% / 주간 {week_pct:+.2f}%) | 시장날씨: {weather_level} | 국면: {regime_tag}\n"
        f"- 지표 합의도: {conviction_pct}% ({conv_dir}) | 상대강도(20일): {rs_txt}{under_prompt}\n"
        f"- ⚡ 스윙: {swing['score']}/100 ({swing['verdict']} · {swing['alloc_txt']}) | 눌림 {fmt_price(swing['entry2'], cur)} / 목표 {fmt_price(swing['target1'], cur)} / 경고 {fmt_price(swing['stop_loss'], cur)} (R:R 1:{swing['rr_ratio']:.2f})\n"
        f"- 🐢 장투: {long_m['score']}/100 ({long_m['verdict']} · {long_m['alloc_txt']}) | 눌림 {fmt_price(long_m['entry2'], cur)} / 목표 {fmt_price(long_m['target1'], cur)} / 경고 {fmt_price(long_m['stop_loss'], cur)} (R:R 1:{long_m['rr_ratio']:.2f})\n"
        f"- 추세/구조: 주봉 {w_trend} | 20일선 {above_word} {streak}일 (괴리 {disp_txt}) | {struct_msg}\n"
        f"- 스마트머니: {obv_msg} | CMF {cmf_txt} | VWAP20 {vwap_txt} | 매물대 POC {poc_txt}\n"
        f"- 모멘텀: RSI {rsi_txt} | MACD {macd_st} | 다이버전스: {div_msg} | 거래량 {vol_txt} ({tail_signal})\n"
        f"- 3년 자체 백테스트: 스윙(10일) {sw_bt_txt} / 장투(60일) {lg_bt_txt}\n"
        f"-> 위 퀀트 차트 수치와 최신 뉴스·실적·리스크를 합쳐서 최종 대응 의견을 정리해줘."
    )

    return {
        "symbol": symbol, "label": label, "market": market, "currency": cur, "date": last_date_str,
        "price": close, "chg_pct": chg_pct, "week_pct": week_pct, "ret_20d": ret_20d,
        "swing": swing, "long": long_m,
        "w_trend": w_trend, "above_ma20": above_ma20, "streak": streak,
        "ma20": ma20, "ma20_disp": ma20_disp, "ma20_slope": ma20_slope,
        "rsi": rsi, "bb_pctb": bb_pctb, "bb_squeeze": bb_squeeze, "ttm_squeeze": ttm_squeeze,
        "atr_pct": atr_pct, "adx": adx, "vol_ratio": vol_ratio, "vol_note": vol_note,
        "tail_signal": tail_signal, "ichi_state": ichi_state, "div_msg": div_msg,
        "obv_msg": obv_msg, "cmf": cmf, "vwap20": vwap20, "poc": poc,
        "struct_msg": struct_msg, "regime_tag": regime_tag,
        "rs_alpha": rs_alpha, "bm_name": bm_name,
        "conviction_pct": conviction_pct, "conv_dir": conv_dir,
        "under_info": under_info, "bt": bt,
        "dd_52w": dd_52w, "fib_382": fib_382, "fib_500": fib_500, "fib_618": fib_618,
        "lines": lines, "gemini_prompt": gemini_prompt, "df": df,
    }


# ==============================================================================
# 7. 차트 렌더러 (터치 차트 + Plotly 폴백)
# ==============================================================================
def _clean_js(v):
    try:
        fv = float(v)
        return fv if math.isfinite(fv) else None
    except Exception:
        return None


def render_tv_chart(
    df: pd.DataFrame, currency: str, is_intraday: bool,
    show_ma: bool, show_bb: bool, show_vol: bool, show_rsi: bool, show_macd: bool,
    use_log: bool, price_lines: List[Dict], height_px: int = 385,
) -> None:
    sub = df.tail(320).copy().sort_index()
    if sub.empty:
        return
    candles, vols, ma5_d, ma20_d, ma60_d, ma200_d, bbu_d, bbl_d = [], [], [], [], [], [], [], []
    rsi_d, macd_d, macds_d, macdh_d, markers = [], [], [], [], []
    seen = set()

    for i in range(len(sub)):
        ts_val = sub.index[i]
        tk = int((ts_val - pd.Timestamp("1970-01-01")) // pd.Timedelta("1s")) if is_intraday else ts_val.strftime("%Y-%m-%d")
        if tk in seen:
            continue
        o, h, l, c = _clean_js(sub["Open"].iloc[i]), _clean_js(sub["High"].iloc[i]), _clean_js(sub["Low"].iloc[i]), _clean_js(sub["Close"].iloc[i])
        if None in (o, h, l, c):
            continue
        seen.add(tk)
        v = _clean_js(sub["Volume"].iloc[i]) or 0.0
        candles.append({"time": tk, "open": o, "high": h, "low": l, "close": c})
        vols.append({"time": tk, "value": v, "color": "rgba(240,68,82,0.36)" if c >= o else "rgba(49,130,246,0.36)"})

        for col, arr in (("MA5", ma5_d), ("MA20", ma20_d), ("MA60", ma60_d), ("MA200", ma200_d)):
            if col in sub.columns:
                val = _clean_js(sub[col].iloc[i])
                if val is not None:
                    arr.append({"time": tk, "value": val})
        if "BB_Up" in sub.columns:
            u, b = _clean_js(sub["BB_Up"].iloc[i]), _clean_js(sub["BB_Low"].iloc[i])
            if u is not None and b is not None:
                bbu_d.append({"time": tk, "value": u})
                bbl_d.append({"time": tk, "value": b})
        if "RSI" in sub.columns:
            rv = _clean_js(sub["RSI"].iloc[i])
            if rv is not None:
                rsi_d.append({"time": tk, "value": rv})
        if "MACD" in sub.columns:
            mv, ms, mh = _clean_js(sub["MACD"].iloc[i]), _clean_js(sub["MACD_Sig"].iloc[i]), _clean_js(sub["MACD_Hist"].iloc[i])
            if mv is not None:
                macd_d.append({"time": tk, "value": mv})
            if ms is not None:
                macds_d.append({"time": tk, "value": ms})
            if mh is not None:
                macdh_d.append({"time": tk, "value": mh, "color": "rgba(240,68,82,0.5)" if mh >= 0 else "rgba(49,130,246,0.5)"})
        if (not is_intraday) and i >= max(0, len(sub) - 150):
            if "MA20_Break_Up" in sub.columns and bool(sub["MA20_Break_Up"].iloc[i]):
                markers.append({"time": tk, "position": "belowBar", "color": "#0CA678", "shape": "arrowUp", "text": "20돌파"})
            elif "MA20_Break_Dn" in sub.columns and bool(sub["MA20_Break_Dn"].iloc[i]):
                markers.append({"time": tk, "position": "aboveBar", "color": "#E03131", "shape": "arrowDown", "text": "20이탈"})
            elif "MACD_GC" in sub.columns and bool(sub["MACD_GC"].iloc[i]):
                markers.append({"time": tk, "position": "belowBar", "color": "#D97706", "shape": "circle", "text": "GC"})

    if is_intraday:
        z_html = '<button class="zbtn" data-bars="36">3시간</button><button class="zbtn" data-bars="72">6시간</button><button class="zbtn active" data-bars="9999">1일 전체</button>'
        def_bars = 9999
        leg_html = '<span style="color:#D97706;">— 5봉선</span><span style="color:#F04452;">— 20봉선</span><span style="color:#0CA678;">— 60봉선</span><span style="color:#6B7684;">· 5분봉 (진단 점수는 일봉)</span>'
    else:
        z_html = '<button class="zbtn" data-bars="22">1개월</button><button class="zbtn active" data-bars="65">3개월</button><button class="zbtn" data-bars="130">6개월</button><button class="zbtn" data-bars="252">1년</button><button class="zbtn" data-bars="9999">전체</button>'
        def_bars = 65
        leg_html = '<span style="color:#D97706;">— 5선</span><span style="color:#F04452;">— 20선</span><span style="color:#0CA678;">— 60선</span><span style="color:#7C3AED;">— 200선</span><span style="color:#9333EA;">-- POC매물대</span><span style="color:#0CA678;">▲ 20돌파</span><span style="color:#E03131;">▼ 20이탈</span>'

    payload = {
        "currency": currency, "isIntraday": is_intraday, "defaultBars": def_bars,
        "candles": candles, "vols": vols,
        "ma5": ma5_d if show_ma else [], "ma20": ma20_d if show_ma else [],
        "ma60": ma60_d if show_ma else [], "ma200": ma200_d if show_ma else [],
        "bbu": bbu_d if show_bb else [], "bbl": bbl_d if show_bb else [],
        "rsi": rsi_d if show_rsi else [], "macd": macd_d if show_macd else [],
        "macds": macds_d if show_macd else [], "macdh": macdh_d if show_macd else [],
        "markers": markers, "priceLines": price_lines,
        "showVol": show_vol, "showRsi": show_rsi, "showMacd": show_macd,
        "useLog": use_log, "mainH": height_px,
    }
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    total_h = height_px + 86 + (116 if show_rsi else 0) + (116 if show_macd else 0)

    chart_html = f"""<!DOCTYPE html><html><head><meta charset="utf-8" /><meta name="viewport" content="width=device-width,initial-scale=1" />
<style>
*{{box-sizing:border-box;margin:0;padding:0;}}body{{background:transparent;color:#191F28;font-family:-apple-system,BlinkMacSystemFont,'Apple SD Gothic Neo','Pretendard',sans-serif;overflow:hidden;}}
.wrap{{background:#FFF;border:1px solid #E5E8EB;border-radius:16px;padding:11px 11px 9px 11px;}}
.topbar{{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px;}}
.hud{{font-size:12px;color:#4E5968;}}.hud b{{color:#191F28;}}
.zoom-bar{{display:flex;gap:5px;flex-wrap:wrap;}}
.zbtn{{background:#F2F4F6;border:1px solid #E5E8EB;color:#4E5968;border-radius:999px;padding:3px 10px;font-size:11px;font-weight:700;cursor:pointer;}}
.zbtn.active,.zbtn:hover{{background:#3182F6;border-color:#3182F6;color:#FFF;}}
.legend-row{{display:flex;gap:10px;flex-wrap:wrap;font-size:11px;color:#6B7684;margin-bottom:5px;font-weight:600;}}
.pane-lbl{{font-size:11px;color:#4E5968;font-weight:700;padding:6px 2px 2px 2px;}}
</style>
<script src="https://unpkg.com/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js"></script>
</head><body><div class="wrap" id="wrap">
<div class="topbar"><div class="hud" id="hud">드래그·핀치줌으로 차트를 확대/이동하세요.</div><div class="zoom-bar">{z_html}</div></div>
<div class="legend-row">{leg_html}</div>
<div id="mainChart"></div>
<div id="rsiWrap" style="display:none;"><div class="pane-lbl">RSI (Wilder 14)</div><div id="rsiChart"></div></div>
<div id="macdWrap" style="display:none;"><div class="pane-lbl">MACD</div><div id="macdChart"></div></div>
</div><script>
const P={data_json};
if(typeof LightweightCharts==='undefined'){{document.getElementById('wrap').innerHTML='<div style="padding:36px;text-align:center;color:#4E5968;font-size:13px;">터치 차트 로드 실패 · 사이드바에서 Plotly 차트로 전환해 주세요.</div>';}}
else{{
const base=(h,st)=>({{width:Math.max(260,document.getElementById('wrap').clientWidth-24),height:h,layout:{{background:{{type:'solid',color:'#FFF'}},textColor:'#4E5968',fontSize:11}},grid:{{vertLines:{{color:'#F0F2F5'}},horzLines:{{color:'#F0F2F5'}}}},crosshair:{{mode:LightweightCharts.CrosshairMode.Normal}},rightPriceScale:{{borderColor:'#E5E8EB',minimumWidth:64}},timeScale:{{borderColor:'#E5E8EB',visible:st,timeVisible:P.isIntraday,secondsVisible:false,rightOffset:6}},handleScroll:{{mouseWheel:true,pressedMouseMove:true,horzTouchDrag:true,vertTouchDrag:false}},handleScale:{{axisPressedMouseMove:true,mouseWheel:true,pinch:true}}}});
const hasSub=P.showRsi||P.showMacd;
const mc=LightweightCharts.createChart(document.getElementById('mainChart'),base(P.mainH,!hasSub));
if(P.useLog)mc.priceScale('right').applyOptions({{mode:LightweightCharts.PriceScaleMode.Logarithmic}});
const cs=mc.addCandlestickSeries({{upColor:'#F04452',downColor:'#3182F6',borderVisible:false,wickUpColor:'#F04452',wickDownColor:'#3182F6'}});
cs.setData(P.candles); if(P.markers.length)cs.setMarkers(P.markers);
if(P.showVol){{const vs=mc.addHistogramSeries({{priceFormat:{{type:'volume'}},priceScaleId:''}});vs.priceScale().applyOptions({{scaleMargins:{{top:0.80,bottom:0}}}});vs.setData(P.vols);}}
const addL=(d,c,w,s)=>{{if(!d||!d.length)return;mc.addLineSeries({{color:c,lineWidth:w,lineStyle:s||0,priceLineVisible:false,lastValueVisible:false,crosshairMarkerVisible:false}}).setData(d);}};
addL(P.ma5,'#D97706',1.2);addL(P.ma20,'#F04452',2);addL(P.ma60,'#0CA678',1.5);addL(P.ma200,'#7C3AED',1.5);
addL(P.bbu,'rgba(107,118,132,0.5)',1,LightweightCharts.LineStyle.Dotted);addL(P.bbl,'rgba(107,118,132,0.5)',1,LightweightCharts.LineStyle.Dotted);
P.priceLines.forEach(pl=>cs.createPriceLine({{price:Number(pl.price),color:pl.color,lineWidth:1,lineStyle:LightweightCharts.LineStyle.Dashed,axisLabelVisible:true,title:pl.title}}));
const all=[mc];
if(P.showRsi&&P.rsi.length){{document.getElementById('rsiWrap').style.display='block';const rc=LightweightCharts.createChart(document.getElementById('rsiChart'),base(96,!P.showMacd));const rs=rc.addLineSeries({{color:'#7C3AED',lineWidth:1.6,priceLineVisible:false}});rs.setData(P.rsi);[30,50,70].forEach(lv=>rs.createPriceLine({{price:lv,color:lv===50?'#CBD5E1':'rgba(240,68,82,0.45)',lineWidth:1,lineStyle:LightweightCharts.LineStyle.Dashed,axisLabelVisible:true,title:''}}));all.push(rc);}}
if(P.showMacd&&P.macd.length){{document.getElementById('macdWrap').style.display='block';const dc=LightweightCharts.createChart(document.getElementById('macdChart'),base(96,true));dc.addHistogramSeries({{priceLineVisible:false,lastValueVisible:false}}).setData(P.macdh);dc.addLineSeries({{color:'#0284C7',lineWidth:1.5,priceLineVisible:false}}).setData(P.macd);dc.addLineSeries({{color:'#EA580C',lineWidth:1.3,priceLineVisible:false}}).setData(P.macds);all.push(dc);}}
let sy=false;all.forEach((s,i)=>s.timeScale().subscribeVisibleLogicalRangeChange(r=>{{if(sy||!r)return;sy=true;all.forEach((d,j)=>{{if(i!==j)d.timeScale().setVisibleLogicalRange(r);}});sy=false;}}));
const ft=t=>typeof t==='number'?new Date(t*1000).toISOString().slice(5,16).replace('T',' '):String(t);
const fn=n=>n==null||isNaN(n)?'-':((P.currency==='KRW'||P.currency==='JPY')?(Math.abs(n)>=100?Math.round(n).toLocaleString():n.toFixed(2)):(Math.abs(n)>=1000?n.toLocaleString(undefined,{{maximumFractionDigits:1}}):(Math.abs(n)>=1?n.toFixed(2):n.toFixed(4))));
const hud=document.getElementById('hud');
const sh=(t,c)=>{{if(!c)return;const cl=c.close>=c.open?'#E03131':'#1B64DA';hud.innerHTML=`<b>${{ft(t)}}</b> &nbsp; 시 ${{fn(c.open)}} · 고 <span style="color:#E03131">${{fn(c.high)}}</span> · 저 <span style="color:#1B64DA">${{fn(c.low)}}</span> · 종 <b style="color:${{cl}}">${{fn(c.close)}}</b>`;}};
if(P.candles.length)sh(P.candles[P.candles.length-1].time,P.candles[P.candles.length-1]);
mc.subscribeCrosshairMove(p=>{{if(!p||p.time===undefined){{if(P.candles.length)sh(P.candles[P.candles.length-1].time,P.candles[P.candles.length-1]);return;}}const d=p.seriesData.get(cs);if(d)sh(p.time,d);}});
const sb=n=>{{const t=P.candles.length;if(n>=t)mc.timeScale().fitContent();else mc.timeScale().setVisibleLogicalRange({{from:t-n,to:t+4}});}};
sb(P.defaultBars);
document.querySelectorAll('.zbtn').forEach(b=>b.addEventListener('click',()=>{{document.querySelectorAll('.zbtn').forEach(x=>x.classList.remove('active'));b.classList.add('active');sb(Number(b.dataset.bars));}}));
new ResizeObserver(()=>{{const w=Math.max(260,document.getElementById('wrap').clientWidth-24);all.forEach(ch=>ch.applyOptions({{width:w}}));}}).observe(document.getElementById('wrap'));
}}
</script></body></html>"""
    components.html(chart_html, height=total_h, scrolling=False)


def render_plotly_chart(
    df: pd.DataFrame, tf_code: str, market: str,
    show_ma: bool, show_bb: bool, show_vol: bool, show_rsi: bool, show_macd: bool,
    use_log: bool, price_lines: List[Dict],
) -> None:
    is_intra = tf_code == "5m"
    sub = df.tail(288 if is_intra else 180).copy()
    if sub.empty:
        return
    rows = 1 + int(show_vol) + int(show_rsi) + int(show_macd)
    heights = [0.54] + ([0.14] if show_vol else []) + ([0.16] if show_rsi else []) + ([0.16] if show_macd else [])
    th = sum(heights)
    fig = make_subplots(rows=rows, cols=1, shared_xaxes=True, vertical_spacing=0.03, row_heights=[x / th for x in heights])
    fig.add_trace(
        go.Candlestick(x=sub.index, open=sub["Open"], high=sub["High"], low=sub["Low"], close=sub["Close"],
                       increasing_line_color="#F04452", increasing_fillcolor="#F04452",
                       decreasing_line_color="#3182F6", decreasing_fillcolor="#3182F6", name="캔들"),
        row=1, col=1,
    )
    if show_ma:
        for col, clr, w in (("MA5", "#D97706", 1.1), ("MA20", "#F04452", 1.8), ("MA60", "#0CA678", 1.3), ("MA200", "#7C3AED", 1.3)):
            if col in sub.columns:
                fig.add_trace(go.Scatter(x=sub.index, y=sub[col], name=col, line=dict(color=clr, width=w)), row=1, col=1)
    if show_bb and "BB_Up" in sub.columns:
        fig.add_trace(go.Scatter(x=sub.index, y=sub["BB_Up"], name="BB상단", line=dict(color="rgba(107,118,132,0.5)", dash="dot", width=1)), row=1, col=1)
        fig.add_trace(go.Scatter(x=sub.index, y=sub["BB_Low"], name="BB하단", line=dict(color="rgba(107,118,132,0.5)", dash="dot", width=1), fill="tonexty", fillcolor="rgba(107,118,132,0.06)"), row=1, col=1)
    for pl in price_lines:
        fig.add_hline(y=float(pl["price"]), line_dash="dash", line_color=pl["color"], line_width=1, annotation_text=pl["title"], row=1, col=1)
    cr = 2
    if show_vol:
        vc = ["#F04452" if c >= o else "#3182F6" for o, c in zip(sub["Open"], sub["Close"])]
        fig.add_trace(go.Bar(x=sub.index, y=sub["Volume"], marker_color=vc, name="거래량", opacity=0.6), row=cr, col=1)
        cr += 1
    if show_rsi:
        fig.add_trace(go.Scatter(x=sub.index, y=sub["RSI"], name="RSI", line=dict(color="#7C3AED", width=1.6)), row=cr, col=1)
        fig.add_hrect(y0=30, y1=70, fillcolor="rgba(124,58,237,0.06)", line_width=0, row=cr, col=1)
        cr += 1
    if show_macd:
        hc = ["#F04452" if (is_finite(x) and x >= 0) else "#3182F6" for x in sub["MACD_Hist"]]
        fig.add_trace(go.Bar(x=sub.index, y=sub["MACD_Hist"], marker_color=hc, name="Hist", opacity=0.6), row=cr, col=1)
        fig.add_trace(go.Scatter(x=sub.index, y=sub["MACD"], name="MACD", line=dict(color="#0284C7", width=1.4)), row=cr, col=1)
        fig.add_trace(go.Scatter(x=sub.index, y=sub["MACD_Sig"], name="Sig", line=dict(color="#EA580C", width=1.2)), row=cr, col=1)
    if tf_code == "1d" and (market or "").upper() not in ("COIN", "CRYPTO"):
        fig.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])
    if is_intra:
        fig.update_xaxes(tickformat="%H:%M")
    if use_log:
        fig.update_yaxes(type="log", row=1, col=1)
    fig.update_layout(template="plotly_white", paper_bgcolor="#FFF", plot_bgcolor="#FFF", height=370 + 110 * (rows - 1), margin=dict(l=8, r=8, t=24, b=10), xaxis_rangeslider_visible=False, legend=dict(orientation="h", y=1.02, x=0, font=dict(size=10)), hovermode="x unified")
    st.plotly_chart(fig, use_container_width=True)


# ==============================================================================
# 8. 뉴스 (when:7d / when:1d) · 신기술(HN) · SEC 공시
# ==============================================================================
def format_rss_date(pub_raw: str, show_time: bool = False) -> str:
    if not pub_raw:
        return ""
    try:
        p = parsedate_to_datetime(pub_raw)
        if p.tzinfo is not None:
            p = p.astimezone(dt.timezone(dt.timedelta(hours=9)))
        return p.strftime("%m-%d %H:%M") if show_time else p.strftime("%m-%d")
    except Exception:
        return pub_raw[:16]


@st.cache_data(ttl=600, show_spinner=False)
def fetch_google_news(query: str, lang: str = "ko", limit: int = 7, when_days: Optional[int] = None) -> List[Dict]:
    qf = query.strip()
    if when_days and when_days > 0 and "when:" not in qf:
        qf = f"{qf} when:{int(when_days)}d"
    enc = quote(qf)
    url = (
        f"https://news.google.com/rss/search?q={enc}&hl=ko&gl=KR&ceid=KR:ko"
        if lang == "ko"
        else f"https://news.google.com/rss/search?q={enc}&hl=en-US&gl=US&ceid=US:en"
    )
    items = []
    try:
        r = requests.get(url, headers=HEADERS, timeout=9)
        if not r.ok:
            return []
        root = ET.fromstring(r.content)
        for el in root.findall(".//item")[:limit]:
            title = (el.findtext("title") or "").strip()
            link = (el.findtext("link") or "").strip()
            pub = (el.findtext("pubDate") or "").strip()
            src = el.find("source")
            sn = src.text.strip() if src is not None and src.text else ""
            if sn and title.endswith(f" - {sn}"):
                title = title[: -(len(sn) + 3)].strip()
            items.append({"title": title, "link": link, "published": format_rss_date(pub, show_time=(when_days == 1)), "source": sn})
    except Exception:
        return []
    return items


@st.cache_data(ttl=600, show_spinner=False)
def fetch_hn_tech(query: str, limit: int = 6) -> List[Dict]:
    try:
        r = requests.get("https://hn.algolia.com/api/v1/search_by_date", params={"query": query, "tags": "story", "hitsPerPage": limit}, headers=HEADERS, timeout=9)
        if not r.ok:
            return []
        return [
            {
                "title": h.get("title") or "",
                "points": h.get("points", 0) or 0,
                "comments": h.get("num_comments", 0) or 0,
                "date": str(h.get("created_at", ""))[:10],
                "url": h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID', '')}",
            }
            for h in r.json().get("hits", [])
        ]
    except Exception:
        return []


@st.cache_data(ttl=86400, show_spinner=False)
def get_sec_cik_map() -> Dict[str, str]:
    cmap = dict(STATIC_CIK_MAP)
    try:
        r = requests.get("https://www.sec.gov/files/company_tickers.json", headers=SEC_HEADERS, timeout=10)
        if r.ok:
            for v in r.json().values():
                tkr, cid = str(v.get("ticker", "")).upper(), v.get("cik_str")
                if tkr and cid is not None:
                    cmap[tkr] = str(cid).zfill(10)
    except Exception:
        pass
    return cmap


@st.cache_data(ttl=900, show_spinner=False)
def fetch_sec_filings(symbol: str, limit: int = 15) -> Tuple[List[Dict], str]:
    cik = get_sec_cik_map().get(symbol.upper().strip())
    if not cik:
        return [], ""
    try:
        r = requests.get(f"https://data.sec.gov/submissions/CIK{cik}.json", headers=SEC_HEADERS, timeout=10)
        if not r.ok:
            return [], cik
        rec = r.json().get("filings", {}).get("recent", {})
        targets = {"4", "144", "8-K", "10-Q", "10-K", "S-3"}
        cnum = str(int(cik))
        out = []
        for fm, fd, acc, doc in zip(rec.get("form", []), rec.get("filingDate", []), rec.get("accessionNumber", []), rec.get("primaryDocument", [])):
            if fm in targets:
                acc_clean = str(acc).replace("-", "")
                out.append({"form": fm, "date": fd, "doc": doc, "url": f"https://www.sec.gov/Archives/edgar/data/{cnum}/{acc_clean}/{doc}"})
            if len(out) >= limit:
                break
        return out, cik
    except Exception:
        return [], cik


# ==============================================================================
# 9. 사이드바
# ==============================================================================
cur_sel = normalize_item(st.session_state.get("selected_item")) or dict(DEFAULT_PORTFOLIO[0])
cur_sel_sym = cur_sel["symbol"]

with st.sidebar:
    st.markdown('<div style="font-size:0.95rem;font-weight:800;margin-bottom:2px;">📌 고정 관심 종목</div>', unsafe_allow_html=True)
    for fx in DEFAULT_FIXED_WATCHLIST:
        btn_lbl = f"{fx['market']}  {fx['label']} ({fx['symbol']})"
        if st.button(btn_lbl, key=f"fix_{fx['symbol']}", use_container_width=True):
            st.session_state["pending_select_item"] = dict(fx)
            st.session_state["pending_nav_tab"] = "📊 차트 정밀 진단"
            st.rerun()

    st.divider()
    st.markdown('<div style="font-size:0.95rem;font-weight:800;margin-bottom:2px;">💼 내 포트폴리오</div>', unsafe_allow_html=True)
    if st.button("🔄 최신 데이터 새로고침", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    with st.form("add_port_form", clear_on_submit=True):
        c_in, c_bt = st.columns([3.0, 1.4])
        with c_in:
            new_q = st.text_input("종목 추가", placeholder="삼성전자, 리플, NVDA", label_visibility="collapsed")
        with c_bt:
            add_ok = st.form_submit_button("추가", use_container_width=True, type="primary")
        if add_ok and new_q.strip():
            it = resolve_symbol(new_q.strip())
            added = add_to_portfolio(it)
            st.session_state["pending_select_item"] = it
            it_lbl = it["label"]
            st.session_state["pending_toast"] = f"'{it_lbl}' 추가 완료" if added else f"'{it_lbl}'은(는) 이미 있습니다."
            st.rerun()

    pf_list = normalize_portfolio(st.session_state.get("portfolio", []))
    for idx, pit in enumerate(pf_list):
        psym = pit["symbol"]
        pc1, pc2 = st.columns([4.0, 1.2])
        with pc1:
            is_c = cur_sel_sym == psym
            slbl = pit["label"] if len(pit["label"]) <= 16 else pit["label"][:15] + "…"
            dot = "● " if is_c else ""
            if st.button(f"{dot}{slbl}", key=f"pf_{psym}_{idx}", use_container_width=True, type="primary" if is_c else "secondary"):
                st.session_state["pending_select_item"] = dict(pit)
                st.session_state["pending_nav_tab"] = "📊 차트 정밀 진단"
                st.rerun()
        with pc2:
            if st.button("✕", key=f"pfd_{psym}_{idx}", use_container_width=True, help="삭제"):
                remove_from_portfolio(psym)
                p_lbl = pit["label"]
                st.session_state["pending_toast"] = f"'{p_lbl}' 삭제 완료"
                st.rerun()

    st.divider()
    with st.expander("⚙️ 차트 세부 옵션", expanded=False):
        chart_engine = st.radio("차트 엔진", ["터치 차트 (모바일 최적화)", "Plotly 정밀 차트"], index=0)
        chart_line_ref = st.radio("차트 참고선 기준", ["⚡ 스윙 기준선", "🐢 장투 기준선"], index=0)
        show_poc_line = st.checkbox("최대 매물대(POC) 선 표시", value=True)
        show_ma = st.checkbox("이동평균선 (5·20·60·200)", value=True)
        show_bb = st.checkbox("볼린저밴드 표시", value=True)
        show_vol = st.checkbox("거래량 막대 표시", value=True)
        show_rsi = st.checkbox("RSI 보조 패널", value=True)
        show_macd = st.checkbox("MACD 보조 패널", value=True)
        use_log = st.checkbox("로그 스케일 (장투·코인 추천)", value=False)
        bb_period = st.number_input("볼린저 기간", 10, 60, 20)
        bb_std = st.number_input("볼린저 배수", 1.0, 3.5, 2.0, step=0.1)
        rsi_period = st.number_input("RSI 기간", 7, 30, 14)
        macd_fast = st.number_input("MACD Fast", 5, 20, 12)
        macd_slow = st.number_input("MACD Slow", 15, 45, 26)
        macd_signal = st.number_input("MACD Signal", 4, 20, 9)


# ==============================================================================
# 10. 상단 헤더 · 통합 검색 · 메뉴 탭 · 글로벌 8대 지표
# ==============================================================================
st.markdown(
    '<div class="app-brand">'
    '<div><h1 class="app-title">국장/미장/코인</h1>'
    '<div class="app-sub">퀀트 차트 분석 · 스윙/장투 동시 진단 · 섹터별 모닝 신문</div></div>'
    '<div class="brand-pill">스윙 + 장투 통합 엔진</div></div>',
    unsafe_allow_html=True,
)

with st.form("main_search_form", clear_on_submit=False):
    sc1, sc2 = st.columns([4.6, 1.25])
    with sc1:
        search_txt = st.text_input("종목·코인 검색", placeholder="예: 하모닉드라이브, 코닝, 엔비디아, 삼성전자, 비트코인, 리플, SOXL", label_visibility="collapsed")
    with sc2:
        do_search = st.form_submit_button("🔍 검색 · 진단", type="primary", use_container_width=True)
    if do_search and search_txt.strip():
        st.session_state["pending_select_item"] = resolve_symbol(search_txt.strip())
        st.session_state["pending_nav_tab"] = "📊 차트 정밀 진단"
        st.rerun()

active_tab = st.radio(
    "메뉴",
    ["📊 차트 정밀 진단", "🚦 포트폴리오 신호판", "🗞️ 주간 모닝 신문", "📰 뉴스 · 신기술 레이더", "🏛️ SEC 공시"],
    key="active_tab",
    horizontal=True,
    label_visibility="collapsed",
)

overview = fetch_market_overview()
w_info, m_map, bench_20d = overview["weather"], overview["metrics"], overview["bench_20d"]

w_col = w_info["color"]
st.markdown(
    f'<div class="weather-banner"><div class="weather-dot" style="background:{w_col};box-shadow:0 0 0 4px {w_col}22;"></div>'
    f'<div><div class="weather-title">{html.escape(w_info["title"])}</div>'
    f'<div class="weather-desc">{html.escape(w_info["desc"])}</div></div></div>',
    unsafe_allow_html=True,
)

usdkrw_val = m_map["usdkrw"]["value"] if is_finite(m_map["usdkrw"]["value"]) else 1350.0


def build_ticker_card(key: str) -> str:
    d = m_map[key]
    v, pct = d["value"], d["pct"]
    dt_tag = f'<span class="t-note">{html.escape(d["date"])}</span>' if d["date"] else ""
    if not is_finite(v):
        pt = "-"
    elif key == "btc":
        pt = f"${v:,.0f}"
    elif key in ("usdkrw", "jpykrw"):
        pt = f"{v:,.1f}원"
    elif key == "vix":
        pt = f"{v:,.2f}"
    else:
        pt = f"{v:,.1f}"
    note = ("20선+" if d["above20"] else "20선-") if (key in ("sp500", "nasdaq", "kospi", "kosdaq") and d["above20"] is not None) else ""
    btc_n = f'<span class="t-note">≈ {v * usdkrw_val / 1e8:.2f}억</span>' if (key == "btc" and is_finite(v)) else ""
    suf = f" ({note})" if note else ""
    lbl_esc = html.escape(d["label"])
    return f'<div class="t-card"><div class="t-label"><span>{lbl_esc}</span>{dt_tag}</div><div class="t-price">{html.escape(pt)}</div><div class="t-meta">{change_badge_html(pct, suf)}{btc_n}</div></div>'


st.markdown(
    '<div class="ticker-grid">' + "".join(build_ticker_card(k) for k in ("sp500", "nasdaq", "kospi", "kosdaq", "btc", "usdkrw", "jpykrw", "vix")) + "</div>",
    unsafe_allow_html=True,
)

sel = normalize_item(st.session_state.get("selected_item")) or dict(DEFAULT_PORTFOLIO[0])
sel_sym, sel_lbl, sel_mkt = sel["symbol"], sel["label"], sel["market"]


def render_mode_card_html(tag_txt: str, mdata: Dict, price: float, cur: str, bt_line: str) -> str:
    vc = mdata["v_color"]
    e2_pct = (mdata["entry2"] - price) / price * 100.0
    t1_pct = (mdata["target1"] - price) / price * 100.0
    sl_pct = (mdata["stop_loss"] - price) / price * 100.0
    rr_c = "#0CA678" if mdata["rr_ratio"] >= 2.0 else ("#D97706" if mdata["rr_ratio"] >= 1.2 else "#E03131")
    mp_html = "".join(
        f'<div class="mp-item"><div class="mp-lbl">{html.escape(nm)}</div><div class="mp-val">{val}/{mx}</div>'
        f'<div class="mp-bar"><div class="mp-fill" style="width:{min(100, int(val / mx * 100))}%;background:{clr};"></div></div></div>'
        for nm, val, mx, clr in mdata["pillars"]
    )
    e2_s = html.escape(fmt_price(mdata["entry2"], cur))
    t1_s = html.escape(fmt_price(mdata["target1"], cur))
    sl_s = html.escape(fmt_price(mdata["stop_loss"], cur))
    alloc_esc = html.escape(mdata["alloc_txt"])
    return (
        f'<div class="mode-card" style="border-top:4px solid {vc};">'
        f'<div class="mode-head"><span class="mode-tag">{html.escape(tag_txt)}</span>'
        f'<span class="mode-score" style="color:{vc};background:{vc}18;">{mdata["score"]} / 100</span></div>'
        f'<div class="mode-verdict" style="color:{vc};">{mdata["v_icon"]} {html.escape(mdata["verdict"])}</div>'
        f'<div class="mode-summary">{html.escape(mdata["v_summary"])}</div>'
        f'<div class="mini-pillars">{mp_html}</div>'
        f'<div class="mode-prices">'
        f'<div class="mp-box"><div class="mp-plbl">2차 눌림</div><div class="mp-pval" style="color:#0CA678;">{e2_s}</div><div class="mp-psub">{e2_pct:+.1f}%</div></div>'
        f'<div class="mp-box"><div class="mp-plbl">1차 목표</div><div class="mp-pval" style="color:#0284C7;">{t1_s}</div><div class="mp-psub">{t1_pct:+.1f}%</div></div>'
        f'<div class="mp-box"><div class="mp-plbl">경고선</div><div class="mp-pval" style="color:#E03131;">{sl_s}</div><div class="mp-psub">{sl_pct:+.1f}%</div></div>'
        f'<div class="mp-box"><div class="mp-plbl">손익비</div><div class="mp-pval" style="color:{rr_c};">1 : {mdata["rr_ratio"]:.2f}</div><div class="mp-psub">R:R</div></div>'
        f'</div>'
        f'<div class="mode-foot"><span>💼 권장 비중: <b>{alloc_esc}</b></span><span>📊 3년 검증: <b>{html.escape(bt_line)}</b></span></div>'
        f'</div>'
    )


# ==============================================================================
# TAB 1: 차트 정밀 진단 (스윙 + 장투 동시 출력 · 고도화 퀀트 연산)
# ==============================================================================
if active_tab == "📊 차트 정밀 진단":
    with st.spinner(f"{sel_lbl} 스윙 · 장투 퀀트 정밀 연산 중..."):
        res = analyze_symbol_dual(
            symbol=sel_sym, label=sel_lbl, market=sel_mkt,
            weather_delta=w_info["score_delta"], weather_level=w_info["level"],
            bench_20d=bench_20d,
            bb_period=int(bb_period), bb_std=float(bb_std), rsi_period=int(rsi_period),
            macd_fast=int(macd_fast), macd_slow=int(macd_slow), macd_signal=int(macd_signal),
            check_underlying=True,
        )
    if res is None:
        st.error(f"**{sel_lbl} ({sel_sym})** 데이터를 불러오지 못했습니다. 티커 철자를 확인해 주세요.")
        st.stop()

    in_pf = any(x["symbol"] == sel_sym for x in normalize_portfolio(st.session_state.get("portfolio", [])))
    cur = res["currency"]

    rs_chip = f"{res['bm_name']} 대비 {res['rs_alpha']:+.1f}%" if is_finite(res["rs_alpha"]) else "상대강도 -"
    cmf_chip = f"CMF {res['cmf']:+.2f}" if is_finite(res["cmf"]) else "CMF -"
    conv_col = "#0CA678" if res["conviction_pct"] >= 75 else ("#D97706" if res["conviction_pct"] >= 60 else "#6B7684")
    hc1, hc2 = st.columns([4.1, 1.45])
    with hc1:
        st.markdown(
            f'<div class="hero-card"><div class="hero-top">'
            f'<div><span class="hero-name">{html.escape(res["label"])}</span><span class="mkt-pill">{html.escape(market_badge_text(res["market"]))}</span></div>'
            f'<div class="hero-date">{html.escape(res["date"])} 기준</div></div>'
            f'<div class="hero-price-row"><span class="hero-price">{html.escape(fmt_price(res["price"], cur))}</span>'
            f'{change_badge_html(res["chg_pct"])}<span class="t-note">주간 {res["week_pct"]:+.2f}% · ATR {res["atr_pct"]:.1f}%</span></div>'
            f'<div class="quant-strip">'
            f'<span class="q-chip">{html.escape(res["regime_tag"])}</span>'
            f'<span class="q-chip" style="color:{conv_col};background:{conv_col}15;">지표 합의도 {res["conviction_pct"]}% ({html.escape(res["conv_dir"])})</span>'
            f'<span class="q-chip">RS {html.escape(rs_chip)}</span>'
            f'<span class="q-chip">{html.escape(cmf_chip)}</span>'
            f'</div></div>',
            unsafe_allow_html=True,
        )
    with hc2:
        st.write("")
        if in_pf:
            if st.button("🗑️ 포트폴리오 삭제", key="hero_pf_del", use_container_width=True):
                remove_from_portfolio(sel_sym)
                st.session_state["pending_toast"] = f"'{sel_lbl}' 삭제됨"
                st.rerun()
        else:
            if st.button("⭐ 포트폴리오 추가", key="hero_pf_add", use_container_width=True, type="primary"):
                add_to_portfolio(sel)
                st.session_state["pending_toast"] = f"'{sel_lbl}' 추가됨"
                st.rerun()
        if st.button("🗞️ 뉴스·리스크 확인", key="hero_go_news", use_container_width=True):
            st.session_state["pending_nav_tab"] = "📰 뉴스 · 신기술 레이더"
            st.rerun()

    # 레버리지 ETF 기초자산 자동 교차 검증 배너
    if res["under_info"] is not None:
        ui = res["under_info"]
        u_cls = "lev-ok" if ui["aligned"] else "lev-warn"
        u_ico = "✅" if ui["aligned"] else "⚠️"
        u_p_str = fmt_price(ui["price"], ui["currency"])
        u_20_str = "20일선 위" if ui["above_ma20"] else "20일선 아래"
        lc1, lc2 = st.columns([4.15, 1.35])
        with lc1:
            st.markdown(
                f'<div class="{u_cls}">{u_ico} <b>레버리지 기초자산 자동 검증:</b> '
                f'<b>{html.escape(ui["label"])}</b> {html.escape(u_p_str)} ({ui["chg_pct"]:+.2f}% · {u_20_str} · 주봉 {html.escape(ui["w_trend"])} · 스윙 {ui["swing_score"]}점) '
                f'→ <b>{html.escape(ui["status"])}</b></div>',
                unsafe_allow_html=True,
            )
        with lc2:
            if st.button(f"기초자산 {ui['symbol']} 보기", use_container_width=True):
                st.session_state["pending_select_item"] = {"symbol": ui["symbol"], "label": ui["label"], "market": ui["market"]}
                st.rerun()

    # 스윙 vs 장투 2단 동시 비교 카드
    bt = res["bt"]
    sw_bt = f"10일 승률 {bt['swing_wr']:.0f}% ({bt['swing_avg']:+.1f}%, {bt['swing_n']}회)" if bt["swing_n"] >= 3 else "표본 부족"
    lg_bt = f"60일 승률 {bt['long_wr']:.0f}% ({bt['long_avg']:+.1f}%, {bt['long_n']}회)" if bt["long_n"] >= 3 else "표본 부족"
    dual_html = (
        '<div class="dual-grid">'
        + render_mode_card_html("⚡ 스윙 관점 (추세 · 돌파)", res["swing"], res["price"], cur, sw_bt)
        + render_mode_card_html("🐢 장투 관점 (눌림목 · 분할 매집)", res["long"], res["price"], cur, lg_bt)
        + "</div>"
    )
    st.markdown(dual_html, unsafe_allow_html=True)

    # 보유 평단가 대응 진단
    saved_h = st.session_state["holdings"].get(sel_sym)
    avg_p = float(saved_h) if (saved_h and is_finite(saved_h)) else None
    if avg_p and avg_p > 0:
        pnl_hdr = (res["price"] - avg_p) / avg_p * 100.0
        exp_title = f"🩹 보유 평단가 대응 진단 (현재 손익 {pnl_hdr:+.1f}%)"
    else:
        exp_title = "🩹 보유 평단가 대응 진단 (선택 입력 · 미보유 시 안 써도 됨)"
    with st.expander(exp_title, expanded=bool(avg_p)):
        c1, c2, c3 = st.columns([3.0, 1.4, 1.1])
        with c1:
            new_avg = st.number_input("평단가", min_value=0.0, value=float(avg_p) if avg_p else 0.0, step=1.0 if cur in ("KRW", "JPY") else 0.1, format="%.2f", label_visibility="collapsed")
        with c2:
            if st.button("💾 저장·진단", use_container_width=True):
                if new_avg > 0:
                    st.session_state["holdings"][sel_sym] = new_avg
                    save_json_file(HOLDINGS_PATH, st.session_state["holdings"])
                    st.rerun()
        with c3:
            if st.button("초기화", use_container_width=True):
                st.session_state["holdings"].pop(sel_sym, None)
                save_json_file(HOLDINGS_PATH, st.session_state["holdings"])
                st.rerun()
        if avg_p and avg_p > 0:
            pnl = (res["price"] - avg_p) / avg_p * 100.0
            to_be = (avg_p - res["price"]) / res["price"] * 100.0
            ma20_fmt = fmt_price(res["ma20"], cur)
            t1_fmt = fmt_price(res["swing"]["target1"], cur)
            sl_fmt = fmt_price(res["swing"]["stop_loss"], cur)
            if pnl < -15 and not res["above_ma20"]:
                st.info(f"현재 **{pnl:+.1f}%** (본전까지 **+{to_be:.1f}%** 필요). 20일선 아래 하락 구간이므로 섣부른 물타기를 자제하고 **20일선({ma20_fmt}) 회복**을 먼저 확인하세요.")
            elif pnl < 0:
                st.info(f"현재 **{pnl:+.1f}%** (본전까지 **+{to_be:.1f}%** 필요). 반등 시 스윙 1차 저항선 **{t1_fmt}** 돌파 여부를 보세요.")
            else:
                st.info(f"현재 **{pnl:+.1f}% 수익권**입니다. 스윙 경고선 **{sl_fmt}** 이탈 여부로 분할 익절·트레일링 대응이 유리합니다.")

    # 차트 영역
    hdr_c, tf_c = st.columns([2.4, 2.6])
    with hdr_c:
        st.markdown(f'<div class="section-hdr" style="margin-top:6px;">📈 {html.escape(res["label"])} 차트</div>', unsafe_allow_html=True)
    with tf_c:
        tf_label = st.radio("차트 봉", ["1일(5분)", "일봉", "주봉", "월봉"], key="chart_tf", horizontal=True, label_visibility="collapsed")
    tf_code = {"1일(5분)": "5m", "일봉": "1d", "주봉": "1wk", "월봉": "1mo"}[tf_label]
    is_intra = tf_code == "5m"

    if tf_code == "1d":
        chart_df = res["df"]
    else:
        raw_tf, _ = fetch_ohlcv(sel_sym, sel_mkt, tf_code=tf_code)
        if raw_tf.empty and (not is_intra):
            raw_tf = resample_ohlcv(res["df"][["Open", "High", "Low", "Close", "Volume"]], "W" if tf_code == "1wk" else "M")
        chart_df = calc_indicators(raw_tf, bb_period=int(bb_period), bb_std=float(bb_std), rsi_period=int(rsi_period), macd_fast=int(macd_fast), macd_slow=int(macd_slow), macd_signal=int(macd_signal)) if not raw_tf.empty else pd.DataFrame()

    if chart_df.empty:
        st.warning(f"{tf_label} 데이터를 불러오지 못했습니다. 일봉으로 전환해 확인해 주세요.")
    else:
        ref_plan = res["swing"] if "스윙" in chart_line_ref else res["long"]
        ref_tag = "스윙" if "스윙" in chart_line_ref else "장투"
        ref_close = float(chart_df["Close"].iloc[-1])
        plines = []
        for pv, pc, pl in ((ref_plan["target1"], "#0284C7", f"{ref_tag}목표"), (ref_plan["entry2"], "#0CA678", f"{ref_tag}눌림"), (ref_plan["stop_loss"], "#E03131", f"{ref_tag}경고")):
            if is_finite(pv) and ((not is_intra) or (ref_close > 0 and abs(float(pv) - ref_close) / ref_close <= 0.15)):
                plines.append({"price": float(pv), "color": pc, "title": pl})
        if show_poc_line and is_finite(res["poc"]) and ((not is_intra) or (ref_close > 0 and abs(float(res["poc"]) - ref_close) / ref_close <= 0.15)):
            plines.append({"price": float(res["poc"]), "color": "#9333EA", "title": "POC매물대"})
        if avg_p and avg_p > 0 and ((not is_intra) or (ref_close > 0 and abs(float(avg_p) - ref_close) / ref_close <= 0.15)):
            plines.append({"price": float(avg_p), "color": "#D97706", "title": "내평단"})

        if is_intra:
            last_ts = chart_df.index[-1].strftime("%Y-%m-%d %H:%M")
            st.caption(f"1일(5분봉) · 마지막 봉 {last_ts} (거래소 현지 시각) · 차트 참고선은 ±15% 이내만 표시")
        if chart_engine.startswith("터치"):
            render_tv_chart(chart_df, cur, is_intra, show_ma, show_bb, show_vol, show_rsi, show_macd, False if is_intra else use_log, plines)
        else:
            render_plotly_chart(chart_df, tf_code, sel_mkt, show_ma, show_bb, show_vol, show_rsi, show_macd, False if is_intra else use_log, plines)

    # 6대 심층 퀀트 보조지표 카드
    rsi_v = f"{res['rsi']:.1f}" if is_finite(res["rsi"]) else "-"
    vol_v = f"{res['vol_ratio']:.2f}배" if is_finite(res["vol_ratio"]) else "-"
    adx_v = f"{res['adx']:.1f}" if is_finite(res["adx"]) else "-"
    cmf_v = f"{res['cmf']:+.2f}" if is_finite(res["cmf"]) else "-"
    vwap_v = fmt_price(res["vwap20"], cur) if is_finite(res["vwap20"]) else "-"
    poc_v = fmt_price(res["poc"], cur) if is_finite(res["poc"]) else "-"
    m20_s = "위" if res["above_ma20"] else "아래"
    f38, f50, f61 = fmt_plain_num(res["fib_382"], cur), fmt_plain_num(res["fib_500"], cur), fmt_plain_num(res["fib_618"], cur)
    sq_txt = "⚡ TTM 스퀴즈 응축" if res["ttm_squeeze"] else ("볼린저 스퀴즈" if res["bb_squeeze"] else f"ADX {adx_v}")
    st.markdown(
        '<div class="tech-grid">'
        f'<div class="tech-card"><div class="tech-lbl">주봉 · 파동 구조</div><div class="tech-val">{html.escape(res["w_trend"])}</div><div class="tech-desc">{html.escape(res["struct_msg"])} · 20선 {m20_s} {res["streak"]}일</div></div>'
        f'<div class="tech-card"><div class="tech-lbl">스마트머니 (OBV · CMF · VWAP)</div><div class="tech-val">CMF {html.escape(cmf_v)} · VWAP {html.escape(vwap_v)}</div><div class="tech-desc">{html.escape(res["obv_msg"])}</div></div>'
        f'<div class="tech-card"><div class="tech-lbl">120봉 매물대(POC) · 피보나치</div><div class="tech-val">POC {html.escape(poc_v)}</div><div class="tech-desc">되돌림 {html.escape(f38)} / {html.escape(f50)} / {html.escape(f61)}</div></div>'
        f'<div class="tech-card"><div class="tech-lbl">RSI(14) · 다이버전스</div><div class="tech-val">{html.escape(rsi_v)}</div><div class="tech-desc">{html.escape(res["div_msg"])}</div></div>'
        f'<div class="tech-card"><div class="tech-lbl">거래량 · 캔들 · 변동성 응축</div><div class="tech-val">{html.escape(vol_v)} · {html.escape(sq_txt)}</div><div class="tech-desc">{html.escape(res["tail_signal"])}</div></div>'
        f'<div class="tech-card"><div class="tech-lbl">일목 구름대 · 상대강도 RS</div><div class="tech-val" style="font-size:0.9rem;">{html.escape(res["ichi_state"])}</div><div class="tech-desc">{html.escape(rs_chip)} · 52주 고점대비 {res["dd_52w"]:.1f}%</div></div>'
        '</div>',
        unsafe_allow_html=True,
    )

    rows_html = "".join(f'<div class="diag-row"><span class="diag-key">{html.escape(k)}</span>{b}</div>' for k, b in res["lines"])
    st.markdown(f'<div class="diag-card"><div class="diag-title">📋 7단계 퀀트 차트 정밀 진단표</div>{rows_html}</div>', unsafe_allow_html=True)

    with st.expander("🤖 제미나이 AI에 퀀트 진단(스윙+장투) 복사해서 물어보기", expanded=False):
        st.caption("오른쪽 위 복사 버튼으로 복사해 채팅창에 붙여넣으세요.")
        st.code(res["gemini_prompt"], language="text")


# ==============================================================================
# TAB 2: 포트폴리오 신호판 (스윙 + 장투 + 스마트머니 동시 비교)
# ==============================================================================
elif active_tab == "🚦 포트폴리오 신호판":
    st.markdown('<div class="section-hdr">🚦 내 포트폴리오 + 고정 관심 종목 (스윙 · 장투 동시 신호판)</div>', unsafe_allow_html=True)
    fixed_syms = {f["symbol"] for f in DEFAULT_FIXED_WATCHLIST}
    all_targets = list(DEFAULT_FIXED_WATCHLIST) + [x for x in normalize_portfolio(st.session_state.get("portfolio", [])) if x["symbol"] not in fixed_syms]
    if not all_targets:
        st.info("등록된 종목이 없습니다. 사이드바에서 종목을 추가해 주세요.")
    else:
        with st.spinner("전 종목 스윙·장투 퀀트 신호 계산 중..."):
            scan_rows = []
            for item in all_targets:
                r = analyze_symbol_dual(
                    item["symbol"], item["label"], item["market"],
                    weather_delta=w_info["score_delta"], weather_level=w_info["level"],
                    bench_20d=bench_20d, check_underlying=True,
                )
                if r:
                    scan_rows.append((item, r))

        for item, r in scan_rows:
            sw, lg = r["swing"], r["long"]
            c1, c2 = st.columns([4.4, 1.1])
            with c1:
                m20_dir = "위" if r["above_ma20"] else "아래"
                m20_t = f"20선 {m20_dir} {r['streak']}일"
                cmf_t = f"CMF {r['cmf']:+.2f}" if is_finite(r["cmf"]) else "CMF -"
                rs_t = f"RS {r['rs_alpha']:+.1f}%" if is_finite(r["rs_alpha"]) else "RS -"
                sw_c, lg_c = sw["v_color"], lg["v_color"]
                st.markdown(
                    f'<div class="sig-card"><div class="sig-top">'
                    f'<div><span class="sig-name">{html.escape(r["label"])}</span> <span class="mkt-pill">{html.escape(r["market"])}</span></div>'
                    f'<div><b>{html.escape(fmt_price(r["price"], r["currency"]))}</b> {change_badge_html(r["chg_pct"])} <span class="t-note">주간 {r["week_pct"]:+.1f}%</span></div>'
                    f'</div><div class="sig-scores">'
                    f'<span class="sig-pill" style="color:{sw_c};background:{sw_c}18;">⚡ 스윙 {sw["score"]}점 · {html.escape(sw["verdict"])}</span>'
                    f'<span class="sig-pill" style="color:{lg_c};background:{lg_c}18;">🐢 장투 {lg["score"]}점 · {html.escape(lg["verdict"])}</span>'
                    f'<span class="t-note">{m20_t} · {cmf_t} · {rs_t} · 합의 {r["conviction_pct"]}%</span>'
                    f'</div></div>',
                    unsafe_allow_html=True,
                )
            with c2:
                st.write("")
                if st.button("차트 보기 →", key=f"sig_go_{item['symbol']}", use_container_width=True):
                    st.session_state["pending_select_item"] = dict(item)
                    st.session_state["pending_nav_tab"] = "📊 차트 정밀 진단"
                    st.rerun()


# ==============================================================================
# TAB 3: 주간 · 일간 모닝 신문 (6대 섹터 브리핑 + 차트 검증 연동)
# ==============================================================================
elif active_tab == "🗞️ 주간 모닝 신문":
    now_kst = dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))
    wd_kr = ["월", "화", "수", "목", "금", "토", "일"][now_kst.weekday()]
    date_kr = now_kst.strftime("%Y년 %m월 %d일")
    st.markdown(
        f'<div class="paper-masthead">'
        f'<div class="paper-kicker">DU-HONEY MARKET BRIEFING</div>'
        f'<div class="paper-title">🗞️ 주간 · 일간 섹터별 모닝 신문</div>'
        f'<div class="paper-meta">{date_kr} ({wd_kr}) 발행 · 뉴스는 재료 확인, 진입·손절 확증은 퀀트 차트</div>'
        f'</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="news-rule-box"><b>📌 뉴스매매 3단계 원칙:</b> ① 2면 6대 섹터에서 <b>호재 + 반대 리스크</b>를 함께 확인 → '
        '② 1면 종목 아래 <b>차트 검증</b> 버튼으로 <b>20일선·OBV/CMF·매물대·기초자산</b> 확인 → ③ 스윙/장투 점수가 맞을 때만 권장 비중 내 분할 진입</div>',
        unsafe_allow_html=True,
    )

    pc1, pc2 = st.columns([2.6, 1.8])
    with pc1:
        paper_when = st.radio("신문 범위", ["최근 7일 (주간 신문)", "최근 1일 (당일 뉴스매매)"], key="paper_when", horizontal=True, label_visibility="collapsed")
    with pc2:
        paper_lang = st.radio("기사 언어", ["한국어", "영어(글로벌 원문)"], key="paper_lang", horizontal=True, label_visibility="collapsed")
    when_d = 7 if "7일" in paper_when else 1
    lang_c = "ko" if "한국어" in paper_lang else "en"

    # 1면: 시장 성적표 + 내 종목 스윙/장투 차트 연동
    st.markdown('<div class="section-hdr">📰 1면 · 시장 주간 성적표 & 내 종목 차트 검증</div>', unsafe_allow_html=True)
    idx_cards = ""
    for k in ("sp500", "nasdaq", "kospi", "btc"):
        d = m_map[k]
        v = d["value"]
        vt = f"${v:,.0f}" if (k == "btc" and is_finite(v)) else (f"{v:,.1f}" if is_finite(v) else "-")
        day_p = f"{d['pct']:+.1f}%" if is_finite(d["pct"]) else "-"
        idx_cards += f'<div class="t-card"><div class="t-label"><span>{html.escape(d["label"])}</span><span class="t-note">주간</span></div><div class="t-price">{html.escape(vt)}</div><div class="t-meta">{change_badge_html(d["week_pct"])}<span class="t-note">일간 {day_p}</span></div></div>'
    st.markdown(f'<div class="ticker-grid">{idx_cards}</div>', unsafe_allow_html=True)

    fixed_syms = {f["symbol"] for f in DEFAULT_FIXED_WATCHLIST}
    paper_targets = list(DEFAULT_FIXED_WATCHLIST) + [x for x in normalize_portfolio(st.session_state.get("portfolio", [])) if x["symbol"] not in fixed_syms]
    paper_summary_lines = []
    if paper_targets:
        cols = st.columns(min(3, len(paper_targets)))
        for idx, pt in enumerate(paper_targets):
            r = analyze_symbol_dual(
                pt["symbol"], pt["label"], pt["market"],
                weather_delta=w_info["score_delta"], weather_level=w_info["level"],
                bench_20d=bench_20d, check_underlying=True,
            )
            if not r:
                continue
            sw, lg = r["swing"], r["long"]
            p_str = fmt_price(r["price"], r["currency"])
            paper_summary_lines.append(
                f"- {r['label']}: {p_str} (주간 {r['week_pct']:+.2f}%) | 스윙 {sw['score']}점({sw['verdict']}) / 장투 {lg['score']}점({lg['verdict']}) | 합의도 {r['conviction_pct']}%"
            )
            with cols[idx % len(cols)]:
                sw_c, lg_c = sw["v_color"], lg["v_color"]
                st.markdown(
                    f'<div class="t-card" style="margin-bottom:6px;">'
                    f'<div class="t-label"><span>{html.escape(r["label"])}</span><span class="t-note">{html.escape(r["market"])}</span></div>'
                    f'<div class="t-price">{html.escape(p_str)}</div>'
                    f'<div class="t-meta">{change_badge_html(r["week_pct"], " 주간")}</div>'
                    f'<div class="t-meta"><span style="font-size:0.74rem;font-weight:800;color:{sw_c};">⚡스윙 {sw["score"]}</span>'
                    f'<span style="font-size:0.74rem;font-weight:800;color:{lg_c};">🐢장투 {lg["score"]}</span>'
                    f'<span class="t-note">합의 {r["conviction_pct"]}%</span></div></div>',
                    unsafe_allow_html=True,
                )
                if st.button("차트 검증 →", key=f"paper_go_{pt['symbol']}_{idx}", use_container_width=True):
                    st.session_state["pending_select_item"] = dict(pt)
                    st.session_state["pending_nav_tab"] = "📊 차트 정밀 진단"
                    st.rerun()

    # 2면: 6대 섹터 2단 신문 지면
    st.markdown(f'<div class="section-hdr">📰 2면 · 6대 핵심 섹터 브리핑 (최근 {when_d}일)</div>', unsafe_allow_html=True)
    headline_digest = []
    left_c, right_c = st.columns(2)
    for i, (stitle, ssub, q_ko, q_en, is_risk) in enumerate(NEWSPAPER_SECTIONS):
        q_use = q_ko if lang_c == "ko" else q_en
        arts = fetch_google_news(q_use, lang=lang_c, limit=5, when_days=when_d)
        if not arts and lang_c == "ko":
            arts = fetch_google_news(q_en, lang="en", limit=5, when_days=when_d)
        if arts:
            headline_digest.append(f"[{stitle}] " + " / ".join(a["title"] for a in arts[:3]))
        rows_h = "".join(
            f'<div class="paper-row"><a href="{html.escape(a["link"])}" target="_blank">{html.escape(a["title"])}</a>'
            f'<div class="paper-row-meta">{html.escape(a["source"])} · {html.escape(a["published"])}</div></div>'
            for a in arts
        ) or '<div class="paper-row-meta">해당 기간 기사가 없습니다.</div>'
        cls_extra = " paper-sec-risk" if is_risk else ""
        sec_html = (
            f'<div class="paper-sec{cls_extra}">'
            f'<div class="paper-sec-hdr"><span class="paper-sec-title">{html.escape(stitle)}</span>'
            f'<span class="paper-sec-sub">{html.escape(ssub)}</span></div>{rows_h}</div>'
        )
        with (left_c if i % 2 == 0 else right_c):
            st.markdown(sec_html, unsafe_allow_html=True)

    # 3면: 신기술 + SEC + AI 사설 복사
    st.markdown('<div class="section-hdr">📰 3면 · 신기술 화제 · 보유 미국주 SEC 공시</div>', unsafe_allow_html=True)
    c3a, c3b = st.columns(2)
    with c3a:
        hn_list = fetch_hn_tech("AI semiconductor robotics", limit=5)
        hn_rows = "".join(
            f'<div class="paper-row"><a href="{html.escape(h["url"])}" target="_blank">{html.escape(h["title"])}</a>'
            f'<div class="paper-row-meta">추천 {h["points"]} · 댓글 {h["comments"]} · {html.escape(h["date"])}</div></div>'
            for h in hn_list
        ) or '<div class="paper-row-meta">데이터 없음</div>'
        st.markdown(f'<div class="paper-sec"><div class="paper-sec-hdr"><span class="paper-sec-title">🔬 Hacker News 신기술 화제</span><span class="paper-sec-sub">AI · 칩 · 로보틱스</span></div>{hn_rows}</div>', unsafe_allow_html=True)
    with c3b:
        cik_map = get_sec_cik_map()
        us_syms = [x["symbol"] for x in normalize_portfolio(st.session_state.get("portfolio", [])) if x["market"] == "US" and x["symbol"] in cik_map]
        sec_rows = ""
        for usym in us_syms[:3]:
            fls, _ = fetch_sec_filings(usym, limit=2)
            for fl in fls:
                desc = "내부자 확정매매" if fl["form"] == "4" else ("매도 예정신고" if fl["form"] == "144" else "주요 공시")
                sec_rows += f'<div class="paper-row"><a href="{html.escape(fl["url"])}" target="_blank">[{html.escape(usym)}] Form {html.escape(fl["form"])} ({desc})</a><div class="paper-row-meta">{html.escape(fl["date"])} · {html.escape(fl["doc"])}</div></div>'
        if not sec_rows:
            sec_rows = '<div class="paper-row-meta">포트폴리오 내 미국 개별주 공시 없음 (ETF 제외)</div>'
        st.markdown(f'<div class="paper-sec"><div class="paper-sec-hdr"><span class="paper-sec-title">🏛️ 보유 미국 개별주 최근 SEC 공시</span><span class="paper-sec-sub">Form 4 vs 144 구분</span></div>{sec_rows}</div>', unsafe_allow_html=True)

    date_iso = now_kst.strftime("%Y-%m-%d")
    ai_paper_prompt = (
        f"[섹터별 모닝 신문 통합 브리핑 요청 · 최근 {when_d}일]\n"
        f"- 발행일: {date_iso} ({wd_kr}) | 시장날씨: {w_info['level']}\n"
        + "\n".join(paper_summary_lines)
        + "\n\n[6대 섹터 헤드라인]\n"
        + "\n".join(headline_digest)
        + "\n\n-> 위 주간 성적표·퀀트 차트 점수(스윙/장투)와 섹터 헤드라인을 묶어서 1) 이번 주 총평(사설), 2) 주목할 호재 vs 리스크, 3) 차트 기준 대응 전략을 신문처럼 정리해줘."
    )
    with st.expander("🤖 이 신문 1부를 AI 기자에게 사설·전략 요약 요청하기 (복사)", expanded=False):
        st.code(ai_paper_prompt, language="text")


# ==============================================================================
# TAB 4: 뉴스 · 신기술 레이더
# ==============================================================================
elif active_tab == "📰 뉴스 · 신기술 레이더":
    st.markdown('<div class="section-hdr">📰 종목·테마 뉴스 & 신기술 레이더</div>', unsafe_allow_html=True)
    pcols = st.columns(len(NEWS_KEYWORDS_PRESETS))
    for i, (plbl, pq) in enumerate(NEWS_KEYWORDS_PRESETS):
        with pcols[i]:
            if st.button(plbl, key=f"np_{i}", use_container_width=True):
                st.session_state["news_query"] = pq
                st.rerun()

    base_name = sel_lbl.split("(")[0].strip()
    default_nq = st.session_state.get("news_query") or f"{base_name} {sel_sym}"
    nc1, nc2, nc3 = st.columns([3.4, 1.1, 1.1])
    with nc1:
        nq = st.text_input("뉴스 검색어", value=default_nq, label_visibility="collapsed")
    with nc2:
        n_lang = st.selectbox("언어", ["한국어", "영어"], label_visibility="collapsed")
    with nc3:
        n_when = st.selectbox("기간", ["전체", "최근 7일", "최근 1일"], label_visibility="collapsed")
    wd_opt = 7 if n_when == "최근 7일" else (1 if n_when == "최근 1일" else None)

    c_news, c_hn = st.columns([1.45, 1.0])
    with c_news:
        st.markdown('<div class="section-hdr">🗞️ Google 뉴스</div>', unsafe_allow_html=True)
        arts = fetch_google_news(nq, lang="ko" if n_lang == "한국어" else "en", limit=10, when_days=wd_opt)
        if not arts:
            st.info("검색된 기사가 없습니다. 키워드를 짧게 바꾸거나 언어를 변경해 보세요.")
        for a in arts:
            st.markdown(f'<div class="item-card"><a href="{html.escape(a["link"])}" target="_blank">{html.escape(a["title"])}</a><div class="item-meta">{html.escape(a["source"])} · {html.escape(a["published"])}</div></div>', unsafe_allow_html=True)
    with c_hn:
        st.markdown('<div class="section-hdr">🔬 Hacker News 신기술</div>', unsafe_allow_html=True)
        hn_q = sel_sym if re.fullmatch(r"[A-Za-z0-9.\- ]+", nq) is None else nq
        for h in fetch_hn_tech(hn_q, limit=8):
            st.markdown(f'<div class="item-card"><a href="{html.escape(h["url"])}" target="_blank">{html.escape(h["title"])}</a><div class="item-meta">추천 {h["points"]} · 댓글 {h["comments"]} · {html.escape(h["date"])}</div></div>', unsafe_allow_html=True)


# ==============================================================================
# TAB 5: SEC 공시
# ==============================================================================
elif active_tab == "🏛️ SEC 공시":
    st.markdown('<div class="section-hdr">🏛️ 미국 개별주 SEC EDGAR 공시 (Form 4 vs Form 144 구분)</div>', unsafe_allow_html=True)
    st.caption("Form 4 = 실제 체결된 내부자 매수/매도 확정 공시 · Form 144 = 향후 매도 예정 신고서(체결 전)")
    sec_in = st.text_input("미국 티커 입력", value=sel_sym if sel_mkt == "US" else "GLW", max_chars=10)
    filings, cik = fetch_sec_filings(sec_in, limit=16)
    if not filings:
        st.info(f"**{sec_in.upper()}**의 SEC 개별주 공시를 찾지 못했습니다. (SOXL·SOLT 같은 ETF나 해외 종목은 SEC 개별기업 공시 대상이 아닙니다.)")
    else:
        for fl in filings:
            fm = fl["form"]
            if fm == "4":
                bg, fg, tag = "#EBF3FF", "#1B64DA", "내부자 확정 매매"
            elif fm == "144":
                bg, fg, tag = "#FFFBEB", "#B45309", "매도 예정 신고"
            elif fm == "8-K":
                bg, fg, tag = "#FEF2F2", "#E03131", "중요 수시 공시"
            else:
                bg, fg, tag = "#ECFDF5", "#047857", "정기 보고서"
            st.markdown(
                f'<div class="item-card"><span class="form-badge" style="background:{bg};color:{fg};">Form {html.escape(fm)} · {tag}</span>'
                f'<a href="{html.escape(fl["url"])}" target="_blank">{html.escape(fl["doc"])}</a>'
                f'<div class="item-meta">제출일: {html.escape(fl["date"])} · CIK {html.escape(cik)}</div></div>',
                unsafe_allow_html=True,
            )

st.markdown('<div class="footer-note">본 대시보드는 차트·공시·뉴스 참고용이며 투자 판단의 최종 책임은 본인에게 있습니다.</div>', unsafe_allow_html=True)
