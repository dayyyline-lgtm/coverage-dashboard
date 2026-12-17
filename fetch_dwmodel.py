# -*- coding: utf-8 -*-
"""대원미디어 분기 손익 모델의 재료 -> index.html 의  const DWMODEL = {...};   (2026-09-29 신설)

화면 '대원미디어 분기 손익'(영화 흥행 탭 · js/app.js 의 renderDwModel)의 **실적 칸**.
컴투스 모델(fetch_c2model.py · C2MODEL)과 같은 방식이다 — DART 가 원본, 사람이 넣는 건 IR 분해뿐.

무엇이 들어 있나 (십억원)
  fin  {"2026Q2": {rev,cogs,gp,sga,op,pbt,np,npp,opex}}   연결 손익 — 전체 재무제표 API(fnlttSinglAcntAll)
  seg  {"2026Q2": {"라이선스/콘텐츠":[매출,영업손익], "유통":[..], "방송":[..], "출판":[..], "조정":[..]}}
       연결 주석 '부문정보' 표 — **누적**(1Q·반기·3Q·연간)으로만 나와서 분기 = 누적 차분(4Q = 연간 − 3Q 누적).
  imp  {"jpToy": {"2022-01": 2.8, ...}, "cnFig": {...}}  관세청 월별 **수입**($M) — Shop 선행지표(2026-09-29 사용자 "이치방쿠지 수입을 물려서")
       jpToy = 일본산 완구 HS 9503 전체(이치방쿠지 경품·애니메이트 굿즈·조립 키트 — 대원 Shop 이 파는 일본 캐릭터 상품)
       cnFig = 중국산 인형 중 '플라스틱으로 만든 것'(9503002130 = 피규어). 팝마트 등 대원과 무관한 수입도 섞인다.
       외부 정리(9/29)의 회귀 Shop = 7.17 × 일본 완구(3개월 선행) + 8.17 × 중국 피규어(R² 0.91)를 월별 값까지 재현 확인했다.
       nsHw = 중국산 게임기 '기타'(9504.50-9000 — 스위치 본체·조이콘 등 · TV 전용인 PS5·엑스박스는 -1000 이라 빠진다)
       nsSw = 일본산 9504.90-9090 '기타' = **스위치 실물 게임카드**(2026-09-29 확인 — 일본의 대한국 HS950450 수출과 월별 상관 0.84 ·
              연간 비율 0.98~1.17 · 일본이 개수를 적은 달 개당 24~30달러·47~117g = 포장 게임). 한국 결정사례는 없어 데이터로 한 추론이다.
       ysToy = 서울 용산구 완구 9503 수입(시군구 API · 수입은 납세의무자 주소지 = 대원 본사) — IR Shop+카드와 분기 상관 0.93 (2026-12-17)
       jgNs  = 서울 중구 9504.50+9504.90 수입(한국닌텐도 본사) · jgToy = 중구 9503 수입(반다이남코코리아) — 화면 '선행지표' 줄만, 추정식엔 안 쓴다
  det  {"2026Q3": {rt:{유형:[라이선스/콘텐츠,유통,방송,출판,조정,합계]}, cg:{상품,제품,방송,…,합계}, sg:{인건비,임차료,…,합계}}}
       연결 주석 '부문 × 매출 유형'(수익) · 매출원가 구성 · 판관비 구성 — 누적 차분(2026-11-17 사용자 "DART 뜯어서 IS 세세히").
       **유통의 '제품매출' = 자체 제작 카드(TCG)** — IR 의 TCG(DW_IR)보다 작다(수입 카드 상품이 빠진다 · 1Q25 만 같았다).
  segCum {"2026-06": {...누적...}} · detCum(det 의 누적) · src {"2026-06": 접수번호}   원 누적값과 출처(다음 실행의 캐시)
  reclass {"2026-12": "2025-12 비교치 재분류: 방송 14.0→…"}   새 보고서의 전기 표가 우리 전년 값과 부문별로 다를 때(경고)
  ⚠ 부문은 **그 해 보고서의 원래 값**만 쓴다. 이 회사는 재분류 뒤 1Q·반기 비교치는 옛 기준, 3Q·사업보고서 비교치는
    새 기준으로 싣는다(2024 사업보고서에서 방송 일부 → 라이선스/콘텐츠) — 재작성 비교치를 쓰면 3Q24 방송 −5.3,
    원래 값으로도 2024 는 4Q24 방송 −10.1. 그래서 2025~ 만 쓰고, 음수·급감 분기는 빼고 경고한다.

⚠ 부문 표는 API 가 아니라 **보고서 원문(document.xml)** 에서 읽는다. 원문은 한 건 1~2MB 라 매일 전부 받지 않는다 —
  `src` 에 없는 접수번호(새 보고서·정정)만 받는다. 평소 요청은 목록 1건 + 재무제표 16건.
⚠ 표 검증: 파싱한 '합계 매출'이 같은 기간 연결 매출(재무제표 API)과 0.5% 안에서 맞을 때만 쓴다.
⚠ 부문 매출은 **내부거래 제거 전**이라 '조정'(음수)을 더해야 연결 매출이 된다.
⚠ IR 부문(신한 9/3 등 리포트의 라이선스·방송)과 DART 부문은 경계가 다르다 — IR '방송'(분기 7~8)은 DART 방송(3~4)
  + 라이선스/콘텐츠 일부다. 모델은 DART 부문을 뼈대로 쓰고, 유통 안의 닌텐도·TCG·Shop 만 IR(js 의 DW_IR)에서 나눈다.

  python fetch_dwmodel.py            # 수집·기록
  python fetch_dwmodel.py --dry-run  # 출력만
"""
import json, re, sys, io, zipfile, html as _html, urllib.request, datetime, copy, time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, ".")
import fetch_c2model as C2                     # DART 키·분기 손익 함수·블록 교체를 같이 쓴다
from collector_health import note_health

