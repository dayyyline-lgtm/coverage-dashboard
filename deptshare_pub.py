# -*- coding: utf-8 -*-
"""
백화점 3사 '전사 외국인 매출 비중' 공시치 자동 감지 (2026-12-11 · fetch_deptshare.py 가 부른다)

사용자(진): "이거 늘 뭔가 자동으로 해줄수있나" — 새 공시치가 나오면 k 를 손으로 다시 맞추던 일을 자동으로.
공시치는 DART 숫자 칸에 없다(실적 발표·IR 자료를 인용한 기사 문장에만 있다). 그래서 기사를 읽는다.

  어디서: ① 네이버 증권 종목 뉴스(현대백화점·신세계·롯데쇼핑 · 키 없음 · 1쪽 40묶음) — 새 기사는 본문(n.news.naver.com)을 다 연다
          ② 네이버 검색 API 뉴스(키 = NAVER_CLIENT_ID/SECRET · '검색' 권한이 없으면 401 → 건너뜀 · 2026-12-11 지금 401)
             — 제목·요약에 '외국인'이 든 것만 본문을 연다. 한 번 본 기사는 다시 안 연다(seen).
  무엇을: 한 문장 안에 [회사 이름 하나] + '외국인 (고객) 매출 비중' + 그 뒤 25자 안 숫자% + 기간(N분기 · N월 · 지난달).
          점포 단위(본점·더현대·무역센터 …)·VIP·명품·면세·포인트(%p) 문장은 버린다.
  자동 반영(adopt) 조건 — 전부 만족할 때만: 회사 하나 · 기간 확실 · 2~20% · 그 달 모델값(J, 3개월)이 있고
          공시치 ÷ 모델값이 0.75~1.35 · 같은 (회사, 기간)이 아직 없음.
  나머지는 후보(cand)로만 남기고 k 에 안 쓴다 — 화면 '확인 필요' 칸에 문장·링크와 같이.

  python deptshare_pub.py --probe    # 검색 API 로 과거 기사를 넓게 훑어 판정만 출력(→ deptshare/probe.json) · 파서 점검용
"""
import html as _html, json, os, re, sys, time, datetime, urllib.request, urllib.parse

try:
    from collector_health import ua, note_health
except Exception:
    def ua(referer=None, extra=None, doc=False):
        return {"User-Agent": "Mozilla/5.0"}
    def note_health(*a, **k):
        print("[health]", *a)

KST = datetime.timezone(datetime.timedelta(hours=9))
STATE = "deptshare/pub_auto.json"
PROBE = "deptshare/probe.json"
CODES = {"현대": "069960", "신세계": "004170", "롯데": "023530"}
QUERY = {"현대": "현대백화점 외국인 매출 비중", "신세계": "신세계백화점 외국인 매출 비중", "롯데": "롯데백화점 외국인 매출 비중"}
CO_RE = {
    "현대": re.compile(r"현대백화점"),
    "신세계": re.compile(r"신세계(?:백화점)?(?!\s*(?:인터|푸드|까사|면세|DF|I&C|프라퍼티|건설|사이먼|센트럴))"),
    "롯데": re.compile(r"롯데백화점|롯데쇼핑"),
}
PHRASE = re.compile(r"외국인(?:\s*(?:관광객|고객|손님))?\s*(?:의\s*)?(?:매출\s*비중|매출에서\s*차지하는\s*비중|매출\s*비율|구매\s*비중)")
STORE = re.compile(r"(?<!백화)(?<![시관정장거초요중쟁득실채])점(?:의|은|는|에서|이|만|포)|본점|더현대|무역센터|판교|잠실|명동|강남|센텀|소공|압구정|영등포|"
                   r"동대문|타임스퀘어|월드타워|에비뉴엘|면세|VIP|명품|온라인|아울렛|복합몰|몰의")
NUM = re.compile(r"(\d{1,2}(?:\.\d{1,2})?)\s*%(?!\s*(?:포인트|p\b|P\b))")
FUT = re.compile(r"전망|예상|목표|기대|계획|할\s*것|될\s*것|로\s*보인|추정|가능성")
MIDM = {1: "02", 2: "05", 3: "08", 4: "11"}
LO, HI = 0.75, 1.35


def _get(url, headers=None, timeout=15):
    req = urllib.request.Request(url, headers=headers or ua(doc=True))
    return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "replace")


