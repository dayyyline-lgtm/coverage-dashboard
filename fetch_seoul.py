"""서울시 상권분석서비스 — 상권별·업종별 카드 추정매출(분기) -> index.html 의  const SEOULSALES = {...};   (2026-11-03)

서울 열린데이터광장 OA-15572 '서울시 상권분석서비스(추정매출-상권)' · 서비스 VwsmTrdarSelngQq · 제공 서울신용보증재단 · 원천 카드사 매출.
행 = (분기 STDR_YYQU_CD · 상권 TRDAR_CD · 업종 SVC_INDUTY_CD_NM) 하나. 분기에 약 2.1만 행 → 1,000행씩 받는다.
  · THSMON_SELNG_AMT = 그 분기 추정 매출(원) · THSMON_SELNG_CO = 건수 (이름은 '당월' 이지만 분기 집계다)
  · 상권 구분 TRDAR_SE_CD: A 골목 · D 발달 · R 전통시장 · U 관광특구(명동·이태원·동대문·종로청계·잠실·강남 마이스)
  · 서울 '상권' 안 매출만이다(상권 밖 가게는 없다) — 서울 전체 매출이 아니라 같은 표본의 추이로 읽을 것.
업종마다 분기 합계 · 관광특구 합계 · 여성 매출 · 20대 매출을 쌓는다. 화면은 app.js injectSeoulTrends(작년 같은 분기와 비교).

키가 필요 없다(2026-12-23 사용자 "제대로 돌아가게") — 열린데이터광장 화면의 '내려받기'가 쓰는 공개 주소 두 개를 쓴다. 전에는 인증키를 기다리느라 내내 비어 있었다.
  ① 연도 파일 zip(2021~) = datafile.seoul.go.kr/bigfile/iot/inf/nio_download.do  (첫 회차 · 빠진 옛 분기 채울 때만)
  ② Sheet CSV(작년 1분기~지금까지 · 약 59MB · 16초) = …/bigfile/iot/sheet/csv/download.do  (새 분기가 나왔을 만할 때만)
분기 자료는 다음 분기 셋째 달쯤 올라온다(2026-09-11 에 2Q26) → 분기가 끝나고 65일이 지났는데 아직 없으면 하루 한 번 받아 본다.

python fetch_seoul.py            # 새 분기가 나올 때가 됐으면 받는다
python fetch_seoul.py --force    # 바로 받기
"""
import csv, datetime, io, json, os, re, sys, tempfile, urllib.parse, urllib.request, zipfile

from collector_health import note_health, ua

KST = datetime.timezone(datetime.timedelta(hours=9))
HTML = "public/index.html"
BASE = "https://datafile.seoul.go.kr/bigfile/iot/"
PAGE = "https://data.seoul.go.kr/dataList/OA-15572/S/1/datasetView.do"
ZIPS = {"2021": "47", "2022": "48", "2023": "49", "2024": "50", "2025": "51"}      # 연도 파일 번호(화면 downloadFile)
FIRST = "20211"
LAG_DAYS = 65
TRIED = ".cache/seoul_tried.txt"      # 허탕 친 날짜(저장소엔 안 올라간다)
MIN_ROWS = 15000           # 분기마다 2.1만 행 안팎 — 이보다 적으면 덜 올라온 것이라 버린다


def _post(path, form):
    req = urllib.request.Request(BASE + path, data=urllib.parse.urlencode(form).encode(), headers=ua(referer=PAGE, doc=True))
    f = tempfile.TemporaryFile()
    with urllib.request.urlopen(req, timeout=90) as r:
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b)
    f.seek(0)
    return f


def reduce_rows(fh):
    """CSV(cp949) → {분기: {업종: [매출 억, 건수, 관광특구 억, 여성 억, 20대 억]}} · 행 수"""
    rd = csv.reader(io.TextIOWrapper(fh, encoding="cp949", errors="replace", newline=""))
    head = next(rd)
    ix = {}
    for key, want in (("q", "기준_년분기_코드"), ("se", "상권_구분_코드"), ("nm", "서비스_업종_코드_명"), ("amt", "당월_매출_금액"),
                      ("cnt", "당월_매출_건수"), ("f", "여성_매출_금액"), ("a20", "연령대_20_매출_금액")):
        if want not in head:
            raise RuntimeError(f"칸 이름이 바뀜: {want} 없음")
        ix[key] = head.index(want)
    fl = lambda x: float(x or 0)
    agg, n = {}, {}
    for r in rd:
        if len(r) < len(head):
            continue
        q, nm = r[ix["q"]], r[ix["nm"]].strip()
        if not nm:
            continue
        n[q] = n.get(q, 0) + 1
        g = agg.setdefault(q, {}).setdefault(nm, [0.0] * 5)
        amt = fl(r[ix["amt"]])
        g[0] += amt; g[1] += fl(r[ix["cnt"]])
        if r[ix["se"]] == "U":
            g[2] += amt
        g[3] += fl(r[ix["f"]]); g[4] += fl(r[ix["a20"]])
    out = {q: {k: [round(v[0] / 1e8, 1), round(v[1]), round(v[2] / 1e8, 1), round(v[3] / 1e8, 1), round(v[4] / 1e8, 1)]
               for k, v in d.items()} for q, d in agg.items() if n[q] >= MIN_ROWS}
    return out, n


