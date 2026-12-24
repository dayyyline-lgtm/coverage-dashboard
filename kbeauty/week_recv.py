# -*- coding: utf-8 -*-
"""Keepa 주간 통합 수집(keepa_week.js) 덤프 → 회사 채널(KBCH) · 국면 미국 · 국면 유럽·일본·캐나다 (2026-11-01).

  python3 kbeauty/week_recv.py <덤프> [--compare] [--date D] [--dry] [--only KBCH]
  python3 kbeauty/week_recv.py --todo   이번 주 못 받은 나라(월·화 이어받기용 doms) · 종료코드 0 = 있음 · 1 = 없음
    덤프 = __KW.bundle() 의 본문(@@KBCH@@ · @@US@@ · @@EU@@ · @@FIX@@(배지 고침 · 2026-12-24) · @@USE@@ 구획 · 끝 @@END@@).
    --compare  KBCH 를 저장하기 전에 지금 data/keepa_month.csv(직전 회차)와 같은 달끼리 견준다
               — 통합 수집은 '배지가 한 번도 없고 지금 30만 위 밖' 상품을 안 받는다. 그 몫이 옛 숫자에서 얼마였는지 본다.
    --dry      비교만 하고 아무것도 저장하지 않는다.
  저장은 기존 받는 쪽을 그대로 부른다: KBCH → ingest.py(이 덤프를 data/keepa/<날짜>.txt 로) · 미국 → phase_recv us · 유럽 → phase_recv eu.
  그 뒤에 python3 kbeauty/phase.py · python3 kbeauty/push.py --phase 는 따로.
"""
import argparse
import collections
import csv
import datetime as dt
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import phase_recv  # noqa: E402
import ingest  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

MK = {"1": "미국", "2": "영국", "3": "독일", "4": "프랑스", "5": "일본", "6": "캐나다", "8": "이탈리아", "9": "스페인"}


def split(t):
    if "@@END@@" not in t:
        sys.exit("@@END@@ 가 없다 — 덤프가 잘렸다")
    t = t[: t.rfind("@@END@@")].rstrip("\n")
    out, cur, buf = {}, None, []
    for l in t.split("\n"):
        if l in ("@@KBCH@@", "@@US@@", "@@EU@@", "@@FIX@@", "@@USE@@"):
            if cur:
                out[cur] = "\n".join(buf)
            cur, buf = l.strip("@"), []
        else:
            buf.append(l)
    if cur:
        out[cur] = "\n".join(buf)
    return out


def save_use(txt, date):
    """@@USE@@ (keepa_week.js v2) → data/keepa_usage.csv — 나라별 A·B 행 · 받은 상품 · 초 · 불완전 · 시작 한도 %.
    다음 회차 예상치(__KW.start 의 opt.exp)와 한도 기준을 이 실측으로 다시 잡는다."""
    import json
    try:
        u = json.loads(txt.strip())
    except Exception:
        print("[한도] @@USE@@ 를 못 읽음")
        return
    p = HERE / "data" / "keepa_usage.csv"
    rows = []
    if p.exists():
        # 같은 날 다시 받은 나라만 갈아 끼운다 — 그날 먼저 받은 나라 줄은 남긴다(2026-11-15 · 저녁에 빠진 나라만 다시 받은 회차)
        # 2026-12-17: 건너뛴 나라(skip)는 그날 먼저 받은 줄을 덮지 않는다 — 18시 회차가 받은 이탈리아·캐나다 줄을
        # 22시 회차의 '건너뜀'이 지워 --todo 가 그 나라를 다시 받으라고 할 뻔했다.
        got = {m for m, c in (u.get("c") or {}).items() if not c.get("skip")}
        rows = [r for r in csv.DictReader(open(p, encoding="utf-8")) if r["date"] != date or r["mk"] not in got]
        have = {r["mk"] for r in rows if r["date"] == date}
        u["c"] = {m: c for m, c in (u.get("c") or {}).items() if not (c.get("skip") and m in have)}
    for m, c in (u.get("c") or {}).items():
        rows.append({"date": date, "mk": m, "q": u.get("q") or "", "a": c.get("a", ""), "b": c.get("b", ""), "u": c.get("u", ""),
                     "s": c.get("s", ""), "bad": c.get("bad", ""), "skip": c.get("skip", ""), "fail": c.get("fail", "")})
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "mk", "q", "a", "b", "u", "s", "bad", "skip", "fail"])
        w.writeheader()
        w.writerows(rows)
    print(f"[한도] 시작 {u.get('q')}% · 받은 행 {u.get('spent')} (≈ {round((u.get('spent') or 0) / 260)}%) · {u.get('sec')}초 · "
          + " · ".join(f"{m} {c.get('a', '-')}+{c.get('b', '-')}" + (" 불완전" if c.get("bad") else "") + (" 건너뜀" if c.get("skip") else "")
                       for m, c in (u.get("c") or {}).items()))


