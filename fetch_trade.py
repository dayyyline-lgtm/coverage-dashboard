# -*- coding: utf-8 -*-
"""
관세청 수출입무역통계 -> 대체데이터(수출 동향) 수집
---------------------------------------------------
index.html 의  const TRADE = {...};  블록을 갱신합니다.

필요 API (공공데이터포털에서 '활용신청', 무료·자동승인)
  관세청_품목별 국가별 수출입실적(GW)
  https://www.data.go.kr/data/15100475/openapi.do

키는 secrets_local.py 의 DATA_GO_KR_KEY (일반 인증키 Decoding)
또는 환경변수 DATA_GO_KR_KEY.

사용법:  python fetch_trade.py                       받아서 index.html 의 TRADE 블록을 바로 바꾼다(손으로 돌릴 때)
        python fetch_trade.py --out=FILE            받기만 하고 결과를 FILE 에(trade.yml 수집 잡 — repo-write 밖)
        python fetch_trade.py --inject=FILE         FILE 을 지금 index.html 에 끼운다(trade.yml 커밋 잡 — 원격 최신 위)
        python fetch_trade.py --probe               지난달이 공표됐나 1요청으로만 본다(나왔으면 종료코드 0)

2026-12-17 수집 잡과 커밋 잡을 나눴다. 관세청 API 가 느린 날은 전체가 8분을 넘는데(12/17 05시 회차가 8분 제한에 잘림),
그 시간 동안 index.html 쓰기 잠금(repo-write)을 쥐면 시세 회차가 줄을 서다 취소된다. 그래서 받기는 잠금 밖에서
넉넉한 시간으로, 끼우기만 잠금 안에서 한다(boxseats.yml 과 같은 방식).
"""
import urllib.request, urllib.parse, json, re, sys, os, time, datetime
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

from collector_health import note_health

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HTML_PATH = "public/index.html"
API = "https://apis.data.go.kr/1220000/nitemtrade/getNitemtradeList"
SIGUNGU_API = "https://apis.data.go.kr/1220000/sigunguperprlstperacrs/getSigunguPerPrlstPerAcrs"
MONTHS = 24          # 최근 N개월 (12개월씩 2회 조회, YoY 계산용)

