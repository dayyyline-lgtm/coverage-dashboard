# -*- coding: utf-8 -*-
"""
백화점 업계 외국인 매출 비중 추정 — 월간 자동 갱신 (2026-12-11 · → DEPTSHR)

사용자(진): 지난달 만든 데이터랩 워크북('백화점_외국인비중_로데이터_20261110')을 "매달 자동으로 한 달씩 늘리기" · "다섯 개 다, 대시보드로".
워크북 '월별_추정' 시트의 산식을 그대로 옮겼다(워크북은 건드리지 않는다 · 상수는 워크북 '보정'·'업계_매출액기준' 시트 값).

  분자 F = 데이터랩 외국인 카드 결제액 · 업종 '대형쇼핑몰' · 전국(SGG 98)  R  + 우2동(센텀) 보완 T   (억원 = 천원 ÷ 100,000)
           T(2026-01~) = MAX(0, S(t−12)·(R(t)−S(t)) ÷ (R(t−12)−S(t−12)) − S(t))   S = 우2동(26350520) 원값
           (우2동은 2026-01 부터 집계가 사실상 끊겨 — 센텀시티 몫을 전년 비중으로 채운다)
  분모 D = 백화점 판매액지수(경상 · 2020=100) — ECOS 블록 I74B(=KOSIS 같은 값 · 2023-01~2026-09 워크북과 전부 일치 확인)
  월별   I = k · F ÷ D
  3개월  J = k · ΣF(3) ÷ ΣD(3)
  매출액 기준 상단 Q = J · P   (P = 매출액÷카드 배율 · 2025 1.0986 → 1H26 1.2006 → 3Q26 1.1200 직선 보간 · 끝값 유지)
  k = 0.003731419104 (공시치 7점 P05·P06·P07·P11·P12·P13·P14 원점 통과 최소제곱 · 워크북 값).
  새 공시치(회사 전사 외국인 매출 비중)가 기사에 뜨면 deptshare_pub.py 가 잡아 조건이 맞을 때만 더하고 k 를 다시 맞춘다
  (기록 deptshare/pub_auto.json · 블록 kHist · 조건 밖은 '확인 필요' 후보로만). 2026-12-11~.

  python fetch_deptshare.py            # 새 달 + 최근 2개월(수정 반영) 받기 → 계산 → DEPTSHR 블록 교체(바뀐 게 없으면 손대지 않음)
  python fetch_deptshare.py --check    # seed(워크북 원값) 전 구간을 다시 받아 대조 → deptshare/check.json
  python fetch_deptshare.py --dry-run  # 출력만
  python fetch_deptshare.py --offline  # 데이터랩을 묻지 않고 지금 가진 값으로 계산만
"""
import json, os, re, sys, time, datetime, urllib.request, urllib.parse

try:
    from collector_health import note_health
except Exception:                       # 로컬 검증용
    def note_health(*a, **k):
        print("[health]", *a)

HTML = "public/index.html"
SEED = "deptshare/seed.json"
CHECK = "deptshare/check.json"
KST = datetime.timezone(datetime.timedelta(hours=9))
URL = "https://datalab.visitkorea.or.kr/visualize/getTempleteData.do"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
SGG_ALL, SGG_U2 = "98", "26350520"
BUDGET_S = 120

