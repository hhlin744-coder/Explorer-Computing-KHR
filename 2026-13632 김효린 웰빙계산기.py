from datetime import datetime
from urllib.parse import quote_plus
import xml.etree.ElementTree as ET

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

st.set_page_config(
    page_title="개인 맞춤형 대사·피로 관리 및 웰빙 트렌드 대시보드",
    page_icon="🌿",
    layout="wide",
)


FATIGUE_GUIDES = {
    "원인 불명 피로": {
        "core": "갑작스러운 극단적 단식이나 고강도 운동을 멈추고, 수면 시간·수분 섭취·식사 규칙성을 먼저 점검하세요.",
        "alt": "고강도 인터벌·장시간 공복 대신 20~30분 산책, 가벼운 스트레칭, 복합탄수화물+단백질 소량 분할 섭취로 전환하세요.",
    },
    "만성피로 의심": {
        "core": "휴식을 취해도 피로가 길게 이어지면 단순 식단 조절만으로 버티지 말고 의료진 진료를 통해 빈혈·갑상선·수면 문제 등을 확인하세요.",
        "alt": "주간 목표를 '체중 감량'이 아닌 '에너지 안정'으로 두고, 카페인 의존도를 줄이며 규칙적인 기상·취침 리듬을 유지하세요.",
    },
    "자가면역 이슈": {
        "core": "자가면역 질환이나 관련 증상이 있다면 임의의 식단 제한이나 보충제 남용 전에 담당 의료진과 식사·운동 범위를 상의하세요.",
        "alt": "염증 유발 가능성이 높은 과도한 가공식품·수면 부족을 줄이고, 컨디션이 좋은 날과 저하된 날의 강도를 유연하게 조절하세요.",
    },
    "식곤증·혈당 출렁임": {
        "core": "공복에 단 음료·정제 탄수화물 위주 식사를 피하고, 식사 시 채소·단백질·복합탄수화물 조합과 식후 가벼운 움직임을 챙기세요.",
        "alt": "점심 과식·단 간식 대신 단백질·식이섬유가 있는 균형 식사와 10~15분 식후 산책으로 오후 졸음과 당 떨어짐을 줄이세요.",
    },
    "수면 부족·기상 피로": {
        "core": "수면 시간이 짧거나 취침·기상 시각이 불규칙하면 식욕 호르몬과 피로 회복이 흔들리므로 수면 확보와 오후 카페인 조절이 우선입니다.",
        "alt": "고강도 운동이나 무리한 식단 제한 대신 15~20분 낮 걷기, 오후 이른 시간 이전 카페인 제한, 취침 전 조명·화면 줄이기를 적용하세요.",
    },
    "운동 후 탈진·회복 지연": {
        "core": "운동 뒤 며칠씩 근육통이나 극심한 피로가 이어진다면 운동 강도·볼륨이 현재 회복력을 초과했다는 신호일 수 있습니다.",
        "alt": "고강도 훈련 빈도를 줄이고 존2 유산소·가벼운 스트레칭·충분한 탄수화물·단백질·수분 보충으로 회복 여유를 확보하세요.",
    },
}

PRIORITY_POINT_MAP = {
    "수면 및 피로 회복": "일정한 기상·취침 시각 유지, 오후 카페인 제한, 수면 부족 날 고강도 운동 대신 가벼운 걷기·이완 루틴 확보",
    "염증 및 자가면역 안정": "초가공식품·과잉 당류 축소, 오메가-3·채소·항산화 식재료 중심 구성 및 과로·수면 부족으로 인한 면역 과민 자극 완화",
    "식후 혈당 및 에너지 안정": "채소·단백질·복합탄수화물 순서의 식사와 식후 가벼운 움직임으로 식후 졸음과 당 급등락 예방",
    "장내 환경(마이크로바이옴) 개선": "식이섬유·발효식품·수분 섭취를 위장 민감도에 맞춰 단계적으로 늘리고 장내 유익균 균형과 배변 리듬 안정",
    "빈혈 및 미량영양소 보충": "철분·비타민C·단백질 조합을 챙기고 식사 직후 커피·차(탄닌) 섭취를 피하며 어지럼증·무기력 예방",
    "관절·피로 부담 적은 저강도 운동": "존2 걷기·실내자전거·스트레칭 등 관절 충격과 피로 누적이 적은 운동을 꾸준히 이어갈 수 있는 빈도 설정",
    "지속 가능한 간편 식사 습관": "복잡한 조리 대신 반조리·밀프렙·외식 대체 조합으로 바쁜 날에도 무리 없이 유지할 수 있는 현실적 식사 구조 확립",
}

DIET_BENCHMARKS = [
    {"순위": 1, "식단": "지중해식 / 균형식", "총점": "88점", "가점 요인": "+23 (채소·단백질·불포화지방 균형, 지속성 높음)", "감점 요인": "-15 (외식·가공식품 환경에서 메뉴 선택 번거로움)"},
    {"순위": 2, "식단": "간헐적 단식 (16:8)", "총점": "74점", "가점 요인": "+19 (공복 시간 관리로 야식·간식 억제 용이)", "감점 요인": "-25 (공복 스트레스, 저혈당/피로감, 종료 후 폭식 위험)"},
    {"순위": 3, "식단": "저탄고지 / 케토제닉", "총점": "68점", "가점 요인": "+20 (탄수화물 급등·급락 완화, 포만감 유지)", "감점 요인": "-32 (초기 적응 피로·변비, 식단 제한으로 장기 유지 난이도 높음)"},
]

BODY_BENCHMARKS = [
    {"순위": 1, "지표 / 접근": "체지방률 + 골격근량 병행 추적", "총점": "92점", "가점 요인": "+27 (체중 변화가 지방인지 근육인지 구분 가능)", "감점 요인": "-15 (측정 기기·수분 상태에 따른 단기 오차 존재)"},
    {"순위": 2, "지표 / 접근": "저강도 유산소·회복 중심 루틴 전환", "총점": "85점", "가점 요인": "+22 (피로 누적 시 고강도 운동 대신 걷기·스트레칭으로 회복 확보)", "감점 요인": "-17 (단기간 체중 숫자 변화 속도는 완만함)"},
    {"순위": 3, "지표 / 접근": "BMI 단독 지표", "총점": "70점", "가점 요인": "+15 (키·몸무게만으로 즉시 계산 가능)", "감점 요인": "-25 (근육량·체지방 분포 미반영, 마른 비만/근육형 구분 불가)"},
]

SAMPLE_NEWS = [
    {
        "title": "[샘플] 규칙적인 식사 리듬과 수면 확보가 체중 관리 지속성에 미치는 영향",
        "source": "건강브리핑(샘플)",
        "date": "최근 안내",
        "url": "",
    },
    {
        "title": "[샘플] 피로감이 높을 때 고강도 운동 대신 가벼운 걷기·스트레칭이 권장되는 이유",
        "source": "웰니스노트(샘플)",
        "date": "최근 안내",
        "url": "",
    },
]

