# -*- coding: utf-8 -*-
"""K뷰티 국면 주간 브리핑 — KBPH 블록(public/index.html)을 읽어 텔레그램 한 통 (2026-10-22).

사용자: "주간으로 업데이트하면 브리핑 메시지 텔레로 보내 주는 것도 가능한가" → 일요일 아침 국면 수집(크롬 세션, 10/24 월→일)이 KBPH 를 올리면
`.github/workflows/phase_brief.yml` 이 이걸 부른다. 화면(app.js renderCosPhase)과 같은 식을 파이썬으로 다시 푼다:
  아마존(미국·유럽 5개국·일본·캐나다) — 가로 비중 YoY(최근 3개월 vs 작년 같은 3개월) × 세로 비중 QoQ(바로 앞 3개월) → 네 칸
  틱톡샵(미국 공식 샵)              — 비중 QoQ × MoM (2026-04 부터라 전년 없음 · 4월 앞부분은 추정)
  합산(아마존 미국 + 틱톡샵)          — 브랜드마다 두 채널 판매량을 더한 비중 QoQ × MoM
비중 = 바구니(추적 브랜드 전부, 비상장 포함) 판매량 중 그 브랜드 몫. 끝 달 = 두 채널 공통 마지막 완결 달(진행 중인 달은 안 쓴다).
칸이 바뀐 브랜드는 지난번 보낸 칸(kbeauty/data/phase/brief_state.json)과 견준다.

  python3 kbeauty/phase_brief.py          # 메시지만 찍는다
  python3 kbeauty/phase_brief.py --send   # 텔레그램(TELEGRAM_BOT_TOKEN · TELEGRAM_CHAT_ID) — 같은 KBPH asOf 는 한 번만
  python3 kbeauty/phase_brief.py --due    # 국면 수집할 차례면 종료코드 0(이번 회차 — 토·화·목 18시 시작 — 이후 원재료가 없을 때) · 아니면 1
  python3 kbeauty/phase_brief.py --fm-due # 틱톡샵 FastMoss 차례면 0(이번 회차 시작일 이후 덤프가 없을 때)
  python3 kbeauty/phase_brief.py --round  # 지금 회차 시작·종류 — 주말 회차면 0 · 주중 회차면 1 (브리핑은 주말 회차만)
"""
import argparse
import datetime as dt
import json
import math
import os
import pathlib
import re
import sys
import urllib.parse
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
INDEX = HERE.parent / "public" / "index.html"
STATE = HERE / "data" / "phase" / "brief_state.json"
SITE = "https://coverage-dashboard.pages.dev/#amazon"
MK = [("uk", "영국"), ("de", "독일"), ("fr", "프랑스"), ("it", "이탈리아"), ("es", "스페인"), ("jp", "일본"), ("ca", "캐나다")]
EU = ["uk", "de", "fr", "it", "es"]
QS = {"성장 가속": "가속", "성장 둔화": "둔화", "반등 중": "반등", "하락 지속": "하락"}
ORD = ["성장 가속", "성장 둔화", "반등 중", "하락 지속"]

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def kst_now():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))


def load():
    s = INDEX.read_text(encoding="utf-8")
    m = re.search(r"^const KBPH = (.*);$", s, re.M)
    if not m:
        raise SystemExit("index.html 에 KBPH 가 없다")
    return json.loads(m.group(1))


def qn(x, y):
    return ("성장 가속" if y >= 100 else "성장 둔화") if x >= 100 else ("반등 중" if y >= 100 else "하락 지속")


def ssum(a, i0, i1):
    return sum((a[j] or 0) for j in range(max(0, i0), i1 + 1) if j < len(a))


RI = {"c": {1: [0], 3: [0, 1, 2]}, "p": {1: [1], 3: [3, 4, 5]}, "y": {1: [6], 3: [6, 7, 8]}}


class Chan:
    """한 채널 — U[k] = 브랜드별 월 판매량(M 순서) · e = 끝 달 인덱스.
    W(2026-10-27 · 화면 kbPhChan 과 같은 식) = 달력과 무관한 창 — W["b"][k][a] = 기준점 a 의 [0·30·60·90·120·150(·365·395·425)일 전에 끝나는 30일] 판매량.
    있으면 판정 = 최근 3달(90일) vs 직전 3달 · 조짐 = 최근 1달(30일) vs 직전 1달 · YoY = 작년 같은 창 — 기준점 0(수집일)만 쓴다."""

    def __init__(self, M, U, e, R=None, W=None):
        self.M, self.U, self.e = M, U, e
        self.tot = [sum((U[k][j] or 0) for k in U) for j in range(len(M))]
        # R[k] = [최근 30일, 직전 30일(, 작년 같은 30일, 작년 그 앞 30일)] — 있으면 '조짐'(세로)을 MoM 대신 이걸로(2026-10-24)
        self.R = R if R and sum(r[0] for r in R.values()) > 0 and sum(r[1] for r in R.values()) > 0 else None
        ok = bool(W and W.get("b") and all(W["b"].get(k) for k in U) and sum((W["b"][k][0] or [0])[0] for k in U) > 0)
        self.W = W if ok else None
        if self.W:
            self.R = None

    def wv(self, k, ix):
        r = self.W["b"][k][0]
        return sum((r[i] if i < len(r) else 0) or 0 for i in ix)

    def rcmp(self, k, w, back):
        """기준점 0 에서 최근 w달 비중 ÷ (back=w 직전 w달 · back=12 작년 같은 w달) × 100."""
        ok = self.W.get("ok3" if w == 3 else "ok1")
        if ok and not ok[0]:
            return None
        ci, pi = RI["c"][w], (RI["y"][w] if back == 12 else RI["p"][w])
        c, p = self.wv(k, ci), self.wv(k, pi)
        tc, tp = sum(self.wv(x, ci) for x in self.U), sum(self.wv(x, pi) for x in self.U)
        if not tc or not tp:
            return None
        sc, sp = c / tc, p / tp
        return {"sc": sc, "sp": sp, "y": 100 * sc / sp if sp > 0 and sc > 0 else None, "g": c / p - 1 if p > 0 else None, "gb": tc / tp - 1}

    def r30(self, k, back=1):
        """최근 30일 비중 ÷ 직전 30일 비중(back=1) 또는 작년 같은 30일(back=2) × 100."""
        if not self.R or k not in self.R:
            return None
        i = 1 if back == 1 else 2
        tc = sum(r[0] for r in self.R.values()); tp = sum((r[i] if len(r) > i else 0) for r in self.R.values())
        r = self.R[k]
        if len(r) <= i or not tc or not tp:
            return None
        sc, sp = r[0] / tc, r[i] / tp
        return {"sc": sc, "sp": sp, "y": 100 * sc / sp if sp > 0 and sc > 0 else None,
                "g": r[0] / r[i] - 1 if r[i] > 0 else None, "gb": tc / tp - 1}

    def cmp(self, k, w, back):
        if self.W and w in (1, 3) and back in (w, 12):
            return self.rcmp(k, w, back)
        e = self.e
        if e - back - w + 1 < 0:
            return None
        u = self.U[k]
        c, p = ssum(u, e - w + 1, e), ssum(u, e - back - w + 1, e - back)
        tc, tp = ssum(self.tot, e - w + 1, e), ssum(self.tot, e - back - w + 1, e - back)
        sc, sp = (c / tc if tc else 0), (p / tp if tp else 0)
        return {"sc": sc, "sp": sp, "y": 100 * sc / sp if sp > 0 and sc > 0 else None,
                "g": c / p - 1 if p > 0 else None, "gb": tc / tp - 1 if tp > 0 else None}

    def rows(self, yoy):
        out = {}
        for k in self.U:
            a = self.cmp(k, 3, 12 if yoy else 3)   # 가로
            b = self.cmp(k, 3, 3) if yoy else (self.r30(k) if self.R else self.cmp(k, 1, 1))   # 세로 — 30일 창이 있으면 최근 30일 vs 직전 30일
            if not a or not b or a["y"] is None or b["y"] is None:
                continue
            out[k] = {"s": a["sc"], "x": a["y"], "y": b["y"], "q": qn(a["y"], b["y"]), "g": (a["g"], b["g"]), "sp": a["sp"]}
        return out

    def base(self, yoy):
        a = self.cmp(next(iter(self.U)), 3, 12 if yoy else 3)
        return a["gb"] if a else None


def last_full(months, partial):
    return len(months) - 2 if partial and months and months[-1] == partial else len(months) - 1


