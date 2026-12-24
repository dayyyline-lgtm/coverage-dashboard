# -*- coding: utf-8 -*-
"""K뷰티 채널 데이터(Keepa · FastMoss 크롬 덤프) → kbeauty/data/ 파일 + public/index.html 의 `const KBCH` 한 줄 (2026-10-20).

  python3 kbeauty/ingest.py --check  /tmp/kbk/*.txt /tmp/kfm/*.txt    # CRC 만 본다(틀린 줄은 redo 키를 알려 준다)
  python3 kbeauty/ingest.py          /tmp/kbk/*.txt /tmp/kfm/*.txt    # 저장 + 블록
  python3 kbeauty/ingest.py --inject                                  # 저장된 파일로 블록만 다시(재주입)
  python3 kbeauty/ingest.py --tasks                                   # config.json → keepa_tasks.json
  python3 kbeauty/ingest.py --due                                     # 마지막 Keepa 회차가 6일 넘었으면 종료코드 0

덤프 형식은 keepa.js · fastmoss.js 맨 위 주석. 머리 4줄(Title: · URL: · Source element: · ---)은 버린다.

데이터 파일
  data/keepa_month.csv   ym,d,k,u,v         — 완결 월의 판매량(개)·판매액(현지 통화). 회차마다 그 (d,k) 를 통째로 갈아 끼운다(곡선이 바뀌면 옛 달도 바뀐다).
  data/keepa_recent.csv  asof,d,k,u,v       — '최근 30일'(배지 = 지난 30일 · 순위 = 30일 평균). 회차마다 한 줄씩 쌓는다.
  data/keepa_top.csv     asof,d,k,i,g,n,t,p,u13,v13 — 판매액 상위 묶음(마지막 회차만)
  data/keepa_curves.csv  asof,d,n,bins,a,b1,b2,tag
  data/fm_daily.csv      date,r,s,u,v       — 틱톡샵 샵별 일별 판매량·판매액(USD 등 샵 통화). 같은 날은 갈아 끼운다.
  data/fm_shops.csv      s,r,k,name,cur,first — 샵 사전(FastMoss seller_id · 지역 · 브랜드 키)
  data/fm_social.csv     date,s,a,c,l       — 틱톡샵 샵별 일별 새 홍보 영상·새 크리에이터·라이브(fastmoss.js v4 V 줄 · 2026-11-03). 같은 날은 갈아 끼운다.
  data/keepa/<날짜>.txt · data/fastmoss/<날짜>.txt — 덤프 원문(검산용)
"""
import csv
import datetime as dt
import json
import re
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
DATA = HERE / "data"
INDEX = REPO / "public" / "index.html"
CFG = HERE / "config.json"
IR = HERE / "ir.json"

REC = re.compile(r"^(H|F|A|T|X|FH|S|D|V|W|E|END)\|")


def b36(s):
    return int(s, 36) if s else 0


def _crc36(s):
    n = zlib.crc32(s.encode("utf-8")) & 0xFFFFFFFF
    if n == 0:
        return "0"
    d, out = "0123456789abcdefghijklmnopqrstuvwxyz", ""
    while n:
        n, r = divmod(n, 36)
        out = d[r] + out
    return out


def read_lines(files):
    """파일들에서 덤프 줄만. 같은 키(줄의 앞 칸들)가 여럿이면 CRC 가 맞는 것."""
    good, bad = {}, {}
    order = []
    for f in files:
        for raw in Path(f).read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not REC.match(line):
                continue
            key = _key(line)
            if key not in good and key not in bad:
                order.append(key)
            if line.startswith("END|"):
                good.setdefault(key, []).append(line)
                continue
            if _crc36(line.rpartition("|")[0]) == line.rpartition("|")[2]:
                good[key] = [line]
                bad.pop(key, None)
            elif key not in good:
                bad[key] = line
    return order, good, bad


def _key(line):
    f = line.split("|")
    t = f[0]
    if t in ("A", "X"):
        return "|".join(f[:3]) + "|"
    if t == "T":
        return "|".join(f[:4]) + "|"
    if t in ("F",):
        return "|".join(f[:2]) + "|"
    if t in ("S", "E", "W"):
        return "|".join(f[:2]) + "|"
    if t in ("D", "V"):
        return "|".join(f[:3]) + "|"
    if t == "END":
        return "END|" + f[1] + "|"
    return t + "|"


# ───────────────────────── Keepa ─────────────────────────

def ym_str(M):
    return f"{M // 12:04d}-{M % 12 + 1:02d}"