def save_fix(txt, date):
    """@@FIX@@ (keepa_week.js v11 · 2026-12-24) — 잠깐 뜬 남의 배지를 고친 것 · 아직 안 꺼진 의심 줄 → 찍고 data/badge_fix.csv 에 쌓는다.
    왜(why): 30 = 4배 넘게 뛰었다 18일 안에 도로 꺼짐(30일 합계로는 있을 수 없다) · fam = 형제·식구 합계 값을 달았다 사라짐 · ? = 아직 안 꺼져서 안 고침(사람이 Keepa 상품 페이지로 볼 것)."""
    heads, rows = [], []
    for l in txt.splitlines():
        f = l.split("|")
        if f[0] == "S" and len(f) >= 5:
            heads.append(f"{MK.get(f[1], f[1])} " + (f"⚠ 고침 실패({f[5]}) — 원래 이력 그대로 들어왔다" if len(f) > 5 else
                         f"{f[2]}/{f[3]}" + (" ⚠ 너무 많아 안 고침 — 규칙·이력 형식을 볼 것" if f[4] == "1" else "")))
        elif f[0] == "F" and len(f) >= 13:
            rows.append(dict(zip(("d", "asin", "parent", "brand", "from", "to", "v", "rep", "before", "why", "sib", "title"), f[1:13]), seen=date))
    print("[배지 고침] 고친 상품/월 1천 개 이상 상품 · " + (" · ".join(heads) or "없음"))
    fx = sorted((r for r in rows if r["why"] != "?"), key=lambda r: -(int(r["v"]) - int(r["rep"])))
    for r in fx[:15]:
        print(f"   {MK.get(r['d'], r['d'])} {r['brand']} {r['asin']} {r['from']}~{r['to'][5:]} {int(r['v']):,} → {int(r['rep']):,}"
              f" ({'30일 합 규칙' if r['why'] == '30' else '식구 배지 · 형제 ' + r['sib']}) {r['title'][:44]}")
    if len(fx) > 15:
        print(f"   … 외 {len(fx) - 15}건은 data/badge_fix.csv")
    q = sorted((r for r in rows if r["why"] == "?"), key=lambda r: -int(r["v"]))
    if len(q) > 10:
        print(f"[배지 의심] {len(q)}건 중 큰 것 10건만 — 나머지는 data/badge_fix.csv 의 why = ?")
    for r in q[:10]:
        print(f"[배지 의심] {MK.get(r['d'], r['d'])} {r['brand']} {r['asin']} {r['from']}~ {int(r['v']):,} (그 전 {int(r['before']):,} · 형제 {r['sib'] or '없음'}) {r['title'][:44]} — 후기·순위로 진짜인지 볼 것")
    p = HERE / "data" / "badge_fix.csv"
    cols = ["seen", "d", "asin", "parent", "brand", "from", "to", "v", "rep", "before", "why", "sib", "title"]
    old = {}
    if p.exists():
        old = {(r["d"], r["asin"], r["from"]): r for r in csv.DictReader(open(p, encoding="utf-8"))}
    for r in rows:   # 같은 계단은 처음 본 날을 남기고 내용만 최신으로(의심 → 고침으로 바뀔 수 있다)
        k = (r["d"], r["asin"], r["from"])
        old[k] = dict(r, seen=old.get(k, {}).get("seen") or date)
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(sorted(old.values(), key=lambda r: (int(r["d"]), r["brand"], r["from"], r["asin"])))


def ymstr(m):
    return f"{m // 12}-{m % 12 + 1:02d}"


def compare(kb):
    """새 A 줄(완결 월) vs keepa_month.csv — 나라·브랜드별 판매량 비 (새 ÷ 옛)."""
    H = next(l.split("|") for l in kb.splitlines() if l.startswith("H|"))
    MS, MC, mode = int(H[3]), int(H[4]), H[6]
    if mode != "full":
        print("[비교] recent 회차라 건너뛴다(완결 월이 두 개뿐)")
        return
    new = collections.defaultdict(float)
    for l in kb.splitlines():
        if not l.startswith("A|"):
            continue
        f = l.split("|")
        U = [ingest.b36(x) for x in f[5].split(",")]
        for j, u in enumerate(U[:-1]):
            new[(f[1], f[2], ymstr(MS + j))] += u
    old = collections.defaultdict(float)
    for r in csv.DictReader(open(HERE / "data" / "keepa_month.csv", encoding="utf-8")):
        old[(r["d"], r["k"], r["ym"])] += float(r["u"] or 0)
    common_m = sorted({k[2] for k in old} & {k[2] for k in new})
    last12 = common_m[-12:]
    first12 = common_m[:12]
    bd = collections.defaultdict(lambda: [0, 0, 0, 0])
    keys = {(d, k) for (d, k, m) in old} & {(d, k) for (d, k, m) in new}
    for d, k in keys:
        b = bd[d]
        b[0] += sum(new[(d, k, m)] for m in last12); b[1] += sum(old[(d, k, m)] for m in last12)
        b[2] += sum(new[(d, k, m)] for m in first12); b[3] += sum(old[(d, k, m)] for m in first12)
    print(f"[비교] 판매량 새 ÷ 옛 · 최근 12개월({last12[0]}~{last12[-1]}) · 처음 12개월({first12[0]}~{first12[-1]}) · 둘 다 있는 브랜드 {len(keys)}")
    for d in sorted(bd, key=int):
        b = bd[d]
        r1 = b[0] / b[1] if b[1] else float("nan")
        r2 = b[2] / b[3] if b[3] else float("nan")
        print(f"   {MK.get(d, d)}  최근 {r1:.3f} · 처음 {r2:.3f}")
    rows = []
    for d, k in keys:
        o = sum(old[(d, k, m)] for m in last12)
        n = sum(new[(d, k, m)] for m in last12)
        if o > 20000:
            rows.append((n / o if o else 0, d, k, o, n))
    rows.sort()
    print("   브랜드별 최근 12개월 비(옛 2만 개 넘는 것 · 낮은 순 8 · 높은 순 4):")
    for r in rows[:8] + rows[-4:]:
        print(f"     {MK.get(r[1], r[1])} {r[2]}: {r[0]:.3f} (옛 {r[3]:,.0f} → 새 {r[4]:,.0f})")


