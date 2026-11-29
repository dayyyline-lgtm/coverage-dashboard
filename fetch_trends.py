# -*- coding: utf-8 -*-
"""
트렌드 수집 -> 대시보드(index.html)의 TREND 데이터 갱신
--------------------------------------------------------
사용법:
    pip install pytrends requests
    python fetch_trends.py

네이버 데이터랩(권장, 국내 검색은 훨씬 정확)을 쓰려면
https://developers.naver.com/apps/#/register 에서
  - 애플리케이션 이름: 아무거나
  - 사용 API: "데이터랩(검색어트렌드)" 체크
등록 후 나오는 Client ID / Secret 을 아래 두 줄에 붙여넣으세요.
키가 없으면 구글 트렌드 값으로 양쪽을 채웁니다.

주의: 구글 트렌드는 요청이 잦은 IP를 429로 막습니다.
      회사망/VPN에서 막히면 개인 네트워크에서 실행해 보세요.
"""
import json, re, time, sys, datetime

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HTML_PATH = "public/index.html"

# ── 네이버 데이터랩 키 ─────────────────────────────────────
# 우선순위: 환경변수(GitHub Actions) > secrets_local.py(로컬)
import os
try:
    from secrets_local import NAVER_CLIENT_ID, NAVER_CLIENT_SECRET
except ImportError:
    NAVER_CLIENT_ID = NAVER_CLIENT_SECRET = ""
NAVER_CLIENT_ID = os.environ.get("NAVER_CLIENT_ID", NAVER_CLIENT_ID)
NAVER_CLIENT_SECRET = os.environ.get("NAVER_CLIENT_SECRET", NAVER_CLIENT_SECRET)