def build(d):
    M = d["months"]
    B = d["b"]
    tt = d.get("tt") or {}
    TM = tt.get("months") or []
    la = M[last_full(M, d.get("partial"))]
    lt = TM[last_full(TM, tt.get("partial"))] if TM else la
    end = min(la, lt)                       # 두 채널 공통 마지막 완결 달(화면 kbPhEnd 와 같다)
    e = M.index(end)
    res = {"end": end, "M": M}
    # 3달·1달 창(2026-10-27) — 아마존 = 브랜드별 rw(기준점 0 = Keepa 수집일) · 틱톡샵 = tt rw(끝날) · 나라 수집일이 미국과 10일 넘게 어긋나면 합산에 창을 안 쓴다
    rwT = (d.get("rw") or {}).get("t")
    WA = {k: b["rw"] for k, b in B.items() if b.get("rw")} if rwT else {}
    res["rwT"] = rwT
    # 같은 기간끼리만(2026-11-29 사용자 "정확히 같은 기간끼리") — 3달·1달·30일 창은 미국과 같은 회차(수집일 1일 안)인 나라만 더한다.
    #   묵은 나라(지난 회차 값)는 창에서 빼고 월별 판매(u)에만 남긴다. 화면 KBB() 와 같은 규칙. 예전엔 10일까지(전 지역 합산) · 아예 안 봄(아마존 전 지역·유럽) 이었다.
    mkall = d.get("mk") or {}
    same = lambda a, b: bool(a and b and abs((dt.date.fromisoformat(a) - dt.date.fromisoformat(b)).days) <= 3)   # 2026-11-30 사용자 "3일로" — 화면 KBB() 와 같게(이어받은 나라도 넣는다)
    fresh = {c for c, x in mkall.items() if same(x.get("asOf"), rwT)}
    res["rwOut"] = sorted((c for c in mkall if c not in fresh), key=lambda c: [m for m, _ in MK].index(c) if c in [m for m, _ in MK] else 99)
    Z9 = lambda: [[0] * 9 for _ in range(7)]
    # 아마존 미국
    RA = {k: b["r30"] for k, b in B.items() if b.get("r30")}
    res["us"] = Chan(M, {k: b["u"] for k, b in B.items()}, e, RA or None, {"b": WA} if WA else None)
    res["r30t"] = d.get("r30t")
    # 틱톡샵
    if TM and end in TM:
        et = TM.index(end)
        RT = {k: b["r30"] for k, b in tt["b"].items() if b.get("r30")} if tt.get("r30") else {}
        TW = tt.get("rw") or {}
        WT = {k: b["rw"] for k, b in tt["b"].items() if b.get("rw")}
        res["tt"] = Chan(TM, {k: b["mu"] for k, b in tt["b"].items()}, et, RT or None, {**TW, "b": WT} if WT and TW else None)
        res["ttR30"] = tt.get("r30")
        res["ttRw"] = TW.get("t") if WT else None
        ai = [M.index(m) if m in M else -1 for m in TM]
        keys = set(B) | set(tt["b"])
        mkb = [x["b"] for x in (d.get("mk") or {}).values()]
        mkbW = [x["b"] for c, x in (d.get("mk") or {}).items() if c in fresh]   # 창(30일·3달·1달)에 넣는 나라
        amzUS = lambda k, i: (B[k]["u"][i] or 0) if k in B else 0
        amzAll = lambda k, i: amzUS(k, i) + sum((mb[k]["u"][i] or 0) for mb in mkb if k in mb)
        tq = lambda k, j: (tt["b"][k]["mu"][j] or 0) if k in tt["b"] else 0
        S = {k: [(amzUS(k, ai[j]) if ai[j] >= 0 else 0) + tq(k, j) for j in range(len(TM))] for k in keys}        # 미국 합산(아마존 미국 + 틱톡샵)
        SA = {k: [(amzAll(k, ai[j]) if ai[j] >= 0 else 0) + tq(k, j) for j in range(len(TM))] for k in keys}      # 전 지역 합산(2026-10-22 · 아마존 8개국 + 틱톡샵)
        # 합산 30일 창 = 아마존(그 지역들) + 틱톡샵 — 아마존 30일 창이 있을 때만(없으면 MoM 으로 남는다)
        def rsum(withmk):
            if not RA or not RT:
                return None
            out = {}
            for k in keys:
                a = list(RA.get(k, [0, 0])[:2])
                if withmk:
                    for mb in mkbW:
                        if k in mb and mb[k].get("r30"):
                            a = [a[0] + mb[k]["r30"][0], a[1] + mb[k]["r30"][1]]
                t = RT.get(k, [0, 0])
                out[k] = [a[0] + t[0], a[1] + t[1]]
            return out
        mk_r30 = all(x.get("r30") for mb in mkbW for x in mb.values())

        # 합산 창 — 아마존(그 지역들) + 틱톡샵 기준점을 날짜로 짝짓는다(화면 kbRwSum 과 같게 · 14일 간격 · 7일 안)
        def wsum(withmk):
            if not WA or not WT or not TW.get("t"):
                return None
            dd = (dt.date.fromisoformat(rwT) - dt.date.fromisoformat(TW["t"])).days
            sh = math.ceil(dd / 14 - 0.5)   # 간격이 같으면 더 최근 짝(화면 kbRwSum 과 같게)
            if abs(dd - sh * 14) > 7:
                return None
            pr = [(a, a - sh) for a in range(7) if 0 <= a - sh < 7]
            if not pr:
                return None
            a0, b0 = pr[0]
            out = {}
            for k in keys:
                av = list((WA.get(k) or [[0] * 9] * 7)[a0][:6])
                if withmk:
                    for mb in mkbW:
                        if k in mb:
                            if not mb[k].get("rw"):
                                return None
                            av = [x + y for x, y in zip(av, mb[k]["rw"][a0][:6])]
                tv = (WT.get(k) or [[0] * 6] * 7)[b0]
                out[k] = [[x + y for x, y in zip(av, tv)]]
            return {"b": out, "ok3": [TW["ok3"][b0]] if TW.get("ok3") else None, "ok1": [TW["ok1"][b0]] if TW.get("ok1") else None}
        if mkb:
            res["all"] = Chan(TM, SA, et, rsum(True) if mk_r30 else None, wsum(True))
        res["sum"] = Chan(TM, S, et, rsum(False), wsum(False))
        res["mest"] = tt.get("mest") or []
        res["ttEnd"] = tt.get("end")
    # 다른 아마존 시장
    mk = d.get("mk") or {}
    for code, _ in MK:
        if code in mk:
            mw = {k: x["rw"] for k, x in mk[code]["b"].items() if x.get("rw")}
            res[code] = Chan(M, {k: x["u"] for k, x in mk[code]["b"].items()}, e, None, {"b": mw} if mw else None)
    have = [m for m in EU if m in mk]
    if have:
        U = {}
        for m in have:
            for k, x in mk[m]["b"].items():
                a = U.setdefault(k, [0] * len(M))
                for j in range(len(M)):
                    a[j] += x["u"][j] or 0
        EW = {}
        t_eu = max(mk[m].get("asOf") or "" for m in have)
        haveW = [m for m in have if same(mk[m].get("asOf"), t_eu)]   # 유럽 안에서도 같은 회차끼리만(기준 = 유럽 중 가장 최근 수집일)
        res["euOut"] = [m for m in have if m not in haveW]
        if all(all(x.get("rw") for x in mk[m]["b"].values()) for m in haveW):
            for k in U:
                EW[k] = Z9()
            for m in haveW:
                for k, x in mk[m]["b"].items():
                    EW[k] = [[p + q for p, q in zip(r1, r2)] for r1, r2 in zip(EW[k], x["rw"])]
        res["eu"] = Chan(M, U, e, None, {"b": EW} if EW else None)
    # 아마존 전 지역(미국 + 일곱 나라) — YoY 파트(2026-11-23 · 틱톡샵은 작년 자료가 없어 아마존만)
    if mk:
        UA, WAA, okw = {}, {}, bool(WA)
        for k, b in B.items():
            UA[k] = [(x or 0) for x in b["u"]]
            if okw:
                WAA[k] = [list(r) for r in (WA.get(k) or [[0] * 9] * 7)]
        for code, _ in MK:
            if code not in mk:
                continue
            for k, x in mk[code]["b"].items():
                a2 = UA.setdefault(k, [0] * len(M))
                for j in range(len(M)):
                    a2[j] += x["u"][j] or 0
                if okw and code not in fresh:   # 묵은 나라는 창에 안 넣는다(월별 u 에만)
                    WAA.setdefault(k, Z9())
                    continue
                if okw:
                    if not x.get("rw"):
                        okw = False
                        continue
                    w0 = WAA.setdefault(k, [[0] * 9 for _ in range(7)])
                    WAA[k] = [[p_ + q_ for p_, q_ in zip(r1, r2)] for r1, r2 in zip(w0, x["rw"])]
        res["amz"] = Chan(M, UA, e, None, {"b": WAA} if okw and WAA else None)
    return res


def name(d, k):
    b = d["b"].get(k) or {}
    return b.get("ko") or k


def tag(d, k):
    b = d["b"].get(k) or {}
    return "*" if b.get("co") else ""


def pct(v):
    return "—" if v is None else f"{'+' if v >= 100 else ''}{round(v - 100)}%"


def pctg(v):
    return "—" if v is None else f"{'+' if v >= 0 else ''}{round(v * 100)}%"


def shp(v):
    v *= 100
    return f"{v:.1f}%" if v >= 1 else f"{v:.2f}%"


def mlab(M, e, w):
    m = lambda i: int(M[i][5:])
    r = lambda a, b: f"{m(a)}월" if a == b else f"{m(a)}~{m(b)}월"
    return r(e - w + 1, e), r(e - 2 * w + 1, e - w)


def esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def nm(d, k):
    """브랜드 이름(2026-10-24: 상장사 굵게 → 긍정 항목 굵게로 바꿈 · 굵게는 호출하는 쪽에서 B())."""
    b = d["b"].get(k) or (d.get("meta") or {}).get(k) or {}
    return esc(b.get("ko") or k)


CO_SHORT = {"아모레퍼시픽": "아모레", "아모레퍼시픽홀딩스": "아모레홀딩스", "LG생활건강": "LG생건", "에이블씨엔씨": "에이블",
            "아이패밀리에스씨": "아이패밀리", "신세계인터내셔날": "신세계인터", "산성앨엔에스": "산성앨엔에스", "TS트릴리온": "TS트릴리온",
            "달바글로벌": "달바", "코스리거글로벌": "코스리거"}


SAME_CO = {("브이티", "VT")}   # 브랜드 이름이 회사 이름과 사실상 같은 짝


def nmc(d, k):
    """브랜드 이름 + 모회사(2026-12-01 사용자 '일리윤(아모레)' 식으로) — 상장사는 회사 줄임말, ODM 고객사는 'OO ODM'.
    브랜드 이름과 회사 이름이 같으면(토니모리·동국제약·달바) 안 붙인다."""
    b = d["b"].get(k) or (d.get("meta") or {}).get(k) or {}
    n = nm(d, k)
    if b.get("co"):
        c = CO_SHORT.get(b["co"], b["co"])
        return n if (c in n or n in c or b["co"] in n or (b["co"], n) in SAME_CO) else f"{n}({esc(c)})"
    if b.get("sup"):
        return f"{n}({esc(b['sup'])} ODM)"
    return n


def B(t):
    return f"<b>{t}</b>"


GOOD = {"성장 가속": 3, "반등 중": 2, "성장 둔화": 1, "하락 지속": 0}   # 긍정 순서


# 브리핑 글에 쓰는 말 — 가속·둔화·반등은 헷갈린다(2026-11-23 사용자) · 3달은 앞 숫자(%p)가 말하고 이건 최근 1달 방향만
QP = {"성장 가속": "MoM 비중도 ↑", "성장 둔화": "MoM 비중은 ↓", "반등 중": "MoM 비중은 ↑", "하락 지속": "MoM 비중도 ↓"}
QI = {"성장 가속": "🟢 가속", "성장 둔화": "🟡 둔화", "반등 중": "🔵 반등", "하락 지속": "🔴 하락"}


