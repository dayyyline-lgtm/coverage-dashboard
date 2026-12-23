#!/usr/bin/env python3
"""겔마스크류 SKU 한 개(한 상자)에 몇 장·몇 쌍이 들었나 (2026-12-23 · 사용자 "sku 를 가지고 생산량을 뽑아냈는지")

세는 단위 — 얼굴 겔마스크 = 장(두 조각으로 나뉜 것도 한 장) · 아이패치 = 쌍(60매 = 30쌍).
읽는 순서 — ① data/patch/packs.tsv(손으로 확인한 것) ② 제목의 장수(나라마다 다른 제목을 다 본다) ③ 같은 제품 줄에서 값이 비슷한(±35%) 상품들의 장수 가운데 가장 많이 팔린 것
           ④ 같은 제품 줄(없으면 브랜드)의 장당 값으로 나눠 흔한 묶음 수로(그 줄의 대표 장수의 배수를 먼저) ⑤ 기본값(얼굴 4장 · 아이패치 30쌍, 싼 것 5쌍). ③~⑤ 는 '짐작'으로 표시한다.
"""
import collections, csv, os, re, statistics, unicodedata

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "patch")
I = lambda p: re.compile(p, re.I)
nk = lambda t: re.sub(r"\s+", " ", unicodedata.normalize("NFKC", t or "")).strip()
N = r"(?<!\d)(?<!\d[.,])(?<!no\.)(?<!no\. )(?<!#)(\d{1,3})"          # 'No.9 Eye Patches' 의 9 는 제품 번호
PAIR = I(N + r"\s*[- ]?(?:x\s*)?(?:individual(?:ly)?\s*(?:packed|wrapped|sealed)?\s*)?(?:pairs?\b|pr\b|paare?\b|paires?\b|paia\b|pares\b|coppie\b|sets? of (?:two|2)\b|ペア|対|組|คู่|cặp|đôi|pasang)")
CUT = I(r"(?<!\d)(\d{1,3})\s*(?:p(?:a(?:ir?)?)?)?$")                                          # 제목이 130자에서 잘려 '30 Pai' · '24' 로 끝난 것
PX = I(r"\(?x ?(\d{2,3})\)")                                                           # (X60)
XTWO = I(N + r"\s*x\s*2\s*(?:stk|stück|pcs|pieces|patches|pads)\b")                  # "12 x 2 Stk." = 12쌍
XPACK = I(r"(\d{1,2})[- ]?packs?\s*\(?\s*x\s*(\d{2,3})")
PCS = I(N + r"\s*[- ]?(?:individual\s*)?(?:counts?\b|cts?\b|pcs?\b|pce\b|pieces?\b|(?:eye )?pads?\b|(?:eye |gel |hydrogel |collagen |under ?eye )?patch(?:es|s)?\b|eas?\b|stücke?\b|stk\b|pièces?\b|pezzi\b|cerotti\b|piezas?\b|parches\b|uds?\b|unidades\b|unités?\b|sheets?\b|gels\b|masks?\b|枚|매|lembar|miếng|แผ่น|ชิ้น|x\b(?! ?\d))")
PK = I(N + r"\s?pk\b")
BARE = I(r"(?<![\d.,$%])\b(120|100|60|50|48|40)\b(?!\s*(?:%|ml|g\b|mg|oz|day|min|sec|hour|hrs|stunden|years|x\b|cm|mm|k\b|\+))")
FPC = I(N + r"\s*[- ]?(?:eas?\b|pcs?\b|pieces?\b|counts?\b|cts?\b|sheets?\b|(?:face |gel |hydrogel |collagen |facial |sheet )?masks?\b|masken\b|maschere\b|masques?\b|mascarillas?\b|stücke?\b|stk\b|pièces?\b|pezzi\b|piezas?\b|uds?\b|unidades\b|unités?\b|packs?\b|pk\b|er[- ](?:pack|set)\b|枚|매|個|回分|miếng|tờ\b|แผ่น|ชิ้น|packungen|sachets?\b|treatments?\b|sets?\b)")
GX = I(r"\d+(?:[.,]\d+)?\s?(?:g|gr|ml|oz|fl\.? ?oz|floz)\.?\s*[x×*]\s*(\d{1,2})\b")            # 34g x 4
XG = I(r"\b(\d{1,2})\s*[x×*]\s*\d+(?:[.,]\d+)?\s?(?:g|gr|ml|oz)\b")                            # 4 x 34g
MULT = I(r"\b(?:pack|set|lot|bundle|box|boite(?: officiel)?|confezione|paquete|juego) (?:of|de|da|di) (\d{1,2})\b|\((\d{1,2})[- ]?(?:pack|packs|box(?:es)?|jars?|bottles?)\)|\b(\d{1,2})[- ](?:pack|packs|boxes|jars)\b|\b(\d)er[- ]?(?:pack|set)\b|(\d{1,2})\s?(?:個|点)セット|\bx(\d)\b")
TWIN = I(r"\btwin pack\b|\bduo pack\b|\bdouble pack\b")
SNAP = {"eye": [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 16, 18, 20, 24, 30, 36, 40, 45, 48, 50, 60, 72, 90, 120, 150], "face": [1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 16, 20, 24, 30]}


