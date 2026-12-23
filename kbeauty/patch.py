#!/usr/bin/env python3
"""패치·겔마스크 SKU 전체 → public/data/patchgel.json (2026-12-23 · 사용자 "패치류·겔마스크류 싹 정리해서 그 사업자들 SKU 전체의 동향을 추적")

재료
  data/patch/keepa-us.txt.gz  아마존 미국 — patch_keepa.js 덤프(__PK.text · 36개월을 매번 통째로 다시 받는다 → 파일 하나를 갈아 끼운다)
  data/patch/tt-us.json.gz    틱톡샵 미국 — fastmoss_patch.js 덤프를 날짜로 이어 붙인 것(--tt 로 더한다)
쓰는 법
  python3 kbeauty/patch.py                       블록 파일 다시 만들기
  python3 kbeauty/patch.py --keepa <텍스트>      Keepa 덤프 갈아 끼우고 다시
  python3 kbeauty/patch.py --tt <텍스트> [...]   틱톡샵 덤프 더하고 다시
화면 = 화장품 트렌드 탭 '국면' 칸 맨 아래 #cosPatch(app.js renderCosPatch · 파일은 그 칸을 열 때만 받는다) — index.html 블록이 아니라 다른 수집과 충돌하지 않는다.

판매량 = 그달 배지('지난 달 N+ 구매') 구간 안을 판매 순위로 보정한 값(국면 지도와 같은 식) · 10만+ 배지는 위가 막혀 10만으로 센다(하한 · CLAUDE.md Keepa 원칙 4).
"""
import collections, datetime as dt, gzip, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "data", "patch")
KF, TF = os.path.join(D, "keepa-us.txt.gz"), os.path.join(D, "tt-us.json.gz")
OUT = os.path.join(HERE, "..", "public", "data", "patchgel.json")
CAP = 100000


def H(t):
    h = 0
    for c in t:
        h = (h * 31 + ord(c)) % 1000000007
    return h


# ── 분류 ─────────────────────────────────────────────────────────────
def I(p):
    return re.compile(p, re.I)


