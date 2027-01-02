import concurrent.futures
import datetime as dt
import html
import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import quote

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
from plotly.subplots import make_subplots

try:
    import FinanceDataReader as fdr
except Exception:
    fdr = None

# ==============================================================================
# 1. 페이지 기본 설정 & 상수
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

BASE_DIR = Path(__file__).resolve().parent
WATCHLIST_PATH = BASE_DIR / "watchlist.json"
FIXED_WATCHLIST_PATH = BASE_DIR / "fixed_watchlist.json"
HOLDINGS_PATH = BASE_DIR / "holdings.json"

DEFAULT_FIXED_WATCHLIST = [
    {"symbol": "6324.T", "label": "하모닉 드라이브 (6324.T)", "market": "JP"},
]

DEFAULT_PORTFOLIO = [
    {"symbol": "SOXL", "label": "SOXL (반도체 3배 레버리지)", "market": "US"},
    {"symbol": "GLW", "label": "코닝 (GLW)", "market": "US"},
    {"symbol": "SOLT", "label": "SOLT (솔라나 2배 ETF)", "market": "US"},
    {"symbol": "KRW-SOL", "label": "솔라나 (KRW-SOL)", "market": "COIN"},
]

LEVERAGE_MAP = {
    "SOXL": ("^SOX", "필라델피아 반도체지수 (^SOX)", "INDEX"),
    "SOXS": ("^SOX", "필라델피아 반도체지수 (^SOX)", "INDEX"),
    "TQQQ": ("^IXIC", "나스닥 종합 (^IXIC)", "INDEX"),
    "SQQQ": ("^IXIC", "나스닥 종합 (^IXIC)", "INDEX"),
    "SOLT": ("KRW-SOL", "솔라나 현물 (KRW-SOL)", "COIN"),
    "SOLZ": ("KRW-SOL", "솔라나 현물 (KRW-SOL)", "COIN"),
    "NVDL": ("NVDA", "엔비디아 (NVDA)", "US"),
    "NVDS": ("NVDA", "엔비디아 (NVDA)", "US"),
    "TSLL": ("TSLA", "테슬라 (TSLA)", "US"),
    "TSLQ": ("TSLA", "테슬라 (TSLA)", "US"),
    "CONL": ("COIN", "코인베이스 (COIN)", "US"),
    "MSTX": ("MSTR", "스트래티지 (MSTR)", "US"),
    "UPRO": ("^GSPC", "S&P 500 (^GSPC)", "INDEX"),
    "SPXL": ("^GSPC", "S&P 500 (^GSPC)", "INDEX"),
    "SPXS": ("^GSPC", "S&P 500 (^GSPC)", "INDEX"),
    "BOIL": ("NG=F", "천연가스 선물 (NG=F)", "INDEX"),
    "KOLD": ("NG=F", "천연가스 선물 (NG=F)", "INDEX"),
    "TMF": ("^TNX", "미 10년물 국채금리 (^TNX)", "INDEX"),
}

# 8대 분야별 이슈 큐레이터 (모닝 신문 핵심 코너)
ISSUE_CURATORS = [
    {
        "id": "semi",
        "title": "🧠 반도체 · AI 큐레이터",
        "desc": "엔비디아·HBM·TSMC·파운드리·AI 칩 핵심 이슈",
        "query": "semiconductor AI chip NVIDIA HBM TSMC Broadcom stock",
        "is_risk": False,
    },
    {
        "id": "energy",
        "title": "⚡ 에너지 · 원전 · 전력 큐레이터",
        "desc": "SMR 소형원전·AI 전력망·천연가스·국제유가 수혜 동향",
        "query": "nuclear SMR AI power grid energy oil natural gas stock",
        "is_risk": False,
    },
    {
        "id": "optics",
        "title": "💡 광통신 · 데이터센터 · 빅테크 큐레이터",
        "desc": "코닝·광트랜시버·AI 서버·빅테크 설비투자(CapEx)",
        "query": "AI data center optical fiber Corning hyperscaler cloud CapEx",
        "is_risk": False,
    },
    {
        "id": "robot",
        "title": "🤖 로봇 · 자율주행 · 방산 · 우주 큐레이터",
        "desc": "휴머노이드·피지컬 AI·글로벌 방산·우주 발사체",
        "query": "humanoid robotics autonomous driving defense aerospace space stock",
        "is_risk": False,
    },
    {
        "id": "crypto",
        "title": "🪙 코인 · 크립토 · ETF 큐레이터",
        "desc": "비트코인·솔라나·이더리움·기관 ETF 자금·규제 뉴스",
        "query": "Bitcoin Solana Ethereum crypto ETF regulation market",
        "is_risk": False,
    },
    {
        "id": "macro",
        "title": "🏦 연준 · 금리 · 거시경제 큐레이터",
        "desc": "FOMC·CPI 물가·고용·미국채 금리·달러 환율 변수",
        "query": "Federal Reserve FOMC interest rate inflation CPI Treasury yield",
        "is_risk": False,
    },
    {
        "id": "earnings",
        "title": "📈 실적 서프라이즈 · 대형 계약 · M&A 큐레이터",
        "desc": "어닝 서프라이즈·가이던스 상향·월가 목표가 상향 종목",
        "query": "stock earnings beat guidance raised Wall Street upgrade rally",
        "is_risk": False,
    },
    {
        "id": "risk",
        "title": "🚨 리스크 · 악재 · 폭락 경고 큐레이터",
        "desc": "관세·지정학·수출 규제·AI 거품 경계·실적 쇼크 반대 변수",
        "query": "stock market selloff tariff export ban AI bubble recession warning",
        "is_risk": True,
    },
]

KR_MARKET_NEWS_TOPICS = [
    ("🇰🇷 국내 증시 · 주도주 속보", "코스피 코스닥 특징주 반도체 방산 조선 원전"),
    ("🇰🇷 국내 경제 · 환율 · 수급", "외국인 기관 순매수 원달러 환율 한국은행 금리"),
]

QUICK_NEWS_CHIPS = [
    ("엔비디아", "NVIDIA NVDA stock", False),
    ("코닝 GLW", "Corning GLW optical fiber", False),
    ("반도체 SOXL", "semiconductor SOX rally chip", False),
    ("원전·전력", "nuclear SMR AI power stock", False),
    ("솔라나·비트코인", "Solana Bitcoin crypto news", False),
    ("국내 특징주", "주식 특징주 급등 수주", True),
]

# 미국 섹터별 자금 흐름 & RRG 순환매 추적 대표 ETF
SECTOR_FLOW_ETFS = [
    ("SOXX", "반도체", "US"),
    ("XLK", "테크·AI", "US"),
    ("XLC", "커뮤니케이션", "US"),
    ("XLI", "산업·방산", "US"),
    ("XLU", "전력·유틸", "US"),
    ("XLE", "에너지", "US"),
    ("XLF", "금융", "US"),
    ("XLV", "헬스케어", "US"),
    ("XLY", "임의소비재", "US"),
    ("IBIT", "비트코인", "US"),
]

# 2026~2027 최신 트렌드 12대 섹터·테마 종목 구성
SECTOR_THEMES: Dict[str, Dict] = {
    "🧠 AI 반도체 · HBM": {
        "desc": "AI 가속기·파운드리·HBM 메모리·장비 핵심 주도주",
        "items": [
            ("NVDA", "엔비디아 (NVDA)", "US", "GPU AI 대장주"),
            ("AVGO", "브로드컴 (AVGO)", "US", "맞춤형 AI 칩·네트워크"),
            ("TSM", "TSMC (TSM)", "US", "글로벌 1위 파운드리"),
            ("AMD", "AMD (AMD)", "US", "AI GPU·서버 CPU"),
            ("MU", "마이크론 (MU)", "US", "HBM 메모리"),
            ("ASML", "ASML (ASML)", "US", "EUV 노광장비 독점"),
            ("ARM", "ARM 홀딩스 (ARM)", "US", "AI 칩 아키텍처"),
            ("MRVL", "마벨 테크놀로지 (MRVL)", "US", "데이터센터 ASIC·광칩"),
            ("005930", "삼성전자 (005930)", "KR", "국내 메모리·파운드리"),
            ("000660", "SK하이닉스 (000660)", "KR", "국내 HBM 대장주"),
            ("042700", "한미반도체 (042700)", "KR", "HBM TC본더 장비"),
            ("SOXL", "SOXL (반도체 3배)", "US", "필라델피아 반도체 3배"),
        ],
    },
    "💡 광통신 · AI 데이터센터": {
        "desc": "AI 클러스터 광섬유·초고속 연결·액침냉각·전력 인프라",
        "items": [
            ("GLW", "코닝 (GLW)", "US", "AI 데이터센터 광섬유 핵심"),
            ("ANET", "아리스타 네트웍스 (ANET)", "US", "AI 초고속 네트워크 스위치"),
            ("VRT", "버티브 홀딩스 (VRT)", "US", "데이터센터 냉각·전력"),
            ("COHR", "코히런트 (COHR)", "US", "광트랜시버·레이저"),
            ("LITE", "루멘텀 (LITE)", "US", "광통신 부품·레이저"),
            ("ALAB", "아스테라 랩스 (ALAB)", "US", "AI 연결성 칩"),
            ("CRDO", "크레도 테크놀로지 (CRDO)", "US", "고속 광·구리 케이블"),
            ("CLS", "셀레스티카 (CLS)", "US", "AI 서버·스위치 제조"),
            ("SMCI", "슈퍼마이크로 (SMCI)", "US", "AI 액침냉각 서버"),
            ("EQIX", "에퀴닉스 (EQIX)", "US", "글로벌 데이터센터 리츠"),
        ],
    },
    "⚡ 원전 · SMR · AI 전력망": {
        "desc": "AI 데이터센터 전력 폭증 수혜 원전·소형모듈원전·변압기",
        "items": [
            ("CEG", "컨스텔레이션 에너지 (CEG)", "US", "미국 최대 원전 발전사"),
            ("VST", "비스트라 에너지 (VST)", "US", "전력·원전·가스 발전"),
            ("GEV", "GE 버노바 (GEV)", "US", "가스터빈·전력망·SMR"),
            ("OKLO", "오클로 (OKLO)", "US", "차세대 SMR 원자로"),
            ("SMR", "뉴스케일 파워 (SMR)", "US", "소형모듈원전 대표"),
            ("CCJ", "카메코 (CCJ)", "US", "우라늄 채굴·핵연료"),
            ("ETN", "이튼 (ETN)", "US", "데이터센터 전력관리"),
            ("034020", "두산에너빌리티 (034020)", "KR", "국내 원전·SMR 주기기"),
            ("267260", "HD현대일렉트릭 (267260)", "KR", "초고압 변압기 대장주"),
            ("010120", "LS ELECTRIC (010120)", "KR", "배전반·전력 인프라"),
        ],
    },
    "🤖 휴머노이드 · 로봇 · 피지컬 AI": {
        "desc": "휴머노이드·감속기·물류/수술 로봇·자율주행 피지컬 AI",
        "items": [
            ("TSLA", "테슬라 (TSLA)", "US", "옵티머스 휴머노이드·로보택시"),
            ("6324.T", "하모닉 드라이브 (6324.T)", "JP", "정밀 로봇 감속기 글로벌 1위"),
            ("ISRG", "인튜이티브 서지컬 (ISRG)", "US", "다빈치 수술로봇"),
            ("SYM", "심보틱 (SYM)", "US", "AI 창고 자동화 로봇"),
            ("SERV", "서브 로보틱스 (SERV)", "US", "자율주행 배달 로봇"),
            ("6954.T", "화낙 (6954.T)", "JP", "일본 산업용 로봇 대장"),
            ("277810", "레인보우로보틱스 (277810)", "KR", "삼성 협력 휴머노이드"),
            ("454910", "두산로보틱스 (454910)", "KR", "협동로봇 대표"),
            ("005380", "현대차 (005380)", "KR", "보스턴다이내믹스·로보틱스"),
        ],
    },
    "💻 AI 소프트웨어 · 에이전트 · 빅테크": {
        "desc": "AI 에이전트·클라우드·사이버보안·글로벌 빅테크",
        "items": [
            ("PLTR", "팔란티어 (PLTR)", "US", "AI 플랫폼·국방 데이터"),
            ("MSFT", "마이크로소프트 (MSFT)", "US", "애저·코파일럿 AI"),
            ("GOOGL", "알파벳/구글 (GOOGL)", "US", "제미나이·TPU·클라우드"),
            ("AMZN", "아마존 (AMZN)", "US", "AWS 클라우드·로봇 물류"),
            ("META", "메타 (META)", "US", "AI 광고·오픈소스 LLM"),
            ("AAPL", "애플 (AAPL)", "US", "온디바이스 AI 생태계"),
            ("APP", "앱러빈 (APP)", "US", "AI 모바일 광고 엔진"),
            ("CRWD", "크라우드스트라이크 (CRWD)", "US", "AI 사이버보안 1위"),
            ("NOW", "서비스나우 (NOW)", "US", "기업용 AI 에이전트"),
            ("035420", "NAVER (035420)", "KR", "국내 AI·플랫폼"),
        ],
    },
    "🛡️ 방산 · 우주 · 드론": {
        "desc": "글로벌 재무장·우주 발사체·위성통신·AI 무인기",
        "items": [
            ("RKLB", "로켓랩 (RKLB)", "US", "소형/중형 우주 발사체"),
            ("ASTS", "AST 스페이스모바일 (ASTS)", "US", "위성 직접 스마트폰 통신"),
            ("LMT", "록히드마틴 (LMT)", "US", "미국 대표 방산주"),
            ("RTX", "RTX (RTX)", "US", "미사일·항공엔진 방산"),
            ("KTOS", "크라토스 (KTOS)", "US", "무인 드론·극초음속"),
            ("AVAV", "에어로바이런먼트 (AVAV)", "US", "전술 자폭 드론"),
            ("012450", "한화에어로스페이스 (012450)", "KR", "K-방산 대장주"),
            ("079550", "LIG넥스원 (079550)", "KR", "유도무기·방공망"),
            ("064350", "현대로템 (064350)", "KR", "K2 전차·철도"),
        ],
    },
    "⚛️ 양자컴퓨팅 · 차세대 기술": {
        "desc": "초고변동성 차세대 양자컴퓨터 전문기업·빅테크 양자 연구",
        "items": [
            ("IONQ", "아이온큐 (IONQ)", "US", "이온트랩 양자컴퓨터 대장"),
            ("RGTI", "리게티 컴퓨팅 (RGTI)", "US", "초전도 양자 프로세서"),
            ("QBTS", "디웨이브 퀀텀 (QBTS)", "US", "양자 어닐링 상용화"),
            ("QUBT", "퀀텀 컴퓨팅 (QUBT)", "US", "광자 기반 양자 기술"),
            ("IBM", "IBM (IBM)", "US", "엔터프라이즈 양자·AI"),
            ("HON", "허니웰 (HON)", "US", "퀀티넘 양자 지분 보유"),
        ],
    },
    "🧬 AI 바이오 · 비만치료제": {
        "desc": "GLP-1 비만치료제 글로벌 양강 및 국내 바이오 플랫폼 주도주",
        "items": [
            ("LLY", "일라이 릴리 (LLY)", "US", "비만치료제·알츠하이머 대장"),
            ("NVO", "노보 노디스크 (NVO)", "US", "위고비·오젬픽 글로벌 리더"),
            ("VRTX", "버텍스 파마 (VRTX)", "US", "희귀질환·비마약성 진통제"),
            ("196170", "알테오젠 (196170)", "KR", "SC제형 플랫폼 대장주"),
            ("207940", "삼성바이오로직스 (207940)", "KR", "글로벌 CDMO 위탁생산"),
            ("068270", "셀트리온 (068270)", "KR", "바이오시밀러·신약"),
        ],
    },
    "🪙 코인 · 크립토 관련주": {
        "desc": "업비트 원화 주요 코인 및 미국 크립토 ETF·거래소·보유기업",
        "items": [
            ("KRW-BTC", "비트코인 (KRW-BTC)", "COIN", "크립토 기축통화 대장"),
            ("KRW-ETH", "이더리움 (KRW-ETH)", "COIN", "스마트컨트랙트 1위"),
            ("KRW-SOL", "솔라나 (KRW-SOL)", "COIN", "고속 체인·생태계"),
            ("KRW-XRP", "리플 (KRW-XRP)", "COIN", "결제·기관 송금 코인"),
            ("KRW-SUI", "수이 (KRW-SUI)", "COIN", "차세대 고속 레이어1"),
            ("KRW-DOGE", "도지코인 (KRW-DOGE)", "COIN", "대표 밈코인"),
            ("SOLT", "SOLT (솔라나 2배 ETF)", "US", "솔라나 일간 2배 레버리지"),
            ("COIN", "코인베이스 (COIN)", "US", "미국 최대 가상자산 거래소"),
            ("MSTR", "스트래티지 (MSTR)", "US", "비트코인 최다 보유 상장사"),
            ("IBIT", "블랙록 비트코인 ETF (IBIT)", "US", "미국 현물 BTC ETF"),
        ],
    },
    "🚀 미국 레버리지 · 인버스 ETF": {
        "desc": "단기 스윙·헤지용 고변동성 레버리지/인버스 ETF (기초자산 추세 필수 확인)",
        "items": [
            ("SOXL", "SOXL (반도체 3배)", "US", "필라델피아 반도체 3배"),
            ("SOXS", "SOXS (반도체 인버스 3배)", "US", "반도체 하락 3배 헤지"),
            ("TQQQ", "TQQQ (나스닥100 3배)", "US", "나스닥100 상승 3배"),
            ("SQQQ", "SQQQ (나스닥100 인버스 3배)", "US", "나스닥100 하락 3배"),
            ("SOLT", "SOLT (솔라나 2배)", "US", "솔라나 선물 2배"),
            ("NVDL", "NVDL (엔비디아 2배)", "US", "엔비디아 단일종목 2배"),
            ("TSLL", "TSLL (테슬라 2배)", "US", "테슬라 단일종목 2배"),
            ("CONL", "CONL (코인베이스 2배)", "US", "코인베이스 단일종목 2배"),
            ("MSTX", "MSTX (스트래티지 2배)", "US", "MSTR 단일종목 2배"),
            ("TMF", "TMF (미국채 20년 3배)", "US", "장기국채 금리 하락 베팅"),
        ],
    },
    "🚢 국내 조선 · 2차전지 · 핵심 주도주": {
        "desc": "국내 증시 시가총액·수급 중심 대표 섹터 주도주",
        "items": [
            ("329180", "HD현대중공업 (329180)", "KR", "글로벌 1위 조선·함정"),
            ("042660", "한화오션 (042660)", "KR", "LNG선·특수선·미 해군 MRO"),
            ("010140", "삼성중공업 (010140)", "KR", "FLNG·친환경 선박"),
            ("005930", "삼성전자 (005930)", "KR", "국내 시총 1위"),
            ("000660", "SK하이닉스 (000660)", "KR", "HBM 글로벌 1위"),
            ("005380", "현대차 (005380)", "KR", "완성차·하이브리드·로봇"),
            ("000270", "기아 (000270)", "KR", "고수익 완성차·배당"),
            ("373220", "LG에너지솔루션 (373220)", "KR", "국내 2차전지 대장"),
            ("086520", "에코프로 (086520)", "KR", "코스닥 2차전지 대표"),
            ("035720", "카카오 (035720)", "KR", "국내 메신저·AI 플랫폼"),
        ],
    },
    "🌐 글로벌 핵심 지수 · 거시 지표": {
        "desc": "시장 전체 방향과 공포·금리·환율 흐름 확인용",
        "items": [
            ("^SOX", "필라델피아 반도체지수 (^SOX)", "INDEX", "SOXL 기초 핵심 지수"),
            ("^IXIC", "나스닥 종합 (^IXIC)", "INDEX", "미국 기술주 중심 지수"),
            ("^GSPC", "S&P 500 (^GSPC)", "INDEX", "미국 대형주 대표 지수"),
            ("^KS11", "코스피 (^KS11)", "INDEX", "한국 유가증권시장"),
            ("^KQ11", "코스닥 (^KQ11)", "INDEX", "한국 성장·기술주"),
            ("^VIX", "변동성 공포지수 (^VIX)", "INDEX", "20 이상 경계 · 30 이상 공포"),
            ("^TNX", "미 10년물 국채금리 (^TNX)", "INDEX", "성장주 밸류에이션 핵심"),
            ("KRW=X", "원/달러 환율 (KRW=X)", "INDEX", "외국인 수급·환차익 지표"),
        ],
    },
}

