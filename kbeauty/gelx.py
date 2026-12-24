# -*- coding: utf-8 -*-
"""겔마스크 카드 '판매와 수출을 나란히' 재료 (2026-12-24)

  python3 kbeauty/gelx.py                         # data/patch/export.txt → public/data/gelexport.json (검산 포함)
  python3 kbeauty/gelx.py --merge 새덤프.txt       # K-stat 덤프(gelx_kstat.js)를 export.txt 에 합치고 다시 만든다
  python3 kbeauty/gelx.py --pre "202612 20 8687T:77141,53478 …"   # 부분월(1~10·1~20일) 전국 누계(천달러: 올해,작년)

원자료 한 줄 = 지역코드|HS|나라;수출 천달러 csv;중량 0.1t csv;(전국 합계만 수입 천달러 csv);CRC32 — 첫 칸 = 2023-01, 칸 수 = 달 수.
검산: ① 줄마다 CRC ② 대시보드 TRADE(관세청 API 확정치)와 겹치는 달을 ±1% 로 대조 — 어긋나면 종료코드 2 로 아무것도 안 쓴다.
"""
import argparse, binascii, datetime as dt, json, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "data" / "patch" / "export.txt"
PRE = HERE / "data" / "patch" / "export_pre.json"
OUT = HERE.parent / "public" / "data" / "gelexport.json"
HTML = HERE.parent / "public" / "index.html"
# TRADE 품목 ↔ 우리 줄(검산 · 화면이 새 달을 이어 붙일 때도 같은 이름을 쓴다 — patchgel.js CPX)
CHK = [("마스크팩", "0|3307904000", ["", "US", "GB", "DE", "FR", "IT", "ES", "JP"]), ("마스크팩 전체", "0|330790", ["", "US"]),
       ("마스크팩 전체(강남)", "135|330790", [""]), ("마스크팩 전체(송파)", "138|330790", [""]), ("마스크팩 전체(오산)", "447|330790", [""]),
       ("마스크팩 전체(시흥)", "429|330790", [""]), ("기타화장품(논산)", "320|330499", [""]), ("마스크팩 전체(해운대)", "612|330790", [""])]


def read(p):
    D = {}
    for l in pathlib.Path(p).read_text(encoding="utf-8").splitlines():
        l = l.strip()
        if not re.match(r"\d+\|\d+\|\w+;", l):
            continue
        b, c = l.rsplit(";", 1)
        if format(binascii.crc32(b.encode()), "x") != c:
            raise SystemExit(f"CRC 어긋남: {b[:24]} — 그 줄을 다시 옮길 것")
        k, *v = b.split(";")
        v = [[int(x) if x else None for x in a.split(",")] for a in v]
        if len({len(a) for a in v}) != 1:
            raise SystemExit(f"칸 수가 다르다: {k}")
        D[k] = (v, l)
    return D


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--merge")
    ap.add_argument("--pre")
    a = ap.parse_args()
    D = read(RAW)
    if a.merge:
        N = read(a.merge)
        for k, (v, l) in N.items():
            if k in D and len(v[0]) < len(D[k][0][0]):
                raise SystemExit(f"{k}: 새 덤프가 더 짧다")
            D[k] = (v, l)
    n = {len(v[0]) for v, _ in D.values()}
    if len(n) != 1:
        raise SystemExit(f"줄마다 달 수가 다르다 {n} — 34줄을 같은 달까지 다 받을 것")
    n = n.pop()
    M = [f"{2023 + i // 12}-{i % 12 + 1:02d}" for i in range(n)]
    s = HTML.read_text(encoding="utf-8")
    T = json.JSONDecoder().raw_decode(s[re.search(r"const TRADE\s*=\s*", s).end():])[0]
    tot = bad = 0
    for lab, k, cc in CHK:
        it = next((i for i in T["items"] if i["label"] == lab), None)
        for c in cc if it else []:
            x = next((z for z in it["byCountry"] if z["code"] == c), None)
            for m, v in zip(T["months"], x["exp"] if x else []):
                ym = m[:4] + "-" + m[4:]
                if v and v >= 5e5 and ym in M:
                    tot += 1
                    w = D[f"{k}|{c or 'T'}"][0][0][M.index(ym)]
                    if abs((w or 0) * 1000 / v - 1) > 0.01:
                        bad += 1
                        print("  ! 어긋남", lab, c or "전체", ym, w, round(v / 1000))
    print(f"검산(관세청 확정치) {tot}칸 중 어긋남 {bad}")
    if not tot or bad > tot * 0.05:
        return 2
    if a.merge:
        head = RAW.read_text(encoding="utf-8").splitlines()[0]
        RAW.write_text("\n".join([head] + [l for _, l in D.values()]) + "\n", encoding="utf-8")
    if a.pre:
        ym, d, *c = a.pre.split()
        p = {"ym": ym[:4] + "-" + ym[4:], "d": int(d), "v": {}}
        for x in c:
            g, v = x.split(":")
            p["v"][{"8687": "0|330790", "6957": "0|3307904000"}[g[:4]] + "|" + (g[4:] or "T")] = [int(z) if z else None for z in v.split(",")[:2]]
        PRE.write_text(json.dumps(p, ensure_ascii=False), encoding="utf-8")
    pre = json.loads(PRE.read_text(encoding="utf-8")) if PRE.exists() else None
    if pre and pre["ym"] <= M[-1]:
        pre = None                       # 확정치가 들어온 달의 부분월은 버린다
    out = {"asOf": (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=9)).strftime("%Y-%m-%d"), "months": M,
           "s": {k: v for k, (v, _) in D.items()}, "pre": pre}
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"[OK] {OUT.name} · {len(D)}줄 · {M[0]}~{M[-1]} · {OUT.stat().st_size // 1024}KB" + (f" · 부분월 {pre['ym']} 1~{pre['d']}일" if pre else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