TRENDS_DATA = {
    "updated_at": "2026-12-12 13:47:13",
    "keywords": {
        "간헐적 단식": {
            "category": "식이습관",
            "weight": 5,
            "color": "#e05a47",
            "summary": "일정 시간 공복을 유지해 인슐린 감수성과 대사 휴식을 유도하는 식사 시간 제한 방식입니다.",
            "merit": "공복 인슐린 저하, 야식 습관 개선, 체중 관리 보조",
            "caution": "만성피로·빈혈·위장 민감·저혈당 경향이 있을 경우 어지럼증이나 피로 악화 위험이 있습니다.",
            "news": [
                {"title": "간헐적 단식, 시간 제한 식사법의 대사 개선 효과와 주의할 점", "url": "https://news.google.com/search?hl=ko&gl=KR&ceid=KR%3Ako&q=%EA%B0%84%ED%97%90%EC%A0%81+%EB%8B%A8%EC%8B%9D", "source": "건강뉴스 요약", "date": "2026-12"},
                {"title": "공복 시간 길어질수록 피로하다면? 개인별 단식 적정선 점검", "url": "https://news.google.com/search?hl=ko&gl=KR&ceid=KR%3Ako&q=%EA%B0%84%ED%97%90%EC%A0%81+%EB%8B%A8%EC%8B%9D+%EC%A3%BC%EC%9D%98", "source": "헬스리포트", "date": "2026-12"},
            ],
        },
        "키토제닉": {
            "category": "식이요법",
            "weight": 4,
            "color": "#d97706",
            "summary": "탄수화물을 극도로 줄이고 지방 섭취 비중을 높여 케톤체를 에너지원으로 활용하는 식단입니다.",
            "merit": "단기 체중 감량, 혈당 변동폭 완화",
            "caution": "고지혈증·간/신장 부담·만성피로 초기(키토 플루)·변비 및 미량영양소 결핍 위험이 있습니다.",
            "news": [
                {"title": "저탄고지·키토제닉 식단, 혈중 지질 수치 변화와 장기 지속성 논란", "url": "https://news.google.com/search?hl=ko&gl=KR&ceid=KR%3Ako&q=%ED%82%A4%ED%86%A0%EC%A0%9C%EB%8B%89+%EC%8B%9D%EB%8B%A8", "source": "의학칼럼", "date": "2026-12"},
                {"title": "탄수화물 제한 시 무기력감 느끼는 이유와 균형 보완법", "url": "https://news.google.com/search?hl=ko&gl=KR&ceid=KR%3Ako&q=%EC%A0%80%ED%83%84%EA%B3%A0%EC%A7%80+%ED%94%BC%EB%A1%9C", "source": "영양브리핑", "date": "2026-12"},
            ],
        },
        "마이크로바이옴": {
            "category": "장건강·면역",
            "weight": 5,
            "color": "#2563eb",
            "summary": "장내 미생물 생태계 균형을 개선해 소화·면역·염증 반응과 에너지 대사를 돕는 접근입니다.",
            "merit": "장내 유익균 다양성 증진, 소화 불편 완화, 면역 균형 보조",
            "caution": "과민성 장증후군·소화불량이 심한 초기에는 발효식품·고식이섬유를 천천히 늘려야 합니다.",
            "news": [
                {"title": "장내 마이크로바이옴과 만성피로·면역 균형의 상관관계 주목", "url": "https://news.google.com/search?hl=ko&gl=KR&ceid=KR%3Ako&q=%EB%A7%88%EC%9D%B4%ED%81%AC%EB%A1%9C%EB%B0%94%EC%9D%B4%EC%98%B4+%EB%A9%B4%EC%97%AD", "source": "바이오트렌드", "date": "2026-12"},
                {"title": "프리바이오틱스·발효 식재료, 소화 상태에 맞게 단계별 섭취 권장", "url": "https://news.google.com/search?hl=ko&gl=KR&ceid=KR%3Ako&q=%EB%A7%88%EC%9D%B4%ED%81%AC%EB%A1%9C%EB%B0%94%EC%9D%B4%EC%98%B4+%EC%8B%9D%EB%8B%A8", "source": "헬스리포트", "date": "2026-12"},
            ],
        },
        "저속노화": {
            "category": "식단·습관",
            "weight": 5,
            "color": "#059669",
            "summary": "정제 탄수화물과 단순당을 줄이고 통곡물·채소·양질의 단백질 중심으로 혈당과 노화 속도를 늦추는 생활 방식입니다.",
            "merit": "식후 혈당 스파이크 완화, 식곤증·피로 감소, 장기 지속성 우수",
            "caution": "단백질·철분 섭취가 부족해지지 않도록 어육류·두류·달걀 등을 충분히 곁들여야 합니다.",
            "news": [
                {"title": "정제곡물 대신 통곡물·콩류… 저속노화 식단이 주목받는 이유", "url": "https://news.google.com/search?hl=ko&gl=KR&ceid=KR%3Ako&q=%EC%A0%80%EC%86%8D%EB%85%B8%ED%99%94+%EC%8B%9D%EB%8B%A8", "source": "라이프헬스", "date": "2026-12"},
                {"title": "식후 졸음과 만성피로 줄이는 혈당 완만 식사 순서 가이드", "url": "https://news.google.com/search?hl=ko&gl=KR&ceid=KR%3Ako&q=%EC%A0%80%EC%86%8D%EB%85%B8%ED%99%94+%ED%98%88%EB%8B%B9", "source": "건강뉴스 요약", "date": "2026-12"},
            ],
        },
        "항염 식단": {
            "category": "면역·회복",
            "weight": 5,
            "color": "#16a34a",
            "summary": "초가공식품·트랜스지방·과잉 당류를 줄이고 오메가-3, 채소, 베리류, 올리브오일 등 항산화 식품을 늘리는 식단입니다.",
            "merit": "만성 염증 부담 완화, 자가면역·피로 회복 환경 조성",
            "caution": "특정 식재료 알레르기나 소화 민감 반응이 있는 경우 개인별 반응 기록이 필요합니다.",
            "news": [
                {"title": "자가면역·만성염증 관리 돕는 항염 식재료 7가지 정리", "url": "https://news.google.com/search?hl=ko&gl=KR&ceid=KR%3Ako&q=%ED%95%AD%EC%97%BC+%EC%8B%9D%EB%8B%A8", "source": "의학칼럼", "date": "2026-12"},
                {"title": "오메가-3와 폴리페놀 섭취가 피로 회복과 혈관 건강에 미치는 영향", "url": "https://news.google.com/search?hl=ko&gl=KR&ceid=KR%3Ako&q=%ED%95%AD%EC%97%BC+%EC%8B%9D%EC%9E%AC%EB%A3%8C", "source": "영양브리핑", "date": "2026-12"},
            ],
        },
        "만성피로": {
            "category": "건강고민",
            "weight": 4,
            "color": "#7c3aed",
            "summary": "충분히 쉬어도 회복되지 않는 피로감이 지속되는 상태로, 수면·영양·철분·스트레스·대사 점검이 필요합니다.",
            "merit": "무리한 감량 대신 회복 우선 루틴 설정의 기준점 제공",
            "caution": "원인 불명의 피로가 길어질 경우 극단적 다이어트·고강도 운동을 피하고 의료진 상담이 우선입니다.",
            "news": [
                {"title": "쉬어도 풀리지 않는 만성피로, 식습관과 미량영양소 결핍부터 점검", "url": "https://news.google.com/search?hl=ko&gl=KR&ceid=KR%3Ako&q=%EB%A7%8C%EC%84%B1%ED%94%BC%EB%A1%9C+%EC%98%81%EC%96%91", "source": "헬스리포트", "date": "2026-12"},
                {"title": "피로 누적 시 고강도 운동보다 가벼운 유산소·수면 리듬이 효과적", "url": "https://news.google.com/search?hl=ko&gl=KR&ceid=KR%3Ako&q=%EB%A7%8C%EC%84%B1%ED%94%BC%EB%A1%9C+%EC%9A%B4%EB%8F%99", "source": "건강뉴스 요약", "date": "2026-12"},
            ],
        },
        "자가면역": {
            "category": "건강고민",
            "weight": 4,
            "color": "#db2777",
            "summary": "면역체계 과민 반응과 염증 조절이 중요한 상태로, 자극적인 식단·과로·수면 부족을 피하는 관리가 핵심입니다.",
            "merit": "염증 유발 요인 최소화 및 안정적인 컨디션 유지",
            "caution": "개별 질환과 복용 약물에 따라 피해야 할 보충제·식재료가 다르므로 전문의 지침을 우선해야 합니다.",
            "news": [
                {"title": "자가면역질환 환자를 위한 자극 줄이는 식생활과 수면 관리 원칙", "url": "https://news.google.com/search?hl=ko&gl=KR&ceid=KR%3Ako&q=%EC%9E%90%EA%B0%80%EB%A9%B4%EC%97%AD+%EC%8B%9D%EB%8B%A8", "source": "의학칼럼", "date": "2026-12"},
                {"title": "과도한 열량 제한과 격렬한 운동이 면역 균형에 주는 부담", "url": "https://news.google.com/search?hl=ko&gl=KR&ceid=KR%3Ako&q=%EC%9E%90%EA%B0%80%EB%A9%B4%EC%97%AD+%ED%94%BC%EB%A1%9C", "source": "바이오트렌드", "date": "2026-12"},
            ],
        },
        "혈당 관리": {
            "category": "대사·에너지",
            "weight": 4,
            "color": "#0891b2",
            "summary": "식후 급격한 혈당 상승과 하강을 줄여 하루 동안 일정한 집중력과 에너지를 유지하는 관리법입니다.",
            "merit": "식곤증 완화, 인슐린 저항성 예방, 체지방 축적 억제",
            "caution": "당류를 무조건 0으로 줄이기보다 식이섬유·단백질·지방을 함께 먹어 흡수 속도를 늦추는 것이 안전합니다.",
            "news": [
                {"title": "채소-단백질-탄수화물 순서 식사법, 식후 혈당 변동 폭 낮춘다", "url": "https://news.google.com/search?hl=ko&gl=KR&ceid=KR%3Ako&q=%ED%98%88%EB%8B%B9+%EA%B4%80%EB%A6%AC+%EC%8B%9D%EC%82%AC%EC%88%9C%EC%84%9C", "source": "영양브리핑", "date": "2026-12"},
                {"title": "혈당 스파이크가 오후 무기력감과 단 음식 갈망 부르는 이유", "url": "https://news.google.com/search?hl=ko&gl=KR&ceid=KR%3Ako&q=%ED%98%88%EB%8B%B9+%EC%8A%A4%ED%8C%8C%EC%9D%B4%ED%81%AC+%ED%94%BC%EB%A1%9C", "source": "라이프헬스", "date": "2026-12"},
            ],
        },
        "존2 유산소": {
            "category": "운동트렌드",
            "weight": 4,
            "color": "#0284c7",
            "summary": "대화가 가능할 정도의 저·중강도 심박수(최대심박수의 60~70%)로 30~45분간 지속하는 유산소 운동입니다.",
            "merit": "미토콘드리아 기능 향상, 지방 대사 효율 개선, 관절·피로 부담 적음",
            "caution": "만성피로가 심한 날에는 15~20분 가벼운 산책으로 줄여 회복을 우선합니다.",
            "news": [
                {"title": "고강도 대신 ‘존2 유산소’… 체력과 대사 효율 높이는 저강도 운동법", "url": "https://news.google.com/search?hl=ko&gl=KR&ceid=KR%3Ako&q=%EC%A1%B42+%EC%9C%A0%EC%82%B0%EC%86%8C", "source": "피트니스뉴스", "date": "2026-12"},
                {"title": "피로한 직장인·학생에게 무리 없는 심박수 기반 걷기·자전거 루틴", "url": "https://news.google.com/search?hl=ko&gl=KR&ceid=KR%3Ako&q=%EC%A0%80%EA%B0%95%EB%8F%84+%EC%9C%A0%EC%82%B0%EC%86%8C+%ED%94%BC%EB%A1%9C", "source": "헬스리포트", "date": "2026-12"},
            ],
        },
        "수면 루틴": {
            "category": "회복습관",
            "weight": 3,
            "color": "#4f46e5",
            "summary": "일정한 기상 시간, 취침 전 빛·카페인 조절, 마그네슘·이완 습관으로 깊은 수면과 호르몬 회복을 돕는 루틴입니다.",
            "merit": "코르티솔 안정, 식욕 조절 호르몬 균형, 피로 회복 핵심 기반",
            "caution": "취침 직전 과식이나 격렬한 운동은 수면 질을 떨어뜨릴 수 있습니다.",
            "news": [
                {"title": "수면 위생과 아침 햇빛 노출이 만성피로 회복에 미치는 결정적 역할", "url": "https://news.google.com/search?hl=ko&gl=KR&ceid=KR%3Ako&q=%EC%88%98%EB%A9%B4+%EB%A3%A8%ED%8B%B4+%ED%94%BC%EB%A1%9C", "source": "라이프헬스", "date": "2026-12"},
                {"title": "다이어트 정체기와 피로, 칼로리보다 수면 시간부터 점검해야", "url": "https://news.google.com/search?hl=ko&gl=KR&ceid=KR%3Ako&q=%EC%88%98%EB%A9%B4+%EB%8C%80%EC%82%AC+%ED%94%BC%EB%A1%9C", "source": "건강뉴스 요약", "date": "2026-12"},
            ],
        },
    },
}


