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
SEC_HEADERS = {"User-Agent": "DuHoneyChartDashboard/3.0 contact@example.com"}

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
    "VRT": "0001674101",
    "ANET": "0001596532",
    "CEG": "0001868275",
    "VST": "0001692819",
    "IONQ": "0001824920",
    "RKLB": "0001819994",
    "LLY": "0000059478",
    "LMT": "0000936468",
}

NEWS_KEYWORDS_PRESETS = [
    ("반도체·AI", "semiconductor AI chip HBM NVIDIA Broadcom", False),
    ("광통신·코닝", "Corning GLW optical fiber AI data center", False),
    ("원전·전력·로봇", "nuclear SMR AI power grid humanoid robotics", False),
    ("솔라나·코인", "Solana Bitcoin crypto ETF market news", False),
    ("연준·금리·거시", "Federal Reserve interest rate FOMC CPI inflation", False),
    ("리스크·악재 경고", "stock market crash tariff risk AI bubble capex slowdown", True),
]

# 미국 섹터별 자금 흐름 추적 대표 ETF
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

# 초고속 자동완성용 추가 별칭/인기 종목 카탈로그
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
    if "active_tab" not in st.session_state:
        st.session_state["active_tab"] = "📊 차트 정밀 진단"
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
    if "news_window" not in st.session_state:
        st.session_state["news_window"] = "7d"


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
        #MainMenu {{visibility: hidden;}}
        footer {{visibility: hidden;}}
        .block-container, div[data-testid="stMainBlockContainer"] {{
            padding-top: 4.5rem !important;
            padding-bottom: 2.5rem;
            max-width: 1380px;
        }}
        }}
        .dh-card {{
            background: {p['card']};
            border: 1px solid {p['border']};
            border-radius: 14px;
            padding: 15px 17px;
            margin-bottom: 10px;
        }}
        .dh-card-danger {{
            background: {p['danger_bg']};
            border: 1.5px solid {p['up']};
            border-radius: 14px;
            padding: 15px 17px;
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
            font-size: 0.72rem;
            font-weight: 700;
            margin-right: 4px;
            margin-bottom: 4px;
            background: {p['pill_bg']};
            color: {p['text']};
        }}
        .dh-title {{
            font-size: 1.38rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            color: {p['text']};
            margin: 0;
        }}
        .dh-sub {{
            font-size: 0.84rem;
            color: {p['muted']};
        }}
        .dh-price {{
            font-size: 1.85rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            color: {p['text']};
        }}
        .dh-news-item {{
            padding: 8px 0;
            border-bottom: 1px solid {p['border']};
        }}
        .dh-news-item:last-child {{
            border-bottom: none;
        }}
        .dh-news-item a {{
            color: {p['text']};
            text-decoration: none;
            font-weight: 600;
            font-size: 0.9rem;
        }}
        .dh-news-item a:hover {{
            color: {p['accent']};
            text-decoration: underline;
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
    if abs(v) >= 100:
        return f"${v:,.2f}"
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
    """방식 A: 국내 전체(KRX) + 업비트 전체 + 미국/일본/ETF/지수/테마 키워드 통합 자동완성 목록."""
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

    # 1) 12대 테마 종목 우선 등록 (테마 키워드로도 검색 가능)
    for theme_name, info in SECTOR_THEMES.items():
        clean_theme = re.sub(r"[^\w\s가-힣·]", "", theme_name).strip()
        for sym, lbl, mkt, note in info["items"]:
            base_name = lbl.split("(")[0].strip()
            register(sym, base_name, mkt, f"{clean_theme} {note}")

    # 2) 주요 인기 종목·한글 별칭 등록
    for sym, name, mkt, kw in EXTRA_SEARCH_ITEMS:
        register(sym, name, mkt, kw)

    # 3) 업비트 원화 코인 전체 병합
    for sym, name, mkt, kw in load_upbit_krw_markets():
        register(sym, name, mkt, kw)

    # 4) KRX 국내 전체 상장 종목 병합
    for sym, name, mkt, kw in load_krx_listing_safe():
        register(sym, name, mkt, kw)

    mkt_badge = {
        "US": "미국",
        "KR": "국내",
        "JP": "일본",
        "COIN": "코인",
        "INDEX": "지수",
    }

    display_options: List[str] = []
    option_map: Dict[str, Dict[str, str]] = {}

    for sym, rec in merged.items():
        badge = mkt_badge.get(rec["market"], rec["market"])
        short_kw = rec["keywords"]
        if len(short_kw) > 34:
            short_kw = short_kw[:34]
        if short_kw:
            disp = f"{rec['name']} ({sym}) · {badge} | {short_kw}"
        else:
            disp = f"{rec['name']} ({sym}) · {badge}"
        label_clean = f"{rec['name']} ({sym})" if sym not in rec["name"] else rec["name"]
        display_options.append(disp)
        option_map[disp] = {
            "symbol": sym,
            "label": label_clean,
            "market": rec["market"],
        }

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
    chart = payload.get("chart", {})
    results = chart.get("result")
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

    records = []
    for r in rows:
        kst_str = str(r.get("candle_date_time_kst", ""))[:10]
        records.append(
            {
                "Date": pd.to_datetime(kst_str),
                "Open": float(r.get("opening_price", 0)),
                "High": float(r.get("high_price", 0)),
                "Low": float(r.get("low_price", 0)),
                "Close": float(r.get("trade_price", 0)),
                "Volume": float(r.get("candle_acc_trade_volume", 0)),
            }
        )
    df = pd.DataFrame(records).set_index("Date")
    df = df[df["Close"] > 0]
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df


def _fetch_upbit_intraday_5m(symbol: str, count: int = 200) -> pd.DataFrame:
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
        records = []
        for r in batch:
            records.append(
                {
                    "Date": pd.to_datetime(r.get("candle_date_time_kst")),
                    "Open": float(r.get("opening_price", 0)),
                    "High": float(r.get("high_price", 0)),
                    "Low": float(r.get("low_price", 0)),
                    "Close": float(r.get("trade_price", 0)),
                    "Volume": float(r.get("candle_acc_trade_volume", 0)),
                }
            )
        df = pd.DataFrame(records).set_index("Date")
        df = df[df["Close"] > 0]
        df = df[~df.index.duplicated(keep="last")].sort_index()
        return df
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
            # Yahoo Finance .KS / .KQ 폴백 (클라우드 해외 서버 안정성 보장)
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
    """모든 Pandas 버전 호환 주봉('W')·월봉('M') 변환 (각 봉 날짜는 실제 마지막 거래일 유지)."""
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
# 5. TradingView · HTS 정석 기술지표 계산 엔진 (100% 정밀 수식)
# ==============================================================================
def wilder_rma(series: pd.Series, period: int) -> pd.Series:
    vals = series.to_numpy(dtype=float)
    n = len(vals)
    out = np.full(n, np.nan, dtype=float)
    if n < period or period <= 0:
        return pd.Series(out, index=series.index)
    # 첫 유효 구간 찾기
    valid_idx = np.where(~np.isnan(vals))[0]
    if len(valid_idx) < period:
        return pd.Series(out, index=series.index)
    start = valid_idx[0]
    if start + period > n:
        return pd.Series(out, index=series.index)
    seed_slice = vals[start : start + period]
    if np.isnan(seed_slice).any():
        # 결측치 건너뛴 순수 유효값 N개로 시드
        first_valid_vals = vals[valid_idx[:period]]
        seed_pos = valid_idx[period - 1]
        out[seed_pos] = float(np.mean(first_valid_vals))
        prev = out[seed_pos]
        for i in range(seed_pos + 1, n):
            v = vals[i]
            if np.isnan(v):
                out[i] = prev
            else:
                prev = prev + (v - prev) / period
                out[i] = prev
        return pd.Series(out, index=series.index)

    seed_pos = start + period - 1
    prev = float(np.mean(seed_slice))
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
    std = close.rolling(period).std(ddof=0)  # TradingView / HTS 표준
    upper = mid + mult * std
    lower = mid - mult * std
    bandwidth = ((upper - lower) / mid.replace(0.0, np.nan)) * 100.0
    return mid, upper, lower, bandwidth


def calc_atr_adx(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14):
    prev_close = close.shift(1)
    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    atr = wilder_rma(tr, period)

    up_move = high.diff()
    down_move = -low.diff()
    plus_dm = pd.Series(
        np.where((up_move > down_move) & (up_move > 0), up_move, 0.0),
        index=high.index,
    )
    minus_dm = pd.Series(
        np.where((down_move > up_move) & (down_move > 0), down_move, 0.0),
        index=high.index,
    )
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

    # 70% Value Area 계산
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
    return {
        "poc": poc_price,
        "val": float(edges[left_i]),
        "vah": float(edges[right_i + 1]),
    }


def detect_rsi_divergence(close: pd.Series, rsi: pd.Series, lookback: int = 55) -> str:
    sub_c = close.tail(lookback).to_numpy(dtype=float)
    sub_r = rsi.tail(lookback).to_numpy(dtype=float)
    n = len(sub_c)
    if n < 20:
        return "없음"

    lows = []
    highs = []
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


def detect_candle_pattern(df: pd.DataFrame, vol_ratio: float) -> str:
    if len(df) < 3:
        return "특이 패턴 없음"
    cur = df.iloc[-1]
    prev = df.iloc[-2]
    o, h, l, c = float(cur["Open"]), float(cur["High"]), float(cur["Low"]), float(cur["Close"])
    po, pc = float(prev["Open"]), float(prev["Close"])
    rng = max(h - l, 1e-9)
    body = abs(c - o)
    upper_wick = h - max(o, c)
    lower_wick = min(o, c) - l
    pct_chg = ((c / pc) - 1.0) * 100.0 if pc > 0 else 0.0

    if c > o and po > pc and c >= po and o <= pc and body > abs(po - pc) * 1.05:
        return "🟢 상승 장악형 (강한 반전 매수세)"
    if c < o and po < pc and o >= pc and c <= po and body > abs(po - pc) * 1.05:
        return "🔴 하락 장악형 (단기 차익·매도 압력)"
    if lower_wick >= body * 2.0 and upper_wick <= body * 0.6 and lower_wick / rng >= 0.55:
        return "🟢 망치형·긴 아래꼬리 (저가 매수 유입)"
    if upper_wick >= body * 2.0 and lower_wick <= body * 0.6 and upper_wick / rng >= 0.55:
        return "🟠 유성형·긴 윗꼬리 (고점 매물 저항)"
    if c > o and (body / rng) >= 0.72 and pct_chg >= 3.0 and vol_ratio >= 1.3:
        return "🔥 거래량 동반 장대양봉 (강한 돌파)"
    if c < o and (body / rng) >= 0.72 and pct_chg <= -3.0 and vol_ratio >= 1.3:
        return "⚠️ 거래량 동반 장대음봉 (투매 주의)"
    if (body / rng) <= 0.12:
        return "🟡 도지 캔들 (힘겨루기·변곡 경계)"
    return "일반 캔들"


def compute_session_progress_ratio(last_bar_date: dt.date, market: str) -> Tuple[float, bool]:
    """장중 거래량 시간 환산 비율 계산 (국장·미장 서머타임·일장·업비트 9시 초기화 반영)."""
    now_utc = dt.datetime.now(dt.timezone.utc)
    now_kst = now_utc + dt.timedelta(hours=9)

    if market == "COIN":
        if last_bar_date != now_kst.date():
            return 1.0, False
        # 업비트 일봉은 오전 9시 KST 초기화
        start_kst = now_kst.replace(hour=9, minute=0, second=0, microsecond=0)
        if now_kst < start_kst:
            start_kst -= dt.timedelta(days=1)
        elapsed_min = (now_kst - start_kst).total_seconds() / 60.0
        return max(0.01, min(1.0, elapsed_min / 1440.0)), True

    if market == "KR":
        if last_bar_date != now_kst.date():
            return 1.0, False
        open_t = now_kst.replace(hour=9, minute=0, second=0, microsecond=0)
        close_t = now_kst.replace(hour=15, minute=30, second=0, microsecond=0)
        if now_kst < open_t:
            return 1.0, False
        if now_kst >= close_t:
            return 1.0, False
        elapsed = (now_kst - open_t).total_seconds() / 60.0
        return max(0.01, min(1.0, elapsed / 390.0)), True

    if market == "JP":
        if last_bar_date != now_kst.date():
            return 1.0, False
        open_t = now_kst.replace(hour=9, minute=0, second=0, microsecond=0)
        close_t = now_kst.replace(hour=15, minute=30, second=0, microsecond=0)
        if now_kst < open_t or now_kst >= close_t:
            return 1.0, False
        elapsed = (now_kst - open_t).total_seconds() / 60.0
        return max(0.01, min(1.0, elapsed / 390.0)), True

    # US / INDEX: 미국 동부시간 서머타임 자동 계산
    year = now_utc.year
    # 3월 둘째 일요일 ~ 11월 첫째 일요일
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
# 6. 스윙 · 장투 동시 정밀 진단 엔진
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


def analyze_stock_dual(df_raw: pd.DataFrame, market: str = "US") -> Optional[Dict]:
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

    # 주요 지표 안전 추출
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

    # 20일선 괴리율 · 기울기 · 연속 안착 일수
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

    # 장중 거래량 시간 환산
    vol_ma20 = safe_f(cur["VOL_MA20"], 0.0)
    raw_vol = safe_f(cur["Volume"], 0.0)
    prog_ratio, is_intraday = compute_session_progress_ratio(df.index[-1].date(), market)
    if is_intraday and prog_ratio < 0.12 and len(df) >= 3:
        # 장 극초반에는 전일 완성봉 거래량 기준으로 왜곡 방지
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

    # 주봉 대추세 검증
    df_w = resample_ohlcv(df_raw, "W")
    weekly_state = "데이터 부족"
    weekly_bull = False
    weekly_base = False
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

    # 일목균형표 구름대 위치
    span_a = safe_f(cur["ICHI_A"], np.nan)
    span_b = safe_f(cur["ICHI_B"], np.nan)
    if not math.isnan(span_a) and not math.isnan(span_b):
        cloud_top = max(span_a, span_b)
        cloud_bot = min(span_a, span_b)
        if price > cloud_top:
            cloud_state = "구름대 위 (강세 지지)"
        elif price < cloud_bot:
            cloud_state = "구름대 아래 (매물 저항)"
        else:
            cloud_state = "구름대 내부 (혼조·돌파 시험)"
    else:
        cloud_top, cloud_bot = np.nan, np.nan
        cloud_state = "구름대 계산 중"

    # 매물대 POC & Value Area
    vp = calc_volume_profile_poc(df_raw, lookback=120, bins=24)
    poc = vp["poc"]

    # 볼린저 스퀴즈 감지 (최근 120봉 하위 20% 폭)
    bw_series = df["BB_BW"].dropna().tail(120)
    is_squeeze = False
    if len(bw_series) >= 30:
        q20 = float(np.percentile(bw_series.to_numpy(dtype=float), 20))
        is_squeeze = bb_bw <= q20

    # 52주 고점·저점 대비 위치
    look_52w = df.tail(252)
    high_52w = float(look_52w["High"].max())
    low_52w = float(look_52w["Low"].min())
    dd_52w = ((price / high_52w) - 1.0) * 100.0 if high_52w > 0 else 0.0

    # 다이버전스 & 캔들 패턴
    divergence = detect_rsi_divergence(df["Close"], df["RSI"], lookback=55)
    candle_pat = detect_candle_pattern(df, vol_ratio)

    # ATR 기반 종목 맞춤 과열 판정
    overheat_limit = max(8.0, min(22.0, atr_pct * 3.2))
    is_overheated = (disparity_20 > overheat_limit) or (rsi >= 74.0)

    # ------------------------------------------------------------------
    # ⚡ 스윙 점수 (100점 만점 = 5개 영역 x 20점)
    # ------------------------------------------------------------------
    # 1) 단기 추세·20일선 배열 (20)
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

    # 2) 주봉·일목구름 대추세 (20)
    s_macro = 10
    if weekly_bull:
        s_macro = 15
    elif weekly_base:
        s_macro = 11
    elif weekly_state.startswith("주봉 하락"):
        s_macro = 4
    if cloud_state.startswith("구름대 위"):
        s_macro = min(20, s_macro + 5)
    elif cloud_state.startswith("구름대 내부"):
        s_macro = min(20, s_macro + 2)
    elif cloud_state.startswith("구름대 아래"):
        s_macro = max(0, s_macro - 3)

    # 3) 모멘텀·타이밍 (20)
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
        s_mom = min(20, s_mom + 4)
    elif "하락 다이버전스" in divergence:
        s_mom = max(0, s_mom - 5)
    s_mom = max(0, min(20, s_mom))

    # 4) 기관 수급·VWAP·OBV·매물대 (20)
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
    s_flow = max(0, min(20, s_flow))

    # 5) 변동성·과열·ADX 횡보 필터 (20)
    s_risk = 13
    if is_overheated:
        s_risk -= 8
    elif 0.0 <= disparity_20 <= atr_pct * 1.8:
        s_risk += 4
    if adx < 18:
        s_risk -= 3  # 횡보장 감점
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
    # 🐢 장투 점수 (100점 만점 = 5개 영역 x 20점)
    # ------------------------------------------------------------------
    # 1) 200일선 장기 구조 (20)
    l_struct = 8
    if price > ma200:
        l_struct += 7
    if ma60 > ma200:
        l_struct += 5
    elif price < ma200 * 0.85:
        l_struct -= 3
    l_struct = max(0, min(20, l_struct))

    # 2) 52주 고점 대비 가격 매력 (20)
    if -30.0 <= dd_52w <= -10.0:
        l_val = 18
    elif -10.0 < dd_52w <= -3.0:
        l_val = 15
    elif -45.0 <= dd_52w < -30.0:
        l_val = 14
    elif dd_52w > -3.0:
        l_val = 9  # 고점 부근 분할 주의
    else:
        l_val = 8  # 급락 침체 주의

    # 3) 주봉·지지선 바닥 확인 (20)
    l_support = 10
    if weekly_bull:
        l_support = 16
    elif weekly_base:
        l_support = 15
    else:
        l_support = 7
    if poc and abs((price / poc) - 1.0) <= 0.06:
        l_support = min(20, l_support + 4)
    elif price >= ma60 * 0.96 and price <= ma60 * 1.06:
        l_support = min(20, l_support + 3)

    # 4) 장기 수급·OBV·VWAP (20)
    l_flow = 10
    if obv_now > obv_ma20:
        l_flow += 5
    if price >= vwap20 * 0.97:
        l_flow += 3
    if "상승 다이버전스" in divergence:
        l_flow += 4
    elif "하락 다이버전스" in divergence:
        l_flow -= 4
    l_flow = max(0, min(20, l_flow))

    # 5) 과매도 반전·진입 여유 (20)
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
    # 가격 전략 (분할 진입 · 목표가 · 경고선 · 손익비)
    # ------------------------------------------------------------------
    recent_high_20 = float(df["High"].tail(20).max())
    recent_high_60 = float(df["High"].tail(60).max())
    recent_low_20 = float(df["Low"].tail(20).min())

    # 스윙 가격대
    swing_entry1 = min(price, max(ma20, price - 0.5 * atr)) if is_overheated else price
    swing_entry2 = min(ma20, price - 1.2 * atr)
    if poc and poc < price and poc > swing_entry2 * 0.95:
        swing_entry2 = max(swing_entry2, poc)
    swing_stop = max(recent_low_20 * 0.99, min(ma20, price) - 1.8 * atr)
    if swing_stop >= swing_entry1 * 0.985:
        swing_stop = swing_entry1 - 1.6 * atr
    swing_target = max(recent_high_20, bb_up, swing_entry1 + 2.5 * atr)
    swing_risk = max(swing_entry1 - swing_stop, 1e-9)
    swing_rr = (swing_target - swing_entry1) / swing_risk

    # 장투 가격대
    long_entry1 = min(price, ma20 if price > ma20 * 1.04 else price)
    long_entry2 = min(ma60, price - 2.2 * atr)
    if ma200 < price and ma200 > long_entry2 * 0.88:
        long_entry2 = (long_entry2 + ma200) / 2.0
    long_stop = min(ma120, ma200, long_entry2) * 0.94
    long_target = max(recent_high_60, high_52w * 0.97, long_entry1 * 1.18)
    long_risk = max(long_entry1 - long_stop, 1e-9)
    long_rr = (long_target - long_entry1) / long_risk

    # 한줄 요약
    if is_overheated:
        swing_summary = f"20일선 대비 {disparity_20:+.1f}% 이격 과열. 추격보다 {fmt_price(swing_entry2, market)} 부근 눌림 대기 유리."
    elif swing_score >= 70:
        swing_summary = f"20일선 위 {above_20_days}일 안착·{weekly_state}. 수급·추세 동반으로 분할 진입 검토 구간."
    elif swing_score >= 50:
        swing_summary = f"{cloud_state} · ADX {adx:.1f}. 방향성 확정이나 20일선 지지 확인 후 접근 권장."
    else:
        swing_summary = f"단기 추세 약세({weekly_state}). 20일선({fmt_price(ma20, market)}) 회복 전까지 보수적 관망."

    if long_score >= 70:
        long_summary = f"52주 고점 대비 {dd_52w:+.1f}% · 장기 구조 양호. {fmt_price(long_entry1, market)}~{fmt_price(long_entry2, market)} 분할 매집 구간."
    elif long_score >= 50:
        long_summary = f"200일선({fmt_price(ma200, market)}) 기준 중립 구간. 급하게 모으기보다 조정 시 분할 접근 권장."
    else:
        long_summary = f"장기 추세·수급 방어력 약화. 바닥 다지기 및 주봉 전환 확인 후 천천히 검토."

    return {
        "df": df,
        "price": price,
        "prev_close": prev_close,
        "chg_1d": chg_1d,
        "chg_5d": chg_5d,
        "ma5": ma5,
        "ma10": ma10,
        "ma20": ma20,
        "ma60": ma60,
        "ma120": ma120,
        "ma200": ma200,
        "disparity_20": disparity_20,
        "ma20_slope": ma20_slope,
        "above_20_days": above_20_days,
        "rsi": rsi,
        "stoch_k": stoch_k,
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
        "cloud_state": cloud_state,
        "cloud_top": cloud_top,
        "cloud_bot": cloud_bot,
        "weekly_state": weekly_state,
        "vol_ratio": vol_ratio,
        "vol_note": vol_note,
        "high_52w": high_52w,
        "low_52w": low_52w,
        "dd_52w": dd_52w,
        "divergence": divergence,
        "candle_pattern": candle_pat,
        "is_overheated": is_overheated,
        "overheat_limit": overheat_limit,
        "swing": {
            "score": swing_score,
            "verdict": swing_verdict,
            "tone": swing_tone,
            "summary": swing_summary,
            "breakdown": {
                "추세·20일선": s_trend,
                "주봉·구름대": s_macro,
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
                "52주 가격매력": l_val,
                "주봉·매물지지": l_support,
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
                f"소액만 분할 대응하고, 이탈 시 추가 투입은 보류하세요."
            )
        else:
            action = "🚫 하락 추세 · 섣부른 물타기 금지"
            guide = (
                f"현재 본전까지 {need_pct:+.1f}% 상승이 필요합니다. 20일선({fmt_price(res['ma20'], market)}) 돌파와 "
                f"거래량 회복이 확인되기 전에는 현금을 아끼는 편이 안전합니다."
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
# 7. 글로벌 시장 날씨 · 뉴스 · Hacker News · SEC 공시
# ==============================================================================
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
def fetch_google_news_rss(query: str, when: str = "7d", limit: int = 5, lang_ko: bool = False) -> List[Dict]:
    q = f"{query} when:{when}" if when else query
    if lang_ko:
        url = f"https://news.google.com/rss/search?q={quote(q)}&hl=ko&gl=KR&ceid=KR:ko"
    else:
        url = f"https://news.google.com/rss/search?q={quote(q)}&hl=en-US&gl=US&ceid=US:en"
    items = []
    try:
        resp = requests.get(url, headers=HEADERS, timeout=8)
        if resp.status_code != 200:
            return items
        root = ET.fromstring(resp.content)
        for item in root.findall(".//item")[:limit]:
            title = item.findtext("title") or ""
            link = item.findtext("link") or ""
            pub = item.findtext("pubDate") or ""
            source_el = item.find("source")
            source = source_el.text if source_el is not None and source_el.text else ""
            items.append(
                {
                    "title": title.strip(),
                    "link": link.strip(),
                    "published": pub[:16],
                    "source": source.strip(),
                }
            )
    except Exception:
        pass
    return items


@st.cache_data(ttl=1200, show_spinner=False)
def fetch_hacker_news(query: str = "AI semiconductor", limit: int = 6) -> List[Dict]:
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
                        "title": title,
                        "points": int(h.get("points") or 0),
                        "url": url,
                        "date": str(h.get("created_at", ""))[:10],
                    }
                )
    except Exception:
        pass
    return out


@st.cache_data(ttl=86400, show_spinner=False)
def resolve_sec_cik(ticker: str) -> Optional[str]:
    t = ticker.strip().upper()
    if t in STATIC_CIK_MAP:
        return STATIC_CIK_MAP[t]
    try:
        resp = requests.get(
            "https://www.sec.gov/files/company_tickers.json",
            headers=SEC_HEADERS,
            timeout=10,
        )
        if resp.status_code == 200:
            data = resp.json()
            for v in data.values():
                if str(v.get("ticker", "")).upper() == t:
                    return str(v.get("cik_str", "")).zfill(10)
    except Exception:
        pass
    return None


@st.cache_data(ttl=1800, show_spinner=False)
def fetch_sec_filings(ticker: str, limit: int = 10) -> List[Dict]:
    cik = resolve_sec_cik(ticker)
    if not cik:
        return []
    out = []
    target_forms = {"4", "144", "8-K", "10-Q", "10-K", "6-K", "20-F"}
    form_desc = {
        "4": "내부자 실제 매매 확정",
        "144": "내부자 매도 예정 신고",
        "8-K": "주요 수시 공시",
        "10-Q": "분기 실적 보고서",
        "10-K": "연간 사업 보고서",
        "6-K": "해외기업 수시 공시",
        "20-F": "해외기업 연간 보고서",
    }
    try:
        resp = requests.get(
            f"https://data.sec.gov/submissions/CIK{cik}.json",
            headers=SEC_HEADERS,
            timeout=10,
        )
        if resp.status_code != 200:
            return []
        recent = resp.json().get("filings", {}).get("recent", {})
        forms = recent.get("form", [])
        dates = recent.get("filingDate", [])
        accs = recent.get("accessionNumber", [])
        docs = recent.get("primaryDocument", [])
        cik_int = str(int(cik))
        for f, d, acc, doc in zip(forms, dates, accs, docs):
            if f in target_forms:
                acc_nodash = str(acc).replace("-", "")
                url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nodash}/{doc}"
                out.append(
                    {
                        "form": f,
                        "desc": form_desc.get(f, f),
                        "date": d,
                        "url": url,
                    }
                )
            if len(out) >= limit:
                break
    except Exception:
        pass
    return out


# ==============================================================================
# 8. 차트 렌더링 (1일 5분봉 + 일/주/월봉 + 매물대·일목구름·VWAP·다중 서브플롯)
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

    # 서브플롯 행 구성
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

    x_vals = (
        df_plot.index.strftime("%m-%d %H:%M") if is_intraday_5m else df_plot.index
    )

    # 1) 일목균형표 구름대 (일/주봉)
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

    # 2) 볼린저밴드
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

    # 3) 캔들스틱 (한국식 상승 빨강 / 하락 파랑)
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

    # 4) 이동평균선 & VWAP
    if is_intraday_5m:
        fig.add_trace(
            go.Scatter(
                x=x_vals, y=df_plot["MA5"], line=dict(color="#F59E0B", width=1.2), name="5봉선"
            ),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=x_vals, y=df_plot["MA20"], line=dict(color="#10B981", width=1.5), name="20봉선"
            ),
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
        ma_specs = [
            ("MA5", "5일선", "#F59E0B", 1.15),
            ("MA20", "20일선", "#10B981", 1.9),
            ("MA60", "60일선", "#3B82F6", 1.4),
            ("MA200", "200일선", "#EF4444", 1.5),
        ]
        for col_name, lbl, color, width in ma_specs:
            if col_name in df_plot.columns and df_plot[col_name].notna().sum() >= 2:
                fig.add_trace(
                    go.Scatter(
                        x=x_vals,
                        y=df_plot[col_name],
                        line=dict(color=color, width=width),
                        name=lbl,
                    ),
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

        # 20일선 돌파/이탈 마커 (일봉)
        if timeframe == "일봉" and "MA20" in df_plot.columns:
            c_s = df_plot["Close"]
            m_s = df_plot["MA20"]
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

    # 5) 수평 전략선 (목표가 · 2차 눌림 · 경고선 · POC 매물대 · 내 평단가)
    if not is_intraday_5m:
        plan = res["swing"] if ref_mode == "스윙 기준선" else res["long"]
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

    # 6) 거래량 서브플롯 (Row 2)
    vol_colors = [
        p["up"] if c >= o else p["down"]
        for c, o in zip(df_plot["Close"], df_plot["Open"])
    ]
    fig.add_trace(
        go.Bar(
            x=x_vals,
            y=df_plot["Volume"],
            marker_color=vol_colors,
            opacity=0.72,
            name="거래량",
            showlegend=False,
        ),
        row=2,
        col=1,
    )
    if (not is_intraday_5m) and "VOL_MA20" in df_plot.columns:
        fig.add_trace(
            go.Scatter(
                x=x_vals,
                y=df_plot["VOL_MA20"],
                line=dict(color=p["yellow"], width=1.2),
                name="거래량 20일평균",
                showlegend=False,
            ),
            row=2,
            col=1,
        )

    # 7) RSI & MACD 서브플롯
    cur_row = 3
    if (not is_intraday_5m) and show_rsi and "RSI" in df_plot.columns:
        fig.add_trace(
            go.Scatter(
                x=x_vals,
                y=df_plot["RSI"],
                line=dict(color=p["purple"], width=1.6),
                name="RSI(14)",
            ),
            row=cur_row,
            col=1,
        )
        fig.add_hrect(
            y0=30, y1=70, fillcolor="rgba(124,58,237,0.06)", line_width=0, row=cur_row, col=1
        )
        fig.add_hline(y=70, line_dash="dot", line_color=p["up"], line_width=1, row=cur_row, col=1)
        fig.add_hline(y=30, line_dash="dot", line_color=p["green"], line_width=1, row=cur_row, col=1)
        fig.update_yaxes(range=[0, 100], title_text="RSI", row=cur_row, col=1)
        cur_row += 1

    if (not is_intraday_5m) and show_macd and "MACD" in df_plot.columns:
        hist_colors = [p["up"] if v >= 0 else p["down"] for v in df_plot["MACD_HIST"].fillna(0)]
        fig.add_trace(
            go.Bar(
                x=x_vals,
                y=df_plot["MACD_HIST"],
                marker_color=hist_colors,
                opacity=0.6,
                name="MACD 히스토그램",
                showlegend=False,
            ),
            row=cur_row,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=x_vals, y=df_plot["MACD"], line=dict(color=p["accent"], width=1.4), name="MACD"
            ),
            row=cur_row,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=x_vals,
                y=df_plot["MACD_SIG"],
                line=dict(color=p["orange"], width=1.2),
                name="Signal",
            ),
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

    # 주말 공백 제거 (주식 일봉 전용)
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
    opt_rsi = st.checkbox("RSI(14) 보조 차트", value=True)
    opt_macd = st.checkbox("MACD(12,26,9) 보조 차트", value=True)
    opt_ref_mode = st.radio("차트 수평 기준선", ["스윙 기준선", "장투 기준선"], horizontal=True)

    st.markdown("---")
    if st.button("🔄 최신 시세 강제 새로고침", use_container_width=True):
        st.cache_data.clear()
        st.rerun()


# ==============================================================================
# 10. 상단 헤더: 방식 A 초고속 자동완성 검색 + 낮/밤 스위치 + 탭 네비게이션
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
    toggle_lbl = "☀️ 낮 모드" if is_dark_now else "🌙 밤 모드"
    if st.button(toggle_lbl, use_container_width=True):
        st.session_state["theme_mode"] = "light" if is_dark_now else "dark"
        st.rerun()

# 메인 5개 탭 네비게이션
TABS = [
    "📊 차트 정밀 진단",
    "🏷️ 섹터 · 테마 레이더",
    "📋 포트폴리오 신호판",
    "🗞️ 주간 모닝 신문",
    "📑 SEC 공시 · 뉴스",
]
tab_cols = st.columns(len(TABS))
for col, t_name in zip(tab_cols, TABS):
    btn_type = "primary" if st.session_state["active_tab"] == t_name else "secondary"
    if col.button(t_name, type=btn_type, use_container_width=True):
        st.session_state["active_tab"] = t_name
        st.rerun()

# 글로벌 시황 스트립 (공통)
global_snap = fetch_global_market_snapshot()


# ==============================================================================
# TAB 1: 📊 차트 정밀 진단
# ==============================================================================
def render_diagnosis_tab() -> None:
    p = get_theme_palette()
    item = st.session_state["selected_item"]
    sym = item["symbol"]
    mkt = item["market"]
    lbl = item["label"]

    # 1) 시장 날씨 배너 + 8대 지수 요약
    w_title, w_desc, w_tone = evaluate_market_weather(global_snap, mkt)
    bg_map = {"good": p["good_bg"], "warn": p["warn_bg"], "danger": p["danger_bg"]}
    bd_map = {"good": p["green"], "warn": p["yellow"], "danger": p["up"]}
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

    # 3) 종목 데이터 로드 및 정밀 분석
    with st.spinner(f"{lbl} 차트·수급·매물대 정밀 분석 중..."):
        df_raw = fetch_ohlcv_daily(sym, mkt)
        res = analyze_stock_dual(df_raw, mkt)

    if res is None:
        st.error(
            f"'{lbl}' ({sym}) 시세 데이터를 불러오지 못했습니다. 티커 철자를 확인하거나 잠시 후 다시 시도해 주세요."
        )
        return

    # 4) 종목 헤더 + 액션 버튼
    chg_c = p["up"] if res["chg_1d"] >= 0 else p["down"]
    c5_c = p["up"] if res["chg_5d"] >= 0 else p["down"]

    h1, h2 = st.columns([3.5, 2.2])
    with h1:
        st.markdown(
            f'<div class="dh-card">'
            f'<div style="display:flex;justify-content:space-between;align-items:flex-end;flex-wrap:wrap;gap:8px;">'
            f'<div><span class="dh-badge">{mkt}</span><span class="dh-badge">{sym}</span>'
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
        if act2.button("🗞️ 뉴스 · 공시 보기", use_container_width=True):
            st.session_state["news_query"] = lbl.split("(")[0].strip()
            st.session_state["active_tab"] = "📑 SEC 공시 · 뉴스"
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

    # 5) ⚡ 스윙 vs 🐢 장투 동시 2단 비교 카드
    sw = res["swing"]
    lg = res["long"]
    sw_col, lg_col = st.columns(2)

    def render_mode_card(col, icon_title: str, data: Dict):
        tone_bd = bd_map[data["tone"]]
        tone_bg = bg_map[data["tone"]]
        pills = "".join(
            f'<span class="dh-badge">{k} {v}/20</span>' for k, v in data["breakdown"].items()
        )
        col.markdown(
            f'<div class="dh-card" style="border-top:4px solid {tone_bd};">'
            f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">'
            f'<div style="font-size:1.05rem;font-weight:800;">{icon_title}</div>'
            f'<div style="font-size:1.35rem;font-weight:900;color:{tone_bd};">{data["score"]}<span style="font-size:0.82rem;color:{p["muted"]};">/100</span></div>'
            f"</div>"
            f'<div style="background:{tone_bg};color:{tone_bd};padding:7px 11px;border-radius:10px;font-weight:800;font-size:0.95rem;margin-bottom:8px;">'
            f'{data["verdict"]}</div>'
            f'<div style="font-size:0.86rem;margin-bottom:9px;line-height:1.48;">{html.escape(data["summary"])}</div>'
            f'<div style="margin-bottom:10px;">{pills}</div>'
            f'<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:6px;background:{p["card_sub"]};padding:9px;border-radius:10px;text-align:center;">'
            f'<div><div class="dh-sub" style="font-size:0.72rem;">1차 진입</div><div style="font-weight:800;font-size:0.84rem;">{fmt_price(data["entry1"], mkt)}</div></div>'
            f'<div><div class="dh-sub" style="font-size:0.72rem;">2차 눌림</div><div style="font-weight:800;font-size:0.84rem;color:{p["accent"]};">{fmt_price(data["entry2"], mkt)}</div></div>'
            f'<div><div class="dh-sub" style="font-size:0.72rem;">1차 목표</div><div style="font-weight:800;font-size:0.84rem;color:{p["green"]};">{fmt_price(data["target"], mkt)}</div></div>'
            f'<div><div class="dh-sub" style="font-size:0.72rem;">경고선(R:R {data["rr"]:.1f})</div><div style="font-weight:800;font-size:0.84rem;color:{p["up"]};">{fmt_price(data["stop"], mkt)}</div></div>'
            f"</div></div>",
            unsafe_allow_html=True,
        )

    render_mode_card(sw_col, "⚡ 스윙 진단 (추세 · 돌파)", sw)
    render_mode_card(lg_col, "🐢 장투 진단 (눌림목 · 분할 매집)", lg)

    # 6) 보유 평단가 대응 진단 (선택 입력)
    saved_avg = float(st.session_state["holdings"].get(sym, 0.0) or 0.0)
    holding_info = analyze_holding_position(saved_avg, res, mkt) if saved_avg > 0 else None
    if holding_info:
        exp_title = f"🩹 보유 평단가 대응 진단 (평단 {fmt_price(saved_avg, mkt)} · 손익 {holding_info['pnl_pct']:+.1f}%)"
    else:
        exp_title = "🩹 보유 평단가 대응 진단 (미보유 시 비워두세요)"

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
        if hc2.button("💾 평단가 저장", type="primary", use_container_width=True):
            if avg_in > 0:
                st.session_state["holdings"][sym] = float(avg_in)
            else:
                st.session_state["holdings"].pop(sym, None)
            save_json_file(HOLDINGS_PATH, st.session_state["holdings"])
            st.rerun()
        if hc3.button("🗑️ 평단가 삭제", use_container_width=True):
            st.session_state["holdings"].pop(sym, None)
            save_json_file(HOLDINGS_PATH, st.session_state["holdings"])
            st.rerun()

        if holding_info:
            st.info(f"**{holding_info['action']}**\n\n{holding_info['guide']}")

    # 7) 인터랙티브 정밀 차트 (1일 5분봉 / 일 / 주 / 월 전환)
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
        show_rsi=opt_rsi,
        show_macd=opt_macd,
        ref_mode=opt_ref_mode,
        avg_cost=saved_avg if saved_avg > 0 else None,
    )
    st.plotly_chart(fig, use_container_width=True)

    # 8) 핵심 정밀 지표 말풀이 진단서 (100% 체크리스트)
    st.markdown("#### 🔍 100% 차트 정밀 판독 리포트")
    m1, m2, m3, m4, m5, m6 = st.columns(6)
    m1.metric("20일선 이격", f"{res['disparity_20']:+.1f}%", f"{res['above_20_days']}일 연속 위")
    m2.metric("RSI(14)", f"{res['rsi']:.1f}", f"StochRSI {res['stoch_k']:.0f}")
    m3.metric("거래량 배수", f"{res['vol_ratio']:.2f}x", res["vol_note"])
    m4.metric("추세강도 ADX", f"{res['adx']:.1f}", "추세장" if res["adx"] >= 20 else "횡보 주의")
    m5.metric("20일 VWAP", fmt_price(res["vwap20"], mkt), "기관평단 위" if res["price"] >= res["vwap20"] else "기관평단 아래")
    m6.metric("최다매물 POC", fmt_price(res["poc"], mkt), f"일 변동성 {res['atr_pct']:.1f}%")

    obv_txt = "🟢 OBV 매집 우위 (자금 유입)" if res["obv_bull"] else "🔴 OBV 이탈 우위 (수급 약화)"
    sqz_txt = "⚡ 볼린저 스퀴즈 포착 (큰 방향성 폭발 임박)" if res["is_squeeze"] else f"변동성 폭 {res['bb_bw']:.1f}% (정상)"
    vwap_rel = "상회(기관·최근 매수자 수익권 지지)" if res["price"] >= res["vwap20"] else "하회(최근 매수자 본전 매물 저항 가능)"

    st.markdown(
        f'<div class="dh-card" style="line-height:1.75;font-size:0.9rem;">'
        f"<div><b>① 추세 · 20일선:</b> 20일선({fmt_price(res['ma20'], mkt)}) 대비 <b>{res['disparity_20']:+.1f}%</b> · 20일선 기울기 <b>{res['ma20_slope']:+.2f}%</b> · <b>{res['weekly_state']}</b></div>"
        f"<div><b>② 일목구름 · 매물대:</b> <b>{res['cloud_state']}</b> · 120일 최다 거래 매물대(POC) <b>{fmt_price(res['poc'], mkt)}</b> (70% 밀집 구간 {fmt_price(res['val'], mkt)} ~ {fmt_price(res['vah'], mkt)})</div>"
        f"<div><b>③ 수급 · 기관평단:</b> 20일 VWAP({fmt_price(res['vwap20'], mkt)}) {vwap_rel} · <b>{obv_txt}</b></div>"
        f"<div><b>④ 모멘텀 · 반전 신호:</b> RSI 다이버전스 <b>{res['divergence']}</b> · 최근 캔들 <b>{res['candle_pattern']}</b></div>"
        f"<div><b>⑤ 변동성 · 과열 필터:</b> 하루 평균 변동폭(ATR) <b>{res['atr_pct']:.1f}%</b> (이 종목 맞춤 과열선 +{res['overheat_limit']:.1f}%) · <b>{sqz_txt}</b></div>"
        f"<div><b>⑥ 장기 위치:</b> 200일선({fmt_price(res['ma200'], mkt)}) · 52주 고점({fmt_price(res['high_52w'], mkt)}) 대비 <b>{res['dd_52w']:+.1f}%</b></div>"
        f"</div>",
        unsafe_allow_html=True,
    )

    # 9) AI 최종 교차 검증용 한 줄 요약 복사 + 수식 투명성 안내
    ai_summary = (
        f"[차트 정밀 요약] {lbl} ({sym}) | 현재가 {fmt_price(res['price'], mkt)} (1D {fmt_pct(res['chg_1d'])}, 5D {fmt_pct(res['chg_5d'])}) | "
        f"스윙 {sw['score']}점({sw['verdict']}) / 장투 {lg['score']}점({lg['verdict']}) | "
        f"20일선 이격 {res['disparity_20']:+.1f}%({res['above_20_days']}일 안착), {res['weekly_state']}, {res['cloud_state']} | "
        f"RSI {res['rsi']:.1f}, ADX {res['adx']:.1f}, 거래량 {res['vol_ratio']:.2f}x, 20일VWAP {fmt_price(res['vwap20'], mkt)}, POC {fmt_price(res['poc'], mkt)} | "
        f"다이버전스: {res['divergence']} | 캔들: {res['candle_pattern']} | "
        f"스윙 2차눌림 {fmt_price(sw['entry2'], mkt)} / 목표 {fmt_price(sw['target'], mkt)} / 경고선 {fmt_price(sw['stop'], mkt)}"
    )
    with st.expander("💬 Gemini에게 내 촉 + 차트 수치 같이 검증 맡기기 (복사)", expanded=False):
        st.code(ai_summary, language="text")

    with st.expander("📐 지표 계산 기준 (TradingView · HTS 표준)", expanded=False):
        st.markdown(
            "- **RSI(14), ATR(14), ADX(14):** 초기 N봉 단순평균(SMA) 시드 후 Wilder 재귀 평활 적용 (TradingView `ta.rma` 동일)\n"
            "- **MACD(12, 26, 9):** 초기 N봉 SMA 시드 후 표준 지수이동평균(`ta.ema`) 적용\n"
            "- **볼린저밴드(20, 2.0):** 모표준편차(`ddof=0`) 기준 + 최근 120봉 하위 20% 폭을 스퀴즈로 판정\n"
            "- **20일 VWAP & 매물대 POC:** 최근 20거래일 거래량 가중 평균가 및 최근 120일 24구간 거래량 밀집 가격대 산출\n"
            "- **장중 거래량 환산:** 한국장(09:00~15:30 KST), 미국장(서머타임 자동 반영), 업비트(09:00 KST 초기화) 진행률 보정"
        )


# ==============================================================================
# TAB 2: 🏷️ 섹터 · 테마 레이더 (트렌드 테마 + 자금 흐름 + 원클릭 차트)
# ==============================================================================
@st.cache_data(ttl=600, show_spinner=False)
def scan_symbol_list(items_tuple: Tuple[Tuple[str, str, str, str], ...]) -> List[Dict]:
    def _worker(entry):
        sym, lbl, mkt, note = entry
        df = fetch_ohlcv_daily(sym, mkt)
        res = analyze_stock_dual(df, mkt)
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
            "swing_score": res["swing"]["score"],
            "swing_verdict": res["swing"]["verdict"],
            "long_score": res["long"]["score"],
            "rsi": res["rsi"],
            "disp20": res["disparity_20"],
            "vol_ratio": res["vol_ratio"],
            "cloud": res["cloud_state"],
        }

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for row in ex.map(_worker, items_tuple):
            if row:
                results.append(row)
    return results


@st.cache_data(ttl=600, show_spinner=False)
def fetch_sector_etf_flows() -> List[Dict]:
    def _one(entry):
        sym, name, mkt = entry
        df = fetch_ohlcv_daily(sym, mkt)
        if df.empty or len(df) < 6:
            return None
        c = float(df["Close"].iloc[-1])
        p1 = float(df["Close"].iloc[-2])
        p5 = float(df["Close"].iloc[-6])
        return {
            "symbol": sym,
            "name": name,
            "price": c,
            "chg_1d": ((c / p1) - 1.0) * 100.0 if p1 > 0 else 0.0,
            "chg_5d": ((c / p5) - 1.0) * 100.0 if p5 > 0 else 0.0,
        }

    rows = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for r in ex.map(_one, SECTOR_FLOW_ETFS):
            if r:
                rows.append(r)
    rows.sort(key=lambda x: x["chg_5d"], reverse=True)
    return rows


def render_sector_theme_tab() -> None:
    p = get_theme_palette()
    st.markdown("### 🔥 오늘의 미국 섹터 자금 흐름 (5일 강세 순)")
    with st.spinner("섹터 대표 ETF 자금 흐름 집계 중..."):
        flows = fetch_sector_etf_flows()

    if flows:
        f_cols = st.columns(5)
        for i, fl in enumerate(flows):
            c1d = p["up"] if fl["chg_1d"] >= 0 else p["down"]
            c5d = p["up"] if fl["chg_5d"] >= 0 else p["down"]
            with f_cols[i % 5]:
                st.markdown(
                    f'<div class="dh-mini">'
                    f'<div style="display:flex;justify-content:space-between;">'
                    f'<b>{fl["name"]}</b><span class="dh-sub">{fl["symbol"]}</span></div>'
                    f'<div style="margin-top:4px;font-size:0.84rem;">'
                    f'1일 <b style="color:{c1d};">{fmt_pct(fl["chg_1d"])}</b> · '
                    f'5일 <b style="color:{c5d};">{fmt_pct(fl["chg_5d"])}</b>'
                    f"</div></div>",
                    unsafe_allow_html=True,
                )

    st.markdown("---")
    st.markdown("### 🏷️ 트렌드 테마별 관련 종목 스캔")
    theme_names = list(SECTOR_THEMES.keys())

    # 테마 버튼 4열 배치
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
        ["스윙 점수 높은 순", "장투 점수 높은 순", "당일 등락률 순", "5일 수익률 순"],
        horizontal=True,
    )

    with st.spinner(f"{sel_theme} 관련 종목 정밀 스캔 중..."):
        rows = scan_symbol_list(tuple(t_info["items"]))

    if not rows:
        st.warning("테마 종목 데이터를 불러오지 못했습니다. 잠시 후 새로고침해 주세요.")
        return

    if sort_by == "스윙 점수 높은 순":
        rows.sort(key=lambda x: x["swing_score"], reverse=True)
    elif sort_by == "장투 점수 높은 순":
        rows.sort(key=lambda x: x["long_score"], reverse=True)
    elif sort_by == "당일 등락률 순":
        rows.sort(key=lambda x: x["chg_1d"], reverse=True)
    else:
        rows.sort(key=lambda x: x["chg_5d"], reverse=True)

    # 카드 2열 레이아웃 + 원클릭 차트 이동
    for idx in range(0, len(rows), 2):
        c_pair = st.columns(2)
        for j, r in enumerate(rows[idx : idx + 2]):
            c1 = p["up"] if r["chg_1d"] >= 0 else p["down"]
            c5 = p["up"] if r["chg_5d"] >= 0 else p["down"]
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
                    f'<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px;font-size:0.82rem;">'
                    f'<span class="dh-badge" style="color:{sw_color};">⚡ 스윙 {r["swing_score"]}점</span>'
                    f'<span class="dh-badge" style="color:{lg_color};">🐢 장투 {r["long_score"]}점</span>'
                    f'<span class="dh-badge">20일선 {r["disp20"]:+.1f}%</span>'
                    f'<span class="dh-badge">RSI {r["rsi"]:.0f}</span>'
                    f'<span class="dh-badge">거래량 {r["vol_ratio"]:.1f}x</span>'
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
                if b2.button(
                    "⭐ 담기",
                    key=f"thm_add_{sel_theme}_{r['symbol']}",
                    use_container_width=True,
                ):
                    add_to_portfolio({"symbol": r["symbol"], "label": r["label"], "market": r["market"]})
                    st.toast(f"{r['label']} 포트폴리오에 추가됨")


