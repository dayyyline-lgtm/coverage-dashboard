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

def raw(rcp):
    b = get(f"document.xml?rcept_no={rcp}", 120)
    z = zipfile.ZipFile(io.BytesIO(b))
    return {n: z.read(n) for n in z.namelist()}

def main():
    import gzip
    corps = json.load(open(f"{OUT}/corps.json", encoding="utf-8"))
    clean = lambda n: re.sub(r"\[.*?\]", "", n).strip()
    os.makedirs(f"{OUT}/raw", exist_ok=True)
    for w in [w for w in os.environ.get("PROBE_NAMES", "").split(",") if w]:
        cc = next((k for k, c in corps.items() if c["name"] == w), None)
        if not cc: log("없음", w); continue
        c = corps[cc]
        for tag, nm in (("pros", "투자설명서"), ("rep", "증권발행실적보고서")):
            fs = [f for f in c["filings"] if clean(f[1]) == nm]
            if not fs: continue
            f = fs[-1]
            try:
                files = raw(f[2])
            except Exception as ex:
                log("fail", w, tag, _safe(ex)); continue
            for n, b in files.items():
                if K.encode() in b: log("키 흔적", w); continue
                open(f"{OUT}/raw/{w}_{tag}_{f[2]}_{n}.gz", "wb").write(gzip.compress(b))
            log("raw", w, tag, f[2], [len(b) for b in files.values()])
            time.sleep(0.3)

try:
    main()
except Exception as e:
    log("ERROR", _safe(e))