# ── 비교 그룹 ──────────────────────────────────────────────
# 네이버(국내)는 한글, 구글(전세계)은 영문 키워드를 쓴다.
# 국내 브랜드는 한글 검색량이 구글에선 거의 안 잡히기 때문.
# freq = date(일별) / week(주별) / month(월별) · n = 표시 구간 수 (기본: 주52)
GROUPS = {
    # ── KT&G 유라시아 (2026-09-21 추가 · fetch_ktg.py 와 짝) ─────────────────────────
    # 키움 리포트(9/21)의 '카자흐 ESSE 알마티 1위·유통 확대·인접국 수출' 을 현지 검색으로 잰다.
    # 문자열 'esse' 를 쓴다 — 구글 토픽 ID(/m/0nbct0r) 는 카자흐에서 임계 미만(5/54주)이고,
    # 카자흐·러시아의 'esse' 연관검색어는 전부 담배 변종(exchange·change·mango·himalaya·blue·one)이다.
    # ⚠ 우즈벡 'esse' 는 **에세이** 다(9월 개학에 4→36 급등). 구글로는 못 잡는다 → 얀덱스 'сигареты esse' 지역 171.
    # ⚠ 몽골은 구글 12개월 4/54주 뿐이라 검색으로는 안 보인다 — 관세청 한국→몽골 수출(KTG.customs)이 몽골 지표다.
    # 얀덱스 지역 ID(geobase): 카자흐 159 · 러시아 225 · 우즈벡 171 · 키르기스 207 · 타지크 209 · 아르메니아 168.
    "ESSE 국가별": {
        "geos": [
            {"label": "한국",       "geo": "KR", "kw": "에쎄", "src": "naver"},
            {"label": "카자흐스탄", "geo": "KZ", "kw": "esse"},
            {"label": "러시아",     "geo": "RU", "kw": "сигареты esse", "src": "yandex", "region": ["225"]},
            {"label": "우즈베키스탄","geo": "UZ", "kw": "сигареты esse", "src": "yandex", "region": ["171"]},
            {"label": "키르기스스탄","geo": "KG", "kw": "сигареты esse", "src": "yandex", "region": ["207"]},
            {"label": "카자흐(얀덱스)","geo": "KZ", "kw": "сигареты esse", "src": "yandex", "region": ["159"]},
        ],
        "freq": "week",
    },
    # 카자흐 안에서 브랜드끼리 — 얀덱스는 절대 검색수라 '누가 더 큰가' 를 진짜로 비교할 수 있다.
    # ESSE(KT&G) vs Winston(JTI 1위) vs Parliament(PMI) vs Kent(BAT) vs Chapman(알마티 온라인 2위 브랜드).
    "카자흐 담배 브랜드(얀덱스)": {
        "yandex": ["сигареты esse", "сигареты winston", "сигареты parliament", "сигареты kent", "сигареты chapman"],
        "labels": ["ESSE(KT&G)", "Winston(JTI)", "Parliament(PMI)", "Kent(BAT)", "Chapman"],
        "yregion": ["159"],
        "freq": "week",
    },
    # 카자흐 HnB — IQOS(PMI · Kaspi 리뷰 760) 와 lil SOLID(KT&G · Kaspi 0 SKU). KT&G 직접사업이 시작되면 lil 이 뜬다.
    # 구글 KZ 'IQOS' 는 54/54주 유효(벤치마크), 'lil solid' 는 지금 2/54주 = 0 에서 출발하는 계열이다.
    "카자흐 HnB 검색": {
        "google": ["IQOS", "lil solid", "TEREA"],
        "geo":    "KZ",
        "freq":   "week",
    },
    # 리투오 = re2o, 셀르디엠 = CellREDM (한스바이오메드 ECM 스킨부스터)
    # 셀리비온 = CELIVION (바이오비쥬 · 올소테크 제조 · 2026-09-10 그랜드 런칭).
    #   10/5 엔 구글을 한글 '셀리비온'으로 조회해 90일 내내 0 이라 뺐었다 → 11/6 영문 표기로 되살렸다.
    "스킨부스터": {
        "naver":  ["리쥬란", "리투오", "셀르디엠", "셀리비온"],
        "google": ["Rejuran", "re2o", "CellREDM", "CELIVION"],
        "freq":   "date",
        "n":      30,
    },
    # 달바 구글 키워드는 d'Alba(정식 표기). 'dalba' 로 조회하면 이탈리아 Alba 지역·성씨와
    # 섞인다 — 두 표기의 상관이 0.28 로 사실상 다른 것을 잡고 있었다.
    # 아로마티카 추가(2026-09-14). 네이버 실측 30일: 메디큐브 100 · 아로마티카 51 ·
    # 달바 34 · 라운드랩 8 → 같은 자릿수라 한 그래프에 놓아도 추이가 읽힌다.
    # ⚠ 구글은 'Aromatica' 를 **문자열로 넣으면 안 된다.** 스페인어·이탈리아어 일반명사다
    #   ('vela aromatica' = 향초). 실측: 전세계 관련검색 1·2위가 vela / vela aromatica,
    #   지역 1위 콜롬비아(100) · 브라질(30) · 이탈리아(20) — 브랜드 신호가 아니다.
    #   그래서 구글 **토픽 ID** `/g/11dxd51wxs` 로 잡는다(지역 1위 한국, 나머지가 동남아 = 브랜드).
    #   같은 이름의 토픽 `/g/11yzw55xwn` 은 체코 중심의 다른 것이다. 쓰지 말 것.
    #   토픽 ID 는 화면에 그대로 찍히면 못 읽으므로 glabels 로 표시 이름을 준다.
    "K-뷰티 브랜드": {
        "naver":  ["메디큐브", "달바", "코스알엑스", "셀리맥스", "아로마티카"],
        "google": ["medicube", "d'Alba", "COSRX", "Celimax", "/g/11dxd51wxs"],
        "glabels": ["medicube", "d'Alba", "COSRX", "Celimax", "AROMATICA"],
        "freq":   "date",
        "n":      30,
    },
    # ── 러시아 (2026-09-21 추가) ────────────────────────────────
    # 달바는 러시아가 실질 시장인데 지금까지 러시아 지표가 하나도 없었다(일본 라쿠텐뿐).
    # 구글로는 안 된다 — 러시아는 얀덱스 점유가 높고, 얀덱스는 **절대 검색수**를 주므로
    # '누가 더 큰가'를 진짜로 비교할 수 있다(구글 트렌드는 그룹 안 상대값이라 불가).
    #
    # ⚠ 표기: 얀덱스는 아포스트로피를 무시한다 — "d'alba" 와 "d alba" 가 **완전히 같은 값**이다.
    #   띄어쓴 쪽(19,059)이 붙여쓴 "dalba"(6,485)의 3배라 d'alba 를 쓴다.
    #   'alba' 단독은 13,777(소프라노·망고·플라밍고 — 일반명사)이지만 'd alba' 는 오염되지 않았다.
    #   2026-09-21 topRequests 실측 상위: d alba white truffle 3,043 · serum 2,760 · cream 2,075 ·
    #   отзывы 1,698 · патчи 1,383 · waterfull 1,096 — **전부 달바 제품이다.**
    #   아로마티카·달바 구글에서 두 번 밟은 일반명사 함정을 여기서는 이 목록으로 가렸다.
    # ⚠ 검색과 판매(SHOP 와일드베리즈 리뷰)는 순위가 정반대다 — 메디큐브 검색이 달바의 3배인데
    #   WB 리뷰는 달바 25,552 vs 메디큐브 454. 메디큐브 러시아 검색은 거의 전부
    #   부스터프로(микротоковый массажер) **디바이스**라 저가 스킨케어인 달바와 채널이 다르다.
    #   둘을 같은 축에서 '누가 잘 팔리나'로 읽지 말 것.
    "러시아 K-뷰티(얀덱스)": {
        "yandex":  ["d'alba", "medicube", "round lab", "cosrx", "laneige", "beauty of joseon"],
        "labels":  ["달바", "메디큐브", "라운드랩", "코스알엑스", "라네즈", "조선미녀"],
        "yregion": ["225"],
        "freq": "week",
        "n": 52,
    },
    # 어느 라인이 끄는가 — 신제품 침투를 본다. 제품명은 라틴, 품목어는 키릴이 실제 검색 습관이다.
    # ⚠ 구문끼리 포함관계가 있다(white truffle serum 은 truffle·serum 양쪽에 잡힌다).
    #   계열 합이 브랜드 총량이 아니다. 라인별 '추이'를 보는 그래프다.
    "달바 러시아 제품군(얀덱스)": {
        "yandex":  ["d alba white truffle", "d alba waterfull", "d alba патчи",
                    "d alba spf", "d alba крем"],
        "labels":  ["화이트트러플", "워터풀", "패치", "선케어", "크림"],
        "yregion": ["225"],
        "freq": "week",
        "n": 52,
    },
    # ── 아로마티카 (2026-09-14 추가 · 2025-11-27 코스닥 상장) ─────────────
    # 비건·클린뷰티 자사 브랜드. 로즈마리 두피케어가 북미에서 팔리는 게 핵심이라
    # '국내 인지도'만 보면 절반을 놓친다. 국가별로 따로 잡는다(메로나·티니핑과 같은 방식).
    # 실측(today 12-m · 0 아닌 주): 전세계 52/52 · 미국 52/52 · 일본 51/52 ·
    #   싱가포르 9 · 베트남 9 · 홍콩 4 · 말레이시아 3 · 태국 2 → 앞 셋만 남긴다.
    #   동남아는 지금 넣으면 0 이 줄줄이 찍힌다(쿨로아600 에서 겪은 것). 신호가 붙으면 그때.
    # 주별인 이유: 일별로 잡으면 미국·일본이 구글 임계 미만으로 자주 끊긴다.
    "아로마티카 국가별": {
        "geos": [
            {"label": "한국",   "geo": "KR", "kw": "아로마티카", "src": "naver"},
            {"label": "미국",   "geo": "US", "kw": "/g/11dxd51wxs"},
            {"label": "일본",   "geo": "JP", "kw": "/g/11dxd51wxs"},
            {"label": "전세계", "geo": "",   "kw": "/g/11dxd51wxs"},
        ],
        "freq": "week",
        "n": 26,
    },
    # ── 코스리거글로벌 (2026-11-30 추가 · 옛 서울리거 043710) ───────────────
    # 비플레인(모먼츠컴퍼니) 녹두 클렌징폼. 구글 'beplain' 12개월 지역 순위(2026-11-30 크롬 실측):
    #   노르웨이 100 · 베트남 45 · 몽골 31 · 싱가포르 27 · 캄보디아 24 · 한국 18 · 홍콩 18 … 일본 3 · 미국 3.
    #   5년 주별 0 아닌 비율: 전세계·베트남은 내내 · 미국은 2025-03 부터 · 일본은 2025-07 부터 · 인도네시아는 거의 0(2026-11 에만).
    #   전세계 평균 'beplain' 3 vs 'anua' 64(12개월) — 글로벌 검색 규모는 아누아의 1/20 수준.
    #   한국은 구글 '비플레인'이 성기다(0 이 잦다) → 네이버. 일본·미국은 0 이 섞이니 주별.
    "비플레인 국가별": {
        "geos": [
            {"label": "한국",     "geo": "KR", "kw": "비플레인", "src": "naver"},
            {"label": "베트남",   "geo": "VN", "kw": "beplain"},
            {"label": "일본",     "geo": "JP", "kw": "beplain"},
            {"label": "미국",     "geo": "US", "kw": "beplain"},
            {"label": "노르웨이", "geo": "NO", "kw": "beplain"},
            {"label": "전세계",   "geo": "",   "kw": "beplain"},
        ],
        "freq": "week",
        "n": 52,
    },
    # 클렌징폼·약산성 세안제 판 — 비플레인 녹두폼은 올리브영 클렌징 1위권(2026-11-29 베스트 100 의 16위 '클렌징1위' 기획).
    #   경쟁사(라운드랩=비상장 서린컴퍼니 · 아누아=더파운더즈 · 토리든) 계열은 차트 맥락용 — 신호 주인은 TREND_OWNER(app.js).
    "클렌징폼 브랜드": {
        "naver":  ["비플레인", "라운드랩", "아누아", "토리든", "마녀공장"],
        "freq":   "week",
        "n":      104,
    },
    # ── TS트릴리온 (2026-09-23 추가 · 43번째 · 317240) ─────────────────────
    # 탈모샴푸 'TS샴푸' + 청소년 샴푸 'GD'(남·여 라인, 국내 매출 ~25%). 홈쇼핑 80%('22)→9%(1H26)로
    # 채널을 바꿨고, 9/22 청담글로벌 통해 미국 미니소 200곳에 GD 입점 · 아마존 TS 1위 제품도 GD.
    # 실측(2026-09-23 네이버 주별 52): 탈모샴푸 판에서 TS샴푸는 49.5 로 닥터포헤어(62)에 밀리며
    #   하락(57→46) · GD샴푸는 28.7 로 청소년샴푸(일반명사) 60 의 절반 — 카테고리 대표어 수준.
    # ⚠ 구글 미국은 **임계 미만**이다. 'TS shampoo' US 52주 중 21주만 0 아님(최근 12주 중 2주),
    #   'GD shampoo' 는 2주, 토픽 ID(/g/11fcpqdkw_ 등)는 전부 0. 전세계 계열은 지역 1위가
    #   한국(100)·미국 66 이라 **한국의 영문 검색**이 대부분이다. 미국 신호는 아마존(TS SHAMPOO)에서 본다.
    #   국가별 그룹을 둔 건 '미국에서 검색이 붙기 시작하는 날'을 잡기 위해서다 — 지금 0 이 정상.
    #   첫 수집(26주): 미국은 3월 말~7월 초에 신호가 있다가(정점 4/13) **7/13 주부터 0** — 미니소(9/22) 이전이다.
    "탈모샴푸 브랜드": {
        "naver":  ["TS샴푸", "닥터포헤어", "려샴푸", "닥터그루트"],
        "freq":   "week",
        "n":      52,
    },
    "청소년 샴푸(GD)": {
        "naver":  ["GD샴푸", "청소년샴푸", "초등학생샴푸"],
        "freq":   "week",
        "n":      52,
    },
    "TS샴푸 국가별": {
        "geos": [
            {"label": "한국",   "geo": "KR", "kw": "TS샴푸", "src": "naver"},
            {"label": "미국",   "geo": "US", "kw": "TS shampoo"},
            {"label": "대만",   "geo": "TW", "kw": "TS shampoo"},
            {"label": "전세계", "geo": "",   "kw": "TS shampoo"},
        ],
        "freq": "week",
        "n": 26,
    },
    # ── 탑코미디어 (2026-08-31) ──────────────────────────────────
    # 본업(웹툰 플랫폼)과 신사업(AI 챗봇)을 나눠 본다. 한 그룹에 섞으면 스케일이 안 맞는다.
    #   26.08 네이버 실측(일별 30): 탑툰 88~93 · 레진코믹스 65~76 · 리디 20~22 · 투믹스 16
    #   → 넷이 같은 자릿수라 경쟁 구도가 그대로 읽힌다.
    "웹툰 플랫폼": {
        "naver":  ["탑툰", "레진코믹스", "리디", "투믹스"],
        "google": ["탑툰", "레진코믹스", "리디", "투믹스"],
        "geo":    "KR",
        "freq":   "date",
        "n":      30,
    },
    # 탑툰챗 단독 — 자기 최고=100 으로 정규화되니 '추이'가 보인다.
    # 우리가 매일 찍는 TOPTOON 대화수 증분과 교차검증하는 용도다
    # (검색이 늘어 대화가 는 건지, 기존 이용자가 더 쓰는 건지 가른다).
    "탑툰챗": {
        "naver":  ["탑툰챗"],
        "google": ["탑툰챗"],
        "geo":    "KR",
        "freq":   "date",
        "n":      30,
    },
    # AI 챗봇 경쟁 — ⚠ 스케일이 100배 다르다(26.08 실측: 제타 79~99 vs 탑툰챗 1~2).
    # 그래서 '탑툰챗 추이'는 위 단독 그룹에서 보고, 여기선 **상대 위치만** 본다.
    # 캐릭터AI 는 네이버 검색량이 30일 내내 0 이라 뺐다(넣으면 빈 계열이 하나 는다).
    # 네오나(네오사피엔스·타입캐스트) 추가 — 2026-09 코스닥 상장 예정이라 곧 종목이 된다.
    # ⚠ '크랙'(뤼튼)은 일부러 뺐다. 소프트웨어 크랙과 동음이의어라 검색량이 통째로 오염된다.
    #    크랙 추이는 검색이 아니라 앱스토어 매출순위(fetch_aichat.py)로 본다.
    "AI 챗봇 경쟁": {
        # 네오나는 제타에 눌려 여기선 늘 0 → 단독 그룹 '네오나(경쟁)'에서만 본다(10/5)
        "naver":  ["탑툰챗", "제타"],
        "google": ["탑툰챗", "제타"],
        "geo":    "KR",
        "freq":   "date",
        "n":      30,
    },
    # 제타 단독 — AI 챗봇 국내 1위(스캐터랩, 비상장). 탑툰챗과 100배 차라 같은 그래프에선
    # 추이를 못 본다. 여기서 '경쟁자가 어떻게 움직이나'를 따로 보고, 위 'AI 챗봇 경쟁'에서
    # 상대 위치를 본다. 비상장이라 종목으로는 못 담고 탑코미디어의 참고 계열로 붙인다.
    # 네오나 단독 — 26.08 실측으로 '제타=100' 스케일에선 **0 으로 반올림된다**(제타의 0.5% 미만).
    # 그래서 경쟁 그룹에선 추이가 안 보인다. 자기 최고=100 으로 잡아야 모양이 나온다.
    # 2026-09-08~09 코스닥 청약이라 상장 전후 관심도 변화를 보려면 이 그룹이 있어야 한다.
    "네오나(경쟁)": {
        "naver":  ["네오나"],
        "google": ["네오나"],
        "freq":   "date",
        "n":      30,
    },
    "제타(경쟁)": {
        "naver":  ["제타"],
        "google": ["제타"],
        "geo":    "KR",
        "freq":   "date",
        "n":      30,
    },
    # 국산 변신로봇 완구 IP 3파전 — 헬로카봇·메탈카드봇(초이락) vs 또봇(영실업).
    # 국내 검색이라 네이버가 실신호, 구글 글로벌은 거의 0(영문명은 참고용).
    # 구글은 '영문명 전세계'가 잡음이었던 것이지 구글 자체가 문제는 아니었다.
    # 한글 키워드 + geo=KR 로 보면 네이버와 상관 0.45 로 서로 다른 신호를 준다
    # (예전 '메탈카드봇 국가별'의 한국 계열이 이 조합이었다 — 그걸 여기로 합쳤다).
    "변신로봇 IP": {
        "naver":  ["헬로카봇", "메탈카드봇", "또봇"],
        "google": ["헬로카봇", "메탈카드봇", "또봇"],
        "geo":    "KR",
        "freq":   "week",
    },
    # 같은 3파전을 러시아에서. 얀덱스는 절대 검색수를 주므로 세 IP 의 크기를
    # 진짜로 비교할 수 있다(구글 트렌드는 상대값이라 불가).
    # 현지 표기: 또봇=Тобот, 헬로카봇=Карбот(러시아 방영명 «Карбот»)
    # 메탈카드봇은 플랫폼마다 정규화가 다르다 —
    #   얀덱스는 띄어쓴 «Метал Кард Бот» 만 잡고(붙여쓰면 52주 중 1주),
    #   와일드베리즈는 반대로 붙여쓴 «Металкардбот» 이 더 많이 잡힌다.
    "변신로봇 IP 러시아": {
        "yandex": ["Тобот", "Карбот", "Метал Кард Бот"],
        "labels": ["또봇", "헬로카봇", "메탈카드봇"],
        "freq":   "week",
    },
    # '메탈카드봇 국가별' 은 없앴다.
    #   러시아 계열은 '변신로봇 IP 러시아'(얀덱스 3파전)와 상관 1.00 으로 완전 중복이었다.
    #   한국 계열(구글 geo=KR)은 네이버와 상관 0.45 로 다른 신호였지만,
    #   경쟁사 없이 혼자 보는 것보다 '변신로봇 IP' 의 구글 쪽으로 합치는 편이 낫다.
    # 신제품 단독 추이 — 출시 직후라 최근 30일을 '일별'로 자세히 (대형 키워드와 섞으면 0으로 눌림)
    # 구글은 전세계로 보면 검색량 부족으로 비니 한국(KR)으로 좁히고, 키워드도 '쿨로아'로 넓혀 신호 확보
    # 구글은 뺐다 — 30일 중 8일만 값이 잡혀 0 이 줄줄이 찍혔다.
    # 출시 직후 국내 신제품이라 구글 검색량 자체가 임계 미만이다. 네이버만 본다.
    "쿨로아600": {
        "naver":  ["쿨로아600"],
        "freq":   "date",
        "n":      30,
    },
    # 티니핑 국가별 관심도 — 나라마다 현지 명칭+현지 geo 로 따로 조회(구글만).
    # 각국 자체 0~100 스케일이라 '추이(언제 떴나)' 비교용, 절대 크기 비교는 불가.
    # 중국은 구글이 차단돼 데이터가 거의 없음(참고). 유럽은 데이터가 가장 많은 영국 기준.
    "티니핑 국가별": {
        "geos": [
            # 한국은 홈마켓 — 네이버 데이터랩(국내 검색 실신호). 각국 자체 0~100이라 추이 비교용.
            {"label": "한국",      "geo": "KR", "kw": "티니핑", "src": "naver"},
            # 미국·영국은 'Teenieping' 단독으론 0 이었다 — 넷플릭스 국제판 정식명이
            # 'Catch! Teenieping' 이라 그걸로 바꿔 서구 신호를 살린다(0 이면 다음에 뺀다).
            {"label": "미국",      "geo": "US", "kw": "Catch Teenieping"},
            # ティーニーピン(장음 표기)은 검색량 0. 현지에선 ティニピン 으로 줄여 쓴다.
            {"label": "일본",      "geo": "JP", "kw": "ティニピン"},
            # 중국은 뺐다 — 구글이 차단된 시장이라 52주 중 2주만 잡혔다(사실상 0).
            # 본토 검색은 바이두 지수뿐인데 공식 API 가 없어 수집 경로가 없다.
            # 억지로 두면 '중국 관심도 0' 으로 오독된다. 중국은 수출 데이터로 볼 것.
            # 구글 러시아로는 52주 중 8주만 잡혔다. 얀덱스가 러시아 점유가 높아 신호가 진하다.
            {"label": "러시아",    "geo": "RU", "kw": "Тинипин", "src": "yandex"},
            {"label": "유럽(영국)", "geo": "GB", "kw": "Catch Teenieping"},
        ],
        "freq": "date",
        "n": 30,
    },
    # ── 빙그레 (2026-09-08 추가) ───────────────────────────
    # 국내는 네이버가 실신호다. 붕어싸만코·투게더까지 넣어 '여름 성수기 vs 신제품'을 가른다.
    "빙그레 IP": {
        "naver":  ["바나나맛우유", "메로나", "붕어싸만코", "투게더"],
        "google": ["바나나맛우유", "메로나", "붕어싸만코", "빙그레 투게더"],   # 구글 '투게더'는 TXT 등 일반어가 섞여 나머지를 0으로 눌렀다(10/5)
        "geo":    "KR",
        "freq":   "date",
        "n":      30,
    },
    # 메로나 국가별 — **주별로 잡는다.** 일별로 보면 0 이 줄줄이 찍힌다(쿨로아600 에서 겪은 것).
    #   2026-09-08 구글 실측(today 3-m, 93일): 전세계 93/93 · 캐나다 34/93 · 브라질 15/93.
    #   미국·일본은 그날 429 로 확인 못 했다 — 값이 비면 그 나라만 빼면 된다.
    #   'Melona' 는 고유명사라 검색어 오염이 거의 없다(이게 이 계열을 쓸 수 있는 이유다).
    #   'Banana Milk' 는 일반명사라 처음엔 뺐다가, 미국 검색이 사실상 빙그레 현상이라는 판단으로
    #   별도 그룹('바나나맛우유 국가별')에 넣었다. 여기(메로나)에는 섞지 않는다 — 스케일이 다르다.
    "메로나 국가별": {
        "geos": [
            {"label": "한국",   "geo": "KR", "kw": "메로나", "src": "naver"},
            {"label": "미국",   "geo": "US", "kw": "Melona"},
            {"label": "브라질", "geo": "BR", "kw": "Melona"},
            {"label": "캐나다", "geo": "CA", "kw": "Melona"},
            {"label": "일본",   "geo": "JP", "kw": "Melona"},
            {"label": "전세계", "geo": "",   "kw": "Melona"},
        ],
        "freq": "week",
        "n": 26,        # 최근 6개월 — 빙과는 계절성이 커서 여름 한 철은 봐야 한다
    },
    # 바나나맛우유 해외 — 'Banana Milk' 는 일반명사지만, 미국에서 이 검색은 사실상 **빙그레 현상**
    #   ('Korean banana milk')이라 애널리스트 판단으로 넣는다(2026-09-08). 일반 바나나우유(Mooala 등)가
    #   섞이는 건 각주로 밝힌다 — 절대 크기가 아니라 **추이·급등 시점**을 보는 용도다.
    #   구글 실측(today 3-m): 미국 93/93일. 주별로 잡아 희소성을 피한다(메로나와 같은 규칙).
    "바나나맛우유 국가별": {
        "geos": [
            {"label": "한국",   "geo": "KR", "kw": "바나나맛우유", "src": "naver"},
            {"label": "미국",   "geo": "US", "kw": "Banana Milk"},
            {"label": "캐나다", "geo": "CA", "kw": "Banana Milk"},
            {"label": "필리핀", "geo": "PH", "kw": "Banana Milk"},
            {"label": "베트남", "geo": "VN", "kw": "Banana Milk"},
            {"label": "일본",   "geo": "JP", "kw": "バナナ牛乳"},
            {"label": "전세계", "geo": "",   "kw": "Binggrae Banana Milk"},
        ],
        "freq": "week",
        "n": 26,
    },
    # 브랜드 자체의 해외 인지도 — 제품명이 아니라 회사명으로 본다.
    # 실측: 'Binggrae' 전세계 79/93 · 미국 16/93 → 전세계로 잡아야 신호가 산다.
    "빙그레 브랜드(해외)": {
        "google": ["Binggrae", "Melona"],
        "freq":   "week",
        "n":      26,
    },
    # ── 삼립 (2026-11-17 추가) ───────────────────────────
    # 코스트코 상품명이 'Samlip Soft Cheesecake' 라 미국 검색은 'soft cheesecake' 가 본선이다.
    #   2026-11-17 구글 실측(미국 · 2023-01~ 주별): 'soft cheesecake' 25년 평균 21 → 26년 평균 61(5월 말 고점),
    #   관련 급상승 검색어가 samlip(급등)·costco soft cheesecake(+1,450%)·korean soft cheesecake(+800%) — 삼립 현상이다.
    #   'samlip' 단독은 검색량이 작아 0 이 많다(하루짜리 튐도 있다). 같은 그룹에 둬서 상대 크기만 본다.
    "삼립 미국 검색(구글)": {
        "google": ["soft cheesecake", "samlip", "korean cheesecake"],
        "geo":    "US",
        "freq":   "week",
        "n":      52,
    },
    # ── 게임 ──────────────────────────────────────────────
    # 신작 출시가 주가에 직결되는 섹터라 검색 스파이크가 곧 이벤트다.
    "배틀그라운드(크래프톤)": {
        "naver":  ["배틀그라운드"],
        "google": ["PUBG"],
        "freq":   "week",
    },
    # 검은사막=서비스 중, 붉은사막=미출시 신작이라 뉴스 때만 튄다.
    "펄어비스 IP": {
        "naver":  ["검은사막", "붉은사막"],
        "google": ["Black Desert", "Crimson Desert"],
        "freq":   "date",
        "n":      30,
    },
    # '니케'는 나이키(한글로는 나이키라 충돌은 적지만)와 섞일 수 있어 결과를 봐야 한다.
    "시프트업 IP": {
        "naver":  ["니케", "스텔라블레이드"],
        "google": ["NIKKE", "Stellar Blade"],
        "freq":   "week",
    },
    # 아이온2(NC) 국가별 — 한국·대만 2025-11-19 출시, 북미·남미·유럽·일본은 2026-09 예정.
    # 표기: 한국은 한글, 그 외는 라틴. 기간은 출시 직후부터(아래 AION_WEEKS 자동 계산)
    "아이온2 국가별": {
        "geos": [
            {"label": "한국(출시)",  "geo": "KR", "kw": "아이온2"},
            {"label": "대만(출시)",  "geo": "TW", "kw": "AION2"},
            {"label": "일본",       "geo": "JP", "kw": "AION2"},
            {"label": "미국",       "geo": "US", "kw": "AION 2"},
            {"label": "독일",       "geo": "DE", "kw": "AION 2"},
            {"label": "브라질",     "geo": "BR", "kw": "AION 2"},
        ],
        "freq": "week",
        "n": 13,        # 최근 3개월(13주)
    },
    # 아스트라에 오라티오(NC) — 디나미스 원 개발, 「블루아카이브」 원 개발진(박병림)이 세운 스튜디오.
    # 2026-04-30 정식명 공개(옛 Project AT), 6/23 신규 PV, 8월 테스터 모집, 8/15~16 코믹마켓 108 출전.
    # 배경이 1889년 도쿄인 서브컬처 RPG 라 실질 타깃은 일본이다. 한국 검색만 보면 규모를 놓친다.
    #
    # 커뮤니티(트위터·루리웹·디시)를 긁는 방법도 있으나 택하지 않았다.
    #   트위터 API 는 유료(월 $200~)이고, 루리웹·디시는 공식 API 가 없어
    #   HTML 구조가 바뀔 때마다 조용히 0 이 된다. 게시글 수는 이벤트일에만 튀어
    #   '관심의 크기'가 아니라 '글 쓴 사람 수'를 재는 것에 가깝다.
    # 검색량은 무료·안정적이고 다른 그룹과 같은 잣대라 우선 이걸로 간다.
    #
    # 일본은 뺐다 — 표기 문제가 아니라 검색량이 구글 트렌드 임계에 못 미친다.
    #   26주 중 0 아닌 주:  アスオラ 2 · アストラエ・オラティオ 6 · アストラエオラティオ 6
    #                      Astrae Oratio 1 · ディナミス・ワン 1
    #   다섯 표기를 다 재 봤고 전부 바닥이다. 미출시라 절대량 자체가 없다.
    #   억지로 두면 '일본 관심 0' 으로 오독된다. 출시일이 잡히면 그때 다시 넣을 것.
    #   (네이버 데이터랩은 임계가 낮아 국내는 26주 중 14주가 잡힌다.)
    # 기간: 정식명 공개(2026-04-30) 전은 전부 0 이라 26주만 본다.
    # 컴투스 — 매출 모델(C2MODEL)의 '기존 게임' 축과 같은 키워드다. 모델은 월별(장기)을 따로 받고
    # 여기서는 일상 모니터링용 일별 30일. 제우스는 8/26 출시라 그 전은 바닥이다.
    "컴투스 게임 IP": {
        "naver":  ["서머너즈워", "컴투스프로야구", "제우스 오만의 신", "MLB 9이닝스"],
        # geo=KR 인데 영문명이라 컴프야·9이닝스가 52주 내내 0이었다 → 한국어로(10/5)
        "google": ["서머너즈워", "컴투스프로야구", "제우스 오만의 신", "MLB 9이닝스"],
        "geo":    "KR",
        "freq":   "date",
        "n":      30,
    },
    # 카카오게임즈(2026-10-13 편입) — 도깨비의세계(슈퍼캣 개발) 10/8 출시.
    #   실측(10/13 · 30일): 네이버 '우마무스메'·'오딘 발할라 라이징'·'아키에이지 워'·'에버소울'·'가디스오더' 전부 0 —
    #   도깨비 출시 피크에 눌린 게 아니라 단독 요청도 0 이다(데이터랩 쪽 사정). 0 계열은 '관심 0' 으로 오독되니 뺐다.
    #   '오딘'(단어)은 1~4 로 잡힌다 — 국내 검색이라 게임 쪽이 대부분.
    "카카오게임즈 게임 IP": {
        "naver":  ["도깨비의세계", "오딘"],
        "google": ["도깨비의세계", "오딘"],
        "geo":    "KR",
        "freq":   "date",
        "n":      30,
    },
    # ── 녹십자웰빙 (2026-11-03 · 234690) ─────────────────────────────────
    # 라이넥(태반주사)·영양주사는 의원 비급여 수요라 소비자 검색이 곧 수요의 앞쪽이다. 멜스몬 = 경쟁 태반주사(멜스몬제약).
    # 상품 쪽은 마운자로(2025-08~ 영업 · 상품 매출 급증의 주인공)와 톡신 이니보(이니바이오 · 지분법).
    # 네이버만(국내 비급여 시장) · 주별 52(계절·연휴 출렁임을 넓게 본다).
    "태반주사(라이넥)": {
        "naver":  ["라이넥", "멜스몬", "태반주사"],
        "freq":   "week",
        "n":      52,
    },
    "미용 영양주사": {
        "naver":  ["백옥주사", "신데렐라주사", "마늘주사", "연어주사"],
        "freq":   "week",
        "n":      52,
    },
    "비만치료제(마운자로)": {
        "naver":  ["마운자로", "위고비"],
        "freq":   "week",
        "n":      52,
    },
    "톡신 브랜드(이니보)": {
        "naver":  ["이니보", "나보타", "코어톡스", "제오민"],
        "freq":   "week",
        "n":      52,
    },
    "아스트라에 오라티오": {
        "naver": ["아스트라에 오라티오"],
        "freq": "date",
        "n": 30,
    },
}
GOOGLE_GEO = ""   # "" = 전세계, "KR" = 한국, "US" = 미국

