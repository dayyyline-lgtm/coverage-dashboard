# -*- coding: utf-8 -*-
"""수집 건강검진 — 막히거나 굳으면 별도 텔레그램 메시지로 알린다.

왜 별도인가
  데일리 레터에 섞으면 '오늘도 왔네' 하고 지나친다. 장애는 레터와 무관하게,
  문제가 생겼을 때만, 눈에 띄게 따로 와야 한다. 정상일 땐 아무것도 안 보낸다.

무엇을 보나
  1) 신선도 — 각 데이터 블록의 asOf 가 기대 주기를 넘겼는가
  2) 차단   — 수집기가 남긴 health.json 의 403/429/캡차/타임아웃 기록
  둘 다 '문제 -> 알림 1회', '계속 문제 -> 6시간마다 재알림', '해결 -> 복구 알림 1회'.
  상태는 watchdog_state.json 에 남긴다(그게 없으면 매 실행마다 같은 걸 또 쏜다).

  python watchdog.py            # 점검 후 필요할 때만 발송
  python watchdog.py --dry-run  # 발송 없이 판정만
"""
import json, os, re, sys, datetime

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import telegram_send

HTML = "public/index.html"
STATE = "watchdog_state.json"
HEALTH = "health.json"
KST = datetime.timezone(datetime.timedelta(hours=9))
RENOTIFY_H = 24          # 같은 문제를 다시 알리기까지 (하루 한 번으로 묶는다)
NAG_DAYS = 3             # 사흘 매일 알린 뒤에는 한 주에 한 번만 — 매일 같은 알림은 새 고장을 묻는다(2026-12-16)

# 문제가 이 시간 이상 이어져야 알린다.
#   네이버가 잠깐 흔들리는 건 늘 있는 일이라, 즉시 쏘면 하루 몇 통씩 오고
#   그러면 진짜 고장 났을 때 무시하게 된다. 다음 날 아침에도 여전히 깨져
#   있는 것만 알린다 — 그 사이 스스로 풀리면 아무 일도 없었던 게 된다.
PERSIST_H = 12
DASH = '<a href="https://coverage-dashboard.pages.dev">📊 대시보드 열기</a>'