TYPES = [("eye", "아이패치"), ("face", "얼굴 겔마스크"), ("acne", "여드름패치"), ("local", "주름·목·입 패치"), ("micro", "마이크로니들"), ("nose", "코패치·코팩")]
X = [
    ("수면안대·온열·기기", I(r"sleep (eye )?mask|sleeping (eye )?mask(?!.*(gel|collagen|hydrogel))|blackout|blindfold|heated|steam|warm(ing)? eye|\bled\b|red light|(silk|satin).{0,25}(eye|sleep)|(eye|sleep) mask.{0,20}(silk|satin)|weighted|electric|massager|usb|reusable.{0,30}(cooling|gel bead|ice)|gel bead|ice pack|cooling (gel )?(eye|face) mask.{0,40}(reusable|ice|bead)|cold (compress|pack)|hot cold|microcurrent|cryo|ice roller|contact lens|eye wash|dry eye|compress")),
    ("재사용 실리콘·벨트", I(r"silicone (eye|under|wrinkle|forehead|face|scar|patch|pad|anti)|reusable (silicone|under eye|eye (mask|patch|pad))|face (belt|strap|lift(ing)? (tape|strap|belt))|v.?line (belt|strap)|chin.?strap|scar (sheet|tape|patch|gel)|mouth tape|kinesi|bra\b")),
    ("헤어·바디·속눈썹·의약", I(r"\bhair\b(?!.*removal)|foot (mask|patch|peel)|(?<!crow.s )(?<!crows )feet(?! line)|lash (extension|lift|pad)|eyelash (extension|gel)|lash curler|motion sickness|nicotine|weight|sleep patch|melatonin|vitamin patch|energy patch|detox|pain relie|heating|callus|corn |wart|bunion|bug bite|mosquito|tattoo|iron.on|embroider|sew.on|nipple|sticker sheet|lidocaine|menopause|hormone|glp|castor oil pack")),
    ("필오프·클레이·세안", I(r"peel.?off (mask|face|facial|black)|clay|mud mask|rubber mask|modeling mask|jelly mask powder|powder|charcoal mask|bubble mask|wash.?off|cleanser|scrub|tool|vacuum|extractor|applicator|brush|headband|spatula")),
    ("크림·세럼", I(r"\b(cream|serum|lotion|moisturizer|ampoule|essence|stick|roller|toner|oil|balm|sunscreen|capsules?|gummies|supplement|peptides? drink)\b")),
]
MASKW = I(r"mask|patch|pad\b|pads\b|strip|sheet|dots?\b|sticker|tape|microdart|needle|hydrocolloid|hydro.?star|gels\b")
T = [
    ("micro", I(r"micro.?(needle|dart|point|structure|spear|cone|crystal|channel)|microneedling|dissolv(ing|able).{0,20}(needle|patch|dart)|needle patch|spicule patch")),
    ("acne", I(r"pimple|acne|zit|blemish|breakout|spot (patch|dot|treatment patch)|hydrocolloid|starface|mighty patch|hydro.?star|whitehead|spot cover|master patch|invisible patch")),
    ("nose", I(r"pore (strip|cleans|patch)|nose (strip|patch|pore|mask)|blackhead")),
    ("eye", I(r"under.?eye|eye (mask|patch).{0,12}(&|and|\+).{0,6}lip|lip mask.{0,8}(&|and|\+).{0,6}(eye|lip)|lip and eye")),
    ("lip", I(r"\blips?\b.{0,20}(mask|patch|gel|sheet)|lip (mask|patch)")),
    ("eye", I(r"under.?eye|\beyes?\b|eye (gel|patch|mask|pad)|dark circle|puffy|crow.?s? feet")),
    ("local", I(r"forehead|smile line|nasolabial|laugh line|frown|wrinkle (patch|pad|tape)|face tape|facial (patch|tape)|11 line|elevens|neck|chin|chest|decollet|jaw|cheek|wrinkle.*(patch|pad)|(patch|pad).*wrinkle|frownies|melting patch|gel patch|dark spot.*patch|spot serum patch|facial patches|face patch")),
    ("face", I(r"hydro.?gel|real deep|rejuvenating mask|gel (face )?mask|jelly (gel )?mask|collagen (over ?night|face|facial|deep|real deep|night|sheet|wrapping|gel|melting)?.{0,30}mask|overnight.{0,30}mask|bio.?cellulose|gel sheet|face mask|facial mask|sheet mask")),
]
GEL = I(r"hydro.?gel|rejuvenating mask|glow boosting mask|\bgel\b|jelly|bio.?collagen|melting|transparent|overnight collagen|collagen overnight|deep (collagen )?mask|collagen (over ?night|night|real deep|deep|wrapping)")


def classify(t):
    """제목 → 종류 키, 뺄 것은 '-이유'"""
    for i, (n, p) in enumerate(X[:3]):
        if p.search(t):
            if i == 2 and re.search(r"pimple|acne|zit|hydrocolloid|under eye|hydrogel", t, re.I) and not re.search(r"nicotine|motion|embroider|iron.on|foot|lash|nipple", t, re.I):
                continue
            return "-" + n
    ty = next((n for n, p in T if p.search(t)), None)
    if X[3][1].search(t) and ty in (None, "face", "nose", "acne", "lip") and not re.search(r"patch|strip|hydrocolloid|hydro.?gel|gel mask", t, re.I):
        return "-" + X[3][0]
    if ty == "nose" and re.search(r"scrub|vacuum|tool|extract|cleanser|mask", t, re.I) and not re.search(r"strip|patch", t, re.I):
        return "-" + X[3][0]
    if ty == "acne" and re.search(r"under.?eye|tired eyes", t, re.I) and not re.search(r"pimple|acne|zit|blemish|breakout", t, re.I):
        ty = "eye"
    if ty == "face" and not GEL.search(t):
        return "-일반 시트마스크"
    if ty in ("eye", "local", "acne", "micro", "lip") and not MASKW.search(t):
        return "-" + X[4][0]
    if ty in ("eye", "local") and X[4][1].search(t) and not re.search(r"patch|mask|pad|strip|tape|gels\b|sheet", t, re.I):
        return "-" + X[4][0]
    if ty == "face" and re.search(r"wrapping", t, re.I) and not re.search(r"\dea\b|\d ?sheets?|\bpcs\b|hydro.?gel|serum face mask", t, re.I):
        return "-" + X[3][0]          # '콜라겐 (나이트·오버나이트) 랩핑 마스크' = 튜브에 든 바르고 떼는 마스크
    if ty == "lip" and re.search(r"balm|sleeping|butter", t, re.I) and not re.search(r"patch|hydro.?gel|sheet|pairs|crystal|pads", t, re.I):
        return "-" + X[4][0]
    if ty == "lip":
        return "local"
    return ty or "-미분류"


