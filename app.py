import datetime as dt
import html
import json
import math
import re
import time
import xml.etree.ElementTree as ET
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
# 1. 페이지 설정 & 보안 잠금(APP_PASSWORD 설정 시 자동 활성화)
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
SEC_HEADERS = {"User-Agent": "DuHoneyChartDashboard/2.1 contact@example.com"}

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
    "AMD": ("AMD", "AMD", "US"),
    "에이엠디": ("AMD", "AMD", "US"),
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
    "BTC-USD": ("BTC-USD", "비트코인 (BTC-USD)", "CRYPTO"),
    "이더리움": ("KRW-ETH", "이더리움 (KRW-ETH)", "COIN"),
    "이더": ("KRW-ETH", "이더리움 (KRW-ETH)", "COIN"),
    "ETH": ("KRW-ETH", "이더리움 (KRW-ETH)", "COIN"),
    "KRW-ETH": ("KRW-ETH", "이더리움 (KRW-ETH)", "COIN"),
    "리플": ("KRW-XRP", "리플 (KRW-XRP)", "COIN"),
    "XRP": ("KRW-XRP", "리플 (KRW-XRP)", "COIN"),
    "KRW-XRP": ("KRW-XRP", "리플 (KRW-XRP)", "COIN"),
    "솔라나": ("KRW-SOL", "솔라나 (KRW-SOL)", "COIN"),
    "SOL": ("KRW-SOL", "솔라나 (KRW-SOL)", "COIN"),
    "KRW-SOL": ("KRW-SOL", "솔라나 (KRW-SOL)", "COIN"),
    "도지코인": ("KRW-DOGE", "도지코인 (KRW-DOGE)", "COIN"),
    "도지": ("KRW-DOGE", "도지코인 (KRW-DOGE)", "COIN"),
    "DOGE": ("KRW-DOGE", "도지코인 (KRW-DOGE)", "COIN"),
    "에이다": ("KRW-ADA", "에이다 (KRW-ADA)", "COIN"),
    "ADA": ("KRW-ADA", "에이다 (KRW-ADA)", "COIN"),
    "수이": ("KRW-SUI", "수이 (KRW-SUI)", "COIN"),
    "SUI": ("KRW-SUI", "수이 (KRW-SUI)", "COIN"),
    "필라델피아반도체": ("^SOX", "필라델피아 반도체지수 (^SOX)", "INDEX"),
    "SOX": ("^SOX", "필라델피아 반도체지수 (^SOX)", "INDEX"),
    "^SOX": ("^SOX", "필라델피아 반도체지수 (^SOX)", "INDEX"),
    "나스닥": ("^IXIC", "나스닥 종합 (^IXIC)", "INDEX"),
    "S&P500": ("^GSPC", "S&P 500 (^GSPC)", "INDEX"),
    "SP500": ("^GSPC", "S&P 500 (^GSPC)", "INDEX"),
    "코스피": ("^KS11", "코스피 (^KS11)", "INDEX"),
    "코스닥": ("^KQ11", "코스닥 (^KQ11)", "INDEX"),
}

STATIC_CIK_MAP = {
    "GLW": "0000024741",
    "NVDA": "0001045810",
    "AAPL": "0000320193",
    "TSLA": "0001318605",
    "MSFT": "0000789019",
    "PLTR": "0001321655",
    "AMZN": "0001018724",
    "META": "0001326801",
    "GOOGL": "0001652044",
    "AMD": "0000002488",
    "AVGO": "0001730168",
    "MU": "0000723125",
    "COIN": "0001679788",
    "MSTR": "0001050446",
}

NEWS_KEYWORDS_PRESETS = [
    ("반도체·AI", "semiconductor AI chip HBM news"),
    ("광통신·코닝", "Corning GLW optical fiber AI data center"),
    ("솔라나·코인", "Solana BTC crypto market news"),
    ("연준·금리", "Federal Reserve interest rate FOMC inflation"),
    ("로봇·하모닉", "Harmonic Drive robotics actuator"),
    ("리스크·악재", "stock market tariff risk bubble AI capex slowdown"),
]

# ==============================================================================
# 2. 심플 & 눈 편한 토스 스타일 라이트 디자인 CSS
# ==============================================================================
SIMPLE_LIGHT_CSS = """
<style>
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.css');

:root {
  --bg: #F2F4F6;
  --surface: #FFFFFF;
  --surface-soft: #F9FAFB;
  --border: #E5E8EB;
  --border-strong: #D1D6DB;
  --text: #191F28;
  --text-body: #333D4B;
  --text-sub: #4E5968;
  --text-muted: #6B7684;
  --up: #F04452;
  --down: #3182F6;
  --green: #0CA678;
  --yellow: #D97706;
  --orange: #EA580C;
  --blue: #3182F6;
  --blue-dark: #1B64DA;
  --blue-soft: #EBF3FF;
}

html, body, .stApp, [class*="css"] {
  font-family: 'Pretendard', -apple-system, BlinkMacSystemFont, 'Apple SD Gothic Neo', 'Noto Sans KR', sans-serif !important;
  color: var(--text);
}

.stApp {
  background-color: var(--bg) !important;
  color: var(--text) !important;
}

#MainMenu, footer, [data-testid="stDecoration"], .stDeployButton {
  display: none !important;
  visibility: hidden !important;
}
header[data-testid="stHeader"] {
  background: rgba(242, 244, 246, 0.88) !important;
  backdrop-filter: blur(8px);
}
header[data-testid="stHeader"] button,
button[data-testid="baseButton-headerNoPadding"],
[data-testid="collapsedControl"],
[data-testid="collapsedControl"] button {
  color: var(--text) !important;
}

.block-container {
  padding-top: 2.0rem !important;
  padding-bottom: 3.5rem !important;
  max-width: 1180px !important;
}

/* 기본 본문/라벨 글씨 선명하게 유지 */
p, span, label, h1, h2, h3, h4, li {
  color: inherit;
}
.stMarkdown p, .stMarkdown li {
  color: var(--text-body);
}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {
  color: var(--text-muted) !important;
}

/* 사이드바 */
section[data-testid="stSidebar"] {
  background-color: #FFFFFF !important;
  border-right: 1px solid var(--border) !important;
}
section[data-testid="stSidebar"] .block-container {
  padding-top: 1.4rem !important;
}
section[data-testid="stSidebar"] hr {
  border-color: var(--border) !important;
}
section[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] {
  flex-direction: row !important;
  flex-wrap: nowrap !important;
  gap: 6px !important;
  align-items: center !important;
}
section[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
  min-width: 0 !important;
}
section[data-testid="stSidebar"] .stButton > button {
  padding: 0.42rem 0.55rem !important;
  font-size: 0.84rem !important;
}

/* 입력창 */
div[data-baseweb="input"] > div,
div[data-baseweb="base-input"] > div,
div[data-baseweb="select"] > div {
  background-color: #FFFFFF !important;
  border: 1px solid var(--border-strong) !important;
  border-radius: 12px !important;
  color: var(--text) !important;
}
div[data-baseweb="input"] input,
div[data-baseweb="base-input"] input {
  color: var(--text) !important;
  -webkit-text-fill-color: var(--text) !important;
  font-weight: 500 !important;
}
div[data-baseweb="input"] input::placeholder,
div[data-baseweb="base-input"] input::placeholder {
  color: #8B95A1 !important;
  -webkit-text-fill-color: #8B95A1 !important;
}
div[data-baseweb="input"] > div:focus-within {
  border-color: var(--blue) !important;
  box-shadow: 0 0 0 2px rgba(49, 130, 246, 0.14) !important;
}
button[data-testid="stNumberInputStepDown"],
button[data-testid="stNumberInputStepUp"] {
  background: #F9FAFB !important;
  color: var(--text) !important;
  border-color: var(--border) !important;
}

/* 버튼 */
.stButton > button,
div[data-testid="stFormSubmitButton"] > button,
div[data-testid="stDownloadButton"] > button {
  border-radius: 12px !important;
  border: 1px solid var(--border-strong) !important;
  background-color: #FFFFFF !important;
  color: var(--text) !important;
  font-weight: 700 !important;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04) !important;
  transition: all 0.14s ease !important;
}
.stButton > button p,
div[data-testid="stFormSubmitButton"] > button p,
div[data-testid="stDownloadButton"] > button p {
  color: var(--text) !important;
  font-weight: 700 !important;
}
.stButton > button:hover,
div[data-testid="stFormSubmitButton"] > button:hover {
  border-color: #AEB5BD !important;
  background-color: #F2F4F6 !important;
}

.stButton > button[kind="primary"],
div[data-testid="stFormSubmitButton"] > button[kind="primary"],
button[data-testid="baseButton-primaryFormSubmit"],
button[data-testid="stBaseButton-primary"],
button[data-testid="stBaseButton-primaryFormSubmit"] {
  background-color: var(--blue) !important;
  border-color: var(--blue) !important;
  color: #FFFFFF !important;
}
.stButton > button[kind="primary"] p,
div[data-testid="stFormSubmitButton"] > button[kind="primary"] p,
button[data-testid="baseButton-primaryFormSubmit"] p,
button[data-testid="stBaseButton-primary"] p,
button[data-testid="stBaseButton-primaryFormSubmit"] p {
  color: #FFFFFF !important;
}
.stButton > button[kind="primary"]:hover,
div[data-testid="stFormSubmitButton"] > button[kind="primary"]:hover {
  background-color: #1B64DA !important;
  border-color: #1B64DA !important;
}

/* 라디오 알약 탭 (선명한 대비) */
div[role="radiogroup"] {
  display: flex !important;
  flex-wrap: wrap !important;
  gap: 7px !important;
  background: transparent !important;
}
div[role="radiogroup"] > label {
  background: #FFFFFF !important;
  border: 1px solid var(--border-strong) !important;
  border-radius: 999px !important;
  padding: 7px 14px !important;
  margin: 0 !important;
  cursor: pointer !important;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03) !important;
  transition: all 0.14s ease !important;
}
div[role="radiogroup"] > label:hover {
  background: #F9FAFB !important;
  border-color: #9CA3AF !important;
}
div[role="radiogroup"] > label > div:first-child {
  display: none !important;
}
div[role="radiogroup"] > label,
div[role="radiogroup"] > label div,
div[role="radiogroup"] > label span,
div[role="radiogroup"] > label p {
  font-size: 0.87rem !important;
  font-weight: 600 !important;
  color: var(--text-body) !important;
  margin: 0 !important;
}
div[role="radiogroup"] > label[data-checked="true"],
div[role="radiogroup"] > label[aria-checked="true"],
div[role="radiogroup"] > label:has(input:checked) {
  background: var(--blue) !important;
  border-color: var(--blue) !important;
}
div[role="radiogroup"] > label[data-checked="true"] p,
div[role="radiogroup"] > label[data-checked="true"] span,
div[role="radiogroup"] > label[aria-checked="true"] p,
div[role="radiogroup"] > label[aria-checked="true"] span,
div[role="radiogroup"] > label:has(input:checked) p,
div[role="radiogroup"] > label:has(input:checked) span,
div[role="radiogroup"] > label:has(input:checked) div {
  color: #FFFFFF !important;
}

/* 체크박스·접기(Expander)·알림 박스 */
div[data-testid="stCheckbox"] label p {
  color: var(--text-body) !important;
  font-weight: 500 !important;
}
div[data-testid="stExpander"] {
  background: var(--surface) !important;
  border: 1px solid var(--border) !important;
  border-radius: 16px !important;
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03) !important;
  overflow: hidden;
}
div[data-testid="stExpander"] summary,
div[data-testid="stExpander"] summary p,
div[data-testid="stExpander"] summary span {
  color: var(--text) !important;
  font-weight: 700 !important;
}
div[data-testid="stAlert"] {
  border-radius: 14px !important;
  border: 1px solid var(--border) !important;
}
div[data-testid="stAlert"] p,
div[data-testid="stAlert"] li {
  color: var(--text) !important;
}
div[data-testid="stDataFrame"] {
  border-radius: 12px !important;
  overflow: hidden;
  border: 1px solid var(--border) !important;
}
pre, code {
  color: #191F28 !important;
}

/* 상단 브랜드 & 카드 UI */
.app-brand {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}
.app-title {
  font-size: 1.72rem;
  font-weight: 800;
  letter-spacing: -0.03em;
  color: var(--text) !important;
  margin: 0;
  line-height: 1.2;
}
.app-sub {
  font-size: 0.84rem;
  color: var(--text-sub);
  margin-top: 3px;
}
.brand-pill {
  background: var(--blue-soft);
  color: var(--blue-dark);
  border: 1px solid rgba(49, 130, 246, 0.22);
  border-radius: 999px;
  padding: 5px 12px;
  font-size: 0.76rem;
  font-weight: 700;
  white-space: nowrap;
}

.weather-banner {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 16px;
  padding: 13px 16px;
  margin: 12px 0 10px 0;
  display: flex;
  align-items: center;
  gap: 11px;
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03);
}
.weather-dot {
  width: 11px;
  height: 11px;
  border-radius: 50%;
  flex-shrink: 0;
}
.weather-title {
  font-size: 0.94rem;
  font-weight: 800;
  color: var(--text);
}
.weather-desc {
  font-size: 0.82rem;
  color: var(--text-sub);
  margin-top: 2px;
  line-height: 1.45;
}

.ticker-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
  margin-bottom: 16px;
}
.t-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 16px;
  padding: 13px 15px;
  min-width: 0;
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03);
}
.t-label {
  font-size: 0.78rem;
  color: var(--text-sub);
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}
.t-price {
  font-size: 1.24rem;
  font-weight: 800;
  color: var(--text);
  margin-top: 5px;
  letter-spacing: -0.02em;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.t-meta {
  font-size: 0.76rem;
  margin-top: 5px;
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.badge-up {
  color: #E03131;
  background: rgba(240, 68, 82, 0.11);
  padding: 2px 7px;
  border-radius: 999px;
  font-weight: 700;
  font-size: 0.73rem;
}
.badge-down {
  color: #1B64DA;
  background: rgba(49, 130, 246, 0.11);
  padding: 2px 7px;
  border-radius: 999px;
  font-weight: 700;
  font-size: 0.73rem;
}
.badge-flat {
  color: var(--text-sub);
  background: #F2F4F6;
  padding: 2px 7px;
  border-radius: 999px;
  font-weight: 700;
  font-size: 0.73rem;
}
.t-note {
  color: var(--text-muted);
  font-size: 0.73rem;
  font-weight: 500;
}

.hero-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 20px;
  padding: 18px 20px;
  margin: 8px 0 12px 0;
  box-shadow: 0 3px 12px rgba(15, 23, 42, 0.04);
}
.hero-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  flex-wrap: wrap;
}
.hero-name {
  font-size: 1.38rem;
  font-weight: 800;
  letter-spacing: -0.02em;
  color: var(--text);
  margin: 0;
}
.mkt-pill {
  display: inline-block;
  font-size: 0.72rem;
  font-weight: 700;
  color: var(--blue-dark);
  background: var(--blue-soft);
  border-radius: 999px;
  padding: 3px 9px;
  margin-left: 6px;
  vertical-align: middle;
}
.fixed-pill {
  display: inline-block;
  font-size: 0.72rem;
  font-weight: 700;
  color: #4E5968;
  background: #F2F4F6;
  border-radius: 999px;
  padding: 3px 9px;
  margin-left: 4px;
  vertical-align: middle;
}
.hero-price-row {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-top: 8px;
  flex-wrap: wrap;
}
.hero-price {
  font-size: 1.95rem;
  font-weight: 800;
  letter-spacing: -0.03em;
  color: var(--text);
}
.hero-date {
  font-size: 0.79rem;
  color: var(--text-muted);
}

.verdict-box {
  border-radius: 18px;
  padding: 15px 18px;
  margin: 10px 0 12px 0;
  border: 1px solid var(--border);
  background: var(--surface);
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03);
}
.verdict-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.verdict-label {
  font-size: 1.07rem;
  font-weight: 800;
}
.verdict-score {
  font-size: 1.08rem;
  font-weight: 800;
  padding: 5px 13px;
  border-radius: 999px;
}
.verdict-summary {
  font-size: 0.89rem;
  color: var(--text-body);
  margin-top: 8px;
  line-height: 1.55;
}

.pillar-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 8px;
  margin: 10px 0 14px 0;
}
.pillar-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 11px 12px;
  box-shadow: 0 1px 4px rgba(15, 23, 42, 0.02);
}
.pillar-name {
  font-size: 0.76rem;
  color: var(--text-sub);
  font-weight: 600;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.pillar-val {
  font-size: 0.84rem;
  font-weight: 800;
  color: var(--text);
}
.bar-bg {
  width: 100%;
  height: 7px;
  border-radius: 999px;
  background: #ECEFF3;
  margin-top: 8px;
  overflow: hidden;
}
.bar-fill {
  height: 100%;
  border-radius: 999px;
}

.plan-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 8px;
  margin: 10px 0 14px 0;
}
.plan-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 12px 13px;
  box-shadow: 0 1px 4px rgba(15, 23, 42, 0.02);
}
.plan-lbl {
  font-size: 0.75rem;
  color: var(--text-sub);
  font-weight: 600;
}
.plan-val {
  font-size: 1.05rem;
  font-weight: 800;
  color: var(--text);
  margin-top: 4px;
  letter-spacing: -0.02em;
}
.plan-sub {
  font-size: 0.73rem;
  color: var(--text-muted);
  margin-top: 3px;
}

.tech-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  margin: 10px 0 14px 0;
}
.tech-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 12px 14px;
  box-shadow: 0 1px 4px rgba(15, 23, 42, 0.02);
}
.tech-lbl {
  font-size: 0.76rem;
  color: var(--text-sub);
  font-weight: 600;
}
.tech-val {
  font-size: 1.02rem;
  font-weight: 800;
  color: var(--text);
  margin-top: 4px;
}
.tech-desc {
  font-size: 0.77rem;
  color: var(--text-sub);
  margin-top: 3px;
  line-height: 1.4;
}

.diag-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 16px;
  padding: 15px 17px;
  margin: 10px 0 14px 0;
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03);
}
.diag-title {
  font-size: 0.98rem;
  font-weight: 800;
  color: var(--text);
  margin-bottom: 10px;
}
.diag-row {
  padding: 9px 0;
  border-bottom: 1px solid #F0F2F5;
  font-size: 0.89rem;
  color: var(--text-body);
  line-height: 1.55;
}
.diag-row:last-child {
  border-bottom: none;
  padding-bottom: 2px;
}
.diag-key {
  color: var(--blue-dark);
  font-weight: 800;
  margin-right: 6px;
}

.lev-warn {
  background: #FFFBEB;
  border: 1px solid #FCD34D;
  border-radius: 14px;
  padding: 11px 14px;
  font-size: 0.84rem;
  color: #92400E;
  margin-bottom: 10px;
  line-height: 1.5;
}

.item-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 15px;
  padding: 13px 15px;
  margin-bottom: 9px;
  box-shadow: 0 1px 5px rgba(15, 23, 42, 0.03);
}
.item-card a {
  color: var(--text) !important;
  text-decoration: none !important;
  font-weight: 700;
  font-size: 0.93rem;
  line-height: 1.45;
}
.item-card a:hover {
  color: var(--blue) !important;
}
.item-meta {
  font-size: 0.79rem;
  color: var(--text-sub);
  margin-top: 5px;
  line-height: 1.45;
}
.form-badge {
  display: inline-block;
  border-radius: 999px;
  padding: 2px 9px;
  font-size: 0.72rem;
  font-weight: 700;
  margin-right: 6px;
}
.section-hdr {
  font-size: 1.03rem;
  font-weight: 800;
  color: var(--text);
  margin: 14px 0 8px 0;
  letter-spacing: -0.02em;
}
.lock-box {
  max-width: 390px;
  margin: 80px auto 0 auto;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 22px;
  padding: 28px 24px;
  text-align: center;
  box-shadow: 0 6px 24px rgba(15, 23, 42, 0.06);
}
.footer-note {
  text-align: center;
  color: var(--text-muted);
  font-size: 0.76rem;
  margin-top: 26px;
}

@media (max-width: 768px) {
  .block-container {
    padding-top: 1.6rem !important;
    padding-left: 0.75rem !important;
    padding-right: 0.75rem !important;
  }
  .app-title { font-size: 1.42rem; }
  .ticker-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
  }
  .t-card { padding: 11px 12px; border-radius: 14px; }
  .t-price { font-size: 1.08rem; }
  .pillar-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .plan-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .tech-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .hero-price { font-size: 1.58rem; }
  div[role="radiogroup"] > label { padding: 6px 11px !important; }
  div[role="radiogroup"] > label p,
  div[role="radiogroup"] > label span { font-size: 0.81rem !important; }
}
</style>
"""
st.markdown(SIMPLE_LIGHT_CSS, unsafe_allow_html=True)


