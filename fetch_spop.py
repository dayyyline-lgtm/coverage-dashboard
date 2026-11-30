# -*- coding: utf-8 -*-
"""서울 생활인구 — 단기체류 외국인 · 호텔·백화점이 있는 행정동의 '서울 외국인 중 비중' (2026-11-27 → const SPOP)

사용자: "백화점 외국인 체류 시간 같은 건 활용 안 하나" → 찾아 보니 서울시·KT 생활인구(단기체류 외국인)가 행정동 × 시간대 × 날짜로 있다 → "일단 붙여보자".

출처(서울 열린데이터광장 · 키 불필요 · 월별 zip):
  ① 옛 판  OA-14993 '행정동 단위 서울 생활인구(단기체류 외국인)'  2017~2026-07 (생산 끝 · seq = YYMM · infSeq 3)
  ② 새 판  OA-23018 '[단기외국인] 행정동별 서울 생활인구(250m)'   2026-06~    (seq = YYYYMM · infSeq 1 · 한 달 늦게 · 국적별 칸)
  ⚠ 새 판 zip 은 날짜별 CSV 여러 개이고, 파일마다 구분자(쉼표·세미콜론)가 다르며 동 코드 뒤에 공백이 붙는다.

무엇을 내나 — 동마다 달마다
  새벽(02~05시) 평균 인원 = 그 동에 묵는 외국인 ≈ 호텔 투숙객 · 낮(10~21시) 평균 인원 = 상권에 온 외국인
  비중 = 그 동 ÷ 서울 전체(같은 판 안에서). ⚠ 서울 전체가 2023~2026 내내 15~19만 명으로 평평하다(방한객은 크게 늘었는데) —
  KT 로밍 위주로 잡혀 수준·전년비는 성장을 낮게 잡는다(서울신라 판매 객실과 전년비 상관 −0.19). 그래서 '비중'과 분기 사이 흐름만 본다.
  검산(2026-11-27): 삼성1동 새벽 — 인터컨티넨탈 코엑스 폐관(24Q2→24Q3) −44% · 웨스틴 개관(25Q3→25Q4) +50% · GS 판매 객실과 분기 사이 변화 상관 0.99.
  옛 판 → 새 판은 같은 달인데 동마다 수준이 0.4~1.7배 다르다(집계 방식 변경) → 겹친 달(2026-06·07)의 비율로 동마다 눈금을 맞춰 잇는다.

  python fetch_spop.py           # 새 판 빠진 달만 받아 붙인다(평소 · 새 달이 없으면 요청 1건)
  python fetch_spop.py --seed    # 옛 판 2023-01~2026-07 + 새 판 전부 다시(약 250MB 내려받음 · 이 PC 에서)
  python fetch_spop.py --dry-run

중간 결과(동별 월평균 · 대상 동만)는 spop/monthly.json — 원본 재배포 금지 조건이라 원자료는 저장소에 두지 않는다.
"""
import copy, csv, datetime, io, json, os, re, sys, time, urllib.parse, urllib.request, zipfile

from collector_health import note_health

HTML = "public/index.html"
STORE = "spop/monthly.json"
STAY = "spop/stay.json"           # 체류인구(OA-22894) 월별·이번 달 날짜별 — 대상 동 + 서울 합만
KST = datetime.timezone(datetime.timedelta(hours=9))
URL = "https://datafile.seoul.go.kr/bigfile/iot/inf/nio_download.do?useCache=false"
START = "202301"
OLD_END = "202607"
NIGHT = {"02", "03", "04", "05"}
DAY = {f"{h:02d}" for h in range(10, 22)}
SRC = "서울 생활인구(외국인)"