def from_zip(year):
    z = zipfile.ZipFile(_post("inf/nio_download.do?useCache=false", {"infId": "OA-15572", "seq": ZIPS[year], "infSeq": "3", "seqNo": ""}))
    with z.open(z.infolist()[0]) as fh:
        return reduce_rows(fh)


def from_sheet():
    # 값은 전부 화면의 폼이 보내는 기본값 그대로다(작년 1분기부터)
    return reduce_rows(_post("sheet/csv/download.do", {
        "srvType": "S", "infId": "OA-15572", "serviceKind": "1", "pageNo": "1", "gridTotalCnt": "", "ssUserId": "SAMPLE_VIEW",
        "strWhere": " AND STDR_YYQU_CD > TO_CHAR(ADD_MONTHS(now(), -12), 'YYYY')", "strOrderby": "STDR_YYQU_CD DESC", "filterCol": "", "txtFilter": ""}))


def quarters(first, last):
    y, q = int(first[:4]), int(first[4])
    out = []
    while f"{y}{q}" <= last:
        out.append(f"{y}{q}")
        q += 1
        if q > 4:
            y, q = y + 1, 1
    return out


def expected(today):
    """끝난 지 65일이 지난 마지막 분기 — 이건 있어야 한다."""
    d = today - datetime.timedelta(days=LAG_DAYS)
    y, q = d.year, (d.month - 1) // 3          # d 가 든 분기의 바로 앞 분기
    return f"{y}{q}" if q else f"{y - 1}4"


def main():
    now = datetime.datetime.now(KST)
    html = open(HTML, encoding="utf-8").read()
    m = re.search(r"^const SEOULSALES = (\{.*?\});$", html, re.M | re.S)
    old = json.loads(m.group(1)) if m else {}
    have = dict(old.get("q") or {})
    exp, before = expected(now.date()), json.dumps(have, sort_keys=True)
    miss = [q for q in quarters(FIRST, exp) if q not in have]
    if not miss and "--force" not in sys.argv:
        print(f"[서울 상권] {max(have)} 까지 있음 — 다음 분기 공개 전이라 생략"); note_health("서울 상권 추정매출", None); return
    # 다음 분기를 기다리는 동안엔 하루 한 번만 받아 본다(집 PC 는 하루 네 번 돈다 · 파일이 59MB)
    today = now.strftime("%Y-%m-%d")
    if "--force" not in sys.argv and os.path.exists(TRIED) and open(TRIED, encoding="utf-8").read().strip() == today:
        print(f"[서울 상권] {miss[-1]} 아직 없음 — 오늘은 이미 봤다"); return
    bad = []
    jobs = [("zip " + y, lambda y=y: from_zip(y)) for y in ZIPS if any(q[:4] == y for q in miss)]
    if "--force" in sys.argv or any(q[:4] not in ZIPS for q in miss):
        jobs.append(("sheet", from_sheet))                      # 새 값이 이긴다(작년 분기 수정 반영)
    for name, job in jobs:
        try:
            agg, n = job()
        except Exception as e:
            bad.append(f"{name} {type(e).__name__}: {str(e)[:80]}"); print(f"[서울 상권] {name} 실패: {str(e)[:150]}"); continue
        have.update(agg)
        print(f"[서울 상권] {name} · " + " · ".join(f"{q} {n[q]:,}행 화장품 {agg[q].get('화장품', ['-'])[0]}억" if q in agg else f"{q} 행 부족 {n[q]:,} 버림" for q in sorted(n)))
    note_health("서울 상권 추정매출", "; ".join(bad) if bad else None)
    if json.dumps(have, sort_keys=True) == before:
        if not bad:
            os.makedirs(os.path.dirname(TRIED), exist_ok=True)
            with open(TRIED, "w", encoding="utf-8") as f:
                f.write(today)
        print("[서울 상권] 새 분기 없음"); return
    out = {"asOf": now.strftime("%Y-%m-%d %H:%M KST"),
           "cols": ["매출(억원)", "건수", "관광특구 매출(억원)", "여성 매출(억원)", "20대 매출(억원)"],
           "q": dict(sorted(have.items())),
           "note": "서울시 상권분석서비스(추정매출-상권) OA-15572 · 서울신용보증재단 · 카드사 매출 기반 추정 · 서울 상권 안 가게만 · 분기"}
    block = "const SEOULSALES = " + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";"
    if m:
        html = html[:m.start()] + block + html[m.end():]
    else:
        a = re.search(r"^const TREND = ", html, re.M)
        html = html[:a.start()] + block + "\n" + html[a.start():]
    open(HTML, "w", encoding="utf-8").write(html)
    print(f"[서울 상권] 블록 갱신 {len(block) // 1024}KB · 분기 {len(have)}")


if __name__ == "__main__":
    main()
