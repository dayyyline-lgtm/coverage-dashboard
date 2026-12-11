# -*- coding: utf-8 -*-
"""락업 수집기 개발용 탐침(일회성) — DART 지분증권 발행공시 목록과 원문 표 모양을 본다. 결과: lockup/probe/
   ⚠ 공개 저장소에 커밋되는 결과물이라 API 키·요청 주소는 절대 출력·저장하지 않는다(_safe 로 걸러 낸다)."""
import os, sys, json, re, io, zipfile, time, datetime, urllib.request, collections
K = os.environ["DART_API_KEY"]
OUT = "lockup/probe"; os.makedirs(OUT, exist_ok=True)

def _safe(s):
    s = str(s)
    if K: s = s.replace(K, "***")
    return re.sub(r"crtfc_key=[^&\s]+", "crtfc_key=***", s)

def get(path, t=30):
    """path = 'list.json?...' (키는 여기서만 붙인다)."""
    u = f"https://opendart.fss.or.kr/api/{path}" + ("&" if "?" in path else "?") + f"crtfc_key={K}"
    for i in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=t).read()
        except Exception as e:
            log("retry", path.split("?")[0], _safe(type(e).__name__)); time.sleep(2)
    raise RuntimeError("fail " + path.split("?")[0])

def lst(**p):
    out = []; page = 1
    while True:
        q = "&".join(f"{k}={v}" for k, v in p.items())
        d = json.loads(get(f"list.json?{q}&page_no={page}&page_count=100"))
        if d.get("status") != "000":
            log("status", d.get("status"), _safe(d.get("message")), p); break
        out += d["list"]
        if page >= int(d.get("total_page", 1)): break
        page += 1; time.sleep(0.15)
    return out

def text(rcp):
    raw = get(f"document.xml?rcept_no={rcp}", 120)
    try:
        z = zipfile.ZipFile(io.BytesIO(raw))
    except Exception:
        return "NOZIP " + _safe(raw[:300].decode("utf-8", "replace"))
    parts = []
    for n in z.namelist():
        b = z.read(n); s = None
        for enc in ("utf-8", "cp949"):
            try: s = b.decode(enc); break
            except UnicodeDecodeError: pass
        s = re.sub(r"(?is)<style.*?</style>", " ", s or "")
        s = re.sub(r"(?i)</(TD|TE|TH|TU)>", " | ", s)
        s = re.sub(r"(?i)</TR>", "\n", s)
        s = re.sub(r"(?i)<(BR|/P|/TITLE|/SECTION-\d|TABLE)[^>]*>", "\n", s)
        s = re.sub(r"<[^>]+>", " ", s)
        s = s.replace("&nbsp;", " ").replace("&amp;", "&").replace("&cr;", "\n")
        s = re.sub(r"[ \t]+", " ", s); s = re.sub(r"\n\s*\n+", "\n", s)
        parts.append(f"##### FILE {n}\n{s}")
    return _safe("\n".join(parts))

T0 = time.time()
def log(*a):
    print(f"[{time.time()-T0:6.1f}s]", *a, flush=True)
    open(f"{OUT}/log.txt", "a", encoding="utf-8").write(_safe(" ".join(map(str, a))) + "\n")

def main():
    items = json.load(open(f"{OUT}/list_c001.json", encoding="utf-8"))
    by = collections.defaultdict(list)
    for i in items: by[i["corp_code"]].append(i)
    clean = lambda n: re.sub(r"\[.*?\]", "", n).strip()
    corps = {}
    for cc, its in by.items():
        nms = [clean(i["report_nm"]) for i in its]
        nm = its[0]["corp_name"]
        if not ("증권신고서(지분증권)" in nms and "증권발행실적보고서" in nms and "투자설명서" in nms): continue
        if "스팩" in nm or "기업인수목적" in nm: continue
        sd = min(i["rcept_dt"] for i in its if clean(i["report_nm"]) == "증권신고서(지분증권)")
        try:
            c = json.loads(get(f"company.json?corp_code={cc}"))
        except Exception as ex:
            c = {"err": _safe(ex)}
        b = (datetime.datetime.strptime(sd, "%Y%m%d") - datetime.timedelta(days=400)).strftime("%Y%m%d")
        try:
            a = json.loads(get(f"list.json?corp_code={cc}&bgn_de={b}&end_de={sd}&pblntf_ty=A&page_count=10"))
            na = int(a.get("total_count", 0)) if a.get("status") == "000" else 0
        except Exception:
            na = -1
        corps[cc] = {"name": nm, "cls": c.get("corp_cls"), "stock": c.get("stock_code"), "ind": c.get("induty_code"),
                     "est": c.get("est_dt"), "first_sr": sd, "periodic_before": na,
                     "filings": [[i["rcept_dt"], i["report_nm"], i["rcept_no"]] for i in sorted(its, key=lambda x: x["rcept_no"])]}
        time.sleep(0.1)
    json.dump(corps, open(f"{OUT}/corps.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    log("corps", len(corps), "정기공시 없음(IPO 후보)", sum(1 for c in corps.values() if c["periodic_before"] == 0))
    want = [w for w in os.environ.get("PROBE_NAMES", "").split(",") if w]
    for w in want:
        cc = next((k for k, c in corps.items() if c["name"] == w), None)
        if not cc: log("없음", w); continue
        c = corps[cc]
        pros = [f for f in c["filings"] if clean(f[1]) == "투자설명서"]
        rep = [f for f in c["filings"] if clean(f[1]) == "증권발행실적보고서"]
        for tag, f in (("pros", pros[-1] if pros else None), ("rep", rep[-1] if rep else None)):
            if not f: continue
            t = text(f[2])
            open(f"{OUT}/{c['name']}_{tag}_{f[2]}.txt", "w", encoding="utf-8").write(t)
            log("dump", c["name"], tag, f[1], len(t))
            time.sleep(0.3)

try:
    main()
except Exception as e:
    log("ERROR", _safe(e))