DEFAULT_STATE = {
    "active_tab": "1. 기본 정보 & 식이·건강 상태",
    "age": 23,
    "gender": "여성",
    "height": 163.0,
    "weight": 54.0,
    "waist": 65.0,
    "smm": 0.0,
    "bfp": 0.0,
    "activity": 1.375,
    "diet_styles": ["일반 균형식"],
    "health_conditions": [],
    "fatigue_guide_type": "만성피로 의심",
    "quick_trend_pick": "수면·회복 루틴",
    "body_goal_type": "활력 균형형 (적정 근육 + 안정적인 체지방, 피로 최소화)",
    "body_concerns": ["무기력·체력 저하"],
    "target_weight": 0.0,
    "reflect_body": [
        "적정 체중 범위 유지/조절",
        "골격근량 보호 및 점진적 증가",
        "피로 악화 방지(급격한 감량 제한)",
    ],
    "health_priorities": ["수면 및 피로 회복"],
    "weeks": 12,
    "goal_metric_type": "몸무게 (kg)",
    "goal_metric_value": 0.0,
    "fatigue_today": False,
    "selected_keywords": ["저속노화", "마이크로바이옴", "존2 유산소"],
    "adopted_keywords": [],
    "custom_keywords": [],
}

for k, v in DEFAULT_STATE.items():
    if k not in st.session_state:
        st.session_state[k] = list(v) if isinstance(v, list) else v


def load_sample_state():
    st.session_state.age = 22
    st.session_state.gender = "여성"
    st.session_state.height = 162.0
    st.session_state.weight = 53.0
    st.session_state.waist = 64.0
    st.session_state.smm = 20.5
    st.session_state.bfp = 25.5
    st.session_state.activity = 1.375
    st.session_state.diet_styles = ["지중해식", "간헐적 단식"]
    st.session_state.health_conditions = ["만성피로", "소화불량/위장 민감", "빈혈/철분 부족 경향"]
    st.session_state.fatigue_guide_type = "만성피로 의심"
    st.session_state.quick_trend_pick = "수면·회복 루틴"
    st.session_state.body_goal_type = "활력 균형형 (적정 근육 + 안정적인 체지방, 피로 최소화)"
    st.session_state.body_concerns = ["무기력·체력 저하", "부종·순환 저하"]
    st.session_state.health_priorities = [
        "수면 및 피로 회복",
        "장내 환경(마이크로바이옴) 개선",
        "빈혈 및 미량영양소 보충",
        "관절·피로 부담 적은 저강도 운동",
    ]
    st.session_state.weeks = 16
    st.session_state.goal_metric_type = "몸무게 (kg)"
    st.session_state.goal_metric_value = 0.0
    st.session_state.fatigue_today = True
    st.session_state.adopted_keywords = ["항염 식단", "마이크로바이옴"]
    sync_auto_keywords()


def reset_all_state():
    for k, v in DEFAULT_STATE.items():
        st.session_state[k] = list(v) if isinstance(v, list) else v



def calc_bmi(weight_kg: float, height_cm: float) -> float:
    h_m = max(1.0, height_cm / 100.0)
    return weight_kg / (h_m * h_m)


def classify_bmi_kr(bmi: float) -> str:
    if bmi < 18.5:
        return "저체중"
    if bmi < 23.0:
        return "정상"
    if bmi < 25.0:
        return "과체중"
    return "비만"


def calc_bmr_mifflin(weight_kg: float, height_cm: float, age: int, gender: str) -> float:
    base = 10.0 * weight_kg + 6.25 * height_cm - 5.0 * age
    return base + 5.0 if gender == "남성" else base - 161.0


def calc_rfm(height_cm: float, waist_cm: float, gender: str) -> float:
    if waist_cm <= 0 or height_cm <= 0:
        return 0.0
    if gender == "여성":
        return 76.0 - 20.0 * (height_cm / waist_cm)
    return 64.0 - 20.0 * (height_cm / waist_cm)


def evaluate_diets():
    conds = st.session_state.health_conditions
    styles = st.session_state.diet_styles

    diets = [
        {"name": "지중해식", "desc": "올리브오일, 채소, 통곡물, 생선, 견과류 중심의 균형 항염 식단", "score": 80, "plus": ["불포화지방과 항산화 성분이 풍부해 전반적인 대사·심혈관 균형에 유리"], "minus": []},
        {"name": "저속노화/저혈당식", "desc": "정제 탄수화물·단순당을 줄이고 식이섬유·단백질·통곡물로 혈당을 완만하게 유지", "score": 78, "plus": ["식후 혈당 급등락을 줄여 오후 식곤증과 에너지 기복 완화에 도움"], "minus": []},
        {"name": "항염·면역 밸런스식", "desc": "초가공식품·과잉 당류를 줄이고 오메가-3와 미량영양소를 충분히 보충하는 식단", "score": 78, "plus": ["염증 자극 요소를 줄이고 회복 중심 영양 밀도를 확보하는 데 적합"], "minus": []},
        {"name": "일반 균형식", "desc": "탄수화물·단백질·지방을 극단적 제한 없이 고르게 배분하는 표준 식단", "score": 75, "plus": ["사회생활과 병행하기 쉽고 특정 영양소 결핍 위험이 낮음"], "minus": []},
        {"name": "저포드맵/소화완화식", "desc": "장내 발효가 과도한 당류와 자극적 식재료를 일시적으로 줄여 위장 부담을 낮추는 식단", "score": 68, "plus": ["소화불량·복부 팽만감이 있을 때 위장 휴식에 도움"], "minus": ["장기간 엄격하게 유지하면 장내 유익균 다양성이 줄어들 수 있어 단계적 재도입 필요"]},
        {"name": "페스코/락토오보", "desc": "붉은 육류를 줄이고 생선·달걀·유제품·채소 위주로 구성하는 유연한 채식", "score": 72, "plus": ["포화지방 부담을 낮추면서 오메가-3·단백질 확보 가능"], "minus": []},
        {"name": "간헐적 단식", "desc": "하루 중 식사 시간 창(예: 8~10시간)을 제한하고 공복 시간을 확보하는 방식", "score": 66, "plus": ["야식 습관 교정과 인슐린 휴식 시간 확보에 유리"], "minus": []},
        {"name": "저탄고지(키토제닉)", "desc": "탄수화물을 매우 낮추고 지방 섭취 비율을 크게 높이는 식단", "score": 60, "plus": ["단기 체중 감량 및 탄수화물 갈망 억제에 반응하는 경우가 있음"], "minus": ["초기 피로감(키토 플루)·변비·미량영양소 부족이 나타날 수 있음"]},
        {"name": "비건(완전채식)", "desc": "모든 동물성 식품을 배제하고 식물성 식재료로만 구성하는 식단", "score": 62, "plus": ["식이섬유와 파이토케미컬 섭취량이 높아짐"], "minus": ["비타민 B12·철분·아연·오메가-3(EPA/DHA) 보충 설계가 필수적"]},
        {"name": "카니보어(육식 위주)", "desc": "식물성 식품을 최소화하고 육류·동물성 식품 위주로 섭취하는 극단적 제한식", "score": 48, "plus": ["특정 식물성 식재료에 심한 과민 반응이 있을 때 일시적 제거식으로 거론됨"], "minus": ["식이섬유·항산화 성분 부재로 마이크로바이옴 저하 및 장기 안전성 우려가 큼"]},
    ]

    for d in diets:
        name = d["name"]
        if name in styles:
            d["score"] += 5
            d["plus"].append("현재 선호·관심 식이요법으로 직접 선택함")

        if "만성피로" in conds or "원인 불명의 피로" in conds:
            if name in ("항염·면역 밸런스식", "지중해식", "저속노화/저혈당식"):
                d["score"] += 12
                d["plus"].append("만성·원인 불명 피로 시 에너지 고갈을 막고 미량영양소·항산화 보충에 유리")
            if name in ("간헐적 단식", "저탄고지(키토제닉)", "카니보어(육식 위주)"):
                d["score"] -= 18
                d["minus"].append("만성피로 상태에서 공복 연장·극단적 탄수화물 제한은 어지럼증·부신·회복 피로를 악화시킬 수 있음")

        if "자가면역질환" in conds:
            if name in ("항염·면역 밸런스식", "지중해식"):
                d["score"] += 14
                d["plus"].append("자가면역 관리 핵심인 염증 반응 완화 및 오메가-3·폴리페놀 공급에 적합")
            if name in ("카니보어(육식 위주)", "간헐적 단식"):
                d["score"] -= 15
                d["minus"].append("극단적 제한·단식은 면역·호르몬 스트레스와 영양 불균형을 유발할 수 있어 주의 필요")

        if "소화불량/위장 민감" in conds:
            if name == "저포드맵/소화완화식":
                d["score"] += 18
                d["plus"].append("소화불량·위장 민감 증상 완화를 위한 1차 조절 식단으로 적합")
            if name in ("비건(완전채식)", "저탄고지(키토제닉)", "카니보어(육식 위주)"):
                d["score"] -= 14
                d["minus"].append("고지방 육식 또는 과도한 생채소·콩류는 소화 효소 부담과 복부 팽만을 유발할 수 있음")

        if "빈혈/철분 부족 경향" in conds:
            if name in ("지중해식", "일반 균형식", "페스코/락토오보"):
                d["score"] += 8
                d["plus"].append("흡수율 높은 헴철·단백질 및 비타민C 채소 조합이 용이")
            if name in ("비건(완전채식)", "간헐적 단식"):
                d["score"] -= 16
                d["minus"].append("빈혈 경향 시 식물성 비헴철만으로는 흡수율이 낮거나 식사 횟수 감소로 철분 부족 심화 가능")

        if "혈당 변동/식곤증" in conds and name in ("저속노화/저혈당식", "지중해식"):
            d["score"] += 15
            d["plus"].append("혈당 스파이크와 식후 급격한 피로감을 줄이는 데 직접적 도움")

        if "고지혈증/콜레스테롤" in conds:
            if name in ("지중해식", "페스코/락토오보", "저속노화/저혈당식"):
                d["score"] += 12
                d["plus"].append("포화지방을 낮추고 불포화지방·식이섬유를 늘려 혈중 지질 개선에 유리")
            if name in ("저탄고지(키토제닉)", "카니보어(육식 위주)"):
                d["score"] -= 22
                d["minus"].append("고지혈증 상태에서 포화지방·콜레스테롤 비중이 높은 식단은 LDL 수치를 악화시킬 위험이 큼")

        if "고혈압/부종" in conds and name in ("지중해식", "항염·면역 밸런스식"):
            d["score"] += 10
            d["plus"].append("칼륨·마그네슘 섭취와 나트륨 조절에 유리")

        if "다이어트 정체기" in conds:
            if name in ("지중해식", "저속노화/저혈당식", "일반 균형식"):
                d["score"] += 7
                d["plus"].append("대사 적응과 피로 누적을 줄이며 식사량·수면·활동량을 안정적으로 재정비하는 데 유리")
            if name in ("저탄고지(키토제닉)", "카니보어(육식 위주)"):
                d["score"] -= 8
                d["minus"].append("정체기 돌파를 위해 극단적 탄수화물 제한을 반복하면 피로·폭식 반동 위험이 커질 수 있음")

        if "폭식·야식 반복" in conds:
            if name in ("저속노화/저혈당식", "지중해식", "일반 균형식"):
                d["score"] += 9
                d["plus"].append("낮 시간대 규칙적인 단백질·식이섬유·복합탄수화물 섭취로 저녁·야간 폭식 충동 완화에 도움")
            if name in ("간헐적 단식", "저탄고지(키토제닉)"):
                d["score"] -= 10
                d["minus"].append("강한 공복이나 과도한 식품 제한은 야간 보상 심리·폭식 패턴을 자극할 수 있음")

        if "근손실·체력 저하" in conds:
            if name in ("일반 균형식", "지중해식", "페스코/락토오보"):
                d["score"] += 10
                d["plus"].append("충분한 단백질과 에너지 섭취로 골격근 유지 및 일상 체력 회복에 유리")
            if name in ("비건(완전채식)", "카니보어(육식 위주)", "간헐적 단식"):
                d["score"] -= 9
                d["minus"].append("단백질 합성에 필요한 총열량·아미노산·회복 영양소가 부족해지면 근손실 우려가 있음")

        if "운동 후 근육통·회복 지연" in conds:
            if name in ("항염·면역 밸런스식", "지중해식", "일반 균형식"):
                d["score"] += 9
                d["plus"].append("운동 후 염증 회복과 글리코겐·단백질 보충을 통해 다음 세션 컨디션 유지에 도움")
            if name in ("저탄고지(키토제닉)", "간헐적 단식"):
                d["score"] -= 8
                d["minus"].append("운동 전후 에너지·글리코겐 공급이 부족하면 회복 지연과 피로 누적이 길어질 수 있음")

        if "변비·배변 불규칙" in conds:
            if name in ("지중해식", "저속노화/저혈당식", "비건(완전채식)"):
                d["score"] += 9
                d["plus"].append("식이섬유와 수분·항산화 식재료 비중을 높여 장 운동과 배변 리듬 개선에 유리")
            if name in ("카니보어(육식 위주)", "저탄고지(키토제닉)"):
                d["score"] -= 12
                d["minus"].append("식이섬유 섭취가 크게 줄어들면 변비와 배변 불규칙이 심해질 수 있음")

        d["score"] = max(20, min(98, d["score"]))
        d["status"] = "추천" if d["score"] >= 82 else ("무난/보완 가능" if d["score"] >= 68 else "주의")

    diets.sort(key=lambda x: x["score"], reverse=True)
    return diets