HTML = "public/index.html"
KST = datetime.timezone(datetime.timedelta(hours=9))
CORP = "00351807"          # 대원미디어 (048910)
Y0 = 2024                  # 손익 2024Q1~ (2025 전년비용)
SEG_Y0 = "2025"            # 부문 2025Q1~ — 2024 는 기준이 섞여 있다(아래 main 의 주석)
ACC = {
    "rev":  (("ifrs-full_Revenue",), ("매출액", "수익(매출액)")),
    "cogs": (("ifrs-full_CostOfSales",), ("매출원가",)),
    "gp":   (("ifrs-full_GrossProfit",), ("매출총이익",)),
    "sga":  (("dart_TotalSellingGeneralAdministrativeExpense",), ("판매비와관리비",)),
    "op":   (("dart_OperatingIncomeLoss",), ("영업이익", "영업이익(손실)")),
    "pbt":  (("ifrs-full_ProfitLossBeforeTax",), ("법인세비용차감전순이익", "법인세비용차감전순이익(손실)")),
    "np":   (("ifrs-full_ProfitLoss",), ("당기순이익", "당기순이익(손실)")),
    "npp":  (("ifrs-full_ProfitLossAttributableToOwnersOfParent",), ()),
}
SEGS = ("라이선스/콘텐츠", "유통", "방송", "출판", "조정", "합계")


def C2_qadd(q, n):
    """'2026Q2' + n 분기"""
    k = int(q[:4]) * 4 + int(q[-1]) - 1 + n
    return f"{k // 4}Q{k % 4 + 1}"
PERIOD = {"03": 1, "06": 2, "09": 3, "12": 4}


def reports():
    """정기보고서 목록 → {"2026-06": 접수번호}. 정정·첨부추가가 있으면 최신 접수가 이긴다."""
    u = (f"https://opendart.fss.or.kr/api/list.json?crtfc_key={C2.DART_KEY}&corp_code={CORP}"
         f"&bgn_de={Y0}0101&pblntf_ty=A&page_count=100")
    d = json.loads(urllib.request.urlopen(u, timeout=25).read().decode())
    out = {}
    for r in sorted(d.get("list", []), key=lambda r: r["rcept_no"]):
        m = re.search(r"\((\d{4})\.(\d{2})\)", r["report_nm"])
        if m and m.group(2) in PERIOD and m.group(1) >= SEG_Y0:
            out[f"{m.group(1)}-{m.group(2)}"] = r["rcept_no"]
    return out


def _n(s):
    s = _html.unescape(re.sub(r"<[^>]+>", "", s)).replace(",", "").replace("\xa0", "").strip()
    if s in ("", "-", "−"):
        return 0.0
    neg = s.startswith("(") and s.endswith(")")
    try:
        v = float(s.strip("()"))
    except ValueError:
        return None
    return -v if neg else v