EXTRA_SEARCH_ITEMS = [
    ("NVDA", "엔비디아", "US", "AI반도체 GPU"),
    ("GLW", "코닝", "US", "광통신 데이터센터"),
    ("TSLA", "테슬라", "US", "전기차 로봇 자율주행"),
    ("AAPL", "애플", "US", "빅테크 아이폰"),
    ("MSFT", "마이크로소프트", "US", "마소 빅테크 AI"),
    ("GOOGL", "알파벳 구글", "US", "구글 제미나이 빅테크"),
    ("AMZN", "아마존", "US", "클라우드 빅테크"),
    ("META", "메타", "US", "페이스북 빅테크 AI"),
    ("PLTR", "팔란티어", "US", "AI 소프트웨어 국방"),
    ("AVGO", "브로드컴", "US", "AI반도체 네트워크"),
    ("AMD", "AMD 에이엠디", "US", "AI반도체 GPU"),
    ("MU", "마이크론", "US", "HBM 메모리 반도체"),
    ("SOXL", "SOXL 반도체 3배 레버리지", "US", "쏙슬 ETF"),
    ("SOXS", "SOXS 반도체 인버스 3배", "US", "쏙스 ETF"),
    ("SOLT", "SOLT 솔라나 2배 ETF", "US", "솔라나 레버리지"),
    ("TQQQ", "TQQQ 나스닥100 3배", "US", "티큐큐큐 ETF"),
    ("SQQQ", "SQQQ 나스닥100 인버스 3배", "US", "스큐큐큐 ETF"),
    ("SPY", "SPY S&P500 ETF", "US", "스파이 미국지수"),
    ("QQQ", "QQQ 나스닥100 ETF", "US", "큐큐큐 미국지수"),
    ("SCHD", "SCHD 미국 배당성장 ETF", "US", "슈드 배당"),
    ("JEPI", "JEPI 월배당 커버드콜 ETF", "US", "제피 배당"),
    ("TLT", "TLT 미국채 20년 ETF", "US", "채권 금리"),
    ("GLD", "GLD 금 현물 ETF", "US", "골드 안전자산"),
    ("NFLX", "넷플릭스", "US", "OTT 미디어"),
    ("INTC", "인텔", "US", "반도체 파운드리"),
    ("QCOM", "퀄컴", "US", "모바일 AI 반도체"),
    ("TXN", "텍사스 인스트루먼트", "US", "아날로그 반도체"),
    ("ORCL", "오라클", "US", "AI 클라우드 데이터센터"),
    ("CRM", "세일즈포스", "US", "AI 에이전트 소프트웨어"),
    ("SNOW", "스노우플레이크", "US", "클라우드 데이터"),
    ("PANW", "팔로알토 네트웍스", "US", "사이버보안"),
    ("UBER", "우버", "US", "모빌리티 자율주행"),
    ("JPM", "JP모건", "US", "미국 금융 은행"),
    ("BRK-B", "버크셔 해서웨이", "US", "워렌버핏 가치주"),
    ("UNH", "유나이티드헬스", "US", "미국 헬스케어"),
    ("COST", "코스트코", "US", "미국 유통 소비재"),
    ("WMT", "월마트", "US", "미국 유통 소비재"),
    ("6324.T", "하모닉 드라이브", "JP", "하모닉드라이브 일본 로봇 감속기"),
    ("8035.T", "도쿄일렉트론", "JP", "일본 반도체 장비"),
    ("6857.T", "어드반테스트", "JP", "일본 HBM 검사장비"),
    ("7203.T", "도요타", "JP", "일본 자동차"),
    ("9984.T", "소프트뱅크 그룹", "JP", "일본 AI 투자"),
    ("005930", "삼성전자", "KR", "삼전 반도체"),
    ("000660", "SK하이닉스", "KR", "하이닉스 HBM 반도체"),
    ("005380", "현대차", "KR", "현대자동차 로봇"),
    ("000270", "기아", "KR", "자동차"),
    ("035420", "NAVER 네이버", "KR", "네이버 플랫폼 AI"),
    ("035720", "카카오", "KR", "플랫폼"),
    ("105560", "KB금융", "KR", "국내 금융 배당"),
    ("055550", "신한지주", "KR", "국내 금융 배당"),
    ("005490", "POSCO홀딩스 포스코", "KR", "철강 2차전지"),
    ("006400", "삼성SDI", "KR", "2차전지 배터리"),
    ("003670", "포스코퓨처엠", "KR", "2차전지 양극재"),
    ("247540", "에코프로비엠", "KR", "2차전지 양극재"),
    ("015760", "한국전력 한전", "KR", "전력 유틸리티"),
    ("009540", "HD한국조선해양", "KR", "조선"),
    ("066570", "LG전자", "KR", "가전 전장 로봇"),
    ("017670", "SK텔레콤", "KR", "통신 AI 배당"),
    ("030200", "KT", "KR", "통신 AI 배당"),
    ("012330", "현대모비스", "KR", "자동차 부품"),
    ("000810", "삼성화재", "KR", "보험 금융"),
    ("032830", "삼성생명", "KR", "보험 금융"),
    ("352820", "하이브", "KR", "엔터 K팝"),
    ("259960", "크래프톤", "KR", "게임"),
    ("003550", "LG", "KR", "지주"),
    ("KRW-BTC", "비트코인", "COIN", "비트 BTC 코인"),
    ("KRW-ETH", "이더리움", "COIN", "이더 ETH 코인"),
    ("KRW-SOL", "솔라나", "COIN", "SOL 코인"),
    ("KRW-XRP", "리플", "COIN", "XRP 코인"),
    ("KRW-DOGE", "도지코인", "COIN", "도지 DOGE 코인"),
    ("KRW-ADA", "에이다", "COIN", "ADA 코인"),
    ("KRW-SUI", "수이", "COIN", "SUI 코인"),
    ("KRW-AVAX", "아발란체", "COIN", "AVAX 코인"),
    ("KRW-LINK", "체인링크", "COIN", "LINK 코인"),
    ("KRW-ONDO", "온도파이낸스", "COIN", "ONDO RWA 코인"),
]

TABS = [
    "📊 차트 정밀 진단",
    "🏷️ 섹터 · 테마 레이더",
    "📋 포트폴리오 신호판",
    "🗞️ 모닝 신문 · 이슈 뉴스",
]


# ==============================================================================
# 2. 상태 초기화 & 보안 잠금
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


def init_state() -> None:
    if "fixed_watchlist" not in st.session_state:
        saved_f = load_json_file(FIXED_WATCHLIST_PATH, None)
        st.session_state["fixed_watchlist"] = (
            saved_f if isinstance(saved_f, list) and saved_f else list(DEFAULT_FIXED_WATCHLIST)
        )
    if "portfolio" not in st.session_state:
        saved_p = load_json_file(WATCHLIST_PATH, None)
        st.session_state["portfolio"] = (
            saved_p if isinstance(saved_p, list) and saved_p else list(DEFAULT_PORTFOLIO)
        )
    if "holdings" not in st.session_state:
        saved_h = load_json_file(HOLDINGS_PATH, {})
        st.session_state["holdings"] = saved_h if isinstance(saved_h, dict) else {}
    if "selected_item" not in st.session_state:
        st.session_state["selected_item"] = dict(DEFAULT_PORTFOLIO[0])
    if "active_tab" not in st.session_state or st.session_state["active_tab"] not in TABS:
        st.session_state["active_tab"] = TABS[0]
    if "theme_mode" not in st.session_state:
        st.session_state["theme_mode"] = "light"
    if "selected_sector_theme" not in st.session_state:
        st.session_state["selected_sector_theme"] = list(SECTOR_THEMES.keys())[0]
    if "chart_timeframe" not in st.session_state:
        st.session_state["chart_timeframe"] = "일봉"
    if "chart_period" not in st.session_state:
        st.session_state["chart_period"] = "6개월"
    if "news_query" not in st.session_state:
        st.session_state["news_query"] = ""
    if "news_lang" not in st.session_state:
        st.session_state["news_lang"] = "미국 영문 뉴스 (자동 한글 번역)"
    if "news_window" not in st.session_state:
        st.session_state["news_window"] = "7d"
    if "selected_curator" not in st.session_state:
        st.session_state["selected_curator"] = "ALL"
    if "run_all_scanner" not in st.session_state:
        st.session_state["run_all_scanner"] = False


init_state()


def get_theme_palette() -> Dict[str, str]:
    is_dark = st.session_state.get("theme_mode", "light") == "dark"
    if is_dark:
        return {
            "bg": "#101013",
            "card": "#1A1B20",
            "card_sub": "#22242C",
            "border": "#2C2F3A",
            "text": "#F2F4F6",
            "muted": "#9BA3B0",
            "accent": "#3182F6",
            "up": "#F04452",
            "down": "#3182F6",
            "green": "#18B87A",
            "yellow": "#F5A623",
            "orange": "#FF7A2F",
            "purple": "#A78BFA",
            "plot_bg": "#1A1B20",
            "paper_bg": "#1A1B20",
            "grid": "rgba(255,255,255,0.07)",
            "pill_bg": "#252832",
            "danger_bg": "rgba(240,68,82,0.12)",
            "good_bg": "rgba(24,184,122,0.12)",
            "warn_bg": "rgba(245,166,35,0.12)",
            "info_bg": "rgba(49,130,246,0.12)",
        }
    return {
        "bg": "#F7F8FA",
        "card": "#FFFFFF",
        "card_sub": "#F2F4F6",
        "border": "#E5E8EB",
        "text": "#191F28",
        "muted": "#6B7684",
        "accent": "#3182F6",
        "up": "#F04452",
        "down": "#3182F6",
        "green": "#0FA968",
        "yellow": "#D9820B",
        "orange": "#E85D04",
        "purple": "#7C3AED",
        "plot_bg": "#FFFFFF",
        "paper_bg": "#FFFFFF",
        "grid": "rgba(25,31,40,0.07)",
        "pill_bg": "#EEF1F5",
        "danger_bg": "#FFF2F3",
        "good_bg": "#EDFBF4",
        "warn_bg": "#FFF8EB",
        "info_bg": "#EEF5FF",
    }


