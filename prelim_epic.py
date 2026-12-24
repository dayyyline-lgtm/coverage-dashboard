#!/usr/bin/env python3
"""수출 잠정치 → TRADE_PRELIM (2026-12-01 · 부분월 2026-12-17)

epic_prelim.js 가 Epic Finance 크롬 탭에서 뽑은 덤프(JSON)를 받아 public/index.html 의 TRADE_PRELIM 에 넣는다.

  python3 prelim_epic.py --plan                        # 오늘(KST) 할 일: 'GO …' 다음 줄에 돌릴 __EP.run(…) · 아니면 'SKIP 이유'
  python3 prelim_epic.py --plan --today 2027-01-11     # 날짜를 지정해 시험
  python3 prelim_epic.py --dump /tmp/ep.json           # 검산 + 블록 갱신 + 맨 끝 'PUSH: …' 한 줄(알림 문구 그대로)
  python3 prelim_epic.py --dump /tmp/ep.json --check   # 검산만(파일 안 씀)
  python3 prelim_epic.py --slots                       # 지금 비어 있는 칸 목록(품목 · HS · 지역 · 검산에 쓸 확정치)
  python3 prelim_epic.py --slots --out 칸.json          # 같은 칸을 --dump 가 받는 모양의 빈 입력표로 — 값만 채워 --dump 로 넣는다
  python3 prelim_epic.py --slots --ym 202612 --day 20  # 기간 지정(--day 없으면 완월)
  채우는 쪽(다른 AI)의 규칙은 `수출잠정치_입력틀.md`

언제 무엇을(예약 작업 '수출 잠정치 월간 갱신 (Epic)' 이 --plan 으로 정한다)
  1·2일   = 지난달 완월(1~말일) — 커스텀 그룹 26개(국가별) + 기타 화장품류 + 지역 22개  (예약 일정에 11~13·21~23일이 있어야 부분월이 돈다)
  11~13일 = 이번 달 1~10일 누계 · 21~23일 = 1~20일 누계 — 그룹·기타 화장품류만.
            지역(시군구)은 Epic 이 '지역별 월 잠정수출'(월말 점)만 줘서 부분월이 없다(2026-12-17 확인).
  부분월 칸 = {"": 값, "US": …, "_d": 10, "_ly": {"": 작년 같은 기간 값, …}} — 화면이 _ly 로 같은 기간 전년비를 낸다.
  완월이 들어온 달에 부분월을 넣지 않고, 1~20일을 1~10일로 덮지 않는다. 관세청 확정치가 있는 달엔 아무것도 안 넣는다.

검산: 덤프의 '검산 달'(완월 = 직전 달 · 부분월 = TRADE 마지막 확정 달) 말일 값이 TRADE 확정치와 ±2% 안인지 본다
      (확정치가 있는 칸만 · 50만$ 이상). 어긋난 칸이 전체의 10% 를 넘으면 종료코드 2 로 아무것도 안 쓴다(그룹 정의가 바뀐 것).
"""
import argparse, datetime as dt, json, re, sys
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
HTML = ROOT / "public" / "index.html"
EU = ["GB", "FR", "DE", "NL", "PL", "IT", "ES", "SE", "BE"]
SUMS = {"EU9", "LATAM"}   # 여러 나라 합계 계열 — 잠정치 입력칸을 만들지 않는다(중남미 합계는 40여 개국이라 7개국만 더하면 작게 나온다)
ORDER = ["", "US", "JP", "CN", "EU9"] + EU + ["MX", "BR", "CL", "PE", "CO", "AR", "PY"] + ["CA", "KZ", "RU", "UZ", "KG", "TJ", "AM", "MN",   # 뒤 일곱은 궐련만(KT&G 유라시아)
                                       "VN", "HK", "TW", "ID"]   # 세안제(2026-12-24 · 코스리거글로벌)
HEAD = "const TRADE_PRELIM = {"


def rnd(v):
    v = v / 1e6
    return round(v, 3 if v < 10 else 2 if v < 100 else 1)


def fmtd(d):
    return "{" + ", ".join(f'"{k}": {fmtd(v) if isinstance(v, dict) else v}' for k, v in d.items()) + "}"


def prev_ym(ym):
    y, m = int(ym[:4]), int(ym[4:]) - 1
    return f"{y - 1}12" if m == 0 else f"{y}{m:02d}"