def _viewer_notes(rcept):
    """DART 뷰어의 '연결재무제표 주석' 화면 HTML — 공시 당일엔 document.xml 이 아직 없다(status 014 '파일이 존재하지 않습니다').
    2026-11-12 대원미디어 3Q 분기보고서가 그랬다. 뷰어는 접수 직후부터 열린다."""
    ua = {"User-Agent": "Mozilla/5.0"}
    h = urllib.request.urlopen(urllib.request.Request(f"https://dart.fss.or.kr/dsaf001/main.do?rcpNo={rcept}", headers=ua),
                               timeout=60).read().decode("utf-8", errors="replace")
    nodes = re.findall(r"node\d+\['text'\] = \"([^\"]+)\";\s*node\d+\['id'\] = \"\d+\";\s*node\d+\['rcpNo'\] = \"\d+\";\s*"
                       r"node\d+\['dcmNo'\] = \"(\d+)\";\s*node\d+\['eleId'\] = \"(\d+)\";\s*node\d+\['offset'\] = \"(\d+)\";\s*"
                       r"node\d+\['length'\] = \"(\d+)\"", h)
    for txt, dcm, ele, off, ln in nodes:
        if "연결재무제표 주석" in txt:
            raw = urllib.request.urlopen(urllib.request.Request(
                f"https://dart.fss.or.kr/report/viewer.do?rcpNo={rcept}&dcmNo={dcm}&eleId={ele}&offset={off}&length={ln}&dtd=dart4.xsd",
                headers=ua), timeout=90).read()
            try:
                return raw.decode("utf-8")
            except UnicodeDecodeError:
                return raw.decode("cp949", errors="replace")
    return None


def doc_text(rcept):
    """보고서 원문(가장 큰 문서) — 공시 당일 document.xml 이 없으면 뷰어의 연결 주석 화면."""
    b = urllib.request.urlopen(f"https://opendart.fss.or.kr/api/document.xml?crtfc_key={C2.DART_KEY}"
                               f"&rcept_no={rcept}", timeout=90).read()
    try:
        z = zipfile.ZipFile(io.BytesIO(b))
        return z.read(max(z.namelist(), key=lambda n: z.getinfo(n).file_size)).decode("utf-8", errors="replace")
    except zipfile.BadZipFile:
        return _viewer_notes(rcept)


def _rows(body):
    out = []
    for tr in re.findall(r"<TR[^>]*>(.*?)</TR>", body, re.S | re.I):
        cells = [_html.unescape(re.sub(r"<[^>]+>", "", c)).replace("\xa0", " ").strip()
                 for c in re.findall(r"<T[DHE][^>]*>(.*?)</T[DHE]>", tr, re.S | re.I)]
        if cells:
            out.append(cells)
    return out


# 판관비 묶음 — 주석 계정 이름(공백 지움) → 화면 줄. 없는 계정은 '그 밖'
SGA_MAP = {"급여": "인건비", "퇴직급여": "인건비", "주식보상비": "인건비", "복리후생비": "인건비",
           "지급임차료": "임차료", "지급수수료": "지급수수료", "광고선전비": "광고선전비",
           "감가상각비": "상각비", "무형자산상각비": "상각비", "사용권자산상각비": "상각비", "운반비": "운반비"}
COGS_MAP = {"상품매출원가": "상품", "제품매출원가": "제품", "방송원가": "방송", "방송매출원가": "방송"}
RT_KEY = {("한", "상품매출"): "상품", ("한", "제품매출"): "제품", ("한", "방송수익"): "방송", ("한", "기타매출"): "기타",
          ("기", "제품매출"): "라이선스", ("기", "방송수익"): "방송L", ("기", "기타매출"): "기타L"}