def evaluate_body_types():
    conds = st.session_state.health_conditions
    h_m = max(1.0, st.session_state.height / 100.0)
    cur_w = st.session_state.weight
    gender = st.session_state.gender
    goal_label = st.session_state.body_goal_type

    has_fatigue_or_immune = any(
        c in conds for c in ("만성피로", "원인 불명의 피로", "자가면역질환", "빈혈/철분 부족 경향")
    )
    std_weight = round(h_m * h_m * (22.0 if gender == "남성" else 21.0), 1)

    types = [
        {
            "id": "vitality",
            "match_label": "활력 균형형 (적정 근육 + 안정적인 체지방, 피로 최소화)",
            "name": "활력 균형형 (적정 근육 + 안정 체지방)",
            "target_weight": std_weight,
            "target_bfp": "15~18%" if gender == "남성" else "22~25%",
            "score": 86,
            "plus": ["대사·호르몬·면역 회복에 가장 안정적인 에너지 여유 확보"],
            "minus": ["단기간에 극적인 외형 변화보다는 꾸준한 컨디션 유지에 초점"],
            "risk_warning": "큰 부작용은 적으나, 활동량이 너무 줄어들면 체지방이 서서히 늘 수 있습니다.",
        },
        {
            "id": "lean",
            "match_label": "슬림 탄탄형 (체지방 감량 + 근선명도 유지)",
            "name": "슬림 탄탄형 (완만 체지방 감량 + 근선명도 유지)",
            "target_weight": round(std_weight * 0.94, 1),
            "target_bfp": "12~15%" if gender == "남성" else "19~22%",
            "score": 76,
            "plus": ["관절 부담 완화 및 가벼운 움직임·심혈관 지표 개선"],
            "minus": [],
            "risk_warning": "열량 적자를 과하게 잡으면 근손실과 오후 피로 누적이 생길 수 있습니다.",
        },
        {
            "id": "muscle",
            "match_label": "근육·체력 증량형 (골격근량 증가 + 기초체력 강화)",
            "name": "근육·체력 증량형 (골격근량 증가 + 기초체력 강화)",
            "target_weight": round(std_weight * 1.04, 1),
            "target_bfp": "14~18%" if gender == "남성" else "21~25%",
            "score": 74,
            "plus": ["기초대사 기반 강화, 추위·피로 내성 및 일상 체력 향상"],
            "minus": [],
            "risk_warning": "식사량을 급격히 늘리면 소화불량·위장 피로가 생길 수 있어 소량씩 분할 증량이 안전합니다.",
        },
        {
            "id": "slim_extreme",
            "match_label": "극단적 저체중·마른 체형 추구",
            "name": "극단적 저체중·마른 체형 추구",
            "target_weight": round(h_m * h_m * 17.8, 1),
            "target_bfp": "10% 이하" if gender == "남성" else "17% 이하",
            "score": 45,
            "plus": ["가벼운 외형 선호 충족"],
            "minus": ["에너지 비축량 부족으로 면역 저하, 추위 민감, 호르몬 불균형 위험"],
            "risk_warning": "만성피로·빈혈·자가면역 경향이 있는 경우 증상 악화와 근감소·폭식 반동 위험이 매우 높습니다.",
        },
    ]

    for t in types:
        if t["match_label"] == goal_label:
            t["score"] += 6
            t["plus"].append("2번 설문에서 본인이 직접 희망 체형으로 선택함")

        if has_fatigue_or_immune:
            if t["id"] == "vitality":
                t["score"] += 10
                t["plus"].append("만성피로·자가면역·빈혈 경향 시 회복 에너지를 해치지 않는 최우선 체형")
            elif t["id"] == "lean":
                t["score"] -= 6
                t["minus"].append("피로·면역 고민이 있을 때는 감량 속도를 평소보다 절반 수준으로 늦춰야 안전함")
            elif t["id"] == "slim_extreme":
                t["score"] -= 22
                t["minus"].append("만성피로·면역 저하 상태에서 저체중 추구는 회복 불능 피로·어지럼증 유발 가능")

        if "소화불량/위장 민감" in conds and t["id"] == "muscle":
            t["score"] -= 8
            t["minus"].append("소화불량이 있을 때 과잉 칼로리 증량은 위장 부담을 키울 수 있음")

        t["score"] = max(15, min(98, t["score"]))
        t["status"] = "추천" if t["score"] >= 80 else ("조건부 가능" if t["score"] >= 65 else "주의")

    types.sort(key=lambda x: x["score"], reverse=True)
    return types, cur_w