def load():
    s = HTML.read_text(encoding="utf-8")
    T = json.loads(re.search(r"const TRADE\s*=\s*(\{.*?\});\n", s, re.S).group(1))
    return s, T


def prelim_obj(s):
    """TRADE_PRELIM 은 주석이 섞인 JS 객체 — 주석 줄·끝 쉼표를 걷어 JSON 으로 읽는다(못 읽으면 빈 객체)."""
    i0 = s.index(HEAD)
    i1 = s.index("\n};", i0)
    body = s[i0 + len(HEAD) - 1:i1 + 2]
    body = "\n".join(l for l in body.split("\n") if not l.lstrip().startswith("//"))
    body = re.sub(r",\s*([}\]])", r"\1", body)
    try:
        return json.loads(body)
    except Exception as e:
        print("  (TRADE_PRELIM 을 읽지 못함 —", e, ")")
        return {}


class Conf:
    def __init__(self, T):
        self.M = T["months"]
        self.items = {it["label"]: it for it in T["items"]}

    def __call__(self, lab, code, m):
        it = self.items.get(lab)
        if not it or m not in self.M:
            return None
        for c in it["byCountry"]:
            if c["code"] == code:
                return c["exp"][self.M.index(m)]
        return None

    def last(self, lab="화장품 전체"):
        for m in reversed(self.M):
            if self(lab, "", m):
                return m
        return self.M[-1]


def plan(today):
    s, T = load()
    conf = Conf(T)
    TP = prelim_obj(s)
    D = today.day
    if D in (1, 2):
        ym, day = prev_ym(today.strftime("%Y%m")), None
    elif 11 <= D <= 13:
        ym, day = today.strftime("%Y%m"), 10
    elif 21 <= D <= 23:
        ym, day = today.strftime("%Y%m"), 20
    else:
        return "SKIP 잠정치 회차가 아닌 날(1·2·11~13·21~23일만 돈다)", None
    per = f"{ym[2:4]}.{ym[4:]} " + (f"1~{day}일" if day else "완월")
    if conf("화장품 전체", "", ym):
        return f"SKIP {per} — 관세청 확정치가 이미 있음", None
    cell = (TP.get("화장품 전체") or {}).get(ym)
    if isinstance(cell, dict):
        d0 = cell.get("_d")
        if not d0:
            return f"SKIP {per} — 이미 반영(완월)", None
        if day and d0 >= day:
            return f"SKIP {per} — 이미 반영(1~{d0}일)", None
    chk = prev_ym(ym) if day is None else conf.last()
    call = f"__EP.run('{ym}')" if day is None else f"__EP.run('{ym}',{day},'{chk}')"
    return f"GO {per} · 검산 {chk}", call


def sheet(D):
    """입력표 JSON — 품목 하나가 한 줄이라 채우기 쉽다."""
    j = lambda x: json.dumps(x, ensure_ascii=False)
    sec = lambda o: "{" + ",".join(f"\n  {j(k)}: {j(v)}" for k, v in o.items()) + ("\n }" if o else "}")
    return "{\n" + ",\n".join(f' "{k}": ' + (sec(v) if isinstance(v, dict) else j(v)) for k, v in D.items()) + "\n}\n"


def slots(ym, day, every=False):
    """빈 칸 → (설명 줄, 빈 입력표). 입력표는 --dump 가 그대로 받는다. 값 = [대상 기간, 검산 달 말일 누계] + 부분월이면 [작년 같은 기간]."""
    s, T = load()
    conf, TP = Conf(T), prelim_obj(s)
    prev = prev_ym(ym) if day is None else conf.last()
    v0 = [None, None] + ([None] if day else [])
    D = {"ym": ym, "prev": prev, "d": day, "g": {}, "r": {}, "ind": {}, "miss": [], "note": None}
    lines, filled = [], 0
    for it in T["items"]:
        lab = it["label"]
        if it.get("flow") == "imp" or (day and it.get("region")):   # 수입은 잠정치가 없다 · 지역은 완월만
            continue
        cell = (TP.get(lab) or {}).get(ym)
        if isinstance(cell, dict) and not every and (not cell.get("_d") or (day and cell["_d"] >= day)):
            filled += 1
            continue
        c = conf(lab, "", prev)
        hs = it.get("hs")
        hs = "+".join(hs) if isinstance(hs, list) else (hs or "-")
        lines.append(f"  {'지역' if it.get('region') else '전국'} | {lab} | HS {hs} | {prev} 확정 {c / 1e6:.2f}M" if c else
                     f"  {'지역' if it.get('region') else '전국'} | {lab} | HS {hs} | {prev} 확정 없음")
        if it.get("region"):
            D["r"][lab] = list(v0)
        else:
            D["g"][lab] = {("T" if x["code"] == "" else x["code"]): list(v0) for x in it["byCountry"] if x["code"] not in SUMS}
    return lines, filled, D