DOM = {"us": 1, "uk": 2, "de": 3, "fr": 4, "jp": 5, "ca": 6, "it": 8, "es": 9}


def todo():
    """이번 주 통합 회차에서 못 받은 나라 — 월·화 회차가 그 나라만 받는다(__KW.start(tasks, {quota, doms:[…]})).
    최근 7일 keepa_usage.csv 에서 나라마다 마지막 기록이 완전(a·b > 0 · 불완전·건너뜀·실패 아님)이면 받은 것.
    종료코드 0 = 받을 나라 있음(doms 를 찍는다) · 1 = 없음."""
    p = HERE / "data" / "keepa_usage.csv"
    today = dt.date.fromisoformat(phase_recv.kst_today())
    since = (today - dt.timedelta(days=6)).isoformat()
    # 2026-12-12: 이번 회차 = 마지막 미국 국면 원재료(asOf) 이후 기록만 — 지난 회차 월요일에 받은 나라가 이번 회차로 잘못 세지지 않게.
    raws = sorted((HERE / "data" / "phase").glob("20??-??-??.json"))
    if raws:
        r0 = raws[-1].name[:10]
        if dt.date.fromisoformat(r0) < today - dt.timedelta(days=5):
            print(f"doms 없음 · 지난 회차({r0})가 5일 넘음 — 새 회차(토 18시~ --due)를 기다림")
            return 1
        since = max(since, r0)
    last = {}
    if p.exists():
        for r in csv.DictReader(open(p, encoding="utf-8")):
            if r["date"] >= since and r["mk"] in DOM:
                last[r["mk"]] = r
    ok = {m for m, r in last.items() if not any((r[c] or "0") not in ("0", "") for c in ("bad", "skip", "fail")) and (r["a"] or "0") not in ("0", "-1") and (r["b"] or "0") not in ("0", "-1")}
    need = [DOM[m] for m in ["us", "uk", "de", "jp", "fr", "es", "it", "ca"] if m not in ok]
    print("doms " + (",".join(map(str, need)) if need else "없음") + f" · 이번 주 받은 나라 {sorted(ok)}")
    return 0 if need else 1


def main():
    if "--todo" in sys.argv:
        sys.exit(todo())
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--compare", action="store_true")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--date", default=None)
    ap.add_argument("--only", default="KBCH,US,EU", help="저장할 구획(쉼표) — 예: KBCH 만")
    a = ap.parse_args()
    t = pathlib.Path(a.file).read_text(encoding="utf-8").replace("\r\n", "\n")
    print(f"받은 파일 {pathlib.Path(a.file).name} · len {len(t)} h {phase_recv.jhash(t)}")
    P = split(t)
    print("구획", {k: len(v) for k, v in P.items()})
    if "KBCH" in P and a.compare:
        compare(P["KBCH"])
    if a.dry:
        return
    date = a.date or phase_recv.kst_today()
    if "USE" in P:
        save_use(P["USE"], date)
    if "FIX" in P:
        try:
            save_fix(P["FIX"], date)
        except Exception as e:   # 기록이 안 돼도 회차는 살린다(값은 이미 고쳐진 채로 왔다)
            print(f"[배지 고침] ⚠ 목록을 못 적음 — {type(e).__name__}: {e}")
    only = set(a.only.upper().split(","))
    P = {k: v for k, v in P.items() if k in only}
    if "KBCH" in P:
        tmp = HERE / "data" / "keepa" / f"_week_{date}.txt"
        tmp.write_text(P["KBCH"] + "\n", encoding="utf-8", newline="\n")
        rc = ingest.main([str(tmp)])
        tmp.unlink(missing_ok=True)
        print(f"[KBCH] ingest 종료코드 {rc}")
    if "US" in P:
        phase_recv.do_us(P["US"], 0)
    if "EU" in P:
        phase_recv.do_eu(P["EU"], date)


if __name__ == "__main__":
    main()