# ==============================================================================
# TAB 3: 📋 포트폴리오 신호판
# ==============================================================================
def render_portfolio_tab() -> None:
    p = get_theme_palette()
    st.markdown("### 📋 내 포트폴리오 · 고정 관심 종목 통합 신호판")
    all_items = []
    seen = set()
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

    with st.spinner("포트폴리오 전 종목 스윙·장투 신호 계산 중..."):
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
                f'<div style="margin-top:7px;font-size:0.83rem;">'
                f'<span class="dh-badge" style="color:{sw_c};">⚡ 스윙 {r["swing_score"]}점 ({r["swing_verdict"]})</span>'
                f'<span class="dh-badge" style="color:{lg_c};">🐢 장투 {r["long_score"]}점</span>'
                f'<span class="dh-badge">20일선 {r["disp20"]:+.1f}%</span>'
                f'<span class="dh-badge">RSI {r["rsi"]:.1f}</span>'
                f'<span class="dh-badge">{r["cloud"]}</span>'
                f"</div></div>",
                unsafe_allow_html=True,
            )
        with col_btn:
            st.write("")
            if st.button("차트 진단 →", key=f"port_go_{sym}", type="primary", use_container_width=True):
                select_and_open_chart(sym, r["label"], r["market"])
                st.rerun()