# 블록별 허용 지연(시간). 주기가 느린 것은 넉넉하게 준다.
#   장이 안 열리는 주말엔 시세가 안 바뀌므로 LIVE 는 주말 보정을 따로 한다.
LIMITS = {
    # 영화(MOVIE·MOVIE_SCREENS)는 2026-09-21 수집을 멈췄다 — 여기서 빼지 않으면
    # 멈춘 그날부터 매일 '고장났다'고 알린다. 되살릴 땐 이 두 줄부터 되돌릴 것.
    #   "MOVIE_SCREENS": ("스크린·예매", 8),
    #   "MOVIE":         ("영화 예매·박스오피스", 10),
    "LIVE":          ("시세·컨센", 30),
    "NEWS":          ("종목 뉴스", 30),
    "TREND":         ("검색 트렌드", 200),      # 주 1회 전체수집
    "TRADE":         ("수출입(관세청)", 24 * 40),  # 월 1회 갱신
    "C2MODEL":       ("컴투스 모델 재료", 24 * 40),  # 분기 실적 + 월별 검색이라 한 달에 한 번 움직인다
    "ISM":           ("종목별 분기 손익 재료(DART)", 24 * 130),
    "CASINO":        ("카지노 월간 실적(DART)", 24 * 40),       # 매달 1~2일 지난달 — 한 달 + 연휴 여유
    "GRANK":         ("게임 매출순위(gamerscroll)", 48),
    "STEAMM":        ("Steam 월별 동접(SteamCharts)", 24 * 40),  # 달이 바뀔 때만 바뀐다
    "TOURS":         ("K-pop 투어 일정·매출", 24 * 30),  # 투어 매출 보고·일정이 바뀔 때만 바뀐다
    "ISMSRCH":       ("네이버 월별 검색(손익 모델)", 24 * 40),  # 달이 바뀔 때만 바뀐다
    "ISMKP":         ("Keepa 지누스(손익 모델 · 크롬 수동)", 24 * 45),  # 사람 크롬 Keepa 세션 — 한 달 반이면 다시 받으라고 알린다
    "ECOS":          ("소매업태별 판매액지수(ECOS)", 24 * 45),
    "FREIGHT":       ("유럽 운송비(경유가 주간·WCI 주간)", 24 * 10),   # 경유가는 매주 월요일 가격이 목요일쯤 · WCI 목요일 — 열흘이면 한 주 빠진 것
    # 2026-11-03 국내 자동 연동 3종 — 쇼핑인사이트는 2026-12-23 접었다(네이버가 옛 앱에 권한을 안 준다).
    "KOSIS":         ("통계청 온라인쇼핑 거래액(KOSIS)", 24 * 45),   # 익월 초 공표 — 한 달 반
    "SEOULSALES":    ("서울 상권 카드 추정매출", 24 * 130),    # 분기 — 다음 분기 셋째 달쯤 공개  # 익월 말 공표 — 한 달 반  # 새 보고서가 나올 때만 바뀐다(3Q 11월 → 사업보고서 3월 간격이 가장 길다)
    "RETAIL":        ("산업부 유통업체 매출동향(자동 수집)", 24 * 45),  # 익월 말 수요일 보도 · retail.yml 이 PDF 를 읽어 넣는다 — 한 달 반
    "DWMODEL":       ("대원미디어 모델 재료", 24 * 130),  # 분기 보고서가 나올 때만 바뀐다(11월 → 3월 사업보고서 간격이 가장 길다)
    "KGMODEL":       ("카카오게임즈 모델 재료", 24 * 130),
    "DYMODEL":       ("디어유 모델 재료(+버블 앱 순위)", 96),   # 앱 순위가 평일 05시마다 바뀐다 — 금 05시 → 월 05시 = 72시간
    "CONSHIST":      ("컨센 기록", 24 * 6),   # 컨센 수집 회차(그날 첫 회차 · 16·18시)마다 — 연휴 대비 넉넉히  # 대원미디어와 같다 — 분기 보고서가 나올 때만 바뀐다
    # 아래는 감시 밖이었다 — 며칠 멈춰 있어도 아무도 몰랐다.
    # PC 트래커(2026-10-18 부터 메시지 없이 상품 페이지 측정만 · 미국 세부 카테고리 추정 매출의 환산표 재료).
    # 환산표는 8주치를 모아 맞추므로 며칠 빠져도 상관없다 — 일주일 통째로 멈췄을 때만 알린다.
    "AMAZON":        ("아마존 트래커(매출 환산 재료)", 24 * 7),
    "CIRCLE":        ("써클차트 앨범", 24 * 9),  # 주간 차트라 넉넉하게
    "SPOTIFY":       ("Spotify 아티스트", 48),
    "STEAM":         ("Steam 동접", 48),
    "DEPTFRN":       ("백화점 외국인 노출도(데이터랩 월간)", 24 * 45),   # 2026-11-25 · 전월치가 다음 달 하순쯤 데이터랩에 뜬다(10월치 11/25 확인) — 한 달 반
    "LOCKUP":        ("락업 해제 일정(DART)", 24 * 4),   # 2026-12-11 · 평일 05시 events.yml 이 날마다 asOf 를 새로 쓴다(바뀐 게 없어도 날짜가 바뀌면) — 주말·연휴 포함 나흘
    "DEPTSHR":       ("백화점 외국인 매출 비중 추정(데이터랩 월간)", 24 * 45),   # 2026-12-11 · DEPTFRN 과 같은 원천 · 카드 새 달·지수 새 달 중 하나가 뜨면 바뀐다
    "SPOP":          ("서울 생활인구(단기체류 외국인 · 월간)", 24 * 60),   # 2026-11-27 · 전월분이 다음 달 하순(10월분 11/26) — 두 달
    "TOURISM":       ("방한 관광객", 24 * 35),   # 월간 통계 — 관광공사가 전월치를 그달 말에 낸다(9월치 10/31) · 10일이면 매달 3주씩 거짓 지연(2026-11-17)
    "SHOP":          ("해외 쇼핑 수요", 24 * 10),
    "CHZZK":         ("치지직 시청자", 30),
    "SOOP":          ("SOOP 시청자", 30),
    "TOPTOON":       ("탑툰챗 대화수", 30),   # 아침 수집에서 하루 1회
    "AICHAT":        ("AI챗 앱순위", 30),     # 아침 수집에서 하루 1회
    "GAMEMONEY":     ("게임머니 시세", 30),    # 아침 수집에서 하루 1회 (아이템매니아)
    # GAMEBIT(쌀먹 거래대금)은 2026-12-23 수집을 멈췄다 — 사이트가 시세를 암호화하고 자동 수집을 막음(403).
    "DCGALL":        ("디시 글수", 30),        # 아침 수집에서 하루 1회
    "APPRANK":       ("앱스토어 게임순위", 30),
    "STORERANK":     ("스토어 판매·예약 순위", 30),   # 아침 수집에서 하루 1회 (PS·Steam·MS 스토어)
    "TWITCH":        ("트위치 시청자", 30),
    # 스냅샷 소스라 값이 안 바뀌면 파일을 안 건드린다 → asOf 도 안 움직인다.
    # 새벽에 순위가 굳는 날이 있어 시세(30h)보다 넉넉히 잡는다.
    "BUZZ":          ("지금 화제(구글·네이트·나무위키·디시)", 40),
    "BEAUTY":        ("올리브영 베스트", 40),   # 아침 수집에서 하루 1회
    "JOBS":          ("채용 공고", 40),        # 아침 수집에서 하루 1회 (사람인)
    "KTG":           ("KT&G 유라시아", 40),    # 아침 수집에서 하루 1회 (관세청·Elitalco·Kaspi·hh.kz)
    "QOO10":         ("Qoo10 JP 뷰티", 40),
    "DAISO":         ("다이소몰 누적 주문", 40),   # 이 PC(KrCollect)에서 하루 4회 (2026-11-17)    # 아침 수집에서 하루 1회 (2026-09-24)
    # 미국 B/L 선적 — 월별 자료라 한 달에 한 번이면 된다. 러너는 403 · 사이트가 로그인을 요구한다(2026-12-23) → 사람이 로그인해 줘야 받는다. 45일.
    "BL":            ("미국 B/L 선적(ImportYeti · 로그인 필요)", 24 * 45),
    # 극장가(치이카와+흥행작 · 2026-09-26) — 예매가 매시간 바뀐다. 블록의 until(추적 기한)이 지나면 아래에서 건너뛴다.
    "BOXOFFICE":     ("극장가 흥행(KOBIS)", 30),
    # 한투 김명주 텔레그램 아마존 Top100(2026-09-29) — asOf 는 수집 시각이 아니라 **마지막 글 날짜**다.
    # 평일 아침에만 올라오고 주말·연휴(추석 9/24~26 → 9/23 다음이 9/27)엔 빈다. 4일 연휴까지 조용하게 5일.
    "KMJAMZ":        ("한투 아마존 Top100(텔레그램)", 24 * 5),
    # 아마존 미국 세부 카테고리 Top100(2026-10-09) — 사용자 PC 크롬 예약 작업이 하루 두 번 받는다. PC 가 꺼진 날은 빈다 → 이틀.
    # 2026-12-16~ PC(KrCollect)가 하루 세 조각씩 받아 이틀에 한 바퀴 — 한 바퀴 거르는 날까지 나흘.
    "AMZSUB":        ("아마존 세부 카테고리(PC · 이틀에 한 바퀴)", 96),
    # 아마존 7개국 뷰티 Top100(2026-10-18 · subcat/lists.js) — 같은 아침 예약 작업이 받는다. PC 트래커(AMAZON)를 대신한다.
    "AMZL":          ("아마존 7개국 Top100(PC 트래커로 채움 · 2026-12-13~)", 48),
    # K뷰티 채널 모델(2026-10-20 · Keepa 브랜드 전 ASIN · 8개국) — 주 1회(월요일 아침 크롬 사슬). asOf = 마지막 Keepa 회차 날짜.
    "KBCH":          ("K뷰티 채널(Keepa 주 1회)", 24 * 8),
    # K뷰티 브랜드 국면 지도(2026-10-21 · Keepa Product Finder 웹 · 미국 32개 브랜드) — 월 1회 크롬 세션. asOf = 수집 날짜.
    "KBPH":          ("K뷰티 국면 지도(Keepa 주 1회 · 월요일)", 24 * 9),
    # 호텔 ADR 추적(2026-10-29 · hotel_adr/build.py) — 리츠 IR·회사 IR 은 손으로, Google 호텔 선행 판매가는 아침 크롬 사슬이 매일 더한다.
    # asOf 는 블록이 바뀔 때만 움직인다 → 일주일 통째로 OTA 가 안 쌓였을 때만 알린다.
    "ADR":           ("호텔 ADR(Google 호텔 아침 크롬)", 24 * 7),
}