def calculate_plan():
    age = int(st.session_state.age)
    h = float(st.session_state.height)
    w = float(st.session_state.weight)
    waist = float(st.session_state.waist)
    act = float(st.session_state.activity)
    gender = st.session_state.gender

    bmi = calc_bmi(w, h)
    bmi_status = classify_bmi_kr(bmi)
    rfm = calc_rfm(h, waist, gender)
    bmr_mifflin = calc_bmr_mifflin(w, h, age, gender)

    bfp_input = float(st.session_state.bfp)
    if 3.0 < bfp_input < 60.0:
        bfp_val = bfp_input
        bfp_source_label = "인바디 입력값"
    else:
        if waist > 0 and rfm > 0:
            bfp_val = rfm
            bfp_source_label = "RFM 허리둘레 추정치"
        else:
            bfp_val = (1.2 * bmi + 0.23 * age - 16.2) if gender == "남성" else (1.2 * bmi + 0.23 * age - 5.4)
            bfp_source_label = "BMI 기반 추정치"
        bfp_val = max(10.0, min(45.0, bfp_val))

    lbm = w * (1.0 - bfp_val / 100.0)
    bmr_katch = 370.0 + 21.6 * lbm

    avg_bmr = (bmr_mifflin + bmr_katch) / 2.0
    tdee_mifflin = bmr_mifflin * act
    tdee_katch = bmr_katch * act
    avg_tdee = (tdee_mifflin + tdee_katch) / 2.0

    ranked_bodies, _ = evaluate_body_types()
    top_body = ranked_bodies[0]

    weeks = int(st.session_state.weeks)
    goal_metric_type = st.session_state.goal_metric_type
    raw_goal_val = float(st.session_state.goal_metric_value)
    cur_smm = float(st.session_state.smm) if float(st.session_state.smm) > 0 else round(lbm * 0.56, 1)

    default_target_w = float(st.session_state.target_weight) if float(st.session_state.target_weight) > 0 else top_body["target_weight"]

    if goal_metric_type == "체지방률 (%)":
        goal_metric_label = "체지방률"
        goal_metric_unit = "%"
        current_metric_val = round(bfp_val, 1)
        desired_bfp = max(5.0, min(55.0, raw_goal_val)) if raw_goal_val > 0 else max(14.0, round(bfp_val - 2.5, 1))
        target_metric_val = desired_bfp
        keep_lbm = max(20.0, lbm)
        implied_target_w = round(keep_lbm / max(0.45, 1.0 - desired_bfp / 100.0), 1)
    elif goal_metric_type == "골격근량 (kg)":
        goal_metric_label = "골격근량"
        goal_metric_unit = "kg"
        current_metric_val = cur_smm
        desired_smm = max(8.0, min(70.0, raw_goal_val)) if raw_goal_val > 0 else round(cur_smm + 1.2, 1)
        target_metric_val = desired_smm
        smm_delta = desired_smm - cur_smm
        implied_target_w = round(max(30.0, w + smm_delta * 1.35), 1)
    else:
        goal_metric_label = "몸무게"
        goal_metric_unit = "kg"
        current_metric_val = round(w, 1)
        desired_w = raw_goal_val if raw_goal_val > 0 else default_target_w
        target_metric_val = round(desired_w, 1)
        implied_target_w = target_metric_val

    weight_diff = implied_target_w - w
    total_kcal_delta = weight_diff * 7700.0
    required_daily_delta = total_kcal_delta / (weeks * 7.0)
    weekly_change_target = weight_diff / weeks

    abs_weekly = abs(weekly_change_target)
    if abs_weekly >= 0.65 or abs(required_daily_delta) >= 650:
        computed_intensity_level = "고강도(주의 필요)"
        computed_intensity_desc = "선택한 기간 대비 목표 변화폭이 큽니다. 근손실·피로 악화를 막기 위해 기간을 늘리거나 목표를 조정하는 것이 안전합니다."
        intensity_code = "intensive"
    elif abs_weekly >= 0.35 or abs(required_daily_delta) >= 350:
        computed_intensity_level = "보통~적극"
        computed_intensity_desc = "목표 달성을 위해 꾸준한 식단 조절과 규칙적 운동 병행이 필요한 중간 이상 강도입니다."
        intensity_code = "standard"
    elif abs_weekly >= 0.12 or abs(required_daily_delta) >= 120:
        computed_intensity_level = "완만~보통"
        computed_intensity_desc = "일상 컨디션과 체력을 유지하면서 점진적으로 변화를 만들기 적합한 강도입니다."
        intensity_code = "standard"
    else:
        computed_intensity_level = "완만"
        computed_intensity_desc = "주간 변화폭이 작아 신체 부담과 피로 누적이 적은 수준입니다."
        intensity_code = "gentle"

    adjusted_delta = required_daily_delta
    has_fatigue_or_immune = any(
        c in st.session_state.health_conditions for c in ("만성피로", "원인 불명의 피로", "자가면역질환")
    )
    max_deficit = -350.0 if has_fatigue_or_immune else -550.0
    max_surplus = 400.0
    safety_alert = ""

    if adjusted_delta < max_deficit:
        adjusted_delta = max_deficit
        safety_alert = "입력하신 기간·목표 기준 필요 칼로리 적자가 커서 근손실·피로 악화 방지를 위해 일일 적자를 안전 상한선으로 보정했습니다. 목표 기간(주)을 늘려 보세요."
    elif adjusted_delta > max_surplus:
        adjusted_delta = max_surplus
        safety_alert = "단기간 과잉 증량은 소화 부담과 체지방 증가를 유발할 수 있어 일일 잉여 칼로리를 안전 범위로 보정했습니다."

    target_calories = round(avg_tdee + adjusted_delta)
    min_floor = max(1200, round(avg_bmr))
    if target_calories < min_floor:
        target_calories = min_floor
        safety_alert += " (최소 섭취 하한선/기초대사량 보호를 위해 목표 섭취량을 조정했습니다.)"

    is_muscle_focus = (goal_metric_type == "골격근량 (kg)") or ("근육·체력 증량형" in st.session_state.body_goal_type)
    protein_g = round(w * (1.6 if is_muscle_focus else 1.3))
    fat_g = round((target_calories * 0.27) / 9.0)
    carb_g = max(80, round((target_calories - protein_g * 4 - fat_g * 9) / 4.0))
    sugar_limit_g = round((target_calories * 0.08) / 4.0)
    water_ml = round(w * 33)

    effective_daily_delta = target_calories - avg_tdee
    est_total_change_kg = (effective_daily_delta * 7.0 * weeks) / 7700.0

    trajectory = []
    for wk in range(weeks + 1):
        proj_w = w + (effective_daily_delta * 7.0 * wk) / 7700.0
        trajectory.append({"주차": wk, "예상 체중(kg)": round(proj_w, 2)})

    return {
        "bmi": round(bmi, 1),
        "bmi_status": bmi_status,
        "rfm": round(rfm, 1),
        "bmr_mifflin": round(bmr_mifflin),
        "bmr_katch": round(bmr_katch),
        "tdee_mifflin": round(tdee_mifflin),
        "tdee_katch": round(tdee_katch),
        "avg_tdee": round(avg_tdee),
        "bfp_used": round(bfp_val, 1),
        "bfp_source_label": bfp_source_label,
        "current_w": round(w, 1),
        "target_w": implied_target_w,
        "goal_metric_label": goal_metric_label,
        "goal_metric_unit": goal_metric_unit,
        "current_metric_val": current_metric_val,
        "target_metric_val": target_metric_val,
        "weekly_change_target": round(weekly_change_target, 2),
        "required_daily_delta": round(required_daily_delta),
        "computed_intensity_level": computed_intensity_level,
        "computed_intensity_desc": computed_intensity_desc,
        "intensity_code": intensity_code,
        "weeks": weeks,
        "daily_delta": round(effective_daily_delta),
        "target_calories": target_calories,
        "est_total_change_kg": round(est_total_change_kg, 2),
        "projected_end_weight": round(w + est_total_change_kg, 2),
        "trajectory": trajectory,
        "protein_g": protein_g,
        "carb_g": carb_g,
        "fat_g": fat_g,
        "sugar_limit_g": sugar_limit_g,
        "water_ml": water_ml,
        "safety_alert": safety_alert,
        "has_fatigue_or_immune": has_fatigue_or_immune,
    }


def sync_auto_keywords():
    auto_set = set()
    for d in st.session_state.diet_styles:
        if "간헐적 단식" in d:
            auto_set.add("간헐적 단식")
        if "키토제닉" in d:
            auto_set.add("키토제닉")
        if "저속노화" in d:
            auto_set.add("저속노화")
        if "항염" in d:
            auto_set.add("항염 식단")
        if "저포드맵" in d:
            auto_set.add("마이크로바이옴")

    for c in st.session_state.health_conditions:
        if "피로" in c:
            auto_set.add("만성피로")
        if "자가면역" in c:
            auto_set.update(["자가면역", "항염 식단"])
        if "소화불량" in c:
            auto_set.add("마이크로바이옴")
        if "혈당" in c:
            auto_set.add("혈당 관리")
        if "수면" in c:
            auto_set.add("수면 루틴")

    for p in st.session_state.health_priorities:
        if "수면" in p:
            auto_set.add("수면 루틴")
        if "염증" in p:
            auto_set.add("항염 식단")
        if "혈당" in p:
            auto_set.add("혈당 관리")
        if "마이크로바이옴" in p:
            auto_set.add("마이크로바이옴")
        if "저강도 운동" in p:
            auto_set.add("존2 유산소")

    if not auto_set:
        auto_set.update(["저속노화", "마이크로바이옴", "존2 유산소"])

    merged = list(dict.fromkeys(list(st.session_state.selected_keywords) + list(auto_set)))
    st.session_state.selected_keywords = merged


@st.cache_data(ttl=600, show_spinner=False)
def fetch_google_news_rss(keyword: str):
    kw_clean = (keyword or "건강 식단 피로").strip()
    q = quote_plus(kw_clean)
    url = f"https://news.google.com/rss/search?q={q}&hl=ko&gl=KR&ceid=KR:ko"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
        "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8",
    }
    try:
        resp = requests.get(url, timeout=8, headers=headers)
        resp.raise_for_status()
        root = ET.fromstring(resp.content)
        items = []
        for item in root.findall(".//item")[:6]:
            title = (item.findtext("title") or "제목 없음").strip()
            link = (item.findtext("link") or "").strip()
            pub_date = (item.findtext("pubDate") or "").strip()
            source_el = item.find("source")
            source = (source_el.text if source_el is not None and source_el.text else "Google 뉴스").strip()
            items.append({"title": title, "url": link, "date": pub_date, "source": source})
        if items:
            return "live", items
    except Exception as e:
        fallback_items = [
            {
                "title": f"Google 뉴스에서 '{kw_clean}' 최신 기사 검색 결과 보기",
                "url": f"https://news.google.com/search?q={q}&hl=ko&gl=KR&ceid=KR:ko",
                "date": "실시간 연결 대기",
                "source": "Google 뉴스 검색",
            },
            {
                "title": f"네이버 뉴스에서 '{kw_clean}' 최신 기사 검색 결과 보기",
                "url": f"https://news.google.com/search?hl=ko&gl=KR&ceid=KR%3Ako&q={q}",
                "date": "실시간 연결 대기",
                "source": "네이버 뉴스 검색",
            },
        ]
        return f"fallback ({type(e).__name__})", fallback_items

    return "fallback", SAMPLE_NEWS