def detail_tables(t):
    """연결 주석 세 표의 **당기 누적**(천원 → 십억):
      rt   '부문 × 매출 유형'(수익 주석) {"상품": [라이선스/콘텐츠, 유통, 방송, 출판, 조정, 합계], "제품": …}
           유통의 '제품' = 자체 제작 카드(유희왕·뱅가드 등 TCG) · 출판의 '제품' = 서적 · 기간에 걸친 '제품(라이선스)' = 로열티·웹툰
      cg   매출원가 구성 {"상품":…, "제품":…, "방송":…, "합계":…}
      sg   판관비 구성(SGA_MAP 으로 묶음) {"인건비":…, …, "그 밖":…, "합계":…}
    연결 주석이 별도 주석보다 앞에 있어 첫 표가 연결이다."""
    out = {}
    # 1) 부문 × 매출 유형 — 머리 칸이 '라이선스/콘텐츠'로 시작하고 '상품매출' 줄이 있는 첫 표 = 당기 누적
    for m in re.finditer(r"<TABLE[^>]*>(.*?)</TABLE>", t, re.S | re.I):
        rows = _rows(m.group(1))
        if not rows or len(rows[0]) < 6 or "라이선스/콘텐츠" not in rows[0][1].replace(" ", ""):
            continue
        if not any("상품매출" in "".join(r[:2]) for r in rows[1:3]):
            continue
        d, sect = {}, ""
        for r in rows[1:]:
            if len(r) == 8:
                sect, r = r[0].replace(" ", "")[:1], r[1:]
            if len(r) != 7:
                continue
            k = RT_KEY.get((sect, re.sub(r"\(.*?\)|\s", "", r[0])))
            vals = [_n(x) for x in r[1:]]
            if k and None not in vals:
                d[k] = [round(v / 1e6, 3) for v in vals]
        if d:
            out["rt"] = d
        break
    # 2) 매출원가 · 판관비 — 열은 [3개월, 누적, 3개월, 누적](분기·반기) 또는 [당기, 전기](사업보고서) → 누적 칸
    for key, name, mp in (("cg", "매출원가의 구성", COGS_MAP), ("sg", "판매비와관리비의 구성", SGA_MAP)):
        i = t.find(name)
        if i < 0:
            continue
        m = re.search(r"<TABLE[^>]*>(.*?)</TABLE>", t[i:i + 30000], re.S | re.I)
        if not m:
            continue
        rows = _rows(m.group(1))
        col = 1 if any("누적" in "".join(r) for r in rows[:2]) else 0
        d = {}
        for r in rows:
            nm = r[0].replace(" ", "")
            if nm in ("구분", "3개월") or len(r) <= col + 1:
                continue
            v = _n(r[col + 1])
            if v is None:
                continue
            g = "합계" if nm.startswith("합계") else mp.get(nm, "그 밖")
            d[g] = round(d.get(g, 0) + v / 1e6, 3)
        if "합계" in d:
            out[key] = d
    return out


def seg_tables(t):
    """보고서 원문에서 '영업부문별 경영성과' 표 → [당기 누적, 전기 누적] (천원 → 십억)."""
    if not t:
        return None
    i = t.find("영업부문별")
    if i < 0:
        return None
    body = t[i:i + 40000]
    rows = []
    for tr in re.findall(r"<TR[^>]*>(.*?)</TR>", body, re.S | re.I):
        cells = [_html.unescape(re.sub(r"<[^>]+>", "", c)).replace(" ", " ").strip()
                 for c in re.findall(r"<T[DHE][^>]*>(.*?)</T[DHE]>", tr, re.S | re.I)]
        if cells:
            rows.append(cells)
    tabs, head = [], None
    for c in rows:
        k = c[0].replace(" ", "")
        if k == "구분":
            head = [x.replace(" ", "") for x in c[1:]]
        elif head and k == "매출":
            tabs.append({"head": head, "rev": [_n(x) for x in c[1:]]})
        elif head and tabs and k in ("영업손익", "영업이익", "영업이익(손실)") and "op" not in tabs[-1]:
            tabs[-1]["op"] = [_n(x) for x in c[1:]]
        if len(tabs) >= 2 and "op" in tabs[1]:
            break
    out = []
    for tb in tabs[:2]:
        d = {}
        for j, nm in enumerate(tb["head"]):
            nm = "조정" if ("조정" in nm or "제거" in nm) else nm          # 2023 은 '연결조정'
            if nm in SEGS and j < len(tb["rev"]) and tb["rev"][j] is not None:
                op = tb.get("op", [])
                d[nm] = [round(tb["rev"][j] / 1e6, 3), round((op[j] if j < len(op) and op[j] is not None else 0) / 1e6, 3)]
        out.append(d)
    return out if out and "합계" in out[0] else None


IMP_FROM = "2022-01"