# ── 일별 구간을 30일 → 90일로 (2026-09-24 · 개편계획 Phase 2 '트렌드를 더 촘촘히') ──
# 요청 수는 그대로다: 네이버는 기간이 얼마든 1요청, 구글도 'today 3-m'(93일) 1요청이라
# 30일만 잘라 쓰던 것을 90일로 늘려도 429 위험이 늘지 않는다. 화면의 '중기 90일'이 주별 대신
# 일별(7일 평균)로 그려진다. 개별 그룹에 90 넘는 n 이 있으면 그대로 둔다.
DAILY_N = 90
for _spec in GROUPS.values():
    if _spec.get("freq") == "date" and _spec.get("n", 30) < DAILY_N:
        _spec["n"] = DAILY_N

# 시리즈 색 (최대 8개 — 국가별 그룹이 6개까지 늘어남). Rose Pine 계열의 구분 잘 되는 색
COLORS = ["#d8b46a", "#6fa8dc", "#e07a5f", "#81b29a", "#c98aa6", "#5fb3b3", "#9aa5b1", "#a8b561"]   # 1번 = 강조색(샴페인 골드) · 2026-09-28 테마 2차


def month_labels(n=12):
    today = datetime.date.today().replace(day=1)
    out = []
    for i in range(n - 1, -1, -1):
        y, m = today.year, today.month - i
        while m <= 0:
            m += 12; y -= 1
        out.append(f"{m}월")
    return out