K = 0.003731419104                      # 보정!C16 (k 전체 · 7점)
SWITCH_T = 1                            # 보정!C14 (우2동 보완 켬)
T_FROM = "202601"
P_PTS = [(24306.5, 1.098568333, "2025"), (24315.5, 1.2005628, "1H26"), (24320.0, 1.119999524, "3Q26")]
P_FROM = "202501"                       # 배율은 2025-01 부터만(워크북과 같게)
SHOW_FROM = "202301"                    # 2022 이전은 업종 구성이 달라 참고용 — 화면은 2023-01 부터
# 공시치(전사 외국인 매출 비중) — 워크북 '공시치' 시트 · 차트 표시월 기준
PUB = [
    {"ym": "202408", "v": 4.0, "who": "신세계", "what": "3Q24"},
    {"ym": "202508", "v": 4.5, "who": "롯데", "what": "3Q25"},
    {"ym": "202508", "v": 5.1, "who": "신세계", "what": "3Q25"},
    {"ym": "202602", "v": 6.0, "who": "현대", "what": "1Q26"},
    {"ym": "202605", "v": 7.5, "who": "현대", "what": "2Q26"},
    {"ym": "202606", "v": 7.0, "who": "업계", "what": "2026년 6월 시점"},
    {"ym": "202608", "v": 8.0, "who": "현대", "what": "3Q26"},
    {"ym": "202610", "v": 7.5, "who": "현대", "what": "2026년 10월", "fit": False},
    # 2026-12-22 추가 — 신세계 실적 발표(전사). k 는 그대로(fit False) — 같은 숫자를 다시 쓴 기사가 '새 후보'로 뜨지 않게 하는 몫도 있다
    {"ym": "202511", "v": 5.7, "who": "신세계", "what": "4Q25", "fit": False},
    {"ym": "202602", "v": 6.9, "who": "신세계", "what": "1Q26", "fit": False},
    {"ym": "202605", "v": 8.2, "who": "신세계", "what": "2Q26", "fit": False},
    {"ym": "202608", "v": 7.5, "who": "신세계", "what": "3Q26", "fit": False},
]


def _q(sgg, ym):
    p = {"qid": "LN_10_02_003", "SGG_CD": sgg, "BASE_YM1": ym, "BASE_YM2": ym, "tabDiv": "2", "srchAreaDate": "1",
         "sggIntgYnFlag": "N", "dnname": "x"}
    req = urllib.request.Request(URL, data=urllib.parse.urlencode(p).encode(), headers={
        "User-Agent": UA, "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8")).get("list") or []


def card(sgg, ym):
    """그 지역·그 달 '대형쇼핑몰' 외국인 카드 결제액(천원 · 원값 그대로). 그 달이 아직 없으면 None."""
    L = _q(sgg, ym)
    if not L:
        return None
    m = next((x for x in L if x.get("DPTR_REGN_DTL_NM") == "대형쇼핑몰"), None)
    return int(round(float(m.get("DTL_TOU_NUM") or 0))) if m else 0


def _months(a, b):
    out, y, m = [], int(a[:4]), int(a[4:])
    while f"{y}{m:02d}" <= b:
        out.append(f"{y}{m:02d}")
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out


def _shift(ym, n):
    y, m = int(ym[:4]), int(ym[4:]) - 1 + n
    return f"{y + m // 12}{m % 12 + 1:02d}"


def _const(html, name):
    m = re.search(r"const %s\s*=\s*(\{.*?\});\n" % re.escape(name), html, re.S)
    return json.loads(m.group(1)) if m else None


def _put(html, name, obj):
    block = "const %s = %s;" % (name, json.dumps(obj, ensure_ascii=False, separators=(",", ":")))
    pat = re.compile(r"const %s\s*=\s*\{.*?\};(?=\n)" % re.escape(name), re.S)
    if pat.search(html):
        return pat.sub(lambda m: block, html, count=1)
    anchor = re.search(r"const DEPTFRN\s*=\s*\{.*?\};(?=\n)", html, re.S) or re.search(r"const LIVE\s*=\s*\{.*?\};", html, re.S)
    if not anchor:
        raise RuntimeError("DEPTSHR 삽입 기준(const DEPTFRN / const LIVE)을 못 찾음")
    return html[:anchor.end()] + "\n" + block + html[anchor.end():]


def mult(ym):
    """매출액÷카드 배율 P — 워크북 P열과 같은 직선 보간. 2025-01 전은 None, 3Q26 뒤는 끝값(1.12) 유지."""
    if ym < P_FROM:
        return None
    n = int(ym[:4]) * 12 + int(ym[4:])
    (x0, y0, _), (x1, y1, _), (x2, y2, _) = P_PTS
    if n <= x0:
        return y0
    if n <= x1:
        return y0 + (y1 - y0) * (n - x0) / (x1 - x0)
    if n <= x2:
        return y1 + (y2 - y1) * (n - x1) / (x2 - x1)
    return y2