def _clean(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", _html.unescape(s)).strip()


def body(url):
    """n.news.naver.com 기사 본문 텍스트. 못 열면 ''."""
    if "n.news.naver.com" not in url and "news.naver.com" not in url:
        return ""
    try:
        h = _get(url)
    except Exception:
        return ""
    m = re.search(r'<article[^>]*id="dic_area"[^>]*>(.*?)</article>', h, re.S) or \
        re.search(r'id="newsct_article"[^>]*>(.*?)</div>\s*</div>', h, re.S)
    return _clean(m.group(1)) if m else ""


def stock_news(co, page=1):
    """증권 종목 뉴스 — 묶음의 기사 전부. [{t, u, d, all=1}] (all = 제목에 '외국인'이 없어도 본문을 연다)"""
    url = f"https://api.stock.naver.com/news/stock/{CODES[co]}?pageSize=40&page={page}"
    data = json.loads(_get(url, headers=ua()))
    out = []
    for blk in data or []:
        for it in blk.get("items") or []:
            oid, aid = it.get("officeId") or "", it.get("articleId") or ""
            u = f"https://n.news.naver.com/mnews/article/{oid}/{aid}" if oid and aid else ""
            dt = str(it.get("datetime") or "")
            if not u or len(dt) < 8:
                continue
            out.append({"t": _clean(it.get("title")), "s": _clean(it.get("body") or ""), "u": u,
                        "d": f"{dt[0:4]}-{dt[4:6]}-{dt[6:8]}", "all": page == 1})
    return out


def search_news(co, display=30, sort="date", start=1):
    """네이버 검색 API 뉴스. 키·권한이 없으면 None."""
    cid, sec = os.environ.get("NAVER_CLIENT_ID"), os.environ.get("NAVER_CLIENT_SECRET")
    if not (cid and sec):
        try:
            from secrets_local import NAVER_CLIENT_ID as cid, NAVER_CLIENT_SECRET as sec
        except Exception:
            return None
    q = urllib.parse.urlencode({"query": QUERY[co], "display": display, "sort": sort, "start": start})
    try:
        data = json.loads(_get("https://openapi.naver.com/v1/search/news.json?" + q,
                               headers={"X-Naver-Client-Id": cid, "X-Naver-Client-Secret": sec}))
    except Exception as e:
        print(f"  검색 API({co}) 못 씀: {type(e).__name__} {str(e)[:60]}")
        return None
    out = []
    for it in data.get("items") or []:
        try:
            d = datetime.datetime.strptime(it["pubDate"][5:16], "%d %b %Y").strftime("%Y-%m-%d")
        except Exception:
            continue
        u = it.get("link") or ""
        if not u.startswith("http"):
            continue
        out.append({"t": _clean(it.get("title")), "s": _clean(it.get("description")), "u": u, "d": d})
    return out


def _period(text, adate):
    """문장(또는 제목)에서 기간 → (차트표시월 YYYYMM, 이름). 못 정하면 (None, 이유)."""
    y0, m0 = int(adate[:4]), int(adate[5:7])
    q = re.search(r"(?:(20\d\d)년\s*|(올해|올\s*해|지난해|작년)\s*)?([1-4])\s*분기", text)
    if q:
        n = int(q.group(3))
        if q.group(1):
            y = int(q.group(1))
        elif q.group(2) in ("지난해", "작년"):
            y = y0 - 1
        else:
            y = y0 if n * 3 <= m0 + 1 else y0 - 1       # 발표는 분기 끝 뒤 — 아직 안 끝난 분기면 작년
        if re.search(r"[1-4]\s*분기.{0,6}(?:누적|까지)|1~[2-4]\s*분기|상반기|하반기", text):
            return None, "누적·반기 표현"
        return f"{y}{MIDM[n]}", f"{n}Q{str(y)[2:]}"
    if re.search(r"상반기|하반기|누적|올해\s*들어|연간|1~\d{1,2}\s*월", text):
        return None, "누적·반기 표현"
    if re.search(r"지난\s*달|전월", text):
        y, m = (y0, m0 - 1) if m0 > 1 else (y0 - 1, 12)
        return f"{y}{m:02d}", f"{y}년 {m}월"
    mm = re.search(r"(?:(20\d\d)년\s*)?(1[0-2]|[1-9])\s*월(?:\s*(?:기준|한\s*달|들어|에는|엔|중))?", text)
    if mm:
        m = int(mm.group(2))
        y = int(mm.group(1)) if mm.group(1) else (y0 if m <= m0 else y0 - 1)
        return f"{y}{m:02d}", f"{y}년 {m}월"
    return None, "기간 없음"


def extract(art):
    """기사 하나 → 찾은 문장들 [{who, v, ym, what, sent, why(없으면 ''), d, u, t}]"""
    text = (art.get("b") or "") or art.get("s") or ""
    out = []
    for sent in re.split(r"(?<=[다요])\.\s+|(?<=\.)\s+(?=[가-힣“\"'])|\n", text):
        pm = PHRASE.search(sent)
        if not pm:
            continue
        cos = [c for c, r in CO_RE.items() if r.search(sent)]
        nums = []
        for n in NUM.finditer(sent[pm.end():pm.end() + 25]):
            nums.append(float(n.group(1)))
        why = ""
        if not nums:
            continue
        v = nums[-1]                                    # 'A%에서 B%로' 면 B
        if len(cos) != 1:
            why = "회사가 문장에 없거나 여럿"
        elif STORE.search(sent):
            why = "점포·채널 단위로 보임"
        elif not 2 <= v <= 20:
            why = "숫자 범위 밖"
        elif FUT.search(sent):
            why = "전망·목표 표현"
        ym, what = _period(sent, art["d"])
        if ym is None:
            ym2, what2 = _period(art.get("t") or "", art["d"])
            if ym2:
                ym, what = ym2, what2
                why = why or "기간이 문장 아닌 제목에만"
            else:
                why = why or what
        if ym and not why:
            endm = int(ym[:4]) * 12 + (int(ym[4:]) + 1 if what[1:2] == "Q" else int(ym[4:]))   # 분기면 끝 달
            if endm >= int(art["d"][:4]) * 12 + int(art["d"][5:7]):
                why = "기사 날짜 기준 아직 안 끝난 기간"
        out.append({"who": cos[0] if len(cos) == 1 else "/".join(cos) or "?", "v": v, "ym": ym, "what": what if ym else "",
                    "sent": sent[:220], "why": why, "d": art["d"], "u": art["u"], "t": (art.get("t") or "")[:80]})
    return out


def _load():
    try:
        return json.load(open(STATE, encoding="utf-8"))
    except Exception:
        return {"adopted": [], "cand": [], "seen": []}


def collect(state, wide=False):
    """새 기사를 훑어 문장 판정 목록을 돌려준다. state['seen'] 을 갱신한다."""
    seen = set(state.get("seen") or [])
    arts, got = [], 0
    for co in CODES:
        lists = []
        for pg in (range(1, 11) if wide else (1,)):
            try:
                lists.append(stock_news(co, pg))
            except Exception as e:
                print(f"  종목 뉴스({co} {pg}쪽) 실패: {type(e).__name__}"); break
        if wide:
            for st in (1, 101, 201):
                r = search_news(co, display=100, sort="sim", start=st)
                if r: lists.append(r)
        else:
            r = search_news(co)
            if r: lists.append(r)
        for lst in lists:
            for a in lst:
                if a["u"] in seen or not (a.get("all") or "외국인" in (a["t"] + " " + a["s"])):
                    continue
                seen.add(a["u"]); arts.append(a)
    found = []
    arts.sort(key=lambda a: ("외국인" not in a["t"] + a["s"], a["d"]), reverse=False)   # 제목에 '외국인' 먼저
    if len(arts) > 120:
        print(f"  새 기사 {len(arts)}건 중 120건만 연다(나머지는 다음 회차에 읽은 것으로 처리)")
    for a in arts[:120]:
        a["b"] = body(a["u"])
        got += 1 if a["b"] else 0
        found += extract(a)
        time.sleep(0.25)
    state["seen"] = list(seen)[-800:]
    print(f"  공시치 감지: 새 기사 {len(arts)}건(본문 {got}) · 비중 문장 {len(found)}개")
    return found


def judge(found, have, Jat):
    """found 판정 → (adopt, cand). have = {(who, ym): v} 이미 쓰는 공시치 · Jat(ym) = 그 달 모델값(J, %) 또는 None."""
    adopt, cand = [], []
    for f in found:
        why = f["why"]
        if not why:
            key = (f["who"], f["ym"])
            if key in have:
                if abs(have[key] - f["v"]) <= 0.05:
                    continue                            # 이미 있는 값
                why = f"이미 {have[key]}% 로 쓰는 중 — 값이 다름"
            else:
                j = Jat(f["ym"])
                if j is None:
                    why = "그 달 모델값이 아직 없음(데이터 나오면 다시 판정)"
                elif not LO <= f["v"] / j <= HI:
                    why = f"모델값 {j:.2f}% 와 차이가 큼({f['v'] / j:.2f}배)"
        f = dict(f, why=why)
        if why:
            cand.append(f)
        else:
            adopt.append(f); have[(f["who"], f["ym"])] = f["v"]
    return adopt, cand


def probe():
    st = {"seen": []}
    found = collect(st, wide=True)
    json.dump({"at": datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"), "n": len(found), "found": found},
              open(PROBE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for f in found:
        print(f"  [{f['why'] or '반영 가능'}] {f['who']} {f['what']} {f['v']}% · {f['d']} · {f['sent'][:90]}")


if __name__ == "__main__":
    if "--probe" in sys.argv:
        probe()