# ── 달마다 나오는 통계: 'asOf 가 며칠 묵었나'가 아니라 **'나왔어야 할 달이 들어왔나'**로 본다 (2026-12-16)
#   수출입은 한도가 40일이라 11월 확정치가 엿새 빠져도 조용했다. 여기 숫자 = 그 달이 끝난 뒤 며칠이면 들어와 있어야 하나.
MONTH_DUE = {
    "TRADE":   ("관세청 수출입 확정치", 18),
    "CASINO":  ("카지노 월 공시", 12),
    "RETAIL":  ("산업부 유통업체 매출동향", 33),
    "ECOS":    ("한은 소매업태 판매지수", 38),
    "TOURISM": ("방한 관광객", 36),
    "DEPTFRN": ("백화점 외국인 노출도", 36),
    "SPOP":    ("서울 생활인구(외국인)", 40),
}
# ── 블록 안의 일부만 멈춘 것. 블록 asOf 는 다른 조각이 새로 찍어 줘서 겉으로는 멀쩡해 보인다.
#   등록하지 않아도 gap_scan() 이 스스로 찾는다(나무위키가 9/18 에 멈춘 것을 석 달 몰랐다 · 2026-12-16).
#   여기는 '멈춘 게 정상'이라 빼는 목록이다 — 정규식, 이유를 같이 적을 것.
GAP_SKIP = [
    r"^GAMEBIT\b",                                   # 2026-12-23 사이트가 자동 수집을 막아 멈춤
    r"^(MOVIE|MOVIE_SCREENS)\b",                      # 하츄핑 — 2026-09-21 수집을 일부러 멈춤
    r"^(DART_EVENTS|PRELIM|PICK_HISTORY|PORTFOLIO|LOCKUP|TOURS|CONSHIST|REVISION|SAMLIP)\b",   # 사건·공시가 있을 때만 생기는 날짜
    r"^LIVE\.(researches|consSnap)", r"^SPOTIFY\..*release", r"^TOPTOON\..*price",   # 리포트·신보·가격 변경일
    r"^BOXOFFICE\.(comps|seats|seatPlan|ref|films)",  # 비교작 기록 · 좌석은 개봉 6주까지만
    r"^SHOP\..*wb",                                   # 와일드베리즈 — 봇 차단으로 2026-09-21 중단(화면에 표시)
    r"^KBPH\..*(bx|top\.since|\.tg)", r"^KBCH\.kp\.h30",   # 바이박스 억제 시작일 · 상품 등록일
    r"^KGMODEL\.rk",                                  # 게임 순위 — 200위 밖이면 날짜가 안 생긴다
    r"^FREIGHT\.man", r"^ADR\.(br|bu|reit)",          # 손으로 넣는 자료(아래 MANUAL 이 따로 본다)
]
# ── 사람이 손으로 넣는 자료 — 한도(일)를 넘기면 '다시 넣을 때'라고 알린다. (블록, 경로, 이름, 한도)
MANUAL = [
    ("FREIGHT", ("man", "kcci", "w"), "KCCI 해상운임(손 입력)", 45),
    ("FREIGHT", ("man", "fr", "m"), "프랑스 트럭운임(손 입력)", 100),
    ("FREIGHT", ("man", "timocom", "m"), "TIMOCOM 화물 비중(손 입력)", 100),
    ("FREIGHT", ("man", "store", "rent", "h"), "유럽 창고 임대료(손 입력 · 분기)", 170),
]