def parse_keepa(lines):
    H = next((l for l in lines if l.startswith("H|")), None)
    if not H:
        return None
    h = H.split("|")
    res = {"v": h[1], "date": h[2], "MS": int(h[3]), "MC": int(h[4]), "tasks": int(h[5]), "mode": h[6],
           "F": [], "A": [], "T": [], "X": []}
    for l in lines:
        f = l.split("|")
        if f[0] == "F":
            res["F"].append({"d": int(f[1]), "n": int(f[2] or 0), "bins": int(f[3] or 0), "a": f[4], "b1": f[5], "b2": f[6], "tag": f[7]})
        elif f[0] == "A":
            U = [b36(x) for x in f[5].split(",")]
            V = [b36(x) for x in f[6].split(",")]
            res["A"].append({"d": int(f[1]), "k": f[2], "n": int(f[3]), "g": int(f[4]), "U": U, "V": V, "rank": int(f[7] or 0)})
        elif f[0] == "T":
            res["T"].append({"d": int(f[1]), "k": f[2], "i": int(f[3]), "g": f[4], "n": int(f[5]), "t": f[6], "p": b36(f[7]),
                             "u": [b36(x) for x in f[8].split(",")], "v": [b36(x) for x in f[9].split(",")]})
        elif f[0] == "X":
            res["X"].append({"d": int(f[1]), "k": f[2], "why": f[3]})
    return res