def eye(t, won=0):
    """제목 → 쌍. won = 원화 값(한 묶음이 단지인지 낱개인지 가릴 때만)"""
    m = MULT.search(t)
    mv = int(next(g for g in m.groups() if g)) if m else 2 if TWIN.search(t) else 0
    x = XPACK.search(t)
    if x:
        return int(x[1]) * int(x[2]) / 2
    x = XTWO.search(t)
    if x:
        return int(x[1])
    p = [int(a) for a in PAIR.findall(t) if 1 <= int(a) <= 300]
    x = CUT.search(t) if len(t) >= 124 and not p else None
    if x and int(x[1]) in (5, 6, 8, 10, 12, 15, 16, 20, 24, 30):
        p = [int(x[1])]
    if p:
        n = max(p)
        return n * (mv if 2 <= mv <= 6 and mv != n and n >= 10 and not re.search(r"variety|assort|colou?rs", t, re.I) else 1)
    p = [int(a) for a in PCS.findall(t) if 1 <= int(a) <= 300 and not (int(a) == 24 and re.search(r"24 ?k", t, re.I) and not re.search(r"24 ?(pcs|count|ct|patches|pads|ea)", t, re.I))]
    if p and max(p) >= 8:
        return max(p) / 2 * (mv if 2 <= mv <= 6 and mv != max(p) else 1)
    k = PX.search(t)
    if k:
        return int(k[1]) / 2
    k = PK.search(t)
    if k:
        return int(k[1])
    b = [int(a) for a in BARE.findall(t)]
    if b and not p:
        return b[0] / 2
    if mv >= 20:
        return mv / 2
    if mv >= 2 and won and won / mv > 15000 and not re.search(r"set of|pack of", t, re.I):          # 단지 여러 개
        return 30 * mv
    if not p and mv >= 2 and won and won / mv > 6000:          # '2 Pack' 인데 하나가 6천원 넘으면 한 쌍이 아니라 여러 쌍 든 상자 — 몇 쌍인지는 같은 제품·값으로 짐작
        return 0
    return p and max(p) or mv or 0


def face(t, won=0):
    for r in (GX, XG):
        m = r.search(t)
        if m and 1 <= int(m[1]) <= 40:
            return int(m[1])
    m = I(r"\b(\d)\s*(?:x|boxes? x|packs? x)\s*(\d{1,2})\s*(?:masks?|sheets?|ea|pcs|pieces)").search(t) or I(r"\b(\d{1,2})\s*(?:masks?|sheets?|ea|pcs|pieces)\s*x\s*(\d)\b").search(t)
    if m:
        return int(m[1]) * int(m[2])
    v = [int(a) for a in FPC.findall(t) if 1 <= int(a) <= 60 and not (int(a) in (1, 2, 3) and re.search(rf"{a}[- ](in|step)", t, re.I))]
    if v:
        return v[0] if len(v) == 1 else max(v)
    m = MULT.search(t)
    return int(next(g for g in m.groups() if g)) if m else 0


def load():
    f = os.path.join(D, "packs.tsv")
    return {r["id"]: (float(r["n"]), r["why"]) for r in csv.DictReader(open(f, encoding="utf-8"), delimiter="\t")} if os.path.exists(f) else {}


def fill(items):
    """items = [{id, ty, titles[], won(상자 값 · 원), grp(제품 줄 또는 브랜드), alt(브랜드), w(판매액 · 많이 팔린 상품을 더 믿는다)}] → {id: (장·쌍, 어떻게 0 확인 1 제목 2 짐작)}"""
    H, out, ref = load(), {}, collections.defaultdict(list)
    for x in items:
        if x["id"] in H:
            out[x["id"]] = (H[x["id"]][0], 0)
        else:
            f = eye if x["ty"] == "eye" else face
            n = next((v for v in (f(nk(t), x["won"]) for t in x["titles"]) if v), 0)
            if n:
                out[x["id"]] = (n, 1)
        if x["id"] in out and x["won"] > 0:
            for g in {(x["grp"], x["ty"]), (x["alt"], x["ty"])}:
                ref[g].append((x["won"], out[x["id"]][0], x.get("w", 0) + 1e-6))
    for x in items:
        if x["id"] in out:
            continue
        n = 0
        for g in ((x["grp"], x["ty"]), (x["alt"], x["ty"])):
            R = ref.get(g)
            if n or not R or x["won"] <= 0:
                continue
            by, near = collections.defaultdict(float), collections.defaultdict(float)
            for w, c, k in R:
                by[c] += k
                if 1 / 1.35 <= w / x["won"] <= 1.35:
                    near[c] += k
            if near:
                n = max(near, key=near.get)
            else:
                m, z = max(by, key=by.get), sorted((w / c, k) for w, c, k in R)      # 장당 값의 가운데값(판매액 가중)
                h, a = sum(k for _, k in z) / 2, 0
                for p, k in z:
                    a += k
                    if a >= h:
                        break
                q = max(x["won"] / p, 0.5)
                n = min({*SNAP[x["ty"]], *(m * i for i in range(1, 6))}, key=lambda s: abs(s / q - 1) + (0 if s % m == 0 or m % s == 0 else 0.12))
        if not n:
            n = 4 if x["ty"] == "face" else 30 if x["won"] >= 9000 or x["won"] <= 0 else 5
        out[x["id"]] = (n, 2)
    return out
