#!/usr/bin/env python3
"""수출 잠정치 → TRADE_PRELIM (2026-12-01)

epic_prelim.js 가 Epic Finance 크롬 탭에서 뽑은 덤프(JSON)를 받아 public/index.html 의 TRADE_PRELIM 에 그 달을 넣는다.

  python3 prelim_epic.py --dump /tmp/ep.json            # 검산 + 블록 갱신
  python3 prelim_epic.py --dump /tmp/ep.json --check    # 검산만(파일 안 씀)

검산: 덤프의 '직전 달' 값이 TRADE 확정치와 ±2% 안인지 본다(확정치가 있는 칸만 · 50만$ 이상).
      어긋난 칸이 전체의 10% 를 넘으면 종료코드 2 로 아무것도 안 쓴다(그룹 정의가 바뀐 것).
쓰기: 그 달 칸을 통째로 갈아 끼운다(국가별 · EU9 = 9개국 합 · 0 은 안 넣음). 이미 확정치가 있는 달이면 넣지 않는다.
"""
import argparse, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HTML = ROOT / "public" / "index.html"
EU = ["GB", "FR", "DE", "NL", "PL", "IT", "ES", "SE", "BE"]


def rnd(v):
    v = v / 1e6
    return round(v, 3 if v < 10 else 2 if v < 100 else 1)


def fmtd(d):
    return "{" + ", ".join(f'"{k}": {v}' for k, v in d.items()) + "}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", required=True)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    D = json.loads(Path(a.dump).read_text(encoding="utf-8"))
    ym, prev = D["ym"], D["prev"]
    s = HTML.read_text(encoding="utf-8")
    T = json.loads(re.search(r"const TRADE\s*=\s*(\{.*?\});\n", s, re.S).group(1))
    M = T["months"]
    items = {it["label"]: it for it in T["items"]}

    def conf(lab, code, m):
        it = items.get(lab)
        if not it or m not in M:
            return None
        for c in it["byCountry"]:
            if c["code"] == code:
                return c["exp"][M.index(m)]
        return None

    # 대상 월에 이미 확정치가 있으면 잠정치를 넣을 까닭이 없다
    if ym in M and any(conf(l, "", ym) for l in items):
        print(f"{ym} 은 이미 관세청 확정치가 있다 — 잠정치 안 넣음")
        return 0

    out, bad, n = {}, [], 0
    for lab, cc in D.get("g", {}).items():
        if lab not in items:
            continue
        row = {}
        tot = cc.get("T", [None, None])
        if tot[0] is None:
            bad.append(f"{lab}: {ym} 말일 값 없음")
            continue
        for k, (cur, pv) in cc.items():
            code = "" if k == "T" else k
            c = conf(lab, code, prev)
            if c and c >= 5e5 and pv is not None:
                n += 1
                if abs(pv / c - 1) > 0.02:
                    bad.append(f"{lab}/{k or '전체'} {prev} 에픽 {pv/1e6:.2f} vs 확정 {c/1e6:.2f}")
            if cur:
                row[code] = rnd(cur)
        eu = [cc[c][0] for c in EU if c in cc and cc[c][0]]
        if eu and any(c["code"] == "EU9" for c in items[lab]["byCountry"]):
            row["EU9"] = rnd(sum(eu))
        order = ["", "US", "JP", "CN", "EU9"] + EU + ["CA"]
        out[lab] = {k: row[k] for k in order if k in row and row[k]}
    for lab, (cur, pv) in list(D.get("r", {}).items()) + list(D.get("ind", {}).items()):
        if lab not in items or cur is None:
            continue
        c = conf(lab, "", prev)
        if c and c >= 5e5 and pv is not None:
            n += 1
            lim = 0.08 if lab == "기타 화장품류" else 0.02   # 기타 화장품류는 정의 차 +5% 가 늘 있다
            if abs(pv / c - 1) > lim:
                bad.append(f"{lab} {prev} 에픽 {pv/1e6:.2f} vs 확정 {c/1e6:.2f}")
        out[lab] = {"": rnd(cur)}

    print(f"대상 {ym} · 품목 {len(out)} · 검산 {n}칸 중 어긋남 {len([b for b in bad if ' vs ' in b])}")
    for b in bad:
        print("  !", b)
    for m in D.get("miss", []):
        print("  누락:", m)
    if n and len([b for b in bad if " vs " in b]) > n * 0.1:
        print("검산 실패 — 그룹 정의나 API 가 바뀐 듯. 아무것도 안 씀.")
        return 2
    if not out:
        print("넣을 값이 없다")
        return 2
    if a.check:
        for k, v in out.items():
            print(" ", k, v)
        return 0

    i0 = s.index("const TRADE_PRELIM = {")
    i1 = s.index("\n};", i0)
    blk = s[i0:i1]
    for lab, d in out.items():
        key = f'\n  "{lab}":'
        i = blk.find(key)
        if i < 0:
            blk = blk.rstrip() + f'\n  "{lab}": {{"{ym}": {fmtd(d)}}},'
            continue
        m = re.compile(r'\n  (?:"|//|\})').search(blk, i + len(key))
        end = m.start() if m else len(blk)
        seg = blk[i:end]
        if f'"{ym}"' in seg:
            seg2 = re.sub(rf'"{ym}": \{{[^}}]*\}}', f'"{ym}": {fmtd(d)}', seg)
        else:
            k = seg.rstrip().rfind("}")
            seg2 = seg[:k].rstrip() + f', "{ym}": {fmtd(d)}' + seg[k:]
        blk = blk[:i] + seg2 + blk[end:]
    s = s[:i0] + blk + s[i1:]
    HTML.write_text(s, encoding="utf-8")
    print(f"TRADE_PRELIM {ym} {len(out)}개 품목 갱신")
    return 0


if __name__ == "__main__":
    sys.exit(main())