def imports():
    """관세청 품목별·국가별 수입(nitemtrade, 키 = DATA_GO_KR_KEY). 6자리 950300 으로 부르면 10자리·국가·월이 한 번에 온다.
       조회 기간이 1년 이내라 12개월씩. 반환 {"jpToy": {"2026-08": 6.2}, "cnFig": {...}} ($M)"""
    import urllib.parse
    import xml.etree.ElementTree as ET
    import fetch_trade as FT
    if not FT.DATA_GO_KR_KEY:
        raise RuntimeError("DATA_GO_KR_KEY 없음")
    now = datetime.datetime.now(KST)
    ms = []
    y, m = int(IMP_FROM[:4]), int(IMP_FROM[5:])
    while (y, m) <= (now.year, now.month):
        ms.append(f"{y}{m:02d}")
        m += 1
        if m > 12:
            y, m = y + 1, 1
    # 계열 = (부르는 6자리, 원산지, 10자리 — None 이면 그 6자리 전체)
    SER = {"jpToy": ("950300", "JP", None), "cnFig": ("950300", "CN", "9503002130"),
           "nsHw": ("950450", "CN", "9504509000"), "nsSw": ("950490", "JP", "9504909090")}
    out = {k: {} for k in SER}
    for i in range(0, len(ms), 12):
        w = ms[i:i + 12]
        for hs6 in sorted({v[0] for v in SER.values()}):
            p = {"serviceKey": FT.DATA_GO_KR_KEY, "strtYymm": w[0], "endYymm": w[-1], "hsSgn": hs6}
            # 관세청 API 는 러너에서 가끔 응답 없이 끊긴다(2026-10-03·04 timed out) — 창 하나 실패가 계열 전체를
            # '이전 값 유지'로 돌리므로 창 단위로 세 번까지 다시 부른다.
            for t in range(3):
                try:
                    raw = urllib.request.urlopen(urllib.request.Request(FT.API + "?" + urllib.parse.urlencode(p, safe=""),
                                                                        headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()
                    break
                except Exception:
                    if t == 2:
                        raise
                    time.sleep(10 * (t + 1))
            root = ET.fromstring(raw)
            msg = root.findtext(".//resultMsg") or ""
            if msg and "정상" not in msg:
                raise RuntimeError(msg[:60])
            for it in root.iter("item"):
                g = lambda t: (it.findtext(t) or "").strip()
                ym, hs, cd = g("year"), g("hsCd"), g("statCd")
                if not re.fullmatch(r"\d{4}\.\d{2}", ym):
                    continue
                try:
                    v = float(g("impDlr").replace(",", "")) / 1e6
                except ValueError:
                    continue
                k = ym.replace(".", "-")
                for nm, (h6, cc, h10) in SER.items():
                    if h6 == hs6 and cd == cc and (h10 is None or hs == h10):
                        out[nm][k] = out[nm].get(k, 0) + v
    return {nm: {k: round(v, 3) for k, v in sorted(d.items())} for nm, d in out.items()}


# 시군구 수입(납세의무자 주소지 기준 · 2026-12-17) — 대원 본사(용산)·한국닌텐도(중구)·반다이남코코리아(중구)가 들여오는 물량.
#   위 국가별 수입(전국)과 달리 회사 본사 구로 좁혀진다. 화면엔 '선행지표' 줄로만 싣고 Shop·닌텐도 추정식은 그대로다(실전 검정에서 지금 식이 더 낫다).
REG_IMP = {"ysToy": (["950300"], "용산"), "jgNs": (["950450", "950490"], "중구"), "jgToy": (["950300"], "중구")}


REG_LBL = {"ysToy": "캐릭터 완구 수입(용산)", "jgNs": "게임기·게임카드 수입(중구)", "jgToy": "완구 수입(중구 · 반다이)"}


def region_imports(old_imp, html):
    """서울(11) 시군구 수입 — {"ysToy": {"2026-10": 2.096}, ...} ($M).
       2026-12-17 바꿈: 매일 관세청을 20번 부르지 않는다(이 스텝이 05시에 이미 275초/300초였다 — 관세청 API 가 느린 날).
       최근 24개월은 TRADE 의 같은 시군구 수입 품목(trade.yml 이 받는다)에서 옮기고, 그 앞 달은 지난 값을 그대로 둔다(옛 달은 안 바뀐다).
       지난 값에 통째로 빈 해가 있을 때만 그 해를 관세청에서 받는다(처음 한 번). 받다 실패하면 예외(옛 값 유지)."""
    m = re.search(r"const TRADE = (\{.*?\});", html, re.S)
    try:
        trade = json.loads(m.group(1)) if m else {}
    except json.JSONDecodeError:
        trade = {}
    months = trade.get("months") or []
    by = {it["label"]: it for it in trade.get("items") or []}
    out = {k: dict((old_imp or {}).get(k) or {}) for k in REG_IMP}
    for k, lab in REG_LBL.items():
        it = by.get(lab)
        if not it:
            continue
        for ym, v in zip(months, it["byCountry"][0]["exp"]):
            if v is not None:
                out[k][f"{ym[:4]}-{ym[4:]}"] = round(v / 1e6, 3)
    now = datetime.datetime.now(KST)
    cache = {}
    for k, (hss, sgg) in REG_IMP.items():
        for y in [str(y) for y in range(int(IMP_FROM[:4]), now.year + 1)]:
            if any(mm.startswith(y + "-") for mm in out[k]):
                continue
            import fetch_trade as FT
            if not FT.DATA_GO_KR_KEY:
                raise RuntimeError("DATA_GO_KR_KEY 없음")
            for hs in hss:
                if (hs, y) not in cache:
                    cache[(hs, y)] = FT._sgg_rows((hs, "11", y))
                    if (hs, "11", y) in FT._SGG_FAIL:
                        raise RuntimeError(f"시군구 {hs} {y} 실패")
                for ym, nm, h, ve, vi in cache[(hs, y)]:
                    if sgg in nm and h.startswith(hs) and vi is not None:
                        key = f"{ym[:4]}-{ym[4:]}"
                        out[k][key] = out[k].get(key, 0) + vi / 1e6
    if not any(out.values()):
        raise RuntimeError("시군구 수입 값이 비었다(필드 이름 확인)")
    return {k: {mm: round(v, 3) for mm, v in sorted(d.items())} for k, d in out.items()}


def main():
    html = open(HTML, encoding="utf-8").read()
    old = {}
    m = re.search(r"const DWMODEL\s*=\s*(\{.*?\});", html, re.S)
    if m:
        try:
            old = json.loads(m.group(1))
        except json.JSONDecodeError:
            old = {}
    dead, warn = [], []
    try:
        fin = C2.dart_quarters("CFS", y0=Y0, corp=CORP, acc=ACC)
    except Exception as e:
        fin = {}
        dead.append(f"DART 재무제표: {str(e)[:60]}")
    fin = {k: {kk: round(vv, 3) for kk, vv in v.items()} for k, v in fin.items()}
    # C2._fs 는 네트워크 오류도 '아직 안 낸 보고서'처럼 None 으로 돌려준다 → 호출 하나만 실패해도 그 분기(3Q 면 4Q 까지)가 빠진다.
    # 이미 있던 분기가 빠지면 이전 값을 지키고 경고만 남긴다(빠진 채 저장하면 화면 추정 칸이 통째로 NaN — 2026-09-29 점검에서 발견).
    lost = sorted(k for k in old.get("fin", {}) if k not in fin)
    for k in lost:
        fin[k] = old["fin"][k]
    if lost and fin:
        warn.append(f"손익 재수집 실패 {','.join(lost)} — 이전 값 유지")

    # 연결 누적 매출(검증용) — 분기 매출을 해마다 쌓는다
    cum_rev = {}
    for y in range(Y0, datetime.datetime.now(KST).year + 1):
        s = 0.0
        for q in range(1, 5):
            v = (fin.get(f"{y}Q{q}") or {}).get("rev")
            if v is None:
                break
            s += v
            cum_rev[f"{y}-{('03', '06', '09', '12')[q-1]}"] = s

    keep = lambda d: {k: v for k, v in d.items() if k >= SEG_Y0}
    seg_cum = keep(copy.deepcopy(old.get("segCum", {})))
    src = keep(dict(old.get("src", {})))
    notes = dict(old.get("reclass", {}))          # 재분류 의심 기록(사람이 볼 것)
    try:
        reps = reports()
    except Exception as e:
        reps = {}
        warn.append(f"DART 목록: {str(e)[:50]}")
    det_cum = keep(copy.deepcopy(old.get("detCum", {})))
    for per, rc in sorted(reps.items()):
        if src.get(per) == rc and per in seg_cum and per in det_cum:
            continue
        try:
            txt = doc_text(rc)
            tb = seg_tables(txt)
            dt = detail_tables(txt or "")
            if dt.get("cg") and dt.get("sg"):
                det_cum[per] = dt
            else:
                warn.append(f"{per} 원가·판관비 표 없음")
        except Exception as e:
            warn.append(f"{per} 원문 실패")
            print(f"  {per} {rc} 원문 실패: {str(e)[:60]}")
            continue
        if not tb:
            warn.append(f"{per} 부문 표 없음")
            print(f"  {per} {rc} 부문 표 없음")
            continue
        cur = tb[0]
        tot, ref = cur["합계"][0], cum_rev.get(per)
        if ref and abs(tot / ref - 1) > 0.005:
            warn.append(f"{per} 부문 합계 불일치")
            print(f"  {per} 부문 합계 {tot:.1f} ≠ 연결 누적 {ref:.1f} — 버림")
            continue
        seg_cum[per], src[per] = cur, rc
        # 재분류 감지 — 이 보고서의 '전기' 표가 우리가 가진 전년 원래 값과 부문별로 다르면(합계는 같고) 부문 경계가 바뀐 것이다.
        # 경고만 남긴다: 이 회사는 재분류 뒤 1Q·반기 비교치는 옛 기준, 3Q·사업보고서 비교치는 새 기준으로 싣는다(2024 실측).
        py = f"{int(per[:4]) - 1}{per[4:]}"
        if len(tb) > 1 and py in seg_cum:
            diff = [f"{k} {seg_cum[py][k][0]:.1f}→{v[0]:.1f}" for k, v in tb[1].items()
                    if k not in ("합계", "조정") and k in seg_cum[py] and abs(v[0] - seg_cum[py][k][0]) > max(0.1, 0.01 * abs(v[0]))]
            if diff:
                notes[per] = f"{py} 비교치 재분류: " + " · ".join(diff)
                warn.append(f"{per} 부문 재분류 의심")
        print(f"  {per} {rc} 부문 {', '.join(f'{k} {v[0]:.1f}/{v[1]:.1f}' for k, v in cur.items())}")

    # 누적 → 분기 — 해마다 그 해 보고서의 **원래 값**만 쓴다(재작성 비교치를 섞으면 2024 처럼 3Q 방송이 −5.3 이 된다).
    # 2024 이전은 못 쓴다 — 2024 사업보고서부터 방송 일부가 라이선스/콘텐츠로 옮겨 가 4Q24 방송이 −10.1 로 나온다(2026-09-29 실측).
    # 안전장치: 부문 분기 매출이 음수이거나 직전 분기·전년 동기 둘 다의 절반 밑이면 기준이 섞인 것으로 보고 그 분기 부문을 뺀다(화면은 손익 합계만).
    seg = {}
    for y in sorted({p[:4] for p in seg_cum}):
        ps = [f"{y}-{m}" for m in ("03", "06", "09", "12")]
        for q, per in enumerate(ps, 1):
            cur = seg_cum.get(per)
            base = {} if q == 1 else seg_cum.get(ps[q - 2])
            if cur is None or base is None:
                continue
            seg[f"{y}Q{q}"] = {k: [round(v[0] - base.get(k, [0, 0])[0], 3), round(v[1] - base.get(k, [0, 0])[1], 3)]
                               for k, v in cur.items() if k != "합계"}
    for k in sorted(seg):
        p1 = seg.get(C2_qadd(k, -1), {}); p4 = seg.get(C2_qadd(k, -4), {})
        bad = [n for n, v in seg[k].items() if n != "조정" and (v[0] < 0 or (
            n in p1 and n in p4 and p1[n][0] > 1 and p4[n][0] > 1 and v[0] < 0.5 * min(p1[n][0], p4[n][0])))]
        if bad:
            warn.append(f"{k} 부문 이상({','.join(bad)}) — 뺌")
            print(f"  {k} 부문 이상 {bad} — 기준이 섞인 것으로 보고 뺌")
            del seg[k]

    # 세부(매출 유형 · 원가 · 판관비) 누적 → 분기. 4Q = 연간 − 3Q 누적. 합계가 연결 손익과 1% 넘게 어긋나면 그 칸은 뺀다.
    det = {}
    for y in sorted({p[:4] for p in det_cum}):
        ps = [f"{y}-{m}" for m in ("03", "06", "09", "12")]
        for q, per in enumerate(ps, 1):
            cur, base = det_cum.get(per), ({} if q == 1 else det_cum.get(ps[q - 2]))
            if cur is None or base is None:
                continue
            qk, o = f"{y}Q{q}", {}
            for part in ("rt", "cg", "sg"):
                c, b = cur.get(part) or {}, base.get(part) or {}
                if not c or (q > 1 and not b):
                    continue
                if part == "rt":
                    o[part] = {k: [round(v - (b.get(k) or [0] * len(c[k]))[i], 3) for i, v in enumerate(c[k])] for k in c}
                else:
                    o[part] = {k: round(v - b.get(k, 0), 3) for k, v in c.items()}
            f = fin.get(qk) or {}
            if o.get("cg") and f.get("cogs") and abs(o["cg"]["합계"] - f["cogs"]) > 0.01 * abs(f["cogs"]) + 0.05:
                warn.append(f"{qk} 원가 합계 불일치"); o.pop("cg")
            if o.get("sg") and f.get("sga") and abs(o["sg"]["합계"] - f["sga"]) > 0.01 * abs(f["sga"]) + 0.05:
                warn.append(f"{qk} 판관비 합계 불일치"); o.pop("sg")
            if o.get("rt") and f.get("rev") and abs(sum(v[-1] for v in o["rt"].values()) - f["rev"]) > 0.01 * f["rev"] + 0.05:
                warn.append(f"{qk} 매출 유형 합계 불일치"); o.pop("rt")
            if o:
                det[qk] = o

    try:
        imp = imports()
    except Exception as e:
        imp = old.get("imp", {})
        warn.append(f"관세청 수입: {str(e)[:40]}")
    if old.get("imp") and len(imp.get("jpToy", {})) < len(old["imp"].get("jpToy", {})):
        imp = old["imp"]                                   # 일부 창만 받아진 날 — 옛 값을 지킨다
        warn.append("관세청 수입 일부 실패 — 이전 값 유지")
    imp = dict(imp)
    try:
        imp.update(region_imports(old.get("imp") or {}, html))
    except Exception as e:                                 # 시군구 수입은 곁가지 — 실패하면 지난 값을 남긴다
        for k in REG_IMP:
            if (old.get("imp") or {}).get(k):
                imp[k] = old["imp"][k]
        warn.append(f"시군구 수입: {str(e)[:40]}")

    if not fin or not seg:
        note_health("대원미디어 모델", ("재료 수집 실패: " + " · ".join(dead + warn))[:160])
        print("[dwmodel] 실패 — " + " · ".join(dead + warn))
        sys.exit(1)
    # 부분 실패는 데이터를 저장하되 사유를 남긴다(runstep 은 성공 종료 때 수집기가 쓴 경고를 지우지 않는다)
    note_health("대원미디어 모델", (" · ".join(warn))[:160] if warn else None)

    out = {"asOf": datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"), "stock": "대원미디어",
           "fin": fin, "seg": seg, "det": det, "imp": imp, "reclass": notes, "segCum": seg_cum,
           "detCum": det_cum, "src": src}
    if warn:
        print("  경고:", " · ".join(warn))
    for k in sorted(fin)[-6:]:
        f, s = fin[k], seg.get(k, {})
        chk = sum(v[0] for v in s.values())
        print(f"  {k} 매출 {f.get('rev', 0):6.1f} 영업 {f.get('op', 0):5.1f} 순 {f.get('npp', 0):5.1f} | 부문 합 {chk:6.1f} · "
              + " ".join(f"{n[:2]} {v[0]:.1f}/{v[1]:.1f}" for n, v in s.items()))
    for k in sorted(det)[-4:]:
        d = det[k]
        print(f"  {k} 세부 · 카드(유통 제품) {d.get('rt', {}).get('제품', [0, 0])[1]:.1f} · 원가 "
              + " ".join(f"{n} {v:.1f}" for n, v in d.get("cg", {}).items()) + " · 판관비 "
              + " ".join(f"{n} {v:.1f}" for n, v in d.get("sg", {}).items()))
    if "--dry-run" in sys.argv:
        return
    if imp.get("jpToy"):
        ks = sorted(imp["jpToy"])[-4:]
        print("  수입($M) 일본 완구", {k: imp["jpToy"][k] for k in ks}, "· 중국 피규어", {k: imp["cnFig"].get(k) for k in ks})
        print("  수입($M) 닌텐도 본체(중국)", {k: imp.get("nsHw", {}).get(k) for k in ks}, "· 게임카드(일본)", {k: imp.get("nsSw", {}).get(k) for k in ks})
        print("  시군구 수입($M) 용산 완구", {k: imp.get("ysToy", {}).get(k) for k in ks}, "· 중구 게임기", {k: imp.get("jgNs", {}).get(k) for k in ks})
    if all(old.get(k) == out.get(k) for k in ("fin", "seg", "det", "src", "reclass", "imp")):
        print("변동 없음 — index.html 그대로 둠")
        return
    open(HTML, "w", encoding="utf-8").write(C2._put(html, "DWMODEL", out))
    print(f"[OK] DWMODEL 갱신 · 손익 {len(fin)}분기 · 부문 {len(seg)}분기")


if __name__ == "__main__":
    main()