# ── 브랜드 · 주인 · 제조사 ───────────────────────────────────────────
nm = lambda s: re.sub(r"[^a-z0-9]", "", (s or "").lower())
ALIAS = {"cosrxinc": "cosrx", "heroCosmetics": "mightypatch", "herocosmetics": "mightypatch", "hero": "mightypatch", "sungbooneditor": "sungboon", "vt": "vtcosmetics", "manyofactory": "manyo", "mediheal": "mediheal", "terezandhonor": "terezhonor", "biore": "biore", "bior": "biore",
         "centellian": "centellian24", "dalba": "dalbapiedmont", "peachlily": "peachslices", "elaimei": "elaimei", "yecuce": "elaimei", "zitstickainc": "zitsticka", "starface": "starfaceworld", "bodyrestore": "bodyrestore", "aprilskinus": "aprilskin", "klairs": "dearklairs", "topicals": "topicals", "peaceoutskincare": "peaceout", "raeldaily": "rael", "graceandstella": "gracestella"}
# 화면 이름 · 한국 브랜드 · 상장 주인(국면 바구니에 없는 것만 — 바구니 브랜드는 KBPH 에서 가져온다)
BR = {"mightypatch": ("마이티패치(히어로)", 0, "처치앤드와이트"), "biore": ("비오레", 0, "가오"), "neutrogena": ("뉴트로지나", 0, "켄뷰"), "gracestella": ("그레이스앤스텔라", 0, ""), "rael": ("라엘", 0, ""), "topicals": ("토피컬스", 0, ""),
      "starfaceworld": ("스타페이스", 0, ""), "peachslices": ("피치슬라이스", 0, ""), "panoxyl": ("판옥실", 0, ""), "goodmolecules": ("굿몰레큘스", 0, ""), "differin": ("디페린", 0, "갈더마"), "patchology": ("패치올로지", 0, ""), "luxunfiltered": ("럭스 언필터드", 0, ""),
      "snp": ("SNP", 1, ""), "petitfee": ("쁘띠페", 1, ""), "genabelle": ("제나벨", 1, ""), "tonymoly": ("토니모리", 1, "토니모리"), "acropass": ("아크로패스", 1, "라파스"), "drrejuall": ("닥터리쥬올", 1, ""), "dearklairs": ("클레어스", 1, ""), "dermal": ("더말", 1, ""),
      "koreanaskin": ("코리아나", 1, ""), "franz": ("프란츠", 1, ""), "medytox": ("메디톡스", 1, ""), "verafect": ("베라펙트", 1, ""), "skit": ("스킷", 1, ""), "bringgreen": ("브링그린", 1, "CJ올리브영"), "ootd": ("#OOTD", 1, ""), "leegeehaam": ("이지함", 1, ""), "derladie": ("더라디", 1, ""), "luvum": ("러븀", 1, ""), "avca": ("아브카", 1, "")}