def norm(series):
    """여러 시계열을 그룹 전체 최댓값 기준 0~100으로 정규화"""
    mx = max((max(s) for s in series if s), default=0) or 1
    return [[round(v / mx * 100) for v in s] for s in series]


# 표시 단위: date=일별, week=주별, month=월별
GTF = {"date": "today 3-m", "week": "today 12-m", "month": "today 12-m"}

# trendspy 공유 인스턴스 — request_delay 로 요청 간격을 벌려 429(자가 rate-limit) 방지
_GT = None
def _gt():
    global _GT
    if _GT is None:
        from trendspy import Trends
        _GT = Trends(request_delay=3.5)   # 요청 간격 — 낮추면 429 발생
    return _GT


def _google_df(keywords, geo, freq):
    """구글 트렌드 원자료(DataFrame) — 429 시 백오프 재시도."""
    for attempt in range(3):
        try:
            return _gt().interest_over_time(
                keywords, timeframe=GTF.get(freq, "today 12-m"), geo=geo)
        except Exception:
            if attempt < 2:
                time.sleep(20 * (attempt + 1)); continue
            raise


def fetch_google(keywords, geo=None, freq="week", n=52):
    """구글 트렌드. trendspy 사용 — pytrends 는 구글의 2025 봇차단(429)에 낡아서 깨지므로 교체함."""
    df = _google_df(keywords, GOOGLE_GEO if geo is None else geo, freq)
    if df is None or df.empty:
        raise RuntimeError("응답이 비어있음 (검색량이 너무 적은 키워드일 수 있음)")
    if "isPartial" in df.columns:                 # 진행 중인 구간 제외
        df = df[~df["isPartial"].astype(bool)]
    df = df[keywords]
    if freq == "month":
        df = df.resample("MS").mean()
    df = df.tail(n)
    labels = [f"{d.month}월" if freq == "month" else f"{d.month}/{d.day}" for d in df.index]
    return norm([df[k].tolist() for k in keywords]), labels