with st.sidebar:
    st.markdown("### 🌿 건강·대사 가이드")
    st.caption("만성피로·면역·체형 균형 설계")

    nav_options = [
        "1. 기본 정보 & 식이·건강 상태",
        "2. 목표 체형 & 리스크 진단",
        "3. 건강관리 우선순위 설문",
        "4. 맞춤 플랜 & 기간·대체안",
        "5. 트렌드 키워드 & 뉴스 크롤링",
    ]
    st.session_state.active_tab = st.radio(
        "메뉴 선택 (선택한 번호만 단독 표시)",
        options=nav_options,
        index=nav_options.index(st.session_state.active_tab),
    )

    st.divider()
    st.markdown("**신체 기본 정보 (실시간 연동)**")
    c1, c2 = st.columns(2)
    with c1:
        st.session_state.gender = st.selectbox("성별", ["여성", "남성"], index=0 if st.session_state.gender == "여성" else 1, key="sb_gender")
        st.session_state.height = st.number_input("키(cm)", min_value=120.0, max_value=230.0, value=float(st.session_state.height), step=0.5, key="sb_height")
        st.session_state.waist = st.number_input("허리둘레(cm)", min_value=40.0, max_value=180.0, value=float(st.session_state.waist), step=0.5, key="sb_waist")
    with c2:
        st.session_state.age = st.number_input("나이(세)", min_value=10, max_value=100, value=int(st.session_state.age), step=1, key="sb_age")
        st.session_state.weight = st.number_input("현재 체중(kg)", min_value=30.0, max_value=250.0, value=float(st.session_state.weight), step=0.5, key="sb_weight")
        act_map = {
            "좌식/거의 활동 없음 (1.2)": 1.2,
            "가벼운 활동·산책 (1.375)": 1.375,
            "보통 활동 (1.55)": 1.55,
            "활발한 활동 (1.725)": 1.725,
        }
        act_labels = list(act_map.keys())
        cur_act_idx = min(range(len(act_labels)), key=lambda i: abs(act_map[act_labels[i]] - float(st.session_state.activity)))
        chosen_act_label = st.selectbox("활동량", act_labels, index=cur_act_idx, key="sb_act")
        st.session_state.activity = act_map[chosen_act_label]

    plan_preview = calculate_plan()
    m1, m2 = st.columns(2)
    m1.metric(f"BMI ({plan_preview['bmi_status']})", f"{plan_preview['bmi']}", f"RFM {plan_preview['rfm']}%")
    m2.metric("Mifflin BMR", f"{plan_preview['bmr_mifflin']} kcal", f"TDEE {plan_preview['avg_tdee']}")

    b1, b2 = st.columns(2)
    if b1.button("시연용 샘플", use_container_width=True):
        load_sample_state()
        st.rerun()
    if b2.button("초기화", use_container_width=True):
        reset_all_state()
        st.rerun()

    with st.expander("? 도움말 & 전체 기능 안내"):
        st.markdown(
            """
            1. **기본 정보 & 식이·건강 상태**: 체성분·선호 식이요법·건강고민을 선택해 식단 적합도 순위·가감점·피로 대체안을 확인합니다.
            2. **목표 체형 & 리스크 진단**: 체형 방향에 따른 목표 수치와 건강고민별 잠재 리스크를 비교합니다.
            3. **건강관리 우선순위 설문**: 선택한 관리 가치별 구체적 실천 포인트를 확인하고 4·5번 창에 연동합니다.
            4. **맞춤 플랜 & 기간·대체안**: 목표 기간(주)과 목표 기준(몸무게/체지방률/골격근량)에 따라 산출된 필요 강도·열량·체중 궤적을 확인합니다.
            5. **트렌드 키워드 & 뉴스 크롤링**: 관심 키워드 요약·주의점 및 실시간 Google 뉴스 RSS를 조회합니다.
            """
        )


ranked_diets_all = evaluate_diets()
ranked_bodies_all, cur_weight_val = evaluate_body_types()
current_plan = calculate_plan()

st.title("개인 맞춤형 대사·피로 관리 및 웰빙 트렌드 대시보드")
cond_summary = ", ".join(st.session_state.health_conditions) if st.session_state.health_conditions else "특이 건강고민 미선택"
adopted_summary = f" | 채택 트렌드: {', '.join(st.session_state.adopted_keywords)}" if st.session_state.adopted_keywords else ""
st.info(
    f"**건강상태:** [{cond_summary}] · **1순위 식단:** {ranked_diets_all[0]['name']} ({ranked_diets_all[0]['score']}점) · "
    f"**1순위 체형:** {ranked_bodies_all[0]['name']} · **목표 열량:** {current_plan['target_calories']} kcal/일{adopted_summary}"
)


active_tab = st.session_state.active_tab


if active_tab == "1. 기본 정보 & 식이·건강 상태":
    st.subheader("1. 기본 정보 & 식이·건강 상태 입력")
    st.caption("만성피로, 자가면역, 원인 불명의 피로, 다이어트 정체기·폭식·근손실 등을 함께 고려해 식단 적합도 순위와 피로 대응 대체안을 계산합니다.")

    with st.container(border=True):
        st.markdown("**① 체성분 선택 입력 (인바디 보유 시 입력, 미입력 시 RFM/표준 추정치 사용)**")
        ic1, ic2 = st.columns(2)
        with ic1:
            st.session_state.smm = st.number_input("골격근량 (kg)", min_value=0.0, max_value=80.0, value=float(st.session_state.smm), step=0.1)
        with ic2:
            st.session_state.bfp = st.number_input("체지방률 (%)", min_value=0.0, max_value=60.0, value=float(st.session_state.bfp), step=0.1)

        st.markdown("**② 선호하거나 시도 중인 식이요법 (복수 선택 가능)**")
        all_diets = [
            "일반 균형식", "지중해식", "저속노화/저혈당식", "항염·면역 밸런스식", "간헐적 단식",
            "저탄고지(키토제닉)", "비건(완전채식)", "페스코/락토오보", "카니보어(육식 위주)", "저포드맵/소화완화식",
        ]
        st.session_state.diet_styles = st.multiselect("식이요법 선택", options=all_diets, default=st.session_state.diet_styles)

        st.markdown("**③ 건강 상태 및 고민 체크 (복수 선택 가능)**")
        all_conditions = [
            "만성피로", "원인 불명의 피로", "자가면역질환", "소화불량/위장 민감", "빈혈/철분 부족 경향",
            "혈당 변동/식곤증", "고지혈증/콜레스테롤", "고혈압/부종", "수면 질 저하",
            "다이어트 정체기", "폭식·야식 반복", "근손실·체력 저하", "운동 후 근육통·회복 지연", "변비·배변 불규칙",
            "특이사항 없음",
        ]
        st.session_state.health_conditions = st.multiselect("건강 상태 및 고민 선택", options=all_conditions, default=st.session_state.health_conditions)
        sync_auto_keywords()

    ranked_diets = evaluate_diets()
    st.markdown("### 식단 적합도 분석 및 추천 순위")
    st.caption("※ 의학적 진단이 아닌 영양·생활습관 참고 지표입니다. '주의' 판정 시 감점 사유와 보완 포인트를 확인하세요.")

    for idx, item in enumerate(ranked_diets, start=1):
        with st.container(border=True):
            col_t, col_b = st.columns([4, 1])
            col_t.markdown(f"**{idx}위. {item['name']} — 적합도 {item['score']}점**")
            col_b.markdown(f"`[{item['status']}]`")
            st.caption(item["desc"])
            st.write(f"**가점 사유:** {' / '.join(item['plus'])}")
            minus_txt = " / ".join(item["minus"]) if item["minus"] else "현재 입력 기준 특이 감점 요인 없음"
            st.write(f"**감점 사유 (주의 포인트):** {minus_txt}")

    top6 = ranked_diets[:6][::-1]
    colors = ["#059669" if d["score"] >= 82 else ("#2563eb" if d["score"] >= 68 else "#dc2626") for d in top6]
    fig_diet = go.Figure(
        go.Bar(
            x=[d["score"] for d in top6],
            y=[d["name"] for d in top6],
            orientation="h",
            marker_color=colors,
            text=[f"{d['score']}점" for d in top6],
            textposition="outside",
        )
    )
    fig_diet.update_layout(
        title="식단 적합도 점수 비교 차트 (상위 6개)",
        xaxis=dict(range=[0, 108], title="적합도 점수"),
        height=320,
        margin=dict(l=20, r=30, t=45, b=25),
    )
    st.plotly_chart(fig_diet, use_container_width=True)

    with st.expander("기준 식단 가감점 모델 참고표 보기"):
        st.dataframe(pd.DataFrame(DIET_BENCHMARKS), use_container_width=True, hide_index=True)

    st.markdown("### 피로 유형별 핵심 대응 & 피로 대체안 가이드")
    fg1, fg2 = st.columns(2)
    with fg1:
        fatigue_keys = list(FATIGUE_GUIDES.keys())
        st.session_state.fatigue_guide_type = st.selectbox(
            "현재 신경 쓰이는 피로/컨디션 유형",
            options=fatigue_keys,
            index=fatigue_keys.index(st.session_state.fatigue_guide_type) if st.session_state.fatigue_guide_type in fatigue_keys else 0,
        )
    with fg2:
        trend_picks = ["간헐적 단식", "저탄고지·혈당 관리", "수면·회복 루틴", "저강도 유산소·근력 유지"]
        st.session_state.quick_trend_pick = st.selectbox(
            "관심 트렌드 키워드 빠른 선택",
            options=trend_picks,
            index=trend_picks.index(st.session_state.quick_trend_pick) if st.session_state.quick_trend_pick in trend_picks else 0,
        )

    guide = FATIGUE_GUIDES[st.session_state.fatigue_guide_type]
    with st.container(border=True):
        st.markdown(f"**선택 유형:** `{st.session_state.fatigue_guide_type}` | **관심 트렌드:** `{st.session_state.quick_trend_pick}`")
        st.warning(f"**핵심 대응:** {guide['core']}")
        st.success(f"**피로 대체안:** {guide['alt']}")