def quads(d, rows, minshare=0.005, cap=6):
    """칸마다 한 줄 — 비중 0.5% 이상 · 큰 순 · 6개 넘으면 '외 N'."""
    out = []
    big = {k: r for k, r in rows.items() if r["s"] >= minshare}
    for q in ORD:
        ks = sorted([k for k, r in big.items() if r["q"] == q], key=lambda k: -big[k]["s"])
        if ks:
            more = f" 외 {len(ks) - cap}" if len(ks) > cap else ""
            out.append(f"{QI[q]}  " + ", ".join(B(nm(d, k)) if q == "성장 가속" else nm(d, k) for k in ks[:cap]) + more)
    return out


def movers(d, rows, f, n=3, minshare=0.005):
    v = sorted([(k, r) for k, r in rows.items() if r["s"] >= minshare and r["sp"] >= 0.003], key=lambda z: -z[1][f])
    up = [B(f"{nm(d, k)} {pct(r[f])}") for k, r in v[:n] if r[f] >= 105]
    dn = [f"{nm(d, k)} {pct(r[f])}" for k, r in v[::-1][:n] if r[f] <= 95]
    return up, dn


def changes(d, rows, prev, minshare=0.005):
    if not prev:
        return []
    ch = [(k, prev[k], r["q"]) for k, r in rows.items() if k in prev and prev[k] != r["q"] and r["s"] >= minshare]
    ch.sort(key=lambda z: (-(GOOD[z[2]] - GOOD[z[1]]), -rows[z[0]]["s"]))   # 좋아진 것부터
    return [(B if GOOD[b] > GOOD[a] else str)(f"{nm(d, k)} {QS[a]}→{QS[b]}") for k, a, b in ch]


def companies(d, C, n=8):
    """상장사로 묶은 합산 비중(최근 3개월)과 QoQ — 한 줄에 하나."""
    by = {}
    for k, b in d["b"].items():
        if b.get("co"):
            by.setdefault(b["co"], []).append(k)
    e, out = C.e, []
    if C.W:   # 3달 창(2026-10-27)
        cu = lambda k: C.wv(k, RI["c"][3])
        pu = lambda k: C.wv(k, RI["p"][3])
    else:
        cu = lambda k: ssum(C.U[k], e - 2, e)
        pu = lambda k: ssum(C.U[k], e - 5, e - 3)
    tc, tp = sum(cu(k) for k in C.U), sum(pu(k) for k in C.U)
    for co, ks in by.items():
        c = sum(cu(k) for k in ks if k in C.U)
        p = sum(pu(k) for k in ks if k in C.U)
        if c and p and tc and tp:
            out.append((co, c / tc, 100 * (c / tc) / (p / tp)))
    out.sort(key=lambda z: -z[1])
    top = sorted(out[:n], key=lambda z: -z[2])            # 비중 상위 n개를 QoQ 좋은 순으로
    return [(B if y >= 100 else str)(f"{esc(co)} {shp(s)} · {pct(y)}") for co, s, y in top]


def listed(d, k):
    """브리핑 브랜드 순위에 넣을 브랜드 — 상장사 + ODM 고객사(sup — 엔에프씨 셋 · 제닉 = 바이오던스) · 화면 '비상장 숨김'과 같은 규칙.
    2026-12-01 사용자 "비상장은 없애는 게 나은 것 같다" — 바구니(비중의 분모)·지역 판매 증감은 그대로 비상장 포함."""
    b = d["b"].get(k) or (d.get("meta") or {}).get(k) or {}
    return bool(b.get("co") or b.get("sup"))


def bx_lines(d, cut=0.1):
    """바이박스 억제·품절 상품이 브랜드 최근 30일 판매량의 cut 이상인 브랜드 (KBPH.b[k].bx · phase_keepa.js · 2026-10-22)."""
    out = []
    for k, b in d["b"].items():
        if not listed(d, k):
            continue
        x, u = b.get("bx"), b.get("u") or []
        if not x or not x.get("top") or not u or not u[-1]:
            continue
        r = ((x.get("s") or 0) + (x.get("o") or 0)) / u[-1]
        if r < cut:
            continue
        t = x["top"]
        # 억제는 수집일 기준 3일 넘게 이어진 것만(2026-10-22 — 하루짜리 억제를 경고했다가 다음 날 돌아왔다)
        if t.get("k") != "o":
            try:
                if not t.get("since") or (dt.date.fromisoformat(d["asOf"]) - dt.date.fromisoformat(t["since"])).days < 3:
                    continue
            except Exception:
                continue
        kind = "품절" if t.get("k") == "o" else "억제(재고 있음)"
        since = f" · {int(t['since'][5:7])}/{int(t['since'][8:10])}부터" if t.get("since") else ""
        out.append((r, f"• {nm(d, k)} {round(r * 100)}% — {esc(t.get('t', '').strip())}… {kind}{since}"))
    return [z[1] for z in sorted(out, key=lambda z: -z[0])]


def message(d, R, prev):
    """2026-10-24 개편: 일요일 발송 · 이모지 구획 제목 빼고 전 지역 합산 하나를 본문으로, 채널·시장은 한 줄씩."""
    M, end = R["M"], R["end"]
    e = M.index(end)
    c3, p3 = mlab(M, e, 3)
    md = lambda x: f"{int(x[5:7])}/{int(x[8:10])}" if x else "—"
    pq = (prev or {}).get("q") or {}
    st = {}
    us = R["us"].rows(True)
    st["us"] = {k: r["q"] for k, r in us.items()}
    now = kst_now()
    L = [f"<b>K뷰티 국면 주간 · {now.month}/{now.day}({'월화수목금토일'[now.weekday()]})</b>",
         None]
    # 창 설명 — 3달·1달 창(2026-10-27 · 달력 무관)이 있으면 그것 · 아니면 판정 = 완결 3개월 · 조짐 = 최근 30일(있으면) 아니면 직전 완결 달
    SAc0 = R.get("all") or R.get("sum")
    w30 = R.get("ttR30") if SAc0 is not None and SAc0.R else None
    m1, m0 = mlab(M, e, 1)
    if (SAc0 or R["us"]).W:
        t0 = R.get("rwT") or d["asOf"]
        if SAc0 is not None and SAc0.W and R.get("ttRw"):
            t0 = min(t0, R["ttRw"])
        e0 = dt.date.fromisoformat(t0)
        sp = lambda n: f"{md((e0 - dt.timedelta(days=n - 1)).isoformat())}~{md(e0.isoformat())}"
        L[1] = f"<i>판정 최근 3달({sp(90)}) vs 직전 3달 · 조짐 최근 1달({sp(30)}) vs 직전 1달 · 수집 아마존 {md(d['asOf'])} · 틱톡샵 {md(R.get('ttEnd'))}</i>"
        if R.get("rwOut"):
            L[1] += f"\n<i>⚠ 이번 회차 미수집 → 기간 비교에서 뺌: {' · '.join(dict(MK).get(c, c) for c in R['rwOut'])}</i>"
    else:
        jz = f"조짐 최근 30일({md(w30[0])}~{md(w30[1])}) vs 직전 30일" if w30 else f"조짐 {m1} vs {m0}"
        L[1] = f"<i>판정 {c3} vs {p3} · {jz} · 수집 아마존 {md(d['asOf'])} · 틱톡샵 {md(R.get('ttEnd'))}</i>"
    has_t = "tt" in R
    SAc = R.get("all") or R.get("sum")
    S = SAc.rows(False) if has_t else us
    if has_t:
        SU = R["sum"].rows(False)
        tt = R["tt"].rows(False)
        st["tt"] = {k: r["q"] for k, r in tt.items()}
        st["sumall"] = {k: r["q"] for k, r in S.items()}
        st["sumus"] = {k: r["q"] for k, r in SU.items()}
        if R.get("amz") is not None:
            st["amz"] = {k: r["q"] for k, r in R["amz"].rows(False).items()}
        prev_all = pq.get("sumall") or (pq.get("sum") if pq.get("sumdef") == "all" else None)
        allch = changes(d, S, prev_all)
    else:
        allch = changes(d, us, pq.get("us"))

    # 1) 요약
    # 조짐 기준(30일 · 완결 달)이 지난번 보낸 것과 다르면 칸 바뀜을 내지 않는다 — 기준이 달라 생긴 가짜 바뀜이 된다(2026-10-24)
    basis = "rw" if (SAc.W if has_t else R["us"].W) else ("r30" if (has_t and SAc.R) else "m1")
    st["basis"] = basis
    if pq and pq.get("basis", "m1") != basis:
        allch = []
        L.append(None)   # 자리 표시 — 아래 요약에 한 줄
    up, dn = movers(d, S, "x")
    L += ["", "<b>요약</b>"]
    g30 = None
    if has_t and SAc.W:
        g30 = (SAc.rcmp(next(iter(SAc.U)), 1, 1) or {}).get("gb")
    elif has_t and SAc.R:
        any_k = next(iter(SAc.R))
        g30 = (SAc.r30(any_k) or {}).get("gb")
    n3 = "3달" if (SAc.W if has_t else R["us"].W) else "QoQ"
    L.append("판매  " + (f"전 지역 {n3} {pctg(SAc.base(False))} · " if has_t else "") + (f"{'1달' if (has_t and SAc.W) else '최근 30일'} {pctg(g30)} · " if g30 is not None else "") + f"아마존 미국 YoY {pctg(R['us'].base(True))}")
    if up:
        L.append("비중↑  " + ", ".join(up))
    if dn:
        L.append("비중↓  " + ", ".join(dn))
    if None in L:
        L.remove(None)
        L.append("<i>이번 주부터 판정·조짐을 달력과 무관한 3달·1달 창으로 본다 — 칸 바뀜은 다음 주부터</i>" if basis == "rw" else "<i>이번 주부터 조짐을 최근 30일로 본다 — 칸 바뀜은 다음 주부터</i>")
    if allch:
        L.append("칸 바뀜  " + ", ".join(allch[:6]))

    # 2) 상장사
    if has_t:
        L += ["", f"<b>상장사</b> <i>전 지역 비중 · {n3} 좋은 순</i>"] + companies(d, SAc)

    # 3) 국면 — 전 지역 합산 하나만
    L += ["", "<b>국면</b> <i>" + ("아마존 8개국 + 틱톡샵 미국 합산" if has_t else "아마존 미국") + "</i>"] + quads(d, S)

    # 4) 채널·시장 — 한 줄씩
    L += ["", "<b>채널·시장</b>"]
    if R["us"].W:   # 1달 창(2026-10-27)
        r30 = {k: {"s": x["sc"], "sp": x["sp"], "z": x["y"]} for k in R["us"].U for x in [R["us"].rcmp(k, 1, 1)] if x and x["y"] is not None}
        a_up, a_dn = movers(d, r30, "z", n=2)
        lab_a = "비중 1달"
    elif R["us"].R:   # 최근 30일 vs 직전 30일 비중(2026-10-24) — 판정(3개월)보다 먼저 움직이는 쪽
        r30 = {k: {"s": x["sc"], "sp": x["sp"], "z": x["y"]} for k in R["us"].R for x in [R["us"].r30(k)] if x and x["y"] is not None}
        a_up, a_dn = movers(d, r30, "z", n=2)
        lab_a = "비중 최근 30일"
    else:
        a_up, a_dn = movers(d, us, "y", n=2)
        lab_a = "비중 YoY"
    if a_up or a_dn:
        L.append(f"아마존 미국 <i>{lab_a}</i>  " + ", ".join(a_up + a_dn))
    if has_t:
        t_up, t_dn = movers(d, tt, "y" if (R["tt"].R or R["tt"].W) else "x", n=2)
        if t_up or t_dn:
            L.append(f"틱톡샵 미국 <i>비중 {'1달' if R['tt'].W else '최근 30일' if R['tt'].R else 'QoQ'}</i>  " + ", ".join(t_up + t_dn))
    for code, lab in [("eu", "유럽5"), ("jp", "일본"), ("ca", "캐나다")]:
        if code not in R:
            continue
        rows = R[code].rows(True)
        st[code] = {k: r["q"] for k, r in rows.items()}
        big = sorted([(k, r) for k, r in rows.items() if r["s"] >= 0.01], key=lambda z: -z[1]["s"])[:3]
        big.sort(key=lambda z: (-GOOD[z[1]["q"]], -z[1]["s"]))   # 가속·반등부터
        L.append(f"{lab} YoY {pctg(R[code].base(True))}  " + ", ".join((B if r["q"] == "성장 가속" else str)(f"{nm(d, k)} {shp(r['s'])}({QS[r['q']]})") for k, r in big))

    # 5) 경고(있을 때만)
    bx = bx_lines(d)
    if bx:
        L += ["", "<b>주의: 아마존 미국 바이박스 없음</b> <i>수요 아님 · 다음 달 판매가 꺾임</i>"] + bx

    L += ["", f"<i>가속 3{'달' if basis == 'rw' else '개월'}↑·최근↑ · 둔화 3{'달' if basis == 'rw' else '개월'}↑·최근↓ · 반등 3{'달' if basis == 'rw' else '개월'}↓·최근↑ · 하락 둘 다↓ · 굵게=긍정(비중↑·가속·좋아진 칸)</i>"]
    if not pq:
        L.append("<i>첫 회 — 다음 주부터 '칸 바뀜'이 붙는다</i>")
    L.append(f'<a href="{SITE}">대시보드</a>')
    return "\n".join(L), st


