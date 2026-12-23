"""통계청(국가데이터처) 온라인쇼핑동향 — 상품군별 온라인쇼핑 거래액(월) -> index.html 의  const KOSIS = {...};   (2026-11-03)

KOSIS 공유서비스(OpenAPI) 통계표 DT_1KE10051 '온라인쇼핑몰 운영형태별/상품군별거래액'(orgId 101 · 백만원 · 월 · 다음다음 달 초 공표).
운영형태 '계' 만 쓴다(종합몰·전문몰 갈래는 버린다). 화장품·음식료품·의복·여행·아동유아용품·음반 같은 상품군을
그 업종 종목들의 트렌드 탭에 '온라인쇼핑 거래액' 으로 붙인다(app.js injectKosisTrends · 작년 같은 달과 비교).

키가 필요 없다(2026-12-23) — KOSIS 통계표 화면이 표를 그릴 때 부르는 공개 주소(statHtml/html.do)에 화면과 같은 칸을 보낸다(robots.txt 허용).
전에는 인증키를 기다리느라 내내 비어 있었다. 요청은 새 달이 나올 때가 된 날에만 한두 건이다.
N월치는 N+2월 초에 나온다(2026-10 → 2026-12-01). 새 달이 나오면 최근 13개월을 다시 받아 잠정치 수정을 반영한다.

python fetch_kosis.py            # 새 달이 나올 때가 됐으면 받는다
python fetch_kosis.py --force    # 바로 받기
"""
import datetime, gzip, json, re, sys, time, urllib.parse, urllib.request

from collector_health import note_health, ua

KST = datetime.timezone(datetime.timedelta(hours=9))
HTML = "public/index.html"
TBL, NM = "DT_1KE10051", "온라인쇼핑몰 운영형태별/상품군별 거래액"
BASE = "https://kosis.kr/statHtml/"
START = "2018-01"
CODES = ["%03d" % i for i in range(24)]          # 상품군(합계 000 ~ 기타 023) · 운영형태 '계' = 00


def months(a, b):
    y, m = int(a[:4]), int(a[5:])
    out = []
    while f"{y}-{m:02d}" <= b:
        out.append(f"{y}-{m:02d}")
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out


def shift(ym, n):
    k = int(ym[:4]) * 12 + int(ym[5:]) - 1 + n
    return f"{k // 12}-{k % 12 + 1:02d}"


def fetch_table(ms):
    """달 목록 → {상품군: {YYYY-MM: 백만원}}. 아직 안 나온 달은 표에 없다."""
    fl = [{"targetId": "PRD", "targetValue": "", "prdValue": "M," + ",".join(m.replace("-", "") for m in reversed(ms)) + ",@"},
          {"targetId": "ITM_ID", "targetValue": "T20", "prdValue": ""}]
    fl += [{"targetId": "OV_L1_ID", "targetValue": c, "prdValue": ""} for c in CODES]
    fl += [{"targetId": "OV_L2_ID", "targetValue": "00", "prdValue": ""}]
    form = {"orgId": "101", "tblId": TBL, "colAxis": "TIME", "rowAxis": "A,C", "debug": "", "highLightStr": "",
            "classAllArr": '[{"objVarId":"A","ovlSn":"1"},{"objVarId":"C","ovlSn":"2"}]', "fieldList": json.dumps(fl)}
    req = urllib.request.Request(BASE + "html.do", data=urllib.parse.urlencode(form).encode(),
                                 headers={**ua(referer=f"{BASE}statHtml.do?orgId=101&tblId={TBL}"), "X-Requested-With": "XMLHttpRequest"})
    with urllib.request.urlopen(req, timeout=60) as r:
        b = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            b = gzip.decompress(b)
    d = json.loads(b.decode("utf-8", "replace"))
    h = next((x for x in (d.get("result") or []) if isinstance(x, str) and "<tbody>" in x), "")      # 같은 표가 두 번 온다 — 하나만
    if not h:
        raise RuntimeError(f"표가 비어 옴: {d.get('errMsg')}")
    cols = [f"{c[:4]}-{c[4:]}" for c in re.findall(r"<th[^>]*name='M(\d{6})'", h)]
    s = {}
    for tr in re.findall(r"<tr>(.*?)</tr>", h[h.find("<tbody>"):], re.S):
        head = re.findall(r"<td class='[^']*trHeader[^']*' title='([^']*)'", tr)
        vals = re.findall(r"<td class='value[^']*' title='([^']*)'", tr)
        if not head or not vals:
            continue
        if head[-1] != "계" or len(vals) != len(cols):
            raise RuntimeError(f"표 모양이 바뀜: {head} 값 {len(vals)}칸 / 달 {len(cols)}")
        row = {c: float(v.replace(",", "")) for c, v in zip(cols, vals) if re.fullmatch(r"-?[\d,.]+", v)}
        s[head[0]] = row
    return s