def check_password_gate() -> bool:
    try:
        app_pw = st.secrets.get("APP_PASSWORD", "")
    except Exception:
        app_pw = ""
    if not app_pw:
        return True
    if st.session_state.get("auth_ok"):
        return True

    st.markdown(
        '<div class="lock-box">'
        '<div style="font-size:2rem;margin-bottom:8px;">🔒</div>'
        '<div style="font-size:1.25rem;font-weight:800;color:#191F28;margin-bottom:6px;">국장/미장/코인</div>'
        '<div style="font-size:0.85rem;color:#4E5968;margin-bottom:18px;">비밀번호를 입력하면 대시보드에 접속할 수 있습니다.</div>'
        '</div>',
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
# 3. 저장소 · 안전 정규화 · 포맷팅 유틸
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
        lbl = str(raw.get("label") or sym).strip()
        mkt = str(raw.get("market") or guess_market(sym)).strip().upper()
        return {"symbol": sym, "label": lbl, "market": mkt}
    if isinstance(raw, str) and raw.strip():
        sym = raw.strip().upper()
        return {"symbol": sym, "label": sym, "market": guess_market(sym)}
    return None


def normalize_portfolio(raw_list) -> List[Dict[str, str]]:
    if not isinstance(raw_list, list):
        return []
    out = []
    seen = set()
    for r in raw_list:
        item = normalize_item(r)
        if item and item["symbol"] not in seen:
            out.append(item)
            seen.add(item["symbol"])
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
    cur_pf = normalize_portfolio(st.session_state.get("portfolio", []))
    if any(x["symbol"] == norm["symbol"] for x in cur_pf):
        st.session_state["portfolio"] = cur_pf
        return False
    cur_pf.append(norm)
    st.session_state["portfolio"] = cur_pf
    save_json_file(WATCHLIST_PATH, cur_pf)
    return True


def remove_from_portfolio(symbol: str) -> bool:
    sym_up = str(symbol or "").strip().upper()
    cur_pf = normalize_portfolio(st.session_state.get("portfolio", []))
    new_pf = [x for x in cur_pf if x["symbol"] != sym_up]
    changed = len(new_pf) != len(cur_pf)
    st.session_state["portfolio"] = new_pf
    save_json_file(WATCHLIST_PATH, new_pf)
    return changed


def init_state() -> None:
    if "portfolio" not in st.session_state:
        saved = load_json_file(WATCHLIST_PATH, None)
        if isinstance(saved, list):
            st.session_state["portfolio"] = normalize_portfolio(saved)
        else:
            st.session_state["portfolio"] = normalize_portfolio(DEFAULT_PORTFOLIO)
    else:
        st.session_state["portfolio"] = normalize_portfolio(st.session_state["portfolio"])

    if "holdings" not in st.session_state:
        saved_h = load_json_file(HOLDINGS_PATH, {})
        st.session_state["holdings"] = saved_h if isinstance(saved_h, dict) else {}

    sel_norm = normalize_item(st.session_state.get("selected_item"))
    if not sel_norm:
        fallback = st.session_state["portfolio"][0] if st.session_state["portfolio"] else DEFAULT_PORTFOLIO[0]
        sel_norm = normalize_item(fallback)
    st.session_state["selected_item"] = sel_norm

    if "active_tab" not in st.session_state:
        st.session_state["active_tab"] = "📊 차트 정밀 진단"
    if "trade_mode" not in st.session_state:
        st.session_state["trade_mode"] = "⚡ 스윙 모드 (추세·돌파)"
    if "chart_tf" not in st.session_state:
        st.session_state["chart_tf"] = "일봉"
    if "news_query" not in st.session_state:
        st.session_state["news_query"] = ""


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
        if abs(v) >= 1:
            return f"{v:,.2f}원"
        return f"{v:,.4f}원"
    if cur == "JPY":
        return f"¥{v:,.0f}" if abs(v) >= 100 else f"¥{v:,.2f}"
    if cur == "INDEX":
        return f"{v:,.1f}" if abs(v) >= 1000 else f"{v:,.2f}"
    if abs(v) >= 1000:
        return f"${v:,.0f}"
    if abs(v) >= 1:
        return f"${v:,.2f}"
    return f"${v:,.4f}"


def fmt_plain_num(val: Optional[float], currency: str = "USD") -> str:
    if not is_finite(val):
        return "-"
    v = float(val)
    if currency in ("KRW", "JPY") and abs(v) >= 100:
        return f"{v:,.0f}"
    if abs(v) >= 1000:
        return f"{v:,.1f}"
    if abs(v) >= 1:
        return f"{v:,.2f}"
    return f"{v:,.4f}"


def market_badge_text(market: str) -> str:
    m = (market or "US").upper()
    if m == "KR":
        return "KR 국내주식"
    if m == "JP":
        return "JP 일본주식"
    if m == "COIN":
        return "COIN 업비트"
    if m == "CRYPTO":
        return "CRYPTO 글로벌"
    if m == "INDEX":
        return "INDEX 지수"
    return "US 미국주식 / ETF"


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
    rename_map = {}
    for c in out.columns:
        cl = str(c).strip().lower()
        if cl == "open":
            rename_map[c] = "Open"
        elif cl == "high":
            rename_map[c] = "High"
        elif cl == "low":
            rename_map[c] = "Low"
        elif cl == "close":
            rename_map[c] = "Close"
        elif cl == "volume":
            rename_map[c] = "Volume"
    out = out.rename(columns=rename_map)
    need = ["Open", "High", "Low", "Close"]
    if not all(col in out.columns for col in need):
        return pd.DataFrame()
    if "Volume" not in out.columns:
        out["Volume"] = 0.0
    out = out[["Open", "High", "Low", "Close", "Volume"]].apply(pd.to_numeric, errors="coerce")
    out.index = pd.to_datetime(out.index, errors="coerce")
    out = out[out.index.notna()]
    if getattr(out.index, "tz", None) is not None:
        out.index = out.index.tz_localize(None)
    valid_mask = (out["Open"] > 0) & (out["High"] > 0) & (out["Low"] > 0) & (out["Close"] > 0)
    out = out[valid_mask]
    out["Volume"] = out["Volume"].fillna(0.0).clip(lower=0.0)
    if not is_intraday:
        out.index = out.index.normalize()
    out = out[~out.index.duplicated(keep="last")].sort_index()
    return out


# ==============================================================================
# 4. 데이터 수집 계층 (Yahoo v8 JSON + Upbit API + FDR 폴백)
# ==============================================================================
@st.cache_data(ttl=86400, show_spinner=False)
def get_upbit_markets() -> List[Dict]:
    try:
        resp = requests.get(
            "https://api.upbit.com/v1/market/all",
            params={"isDetails": "false"},
            headers=HEADERS,
            timeout=8,
        )
        if resp.ok:
            return [m for m in resp.json() if str(m.get("market", "")).startswith("KRW-")]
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


def fetch_yahoo_chart(
    symbol: str,
    range_str: str = "2y",
    interval: str = "1d",
    include_prepost: bool = False,
) -> Tuple[pd.DataFrame, str]:
    encoded = quote(symbol, safe="")
    is_intraday = interval.endswith("m") or interval.endswith("h")
    for host in ("query1.finance.yahoo.com", "query2.finance.yahoo.com"):
        url = f"https://{host}/v8/finance/chart/{encoded}"
        try:
            resp = requests.get(
                url,
                params={
                    "range": range_str,
                    "interval": interval,
                    "includePrePost": "true" if include_prepost else "false",
                },
                headers=HEADERS,
                timeout=10,
            )
            if not resp.ok:
                continue
            payload = resp.json()
            result = payload.get("chart", {}).get("result")
            if not result:
                continue
            r0 = result[0]
            meta = r0.get("meta", {})
            cur = str(meta.get("currency", "USD")).upper()
            ts = r0.get("timestamp")
            quotes = r0.get("indicators", {}).get("quote", [{}])[0]
            if not ts or not quotes:
                continue
            tz_name = meta.get("exchangeTimezoneName") or "UTC"
            try:
                idx = pd.to_datetime(ts, unit="s", utc=True).tz_convert(tz_name).tz_localize(None)
            except Exception:
                idx = pd.to_datetime(ts, unit="s", utc=True).tz_localize(None)
            df = pd.DataFrame(
                {
                    "Open": quotes.get("open"),
                    "High": quotes.get("high"),
                    "Low": quotes.get("low"),
                    "Close": quotes.get("close"),
                    "Volume": quotes.get("volume"),
                },
                index=idx,
            )
            cleaned = clean_ohlcv(df, is_intraday=is_intraday)
            if not cleaned.empty:
                return cleaned, cur
        except Exception:
            continue
    return pd.DataFrame(), ""


@st.cache_data(ttl=300, show_spinner=False)
def fetch_upbit_candles(market: str, tf_code: str = "1d", max_bars: int = 400) -> pd.DataFrame:
    endpoint_map = {"1d": "days", "1wk": "weeks", "1mo": "months"}
    ep = endpoint_map.get(tf_code, "days")
    url = f"https://api.upbit.com/v1/candles/{ep}"
    rows = []
    to_cursor = None
    pages = max(1, (max_bars + 199) // 200)
    for page in range(pages):
        params = {"market": market.upper(), "count": 200}
        if to_cursor:
            params["to"] = to_cursor
        try:
            resp = requests.get(url, params=params, headers=HEADERS, timeout=10)
            if not resp.ok:
                break
            batch = resp.json()
            if not isinstance(batch, list) or not batch:
                break
            rows.extend(batch)
            if len(batch) < 200:
                break
            to_cursor = batch[-1].get("candle_date_time_utc")
            if page < pages - 1:
                time.sleep(0.08)
        except Exception:
            break
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(
        [
            {
                "Date": r.get("candle_date_time_kst"),
                "Open": r.get("opening_price"),
                "High": r.get("high_price"),
                "Low": r.get("low_price"),
                "Close": r.get("trade_price"),
                "Volume": r.get("candle_acc_trade_volume"),
            }
            for r in rows
        ]
    ).set_index("Date")
    return clean_ohlcv(df, is_intraday=False)


@st.cache_data(ttl=120, show_spinner=False)
def fetch_upbit_intraday(market: str, minutes: int = 5, max_bars: int = 320) -> pd.DataFrame:
    url = f"https://api.upbit.com/v1/candles/minutes/{minutes}"
    rows = []
    to_cursor = None
    pages = max(1, (max_bars + 199) // 200)
    for page in range(pages):
        params = {"market": market.upper(), "count": 200}
        if to_cursor:
            params["to"] = to_cursor
        try:
            resp = requests.get(url, params=params, headers=HEADERS, timeout=10)
            if not resp.ok:
                break
            batch = resp.json()
            if not isinstance(batch, list) or not batch:
                break
            rows.extend(batch)
            if len(batch) < 200:
                break
            to_cursor = batch[-1].get("candle_date_time_utc")
            if page < pages - 1:
                time.sleep(0.08)
        except Exception:
            break
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(
        [
            {
                "Date": r.get("candle_date_time_kst"),
                "Open": r.get("opening_price"),
                "High": r.get("high_price"),
                "Low": r.get("low_price"),
                "Close": r.get("trade_price"),
                "Volume": r.get("candle_acc_trade_volume"),
            }
            for r in rows
        ]
    ).set_index("Date")
    return clean_ohlcv(df, is_intraday=True)


@st.cache_data(ttl=180, show_spinner=False)
def fetch_ohlcv(symbol: str, market: str, tf_code: str = "1d") -> Tuple[pd.DataFrame, str]:
    sym = symbol.strip().upper()
    mkt = (market or "US").upper()

    if tf_code == "5m":
        if mkt == "COIN" or sym.startswith("KRW-"):
            target_sym = sym if sym.startswith("KRW-") else f"KRW-{sym}"
            df_c = fetch_upbit_intraday(target_sym, minutes=5, max_bars=320)
            return (df_c.tail(288) if not df_c.empty else df_c), "KRW"

        candidates = [sym]
        if mkt == "KR" and re.fullmatch(r"\d{6}", sym):
            candidates = [f"{sym}.KS", f"{sym}.KQ"]
        elif mkt == "JP" and re.fullmatch(r"\d{4}", sym):
            candidates = [f"{sym}.T"]

        for cand in candidates:
            df, cur = fetch_yahoo_chart(cand, range_str="5d", interval="5m", include_prepost=False)
            if df.empty:
                df, cur = fetch_yahoo_chart(cand, range_str="5d", interval="5m", include_prepost=True)
            if not df.empty:
                final_cur = "INDEX" if (mkt == "INDEX" or sym.startswith("^")) else (cur or market_currency(mkt, sym))
                if mkt == "CRYPTO" or sym.endswith("-USD"):
                    return df.tail(288), final_cur
                latest_d = df.index[-1].date()
                day_df = df[df.index.date == latest_d]
                return (day_df if len(day_df) >= 10 else df.tail(78)), final_cur
        return pd.DataFrame(), market_currency(mkt, sym)

    if mkt == "COIN" or sym.startswith("KRW-"):
        target_sym = sym if sym.startswith("KRW-") else f"KRW-{sym}"
        max_b = 420 if tf_code == "1d" else (220 if tf_code == "1wk" else 200)
        return fetch_upbit_candles(target_sym, tf_code=tf_code, max_bars=max_b), "KRW"

    y_range = "3y" if tf_code == "1d" else ("5y" if tf_code == "1wk" else "max")
    y_interval = tf_code if tf_code in ("1d", "1wk", "1mo") else "1d"

    candidates = [sym]
    if mkt == "KR" and re.fullmatch(r"\d{6}", sym):
        candidates = [f"{sym}.KS", f"{sym}.KQ"]
    elif mkt == "JP" and re.fullmatch(r"\d{4}", sym):
        candidates = [f"{sym}.T"]

    for cand in candidates:
        df, cur = fetch_yahoo_chart(cand, range_str=y_range, interval=y_interval)
        if not df.empty:
            final_cur = "INDEX" if (mkt == "INDEX" or sym.startswith("^")) else (cur or market_currency(mkt, sym))
            return df, final_cur

    if fdr is not None:
        try:
            start_dt = (dt.date.today() - dt.timedelta(days=1100 if tf_code == "1d" else 3650)).isoformat()
            raw = fdr.DataReader(sym, start=start_dt)
            df = clean_ohlcv(raw, is_intraday=False)
            if not df.empty:
                if tf_code == "1wk":
                    df = resample_ohlcv(df, "W")
                elif tf_code == "1mo":
                    df = resample_ohlcv(df, "M")
                return df, market_currency(mkt, sym)
        except Exception:
            pass
    return pd.DataFrame(), market_currency(mkt, sym)


def resample_ohlcv(df: pd.DataFrame, period: str) -> pd.DataFrame:
    if df.empty:
        return df
    rule = "W-FRI" if period == "W" else "ME"
    try:
        grouped = df.resample(rule)
    except ValueError:
        grouped = df.resample("M")
    out = pd.DataFrame(
        {
            "Open": grouped["Open"].first(),
            "High": grouped["High"].max(),
            "Low": grouped["Low"].min(),
            "Close": grouped["Close"].last(),
            "Volume": grouped["Volume"].sum(),
        }
    ).dropna(subset=["Open", "High", "Low", "Close"])
    last_dates = df.groupby(df.index.to_period(period)).apply(lambda g: g.index.max())
    if len(last_dates) == len(out):
        out.index = pd.DatetimeIndex(last_dates.values)
    return out.sort_index()


def resolve_symbol(raw_query: str) -> Dict[str, str]:
    q = raw_query.strip()
    if not q:
        return dict(DEFAULT_PORTFOLIO[0])
    q_up = q.upper()
    q_nospace = re.sub(r"\s+", "", q).upper()

    for key, val in TICKER_ALIASES.items():
        if q_up == key.upper() or q_nospace == re.sub(r"\s+", "", key).upper():
            return {"symbol": val[0], "label": val[1], "market": val[2]}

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
        code = m.get("market", "")
        kn = m.get("korean_name", "")
        en = m.get("english_name", "")
        short = code.replace("KRW-", "")
        if q == kn or q_nospace == re.sub(r"\s+", "", kn).upper() or q_up == en.upper() or q_up == short:
            return {"symbol": code, "label": f"{kn} ({code})", "market": "COIN"}

    krx = get_krx_listing()
    if not krx.empty:
        names_upper = krx["Name"].fillna("").astype(str).str.upper()
        exact = krx[names_upper == q_up]
        if not exact.empty:
            row = exact.iloc[0]
            return {"symbol": row["Code"], "label": f"{row['Name']} ({row['Code']})", "market": "KR"}
        part = krx[krx["Name"].fillna("").astype(str).str.contains(re.escape(q), case=False, na=False)]
        if not part.empty:
            row = part.iloc[0]
            return {"symbol": row["Code"], "label": f"{row['Name']} ({row['Code']})", "market": "KR"}

    if len(q) >= 2:
        for m in upbit_mkts:
            kn = m.get("korean_name", "")
            if q in kn:
                code = m.get("market", "")
                return {"symbol": code, "label": f"{kn} ({code})", "market": "COIN"}

    if re.fullmatch(r"[A-Z0-9.\-^=]{1,12}", q_up):
        mkt = "INDEX" if q_up.startswith("^") else ("JP" if q_up.endswith(".T") else "US")
        return {"symbol": q_up, "label": q_up, "market": mkt}

    try:
        resp = requests.get(
            "https://query1.finance.yahoo.com/v1/finance/search",
            params={"q": q, "quotesCount": 3, "newsCount": 0},
            headers=HEADERS,
            timeout=6,
        )
        if resp.ok:
            quotes = resp.json().get("quotes", [])
            if quotes:
                q0 = quotes[0]
                sym = str(q0.get("symbol", "")).upper()
                sname = str(q0.get("shortname") or q0.get("longname") or sym)
                if sym.endswith(".T"):
                    mkt = "JP"
                elif sym.endswith(".KS") or sym.endswith(".KQ"):
                    mkt = "KR"
                    sym = sym.split(".")[0]
                elif sym.startswith("^"):
                    mkt = "INDEX"
                elif sym.endswith("-USD"):
                    mkt = "CRYPTO"
                else:
                    mkt = "US"
                return {"symbol": sym, "label": f"{sname} ({sym})", "market": mkt}
    except Exception:
        pass

    return {"symbol": q_up, "label": q_up, "market": "US"}


# ==============================================================================
# 5. 글로벌 8대 시장 지표 & 시장 날씨
# ==============================================================================
@st.cache_data(ttl=120, show_spinner=False)
def fetch_market_overview() -> Dict:
    specs = [
        ("sp500", "^GSPC", "S&P 500"),
        ("nasdaq", "^IXIC", "나스닥"),
        ("kospi", "^KS11", "코스피"),
        ("kosdaq", "^KQ11", "코스닥"),
        ("btc", "BTC-USD", "비트코인 ($)"),
        ("usdkrw", "KRW=X", "원/달러"),
        ("jpykrw", "JPYKRW=X", "원/100엔"),
        ("vix", "^VIX", "VIX 공포지수"),
    ]
    data = {}
    for key, sym, label in specs:
        df, _ = fetch_yahoo_chart(sym, range_str="3mo", interval="1d")
        if df.empty or len(df) < 1:
            data[key] = {"label": label, "value": None, "pct": None, "above20": None, "date": ""}
            continue
        close = df["Close"]
        curr = float(close.iloc[-1])
        prev = float(close.iloc[-2]) if len(close) >= 2 else curr
        if key == "jpykrw" and curr < 30:
            curr *= 100.0
            prev *= 100.0
        pct = ((curr - prev) / prev * 100.0) if prev > 0 else 0.0
        ma20 = float(close.rolling(20, min_periods=10).mean().iloc[-1]) if len(close) >= 10 else None
        above20 = (curr >= ma20) if is_finite(ma20) else None
        data[key] = {
            "label": label,
            "value": curr,
            "pct": pct,
            "above20": above20,
            "date": df.index[-1].strftime("%m-%d"),
        }

    sp_ok = data["sp500"]["above20"]
    nq_ok = data["nasdaq"]["above20"]
    vix_val = data["vix"]["value"]
    kp_ok = data["kospi"]["above20"]

    if sp_ok is True and nq_ok is True and (vix_val is None or vix_val < 22):
        level = "맑음"
        color = "#0CA678"
        title = "미국장 맑음 (시장 우호적)"
        desc = "S&P500·나스닥 모두 20일선 위에서 안정적이고 VIX도 차분합니다. 정상적인 스윙·분할 진입 환경입니다."
        score_delta = 6
    elif (is_finite(vix_val) and vix_val >= 28) or (sp_ok is False and nq_ok is False and is_finite(vix_val) and vix_val >= 23):
        level = "폭풍 주의"
        color = "#F04452"
        title = "미국장 폭풍 주의 (방어 우선)"
        desc = "주요 지수가 20일선 아래에 있고 변동성(VIX)도 높습니다. 공격적 추격 매수보다 현금 비중·지지 확인이 우선입니다."
        score_delta = -10
    else:
        level = "흐림"
        color = "#D97706"
        title = "미국장 흐림 (선별·분할 대응)"
        desc = "지수와 공포지수가 엇갈리거나 단기 조정 구간입니다. 확실한 자리만 비중을 낮춰 분할 접근하세요."
        score_delta = -2

    if kp_ok is False:
        desc += " (참고: 코스피는 20일선 하회 중)"

    return {
        "metrics": data,
        "weather": {"level": level, "color": color, "title": title, "desc": desc, "score_delta": score_delta},
    }


# ==============================================================================
# 6. 정밀 차트 분석 엔진
# ==============================================================================
def calc_indicators(
    df: pd.DataFrame,
    ma_periods: Tuple[int, ...] = (5, 10, 20, 60, 120, 200),
    bb_period: int = 20,
    bb_std: float = 2.0,
    rsi_period: int = 14,
    macd_fast: int = 12,
    macd_slow: int = 26,
    macd_signal: int = 9,
) -> pd.DataFrame:
    out = df.copy()
    close = out["Close"]
    high = out["High"]
    low = out["Low"]
    vol = out["Volume"]

    for p in ma_periods:
        out[f"MA{p}"] = close.rolling(p, min_periods=p).mean()

    bb_mid = close.rolling(bb_period, min_periods=bb_period).mean()
    bb_sd = close.rolling(bb_period, min_periods=bb_period).std(ddof=0)
    out["BB_Mid"] = bb_mid
    out["BB_Up"] = bb_mid + bb_std * bb_sd
    out["BB_Low"] = bb_mid - bb_std * bb_sd
    bb_width = out["BB_Up"] - out["BB_Low"]
    out["BB_PctB"] = np.where(bb_width > 0, (close - out["BB_Low"]) / bb_width * 100.0, np.nan)
    out["BB_BW"] = np.where(bb_mid > 0, bb_width / bb_mid * 100.0, np.nan)

    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1.0 / rsi_period, min_periods=rsi_period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / rsi_period, min_periods=rsi_period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    rsi = rsi.where(avg_loss > 0, np.where(avg_gain > 0, 100.0, 50.0))
    out["RSI"] = rsi

    ema_f = close.ewm(span=macd_fast, adjust=False).mean()
    ema_s = close.ewm(span=macd_slow, adjust=False).mean()
    out["MACD"] = ema_f - ema_s
    out["MACD_Sig"] = out["MACD"].ewm(span=macd_signal, adjust=False).mean()
    out["MACD_Hist"] = out["MACD"] - out["MACD_Sig"]

    prev_c = close.shift(1)
    tr = pd.concat([(high - low), (high - prev_c).abs(), (low - prev_c).abs()], axis=1).max(axis=1)
    out["ATR"] = tr.ewm(alpha=1.0 / 14, min_periods=14, adjust=False).mean()
    out["ATR_Pct"] = np.where(close > 0, out["ATR"] / close * 100.0, np.nan)

    up_move = high.diff()
    down_move = -low.diff()
    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)
    tr_s = tr.ewm(alpha=1.0 / 14, min_periods=14, adjust=False).mean()
    p_di = 100.0 * pd.Series(plus_dm, index=out.index).ewm(alpha=1.0 / 14, min_periods=14, adjust=False).mean() / tr_s.replace(0.0, np.nan)
    m_di = 100.0 * pd.Series(minus_dm, index=out.index).ewm(alpha=1.0 / 14, min_periods=14, adjust=False).mean() / tr_s.replace(0.0, np.nan)
    dx = 100.0 * (p_di - m_di).abs() / (p_di + m_di).replace(0.0, np.nan)
    out["Plus_DI"] = p_di
    out["Minus_DI"] = m_di
    out["ADX"] = dx.ewm(alpha=1.0 / 14, min_periods=14, adjust=False).mean()

    out["Vol_MA20_Prev"] = vol.shift(1).rolling(20, min_periods=5).mean()

    tenkan = (high.rolling(9).max() + low.rolling(9).min()) / 2.0
    kijun = (high.rolling(26).max() + low.rolling(26).min()) / 2.0
    out["Ichi_A"] = ((tenkan + kijun) / 2.0).shift(26)
    out["Ichi_B"] = ((high.rolling(52).max() + low.rolling(52).min()) / 2.0).shift(26)

    if "MA20" in out.columns:
        prev_above = close.shift(1) >= out["MA20"].shift(1)
        curr_above = close >= out["MA20"]
        out["MA20_Break_Up"] = (~prev_above) & curr_above & out["MA20"].notna()
        out["MA20_Break_Dn"] = prev_above & (~curr_above) & out["MA20"].notna()
    else:
        out["MA20_Break_Up"] = False
        out["MA20_Break_Dn"] = False

    macd_prev_up = out["MACD"].shift(1) >= out["MACD_Sig"].shift(1)
    macd_curr_up = out["MACD"] >= out["MACD_Sig"]
    out["MACD_GC"] = (~macd_prev_up) & macd_curr_up
    out["MACD_DC"] = macd_prev_up & (~macd_curr_up)

    return out


def compute_volume_ratio(df: pd.DataFrame, market: str, tf_code: str) -> Tuple[Optional[float], str]:
    if len(df) < 6:
        return None, "데이터 부족"
    now_kst = dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))
    last_dt = df.index[-1].date()
    curr_vol = float(df["Volume"].iloc[-1])
    prev_avg = float(df["Vol_MA20_Prev"].iloc[-1]) if is_finite(df["Vol_MA20_Prev"].iloc[-1]) else 0.0

    if prev_avg <= 0:
        return None, "거래량 정보 없음"

    if tf_code == "1d" and last_dt == now_kst.date():
        mkt = (market or "US").upper()
        if mkt == "COIN":
            start_today = now_kst.replace(hour=9, minute=0, second=0, microsecond=0)
            if now_kst < start_today:
                start_today -= dt.timedelta(days=1)
            elapsed_h = (now_kst - start_today).total_seconds() / 3600.0
            if elapsed_h < 1.0 and len(df) >= 3:
                p_vol = float(df["Volume"].iloc[-2])
                p_avg = float(df["Vol_MA20_Prev"].iloc[-2]) if is_finite(df["Vol_MA20_Prev"].iloc[-2]) else 0.0
                if p_avg > 0:
                    return p_vol / p_avg, "장초반 전일봉 기준"
            if 1.0 <= elapsed_h < 23.5:
                elapsed_frac = elapsed_h / 24.0
                return (curr_vol / elapsed_frac) / prev_avg, f"진행봉 환산 ({elapsed_h:.1f}h/24h)"
        elif mkt == "KR" and now_kst.weekday() < 5:
            open_t = now_kst.replace(hour=9, minute=0, second=0, microsecond=0)
            close_t = now_kst.replace(hour=15, minute=30, second=0, microsecond=0)
            if open_t <= now_kst < close_t:
                elapsed_m = (now_kst - open_t).total_seconds() / 60.0
                if elapsed_m < 25 and len(df) >= 3:
                    p_vol = float(df["Volume"].iloc[-2])
                    p_avg = float(df["Vol_MA20_Prev"].iloc[-2]) if is_finite(df["Vol_MA20_Prev"].iloc[-2]) else 0.0
                    if p_avg > 0:
                        return p_vol / p_avg, "장초반 전일봉 기준"
                elapsed_frac = max(elapsed_m / 390.0, 0.08)
                return (curr_vol / elapsed_frac) / prev_avg, f"장중 환산 ({int(elapsed_m)}분/390분)"

    return curr_vol / prev_avg, "직전 20봉 평균 대비"