ODM = [  # 아마존 상품 상세 Manufacturer 칸 → 겔마스크·패치 제조 사업자
    ("진코스텍", "비상장", I(r"jin\s*cos\s*tech")), ("이미인", "비상장", I(r"\bim[i1]ne\b")), ("제닉", "123330", I(r"\bgenic\b")), ("코스맥스", "192820", I(r"\bcosmax\b")), ("한국콜마·콜마스크", "161890", I(r"\bkolm")),
    ("코스메카코리아", "241710", I(r"\bcosmecc?a\b")), ("라파스", "214260", I(r"\braphas\b")), ("셀바이오휴먼텍", "318160", I(r"cell\s*bio\s*human")), ("코바스", "비상장", I(r"\bkovas\b")), ("CNF", "비상장", I(r"\bcnf\b")),
    ("YK헬스케어", "비상장", I(r"\by&?k health")), ("앤코스", "비상장", I(r"\bancors\b")), ("엔코스", "비상장", I(r"\bencos\b")), ("니코메디칼", "비상장", I(r"nico\s*medical"))]


def kbph():
    s = open(os.path.join(HERE, "..", "public", "index.html"), encoding="utf-8").read()
    m = re.search(r"const KBPH\s*=\s*(\{.*?\});?\s*$", s, re.M)
    d = json.loads(m[1])
    o = {}
    for k, v in list((d.get("meta") or {}).items()) + list(d["b"].items()):
        o[nm(k)] = (v.get("ko") or k, 1, v.get("co") or "")
    o["biodance"] = ("바이오던스", 1, "")
    return o


def brand_of(raw, title, KB):
    k = nm(raw)
    k = ALIAS.get(k, k)
    if not k or k in ("generic", "china"):
        t = nm(title)
        k = next((a for a in ("mightypatch", "herocosmetics", "medicube", "biodance", "topicals") if t.startswith(a) or a in t[:40]), "")
        k = ALIAS.get(k, k)
        if not k:
            return "", "(브랜드 칸 없음)", 0, ""
    if k in BR:
        return (k,) + BR[k]
    if k in KB:
        return (k,) + KB[k]
    return k, (raw or k).strip()[:28], 0, ""


def keepa(KB):
    t = gzip.open(KF, "rt", encoding="utf-8").read()
    L = t.split("\n")
    h = L[0].split("|")
    asof, m0, n = h[2], h[3], int(h[4])
    end = L[-1].split("|")
    if end[0] != "END":
        raise SystemExit("덤프 끝(END) 없음")
    y, m = map(int, m0.split("-"))
    months = [f"{y + (m - 1 + i) // 12}-{(m - 1 + i) % 12 + 1:02d}" for i in range(36)]
    C = "a par q b man leaf itk fb ld px rv rt rk bs m mf t".split()
    rows, ex = [], collections.defaultdict(lambda: [0, 0])
    d36 = lambda s: [int(x, 36) if x else 0 for x in s.split(",")]
    for l in L[1:-1]:
        p = l.split("|", 16)
        if len(p) != 17:
            raise SystemExit("칸 수 어긋남: " + l[:80])
        r = dict(zip(C, p))
        r["mf"] = d36(r["mf"])
        r["u"] = [CAP if f >= CAP else v for v, f in zip(d36(r["m"]), r["mf"])]
        r["bs"] = [int(x or 0) for x in r["bs"].split(",")]
        r["px"] = [int(x or 0) / 100 for x in r["px"].split(",")]
        r["ty"] = classify(r["t"])
        if r["ty"][0] == "-":
            ex[r["ty"][1:]][0] += 1
            ex[r["ty"][1:]][1] += r["bs"][0]
            continue
        r["bk"], r["bn"], r["kr"], r["co"] = brand_of(r["b"], r["t"], KB)
        r["od"] = next((i for i, o in enumerate(ODM) if o[2].search(r["man"])), -1)
        r["jt"] = 1 if r["od"] >= 0 and sum(1 for o in ODM if o[2].search(r["man"])) > 1 else 0
        rows.append(r)
    if len(rows) + sum(v[0] for v in ex.values()) != n:
        raise SystemExit("줄 수 어긋남")
    return asof, months, rows, ex