elif active_tab == "2. 목표 체형 & 리스크 진단":
    st.subheader("2. 체형 관련 설문 & 건강고민 맞춤 체형 순위·리스크 진단")
    st.caption("원하는 체형 방향에 응답하면 목표 수치(체중·체지방률·BMI/RFM)와 함께, 해당 체형을 추구할 때 생길 수 있는 리스크를 안내합니다.")

    with st.container(border=True):
        goal_options = [
            "활력 균형형 (적정 근육 + 안정적인 체지방, 피로 최소화)",
            "슬림 탄탄형 (체지방 감량 + 근선명도 유지)",
            "근육·체력 증량형 (골격근량 증가 + 기초체력 강화)",
            "극단적 저체중·마른 체형 추구",
        ]
        st.session_state.body_goal_type = st.radio(
            "Q1. 가장 선호하는 체형 방향은 무엇인가요?",
            options=goal_options,
            index=goal_options.index(st.session_state.body_goal_type) if st.session_state.body_goal_type in goal_options else 0,
        )

        concern_options = ["무기력·체력 저하", "복부·체지방 증가", "마른 체형·저체중", "부종·순환 저하"]
        st.session_state.body_concerns = st.multiselect(
            "Q2. 현재 몸에서 가장 불편하거나 바꾸고 싶은 부분은?",
            options=concern_options,
            default=st.session_state.body_concerns,
        )

        st.session_state.target_weight = st.number_input(
            "Q3. 직접 설정하고 싶은 목표 체중(kg, 자동 산출값 사용 시 0 유지)",
            min_value=0.0,
            max_value=250.0,
            value=float(st.session_state.target_weight),
            step=0.1,
        )

        reflect_options = [
            "적정 체중 범위 유지/조절",
            "골격근량 보호 및 점진적 증가",
            "체지방률 완만 감량",
            "피로 악화 방지(급격한 감량 제한)",
        ]
        st.session_state.reflect_body = st.multiselect(
            "4번 맞춤 플랜에 반영할 체형 목표 선택",
            options=reflect_options,
            default=st.session_state.reflect_body,
        )

    ranked_bodies, cur_w = evaluate_body_types()
    st.markdown("### 건강고민과 가장 잘 들어맞는 체형 순위 & 체형별 잠재 문제점")
    for idx, item in enumerate(ranked_bodies, start=1):
        with st.container(border=True):
            c1, c2 = st.columns([4, 1])
            c1.markdown(f"**{idx}순위. {item['name']} — 매칭 점수 {item['score']}점**")
            c2.markdown(f"`[{item['status']}]`")
            diff = round(item["target_weight"] - cur_w, 1)
            st.write(f"참고 목표 체중: **{item['target_weight']} kg** (현재 {cur_w} kg 대비 {diff:+.1f} kg) / 참고 체지방률 범위: **{item['target_bfp']}**")
            st.write(f"**가점 사유:** {' / '.join(item['plus'])}")
            st.write(f"**감점 사유:** {' / '.join(item['minus']) if item['minus'] else '특이 감점 사유 없음'}")
            st.error(f"**체형 관리 잠재 리스크:** {item['risk_warning']}")

    with st.expander("체형·체성분 추적 지표 기준 순위표 보기"):
        st.dataframe(pd.DataFrame(BODY_BENCHMARKS), use_container_width=True, hide_index=True)



elif active_tab == "3. 건강관리 우선순위 설문":
    st.subheader("3. 건강관리 우선순위 설문")
    st.caption("평소 중요하게 여기는 건강관리 요소를 선택하면, 4번 맞춤 루틴과 5번 자동 크롤링 키워드에 우선 반영됩니다.")

    priority_labels = {
        "수면 및 피로 회복": "아침에 개운하게 일어나고 만성적인 피로를 줄이는 것이 최우선이다.",
        "염증 및 자가면역 안정": "몸의 붓기, 통증, 면역 과민 반응을 가라앉히는 식단·습관이 중요하다.",
        "식후 혈당 및 에너지 안정": "식사 후 심한 졸음(식곤증)이나 단 음식 갈망을 줄이고 싶다.",
        "장내 환경(마이크로바이옴) 개선": "속 더부룩함·소화불량을 줄이고 장 컨디션을 편하게 만들고 싶다.",
        "빈혈 및 미량영양소 보충": "어지럼증·손발 차가움 예방을 위해 철분·비타민·미네랄을 챙기고 싶다.",
        "관절·피로 부담 적은 저강도 운동": "숨이 턱까지 차는 운동보다 꾸준히 할 수 있는 저·중강도 운동이 맞다.",
        "지속 가능한 간편 식사 습관": "복잡한 요리보다 현실적으로 오래 지킬 수 있는 식단 구조가 필요하다.",
    }

    selected_priorities = []
    with st.container(border=True):
        for key, desc in priority_labels.items():
            checked = st.checkbox(desc, value=(key in st.session_state.health_priorities), key=f"prio_{key}")
            if checked:
                selected_priorities.append(key)
    st.session_state.health_priorities = selected_priorities
    sync_auto_keywords()

    st.markdown("### 선택된 건강관리 핵심 가치 요약 (구체적 실천 포인트)")
    with st.container(border=True):
        if not selected_priorities:
            st.write("선택된 항목이 없습니다. 위 설문에서 중요하게 여기는 관리 가치를 체크해 주세요.")
        else:
            for p in selected_priorities:
                point = PRIORITY_POINT_MAP.get(p, "개인 컨디션에 맞춘 회복·영양 균형 및 무리 없는 실천 기준 적용")
                st.markdown(f"- **{p}** → {point}")