def put_cell(blk, lab, ym, d):
    """라벨 줄의 객체 안에서 "ym" 칸만 갈아 끼운다(없으면 덧붙임) — 칸 안에 _ly 처럼 중괄호가 겹쳐도 짝을 센다."""
    cell = f'"{ym}": {fmtd(d)}'
    key = f'\n  "{lab}":'
    i = blk.find(key)
    if i < 0:
        return blk.rstrip() + f'\n  "{lab}": {{{cell}}},'

    def close(t, a):  # t[a] == '{' 의 짝 위치
        dep, k, q = 0, a, False
        while k < len(t):
            ch = t[k]
            if ch == '"':
                q = not q
            elif not q:
                if ch == "{":
                    dep += 1
                elif ch == "}":
                    dep -= 1
                    if dep == 0:
                        return k
            k += 1
        raise ValueError(f"{lab}: 중괄호 짝이 없다")

    a = blk.index("{", i + len(key))
    b = close(blk, a)
    obj = blk[a:b + 1]
    # 깊이 1 에서 "ym": 를 찾는다
    dep, k, q, hit = 0, 0, False, -1
    tag = f'"{ym}":'
    while k < len(obj):
        ch = obj[k]
        if ch == '"' and dep == 1 and not q and obj.startswith(tag, k):
            hit = k
            break
        if ch == '"':
            q = not q
        elif not q:
            dep += ch == "{"
            dep -= ch == "}"
        k += 1
    if hit >= 0:
        c0 = obj.index("{", hit + len(tag))
        c1 = close(obj, c0)
        obj = obj[:hit] + cell + obj[c1 + 1:]
    else:
        body = obj[:-1].rstrip()
        tail = obj[len(body):-1]
        obj = body + ("" if body.endswith("{") else ", ") + cell + tail + "}"
    return blk[:a] + obj + blk[b + 1:]