# ==============================================================================
# TAB 4: 🗞️ 주간 모닝 신문
# ==============================================================================
def render_newspaper_tab() -> None:
    p = get_theme_palette()
    today_str = dt.datetime.now().strftime("%Y년 %m월 %d일 (%a)")

    w_c1, w_c2 = st.columns([3.5, 1.5])
    with w_c1:
        st.markdown(
            f'<div class="dh-card">'
            f'<div class="dh-sub">DU-HONEY FINANCIAL GAZETTE · {today_str}</div>'
            f'<div class="dh-title" style="font-size:1.55rem;">🗞️ 주간 모닝 신문 & 당일 이슈판</div>'
            f'<div class="dh-sub">뉴스는 재료(촉매) 확인용 · 최종 진입/손절은 차트 정밀 진단으로 확정하세요.</div>'
            f"</div>",
            unsafe_allow_html=True,
        )
    with w_c2:
        win_choice = st.radio(
            "기사 기간",
            ["최근 7일 (주간 신문)", "최근 1일 (당일 이슈)"],
            index=0 if st.session_state["news_window"] == "7d" else 1,
        )
        st.session_state["news_window"] = "7d" if "7일" in win_choice else "1d"

    when_code = st.session_state["news_window"]

    # 1면: 내 포트폴리오 주간 성적표
    st.markdown("#### 📰 1면 · 내 관심 종목 주간 성적표 & 차트 점수")
    my_list = [
        (x["symbol"], x["label"], x["market"], "관심")
        for x in (st.session_state["portfolio"] + st.session_state["fixed_watchlist"])
    ]
    # 중복 제거
    dedup_list = []
    seen_s = set()
    for it in my_list:
        if it[0] not in seen_s:
            seen_s.add(it[0])
            dedup_list.append(it)

    my_rows = scan_symbol_list(tuple(dedup_list)) if dedup_list else []
    if my_rows:
        n_cols = st.columns(min(len(my_rows), 4))
        for i, r in enumerate(my_rows[:4]):
            c5 = p["up"] if r["chg_5d"] >= 0 else p["down"]
            with n_cols[i]:
                st.markdown(
                    f'<div class="dh-mini">'
                    f'<div style="font-weight:800;font-size:0.9rem;">{html.escape(r["label"].split("(")[0].strip())}</div>'
                    f'<div style="font-size:1.05rem;font-weight:800;">{fmt_price(r["price"], r["market"])}</div>'
                    f'<div style="font-size:0.82rem;color:{c5};font-weight:700;">5일 {fmt_pct(r["chg_5d"])}</div>'
                    f'<div class="dh-sub" style="margin-top:4px;">⚡ {r["swing_score"]}점 · 🐢 {r["long_score"]}점</div>'
                    f"</div>",
                    unsafe_allow_html=True,
                )
                if st.button("차트 검증 →", key=f"news_go_{r['symbol']}", use_container_width=True):
                    select_and_open_chart(r["symbol"], r["label"], r["market"])
                    st.rerun()

    # 2면: 6대 섹터 신문 지면 (리스크·악재 경고 빨간 테두리 분리)
    st.markdown(f"#### 📰 2면 · 6대 핵심 섹터 브리핑 ({'최근 7일' if when_code == '7d' else '최근 24시간'})")
    collected_headlines = []
    for r_i in range(0, len(NEWS_KEYWORDS_PRESETS), 2):
        cols = st.columns(2)
        for j, (sec_title, kw, is_risk) in enumerate(NEWS_KEYWORDS_PRESETS[r_i : r_i + 2]):
            articles = fetch_google_news_rss(kw, when=when_code, limit=4, lang_ko=False)
            card_cls = "dh-card-danger" if is_risk else "dh-card"
            inner_html = ""
            if articles:
                for a in articles:
                    collected_headlines.append(f"[{sec_title}] {a['title']}")
                    inner_html += (
                        f'<div class="dh-news-item">'
                        f'<a href="{html.escape(a["link"])}" target="_blank">{html.escape(a["title"])}</a>'
                        f'<div class="dh-sub" style="font-size:0.74rem;">{html.escape(a["source"])} · {html.escape(a["published"])}</div>'
                        f"</div>"
                    )
            else:
                inner_html = '<div class="dh-sub">해당 기간 최신 기사가 없습니다.</div>'
            cols[j].markdown(
                f'<div class="{card_cls}">'
                f'<div style="font-weight:800;font-size:0.98rem;margin-bottom:6px;">'
                f'{"🚨 " if is_risk else "📌 "}{sec_title}</div>'
                f"{inner_html}</div>",
                unsafe_allow_html=True,
            )

    # 3면: 신기술 레이더 (Hacker News) & AI 사설 복사
    st.markdown("#### 📰 3면 · 글로벌 신기술 레이더 (Hacker News) & AI 사설 복사")
    hn_list = fetch_hacker_news("AI chip optics robotics", limit=6)
    if hn_list:
        hn_html = "".join(
            f'<div class="dh-news-item">'
            f'<a href="{html.escape(h["url"])}" target="_blank">{html.escape(h["title"])}</a>'
            f'<div class="dh-sub" style="font-size:0.74rem;">▲ {h["points"]} pts · {h["date"]}</div>'
            f"</div>"
            for h in hn_list
        )
        st.markdown(f'<div class="dh-card">{hn_html}</div>', unsafe_allow_html=True)

    with st.expander("📋 이번 주 신문 + 내 종목 점수 통째로 복사 (Gemini 사설 요청용)", expanded=False):
        port_lines = [
            f"- {r['label']}: {fmt_price(r['price'], r['market'])} (5일 {fmt_pct(r['chg_5d'])}, 스윙 {r['swing_score']}점 / 장투 {r['long_score']}점)"
            for r in my_rows
        ]
        brief_text = (
            "아래 주간 성적표와 뉴스 헤드라인을 보고, 핵심 호재·리스크(반대 변수)·내 종목 대응 전략을 1면 사설처럼 정리해 줘.\n\n"
            "[관심 종목 성적표]\n"
            + "\n".join(port_lines)
            + "\n\n[주요 뉴스 헤드라인]\n"
            + "\n".join(collected_headlines[:18])
        )
        st.code(brief_text, language="text")