def px_at(px, j):
    """그달 나이에 맞는 가격(30·90·180·365일 구간 평균) — patch_keepa.js 와 같은 규칙"""
    age = 0 if j == 35 else (35 - j) * 30.4 + 8
    i = 0 if j == 35 or age <= 45 else 1 if age <= 105 else 2 if age <= 195 else 3
    for k in [i] + [x for x in (0, 1, 2, 3) if x != i]:
        if px[k] > 0:
            return px[k]
    return 0


# ── 틱톡샵 ───────────────────────────────────────────────────────────
def tt_add(files):
    o = json.load(gzip.open(TF, "rt", encoding="utf-8")) if os.path.exists(TF) else {"win": [], "it": {}}
    for f in files:
        L = open(f, encoding="utf-8").read().split("\n")
        hd, end = L[0].split("|"), L[-1].split("|")
        body = "\n".join(L[:-1])
        if hd[0] != "PT" or end[0] != "END" or int(end[2]) != H(body):
            raise SystemExit(f"{f}: 덤프 검산 어긋남")
        wins = [w.split("~") for w in hd[3].split(",")]
        for w in wins:
            if w not in o["win"]:
                o["win"].append(w)
        for l in L[1:-1]:
            i, shop, sid, cat, price, lt, tu, tg, d0, us, gs, title = l.split("|", 11)
            x = o["it"].setdefault(i, {"d": {}})
            x.update(t=title, s=shop, sid=sid, c=cat, p=float(price or 0), lt=lt, tu=int(tu or 0), tg=float(tg or 0))
            a = dt.date.fromisoformat(d0)
            for k, (u, g) in enumerate(zip(us.split(","), gs.split(","))):
                if u or g:
                    x["d"][(a + dt.timedelta(k)).isoformat()] = [int(u or "0", 36), int(g or "0", 36)]
    o["win"].sort()
    with gzip.GzipFile(TF, "wb", 9, mtime=0) as g:
        g.write(json.dumps(o, ensure_ascii=False, separators=(",", ":")).encode())
    print("틱톡샵", len(o["it"]), "상품 · 구간", o["win"])


def due():
    """정기 회차가 부른다 — 마지막 회차가 14일 넘었으면 1 과 받을 것, 아니면 0"""
    asof = gzip.open(KF, "rt", encoding="utf-8").readline().split("|")[2]
    now = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=9)).date()
    k = (now - dt.date.fromisoformat(asof)).days >= 14
    wins = json.load(gzip.open(TF, "rt", encoding="utf-8"))["win"] if os.path.exists(TF) else []
    last = max((w[1] for w in wins), default="")
    t = not last or (now - dt.date.fromisoformat(last)).days >= 15
    e = now - dt.timedelta(1)
    w = [str(e - dt.timedelta(29)), str(e)]
    print(int(k or t), f"· Keepa {asof}({'받기' if k else '안 받음'}) · 틱톡샵 ~{last or '없음'}({'받기 ' + json.dumps([w]) if t else '안 받음'})")