# 대상 행정동 — [이름, 무엇이 있나, 종목들, 쓰는 시간대(n 새벽 · d 낮)]
DONG = {
    "11170625": ["한강로동", "서울드래곤시티(서부T&D) · 용산역", ["서부T&D"], "n"],
    "11680580": ["삼성1동", "그랜드 인터컨티넨탈·웨스틴(GS피앤엘) · 현대 무역센터 · 코엑스", ["GS피앤엘", "현대백화점"], "nd"],
    "11140580": ["장충동", "서울신라 · 신라면세 서울(호텔신라)", ["호텔신라"], "nd"],
    "11140520": ["소공동", "롯데 본점 · 롯데호텔 · 웨스틴조선", ["롯데쇼핑"], "d"],
    "11710710": ["잠실6동", "롯데 월드타워점 · 롯데월드몰", ["롯데쇼핑"], "d"],
    "11710680": ["잠실3동", "롯데 잠실점", ["롯데쇼핑"], "d"],
    "11560535": ["영등포동", "롯데 영등포점 · 신세계 타임스퀘어점", ["롯데쇼핑", "신세계"], "d"],
    "11215840": ["자양3동", "롯데 건대스타시티점", ["롯데쇼핑"], "d"],
    "11140540": ["회현동", "신세계 본점 · 신세계면세 명동", ["신세계"], "d"],
    "11650581": ["반포4동", "신세계 강남점", ["신세계"], "d"],
    "11680545": ["압구정동", "현대 압구정본점 · 갤러리아 명품관", ["현대백화점"], "d"],
    "11560540": ["여의동", "더현대 서울 · IFC몰", ["현대백화점"], "d"],
    "11410585": ["신촌동", "현대 신촌점", ["현대백화점"], "d"],
}


def _const(html, name):
    m = re.search(r"const %s\s*=\s*(\{.*?\});" % re.escape(name), html, re.S)
    return json.loads(m.group(1)) if m else None


def _put(html, name, obj):
    block = "const %s = %s;" % (name, json.dumps(obj, ensure_ascii=False, separators=(",", ":")))
    pat = re.compile(r"const %s\s*=\s*\{.*?\};" % re.escape(name), re.S)
    if pat.search(html):
        return pat.sub(lambda m: block, html, count=1)
    at = re.search(r"const DEPTFRN\s*=\s*\{.*?\};", html, re.S) or re.search(r"const LIVE\s*=\s*\{.*?\};", html, re.S)
    if not at:
        raise RuntimeError("SPOP 삽입 기준(const DEPTFRN · LIVE)을 못 찾음")
    return html[:at.end()] + "\n" + block + html[at.end():]