def save_keepa(res, raw_text):
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "keepa").mkdir(exist_ok=True)
    mp = DATA / "keepa_meta.json"
    om = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {}
    # 'add' 회차(2026-10-21) = 새 브랜드만 36개월로 받아 마지막 회차에 끼워 넣는다 — 곡선은 그 회차 것을 받아 썼고(opt.curves),
    #   최근 30일·상위 묶음도 그 회차 날짜로 적는다(블록이 '마지막 회차' 한 날짜만 읽으므로). meta(다음 모드 판정)는 안 바꾼다.
    add = res["mode"] == "add"
    if add:
        (DATA / "keepa" / f"{res['date']}-add.txt").write_text(raw_text, encoding="utf-8", newline="\n")
        res = dict(res, date=om.get("date") or res["date"])
    else:
        # 같은 날 두 번째 회차(2026-11-15 · 일요일 회차가 몇 나라만 받고, 그날 저녁 빠진 나라만 다시 받은 경우)는 아침 덤프를 덮지 않는다
        dp, n = DATA / "keepa" / f"{res['date']}.txt", 2
        while dp.exists():
            dp, n = DATA / "keepa" / f"{res['date']}-r{n}.txt", n + 1
        dp.write_text(raw_text, encoding="utf-8", newline="\n")
    MS, MC = res["MS"], res["MC"]
    full = res["mode"] in ("full", "add")
    first = MS if full else MC - 2
    # 완결 월
    path = DATA / "keepa_month.csv"
    old = []
    if path.exists():
        with open(path, encoding="utf-8", newline="") as f:
            old = list(csv.DictReader(f))
    got = {(a["d"], a["k"]) for a in res["A"]}
    months = {ym_str(M) for M in range(first, MC)}
    keep = [r for r in old if not ((int(r["d"]), r["k"]) in got and r["ym"] in months)]
    new = []
    for a in res["A"]:
        for j, M in enumerate(range(first, MC + 1)):
            if M == MC:
                continue
            u, v = a["U"][j] if j < len(a["U"]) else 0, a["V"][j] if j < len(a["V"]) else 0
            if u or v:
                new.append({"ym": ym_str(M), "d": a["d"], "k": a["k"], "u": u, "v": v})
    rows = keep + new
    rows.sort(key=lambda r: (r["k"], int(r["d"]), r["ym"]))
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ym", "d", "k", "u", "v"])
        w.writeheader()
        w.writerows(rows)
    # 최근 30일
    rp = DATA / "keepa_recent.csv"
    rec = []
    if rp.exists():
        with open(rp, encoding="utf-8", newline="") as f:
            # 같은 날 다시 받으면 이번에 받은 과제만 갈아 끼우고, 그날 먼저 받은 다른 과제 줄은 남긴다(2026-11-15)
            rec = [r for r in csv.DictReader(f) if r["asof"] != res["date"] or (int(r["d"]), r["k"]) not in got]
    for a in res["A"]:
        u, v = a["U"][-1] if a["U"] else 0, a["V"][-1] if a["V"] else 0
        rec.append({"asof": res["date"], "d": a["d"], "k": a["k"], "u": u, "v": v})
    # 실패한 과제(X · 통합 수집이 한도로 그 나라를 건너뛴 경우 등)는 직전 회차의 최근 30일 값을 이 날짜로 잇는다
    # — 블록은 마지막 회차 날짜 한 줄만 읽어서, 안 이으면 그 나라가 통째로 빈다(2026-11-03). meta.carry 에 몇 개 이었는지 남긴다.
    failed = {(x["d"], x["k"]) for x in res["X"]} - got if not add else set()
    failed -= {(int(r["d"]), r["k"]) for r in rec if r["asof"] == res["date"]}   # 그날 먼저 받은 과제는 실패가 아니다
    carried = 0
    if failed:
        last = {}
        for r in rec:
            key = (int(r["d"]), r["k"])
            if key in failed and r["asof"] < res["date"] and r["asof"] >= last.get(key, {}).get("asof", ""):
                last[key] = r
        for r in last.values():
            rec.append(dict(r, asof=res["date"])); carried += 1
    rec.sort(key=lambda r: (r["asof"], r["k"], int(r["d"])))
    with open(rp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["asof", "d", "k", "u", "v"])
        w.writeheader()
        w.writerows(rec)
    # 상위 묶음 · 곡선
    keep_top = []
    if add and (DATA / "keepa_top.csv").exists():
        with open(DATA / "keepa_top.csv", encoding="utf-8", newline="") as f:
            keep_top = [r for r in csv.reader(f)][1:]
        keep_top = [r for r in keep_top if (int(r[1]), r[2]) not in got]
    if not add and (DATA / "keepa_top.csv").exists():   # 같은 날 먼저 받은 과제의 상위 묶음은 남긴다(2026-11-15)
        with open(DATA / "keepa_top.csv", encoding="utf-8", newline="") as f:
            keep_top += [r for r in list(csv.reader(f))[1:] if r[0] == res["date"] and (int(r[1]), r[2]) not in got]
    if failed and (DATA / "keepa_top.csv").exists():   # 실패한 과제는 직전 상위 묶음을 이 날짜로 잇는다
        with open(DATA / "keepa_top.csv", encoding="utf-8", newline="") as f:
            prev = [r for r in csv.reader(f)][1:]
        pd_ = max((r[0] for r in prev if (int(r[1]), r[2]) in failed), default="")
        keep_top += [[res["date"]] + r[1:] for r in prev if r[0] == pd_ and (int(r[1]), r[2]) in failed]
    with open(DATA / "keepa_top.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["asof", "d", "k", "i", "g", "n", "t", "p", "u13", "v13"])
        w.writerows(keep_top)
        for t in res["T"]:
            w.writerow([res["date"], t["d"], t["k"], t["i"], t["g"], t["n"], t["t"], t["p"], " ".join(map(str, t["u"])), " ".join(map(str, t["v"]))])
    if add:
        om.setdefault("add", []).append(f"{dt.date.today().isoformat()}:{len(got)}")
        mp.write_text(json.dumps(om, ensure_ascii=False, indent=1), encoding="utf-8")
        return len(new)
    cp = DATA / "keepa_curves.csv"
    cur = []
    if cp.exists():
        with open(cp, encoding="utf-8", newline="") as f:
            newd = {str(c["d"]) for c in res["F"]}   # 같은 날 다시 받으면 이번에 받은 나라 곡선만 갈아 끼운다
            cur = [r for r in csv.DictReader(f) if r["asof"] != res["date"] or str(r["d"]) not in newd]
    for c in res["F"]:
        cur.append({"asof": res["date"], "d": c["d"], "n": c["n"], "bins": c["bins"], "a": c["a"], "b1": c["b1"], "b2": c["b2"], "tag": c["tag"]})
    with open(cp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["asof", "d", "n", "bins", "a", "b1", "b2", "tag"])
        w.writeheader()
        w.writerows(cur)
    # full = 마지막 전체(36개월) 회차 · sig = 그때 과제 목록 — --due 가 다음 모드를 정한다
    meta = {"date": res["date"], "MS": MS, "MC": MC, "mode": res["mode"], "tasks": res["tasks"],
            "full": res["date"] if full else om.get("full", ""), "sig": tasks_sig() if full else om.get("sig", ""),
            "fail": [f"{x['d']}:{x['k']}:{x['why']}" for x in res["X"] if (x["d"], x["k"]) in failed], "carry": carried}
    mp.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return len(new)


# ───────────────────────── FastMoss ─────────────────────────

def _kalo():
    """Kalodata 일별(kbeauty/kalodata.py) — 소급이 끝났을 때만(아니면 None → fm_daily.csv 그대로)"""
    try:
        sys.path.insert(0, str(HERE))
        import kalodata
        return kalodata.load()
    except Exception as e:
        print(f"[KBCH] Kalodata 읽기 실패 — fm_daily 로: {e}")
        return None


def parse_fm(lines):
    """FH|v|날짜|샵 수 · S|샵ID|지역|브랜드키|통화|이름|첫날 · D|샵ID|첫날|u…|v… (일별 36진수, v 는 통화 단위 정수) · E|샵ID|사유"""
    H = next((l for l in lines if l.startswith("FH|")), None)
    if not H:
        return None
    h = H.split("|")
    res = {"date": h[2], "S": {}, "D": {}, "E": [], "W": [], "V": {}}
    for l in lines:
        f = l.split("|")
        if f[0] == "W":       # W|샵ID|지역|브랜드키|날짜|7일 판매량|7일 판매액(USD)|누적 판매액(USD)|이름
            res["W"].append({"s": f[1], "r": f[2], "k": f[3], "date": f[4], "u7": b36(f[5]), "v7": b36(f[6]), "vt": b36(f[7]), "name": f[8]})
        elif f[0] == "S":
            res["S"][f[1]] = {"s": f[1], "r": f[2], "k": f[3], "cur": f[4], "name": f[5], "first": f[6]}
        elif f[0] == "D":
            res["D"][f[1]] = {"first": f[2], "u": [b36(x) for x in f[3].split(",")], "v": [b36(x) for x in f[4].split(",")]}
        elif f[0] == "V":     # V|샵ID|첫날|새 홍보 영상…|새 크리에이터…|라이브… (fastmoss.js v4 · 2026-11-03)
            res["V"][f[1]] = {"first": f[2], "a": [b36(x) for x in f[3].split(",")], "c": [b36(x) for x in f[4].split(",")],
                              "l": [b36(x) for x in f[5].split(",")]}
        elif f[0] == "E":
            res["E"].append({"s": f[1], "why": f[2]})
    return res


def save_fm(res, raw_text):
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "fastmoss").mkdir(exist_ok=True)
    (DATA / "fastmoss" / f"{res['date']}.txt").write_text(raw_text, encoding="utf-8", newline="\n")
    sp = DATA / "fm_shops.csv"
    shops = {}
    if sp.exists():
        with open(sp, encoding="utf-8", newline="") as f:
            shops = {r["s"]: r for r in csv.DictReader(f)}
    # w0 = 이 샵을 처음 받은 회차가 볼 수 있던 첫날(받은 날 − 179일 · Pro 는 180일). 샵의 첫 판매일(first)이 그보다 늦으면 그 사이는 '판매 0'(샵이 없었다),
    # 이르면 같다. w0 보다 앞은 '모름'이다 — 화면이 부분 분기를 늘려 잡을지 판단하는 기준(아로마티카 = 5/12 개설 · 4/24~5/11 은 0)
    w0 = (dt.date.fromisoformat(res["date"]) - dt.timedelta(days=179)).isoformat()
    for s, x in res["S"].items():
        o = shops.get(s, {})
        shops[s] = {"s": s, "r": x["r"], "k": x["k"], "name": x["name"], "cur": x["cur"], "first": min(x["first"], o.get("first", x["first"]) or x["first"]),
                    "w0": min(w0, o.get("w0") or w0)}
    with open(sp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["s", "r", "k", "name", "cur", "first", "w0"])
        w.writeheader()
        w.writerows(sorted(shops.values(), key=lambda r: (r["k"], r["r"], r["s"])))
    dp = DATA / "fm_daily.csv"
    rows = {}
    if dp.exists():
        with open(dp, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                rows[(r["s"], r["date"])] = r
    n = 0
    for s, x in res["D"].items():
        d0 = dt.date.fromisoformat(x["first"])
        for i, (u, v) in enumerate(zip(x["u"], x["v"])):
            day = (d0 + dt.timedelta(days=i)).isoformat()
            # 받은 날(UTC 날짜)과 그 뒤는 미국 시각으로 아직 진행 중인 날이다(10/21 아침에 받은 10/20 = 메디큐브 판매량이 평소의 60%) — 버리고 다음 회차가 채운다
            if day >= res["date"]:
                continue
            rows[(s, day)] = {"date": day, "r": res["S"].get(s, {}).get("r", ""), "s": s, "u": u, "v": v}
            n += 1
    with open(dp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "r", "s", "u", "v"])
        w.writeheader()
        w.writerows(sorted(rows.values(), key=lambda r: (r["s"], r["date"])))
    if res.get("V"):
        save_social(res)
    if res.get("W"):
        save_snap(res["W"])
    return n