YANDEX_API_KEY = os.environ.get("YANDEX_API_KEY", "")
YANDEX_FOLDER_ID = os.environ.get("YANDEX_FOLDER_ID", "")
WORDSTAT_URL = "https://searchapi.api.cloud.yandex.net/v2/wordstat/dynamics"


def _period_end(freq, today=None):
    """Wordstat 은 toDate 가 '해당 기간의 마지막 날'이어야 한다.
       주별이면 직전 일요일, 월별이면 지난달 말일 (진행 중인 구간은 빼는 셈)."""
    d = today or datetime.date.today()
    if freq == "month":
        return d.replace(day=1) - datetime.timedelta(days=1)
    if freq == "week":
        return d - datetime.timedelta(days=d.weekday() + 1)      # 월=0 … 직전 일요일
    return d - datetime.timedelta(days=1)


def fetch_yandex(phrase, freq="week", n=52, raw=False, regions=None):
    """얀덱스 Wordstat 시계열 (Yandex Cloud Search API v2).
       러시아는 얀덱스 점유가 구글보다 높아 같은 키워드도 신호가 훨씬 진하다.
       키가 없으면 None -> 호출한 쪽에서 그 국가만 건너뛴다.
       반환값은 구글 계열과 섞어 그리므로 0~100 으로 맞춰 돌려준다.

       regions — 얀덱스 지역 ID 목록. 2026-09-21 추가: KT&G 유라시아(카자흐 159 · 러시아 225 ·
       우즈벡 171 · 키르기스 207 · 타지크 209 · 아르메니아 168)를 나라별로 따로 센다. 구글 트렌드는
       카자흐 담배 키워드가 임계 미만으로 뚝뚝 끊기지만 얀덱스는 절대 검색수라 작은 나라도 잡힌다.
       ⚠ 지역 ID 는 얀덱스 geobase 기준이다(구글 geo 코드가 아니다). 처음 켤 때 count 크기가
         나라 규모와 맞는지 볼 것 — 틀린 ID 는 400 이 아니라 빈 값·전국값으로 조용히 올 수 있다."""
    if not (YANDEX_API_KEY and YANDEX_FOLDER_ID):
        return None, None
    import requests
    period = {"date": "PERIOD_DAILY", "week": "PERIOD_WEEKLY",
              "month": "PERIOD_MONTHLY"}.get(freq, "PERIOD_WEEKLY")
    end = _period_end(freq)
    # 시작일도 기간 경계에 맞아야 한다. 주별은 반드시 월요일이어야 하고
    # (아니면 400 "The from field value should be Monday"), 월별은 1일이어야 한다.
    # end 가 일요일이므로 7의 배수를 빼면 또 일요일이 된다 -> 하루를 덜 빼서 월요일로 맞춘다.
    if freq == "week":
        start = end - datetime.timedelta(days=n * 7 - 1)
    elif freq == "month":
        y, mth = end.year, end.month - (n - 1)
        while mth <= 0:
            y -= 1; mth += 12
        start = datetime.date(y, mth, 1)
    else:
        start = end - datetime.timedelta(days=n - 1)
    # fromDate/toDate 는 protobuf Timestamp 라 RFC3339 여야 한다.
    # 'YYYY-MM-DD' 로 보내면 400 (Invalid time format) 이 떨어진다.
    ts = lambda d: d.strftime("%Y-%m-%dT00:00:00Z")
    body = {"folderId": YANDEX_FOLDER_ID, "phrase": phrase, "period": period,
            "fromDate": ts(start), "toDate": ts(end)}
    if regions:
        body["regions"] = [str(r) for r in regions]
    r = requests.post(WORDSTAT_URL, json=body, timeout=30,
                      headers={"Authorization": f"Api-Key {YANDEX_API_KEY}"})
    if r.status_code != 200:
        # 오류 본문이 여러 줄 JSON 이라 그대로 찍으면 로그에서 잘린다 -> 한 줄로 눌러 남긴다
        raise RuntimeError(f"Wordstat {r.status_code}: "
                           + " ".join(r.text.split())[:300])
    d = r.json()
    # 실제 응답 키는 results — [{"date":"2025-07-21T00:00:00Z","count":"4124","share":0.00017}, ...]
    rows = d.get("results") or d.get("dynamics") or d.get("items") or []
    pairs = []
    for it in rows:
        # 카운트는 protobuf int64 라 문자열로 온다
        v = it.get("count", it.get("value", it.get("count7", 0)))
        dt = it.get("date") or it.get("period") or ""
        try:
            pairs.append((str(dt), float(v)))
        except (TypeError, ValueError):
            continue
    if not pairs:
        raise RuntimeError(f"Wordstat 응답에 시계열이 없음: {str(d)[:200]}")
    pairs = pairs[-n:]
    labels = []
    for dt, _ in pairs:
        p = dt[:10].split("-")
        labels.append(f"{int(p[1])}월" if freq == "month" else f"{int(p[1])}/{int(p[2])}")
    # raw=True 면 절대 검색수를 그대로 준다.
    # 여러 키워드를 견줄 땐 각자 0~100 으로 눌러버리면 크기 비교가 사라지므로,
    # 호출한 쪽에서 다 모은 뒤 공통 최대값으로 한 번에 정규화해야 한다.
    if raw:
        return [v for _, v in pairs], labels
    top = max(v for _, v in pairs) or 1
    return [round(v / top * 100) for _, v in pairs], labels


def fetch_yandex_group(keywords, freq="week", n=52, regions=None):
    """얀덱스로 여러 키워드를 한 번에 견준다.

       얀덱스는 절대 검색수를 주므로, 구글과 달리 '누가 더 큰가'를 진짜로 비교할 수 있다.
       단 키워드마다 따로 0~100 으로 눌러버리면 그 장점이 사라진다.
       그래서 전부 원본으로 받아 두고 공통 최대값 하나로 같이 정규화한다."""
    raws, labels = [], None
    for kw in keywords:
        try:
            v, lb = fetch_yandex(kw, freq, n, raw=True, regions=regions)
        except Exception as e:
            print(f"    {kw}: 얀덱스 실패({str(e)[:80]})")
            raws.append(None); continue
        if not v:
            raws.append(None); continue
        raws.append(v)
        if labels is None:
            labels = lb
    if labels is None:
        raise RuntimeError("모든 키워드 조회 실패")
    L = min([len(labels)] + [len(v) for v in raws if v])
    labels = labels[-L:]
    top = max((max(v[-L:]) for v in raws if v), default=0) or 1
    peak = int(top)
    series = [([round(x / top * 100) for x in v[-L:]] if v else [0] * L) for v in raws]
    return series, labels, peak