# ==============================================================================
# TAB 5: 📑 SEC 공시 · 맞춤 뉴스
# ==============================================================================
def render_sec_news_tab() -> None:
    sel = st.session_state["selected_item"]
    default_q = st.session_state.get("news_query") or sel["label"].split("(")[0].strip()

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### 🔍 종목 · 키워드 실시간 뉴스 검색")
        n_q = st.text_input("검색어 (한글/영문)", value=default_q)
        lang_mode = st.radio("뉴스 언어", ["한국어 뉴스", "미국 영문 뉴스"], horizontal=True)
        if n_q.strip():
            arts = fetch_google_news_rss(
                n_q.strip(), when="7d", limit=8, lang_ko=(lang_mode == "한국어 뉴스")
            )
            if arts:
                html_rows = "".join(
                    f'<div class="dh-news-item">'
                    f'<a href="{html.escape(a["link"])}" target="_blank">{html.escape(a["title"])}</a>'
                    f'<div class="dh-sub" style="font-size:0.75rem;">{html.escape(a["source"])} · {html.escape(a["published"])}</div>'
                    f"</div>"
                    for a in arts
                )
                st.markdown(f'<div class="dh-card">{html_rows}</div>', unsafe_allow_html=True)
            else:
                st.info("검색된 최신 뉴스가 없습니다.")

    with c2:
        st.markdown("#### 📑 미국 주식 SEC EDGAR 공식 공시")
        default_ticker = sel["symbol"] if sel["market"] == "US" else "GLW"
        sec_ticker = st.text_input("미국 개별주 티커 (예: GLW, NVDA, PLTR, TSLA)", value=default_ticker)
        st.caption("Form 4(내부자 실제 매매 확정) vs Form 144(매도 예정 신고)를 구분해 표시합니다.")
        if sec_ticker.strip():
            filings = fetch_sec_filings(sec_ticker.strip().upper(), limit=10)
            if filings:
                f_html = "".join(
                    f'<div class="dh-news-item">'
                    f'<span class="dh-badge">{html.escape(f["form"])}</span>'
                    f'<a href="{html.escape(f["url"])}" target="_blank">{html.escape(f["desc"])}</a>'
                    f'<div class="dh-sub" style="font-size:0.75rem;">공시일 {html.escape(f["date"])}</div>'
                    f"</div>"
                    for f in filings
                )
                st.markdown(f'<div class="dh-card">{f_html}</div>', unsafe_allow_html=True)
            else:
                st.info("ETF·해외주식·코인이거나 SEC 공시(CIK)를 찾을 수 없는 티커입니다. 미국 개별주 티커를 입력해 주세요.")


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
elif active == "🗞️ 주간 모닝 신문":
    render_newspaper_tab()
else:
    render_sec_news_tab()

st.markdown(
    '<div class="dh-sub" style="text-align:center;margin-top:24px;font-size:0.76rem;">'
    "※ 본 대시보드의 차트 점수·가격대·지표는 매매 판단을 돕는 기술적 참고 자료이며, 최종 투자 판단과 책임은 투자자 본인에게 있습니다."
    "</div>",
    unsafe_allow_html=True,
)