def save_social(res):
    """틱톡 소셜(새 홍보 영상 · 새 크리에이터 · 라이브) 일별 — fm_social.csv · 같은 (샵, 날)은 갈아 끼운다 · 받은 날과 그 뒤는 버린다(진행 중)."""
    sp = DATA / "fm_social.csv"
    rows = {(r["s"], r["date"]): r for r in load_csv(sp)}
    for s, x in res["V"].items():
        d0 = dt.date.fromisoformat(x["first"])
        for i, (a, c, l) in enumerate(zip(x["a"], x["c"], x["l"])):
            day = (d0 + dt.timedelta(days=i)).isoformat()
            if day >= res["date"]:
                continue
            rows[(s, day)] = {"date": day, "s": s, "a": a, "c": c, "l": l}
    with open(sp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "s", "a", "c", "l"])
        w.writeheader()
        w.writerows(sorted(rows.values(), key=lambda r: (r["s"], r["date"])))


def save_snap(ws):
    """잠긴 지역(구독 밖 — 일별이 흐림 처리되고 API 가 다른 지역 견본을 준다) 샵의 검색 목록 스냅샷 · 같은 (샵, 날짜)는 갈아 끼운다"""
    sp = DATA / "fm_snap.csv"
    rows = {(r["s"], r["date"]): r for r in load_csv(sp)}
    for x in ws:
        rows[(x["s"], x["date"])] = {"date": x["date"], "s": x["s"], "r": x["r"], "k": x["k"], "u7": x["u7"], "v7": x["v7"], "vt": x["vt"], "name": x["name"]}
    with open(sp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "s", "r", "k", "u7", "v7", "vt", "name"])
        w.writeheader()
        w.writerows(sorted(rows.values(), key=lambda r: (r["k"], r["r"], r["date"])))
    return len(ws)


# ───────────────────────── 블록 ─────────────────────────