def apply_custom_css() -> None:
    p = get_theme_palette()
    css = f"""
    <style>
        .stApp {{
            background-color: {p['bg']};
            color: {p['text']};
        }}
        section[data-testid="stSidebar"] {{
            background-color: {p['card']};
            border-right: 1px solid {p['border']};
        }}
        #MainMenu,
     div[data-testid="stMainMenu"],
     div[data-testid="stToolbarActions"],
     div[data-testid="stAppDeployButton"],
     .stAppDeployButton,
     .stDeployButton,
     div[data-testid="stDecoration"],
     header[data-testid="stHeader"] a[href*="github.com"] {{
         display: none !important;
     }}
     header[data-testid="stHeader"] {{
         background: transparent !important;
     }}
     footer {{
         visibility: hidden;
         height: 0 !important;
     }}
        .block-container, div[data-testid="stMainBlockContainer"] {{
            padding-top: 4.4rem !important;
            padding-bottom: 2.5rem;
            max-width: 1380px;
        }}
        .dh-card {{
            background: {p['card']};
            border: 1px solid {p['border']};
            border-radius: 14px;
            padding: 14px 16px;
            margin-bottom: 10px;
        }}
        .dh-card-danger {{
            background: {p['danger_bg']};
            border: 1.5px solid {p['up']};
            border-radius: 14px;
            padding: 14px 16px;
            margin-bottom: 10px;
        }}
        .dh-mini {{
            background: {p['card']};
            border: 1px solid {p['border']};
            border-radius: 12px;
            padding: 10px 12px;
            margin-bottom: 8px;
        }}
        .dh-badge {{
            display: inline-block;
            padding: 2px 7px;
            border-radius: 999px;
            font-size: 0.71rem;
            font-weight: 700;
            margin-right: 4px;
            margin-bottom: 4px;
            background: {p['pill_bg']};
            color: {p['text']};
        }}
        .dh-title {{
            font-size: 1.35rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            color: {p['text']};
            margin: 0;
        }}
        .dh-sub {{
            font-size: 0.82rem;
            color: {p['muted']};
        }}
        .dh-price {{
            font-size: 1.82rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            color: {p['text']};
        }}
        .dh-news-item {{
            padding: 9px 0;
            border-bottom: 1px solid {p['border']};
        }}
        .dh-news-item:last-child {{
            border-bottom: none;
        }}
        .dh-news-item a {{
            color: {p['text']};
            text-decoration: none;
            font-weight: 700;
            font-size: 0.91rem;
            line-height: 1.4;
        }}
        .dh-news-item a:hover {{
            color: {p['accent']};
            text-decoration: underline;
        }}
        .dh-orig-title {{
            font-size: 0.74rem;
            color: {p['muted']};
            margin-top: 2px;
            line-height: 1.3;
        }}
        .lock-box {{
            max-width: 420px;
            margin: 60px auto 12px auto;
            padding: 26px;
            text-align: center;
            background: {p['card']};
            border: 1px solid {p['border']};
            border-radius: 16px;
        }}
        div[data-testid="stMetric"] {{
            background: {p['card']};
            border: 1px solid {p['border']};
            border-radius: 12px;
            padding: 10px 12px;
        }}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)


apply_custom_css()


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
        '<div style="font-size:1.25rem;font-weight:800;margin-bottom:6px;">국장/미장/코인 정밀 진단</div>'
        '<div class="dh-sub">비밀번호를 입력하면 대시보드에 접속할 수 있습니다.</div>'
        "</div>",
        unsafe_allow_html=True,
    )
    _, mid, _ = st.columns([1, 2, 1])
    with mid:
        pw_in = st.text_input(
            "비밀번호",
            type="password",
            placeholder="비밀번호 입력",
            label_visibility="collapsed",
        )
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
# 3. 포맷팅 & 초고속 자동완성 검색 카탈로그 (방식 A)
# ==============================================================================
def fmt_price(val: Optional[float], market: str = "US") -> str:
    if val is None or (isinstance(val, float) and (math.isnan(val) or math.isinf(val))):
        return "-"
    v = float(val)
    if market == "KR":
        return f"{v:,.0f}원"
    if market == "JP":
        return f"¥{v:,.0f}"
    if market == "COIN":
        if abs(v) >= 1000:
            return f"{v:,.0f}원"
        if abs(v) >= 100:
            return f"{v:,.1f}원"
        if abs(v) >= 1:
            return f"{v:,.2f}원"
        return f"{v:,.4f}원"
    if market == "INDEX":
        if abs(v) >= 1000:
            return f"{v:,.1f}"
        return f"{v:,.2f}"
    if abs(v) >= 1:
        return f"${v:,.2f}"
    return f"${v:,.4f}"


def fmt_pct(val: Optional[float]) -> str:
    if val is None or (isinstance(val, float) and (math.isnan(val) or math.isinf(val))):
        return "-"
    return f"{float(val):+.2f}%"


def infer_market_from_symbol(symbol: str) -> str:
    s = symbol.strip().upper()
    if s.startswith("KRW-") or s.startswith("BTC-"):
        return "COIN"
    if s.startswith("^") or s.endswith("=X") or s.endswith("=F"):
        return "INDEX"
    if s.endswith(".T"):
        return "JP"
    if re.fullmatch(r"\d{6}", s) or s.endswith(".KS") or s.endswith(".KQ"):
        return "KR"
    return "US"


@st.cache_data(ttl=43200, show_spinner=False)
def load_upbit_krw_markets() -> List[Tuple[str, str, str, str]]:
    out = []
    try:
        resp = requests.get(
            "https://api.upbit.com/v1/market/all",
            params={"isDetails": "false"},
            headers=HEADERS,
            timeout=6,
        )
        if resp.status_code == 200:
            for row in resp.json():
                m = str(row.get("market", ""))
                if m.startswith("KRW-"):
                    ko = str(row.get("korean_name", m))
                    en = str(row.get("english_name", ""))
                    ticker_short = m.replace("KRW-", "")
                    out.append((m, ko, "COIN", f"{ticker_short} {en} 업비트 코인"))
    except Exception:
        pass
    return out


@st.cache_data(ttl=43200, show_spinner=False)
def load_krx_listing_safe() -> List[Tuple[str, str, str, str]]:
    out = []
    if fdr is None:
        return out
    try:
        df = fdr.StockListing("KRX")
        if df is not None and not df.empty:
            code_col = "Code" if "Code" in df.columns else ("Symbol" if "Symbol" in df.columns else None)
            name_col = "Name" if "Name" in df.columns else None
            mkt_col = "Market" if "Market" in df.columns else None
            if code_col and name_col:
                for _, r in df.iterrows():
                    code = str(r[code_col]).strip().zfill(6)
                    name = str(r[name_col]).strip()
                    mkt_tag = str(r[mkt_col]).strip() if mkt_col else "KRX"
                    if code and name:
                        out.append((code, name, "KR", f"국내 {mkt_tag}"))
    except Exception:
        pass
    return out


@st.cache_data(ttl=43200, show_spinner=False)
def build_autocomplete_catalog() -> Tuple[List[str], Dict[str, Dict[str, str]]]:
    merged: Dict[str, Dict[str, str]] = {}

    def register(symbol: str, name: str, market: str, keywords: str) -> None:
        sym = symbol.strip().upper()
        if sym in merged:
            prev_kw = merged[sym]["keywords"]
            if keywords and keywords not in prev_kw:
                merged[sym]["keywords"] = f"{prev_kw} {keywords}".strip()
            return
        merged[sym] = {
            "symbol": sym,
            "name": name.strip(),
            "market": market,
            "keywords": keywords.strip(),
        }

    for theme_name, info in SECTOR_THEMES.items():
        clean_theme = re.sub(r"[^\w\s가-힣·]", "", theme_name).strip()
        for sym, lbl, mkt, note in info["items"]:
            base_name = lbl.split("(")[0].strip()
            register(sym, base_name, mkt, f"{clean_theme} {note}")

    for sym, name, mkt, kw in EXTRA_SEARCH_ITEMS:
        register(sym, name, mkt, kw)

    for sym, name, mkt, kw in load_upbit_krw_markets():
        register(sym, name, mkt, kw)

    for sym, name, mkt, kw in load_krx_listing_safe():
        register(sym, name, mkt, kw)

    mkt_badge = {"US": "미국", "KR": "국내", "JP": "일본", "COIN": "코인", "INDEX": "지수"}
    display_options: List[str] = []
    option_map: Dict[str, Dict[str, str]] = {}

    for sym, rec in merged.items():
        badge = mkt_badge.get(rec["market"], rec["market"])
        short_kw = rec["keywords"][:34] if len(rec["keywords"]) > 34 else rec["keywords"]
        disp = f"{rec['name']} ({sym}) · {badge} | {short_kw}" if short_kw else f"{rec['name']} ({sym}) · {badge}"
        label_clean = f"{rec['name']} ({sym})" if sym not in rec["name"] else rec["name"]
        display_options.append(disp)
        option_map[disp] = {"symbol": sym, "label": label_clean, "market": rec["market"]}

    return display_options, option_map


# ==============================================================================
# 4. 데이터 수집 (Yahoo Finance + Upbit + FinanceDataReader 안전 폴백)
# ==============================================================================
def _fetch_yahoo_chart(symbol: str, range_str: str = "3y", interval: str = "1d") -> pd.DataFrame:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(symbol)}"
    params = {
        "range": range_str,
        "interval": interval,
        "includePrePost": "false",
        "events": "div,splits",
    }
    resp = requests.get(url, params=params, headers=HEADERS, timeout=10)
    if resp.status_code != 200:
        return pd.DataFrame()
    payload = resp.json()
    results = payload.get("chart", {}).get("result")
    if not results:
        return pd.DataFrame()
    r0 = results[0]
    timestamps = r0.get("timestamp") or []
    quote_obj = (r0.get("indicators", {}).get("quote") or [{}])[0]
    if not timestamps or not quote_obj:
        return pd.DataFrame()

    df = pd.DataFrame(
        {
            "Open": quote_obj.get("open"),
            "High": quote_obj.get("high"),
            "Low": quote_obj.get("low"),
            "Close": quote_obj.get("close"),
            "Volume": quote_obj.get("volume"),
        },
        index=pd.to_datetime(timestamps, unit="s", utc=True),
    )
    if interval == "1d":
        df.index = df.index.tz_convert("America/New_York").tz_localize(None).normalize()
    else:
        df.index = df.index.tz_convert("Asia/Seoul").tz_localize(None)

    df = df.dropna(subset=["Close"])
    df["Open"] = df["Open"].fillna(df["Close"])
    df["High"] = df["High"].fillna(df["Close"])
    df["Low"] = df["Low"].fillna(df["Close"])
    df["Volume"] = df["Volume"].fillna(0.0)
    df = df[df["Close"] > 0]
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df


def _fetch_upbit_daily(symbol: str, total_days: int = 380) -> pd.DataFrame:
    rows = []
    to_param = None
    calls = max(1, math.ceil(total_days / 200))
    for _ in range(calls):
        params = {"market": symbol, "count": 200}
        if to_param:
            params["to"] = to_param
        resp = requests.get(
            "https://api.upbit.com/v1/candles/days",
            params=params,
            headers=HEADERS,
            timeout=8,
        )
        if resp.status_code != 200:
            break
        batch = resp.json()
        if not isinstance(batch, list) or not batch:
            break
        rows.extend(batch)
        oldest_utc = batch[-1].get("candle_date_time_utc")
        if not oldest_utc or len(batch) < 200:
            break
        to_param = oldest_utc.replace("T", " ")

    if not rows:
        return pd.DataFrame()

    records = [
        {
            "Date": pd.to_datetime(str(r.get("candle_date_time_kst", ""))[:10]),
            "Open": float(r.get("opening_price", 0)),
            "High": float(r.get("high_price", 0)),
            "Low": float(r.get("low_price", 0)),
            "Close": float(r.get("trade_price", 0)),
            "Volume": float(r.get("candle_acc_trade_volume", 0)),
        }
        for r in rows
    ]
    df = pd.DataFrame(records).set_index("Date")
    df = df[df["Close"] > 0]
    return df[~df.index.duplicated(keep="last")].sort_index()


def _fetch_upbit_intraday_5m(symbol: str, count: int = 180) -> pd.DataFrame:
    try:
        resp = requests.get(
            "https://api.upbit.com/v1/candles/minutes/5",
            params={"market": symbol, "count": count},
            headers=HEADERS,
            timeout=8,
        )
        if resp.status_code != 200:
            return pd.DataFrame()
        batch = resp.json()
        if not isinstance(batch, list) or not batch:
            return pd.DataFrame()
        records = [
            {
                "Date": pd.to_datetime(r.get("candle_date_time_kst")),
                "Open": float(r.get("opening_price", 0)),
                "High": float(r.get("high_price", 0)),
                "Low": float(r.get("low_price", 0)),
                "Close": float(r.get("trade_price", 0)),
                "Volume": float(r.get("candle_acc_trade_volume", 0)),
            }
            for r in batch
        ]
        df = pd.DataFrame(records).set_index("Date")
        df = df[df["Close"] > 0]
        return df[~df.index.duplicated(keep="last")].sort_index()
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=600, show_spinner=False)
def fetch_ohlcv_daily(symbol: str, market: str = "US") -> pd.DataFrame:
    sym = symbol.strip().upper()
    try:
        if market == "COIN" or sym.startswith("KRW-"):
            if not sym.startswith("KRW-"):
                sym = f"KRW-{sym}"
            return _fetch_upbit_daily(sym, total_days=380)

        if market == "KR" or re.fullmatch(r"\d{6}", sym):
            code = re.sub(r"\.(KS|KQ)$", "", sym)
            if fdr is not None:
                try:
                    start_dt = (dt.date.today() - dt.timedelta(days=1100)).strftime("%Y-%m-%d")
                    df_fdr = fdr.DataReader(code, start_dt)
                    if df_fdr is not None and not df_fdr.empty and "Close" in df_fdr.columns:
                        df_fdr = df_fdr[["Open", "High", "Low", "Close", "Volume"]].copy()
                        df_fdr.index = pd.to_datetime(df_fdr.index).tz_localize(None).normalize()
                        df_fdr = df_fdr[df_fdr["Close"] > 0]
                        df_fdr["Open"] = df_fdr["Open"].where(df_fdr["Open"] > 0, df_fdr["Close"])
                        df_fdr["High"] = df_fdr["High"].where(df_fdr["High"] > 0, df_fdr["Close"])
                        df_fdr["Low"] = df_fdr["Low"].where(df_fdr["Low"] > 0, df_fdr["Close"])
                        return df_fdr[~df_fdr.index.duplicated(keep="last")].sort_index()
                except Exception:
                    pass
            for suffix in (".KS", ".KQ"):
                df_y = _fetch_yahoo_chart(f"{code}{suffix}", range_str="3y", interval="1d")
                if not df_y.empty:
                    return df_y
            return pd.DataFrame()

        return _fetch_yahoo_chart(sym, range_str="3y", interval="1d")
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=180, show_spinner=False)
def fetch_ohlcv_5m(symbol: str, market: str = "US") -> pd.DataFrame:
    sym = symbol.strip().upper()
    try:
        if market == "COIN" or sym.startswith("KRW-"):
            if not sym.startswith("KRW-"):
                sym = f"KRW-{sym}"
            return _fetch_upbit_intraday_5m(sym, count=180)
        if market == "KR" or re.fullmatch(r"\d{6}", sym):
            code = re.sub(r"\.(KS|KQ)$", "", sym)
            for suffix in (".KS", ".KQ"):
                df = _fetch_yahoo_chart(f"{code}{suffix}", range_str="5d", interval="5m")
                if not df.empty:
                    last_day = df.index[-1].date()
                    day_df = df[df.index.date == last_day]
                    return day_df if len(day_df) >= 5 else df.tail(90)
            return pd.DataFrame()
        df = _fetch_yahoo_chart(sym, range_str="5d", interval="5m")
        if not df.empty:
            last_day = df.index[-1].date()
            day_df = df[df.index.date == last_day]
            return day_df if len(day_df) >= 5 else df.tail(90)
    except Exception:
        pass
    return pd.DataFrame()


def resample_ohlcv(df: pd.DataFrame, freq: str) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    tmp = df.copy()
    tmp["_period"] = tmp.index.to_period(freq)
    grouped = tmp.groupby("_period", sort=True)
    agg = pd.DataFrame(
        {
            "Open": grouped["Open"].first(),
            "High": grouped["High"].max(),
            "Low": grouped["Low"].min(),
            "Close": grouped["Close"].last(),
            "Volume": grouped["Volume"].sum(),
            "_last_date": tmp.index.to_series().groupby(tmp["_period"]).last(),
        }
    )
    agg = agg.set_index("_last_date")
    agg.index.name = "Date"
    return agg.sort_index()


# ==============================================================================
# 5. TradingView · HTS 정석 기술지표 + RS(상대강도) + 피보나치 + 돌파 감지
# ==============================================================================
def wilder_rma(series: pd.Series, period: int) -> pd.Series:
    vals = series.to_numpy(dtype=float)
    n = len(vals)
    out = np.full(n, np.nan, dtype=float)
    valid_idx = np.where(~np.isnan(vals))[0]
    if len(valid_idx) < period or period <= 0:
        return pd.Series(out, index=series.index)
    seed_pos = valid_idx[period - 1]
    prev = float(np.mean(vals[valid_idx[:period]]))
    out[seed_pos] = prev
    for i in range(seed_pos + 1, n):
        v = vals[i]
        if np.isnan(v):
            out[i] = prev
        else:
            prev = prev + (v - prev) / period
            out[i] = prev
    return pd.Series(out, index=series.index)


def tv_ema(series: pd.Series, period: int) -> pd.Series:
    vals = series.to_numpy(dtype=float)
    n = len(vals)
    out = np.full(n, np.nan, dtype=float)
    valid_idx = np.where(~np.isnan(vals))[0]
    if len(valid_idx) < period or period <= 0:
        return pd.Series(out, index=series.index)
    alpha = 2.0 / (period + 1.0)
    seed_pos = valid_idx[period - 1]
    prev = float(np.mean(vals[valid_idx[:period]]))
    out[seed_pos] = prev
    for i in range(seed_pos + 1, n):
        v = vals[i]
        if np.isnan(v):
            out[i] = prev
        else:
            prev = alpha * v + (1.0 - alpha) * prev
            out[i] = prev
    return pd.Series(out, index=series.index)


def calc_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = wilder_rma(gain, period)
    avg_loss = wilder_rma(loss, period)
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    rsi = rsi.where(avg_loss > 0, 100.0)
    rsi = rsi.where(~((avg_gain == 0) & (avg_loss == 0)), 50.0)
    return rsi


def calc_stoch_rsi(rsi: pd.Series, period: int = 14, smooth_k: int = 3, smooth_d: int = 3):
    low_min = rsi.rolling(period).min()
    high_max = rsi.rolling(period).max()
    denom = (high_max - low_min).replace(0.0, np.nan)
    raw = ((rsi - low_min) / denom) * 100.0
    k = raw.rolling(smooth_k).mean()
    d = k.rolling(smooth_d).mean()
    return k, d


def calc_macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9):
    ema_fast = tv_ema(close, fast)
    ema_slow = tv_ema(close, slow)
    macd_line = ema_fast - ema_slow
    signal_line = tv_ema(macd_line, signal)
    hist = macd_line - signal_line
    return macd_line, signal_line, hist


def calc_bollinger(close: pd.Series, period: int = 20, mult: float = 2.0):
    mid = close.rolling(period).mean()
    std = close.rolling(period).std(ddof=0)
    upper = mid + mult * std
    lower = mid - mult * std
    bandwidth = ((upper - lower) / mid.replace(0.0, np.nan)) * 100.0
    return mid, upper, lower, bandwidth


def calc_atr_adx(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14):
    prev_close = close.shift(1)
    tr = pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()],
        axis=1,
    ).max(axis=1)
    atr = wilder_rma(tr, period)

    up_move = high.diff()
    down_move = -low.diff()
    plus_dm = pd.Series(np.where((up_move > down_move) & (up_move > 0), up_move, 0.0), index=high.index)
    minus_dm = pd.Series(np.where((down_move > up_move) & (down_move > 0), down_move, 0.0), index=high.index)
    plus_di = 100.0 * (wilder_rma(plus_dm, period) / atr.replace(0.0, np.nan))
    minus_di = 100.0 * (wilder_rma(minus_dm, period) / atr.replace(0.0, np.nan))
    dx = 100.0 * ((plus_di - minus_di).abs() / (plus_di + minus_di).replace(0.0, np.nan))
    adx = wilder_rma(dx, period)
    return atr, adx, plus_di, minus_di


def calc_ichimoku(high: pd.Series, low: pd.Series):
    conv = (high.rolling(9).max() + low.rolling(9).min()) / 2.0
    base = (high.rolling(26).max() + low.rolling(26).min()) / 2.0
    span_a = ((conv + base) / 2.0).shift(26)
    span_b = ((high.rolling(52).max() + low.rolling(52).min()) / 2.0).shift(26)
    return conv, base, span_a, span_b


def calc_rolling_vwap(df: pd.DataFrame, period: int = 20) -> pd.Series:
    typical = (df["High"] + df["Low"] + df["Close"]) / 3.0
    pv = (typical * df["Volume"]).rolling(period).sum()
    vol_sum = df["Volume"].rolling(period).sum().replace(0.0, np.nan)
    return pv / vol_sum


def calc_obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    direction = np.sign(close.diff().fillna(0.0))
    return (direction * volume).cumsum()


def calc_volume_profile_poc(df: pd.DataFrame, lookback: int = 120, bins: int = 24) -> Dict[str, Optional[float]]:
    sub = df.tail(lookback)
    if sub.empty or sub["Volume"].sum() <= 0:
        return {"poc": None, "vah": None, "val": None}
    lo = float(sub["Low"].min())
    hi = float(sub["High"].max())
    if hi <= lo:
        return {"poc": float(sub["Close"].iloc[-1]), "vah": hi, "val": lo}
    edges = np.linspace(lo, hi, bins + 1)
    typical = ((sub["High"] + sub["Low"] + sub["Close"]) / 3.0).to_numpy(dtype=float)
    vols = sub["Volume"].to_numpy(dtype=float)
    hist, _ = np.histogram(typical, bins=edges, weights=vols)
    poc_idx = int(np.argmax(hist))
    poc_price = float((edges[poc_idx] + edges[poc_idx + 1]) / 2.0)

    total_vol = float(np.sum(hist))
    target_vol = total_vol * 0.70
    acc = float(hist[poc_idx])
    left_i = poc_idx
    right_i = poc_idx
    while acc < target_vol and (left_i > 0 or right_i < bins - 1):
        left_v = hist[left_i - 1] if left_i > 0 else -1.0
        right_v = hist[right_i + 1] if right_i < bins - 1 else -1.0
        if right_v >= left_v:
            right_i += 1
            acc += float(hist[right_i])
        else:
            left_i -= 1
            acc += float(hist[left_i])
    return {"poc": poc_price, "val": float(edges[left_i]), "vah": float(edges[right_i + 1])}


def calc_fibonacci_levels(df: pd.DataFrame, lookback: int = 120) -> Dict:
    sub = df.tail(lookback)
    hi = float(sub["High"].max())
    lo = float(sub["Low"].min())
    price = float(sub["Close"].iloc[-1])
    diff = hi - lo
    if diff <= 0:
        return {"hi": hi, "lo": lo, "f382": price, "f500": price, "f618": price, "zone": "변동폭 미미"}
    f382 = hi - diff * 0.382
    f500 = hi - diff * 0.500
    f618 = hi - diff * 0.618
    if price >= hi * 0.96:
        zone = "전고점 돌파·상단 강세 구간"
    elif price >= f382:
        zone = "강세 얕은 조정 (0~38.2%)"
    elif price >= f500:
        zone = "황금 눌림목 구간 (38.2~50%)"
    elif price >= f618:
        zone = "깊은 지지 시험 (50~61.8%)"
    else:
        zone = "61.8% 이탈 (약세·바닥 탐색)"
    return {"hi": hi, "lo": lo, "f382": f382, "f500": f500, "f618": f618, "zone": zone}


def detect_breakout_status(df: pd.DataFrame, vol_ratio: float) -> str:
    if len(df) < 25:
        return "데이터 축적 중"
    cur = df.iloc[-1]
    c = float(cur["Close"])
    h = float(cur["High"])
    prev_hi20 = float(df["High"].iloc[-21:-1].max())
    prev_hi60 = float(df["High"].iloc[-61:-1].max()) if len(df) >= 62 else prev_hi20

    if c > prev_hi60 and vol_ratio >= 1.3:
        return "🔥 60일 신고가 거래량 돌파 (강한 주도)"
    if c > prev_hi20 and vol_ratio >= 1.25:
        return "🟢 20일 박스권 거래량 돌파"
    if h > prev_hi20 and c <= prev_hi20:
        return "🟠 20일 전고점 윗꼬리 저항 (가짜 돌파 경계)"
    if c >= prev_hi20 * 0.97:
        return "🟡 20일 전고점 돌파 직전 (매물 소화 중)"
    return "박스권 내부 흐름"


@st.cache_data(ttl=600, show_spinner=False)
def get_benchmark_returns(market: str) -> Tuple[str, float, float]:
    bench_map = {
        "US": ("S&P500", "^GSPC", "INDEX"),
        "KR": ("코스피", "^KS11", "INDEX"),
        "COIN": ("비트코인", "KRW-BTC", "COIN"),
        "JP": ("S&P500", "^GSPC", "INDEX"),
        "INDEX": ("S&P500", "^GSPC", "INDEX"),
    }
    b_name, b_sym, b_mkt = bench_map.get(market, ("S&P500", "^GSPC", "INDEX"))
    df_b = fetch_ohlcv_daily(b_sym, b_mkt)
    if df_b.empty or len(df_b) < 22:
        return b_name, 0.0, 0.0
    c = float(df_b["Close"].iloc[-1])
    c20 = float(df_b["Close"].iloc[-21])
    c60 = float(df_b["Close"].iloc[-61]) if len(df_b) >= 61 else c20
    r20 = ((c / c20) - 1.0) * 100.0 if c20 > 0 else 0.0
    r60 = ((c / c60) - 1.0) * 100.0 if c60 > 0 else 0.0
    return b_name, r20, r60


def detect_rsi_divergence(close: pd.Series, rsi: pd.Series, lookback: int = 55) -> str:
    sub_c = close.tail(lookback).to_numpy(dtype=float)
    sub_r = rsi.tail(lookback).to_numpy(dtype=float)
    n = len(sub_c)
    if n < 20:
        return "없음"

    lows, highs = [], []
    for i in range(3, n - 3):
        if np.isnan(sub_r[i]):
            continue
        if sub_c[i] <= np.min(sub_c[i - 3 : i + 4]):
            lows.append(i)
        if sub_c[i] >= np.max(sub_c[i - 3 : i + 4]):
            highs.append(i)

    if len(lows) >= 2:
        i1, i2 = lows[-2], lows[-1]
        if (i2 - i1) >= 5 and sub_c[i2] < sub_c[i1] * 0.995 and sub_r[i2] > sub_r[i1] + 2.5:
            return "상승 다이버전스 (바닥 반전 신호)"
    if len(highs) >= 2:
        i1, i2 = highs[-2], highs[-1]
        if (i2 - i1) >= 5 and sub_c[i2] > sub_c[i1] * 1.005 and sub_r[i2] < sub_r[i1] - 2.5:
            return "하락 다이버전스 (고점 피로 경고)"
    return "없음"


def detect_candle_pattern(df: pd.DataFrame, vol_ratio: float) -> Tuple[str, float]:
    if len(df) < 3:
        return "특이 패턴 없음", 0.0
    cur = df.iloc[-1]
    prev = df.iloc[-2]
    o, h, l, c = float(cur["Open"]), float(cur["High"]), float(cur["Low"]), float(cur["Close"])
    po, pc = float(prev["Open"]), float(prev["Close"])
    rng = max(h - l, 1e-9)
    body = abs(c - o)
    upper_wick = h - max(o, c)
    lower_wick = min(o, c) - l
    upper_wick_ratio = upper_wick / rng
    pct_chg = ((c / pc) - 1.0) * 100.0 if pc > 0 else 0.0

    if c > o and po > pc and c >= po and o <= pc and body > abs(po - pc) * 1.05:
        return "🟢 상승 장악형 (강한 반전 매수세)", upper_wick_ratio
    if c < o and po < pc and o >= pc and c <= po and body > abs(po - pc) * 1.05:
        return "🔴 하락 장악형 (단기 차익·매도 압력)", upper_wick_ratio
    if lower_wick >= body * 2.0 and upper_wick <= body * 0.6 and lower_wick / rng >= 0.55:
        return "🟢 망치형·긴 아래꼬리 (저가 매수 유입)", upper_wick_ratio
    if upper_wick >= body * 2.0 and lower_wick <= body * 0.6 and upper_wick / rng >= 0.55:
        return "🟠 유성형·긴 윗꼬리 (고점 매물 저항)", upper_wick_ratio
    if c > o and (body / rng) >= 0.72 and pct_chg >= 3.0 and vol_ratio >= 1.3:
        return "🔥 거래량 동반 장대양봉 (강한 돌파)", upper_wick_ratio
    if c < o and (body / rng) >= 0.72 and pct_chg <= -3.0 and vol_ratio >= 1.3:
        return "⚠️ 거래량 동반 장대음봉 (투매 주의)", upper_wick_ratio
    if (body / rng) <= 0.12:
        return "🟡 도지 캔들 (힘겨루기·변곡 경계)", upper_wick_ratio
    return "일반 캔들", upper_wick_ratio


def compute_session_progress_ratio(last_bar_date: dt.date, market: str) -> Tuple[float, bool]:
    now_utc = dt.datetime.now(dt.timezone.utc)
    now_kst = now_utc + dt.timedelta(hours=9)

    if market == "COIN":
        if last_bar_date != now_kst.date():
            return 1.0, False
        start_kst = now_kst.replace(hour=9, minute=0, second=0, microsecond=0)
        if now_kst < start_kst:
            start_kst -= dt.timedelta(days=1)
        elapsed_min = (now_kst - start_kst).total_seconds() / 60.0
        return max(0.01, min(1.0, elapsed_min / 1440.0)), True

    if market in ("KR", "JP"):
        if last_bar_date != now_kst.date():
            return 1.0, False
        open_t = now_kst.replace(hour=9, minute=0, second=0, microsecond=0)
        close_t = now_kst.replace(hour=15, minute=30, second=0, microsecond=0)
        if now_kst < open_t or now_kst >= close_t:
            return 1.0, False
        elapsed = (now_kst - open_t).total_seconds() / 60.0
        return max(0.01, min(1.0, elapsed / 390.0)), True

    year = now_utc.year
    mar1 = dt.datetime(year, 3, 1, tzinfo=dt.timezone.utc)
    dst_start = mar1 + dt.timedelta(days=(6 - mar1.weekday()) % 7 + 7, hours=7)
    nov1 = dt.datetime(year, 11, 1, tzinfo=dt.timezone.utc)
    dst_end = nov1 + dt.timedelta(days=(6 - nov1.weekday()) % 7, hours=6)
    et_offset = -4 if (dst_start <= now_utc < dst_end) else -5
    now_et = now_utc + dt.timedelta(hours=et_offset)
    if last_bar_date != now_et.date():
        return 1.0, False
    open_et = now_et.replace(hour=9, minute=30, second=0, microsecond=0)
    close_et = now_et.replace(hour=16, minute=0, second=0, microsecond=0)
    if now_et < open_et or now_et >= close_et:
        return 1.0, False
    elapsed = (now_et - open_et).total_seconds() / 60.0
    return max(0.01, min(1.0, elapsed / 390.0)), True


def enrich_indicators(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    close = out["Close"]
    for w in (5, 10, 20, 60, 120, 200):
        out[f"MA{w}"] = close.rolling(w).mean()
    out["RSI"] = calc_rsi(close, 14)
    out["StochK"], out["StochD"] = calc_stoch_rsi(out["RSI"], 14, 3, 3)
    out["MACD"], out["MACD_SIG"], out["MACD_HIST"] = calc_macd(close, 12, 26, 9)
    out["BB_MID"], out["BB_UP"], out["BB_LOW"], out["BB_BW"] = calc_bollinger(close, 20, 2.0)
    out["ATR"], out["ADX"], out["PLUS_DI"], out["MINUS_DI"] = calc_atr_adx(
        out["High"], out["Low"], close, 14
    )
    out["ICHI_CONV"], out["ICHI_BASE"], out["ICHI_A"], out["ICHI_B"] = calc_ichimoku(
        out["High"], out["Low"]
    )
    out["VWAP20"] = calc_rolling_vwap(out, 20)
    out["OBV"] = calc_obv(close, out["Volume"])
    out["OBV_MA20"] = out["OBV"].rolling(20).mean()
    out["VOL_MA20"] = out["Volume"].rolling(20).mean()
    return out


# ==============================================================================
# 6. 단타 · 스윙 · 장투 3단 정밀 진단 엔진 + 궁합 태그
# ==============================================================================
def score_verdict(score: int, is_overheated: bool = False) -> Tuple[str, str]:
    if is_overheated and score >= 60:
        return "🟠 단기 과열·눌림 대기", "warn"
    if score >= 75:
        return "🟢 적극 진입 검토", "good"
    if score >= 60:
        return "🟢 분할 진입 양호", "good"
    if score >= 45:
        return "🟡 관망·눌림목 대기", "warn"
    return "🔴 추세 약화·진입 보류", "danger"


def calc_stock_personality(symbol: str, market: str, atr_pct: float) -> Tuple[str, str]:
    if symbol in LEVERAGE_MAP or atr_pct >= 5.2:
        return "🔥 초고변동 · 단타/소액 스윙형", "warn"
    if market == "COIN" or atr_pct >= 3.2:
        return "⚡ 고변동 성장 · 단타/스윙 적합", "info"
    if atr_pct >= 1.7:
        return "🌊 균형 추세 · 스윙/장투 겸용", "good"
    return "🐢 저변동 안정 · 장투 분할형", "good"


def analyze_stock_trio(
    df_raw: pd.DataFrame,
    market: str = "US",
    symbol: str = "",
    include_rs: bool = True,
) -> Optional[Dict]:
    if df_raw is None or len(df_raw) < 25:
        return None

    df = enrich_indicators(df_raw)
    cur = df.iloc[-1]
    prev = df.iloc[-2]
    price = float(cur["Close"])
    prev_close = float(prev["Close"])
    chg_1d = ((price / prev_close) - 1.0) * 100.0 if prev_close > 0 else 0.0
    chg_5d = (
        ((price / float(df["Close"].iloc[-6])) - 1.0) * 100.0
        if len(df) >= 6 and float(df["Close"].iloc[-6]) > 0
        else 0.0
    )
    ret_20d = (
        ((price / float(df["Close"].iloc[-21])) - 1.0) * 100.0
        if len(df) >= 21 and float(df["Close"].iloc[-21]) > 0
        else 0.0
    )
    ret_60d = (
        ((price / float(df["Close"].iloc[-61])) - 1.0) * 100.0
        if len(df) >= 61 and float(df["Close"].iloc[-61]) > 0
        else ret_20d
    )

    def safe_f(val, default=np.nan) -> float:
        try:
            f = float(val)
            return default if (math.isnan(f) or math.isinf(f)) else f
        except Exception:
            return default

    ma5 = safe_f(cur["MA5"], price)
    ma10 = safe_f(cur["MA10"], price)
    ma20 = safe_f(cur["MA20"], price)
    ma60 = safe_f(cur["MA60"], ma20)
    ma120 = safe_f(cur["MA120"], ma60)
    ma200 = safe_f(cur["MA200"], ma120)
    rsi = safe_f(cur["RSI"], 50.0)
    stoch_k = safe_f(cur["StochK"], 50.0)
    stoch_d = safe_f(cur["StochD"], 50.0)
    macd = safe_f(cur["MACD"], 0.0)
    macd_sig = safe_f(cur["MACD_SIG"], 0.0)
    macd_hist = safe_f(cur["MACD_HIST"], 0.0)
    prev_macd_hist = safe_f(prev["MACD_HIST"], 0.0)
    bb_up = safe_f(cur["BB_UP"], price * 1.05)
    bb_low = safe_f(cur["BB_LOW"], price * 0.95)
    bb_bw = safe_f(cur["BB_BW"], 10.0)
    atr = safe_f(cur["ATR"], price * 0.025)
    atr_pct = (atr / price) * 100.0 if price > 0 else 2.5
    adx = safe_f(cur["ADX"], 20.0)
    plus_di = safe_f(cur["PLUS_DI"], 20.0)
    minus_di = safe_f(cur["MINUS_DI"], 20.0)
    vwap20 = safe_f(cur["VWAP20"], ma20)
    obv_now = safe_f(cur["OBV"], 0.0)
    obv_ma20 = safe_f(cur["OBV_MA20"], 0.0)

    disparity_5 = ((price / ma5) - 1.0) * 100.0 if ma5 > 0 else 0.0
    disparity_20 = ((price / ma20) - 1.0) * 100.0 if ma20 > 0 else 0.0
    ma20_prev5 = safe_f(df["MA20"].iloc[-6], ma20) if len(df) >= 6 else ma20
    ma20_slope = ((ma20 / ma20_prev5) - 1.0) * 100.0 if ma20_prev5 > 0 else 0.0

    above_20_days = 0
    for i in range(len(df) - 1, -1, -1):
        c_i = safe_f(df["Close"].iloc[i], 0.0)
        m_i = safe_f(df["MA20"].iloc[i], np.nan)
        if math.isnan(m_i) or c_i < m_i:
            break
        above_20_days += 1

    vol_ma20 = safe_f(cur["VOL_MA20"], 0.0)
    raw_vol = safe_f(cur["Volume"], 0.0)
    prog_ratio, is_intraday = compute_session_progress_ratio(df.index[-1].date(), market)
    if is_intraday and prog_ratio < 0.12 and len(df) >= 3:
        prev_vol = safe_f(prev["Volume"], 0.0)
        prev_vma = safe_f(prev["VOL_MA20"], vol_ma20)
        vol_ratio = (prev_vol / prev_vma) if prev_vma > 0 else 1.0
        vol_note = "장 초반(전일 완성봉 기준)"
    elif is_intraday and prog_ratio < 0.98:
        adj_vol = raw_vol / prog_ratio
        vol_ratio = (adj_vol / vol_ma20) if vol_ma20 > 0 else 1.0
        vol_note = f"장중 환산({int(prog_ratio * 100)}% 경과)"
    else:
        vol_ratio = (raw_vol / vol_ma20) if vol_ma20 > 0 else 1.0
        vol_note = "완성봉 기준"

    # 시장 대비 상대강도(RS)
    bench_name, b_r20, b_r60 = get_benchmark_returns(market) if include_rs else ("시장", 0.0, 0.0)
    rs_20d = ret_20d - b_r20
    rs_60d = ret_60d - b_r60
    if rs_20d >= 5.0 and rs_60d >= 5.0:
        rs_label, rs_tone = f"🔥 {bench_name} 압도 (주도주)", "good"
    elif rs_20d >= 1.0:
        rs_label, rs_tone = f"🟢 {bench_name} 대비 강세", "good"
    elif rs_20d <= -5.0:
        rs_label, rs_tone = f"🔴 {bench_name} 대비 약세", "danger"
    else:
        rs_label, rs_tone = f"🟡 {bench_name}와 유사 흐름", "warn"

    # 주봉 대추세 검증
    df_w = resample_ohlcv(df_raw, "W")
    weekly_state = "데이터 부족"
    weekly_bull, weekly_base = False, False
    if len(df_w) >= 22:
        w_ma10 = float(df_w["Close"].rolling(10).mean().iloc[-1])
        w_ma20 = float(df_w["Close"].rolling(20).mean().iloc[-1])
        w_close = float(df_w["Close"].iloc[-1])
        w_ma20_prev = float(df_w["Close"].rolling(20).mean().iloc[-3])
        if w_close > w_ma20 and w_ma10 >= w_ma20 * 0.98 and w_ma20 >= w_ma20_prev * 0.995:
            weekly_state = "주봉 상승 추세"
            weekly_bull = True
        elif w_close > w_ma10 and w_close >= w_ma20 * 0.95:
            weekly_state = "주봉 바닥 다지기·전환 시도"
            weekly_base = True
        else:
            weekly_state = "주봉 하락·조정 추세"

    # 일목균형표 구름대
    span_a = safe_f(cur["ICHI_A"], np.nan)
    span_b = safe_f(cur["ICHI_B"], np.nan)
    if not math.isnan(span_a) and not math.isnan(span_b):
        cloud_top, cloud_bot = max(span_a, span_b), min(span_a, span_b)
        if price > cloud_top:
            cloud_state = "구름대 위 (강세 지지)"
        elif price < cloud_bot:
            cloud_state = "구름대 아래 (매물 저항)"
        else:
            cloud_state = "구름대 내부 (돌파 시험)"
    else:
        cloud_state = "구름대 계산 중"

    vp = calc_volume_profile_poc(df_raw, lookback=120, bins=24)
    poc = vp["poc"]
    fib = calc_fibonacci_levels(df_raw, lookback=120)
    breakout_status = detect_breakout_status(df_raw, vol_ratio)

    bw_series = df["BB_BW"].dropna().tail(120)
    is_squeeze = False
    if len(bw_series) >= 30:
        q20 = float(np.percentile(bw_series.to_numpy(dtype=float), 20))
        is_squeeze = bb_bw <= q20

    look_52w = df.tail(252)
    high_52w = float(look_52w["High"].max())
    low_52w = float(look_52w["Low"].min())
    dd_52w = ((price / high_52w) - 1.0) * 100.0 if high_52w > 0 else 0.0

    divergence = detect_rsi_divergence(df["Close"], df["RSI"], lookback=55)
    candle_pat, upper_wick_ratio = detect_candle_pattern(df, vol_ratio)

    overheat_limit = max(8.0, min(22.0, atr_pct * 3.2))
    is_overheated = (disparity_20 > overheat_limit) or (rsi >= 74.0)
    short_overheat_limit = max(4.0, atr_pct * 1.9)
    is_short_overheated = (disparity_5 > short_overheat_limit) or (rsi >= 76.0)

    # ------------------------------------------------------------------
    # ① ⚡ 단타 점수 (1~5일 · 종가배팅 · 100점 = 5 x 20)
    # ------------------------------------------------------------------
    d_line = 0
    if price > ma5:
        d_line += 6
    if price > ma10:
        d_line += 5
    if ma5 > ma10:
        d_line += 4
    if price >= vwap20:
        d_line += 5

    d_vol = 4
    if vol_ratio >= 1.8 and chg_1d > 0:
        d_vol += 9
    elif vol_ratio >= 1.3 and chg_1d > 0:
        d_vol += 6
    elif vol_ratio >= 1.4 and chg_1d < -1.5:
        d_vol -= 4
    if obv_now > obv_ma20:
        d_vol += 4
    if any(k in candle_pat for k in ("장대양봉", "상승 장악", "망치형")):
        d_vol += 4
    elif any(k in candle_pat for k in ("장대음봉", "하락 장악", "유성형")):
        d_vol -= 4
    d_vol = max(0, min(20, d_vol))

    d_mom = 4
    if stoch_k > stoch_d and stoch_k < 82:
        d_mom += 7
    elif stoch_k <= 22:
        d_mom += 5
    if 48 <= rsi <= 68:
        d_mom += 5
    elif 30 <= rsi < 48 and chg_1d > 0:
        d_mom += 4
    elif rsi >= 76:
        d_mom -= 4
    if macd_hist > prev_macd_hist:
        d_mom += 4
    d_mom = max(0, min(20, d_mom))

    d_brk = 5
    if "거래량 돌파" in breakout_status:
        d_brk += 9
    elif "돌파 직전" in breakout_status:
        d_brk += 5
    elif "가짜 돌파" in breakout_status:
        d_brk -= 5
    if is_squeeze:
        d_brk += 4
    if rs_20d >= 2.5:
        d_brk += 3
    elif rs_20d <= -4.0:
        d_brk -= 3
    d_brk = max(0, min(20, d_brk))

    d_risk = 12
    if is_short_overheated:
        d_risk -= 7
    elif -1.5 <= disparity_5 <= atr_pct * 1.1:
        d_risk += 4
    if upper_wick_ratio >= 0.45:
        d_risk -= 4
    if adx >= 20 and plus_di > minus_di:
        d_risk += 3
    elif adx >= 20 and minus_di > plus_di:
        d_risk -= 3
    if price <= bb_low * 1.015 and chg_1d > 0:
        d_risk += 3
    d_risk = max(0, min(20, d_risk))

    short_score = int(max(0, min(100, d_line + d_vol + d_mom + d_brk + d_risk)))
    short_verdict, short_tone = score_verdict(short_score, is_overheated=is_short_overheated)

    # ------------------------------------------------------------------
    # ② 🌊 스윙 점수 (100점 = 5 x 20)
    # ------------------------------------------------------------------
    s_trend = 0
    if price > ma20:
        s_trend += 8
    if ma20_slope > 0:
        s_trend += 4
    if ma5 > ma10 and ma10 >= ma20 * 0.995:
        s_trend += 5
    if 1 <= above_20_days <= 15:
        s_trend += 3
    elif above_20_days > 15:
        s_trend += 2

    s_macro = 10
    if weekly_bull:
        s_macro = 14
    elif weekly_base:
        s_macro = 11
    elif weekly_state.startswith("주봉 하락"):
        s_macro = 4
    if cloud_state.startswith("구름대 위"):
        s_macro += 4
    elif cloud_state.startswith("구름대 내부"):
        s_macro += 2
    elif cloud_state.startswith("구름대 아래"):
        s_macro -= 3
    if rs_20d >= 3.0:
        s_macro += 2
    elif rs_20d <= -5.0:
        s_macro -= 2
    s_macro = max(0, min(20, s_macro))

    s_mom = 6
    if macd > macd_sig:
        s_mom += 5
    if macd_hist > prev_macd_hist:
        s_mom += 3
    if 45 <= rsi <= 66:
        s_mom += 4
    elif 35 <= rsi < 45 and stoch_k > 25:
        s_mom += 3
    elif rsi > 72:
        s_mom -= 4
    if "상승 다이버전스" in divergence:
        s_mom += 4
    elif "하락 다이버전스" in divergence:
        s_mom -= 5
    s_mom = max(0, min(20, s_mom))

    s_flow = 8
    if price >= vwap20:
        s_flow += 4
    else:
        s_flow -= 2
    if obv_now > obv_ma20:
        s_flow += 4
    else:
        s_flow -= 2
    if vol_ratio >= 1.4 and chg_1d > 0:
        s_flow += 4
    elif vol_ratio >= 1.5 and chg_1d < -1.5:
        s_flow -= 5
    if poc and price >= poc * 0.99:
        s_flow += 2
    if "가짜 돌파" in breakout_status:
        s_flow -= 3
    elif "거래량 돌파" in breakout_status:
        s_flow += 2
    s_flow = max(0, min(20, s_flow))

    s_risk = 13
    if is_overheated:
        s_risk -= 8
    elif 0.0 <= disparity_20 <= atr_pct * 1.8:
        s_risk += 4
    if adx < 18:
        s_risk -= 3
    elif adx >= 22 and plus_di > minus_di:
        s_risk += 3
    elif adx >= 22 and minus_di > plus_di:
        s_risk -= 4
    if is_squeeze and price >= ma20:
        s_risk += 2
    s_risk = max(0, min(20, s_risk))

    swing_score = int(max(0, min(100, s_trend + s_macro + s_mom + s_flow + s_risk)))
    swing_verdict, swing_tone = score_verdict(swing_score, is_overheated=is_overheated)

    # ------------------------------------------------------------------
    # ③ 🐢 장투 점수 (100점 = 5 x 20)
    # ------------------------------------------------------------------
    l_struct = 8
    if price > ma200:
        l_struct += 7
    if ma60 > ma200:
        l_struct += 5
    elif price < ma200 * 0.85:
        l_struct -= 3
    l_struct = max(0, min(20, l_struct))

    if -30.0 <= dd_52w <= -10.0:
        l_val = 18
    elif -10.0 < dd_52w <= -3.0:
        l_val = 15
    elif -45.0 <= dd_52w < -30.0:
        l_val = 14
    elif dd_52w > -3.0:
        l_val = 9
    else:
        l_val = 8

    l_support = 16 if weekly_bull else (15 if weekly_base else 7)
    if poc and abs((price / poc) - 1.0) <= 0.06:
        l_support = min(20, l_support + 4)
    elif "황금 눌림목" in fib["zone"]:
        l_support = min(20, l_support + 3)

    l_flow = 10
    if obv_now > obv_ma20:
        l_flow += 5
    if price >= vwap20 * 0.97:
        l_flow += 3
    if rs_60d >= 0:
        l_flow += 2
    if "상승 다이버전스" in divergence:
        l_flow += 3
    elif "하락 다이버전스" in divergence:
        l_flow -= 4
    l_flow = max(0, min(20, l_flow))

    if 32 <= rsi <= 52:
        l_timing = 18
    elif 52 < rsi <= 64:
        l_timing = 14
    elif rsi < 32:
        l_timing = 16
    elif rsi > 70:
        l_timing = 6
    else:
        l_timing = 11

    long_score = int(max(0, min(100, l_struct + l_val + l_support + l_flow + l_timing)))
    long_verdict, long_tone = score_verdict(long_score, is_overheated=(rsi >= 75))

    # ------------------------------------------------------------------
    # 가격 전략 (단타 / 스윙 / 장투)
    # ------------------------------------------------------------------
    recent_high_20 = float(df["High"].tail(20).max())
    recent_high_60 = float(df["High"].tail(60).max())
    recent_low_20 = float(df["Low"].tail(20).min())

    # 단타 가격대 (타이트한 손절 · 짧은 파동)
    short_entry1 = min(price, ma5) if is_short_overheated else price
    short_entry2 = min(ma5, ma10, short_entry1 - 0.7 * atr)
    if short_entry2 >= short_entry1 * 0.995:
        short_entry2 = short_entry1 - 0.7 * atr
    short_stop = short_entry1 - max(price * 0.02, 1.15 * atr)
    short_target = max(short_entry1 + 1.8 * atr, bb_up if bb_up > short_entry1 * 1.015 else short_entry1 + 1.8 * atr)
    short_rr = (short_target - short_entry1) / max(short_entry1 - short_stop, 1e-9)

    # 스윙 가격대
    swing_entry1 = min(price, max(ma20, price - 0.5 * atr)) if is_overheated else price
    swing_entry2 = min(ma20, price - 1.2 * atr)
    if poc and poc < price and poc > swing_entry2 * 0.95:
        swing_entry2 = max(swing_entry2, poc)
    swing_stop = max(recent_low_20 * 0.99, min(ma20, price) - 1.8 * atr)
    if swing_stop >= swing_entry1 * 0.985:
        swing_stop = swing_entry1 - 1.6 * atr
    swing_target = max(recent_high_20, bb_up, swing_entry1 + 2.5 * atr)
    swing_rr = (swing_target - swing_entry1) / max(swing_entry1 - swing_stop, 1e-9)

    # 장투 가격대
    long_entry1 = min(price, ma20 if price > ma20 * 1.04 else price)
    long_entry2 = min(ma60, price - 2.2 * atr)
    if ma200 < price and ma200 > long_entry2 * 0.88:
        long_entry2 = (long_entry2 + ma200) / 2.0
    long_stop = min(ma120, ma200, long_entry2) * 0.94
    long_target = max(recent_high_60, high_52w * 0.97, long_entry1 * 1.18)
    long_rr = (long_target - long_entry1) / max(long_entry1 - long_stop, 1e-9)

    # 한 줄 요약
    if is_short_overheated:
        short_summary = f"5일선 대비 {disparity_5:+.1f}% 급등 과열. 5일선({fmt_price(ma5, market)}) 눌림 시 짧게 대응."
    elif short_score >= 70:
        short_summary = f"5·10일선·VWAP 돌파 및 수급({vol_ratio:.1f}x) 집중. 1~5일 짧은 파동·종가배팅 유리."
    elif short_score >= 50:
        short_summary = f"초단기 탄력 중립(StochRSI {stoch_k:.0f}). 거래량 1.3배 이상 붙을 때 돌파 대응."
    else:
        short_summary = f"5일선({fmt_price(ma5, market)}) 하회·단기 약세. 당일 단타 진입 비추천."

    if is_overheated:
        swing_summary = f"20일선 대비 {disparity_20:+.1f}% 이격 과열. 추격보다 {fmt_price(swing_entry2, market)} 눌림 대기 유리."
    elif swing_score >= 70:
        swing_summary = f"20일선 위 {above_20_days}일 안착 · {rs_label}. 수급·추세 동반 분할 진입 구간."
    elif swing_score >= 50:
        swing_summary = f"{cloud_state} · {breakout_status}. 지지 확인 후 분할 접근 권장."
    else:
        swing_summary = f"단기 추세 약세({weekly_state}). 20일선({fmt_price(ma20, market)}) 회복 전 보수적 관망."

    if long_score >= 70:
        long_summary = f"52주 고점 대비 {dd_52w:+.1f}% · {fib['zone']}. {fmt_price(long_entry1, market)}~{fmt_price(long_entry2, market)} 분할 매집 구간."
    elif long_score >= 50:
        long_summary = f"200일선({fmt_price(ma200, market)}) 기준 중립. 급하게 모으기보다 조정 시 분할 접근 권장."
    else:
        long_summary = "장기 추세·수급 방어력 약화. 주봉 전환 및 바닥 확인 후 천천히 검토."

    # 1줄 최적 전략 추천
    scores_list = [("⚡ 단타(1~5일)", short_score), ("🌊 스윙", swing_score), ("🐢 장투", long_score)]
    best_name, best_val = max(scores_list, key=lambda x: x[1])
    if best_val < 50:
        best_strategy = f"🛑 전 전략 관망 권장 (최고 {best_name} {best_val}점 · 추세 회복 대기)"
        best_tone = "danger"
    elif is_overheated and long_score < 60:
        best_strategy = f"🟠 단기 과열 경계 · 추격 금지 ({best_name} {best_val}점이나 눌림 대기 유리)"
        best_tone = "warn"
    else:
        best_strategy = f"🎯 현재 최적 전략: {best_name} 유리 ({best_val}점) · 단타 {short_score} / 스윙 {swing_score} / 장투 {long_score}"
        best_tone = "good" if best_val >= 65 else "warn"

    pers_tag, pers_tone = calc_stock_personality(symbol, market, atr_pct)

    return {
        "df": df,
        "price": price,
        "prev_close": prev_close,
        "chg_1d": chg_1d,
        "chg_5d": chg_5d,
        "ret_20d": ret_20d,
        "ma5": ma5,
        "ma10": ma10,
        "ma20": ma20,
        "ma60": ma60,
        "ma120": ma120,
        "ma200": ma200,
        "disparity_5": disparity_5,
        "disparity_20": disparity_20,
        "ma20_slope": ma20_slope,
        "above_20_days": above_20_days,
        "rsi": rsi,
        "stoch_k": stoch_k,
        "stoch_d": stoch_d,
        "macd": macd,
        "macd_sig": macd_sig,
        "macd_hist": macd_hist,
        "bb_up": bb_up,
        "bb_low": bb_low,
        "bb_bw": bb_bw,
        "is_squeeze": is_squeeze,
        "atr": atr,
        "atr_pct": atr_pct,
        "adx": adx,
        "plus_di": plus_di,
        "minus_di": minus_di,
        "vwap20": vwap20,
        "obv_bull": obv_now > obv_ma20,
        "poc": poc,
        "vah": vp["vah"],
        "val": vp["val"],
        "fib": fib,
        "breakout_status": breakout_status,
        "bench_name": bench_name,
        "rs_20d": rs_20d,
        "rs_60d": rs_60d,
        "rs_label": rs_label,
        "rs_tone": rs_tone,
        "cloud_state": cloud_state,
        "weekly_state": weekly_state,
        "weekly_bull": weekly_bull,
        "weekly_base": weekly_base,
        "vol_ratio": vol_ratio,
        "vol_note": vol_note,
        "high_52w": high_52w,
        "low_52w": low_52w,
        "dd_52w": dd_52w,
        "divergence": divergence,
        "candle_pattern": candle_pat,
        "is_overheated": is_overheated,
        "overheat_limit": overheat_limit,
        "personality_tag": pers_tag,
        "personality_tone": pers_tone,
        "best_strategy": best_strategy,
        "best_tone": best_tone,
        "short": {
            "score": short_score,
            "verdict": short_verdict,
            "tone": short_tone,
            "summary": short_summary,
            "breakdown": {
                "5·10·VWAP": d_line,
                "수급·캔들": d_vol,
                "초단기 탄력": d_mom,
                "돌파·스퀴즈": d_brk,
                "과열·손익": d_risk,
            },
            "entry1": short_entry1,
            "entry2": short_entry2,
            "target": short_target,
            "stop": short_stop,
            "rr": short_rr,
        },
        "swing": {
            "score": swing_score,
            "verdict": swing_verdict,
            "tone": swing_tone,
            "summary": swing_summary,
            "breakdown": {
                "추세·20일선": s_trend,
                "주봉·구름·RS": s_macro,
                "모멘텀·RSI": s_mom,
                "수급·VWAP": s_flow,
                "변동성·과열": s_risk,
            },
            "entry1": swing_entry1,
            "entry2": swing_entry2,
            "target": swing_target,
            "stop": swing_stop,
            "rr": swing_rr,
        },
        "long": {
            "score": long_score,
            "verdict": long_verdict,
            "tone": long_tone,
            "summary": long_summary,
            "breakdown": {
                "200일 구조": l_struct,
                "52주 매력": l_val,
                "주봉·피보나치": l_support,
                "수급·OBV": l_flow,
                "분할 타이밍": l_timing,
            },
            "entry1": long_entry1,
            "entry2": long_entry2,
            "target": long_target,
            "stop": long_stop,
            "rr": long_rr,
        },
    }


def analyze_holding_position(avg_cost: float, res: Dict, market: str) -> Dict:
    price = res["price"]
    pnl_pct = ((price / avg_cost) - 1.0) * 100.0
    need_pct = ((avg_cost / price) - 1.0) * 100.0 if price > 0 else 0.0
    new_avg_1to1 = (avg_cost + price) / 2.0

    if pnl_pct < 0:
        if res["swing"]["score"] >= 60 and res["price"] >= res["ma20"]:
            action = "🟢 추세 전환 확인 · 분할 물타기 검토 가능"
            guide = (
                f"20일선 회복·수급 개선 구간입니다. 1:1 분할 추가 매수 시 예상 평단가는 "
                f"{fmt_price(new_avg_1to1, market)}이며, 반등 1차 저항선 {fmt_price(res['swing']['target'], market)} 부근에서 비중 축소를 검토하세요."
            )
        elif res["rsi"] <= 34 and "상승 다이버전스" in res["divergence"]:
            action = "🟡 과매도 반전 조짐 · 소액 분할만 검토"
            guide = (
                f"단기 과매도·반전 신호가 포착됐으나 20일선({fmt_price(res['ma20'], market)}) 안착 전까지는 "
                "소액만 분할 대응하고 이탈 시 추가 투입은 보류하세요."
            )
        else:
            action = "🚫 하락 추세 · 섣부른 물타기 금지"
            guide = (
                f"현재 본전까지 {need_pct:+.1f}% 상승이 필요합니다. 20일선({fmt_price(res['ma20'], market)}) 돌파와 "
                "거래량 회복이 확인되기 전에는 현금을 아끼는 편이 안전합니다."
            )
    else:
        protect_line = max(avg_cost * 1.005, res["swing"]["stop"])
        if res["is_overheated"] or res["rsi"] >= 72:
            action = "🟠 수익권 과열 · 일부 분할 익절 고려"
            guide = (
                f"수익률 {pnl_pct:+.1f}%로 단기 과열 구간입니다. 1차 목표 저항 {fmt_price(res['swing']['target'], market)} 부근에서 "
                f"일부 수익을 챙기고, 잔여 물량은 수익 보호선 {fmt_price(protect_line, market)} 이탈 시 정리 전략이 유리합니다."
            )
        else:
            action = "🟢 추세 보유 · 수익 보호선 관리"
            guide = (
                f"수익률 {pnl_pct:+.1f}%로 건강한 흐름입니다. 추세 보호선 {fmt_price(protect_line, market)}을 "
                f"지키는 동안 보유하며 1차 목표 {fmt_price(res['swing']['target'], market)}를 노려보세요."
            )

    return {
        "avg_cost": avg_cost,
        "pnl_pct": pnl_pct,
        "need_pct": need_pct,
        "new_avg_1to1": new_avg_1to1,
        "action": action,
        "guide": guide,
    }


# ==============================================================================
# 7. 글로벌 시황 · 자동 한글 번역 · 뉴스 & Hacker News
# ==============================================================================
@st.cache_data(ttl=86400, show_spinner=False)
def translate_en_to_ko(text: str) -> str:
    clean = (text or "").strip()
    if not clean or re.search(r"[가-힣]", clean):
        return clean
    try:
        resp = requests.get(
            "https://translate.googleapis.com/translate_a/single",
            params={"client": "gtx", "sl": "en", "tl": "ko", "dt": "t", "q": clean},
            headers=HEADERS,
            timeout=4,
        )
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, list) and data and isinstance(data[0], list):
                translated = "".join(str(seg[0]) for seg in data[0] if seg and seg[0])
                if translated.strip():
                    return translated.strip()
    except Exception:
        pass
    return clean


def translate_titles_batch(titles: List[str]) -> List[str]:
    if not titles:
        return []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        return list(ex.map(translate_en_to_ko, titles))


@st.cache_data(ttl=600, show_spinner=False)
def fetch_global_market_snapshot() -> Dict[str, Dict]:
    targets = [
        ("S&P 500", "^GSPC", "INDEX"),
        ("나스닥", "^IXIC", "INDEX"),
        ("반도체 SOX", "^SOX", "INDEX"),
        ("코스피", "^KS11", "INDEX"),
        ("코스닥", "^KQ11", "INDEX"),
        ("비트코인", "KRW-BTC", "COIN"),
        ("원/달러", "KRW=X", "INDEX"),
        ("공포 VIX", "^VIX", "INDEX"),
    ]

    def _one(item):
        name, sym, mkt = item
        df = fetch_ohlcv_daily(sym, mkt)
        if df.empty or len(df) < 2:
            return name, None
        c = float(df["Close"].iloc[-1])
        p = float(df["Close"].iloc[-2])
        p5 = float(df["Close"].iloc[-6]) if len(df) >= 6 else p
        ma20 = float(df["Close"].rolling(20).mean().iloc[-1]) if len(df) >= 20 else c
        return name, {
            "symbol": sym,
            "market": mkt,
            "price": c,
            "chg_1d": ((c / p) - 1.0) * 100.0 if p > 0 else 0.0,
            "chg_5d": ((c / p5) - 1.0) * 100.0 if p5 > 0 else 0.0,
            "above_ma20": c >= ma20,
        }

    out = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for name, data in ex.map(_one, targets):
            if data:
                out[name] = data
    return out


def evaluate_market_weather(snap: Dict[str, Dict], market: str) -> Tuple[str, str, str]:
    vix = snap.get("공포 VIX", {}).get("price", 18.0)
    sp_ok = snap.get("S&P 500", {}).get("above_ma20", True)
    nq_ok = snap.get("나스닥", {}).get("above_ma20", True)
    ks_ok = snap.get("코스피", {}).get("above_ma20", True)
    btc_ok = snap.get("비트코인", {}).get("above_ma20", True)

    if market == "COIN":
        if btc_ok and vix < 24:
            return "☀️ 코인 시장 맑음", "비트코인 20일선 위 유지 · 알트코인 수급 우호적", "good"
        if not btc_ok:
            return "⛈️ 코인 시장 주의", "비트코인 20일선 하회 · 알트 변동성·추격 주의", "danger"
        return "⛅ 코인 시장 흐림", "거시 변동성 확대 구간 · 분할 접근 권장", "warn"

    if market == "KR":
        if ks_ok and nq_ok and vix < 22:
            return "☀️ 국내·미장 동반 맑음", "코스피·나스닥 모두 20일선 위 안정 흐름", "good"
        if (not ks_ok) and (not nq_ok):
            return "⛈️ 국내장 폭풍 주의", "코스피·나스닥 동반 약세 · 보수적 현금 비중 유지", "danger"
        return "⛅ 국내장 흐림", "외국인 수급·환율 변동 확인하며 선별 대응", "warn"

    if vix >= 28 or ((not sp_ok) and (not nq_ok)):
        return "⛈️ 미국 시장 폭풍 주의", f"VIX {vix:.1f} · 주요 지수 20일선 이탈 · 방어적 대응 필수", "danger"
    if sp_ok and nq_ok and vix < 21:
        return "☀️ 미국 시장 맑음", f"S&P500·나스닥 20일선 안착 · VIX {vix:.1f} 안정", "good"
    return "⛅ 미국 시장 흐림", f"혼조 구간(VIX {vix:.1f}) · 지수보다 주도 섹터 선별 접근", "warn"


@st.cache_data(ttl=900, show_spinner=False)
def fetch_google_news_rss(
    query: str,
    when: str = "7d",
    limit: int = 5,
    lang_ko: bool = False,
    auto_translate: bool = True,
) -> List[Dict]:
    q = f"{query} when:{when}" if when else query
    if lang_ko:
        url = f"https://news.google.com/rss/search?q={quote(q)}&hl=ko&gl=KR&ceid=KR:ko"
    else:
        url = f"https://news.google.com/rss/search?q={quote(q)}&hl=en-US&gl=US&ceid=US:en"

    raw_items = []
    try:
        resp = requests.get(url, headers=HEADERS, timeout=8)
        if resp.status_code != 200:
            return []
        root = ET.fromstring(resp.content)
        for item in root.findall(".//item")[:limit]:
            raw_title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            pub = (item.findtext("pubDate") or "")[:16]
            source_el = item.find("source")
            source = source_el.text.strip() if source_el is not None and source_el.text else ""
            clean_title = raw_title
            if source and clean_title.endswith(f" - {source}"):
                clean_title = clean_title[: -(len(source) + 3)].strip()
            raw_items.append(
                {
                    "title_orig": clean_title,
                    "title_ko": clean_title,
                    "link": link,
                    "published": pub,
                    "source": source,
                }
            )
    except Exception:
        return []

    if raw_items and (not lang_ko) and auto_translate:
        ko_list = translate_titles_batch([x["title_orig"] for x in raw_items])
        for x, ko_t in zip(raw_items, ko_list):
            x["title_ko"] = ko_t

    return raw_items


@st.cache_data(ttl=1200, show_spinner=False)
def fetch_hacker_news_ko(query: str = "AI chip semiconductor robotics energy", limit: int = 8) -> List[Dict]:
    out = []
    try:
        resp = requests.get(
            "https://hn.algolia.com/api/v1/search_by_date",
            params={"query": query, "tags": "story", "hitsPerPage": limit},
            headers=HEADERS,
            timeout=8,
        )
        if resp.status_code == 200:
            for h in resp.json().get("hits", []):
                title = h.get("title")
                if not title:
                    continue
                url = h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID')}"
                out.append(
                    {
                        "title_orig": title,
                        "title_ko": title,
                        "points": int(h.get("points") or 0),
                        "url": url,
                        "date": str(h.get("created_at", ""))[:10],
                    }
                )
    except Exception:
        pass
    if out:
        ko_list = translate_titles_batch([x["title_orig"] for x in out])
        for x, ko_t in zip(out, ko_list):
            x["title_ko"] = ko_t
    return out


# ==============================================================================
# 8. 차트 렌더링 (1일 5분봉 + 일/주/월봉 + 매물대·일목구름·VWAP·피보나치)
# ==============================================================================
def build_plotly_chart(
    df_full: pd.DataFrame,
    res: Dict,
    item: Dict,
    timeframe: str,
    period_label: str,
    show_bb: bool,
    show_cloud: bool,
    show_vwap: bool,
    show_poc: bool,
    show_fib: bool,
    show_rsi: bool,
    show_macd: bool,
    ref_mode: str,
    avg_cost: Optional[float],
) -> go.Figure:
    p = get_theme_palette()
    market = item["market"]
    is_intraday_5m = timeframe == "1일(5분봉)"

    if is_intraday_5m:
        df_plot = fetch_ohlcv_5m(item["symbol"], market)
        if df_plot.empty:
            df_plot = df_full.tail(60).copy()
            is_intraday_5m = False
        else:
            df_plot["MA5"] = df_plot["Close"].rolling(5).mean()
            df_plot["MA20"] = df_plot["Close"].rolling(20).mean()
            df_plot["VWAP_DAY"] = (
                ((df_plot["High"] + df_plot["Low"] + df_plot["Close"]) / 3.0 * df_plot["Volume"]).cumsum()
                / df_plot["Volume"].cumsum().replace(0.0, np.nan)
            )
    else:
        if timeframe == "주봉":
            df_tf = enrich_indicators(resample_ohlcv(df_full[["Open", "High", "Low", "Close", "Volume"]], "W"))
            bars_map = {"1개월": 12, "3개월": 20, "6개월": 32, "1년": 55, "전체": len(df_tf)}
        elif timeframe == "월봉":
            df_tf = enrich_indicators(resample_ohlcv(df_full[["Open", "High", "Low", "Close", "Volume"]], "M"))
            bars_map = {"1개월": 12, "3개월": 18, "6개월": 24, "1년": 36, "전체": len(df_tf)}
        else:
            df_tf = df_full
            bars_map = {"1개월": 24, "3개월": 66, "6개월": 130, "1년": 255, "전체": len(df_tf)}
        df_plot = df_tf.tail(bars_map.get(period_label, 130)).copy()

    rows = 2
    row_heights = [0.66, 0.34]
    if not is_intraday_5m:
        if show_rsi and show_macd:
            rows = 4
            row_heights = [0.54, 0.14, 0.16, 0.16]
        elif show_rsi or show_macd:
            rows = 3
            row_heights = [0.62, 0.16, 0.22]

    fig = make_subplots(
        rows=rows,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        row_heights=row_heights,
    )

    x_vals = df_plot.index.strftime("%m-%d %H:%M") if is_intraday_5m else df_plot.index

    if (not is_intraday_5m) and show_cloud and "ICHI_A" in df_plot.columns:
        fig.add_trace(
            go.Scatter(
                x=x_vals,
                y=df_plot["ICHI_A"],
                line=dict(color="rgba(24,184,122,0.28)", width=1),
                name="구름대 A",
                legendgroup="cloud",
                hoverinfo="skip",
            ),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=x_vals,
                y=df_plot["ICHI_B"],
                line=dict(color="rgba(240,68,82,0.28)", width=1),
                fill="tonexty",
                fillcolor="rgba(120,140,170,0.11)",
                name="일목 구름대",
                legendgroup="cloud",
                hoverinfo="skip",
            ),
            row=1,
            col=1,
        )

    if (not is_intraday_5m) and show_bb and "BB_UP" in df_plot.columns:
        fig.add_trace(
            go.Scatter(
                x=x_vals,
                y=df_plot["BB_UP"],
                line=dict(color="rgba(120,130,150,0.42)", width=1, dash="dot"),
                name="볼린저밴드",
                legendgroup="bb",
                hoverinfo="skip",
            ),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=x_vals,
                y=df_plot["BB_LOW"],
                line=dict(color="rgba(120,130,150,0.42)", width=1, dash="dot"),
                fill="tonexty",
                fillcolor="rgba(49,130,246,0.05)",
                showlegend=False,
                legendgroup="bb",
                hoverinfo="skip",
            ),
            row=1,
            col=1,
        )

    fig.add_trace(
        go.Candlestick(
            x=x_vals,
            open=df_plot["Open"],
            high=df_plot["High"],
            low=df_plot["Low"],
            close=df_plot["Close"],
            increasing=dict(line=dict(color=p["up"]), fillcolor=p["up"]),
            decreasing=dict(line=dict(color=p["down"]), fillcolor=p["down"]),
            name="주가",
        ),
        row=1,
        col=1,
    )

    if is_intraday_5m:
        fig.add_trace(
            go.Scatter(x=x_vals, y=df_plot["MA5"], line=dict(color="#F59E0B", width=1.2), name="5봉선"),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Scatter(x=x_vals, y=df_plot["MA20"], line=dict(color="#10B981", width=1.5), name="20봉선"),
            row=1,
            col=1,
        )
        if show_vwap and "VWAP_DAY" in df_plot.columns:
            fig.add_trace(
                go.Scatter(
                    x=x_vals,
                    y=df_plot["VWAP_DAY"],
                    line=dict(color=p["purple"], width=1.6, dash="dash"),
                    name="당일 VWAP",
                ),
                row=1,
                col=1,
            )
    else:
        for col_name, lbl, color, width in [
            ("MA5", "5일선", "#F59E0B", 1.15),
            ("MA20", "20일선", "#10B981", 1.9),
            ("MA60", "60일선", "#3B82F6", 1.4),
            ("MA200", "200일선", "#EF4444", 1.5),
        ]:
            if col_name in df_plot.columns and df_plot[col_name].notna().sum() >= 2:
                fig.add_trace(
                    go.Scatter(x=x_vals, y=df_plot[col_name], line=dict(color=color, width=width), name=lbl),
                    row=1,
                    col=1,
                )
        if show_vwap and "VWAP20" in df_plot.columns:
            fig.add_trace(
                go.Scatter(
                    x=x_vals,
                    y=df_plot["VWAP20"],
                    line=dict(color=p["purple"], width=1.5, dash="dash"),
                    name="20일 VWAP(기관평단)",
                ),
                row=1,
                col=1,
            )
        if timeframe == "일봉" and "MA20" in df_plot.columns:
            c_s, m_s = df_plot["Close"], df_plot["MA20"]
            cross_up = (c_s > m_s) & (c_s.shift(1) <= m_s.shift(1))
            cross_dn = (c_s < m_s) & (c_s.shift(1) >= m_s.shift(1))
            if cross_up.any():
                up_df = df_plot[cross_up]
                fig.add_trace(
                    go.Scatter(
                        x=up_df.index,
                        y=up_df["Low"] * 0.985,
                        mode="markers",
                        marker=dict(symbol="triangle-up", size=9, color=p["green"]),
                        name="20일선 돌파 ▲",
                    ),
                    row=1,
                    col=1,
                )
            if cross_dn.any():
                dn_df = df_plot[cross_dn]
                fig.add_trace(
                    go.Scatter(
                        x=dn_df.index,
                        y=dn_df["High"] * 1.015,
                        mode="markers",
                        marker=dict(symbol="triangle-down", size=9, color=p["up"]),
                        name="20일선 이탈 ▼",
                    ),
                    row=1,
                    col=1,
                )

    if not is_intraday_5m:
        plan_key = "short" if "단타" in ref_mode else ("long" if "장투" in ref_mode else "swing")
        plan = res[plan_key]
        fig.add_hline(
            y=plan["target"],
            line_dash="dot",
            line_color=p["green"],
            line_width=1.2,
            annotation_text=f"1차 목표 {fmt_price(plan['target'], market)}",
            annotation_position="top right",
            annotation_font_color=p["green"],
            row=1,
            col=1,
        )
        fig.add_hline(
            y=plan["entry2"],
            line_dash="dash",
            line_color=p["accent"],
            line_width=1.1,
            annotation_text=f"2차 눌림 {fmt_price(plan['entry2'], market)}",
            annotation_position="bottom right",
            annotation_font_color=p["accent"],
            row=1,
            col=1,
        )
        fig.add_hline(
            y=plan["stop"],
            line_dash="dot",
            line_color=p["up"],
            line_width=1.2,
            annotation_text=f"경고선 {fmt_price(plan['stop'], market)}",
            annotation_position="bottom left",
            annotation_font_color=p["up"],
            row=1,
            col=1,
        )
        if show_poc and res.get("poc"):
            fig.add_hline(
                y=res["poc"],
                line_dash="dashdot",
                line_color=p["yellow"],
                line_width=1.3,
                annotation_text=f"최다매물 POC {fmt_price(res['poc'], market)}",
                annotation_position="top left",
                annotation_font_color=p["yellow"],
                row=1,
                col=1,
            )
        if show_fib and res.get("fib"):
            fib = res["fib"]
            for ratio_lbl, y_val in [("Fib 38.2%", fib["f382"]), ("Fib 50%", fib["f500"]), ("Fib 61.8%", fib["f618"])]:
                fig.add_hline(
                    y=y_val,
                    line_dash="dot",
                    line_color="rgba(167,139,250,0.65)",
                    line_width=1.0,
                    annotation_text=f"{ratio_lbl} {fmt_price(y_val, market)}",
                    annotation_position="bottom left",
                    annotation_font_size=10,
                    row=1,
                    col=1,
                )

    if avg_cost and avg_cost > 0:
        fig.add_hline(
            y=avg_cost,
            line_dash="solid",
            line_color=p["purple"],
            line_width=1.6,
            annotation_text=f"내 평단가 {fmt_price(avg_cost, market)}",
            annotation_position="top left",
            annotation_font_color=p["purple"],
            row=1,
            col=1,
        )

    vol_colors = [p["up"] if c >= o else p["down"] for c, o in zip(df_plot["Close"], df_plot["Open"])]
    fig.add_trace(
        go.Bar(x=x_vals, y=df_plot["Volume"], marker_color=vol_colors, opacity=0.72, name="거래량", showlegend=False),
        row=2,
        col=1,
    )
    if (not is_intraday_5m) and "VOL_MA20" in df_plot.columns:
        fig.add_trace(
            go.Scatter(x=x_vals, y=df_plot["VOL_MA20"], line=dict(color=p["yellow"], width=1.2), showlegend=False),
            row=2,
            col=1,
        )

    cur_row = 3
    if (not is_intraday_5m) and show_rsi and "RSI" in df_plot.columns:
        fig.add_trace(
            go.Scatter(x=x_vals, y=df_plot["RSI"], line=dict(color=p["purple"], width=1.6), name="RSI(14)"),
            row=cur_row,
            col=1,
        )
        fig.add_hrect(y0=30, y1=70, fillcolor="rgba(124,58,237,0.06)", line_width=0, row=cur_row, col=1)
        fig.add_hline(y=70, line_dash="dot", line_color=p["up"], line_width=1, row=cur_row, col=1)
        fig.add_hline(y=30, line_dash="dot", line_color=p["green"], line_width=1, row=cur_row, col=1)
        fig.update_yaxes(range=[0, 100], title_text="RSI", row=cur_row, col=1)
        cur_row += 1

    if (not is_intraday_5m) and show_macd and "MACD" in df_plot.columns:
        hist_colors = [p["up"] if v >= 0 else p["down"] for v in df_plot["MACD_HIST"].fillna(0)]
        fig.add_trace(
            go.Bar(x=x_vals, y=df_plot["MACD_HIST"], marker_color=hist_colors, opacity=0.6, showlegend=False),
            row=cur_row,
            col=1,
        )
        fig.add_trace(
            go.Scatter(x=x_vals, y=df_plot["MACD"], line=dict(color=p["accent"], width=1.4), name="MACD"),
            row=cur_row,
            col=1,
        )
        fig.add_trace(
            go.Scatter(x=x_vals, y=df_plot["MACD_SIG"], line=dict(color=p["orange"], width=1.2), name="Signal"),
            row=cur_row,
            col=1,
        )
        fig.update_yaxes(title_text="MACD", row=cur_row, col=1)

    chart_height = 560 if rows == 2 else (680 if rows == 3 else 780)
    fig.update_layout(
        height=chart_height,
        margin=dict(l=8, r=12, t=22, b=10),
        plot_bgcolor=p["plot_bg"],
        paper_bgcolor=p["paper_bg"],
        font=dict(color=p["text"], size=11),
        xaxis_rangeslider_visible=False,
        hovermode="x unified",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.01,
            xanchor="left",
            x=0,
            bgcolor="rgba(0,0,0,0)",
            font=dict(size=10.5),
        ),
    )

    if (not is_intraday_5m) and timeframe == "일봉" and market != "COIN":
        fig.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])

    fig.update_xaxes(
        showgrid=True,
        gridcolor=p["grid"],
        showspikes=True,
        spikemode="across",
        spikesnap="cursor",
        spikethickness=1,
        spikedash="dot",
    )
    fig.update_yaxes(showgrid=True, gridcolor=p["grid"], side="right")
    return fig


# ==============================================================================
# 9. 사이드바 (포트폴리오 관리 · 차트 세부 옵션)
# ==============================================================================
def add_to_portfolio(item: Dict) -> bool:
    syms = {x["symbol"] for x in st.session_state["portfolio"]}
    if item["symbol"] in syms:
        return False
    st.session_state["portfolio"].append(dict(item))
    save_json_file(WATCHLIST_PATH, st.session_state["portfolio"])
    return True


def select_and_open_chart(symbol: str, label: str, market: str) -> None:
    st.session_state["selected_item"] = {
        "symbol": symbol.strip().upper(),
        "label": label,
        "market": market,
    }
    st.session_state["active_tab"] = "📊 차트 정밀 진단"


with st.sidebar:
    st.markdown("### 📌 고정 관심 종목")
    for idx, f_item in enumerate(list(st.session_state["fixed_watchlist"])):
        c1, c2 = st.columns([4, 1])
        if c1.button(f_item["label"], key=f"sb_fix_{idx}", use_container_width=True):
            select_and_open_chart(f_item["symbol"], f_item["label"], f_item["market"])
            st.rerun()
        if c2.button("✕", key=f"sb_fix_del_{idx}", use_container_width=True):
            st.session_state["fixed_watchlist"].pop(idx)
            save_json_file(FIXED_WATCHLIST_PATH, st.session_state["fixed_watchlist"])
            st.rerun()

    st.markdown("---")
    st.markdown("### ⭐ 내 포트폴리오")
    for idx, p_item in enumerate(list(st.session_state["portfolio"])):
        c1, c2 = st.columns([4, 1])
        if c1.button(p_item["label"], key=f"sb_port_{idx}", use_container_width=True):
            select_and_open_chart(p_item["symbol"], p_item["label"], p_item["market"])
            st.rerun()
        if c2.button("✕", key=f"sb_port_del_{idx}", use_container_width=True):
            st.session_state["portfolio"].pop(idx)
            save_json_file(WATCHLIST_PATH, st.session_state["portfolio"])
            st.rerun()

    with st.expander("➕ 티커 직접 추가", expanded=False):
        new_sym = st.text_input("티커/코드", placeholder="예: NVDA, 005930, KRW-XRP")
        new_lbl = st.text_input("표시 이름(선택)", placeholder="비우면 티커 그대로 표시")
        target_group = st.radio("저장 위치", ["내 포트폴리오", "고정 관심 종목"], horizontal=True)
        if st.button("목록에 추가", type="primary", use_container_width=True):
            if new_sym.strip():
                sym_u = new_sym.strip().upper()
                mkt = infer_market_from_symbol(sym_u)
                entry = {
                    "symbol": sym_u,
                    "label": new_lbl.strip() if new_lbl.strip() else sym_u,
                    "market": mkt,
                }
                if target_group == "고정 관심 종목":
                    st.session_state["fixed_watchlist"].append(entry)
                    save_json_file(FIXED_WATCHLIST_PATH, st.session_state["fixed_watchlist"])
                else:
                    add_to_portfolio(entry)
                st.rerun()

    st.markdown("---")
    st.markdown("### ⚙️ 차트 세부 옵션")
    opt_bb = st.checkbox("볼린저밴드 (20, 2.0)", value=True)
    opt_cloud = st.checkbox("일목균형표 구름대", value=True)
    opt_vwap = st.checkbox("20일 VWAP (기관 평단선)", value=True)
    opt_poc = st.checkbox("매물대 최다거래선 (POC)", value=True)
    opt_fib = st.checkbox("피보나치 되돌림 (38.2/50/61.8%)", value=False)
    opt_rsi = st.checkbox("RSI(14) 보조 차트", value=True)
    opt_macd = st.checkbox("MACD(12,26,9) 보조 차트", value=True)
    opt_ref_mode = st.radio("차트 수평 기준선", ["스윙 기준선", "단타 기준선", "장투 기준선"], horizontal=True)

    st.markdown("---")
    if st.button("🔄 최신 시세 · 뉴스 새로고침", use_container_width=True):
        st.cache_data.clear()
        st.rerun()


# ==============================================================================
# 10. 상단 헤더: 방식 A 초고속 자동완성 검색 + 낮/밤 스위치 + 4대 메인 탭
# ==============================================================================
display_options, option_map = build_autocomplete_catalog()

top_c1, top_c2, top_c3 = st.columns([5.2, 1.8, 1.2])
with top_c1:
    picked_opt = st.selectbox(
        "종목 자동완성 검색",
        options=display_options,
        index=None,
        placeholder="🔍 한두 글자만 입력해 골라보세요 (예: 삼, 엔, 코닝, 리플, SOXL, 로봇, 원전...)",
        label_visibility="collapsed",
        key="quick_autocomplete_box",
    )
    if picked_opt and picked_opt in option_map:
        chosen = option_map[picked_opt]
        if chosen["symbol"] != st.session_state["selected_item"]["symbol"]:
            select_and_open_chart(chosen["symbol"], chosen["label"], chosen["market"])
            st.rerun()

with top_c2:
    with st.popover("⌨️ 티커 직접 입력", use_container_width=True):
        manual_q = st.text_input("해외/국내/코인 티커", placeholder="예: RGTI, 7011.T, KRW-BTC")
        if st.button("바로 조회", type="primary", use_container_width=True):
            if manual_q.strip():
                sym_m = manual_q.strip().upper()
                mkt_m = infer_market_from_symbol(sym_m)
                select_and_open_chart(sym_m, sym_m, mkt_m)
                st.rerun()

with top_c3:
    is_dark_now = st.session_state["theme_mode"] == "dark"
    if st.button("☀️ 낮 모드" if is_dark_now else "🌙 밤 모드", use_container_width=True):
        st.session_state["theme_mode"] = "light" if is_dark_now else "dark"
        st.rerun()

tab_cols = st.columns(len(TABS))
for col, t_name in zip(tab_cols, TABS):
    btn_type = "primary" if st.session_state["active_tab"] == t_name else "secondary"
    if col.button(t_name, type=btn_type, use_container_width=True):
        st.session_state["active_tab"] = t_name
        st.rerun()

global_snap = fetch_global_market_snapshot()


# ==============================================================================
# TAB 1: 📊 차트 정밀 진단 (단타 · 스윙 · 장투 3단 + 계산기 + 궁합 태그)
# ==============================================================================
def render_diagnosis_tab() -> None:
    p = get_theme_palette()
    item = st.session_state["selected_item"]
    sym, mkt, lbl = item["symbol"], item["market"], item["label"]

    bg_map = {"good": p["good_bg"], "warn": p["warn_bg"], "danger": p["danger_bg"], "info": p["info_bg"]}
    bd_map = {"good": p["green"], "warn": p["yellow"], "danger": p["up"], "info": p["accent"]}

    # 1) 시장 날씨 배너 + 8대 지수 요약
    w_title, w_desc, w_tone = evaluate_market_weather(global_snap, mkt)
    st.markdown(
        f'<div style="background:{bg_map[w_tone]};border:1px solid {bd_map[w_tone]};'
        f'border-radius:12px;padding:10px 14px;margin:6px 0 10px 0;display:flex;'
        f'justify-content:space-between;flex-wrap:wrap;gap:6px;align-items:center;">'
        f'<div><b>{w_title}</b> <span class="dh-sub">· {w_desc}</span></div>'
        f'<div class="dh-sub">최신 조회 {dt.datetime.now().strftime("%H:%M")}</div>'
        f"</div>",
        unsafe_allow_html=True,
    )

    if global_snap:
        s_cols = st.columns(len(global_snap))
        for col, (g_name, g_d) in zip(s_cols, global_snap.items()):
            chg_color = p["up"] if g_d["chg_1d"] >= 0 else p["down"]
            col.markdown(
                f'<div class="dh-mini">'
                f'<div class="dh-sub" style="font-size:0.74rem;">{g_name}</div>'
                f'<div style="font-weight:800;font-size:0.92rem;">{fmt_price(g_d["price"], g_d["market"])}</div>'
                f'<div style="font-weight:700;font-size:0.78rem;color:{chg_color};">{fmt_pct(g_d["chg_1d"])}</div>'
                f"</div>",
                unsafe_allow_html=True,
            )

    # 2) 관심 종목 빠른 전환 바
    quick_items = st.session_state["portfolio"] + st.session_state["fixed_watchlist"]
    if quick_items:
        q_cols = st.columns(min(len(quick_items), 6))
        for i, q_it in enumerate(quick_items[:6]):
            is_sel = q_it["symbol"] == sym
            short_nm = q_it["label"].split("(")[0].strip()
            if q_cols[i].button(
                f"{'● ' if is_sel else ''}{short_nm}",
                key=f"qbar_{i}_{q_it['symbol']}",
                type="primary" if is_sel else "secondary",
                use_container_width=True,
            ):
                select_and_open_chart(q_it["symbol"], q_it["label"], q_it["market"])
                st.rerun()

    # 3) 종목 분석
    with st.spinner(f"{lbl} 단타·스윙·장투 및 상대강도(RS)·수급 정밀 분석 중..."):
        df_raw = fetch_ohlcv_daily(sym, mkt)
        res = analyze_stock_trio(df_raw, mkt, symbol=sym, include_rs=True)

    if res is None:
        st.error(f"'{lbl}' ({sym}) 시세 데이터를 불러오지 못했습니다. 티커 철자를 확인하거나 잠시 후 다시 시도해 주세요.")
        return

    chg_c = p["up"] if res["chg_1d"] >= 0 else p["down"]
    c5_c = p["up"] if res["chg_5d"] >= 0 else p["down"]
    pt_color = bd_map[res["personality_tone"]]

    # 4) 종목 헤더 + 궁합 태그 + 액션
    h1, h2 = st.columns([3.5, 2.2])
    with h1:
        st.markdown(
            f'<div class="dh-card">'
            f'<div style="display:flex;justify-content:space-between;align-items:flex-end;flex-wrap:wrap;gap:8px;">'
            f'<div><span class="dh-badge">{mkt}</span><span class="dh-badge">{sym}</span>'
            f'<span class="dh-badge" style="color:{pt_color};">{res["personality_tag"]} (일 변동성 {res["atr_pct"]:.1f}%)</span>'
            f'<div class="dh-title">{html.escape(lbl)}</div></div>'
            f'<div style="text-align:right;">'
            f'<div class="dh-price">{fmt_price(res["price"], mkt)}</div>'
            f'<div style="font-size:0.92rem;font-weight:700;">'
            f'<span style="color:{chg_c};">전일대비 {fmt_pct(res["chg_1d"])}</span>'
            f' &nbsp;·&nbsp; <span style="color:{c5_c};">5일 {fmt_pct(res["chg_5d"])}</span>'
            f"</div></div></div></div>",
            unsafe_allow_html=True,
        )
    with h2:
        act1, act2 = st.columns(2)
        in_port = any(x["symbol"] == sym for x in st.session_state["portfolio"])
        if act1.button(
            "✅ 포트폴리오 등록됨" if in_port else "⭐ 포트폴리오 추가",
            disabled=in_port,
            use_container_width=True,
        ):
            add_to_portfolio(item)
            st.rerun()
        if act2.button("🗞️ 이 종목 뉴스 보기", use_container_width=True):
            st.session_state["news_query"] = lbl.split("(")[0].strip()
            st.session_state["news_lang"] = (
                "한국어 뉴스" if mkt in ("KR", "COIN") else "미국 영문 뉴스 (자동 한글 번역)"
            )
            st.session_state["active_tab"] = "🗞️ 모닝 신문 · 이슈 뉴스"
            st.rerun()

        if sym in LEVERAGE_MAP:
            u_sym, u_lbl, u_mkt = LEVERAGE_MAP[sym]
            if st.button(
                f"🔗 레버리지 기초자산 [{u_lbl}] 먼저 점검 →",
                type="primary",
                use_container_width=True,
            ):
                select_and_open_chart(u_sym, u_lbl, u_mkt)
                st.rerun()

    # 5) 1초 체크: 5대 핵심 신호등 요약 바 + 1줄 최종 전략 추천 배지
    sig_items = [
        ("주봉 추세", res["weekly_state"], "good" if res["weekly_bull"] else ("warn" if res["weekly_base"] else "danger")),
        ("20일선", f"안착 {res['above_20_days']}일 ({res['disparity_20']:+.1f}%)" if res["price"] >= res["ma20"] else f"하회 ({res['disparity_20']:+.1f}%)", "good" if res["price"] >= res["ma20"] else "danger"),
        (f"vs {res['bench_name']} (RS)", f"20일 {res['rs_20d']:+.1f}%p", res["rs_tone"]),
        ("기관평단 VWAP", "평단 위 (지지)" if res["price"] >= res["vwap20"] else "평단 아래 (저항)", "good" if res["price"] >= res["vwap20"] else "danger"),
        ("수급 · OBV", "매집 우위" if res["obv_bull"] else "이탈 우위", "good" if res["obv_bull"] else "danger"),
    ]
    sig_cols = st.columns(5)
    for col, (s_k, s_v, s_t) in zip(sig_cols, sig_items):
        col.markdown(
            f'<div style="background:{bg_map[s_t]};border:1px solid {bd_map[s_t]};'
            f'border-radius:10px;padding:7px 10px;margin-bottom:8px;text-align:center;">'
            f'<div class="dh-sub" style="font-size:0.71rem;">{s_k}</div>'
            f'<div style="font-weight:800;font-size:0.8rem;color:{bd_map[s_t]};">{s_v}</div>'
            f"</div>",
            unsafe_allow_html=True,
        )

    bt = res["best_tone"]
    st.markdown(
        f'<div style="background:{bg_map[bt]};border-left:4px solid {bd_map[bt]};'
        f'border-radius:10px;padding:9px 14px;margin-bottom:10px;font-weight:800;font-size:0.92rem;color:{bd_map[bt]};">'
        f'{res["best_strategy"]}'
        f"</div>",
        unsafe_allow_html=True,
    )

    # 6) ⚡ 단타 | 🌊 스윙 | 🐢 장투 3단 동시 비교 카드
    sh, sw, lg = res["short"], res["swing"], res["long"]
    c_sh, c_sw, c_lg = st.columns(3)

    def render_mode_card(col, icon_title: str, sub_desc: str, data: Dict):
        tone_bd = bd_map[data["tone"]]
        tone_bg = bg_map[data["tone"]]
        pills = "".join(
            f'<span class="dh-badge">{k} {v}/20</span>' for k, v in data["breakdown"].items()
        )
        col.markdown(
            f'<div class="dh-card" style="border-top:4px solid {tone_bd};">'
            f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">'
            f'<div><div style="font-size:1.0rem;font-weight:800;">{icon_title}</div>'
            f'<div class="dh-sub" style="font-size:0.73rem;">{sub_desc}</div></div>'
            f'<div style="font-size:1.3rem;font-weight:900;color:{tone_bd};">{data["score"]}<span style="font-size:0.78rem;color:{p["muted"]};">/100</span></div>'
            f"</div>"
            f'<div style="background:{tone_bg};color:{tone_bd};padding:6px 10px;border-radius:9px;font-weight:800;font-size:0.88rem;margin:7px 0;">'
            f'{data["verdict"]}</div>'
            f'<div style="font-size:0.82rem;margin-bottom:8px;line-height:1.45;min-height:42px;">{html.escape(data["summary"])}</div>'
            f'<div style="margin-bottom:9px;">{pills}</div>'
            f'<div style="display:grid;grid-template-columns:repeat(2,1fr);gap:6px;background:{p["card_sub"]};padding:8px;border-radius:10px;text-align:center;">'
            f'<div><div class="dh-sub" style="font-size:0.7rem;">1차 진입</div><div style="font-weight:800;font-size:0.82rem;">{fmt_price(data["entry1"], mkt)}</div></div>'
            f'<div><div class="dh-sub" style="font-size:0.7rem;">2차 눌림</div><div style="font-weight:800;font-size:0.82rem;color:{p["accent"]};">{fmt_price(data["entry2"], mkt)}</div></div>'
            f'<div><div class="dh-sub" style="font-size:0.7rem;">1차 목표</div><div style="font-weight:800;font-size:0.82rem;color:{p["green"]};">{fmt_price(data["target"], mkt)}</div></div>'
            f'<div><div class="dh-sub" style="font-size:0.7rem;">경고선 (R:R {data["rr"]:.1f})</div><div style="font-weight:800;font-size:0.82rem;color:{p["up"]};">{fmt_price(data["stop"], mkt)}</div></div>'
            f"</div></div>",
            unsafe_allow_html=True,
        )

    render_mode_card(c_sh, "⚡ 단타 진단", "1~5일 초단기 · 종가배팅", sh)
    render_mode_card(c_sw, "🌊 스윙 진단", "1~6주 추세 · 돌파", sw)
    render_mode_card(c_lg, "🐢 장투 진단", "중장기 눌림목 · 분할", lg)

    # 7) 💰 시드·손절 금액 자동 계산기 + 🩹 보유 평단가 대응 진단
    tool_c1, tool_c2 = st.columns(2)
    with tool_c1:
        with st.expander("💰 시드 · 손절 금액 자동 계산기 (비중 조절)", expanded=False):
            unit_lbl = "원" if mkt in ("KR", "COIN") else ("엔(¥)" if mkt == "JP" else "달러($)")
            default_seed = 10000000.0 if mkt in ("KR", "COIN") else (500000.0 if mkt == "JP" else 5000.0)
            step_seed = 500000.0 if mkt in ("KR", "COIN") else (50000.0 if mkt == "JP" else 500.0)

            cc1, cc2, cc3 = st.columns(3)
            seed_val = cc1.number_input(
                f"내 투자 시드 ({unit_lbl})",
                min_value=1.0,
                value=default_seed,
                step=step_seed,
                format="%.0f",
                key=f"calc_seed_{sym}",
            )
            risk_pct = cc2.number_input(
                "허용 손실 (%)",
                min_value=0.5,
                max_value=20.0,
                value=2.0,
                step=0.5,
                format="%.1f",
                key=f"calc_risk_{sym}",
            )
            strat_pick = cc3.selectbox("적용 전략", ["🌊 스윙", "⚡ 단타", "🐢 장투"], key=f"calc_strat_{sym}")

            plan_c = sh if "단타" in strat_pick else (lg if "장투" in strat_pick else sw)
            e1, e2, stp, tgt = plan_c["entry1"], plan_c["entry2"], plan_c["stop"], plan_c["target"]
            avg_e = (e1 + e2) / 2.0
            risk_budget = seed_val * (risk_pct / 100.0)
            risk_per_unit = max(avg_e - stp, avg_e * 0.01)
            max_qty_risk = risk_budget / risk_per_unit
            max_qty_seed = seed_val / max(avg_e, 1e-9)
            rec_qty = min(max_qty_risk, max_qty_seed)
            if mkt in ("KR", "JP"):
                rec_qty = math.floor(rec_qty)
            qty_1 = rec_qty / 2.0
            qty_2 = rec_qty - qty_1
            invest_total = qty_1 * e1 + qty_2 * e2
            exp_loss = max(0.0, invest_total - rec_qty * stp)
            exp_gain = max(0.0, rec_qty * tgt - invest_total)
            qty_fmt = f"{rec_qty:,.4f}개" if mkt == "COIN" else (f"{int(rec_qty):,}주" if mkt in ("KR", "JP") else f"{rec_qty:,.2f}주")
            q1_fmt = f"{qty_1:,.4f}" if mkt == "COIN" else (f"{int(qty_1):,}" if mkt in ("KR", "JP") else f"{qty_1:,.2f}")
            q2_fmt = f"{qty_2:,.4f}" if mkt == "COIN" else (f"{int(qty_2):,}" if mkt in ("KR", "JP") else f"{qty_2:,.2f}")

            st.markdown(
                f'<div style="background:{p["card_sub"]};padding:10px 12px;border-radius:10px;font-size:0.84rem;line-height:1.65;">'
                f'<div><b>권장 총 수량:</b> {qty_fmt} (총 투입 {fmt_price(invest_total, mkt)} / 시드의 {(invest_total/seed_val)*100:.0f}%)</div>'
                f'<div>• <b>1차 진입(50%):</b> {q1_fmt} @ {fmt_price(e1, mkt)} · <b>2차 눌림(50%):</b> {q2_fmt} @ {fmt_price(e2, mkt)}</div>'
                f'<div>• <b style="color:{p["up"]};">경고선 손절 시 손실:</b> -{fmt_price(exp_loss, mkt)} (시드 대비 -{(exp_loss/seed_val)*100:.1f}%)</div>'
                f'<div>• <b style="color:{p["green"]};">1차 목표 도달 시 수익:</b> +{fmt_price(exp_gain, mkt)} (시드 대비 +{(exp_gain/seed_val)*100:.1f}%)</div>'
                f"</div>",
                unsafe_allow_html=True,
            )

    with tool_c2:
        saved_avg = float(st.session_state["holdings"].get(sym, 0.0) or 0.0)
        holding_info = analyze_holding_position(saved_avg, res, mkt) if saved_avg > 0 else None
        exp_title = (
            f"🩹 보유 평단가 대응 (평단 {fmt_price(saved_avg, mkt)} · {holding_info['pnl_pct']:+.1f}%)"
            if holding_info
            else "🩹 보유 평단가 대응 진단 (미보유 시 비워두세요)"
        )
        with st.expander(exp_title, expanded=bool(holding_info)):
            hc1, hc2, hc3 = st.columns([2, 1, 1])
            avg_in = hc1.number_input(
                "내 평균 매수가",
                min_value=0.0,
                value=saved_avg,
                step=1.0 if mkt in ("US", "INDEX") else 100.0,
                format="%.2f" if mkt in ("US", "INDEX") else "%.0f",
                key=f"avg_in_{sym}",
            )
            if hc2.button("💾 저장", type="primary", use_container_width=True):
                if avg_in > 0:
                    st.session_state["holdings"][sym] = float(avg_in)
                else:
                    st.session_state["holdings"].pop(sym, None)
                save_json_file(HOLDINGS_PATH, st.session_state["holdings"])
                st.rerun()
            if hc3.button("🗑️ 삭제", use_container_width=True):
                st.session_state["holdings"].pop(sym, None)
                save_json_file(HOLDINGS_PATH, st.session_state["holdings"])
                st.rerun()
            if holding_info:
                st.info(f"**{holding_info['action']}**\n\n{holding_info['guide']}")

    # 8) 인터랙티브 정밀 차트
    tf_c1, tf_c2 = st.columns([2.4, 2.6])
    with tf_c1:
        tf_opts = ["1일(5분봉)", "일봉", "주봉", "월봉"]
        tf_cols = st.columns(len(tf_opts))
        for col, t_o in zip(tf_cols, tf_opts):
            if col.button(
                t_o,
                key=f"tf_{t_o}",
                type="primary" if st.session_state["chart_timeframe"] == t_o else "secondary",
                use_container_width=True,
            ):
                st.session_state["chart_timeframe"] = t_o
                st.rerun()
    with tf_c2:
        if st.session_state["chart_timeframe"] != "1일(5분봉)":
            per_opts = ["1개월", "3개월", "6개월", "1년", "전체"]
            per_cols = st.columns(len(per_opts))
            for col, p_o in zip(per_cols, per_opts):
                if col.button(
                    p_o,
                    key=f"per_{p_o}",
                    type="primary" if st.session_state["chart_period"] == p_o else "secondary",
                    use_container_width=True,
                ):
                    st.session_state["chart_period"] = p_o
                    st.rerun()
        else:
            st.caption("당일(최근 거래일) 5분봉 흐름과 당일 VWAP을 표시합니다.")

    fig = build_plotly_chart(
        df_full=res["df"],
        res=res,
        item=item,
        timeframe=st.session_state["chart_timeframe"],
        period_label=st.session_state["chart_period"],
        show_bb=opt_bb,
        show_cloud=opt_cloud,
        show_vwap=opt_vwap,
        show_poc=opt_poc,
        show_fib=opt_fib,
        show_rsi=opt_rsi,
        show_macd=opt_macd,
        ref_mode=opt_ref_mode,
        avg_cost=saved_avg if saved_avg > 0 else None,
    )
    st.plotly_chart(fig, use_container_width=True)

    # 9) 100% 차트 정밀 판독 리포트
    st.markdown("#### 🔍 100% 차트 정밀 판독 리포트")
    m1, m2, m3, m4, m5, m6 = st.columns(6)
    m1.metric("20일선 이격", f"{res['disparity_20']:+.1f}%", f"{res['above_20_days']}일 연속 위")
    m2.metric("RSI(14)", f"{res['rsi']:.1f}", f"StochRSI {res['stoch_k']:.0f}")
    m3.metric("거래량 배수", f"{res['vol_ratio']:.2f}x", res["vol_note"])
    m4.metric("추세강도 ADX", f"{res['adx']:.1f}", "추세장" if res["adx"] >= 20 else "횡보 주의")
    m5.metric("20일 VWAP", fmt_price(res["vwap20"], mkt), "기관평단 위" if res["price"] >= res["vwap20"] else "기관평단 아래")
    m6.metric("최다매물 POC", fmt_price(res["poc"], mkt), f"일 변동성 {res['atr_pct']:.1f}%")

    fib = res["fib"]
    obv_txt = "🟢 OBV 매집 우위 (자금 유입)" if res["obv_bull"] else "🔴 OBV 이탈 우위 (수급 약화)"
    sqz_txt = "⚡ 볼린저 스퀴즈 포착 (큰 방향성 폭발 임박)" if res["is_squeeze"] else f"변동성 폭 {res['bb_bw']:.1f}% (정상)"
    vwap_rel = "상회(기관·최근 매수자 수익권 지지)" if res["price"] >= res["vwap20"] else "하회(최근 매수자 본전 매물 저항 가능)"

    st.markdown(
        f'<div class="dh-card" style="line-height:1.78;font-size:0.9rem;">'
        f"<div><b>① 추세 · 20일선 · 돌파:</b> 20일선({fmt_price(res['ma20'], mkt)}) 대비 <b>{res['disparity_20']:+.1f}%</b> · 기울기 <b>{res['ma20_slope']:+.2f}%</b> · <b>{res['weekly_state']}</b> · <b>{res['breakout_status']}</b></div>"
        f"<div><b>② 시장 대비 상대강도(RS):</b> <b>{res['rs_label']}</b> ({res['bench_name']} 대비 20일 <b>{res['rs_20d']:+.1f}%p</b> / 60일 <b>{res['rs_60d']:+.1f}%p</b>)</div>"
        f"<div><b>③ 일목구름 · 매물대(POC):</b> <b>{res['cloud_state']}</b> · 120일 최다 매물대 <b>{fmt_price(res['poc'], mkt)}</b> (밀집대 {fmt_price(res['val'], mkt)} ~ {fmt_price(res['vah'], mkt)})</div>"
        f"<div><b>④ 피보나치 되돌림(120일):</b> <b>{fib['zone']}</b> (38.2% {fmt_price(fib['f382'], mkt)} · 50% {fmt_price(fib['f500'], mkt)} · 61.8% {fmt_price(fib['f618'], mkt)})</div>"
        f"<div><b>⑤ 수급 · 기관평단(VWAP):</b> 20일 VWAP({fmt_price(res['vwap20'], mkt)}) {vwap_rel} · <b>{obv_txt}</b></div>"
        f"<div><b>⑥ 모멘텀 · 다이버전스 · 캔들:</b> RSI 다이버전스 <b>{res['divergence']}</b> · 최근 캔들 <b>{res['candle_pattern']}</b></div>"
        f"<div><b>⑦ 변동성 · 장기 위치:</b> 종목 성격 <b>{res['personality_tag']}</b> (일 변동성 {res['atr_pct']:.1f}%) · <b>{sqz_txt}</b> · 200일선 {fmt_price(res['ma200'], mkt)} · 52주 고점 대비 <b>{res['dd_52w']:+.1f}%</b></div>"
        f"</div>",
        unsafe_allow_html=True,
    )

    ai_summary = (
        f"[차트 정밀 요약] {lbl} ({sym}) | 현재가 {fmt_price(res['price'], mkt)} (1D {fmt_pct(res['chg_1d'])}, 5D {fmt_pct(res['chg_5d'])}) | "
        f"궁합: {res['personality_tag']} | 단타 {sh['score']}점({sh['verdict']}) / 스윙 {sw['score']}점({sw['verdict']}) / 장투 {lg['score']}점({lg['verdict']}) | "
        f"20일선 이격 {res['disparity_20']:+.1f}%({res['above_20_days']}일 안착), {res['weekly_state']}, {res['cloud_state']}, {res['breakout_status']} | "
        f"RS({res['bench_name']}대비 20일 {res['rs_20d']:+.1f}%p, 60일 {res['rs_60d']:+.1f}%p) | "
        f"RSI {res['rsi']:.1f}, StochRSI {res['stoch_k']:.0f}, ADX {res['adx']:.1f}, 거래량 {res['vol_ratio']:.2f}x, VWAP {fmt_price(res['vwap20'], mkt)}, POC {fmt_price(res['poc'], mkt)} | "
        f"피보나치: {fib['zone']} | 다이버전스: {res['divergence']} | 캔들: {res['candle_pattern']}"
    )
    with st.expander("💬 Gemini에게 내 촉 + 차트 수치 같이 검증 맡기기 (복사)", expanded=False):
        st.code(ai_summary, language="text")


# ==============================================================================
# TAB 2: 🏷️ 섹터 · 테마 레이더 (RRG 순환매 지도 + 전 종목 자동 발굴 스캐너)
# ==============================================================================
@st.cache_data(ttl=600, show_spinner=False)
def scan_symbol_list(items_tuple: Tuple[Tuple[str, str, str, str], ...]) -> List[Dict]:
    # 벤치마크 캐시 선예열 (멀티스레드 중복 호출 방지)
    for m_key in ("US", "KR", "COIN", "JP"):
        get_benchmark_returns(m_key)

    def _worker(entry):
        sym, lbl, mkt, note = entry
        df = fetch_ohlcv_daily(sym, mkt)
        res = analyze_stock_trio(df, mkt, symbol=sym, include_rs=True)
        if not res:
            return None
        return {
            "symbol": sym,
            "label": lbl,
            "market": mkt,
            "note": note,
            "price": res["price"],
            "chg_1d": res["chg_1d"],
            "chg_5d": res["chg_5d"],
            "short_score": res["short"]["score"],
            "swing_score": res["swing"]["score"],
            "swing_verdict": res["swing"]["verdict"],
            "long_score": res["long"]["score"],
            "rsi": res["rsi"],
            "disp20": res["disparity_20"],
            "above_20_days": res["above_20_days"],
            "vol_ratio": res["vol_ratio"],
            "rs_20d": res["rs_20d"],
            "dd_52w": res["dd_52w"],
            "is_squeeze": res["is_squeeze"],
            "bb_bw": res["bb_bw"],
            "cloud": res["cloud_state"],
        }

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for row in ex.map(_worker, items_tuple):
            if row:
                results.append(row)
    return results


@st.cache_data(ttl=600, show_spinner=False)
def fetch_sector_rrg_data() -> List[Dict]:
    bench_df = fetch_ohlcv_daily("^GSPC", "INDEX")
    if bench_df.empty or len(bench_df) < 40:
        return []
    bench_close = bench_df["Close"]

    def _one(entry):
        sym, name, mkt = entry
        df = fetch_ohlcv_daily(sym, mkt)
        if df.empty or len(df) < 40:
            return None
        joined = pd.concat([df["Close"].rename("etf"), bench_close.rename("bench")], axis=1).dropna()
        if len(joined) < 35:
            return None
        rel = (joined["etf"] / joined["bench"]) * 100.0
        rs_ratio = 100.0 + ((rel / rel.rolling(20).mean()) - 1.0) * 100.0
        rs_smooth = rs_ratio.rolling(5).mean()
        rs_mom = 100.0 + ((rs_smooth / rs_smooth.shift(5)) - 1.0) * 100.0 * 3.0

        valid = pd.DataFrame({"x": rs_smooth, "y": rs_mom}).dropna()
        if len(valid) < 6:
            return None

        x_now, y_now = float(valid["x"].iloc[-1]), float(valid["y"].iloc[-1])
        x_prev, y_prev = float(valid["x"].iloc[-6]), float(valid["y"].iloc[-6])

        c = float(joined["etf"].iloc[-1])
        p1 = float(joined["etf"].iloc[-2])
        p5 = float(joined["etf"].iloc[-6])

        if x_now >= 100.0 and y_now >= 100.0:
            quad = "🚀 주도 (Leading)"
            q_key = "leading"
        elif x_now < 100.0 and y_now >= 100.0:
            quad = "🌱 다음 순환매 후보 (Improving)"
            q_key = "improving"
        elif x_now >= 100.0 and y_now < 100.0:
            quad = "⚠️ 힘 빠짐 (Weakening)"
            q_key = "weakening"
        else:
            quad = "🧊 소외 (Lagging)"
            q_key = "lagging"

        return {
            "symbol": sym,
            "name": name,
            "price": c,
            "chg_1d": ((c / p1) - 1.0) * 100.0 if p1 > 0 else 0.0,
            "chg_5d": ((c / p5) - 1.0) * 100.0 if p5 > 0 else 0.0,
            "x": x_now,
            "y": y_now,
            "x_prev": x_prev,
            "y_prev": y_prev,
            "quad": quad,
            "q_key": q_key,
        }

    rows = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for r in ex.map(_one, SECTOR_FLOW_ETFS):
            if r:
                rows.append(r)
    rows.sort(key=lambda x: x["chg_5d"], reverse=True)
    return rows


def build_rrg_chart(rrg_rows: List[Dict]) -> go.Figure:
    p = get_theme_palette()
    xs = [r["x"] for r in rrg_rows] + [r["x_prev"] for r in rrg_rows]
    ys = [r["y"] for r in rrg_rows] + [r["y_prev"] for r in rrg_rows]
    x_pad = max(3.5, max(abs(v - 100.0) for v in xs) * 1.28)
    y_pad = max(3.5, max(abs(v - 100.0) for v in ys) * 1.28)
    x_min, x_max = 100.0 - x_pad, 100.0 + x_pad
    y_min, y_max = 100.0 - y_pad, 100.0 + y_pad

    fig = go.Figure()

    # 4사분면 음영 배경
    fig.add_shape(type="rect", x0=100, y0=100, x1=x_max, y1=y_max, fillcolor="rgba(15,169,104,0.08)", line_width=0)
    fig.add_shape(type="rect", x0=x_min, y0=100, x1=100, y1=y_max, fillcolor="rgba(49,130,246,0.09)", line_width=0)
    fig.add_shape(type="rect", x0=100, y0=y_min, x1=x_max, y1=100, fillcolor="rgba(245,166,35,0.08)", line_width=0)
    fig.add_shape(type="rect", x0=x_min, y0=y_min, x1=100, y1=100, fillcolor="rgba(240,68,82,0.06)", line_width=0)

    fig.add_vline(x=100, line_dash="dash", line_color=p["muted"], line_width=1.1)
    fig.add_hline(y=100, line_dash="dash", line_color=p["muted"], line_width=1.1)

    q_colors = {
        "leading": p["green"],
        "improving": p["accent"],
        "weakening": p["yellow"],
        "lagging": p["up"],
    }

    for r in rrg_rows:
        col = q_colors[r["q_key"]]
        # 5일 전 -> 오늘 이동 궤적 선
        fig.add_trace(
            go.Scatter(
                x=[r["x_prev"], r["x"]],
                y=[r["y_prev"], r["y"]],
                mode="lines+markers",
                line=dict(color=col, width=2.2),
                marker=dict(size=[5, 11], symbol=["circle", "diamond"], color=col),
                showlegend=False,
                hoverinfo="skip",
            )
        )
        # 오늘 위치 라벨
        fig.add_trace(
            go.Scatter(
                x=[r["x"]],
                y=[r["y"]],
                mode="text",
                text=[f"<b>{r['name']}</b>"],
                textposition="top center",
                textfont=dict(size=11, color=p["text"]),
                showlegend=False,
                hovertemplate=(
                    f"<b>{r['name']} ({r['symbol']})</b><br>"
                    f"위치: {r['quad']}<br>"
                    f"상대강도(X): {r['x']:.1f} (5일전 {r['x_prev']:.1f})<br>"
                    f"모멘텀(Y): {r['y']:.1f} (5일전 {r['y_prev']:.1f})<br>"
                    f"5일 수익률: {r['chg_5d']:+.2f}%<extra></extra>"
                ),
            )
        )

    # 사분면 안내 라벨
    fig.add_annotation(x=x_max - x_pad * 0.04, y=y_max - y_pad * 0.06, text="🚀 주도 (Leading)", showarrow=False, xanchor="right", font=dict(color=p["green"], size=11.5))
    fig.add_annotation(x=x_min + x_pad * 0.04, y=y_max - y_pad * 0.06, text="🌱 다음 순환매 후보 (Improving)", showarrow=False, xanchor="left", font=dict(color=p["accent"], size=11.5))
    fig.add_annotation(x=x_max - x_pad * 0.04, y=y_min + y_pad * 0.06, text="⚠️ 힘 빠짐 (Weakening)", showarrow=False, xanchor="right", font=dict(color=p["yellow"], size=11.5))
    fig.add_annotation(x=x_min + x_pad * 0.04, y=y_min + y_pad * 0.06, text="🧊 소외 (Lagging)", showarrow=False, xanchor="left", font=dict(color=p["up"], size=11.5))

    fig.update_layout(
        height=400,
        margin=dict(l=16, r=16, t=16, b=36),
        plot_bgcolor=p["plot_bg"],
        paper_bgcolor=p["paper_bg"],
        font=dict(color=p["text"], size=11),
        xaxis=dict(title="S&P500 대비 상대강도 (RS-Ratio · 100 이상 강세)", range=[x_min, x_max], showgrid=True, gridcolor=p["grid"]),
        yaxis=dict(title="수급 가속도 (RS-Momentum · 100 이상 반등 가속)", range=[y_min, y_max], showgrid=True, gridcolor=p["grid"]),
    )
    return fig


def get_all_scannable_stocks() -> Tuple[Tuple[str, str, str, str], ...]:
    seen = set()
    items = []
    for t_name, t_info in SECTOR_THEMES.items():
        if "글로벌 핵심 지수" in t_name:
            continue
        clean_t = re.sub(r"[^\w\s가-힣·]", "", t_name).strip()
        for sym, lbl, mkt, note in t_info["items"]:
            if sym not in seen and mkt != "INDEX":
                seen.add(sym)
                items.append((sym, lbl, mkt, f"{clean_t} · {note}"))
    return tuple(items)


def render_sector_theme_tab() -> None:
    p = get_theme_palette()
    st.markdown("### 🧭 미국 섹터 순환매 지도 (RRG 4사분면 · 다음 순환매 후보 추적)")
    st.caption("원(●)이 5거래일 전, 마름모(◆)가 오늘 위치입니다. 왼쪽 위 [🌱 다음 순환매 후보]에 진입한 섹터가 바닥에서 돈이 먼저 붙는 자리입니다.")

    with st.spinner("미국 대표 섹터 ETF 순환매 좌표 계산 중..."):
        rrg_rows = fetch_sector_rrg_data()

    if rrg_rows:
        g_c1, g_c2 = st.columns([3.2, 2.0])
        with g_c1:
            st.plotly_chart(build_rrg_chart(rrg_rows), use_container_width=True)
        with g_c2:
            groups = {
                "improving": ("🌱 다음 순환매 후보 (바닥 반등 가속)", p["accent"], p["info_bg"]),
                "leading": ("🚀 현재 주도 섹터 (강세 지속)", p["green"], p["good_bg"]),
                "weakening": ("⚠️ 힘 빠짐 (차익·교체 경계)", p["yellow"], p["warn_bg"]),
                "lagging": ("🧊 소외 섹터 (관망)", p["up"], p["danger_bg"]),
            }
            for qk, (q_title, q_col, q_bg) in groups.items():
                matched = [r for r in rrg_rows if r["q_key"] == qk]
                if matched:
                    tags = "".join(
                        f'<span class="dh-badge" style="color:{q_col};">{r["name"]} ({r["chg_5d"]:+.1f}%)</span>'
                        for r in matched
                    )
                else:
                    tags = '<span class="dh-sub">해당 섹터 없음</span>'
                st.markdown(
                    f'<div style="background:{q_bg};border:1px solid {q_col};border-radius:11px;padding:9px 11px;margin-bottom:8px;">'
                    f'<div style="font-weight:800;font-size:0.84rem;color:{q_col};margin-bottom:4px;">{q_title}</div>'
                    f"<div>{tags}</div></div>",
                    unsafe_allow_html=True,
                )

        # 5일 강세 순 10개 섹터 ETF 미니 바
        f_cols = st.columns(5)
        for i, fl in enumerate(rrg_rows):
            c1d = p["up"] if fl["chg_1d"] >= 0 else p["down"]
            c5d = p["up"] if fl["chg_5d"] >= 0 else p["down"]
            with f_cols[i % 5]:
                st.markdown(
                    f'<div class="dh-mini">'
                    f'<div style="display:flex;justify-content:space-between;">'
                    f'<b>{fl["name"]}</b><span class="dh-sub">{fl["symbol"]}</span></div>'
                    f'<div style="margin-top:4px;font-size:0.82rem;">'
                    f'1일 <b style="color:{c1d};">{fmt_pct(fl["chg_1d"])}</b> · '
                    f'5일 <b style="color:{c5d};">{fmt_pct(fl["chg_5d"])}</b>'
                    f"</div></div>",
                    unsafe_allow_html=True,
                )

    st.markdown("---")

    # 🔥 전체 테마 자동 발굴 스캐너
    sc_h1, sc_h2 = st.columns([3.5, 1.8])
    with sc_h1:
        st.markdown("### 🔥 전체 테마 자동 발굴 스캐너 (신호 검색기)")
        st.caption("12대 테마 핵심 종목을 한 번에 스캔해 단타·돌파·눌림목·스퀴즈 TOP 5를 자동 추출합니다.")
    with sc_h2:
        if st.button("🚀 전 종목 자동 발굴 스캔 실행", type="primary", use_container_width=True):
            st.session_state["run_all_scanner"] = True

    if st.session_state.get("run_all_scanner"):
        all_universe = get_all_scannable_stocks()
        with st.spinner(f"전체 {len(all_universe)}개 핵심 종목 정밀 스캔 중... (10분간 캐시 저장)"):
            scanned = scan_symbol_list(all_universe)

        if scanned:
            top_short = sorted(scanned, key=lambda x: (x["short_score"], x["vol_ratio"]), reverse=True)[:5]
            fresh_20 = [x for x in scanned if 1 <= x["above_20_days"] <= 5]
            top_break = sorted(fresh_20 if len(fresh_20) >= 3 else scanned, key=lambda x: x["swing_score"], reverse=True)[:5]
            top_long = sorted(scanned, key=lambda x: (x["long_score"], -x["rsi"]), reverse=True)[:5]
            sqz_list = [x for x in scanned if x["is_squeeze"]]
            top_sqz = sorted(sqz_list if len(sqz_list) >= 3 else scanned, key=lambda x: (x["is_squeeze"], -x["bb_bw"], x["swing_score"]), reverse=True)[:5]

            sc_tabs = st.tabs([
                "⚡ 단타 수급 폭발 TOP 5",
                "🌊 20일선 신규 돌파 TOP 5",
                "🐢 황금 눌림목 · 장투 TOP 5",
                "💥 스퀴즈 폭발 임박 TOP 5",
            ])

            def render_top5_list(tab_obj, items_list: List[Dict], key_prefix: str):
                with tab_obj:
                    for rank, r in enumerate(items_list, 1):
                        c1 = p["up"] if r["chg_1d"] >= 0 else p["down"]
                        rc1, rc2 = st.columns([4.6, 1.2])
                        rc1.markdown(
                            f'<div class="dh-mini" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">'
                            f'<div><b>#{rank} {html.escape(r["label"])}</b> <span class="dh-sub">({html.escape(r["note"][:26])})</span><br>'
                            f'<span class="dh-badge">⚡ 단타 {r["short_score"]}</span>'
                            f'<span class="dh-badge">🌊 스윙 {r["swing_score"]}</span>'
                            f'<span class="dh-badge">🐢 장투 {r["long_score"]}</span>'
                            f'<span class="dh-badge">거래량 {r["vol_ratio"]:.1f}x</span>'
                            f'<span class="dh-badge">20일 {r["above_20_days"]}일차</span>'
                            f'<span class="dh-badge">RS {r["rs_20d"]:+.1f}%p</span></div>'
                            f'<div style="text-align:right;"><b>{fmt_price(r["price"], r["market"])}</b><br>'
                            f'<span style="color:{c1};font-weight:700;font-size:0.82rem;">{fmt_pct(r["chg_1d"])}</span></div>'
                            f"</div>",
                            unsafe_allow_html=True,
                        )
                        if rc2.button("차트 →", key=f"scan_{key_prefix}_{r['symbol']}", use_container_width=True):
                            select_and_open_chart(r["symbol"], r["label"], r["market"])
                            st.rerun()

            render_top5_list(sc_tabs[0], top_short, "short")
            render_top5_list(sc_tabs[1], top_break, "break")
            render_top5_list(sc_tabs[2], top_long, "long")
            render_top5_list(sc_tabs[3], top_sqz, "sqz")

    st.markdown("---")
    st.markdown("### 🏷️ 트렌드 테마별 관련 종목 스캔")
    theme_names = list(SECTOR_THEMES.keys())
    for r_start in range(0, len(theme_names), 4):
        cols = st.columns(4)
        for j, t_name in enumerate(theme_names[r_start : r_start + 4]):
            is_active = st.session_state["selected_sector_theme"] == t_name
            if cols[j].button(
                t_name,
                key=f"theme_btn_{r_start}_{j}",
                type="primary" if is_active else "secondary",
                use_container_width=True,
            ):
                st.session_state["selected_sector_theme"] = t_name
                st.rerun()

    sel_theme = st.session_state["selected_sector_theme"]
    t_info = SECTOR_THEMES[sel_theme]
    st.markdown(
        f'<div class="dh-card" style="margin-top:8px;">'
        f'<div style="font-size:1.1rem;font-weight:800;">{sel_theme}</div>'
        f'<div class="dh-sub">{t_info["desc"]}</div>'
        f"</div>",
        unsafe_allow_html=True,
    )

    sort_by = st.radio(
        "정렬 기준",
        ["스윙 점수 순", "단타 점수 순", "장투 점수 순", "시장대비 강도(RS) 순", "당일 등락률 순"],
        horizontal=True,
    )

    with st.spinner(f"{sel_theme} 관련 종목 정밀 스캔 중..."):
        rows = scan_symbol_list(tuple(t_info["items"]))

    if not rows:
        st.warning("테마 종목 데이터를 불러오지 못했습니다. 잠시 후 새로고침해 주세요.")
        return

    sort_keys = {
        "스윙 점수 순": lambda x: x["swing_score"],
        "단타 점수 순": lambda x: x["short_score"],
        "장투 점수 순": lambda x: x["long_score"],
        "시장대비 강도(RS) 순": lambda x: x["rs_20d"],
        "당일 등락률 순": lambda x: x["chg_1d"],
    }
    rows.sort(key=sort_keys[sort_by], reverse=True)

    for idx in range(0, len(rows), 2):
        c_pair = st.columns(2)
        for j, r in enumerate(rows[idx : idx + 2]):
            c1 = p["up"] if r["chg_1d"] >= 0 else p["down"]
            c5 = p["up"] if r["chg_5d"] >= 0 else p["down"]
            sh_color = p["green"] if r["short_score"] >= 60 else (p["yellow"] if r["short_score"] >= 45 else p["up"])
            sw_color = p["green"] if r["swing_score"] >= 60 else (p["yellow"] if r["swing_score"] >= 45 else p["up"])
            lg_color = p["green"] if r["long_score"] >= 60 else (p["yellow"] if r["long_score"] >= 45 else p["up"])
            with c_pair[j]:
                st.markdown(
                    f'<div class="dh-card">'
                    f'<div style="display:flex;justify-content:space-between;align-items:flex-start;">'
                    f'<div><span class="dh-badge">{r["market"]}</span><b>{html.escape(r["label"])}</b>'
                    f'<div class="dh-sub" style="margin-top:2px;">{html.escape(r["note"])}</div></div>'
                    f'<div style="text-align:right;">'
                    f'<div style="font-weight:800;font-size:1.05rem;">{fmt_price(r["price"], r["market"])}</div>'
                    f'<div style="font-size:0.8rem;font-weight:700;">'
                    f'<span style="color:{c1};">1D {fmt_pct(r["chg_1d"])}</span> · '
                    f'<span style="color:{c5};">5D {fmt_pct(r["chg_5d"])}</span></div></div></div>'
                    f'<div style="display:flex;gap:4px;flex-wrap:wrap;margin-top:8px;">'
                    f'<span class="dh-badge" style="color:{sh_color};">⚡ 단타 {r["short_score"]}</span>'
                    f'<span class="dh-badge" style="color:{sw_color};">🌊 스윙 {r["swing_score"]}</span>'
                    f'<span class="dh-badge" style="color:{lg_color};">🐢 장투 {r["long_score"]}</span>'
                    f'<span class="dh-badge">RS {r["rs_20d"]:+.1f}%p</span>'
                    f'<span class="dh-badge">RSI {r["rsi"]:.0f}</span>'
                    f"</div></div>",
                    unsafe_allow_html=True,
                )
                b1, b2 = st.columns([2.2, 1])
                if b1.button(
                    f"📊 {r['symbol']} 정밀 차트 진단 →",
                    key=f"thm_go_{sel_theme}_{r['symbol']}",
                    use_container_width=True,
                ):
                    select_and_open_chart(r["symbol"], r["label"], r["market"])
                    st.rerun()
                if b2.button("⭐ 담기", key=f"thm_add_{sel_theme}_{r['symbol']}", use_container_width=True):
                    add_to_portfolio({"symbol": r["symbol"], "label": r["label"], "market": r["market"]})
                    st.toast(f"{r['label']} 포트폴리오에 추가됨")


# ==============================================================================
# TAB 3: 📋 포트폴리오 신호판 (+ 동조화·상관관계 히트맵 & 쏠림 경고)
# ==============================================================================
@st.cache_data(ttl=600, show_spinner=False)
def compute_portfolio_correlation(items_tuple: Tuple[Tuple[str, str, str], ...]) -> pd.DataFrame:
    series_map = {}
    for sym, lbl, mkt in items_tuple[:14]:
        df = fetch_ohlcv_daily(sym, mkt)
        if not df.empty and len(df) >= 30:
            short_nm = f"{lbl.split('(')[0].strip()} ({sym})"
            s = df["Close"].copy()
            s = s[s.index.dayofweek < 5]
            series_map[short_nm] = s
    if len(series_map) < 2:
        return pd.DataFrame()
    combined = pd.concat(series_map, axis=1).sort_index().ffill()
    rets = combined.pct_change().tail(90)
    return rets.corr(min_periods=20)


def render_portfolio_tab() -> None:
    p = get_theme_palette()
    st.markdown("### 📋 내 포트폴리오 · 고정 관심 종목 통합 신호판")
    all_items, seen = [], set()
    for grp_name, lst in [
        ("포트폴리오", st.session_state["portfolio"]),
        ("고정 관심", st.session_state["fixed_watchlist"]),
    ]:
        for x in lst:
            if x["symbol"] not in seen:
                seen.add(x["symbol"])
                all_items.append((x["symbol"], x["label"], x["market"], grp_name))

    if not all_items:
        st.info("등록된 종목이 없습니다. 왼쪽 사이드바나 종목 화면에서 추가해 주세요.")
        return

    with st.spinner("포트폴리오 전 종목 단타·스윙·장투·상대강도 계산 중..."):
        rows = scan_symbol_list(tuple(all_items))

    if not rows:
        st.warning("시세를 불러올 수 있는 종목이 없습니다.")
        return

    for r in rows:
        sym = r["symbol"]
        avg_cost = float(st.session_state["holdings"].get(sym, 0.0) or 0.0)
        pnl_str = ""
        if avg_cost > 0:
            pnl = ((r["price"] / avg_cost) - 1.0) * 100.0
            pnl_c = p["up"] if pnl >= 0 else p["down"]
            pnl_str = f' · <b style="color:{pnl_c};">평단 손익 {pnl:+.1f}%</b>'

        c1 = p["up"] if r["chg_1d"] >= 0 else p["down"]
        sh_c = p["green"] if r["short_score"] >= 60 else (p["yellow"] if r["short_score"] >= 45 else p["up"])
        sw_c = p["green"] if r["swing_score"] >= 60 else (p["yellow"] if r["swing_score"] >= 45 else p["up"])
        lg_c = p["green"] if r["long_score"] >= 60 else (p["yellow"] if r["long_score"] >= 45 else p["up"])

        col_info, col_btn = st.columns([4.5, 1.3])
        with col_info:
            st.markdown(
                f'<div class="dh-card">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">'
                f'<div><span class="dh-badge">{r["note"]}</span><b>{html.escape(r["label"])}</b>{pnl_str}</div>'
                f'<div><b>{fmt_price(r["price"], r["market"])}</b> '
                f'<span style="color:{c1};font-weight:700;">({fmt_pct(r["chg_1d"])})</span></div></div>'
                f'<div style="margin-top:7px;">'
                f'<span class="dh-badge" style="color:{sh_c};">⚡ 단타 {r["short_score"]}점</span>'
                f'<span class="dh-badge" style="color:{sw_c};">🌊 스윙 {r["swing_score"]}점 ({r["swing_verdict"]})</span>'
                f'<span class="dh-badge" style="color:{lg_c};">🐢 장투 {r["long_score"]}점</span>'
                f'<span class="dh-badge">RS {r["rs_20d"]:+.1f}%p</span>'
                f'<span class="dh-badge">20일선 {r["disp20"]:+.1f}%</span>'
                f'<span class="dh-badge">RSI {r["rsi"]:.1f}</span>'
                f"</div></div>",
                unsafe_allow_html=True,
            )
        with col_btn:
            st.write("")
            if st.button("차트 진단 →", key=f"port_go_{sym}", type="primary", use_container_width=True):
                select_and_open_chart(sym, r["label"], r["market"])
                st.rerun()

    # ⚖️ 포트폴리오 동조화(상관관계) & 쏠림 경고
    if len(all_items) >= 2:
        st.markdown("---")
        st.markdown("### ⚖️ 포트폴리오 동조화(상관관계) & 쏠림 경고")
        st.caption("최근 90거래일 수익률 기준입니다. 상관계수가 +0.70 이상이면 하락장에 두 종목이 한꺼번에 흔들릴 위험이 큽니다.")

        corr_in = tuple((x[0], x[1], x[2]) for x in all_items)
        corr_df = compute_portfolio_correlation(corr_in)
        if not corr_df.empty and len(corr_df) >= 2:
            high_pairs = []
            cols_list = list(corr_df.columns)
            for i in range(len(cols_list)):
                for j in range(i + 1, len(cols_list)):
                    val = corr_df.iloc[i, j]
                    if pd.notna(val) and float(val) >= 0.70:
                        high_pairs.append((cols_list[i], cols_list[j], float(val)))
            high_pairs.sort(key=lambda x: x[2], reverse=True)

            hc1, hc2 = st.columns([2.6, 2.0])
            with hc1:
                z_vals = corr_df.round(2).to_numpy()
                fig_hm = go.Figure(
                    data=go.Heatmap(
                        z=z_vals,
                        x=cols_list,
                        y=cols_list,
                        zmin=-1,
                        zmax=1,
                        colorscale="RdBu_r",
                        text=np.round(z_vals, 2),
                        texttemplate="%{text:.2f}",
                        textfont={"size": 11},
                    )
                )
                fig_hm.update_layout(
                    height=340,
                    margin=dict(l=10, r=10, t=12, b=10),
                    plot_bgcolor=p["plot_bg"],
                    paper_bgcolor=p["paper_bg"],
                    font=dict(color=p["text"], size=10.5),
                )
                st.plotly_chart(fig_hm, use_container_width=True)

            with hc2:
                # 시장 비중 요약
                mkt_cnt: Dict[str, int] = {}
                for _, _, m, _ in all_items:
                    mkt_cnt[m] = mkt_cnt.get(m, 0) + 1
                mkt_pills = "".join(f'<span class="dh-badge">{k}: {v}종목</span>' for k, v in mkt_cnt.items())
                st.markdown(
                    f'<div class="dh-card">'
                    f'<div style="font-weight:800;margin-bottom:6px;">🌐 시장별 분포</div>'
                    f"<div>{mkt_pills}</div></div>",
                    unsafe_allow_html=True,
                )

                if high_pairs:
                    pair_lines = "".join(
                        f'<div style="margin-bottom:4px;">• <b>{html.escape(a)}</b> ↔ <b>{html.escape(b)}</b> : <b style="color:{p["up"]};">상관계수 {v:+.2f}</b></div>'
                        for a, b, v in high_pairs[:6]
                    )
                    st.markdown(
                        f'<div class="dh-card-danger">'
                        f'<div style="font-weight:800;color:{p["up"]};margin-bottom:6px;">🚨 높은 동조화(쏠림) 경고 ({len(high_pairs)}쌍)</div>'
                        f'<div style="font-size:0.84rem;line-height:1.5;">{pair_lines}</div>'
                        f'<div class="dh-sub" style="margin-top:6px;">같은 방향으로 움직이는 비중이 크면 조정 시 체감 낙폭이 커집니다. 비중을 나눠 관리하세요.</div>'
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                else:
                    st.markdown(
                        f'<div class="dh-card" style="border-color:{p["green"]};background:{p["good_bg"]};">'
                        f'<div style="font-weight:800;color:{p["green"]};">✅ 동조화 양호 (분산 균형)</div>'
                        f'<div class="dh-sub" style="margin-top:4px;">상관계수 0.70 이상으로 과도하게 겹치는 종목 쌍이 없습니다.</div>'
                        f"</div>",
                        unsafe_allow_html=True,
                    )


# ==============================================================================
# TAB 4: 🗞️ 모닝 신문 · 이슈 뉴스 (통합판 · 8대 큐레이터 · 자동 한글 번역)
# ==============================================================================
def render_article_list_html(articles: List[Dict], show_orig: bool = True) -> str:
    if not articles:
        return '<div class="dh-sub">해당 기간에 수집된 최신 기사가 없습니다.</div>'
    blocks = []
    for a in articles:
        ko_t = html.escape(a.get("title_ko") or a.get("title_orig") or "")
        orig_t = html.escape(a.get("title_orig") or "")
        link = html.escape(a.get("link") or "#")
        src = html.escape(a.get("source") or "")
        pub = html.escape(a.get("published") or "")
        orig_line = (
            f'<div class="dh-orig-title">{orig_t}</div>'
            if show_orig and orig_t and orig_t != ko_t
            else ""
        )
        blocks.append(
            f'<div class="dh-news-item">'
            f'<a href="{link}" target="_blank">{ko_t}</a>'
            f"{orig_line}"
            f'<div class="dh-sub" style="font-size:0.73rem;margin-top:2px;">{src} · {pub}</div>'
            f"</div>"
        )
    return "".join(blocks)


def render_merged_news_tab() -> None:
    today_str = dt.datetime.now().strftime("%Y년 %m월 %d일 (%a)")

    h_c1, h_c2 = st.columns([3.5, 1.7])
    with h_c1:
        st.markdown(
            f'<div class="dh-card">'
            f'<div class="dh-sub">DU-HONEY MARKET CURATOR · {today_str}</div>'
            f'<div class="dh-title" style="font-size:1.5rem;">🗞️ 모닝 신문 · 분야별 이슈 큐레이터</div>'
            f'<div class="dh-sub">미국 영문 뉴스·글로벌 신기술은 자동 한글 번역됩니다. 호재와 리스크를 함께 보고 차트로 최종 확정하세요.</div>'
            f"</div>",
            unsafe_allow_html=True,
        )
    with h_c2:
        win_choice = st.radio(
            "기사 기간",
            ["최근 7일 (주간 신문)", "최근 1일 (당일 이슈)"],
            index=0 if st.session_state["news_window"] == "7d" else 1,
        )
        st.session_state["news_window"] = "7d" if "7일" in win_choice else "1d"
        show_en_sub = st.checkbox("영문 원제목 함께 표시", value=True)

    when_code = st.session_state["news_window"]
    when_label = "최근 7일" if when_code == "7d" else "최근 24시간"

    # 종목 · 키워드 실시간 뉴스 검색
    st.markdown("#### 🔍 종목 · 키워드 실시간 뉴스 검색")
    chip_cols = st.columns(len(QUICK_NEWS_CHIPS))
    for i, (c_lbl, c_q, c_is_ko) in enumerate(QUICK_NEWS_CHIPS):
        if chip_cols[i].button(c_lbl, key=f"qchip_{i}", use_container_width=True):
            st.session_state["news_query"] = c_q
            st.session_state["news_lang"] = "한국어 뉴스" if c_is_ko else "미국 영문 뉴스 (자동 한글 번역)"
            st.rerun()

    sc1, sc2 = st.columns([3.0, 2.2])
    with sc1:
        search_kw = st.text_input(
            "검색어 (종목명·티커·이슈 키워드)",
            value=st.session_state.get("news_query", ""),
            placeholder="예: NVDA, 코닝, 원전, 금리, 반도체 관세, 솔라나...",
            label_visibility="collapsed",
        )
        st.session_state["news_query"] = search_kw
    with sc2:
        lang_opts = ["미국 영문 뉴스 (자동 한글 번역)", "한국어 뉴스"]
        cur_lang_idx = 0 if st.session_state.get("news_lang") == lang_opts[0] else 1
        lang_pick = st.radio(
            "뉴스 언어",
            lang_opts,
            index=cur_lang_idx,
            horizontal=True,
            label_visibility="collapsed",
        )
        st.session_state["news_lang"] = lang_pick

    if search_kw.strip():
        is_ko_search = lang_pick == "한국어 뉴스"
        with st.spinner("실시간 뉴스 수집 및 자동 번역 중..."):
            searched_arts = fetch_google_news_rss(
                search_kw.strip(),
                when=when_code,
                limit=8,
                lang_ko=is_ko_search,
                auto_translate=(not is_ko_search),
            )
        st.markdown(
            f'<div class="dh-card">'
            f'<div style="font-weight:800;margin-bottom:6px;">🔎 "{html.escape(search_kw.strip())}" 검색 결과 ({when_label} · {lang_pick})</div>'
            f"{render_article_list_html(searched_arts, show_orig=show_en_sub)}"
            f"</div>",
            unsafe_allow_html=True,
        )

    st.markdown("---")

    # 8대 분야별 이슈 큐레이터
    st.markdown(f"#### 🎯 분야별 핵심 이슈 큐레이터 ({when_label} · 영문 자동 한글 번역)")
    cur_filters = [("ALL", "📰 전체 8대 큐레이터 한눈에")] + [(c["id"], c["title"]) for c in ISSUE_CURATORS]

    for row_i in range(0, len(cur_filters), 3):
        f_cols = st.columns(3)
        for j, (cid, ctitle) in enumerate(cur_filters[row_i : row_i + 3]):
            is_act = st.session_state["selected_curator"] == cid
            if f_cols[j].button(
                ctitle,
                key=f"cur_btn_{cid}",
                type="primary" if is_act else "secondary",
                use_container_width=True,
            ):
                st.session_state["selected_curator"] = cid
                st.rerun()

    sel_cid = st.session_state["selected_curator"]
    target_curators = ISSUE_CURATORS if sel_cid == "ALL" else [c for c in ISSUE_CURATORS if c["id"] == sel_cid]
    per_limit = 5 if sel_cid == "ALL" else 10

    def _fetch_curator(cur_obj):
        arts = fetch_google_news_rss(
            cur_obj["query"],
            when=when_code,
            limit=per_limit,
            lang_ko=False,
            auto_translate=True,
        )
        return cur_obj["id"], arts

    curator_results: Dict[str, List[Dict]] = {}
    with st.spinner("미국 주요 이슈 뉴스 수집 및 자동 한글 번역 중..."):
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
            for cid, arts in ex.map(_fetch_curator, target_curators):
                curator_results[cid] = arts

    all_brief_lines = []
    if len(target_curators) == 1:
        c_obj = target_curators[0]
        arts = curator_results.get(c_obj["id"], [])
        for a in arts:
            all_brief_lines.append(f"[{c_obj['title']}] {a['title_ko']}")
        card_cls = "dh-card-danger" if c_obj["is_risk"] else "dh-card"
        st.markdown(
            f'<div class="{card_cls}" style="margin-top:8px;">'
            f'<div style="font-weight:800;font-size:1.05rem;">{c_obj["title"]}</div>'
            f'<div class="dh-sub" style="margin-bottom:8px;">{c_obj["desc"]}</div>'
            f"{render_article_list_html(arts, show_orig=show_en_sub)}"
            f"</div>",
            unsafe_allow_html=True,
        )
    else:
        for r_i in range(0, len(target_curators), 2):
            cols = st.columns(2)
            for j, c_obj in enumerate(target_curators[r_i : r_i + 2]):
                arts = curator_results.get(c_obj["id"], [])
                for a in arts[:3]:
                    all_brief_lines.append(f"[{c_obj['title']}] {a['title_ko']}")
                card_cls = "dh-card-danger" if c_obj["is_risk"] else "dh-card"
                cols[j].markdown(
                    f'<div class="{card_cls}" style="margin-top:6px;">'
                    f'<div style="font-weight:800;font-size:0.98rem;">{c_obj["title"]}</div>'
                    f'<div class="dh-sub" style="font-size:0.76rem;margin-bottom:6px;">{c_obj["desc"]}</div>'
                    f"{render_article_list_html(arts, show_orig=show_en_sub)}"
                    f"</div>",
                    unsafe_allow_html=True,
                )

    # 국내 증시 이슈 + Hacker News 자동 번역
    st.markdown(f"#### 🇰🇷 국내 증시 핵심 이슈 & 🔬 글로벌 신기술 레이더 ({when_label})")
    b_c1, b_c2 = st.columns(2)
    with b_c1:
        for kr_title, kr_q in KR_MARKET_NEWS_TOPICS:
            kr_arts = fetch_google_news_rss(kr_q, when=when_code, limit=4, lang_ko=True, auto_translate=False)
            for a in kr_arts[:2]:
                all_brief_lines.append(f"[{kr_title}] {a['title_ko']}")
            st.markdown(
                f'<div class="dh-card">'
                f'<div style="font-weight:800;font-size:0.96rem;margin-bottom:6px;">{kr_title}</div>'
                f"{render_article_list_html(kr_arts, show_orig=False)}"
                f"</div>",
                unsafe_allow_html=True,
            )

    with b_c2:
        hn_items = fetch_hacker_news_ko("AI chip semiconductor energy robotics", limit=8)
        hn_blocks = []
        for h in hn_items:
            ko_t = html.escape(h["title_ko"])
            orig_t = html.escape(h["title_orig"])
            orig_line = f'<div class="dh-orig-title">{orig_t}</div>' if show_en_sub and orig_t != ko_t else ""
            hn_blocks.append(
                f'<div class="dh-news-item">'
                f'<a href="{html.escape(h["url"])}" target="_blank">{ko_t}</a>'
                f"{orig_line}"
                f'<div class="dh-sub" style="font-size:0.73rem;">▲ {h["points"]} pts · {h["date"]}</div>'
                f"</div>"
            )
        hn_html = "".join(hn_blocks) if hn_blocks else '<div class="dh-sub">최신 기술 화제글을 불러오지 못했습니다.</div>'
        st.markdown(
            f'<div class="dh-card">'
            f'<div style="font-weight:800;font-size:0.96rem;margin-bottom:6px;">🔬 글로벌 개발자·신기술 화제글 (Hacker News · 자동 번역)</div>'
            f"{hn_html}</div>",
            unsafe_allow_html=True,
        )

    with st.expander("📋 오늘/이번 주 핵심 이슈 통째로 복사 (Gemini 브리핑·수혜주 정리 요청용)", expanded=False):
        brief_text = (
            f"아래 {when_label} 글로벌·국내 핵심 이슈 헤드라인을 보고, "
            "① 지금 돈이 몰리는 핵심 테마 3가지 ② 꼭 경계해야 할 악재/리스크 ③ 차트로 점검해 볼 만한 관련 섹터·종목을 사설처럼 요약해 줘.\n\n"
            + "\n".join(all_brief_lines[:28])
        )
        st.code(brief_text, language="text")


# ==============================================================================
# 11. 활성 탭 라우팅
# ==============================================================================
active = st.session_state["active_tab"]
if active == "📊 차트 정밀 진단":
    render_diagnosis_tab()
elif active == "🏷️ 섹터 · 테마 레이더":
    render_sector_theme_tab()
elif active == "📋 포트폴리오 신호판":
    render_portfolio_tab()
else:
    render_merged_news_tab()

st.markdown(
    '<div class="dh-sub" style="text-align:center;margin-top:24px;font-size:0.76rem;">'
    "※ 본 대시보드의 차트 점수·가격대·순환매 지표·자동 번역 뉴스는 투자 판단을 돕는 참고 자료이며, 최종 투자 판단과 책임은 투자자 본인에게 있습니다."
    "</div>",
    unsafe_allow_html=True,
)