def check(s):
    """상품군 합 = 합계(±0.5%) — 어긋나면 칸이 밀린 것이라 버린다."""
    for m, t in s["합계"].items():
        x = sum(v.get(m, 0) for k, v in s.items() if k != "합계")
        if abs(x / t - 1) > 0.005:
            raise RuntimeError(f"{m} 상품군 합 {x:,.0f} ≠ 합계 {t:,.0f}")


def main():
    now = datetime.datetime.now(KST)
    html = open(HTML, encoding="utf-8").read()
    m = re.search(r"^const KOSIS = (\{.*?\});$", html, re.M | re.S)
    old = json.loads(m.group(1)) if m else {}
    ov = (old.get("online") or {}).get("s") or {}
    last = max(ov["합계"]) if ov.get("합계") else None
    exp = shift(now.strftime("%Y-%m"), -2)
    if last and last >= exp and "--force" not in sys.argv:
        print(f"[KOSIS] {last} 까지 있음 — 다음 달치 공개 전이라 생략"); note_health("KOSIS 온라인쇼핑", None); return
    st = shift(last, -12) if last else START
    ms, new = months(st, exp), {}
    try:
        for a in range(0, len(ms), 36):          # 화면 한 번에 그리는 양을 넘지 않게 3년씩
            for k, v in fetch_table(ms[a:a + 36]).items():
                new.setdefault(k, {}).update(v)
            time.sleep(0.5)
        check(new)
    except Exception as e:
        print("[KOSIS] 실패:", str(e)[:200]); note_health("KOSIS 온라인쇼핑", f"{type(e).__name__}: {str(e)[:150]}")
        return
    s = {k: dict(v) for k, v in ov.items()}
    for k, v in new.items():
        s.setdefault(k, {}).update(v)
    s = {k: dict(sorted(v.items())) for k, v in s.items()}
    for k, v in s.items():
        print(f"[KOSIS] {k:16} {len(v)}개월 · 마지막 {max(v)} {v[max(v)]:,.0f}")
    note_health("KOSIS 온라인쇼핑", None)
    if ov == s:
        print("[KOSIS] 변동 없음"); return
    out = {"asOf": now.strftime("%Y-%m-%d %H:%M KST"),
           "online": {"tbl": TBL, "nm": NM, "unit": "백만원", "s": s},
           "note": "통계청 온라인쇼핑동향 · KOSIS DT_1KE10051 · 운영형태 계 · 상품군별 거래액(백만원) · 월 · 다음다음 달 초 공표(최근 달은 잠정)"}
    block = "const KOSIS = " + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";"
    if m:
        html = html[:m.start()] + block + html[m.end():]
    else:
        a = re.search(r"^const TREND = ", html, re.M)
        html = html[:a.start()] + block + "\n" + html[a.start():]
    open(HTML, "w", encoding="utf-8").write(html)
    print(f"[KOSIS] 블록 갱신 {len(block) // 1024}KB · 상품군 {len(s)}")


if __name__ == "__main__":
    main()