def fetch_google_geos(geos, freq="week", n=52):
    """같은 대상을 나라마다 '현지 명칭 + 현지 geo'로 따로 조회.
       각국은 자체 0~100 으로 정규화되므로 국가 간 절대 비교는 불가, 추이(모양)만 비교.
       spec 에 "src":"yandex" 가 있으면 그 나라만 얀덱스 Wordstat 으로 받는다."""
    series, labels = [], None
    for spec in geos:
        if spec.get("src") == "yandex":
            try:
                s, lb = fetch_yandex(spec["kw"], freq, n, regions=spec.get("region"))
                if s:
                    series.append(s)
                    if labels is None:
                        labels = lb
                    continue
                print(f"    {spec['label']}: 얀덱스 키 없음 - 건너뜀")
            except Exception as e:
                print(f"    {spec['label']}: 얀덱스 실패({e}) - 건너뜀")
            series.append(None)
            continue
        if spec.get("src") == "naver":       # 한국은 네이버 데이터랩(국내 검색 실신호)
            try:
                nv, lb = fetch_naver([spec["kw"]], freq, n)
                if nv and nv[0]:
                    series.append(nv[0])
                    if labels is None:
                        labels = lb
                    continue
                print(f"    {spec['label']}: 네이버 값 없음 - 건너뜀")
            except Exception as e:
                print(f"    {spec['label']}: 네이버 실패({str(e)[:60]}) - 건너뜀")
            series.append(None)
            continue
        try:
            df = _google_df([spec["kw"]], spec["geo"], freq)
        except Exception as e:
            print(f"    {spec['label']}: 구글 실패({str(e)[:60]}) - 건너뜀")
            series.append(None); continue
        # 검색량이 너무 적으면 구글이 그 키워드 컬럼을 아예 빼고 준다.
        # 그대로 df[kw] 하면 KeyError 로 그룹 전체가 죽으므로 여기서 걸러낸다.
        if df is None or df.empty or spec["kw"] not in df.columns:
            print(f"    {spec['label']}: 검색량 부족 - 건너뜀")
            s = None
        else:
            if "isPartial" in df.columns:
                df = df[~df["isPartial"].astype(bool)]
            col = df[spec["kw"]]
            if freq == "month":
                col = col.resample("MS").mean()
            col = col.tail(n)
            if labels is None:
                labels = [f"{d.month}월" if freq == "month" else f"{d.month}/{d.day}"
                          for d in col.index]
            s = [round(v) for v in col.tolist()]     # 구글 원본 0~100 유지(재정규화 안 함)
        series.append(s)
    if labels is None:
        raise RuntimeError("모든 국가 조회 실패")
    # 실패(None)한 국가는 0 으로, 길이는 공통으로 맞춘다
    L = min([len(labels)] + [len(s) for s in series if s])
    labels = labels[-L:]
    series = [(s[-L:] if s else [0] * L) for s in series]
    return series, labels


def fetch_naver(keywords, freq="week", n=52):
    """네이버 데이터랩. freq = date(일)/week(주)/month(월). 최근 n구간(진행 중 구간 제외)."""
    import requests
    if not (NAVER_CLIENT_ID and NAVER_CLIENT_SECRET):
        return None, None
    # ⚠ 반드시 **KST** 의 오늘이어야 한다 (2026-09-09). 러너는 UTC 라 date.today() 가 KST 새벽엔
    #   어제 날짜다. 그러면 아래 '오늘 제외'가 **어제(KST)** 를 잘라 버려, 네이버가 전일치를
    #   줘도 축에 안 들어왔다(05시 events.yml 회차가 정확히 이 구간이다).
    end = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date()
    span = {"date": n + 5, "week": n * 7 + 14, "month": 400}.get(freq, 400)
    start = end - datetime.timedelta(days=span)
    body = {
        "startDate": start.strftime("%Y-%m-%d"),
        "endDate": end.strftime("%Y-%m-%d"),
        "timeUnit": freq,
        "keywordGroups": [{"groupName": k, "keywords": [k]} for k in keywords],
    }
    r = requests.post(
        "https://openapi.naver.com/v1/datalab/search",
        headers={"X-Naver-Client-Id": NAVER_CLIENT_ID,
                 "X-Naver-Client-Secret": NAVER_CLIENT_SECRET,
                 "Content-Type": "application/json"},
        data=json.dumps(body), timeout=20)
    r.raise_for_status()
    results = r.json()["results"]
    per_kw = [{d["period"]: d["ratio"] for d in g["data"]} for g in results]

    if freq == "month":
        # 고정 n개월 축(진행 중인 달 제외)
        first = end.replace(day=1)
        axis = []
        for i in range(n, 0, -1):
            y, m = first.year, first.month - i
            while m <= 0:
                m += 12; y -= 1
            axis.append(f"{y:04d}-{m:02d}")
        per_kw = [{k[:7]: v for k, v in m.items()} for m in per_kw]
        labels = [f"{int(p.split('-')[1])}월" for p in axis]
    else:
        # 키워드 합집합 축에서 진행 중 구간 제외 후 최근 n개
        axis = sorted({p for m in per_kw for p in m})
        today = end.strftime("%Y-%m-%d")
        if freq == "date":
            axis = [p for p in axis if p < today]                       # 오늘 제외
        else:  # week — 시작일이 최근 7일 이내면 진행 중인 주로 보고 제외
            cut = (end - datetime.timedelta(days=7)).strftime("%Y-%m-%d")
            axis = [p for p in axis if p <= cut]
        axis = axis[-n:]
        labels = [f"{int(p[5:7])}/{int(p[8:10])}" for p in axis]

    series = [[m.get(p, 0) for p in axis] for m in per_kw]
    return norm(series), labels


def load_existing():
    """index.html 에 이미 들어있는 TREND 를 읽어온다 (실패한 출처의 값을 보존하기 위함)"""
    try:
        html = open(HTML_PATH, encoding="utf-8").read()
        m = re.search(r"const TREND\s*=\s*(\{.*?\});", html, re.S)
        return json.loads(m.group(1)) if m else None
    except Exception:
        return None


def collect_alt(gname, spec, freq, n, prev_alt, have):
    """롱텀·숏텀 동시 보기용 — 그룹을 '반대 빈도'로 한 번 더 수집해 alt(완전한 그룹)로 돌려준다.
       메인 루프의 세 분기(얀덱스/국가별/일반)를 그대로 옮긴 간이판. 실패하면 None(기존 alt 보존)."""
    FREQ_KO = {"date": "일별", "week": "주별", "month": "월별"}
    tag = f"  ↳ alt {FREQ_KO.get(freq, freq)}"
    # ── 얀덱스 ──
    if "yandex" in spec:
        kws = spec["yandex"]; labs = spec.get("labels", kws)
        g = {"products": labs, "productsGoogle": labs, "freq": freq, "geo": "RU",
             "months": [], "only": "google", "srcOf": ["얀덱스"] * len(kws)}
        try:
            g["google"], g["months"], peak = fetch_yandex_group(kws, freq=freq, n=n, regions=spec.get("yregion"))
            g["naver"] = g["google"]; g["peak"] = peak; have["google"] = True
            print(f"{tag} 얀덱스 OK"); return g
        except Exception as e:
            print(f"{tag} 얀덱스 실패:", str(e)[:80]); return None
    # ── 국가별 ──
    if "geos" in spec:
        labs = [x["label"] for x in spec["geos"]]
        g = {"products": labs, "productsGoogle": labs, "freq": freq, "geo": "multi",
             "multi": True, "months": [], "only": "google",
             "srcOf": [{"yandex": "얀덱스", "naver": "네이버"}.get(x.get("src"), "구글")
                       for x in spec["geos"]]}
        try:
            g["google"], g["months"] = fetch_google_geos(spec["geos"], freq=freq, n=n)
            keep = [i for i, s in enumerate(g["google"]) if any(v > 0 for v in s)]
            if keep and len(keep) < len(g["google"]):
                g["google"] = [g["google"][i] for i in keep]
                labs = [labs[i] for i in keep]
                g["products"] = g["productsGoogle"] = labs
                g["srcOf"] = [g["srcOf"][i] for i in keep]
            g["naver"] = g["google"]; have["google"] = True
            print(f"{tag} 국가별 OK"); return g
        except Exception as e:
            print(f"{tag} 국가별 실패:", str(e)[:80]); return None
    # ── 일반(네이버/구글) ──
    kws_nv = spec.get("naver") or spec.get("google")
    kws_gg = spec.get("google") or spec.get("naver")
    spec_only = ("naver" if "google" not in spec
                 else "google" if "naver" not in spec else None)
    lab_gg = spec.get("glabels", kws_gg)
    g = {"products": kws_nv, "productsGoogle": lab_gg, "freq": freq, "months": []}
    geo = spec.get("geo", GOOGLE_GEO); g["geo"] = geo; gg_labels = None
    try:
        if "google" in spec:
            g["google"], gg_labels = fetch_google(kws_gg, geo=geo, freq=freq, n=n)
            have["google"] = True
        else:
            g["google"] = None
    except Exception as e:
        print(f"{tag} 구글 실패:", str(e)[:60]); g["google"] = None
    try:
        nv, lb = fetch_naver(kws_nv, freq=freq, n=n) if "naver" in spec else (None, None)
        if nv:
            g["naver"] = nv
            if lb: g["months"] = lb
            have["naver"] = True
        else:
            g["naver"] = None
    except Exception as e:
        print(f"{tag} 네이버 실패:", str(e)[:60]); g["naver"] = None
    if not g["months"] and gg_labels:
        g["months"] = gg_labels
    old = prev_alt or {}
    if not g["google"] and old.get("google") and old.get("productsGoogle") == lab_gg \
            and old.get("freq") == freq:
        g["google"] = old["google"]
        if not g["months"]: g["months"] = old.get("months", [])
    if not g["naver"] and old.get("naver") and old.get("products") == kws_nv \
            and old.get("freq") == freq:
        g["naver"] = old["naver"]
    if not g["google"] and not g["naver"]:
        return None
    if not g["google"]:
        g["google"] = g["naver"]; g["productsGoogle"] = kws_nv; g["only"] = "naver"
    elif not g["naver"]:
        g["naver"] = g["google"]; g["only"] = "google"
    if spec_only:
        g["only"] = spec_only
        if spec_only == "naver": g["productsGoogle"] = kws_nv
    L = min([len(g["months"] or [999])] +
            [len(s) for s in g["naver"]] + [len(s) for s in g["google"]])
    g["months"] = (g["months"] or [])[-L:]
    g["naver"] = [s[-L:] for s in g["naver"]]
    g["google"] = [s[-L:] for s in g["google"]]
    print(f"{tag} OK"); return g