def load_csv(p):
    if not p.exists():
        return []
    with open(p, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def build_block():
    cfg = json.loads(CFG.read_text(encoding="utf-8"))
    meta = json.loads((DATA / "keepa_meta.json").read_text(encoding="utf-8")) if (DATA / "keepa_meta.json").exists() else {}
    km = load_csv(DATA / "keepa_month.csv")
    yms = sorted({r["ym"] for r in km})
    kp = {}
    for r in km:
        e = kp.setdefault(r["k"], {}).setdefault(r["d"], {"u": {}, "v": {}})
        e["u"][r["ym"]] = int(r["u"])
        e["v"][r["ym"]] = int(r["v"])
    kpb = {}
    for k, ds in kp.items():
        for d, e in ds.items():
            if not any(e["v"].values()):
                continue
            kpb.setdefault(k, {})[d] = [[e["u"].get(m, 0) for m in yms], [e["v"].get(m, 0) for m in yms]]
    rec = load_csv(DATA / "keepa_recent.csv")
    last = max((r["asof"] for r in rec), default="")
    k30 = {}
    for r in rec:
        if r["asof"] == last and (int(r["u"]) or int(r["v"])):
            k30.setdefault(r["k"], {})[r["d"]] = [int(r["u"]), int(r["v"])]
    hist30 = {}
    for r in rec:
        if int(r["v"]):
            hist30.setdefault(r["k"], {}).setdefault(r["d"], []).append([r["asof"], int(r["v"])])
    # 상위 묶음 — 회사마다 최근 3개월 판매액(원화 환산) 상위 16개만 싣는다(화면은 14개 · 블록 크기)
    fxr0 = load_csv(DATA / "fx_month.csv")
    fx_last = {c: float(fxr0[-1][c]) for c in ("USD", "GBP", "EUR", "JPY", "CAD") if fxr0 and fxr0[-1].get(c)} if fxr0 else {}
    cur_of = {int(d): v[1] for d, v in cfg["domains"].items()}
    co_of = {b["k"]: b["co"] for b in cfg["brands"]}
    cand = {}
    for r in load_csv(DATA / "keepa_top.csv"):
        v13 = [int(x) for x in r["v13"].split()]
        d = int(r["d"])
        krw = sum(v13[-4:-1]) * fx_last.get(cur_of.get(d, "USD"), 1)
        cand.setdefault(co_of.get(r["k"], ""), []).append((krw, r["k"], [d, int(r["i"]), r["t"], int(r["p"] or 0), int(r["n"]), v13, r["g"]]))
    top = {}
    for co, rs in cand.items():
        for _, k, row in sorted(rs, key=lambda x: -x[0])[:16]:
            top.setdefault(k, []).append(row)
    curves = {}
    for r in load_csv(DATA / "keepa_curves.csv"):
        if r["asof"] == meta.get("date"):
            curves[r["d"]] = [float(r["a"] or 0), float(r["b1"] or 0), float(r["b2"] or 0), int(r["n"] or 0), r["tag"]]
    # 틱톡샵
    shops = {r["s"]: r for r in load_csv(DATA / "fm_shops.csv")}
    daily = {}
    for r in load_csv(DATA / "fm_daily.csv"):
        daily.setdefault(r["s"], []).append(r)
    KL = _kalo()
    if KL:
        # Kalodata 한 출처(2026-11-26 · kbeauty/kalodata.py) — 샵 목록은 그대로(fm_daily 에 있던 샵) · 판매량·판매액은 전부 Kalodata
        daily = {s: [{"date": t.isoformat(), "u": u, "v": v} for t, (u, v) in sorted(KL["day"][s].items())] for s in daily if s in KL["day"]}
    # 회사 채널 모델이 쓰는 샵만 싣는다(2026-11-27 · 국면용으로 미국 공식 샵 99곳을 더 받았다 — config 브랜드가 아닌 샵은 화면이 건너뛰니 블록만 무거워진다).
    #   틱톡 샵 키가 config 브랜드 키와 다르게 적힌 것은 여기서 맞춘다(국면 phase.TT_MAP 과 같은 짝).
    TT_KEY = {"centellian": "centellian24", "equalberry": "eqqualberry", "tsshampoo": "ts"}
    cfg_k = {b["k"] for b in cfg["brands"]}
    kof = lambda s: TT_KEY.get(shops.get(s, {}).get("k", ""), shops.get(s, {}).get("k", ""))
    daily = {s: rs for s, rs in daily.items() if kof(s) in cfg_k}
    tt = {}
    fm_last = ""
    for s, rs in daily.items():
        rs.sort(key=lambda r: r["date"])
        d0 = dt.date.fromisoformat(rs[0]["date"])
        d1 = dt.date.fromisoformat(rs[-1]["date"])
        n = (d1 - d0).days + 1
        U, V = [0] * n, [0] * n
        for r in rs:
            i = (dt.date.fromisoformat(r["date"]) - d0).days
            U[i], V[i] = int(r["u"]), int(r["v"])
        # FastMoss 판매액 = 판매량 × 그 회사가 본 가격. 가격을 잘못 읽은 날은 판매량은 평소인데 단가가 몇 배로 뛴다
        # (7/21~27 · 10/13~19 메디큐브 미국 $30 → $112~261 · 바이오던스 $29 → $77~553 — 두 샵이 같은 날짜, 코스알엑스는 그대로) → 직전 28일 중앙 단가 × 판매량으로 바꾼다.
        # 위로 튄 날만 고친다 — 단가가 떨어진 날은 판매량도 같이 뛴 할인 행사였다(10/4 리쥬란 판매량 8배 · 단가 0.4배). 2배로 낮추면 작은 샵의 묶음 판매 날까지 걸린다(10/21 시험).
        fixed = []
        for i in range(n if not KL else 0):              # Kalodata 는 실제 판매가 — FastMoss 단가 튐 고침을 안 쓴다
            if U[i] <= 0:
                continue
            past = sorted(V[j] / U[j] for j in range(max(0, i - 28), i) if U[j] > 0 and V[j] > 0 and j not in fixed)
            if len(past) < 10:
                continue
            med = past[len(past) // 2]
            if med > 0 and V[i] / U[i] > 2.5 * med:
                V[i] = round(U[i] * med)
                fixed.append(i)
        sh = shops.get(s, {})
        tt[s] = {"k": kof(s), "r": sh.get("r", ""), "n": sh.get("name", ""), "c": sh.get("cur", "USD"), "d0": d0.isoformat(),
                 "w0": min(sh.get("w0") or d0.isoformat(), d0.isoformat()), "v": V}
        if fixed:
            tt[s]["fx"] = [len(fixed), (d0 + dt.timedelta(days=fixed[0])).isoformat(), (d0 + dt.timedelta(days=fixed[-1])).isoformat()]
        fm_last = max(fm_last, d1.isoformat())
    # 틱톡 소셜(2026-11-03) — 샵별 일별 [새 홍보 영상, 새 크리에이터, 라이브] · 트렌드 탭 '○○ 틱톡 홍보 영상·크리에이터'(app.js injectTiktokSocial)
    social = {}
    sod = {}
    for r in load_csv(DATA / "fm_social.csv"):
        sod.setdefault(r["s"], []).append(r)
    for s, rs in sod.items():
        if kof(s) not in cfg_k:
            continue
        rs.sort(key=lambda r: r["date"])
        d0 = dt.date.fromisoformat(rs[0]["date"])
        n = (dt.date.fromisoformat(rs[-1]["date"]) - d0).days + 1
        A, C, L = [0] * n, [0] * n, [0] * n
        for r in rs:
            i = (dt.date.fromisoformat(r["date"]) - d0).days
            A[i], C[i], L[i] = int(r["a"]), int(r["c"]), int(r["l"])
        sh = shops.get(s, {})
        social[s] = {"k": kof(s), "n": sh.get("name", ""), "d0": d0.isoformat(), "a": A, "c": C, "l": L}
    snap = {}
    for r in load_csv(DATA / "fm_snap.csv"):
        e = snap.setdefault(r["s"], {"r": r["r"], "k": r["k"], "n": r["name"], "h": []})
        e["h"].append([r["date"], int(r["u7"]), int(r["v7"]), int(r["vt"])])
    for e in snap.values():
        e["h"].sort()
    fx = {}
    fxr = load_csv(DATA / "fx_month.csv")
    for r in fxr:
        fx[r["ym"]] = [float(r[c]) if r.get(c) else None for c in ("USD", "GBP", "EUR", "JPY", "CAD")]
    ir = json.loads(IR.read_text(encoding="utf-8")) if IR.exists() else {}
    brands = {b["k"]: {"co": b["co"], "ko": b["ko"]} for b in cfg["brands"]}
    block = {
        "asOf": max(meta.get("date", ""), fm_last),
        "kp": {"asOf": meta.get("date", ""), "months": yms, "b": kpb, "r30": k30, "h30": hist30, "top": top, "curves": curves,
               "fail": meta.get("fail", [])},
        "tt": {"asOf": fm_last, "s": tt, "w": snap, "so": social, "src": "Kalodata" if KL else "FastMoss"},
        "fx": {"cols": ["USD", "GBP", "EUR", "JPY", "CAD"], "m": fx},
        "dom": {k: v[:2] for k, v in cfg["domains"].items()},
        "co": cfg["companies"],
        "brands": brands,
        "ir": ir,
    }
    return block


def inject(block):
    html = INDEX.read_text(encoding="utf-8")
    line = "const KBCH = " + json.dumps(block, ensure_ascii=False, separators=(",", ":")) + ";"
    pat = re.compile(r"^const KBCH = .*$", re.M)
    if pat.search(html):
        new = pat.sub(lambda _m: line, html, count=1)
    else:
        mk = re.search(r"^const AMZL = .*$", html, re.M) or re.search(r"^const AMZSUB = .*$", html, re.M)
        if mk:
            new = html[:mk.end()] + "\n" + line + html[mk.end():]
        else:
            at = html.index("const LIVE = ")
            new = html[:at] + line + "\n" + html[at:]
    if new == html:
        return False
    INDEX.write_text(new, encoding="utf-8", newline="\n")
    return True


def make_tasks():
    """config.json → keepa_tasks.json (브랜드 × 나라 · d = "all"/"few"/[도메인] · tf = 제목 조건)"""
    cfg = json.loads(CFG.read_text(encoding="utf-8"))
    out = []
    for b in cfg["brands"]:
        ds = cfg[b["d"]] if isinstance(b["d"], str) else b["d"]
        for d in ds:
            t = {"d": int(d), "k": b["k"], "b": b["kp"]}
            if b.get("tf"):
                t["tf"] = b["tf"]
            out.append(t)
    (HERE / "keepa_tasks.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"keepa_tasks.json · {len(out)}개 과제 · 브랜드 {len(cfg['brands'])}")
    return 0


def tasks_sig():
    p = HERE / "keepa_tasks.json"
    return format(zlib.crc32(p.read_bytes()) & 0xFFFFFFFF, "x") if p.exists() else ""


def due():
    """마지막 Keepa 회차가 6일 넘게 지났으면 0(돌 차례) · 아니면 1. 모드도 알려 준다 —
    full(36개월 전부) = 전체 회차가 없거나 84일 넘었거나 과제 목록(새 브랜드 등)이 그때와 다를 때 · 아니면 recent(최근 3개월만 · 덤프가 절반)"""
    meta = json.loads((DATA / "keepa_meta.json").read_text(encoding="utf-8")) if (DATA / "keepa_meta.json").exists() else {}
    last, fl = meta.get("date", ""), meta.get("full", "")
    today = (dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) + dt.timedelta(hours=9)).date()
    age = (today - dt.date.fromisoformat(last)).days if last else 999
    fage = (today - dt.date.fromisoformat(fl)).days if fl else 999
    mode = "full" if (fage >= 84 or meta.get("sig") != tasks_sig()) else "recent"
    print(f"마지막 Keepa 회차 {last or '없음'} · {age}일 전 · {'돌 차례' if age >= 6 else '아직'} · 모드 {mode}"
          + ("" if mode == "recent" else f" (전체 회차 {fl or '없음'} · 과제 {'같음' if meta.get('sig') == tasks_sig() else '바뀜'})"))
    return 0 if age >= 6 else 1


def audit_vs_phase(want_hits=False):
    """두 수집기 대조(2026-11-24 · 사용자 '이런 실수가 앞으로 없도록') — 같은 미국 아마존을 KBCH(keepa.js · 순위 곡선)와
    국면(phase_keepa.js · 배지 구간 위치)이 따로 센다. 브랜드마다 KBCH ÷ 국면 월 판매액 비율의 중앙값을 '평소'로 두고,
    그 1.6배를 넘는 달(차이 50만 달러 이상)을 경고한다 — 25.11·26.06·26.09 바이오던스(옵션별 곡선값 합산)가 이 검사로 잡힌다.
    경고만 한다. CLAUDE.md 'Keepa 추정 원칙'."""
    import statistics
    ph = sorted((HERE / "data" / "phase").glob("20??-??-??.json"))
    if not ph:
        return []
    d = json.loads(ph[-1].read_text(encoding="utf-8"))
    sys.path.insert(0, str(HERE))
    from phase import badgefix, legacy_fix
    legacy_fix(d)   # 옛 원재료면 국면 쪽 세트 곡선부터 뺀 값과 견준다(phase.py 와 같은 값)
    badgefix(d)     # 잠깐 뜬 남의 배지를 뺀 값과(2026-12-24 · phase.py BADGE_FIX)
    M = d["months"]
    alias = {"d'alba piedmont": "dalba", "beauty of joseon": "boj", "centellian 24": "centellian24", "vt cosmetics": "vt",
             "the face shop": "tfs", "rom&nd": "romand", "ma:nyo": "manyo", "dr.althea": "dralthea", "real barrier": "realbarrier",
             "o hui": "ohui", "su:m37": "sum37", "dr.groot": "drgroot"}
    kv = {}
    for r in load_csv(DATA / "keepa_month.csv"):
        if r["d"] == "1":
            kv[(r["k"], r["ym"])] = int(r["v"])
    warn, hits = [], []
    for k, b in d["b"].items():
        kk = alias.get(k, k.replace(" ", ""))
        rat = [(M[j], kv[(kk, M[j])] / b["v"][j], kv[(kk, M[j])], b["v"][j]) for j in range(len(M) - 13, len(M) - 1)
               if b["v"][j] > 200000 and kv.get((kk, M[j]), 0) > 0]
        if len(rat) < 6:
            continue
        med = statistics.median(x[1] for x in rat)
        for ym, r, a, p in rat:
            if r >= 1.6 * med and a - p > 500000:
                warn.append(f"{kk} 미국 {ym} KBCH ${a / 1e6:.1f}M vs 국면 ${p / 1e6:.1f}M (비율 {r:.2f} · 평소 {med:.2f})")
                hits.append((kk, ym, round(p * med)))
    for w in warn:
        print(f"[KBCH 경고] {w}")
    return hits if want_hits else warn


def patch_vs_phase():
    """옛 keepa.js(v8 이하)가 출시 달에 옵션별 곡선값을 더해 부풀린 미국 달을 저장된 값으로 바로잡는다(2026-11-24).
    원재료에 옵션별 순위가 없어 keepa.js v9 를 다시 돌릴 수는 없다 → 국면(배지 기준 · 세트 곡선 뺀 값) × 그 브랜드의 평소
    KBCH ÷ 국면 비율로 그 달 판매액을 놓고, 판매량은 같은 비율로 줄인다. 고친 줄은 data/keepa_patch.csv 에 남긴다.
    다음 full 회차가 그 (나라, 브랜드)를 통째로 갈아 끼우면 저절로 v9 값이 된다."""
    hits = audit_vs_phase(want_hits=True)
    if not hits:
        print("[KBCH 보정] 고칠 달 없음")
        return 0
    path = DATA / "keepa_month.csv"
    rows = load_csv(path)
    idx = {(r["d"], r["k"], r["ym"]): r for r in rows}
    log = DATA / "keepa_patch.csv"
    new_log = not log.exists()
    with open(log, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if new_log:
            w.writerow(["patched", "ym", "d", "k", "u_old", "v_old", "u_new", "v_new"])
        for kk, ym, v_new in hits:
            r = idx.get(("1", kk, ym))
            if not r or int(r["v"]) <= v_new:
                continue
            u0, v0 = int(r["u"]), int(r["v"])
            r["u"], r["v"] = str(round(u0 * v_new / v0)), str(v_new)
            w.writerow([dt.date.today().isoformat(), ym, 1, kk, u0, v0, r["u"], r["v"]])
            print(f"[KBCH 보정] {kk} 미국 {ym} 판매액 ${v0 / 1e6:.2f}M → ${v_new / 1e6:.2f}M · 판매량 {u0:,} → {int(r['u']):,}")
    with open(path, "w", encoding="utf-8", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=["ym", "d", "k", "u", "v"])
        wr.writeheader()
        wr.writerows(rows)
    return 0


def main(argv):
    if "--tasks" in argv:
        return make_tasks()
    if "--patch-phase" in argv:   # 옛 keepa.js 로 부푼 미국 달을 국면 대조로 바로잡고 블록까지 다시(2026-11-24)
        patch_vs_phase()
        argv = [a for a in argv if a != "--patch-phase"] + ["--inject"]
    if "--due" in argv:
        return due()
    check = "--check" in argv
    only_inject = "--inject" in argv
    files = [a for a in argv if not a.startswith("--")]
    if not only_inject:
        order, good, bad = read_lines(files)
        if bad:
            keys = ",".join(sorted(bad))
            print(f"CRC 불일치 {len(bad)}줄 → redo('{keys}')")
            return 2
        lines = [good[k][0] for k in order if k in good]
        # END = 앞 줄 전체의 CRC — 덩어리가 빠지거나 순서가 틀리면 여기서 잡힌다
        for kind, pre in (("KEEPA", ("H|", "F|", "A|", "T|", "X|")), ("FASTMOSS", ("FH|", "S|", "D|", "V|", "W|", "E|"))):
            body = [l for l in lines if l.startswith(pre) and not l.startswith("END|")]
            ends = [l for l in lines if l.startswith("END|")]
            if not body:
                continue
            ok = any(int(e.split("|")[1]) == len(body) + 1 and e.split("|")[2] == _crc36("\n".join(body)) for e in ends)
            print(f"[{kind}] END {'일치' if ok else '불일치 — 덩어리가 빠졌거나 순서가 틀렸다'} · {len(body)}줄")
            if not ok and not check:
                return 3
        kl = [l for l in lines if l[:2] in ("H|", "F|", "A|", "T|", "X|") or (l.startswith("END|") and False)]
        fl = [l for l in lines if l[:3] == "FH|" or l[:2] in ("S|", "D|", "V|", "W|", "E|")]
        res_k = parse_keepa(kl) if kl else None
        res_f = parse_fm(fl) if fl else None
        if check:
            if res_k:
                print(f"[KEEPA] {res_k['date']} · 과제 {res_k['tasks']} · 브랜드·나라 {len(res_k['A'])} · 실패 {len(res_k['X'])} · 곡선 {len(res_k['F'])}")
            if res_f:
                print(f"[FASTMOSS] {res_f['date']} · 샵 {len(res_f['S'])} · 일별 {len(res_f['D'])} · 소셜 {len(res_f['V'])} · 실패 {len(res_f['E'])}")
            return 0
        if res_k:
            raw = "\n".join(kl) + "\n"
            n = save_keepa(res_k, raw)
            print(f"[KEEPA] 저장 {n}줄 · 실패 {len(res_k['X'])}")
        if res_f:
            raw = "\n".join(fl) + "\n"
            n = save_fm(res_f, raw)
            print(f"[FASTMOSS] 일별 {n}줄")
    block = build_block()
    ch = inject(block)
    size = len(json.dumps(block, ensure_ascii=False, separators=(",", ":")))
    print(f"[KBCH] {'갱신' if ch else '변동 없음'} · {size // 1024}KB · keepa {block['kp']['asOf']} · tiktok {block['tt']['asOf']}")
    audit_vs_phase()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