# 지역(시군구) 프록시 품목 — 전용 HS가 없어 국가별 통계로는 안 잡히는 종목을 '제조지역'으로 포착.
#   수출은 「제조장소 우편번호」 기준이라, 파마리서치 강릉공장의 기타화장품(330499)=리쥬란·필러가
#   강릉시로 잡힌다. 도(강원) 단위는 원주 등 타 화장품 공장과 혼재하므로 반드시 시(강릉)로 좁힌다.
#   시군구 API 는 HS 6자리 필수. 여러 세부코드는 합산한다.
REGION_ITEMS = [
    {"label": "리쥬란(강릉 기타화장품)", "hs": ["330499"], "sidoCd": "51", "sgg": "강릉",
     "note": "파마리서치 강릉공장 · 기타화장품(330499) 제조지 기준 = 리쥬란 화장품+의료기기(리쥬란HB) 수출 프록시 (전용 HS 없음). "
             "화장품수출+의료기기수출 매출과 분기 상관 0.99 · 매출 ÷ 이 수출(원화) 1.2~1.7(25.1~26.3) — 강릉의 9021·3004 수출은 분기 $1~2M 이라 무시해도 된다."},
    {"label": "창상피복재(안성)", "hs": ["300510", "300590"], "sidoCd": "41", "sgg": "안성",
     "note": "티앤엘 안성공장 · 창상피복재(하이드로콜로이드 여드름패치, 300510+590) 제조지 기준 프록시. 안성이 경기 300590 압도적 1위"},
    # 빙과 — 롯데웰푸드·해태도 있는 품목이라 전국 210500 은 빙그레 프록시가 될 수 없다.
    # 그런데 실측하니 **남양주 한 곳이 85.9%** 였다(26.1~6 누적 $50.1M/$58.3M · 2위 화순 2.8%).
    # 빙그레 본사·도농공장이 남양주다. 논산·김해·광주 공장 몫도 남양주로 신고되는 것으로 보인다.
    # 2026-04-01 해태아이스크림 흡수합병으로 해태 물량까지 빙그레 것이 됐다(존속법인 빙그레).
    {"label": "빙과(남양주)", "hs": ["210500"], "sidoCd": "41", "sgg": "남양주",
     "note": "빙그레 남양주(본사·도농공장) · 아이스크림·빙과류(210500) 제조지 기준 = 메로나·투게더 프록시. "
             "전국 210500 수출의 85.9%가 남양주다(26.1~6 누적 $50.1M/$58.3M · 2위 전남 화순 2.8%). "
             "26-04-01 해태아이스크림 흡수합병 이후는 해태 물량도 여기 포함."},
    {"label": "바나나맛우유(남양주)", "hs": ["040299"], "sidoCd": "41", "sgg": "남양주",
     "note": "빙그레 남양주공장 · 기타 가공유류(040299, 관세청 품목명은 '기타') 제조지 기준 = 바나나맛우유 프록시. "
             "전국 040299 수출의 ~90%가 남양주다(26.1~6 누적 $15.4M/$17.2M · 나머지는 충남 아산·부산 서구 등 소량)."},
    # 제닉 — 마스크팩 ODM 인데 공장(논산)으로는 안 잡힌다. 실측 논산 330790 은 25~26 누적 $1.7M 뿐이다.
    # 물량은 **고객사 본사 소재지**로 신고된다 — 주 고객 바이오던스(콜라겐 마스크)가 강남구다.
    # 강남구 330790 은 전국 시군구 1위($304M · 2위 송파 $190M · 경기 1위 파주 $125M).
    # ⚠ 강남에는 다른 화장품 본사도 많아(에이피알·마녀공장 등) 순수 제닉 몫이 아니다 — '강남 발 마스크팩'
    #   전체를 바이오던스·제닉 프록시로 읽는 것. 시군구 API 는 6자리만 받아 3307904000 으로 못 좁힌다(330790 = 마스크팩 전체 기준).
    # 26.04 $41.3M 이 단독 급등(전후 $19·15M) — 제닉 2Q26 매출 492억(1Q 294억)과 방향이 같다.
    # 종목별 손익 모델(2026-10-24 조사) — 공장 소재지로 회사를 가른다. 라면은 시군구 API 가 6자리만 받아 190230(즉석 국수류 전체).
    {"label": "삼양 라면(원주·밀양·익산)", "hs": ["190230"],
     "areas": [{"sidoCd": "51", "sgg": "원주"}, {"sidoCd": "48", "sgg": "밀양"}, {"sidoCd": "52", "sgg": "익산"}],
     "note": "삼양식품 공장(원주·밀양·익산) 즉석 국수류(190230) 수출 — 2025년 전국의 약 59%. 면스낵 수출 매출 ÷ 이 수출(원화) 1.19~1.44(CV 6.8%)"},
    {"label": "농심 라면(부산 사상·구미·안양)", "hs": ["190230"],
     "areas": [{"sidoCd": "26", "sgg": "사상"}, {"sidoCd": "47", "sgg": "구미"}, {"sidoCd": "41", "sgg": "안양"}],
     "note": "농심 공장(부산 사상·구미·안양) 즉석 국수류(190230) 수출 — 본사 직수출 ÷ 이 수출 CV 7.1%. 미국 현지 생산분은 안 잡힌다"},
    {"label": "화장품(송파)", "hs": ["330410", "330420", "330430", "330491", "330499"], "sidoCd": "11", "sgg": "송파",   # 시군구 API 는 6자리만 — 3304 로 부르면 0
     "note": "에이피알(송파구 본사) 화장품(3304) 수출 프록시 — 다른 송파 본사 브랜드도 섞인다. 에이피알 수출 ÷ 이 수출 0.32~0.55 로 흔들려 방향 참고"},
    {"label": "마스크팩 전체(강남)", "hs": ["330790"], "sidoCd": "11", "sgg": "강남",
     "note": "제닉 프록시 — 바이오던스(강남구 본사) 등 강남 발 마스크팩류(330790) 수출. 공장(논산)이 아니라 고객사 본사로 신고된다. "
             "강남구가 전국 시군구 1위(25~26 누적 $304M · 2위 송파 $190M). 타 강남 본사 브랜드도 섞이므로 순수 제닉 몫은 아니다."},
    # 삼립(2026-11-17) — 본사·시화공장이 시흥시다. 미국 코스트코 치즈케이크·보름달이 HS 1905901030(케이크)로 나간다.
    #   시군구 API 는 6자리만 받아 190590(빵·케이크·쌀과자 등 '기타 베이커리') 전체다 — 비스킷류가 섞인다.
    #   2026 1~10월 시흥 190590 $24.3M(전년 +105%) · 같은 기간 미국+캐나다 케이크 증가분($16M)의 대부분이 여기서 나온다.
    {"label": "케이크·빵(시흥)", "hs": ["190590"], "sidoCd": "41", "sgg": "시흥",
     "note": "삼립 시흥(본사·시화공장) · 빵·케이크류(190590) 제조지 기준 = 코스트코 치즈케이크·보름달 수출 프록시. "
             "6자리라 비스킷·쌀과자 등 다른 베이커리도 섞이고 나라 구분이 없다. 삼립 회사 발표 글로벌 매출의 약 절반 크기(나머지는 다른 사업장·운임 포함 판매가)."},
    # ── 2026-12-01 종목별 지역 프록시 확장 (사용자 "종목마다 지역×품목이 안 돼 있는 게 너무 많다") ─────────────
    #   고른 법: Epic(TRASS) 시군구 × HS 6자리 전체를 내려받아 최근 12개월 지역 순위를 보고, 회사 공장·본사가 있는 시군구 중
    #   ① 그 회사가 지역 물량의 대부분일 것 ② DART 분기 매출(ISM 부문)과 같이 움직일 것 — 둘 다 되는 곳만 넣었다.
    #   분기 상관(2025Q1~2026Q3, 원화 환산): 코스맥스 화성 0.83 · 한국콜마 세종 0.88 · KT&G 0.77 · SM 성동 0.82 · YG 마포 0.77 ·
    #   브이티 파주 0.43 · 아모레 오산·LG 청주는 회사 부문이 해외 법인 매출이라 직접 견줄 수 없다(공장 수출 그 자체로 본다).
    #   뺀 것(검산에서 짐): 클리오 성동(성수 인디 브랜드에 묻힘 · 회사 해외 매출은 평평한데 지역은 2배) · 네오팜 대전 유성(회사 몫 1/4 미만) ·
    #   에이블씨엔씨 금천(가산 본사들 · 상관 0.17) · 코스리거 시흥(0.04) · 토니모리 평택(메가코스 + 코스맥스 평택 섞임) ·
    #   동국제약 진천(분기 $0.2M — 센텔리안24 는 진천에서 안 나간다) · 실리콘투(본사 성남·물류 광주 오포 둘 다 회사 매출과 안 맞음) ·
    #   하이브 용산·JYP 강동 음반(상관 0.13·0.25 — 앨범 수출 대부분이 유통사 명의) · CJ 만두(본사 중구·세종·남원 등 흩어짐).
    {"label": "화장품(오산)", "hs": ["330410", "330420", "330430", "330491", "330499"], "sidoCd": "41", "sgg": "오산",
     "note": "아모레퍼시픽 오산(뷰티캠퍼스 공장) 화장품(3304) 수출 — 오산은 아모레 공장 지역. 해외 법인·코스알엑스 몫 일부는 다른 곳(용산 본사 등)으로 나간다."},
    {"label": "화장품(청주)", "hs": ["330410", "330420", "330430", "330491", "330499"], "sidoCd": "43", "sgg": "청주",
     "note": "LG생활건강 청주공장 화장품(3304) 수출 — 3분기마다 튀는 건 중국 11·11 선적. 오송에 에이치피앤씨 등 다른 회사도 조금 섞인다."},
    {"label": "헤어(청주)", "hs": ["330510", "330590"], "sidoCd": "43", "sgg": "청주",
     "note": "LG생활건강 청주공장 샴푸·두발용(330510+330590) 수출 — 25.3분기부터 계단처럼 올랐다(닥터그루트 미국)."},
    {"label": "화장품(화성)", "hs": ["330410", "330420", "330430", "330491", "330499"], "sidoCd": "41", "sgg": "화성",
     "note": "코스맥스 화성(향남) 공장 화장품(3304) 직수출 — 코스맥스 국내 법인 매출과 분기 상관 0.83(25.1~26.3). 고객사 명의 수출은 고객사 본사로 잡혀 여기 없다."},
    {"label": "화장품(세종)", "hs": ["330410", "330420", "330430", "330491", "330499"], "sidoCd": "36", "sgg": "", "name": "세종",
     "note": "한국콜마 세종공장 화장품(3304) 직수출 — 한국콜마 화장품 부문 매출과 분기 상관 0.88(25.1~26.3)."},
    {"label": "마스크팩·화장품(파주)", "hs": ["330790", "330410", "330420", "330430", "330491", "330499"], "sidoCd": "41", "sgg": "파주",
     "note": "브이티(파주 본사) 마스크팩(330790)+화장품(3304) 수출 — 경기 마스크팩 1위 지역. 브이티 해외 매출과 분기 상관 0.43이라 방향 참고(일본 법인 재고 시차)."},
    # 궐련 — 한국발 궐련 수출 = KT&G(대전 대덕 신탄진·경북 영주·광주 북구 공장) + BAT코리아 사천. 공장 셋만 더하면 KT&G 몫(최근 12개월 91%).
    #   광주는 2026-07 광주·전남 통합으로 시도 코드가 바뀌었을 수 있어 옛·새 코드를 같이 부르고 달마다 큰 값을 쓴다(sidoCd 목록).
    #   관세청 시군구 API 는 26.07 부터 광주 북구를 옛 코드(29)로도 전남(46)으로도 안 준다(통합특별시 새 코드 미상 — 2026-12-01 러너 실측: 7~10월 광주 몫 약 $10M/월 빠짐).
    #   그래서 '전국 궐련 − 경남 사천(BAT 코리아)' 으로 잡는다 — 궐련 수출 시군구가 대덕·영주·광주·사천 넷뿐이라 같은 값이고 시군구 이름이 바뀌어도 안 깨진다.
    {"label": "궐련(대전 대덕·영주·광주 북구)", "hs": ["240220"], "natl_minus": "궐련",
     "areas": [{"sidoCd": "48", "sgg": "사천"}], "name": "전국−사천",
     "note": "KT&G 공장(대전 신탄진·영주·광주) 궐련(240220) 수출 — 전국 궐련에서 BAT 사천을 뺀 KT&G 몫. KT&G 해외 매출과 분기 상관 0.77(24.1~26.3)."},
    # 코스리거글로벌(2026-12-24) — 비플레인 녹두폼 제조사가 한국콜마(세종). 세종→중국 세안제가 2022 $0.2M → 2025 $11.9M 로 생겨났고
    #   2025-05 전년 2.7배(회사 발표 "중국·베트남 3배 가까이")와 맞는다. 모먼츠 본사(성동) 330499 는 안 맞는다(아시아행이 그대로) — 넣지 말 것.
    {"label": "세안제(세종)", "hs": ["340130"], "sidoCd": "36", "sgg": "", "name": "세종",
     "note": "비플레인 녹두폼 물량 후보 — 제조사 한국콜마 세종공장. 2023~25년 중국행이 비플레인 해외 매출의 37~56%였다. 다른 브랜드 물량도 섞여 회사 몫으로 확정된 값은 아니다."},
    # 음반 — 레이블 본사 명의로 나가는 실물 음반(852349). 유통사 명의 물량은 안 잡혀 회사 음반 매출의 일부다.
    {"label": "음반(성동)", "hs": ["852349"], "sidoCd": "11", "sgg": "성동",
     "note": "에스엠(성수 본사) 실물 음반(852349) 수출 — 성동구 다른 회사도 섞인다. 에스엠 음반 매출과 분기 상관 0.82(25.1~26.3), 크기는 음반 매출의 1/10 안팎."},
    {"label": "음반(마포)", "hs": ["852349"], "sidoCd": "11", "sgg": "마포",
     "note": "와이지엔터(합정 본사·YG PLUS) 실물 음반(852349) 수출 — 마포 다른 레이블도 섞인다. YG 상제품 매출과 분기 상관 0.77(24.1~26.3)."},
    # ── 2026-12-17 수입 프록시 — 대원미디어 (사용자 "이거 기반으로 대시보드 대원미디어에 붙여줘야") ────────────────
    #   수입의 지역은 「납세의무자 주소지」다(수출은 제조장소) — 수입한 회사 본사 시군구로 잡힌다.
    #   용산 = 대원미디어 본사(한강대로23길) · 중구 = 한국닌텐도(통일로 AIA타워 · 대원이 총판으로 받는 물량) · 반다이남코코리아(서소문로).
    #   검산(분기 · 2023Q1~2026Q3): 용산 950300 ↔ 대원 IR Shop+카드 상관 0.93 · 10단위 9503.00-2130(사람형 피규어 · K-stat) ↔ Shop 0.97 ·
    #   중구 950450+950490 ↔ IR 닌텐도 0.73(YoY 는 1분기 선행 0.89). 용산엔 하이브(한강대로 42)도 있어 아티스트 인형이 조금 섞일 수 있다.
    #   Shop 매출 추정은 지금 수입 모델(일본 완구 선행 + 중국 피규어)이 실전 검정에서 더 낫다(평균 오차 2.95 vs 용산 단독 3.11 십억) — 용산은 확인 지표로 둔다.
    {"label": "캐릭터 완구 수입(용산)", "hs": ["950300"], "sidoCd": "11", "sgg": "용산", "flow": "imp",
     "note": "대원미디어(용산 본사) 완구(9503) 수입 — 이치방쿠지 경품·피규어·봉제·캡슐토이 등 Shop~유통 상품. 수입은 납세의무자 주소지 기준이라 본사 구로 잡힌다. "
             "IR Shop+카드 매출과 분기 상관 0.93(23.1~26.3). 같은 구의 하이브 등 다른 회사 물량이 조금 섞인다."},
    {"label": "게임기·게임카드 수입(중구)", "hs": ["950450", "950490"], "sidoCd": "11", "sgg": "중구", "flow": "imp",
     "note": "한국닌텐도(중구 본사) 게임기(9504.50 · 스위치 본체)+기타 게임용구·부속(9504.90 · 게임카드 추정) 수입 — 대원이 총판으로 받는 닌텐도 물량의 앞단. "
             "중구가 전국 게임기 수입의 약 70%. IR 닌텐도 매출과 분기 상관 0.73 · 전년비는 한 분기 선행 0.89."},
    {"label": "완구 수입(중구 · 반다이)", "hs": ["950300"], "sidoCd": "11", "sgg": "중구", "flow": "imp",
     "note": "반다이남코코리아(중구 서소문로) 완구(9503) 수입 — 캡슐토이·건프라·다마고치. 대원 하비 유통의 경쟁이자 국내 하비 시장 온도계(2026 1~11월 +58%)."},
    # ── 2026-12-17 종목 전수 딥다이브 2차 (사용자 "다른 종목들도 BM 파악해서 사업부 쪼개고 지역별 수출입 빠꼼하게") ──────────
    #   tradedata.go.kr 지역별 수출입(시군구 × HS)을 2023-01~2026-11 월별로 받아 ISM 부문(DART)과 분기 상관을 봤다.
    #   붙인 것: 에이피알 디바이스(송파) · 펌텍코리아(부평 용기) · 한국콜마 패키징 = 연우(인천 서구→서해구 용기) · KT&G 인삼 = 정관장(부여).
    #   뺀 것(이번에 새로 짐): 달바 마포 3304(마포는 2023 에도 분기 $1억 — 애경 등 다른 본사 물량 · 상관 0.59) ·
    #   엔에프씨 인천 연수(송도 3304 는 2025 에 줄었는데 회사 완제품은 늘었다) · SAMG 강남 9503 수입(강남 완구 수입사 다수 · 전년비 상관 −0.61) ·
    #   삼양 소스 원주 2103(분기 $5~10M · 수출 매출과 0.35) · 아모레 HB 오산 3305(분기 $1M 미만) · 그래피 금천 3907(금천 $3.2억 — 회사 연 $1천만) ·
    #   하이브 MD(용산 9505 수입 분기 $1~3M) · 하이브 용산 음반(23~26 길게 다시 봐도 수준 0.09 · 전년비만 0.78) · 서부T&D 식기(코렐 수입사 소재지 미상 · 강남 7013.49 와 안 맞음) ·
    #   KT&G 궐련형 스틱(대덕 240411 연 $1천만 · 영등포 $1.1억은 한국필립모리스 · 사천은 BAT) · 코스알엑스·마녀공장(본사 강남 — 강남 3304 에 묻힘).
    {"label": "뷰티디바이스 수출(송파)", "hs": ["854370", "850980"], "sidoCd": "11", "sgg": "송파",
     "note": "에이피알(송파 본사) 뷰티디바이스 수출 — 기타 전기기기(854370 · 부스터프로 등 에이지알)+전동 클렌저(850980 · 25.4분기~). "
             "송파 854370 은 24.2분기에 계단처럼 뛰었다(미국 아마존 진출 · 2023 연 $22M → 2024 $123M). 송파의 854370 수출 신고(2026 1~11월 2,189건)는 에이피알 본사 물량으로 본다 — 같은 구의 다른 전자기기 수출사는 확인 못 했다. "
             "해외 법인으로 보내는 재고 선적이라 연결 디바이스 매출(국내 포함)과 같은 분기 상관은 약하다(0.18 · 25.1~26.3) — 출하·재고 신호로 본다. "
             "26.10~11 두 달 $61.6M = 4Q25 석 달($33.3M)의 1.85배."},
    {"label": "화장품 용기(인천 부평)", "hs": ["392330", "392350", "392310", "392390"], "sidoCd": "28", "sgg": "부평",
     "note": "펌텍코리아(부평 청천동 본사·공장) 화장품 용기 수출 — 플라스틱 병·에어리스(392330)+마개·캡(392350)+케이스(392310)+기타(392390). "
             "같은 구의 비닐 포대(392321)는 다른 회사라 뺐다. 펌텍 연결 매출과 분기 상관 0.87(23.1~26.3) · 크기는 매출의 11~16%. "
             "펌프(8424)는 부평 물량이 들쭉날쭉해(분기 $0~7.6M) 안 넣었다."},
    # 연우(한국콜마 자회사 · 가좌동)는 2026-07 인천 서구가 서해구·검단구로 갈라지며 서해구가 됐다. 두 이름을 더하면 이어진다(같은 달에 둘 다 나오지 않는다).
    #   관세청 시군구 API 가 새 구 이름을 주는지는 러너 첫 회차로 확인할 것 — 26.07~ 이 비면 '24개월 전부 없음' 경고 대신 그 달만 빈다.
    {"label": "화장품 용기(인천 서구·서해구)", "hs": ["392330", "392350", "392310", "392390"],
     "areas": [{"sidoCd": "28", "sgg": "서구"}, {"sidoCd": "28", "sgg": "서해구"}], "name": "인천 서구·서해구",
     "note": "한국콜마 패키징 = 연우(인천 서구 가좌동 → 2026-07 서해구) 화장품 용기 수출 — 병·에어리스(392330)+캡(392350)+케이스(392310)+기타(392390). "
             "한국콜마 패키징 부문 매출과 분기 상관 0.74(25.1~26.3) · 크기는 부문 매출의 26~34%. 펌프(8424)는 같이 보면 상관이 0.41로 떨어져 뺐다. 검단구로 떨어져 나간 몫은 분기 $0.3M 수준."},
    {"label": "정관장 수출(부여)", "hs": ["121120", "220299", "210690", "130219"], "sidoCd": "44", "sgg": "부여",
     "note": "KT&G 인삼 부문 = KGC인삼공사 고려인삼창(부여) 수출 — 홍삼·인삼 뿌리(121120)+음료(220299)+홍삼정 등 조제식품(210690)+인삼 추출물(130219). "
             "부여의 12류·13류·21류·22류 수출은 거의 다 이 네 부호다. 인삼 부문 매출의 5~9%(대부분 국내)라 부문 전체와 수준 상관은 없고(−0.14) 전년비만 0.59(24.1~26.3). "
             "해외 인삼 온도계 — 2023 연 $102M → 2025 $62M(−36%) → 2026 1~11월 $43M(−23%)."},
    # ── 2026-12-24 겔마스크 카드(#cosPatch '판매와 수출을 나란히')용 — REGION_META 에 안 넣는다(종목 트렌드·레터 표에 안 뜨게 · 화면은 js/patchgel.js CPX 가 이름으로 찾는다)
    {"label": "마스크팩 전체(송파)", "hs": ["330790"], "sidoCd": "11", "sgg": "송파",
     "note": "메디큐브(에이피알 송파 본사) 마스크팩류(330790) 수출 — 적신 패드 등 마스크팩 아닌 3307.90 이 섞인다. 코스맥스비티아이 하이드로겔 매출과 분기 상관 0.98(25.1~26.3 · 7분기뿐)."},
    {"label": "마스크팩 전체(오산)", "hs": ["330790"], "sidoCd": "41", "sgg": "오산",
     "note": "이미인·엔코스 오산 공장의 마스크팩류(330790) 직수출 — 둘을 못 가르고 천 시트마스크도 섞인다."},
    {"label": "마스크팩 전체(시흥)", "hs": ["330790"], "sidoCd": "41", "sgg": "시흥",
     "note": "진코스텍 시흥 공장의 마스크팩류(330790) 직수출 — 하이드로겔패치 생산량과 분기 상관 0.88 · 전년비끼리 0.81(24.1~26.3)."},
    {"label": "마스크팩 전체(해운대)", "hs": ["330790"], "sidoCd": "26", "sgg": "해운대",
     "note": "2025-12 부터 갑자기 생긴 마스크팩류(330790) 수출(중국·미국행) — 어느 회사인지 못 찾았다."},
    {"label": "기타화장품(논산)", "hs": ["330499"], "sidoCd": "44", "sgg": "논산",
     "note": "제닉 논산 공장의 기타화장품(330499) 직수출 — 겔 팩은 3304.99 로도 신고된다. 바이오던스 몫은 강남으로 잡혀 여기 없다."},
]
# 지역 프록시 → 종목 · 같은 HS 의 전국 계열(비중 계산용). 화면(트렌드 탭)이 이걸로 종목에 붙인다.
#   여기 한 곳에만 둔다 — 화면에 사전을 또 두면 갈라진다.
REGION_META = {
    "리쥬란(강릉 기타화장품)": {"stock": "파마리서치", "natl": None},
    "창상피복재(안성)":         {"stock": "티앤엘",     "natl": "창상피복재"},
    "삼양 라면(원주·밀양·익산)": {"stock": "삼양식품", "natl": "라면"},
    "농심 라면(부산 사상·구미·안양)": {"stock": "농심", "natl": "라면"},
    "화장품(송파)":              {"stock": "에이피알", "natl": "화장품 전체"},
    "빙과(남양주)":             {"stock": "빙그레",     "natl": "빙과"},
    "바나나맛우유(남양주)":      {"stock": "빙그레",     "natl": "가공유"},
    "마스크팩 전체(강남)":       {"stock": "제닉",       "natl": "마스크팩 전체"},
    "케이크·빵(시흥)":          {"stock": "삼립",       "natl": "케이크"},
    "화장품(오산)":             {"stock": "아모레퍼시픽", "natl": "화장품 전체"},
    "화장품(청주)":             {"stock": "LG생활건강", "natl": "화장품 전체"},
    "헤어(청주)":               {"stock": "LG생활건강", "natl": "헤어 총계"},
    "화장품(화성)":             {"stock": "코스맥스",   "natl": "화장품 전체"},
    "화장품(세종)":             {"stock": "한국콜마",   "natl": "화장품 전체"},
    "세안제(세종)":             {"stock": "코스리거글로벌", "natl": "세안제"},
    "마스크팩·화장품(파주)":     {"stock": "브이티",     "natl": "마스크팩 전체"},
    "궐련(대전 대덕·영주·광주 북구)": {"stock": "KT&G", "natl": "궐련"},
    "음반(성동)":               {"stock": "에스엠",     "natl": "음반"},
    "음반(마포)":               {"stock": "와이지엔터", "natl": "음반"},
    "캐릭터 완구 수입(용산)":    {"stock": "대원미디어", "natl": None},
    "게임기·게임카드 수입(중구)": {"stock": "대원미디어", "natl": None},
    "완구 수입(중구 · 반다이)":  {"stock": "대원미디어", "natl": None},
    "뷰티디바이스 수출(송파)":   {"stock": "에이피알",   "natl": "홈뷰티 기기"},
    "화장품 용기(인천 부평)":    {"stock": "펌텍코리아", "natl": None},
    "화장품 용기(인천 서구·서해구)": {"stock": "한국콜마", "natl": None},
    "정관장 수출(부여)":         {"stock": "KT&G",       "natl": None},
    "마스크팩 전체(시흥)":       {"stock": "진코스텍",   "natl": "마스크팩 전체"},   # 2026-12-24 편입
}