def _months(a, b):
    y, m = int(a[:4]), int(a[4:])
    out = []
    while f"{y}{m:02d}" <= b:
        out.append(f"{y}{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def download(src, ym, timeout=300):
    """→ zip 바이트 · 아직 없는 달이면 None(사이트가 작은 HTML 을 준다)"""
    inf, seq, iseq = ("OA-14993", ym[2:], "3") if src == "old" else ("OA-23018", ym, "1")
    data = urllib.parse.urlencode({"infId": inf, "seq": seq, "infSeq": iseq, "seqNo": ""}).encode()
    req = urllib.request.Request(URL, data=data, headers={"Referer": "https://data.seoul.go.kr/", "User-Agent": "Mozilla/5.0"})
    err = None
    for t in range(3):
        try:
            b = urllib.request.urlopen(req, timeout=timeout).read()
            return b if b[:2] == b"PK" else None
        except Exception as e:
            err = e
            time.sleep(5 * (t + 1))
    raise err


def reduce_zip(b):
    """zip → {"tot": [새벽, 낮], "days": n, "d": {동: [새벽, 낮]}} (그달 평균 인원)"""
    z = zipfile.ZipFile(io.BytesIO(b))
    acc = {}                      # 동 → [새벽 합, 새벽 칸, 낮 합, 낮 칸]
    slots = {"n": set(), "d": set()}
    tot = [0.0, 0.0]
    days = set()
    for n in z.namelist():
        raw = z.read(n)
        for enc in ("cp949", "utf-8-sig"):
            try:
                txt = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        ls = txt.split("\n", 2)
        first = ls[1] if len(ls) > 1 else ls[0]          # 머리줄은 쉼표인데 값 줄은 세미콜론인 파일이 있다(250m 판 · 2026-08~) — 값 줄로 고른다
        sep = ";" if first.count(";") > first.count(",") else ","
        r = csv.reader(io.StringIO(txt), delimiter=sep)
        next(r, None)
        for row in r:
            if len(row) < 4:
                continue
            d, h, dong = row[0].strip(), row[1].strip().zfill(2), row[2].strip()
            try:
                v = float(row[3])
            except ValueError:
                continue
            if not d.isdigit() or len(d) != 8:
                continue
            days.add(d)
            a = acc.setdefault(dong, [0.0, 0, 0.0, 0])
            if h in NIGHT:
                a[0] += v; a[1] += 1; tot[0] += v; slots["n"].add((d, h))
            elif h in DAY:
                a[2] += v; a[3] += 1; tot[1] += v; slots["d"].add((d, h))
    if not acc:
        raise RuntimeError("행을 하나도 못 읽음")
    nn, nd = max(len(slots["n"]), 1), max(len(slots["d"]), 1)
    out = {"tot": [round(tot[0] / nn, 1), round(tot[1] / nd, 1)], "days": len(days), "d": {}}
    for k in DONG:
        a = acc.get(k)
        if a:
            out["d"][k] = [round(a[0] / max(a[1], 1), 1), round(a[2] / max(a[3], 1), 1)]
    return out


# ── 체류인구(OA-22894 · 2026-11-27 사용자 "체류인구인가 뭔가 그것도") ─────────────────────────────
# '[단기외국인] 서울 체류인구(250m)' — 250m 격자 × 체류 시작 시각 × 체류 시간(분 구간) × 국적 · 2025-01~ 월별 zip(seq YYMM · 약 25MB) + 이번 달은
# 날짜별 zip(seq YYMMDD · 약 1MB · **5일 뒤** 공개). 행정동 코드가 같이 와서 동으로 바로 묶는다. 같은 방식이 2025-01 부터라 전년비가 된다(2026-01~).
# 체류 시간 코드 = 구간 아랫값(000 <30분 · 030 · 060 · 120 · 180 · 240 = 4시간 이상) · 시작 00시 = 자정에 이미 있던 사람.
#   숙박 = 시작 00시 × 240(자정부터 4시간 넘게 머문 사람 = 밤을 보낸 사람) · 낮 방문 = 시작 10~18시(전 구간) · 평균 체류 = 구간 가운데값 가중.
# ⚠ 격자 × 국적 × 시간 칸이 3명 미만이면 '*'(비식별) — 그 칸은 0 으로 더한다(작은 동·작은 국적일수록 낮게 잡힌다 · 비중으로 본다).
STY_MID = {"000": 15, "030": 45, "060": 90, "120": 150, "180": 210, "240": 270}
STY_DAYH = {f"{h:02d}" for h in range(10, 19)}
# 호텔 칸(250m 격자) — 동 전체 대신 호텔이 있는 칸만(2026-11-30 사용자 "한강로동 호텔 격자로 좁혀 봐").
#   다사52504800 = 용산역·아이파크몰 칸(다사52504775 · 한강로동 낮 방문 1위) 바로 북쪽 칸 — 한강로동 밤새 머문 외국인의 49%(2026-10)가 여기다 → 드래곤시티(1,700실) 자리로 본다.
#   좌표 검산: 격자 X·Y 는 UTM-K(EPSG:5179) 칸 가운데 · 코엑스몰·롯데월드몰·더현대·아이파크몰을 변환하면 각 동 낮 방문 1위 칸에 떨어진다.
# 칸 하나하나를 모은다(CELLS) → 화면 계열은 칸 묶음(CGRP · 이름 → 칸 목록 · 종목). 휴대폰 위치는 칸 하나쯤 어긋날 수 있어 호텔 주변 칸을 같이 모아 두고,
#   회사 판매 객실과 맞혀 본 뒤 묶음을 정한다(2026-11-30 · 좌표 = OpenStreetMap 건물 중심 → UTM-K).
#   서울신라 건물(37.55586, 127.00515) → 다사56255075 · 그랜드 인터컨티넨탈 파르나스(37.50907, 127.06072) → 다사61004550 · 웨스틴 파르나스(37.51283, 127.05726) → 다사60754600 남쪽 끝
#   (다사60754575 와의 경계 41m) · 파크 하얏트(37.50860, 127.06418) → 다사61254550(25년 리노베이션 뒤 재개관 — 2025-08 75 → 10월 203명 · 좌표 검산이 된다) · 오크우드 → 다사60754575.
CELLS = {"다사52504800": "11170625", "다사56255075": "11140580", "다사56005075": "11140580",
         "다사60754550": "11680580", "다사60754575": "11680580", "다사60754600": "11680580", "다사61004550": "11680580", "다사61004575": "11680580"}
CGRP = {"드래곤시티 칸(250m)": (["다사52504800"], ["서부T&D"]),
        # GS 코엑스 두 호텔(그랜드 인터컨티넨탈 · 웨스틴) — 후보 5칸 중 회사 판매 객실(두 호텔 합, 분기)과 수준이 같이 움직인 두 칸(상관 0.93 · 웨스틴 개관 4Q25 에 121 → 229명).
        #   건물이 있는 칸(다사61004550 · 다사60754600)은 오히려 작거나 줄었다 — 휴대폰 위치가 칸 하나쯤 어긋난다. 다사60754575(오크우드·코엑스몰)는 3Q26 에 혼자 꺾여 뺐다.
        "코엑스 호텔 칸(250m×2)": (["다사60754550", "다사61004575"], ["GS피앤엘"])}
# 서울신라는 안 붙였다 — 건물 칸(다사56255075)이 회사 투숙률과 안 맞는다(2025Q1~2026Q3 상관 0 · 120 → 66명으로 줄었는데 투숙률은 73~80% 그대로).


def download_sty(seq, timeout=600):
    data = urllib.parse.urlencode({"infId": "OA-22894", "seq": seq, "infSeq": "1", "seqNo": ""}).encode()
    req = urllib.request.Request(URL, data=data, headers={"Referer": "https://data.seoul.go.kr/", "User-Agent": "Mozilla/5.0"})
    err = None
    for t in range(3):
        try:
            b = urllib.request.urlopen(req, timeout=timeout).read()
            return b if b[:2] == b"PK" else None
        except Exception as e:
            err = e
            time.sleep(5 * (t + 1))
    raise err


def reduce_sty(b):
    """zip → {날짜: {"tot": [숙박, 낮 방문, 체류분 합, 2시간+], "d": {동: [...]}}} (그날 합)"""
    z = zipfile.ZipFile(io.BytesIO(b))
    out = {}
    for n in z.namelist():
        with z.open(n) as fh:
            for i, line in enumerate(io.TextIOWrapper(fh, encoding="cp949", errors="replace")):
                if i == 0:
                    continue
                r = line.strip().replace('"', "").split(";" if line.count(";") > line.count(",") else ",")
                if len(r) < 10 or r[9] == "*":
                    continue
                try:
                    v = float(r[9])
                except ValueError:
                    continue
                d, dong, h, m = r[0].strip(), r[1].strip(), r[5].strip().zfill(2), r[6].strip().zfill(3)
                rec = out.setdefault(d, {"tot": [0.0, 0.0, 0.0, 0.0], "d": {}, "c": {}})
                xs = [rec["tot"]]
                if dong in DONG:
                    xs.append(rec["d"].setdefault(dong, [0.0, 0.0, 0.0, 0.0]))
                cid = r[2].strip()
                if cid in CELLS:
                    xs.append(rec["c"].setdefault(cid, [0.0, 0.0, 0.0, 0.0]))
                if h == "00" and m == "240":
                    for x in xs:
                        x[0] += v
                elif h in STY_DAYH:
                    mm = STY_MID.get(m, 0)
                    for x in xs:
                        x[1] += v; x[2] += v * mm
                        if m in ("120", "180", "240"):
                            x[3] += v
    if not out:
        raise RuntimeError("행을 하나도 못 읽음")
    return out


def sty_month(days):
    """날짜별 합 → 그달 하루 평균 {"n": 일수, "tot": [...], "d": {...}}"""
    n = len(days)
    tot = [round(sum(x["tot"][j] for x in days.values()) / n, 1) for j in range(4)]
    d = {}
    for k in DONG:
        xs = [x["d"].get(k, [0, 0, 0, 0]) for x in days.values()]
        d[k] = [round(sum(x[j] for x in xs) / n, 1) for j in range(4)]
    c = {}
    for k in CELLS:
        xs = [x.get("c", {}).get(k, [0, 0, 0, 0]) for x in days.values()]
        c[k] = [round(sum(x[j] for x in xs) / n, 1) for j in range(4)]
    return {"n": n, "tot": tot, "d": d, "c": c}


def update_sty(T, seed, last):
    """T = {"m": {ym: 월 기록}, "cur": {"ym", "days": {날짜: 그날 합}}} — 끝난 달은 월 파일, 이번 달은 날짜 파일."""
    T.setdefault("m", {}); T.setdefault("cur", {"ym": None, "days": {}})
    want = [m for m in _months("202501", last) if m not in T["m"]] if seed else \
        ([m for m in _months(max(T["m"]), last)[1:]] if T["m"] else _months("202501", last))
    got = 0
    for ym in want:
        b = download_sty(ym[2:])
        if b is None:
            print(f"  체류 {ym}: 월 파일 아직 없음"); break
        days = reduce_sty(b)
        T["m"][ym] = sty_month(days)
        got += 1
        print(f"  체류 {ym}: {len(days)}일 · 서울 숙박 {T['m'][ym]['tot'][0]:,.0f}명/일 · 낮 방문 {T['m'][ym]['tot'][1]:,.0f}명/일")
    # 이번 달(마지막 월 파일 다음 달) 날짜 파일 — 5일 뒤 공개 · 받은 날은 건너뛴다
    nxt = _months(max(T["m"]), "209912")[1] if T["m"] else None
    if not nxt:
        return got
    if T["cur"].get("ym") != nxt:
        T["cur"] = {"ym": nxt, "days": {}}
    now = datetime.datetime.now(KST).date()
    d0 = datetime.date(int(nxt[:4]), int(nxt[4:]), 1)
    miss = 0
    while d0 <= now - datetime.timedelta(days=4) and d0.strftime("%Y%m") == nxt:
        k = d0.strftime("%Y%m%d")
        if k not in T["cur"]["days"]:
            b = download_sty(k[2:], timeout=120)
            if b is None:
                miss += 1
                if miss >= 2:
                    break
            else:
                T["cur"]["days"].update({dd: v for dd, v in reduce_sty(b).items() if dd.startswith(nxt)})
                got += 1
        d0 += datetime.timedelta(days=1)
    return got


def build_sty(T):
    ms = sorted(T.get("m", {}))
    recs = [T["m"][m] for m in ms]
    cur = T.get("cur") or {}
    part = None
    if cur.get("days") and cur.get("ym") and cur["ym"] not in T["m"]:
        recs.append(sty_month(cur["days"])); ms.append(cur["ym"]); part = {"ym": cur["ym"], "n": len(cur["days"]), "to": max(cur["days"])}
    sh = lambda x, t: round(x / t * 100, 3) if t > 0 else None
    out = {"months": ms, "partial": part,
           "tot": {"o": [round(r["tot"][0]) for r in recs], "v": [round(r["tot"][1]) for r in recs]}, "dong": {}}
    raw_c = {}
    for k in list(DONG) + list(CELLS):
        cell = k in CELLS
        if cell and not all("c" in r for r in recs):
            continue                                   # 칸 기록이 없는 옛 월이 섞이면 칸 계열은 안 낸다(--redo-stay 로 다시 받을 것)
        o = {"o": [], "v": [], "po": [], "pv": [], "m": [], "l": []}
        for r in recs:
            x = (r["c"] if cell else r["d"]).get(k, [0, 0, 0, 0])
            o["o"].append(sh(x[0], r["tot"][0])); o["v"].append(sh(x[1], r["tot"][1]))
            o["po"].append(round(x[0])); o["pv"].append(round(x[1]))
            o["m"].append(round(x[2] / x[1], 1) if x[1] > 0 else None); o["l"].append(round(x[3] / x[1] * 100, 1) if x[1] > 0 else None)
        if cell:
            raw_c[k] = [(r["c"].get(k, [0, 0, 0, 0])) for r in recs]
        else:
            out["dong"][k] = o
    # 칸 묶음 — 인원은 칸끼리 더하고 비중·체류 시간은 더한 인원으로 다시
    for nm, (cs, co) in CGRP.items():
        if not all(c in raw_c for c in cs):
            continue
        o = {"nm": nm, "cells": cs, "co": co, "o": [], "v": [], "po": [], "pv": [], "m": [], "l": []}
        for j, r in enumerate(recs):
            x = [sum(raw_c[c][j][i] for c in cs) for i in range(4)]
            o["o"].append(sh(x[0], r["tot"][0])); o["v"].append(sh(x[1], r["tot"][1]))
            o["po"].append(round(x[0])); o["pv"].append(round(x[1]))
            o["m"].append(round(x[2] / x[1], 1) if x[1] > 0 else None); o["l"].append(round(x[3] / x[1] * 100, 1) if x[1] > 0 else None)
        out.setdefault("cell", {})[nm] = o
    return out


def build(S):
    """old·new → 이어 붙인 월별 블록"""
    old, new = S.get("old", {}), S.get("new", {})
    ov = [m for m in old if m in new]
    months = sorted(m for m in set(old) | set(new) if m >= START)
    def share(rec, k, j):
        x = rec["d"].get(k)
        return x[j] / rec["tot"][j] * 100 if x and rec["tot"][j] > 0 else None
    out = {}
    tot = [[], []]
    for j in (0, 1):
        kt = [old[m]["tot"][j] / new[m]["tot"][j] for m in ov if new[m]["tot"][j] > 0]
        kt = sum(kt) / len(kt) if kt else 1.0
        for m in months:
            tot[j].append(round(old[m]["tot"][j]) if m in old else round(new[m]["tot"][j] * kt))
    for k in DONG:
        o = {"s": [[], []], "p": [[], []], "k": [None, None]}
        for j in (0, 1):
            ks = [share(old[m], k, j) / share(new[m], k, j) for m in ov if share(old[m], k, j) and share(new[m], k, j)]
            kp = [old[m]["d"][k][j] / new[m]["d"][k][j] for m in ov if k in old[m]["d"] and k in new[m]["d"] and new[m]["d"][k][j] > 0]
            ks = sum(ks) / len(ks) if ks else None
            kp = sum(kp) / len(kp) if kp else None
            o["k"][j] = round(ks, 3) if ks else None
            for m in months:
                if m in old:
                    s, p = share(old[m], k, j), (old[m]["d"].get(k) or [None, None])[j]
                elif ks:
                    s0, p0 = share(new[m], k, j), (new[m]["d"].get(k) or [None, None])[j]
                    s, p = (s0 * ks if s0 else None), (p0 * kp if p0 and kp else None)
                else:
                    s = p = None
                o["s"][j].append(None if s is None else round(s, 3))
                o["p"][j].append(None if p is None else round(p))
        out[k] = o
    return months, tot, out, (max(old) if old else None), sorted(new)


def main():
    seed = "--seed" in sys.argv
    dry = "--dry-run" in sys.argv
    os.makedirs(os.path.dirname(STORE), exist_ok=True)
    S = json.load(open(STORE, encoding="utf-8")) if os.path.exists(STORE) else {"old": {}, "new": {}}
    now = datetime.datetime.now(KST)
    py, pm = (now.year, now.month - 1) if now.month > 1 else (now.year - 1, 12)
    last = f"{py}{pm:02d}"
    jobs = []
    if seed:
        jobs += [("old", m) for m in _months(START, OLD_END) if m not in S["old"]]
        jobs += [("new", m) for m in _months("202606", last) if m not in S["new"]]
    elif "--redo-new" in sys.argv:
        S["new"] = {}
        jobs += [("new", m) for m in _months("202606", last)]
    else:
        have = sorted(S["new"])
        nxt = _months(have[-1], last)[1:] if have else _months("202606", last)
        jobs += [("new", m) for m in nxt]
    got = 0
    for src, ym in jobs:
        try:
            b = download(src, ym)
        except Exception as e:
            note_health(SRC, f"{src} {ym} 내려받기 실패: {type(e).__name__}: {str(e)[:80]}")
            print(f"[생활인구] {src} {ym} 내려받기 실패 — 기존 데이터 보존: {e}")
            break
        if b is None:
            print(f"  {src} {ym}: 아직 공개 전")
            if src == "new":
                break
            continue
        try:
            rec = reduce_zip(b)
        except Exception as e:
            note_health(SRC, f"{src} {ym} 파일을 못 읽음: {str(e)[:80]}")
            print(f"[생활인구] {src} {ym} 파일을 못 읽음: {e}")
            break
        S[src][ym] = rec
        got += 1
        print(f"  {src} {ym}: {rec['days']}일 · 서울 새벽 {rec['tot'][0]:,.0f}명 · 낮 {rec['tot'][1]:,.0f}명")
    if not dry and got:
        json.dump(S, open(STORE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    if not S["old"]:
        print("[생활인구] 옛 판이 없다 — --seed 를 먼저"); return
    months, tot, dong, oe, nw = build(S)
    # 체류인구(2026-11-27) — 생활인구와 따로 저장(spop/stay.json) · 막혀도 생활인구는 그대로 낸다
    T = json.load(open(STAY, encoding="utf-8")) if os.path.exists(STAY) and "--redo-stay" not in sys.argv else {}
    if "--no-stay" not in sys.argv:
        try:
            if update_sty(T, "--seed-stay" in sys.argv or "--redo-stay" in sys.argv, last) and not dry:
                json.dump(T, open(STAY, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        except Exception as e:
            note_health("서울 체류인구(외국인)", f"{type(e).__name__}: {str(e)[:100]}")
            print(f"[체류인구] 실패 — 기존 값 유지: {e}")
        else:
            note_health("서울 체류인구(외국인)", None)
    html = open(HTML, encoding="utf-8").read()
    old = _const(html, "SPOP") or {}
    out = {"asOf": old.get("asOf"),
           "src": "서울 열린데이터광장 · 서울시·KT 생활인구(단기체류 외국인) — ~2026-07 OA-14993 · 2026-08~ OA-23018(250m 판 · 겹친 2026-06·07 비율로 동마다 이어 붙임)",
           "months": months, "oldEnd": oe, "tot": tot,
           "dong": {k: {"nm": v[0], "what": v[1], "co": v[2], "use": v[3], **dong[k]} for k, v in DONG.items()}}
    if T.get("m"):
        out["stay"] = build_sty(T)
    lm = months[-1]
    for k, v in out["dong"].items():
        print(f"  {lm} {v['nm']}: 새벽 비중 {v['s'][0][-1]}% ({v['p'][0][-1]}명) · 낮 비중 {v['s'][1][-1]}% ({v['p'][1][-1]}명) · 이음 배수 {v['k']}")
    if dry:
        print(f"(dry-run · {months[0]}~{lm})"); return
    if {k: v for k, v in out.items() if k != "asOf"} == {k: v for k, v in old.items() if k != "asOf"}:
        print("[생활인구] 변동 없음 — SKIP"); note_health(SRC, None); return
    out["asOf"] = now.strftime("%Y-%m-%d %H:%M KST")
    open(HTML, "w", encoding="utf-8").write(_put(html, "SPOP", out))
    note_health(SRC, None)
    print(f"[OK] SPOP 갱신 · {months[0]}~{lm}")


if __name__ == "__main__":
    main()