def main():
    a = sys.argv[1:]
    if a[:1] == ["--due"]:
        return due()
    os.makedirs(D, exist_ok=True)
    if a[:1] == ["--keepa"]:
        t = open(a[1], encoding="utf-8").read()
        if not t.startswith("PK|1|") or not t.split("\n")[-1].startswith("END|"):
            raise SystemExit("Keepa 덤프가 온전하지 않다")
        with gzip.GzipFile(KF, "wb", 9, mtime=0) as g:
            g.write(t.encode())
    if a[:1] == ["--tt"]:
        tt_add(a[1:])
    KB = kbph()
    asof, M, R, ex = keepa(KB)
    tk = [t[0] for t in TYPES]
    # 싣는 SKU = 어느 달이든 500개 이상이거나 최근 두 해 합 1천 개 이상 · 나머지는 종류별 한 줄로 더한다
    brands, bi, skus, rest = [], {}, [], {k: [[0] * 36, [0] * 36, 0] for k in tk}
    for r in R:
        r["v"] = [u * px_at(r["px"], j) for j, u in enumerate(r["u"])]
    R.sort(key=lambda r: -(r["bs"][0] * 1e6 + sum(r["u"][-6:])))
    for r in R:
        if max(r["mf"]) < 500 and sum(r["u"][-24:]) < 1000:
            q = rest[r["ty"]]
            q[2] += 1
            for j in range(36):
                q[0][j] += r["u"][j]
                q[1][j] += r["v"][j]
            continue
        if r["bk"] not in bi:
            bi[r["bk"]] = len(brands)
            brands.append([r["bn"], r["kr"], r["co"]])
        t = re.sub(r"\s+", " ", r["t"]).strip()[:92]
        skus.append([r["a"], bi[r["bk"]], tk.index(r["ty"]), r["od"], t, ",".join(str(v) if v else "" for v in r["u"]), [round(p, 2) for p in r["px"]], [r["bs"][0], r["bs"][1], r["bs"][6]], int(r["rv"] or 0), int(r["rt"] or 0), r["fb"], r["jt"]])
    o = {"asOf": asof, "months": M, "types": TYPES, "odm": [[x[0], x[1]] for x in ODM], "brands": brands, "skus": skus,
         "rest": {k: [[round(x) for x in v[0]], [round(x) for x in v[1]], v[2]] for k, v in rest.items()}, "n": len(R),
         "ex": sorted(([k, v[0], v[1]] for k, v in ex.items()), key=lambda x: -x[2])}
    if os.path.exists(TF):
        o["tt"] = tt_build(KB)
    S = [sum(r["u"][j] for r in R) for j in range(36)]
    F = [sum(min(r["mf"][j], 10**9) for r in R) for j in range(36)]
    for j in range(36):
        if F[j] and S[j] / F[j] > 1.8:
            print(f"[패치 경고] {M[j]} 추정 ÷ 배지 {S[j] / F[j]:.2f}")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    s = json.dumps(o, ensure_ascii=False, separators=(",", ":"))
    open(OUT, "w", encoding="utf-8").write(s)
    print(f"{asof} · SKU {len(R)}(실음 {len(skus)}) · 브랜드 {len(brands)} · {len(s) / 1e3:.0f}KB · 월 추정 {[round(x / 1e3) for x in S[-14:]]}천 · 추정÷배지 {S[-2] / F[-2]:.2f}")


def tt_build(KB):
    o = json.load(gzip.open(TF, "rt", encoding="utf-8"))
    return tt_block(o, KB)


CATX = re.compile(r"의류|티셔츠|후드|스웨|신발|장난감|완구|주방|패션|반려|자동차|가방|여성복|남성복|탑|바지|드레스|잠옷|양말|모자|주얼리|베개|침구|수면|아이 마스크|안마|마사지|의료|보호|영양|건강|속눈썹|메이크업|네일|기기")
KW7 = [("eye", "patch"), ("hydrogel", "mask"), ("collagen", "mask"), ("pimple", "patch"), ("eye", "mask"), ("gel", "mask"), ("wrinkle", "patch")]
# ↑ 지난 구간(2026-12-23 에 한꺼번에 받은 셋)은 이 검색어 7개로만 받았고 첫 구간만 17개였다 → 구간끼리는 제목이 이 조건에 드는 상품끼리만 견준다(지난 구간 상품 191개 중 187개가 통과)
TMIN = 150          # 구간끼리 견줄 때 두 구간 모두 이만큼 팔린 상품만(지난 구간은 꼬리를 덜 받았다)


def tt_brand(shop, title, KB):
    """틱톡샵은 브랜드 칸이 없다 → 샵 이름·제목 앞쪽에서 아는 브랜드를 찾는다. 못 찾으면 샵 이름."""
    a, b = nm(shop), nm(title)[:70]
    names = {**{k: v for k, v in KB.items()}, **BR}
    for k in sorted((k for k in names if len(k) >= 4), key=len, reverse=True):
        if a.startswith(k) or b.startswith(k) or (len(k) >= 6 and (k in a or k in b)):
            return names[k][0], names[k][1], names[k][2]
    for k, v in ALIAS.items():
        if len(k) >= 6 and (k.lower() in a or k.lower() in b[:30]) and v in names:
            return names[v][0], names[v][1], names[v][2]
    return shop.strip()[:28], 0, ""