def detect_rsi_divergence(df: pd.DataFrame, lookback: int = 70) -> str:
    sub = df.tail(lookback)
    if len(sub) < 25 or sub["RSI"].isna().all():
        return "없음"
    lows = sub["Low"].values
    highs = sub["High"].values
    rsis = sub["RSI"].values

    pivot_lows = []
    pivot_highs = []
    w = 3
    for i in range(w, len(sub) - w):
        if is_finite(rsis[i]):
            if lows[i] == np.min(lows[i - w : i + w + 1]):
                pivot_lows.append((i, lows[i], rsis[i]))
            if highs[i] == np.max(highs[i - w : i + w + 1]):
                pivot_highs.append((i, highs[i], rsis[i]))

    if len(pivot_lows) >= 2:
        i1, p1, r1 = pivot_lows[-2]
        i2, p2, r2 = pivot_lows[-1]
        if (i2 - i1) >= 6 and p2 < p1 * 0.995 and r2 > r1 + 2.5 and r2 < 52:
            return "강세 다이버전스 (바닥 반등 신호)"
    if len(pivot_highs) >= 2:
        i1, p1, r1 = pivot_highs[-2]
        i2, p2, r2 = pivot_highs[-1]
        if (i2 - i1) >= 6 and p2 > p1 * 1.005 and r2 < r1 - 2.5 and r2 > 55:
            return "약세 다이버전스 (고점 둔화 주의)"
    return "뚜렷한 다이버전스 없음"