def _realign(old_months, series, new_months):
    """옛 축(old_months)에 그려져 있던 계열들을 **새 축(new_months)에 날짜로 다시 붙인다.**

    보존하려던 출처(구글 429 등)의 배열을 그대로 이어 붙이면, 살아 있는 출처 기준으로
    축이 이미 전진해 있어 계열 전체가 하루씩 밀린다. 날짜를 키로 다시 맞춰야 한다.
    새 축에만 있는 날짜는 None — 화면(trendPath)이 null 에서 선을 끊어 준다.
    옛 축이 없으면 재정렬이 불가능하므로 길이만 맞춰 돌려준다(그 경우는 예전과 동일).
    """
    if not series:
        return series
    if not old_months or not new_months:
        return series
    out = []
    for row in series:
        m = {d: v for d, v in zip(old_months, row)}
        out.append([m.get(d) for d in new_months])
    return out


def main():
    groups_out = {}
    labels = month_labels(12)
    have = {"naver": False, "google": False}
    prev = load_existing()
    prev_groups = (prev or {}).get("groups", {})
    # 네이버만 갱신 모드 — 구글·얀덱스·국가별은 기존값 보존(429 없이 매일 돌려 국내 검색을 신선하게).
    NAVER_ONLY = "--naver-only" in sys.argv
    # --only=<이름조각> — 그 그룹만 새로 받고 나머지는 기존값을 그대로 옮긴다 (2026-09-21).
    # 새 그룹을 추가했을 때 19그룹 전체를 다시 받지 않고 그것만 채우려고 만들었다.
    # 얀덱스 키는 Actions secrets 에만 있어 로컬에서 못 돌린다 → ytrend.yml 이 이걸로 부른다.
    ONLY = [a.split("=", 1)[1] for a in sys.argv if a.startswith("--only=")]

    # --if-stale: 네이버 전일치가 아직 안 풀렸으면 **1요청으로 끝낸다** (2026-09-09).
    #   데이터랩은 전일치를 KST 05시엔 안 주고 오후엔 준다(실측 07:40 → 9/7 까지 · 전날 16:53 → 전일까지).
    #   그래서 events.yml(05시) 만으로는 화면이 늘 이틀 전에서 끝났다. refresh.yml 이 매 회차
    #   collector_health.trend_daily_stale() 을 보고 이 플래그로 부르는데, 19그룹을 다 받아 놓고
    #   SKIP 하면 회차마다 19요청이 헛돈다. 대표 키워드 하나로 어제 날짜가 왔는지 먼저 본다.
    if "--if-stale" in sys.argv:
        _kst = datetime.timezone(datetime.timedelta(hours=9))
        y = datetime.datetime.now(_kst).date() - datetime.timedelta(days=1)
        ylab = f"{y.month}/{y.day}"
        try:
            _, lb = fetch_naver(["리쥬란"], freq="date", n=3)
        except Exception as e:
            print("[if-stale] 네이버 탐침 실패:", str(e)[:80]); return
        last = (lb or ["-"])[-1]
        if last != ylab:
            print(f"[if-stale] 네이버 전일치({ylab}) 아직 없음 · 마지막 {last} — 이번 회차 생략")
            return
        print(f"[if-stale] 네이버 전일치({ylab}) 확인 — 일간 갱신 진행")

    FREQ_KO = {"date": "일별", "week": "주별", "month": "월별"}
    for gname, spec in GROUPS.items():
        if ONLY and not any(o in gname for o in ONLY):
            if prev_groups.get(gname):
                groups_out[gname] = prev_groups[gname]      # 손대지 않고 그대로 옮긴다
            continue
        freq = spec.get("freq", "week")
        n = spec.get("n", {"date": 30, "week": 52, "month": 12}[freq])

        # ── 얀덱스 비교 그룹 (러시아, 절대 검색수라 크기 비교 가능) ──────
        if "yandex" in spec:
            if NAVER_ONLY:                       # 얀덱스는 건드리지 않고 기존값 유지
                if prev_groups.get(gname): groups_out[gname] = prev_groups[gname]
                continue
            kws = spec["yandex"]; labs = spec.get("labels", kws)
            print(f"\n[{gname}]  얀덱스{kws}  ({FREQ_KO[freq]} {n})")
            g = {"products": labs, "productsGoogle": labs, "freq": freq,
                 "geo": "RU", "months": [], "only": "google",
                 "srcOf": ["얀덱스"] * len(kws)}
            try:
                g["google"], g["months"], peak = fetch_yandex_group(kws, freq=freq, n=n, regions=spec.get("yregion"))
                g["naver"] = g["google"]      # 렌더 호환용(화면은 only 를 보고 구글칸만 쓴다)
                g["peak"] = peak              # 100 이 실제 몇 건인지 — 각주로 띄운다
                have["google"] = True
                nz = [sum(1 for v in s if v > 0) for s in g["google"]]
                print(f"  얀덱스 OK · 0아닌값 {nz} · 최대 {peak:,}건/주")
            except Exception as e:
                print("  얀덱스 실패:", str(e)[:120])
                old = prev_groups.get(gname) or {}
                if old.get("google"):
                    g["google"] = old["google"]; g["naver"] = old["google"]
                    g["months"] = old.get("months", []); g["peak"] = old.get("peak")
                    print("  기존 값 유지")
                else:
                    print("  !! 건너뜀"); continue
            groups_out[gname] = g
            continue

        # ── 국가별 그룹 (구글만, 나라마다 현지명+현지 geo) ──────────────
        if "geos" in spec:
            if NAVER_ONLY:                       # 국가별(구글/얀덱스)은 기존값 유지
                if prev_groups.get(gname): groups_out[gname] = prev_groups[gname]
                continue
            labs = [x["label"] for x in spec["geos"]]
            print(f"\n[{gname}]  국가별 {[x['geo'] for x in spec['geos']]}  ({FREQ_KO[freq]} {n})")
            g = {"products": labs, "productsGoogle": labs, "freq": freq,
                 "geo": "multi", "multi": True, "months": [],
                 # 해외 검색이라 네이버 데이터가 없다. 예전엔 구글 값을 네이버 자리에
                 # 복사해 둬서 화면에서 '네이버'를 눌러도 구글 값이 나왔다.
                 # only 를 달아 두면 화면에서 출처 전환 버튼 자체를 감춘다.
                 "only": "google",
                 # 계열별 실제 출처 — 러시아=얀덱스, 한국=네이버. '구글'로 뭉뚱그리면 거짓말이 된다
                 "srcOf": [{"yandex": "얀덱스", "naver": "네이버"}.get(x.get("src"), "구글")
                           for x in spec["geos"]]}
            try:
                g["google"], g["months"] = fetch_google_geos(spec["geos"], freq=freq, n=n)
                # 전부 0인 국가(구글이 그 시장에 신호를 안 주는 경우 — 예: 티니핑 미국,
                # 아직 미출시인 아이온2 해외)는 화면에서 빼 준다. 나중에 신호가 생기면
                # 다음 수집에서 자동으로 다시 들어온다(자가 치유).
                keep = [i for i, s in enumerate(g["google"]) if any(v > 0 for v in s)]
                if keep and len(keep) < len(g["google"]):
                    dropped = [labs[i] for i in range(len(labs)) if i not in keep]
                    g["google"] = [g["google"][i] for i in keep]
                    labs = [labs[i] for i in keep]
                    g["products"] = g["productsGoogle"] = labs
                    g["srcOf"] = [g["srcOf"][i] for i in keep]
                    print(f"  0만 뜬 국가 제외: {dropped}")
                g["naver"] = g["google"]          # 렌더 호환용(화면은 only 를 보고 구글만 쓴다)
                have["google"] = True
                nz = [sum(1 for v in s if v > 0) for s in g["google"]]
                print(f"  국가별 OK · 0아닌값 {nz} · 출처 {g['srcOf']}")
            except Exception as e:
                print("  구글 국가별 실패:", str(e)[:80])
                old = prev_groups.get(gname, {})
                if old.get("google"):
                    g.update({k: old[k] for k in ("google", "naver", "months") if k in old})
                    print("  기존 값 유지")
                else:
                    continue
            groups_out[gname] = g
            time.sleep(6)
            continue

        # 출처를 한쪽만 쓰는 그룹이 있다.
        #   naver 키 없음  = 해외 전용(현지어 키워드)
        #   google 키 없음 = 국내 전용(구글에선 잡음만 잡히는 국내 브랜드)
        kws_nv = spec.get("naver") or spec.get("google")
        kws_gg = spec.get("google") or spec.get("naver")
        # 어느 출처가 진짜인지는 스펙이 정한다.
        # 수집 결과로 판단하면, 아래 '기존 값 유지' 폴백이 지난번에 복사해 둔
        # 가짜 구글 계열을 되살려 놓아 단일 출처인 걸 놓친다(only 가 안 붙는다).
        spec_only = ("naver" if "google" not in spec
                     else "google" if "naver" not in spec else None)
        print(f"\n[{gname}]  네이버{kws_nv}  구글{kws_gg}  ({FREQ_KO[freq]} {n})")
        # 구글 키워드가 토픽 ID(/g/...)면 그대로 찍을 수 없다 -> glabels 가 표시 이름.
        lab_gg = spec.get("glabels", kws_gg)
        g = {"products": kws_nv, "productsGoogle": lab_gg, "freq": freq, "months": []}
        geo = spec.get("geo", GOOGLE_GEO)
        g["geo"] = geo
        gg_labels = None
        try:
            # google 키가 없는 국내 전용 그룹은 구글을 조회하지 않는다.
            # 국내 브랜드를 영문·전세계로 조회하면 무관한 검색이 섞여 잡음만 남는다.
            # NAVER_ONLY 면 구글은 건드리지 않고(아래 '기존 값 유지'가 복원) 네이버만 새로 받는다.
            if "google" in spec and not NAVER_ONLY:
                g["google"], gg_labels = fetch_google(kws_gg, geo=geo, freq=freq, n=n)
                print(f"  구글 트렌드 OK (geo={geo or '전세계'})")
                have["google"] = True
            else:
                g["google"] = None
        except Exception as e:
            print("  구글 실패:", str(e)[:80])
            g["google"] = None
        try:
            # naver 키가 없는 해외 전용 그룹은 국내 검색을 조회하지 않는다.
            # 일본어·키릴 키워드를 데이터랩에 넣으면 엉뚱한 값이 잡힐 수 있다.
            nv, lb = fetch_naver(kws_nv, freq=freq, n=n) if "naver" in spec else (None, None)
            if nv:
                g["naver"] = nv
                if lb: g["months"] = lb           # 그룹 자체 축(네이버 우선)
                have["naver"] = True
                print("  네이버 데이터랩 OK")
            else:
                g["naver"] = None
                print("  네이버 키 미설정 -> 건너뜀")
        except Exception as e:
            g["naver"] = None
            print("  네이버 실패:", str(e)[:80])
        if not g["months"] and gg_labels:
            g["months"] = gg_labels               # 네이버 실패 시 구글 라벨 사용

        # 실패한 출처는 기존에 있던 값을 그대로 보존 (구글이 429로 막혀도 데이터가 사라지지 않음)
        #
        # ⚠ **날짜를 맞춰서 보존해야 한다** (2026-09-08 수정). 예전엔 옛 배열을 그대로 붙였는데,
        #    축(months)은 살아 있는 출처 기준으로 이미 하루 전진해 있어서 **보존한 계열이 통째로
        #    하루씩 밀려 그려졌다.** 실측: 9/8 --naver-only 실행에서 months 는 9/6→9/7 로 갔는데
        #    google[0] 배열은 어제와 완전히 동일했다 = 어제 9/6 값이 9/7 자리에 찍힌 것이다.
        #    주 1회 전체수집이 바로잡아 주지만 그 사이 최대 6일까지 어긋난다.
        #    구글이 429 로 막히는 날도 같은 일이 벌어졌다 — '보존'이 아니라 '왜곡'이었다.
        #    이제 옛 (months, 계열) 을 날짜→값 맵으로 바꿔 **새 축에 다시 정렬**한다.
        #    새 축에만 있는 날짜는 None 이고, 화면의 trendPath 가 null 에서 선을 끊어
        #    '그날은 그 출처 값이 없다'로 정직하게 보인다.
        old = prev_groups.get(gname, {})
        if not g["google"] and old.get("google") and old.get("productsGoogle") == lab_gg \
                and old.get("freq") == freq:
            g["google"] = _realign(old.get("months"), old["google"], g["months"])
            if not g["months"]: g["months"] = old.get("months", [])
            print("  구글: 기존 값 유지(축 재정렬)")
        if not g["naver"] and old.get("naver") and old.get("products") == kws_nv \
                and old.get("freq") == freq:
            g["naver"] = _realign(old.get("months"), old["naver"], g["months"])
            print("  네이버: 기존 값 유지(축 재정렬)")

        if not g["google"] and not g["naver"]:
            print("  !! 이 그룹 수집 실패 & 기존 값 없음 -> 건너뜀")
            continue
        # 한쪽 출처가 없으면 다른 쪽 값으로 채우되, 어느 쪽이 진짜인지 only 에 남긴다.
        # 그래야 화면에서 없는 출처 버튼을 눌러 같은 그래프를 보는 일이 없다.
        if not g["google"]:
            g["google"] = g["naver"]
            g["productsGoogle"] = kws_nv
            g["only"] = "naver"
        elif not g["naver"]:
            g["naver"] = g["google"]
            g["only"] = "google"
        if spec_only:
            g["only"] = spec_only          # 스펙이 단일 출처면 그게 최종
            if spec_only == "naver":
                g["productsGoogle"] = kws_nv

        # 축 길이 정합 — 출처마다 길이가 다르면 뒤에서 잘라 공통 길이로 맞춘다
        L = min([len(g["months"] or [999])] +
                [len(s) for s in g["naver"]] + [len(s) for s in g["google"]])
        g["months"] = (g["months"] or [])[-L:]
        g["naver"] = [s[-L:] for s in g["naver"]]
        g["google"] = [s[-L:] for s in g["google"]]

        if NAVER_ONLY and prev_groups.get(gname, {}).get("alt"):
            g["alt"] = prev_groups[gname]["alt"]     # alt(반대 빈도)는 주간 전체수집에 맡기고 보존
        groups_out[gname] = g
        if not NAVER_ONLY:
            time.sleep(6)      # 그룹 간 간격 — 구글 rate limit 완화

    # ── 2차 패스: 롱텀·숏텀 동시 보기 — 각 그룹을 반대 빈도로 한 번 더 수집해 alt 로 붙인다.
    #    (일별↔주별. 월별 그룹은 대상 아님) 실패하면 기존 alt 를 보존한다.
    #    NAVER_ONLY(빠른 일간 갱신)에선 alt(구글 포함)를 건드리지 않는다 — 주간 전체수집에 맡김.
    for gname, spec in ([] if NAVER_ONLY else GROUPS.items()):
        if ONLY and not any(o in gname for o in ONLY):
            continue
        g = groups_out.get(gname)
        if not g:
            continue
        pf = g.get("freq")
        if pf not in ("date", "week"):
            continue
        af = "week" if pf == "date" else "date"
        an = spec.get("n_" + af, {"date": DAILY_N, "week": 52}[af])   # 일별 alt 도 90일
        prev_alt = (prev_groups.get(gname) or {}).get("alt")
        try:
            alt = collect_alt(gname, spec, af, an, prev_alt, have)
        except Exception as e:
            print(f"  [{gname}] alt 실패:", str(e)[:80]); alt = None
        if alt is None:
            alt = prev_alt          # 실패 시 지난 alt 유지
        if alt:
            alt.pop("alt", None)
            g["alt"] = alt
        time.sleep(6)

    if not groups_out:
        print("\n수집된 그룹이 없습니다. index.html 은 그대로 둡니다.")
        return

    # 수집 시각 — 다른 데이터(시세·뉴스·수출·영화)엔 다 있는데 트렌드에만 없었다.
    # 검색 트렌드는 주 1회라 화면에서 '언제 것인지'를 모르면 판단이 어긋난다.
    # 비교(아래 SKIP 판정)에는 넣지 않는다 — 시각만 바뀐 걸로 매주 커밋이 생긴다.
    _now = datetime.datetime.now(
        datetime.timezone(datetime.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M")
    # 소스별 갱신 시각 — 네이버는 매일(--naver-only 포함 모든 실행) 새로 받고,
    # 구글·얀덱스·국가별은 전체 실행(주 1회)에만 받는다. 화면에서 계열마다 신선도를 따로 보여준다.
    _prev = prev or {}
    _asOfFull = _prev.get("asOfFull") if (NAVER_ONLY or ONLY) else _now
    if not _asOfFull:
        _asOfFull = _prev.get("asOf")           # 예전 블록 하위호환
    # ONLY 는 한 그룹만 받으므로 네이버 시각도 이전 것을 유지한다(안 그러면 국내 계열이 신선해 보인다)
    _asOfNaver = (_prev.get("asOfNaver") or _prev.get("asOf") or _now) if ONLY else _now
    trend = {"asOf": _now, "asOfNaver": _asOfNaver, "asOfFull": _asOfFull,
             "months": labels, "colors": COLORS,
             "sources": have, "groups": groups_out}

    # 값이 그대로면 파일을 건드리지 않는다 (불필요한 커밋·배포 방지).
    # 다만 asOf 가 아직 없으면(이 항목을 넣기 전에 쓰인 블록) 한 번은 써 준다 —
    # 안 그러면 값이 바뀔 때까지 화면에 갱신 시각이 영영 안 뜬다.
    same = (prev is not None and prev.get("groups") == groups_out
            and prev.get("months") == labels)
    if same and prev.get("asOf"):
        print("\n[SKIP] 트렌드 변동 없음 - index.html 그대로 둠")
        return
    if same:
        # 값은 그대로이므로 시각은 '이번에 확인한 때'가 아니라 그대로 두는 게 맞지만,
        # 이전 값이 없으니 지금을 기준으로 적는다. 다음부터는 값이 바뀔 때만 갱신된다.
        print("\n[INFO] 값은 그대로 · 갱신 시각(asOf)만 채워 넣음")

    js = "const TREND = " + json.dumps(trend, ensure_ascii=False) + ";"
    html = open(HTML_PATH, encoding="utf-8").read()
    new, n = re.subn(r"const TREND\s*=\s*\{.*?\};", js, html, count=1, flags=re.S)
    if not n:
        print("\n[!] TREND 블록을 찾지 못했습니다. 아래를 직접 붙여넣으세요:\n")
        print(js)
        return
    open(HTML_PATH, "w", encoding="utf-8").write(new)
    print(f"\n[OK] index.html 갱신 완료 - 그룹 {len(groups_out)}개 "
          f"(네이버 {'O' if have['naver'] else 'X'} / 구글 {'O' if have['google'] else 'X'})")


if __name__ == "__main__":
    main()