def _day(v):
    """'2026-12-15' · '20261215' · '2026-12-15 08:30 KST' → date. 아니면 None."""
    if not isinstance(v, str) or len(v) > 22:
        return None
    m = re.match(r"^(20\d\d)-(\d\d)-(\d\d)(?:\D|$)", v) or re.match(r"^(20[2-3]\d)(\d\d)(\d\d)$", v)
    try:
        return datetime.date(*map(int, m.groups())) if m else None
    except ValueError:
        return None


def _ym(v):
    """'202611' · '2026-11' · '26.11' · '2026-11-03' → (2026, 11)"""
    m = isinstance(v, str) and (re.match(r"^(20\d\d)[-.]?(0[1-9]|1[0-2])(?:\D.*)?$", v) or re.match(r"^(2\d)\.(0[1-9]|1[0-2])$", v))
    return (int(m.group(1)) % 100 + 2000, int(m.group(2))) if m else None


def consts(html):
    """index.html 의 JSON 상수 전부 {이름: 값}. JSON 이 아닌 것(주석 든 상수)은 건너뛴다."""
    out = {}
    for m in re.finditer(r"^const ([A-Z][A-Z0-9_]*)\s*=\s*([\[{].*[\]}])\s*;?\s*$", html, re.M):
        try:
            out[m.group(1)] = json.loads(m.group(2))
        except ValueError:
            pass
    return out


def last_month(key, d):
    """그 블록에 **값이 실제로 든** 마지막 달. 달 칸만 있고 값이 비면(관세청 공표 전) 안 친다."""
    if key == "TRADE":
        it = (d.get("items") or [{}])[0]
        e = ((it.get("byCountry") or [{}])[0]).get("exp") or []
        ms = [m for m, v in zip(d.get("months") or [], e) if v is not None]
        return _ym(ms[-1]) if ms else None
    if key == "RETAIL":
        return _ym(d.get("latest"))
    if key in ("TOURISM", "DEPTFRN", "SPOP"):
        return _ym((d.get("months") or [""])[-1])
    if key == "ECOS":                                 # 같은 블록의 소비자물가는 한 달 빨라 따로 — 백화점 지수만 본다
        ms = [k for k, v in (((d.get("s") or {}).get("I74B") or {}).get("v") or {}).items() if v is not None]
        return _ym(max(ms)) if ms else None
    best = None                                       # CASINO: 안쪽 어디든 달 키 중 가장 늦은 것
    def walk(o):
        nonlocal best
        for k, v in (o.items() if isinstance(o, dict) else []):
            y = _ym(k)
            if y and v is not None:
                best = max(best or y, y)
            walk(v)
    walk({k: v for k, v in d.items() if k != "asOf"})
    return best