try:
    from secrets_local import DATA_GO_KR_KEY
except ImportError:
    DATA_GO_KR_KEY = ""
DATA_GO_KR_KEY = os.environ.get("DATA_GO_KR_KEY", DATA_GO_KR_KEY)

# ══════════════════════════════════════════════════════════════════
# HS 부호 지도 (2026-08-01 관세청 statKor 로 실측 · 26.06 수출 백만달러)
#
# ⚠️ 부호는 반드시 '품목명(statKor)'으로 고를 것. 금액이 맞는지로 고르면 틀린다.
#    실제로 세 번 틀렸다 — 증권사 표와 숫자가 맞아떨어져서 맞다고 믿었는데,
#    그건 그쪽이 상위 부호를 그 이름으로 부르고 있었을 뿐이었다.
#      기초    330499(1,009) 로 잡음 → 실제 3304991000(555)
#      마스크팩 330790(117) 로 잡음 → 실제 3307904000(67)
#      라면    190230(175) 로 잡음  → 실제 1902301010(165)
#    확인법: nitemtrade 를 hsSgn=<6자리> 로 부르면 10자리와 statKor 가 같이 온다.
#
# 3303  향수·화장수 ....................... 9.5
#   330300  향수와 화장수
# 3304  화장품 ......................... 1,088.5
#   330499  기타 ........................ 1,009.4
#     3304991000  기초화장용 제품류 ......... 554.7   ← '기초'
#     3304999000  기타 ................... 376.7
#     3304992000  메이크업용 제품류 .......... 75.7   ← '색조'에 포함
#     3304993000  어린이용 제품류 ............. 2.3
#   330410  입술화장용 (립스틱 3304101000) .. 50.5   ← '색조'
#   330420  눈화장용 (아이섀도 3304201000) .. 20.4   ← '색조'
#   330491  가루 ......................... 5.6   ← '색조'
#   330430  매니큐어·페디큐어 ............... 2.7
# 3305  두발용 .......................... 51.6
#   330590  기타 ........................ 34.0
#     3305909000 기타 29.2 · 3305901000 헤어린스 3.4 · 3305902000 헤어크림 1.4
#   330510  샴푸 ........................ 16.9
#   330520 퍼머넌트 0.5 · 330530 헤어래커 0.1
# 3307  조제향료·화장품류(따로 분류 안 된 것) . 120.7
#   330790  기타 ....................... 117.1
#     3307904000  마스크 팩 .............. 67.0   ← '마스크팩'
#     3307909000  기타 ................... 49.7
#     3307903000 콘택트렌즈액 0.4 · 3307901000 제모제 0.0
#   330749 방향제 2.1 · 330720 탈취제 1.1 · 330730 목욕용 0.4 · 330710 면도용 0.0
# 1902  파스타 ......................... 188.4
#   190230  그 밖의 파스타 .............. 174.9
#     1902301010  라면 .................. 165.2   ← '라면'
#     1902301090 기타 6.3 · 1902309000 기타 3.4
#   190220  속을 채운 파스타(만두) ......... 7.6
# 2105  아이스크림·빙과류 ................. 75.2   ← '빙과' (26.1~6 누적)
#   210500  아이스크림과 그 밖의 빙과류 ..... 75.2   6자리 밑에 세분 없음
#     시군구: 경기 남양주 85.9% · 전남 화순 2.8% · 충북 음성 2.3% (빙그레 프록시로 유효)
# 0402  농축·가당 우유·크림
#   040299  기타 ......................... 17.1   ← '가공유' (26.1~6 누적)
#     0402999000  기타 .................. 17.1   ← 바나나맛우유가 여기
#     0402991000  가당연유 ............... 0.005
# 3005  창상피복재 ....................... 17.1
#   300590 기타 10.4 · 300510 접착성 피복재 6.7
# ══════════════════════════════════════════════════════════════════