def tt_block(o, KB):
    tk = [t[0] for t in TYPES]
    D1 = lambda s, k: (dt.date.fromisoformat(s) + dt.timedelta(k)).isoformat()
    cov = {D1(a, k) for a, b in o["win"] for k in range((dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days + 1)}   # 받은 날 전부(구간은 겹쳐도 된다)
    end = max(cov)
    w30 = lambda k: (lambda w: w if all(D1(w[0], i) in cov for i in range(30)) else None)([D1(end, -k - 29), D1(end, -k)])
    cur, prev, ly = [D1(end, -29), end], w30(30), w30(365)
    a0 = end                                      # 끝에서 빈틈없이 이어진 첫날
    while D1(a0, -1) in cov:
        a0 = D1(a0, -1)
    W = [cur, prev, ly]
    nd = (dt.date.fromisoformat(cur[1]) - dt.date.fromisoformat(a0)).days + 1
    step = 7 if nd >= 56 else 1
    nb = nd // step
    st = D1(cur[1], -(nb * step) + 1)
    bk = [D1(st, i * step) for i in range(nb)]
    items, ex, blank = [], collections.defaultdict(lambda: [0, 0]), 0
    for i, x in o["it"].items():
        q = lambda w: [sum(v[z] for d, v in x["d"].items() if w[0] <= d <= w[1]) for z in (0, 1)] if w else [0, 0]
        w3 = [q(w) for w in W]
        ty = classify(x["t"])
        if ty[0] != "-" and (CATX.search(x["c"]) or re.search(r"balaclava|gaiter|fleece|headphone|winter sports|scarf|goggle|helmet", x["t"], re.I)):
            ty = "-카테고리가 다른 것(수면안대·베개 등)"
        if ty[0] == "-":
            ex[ty[1:]][0] += 1
            ex[ty[1:]][1] += w3[0][0]
            continue
        low = x["t"].lower()
        cmp_ = int(any(all(w in low for w in k) for k in KW7))
        u, g = [0] * nb, [0] * nb                  # 이어진 구간의 주별 — 같은 조건(검색어 7개 · 그 30일에 TMIN 개↑)만
        seen = set()
        for w in o["win"] if cmp_ else []:
            if q(w)[0] < TMIN:
                continue
            for d, v in x["d"].items():
                if w[0] <= d <= w[1] and st <= d <= cur[1] and d not in seen:
                    seen.add(d)
                    k = (dt.date.fromisoformat(d) - dt.date.fromisoformat(st)).days // step
                    u[k] += v[0]
                    g[k] += v[1]
        bn, kr, co = tt_brand(x["s"], x["t"], KB)
        items.append([i, tk.index(ty), bn, kr, co, x["s"][:30], re.sub(r"\s+", " ", x["t"]).strip()[:92], x["p"], dt.datetime.fromtimestamp(int(x["lt"]), dt.timezone.utc).strftime("%Y-%m-%d") if x["lt"].isdigit() else x["lt"][:10], x["tu"],
                      [w[0] for w in w3], [round(w[1]) for w in w3], ",".join(str(v) if v else "" for v in u), ",".join(str(round(v)) if v else "" for v in g), cmp_])
    items.sort(key=lambda r: -r[10][0])
    print("틱톡샵 상품", len(items), "/", len(o["it"]), "· 30일", {TYPES[k][1]: sum(r[10][0] for r in items if r[1] == k) for k in range(len(TYPES))}, "· 뺌", {k: tuple(v) for k, v in ex.items()})
    return {"end": cur[1], "win": W, "step": step, "bk": bk, "tmin": TMIN, "n": len(items), "it": items, "ex": sorted(([k, v[0], v[1]] for k, v in ex.items()), key=lambda r: -r[2])}


if __name__ == "__main__":
    main()