def month_due(C, now):
    bad = []
    for key, (label, lag) in MONTH_DUE.items():
        if key not in C:
            continue
        ref = (now - datetime.timedelta(days=lag)).date().replace(day=1) - datetime.timedelta(days=1)
        want, got = (ref.year, ref.month), last_month(key, C[key])
        if got and got < want:
            bad.append((key, label, want, got))
    return bad


def gap_scan(C, now):
    """날짜가 붙은 계열을 전부 훑어 **자기 평소 간격보다 오래 빈 것**을 찾는다 — 등록이 필요 없다.
       묶음(여러 종목·여러 갤) 안에서는 가장 늦은 날만 본다: 하나가 빠지는 건 흔한 일이고, 다 같이 멈추는 게 고장이다."""
    today = now.date()
    found = {}
    def walk(o, p):
        if isinstance(o, dict):
            # 종목·영화·브랜드로 갈린 사전 = 한 묶음(맨 위는 이름이 곧 뜻이라 안 묶는다)
            many = "." in p and len(o) > 1 and (len(o) >= 15 or any(not k.isascii() for k in o)) or any(not k.isascii() for k in o)
            for k, v in o.items():
                d = _day(k)
                if d:
                    if v not in (None, [], {}):
                        found.setdefault(p + ".날짜", set()).add(d)
                else:
                    walk(v, p + (".*" if many else "." + k))
        elif isinstance(o, list):
            for v in o:
                if isinstance(v, str):
                    d = _day(v)
                    if d:
                        found.setdefault(p + "[]", set()).add(d)
                elif isinstance(v, (dict, list)):
                    walk(v, p + "[]")
        else:
            d = _day(o)
            if d:
                found.setdefault(p, set()).add(d)
    for name, v in C.items():
        walk(v, name)
    bad = []
    # 조각마다 찍는 수집 시각(asOf)이 3주 넘게 묵은 것 — 쌓인 날이 적어 간격을 못 재는 조각까지 잡는다(나무위키가 그랬다)
    for p, ds in sorted(found.items()):
        if p.count(".") >= 2 and p.endswith(".asOf") and not any(re.search(x, p) for x in GAP_SKIP):
            age = (today - max(ds)).days
            if age > 21 and C.get(p.split(".")[0], {}).get("asOf", "")[:10] != max(ds).isoformat():
                bad.append((p, max(ds), age, 1))
    for p, ds in sorted(found.items()):
        if any(re.search(x, p) for x in GAP_SKIP):
            continue
        ds = sorted(x for x in ds if x <= today + datetime.timedelta(days=1))[-13:]
        if len(ds) < 8:
            continue
        gaps = sorted((b - a).days for a, b in zip(ds, ds[1:]))
        med, age = gaps[len(gaps) // 2], (today - ds[-1]).days
        if med <= 31 and age > max(5, 4 * med + 3):
            bad.append((p, ds[-1], age, med))
    return bad


def manual_stale(C, now):
    bad = []
    for key, path, label, lim in MANUAL:
        o = C.get(key)
        for k in path:
            o = (o or {}).get(k) if isinstance(o, dict) else None
        last = max((x[0] for x in (o or []) if isinstance(x, list) and x and isinstance(x[0], str)), default="")
        d, y = _day(last), _ym(last)
        if not d and y:
            d = datetime.date(y[0] + y[1] // 12, y[1] % 12 + 1, 1) - datetime.timedelta(days=1)
        if d and (now.date() - d).days > lim:
            bad.append((key, label, last, (now.date() - d).days))
    return bad


def prelim_due(now):
    """수출 잠정치(빅파이낸스 · 크롬 예약 작업)가 회차 날인데 아직 안 들어왔나 — 기간 이름 또는 None (2026-12-24)
       수집하는 PC 엔 텔레그램 토큰이 없고, PC·크롬이 꺼져 있으면 그쪽에선 알릴 수도 없다 → 여기(GitHub)서 본다.
       1·2일 = 지난달 완월 · 11~13일 = 1~10일 · 21~23일 = 1~20일. 첫 회차(11:13)가 끝났을 13시부터."""
    if now.hour < 13:
        return None
    try:
        import prelim_epic
        msg, call = prelim_epic.plan(now.date())
    except Exception as e:
        print("[watchdog] 잠정치 확인 못 함:", e)
        return None
    return msg[3:].split(" · ")[0] if call else None


def parse_ts(s):
    # 수집기마다 "2026-08-05 16:29" 과 "2026-08-04 06:25 KST" 가 섞여 있다.
    s = (s or "").replace("KST", "").strip()
    for f in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(s, f).replace(tzinfo=KST)
        except ValueError:
            pass
    return None


def freshness(html, now):
    """[(키, 라벨, 지연시간, 한도)] — 한도를 넘긴 것만."""
    bad = []
    for key, (label, limit_h) in LIMITS.items():
        # 상수마다 `= {"asOf": "..."` 와 `={"asOf":"..."` 가 섞여 있어서
        # 예전 정규식은 AMAZON·SPOTIFY·STEAM 등을 통째로 놓치고 있었다.
        m = re.search(r'const %s\s*=\s*\{\s*"asOf"\s*:\s*"([^"]+)"' % key, html)
        if not m:
            # asOf 를 맨 끝에 쓰는 수집기도 있다(QOO10) — 첫 키만 보던 탓에 9/24 신설 이후 한 번도 감시되지 않았다(2026-10-04).
            ln = re.search(r'^const %s\s*=.*$' % key, html, re.M)
            m = ln and re.search(r'"asOf"\s*:\s*"([^"]+)"\s*\}\s*;?\s*$', ln.group(0))
        if not m:
            continue
        ts = parse_ts(m.group(1))
        if not ts:
            continue
        # 추적 기한이 있는 블록(asOf 바로 뒤 "until")은 기한이 지나면 판정하지 않는다 —
        # 끝난 영화를 매일 '고장'으로 알리지 않게(하츄핑 MOVIE 는 이걸 몰라 LIMITS 에서 손으로 뺐다).
        u = re.search(r'const %s\s*=\s*\{\s*"asOf"\s*:\s*"[^"]*"\s*,\s*"until"\s*:\s*"([^"]+)"' % key, html)
        if u and now.strftime("%Y-%m-%d") > u.group(1):
            continue
        age = (now - ts).total_seconds() / 3600
        lim = limit_h
        # 주말엔 장이 안 서니 시세는 늦어도 정상 — 월요일 아침까지 봐준다
        if key == "LIVE" and now.weekday() >= 5:
            lim = max(lim, 72)
        if age > lim:
            bad.append((key, label, age, lim))
    # Steam 리뷰는 블록 asOf 와 따로 본다 — 동접만 들어와도 asOf 가 새로워져서, 리뷰 경로가 홈으로 302 를 주며
    # 10/22 에 멈춘 것을 사흘 동안 아무도 몰랐다(2026-10-25). 리뷰 행의 d 는 UTC 날짜라 그날 자정부터 센다.
    ln = re.search(r'^const STEAM\s*=\s*(\{.*\});?\s*$', html, re.M)
    try:
        last = max(((g.get("reviews") or [{}])[-1].get("d") or "") for g in json.loads(ln.group(1)).get("games", []))
    except Exception:
        last = ""
    ts = parse_ts(last)
    if ts and (now - ts).total_seconds() / 3600 > STEAM_RV_H:
        bad.append(("STEAM_RV", "Steam 리뷰", (now - ts).total_seconds() / 3600, STEAM_RV_H))
    # 호텔 KAYAK 월별 검색가도 블록(ADR) asOf 와 따로 본다 — Google 호텔이 매일 asOf 를 새로 찍어서 KAYAK 이 멈춰도 안 보인다(2026-10-29).
    ln = re.search(r'^const ADR\s*=\s*(\{.*\});?\s*$', html, re.M)
    try:
        last = (json.loads(ln.group(1)).get("kayak") or {}).get("asOf") or ""
    except Exception:
        last = ""
    ts = parse_ts(last)
    if ts and (now - ts).total_seconds() / 3600 > KAYAK_H:
        bad.append(("ADR_KAYAK", "호텔 KAYAK 월별 검색가(주 1회 크롬)", (now - ts).total_seconds() / 3600, KAYAK_H))
    return bad


# 리뷰는 하루 한 번(KST 09시 뒤) 최근 30일을 통째로 다시 받는다 — 하루 빠져도 다음 날 메워지므로 사흘.
STEAM_RV_H = 72
# KAYAK 은 주 1회(아침 크롬 8번) — 한 주 빠져도 다음 주가 메운다. 두 주 넘게 비면 알린다.
KAYAK_H = 24 * 16


# 데일리 레터가 마지막으로 나간 뒤 이만큼 지나면 알린다.
#   레터는 매일 아침 06시경 나가므로, 보내기 직전(어제 것 기준 ~30시간)에도 안 울리게
#   여유를 둔다. 40시간이면 '이틀째 안 왔다' 만 잡힌다.
LETTER_LIMIT_H = 40
SENT_PATH = "digest_sent.json"


def letter_gap(now):
    """데일리 레터가 끊겼는가 — (지난 시간, 마지막 발송일) 또는 None.

    왜 여기서 보나
      alert.yml 은 워크플로가 '실패'해야 알린다. 그런데 2026-08-08~09 의 사고는
      **letter.yml 이 아예 한 번도 안 돈 것**이라 그 그물에 안 걸렸다(실행 0건).
      안 도는 것은 실패가 아니어서, 이틀 동안 아무도 몰랐다.
      watchdog 은 refresh.yml 에 얹혀 매시간 도니까 레터 경로가 통째로 죽어도 살아 있다.
      **'무엇이 실패했나'가 아니라 '와야 할 것이 왔나'를 보는 눈이 하나는 있어야 한다.**
    """
    if not os.path.exists(SENT_PATH):
        return None
    try:
        d = json.load(open(SENT_PATH, encoding="utf-8")) or {}
    except Exception:
        return None
    ts = parse_ts(d.get("date") or "")      # 날짜만 있다 → 그 날 자정(KST)
    if not ts:
        return None
    age = (now - ts).total_seconds() / 3600
    return (age, d.get("date")) if age > LETTER_LIMIT_H else None


def blocks():
    """수집기가 남긴 차단·오류 기록. {소스: {"msg":..., "t":...}}"""
    if not os.path.exists(HEALTH):
        return {}
    try:
        d = json.load(open(HEALTH, encoding="utf-8"))
    except Exception:
        return {}
    now = datetime.datetime.now(KST)
    out = {}
    for k, v in (d or {}).items():
        ts = parse_ts((v or {}).get("t") or "")
        # 예전엔 12시간 지난 기록을 버렸다. 그런데 PERSIST_H 도 12시간이라 **하루 한 번 도는 수집의 실패는
        #   알림 조건을 채우기 직전에 늘 사라졌다** — 쇼핑인사이트가 11/3 부터 매일 실패했는데 한 번도 안 울렸다(2026-12-16).
        #   runstep 이 성공하면 기록을 지우므로, 남아 있다는 것 자체가 '그 뒤로 성공한 적이 없다'는 뜻이다.
        if ts and (now - ts).total_seconds() / 3600 <= 36:
            out[k] = v
    return out


def main():
    now = datetime.datetime.now(KST)
    html = open(HTML, encoding="utf-8").read()
    stale = freshness(html, now)
    blk = blocks()
    C = consts(html)
    stale_keys = {s[0] for s in stale}

    issues = {}
    for key, label, want, got in month_due(C, now):
        issues["month:" + label] = (f"📅 <b>{label}</b> {want[0]}년 {want[1]}월분이 아직 안 들어왔습니다 — "
                                    f"화면은 <b>{got[0]}년 {got[1]}월</b>까지")
    seen = set()
    for p, last, age, med in gap_scan(C, now):
        key = p.split(".")[0].split("[")[0]
        top = ".".join(p.split(".")[:2]).rstrip("[]")
        if key in stale_keys or top in seen:          # 블록째 멈춘 것은 아래 stale 이 말한다 · 같은 묶음은 한 줄
            continue
        seen.add(top)
        issues["gap:" + top] = (f"🧩 <b>{LIMITS.get(key, (key,))[0]}</b> 안의 일부(<code>{p}</code>)가 멈췄습니다 — "
                                f"마지막 <b>{last}</b> ({age}일 전 · 평소 {med}일 간격)")
    for key, label, last, age in manual_stale(C, now):
        issues["manual:" + label] = f"✍️ <b>{label}</b> 새로 넣을 때가 됐습니다 — 마지막 <b>{last}</b> ({age}일 전)"
    for key, label, age, lim in stale:
        issues["stale:" + key] = (f"🕒 <b>{label}</b> 갱신이 멈췄습니다 — "
                                  f"마지막 수집 <b>{age:.0f}시간 전</b> (정상 {lim:.0f}시간 이내)")
    for src, v in blk.items():
        issues["block:" + src] = (f"🚫 <b>{src}</b> 수집이 실패하고 있습니다 — "
                                  f"{(v.get('msg') or '')[:120]}")
    per = prelim_due(now)
    if per:
        issues["prelim:수출 잠정치"] = (f"🚢 <b>수출 잠정치 {per}</b>가 아직 안 들어왔습니다 — PC·크롬이 켜져 있고 "
                                   f"빅파이낸스에 로그인돼 있는지 봐 주세요(발표가 늦는 날일 수도 있습니다). "
                                   f"11시·16시 회차가 다시 받습니다")
    gap = letter_gap(now)
    if gap:
        age, last = gap
        # 키는 반드시 '접두어:이름' 꼴로 — 관찰중/복구 표시가 k.split(":",1)[1] 을 쓴다
        issues["letter:데일리 레터"] = (
                           f"📮 <b>데일리 레터</b>가 안 나가고 있습니다 — "
                            f"마지막 발송 <b>{last}</b> ({age / 24:.0f}일 전). "
                            f"수집은 돌아도 레터만 끊길 수 있습니다(트리거가 따로입니다)")

    try:
        st = json.load(open(STATE, encoding="utf-8"))
    except Exception:
        st = {}

    # 상태 파일에는 두 시각을 남긴다.
    #   first — 이 문제를 처음 본 때. 지속 여부 판정에 쓴다.
    #   t     — 마지막으로 알린 때. 하루 한 번으로 묶는 데 쓴다.
    #   알린 적 없으면 t 는 없다(관찰 중인 상태).
    lines, keep = [], {}
    watching = []
    for k, msg in issues.items():
        prev = st.get(k) or {}
        first = parse_ts(prev.get("first") or "") or now
        keep[k] = {"first": first.strftime("%Y-%m-%d %H:%M")}

        held = (now - first).total_seconds() / 3600
        if held < PERSIST_H and not k.startswith("prelim:"):   # 잠정치는 회차가 사흘뿐이라 그날 바로 알린다
            # 아직 일시적일 수 있다. 기록만 하고 조용히 지켜본다.
            watching.append(f"{k.split(':', 1)[1]}({held:.0f}h)")
            continue

        last = parse_ts(prev.get("t") or "")
        wait = RENOTIFY_H if held < NAG_DAYS * 24 + PERSIST_H else 24 * 7 - 2
        if last and (now - last).total_seconds() / 3600 < wait:
            keep[k]["t"] = prev["t"]   # 오늘 이미 알렸다
            continue

        lines.append(f"{msg} <i>({held:.0f}시간째)</i>")
        keep[k]["t"] = now.strftime("%Y-%m-%d %H:%M")

    if watching:
        print(f"[watchdog] 관찰 중(아직 {PERSIST_H}시간 미만): " + ", ".join(watching))

    # 복구 알림은 '알린 적 있는 것'만 — 조용히 지켜보다 스스로 풀린 건
    # 사용자가 애초에 몰랐으므로 복구를 알릴 이유도 없다.
    #   잠정치는 회차 날이 지나면 못 받았어도 목록에서 빠지므로 '복구'라고 하지 않는다.
    fixed = [k for k in st if k not in issues and (st[k] or {}).get("t") and not k.startswith("prelim:")]
    if fixed:
        names = ", ".join(k.split(":", 1)[1] for k in fixed)
        lines.append(f"✅ <b>복구됨</b> — {names} 수집이 다시 돌고 있습니다")

    if not lines:
        print("[watchdog] 이상 없음 — 발송 생략")
        # --dry-run 은 상태 파일을 건드리면 안 된다. 여기서 쓰면 '처음 본 때'가
        # 점검할 때마다 지금으로 밀려 지속시간이 리셋되고, 12시간을 영영 못 넘긴다.
        # (봇이 쓰는 파일이라 로컬에서 돌릴 때마다 커밋 대상이 되는 문제도 있었다.)
        if "--dry-run" not in sys.argv:
            json.dump(keep, open(STATE, "w", encoding="utf-8"), ensure_ascii=False)
        return

    head = "🛠 <b>대시보드 점검 알림</b>" if issues else "🛠 <b>대시보드 복구 알림</b>"
    body = "\n".join(f"• {x}" for x in lines)
    tail = ("\n\n<i>수집이 막히면 화면 숫자가 옛날 값에 멈춰 있습니다. "
            "차단이면 대개 하루 이틀 뒤 스스로 풀립니다.</i>" if issues else "")
    msg = f"{head}\n{now:%m/%d %H:%M} 기준\n\n{body}{tail}\n\n{DASH}"

    print(msg.replace("<b>", "").replace("</b>", "").replace("<i>", "").replace("</i>", ""))
    if "--dry-run" in sys.argv:
        return
    if telegram_send.send(msg):
        json.dump(keep, open(STATE, "w", encoding="utf-8"), ensure_ascii=False)
        print(f"[watchdog] {len(lines)}건 발송")
    else:
        # 발송이 실패해도 first(처음 본 때)는 남긴다. 이걸 잃으면 지속 시간이
        # 매번 0 으로 리셋돼 영영 PERSIST_H 를 못 넘긴다.
        for k in keep:
            keep[k].pop("t", None)
        json.dump(keep, open(STATE, "w", encoding="utf-8"), ensure_ascii=False)
        print("[watchdog] 발송 실패 — 다음 실행에서 다시 시도합니다")


if __name__ == "__main__":
    main()