def analyze_symbol(
    symbol: str,
    label: str,
    market: str,
    mode: str,
    weather_delta: int = 0,
    weather_level: str = "맑음",
    bb_period: int = 20,
    bb_std: float = 2.0,
    rsi_period: int = 14,
    macd_fast: int = 12,
    macd_slow: int = 26,
    macd_signal: int = 9,
) -> Optional[Dict]:
    raw_daily, cur = fetch_ohlcv(symbol, market, tf_code="1d")
    if raw_daily.empty or len(raw_daily) < 25:
        return None
    df = calc_indicators(
        raw_daily,
        bb_period=bb_period,
        bb_std=bb_std,
        rsi_period=rsi_period,
        macd_fast=macd_fast,
        macd_slow=macd_slow,
        macd_signal=macd_signal,
    )

    raw_weekly, _ = fetch_ohlcv(symbol, market, tf_code="1wk")
    if raw_weekly.empty or len(raw_weekly) < 15:
        raw_weekly = resample_ohlcv(raw_daily, "W")
    wdf = calc_indicators(raw_weekly, ma_periods=(10, 20, 40), rsi_period=14) if len(raw_weekly) >= 12 else pd.DataFrame()

    is_swing = "스윙" in mode
    close = float(df["Close"].iloc[-1])
    open_p = float(df["Open"].iloc[-1])
    high_p = float(df["High"].iloc[-1])
    low_p = float(df["Low"].iloc[-1])
    prev_c = float(df["Close"].iloc[-2]) if len(df) >= 2 else close
    chg_pct = (close - prev_c) / prev_c * 100.0 if prev_c > 0 else 0.0
    last_date_str = df.index[-1].strftime("%Y-%m-%d")

    ma20 = float(df["MA20"].iloc[-1]) if is_finite(df["MA20"].iloc[-1]) else None
    ma60 = float(df["MA60"].iloc[-1]) if is_finite(df["MA60"].iloc[-1]) else None
    ma200 = float(df["MA200"].iloc[-1]) if is_finite(df["MA200"].iloc[-1]) else None

    ma20_disp = ((close - ma20) / ma20 * 100.0) if is_finite(ma20) and ma20 > 0 else None
    ma20_prev5 = float(df["MA20"].iloc[-6]) if len(df) >= 26 and is_finite(df["MA20"].iloc[-6]) else None
    ma20_slope = ((ma20 - ma20_prev5) / ma20_prev5 * 100.0) if is_finite(ma20) and is_finite(ma20_prev5) and ma20_prev5 > 0 else 0.0

    above_ma20 = bool(is_finite(ma20) and close >= ma20)
    streak = 0
    if is_finite(ma20):
        c_arr = df["Close"].values
        m_arr = df["MA20"].values
        for idx in range(len(df) - 1, -1, -1):
            if not is_finite(m_arr[idx]):
                break
            if (c_arr[idx] >= m_arr[idx]) == above_ma20:
                streak += 1
            else:
                break

    w_trend = "판별 불가"
    w_above20 = None
    w_rsi = None
    if not wdf.empty and "MA20" in wdf.columns and is_finite(wdf["MA20"].iloc[-1]):
        wc = float(wdf["Close"].iloc[-1])
        wm20 = float(wdf["MA20"].iloc[-1])
        wm20_p = float(wdf["MA20"].iloc[-4]) if len(wdf) >= 24 and is_finite(wdf["MA20"].iloc[-4]) else wm20
        w_rsi = float(wdf["RSI"].iloc[-1]) if is_finite(wdf["RSI"].iloc[-1]) else None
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
    macd_gc_recent = bool(df["MACD_GC"].tail(3).any())
    macd_dc_recent = bool(df["MACD_DC"].tail(3).any())
    bb_up = float(df["BB_Up"].iloc[-1]) if is_finite(df["BB_Up"].iloc[-1]) else None
    bb_low = float(df["BB_Low"].iloc[-1]) if is_finite(df["BB_Low"].iloc[-1]) else None
    bb_pctb = float(df["BB_PctB"].iloc[-1]) if is_finite(df["BB_PctB"].iloc[-1]) else None
    bb_bw = float(df["BB_BW"].iloc[-1]) if is_finite(df["BB_BW"].iloc[-1]) else None
    bb_squeeze = False
    if is_finite(bb_bw) and df["BB_BW"].dropna().shape[0] >= 30:
        bw_hist = df["BB_BW"].dropna().tail(120)
        bb_squeeze = bb_bw <= float(np.percentile(bw_hist, 25))

    atr = float(df["ATR"].iloc[-1]) if is_finite(df["ATR"].iloc[-1]) else close * 0.03
    atr_pct = (atr / close * 100.0) if close > 0 else 3.0
    adx = float(df["ADX"].iloc[-1]) if is_finite(df["ADX"].iloc[-1]) else None
    plus_di = float(df["Plus_DI"].iloc[-1]) if is_finite(df["Plus_DI"].iloc[-1]) else None
    minus_di = float(df["Minus_DI"].iloc[-1]) if is_finite(df["Minus_DI"].iloc[-1]) else None

    vol_ratio, vol_note = compute_volume_ratio(df, market, "1d")

    rng = max(high_p - low_p, 1e-9)
    upper_wick_ratio = (high_p - max(open_p, close)) / rng
    lower_wick_ratio = (min(open_p, close) - low_p) / rng
    tail_signal = "일반 캔들"
    if upper_wick_ratio >= 0.45 and (vol_ratio or 0) >= 1.35:
        tail_signal = "긴 윗꼬리 대량 거래 (매물 출회 경고)"
    elif upper_wick_ratio >= 0.50:
        tail_signal = "윗꼬리 저항 (차익 실현 압력)"
    elif lower_wick_ratio >= 0.45 and (close >= open_p or chg_pct >= -1.0):
        tail_signal = "긴 아래꼬리 (저가 매수세 유입)"

    ichi_a = float(df["Ichi_A"].iloc[-1]) if is_finite(df["Ichi_A"].iloc[-1]) else None
    ichi_b = float(df["Ichi_B"].iloc[-1]) if is_finite(df["Ichi_B"].iloc[-1]) else None
    if is_finite(ichi_a) and is_finite(ichi_b):
        c_top, c_bot = max(ichi_a, ichi_b), min(ichi_a, ichi_b)
        if close > c_top:
            ichi_state = "구름대 위 (중기 강세)"
        elif close < c_bot:
            ichi_state = "구름대 아래 (저항 구간)"
        else:
            ichi_state = "구름대 내부 (방향 탐색)"
    else:
        ichi_state = "데이터 축적 중"

    div_msg = detect_rsi_divergence(df)
    hi_52w = float(df["High"].tail(252).max())
    dd_52w = (close - hi_52w) / hi_52w * 100.0 if hi_52w > 0 else 0.0

    fib_sub = df.tail(120)
    fib_hi = float(fib_sub["High"].max())
    fib_lo = float(fib_sub["Low"].min())
    fib_diff = fib_hi - fib_lo
    fib_382 = fib_hi - fib_diff * 0.382
    fib_500 = fib_hi - fib_diff * 0.500
    fib_618 = fib_hi - fib_diff * 0.618

    # 1) 추세 & 이평선 (30점)
    p_trend = 10
    if is_finite(ma20):
        if above_ma20:
            p_trend += 7 if is_swing else 5
            if streak >= 2:
                p_trend += 2
        else:
            p_trend -= 5 if is_swing else 2
    if ma20_slope > 0.3:
        p_trend += 3
    elif ma20_slope < -0.5:
        p_trend -= 3
    if w_above20 is True:
        p_trend += 6
    elif w_above20 is False:
        p_trend -= 5 if is_swing else 3
    if is_finite(ma60) and close >= ma60:
        p_trend += 2
    if is_finite(ma200):
        if close >= ma200:
            p_trend += 2
        elif not is_swing and dd_52w <= -25:
            p_trend += 1
    if ichi_state.startswith("구름대 위"):
        p_trend += 2
    elif ichi_state.startswith("구름대 아래"):
        p_trend -= 2
    p_trend = int(np.clip(p_trend, 0, 30))

    # 2) 모멘텀 & 탄력 (25점)
    p_mom = 12
    if is_finite(macd) and is_finite(macd_sig):
        p_mom += 4 if macd >= macd_sig else -4
        if macd > 0:
            p_mom += 2
        if macd_gc_recent:
            p_mom += 3
        elif macd_dc_recent:
            p_mom -= 3
        if is_finite(macd_hist) and is_finite(macd_hist_prev) and macd_hist > macd_hist_prev:
            p_mom += 1
    if is_finite(rsi):
        if is_swing:
            if 50 <= rsi <= 68:
                p_mom += 4
            elif rsi > 74:
                p_mom -= 5
            elif rsi < 32:
                p_mom += 1
            elif rsi < 45:
                p_mom -= 2
        else:
            if 32 <= rsi <= 52:
                p_mom += 5
            elif rsi < 32:
                p_mom += 3
            elif rsi > 70:
                p_mom -= 6
    if "강세 다이버전스" in div_msg:
        p_mom += 4
    elif "약세 다이버전스" in div_msg:
        p_mom -= 4
    p_mom = int(np.clip(p_mom, 0, 25))

    # 3) 수급 & 캔들 패턴 (20점)
    p_vol = 10
    if is_finite(vol_ratio):
        vr = float(vol_ratio)
        if vr >= 1.5 and chg_pct > 0 and "윗꼬리" not in tail_signal:
            p_vol += 6
        elif vr >= 1.2 and chg_pct > 0:
            p_vol += 3
        elif vr >= 1.5 and chg_pct < -1.0:
            p_vol -= 6
        elif vr < 0.7 and chg_pct > 0:
            p_vol -= 2
        elif vr < 0.7 and chg_pct < 0 and is_finite(ma20) and close >= ma20:
            p_vol += 2
    if "대량 거래 (매물 출회" in tail_signal:
        p_vol -= 4
    elif "긴 아래꼬리" in tail_signal:
        p_vol += 4
    p_vol = int(np.clip(p_vol, 0, 20))

    # 4) 변동성 & 가격 위치 (15점)
    p_pos = 8
    overheat_limit = max(6.0, atr_pct * 2.3)
    if is_finite(ma20_disp):
        if is_swing:
            if -2.0 <= ma20_disp <= atr_pct * 1.3:
                p_pos += 4
            elif ma20_disp > overheat_limit:
                p_pos -= 5
            elif ma20_disp < -atr_pct * 2.2:
                p_pos -= 2
        else:
            if -65 <= dd_52w <= -20:
                p_pos += 4
            elif ma20_disp > overheat_limit:
                p_pos -= 5
    if is_finite(adx):
        if adx < 18:
            p_pos -= 2
        elif adx >= 25 and is_finite(plus_di) and is_finite(minus_di) and plus_di > minus_di:
            p_pos += 3
    if bb_squeeze:
        p_pos += 2
    p_pos = int(np.clip(p_pos, 0, 15))

    # 5) 시장 환경 보정 (10점)
    p_mkt = int(np.clip(5 + round(weather_delta * 0.5), 0, 10))
    total_score = int(np.clip(p_trend + p_mom + p_vol + p_pos + p_mkt, 0, 100))

    if is_finite(ma20_disp) and ma20_disp > max(8.0, atr_pct * 2.6) and (rsi or 50) > 69:
        verdict = "과열 · 추격 매수 주의"
        v_icon = "🟠"
        v_color = "#EA580C"
        v_summary = f"20일선 대비 +{ma20_disp:.1f}% 이격과 과매수 흐름이 겹쳤습니다. 지금 따라붙기보다 2차 눌림목 대기 가격까지 조정을 기다리세요."
    elif total_score >= 72:
        verdict = "진입 검토 (추세 양호)" if is_swing else "분할 매집 양호"
        v_icon = "🟢"
        v_color = "#0CA678"
        v_summary = "큰 파도(주봉)와 일봉·수급 지표가 우호적입니다. 한 번에 몰빵하지 말고 1차 비중 진입 후 지지선을 체크하세요."
    elif total_score >= 52:
        verdict = "조건부 · 분할/관망"
        v_icon = "🟡"
        v_color = "#D97706"
        v_summary = "긍정 신호와 주의 신호가 섞여 있는 구간입니다. 거래량 증가와 20일선 안착(또는 눌림목 지지)을 확인하며 소액 분할로 접근하세요."
    else:
        verdict = "진입 보류 (주봉·일봉 동반 하락)" if w_above20 is False else "진입 보류 (추세 약화)"
        v_icon = "🔴"
        v_color = "#E03131"
        v_summary = f"하락·조정 압력이 우세합니다({total_score}점). 떨어지는 칼날 구간이니 최소 20일선({fmt_price(ma20, cur)}) 회복을 확인하고 들어가세요."

    min_gap = max(atr * 0.85, close * 0.025)
    entry1 = close
    sup_cands = [x for x in (ma20, ma60, bb_low, fib_382, fib_500, fib_618) if is_finite(x) and x < close]
    below_gap = [x for x in sup_cands if (close - x) >= min_gap]
    entry2 = max(below_gap) if below_gap else max(close - max(atr * 1.4, close * 0.04), close * 0.5)

    stop_mult = 1.2 if is_swing else 1.8
    recent_lo20 = float(df["Low"].tail(20).min())
    stop_raw = min(entry2 - max(atr * stop_mult * 0.65, entry2 * 0.03), recent_lo20 * 0.99)
    stop_loss = max(min(stop_raw, entry2 - max(atr * 0.8, entry2 * 0.028)), close * 0.45)

    res_cands = [
        float(df["High"].tail(60).max()),
        float(df["High"].tail(120).max()),
        bb_up if is_finite(bb_up) else 0.0,
        hi_52w,
    ]
    above_res = sorted([x for x in res_cands if is_finite(x) and x >= close + max(atr * 1.2, close * 0.04)])
    target1 = above_res[0] if above_res else close + max(atr * 2.5, close * 0.08)

    risk = max(entry1 - stop_loss, 1e-9)
    reward = max(target1 - entry1, 0.0)
    rr_ratio = reward / risk

    disp_txt = f"{ma20_disp:+.1f}%" if is_finite(ma20_disp) else "-"
    w_rsi_part = f" (주봉 RSI {w_rsi:.1f})" if is_finite(w_rsi) else ""
    above_word = "위" if above_ma20 else "아래"
    rsi_txt = f"{rsi:.1f}" if is_finite(rsi) else "-"
    vol_txt = f"{vol_ratio:.2f}배" if is_finite(vol_ratio) else "-"
    adx_txt = f"{adx:.1f}" if is_finite(adx) else "-"
    macd_state_txt = "시그널 상회" if (macd or 0) >= (macd_sig or 0) else "시그널 하회"
    macd_short_txt = "상회" if (macd or 0) >= (macd_sig or 0) else "하회"
    macd_zero_txt = "0선 위 강세권" if (macd or 0) >= 0 else "0선 아래 약세권"
    macd_zero_short = "0선위" if (macd or 0) >= 0 else "0선아래"
    if is_finite(adx) and adx < 18:
        adx_note_txt = " (횡보장 속임수 주의)"
    elif is_finite(adx) and adx >= 25:
        adx_note_txt = " (추세 형성 중)"
    else:
        adx_note_txt = " (보통)"
    bb_sq_txt = "에너지 응축(스퀴즈)" if bb_squeeze else "일반 폭"
    bb_sq_short = "예" if bb_squeeze else "아니오"

    lines = [
        ("① 추세 · 큰 파도(주봉)", f"주봉은 <b>{w_trend}</b>{w_rsi_part}, 일봉은 20일선 <b>{above_word} {streak}일째</b> (기울기 {ma20_slope:+.2f}%) 입니다."),
        ("② 가격 위치 · ATR 과열", f"20일선 괴리율은 <b>{disp_txt}</b> (평소 일일 변동폭 ATR {atr_pct:.1f}% 기준 과열선 ±{overheat_limit:.1f}%)이며, 52주 고점 대비 <b>{dd_52w:.1f}%</b> 위치입니다."),
        ("③ 상승 탄력 · 다이버전스", f"RSI(14) <b>{rsi_txt}</b> · MACD <b>{macd_state_txt}</b> ({macd_zero_txt}) · 다이버전스: <b>{div_msg}</b>."),
        ("④ 거래량 · 캔들 꼬리", f"거래량은 {vol_note} <b>{vol_txt}</b>이며, 오늘 캔들 형태는 <b>{tail_signal}</b> 입니다."),
        ("⑤ 횡보장 · 응축 · 구름대", f"ADX 추세 강도 <b>{adx_txt}</b>{adx_note_txt} · 볼린저밴드 <b>{bb_sq_txt}</b> · 일목 <b>{ichi_state}</b>."),
        ("⑥ 핵심 가격 · 손익비 전략", f"2차 눌림목 <b>{fmt_price(entry2, cur)}</b> / 1차 목표 저항선 <b>{fmt_price(target1, cur)}</b> / 추세 이탈 경고선 <b>{fmt_price(stop_loss, cur)}</b> (예상 손익비 <b>1 : {rr_ratio:.2f}</b>)."),
    ]

    gemini_prompt = (
        f"[차트 자동 진단 요약 · {mode}]\n"
        f"- 종목: {label} ({symbol}, {market}) / 기준일: {last_date_str}\n"
        f"- 현재가: {fmt_price(close, cur)} (전일비 {chg_pct:+.2f}%) | 시장날씨: {weather_level}\n"
        f"- 종합점수: {total_score}/100 ({verdict}) [추세 {p_trend}/30 · 모멘텀 {p_mom}/25 · 수급 {p_vol}/20 · 위치 {p_pos}/15 · 환경 {p_mkt}/10]\n"
        f"- 주봉: {w_trend} | 일봉 20일선: {above_word} {streak}일째 (괴리 {disp_txt}, 기울기 {ma20_slope:+.2f}%)\n"
        f"- RSI(14): {rsi_txt} | MACD: {macd_short_txt} ({macd_zero_short}) | 다이버전스: {div_msg}\n"
        f"- 거래량: {vol_txt} ({vol_note}) | 캔들: {tail_signal}\n"
        f"- ADX: {adx_txt} | ATR: {atr_pct:.1f}% | BB 스퀴즈: {bb_sq_short} | 일목: {ichi_state}\n"
        f"- 52주고점 대비: {dd_52w:.1f}% | 피보나치(38.2/50/61.8%): {fmt_plain_num(fib_382, cur)} / {fmt_plain_num(fib_500, cur)} / {fmt_plain_num(fib_618, cur)}\n"
        f"- 분할가격: 1차 {fmt_price(entry1, cur)} / 2차눌림 {fmt_price(entry2, cur)} / 1차목표 {fmt_price(target1, cur)} / 경고선 {fmt_price(stop_loss, cur)} (손익비 1:{rr_ratio:.2f})\n"
        f"-> 위 차트 수치와 최신 뉴스·실적·리스크를 합쳐서 진입/대응 의견을 정리해줘."
    )

    return {
        "symbol": symbol,
        "label": label,
        "market": market,
        "currency": cur,
        "date": last_date_str,
        "price": close,
        "chg_pct": chg_pct,
        "total_score": total_score,
        "pillars": [
            ("추세·이평선", p_trend, 30, "#3182F6"),
            ("모멘텀·탄력", p_mom, 25, "#0CA678"),
            ("수급·캔들", p_vol, 20, "#D97706"),
            ("변동성·위치", p_pos, 15, "#7C3AED"),
            ("시장 환경", p_mkt, 10, "#0284C7"),
        ],
        "verdict": verdict,
        "v_icon": v_icon,
        "v_color": v_color,
        "v_summary": v_summary,
        "w_trend": w_trend,
        "above_ma20": above_ma20,
        "streak": streak,
        "ma20": ma20,
        "ma20_disp": ma20_disp,
        "ma20_slope": ma20_slope,
        "ma60": ma60,
        "ma200": ma200,
        "rsi": rsi,
        "macd": macd,
        "macd_sig": macd_sig,
        "bb_pctb": bb_pctb,
        "bb_squeeze": bb_squeeze,
        "atr": atr,
        "atr_pct": atr_pct,
        "adx": adx,
        "vol_ratio": vol_ratio,
        "vol_note": vol_note,
        "tail_signal": tail_signal,
        "ichi_state": ichi_state,
        "div_msg": div_msg,
        "dd_52w": dd_52w,
        "fib_382": fib_382,
        "fib_500": fib_500,
        "fib_618": fib_618,
        "entry1": entry1,
        "entry2": entry2,
        "target1": target1,
        "stop_loss": stop_loss,
        "rr_ratio": rr_ratio,
        "lines": lines,
        "gemini_prompt": gemini_prompt,
        "df": df,
    }