def stamp(s, ym, day):
    """블록 맨 위 주석 첫 줄(날짜가 든 줄)을 이번 회차로 바꾼다."""
    i0 = s.index(HEAD)
    j = s.index("\n", i0) + 1
    k = s.index("\n", j)
    if not re.match(r"\s*// \d\d\.\d\d ", s[j:k]):
        return s
    per = f"1~{day}일 누계(_d:{day} · _ly = 작년 같은 기간 · 지역 품목은 완월만)" if day else "완월(1~말일)"
    now = dt.datetime.now(ZoneInfo("Asia/Seoul"))
    line = f"  // {ym[2:4]}.{ym[4:]} {per} 잠정 — Epic(bigfinance.co.kr) API 달러 원값 · {now:%m/%d} 자동(prelim_epic.py)."
    return s[:j] + line + s[k:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--today")
    ap.add_argument("--slots", action="store_true")
    ap.add_argument("--ym")
    ap.add_argument("--day", type=int, choices=(10, 20))
    ap.add_argument("--all", action="store_true", help="--slots 에서 이미 찬 칸도 포함")
    ap.add_argument("--out")
    ap.add_argument("--force", action="store_true", help="더 긴 부분월·완월이 있어도 덮는다")
    a = ap.parse_args()
    if a.plan:
        today = dt.date.fromisoformat(a.today) if a.today else dt.datetime.now(ZoneInfo("Asia/Seoul")).date()
        msg, call = plan(today)
        print(msg)
        if call:
            print(call)
        return 0
    if a.slots:
        t = dt.date.fromisoformat(a.today) if a.today else dt.datetime.now(ZoneInfo("Asia/Seoul")).date()
        ym, day = a.ym, a.day
        if not ym:      # 오늘 기준으로 나와 있어야 할 가장 최근 기간
            ym, day = (t.strftime("%Y%m"), 20 if t.day >= 21 else 10) if t.day >= 11 else (prev_ym(t.strftime("%Y%m")), None)
        per = f"{ym[2:4]}.{ym[4:]} " + (f"1~{day}일" if day else "완월")
        if Conf(load()[1])("화장품 전체", "", ym):
            print(f"{per} — 관세청 확정치가 이미 있다. 채울 것 없음")
            return 0
        lines, filled, D = slots(ym, day, a.all)
        print(f"{per} · 빈 품목 {len(lines)} · 이미 찬 품목 {filled} · 검산 달 {D['prev']}")
        print("\n".join(lines))
        if a.out:
            Path(a.out).write_text(sheet(D), encoding="utf-8")
            print("빈 입력표:", a.out)
        return 0
    if not a.dump:
        ap.error("--dump · --slots · --plan 중 하나")

    D = json.loads(Path(a.dump).read_text(encoding="utf-8"))
    ym, prev, day = D["ym"], D["prev"], D.get("d")
    per = f"{ym[2:4]}.{ym[4:]} " + (f"1~{day}일" if day else "완월")
    s, T = load()
    conf = Conf(T)
    items = conf.items
    if conf("화장품 전체", "", ym):
        print(f"{ym} 은 이미 관세청 확정치가 있다 — 잠정치 안 넣음")
        return 0
    cell = (prelim_obj(s).get("화장품 전체") or {}).get(ym)
    if isinstance(cell, dict) and not a.force:
        d0 = cell.get("_d")
        if day and not d0:
            print(f"{per}: 이 달 완월 잠정이 이미 있다 — 부분월로 덮지 않음")
            return 0
        if day and d0 and d0 > day:
            print(f"{per}: 이미 1~{d0}일이 있다 — 더 짧은 기간으로 덮지 않음")
            return 0

    # 사람·다른 AI 가 손으로 채운 표도 받는다(2026-12-24) → 말없이 틀리는 세 가지를 먼저 막는다
    stop = []
    src = {l: c.get("T") or [None, None] for l, c in D.get("g", {}).items()}
    src.update({l: v for k in ("r", "ind") for l, v in D.get(k, {}).items() if l not in src})
    for lab, v in src.items():
        if v[0] is None:
            continue
        if lab not in items:
            stop.append(f"{lab}: 대시보드에 없는 품목 이름")
            continue
        c, y = conf(lab, "", prev), conf(lab, "", f"{int(ym[:4]) - 1}{ym[4:]}")
        if c and c >= 5e5 and (len(v) < 2 or v[1] is None):
            stop.append(f"{lab}: 검산값({prev} 말일 누계)이 비었다")
        if y and y >= 5e5 and v[0] < y / 1000:
            stop.append(f"{lab}: 값 {v[0]} — 단위가 달러가 아닌 듯(작년 같은 달 {y:,.0f}달러)")
    if stop:
        print(f"{per}: 아무것도 안 씀 — 먼저 고칠 것 {len(stop)}개")
        for x in stop:
            print("  !", x)
        return 2

    out, bad, n = {}, [], 0
    for lab, cc in D.get("g", {}).items():
        if lab not in items:
            continue
        tot = cc.get("T") or [None]
        if tot[0] is None:
            bad.append(f"{lab}: {per} 값 없음")
            continue
        row, lyr = {}, {}
        for k, v in cc.items():
            code = "" if k == "T" else k
            cur, ck = v[0], v[1]
            lyv = v[2] if len(v) > 2 else None
            c = conf(lab, code, prev)
            if c and c >= 5e5 and ck is not None:
                n += 1
                if abs(ck / c - 1) > (0.08 if lab == "기타 화장품류" else 0.02):   # 기타 화장품류는 달에 따라 +5% 정의 차가 난다(26.10)
                    bad.append(f"{lab}/{k or '전체'} {prev} 에픽 {ck/1e6:.2f} vs 확정 {c/1e6:.2f}")
            if cur:
                row[code] = rnd(cur)
            if day and lyv:
                lyr[code] = rnd(lyv)
        if any(c["code"] == "EU9" for c in items[lab]["byCountry"]):
            eu = [cc[x][0] for x in EU if x in cc and cc[x][0]]
            if eu:
                row["EU9"] = rnd(sum(eu))
            eul = [cc[x][2] for x in EU if day and x in cc and len(cc[x]) > 2 and cc[x][2]]
            if eul:
                lyr["EU9"] = rnd(sum(eul))
        d = {k: row[k] for k in ORDER if k in row and row[k]}
        if day:
            d["_d"] = day
            ly = {k: lyr[k] for k in ORDER if k in lyr and lyr[k]}
            if ly:
                d["_ly"] = ly
        out[lab] = d
    for lab, v in list(D.get("r", {}).items()) + list(D.get("ind", {}).items()):
        cur, ck = v[0], v[1]
        lyv = v[2] if len(v) > 2 else None
        if lab not in items or cur is None or lab in out:      # 그룹으로 나라별까지 받은 품목은 그쪽이 먼저
            continue
        c = conf(lab, "", prev)
        if c and c >= 5e5 and ck is not None:
            n += 1
            lim = 0.08 if lab == "기타 화장품류" else 0.02   # 기타 화장품류는 정의 차 +5% 가 늘 있다
            if abs(ck / c - 1) > lim:
                bad.append(f"{lab} {prev} 에픽 {ck/1e6:.2f} vs 확정 {c/1e6:.2f}")
        d = {"": rnd(cur)}
        if day:
            d["_d"] = day
            if lyv:
                d["_ly"] = {"": rnd(lyv)}
        out[lab] = d

    nb = len([b for b in bad if " vs " in b])
    print(f"대상 {per} · 품목 {len(out)} · 검산({prev}) {n}칸 중 어긋남 {nb}" + (f" · {D['note']}" if D.get("note") else ""))
    for b in bad:
        print("  !", b)
    for m in D.get("miss", []):
        print("  누락:", m)
    if n and nb > n * 0.1:
        print("검산 실패 — 그룹 정의나 API 가 바뀐 듯. 아무것도 안 씀.")
        return 2
    if not out:
        print("넣을 값이 없다")
        return 2
    if a.check:
        for k, v in out.items():
            print(" ", k, v)
        return 0

    i0 = s.index(HEAD)
    i1 = s.index("\n};", i0)
    blk = s[i0:i1]
    for lab, d in out.items():
        blk = put_cell(blk, lab, ym, d)
    s = stamp(s[:i0] + blk + s[i1:], ym, day)
    HTML.write_text(s, encoding="utf-8")
    got = prelim_obj(s)
    miss = [lab for lab in out if (got.get(lab) or {}).get(ym) != out[lab]]
    if miss:
        print("⚠ 다시 읽어 보니 값이 다르다:", miss[:5])
        return 2
    print(f"TRADE_PRELIM {per} {len(out)}개 품목 갱신(다시 읽어 확인)")

    # 알림 한 줄 — 전년비는 부분월 = 작년 같은 기간(_ly) · 완월 = TRADE 12개월 전 확정치
    lym = f"{int(ym[:4]) - 1}{ym[4:]}"

    def yo(lab, code=""):
        r = out.get(lab) or {}
        v = r.get(code)
        if v is None:
            return None, None
        if day:
            b = (r.get("_ly") or {}).get(code)
        else:
            b = conf(lab, code, lym)
            b = b / 1e6 if b else None
        return v, ((v / b - 1) * 100 if b else None)

    def money(v):
        return f"${v/1000:.2f}B" if v >= 1000 else f"${v:.0f}M" if v >= 10 else f"${v:.1f}M"

    base = "작년 같은 기간 比" if day else "전년比"
    parts = []
    for lab, code, name in [("화장품 전체", "", "화장품"), ("기초", "", "기초"), ("라면", "", "라면"), ("케이크", "US", "케이크 미국")]:
        v, y = yo(lab, code)
        if v is not None:
            parts.append(f"{name} {money(v)}" + (f"({base} {y:+.0f}%)" if y is not None else ""))
    print(f"PUSH: [수출 잠정] {per} " + " · ".join(parts) + " 넣었어")
    if not day:
        big = []
        for lab in D.get("r", {}):
            v, y = yo(lab)
            if y is not None and abs(y) >= 30:
                big.append(f"{lab} {y:+.0f}%")
        if big:
            print("지역 품목 전년比 ±30% 넘음:", " · ".join(big))
    return 0


if __name__ == "__main__":
    sys.exit(main())