# ── 리치 메시지(2026-11-23 · 사용자 "텔레 메시지를 표로 하든 깔끔하게 시각화 — PNG 이미지는 말고") ──
# sendRichMessage 의 테두리 표(<table bordered>) — retail_report 와 같은 양식. 평문(message)은 실패했을 때의 대체본.
def _td(s, al="right"):
    return f'<td align="{al}">{s}</td>'


def _th(s, al="right"):
    return f'<th align="{al}">{s}</th>'


def _sg(v):
    """비중 지수(100=그대로) → 증감 % 글자. 105 이상 굵게."""
    return "—" if v is None else (B(pct(v)) if v >= 105 else pct(v))


def _sgg(v):
    return "—" if v is None else (B(pctg(v)) if v >= 0.05 else pctg(v))


def co_rows(d, C, n=8):
    """상장사 합산 — (회사, 비중, 비중 변화 지수, 판매 증감)."""
    by = {}
    for k, b in d["b"].items():
        if b.get("co"):
            by.setdefault(b["co"], []).append(k)
    e = C.e
    if C.W:
        cu = lambda k: C.wv(k, RI["c"][3])
        pu = lambda k: C.wv(k, RI["p"][3])
    else:
        cu = lambda k: ssum(C.U[k], e - 2, e)
        pu = lambda k: ssum(C.U[k], e - 5, e - 3)
    tc, tp = sum(cu(k) for k in C.U), sum(pu(k) for k in C.U)
    out = []
    for co, ks in by.items():
        c = sum(cu(k) for k in ks if k in C.U)
        p = sum(pu(k) for k in ks if k in C.U)
        if c and p and tc and tp:
            out.append((co, c / tc, 100 * (c / tc) / (p / tp), c / p - 1))
    out.sort(key=lambda z: -z[1])
    return sorted(out[:n], key=lambda z: -z[2])


LAST_V = {}


def _kkey(k):
    return re.sub(r"[^a-z0-9]", "", k.lower())


PROD_W = 3     # 자동 짧은 이름 — 낱말 셋까지
CONCL_W = 38   # #결론 한 줄 글자 수 상한(검토)


def top_products(k, n=2, ko=None):
    """KBCH 미국 아마존 판매액 상위 묶음(keepa_top.csv · 최근 30일) → 짧은 이름.
    ko = brief_note.json '_prod' {영문 제목 조각: 한글 짧은 이름} — 있으면 그 이름, 없으면 영문 낱말 셋(검토 로그)."""
    f = HERE / "data" / "keepa_top.csv"
    if not f.exists():
        return []
    import csv
    kk = _kkey(k)
    rows = []
    for r in csv.DictReader(open(f, encoding="utf-8")):
        if r.get("d") != "1" or _kkey(r.get("k", "")) != kk:
            continue
        v = [int(x) for x in (r.get("v13") or "0").split() if x.lstrip("-").isdigit()]
        rows.append((v[-1] if v else 0, r.get("t") or ""))
    rows.sort(key=lambda x: -x[0])
    out = []
    for v, t in rows[:n]:
        hit = next((nm_ for frag, nm_ in (ko or {}).items() if frag.lower() in t.lower()), None)
        if hit:
            out.append(hit)
            continue
        w = t.split()
        if len(t) >= 40 and len(w) > 2:   # ingest 가 40자로 잘랐다 — 끝의 잘린 낱말을 버린다
            w = w[:-1]
        i = 0
        while i < len(w) - 1 and kk.startswith(_kkey("".join(w[:i + 1]))) and _kkey("".join(w[:i + 1])):
            i += 1
        t = re.split(r" (?:for|with|-|–|\|) ", " ".join(w[i:] if i else w))[0].strip()
        t = " ".join(t.split()[:PROD_W])
        print(f"[검토] 제품 한글 짧은 이름 없음 — brief_note.json _prod 에 넣을 것: {t}")
        out.append(t)
    return out


def _vis(h):
    return len(re.sub(r"<[^>]+>", "", h))


def concl_html(d, R, S, pick, GV, prev_all, notes, names, hit=None, ko=None):
    """#결론 — 1·2·3등 브랜드마다 두세 줄:
      ① 순위 · 이름 · 3달 판매 · 비중(변화 %p) · 국면
      ② 끈 곳(3달 가장 빨리 큰 지역) · 잘 팔리는 제품 둘(짧은 이름)
      ③ → 이유(확인한 것만 · 한 줄)
    검토(2026-11-23 사용자 "제품명 짧게 · 결론 간결하게 · 검토 단계를 넣어"): 줄마다 CONCL_W 자 안 —
    넘으면 제품을 하나로, 그래도 넘으면 제품을 뺀다 · 이유가 넘으면 뺀다. 고친 것은 [검토] 로그."""
    SA = R.get("all") or R.get("sum")
    m3 = gbase(SA)
    L = ["<p><b>#결론</b>" + (f" · 시장 QoQ {pctg(m3)}" if m3 is not None else "")]
    REGL = (("미국", "us"), ("유럽", "eu"), ("일본", "jp"), ("캐나다", "ca"), ("틱톡샵", "tt"))
    for i, k in enumerate(pick[:3], 1):
        r = S[k]
        g = GV.get(k) or (None,) * 4
        q0, q1 = (prev_all or {}).get(k), r["q"]
        ph = QP[q1]
        dp = (r["s"] - r["sp"]) * 100
        l1 = (f"{i}. <b>{nmc(d, k)}</b> 판매 QoQ {pctg(g[1])}"
              f" · 비중 {shp(r['s'])}(QoQ {dp:+.1f}%p) · {ph}")
        # 끈 곳 — 3달 판매가 시장보다 빨리 큰 지역(그 지역 안 비중 1% 이상) 상위 둘
        rg = []
        for lab, key in REGL:
            C = R.get(key)
            if C is None or k not in C.U:
                continue
            x = C.cmp(k, 3, 3)
            if x and x.get("g") is not None and x.get("sc", 0) >= 0.01 and (m3 is None or x["g"] > m3):
                rg.append((x["g"], lab))
        rg = [lab for _, lab in sorted(rg, reverse=True)[:2]]
        tp = top_products(k, 2, ko)
        def l2f(tp):
            parts = ([f"{'·'.join(rg)} 주도"] if rg else []) + (["·".join(esc(x) for x in tp)] if tp else [])
            return "　" + " · ".join(parts) if parts else ""
        l2 = l2f(tp)
        if _vis(l2) > CONCL_W and len(tp) > 1:
            print(f"[검토] {nm(d, k)} 둘째 줄이 길다({_vis(l2)}자) — 제품 하나로")
            l2 = l2f(tp[:1])
        if _vis(l2) > CONCL_W:
            print(f"[검토] {nm(d, k)} 둘째 줄이 길다({_vis(l2)}자) — 제품 뺌")
            l2 = l2f([])
        ln = [l1] + ([l2] if l2 else [])
        for x in (notes.get(nm(d, k)) or [])[:1]:
            if len(x) + 3 > CONCL_W + 4:
                print(f"[검토] {nm(d, k)} 이유가 길다({len(x)}자) — 뺌: {x}")
            else:
                ln.append("　→ " + esc(x))
        L.append("<br>".join(ln))
    return L[0] + "<br>" + "<br>".join(L[1:]) + "<br><i>제품 = 미국 아마존 30일 판매 1·2위 · → = 회사 발표</i></p>"