# 커버리지와 직결되는 품목 (HS코드)
#   3304   화장품 전체
#   330499 기타 = 기초화장품(스킨케어·선크림)  <- K뷰티 수출의 대부분
#   330410 입술화장품 / 330420 눈화장품 / 330491 파우더  = 색조
#   3307   기타 조제향료·화장품 = 마스크팩류
#   3005   창상피복재(드레싱) — 300510 접착성 / 300590 기타
# extra 캐나다(2026-12-24) = 겔마스크 카드의 아마존 8개국 합(js/patchgel.js cpxLab)용 — 받은 응답에서 고르기만 해 요청은 그대로다
ITEMS = [
    # ── 빙그레 (2026-09-08 추가) ─────────────────────────────────
    # 지역 프록시(남양주)는 '얼마나 나가나'만 준다. **어느 나라로 나가나**는 국가별이라야 보인다
    # — 사용자 관심이 미국·기타 지역의 메로나·바나나맛우유라 국가별을 같이 받는다.
    # 210500 은 6자리 밑에 세분이 없다(관세청 statKor: '아이스크림과 그 밖의 빙과류') — 26.1~6 $75.2M.
    {"hs": "210500", "label": "빙과", "note": "아이스크림·빙과류 (210500) — 빙그레(해태 합병)·롯데웰푸드 등 합산"},
    # 가공유는 0402999000('기타') 하나다. 040299 6자리로 부르면 가당연유(0402991000)가 섞이는데
    # 금액이 0.03% 라 실무상 차이는 없지만, 부호는 품목명으로 고른다는 규칙대로 10자리를 쓴다.
    {"hs": "0402999000", "label": "가공유", "note": "기타 가공유류 (0402999000) — 바나나맛우유 등"},
    {"hs": "3304",   "label": "화장품 전체", "extra": [("CA", "캐나다")],  "note": "에이피알·아모레·코스맥스·한국콜마·실리콘투"},
    # 기초는 3304991000 하나다. 예전엔 330499(6자리) 전체를 '기초'라고 불렀는데
    # 그건 기초·메이크업·기타를 다 담은 자루라 실제 기초의 1.8배였다(1,009 vs 555).
    # 증권사 표와 어긋나던 원인이 이것이다.
    {"hs": "3304991000", "label": "기초", "extra": [("CA", "캐나다")], "note": "기초화장용 제품류 (3304991000)"},
    {"hs": "330410", "label": "색조-립",     "note": "입술화장품 (330410)"},
    {"hs": "330420", "label": "색조-아이",   "note": "눈화장품 (330420)"},
    {"hs": "330491", "label": "색조-파우더", "note": "파우더 (330491)"},
    # 색조 = 메이크업 + 립 + 아이. 메이크업이 3304992000 이라 10자리를 써야 한다.
    # 파우더(330491)도 색조라 같이 넣는다. 이 조합이 증권사 표의 '색조'와 +0.8% 로 맞는다
    # (립+아이+파우더만 더하면 76 으로 절반밖에 안 됐다 — 메이크업이 빠져서였다).
    {"hs": ("330410", "330420", "330491", "3304992000"), "label": "색조 합계", "extra": [("CA", "캐나다")],
     "note": "메이크업+립+아이+파우더 (증권사 '색조'와 같은 기준)"},
    # 기타 화장품류 — 표에서 기초·색조 다음으로 큰 덩어리. 마스크팩이 이 안에 들어 있다
    # (총계에 마스크팩을 따로 더하면 넘친다).
    {"hs": ("3304999000", "3304993000", "3307"), "label": "기타 화장품류",
     "note": "기타 화장품 + 마스크팩류 (증권사 '기타 화장품류'와 같은 기준)"},
    # 마스크팩은 3307904000 하나다(관세청 품목명 그대로 '마스크 팩').
    # 26.06 구성: 3307904000 마스크팩 67.0 · 3307909000 기타 49.7
    #             3307903000 콘택트렌즈액 0.4 · 3307901000 제모제 0.0
    # 증권사 표의 '마스크팩' 117 은 330790 전체(마스크팩+기타)를 그렇게 부른 것이라
    # 숫자가 맞는다고 따라가면 안 된다. 3307 전체(120.7)는 더 넓어 방향제·데오도란트까지 든다.
    # 마스크팩은 셋으로 나눠 담는다. Epic·증권사가 '마스크팩'이라 부르는 건 330790 전체이고,
    # 관세청이 '마스크 팩'이라 이름 붙인 건 3307904000 하나다. 둘 다 필요하다 —
    # 잠정치(2주 빠름)는 330790 기준으로만 오고, 순수 마스크팩은 3307904000 로만 보인다.
    # 330790 안에서 마스크팩 비중이 52~77% 로 흔들려 서로 대체할 수 없다.
    {"hs": "330790", "label": "마스크팩 전체", "extra": [("CA", "캐나다")], "note": "Epic·증권사 기준 (330790) · 잠정치가 이 기준으로 온다"},
    {"hs": "3307904000", "label": "마스크팩", "extra": [("CA", "캐나다")],  "note": "관세청 품목명 '마스크 팩' (3307904000)"},
    {"hs": "3307909000", "label": "기타 조제화장품", "extra": [("CA", "캐나다")], "note": "330790 중 기타 (3307909000)"},
    # 아래 셋은 증권사 표에 있는데 우리가 안 받고 있던 것들. 화장품 대분류를 채운다.
    {"hs": "3303",   "label": "향수·화장수", "note": "향수·화장수 (3303)"},
    {"hs": "330430", "label": "매니큐어류", "extra": [("CA", "캐나다")],  "note": "매니큐어·페디큐어 (330430)"},
    {"hs": "3305",   "label": "헤어 총계",   "note": "두발용 제품 (3305) — 샴푸·린스 포함"},
    {"hs": "330510", "label": "샴푸",        "note": "샴푸 (330510)"},
    {"hs": "3305901000", "label": "린스",    "note": "헤어린스 (3305901000)"},
    # 세안제(2026-12-24 · 코스리거글로벌) — 관세청 3401300000(피부 세척용 유기계면활성제품 · 클렌징폼 등). 클렌징오일·밤은 330499 로도 나간다.
    {"hs": "3401300000", "label": "세안제", "extra": [("CA", "캐나다"), ("VN", "베트남"), ("HK", "홍콩"), ("TW", "대만"), ("ID", "인도네시아"), ("RU", "러시아")],
     "note": "클렌징폼 등 피부 세척용 제품 (3401300000) — 비플레인(코스리거글로벌) 주력 품목 · 업계 합계"},
    # 라면은 1902301010 이다(관세청 품목명 그대로 '라면').
    # 190230 은 '그 밖의 파스타' 라 라면 165.2 + 기타 6.3 + 3.4 가 섞여 174.9 가 된다.
    # 증권사 표의 라면 165 와 1902301010 이 정확히 일치한다.
    {"hs": "1902301010", "label": "라면",    "note": "라면 (1902301010) · 삼양식품·농심"},
    {"hs": "190220", "label": "만두",        "note": "CJ제일제당 비비고 (190220 속을 채운 파스타)"},
    # KT&G 손익 모델(2026-10-25) — 한국발 궐련 수출 전체. KT&G(중동 알로코자이·몽골 등) + BAT코리아 사천(일본·대만) 이 섞인다.
    {"hs": "240220", "label": "궐련",        "note": "궐련 (240220) · KT&G·BAT코리아 사천 — KT&G 담배 부문의 수출 몫 지표"},
    # 삼립(2026-11-17) — 관세청 품목명 '페이스트리와 케이크'(1905901030). 미국 코스트코 소프트 치즈케이크(25.09~)·
    #   미니 보름달(26.05~)이 여기로 나간다. 190590 안에서 이 코드만 계단처럼 올랐다(빵 1010·기타 1090 은 그대로).
    #   캐나다 코스트코(26.05 공급계약)가 따로 보여야 해서 이 품목만 캐나다를 더 받는다(extra).
    {"hs": "1905901030", "label": "케이크", "extra": [("CA", "캐나다")],
     "note": "페이스트리와 케이크 (1905901030) · 삼립 치즈케이크·보름달(미국·캐나다 코스트코) — 다른 한국 업체 물량도 섞인 업계 합계"},
    # 2026-12-24 (사용자 "모든 잠정치 데이터들 다 넣어줘 · 대시보드 샅샅이") — 지역 프록시만 있고 전국 품목이 없던 종목들.
    #   지역은 월말치만 잠정이 나오지만 전국은 10·20일 누계가 나온다 → 정의를 에픽에 이미 있는 그룹(1360·1877·1776·5822·5291)과 똑같이 잡았다.
    {"hs": "8523491040", "label": "음반", "note": "음반 CD (8523491040) — 엔터 4사 합산 업계 합계"},
    {"hs": "8543702020", "label": "홈뷰티 기기", "note": "가정용 미용기기 (8543702020) — 에이피알 메디큐브 기기 등 업계 합계"},
    {"hs": "3005904000", "label": "창상피복재", "note": "창상피복재 (3005904000) — 티앤엘 여드름패치 등 업계 합계 · 안성 지역 품목(300510+300590)보다 정의가 좁다"},
    {"hs": ("9018908110", "9018908190", "9018908900", "9018909000"), "label": "미용 의료기기",
     "note": "레이저·RF·HIFU 등 (9018908110+9018908190+9018908900+9018909000) — 미용이 아닌 의료기기도 섞인 업계 합계"},
    {"hs": "2103", "label": "소스", "note": "소스류 (2103) — 불닭소스·고추장·간장 등 업계 합계"},
]