def compute(months, R, S, D, K=K):
    """원값(천원) R·S, 지수 D → 화면용 시리즈(%) · 억원."""
    out = {"T": [], "F": [], "I": [], "J": [], "Q": [], "P": []}
    F = {}
    for ym in months:
        r, s = R.get(ym), S.get(ym)
        t = 0.0
        if r is not None and ym >= T_FROM:
            p = _shift(ym, -12)
            r0, s0 = R.get(p), S.get(p)
            if s is not None and r0 is not None and s0 is not None and (r0 - s0) != 0:
                t = max(0.0, (s0 / 1e5) * (r / 1e5 - s / 1e5) / (r0 / 1e5 - s0 / 1e5) - s / 1e5)
        f = (r / 1e5 + SWITCH_T * t) if r is not None else None
        F[ym] = f
        out["T"].append(round(t, 5) if r is not None else None)
        out["F"].append(round(f, 5) if f is not None else None)
    for i, ym in enumerate(months):
        f, d = F.get(ym), D.get(ym)
        out["I"].append(round(K * f / d * 100, 4) if f is not None and d else None)
        w = months[max(0, i - 2):i + 1]
        if len(w) == 3 and all(F.get(x) is not None for x in w) and all(D.get(x) for x in w):
            j = K * sum(F[x] for x in w) / sum(D[x] for x in w)
            out["J"].append(round(j * 100, 4))
            p = mult(ym)
            out["P"].append(round(p, 6) if p is not None else None)
            out["Q"].append(round(j * p * 100, 4) if p is not None else None)
        else:
            out["J"].append(None); out["P"].append(None); out["Q"].append(None)
    return out


def _tell(adopt, cand, st):
    """텔레그램 한 통 — 자동 반영했거나, 회사 하나의 전사 비중으로 보이는 후보가 새로 생겼을 때만.
    점포·채널 단위 / 회사 불명 문장은 안 보낸다(2026-12-22 사용자 "새로 나온 게 아닌데 왜 뜨는 거지" — 다이소 명동역점 70% ·
    11월에 이미 나온 롯데 본점 29% 를 다시 쓴 기사가 왔다). 화면 '확인 필요' 칸에는 그대로 남는다."""
    cand = [c for c in cand if not c["why"].startswith(("회사가 문장에", "점포·채널"))]
    if not (adopt or cand):
        return
    try:
        import telegram_send as TG
        if not TG.configured():
            return
        L = ["🏬 백화점 외국인 비중 — 공시치"]
        h = (st.get("kHist") or [{}])[-1]
        for a in adopt:
            L.append(f"• 반영: {a['who']} {a['what']} {a['v']}% ({a['d']})")
        if adopt:
            L.append(f"  k {h['k_old']:.6f} → {h['k_new']:.6f} · {h['last'][:4]}.{h['last'][4:]} 3개월 {h['J_old']:.2f}% → {h['J_new']:.2f}%")
        for c in cand[:5]:
            L.append(f"• 확인 필요: {c['who']} {c['what']} {c['v']}% (기사 {c['d']}) — {c['why']}\n  “{c['sent'][:140]}”\n  {c['u']}")
        TG.send("\n".join(L), parse_mode=None)
    except Exception as e:
        print(f"  텔레그램 생략: {e}")


def ecos_dept(html):
    e = _const(html, "ECOS") or {}
    v = ((e.get("s") or {}).get("I74B") or {}).get("v") or {}
    return {k.replace("-", ""): float(x) for k, x in v.items() if x is not None}, e.get("asOf")