def gbase(C):
    if C is None:
        return None
    x = C.cmp(next(iter(C.U)), 3, 3)
    return x and x.get("gb")


def rich(d, R, prev, note=None):
    """2026-11-23 2차(사용자 "너무 길고 헷갈려 — 깔끔하게"): 표 셋(국면 · 상장사 · 시장) + 요약 두 줄로 줄였다.
    국면 표 = 칸마다 한 줄(비중 1% 이상 브랜드 · 비중 큰 순) · 숫자 칸을 늘리지 말 것."""
    M, end = R["M"], R["end"]
    e = M.index(end)
    md = lambda x: f"{int(x[5:7])}/{int(x[8:10])}" if x else "—"
    now = kst_now()
    pq = (prev or {}).get("q") or {}
    has_t = "tt" in R
    SA = R.get("all") or R.get("sum")
    rw = (SA if has_t else R["us"]).W
    n3, n1 = ("3달", "1달") if rw else ("3개월", "1개월")
    LQ, LM = "QoQ", "MoM"   # 표·문장에 쓰는 비교 이름(2026-12-06)
    if rw:
        t0 = R.get("rwT") or d["asOf"]
        if has_t and SA.W and R.get("ttRw"):
            t0 = min(t0, R["ttRw"])
        e0 = dt.date.fromisoformat(t0)
        sp = lambda n: f"{md((e0 - dt.timedelta(days=n - 1)).isoformat())}~{md(e0.isoformat())}"
        # 비교 기준을 한눈에(2026-12-06 사용자 "yoy 인지 직전 3달인지 mom 인지 알아볼 수 있게") — 칸 이름 = YoY·QoQ·MoM·WoW + 날짜
        sp2 = lambda n, back: f"{md((e0 - dt.timedelta(days=back + n - 1)).isoformat())}~{md((e0 - dt.timedelta(days=back)).isoformat())}"
        try:
            _pw = dt.date.fromisoformat(((prev or {}).get("v") or {}).get("e0") or "")
        except Exception:
            _pw = None
        win = (f"QoQ = 최근 90일 {sp(90)} vs 직전 90일 {sp2(90, 90)}<br>"
               f"MoM = 최근 30일 {sp(30)} vs 직전 30일 {sp2(30, 30)}<br>"
               f"YoY = 최근 90일 vs 작년 같은 90일(아마존만)<br>"
               f"WoW = 최근 30일 vs 지난 회차 30일" + (f"({md((_pw - dt.timedelta(days=29)).isoformat())}~{md(_pw.isoformat())})" if _pw else ""))
    else:
        c3, p3 = mlab(M, e, 3)
        win = f"{c3} vs {p3}"
    head = f"K뷰티 국면 주간 · {now.month}/{now.day}({'월화수목금토일'[now.weekday()]})" + ""
    H = [f"<h2>{head}</h2>", f"<p><i>{win}</i></p>"]
    if R.get("rwOut"):   # 같은 회차에 못 받은 나라 — 3달·1달·1주 칸에서 뺐다(2026-11-29)
        nm_ = dict(MK)
        _out = " · ".join(f"{nm_.get(c, c)}({md(((d.get('mk') or {}).get(c) or {}).get('asOf') or '')}까지)" for c in R["rwOut"])   # 3.11 러너 — f-string 안에 같은 따옴표를 겹쳐 쓰면 SyntaxError(3.12 부터만 된다)
        H.append(f"<p><i>⚠ 이번 회차 미수집 → 기간 비교에서 뺌: {_out}</i></p>")

    S = SA.rows(False) if has_t else R["us"].rows(True)
    prev_all = (pq.get("sumall") or (pq.get("sum") if pq.get("sumdef") == "all" else None)) if has_t else pq.get("us")
    basis = "rw" if rw else ("r30" if (has_t and SA.R) else "m1")
    if pq and pq.get("basis", "m1") != basis:
        prev_all = None
    MIN = 0.01   # 표에 올리는 비중 문턱

    # 2026-11-23 8차(사용자 "3달 기준 · 1달 기준 · 1주 기준 세 개로"):
    #   파트마다 [지역별 판매 증감(나빠진 것도 다 · 🟦)] + [몫이 늘어난 브랜드 5(좋은 것만)].
    #   3달·1달 = 직전 같은 길이 대비 · 1주 = 지난주 수집(브리핑) 대비 — 최근 30일 판매·비중이 한 주 사이 얼마나 바뀌었나
    #   (아마존 배지가 30일 합이라 7일 판매를 따로 못 낸다 → 30일 창을 한 주 민 것끼리 견준다).
    PV = (prev or {}).get("v") or {}
    # 1주 = 지난 회차와 같은 나라 구성일 때만(2026-11-29) — 이번에 뺀 나라(rwOut)가 지난번과 다르면 1주 칸을 비운다(구성이 달라 증감이 아니다)
    if sorted(PV.get("out") or []) != sorted(R.get("rwOut") or []):
        mkdep = ("전 지역 합산", "아마존 전 지역", "아마존 유럽5", "아마존 일본", "아마존 캐나다")
        PV = {**{k: v for k, v in PV.items() if k in ("b", "e0", "u1tt")},
              "a1": {n: v for n, v in (PV.get("a1") or {}).items() if n not in mkdep}}   # 미국·틱톡샵만 쓰는 칸은 그대로
    # 틱톡샵 1주의 '지난주' = 지난 회차 아마존 수집일(e0)에 끝나는 30일을 지금 덤프로 다시 낸다(2026-12-06).
    #   적어 둔 값을 쓰면 ① 같은 아마존 회차를 틱톡샵만 새로 받아 다시 보낸 날 그 값이 덮여(11-28 판 13:47 → 틱톡샵 12/5) 1주가 0% 로 나오고
    #   ② 합산은 아마존 11/28 + 틱톡샵 11/21 로 짝지어져 날짜가 어긋났다. tt.d30 = 끝날(아마존 수집일)부터 하루씩 14개.
    _tt = d.get("tt") or {}
    try:
        _pe = dt.date.fromisoformat(PV.get("e0") or "")
        _i = (dt.date.fromisoformat(_tt.get("d30t") or "") - _pe).days
    except Exception:
        _i = -1
    if PV and 0 <= _i < 14 and all(b_.get("d30") for b_ in (_tt.get("b") or {}).values()):
        _pt = {k: b_["d30"][_i] for k, b_ in _tt["b"].items()}
        PV = dict(PV)
        if PV.get("u1tt"):
            PV["u1tt"] = {k: _pt[k] for k in PV["u1tt"] if k in _pt}
        a1_ = dict(PV.get("a1") or {})
        if "틱톡샵 미국" in a1_:
            a1_["틱톡샵 미국"] = sum(_pt.get(k, 0) for k in (PV.get("u1tt") or _pt))
        if "전 지역 합산" in a1_ and "아마존 전 지역" in a1_:
            a1_["전 지역 합산"] = a1_["아마존 전 지역"] + sum(_pt.get(k, 0) for k in (PV.get("u1tt") or _pt))
        PV["a1"] = a1_
        if PV.get("u1") and PV.get("u1amz"):
            PV["u1"] = {k: (PV["u1amz"].get(k) or 0) + _pt.get(k, 0) for k in PV["u1"]}
        print(f"[KBPH 브리핑] 1주 틱톡샵 기준 = {_pe.isoformat()} 에 끝나는 30일(지금 덤프로 다시 냄)")

    # 2026-11-23 10차(사용자 "지역으로 한 표에 1년·3달·1달·1주 다 · 그래프(네모 막대)는 빼고"):
    #   표 둘 — ① 지역 × [1년 · 3달 · 1달 · 1주] 판매 증감(나빠진 것도 다)  ② 브랜드 × [비중 · 1년 · 3달 · 1달 · 1주] 몫 변화
    #   (어느 기간이든 +10% 넘은 브랜드만 · 굵게 = +10% 이상). 1년 = 작년 같은 3달(아마존만) · 1주 = 지난주 수집 대비 최근 30일.
    REG = [("전 지역 합산", SA if has_t else None, None), ("아마존 전 지역", R.get("amz"), R.get("amz")),
           ("아마존 미국", R["us"], R["us"]), ("틱톡샵 미국", R.get("tt"), None), ("아마존 유럽5", R.get("eu"), R.get("eu")),
           ("아마존 일본", R.get("jp"), R.get("jp")), ("아마존 캐나다", R.get("ca"), R.get("ca"))]
    REG = [(n, C, Y) for n, C, Y in REG if C is not None]
    # 같은 회차에 못 받은 나라(2026-11-29) — 그 나라 칸은 끝나는 날이 달라 '—' · 1주 기록(a1)도 안 남긴다 · 유럽5 는 받은 나라만 더한 것이라 이름에 적는다
    nmM = dict(MK)
    STALE = {f"아마존 {nmM[c]}" for c in (R.get("rwOut") or []) if c in ("jp", "ca")}
    eo = R.get("euOut") or []
    REGLAB = {f"아마존 {nmM[c]}": f"아마존 {nmM[c]} (미수집)" for c in (R.get("rwOut") or []) if c in ("jp", "ca")}
    if eo:
        REGLAB["아마존 유럽5"] = "아마존 유럽(" + "·".join(nmM[c][0] for c in EU if c in (d.get("mk") or {}) and c not in eo) + ")"

    def gb(C, w):
        x = C.cmp(next(iter(C.U)), w, w)
        return x and x.get("gb")

    def abs1(C, ks=None):   # 최근 30일 판매량 합 · ks = 이 브랜드들만(지난주 바구니 — 바구니가 늘어난 주의 1주 비교를 같은 브랜드끼리)
        U_ = [k for k in C.U if ks is None or k in ks]
        if C.W:
            return sum(C.wv(k, RI["c"][1]) for k in U_)
        return sum((C.U[k][C.e] or 0) for k in U_)

    def BU(t):
        return f"<b><u>{t}</u></b>"

    def cell(v, bold_at=None, strong=0.30, both=False):
        """강조 — 크게 움직인 칸(|v| ≥ strong, 지역은 아래쪽도) = 굵게+밑줄 · bold_at 이상 = 굵게."""
        if v is None:
            return "—"
        t = pctg(v)
        if v >= strong or (both and v <= -strong):
            return BU(t)
        return B(t) if bold_at is not None and v >= bold_at else t

    def nmk(k):
        return nmc(d, k)

    S1 = {}
    for k in S:
        x = SA.cmp(k, 1, 1) if has_t else R["us"].cmp(k, 1, 1)
        if x:
            S1[k] = x["sc"]
    U1 = {}
    for k in S:
        if has_t and SA.W:
            U1[k] = SA.wv(k, RI["c"][1])
        elif has_t and SA.R and k in SA.R:
            U1[k] = SA.R[k][0]
    U1C = {}
    for key_, C_ in (("amz", R.get("amz")), ("tt", R.get("tt"))):
        if C_ is None:
            continue
        if C_.W:
            U1C[key_] = {k: C_.wv(k, RI["c"][1]) for k in C_.U}
        elif C_.R:
            U1C[key_] = {k: C_.R[k][0] for k in C_.U if k in C_.R}
    V = {"a1": {n: abs1(C) for n, C, Y in REG if n not in STALE and not (n == "아마존 유럽5" and eo)}, "s1": S1, "u1": U1, "u1amz": U1C.get("amz", {}), "u1tt": U1C.get("tt", {}), "b": {k: r["s"] for k, r in S.items()}, "e0": e0.isoformat() if rw else None, "out": R.get("rwOut") or []}
    pa, ps, pu = PV.get("a1") or {}, PV.get("s1") or {}, PV.get("u1") or {}
    # 바구니가 늘어난 주(2026-11-27 틱톡샵 미국 공식 샵 99곳 추가)는 1주 비교를 지난주에도 있던 브랜드끼리 낸다 — 그냥 견주면 새 샵 몫이 '증가'로 잡힌다
    PB = set(PV.get("b") or {})
    NEWK = set(V["b"]) - PB if PB else set()
    A1L = {n: abs1(C, PB) for n, C, Y in REG} if NEWK else V["a1"]
    if NEWK:
        print(f"[KBPH 브리핑] 바구니에 새 브랜드 {len(NEWK)}개 — 1주 비교는 지난주 바구니 {len(PB)}개끼리")

    # 행사 — 비교하는 두 기간 중 한쪽에만 든 것(지역별)
    EVT = [("빅딜데이", "2026-10-07", "2026-10-08", ("전 지역 합산", "아마존 전 지역", "아마존 미국", "아마존 유럽5", "아마존 캐나다")),
           ("일본 감사제", "2026-10-13", "2026-10-19", ("전 지역 합산", "아마존 전 지역", "아마존 일본")),
           ("블프", "2026-11-19", "2026-11-30", ("전 지역 합산", "아마존 전 지역", "아마존 미국", "틱톡샵 미국", "아마존 유럽5", "아마존 캐나다"))]
    try:
        pe = dt.date.fromisoformat(PV.get("e0") or "")
    except Exception:
        pe = e0 - dt.timedelta(days=7) if rw else None
    WIN = {}
    if rw:
        WIN["1달"] = ((e0 - dt.timedelta(days=29), e0), (e0 - dt.timedelta(days=59), e0 - dt.timedelta(days=30)))
        WIN["1주"] = ((e0 - dt.timedelta(days=29), e0), (pe - dt.timedelta(days=29), pe))
    notes, HIT = [], {}   # HIT[(지역, 기간)] = 그 칸 비교에 한쪽에만 든 행사가 있다 → † · 강조 안 함
    for col, (cur, prv) in WIN.items():
        side = {"직전": [], "최근": []}
        for name, a_, b_, regs in EVT:
            a_, b_ = dt.date.fromisoformat(a_), dt.date.fromisoformat(b_)
            inc, inp = a_ <= cur[1] and b_ >= cur[0], a_ <= prv[1] and b_ >= prv[0]
            if inc != inp:
                side["최근" if inc else "직전"].append(name)
                for r_ in regs:
                    HIT[(r_, col)] = True
        txt = " / ".join(f"{w} {'·'.join(v)}" for w, v in side.items() if v)
        if txt:
            notes.append(f"{col}: {txt}")

    # 표마다 끝에 한두 줄 — ▸ = 숫자에서 바로 읽은 것(매주 저절로) · → = 이유(brief_note.json · 그 주에 리서치해서 손으로)
    NOTE, NOTE_ALL = {}, {}
    try:
        NOTE_ALL = json.loads((HERE / "data" / "phase" / "brief_note.json").read_text(encoding="utf-8"))
        NOTE = NOTE_ALL.get(d["asOf"][:10], {})
    except Exception:
        pass

    NAMES = {nm(d, k) for k in d["b"]}   # 바구니 브랜드 한글 이름

    def audit(key, lines, ok_names):
        """검수 — 이유 줄이 ① 55자 안 ② 이름을 대는 브랜드가 이 표에 있는가. 어긋나면 그 줄을 빼고 로그에 남긴다."""
        out = []
        for x in lines:
            bad = [n for n in NAMES if n and n in x and n not in ok_names]
            if len(x) > 55:
                print(f"[검수] {key} 이유 줄이 길다({len(x)}자) — 뺌: {x}")
            elif bad:
                print(f"[검수] {key} 이유 줄에 표에 없는 브랜드({'·'.join(bad)}) — 뺌: {x}")
            else:
                out.append(x)
        return out

    def say(auto, key, ok_names=None):
        nt = audit(key, NOTE.get(key) or [], ok_names if ok_names is not None else NAMES)
        auto = [x for x in auto if x][: (1 if nt else 2)]   # 한두 줄 — 이유가 있으면 숫자 한 줄 + 이유
        ls = [f"▸ {x}" for x in auto] + [f"→ {esc(x)}" for x in nt[:2]]
        if ls:
            H.append("<p>" + "<br>".join(ls) + "</p>")

    def ig(w):   # 이/가 — 받침(숫자는 읽는 소리로)
        c = w.strip()[-1:] if w.strip() else ""
        if c.isdigit():
            return "이" if c in "013678" else "가"
        o = ord(c) - 0xAC00 if c else -1
        return "이" if 0 <= o <= 11171 and o % 28 else "가"

    # ① 지역 표
    t = ("<table bordered><caption>지역별 판매 증감</caption><tr>" + _th("지역·채널", "left") + _th("YoY") + _th(LQ) + _th(LM) + _th("WoW") + "</tr>")
    RV = {}
    for n, C, Y in REG:
        w1 = (A1L[n] / pa[n] - 1) if pa.get(n) else None
        vals = [Y.base(True) if Y is not None else None, gb(C, 3), gb(C, 1), w1]
        if n in STALE:
            vals = [None] * 4
        elif n == "아마존 유럽5" and eo:
            vals[3] = None   # 지난주와 견줄 나라 구성이 다르다
        RV[n] = vals
        ev = [False, False, HIT.get((n, "1달"), False), HIT.get((n, "1주"), False)]
        hot = any(v is not None and v >= 0.30 and not e for v, e in zip(vals[1:], ev[1:]))   # 최근(3달·1달·1주)에 +30% 넘은 지역(행사 칸 빼고)
        cs = [(pctg(v) + "†") if (e and v is not None) else cell(v, both=True) for v, e in zip(vals, ev)]
        nl = REGLAB.get(n, n)
        t += ("<tr>" + _td(BU(nl) if hot else nl, "left") + "".join(_td(c) for c in cs) + "</tr>")
    H.append(t + "</table>")
    evn = sorted({x for v in notes for x in re.findall(r"빅딜데이|일본 감사제|블프", v)}, key=["빅딜데이", "일본 감사제", "블프"].index)
    H.append("<p><i>YoY는 아마존만" + (f" · † {'·'.join(evn)} 기간이 섞임" if evn else "") + "</i></p>")
    sh = lambda n: REGLAB.get(n, n).replace("아마존 ", "").replace("틱톡샵 미국", "틱톡샵")
    r3 = [(n, v[1]) for n, v in RV.items() if n not in ("전 지역 합산", "아마존 전 지역") and v[1] is not None]
    au = []
    if len(r3) >= 2:
        hi, lo = max(r3, key=lambda x: x[1]), min(r3, key=lambda x: x[1])
        au.append(f"{LQ}는 {sh(hi[0])}({pctg(hi[1])}){ig(sh(hi[0]))} 가장 빠르고 {sh(lo[0])}({pctg(lo[1])}){ig(sh(lo[0]))} 가장 느리다")
    tv, av = (RV.get("틱톡샵 미국") or [None] * 4)[2], (RV.get("아마존 전 지역") or [None] * 4)[2]
    if tv is not None and av is not None and (tv > 0) != (av > 0):
        au.append(f"{LM}은 틱톡샵({pctg(tv)})과 아마존({pctg(av)})이 반대로 갔다")
    say(au, "region")

    # 2026-11-23 16차(사용자 "종목은 5개씩 순위 · 좋아지는 브랜드 판매 증감·비중 변화도 각각 · 아마존·틱톡은 한 표로") —
    #   ② 좋아지는 브랜드 판매 증감 ③ 같은 5개 비중 변화율 ④ 아마존·틱톡샵 채널별 순위 나란히(한 표). 브랜드 표는 5개 · 순위 칸.
    TOPN = 5
    A = R.get("amz") or R["us"]
    AY = A.rows(True)
    col = {k: {} for k in S}
    for k, r in S.items():
        col[k]["3"] = r["x"] / 100 - 1
        col[k]["1"] = r["y"] / 100 - 1
        if NEWK and pu.get(k) and U1.get(k):   # 바구니가 늘어난 주 — 지난주 바구니 안 비중끼리
            t_, tp_ = sum(U1.get(j, 0) for j in pu), sum(pu.values())
            if t_ and tp_:
                col[k]["w"] = (U1[k] / t_) / (pu[k] / tp_) - 1
        elif ps.get(k) and k in S1:
            col[k]["w"] = S1[k] / ps[k] - 1
        if k in AY:
            col[k]["y"] = AY[k]["x"] / 100 - 1
    def GV0(pk):
        out = {}
        for k in pk:
            g3, g1 = S[k]["g"]
            out[k] = (AY[k]["g"][0] if k in AY else None, g3, g1, (U1[k] / pu[k] - 1) if pu.get(k) and U1.get(k) else None)
        return out
    hitn = lambda k: sum(1 for v in col[k].values() if v >= 0.10)
    upq = lambda k: bool(prev_all and prev_all.get(k) and GOOD[S[k]["q"]] > GOOD[prev_all[k]])   # 지난주보다 국면 칸이 좋아짐
    # 후보 = 두 기간 이상 +10%(한 기간만 반짝은 뺀다 — 11/23 미샤) + 빠르게 좋아지는 국면(지금 가속 칸 · 또는 이번 주 칸이 올라와 가속·반등)
    fast = lambda k: S[k]["q"] == "성장 가속" or (upq(k) and S[k]["q"] in ("성장 가속", "반등 중"))
    pick = [k for k in S if listed(d, k) and S[k]["s"] >= MIN and (hitn(k) >= 2 or fast(k))]
    # 순위 = 3달 동안 K뷰티 비중을 가장 많이 가져온 순(%p · 2026-11-23 사용자 "에이피알은 왜 안 뜨나" — 좋은 기간 개수로 줄 세우면 큰 브랜드가 밀렸다)
    pick.sort(key=lambda k: -(S[k]["s"] - S[k]["sp"]))
    pick = pick[:TOPN]
    # #결론 — 맨 위에 1·2·3등(2026-11-23 사용자 "순위랑 1·2·3등 각각 왜 좋았고 어떻게 좋아지고 뉴스나 어떤 제품이 잘 팔리는지 · 검수 짧게 위에")
    #   ▸ 숫자(아래 표와 같은 계산) · 잘 팔리는 것 = KBCH 미국 아마존 최근 30일 판매액 1·2위 · → 이유 = brief_note.json "top"[브랜드] (확인한 것만)
    if pick:
        H.insert(2, concl_html(d, R, S, pick, GV0(pick), prev_all, NOTE.get("top") or {}, NAMES, HIT, NOTE_ALL.get("_prod") or {}))
    if pick:
        # ② 판매 증감 — 1년 = 아마존 전 지역 3달 YoY · 3달·1달 = 전 지역 합산 직전比 · 1주 = 지난주 수집 30일 판매 대비
        t = ("<table bordered><caption>비중을 가장 많이 가져온 브랜드 — 판매 증감</caption><tr>" + _th("#") + _th("브랜드", "left")
             + _th("YoY") + _th(LQ) + _th(LM) + _th("WoW") + "</tr>")
        GV = {}
        evb = [False, False, HIT.get(("전 지역 합산", "1달"), False), HIT.get(("전 지역 합산", "1주"), False)]   # 지역 표 전 지역 합산과 같은 행사 표시
        for i_, k in enumerate(pick, 1):
            g3, g1 = S[k]["g"]
            gy = AY[k]["g"][0] if k in AY else None
            gw = U1[k] / pu[k] - 1 if pu.get(k) and U1.get(k) else None
            GV[k] = (gy, g3, g1, gw)
            t += ("<tr>" + _td(str(i_)) + _td(nmk(k), "left")
                  + "".join(_td((pctg(v) + "†") if (e and v is not None) else cell(v, 0.30, 1.0)) for v, e in zip(GV[k], evb)) + "</tr>")
        H.append(t + "</table>")
        m3 = (RV.get("전 지역 합산") or [None] * 4)[1]
        au = []
        if m3 is not None:
            fx = [k for k in pick if GV[k][1] is not None and GV[k][1] > m3]
            au.append((f"{len(pick)}개 모두" if len(fx) == len(pick) else f"{len(pick)}개 중 {len(fx)}개가") + f" {LQ} 시장({pctg(m3)})보다 빨리 컸다"
                      + (f" · 가장 빠른 곳은 {nm(d, max(fx, key=lambda k: GV[k][1]))}({pctg(max(GV[k][1] for k in fx))})" if fx else ""))
        ww = [(k, GV[k][3]) for k in pick if GV[k][3] is not None]
        if ww:
            k_, v_ = max(ww, key=lambda x: x[1])
            au.append(f"WoW는 {nm(d, k_)}({pctg(v_)}){ig(nm(d, k_))} 가장 빨랐다")
        say(au, "sales", {nm(d, k) for k in pick})

        # ③ 비중 변화율 — 시장 대비 몫이 늘었나(국면 칸 이름은 뺐다 — 3달·1달 칸이 같은 말이다 · 11/23 사용자 "가속·둔화·반등 헷갈린다")
        t = ("<table bordered><caption>같은 브랜드 — K뷰티 안 비중 변화율</caption><tr>" + _th("#") + _th("브랜드", "left")
             + _th("비중") + _th("YoY") + _th(LQ) + _th(LM) + _th("WoW") + "</tr>")
        for i_, k in enumerate(pick, 1):
            c = col[k]
            co = bool(d["b"].get(k, {}).get("co"))
            nmx = nmk(k)
            nmx = BU(nmx) if (co and hitn(k) >= 3) else B(nmx) if hitn(k) >= 2 else nmx   # 상장사 · 세 기간 이상 +10% = 굵게+밑줄
            t += ("<tr>" + _td(str(i_)) + _td(nmx, "left") + _td(shp(S[k]["s"])) + "".join(_td(cell(c.get(x), 0.10)) for x in ("y", "3", "1", "w"))
                  + "</tr>")
        H.append(t + "</table>")
        au = []
        ttc, amc = R.get("tt"), R.get("amz")
        if ttc and amc:   # 1달 몫을 어느 채널이 끌었나 — 틱톡샵 판매가 아마존보다 50%p 넘게 빨랐던 브랜드
            dr = []
            for k in pick:
                a, b = (ttc.cmp(k, 1, 1) if k in ttc.U else None), (amc.cmp(k, 1, 1) if k in amc.U else None)
                if a and b and a.get("g") is not None and b.get("g") is not None and a["g"] > 0 and a["g"] - b["g"] >= 0.5:
                    dr.append(nm(d, k))
            if dr:
                au.append(f"{LM} 비중은 틱톡샵이 끌어올렸다({'·'.join(dr)})")
        say(au, "share", {nm(d, k) for k in pick})

    # ④ 채널별 순위 — 아마존 · 틱톡샵 나란히 한 표(그 채널 안 비중 변화로 골라 순위 · 칸 숫자 = 그 채널 판매 증감)
    def chan_pick(key, C, CY):
        if C is None:
            return None
        SC = C.rows(False)
        SY = CY.rows(True) if CY is not None else {}
        u1, pu1 = U1C.get(key) or {}, PV.get("u1" + key) or {}
        t1, tp1 = (sum(v for k, v in u1.items() if k in pu1) if pu1 else sum(u1.values())), sum(pu1.values())   # 지난주에도 있던 브랜드끼리(바구니가 늘어난 주)
        pq_ = pq.get(key) or {}
        col_, gv = {}, {}
        for k, r in SC.items():
            c = {"3": r["x"] / 100 - 1, "1": r["y"] / 100 - 1}
            if k in SY:
                c["y"] = SY[k]["x"] / 100 - 1
            if u1.get(k) and pu1.get(k) and t1 and tp1:
                c["w"] = (u1[k] / t1) / (pu1[k] / tp1) - 1
            col_[k] = c
            gv[k] = (SY[k]["g"][0] if k in SY else None, r["g"][0], r["g"][1],
                     (u1[k] / pu1[k] - 1) if u1.get(k) and pu1.get(k) else None)   # 1년(아마존만) · 3달 · 1달 · 1주
        # 순위 기준(2026-11-23 사용자 "객관적인 기준을 만들어서 순위 각각") — 그 채널 안 비중 1% 이상 브랜드를
        # 3달 동안 늘어난 비중(%p) 큰 순으로. 거르기·점수 없음 · 표에 %p 칸을 같이 보여 순위를 바로 검산할 수 있게.
        pk = sorted([k for k in SC if listed(d, k) and SC[k]["s"] >= MIN], key=lambda k: -(SC[k]["s"] - SC[k]["sp"]))
        dpp = {k: (SC[k]["s"] - SC[k]["sp"]) * 100 for k in SC}
        return {"pk": pk[:TOPN], "gv": gv, "dp": dpp, "m3": gb(C, 3), "yr": CY is not None}

    CA, CT = chan_pick("amz", R.get("amz"), R.get("amz")), chan_pick("tt", R.get("tt"), None)
    if CA or CT:
        EV = {"amz": [False, False, HIT.get(("아마존 전 지역", "1달"), False), HIT.get(("아마존 전 지역", "1주"), False)],
              "tt": [False, False, HIT.get(("틱톡샵 미국", "1달"), False), HIT.get(("틱톡샵 미국", "1주"), False)]}
        CL = {"amz": [0, 1, 2, 3] if (CA and CA["yr"]) else [1, 2, 3], "tt": [0, 1, 2, 3] if (CT and CT["yr"]) else [1, 2, 3]}   # 틱톡샵은 작년 자료가 없어 1년 칸이 없다
        def cc(P_, i_, key):
            cl = CL[key]
            if not P_ or i_ >= len(P_["pk"]):
                return "".join(_td("") for _ in range(len(cl) + 2))
            k = P_["pk"][i_]
            g = P_["gv"][k]
            return (_td(nmk(k), "left") + _td(f"{P_['dp'][k]:+.1f}")
                    + "".join(_td((pctg(g[c]) + "†") if (EV[key][c] and g[c] is not None) else cell(g[c], 0.30, 1.0)) for c in cl))
        LB = ["YoY", LQ, LM, "WoW"]
        t = (f"<table bordered><caption>채널별 순위 — 채널 안 비중 1% 이상 · {LQ} 비중 증가(%p) 순 · 오른쪽은 판매 증감</caption><tr>" + _th("#")
             + _th("아마존", "left") + _th("%p") + "".join(_th(LB[c]) for c in CL["amz"])
             + _th("틱톡샵", "left") + _th("%p") + "".join(_th(LB[c]) for c in CL["tt"]) + "</tr>")
        for i_ in range(TOPN):
            if (not CA or i_ >= len(CA["pk"])) and (not CT or i_ >= len(CT["pk"])):
                break
            t += "<tr>" + _td(str(i_ + 1)) + cc(CA, i_, "amz") + cc(CT, i_, "tt") + "</tr>"
        H.append(t + "</table>")
        au = []
        for lab, P_ in (("아마존", CA), ("틱톡샵", CT)):
            if P_ and P_["m3"] is not None:
                fx = [k for k in P_["pk"] if P_["gv"][k][1] is not None and P_["gv"][k][1] > P_["m3"]]
                au.append(f"{lab} {len(fx)}개")
        au = [f"{LQ} 시장보다 빨리 큰 브랜드 — {' · '.join(au)}"] if au else []
        names = {nm(d, k) for P_ in (CA, CT) if P_ for k in P_["pk"]}
        say(au, "ch", names)
    bx = bx_lines(d)
    if bx:
        H.append("<p><b>⚠ 아마존 미국 바이박스 없음</b> <i>(수요 아님 · 다음 달 판매가 꺾임)</i><br>" + "<br>".join(x.lstrip("• ") for x in bx) + "</p>")

    H.append(f"<p><i>순위 = 최근 90일 동안 가져온 비중(%p · QoQ) · 브랜드는 상장사 + ODM 고객사(엔에프씨·제닉)만 · 괄호 = 모회사 · 굵게 = 크게 움직임</i><br>"
             f"<a href=\"{SITE}\">대시보드 · 화장품 트렌드</a></p>")
    global LAST_V
    LAST_V = V
    return "".join(H)