# ==============================================================================
# 7. 차트 렌더러 (라이트 모드 · 1일(5분) 분봉 완벽 지원)
# ==============================================================================
def _clean_js_val(v):
    if v is None:
        return None
    try:
        fv = float(v)
        return fv if math.isfinite(fv) else None
    except Exception:
        return None


def render_tradingview_chart(
    df: pd.DataFrame,
    currency: str,
    is_intraday: bool,
    show_ma: bool,
    show_bb: bool,
    show_vol: bool,
    show_rsi: bool,
    show_macd: bool,
    use_log: bool,
    price_lines: List[Dict],
    height_px: int = 380,
) -> None:
    sub = df.tail(320).copy().sort_index()
    if sub.empty:
        st.info("표시할 차트 데이터가 없습니다.")
        return

    candles, vols = [], []
    ma5_d, ma20_d, ma60_d, ma200_d = [], [], [], []
    bbu_d, bbl_d = [], []
    rsi_d, macd_d, macds_d, macdh_d = [], [], [], []
    markers = []
    seen_t = set()

    for i in range(len(sub)):
        ts_val = sub.index[i]
        if is_intraday:
            t_key = int((ts_val - pd.Timestamp("1970-01-01")) // pd.Timedelta("1s"))
        else:
            t_key = ts_val.strftime("%Y-%m-%d")
        if t_key in seen_t:
            continue
        o = _clean_js_val(sub["Open"].iloc[i])
        h = _clean_js_val(sub["High"].iloc[i])
        l = _clean_js_val(sub["Low"].iloc[i])
        c = _clean_js_val(sub["Close"].iloc[i])
        v = _clean_js_val(sub["Volume"].iloc[i]) or 0.0
        if None in (o, h, l, c):
            continue
        seen_t.add(t_key)

        candles.append({"time": t_key, "open": o, "high": h, "low": l, "close": c})
        vols.append({"time": t_key, "value": v, "color": "rgba(240,68,82,0.36)" if c >= o else "rgba(49,130,246,0.36)"})

        if "MA5" in sub.columns:
            val = _clean_js_val(sub["MA5"].iloc[i])
            if val is not None:
                ma5_d.append({"time": t_key, "value": val})
        if "MA20" in sub.columns:
            val = _clean_js_val(sub["MA20"].iloc[i])
            if val is not None:
                ma20_d.append({"time": t_key, "value": val})
        if "MA60" in sub.columns:
            val = _clean_js_val(sub["MA60"].iloc[i])
            if val is not None:
                ma60_d.append({"time": t_key, "value": val})
        if "MA200" in sub.columns:
            val = _clean_js_val(sub["MA200"].iloc[i])
            if val is not None:
                ma200_d.append({"time": t_key, "value": val})
        if "BB_Up" in sub.columns:
            u = _clean_js_val(sub["BB_Up"].iloc[i])
            b = _clean_js_val(sub["BB_Low"].iloc[i])
            if u is not None and b is not None:
                bbu_d.append({"time": t_key, "value": u})
                bbl_d.append({"time": t_key, "value": b})
        if "RSI" in sub.columns:
            rv = _clean_js_val(sub["RSI"].iloc[i])
            if rv is not None:
                rsi_d.append({"time": t_key, "value": rv})
        if "MACD" in sub.columns:
            mv = _clean_js_val(sub["MACD"].iloc[i])
            ms = _clean_js_val(sub["MACD_Sig"].iloc[i])
            mh = _clean_js_val(sub["MACD_Hist"].iloc[i])
            if mv is not None:
                macd_d.append({"time": t_key, "value": mv})
            if ms is not None:
                macds_d.append({"time": t_key, "value": ms})
            if mh is not None:
                macdh_d.append({"time": t_key, "value": mh, "color": "rgba(240,68,82,0.50)" if mh >= 0 else "rgba(49,130,246,0.50)"})

        if (not is_intraday) and i >= max(0, len(sub) - 150):
            if "MA20_Break_Up" in sub.columns and bool(sub["MA20_Break_Up"].iloc[i]):
                markers.append({"time": t_key, "position": "belowBar", "color": "#0CA678", "shape": "arrowUp", "text": "20돌파"})
            elif "MA20_Break_Dn" in sub.columns and bool(sub["MA20_Break_Dn"].iloc[i]):
                markers.append({"time": t_key, "position": "aboveBar", "color": "#E03131", "shape": "arrowDown", "text": "20이탈"})
            elif "MACD_GC" in sub.columns and bool(sub["MACD_GC"].iloc[i]):
                markers.append({"time": t_key, "position": "belowBar", "color": "#D97706", "shape": "circle", "text": "GC"})

    if is_intraday:
        zoom_btns_html = (
            '<button class="zbtn" data-bars="36">3시간</button>'
            '<button class="zbtn" data-bars="72">6시간</button>'
            '<button class="zbtn active" data-bars="9999">1일 전체</button>'
        )
        default_bars = 9999
        legend_html = (
            '<span style="color:#D97706;">— 5봉선</span>'
            '<span style="color:#F04452;">— 20봉선</span>'
            '<span style="color:#0CA678;">— 60봉선</span>'
            '<span style="color:#6B7684;">· 5분봉 기준 (진단 점수는 일봉)</span>'
        )
    else:
        zoom_btns_html = (
            '<button class="zbtn" data-bars="22">1개월</button>'
            '<button class="zbtn active" data-bars="65">3개월</button>'
            '<button class="zbtn" data-bars="130">6개월</button>'
            '<button class="zbtn" data-bars="252">1년</button>'
            '<button class="zbtn" data-bars="9999">전체</button>'
        )
        default_bars = 65
        legend_html = (
            '<span style="color:#D97706;">— 5선</span>'
            '<span style="color:#F04452;">— 20선</span>'
            '<span style="color:#0CA678;">— 60선</span>'
            '<span style="color:#7C3AED;">— 200선</span>'
            '<span style="color:#0CA678;">▲ 20돌파</span>'
            '<span style="color:#E03131;">▼ 20이탈</span>'
            '<span style="color:#D97706;">● GC</span>'
        )

    payload = {
        "currency": currency,
        "isIntraday": is_intraday,
        "defaultBars": default_bars,
        "candles": candles,
        "vols": vols,
        "ma5": ma5_d if show_ma else [],
        "ma20": ma20_d if show_ma else [],
        "ma60": ma60_d if show_ma else [],
        "ma200": ma200_d if show_ma else [],
        "bbu": bbu_d if show_bb else [],
        "bbl": bbl_d if show_bb else [],
        "rsi": rsi_d if show_rsi else [],
        "macd": macd_d if show_macd else [],
        "macds": macds_d if show_macd else [],
        "macdh": macdh_d if show_macd else [],
        "markers": markers,
        "priceLines": price_lines,
        "showVol": show_vol,
        "showRsi": show_rsi,
        "showMacd": show_macd,
        "useLog": use_log,
        "mainH": height_px,
    }
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    total_iframe_h = height_px + 86 + (116 if show_rsi else 0) + (116 if show_macd else 0)

    chart_html = f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background: transparent;
    color: #191F28;
    font-family: -apple-system, BlinkMacSystemFont, 'Apple SD Gothic Neo', 'Pretendard', sans-serif;
    overflow: hidden;
  }}
  .wrap {{
    background: #FFFFFF;
    border: 1px solid #E5E8EB;
    border-radius: 16px;
    padding: 11px 11px 9px 11px;
  }}
  .topbar {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
    margin-bottom: 6px;
  }}
  .hud {{
    font-size: 12px;
    color: #4E5968;
    line-height: 1.4;
  }}
  .hud b {{ color: #191F28; }}
  .zoom-bar {{
    display: flex;
    gap: 5px;
    flex-wrap: wrap;
  }}
  .zbtn {{
    background: #F2F4F6;
    border: 1px solid #E5E8EB;
    color: #4E5968;
    border-radius: 999px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 700;
    cursor: pointer;
  }}
  .zbtn.active, .zbtn:hover {{
    background: #3182F6;
    border-color: #3182F6;
    color: #FFFFFF;
  }}
  .legend-row {{
    display: flex;
    gap: 10px;
    flex-wrap: wrap;
    font-size: 11px;
    color: #6B7684;
    margin-bottom: 5px;
    font-weight: 600;
  }}
  .pane-lbl {{
    font-size: 11px;
    color: #4E5968;
    font-weight: 700;
    padding: 6px 2px 2px 2px;
  }}
  .fallback-msg {{
    padding: 40px 16px;
    text-align: center;
    color: #4E5968;
    font-size: 13px;
  }}
</style>
<script src="https://unpkg.com/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js"></script>
</head>
<body>
<div class="wrap" id="wrap">
  <div class="topbar">
    <div class="hud" id="hud">손가락으로 드래그·확대(핀치 줌)하거나 봉에 터치해 수치를 확인하세요.</div>
    <div class="zoom-bar">{zoom_btns_html}</div>
  </div>
  <div class="legend-row">{legend_html}</div>
  <div id="mainChart"></div>
  <div id="rsiWrap" style="display:none;"><div class="pane-lbl">RSI (Wilder 14)</div><div id="rsiChart"></div></div>
  <div id="macdWrap" style="display:none;"><div class="pane-lbl">MACD</div><div id="macdChart"></div></div>
</div>
<script>
const P = {data_json};
if (typeof LightweightCharts === 'undefined') {{
  document.getElementById('wrap').innerHTML = '<div class="fallback-msg">외부 터치 차트 스크립트를 불러오지 못했습니다.<br/>왼쪽 사이드바 <b>차트 세부 옵션</b>에서 <b>Plotly 정밀 차트</b>로 전환해 주세요.</div>';
}} else {{
  const baseOpts = (h, showTime) => ({{
    width: Math.max(260, document.getElementById('wrap').clientWidth - 24),
    height: h,
    layout: {{ background: {{ type: 'solid', color: '#FFFFFF' }}, textColor: '#4E5968', fontSize: 11 }},
    grid: {{ vertLines: {{ color: '#F0F2F5' }}, horzLines: {{ color: '#F0F2F5' }} }},
    crosshair: {{ mode: LightweightCharts.CrosshairMode.Normal }},
    rightPriceScale: {{ borderColor: '#E5E8EB', minimumWidth: 66 }},
    timeScale: {{ borderColor: '#E5E8EB', visible: showTime, timeVisible: P.isIntraday, secondsVisible: false, rightOffset: 6 }},
    handleScroll: {{ mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false }},
    handleScale: {{ axisPressedMouseMove: true, mouseWheel: true, pinch: true }},
  }});

  const hasSub = P.showRsi || P.showMacd;
  const mainChart = LightweightCharts.createChart(document.getElementById('mainChart'), baseOpts(P.mainH, !hasSub));
  if (P.useLog) {{
    mainChart.priceScale('right').applyOptions({{ mode: LightweightCharts.PriceScaleMode.Logarithmic }});
  }}

  const candle = mainChart.addCandlestickSeries({{
    upColor: '#F04452',
    downColor: '#3182F6',
    borderVisible: false,
    wickUpColor: '#F04452',
    wickDownColor: '#3182F6',
  }});
  candle.setData(P.candles);
  if (P.markers.length) candle.setMarkers(P.markers);

  if (P.showVol) {{
    const vol = mainChart.addHistogramSeries({{ priceFormat: {{ type: 'volume' }}, priceScaleId: '' }});
    vol.priceScale().applyOptions({{ scaleMargins: {{ top: 0.80, bottom: 0 }} }});
    vol.setData(P.vols);
  }}

  const addLine = (seriesData, color, width, style) => {{
    if (!seriesData || !seriesData.length) return;
    const s = mainChart.addLineSeries({{
      color: color,
      lineWidth: width,
      lineStyle: style || LightweightCharts.LineStyle.Solid,
      priceLineVisible: false,
      lastValueVisible: false,
      crosshairMarkerVisible: false,
    }});
    s.setData(seriesData);
  }};

  addLine(P.ma5, '#D97706', 1.2);
  addLine(P.ma20, '#F04452', 2);
  addLine(P.ma60, '#0CA678', 1.5);
  addLine(P.ma200, '#7C3AED', 1.5);
  addLine(P.bbu, 'rgba(107,118,132,0.52)', 1, LightweightCharts.LineStyle.Dotted);
  addLine(P.bbl, 'rgba(107,118,132,0.52)', 1, LightweightCharts.LineStyle.Dotted);

  P.priceLines.forEach(pl => {{
    candle.createPriceLine({{
      price: Number(pl.price),
      color: pl.color,
      lineWidth: 1,
      lineStyle: LightweightCharts.LineStyle.Dashed,
      axisLabelVisible: true,
      title: pl.title,
    }});
  }});

  const allCharts = [mainChart];

  if (P.showRsi && P.rsi.length) {{
    document.getElementById('rsiWrap').style.display = 'block';
    const rsiChart = LightweightCharts.createChart(document.getElementById('rsiChart'), baseOpts(96, !P.showMacd));
    const rs = rsiChart.addLineSeries({{ color: '#7C3AED', lineWidth: 1.7, priceLineVisible: false }});
    rs.setData(P.rsi);
    [30, 50, 70].forEach(lvl => {{
      rs.createPriceLine({{
        price: lvl,
        color: lvl === 50 ? '#CBD5E1' : 'rgba(240,68,82,0.45)',
        lineWidth: 1,
        lineStyle: LightweightCharts.LineStyle.Dashed,
        axisLabelVisible: true,
        title: '',
      }});
    }});
    allCharts.push(rsiChart);
  }}

  if (P.showMacd && P.macd.length) {{
    document.getElementById('macdWrap').style.display = 'block';
    const macdChart = LightweightCharts.createChart(document.getElementById('macdChart'), baseOpts(96, true));
    const mh = macdChart.addHistogramSeries({{ priceLineVisible: false, lastValueVisible: false }});
    mh.setData(P.macdh);
    const ml = macdChart.addLineSeries({{ color: '#0284C7', lineWidth: 1.5, priceLineVisible: false }});
    ml.setData(P.macd);
    const ms = macdChart.addLineSeries({{ color: '#EA580C', lineWidth: 1.3, priceLineVisible: false }});
    ms.setData(P.macds);
    allCharts.push(macdChart);
  }}

  let isSyncing = false;
  allCharts.forEach((src, i) => {{
    src.timeScale().subscribeVisibleLogicalRangeChange(r => {{
      if (isSyncing || !r) return;
      isSyncing = true;
      allCharts.forEach((dst, j) => {{
        if (i !== j) dst.timeScale().setVisibleLogicalRange(r);
      }});
      isSyncing = false;
    }});
  }});

  const fmtTime = (t) => {{
    if (typeof t === 'number') {{
      const iso = new Date(t * 1000).toISOString();
      return `${{iso.slice(5, 10)}} ${{iso.slice(11, 16)}}`;
    }}
    return String(t);
  }};
  const fmtNum = (n) => {{
    if (n === undefined || n === null || isNaN(n)) return '-';
    if (P.currency === 'KRW' || P.currency === 'JPY') {{
      return Math.abs(n) >= 100 ? Math.round(n).toLocaleString() : n.toFixed(2);
    }}
    return Math.abs(n) >= 1000 ? n.toLocaleString(undefined, {{maximumFractionDigits: 1}}) : (Math.abs(n) >= 1 ? n.toFixed(2) : n.toFixed(4));
  }};
  const hud = document.getElementById('hud');
  const setHud = (t, c) => {{
    if (!c) return;
    const clr = c.close >= c.open ? '#E03131' : '#1B64DA';
    hud.innerHTML = `<b>${{fmtTime(t)}}</b> &nbsp; 시 ${{fmtNum(c.open)}} · 고 <span style="color:#E03131">${{fmtNum(c.high)}}</span> · 저 <span style="color:#1B64DA">${{fmtNum(c.low)}}</span> · 종 <b style="color:${{clr}}">${{fmtNum(c.close)}}</b>`;
  }};
  if (P.candles.length) {{
    const lastC = P.candles[P.candles.length - 1];
    setHud(lastC.time, lastC);
  }}
  mainChart.subscribeCrosshairMove(param => {{
    if (!param || param.time === undefined) {{
      if (P.candles.length) {{
        const lastC = P.candles[P.candles.length - 1];
        setHud(lastC.time, lastC);
      }}
      return;
    }}
    const d = param.seriesData.get(candle);
    if (d) setHud(param.time, d);
  }});

  const setBars = (n) => {{
    const total = P.candles.length;
    if (n >= total) {{
      mainChart.timeScale().fitContent();
    }} else {{
      mainChart.timeScale().setVisibleLogicalRange({{ from: total - n, to: total + 4 }});
    }}
  }};
  setBars(P.defaultBars);
  document.querySelectorAll('.zbtn').forEach(btn => {{
    btn.addEventListener('click', () => {{
      document.querySelectorAll('.zbtn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      setBars(Number(btn.dataset.bars));
    }});
  }});

  const ro = new ResizeObserver(() => {{
    const w = Math.max(260, document.getElementById('wrap').clientWidth - 24);
    allCharts.forEach(ch => ch.applyOptions({{ width: w }}));
  }});
  ro.observe(document.getElementById('wrap'));
}}
</script>
</body>
</html>
"""
    components.html(chart_html, height=total_iframe_h, scrolling=False)


def render_plotly_chart(
    df: pd.DataFrame,
    tf_code: str,
    market: str,
    show_ma: bool,
    show_bb: bool,
    show_vol: bool,
    show_rsi: bool,
    show_macd: bool,
    use_log: bool,
    price_lines: List[Dict],
) -> None:
    is_intraday = tf_code == "5m"
    sub = df.tail(288 if is_intraday else 180).copy()
    if sub.empty:
        return
    rows = 1 + int(show_vol) + int(show_rsi) + int(show_macd)
    heights = [0.54]
    if show_vol:
        heights.append(0.14)
    if show_rsi:
        heights.append(0.16)
    if show_macd:
        heights.append(0.16)
    total_h = sum(heights)
    heights = [h / total_h for h in heights]

    fig = make_subplots(rows=rows, cols=1, shared_xaxes=True, vertical_spacing=0.03, row_heights=heights)
    fig.add_trace(
        go.Candlestick(
            x=sub.index,
            open=sub["Open"],
            high=sub["High"],
            low=sub["Low"],
            close=sub["Close"],
            increasing_line_color="#F04452",
            increasing_fillcolor="#F04452",
            decreasing_line_color="#3182F6",
            decreasing_fillcolor="#3182F6",
            name="캔들",
        ),
        row=1,
        col=1,
    )
    if show_ma:
        for col, clr, w in (("MA5", "#D97706", 1.1), ("MA20", "#F04452", 1.8), ("MA60", "#0CA678", 1.3), ("MA200", "#7C3AED", 1.3)):
            if col in sub.columns:
                fig.add_trace(go.Scatter(x=sub.index, y=sub[col], name=col, line=dict(color=clr, width=w)), row=1, col=1)
    if show_bb and "BB_Up" in sub.columns:
        fig.add_trace(go.Scatter(x=sub.index, y=sub["BB_Up"], name="BB상단", legendgroup="bb", line=dict(color="rgba(107,118,132,0.5)", dash="dot", width=1)), row=1, col=1)
        fig.add_trace(go.Scatter(x=sub.index, y=sub["BB_Low"], name="BB하단", legendgroup="bb", line=dict(color="rgba(107,118,132,0.5)", dash="dot", width=1), fill="tonexty", fillcolor="rgba(107,118,132,0.06)"), row=1, col=1)

    for pl in price_lines:
        fig.add_hline(
            y=float(pl["price"]),
            line_dash="dash",
            line_color=pl["color"],
            line_width=1,
            annotation_text=pl["title"],
            annotation_position="top left",
            annotation_font=dict(color=pl["color"], size=11),
            row=1,
            col=1,
        )

    cur_row = 2
    if show_vol:
        v_colors = ["#F04452" if c >= o else "#3182F6" for o, c in zip(sub["Open"], sub["Close"])]
        fig.add_trace(go.Bar(x=sub.index, y=sub["Volume"], marker_color=v_colors, name="거래량", opacity=0.6), row=cur_row, col=1)
        cur_row += 1
    if show_rsi:
        fig.add_trace(go.Scatter(x=sub.index, y=sub["RSI"], name="RSI(14)", line=dict(color="#7C3AED", width=1.6)), row=cur_row, col=1)
        fig.add_hrect(y0=30, y1=70, fillcolor="rgba(124,58,237,0.06)", line_width=0, row=cur_row, col=1)
        fig.add_hline(y=50, line_dash="dot", line_color="#CBD5E1", row=cur_row, col=1)
        cur_row += 1
    if show_macd:
        hc = ["#F04452" if (is_finite(x) and x >= 0) else "#3182F6" for x in sub["MACD_Hist"]]
        fig.add_trace(go.Bar(x=sub.index, y=sub["MACD_Hist"], marker_color=hc, name="Hist", opacity=0.6), row=cur_row, col=1)
        fig.add_trace(go.Scatter(x=sub.index, y=sub["MACD"], name="MACD", line=dict(color="#0284C7", width=1.4)), row=cur_row, col=1)
        fig.add_trace(go.Scatter(x=sub.index, y=sub["MACD_Sig"], name="Signal", line=dict(color="#EA580C", width=1.2)), row=cur_row, col=1)

    if tf_code == "1d" and (market or "").upper() not in ("COIN", "CRYPTO"):
        fig.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])
    if is_intraday:
        fig.update_xaxes(tickformat="%H:%M")
    if use_log:
        fig.update_yaxes(type="log", row=1, col=1)

    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(color="#333D4B"),
        height=380 + 110 * (rows - 1),
        margin=dict(l=8, r=8, t=26, b=10),
        xaxis_rangeslider_visible=False,
        legend=dict(orientation="h", yanchor="bottom", y=1.01, x=0, font=dict(size=10)),
        hovermode="x unified",
    )
    fig.update_xaxes(showgrid=True, gridcolor="#EFF2F5", spikemode="across", spikesnap="cursor")
    fig.update_yaxes(showgrid=True, gridcolor="#EFF2F5")
    st.plotly_chart(fig, use_container_width=True)


# ==============================================================================
# 8. 뉴스 · 신기술 레이더 & SEC 공시
# ==============================================================================
@st.cache_data(ttl=600, show_spinner=False)
def fetch_google_news(query: str, lang: str = "ko", limit: int = 8) -> List[Dict]:
    if lang == "ko":
        url = f"https://news.google.com/rss/search?q={quote(query)}&hl=ko&gl=KR&ceid=KR:ko"
    else:
        url = f"https://news.google.com/rss/search?q={quote(query)}&hl=en-US&gl=US&ceid=US:en"
    items = []
    try:
        resp = requests.get(url, headers=HEADERS, timeout=9)
        if not resp.ok:
            return []
        root = ET.fromstring(resp.content)
        for el in root.findall(".//item")[:limit]:
            title = (el.findtext("title") or "").strip()
            link = (el.findtext("link") or "").strip()
            pub = (el.findtext("pubDate") or "").strip()
            src = el.find("source")
            source_name = src.text.strip() if src is not None and src.text else ""
            items.append({"title": title, "link": link, "published": pub[:16], "source": source_name})
    except Exception:
        return []
    return items


@st.cache_data(ttl=600, show_spinner=False)
def fetch_hn_tech(query: str, limit: int = 6) -> List[Dict]:
    try:
        resp = requests.get(
            "https://hn.algolia.com/api/v1/search_by_date",
            params={"query": query, "tags": "story", "hitsPerPage": limit},
            headers=HEADERS,
            timeout=9,
        )
        if not resp.ok:
            return []
        hits = resp.json().get("hits", [])
        out = []
        for h in hits:
            obj_id = h.get("objectID", "")
            out.append(
                {
                    "title": h.get("title") or "",
                    "points": h.get("points", 0) or 0,
                    "comments": h.get("num_comments", 0) or 0,
                    "date": str(h.get("created_at", ""))[:10],
                    "url": h.get("url") or f"https://news.ycombinator.com/item?id={obj_id}",
                }
            )
        return out
    except Exception:
        return []


@st.cache_data(ttl=86400, show_spinner=False)
def get_sec_cik_map() -> Dict[str, str]:
    cik_map = dict(STATIC_CIK_MAP)
    try:
        resp = requests.get("https://www.sec.gov/files/company_tickers.json", headers=SEC_HEADERS, timeout=10)
        if resp.ok:
            data = resp.json()
            for v in data.values():
                tkr = str(v.get("ticker", "")).upper()
                cik_int = v.get("cik_str")
                if tkr and cik_int is not None:
                    cik_map[tkr] = str(cik_int).zfill(10)
    except Exception:
        pass
    return cik_map


@st.cache_data(ttl=900, show_spinner=False)
def fetch_sec_filings(symbol: str, limit: int = 16) -> Tuple[List[Dict], str]:
    sym = symbol.upper().strip()
    cik_map = get_sec_cik_map()
    cik = cik_map.get(sym)
    if not cik:
        return [], ""
    try:
        url = f"https://data.sec.gov/submissions/CIK{cik}.json"
        resp = requests.get(url, headers=SEC_HEADERS, timeout=10)
        if not resp.ok:
            return [], cik
        recent = resp.json().get("filings", {}).get("recent", {})
        forms = recent.get("form", [])
        dates = recent.get("filingDate", [])
        accs = recent.get("accessionNumber", [])
        docs = recent.get("primaryDocument", [])
        target_forms = {"4", "144", "8-K", "10-Q", "10-K", "S-3"}
        cik_num = str(int(cik))
        results = []
        for fm, fdate, acc, doc in zip(forms, dates, accs, docs):
            if fm in target_forms:
                acc_clean = str(acc).replace("-", "")
                doc_url = f"https://www.sec.gov/Archives/edgar/data/{cik_num}/{acc_clean}/{doc}"
                results.append({"form": fm, "date": fdate, "doc": doc, "url": doc_url})
            if len(results) >= limit:
                break
        return results, cik
    except Exception:
        return [], cik


# ==============================================================================
# 9. 사이드바 (고정 관심 종목 · 자유 등록/삭제 포트폴리오 · 차트 옵션)
# ==============================================================================
cur_sel = normalize_item(st.session_state.get("selected_item")) or dict(DEFAULT_PORTFOLIO[0])
cur_sel_sym = cur_sel["symbol"]

with st.sidebar:
    st.markdown('<div style="font-size:0.96rem;font-weight:800;color:#191F28;margin-bottom:2px;">📌 고정 관심 종목</div>', unsafe_allow_html=True)
    st.caption("포트폴리오와 별도 고정")
    for fx in DEFAULT_FIXED_WATCHLIST:
        btn_lbl = f"{fx['market']}  {fx['label']} ({fx['symbol']})"
        if st.button(btn_lbl, key=f"fix_{fx['symbol']}", use_container_width=True):
            st.session_state["pending_select_item"] = dict(fx)
            st.session_state["pending_nav_tab"] = "📊 차트 정밀 진단"
            st.rerun()

    st.divider()
    st.markdown('<div style="font-size:0.96rem;font-weight:800;color:#191F28;margin-bottom:2px;">💼 내 포트폴리오</div>', unsafe_allow_html=True)
    st.caption("자유 추가·삭제 가능 (현재 앱 내 저장)")
    if st.button("🔄 최신 데이터 새로고침", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    with st.form("add_port_form", clear_on_submit=True):
        c_in, c_bt = st.columns([3.0, 1.4])
        with c_in:
            new_q = st.text_input("종목 추가", placeholder="삼성전자, 리플, NVDA", label_visibility="collapsed")
        with c_bt:
            add_clicked = st.form_submit_button("추가", use_container_width=True, type="primary")
        if add_clicked and new_q.strip():
            item = resolve_symbol(new_q.strip())
            added = add_to_portfolio(item)
            st.session_state["pending_select_item"] = item
            st.session_state["pending_toast"] = f"'{item['label']}' 추가 완료" if added else f"'{item['label']}'은(는) 이미 등록되어 있습니다."
            st.rerun()

    pf_list = normalize_portfolio(st.session_state.get("portfolio", []))
    if not pf_list:
        st.caption("등록된 종목이 없습니다. 위에서 추가해 보세요.")
    for idx, pitem in enumerate(pf_list):
        psym = pitem["symbol"]
        pc1, pc2 = st.columns([4.0, 1.2])
        with pc1:
            is_cur = cur_sel_sym == psym
            short_lbl = pitem["label"]
            if len(short_lbl) > 16:
                short_lbl = short_lbl[:15] + "…"
            dot_prefix = "● " if is_cur else ""
            if st.button(
                f"{dot_prefix}{short_lbl}",
                key=f"pf_sel_{psym}_{idx}",
                use_container_width=True,
                type="primary" if is_cur else "secondary",
            ):
                st.session_state["pending_select_item"] = dict(pitem)
                st.session_state["pending_nav_tab"] = "📊 차트 정밀 진단"
                st.rerun()
        with pc2:
            if st.button("✕", key=f"pf_del_{psym}_{idx}", use_container_width=True, help=f"{pitem['label']} 삭제"):
                remove_from_portfolio(psym)
                st.session_state["pending_toast"] = f"'{pitem['label']}' 삭제 완료"
                st.rerun()

    st.divider()
    with st.expander("⚙️ 차트 세부 옵션", expanded=False):
        chart_engine = st.radio(
            "차트 엔진",
            ["터치 차트 (모바일 최적화)", "Plotly 정밀 차트"],
            index=0,
        )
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
# 10. 상단 헤더 · 통합 검색 · 탭 · 모드 스위치 · 글로벌 8대 지표
# ==============================================================================
st.markdown(
    '<div class="app-brand">'
    '<div><h1 class="app-title">국장/미장/코인</h1>'
    '<div class="app-sub">심플 카드 UI · 터치 차트(1일 분봉 포함) · 멀티 지표 정밀 진단</div></div>'
    '<div class="brand-pill">PRO 차트 진단</div>'
    '</div>',
    unsafe_allow_html=True,
)

with st.form("main_search_form", clear_on_submit=False):
    sc1, sc2 = st.columns([4.6, 1.25])
    with sc1:
        search_txt = st.text_input(
            "종목·코인 통합 검색",
            placeholder="예: 하모닉드라이브, 코닝, 엔비디아, 삼성전자, 비트코인, 리플, 6324.T, SOXL",
            label_visibility="collapsed",
        )
    with sc2:
        do_search = st.form_submit_button("🔍 검색 · 진단", type="primary", use_container_width=True)
    if do_search and search_txt.strip():
        resolved = resolve_symbol(search_txt.strip())
        st.session_state["pending_select_item"] = resolved
        st.session_state["pending_nav_tab"] = "📊 차트 정밀 진단"
        st.rerun()

nav_col, mode_col = st.columns([3.0, 2.0])
with nav_col:
    active_tab = st.radio(
        "메뉴",
        ["📊 차트 정밀 진단", "🚦 포트폴리오 신호판", "📰 뉴스 · 신기술 레이더", "🏛️ SEC 공시"],
        key="active_tab",
        horizontal=True,
        label_visibility="collapsed",
    )
with mode_col:
    trade_mode = st.radio(
        "분석 모드",
        ["⚡ 스윙 모드 (추세·돌파)", "🐢 장투 모드 (눌림목·분할 매집)"],
        key="trade_mode",
        horizontal=True,
        label_visibility="collapsed",
    )

overview = fetch_market_overview()
w_info = overview["weather"]
m_map = overview["metrics"]

st.markdown(
    f'<div class="weather-banner">'
    f'<div class="weather-dot" style="background:{w_info["color"]};box-shadow:0 0 0 4px {w_info["color"]}22;"></div>'
    f'<div><div class="weather-title">{html.escape(w_info["title"])}</div>'
    f'<div class="weather-desc">{html.escape(w_info["desc"])}</div></div>'
    f'</div>',
    unsafe_allow_html=True,
)

usdkrw_val = m_map["usdkrw"]["value"] if is_finite(m_map["usdkrw"]["value"]) else 1350.0


def build_ticker_card(key: str) -> str:
    d = m_map[key]
    val = d["value"]
    pct = d["pct"]
    lbl = html.escape(d["label"])
    date_tag = f'<span class="t-note">{html.escape(d["date"])}</span>' if d["date"] else ""
    if not is_finite(val):
        p_txt = "-"
    elif key == "btc":
        p_txt = f"${val:,.0f}"
    elif key in ("usdkrw", "jpykrw"):
        p_txt = f"{val:,.1f}원"
    elif key == "vix":
        p_txt = f"{val:,.2f}"
    else:
        p_txt = f"{val:,.1f}"

    note = ""
    if key in ("sp500", "nasdaq", "kospi", "kosdaq") and d["above20"] is not None:
        note = "20선+" if d["above20"] else "20선-"
    elif key == "btc" and is_finite(val):
        krw_btc = val * usdkrw_val
        note = f"≈ {krw_btc / 1e8:.2f}억"
    suffix = f" ({note})" if (note and key != "btc") else ""
    extra_note = f'<span class="t-note">{html.escape(note)}</span>' if (note and key == "btc") else ""
    return (
        f'<div class="t-card">'
        f'<div class="t-label"><span>{lbl}</span>{date_tag}</div>'
        f'<div class="t-price">{html.escape(p_txt)}</div>'
        f'<div class="t-meta">{change_badge_html(pct, suffix)}{extra_note}</div>'
        f'</div>'
    )


grid_order = ["sp500", "nasdaq", "kospi", "kosdaq", "btc", "usdkrw", "jpykrw", "vix"]
cards_html = "".join(build_ticker_card(k) for k in grid_order)
st.markdown(f'<div class="ticker-grid">{cards_html}</div>', unsafe_allow_html=True)

sel = normalize_item(st.session_state.get("selected_item")) or dict(DEFAULT_PORTFOLIO[0])
sel_sym = sel["symbol"]
sel_lbl = sel["label"]
sel_mkt = sel["market"]


# ==============================================================================
# TAB 1: 차트 정밀 진단
# ==============================================================================
if active_tab == "📊 차트 정밀 진단":
    with st.spinner(f"{sel_lbl} 정밀 차트 분석 중..."):
        res = analyze_symbol(
            symbol=sel_sym,
            label=sel_lbl,
            market=sel_mkt,
            mode=trade_mode,
            weather_delta=w_info["score_delta"],
            weather_level=w_info["level"],
            bb_period=int(bb_period),
            bb_std=float(bb_std),
            rsi_period=int(rsi_period),
            macd_fast=int(macd_fast),
            macd_slow=int(macd_slow),
            macd_signal=int(macd_signal),
        )

    if res is None:
        st.error(f"**{sel_lbl} ({sel_sym})** 데이터를 불러오지 못했습니다. 티커 철자나 시장 구분을 확인하고 다시 검색해 주세요.")
        st.stop()

    in_pf = any(x["symbol"] == sel_sym for x in normalize_portfolio(st.session_state.get("portfolio", [])))

    hc1, hc2 = st.columns([4.1, 1.45])
    with hc1:
        st.markdown(
            f'<div class="hero-card">'
            f'<div class="hero-top">'
            f'<div><span class="hero-name">{html.escape(res["label"])}</span>'
            f'<span class="mkt-pill">{html.escape(market_badge_text(res["market"]))}</span></div>'
            f'<div class="hero-date">{html.escape(res["date"])} 기준</div>'
            f'</div>'
            f'<div class="hero-price-row">'
            f'<span class="hero-price">{html.escape(fmt_price(res["price"], res["currency"]))}</span>'
            f'{change_badge_html(res["chg_pct"])}'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
    with hc2:
        st.write("")
        if in_pf:
            if st.button("🗑️ 포트폴리오에서 삭제", key="hero_pf_del", use_container_width=True):
                remove_from_portfolio(sel_sym)
                st.session_state["pending_toast"] = f"'{sel_lbl}' 포트폴리오에서 삭제됨"
                st.rerun()
        else:
            if st.button("⭐ 포트폴리오 추가", key="hero_pf_add", use_container_width=True, type="primary"):
                add_to_portfolio(sel)
                st.session_state["pending_toast"] = f"'{sel_lbl}' 포트폴리오에 추가됨"
                st.rerun()

    if sel_sym.upper() in LEVERAGE_MAP:
        base_sym, base_lbl = LEVERAGE_MAP[sel_sym.upper()]
        lc1, lc2 = st.columns([4.2, 1.3])
        with lc1:
            st.markdown(
                f'<div class="lev-warn">💡 <b>레버리지 ETF 체크:</b> 변동성 끌림(음의 복리)으로 속임수 돌파가 잦습니다. '
                f'반드시 기초자산 <b>{html.escape(base_lbl)}</b> 추세를 같이 확인하세요.</div>',
                unsafe_allow_html=True,
            )
        with lc2:
            if st.button(f"기초자산 {base_sym} 보기", use_container_width=True):
                b_mkt = "INDEX" if base_sym.startswith("^") else ("COIN" if base_sym.startswith("KRW-") else "US")
                st.session_state["pending_select_item"] = {"symbol": base_sym, "label": base_lbl, "market": b_mkt}
                st.rerun()

    vc = res["v_color"]
    st.markdown(
        f'<div class="verdict-box" style="border-left:5px solid {vc};">'
        f'<div class="verdict-head">'
        f'<div class="verdict-label" style="color:{vc};">{res["v_icon"]} {html.escape(res["verdict"])}</div>'
        f'<div class="verdict-score" style="color:{vc};background:{vc}18;">정밀 차트 점수 {res["total_score"]} / 100</div>'
        f'</div>'
        f'<div class="verdict-summary">{html.escape(res["v_summary"])}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    p_html = "".join(
        f'<div class="pillar-card">'
        f'<div class="pillar-name"><span>{html.escape(nm)}</span><span class="pillar-val">{val}/{mx}</span></div>'
        f'<div class="bar-bg"><div class="bar-fill" style="width:{min(100, int(val / mx * 100))}%;background:{clr};"></div></div>'
        f'</div>'
        for nm, val, mx, clr in res["pillars"]
    )
    st.markdown(f'<div class="pillar-grid">{p_html}</div>', unsafe_allow_html=True)

    cur = res["currency"]
    e2_pct = (res["entry2"] - res["price"]) / res["price"] * 100.0
    t1_pct = (res["target1"] - res["price"]) / res["price"] * 100.0
    sl_pct = (res["stop_loss"] - res["price"]) / res["price"] * 100.0
    rr_color = "#0CA678" if res["rr_ratio"] >= 2.0 else ("#D97706" if res["rr_ratio"] >= 1.2 else "#E03131")
    st.markdown(
        '<div class="plan-grid">'
        f'<div class="plan-card"><div class="plan-lbl">1차 진입 참고가</div><div class="plan-val">{html.escape(fmt_price(res["entry1"], cur))}</div><div class="plan-sub">현재가 기준 (30~40%)</div></div>'
        f'<div class="plan-card"><div class="plan-lbl">2차 눌림목 대기</div><div class="plan-val" style="color:#0CA678;">{html.escape(fmt_price(res["entry2"], cur))}</div><div class="plan-sub">현재 대비 {e2_pct:+.1f}%</div></div>'
        f'<div class="plan-card"><div class="plan-lbl">1차 목표 저항선</div><div class="plan-val" style="color:#0284C7;">{html.escape(fmt_price(res["target1"], cur))}</div><div class="plan-sub">현재 대비 {t1_pct:+.1f}%</div></div>'
        f'<div class="plan-card"><div class="plan-lbl">추세 이탈 경고선</div><div class="plan-val" style="color:#E03131;">{html.escape(fmt_price(res["stop_loss"], cur))}</div><div class="plan-sub">현재 대비 {sl_pct:+.1f}%</div></div>'
        f'<div class="plan-card"><div class="plan-lbl">예상 손익비 (R:R)</div><div class="plan-val" style="color:{rr_color};">1 : {res["rr_ratio"]:.2f}</div><div class="plan-sub">ATR {res["atr_pct"]:.1f}% 보정</div></div>'
        '</div>',
        unsafe_allow_html=True,
    )

    saved_h = st.session_state["holdings"].get(sel_sym)
    if saved_h and is_finite(saved_h):
        avg_p = float(saved_h)
        pnl = (res["price"] - avg_p) / avg_p * 100.0 if avg_p > 0 else 0.0
        exp_title = f"🩹 보유 평단가 대응 진단 (현재 손익 {pnl:+.1f}%)"
    else:
        avg_p = None
        exp_title = "🩹 보유 평단가 대응 진단 (선택 입력 · 미보유 시 안 써도 됨)"

    with st.expander(exp_title, expanded=bool(avg_p)):
        hc_in, hc_sv, hc_rm = st.columns([3.0, 1.4, 1.1])
        with hc_in:
            new_avg = st.number_input(
                "평단가 입력",
                min_value=0.0,
                value=float(avg_p) if avg_p else 0.0,
                step=1.0 if cur in ("KRW", "JPY") else 0.1,
                format="%.2f",
                label_visibility="collapsed",
            )
        with hc_sv:
            if st.button("💾 저장·진단", use_container_width=True):
                if new_avg > 0:
                    st.session_state["holdings"][sel_sym] = new_avg
                    save_json_file(HOLDINGS_PATH, st.session_state["holdings"])
                    st.rerun()
        with hc_rm:
            if st.button("초기화", use_container_width=True):
                st.session_state["holdings"].pop(sel_sym, None)
                save_json_file(HOLDINGS_PATH, st.session_state["holdings"])
                st.rerun()
        if avg_p and avg_p > 0:
            pnl = (res["price"] - avg_p) / avg_p * 100.0
            to_be = (avg_p - res["price"]) / res["price"] * 100.0
            if pnl < -15 and not res["above_ma20"]:
                msg = f"현재 **{pnl:+.1f}%** (본전까지 **+{to_be:.1f}%** 필요). 20일선 아래 하락 구간이므로 섣부른 물타기를 자제하고 **20일선 회복({fmt_price(res['ma20'], cur)})**과 거래량 유입을 먼저 확인하세요."
            elif pnl < 0:
                msg = f"현재 **{pnl:+.1f}%** (본전까지 **+{to_be:.1f}%** 필요). 반등 시 1차 저항선 **{fmt_price(res['target1'], cur)}** 부근 매물 소화 여부를 체크하세요."
            else:
                msg = f"현재 **{pnl:+.1f}% 수익권**입니다. 추세 이탈 경고선 **{fmt_price(res['stop_loss'], cur)}** 이탈 여부를 기준으로 분할 익절·트레일링 대응이 유리합니다."
            st.info(msg)

    hdr_c, tf_c = st.columns([2.4, 2.6])
    with hdr_c:
        st.markdown(f'<div class="section-hdr" style="margin-top:6px;">📈 {html.escape(res["label"])} 차트</div>', unsafe_allow_html=True)
    with tf_c:
        tf_label = st.radio(
            "차트 봉 선택",
            ["1일(5분)", "일봉", "주봉", "월봉"],
            key="chart_tf",
            horizontal=True,
            label_visibility="collapsed",
        )
    tf_code = {"1일(5분)": "5m", "일봉": "1d", "주봉": "1wk", "월봉": "1mo"}[tf_label]
    is_intraday = tf_code == "5m"

    if tf_code == "1d":
        chart_df = res["df"]
    else:
        raw_tf, _ = fetch_ohlcv(sel_sym, sel_mkt, tf_code=tf_code)
        if raw_tf.empty or (not is_intraday and len(raw_tf) < 12):
            if not is_intraday:
                raw_tf = resample_ohlcv(res["df"][["Open", "High", "Low", "Close", "Volume"]], "W" if tf_code == "1wk" else "M")
        if raw_tf.empty:
            st.warning(f"{tf_label} 데이터를 불러오지 못했습니다. (일봉으로 전환해 확인해 주세요.)")
            chart_df = pd.DataFrame()
        else:
            chart_df = calc_indicators(
                raw_tf,
                bb_period=int(bb_period),
                bb_std=float(bb_std),
                rsi_period=int(rsi_period),
                macd_fast=int(macd_fast),
                macd_slow=int(macd_slow),
                macd_signal=int(macd_signal),
            )

    plines = []
    if not chart_df.empty:
        ref_close = float(chart_df["Close"].iloc[-1])
        for _p_val, _p_clr, _p_lbl in (
            (res["target1"], "#0284C7", "1차목표"),
            (res["entry2"], "#0CA678", "2차눌림"),
            (res["stop_loss"], "#E03131", "경고선"),
        ):
            if is_finite(_p_val):
                if (not is_intraday) or (ref_close > 0 and abs(float(_p_val) - ref_close) / ref_close <= 0.15):
                    plines.append({"price": float(_p_val), "color": _p_clr, "title": _p_lbl})
        if avg_p and avg_p > 0:
            if (not is_intraday) or (ref_close > 0 and abs(float(avg_p) - ref_close) / ref_close <= 0.15):
                plines.append({"price": float(avg_p), "color": "#D97706", "title": "내평단"})

        if is_intraday:
            last_stamp = chart_df.index[-1].strftime("%Y-%m-%d %H:%M")
            st.caption(f"1일(5분봉) 기준 · 마지막 봉: {last_stamp} (거래소 현지 시각) · 현재 가격대에서 ±15% 이내 참고선만 표시됩니다.")

        if chart_engine.startswith("터치"):
            render_tradingview_chart(
                chart_df,
                currency=cur,
                is_intraday=is_intraday,
                show_ma=show_ma,
                show_bb=show_bb,
                show_vol=show_vol,
                show_rsi=show_rsi,
                show_macd=show_macd,
                use_log=False if is_intraday else use_log,
                price_lines=plines,
                height_px=380,
            )
        else:
            render_plotly_chart(
                chart_df,
                tf_code=tf_code,
                market=sel_mkt,
                show_ma=show_ma,
                show_bb=show_bb,
                show_vol=show_vol,
                show_rsi=show_rsi,
                show_macd=show_macd,
                use_log=False if is_intraday else use_log,
                price_lines=plines,
            )

    rsi_val_txt = f"{res['rsi']:.1f}" if is_finite(res["rsi"]) else "-"
    vol_val_txt = f"{res['vol_ratio']:.2f}배" if is_finite(res["vol_ratio"]) else "-"
    adx_val_txt = f"{res['adx']:.1f}" if is_finite(res["adx"]) else "-"
    if res["bb_squeeze"]:
        bb_desc_txt = "볼린저 스퀴즈 응축"
    elif is_finite(res["bb_pctb"]):
        bb_desc_txt = f"BB %B {res['bb_pctb']:.1f}%"
    else:
        bb_desc_txt = "-"
    ma20_side_txt = "위" if res["above_ma20"] else "아래"
    fib_382_txt = fmt_plain_num(res["fib_382"], cur)
    fib_500_txt = fmt_plain_num(res["fib_500"], cur)
    fib_618_txt = fmt_plain_num(res["fib_618"], cur)

    st.markdown(
        '<div class="tech-grid">'
        f'<div class="tech-card"><div class="tech-lbl">주봉 · 일봉 2중 검증</div><div class="tech-val">{html.escape(res["w_trend"])}</div><div class="tech-desc">20일선 {ma20_side_txt} {res["streak"]}일 · 기울기 {res["ma20_slope"]:+.2f}%</div></div>'
        f'<div class="tech-card"><div class="tech-lbl">RSI(14) · 다이버전스</div><div class="tech-val">{html.escape(rsi_val_txt)}</div><div class="tech-desc">{html.escape(res["div_msg"])}</div></div>'
        f'<div class="tech-card"><div class="tech-lbl">거래량 · 캔들 꼬리</div><div class="tech-val">{html.escape(vol_val_txt)}</div><div class="tech-desc">{html.escape(res["tail_signal"])}</div></div>'
        f'<div class="tech-card"><div class="tech-lbl">ADX 추세 강도 · BB 폭</div><div class="tech-val">{html.escape(adx_val_txt)}</div><div class="tech-desc">{html.escape(bb_desc_txt)}</div></div>'
        f'<div class="tech-card"><div class="tech-lbl">일목균형표 구름대</div><div class="tech-val" style="font-size:0.94rem;">{html.escape(res["ichi_state"])}</div><div class="tech-desc">52주 고점 대비 {res["dd_52w"]:.1f}%</div></div>'
        f'<div class="tech-card"><div class="tech-lbl">피보나치 되돌림 (120봉)</div><div class="tech-val" style="font-size:0.9rem;">{html.escape(fib_382_txt)} / {html.escape(fib_500_txt)}</div><div class="tech-desc">38.2% · 50% · 61.8%({html.escape(fib_618_txt)})</div></div>'
        '</div>',
        unsafe_allow_html=True,
    )

    rows_html = "".join(
        f'<div class="diag-row"><span class="diag-key">{html.escape(k)}</span>{body}</div>'
        for k, body in res["lines"]
    )
    st.markdown(f'<div class="diag-card"><div class="diag-title">🗣️ 차트를 말로 풀어드리면 (6줄 정밀 풀이)</div>{rows_html}</div>', unsafe_allow_html=True)

    with st.expander("💬 Gemini 채팅창에 보내기 (차트 + 최신 뉴스·재료 통합 검증)", expanded=False):
        st.caption("오른쪽 위 복사 버튼을 눌러 Gemini 채팅창에 그대로 붙여넣으세요.")
        st.code(res["gemini_prompt"], language="text")

    if not chart_df.empty:
        with st.expander("📋 최근 차트 데이터 보기 / CSV 다운로드", expanded=False):
            show_cols = [c for c in ["Open", "High", "Low", "Close", "Volume", "MA20", "RSI", "MACD", "ATR_Pct", "ADX"] if c in chart_df.columns]
            recent_df = chart_df[show_cols].tail(40).iloc[::-1]
            st.dataframe(recent_df, use_container_width=True)
            csv_bytes = chart_df[show_cols].to_csv(index=True).encode("utf-8-sig")
            st.download_button(
                label="📥 전체 분석 데이터 CSV 내려받기",
                data=csv_bytes,
                file_name=f"{sel_sym}_{tf_code}_analysis.csv",
                mime="text/csv",
            )


# ==============================================================================
# TAB 2: 포트폴리오 신호판 (바로 추가·삭제 지원)
# ==============================================================================
elif active_tab == "🚦 포트폴리오 신호판":
    st.markdown('<div class="section-hdr">🚦 고정 관심 종목 + 내 포트폴리오 전체 스캔</div>', unsafe_allow_html=True)

    with st.form("sig_add_form", clear_on_submit=True):
        sa1, sa2 = st.columns([4.2, 1.3])
        with sa1:
            sig_add_q = st.text_input("포트폴리오 바로 추가", placeholder="여기에 종목·코인 입력 (예: 삼성전자, NVDA, 리플)", label_visibility="collapsed")
        with sa2:
            sig_add_btn = st.form_submit_button("⭐ 포트폴리오 추가", type="primary", use_container_width=True)
        if sig_add_btn and sig_add_q.strip():
            item = resolve_symbol(sig_add_q.strip())
            added = add_to_portfolio(item)
            st.session_state["pending_toast"] = f"'{item['label']}' 추가 완료" if added else f"'{item['label']}'은(는) 이미 등록되어 있습니다."
            st.rerun()

    pf_current = normalize_portfolio(st.session_state.get("portfolio", []))
    pf_symbols = {x["symbol"] for x in pf_current}
    combined = list(DEFAULT_FIXED_WATCHLIST)
    seen = {x["symbol"] for x in combined}
    for x in pf_current:
        if x["symbol"] not in seen:
            combined.append(x)
            seen.add(x["symbol"])

    results = []
    prog = st.progress(0.0, text="전체 종목 정밀 스캔 중...")
    for i, item in enumerate(combined):
        r = analyze_symbol(
            symbol=item["symbol"],
            label=item["label"],
            market=item["market"],
            mode=trade_mode,
            weather_delta=w_info["score_delta"],
            weather_level=w_info["level"],
        )
        if r:
            results.append(r)
        prog.progress((i + 1) / max(1, len(combined)), text=f"{item['label']} 분석 완료")
    prog.empty()

    if not results:
        st.warning("스캔된 종목 데이터가 없습니다.")
        st.stop()

    results.sort(key=lambda x: x["total_score"], reverse=True)
    avg_sc = sum(r["total_score"] for r in results) / len(results)
    cnt_g = sum(1 for r in results if r["v_icon"] == "🟢")
    cnt_y = sum(1 for r in results if r["v_icon"] == "🟡")
    cnt_r = sum(1 for r in results if r["v_icon"] in ("🔴", "🟠"))

    st.markdown(
        '<div class="ticker-grid">'
        f'<div class="t-card"><div class="t-label">평균 정밀 점수</div><div class="t-price">{avg_sc:.0f}점</div><div class="t-meta"><span class="t-note">총 {len(results)}종목</span></div></div>'
        f'<div class="t-card"><div class="t-label">🟢 양호 / 진입 검토</div><div class="t-price" style="color:#0CA678;">{cnt_g}개</div><div class="t-meta"><span class="t-note">추세 우호</span></div></div>'
        f'<div class="t-card"><div class="t-label">🟡 조건부 / 관망</div><div class="t-price" style="color:#D97706;">{cnt_y}개</div><div class="t-meta"><span class="t-note">분할·확인</span></div></div>'
        f'<div class="t-card"><div class="t-label">🔴/🟠 보류 · 주의</div><div class="t-price" style="color:#E03131;">{cnt_r}개</div><div class="t-meta"><span class="t-note">리스크 관리</span></div></div>'
        '</div>',
        unsafe_allow_html=True,
    )

    for idx, r in enumerate(results):
        rsym = r["symbol"]
        in_user_pf = rsym in pf_symbols
        r_rsi_txt = f"{r['rsi']:.1f}" if is_finite(r["rsi"]) else "-"
        r_side_txt = "위" if r["above_ma20"] else "아래"
        fixed_tag = '' if in_user_pf else '<span class="fixed-pill">고정</span>'
        cc1, cc2 = st.columns([4.1, 1.5])
        with cc1:
            st.markdown(
                f'<div class="item-card">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">'
                f'<div><span style="font-weight:800;font-size:1rem;color:#191F28;">{html.escape(r["label"])}</span> '
                f'<span class="mkt-pill">{html.escape(r["market"])}</span>{fixed_tag}</div>'
                f'<span style="color:{r["v_color"]};font-weight:800;font-size:0.9rem;">{r["v_icon"]} {r["total_score"]}점 · {html.escape(r["verdict"])}</span>'
                f'</div>'
                f'<div class="item-meta" style="margin-top:7px;">'
                f'현재가 <b style="color:#191F28;">{html.escape(fmt_price(r["price"], r["currency"]))}</b> ({r["chg_pct"]:+.2f}%) · '
                f'주봉 <b>{html.escape(r["w_trend"])}</b> · 20선 {r_side_txt} {r["streak"]}일 · '
                f'RSI {r_rsi_txt} · 손익비 1:{r["rr_ratio"]:.2f}'
                f'</div>'
                f'<div class="bar-bg"><div class="bar-fill" style="width:{r["total_score"]}%;background:{r["v_color"]};"></div></div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        with cc2:
            if st.button("진단 보기 →", key=f"sig_go_{rsym}_{idx}", use_container_width=True):
                st.session_state["pending_select_item"] = {"symbol": rsym, "label": r["label"], "market": r["market"]}
                st.session_state["pending_nav_tab"] = "📊 차트 정밀 진단"
                st.rerun()
            if in_user_pf:
                if st.button("🗑️ 삭제", key=f"sig_del_{rsym}_{idx}", use_container_width=True):
                    remove_from_portfolio(rsym)
                    st.session_state["pending_toast"] = f"'{r['label']}' 삭제 완료"
                    st.rerun()

    with st.expander("📋 PC 한눈에 비교 표", expanded=False):
        tbl = pd.DataFrame(
            [
                {
                    "종목": r["label"],
                    "티커": r["symbol"],
                    "현재가": fmt_price(r["price"], r["currency"]),
                    "등락률(%)": round(r["chg_pct"], 2),
                    "점수": r["total_score"],
                    "판정": r["verdict"],
                    "주봉 추세": r["w_trend"],
                    "20선": f"{'위' if r['above_ma20'] else '아래'} {r['streak']}일",
                    "RSI": round(r["rsi"], 1) if is_finite(r["rsi"]) else None,
                    "거래량배수": round(r["vol_ratio"], 2) if is_finite(r["vol_ratio"]) else None,
                    "손익비": f"1:{r['rr_ratio']:.2f}",
                }
                for r in results
            ]
        )
        st.dataframe(tbl, use_container_width=True)


# ==============================================================================
# TAB 3: 뉴스 · 신기술 레이더
# ==============================================================================
elif active_tab == "📰 뉴스 · 신기술 레이더":
    st.markdown(f'<div class="section-hdr">📰 뉴스 · 신기술 레이더 (현재 기준: {html.escape(sel_lbl)})</div>', unsafe_allow_html=True)
    st.caption("호재만 보면 확증 편향에 빠지기 쉽습니다. 아래 '리스크·악재' 버튼으로 반대 신호도 같이 점검하세요.")

    pcols = st.columns(len(NEWS_KEYWORDS_PRESETS))
    for i, (btn_t, kw_val) in enumerate(NEWS_KEYWORDS_PRESETS):
        with pcols[i]:
            if st.button(btn_t, key=f"nw_pre_{i}", use_container_width=True):
                st.session_state["news_query"] = kw_val
                st.rerun()

    default_q = st.session_state["news_query"] or (f"{sel_sym} stock" if sel_mkt in ("US", "JP") else sel_lbl.split("(")[0].strip())
    q_col, l_col = st.columns([4.0, 1.4])
    with q_col:
        news_q = st.text_input("검색어", value=default_q, placeholder="예: Corning GLW AI fiber / 삼성전자 HBM", label_visibility="collapsed")
    with l_col:
        news_lang = st.radio("언어", ["한국어", "영어(글로벌)"], index=0 if sel_mkt in ("KR", "COIN") else 1, horizontal=True, label_visibility="collapsed")

    lang_code = "ko" if news_lang == "한국어" else "en"
    nc1, nc2 = st.columns([1.15, 1.0])
    with nc1:
        st.markdown('<div class="section-hdr">🗞️ Google 뉴스 최신 헤드라인</div>', unsafe_allow_html=True)
        news_items = fetch_google_news(news_q, lang=lang_code, limit=10)
        if not news_items:
            st.info("검색된 뉴스가 없습니다. 다른 키워드나 언어 옵션을 눌러보세요.")
        for it in news_items:
            st.markdown(
                f'<div class="item-card">'
                f'<a href="{html.escape(it["link"])}" target="_blank" rel="noopener noreferrer">{html.escape(it["title"])}</a>'
                f'<div class="item-meta">{html.escape(it["source"])} · {html.escape(it["published"])}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    with nc2:
        st.markdown('<div class="section-hdr">🚀 Hacker News 개발자·신기술 화제글</div>', unsafe_allow_html=True)
        hn_q = news_q if re.search(r"[A-Za-z]", news_q) else "AI semiconductor robotics"
        hn_items = fetch_hn_tech(hn_q, limit=8)
        if not hn_items:
            hn_items = fetch_hn_tech("AI chip", limit=6)
        for h in hn_items:
            st.markdown(
                f'<div class="item-card">'
                f'<a href="{html.escape(h["url"])}" target="_blank" rel="noopener noreferrer">{html.escape(h["title"])}</a>'
                f'<div class="item-meta">▲ {h["points"]} points · 💬 {h["comments"]} comments · {html.escape(h["date"])}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )


# ==============================================================================
# TAB 4: SEC 공시
# ==============================================================================
elif active_tab == "🏛️ SEC 공시":
    st.markdown(f'<div class="section-hdr">🏛️ 미국 SEC EDGAR 공시 ({html.escape(sel_lbl)})</div>', unsafe_allow_html=True)
    st.caption("Form 144는 '매도 예정 신고', Form 4는 '실제 매수·매도 체결 확정' 공시입니다.")

    sc_in1, sc_in2 = st.columns([3.0, 1.5])
    with sc_in1:
        sec_sym_default = sel_sym if sel_mkt == "US" else "GLW"
        sec_sym = st.text_input("조회할 미국 주식 티커", value=sec_sym_default, placeholder="예: GLW, NVDA, TSLA, PLTR").strip().upper()
    with sc_in2:
        st.write("")
        st.caption("예: GLW(코닝) · NVDA · AAPL · PLTR")

    if sel_mkt != "US" and sec_sym == sel_sym:
        st.info("SEC 공시는 미국 상장 개별 주식 대상입니다. 위 입력칸에 미국 티커(예: GLW, NVDA)를 넣어 조회할 수 있습니다.")
    else:
        with st.spinner(f"{sec_sym} SEC 공시 조회 중..."):
            filings, cik = fetch_sec_filings(sec_sym, limit=18)
        if not cik:
            st.warning(f"`{sec_sym}`의 SEC CIK 번호를 찾지 못했습니다. (ETF·외국주·코인은 SEC 개별 공시 대상이 아닐 수 있습니다.)")
        elif not filings:
            st.info(f"`{sec_sym}` (CIK {cik})의 최근 주요 공시가 없습니다.")
        else:
            st.caption(f"CIK: `{cik}` · 공식 EDGAR 제출 문서 바로가기")
            form_meta = {
                "4": ("#E11D48", "실제 체결 확정 (Form 4)"),
                "144": ("#B45309", "임원 매도 예정 신고 (Form 144)"),
                "8-K": ("#0284C7", "중대 수시 공시 (8-K)"),
                "10-Q": ("#059669", "분기 보고서 (10-Q)"),
                "10-K": ("#6D28D9", "연간 보고서 (10-K)"),
                "S-3": ("#C2410C", "유상증자·증권 신고 (S-3)"),
            }
            for f in filings:
                clr, desc = form_meta.get(f["form"], ("#4E5968", f["form"]))
                st.markdown(
                    f'<div class="item-card">'
                    f'<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;">'
                    f'<div><span class="form-badge" style="color:{clr};background:{clr}16;border:1px solid {clr}44;">{html.escape(desc)}</span>'
                    f'<a href="{html.escape(f["url"])}" target="_blank" rel="noopener noreferrer">{html.escape(f["doc"])}</a></div>'
                    f'<span class="item-meta" style="margin:0;">{html.escape(f["date"])}</span>'
                    f'</div></div>',
                    unsafe_allow_html=True,
                )

st.markdown(
    '<div class="footer-note">'
    '본 대시보드는 개인 투자 분석 참고용이며, 실제 매매 전에는 사용하시는 증권사 앱(MTS/HTS) 시세를 최종 확인하세요.'
    '</div>',
    unsafe_allow_html=True,
)