# 유럽 주요 K-뷰티 수출국 9개국 (필요시 자유롭게 교체)
EUROPE = [
    ("GB", "영국"), ("FR", "프랑스"), ("DE", "독일"), ("NL", "네덜란드"),
    ("PL", "폴란드"), ("IT", "이탈리아"), ("ES", "스페인"),
    ("SE", "스웨덴"), ("BE", "벨기에"),
]

COUNTRIES = ([{"cd": "", "name": "전체"},
              {"cd": "US", "name": "미국"},
              {"cd": "JP", "name": "일본"},
              {"cd": "CN", "name": "중국"}]
             + [{"cd": c, "name": n, "eu": True} for c, n in EUROPE])


def yymm_range(n):
    today = datetime.date.today().replace(day=1)
    out = []
    for i in range(n, 0, -1):
        y, m = today.year, today.month - i
        while m <= 0:
            m += 12; y -= 1
        out.append(f"{y}{m:02d}")
    return out


def call_bulk(hs_prefix, start, end):
    """국가/세부HS 미지정으로 한 번에 받아온다 (국가 x 세부HS x 월 전체)"""
    p = {"serviceKey": DATA_GO_KR_KEY, "strtYymm": start, "endYymm": end, "hsSgn": hs_prefix}
    url = API + "?" + urllib.parse.urlencode(p, safe="")
    for k in range(3):         # SSL 핸드셰이크 끊김 재시도(시군구와 같은 이유)
        try:
            raw = urllib.request.urlopen(
                urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()
            break
        except Exception:
            if k == 2: raise
            time.sleep(3 * (k + 1))
    root = ET.fromstring(raw)
    msg = root.findtext(".//resultMsg") or ""
    if msg and "정상" not in msg:
        raise RuntimeError(msg[:70])
    out = []
    for it in root.iter("item"):
        g = lambda t: (it.findtext(t) or "").strip()
        ym, hs, cd = g("year"), g("hsCd"), g("statCd")
        if not re.fullmatch(r"\d{4}\.\d{2}", ym):   # '총계' 행 제외
            continue
        if not hs.isdigit() or not re.fullmatch(r"[A-Z]{2}", cd):
            continue
        # 금액만 쓰다가 중량도 같이 받는다 — 금액÷중량 = 수출단가(ASP).
        # 화장품은 물량보다 단가가 마진을 좌우해서, 금액이 빠질 때
        # '물량만 준 건지 단가까지 무너진 건지' 를 이걸로 가른다.
        try:
            exp = float(g("expDlr").replace(",", ""))
        except ValueError:
            continue
        try:
            wgt = float(g("expWgt").replace(",", ""))
        except ValueError:
            wgt = 0.0
        out.append((ym.replace(".", ""), hs, cd, exp, wgt))
    return out


def windows(months):
    """API가 1년 이내만 허용 -> 12개월씩 쪼갠다"""
    return [months[i:i + 12] for i in range(0, len(months), 12)]


FAILED = set()          # 끝내 못 받은 조각 — 'n:접두어' / 's:HS:시도'. 그 조각을 쓰는 품목은 지난 값을 그대로 둔다
_SGG = {}               # (HS, 시도, 해) -> [(월, 시군구 이름, HS, 수출 달러, 수입 달러)]
_SGG_FAIL = set()       # 이번 실행에서 못 받은 (HS, 시도, 해) — 동시 받기가 끝난 뒤 하나씩 다시 받는다


def _sgg_rows(key):
    hs, sido, y = key
    p = {"serviceKey": DATA_GO_KR_KEY, "strtYymm": f"{y}01", "endYymm": f"{y}12",
         "hsSgn": hs, "sidoCd": sido, "numOfRows": "2000"}
    url = SIGUNGU_API + "?" + urllib.parse.urlencode(p, safe="")
    err = None
    for k in range(3):     # SSL 핸드셰이크가 가끔 끊긴다 — 한 번 실패로 그 해 전체가 빠지면(26.12 시흥 2026 통째로 0) 화면이 급락처럼 보인다
        try:
            raw = urllib.request.urlopen(
                urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=25).read()
            root = ET.fromstring(raw)
            break
        except Exception as e:
            err = e; time.sleep(3 * (k + 1))
    else:
        print(f"  시군구 시도 {sido} HS {hs} {y} 실패(3회): {str(err)[:50]}")
        FAILED.add(f"s:{hs}:{sido}")
        _SGG_FAIL.add(key)
        return []
    _SGG_FAIL.discard(key)
    rows = []
    for it in root.iter("item"):
        g = lambda t: (it.findtext(t) or "").strip()
        ym = g("priodTitle").replace(".", "")          # 2024.05 -> 202405
        if re.fullmatch(r"\d{6}", ym):
            try:
                ex = float(g("expUsdAmt").replace(",", "")) * 1000            # 천달러->달러
            except ValueError:
                continue
            try:                                                            # 수입(과세가격 미화 · 납세의무자 주소지 기준) — 2026-12-17 대원미디어 용산·중구
                im = float((g("impUsdAmt") or g("impDlr")).replace(",", "")) * 1000
            except ValueError:
                im = None
            rows.append((ym, g("sggNm"), g("hsSgn"), ex, im))
    return rows


def prefetch_sigungu(months):
    """지역 품목이 쓰는 (HS, 시도, 해)를 겹치지 않게 모아 4개씩 동시에 받는다.
       2026-12-01 지역을 9개 늘린 뒤 품목마다 따로 부르느라 6분을 넘겼고, 워크플로 시간 제한에 잘려 12/11~12/16 엿새 동안
       11월 확정치가 안 들어왔다 — 경기(41)·화장품 다섯 코드는 다섯 품목이 똑같이 다시 부르고 있었다."""
    keys = set()
    for ri in REGION_ITEMS:
        for a in ri.get("areas") or [{"sidoCd": ri["sidoCd"]}]:
            for sd in (a["sidoCd"] if isinstance(a["sidoCd"], (list, tuple)) else [a["sidoCd"]]):
                for hs in ri["hs"]:
                    keys |= {(hs, sd, y) for y in {m[:4] for m in months}}
    t0 = time.time()
    with ThreadPoolExecutor(4) as ex:
        for k, rows in zip(sorted(keys), ex.map(_sgg_rows, sorted(keys))):
            _SGG[k] = rows
    print(f"  시군구 {len(keys)}건 {time.time() - t0:.0f}초" + (f" · 실패 {len(_SGG_FAIL)}" if _SGG_FAIL else ""), flush=True)
    # 동시에 4개씩 부르면 API 가 연결을 끊는 일이 잦다(12/17 153건 중 12건 'Remote end closed connection').
    # 끝난 뒤 못 받은 것만 하나씩, 간격을 두고 다시 받는다 — 그래도 못 받은 (HS, 시도)만 '지난 값 유지'로 남긴다.
    if _SGG_FAIL:
        n0, t1 = len(_SGG_FAIL), time.time()
        time.sleep(5)
        for k in sorted(_SGG_FAIL):
            _SGG[k] = _sgg_rows(k)
            time.sleep(1.5)
        still = {f"s:{h}:{sd}" for h, sd, _ in _SGG_FAIL}
        for f in [f for f in FAILED if f.startswith("s:") and f not in still]:
            FAILED.discard(f)
        print(f"  시군구 다시 받기 {n0}건 {time.time() - t1:.0f}초 → 남은 실패 {len(_SGG_FAIL)}", flush=True)


def fetch_sigungu_series(hs_list, sido_cd, sgg, months, flow="exp"):
    """시군구 월별 수출액(달러) 시계열을 months 축에 맞춰 반환. 시군구 API는 6자리 HS·월별(priodTitle) 응답.
       hs_list 의 여러 세부코드를 합산한다.
       sido_cd 가 목록이면(행정구역 개편으로 코드가 바뀐 곳) 코드마다 불러 달마다 큰 값을 쓴다 —
       옛·새 코드가 같은 달을 같이 주면 같은 값이라 겹쳐 더하지 않는다. sgg="" 는 그 시도 전체(세종)."""
    if isinstance(sido_cd, (list, tuple)):
        parts = [fetch_sigungu_series(hs_list, c, sgg, months, flow) for c in sido_cd]
        return [None if all(p[i] is None for p in parts) else max(p[i] or 0 for p in parts)
                for i in range(len(months))]
    ym2v = {}
    for y in sorted({m[:4] for m in months}):          # 연 경계 누락 방지 — 연도별 조회
        for hs in hs_list:
            key = (hs, sido_cd, y)
            if key not in _SGG:
                _SGG[key] = _sgg_rows(key)
            for ym, nm, h, ve, vi in _SGG[key]:
                v = vi if flow == "imp" else ve
                if v is None:
                    continue
                if sgg in nm and h.startswith(hs):
                    ym2v[ym] = ym2v.get(ym, 0.0) + v
    return [round(ym2v[m], 1) if m in ym2v else None for m in months]


def _area_gaps(label, areas, parts, months, last_i, failed):
    """한 곳만 최근에 끊긴 것을 찾는다 — 시군구 이름이 바뀌었거나(2026-07 인천 서구 → 서해구·검단구)
       관세청 API 가 새 행정구역을 안 주는 경우(2026-07 광주·전남 통합 뒤 광주 북구가 통째로 빠졌는데 아무도 몰랐다).
       합계는 다른 곳 값이 있어 '전부 없음'에 안 걸리고 조용히 줄어든다. 그래서 곳마다 본다(2026-12-17)."""
    if last_i is None:
        return []
    firsts = [next((i for i, v in enumerate(p) if v is not None), None) for p in parts]
    out = []
    for a, p in zip(areas, parts):
        if failed(a):
            continue                                    # 이번에 못 받은 조각 — 끊긴 게 아니다
        idx = [i for i, v in enumerate(p) if v is not None]
        if len(idx) < 6 or last_i - idx[-1] < 2:
            continue
        if len(idx) < 0.8 * (idx[-1] - idx[0] + 1):
            continue                                    # 원래 띄엄띄엄 나오던 곳
        if any(f is not None and idx[-1] < f <= idx[-1] + 2 for f in firsts):
            continue                                    # 바로 다음 달부터 이어받은 이름이 있다(서구 → 서해구)
        m = months[idx[-1]]
        out.append(f"{label} · '{a.get('sgg') or a['sidoCd']}' {m[:4]}.{m[4:]} 뒤로 값 없음")
    return out


def write_block(out, why=""):
    """index.html 의 TRADE 블록을 바꾼다. 값(월·품목)이 그대로면 asOf 만 바뀌므로 파일을 안 건드린다 —
       매일 돌려도 새 월이 뜨거나 기존 월이 현행화될 때만 커밋/배포된다."""
    html = open(HTML_PATH, encoding="utf-8").read()
    m = re.search(r"const TRADE = (\{.*?\});", html, re.S)
    try:
        old = json.loads(m.group(1)) if m else None
    except json.JSONDecodeError:
        old = None
    if old and {k: v for k, v in old.items() if k != "asOf"} == {k: v for k, v in out.items() if k != "asOf"}:
        newest = max((mm for it in out["items"] for c in it.get("byCountry", [])
                      for mm, v in zip(out["months"], c.get("exp") or []) if v is not None), default="?")
        print(f"[SKIP] 수출 변동 없음(최신월 {newest}) — index.html 그대로 둠{why}"); return False
    block = "const TRADE = " + json.dumps(out, ensure_ascii=False) + ";"
    html = re.sub(r"const TRADE = \{.*?\};", lambda _: block, html, count=1, flags=re.S)   # 대체 문자열의 \ 를 풀지 않게 함수로
    open(HTML_PATH, "w", encoding="utf-8").write(html)
    print(f"\n[OK] 수출 데이터 반영 - {len(out['items'])}개 품목 x "
          f"{len(out['items'][0]['byCountry'])}개 국가{why}")
    return True


def main():
    inj = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--inject=")), None)
    if inj:                                   # 커밋 잡 — 수집 잡이 받은 결과를 원격 최신 index.html 에 끼운다(네트워크 없음)
        if not os.path.exists(inj):
            print(f"{inj} 없음 — 수집 잡이 결과를 못 냈다(사유는 health.json '수출입')"); return
        write_block(json.load(open(inj, encoding="utf-8")), " · 수집 잡 결과"); return
    out_path = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--out=")), None)
    if not DATA_GO_KR_KEY:
        print("DATA_GO_KR_KEY 가 없습니다."); sys.exit(1)

    # 직전 TRADE(변동 비교용) — 매일 돌려도 새 월/현행화가 없으면 파일을 안 건드리게.
    html0 = open(HTML_PATH, encoding="utf-8").read()
    old_trade = None
    _m = re.search(r"const TRADE = (\{.*?\});", html0, re.S)
    if _m:
        try:
            old_trade = json.loads(_m.group(1))
        except json.JSONDecodeError:
            old_trade = None

    months = yymm_range(MONTHS)
    if "--probe" in sys.argv:              # 공표됐나만 본다 — refresh.yml 이 15일 뒤 회차마다 부르고, 나왔으면 trade.yml 을 깨운다
        got = call_bulk("2105", months[-1], months[-1])
        print(f"[수출입] {months[-1]} {'공표됨' if got else '아직 공표 전'}")
        sys.exit(0 if got else 1)
    if "--if-new" in sys.argv:             # 공표됐는지 1요청으로만 본다(손으로 돌릴 때 — 안 나왔으면 아무것도 안 받는다)
        if not call_bulk("2105", months[-1], months[-1]):
            print(f"[수출입] {months[-1]} 아직 공표 전 — 다음 회차로"); return
    # hs 는 문자열 하나 또는 여러 개(합계 품목)다. 아래는 전부 튜플로 다룬다.
    # 예전엔 문자열만 가정해서 i["hs"][:4] 가 튜플에 걸리면 조용히 엉뚱한 값이 됐다.
    hs_of = lambda i: i["hs"] if isinstance(i["hs"], (list, tuple)) else (i["hs"],)

    # 조회 접두어를 몇 자리로 잡느냐가 응답 자릿수를 정한다.
    #   hsSgn=3304   -> 6자리(330410·330499 …)
    #   hsSgn=330499 -> 10자리(3304991000·3304999000 …)
    # 증권사 표의 '기초화장품/기타 화장품류' 구분은 330499 를 10자리로 쪼개야 나온다.
    # 그래서 7자리 이상 품목은 앞 6자리로 조회한다.
    def _pref(h):
        return h[:6] if len(h) > 6 else (h[:4] if len(h) > 4 else h)

    prefixes = sorted({_pref(h) for i in ITEMS for h in hs_of(i)})
    print(f"조회 {months[0]} ~ {months[-1]} · HS {prefixes}")

    # (월, hs, 국가) -> [수출액, 수출중량]
    # 2026-12-17 접두어 × 기간 조각을 4개씩 동시에 — 한 조각이 5만 행이라 API 가 느린 날 하나에 1분씩 걸린다(예전엔 차례로).
    raw = {}
    jobs = [(pref, w) for pref in prefixes for w in windows(months)]

    def _bulk(job):
        pref, w = job
        try:
            return job, call_bulk(pref, w[0], w[-1]), None
        except Exception as e:
            return job, None, e

    t0 = time.time()
    with ThreadPoolExecutor(4) as ex:
        for (pref, w), rows, err in ex.map(_bulk, jobs):
            if err is not None:
                print(f"  HS {pref} {w[0]}~{w[-1]} 실패: {str(err)[:60]}", flush=True)
                FAILED.add("n:" + pref)
                continue
            for ym, hs, cd, exp, wgt in rows:
                cur = raw.get((ym, hs, cd)) or [0.0, 0.0]
                raw[(ym, hs, cd)] = [cur[0] + exp, cur[1] + wgt]
            print(f"  HS {pref} {w[0]}~{w[-1]}: {len(rows):,}건", flush=True)
    print(f"  전국 {len(jobs)}조각 {time.time() - t0:.0f}초", flush=True)

    if not raw:
        print("\n수집 실패. index.html 은 그대로 둡니다."); sys.exit(1)

    eu_codes = [c for c, _ in EUROPE]

    def series(hs_spec, country, what="exp"):
        """what: exp=수출액(달러) · asp=수출단가(달러/kg)
           단가는 월별 합계끼리 나눈다 — 품목·국가를 합칠 때 가중평균이 되도록."""
        out = []
        # 응답에 6자리와 10자리가 섞여 들어온다(조회 접두어에 따라 다름).
        # 접두어만 보고 고르면 330499 가 6자리 행과 10자리 행을 동시에 잡아 두 배가 된다.
        # 그래서 자릿수까지 같이 본다 — 6자리 이하 스펙은 6자리 행만, 7자리 이상은 10자리 행만.
        specs = hs_spec if isinstance(hs_spec, (list, tuple)) else (hs_spec,)
        want = [(s, 10 if len(s) > 6 else 6) for s in specs]

        def _match(hs):
            return any(len(hs) == n and hs.startswith(s) for s, n in want)

        # 응답 전체를 달마다 다시 훑던 것을 한 번만 훑는다(품목 21 × 나라 28 × 24달 × 5만 행 = 2분 넘게 걸렸다 · 2026-12-16)
        acc = {}
        for (ym, hs, cd), v in raw.items():
            if country == "EU9":
                if cd not in eu_codes: continue
            elif country and cd != country: continue
            if not _match(hs): continue
            a = acc.setdefault(ym, [0.0, 0.0]); a[0] += v[0]; a[1] += v[1]
        for m in months:
            hit = m in acc
            tot, wt = acc.get(m, (0.0, 0.0))
            if not hit:
                out.append(None)
            elif what == "asp":
                out.append(round(tot / wt, 2) if wt > 0 else None)
            else:
                out.append(round(tot, 1))
        return out

    out = {"asOf": datetime.datetime.now(
               datetime.timezone(datetime.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M"),
           "months": months, "items": []}

    for item in ITEMS:
        # 합계 품목은 hs 가 여럿이라 표기용으로 이어 붙인다(화면은 label 만 쓴다)
        entry = {"hs": "+".join(hs_of(item)), "label": item["label"],
                 "note": item["note"], "byCountry": []}
        for c in COUNTRIES:
            code = "EU9" if c.get("eu") else c["cd"]
            if c.get("eu"):
                continue                              # 개별 유럽국은 합계로만
            entry["byCountry"].append({"code": c["cd"], "name": c["name"],
                                       "exp": series(item["hs"], c["cd"]),
                                       "asp": series(item["hs"], c["cd"], "asp")})
        entry["byCountry"].append({"code": "EU9", "name": "유럽 9개국",
                                   "exp": series(item["hs"], "EU9"),
                                   "asp": series(item["hs"], "EU9", "asp"),
                                   "members": [n for _, n in EUROPE]})
        for c, n in EUROPE:
            entry["byCountry"].append({"code": c, "name": n, "exp": series(item["hs"], c),
                                       "asp": series(item["hs"], c, "asp")})
        # 품목별로 더 받는 나라(케이크 = 캐나다 · 2026-11-17). 이미 받은 응답에서 고르기만 하므로 요청은 그대로다.
        for c, n in item.get("extra", []):
            entry["byCountry"].append({"code": c, "name": n, "exp": series(item["hs"], c),
                                       "asp": series(item["hs"], c, "asp")})
        last = next((v for v in reversed(entry["byCountry"][0]["exp"]) if v), None)
        print(f"  {item['label']:<12} 전체 최근 {last/1e6 if last else 0:,.1f} 백만달러")
        out["items"].append(entry)

    # 지역(시군구) 프록시 품목 — 단일 지역 시계열(국가 구분 없음)
    prefetch_sigungu(months)
    # 전국 품목이 값을 가진 마지막 달 — 지역 한 곳이 이보다 두 달 넘게 일찍 끊겼으면 이름·행정구역을 의심한다
    nat_last = max((i for it in out["items"] for i, v in enumerate(it["byCountry"][0]["exp"]) if v), default=None)
    gap_msgs = []
    for ri in REGION_ITEMS:
        # 공장이 여러 곳인 회사(2026-10-24 · 삼양 원주·밀양·익산 등)는 areas 로 합산한다
        areas = ri.get("areas") or [{"sidoCd": ri["sidoCd"], "sgg": ri["sgg"]}]
        flow = ri.get("flow", "exp")            # "imp" = 수입(납세의무자 주소지) — 값은 화면 호환을 위해 같은 exp 칸에 싣고 item.flow 로 가른다
        parts = [fetch_sigungu_series(ri["hs"], a["sidoCd"], a["sgg"], months, flow) for a in areas]
        for a, p in zip(areas, parts):        # 한 곳이 통째로 비면 합계가 조용히 줄어든다 — 이름이 바뀐 시군구를 의심할 것
            if all(v is None for v in p):
                print(f"  ⚠ {ri['label']} · {a['sidoCd']} '{a['sgg']}' 24개월 전부 없음 — 시도 코드·시군구 이름 확인")
        sds = lambda a: a["sidoCd"] if isinstance(a["sidoCd"], (list, tuple)) else [a["sidoCd"]]
        gap_msgs += _area_gaps(ri["label"], areas, parts, months, nat_last,
                               lambda a: any(f"s:{h}:{s}" in FAILED for h in ri["hs"] for s in sds(a)))
        exp = [None if all(p[i] is None for p in parts) else round(sum(p[i] or 0 for p in parts), 1) for i in range(len(months))]
        if ri.get("natl_minus"):                # 전국 품목 − 지역(areas) — KT&G = 전국 궐련 − 사천
            nat = next(it for it in out["items"] if it["label"] == ri["natl_minus"])
            ne = next(c for c in nat["byCountry"] if c["code"] == "")["exp"]
            exp = [None if ne[i] is None else round(ne[i] - (exp[i] or 0), 1) for i in range(len(months))]
        ri.setdefault("sgg", "+".join(a["sgg"] for a in areas))
        if ri.get("name"):
            ri["sgg"] = ri["name"]
        last = next((v for v in reversed(exp) if v), None)
        print(f"  {ri['label']:<20} {ri['sgg']} 최근 {last/1e6 if last else 0:,.1f} 백만달러")
        meta = REGION_META.get(ri["label"], {})
        entry = {"hs": ri["hs"], "label": ri["label"], "note": ri["note"],
                 "region": True, "stock": meta.get("stock"), "natl": meta.get("natl"),
                 "byCountry": [{"code": "", "name": ri["sgg"], "exp": exp}]}
        if flow == "imp":
            entry["flow"] = "imp"
            if all(v is None for v in exp):          # 필드 이름이 다르면 조용히 0 이 된다 — 사유를 남긴다
                note_health("수출입", f"{ri['label']} 수입 값이 전부 비었다 — 시군구 API 의 수입 필드 이름 확인(impUsdAmt)")
        out["items"].append(entry)

    # 못 받은 조각을 쓰는 품목은 지난 값을 그대로 둔다 — 일부만 더한 값은 급락처럼 보인다(2026-12-16)
    if FAILED and old_trade:
        need = {i["label"]: {"n:" + _pref(h) for h in hs_of(i)} for i in ITEMS}
        for ri in REGION_ITEMS:
            sd = [s for a in (ri.get("areas") or [{"sidoCd": ri.get("sidoCd")}])
                  for s in (a["sidoCd"] if isinstance(a["sidoCd"], (list, tuple)) else [a["sidoCd"]])]
            need[ri["label"]] = {f"s:{h}:{s}" for h in ri["hs"] for s in sd} | (need.get(ri.get("natl_minus")) or set())
        prev = {i["label"]: i for i in old_trade["items"]}
        kept = []
        for k, it in enumerate(out["items"]):
            if need.get(it["label"], set()) & FAILED and it["label"] in prev:
                p = json.loads(json.dumps(prev[it["label"]]))
                for c in p["byCountry"]:
                    for f in ("exp", "asp"):
                        if f in c:
                            m2v = dict(zip(old_trade["months"], c[f])); c[f] = [m2v.get(m) for m in months]
                out["items"][k] = p; kept.append(it["label"])
        msg = f"{len(FAILED)}조각 실패 — 지난 값 유지: " + " · ".join(kept)[:120]
        print("  ⚠", msg); note_health("수출입", msg)

    # 지역 한 곳만 끊긴 것 — watchdog 이 36시간 넘게 이어지면 알린다(곳 이름을 sgg 에 고치거나 areas 에 새 이름을 더하면 풀린다)
    if gap_msgs:
        print("  ⚠ " + "\n  ⚠ ".join(gap_msgs))
    note_health("수출입 지역", ("시군구 이름·행정구역 개편 확인 — " + " · ".join(gap_msgs))[:300] if gap_msgs else None)

    if out_path:                              # 수집 잡 — 끼우기는 커밋 잡이 원격 최신 위에서 한다
        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False)
        print(f"[OK] 결과 {out_path} — {len(out['items'])}개 품목 · {months[0]}~{months[-1]}"); return
    write_block(out)


if __name__ == "__main__":
    main()