def main():
    html = open(HTML, encoding="utf-8").read()
    seed = json.load(open(SEED, encoding="utf-8"))
    old = _const(html, "DEPTSHR") or {}
    raw = old.get("raw") or {}
    R = dict(seed["R98"]); S = dict(seed["S_u2"])
    R.update({k: v for k, v in (raw.get("R") or {}).items() if v is not None})
    S.update({k: v for k, v in (raw.get("S") or {}).items() if v is not None})
    D = {k: float(v) for k, v in seed["D2022"].items()}
    ecos, ecos_asof = ecos_dept(html)
    D.update(ecos)

    now = datetime.datetime.now(KST)
    last = _shift(now.strftime("%Y%m"), -1)          # 지난달까지만 묻는다
    offline = "--offline" in sys.argv
    t0 = time.time()
    fetched = []
    if not offline:
        have = max(k for k in R if R[k] is not None)
        todo = [m for m in _months(_shift(have, -2), last)]
        if "--check" in sys.argv:
            todo = sorted(set(_months(min(seed["R98"]), last)))
        for ym in todo:
            if time.time() - t0 > (BUDGET_S * 3 if "--check" in sys.argv else BUDGET_S):
                print(f"  시간 예산 — {ym} 에서 멈춤(다음 회차가 잇는다)"); break
            try:
                r = card(SGG_ALL, ym)
                if r is None:
                    print(f"  {ym}: 데이터랩 아직 공표 전"); break
                s = card(SGG_U2, ym)
            except Exception as e:
                note_health("백화점 외국인 비중", f"{ym} 받기 실패: {type(e).__name__}: {str(e)[:80]}")
                print(f"[백화점 외국인 비중] {ym} 받기 실패 — 기존 값 보존: {e}")
                if "--check" in sys.argv:
                    continue
                break
            fetched.append((ym, r, s))
            time.sleep(0.15)

    if "--check" in sys.argv:
        rows, bad = [], 0
        for ym, r, s in fetched:
            r0, s0 = seed["R98"].get(ym), seed["S_u2"].get(ym)
            if r0 is None:
                continue
            ok = (r == r0 and s == s0)
            bad += 0 if ok else 1
            rows.append({"ym": ym, "R_now": r, "R_wb": r0, "S_now": s, "S_wb": s0, "same": ok})
        rep = {"at": now.strftime("%Y-%m-%d %H:%M KST"), "checked": len(rows), "diff": bad, "rows": rows,
               "new": [{"ym": ym, "R": r, "S": s} for ym, r, s in fetched if ym not in seed["R98"]]}
        os.makedirs(os.path.dirname(CHECK), exist_ok=True)
        json.dump(rep, open(CHECK, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"[대조] 워크북 원값 {len(rows)}개월 중 다른 달 {bad}개 → {CHECK}")

    for ym, r, s in fetched:
        R[ym] = r; S[ym] = s
    # 워크북 seed 와 다른 값이 들어오면(데이터랩 사후 수정) 새 값을 쓰되 기록한다
    rev = [ym for ym, r, s in fetched if ym in seed["R98"] and (seed["R98"][ym] != r or seed["S_u2"][ym] != s)]

    lastR = max(k for k in R if R[k] is not None)
    months = _months(min(R), lastR)

    # ── 공시치 자동 감지 → k 다시 맞추기 ─────────────────────────────
    import deptshare_pub as DP
    st = DP._load()
    base = compute(months, R, S, D, K=1.0)                        # k 를 뺀 3개월 값 x(ym)
    X = {m: (v / 100 if v is not None else None) for m, v in zip(months, base["J"])}
    k_now = (st.get("kHist") or [{}])[-1].get("k_new", K)
    have = {(p["who"], p["ym"]): p["v"] for p in PUB}
    have.update({(p["who"], p["ym"]): p["v"] for p in st.get("adopted") or []})
    found = []
    if not offline and "--no-pub" not in sys.argv:
        try:
            found = DP.collect(st)
        except Exception as e:
            note_health("백화점 공시치 감지", f"{type(e).__name__}: {str(e)[:80]}")
            print(f"[공시치 감지] 실패 — 이번엔 건너뜀: {e}")
    redo = [c for c in st.get("cand") or [] if c.get("why", "").startswith("그 달 모델값이 아직 없음")]
    keep = [c for c in st.get("cand") or [] if c not in redo]
    Jat = lambda ym: (X[ym] * k_now * 100) if X.get(ym) else None
    adopt, cand = DP.judge(found + [dict(c, why="") for c in redo], have, Jat)
    at = now.strftime("%Y-%m-%d %H:%M KST")
    if adopt:
        st.setdefault("adopted", []).extend(dict(a, at=at) for a in adopt)
        pts = [(p["ym"], p["v"]) for p in PUB if p.get("fit", True)] + [(p["ym"], p["v"]) for p in st["adopted"]]
        pts = [(m, v) for m, v in pts if X.get(m)]
        k_new = sum(X[m] * v / 100 for m, v in pts) / sum(X[m] ** 2 for m, v in pts)
        lm = max(m for m in months if X.get(m))
        st.setdefault("kHist", []).append({
            "at": at, "k_old": round(k_now, 12), "k_new": round(k_new, 12), "n": len(pts),
            "added": [{k2: a[k2] for k2 in ("who", "what", "ym", "v", "d", "u")} for a in adopt],
            "last": lm, "J_old": round(X[lm] * k_now * 100, 4), "J_new": round(X[lm] * k_new * 100, 4)})
        print(f"[공시치] 새로 반영 {len(adopt)}개 → k {k_now:.9f} → {k_new:.9f}")
        k_now = k_new
    seenc = set()
    allc = []
    for c in cand + keep:
        key = (c["u"], c["sent"])
        if key not in seenc:
            seenc.add(key); allc.append(c)
    new_c = [c for c in cand if (c["u"], c["sent"]) not in {(x["u"], x["sent"]) for x in keep}]
    st["cand"] = sorted(allc, key=lambda c: c["d"], reverse=True)[:30]
    if not offline:
        os.makedirs("deptshare", exist_ok=True)
        json.dump(st, open(DP.STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if (adopt or new_c) and not offline and "--dry-run" not in sys.argv:
        _tell(adopt, new_c, st)

    ser = compute(months, R, S, D, K=k_now)
    i0 = months.index(SHOW_FROM)
    show = months[i0:]
    cut = {k: v[i0:] for k, v in ser.items()}
    # 전년 같은 달 대비(%p)
    yoy = {}
    for key in ("I", "J", "Q"):
        arr = []
        for j, ym in enumerate(show):
            a = ser[key][i0 + j]
            pi = i0 + j - 12
            b = ser[key][pi] if pi >= 0 else None
            arr.append(round(a - b, 4) if a is not None and b is not None else None)
        yoy[key] = arr
    lastD = max(k for k in D)
    out = {
        "asOf": old.get("asOf"),
        "src": "한국관광 데이터랩 외국인 카드 결제액(업종 '대형쇼핑몰' · 전국) ÷ 백화점 판매액지수(KOSIS·ECOS 경상) × k",
        "k": round(k_now, 12), "kBase": K, "kHist": st.get("kHist") or [],
        "pubCand": [{k2: c[k2] for k2 in ("who", "v", "ym", "what", "sent", "why", "d", "u")} for c in st["cand"][:12]],
        "pPts": [[x, y, n] for x, y, n in P_PTS],
        "months": show,
        "I": cut["I"], "J": cut["J"], "Q": cut["Q"], "P": cut["P"], "F": cut["F"], "T": cut["T"],
        "D": [D.get(m) for m in show],
        "yoy": yoy,
        "pub": PUB + [{"ym": a["ym"], "v": a["v"], "who": a["who"], "what": a["what"], "auto": 1, "d": a["d"], "u": a["u"]}
                      for a in st.get("adopted") or []],
        "lastCard": lastR, "lastIdx": lastD,
        "revised": rev,
        "raw": {"R": {m: R[m] for m in months if m not in seed["R98"] or seed["R98"][m] != R[m]},
                "S": {m: S[m] for m in months if m not in seed["S_u2"] or seed["S_u2"][m] != S[m]}},
    }
    lm = [m for m, v in zip(show, out["I"]) if v is not None]
    if lm:
        j = show.index(lm[-1])
        print(f"  마지막 계산월 {lm[-1]}: 월별 {out['I'][j]:.2f}% · 3개월 {out['J'][j]:.2f}% · 매출액 기준 {out['Q'][j] if out['Q'][j] is None else round(out['Q'][j], 2)}%")
    print(f"  카드 {lastR}까지 · 지수 {lastD}까지 · 이번에 받은 달 {[f[0] for f in fetched][-4:]}{' · 사후 수정 ' + str(rev) if rev else ''}")

    if "--dry-run" in sys.argv:
        return
    if {k: v for k, v in out.items() if k != "asOf"} == {k: v for k, v in old.items() if k != "asOf"}:
        print("[백화점 외국인 비중] 바뀐 것 없음 — 파일 그대로"); return
    out["asOf"] = now.strftime("%Y-%m-%d %H:%M KST")
    html = _put(html, "DEPTSHR", out)
    open(HTML, "w", encoding="utf-8").write(html)
    print("[백화점 외국인 비중] DEPTSHR 갱신")


if __name__ == "__main__":
    main()