elif active_tab == "4. 맞춤 플랜 & 기간·대체안":
    st.subheader("4. 맞춤 관리 플랜 & 기간·목표별 강도·대체방안")
    st.caption("표준식(Mifflin-St Jeor), 체성분식(Katch-McArdle), BMI(한국 기준), RFM을 비교하고 목표 기간과 목표 수치에 따른 필요 강도 및 체중 궤적을 시뮬레이션합니다.")

    col1, col2, col3 = st.columns([1, 1.3, 1.1])

    with col1:
        with st.container(border=True):
            st.markdown("#### 식단 적합도 요약")
            for idx, d in enumerate(evaluate_diets()[:3], start=1):
                with st.container(border=True):
                    st.markdown(f"**{idx}위 {d['name']}** `적합도 {d['score']}점/{d['status']}`")
                    st.caption(f"+ 가점: {d['plus'][0] if d['plus'] else '-'}")
                    st.caption(f"- 감점: {d['minus'][0] if d['minus'] else '주의 요인 적음'}")

    with col2:
        with st.container(border=True):
            st.markdown("#### 공식별 에너지 소비량 & 기간·목표 조절")
            p_init = calculate_plan()
            vc1, vc2 = st.columns(2)
            vc1.metric("Mifflin-St Jeor TDEE", f"{p_init['tdee_mifflin']} kcal", f"BMR {p_init['bmr_mifflin']} kcal")
            vc2.metric(f"Katch-McArdle ({p_init['bfp_source_label']})", f"{p_init['tdee_katch']} kcal", f"BMR {p_init['bmr_katch']} kcal · 체지방 {p_init['bfp_used']}%")

            st.session_state.weeks = st.slider("목표 기간 (주)", min_value=1, max_value=36, value=int(st.session_state.weeks))

            metric_options = ["몸무게 (kg)", "체지방률 (%)", "골격근량 (kg)"]
            prev_metric = st.session_state.goal_metric_type
            new_metric = st.selectbox(
                "목표 산출 기준 선택",
                options=metric_options,
                index=metric_options.index(prev_metric) if prev_metric in metric_options else 0,
            )
            if new_metric != prev_metric:
                st.session_state.goal_metric_type = new_metric
                st.session_state.goal_metric_value = 0.0

            st.session_state.goal_metric_value = st.number_input(
                f"목표 {st.session_state.goal_metric_type} (0 입력 시 추천 목표치 자동 사용)",
                min_value=0.0,
                max_value=250.0,
                value=float(st.session_state.goal_metric_value),
                step=0.1,
            )

            plan = calculate_plan()
            with st.container(border=True):
                st.markdown(
                    f"**산출된 필요 강도:** `{plan['computed_intensity_level']}` "
                    f"({plan['weeks']}주 · {plan['goal_metric_label']} {plan['current_metric_val']}{plan['goal_metric_unit']} → {plan['target_metric_val']}{plan['goal_metric_unit']})"
                )
                st.write(f"필요 주간 체중 변화: **{plan['weekly_change_target']:+.2f} kg/주** | 필요 일일 열량 차이: **{plan['required_daily_delta']:+d} kcal/일**")
                st.caption(plan["computed_intensity_desc"])

            st.write(f"- **탄수화물:** {plan['carb_g']}g (당류 {plan['sugar_limit_g']}g 이하)")
            st.progress(min(1.0, plan["carb_g"] / 260.0))
            st.write(f"- **단백질:** {plan['protein_g']}g")
            st.progress(min(1.0, plan["protein_g"] / 120.0))
            st.write(f"- **지방:** {plan['fat_g']}g")
            st.progress(min(1.0, plan["fat_g"] / 90.0))
            st.write(f"- **수분 섭취 목표:** {plan['water_ml']}ml")
            st.progress(min(1.0, plan["water_ml"] / 2500.0))

            st.session_state.fatigue_today = st.checkbox(
                "오늘 피로도 높음 모드 (부담 최소 대체 루틴 우선)",
                value=bool(st.session_state.fatigue_today),
            )

            traj_df = pd.DataFrame(plan["trajectory"])
            fig_traj = go.Figure(
                go.Scatter(
                    x=traj_df["주차"],
                    y=traj_df["예상 체중(kg)"],
                    mode="lines+markers",
                    line=dict(color="#2563eb", width=3),
                    marker=dict(size=6),
                )
            )
            fig_traj.update_layout(
                title="기간·강도별 예상 체중 궤적 시뮬레이션",
                xaxis_title="경과 주차 (주)",
                yaxis_title="예상 체중 (kg)",
                height=280,
                margin=dict(l=20, r=20, t=42, b=25),
            )
            st.plotly_chart(fig_traj, use_container_width=True)

    with col3:
        with st.container(border=True):
            st.markdown("#### 맞춤 플랜 세부 & 피로 대체안")
            plan = calculate_plan()

            if st.session_state.fatigue_today:
                st.warning(
                    "**[오늘 피로도 높음 모드 활성화됨]**\n"
                    "- **대체 운동:** 15분 가벼운 산책 또는 누워서 하는 호흡·관절 스트레칭\n"
                    "- **대체 식사:** 간단 달걀·두부·따뜻한 채소수프 및 미지근한 수분 보충\n"
                    "- **수면 우선:** 오늘 칼로리 계산 압박을 내려놓고 취침 루틴 앞당기기"
                )

            if plan["safety_alert"]:
                st.info(f"**[안전 보정 안내]** {plan['safety_alert']}")

            st.markdown(
                f"- **목표 설정({plan['goal_metric_label']}):** 현재 {plan['current_metric_val']}{plan['goal_metric_unit']} → "
                f"**{plan['target_metric_val']}{plan['goal_metric_unit']}** (환산 목표 체중 {plan['target_w']} kg · {plan['weeks']}주 · 산출 강도 **{plan['computed_intensity_level']}**)"
            )
            st.markdown(f"- **일일 목표 섭취 칼로리:** **{plan['target_calories']} kcal** (유지 열량 대비 {plan['daily_delta']:+d} kcal)")
            reflect_txt = ", ".join(st.session_state.reflect_body) if st.session_state.reflect_body else "없음 (2번 창에서 체크 가능)"
            st.markdown(f"- **선택 반영된 체형 목표:** {reflect_txt}")

            if st.session_state.fatigue_today or plan["has_fatigue_or_immune"]:
                ex_plan = "피로·회복 우선 루틴: 주 3~4회 존2 걷기/실내자전거 20~30분 + 취침 전 10분 전신 스트레칭 (고강도 인터벌 보류)"
            else:
                ex_plan = "표준 균형 루틴: 주 3회 전신 근력운동 40분 + 주 2~3회 존2 유산소 30~40분"
            st.markdown(f"- **권장 운동 종목:** {ex_plan}")

            alt_notes = []
            if "비건(완전채식)" in st.session_state.diet_styles:
                alt_notes.append("비건 식단 보완: 렌틸콩·템페·두부·병아리콩 조합 + 비타민 B12·철분(비타민C 동시 섭취) 보충")
            if "빈혈/철분 부족 경향" in st.session_state.health_conditions:
                alt_notes.append("빈혈 경향 대체안: 식사 직후 커피·녹차(탄닌) 피하기, 붉은 살코기/조개류 또는 흡수율 높은 철분 식재료 배치")
            if "소화불량/위장 민감" in st.session_state.health_conditions:
                alt_notes.append("위장 민감 대체안: 생채소·찬 음식 대신 익힌 채소·부드러운 단백질(달걀찜·두부·흰살생선)로 전환")
            if "혈당 변동/식곤증" in st.session_state.health_conditions:
                alt_notes.append("혈당 안정 대체안: 식사 시 채소 → 단백질 → 탄수화물 순서 유지, 흰빵·액상당 대신 통곡물·견과류 대체")
            if not alt_notes:
                alt_notes.append("기본 대체안: 외식 시 튀김·단 음료 대신 구이·찜 단백질과 쌈채소·현미밥 반 공기 조합 활용")

            st.markdown("**식이·건강 맞춤 대체방안:**")
            for n in alt_notes:
                st.markdown(f"  - {n}")

    with st.expander("공식 비교 상세표 & 2주 피드백 보정 규칙 보기", expanded=True):
        plan = calculate_plan()
        formula_rows = [
            {"공식 / 지표": "BMI (체질량지수)", "산출값": f"{plan['bmi']} ({plan['bmi_status']})", "특징 및 한계": "신장·체중 비만도 판정에 쓰이나 근육량과 체지방 비율을 직접 구분하지 못합니다."},
            {"공식 / 지표": "Mifflin-St Jeor BMR", "산출값": f"{plan['bmr_mifflin']} kcal/일", "특징 및 한계": "성별·연령·신장·체중 기반 기초대사 추정식으로, 실제 체성분 차이에 따라 오차가 생길 수 있습니다."},
            {"공식 / 지표": "TDEE (활동대사량)", "산출값": f"{plan['avg_tdee']} kcal/일 (Mifflin {plan['tdee_mifflin']} / Katch {plan['tdee_katch']})", "특징 및 한계": "일상 활동량을 반영한 추정 에너지 소비량이며, 활동 강도 선택에 따라 달라집니다."},
            {"공식 / 지표": "RFM (상대적 체지방률 추정)", "산출값": f"{plan['rfm']}%", "특징 및 한계": "신장과 허리둘레 기반 체지방 추정식이며, 측정 위치와 개인 체형에 따라 참고치로만 활용됩니다."},
            {"공식 / 지표": "Katch-McArdle BMR", "산출값": f"{plan['bmr_katch']} kcal/일 ({plan['bfp_source_label']} {plan['bfp_used']}%)", "특징 및 한계": "제지방량을 반영해 근육량이 많은 경우나 체지방률이 높은 경우 보완 지표로 유용합니다."},
        ]
        st.dataframe(pd.DataFrame(formula_rows), use_container_width=True, hide_index=True)
        st.markdown(
            "- **체성분 차이:** 키·몸무게만 쓰는 공식은 골격근량·체지방 분포(RFM/인바디) 차이를 직접 반영하지 못합니다.\n"
            "- **소화·흡수 및 대사 적응:** 장내 환경, 수면 부족, 만성피로·호르몬 상태에 따라 실제 에너지 소비와 흡수 효율이 달라집니다.\n"
            "- **2주 피드백 보정 규칙:** 계산된 칼로리는 '출발선'으로만 삼고, 2주간 주간 평균 체중 변화와 피로도를 관찰해 ±100~150 kcal 단위로 미세 조정하세요."
        )


elif active_tab == "5. 트렌드 키워드 & 뉴스 크롤링":
    st.subheader("5. 맞춤 건강·웰빙 트렌드 키워드 & 최신 뉴스 크롤링")
    st.caption(f"내장 스냅샷 기준 시각: {TRENDS_DATA['updated_at']} · Google 뉴스 RSS 실시간 조회 병행 지원")

    kw_map = TRENDS_DATA["keywords"]
    all_keywords = list(dict.fromkeys(list(kw_map.keys()) + list(st.session_state.custom_keywords)))

    st.session_state.selected_keywords = st.multiselect(
        "① 조회할 트렌드 키워드 선택 (1~3번 입력 기반 자동 연동 및 추가 선택 가능)",
        options=all_keywords,
        default=[k for k in st.session_state.selected_keywords if k in all_keywords],
    )

    ak1, ak2 = st.columns([3, 1])
    with ak1:
        new_kw = st.text_input("직접 키워드 추가", placeholder="예: 마그네슘, 글루타치온, 코르티솔")
    with ak2:
        st.write("")
        st.write("")
        if st.button("키워드 추가", use_container_width=True) and new_kw.strip():
            kw_clean = new_kw.strip()
            if kw_clean not in st.session_state.custom_keywords:
                st.session_state.custom_keywords.append(kw_clean)
            if kw_clean not in st.session_state.selected_keywords:
                st.session_state.selected_keywords.append(kw_clean)
            st.rerun()

    use_live_rss = st.checkbox("Google 뉴스 RSS 실시간 기사 함께 불러오기", value=True)

    st.markdown("### ② 선택 키워드별 요약 · 건강 주의점 · 최신 뉴스 피드")
    if not st.session_state.selected_keywords:
        st.info("위에서 관심 키워드를 1개 이상 선택해 주세요.")
    else:
        for kw in st.session_state.selected_keywords:
            info = kw_map.get(kw)
            is_adopted = kw in st.session_state.adopted_keywords
            with st.container(border=True):
                hc1, hc2 = st.columns([4, 1])
                title_prefix = f"[{info['category']}] " if info else "[사용자 추가] "
                hc1.markdown(f"#### {title_prefix}{kw}")
                btn_label = "★ 채택됨 (해제)" if is_adopted else "☆ 내 플랜에 채택"
                if hc2.button(btn_label, key=f"adopt_{kw}", use_container_width=True):
                    if is_adopted:
                        st.session_state.adopted_keywords.remove(kw)
                    else:
                        st.session_state.adopted_keywords.append(kw)
                    st.rerun()

                if info:
                    st.write(f"**핵심 요약:** {info['summary']}")
                    st.write(f"**기대 이점:** {info['merit']}")
                    st.warning(f"**상황별 위험·주의점:** {info['caution']}")
                    st.markdown("**스냅샷 관련 뉴스:**")
                    for n in info["news"]:
                        st.markdown(f"- [{n['title']}]({n['url']}) ({n['source']} · {n['date']})")
                else:
                    naver_url = f"https://news.google.com/search?hl=ko&gl=KR&ceid=KR%3Ako&q={quote_plus(kw)}"
                    st.markdown(f"- [네이버 뉴스에서 '{kw}' 바로 검색하기 ↗]({naver_url})")

                if use_live_rss:
                    mode, rss_items = fetch_google_news_rss(kw)
                    if mode == "live":
                        label_mode = "실시간 Google 뉴스 RSS (개별 기사 링크)"
                    else:
                        label_mode = f"실시간 RSS 미수신 — 검색 바로가기 ({mode})"
                    st.markdown(f"**{label_mode}:**")
                    for r in rss_items:
                        if r.get("url"):
                            st.markdown(f"- [{r['title']}]({r['url']}) ({r['source']} · {r['date']})")
                        else:
                            st.markdown(f"- {r['title']} ({r['source']})")

st.divider()
st.caption(
    "안내: 본 대시보드의 계산·순위·시뮬레이션·트렌드 정보는 학습 및 일반 참고용이며 의학적 진단을 대신하지 않습니다. "
    "만성피로, 자가면역 증상, 원인 불명의 지속적인 피로가 있다면 전문 의료진과 상담하시기 바랍니다."
)