def send(text):
    tok = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not (tok and chat):
        print("텔레그램 토큰·챗ID 가 없다 — 보내지 않는다")
        return False
    ok = True
    parts, cur = [], ""
    for line in text.split("\n"):            # 4,096자 제한 — 줄 단위로 나눈다
        if len(cur) + len(line) + 1 > 3900:
            parts.append(cur)
            cur = ""
        cur += line + "\n"
    parts.append(cur)
    for p in parts:
        data = urllib.parse.urlencode({"chat_id": chat, "text": p.rstrip(), "parse_mode": "HTML", "disable_web_page_preview": "true"}).encode()
        with urllib.request.urlopen(urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage", data=data), timeout=30) as r:
            ok = ok and r.status == 200
    return ok


def send_rich(html, text):
    """리치(테두리 표)로 먼저 · 안 되면 예전 HTML 평문(send)."""
    sys.path.insert(0, str(HERE.parent))
    try:
        import telegram_send as tg
    except Exception as ex:
        print(f"telegram_send 를 못 불러옴({ex}) — 평문으로")
        return send(text)
    if not tg.configured():
        print("텔레그램 토큰·챗ID 가 없다 — 보내지 않는다")
        return False
    p = {"chat_id": tg.CHAT_ID, "rich_message": {"html": html[:30000]}}
    res = tg._api("sendRichMessage", body=json.dumps(p, ensure_ascii=False).encode("utf-8"), ctype="application/json; charset=utf-8")
    if res.get("ok"):
        print("리치 전송 성공")
        return True
    print(f"리치 실패 {str(res)[:200]} — 평문으로")
    return send(text)


# 2026-12-15 사용자 "주중에도 계속 돌아가게 — 지역별 주중에 두 번씩": 회차가 주 3번이다.
#   주말 회차 = 토 18시(KST) 시작 · 브리핑은 이 회차만 보낸다
#   주중 회차 = 화 18시 · 목 18시 시작 · 8개국(+틱톡샵)을 다시 받아 화면만 갱신(브리핑 없음 · 배포 생략 표시)
# 8개국 한 회차 ≈ 한도의 2.7배라 회차 하나가 1.5~2일 걸린다 — 주 3회면 Keepa 한도(시간당 약 5%)를 거의 다 쓴다.
ROUND_DAYS = {5: "주말", 1: "주중", 3: "주중"}   # weekday → 회차 종류 (토·화·목 18시 시작)
ROUND_HOUR = 18


def round_start(nowt=None):
    """지금 진행 중인 회차의 시작(KST 날짜)과 종류 — 가장 최근의 토·화·목 18시."""
    nowt = nowt or kst_now()
    for back in range(8):
        d = nowt.date() - dt.timedelta(days=back)
        if d.weekday() in ROUND_DAYS and (back > 0 or nowt.hour >= ROUND_HOUR):
            return d, ROUND_DAYS[d.weekday()]
    raise RuntimeError("회차 시작을 못 찾음")


def due():
    """이번 회차(토·화·목 18시 시작) 이후 미국 국면 원재료가 없으면 차례.
    파일 이름 = Keepa asOf(미국 날짜). KST 18시 = 미국 동부 04시라 회차 시작일과 미국 날짜가 같다 —
    asOf ≥ 회차 시작일이면 이번 회차에 받은 것. (주말 회차는 예전 규칙 '이번 주 일요일 −1일 = 토요일'과 같다.)"""
    r0, kind = round_start()
    files = sorted((HERE / "data" / "phase").glob("20??-??-??.json"))
    last = dt.date.fromisoformat(files[-1].name[:10]) if files else dt.date(2000, 1, 1)
    got = last >= r0
    print(f"마지막 국면 원재료 {last} · 이번 회차({kind}) 시작 {r0} 18시 → {'이미 받음' if got else '차례'}")
    return not got


def fm_due():
    """이번 회차 시작일 이후(KST 날짜) 틱톡샵 FastMoss 덤프(data/phase/fm/*.txt)가 없으면 차례 — 종료코드 0."""
    r0, kind = round_start()
    fms = sorted((HERE / "data" / "phase" / "fm").glob("20??-??-??*.txt"))
    last = fms[-1].name[:10] if fms else ""
    got = bool(last) and last >= r0.isoformat()
    print(f"마지막 FastMoss 덤프 {last or '없음'} · 이번 회차({kind}) 시작 {r0} → {'이미 받음' if got else '차례'}")
    return not got


def brief_round(asof):
    """이 KBPH asOf(미국 날짜)가 주말 회차 것인가 — 토·일·월(주말 회차가 늦어져 월요일에 미국을 받은 경우)."""
    try:
        return dt.date.fromisoformat(asof[:10]).weekday() in (5, 6, 0)
    except ValueError:
        return True


MKN = {"uk": "영국", "de": "독일", "fr": "프랑스", "it": "이탈리아", "es": "스페인", "jp": "일본", "ca": "캐나다"}


def fresh_mk(d):
    """이번 회차(KBPH asOf)에 새로 받은 아마존 시장 — 미국 + mk 중 asOf 가 [KBPH asOf, +5일] 인 나라.
    2026-12-14: 같은 날만 셌더니 일요일 국면(미국 12/12) 뒤 일요일·월요일에 이어받은 유럽·캐나다(12/13)가
    '새로 받은 시장'에 안 들어 수정본이 안 나갔다 — week_recv --todo 와 같은 창(5일)으로 센다."""
    a0 = dt.date.fromisoformat(d["asOf"])
    def ok(x):
        try:
            g = (dt.date.fromisoformat(x.get("asOf") or "") - a0).days
        except ValueError:
            return False
        return 0 <= g <= 5
    return sorted(["us"] + [k for k, x in (d.get("mk") or {}).items() if ok(x)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--send", action="store_true")
    ap.add_argument("--due", action="store_true")
    ap.add_argument("--fm-due", action="store_true")
    ap.add_argument("--round", action="store_true")
    ap.add_argument("--force", action="store_true", help="같은 asOf 라도 다시 보낸다")
    ap.add_argument("--html", help="리치 메시지 html 을 이 파일에 쓴다(점검용)")
    a = ap.parse_args()
    if a.due:
        return 0 if due() else 1
    if a.fm_due:
        return 0 if fm_due() else 1
    if a.round:
        r0, kind = round_start()
        print(f"회차 {kind} · 시작 {r0} {ROUND_HOUR}시(KST)")
        return 0 if kind == "주말" else 1
    d = load()
    prev = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else None
    mk = fresh_mk(d)
    # 같은 날 다시 받은 회차(2026-11-15 사용자 "같은 날짜라도 깔끔하게 다시 보내 · 늘 이렇게"):
    #   아침 판 뒤에 빠진 나라를 다시 받아 새로 받은 시장이 늘면 '수정본'을 다시 보낸다.
    #   칸 바뀜은 아침 판이 아니라 지난주 판(base)과 견준다 — 아침 판끼리 견주면 '빠졌던 나라가 들어온 것'이 칸 바뀜처럼 보인다.
    same = bool(prev and prev.get("asOf") == d["asOf"])
    base = (prev or {}).get("base") if same else prev
    added = [k for k in mk if k not in ((prev or {}).get("mk") or [])] if same else []
    # 틱톡샵 일별이 일주일 넘게 늘었을 때도 수정본(2026-11-23 · FastMoss → EchoTik 으로 바꾼 날 11/14 → 11/22)
    tte = ((d.get("tt") or {}).get("end") or "")
    ptte = (prev or {}).get("tte") or ""
    tmore = bool(same and tte and ptte and (dt.date.fromisoformat(tte) - dt.date.fromisoformat(ptte)).days >= 7)
    if same and tte and not ptte:          # 옛 상태 파일엔 tte 가 없다 — 이번 주는 아침 판이 FastMoss 11/14 까지였다
        tmore = tte >= "2026-11-21"
        ptte = "2026-11-14"
    redo = same and (bool(added) or tmore or a.force)
    R = build(d)
    text, st = message(d, R, base)
    note = None
    if redo:
        head, rest = text.split("\n", 1)
        parts = []
        if added:
            parts.append(f"{'·'.join(MKN[k] for k in MKN if k in added)} 아마존")
        if tmore:
            parts.append(f"틱톡샵 {int(tte[5:7])}/{int(tte[8:10])}까지")
        note = (" · ".join(parts) + " 반영") if parts else "다시 보냄"
    html = rich(d, R, base, note if redo else None)
    print(text)
    print(f"\n[{len(text)}자 · 리치 {len(html)}자]")
    if a.html:
        pathlib.Path(a.html).write_text(html, encoding="utf-8")
        print(f"리치 html → {a.html}")
    if not a.send:
        return 0
    if same and not redo:
        print(f"KBPH {d['asOf']} 는 이미 보냈다(새로 받은 시장 없음) — 안 보낸다")
        return 0
    if not same and not a.force and not brief_round(d["asOf"]):
        print(f"KBPH {d['asOf']} 는 주중 회차(화·목) 원재료 — 브리핑은 주말 회차만 보낸다(2026-12-15) · 안 보낸다")
        return 0
    if send_rich(html, text):
        STATE.write_text(json.dumps({"asOf": d["asOf"], "sent": kst_now().isoformat(timespec="minutes"), "end": R["end"], "q": st,
                                     "mk": mk, "base": base, "tte": tte, "v": LAST_V},
                                    ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print("보냄" + (" (수정본)" if redo else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
