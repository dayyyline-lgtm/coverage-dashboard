# -*- coding: utf-8 -*-
"""아마존 US 뷰티 세부 카테고리 Top100 수집(AMZSUB) — PC 트래커판 (2026-12-16 · collector.js 를 파이썬으로 옮긴 것).

왜 — 크롬 확장(Claude in Chrome)이 2026-12-06 부터 아마존을 막아 collector.js 경로가 끊겼다. 사용자가 PC 트래커로 옮기기로 했다(12/16).
  접속 방식은 트래커(scraper.py)와 같다: curl_cffi 세션 + 달러 쿠키. 상품 페이지(/dp/)는 한 번도 안 연다.

나눠 받는다 — 카테고리 155개 × 4요청 ≈ 614요청을 한 번에 몰지 않는다(차단은 늘 몰아칠 때 났다).
  한 번 부를 때 PER_RUN 개만, 요청마다 쉬면서 받아 .cache/subcat_run.json 에 쌓는다. 155개가 다 차면 덤프를 만든다.
  KrCollect 가 하루 세 번(08:30·13:30·20:30) 부르므로 이틀에 한 바퀴 — 하루 약 310요청.
  → 한 회차(덤프 하나) 안의 카테고리는 최대 이틀 차이가 난다. MAX_AGE_H 를 넘긴 카테고리는 다시 받는다.

막히면 멈춘다 — 로봇 확인 화면이 뜨면 그 자리에서 끝내고 24시간(연달아면 72시간) 쉰다. 풀거나 돌아가지 않는다.

  python collect.py               한 조각 받기. 종료코드 0 = 더 받아야 함 · 10 = 다 찼다(덤프 저장) · 3 = 막힘/쉬는 중 · 1 = 오류
  python collect.py --n 2         이번에 받을 카테고리 수
  python collect.py --only 0,12   그 카테고리만 받아 요약을 찍는다(시험 — 저장 안 함)
  python collect.py --clear       쌓아 둔 조각을 지운다(올리기에 성공한 뒤 kr_collect.py 가 부른다)

덤프 형식은 collector.js 머리 주석 그대로라 ingest.py 가 고치지 않고 읽는다.
"""
import argparse
import ctypes
import datetime
import html as htmllib
import json
import os
import pathlib
import random
import re
import sys
import time
import unicodedata

HERE = pathlib.Path(__file__).resolve().parent
TRACKER = HERE.parent
REPO = TRACKER.parent
sys.path.insert(0, str(HERE))
import ingest  # noqa: E402  (b36 · crc · 파일 위치를 같이 쓴다)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

KST = datetime.timezone(datetime.timedelta(hours=9))
CACHE = REPO / ".cache"                     # .gitignore — kr_collect 의 git reset 에도 남는다
STATE = CACHE / "subcat_run.json"
DUMP = CACHE / "subcat_dump.txt"
BASE = "https://www.amazon.com"
PER_RUN = 26                                # 155 ÷ 26 = 6회 = 이틀
PAUSE = (2.0, 4.5)                          # 요청 사이(초)
MAX_AGE_H = 72                              # 이보다 오래된 조각은 그 회차에 안 쓰고 다시 받는다
COOL_H = (24, 72)                           # 막힌 뒤 쉬는 시간 — 첫 번째 · 연달아
SOFT_MAX = 3                                # 이유 모를 실패가 이만큼 이어지면 이번 회차를 접는다


class Blocked(Exception):
    """로봇 확인 화면."""


def keep_awake(on):
    if os.name == "nt":
        try:
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000001 if on else 0x80000000)
        except Exception:
            pass


# ───────────────────────── 글자 다듬기 (collector.js 의 clean · norm 과 같은 규칙) ─────────────────────────

def clean(s, n=90):
    s = str(s or "")
    s = re.sub("[‐-―−]", "-", s)
    s = re.sub("[‘’‚′]", "'", s)
    s = re.sub("[“”„″]", '"', s)
    s = re.sub("[™®©​-‏⁠﻿]", "", s)
    s = re.sub("[│ㅣ｜]", "/", s)
    s = re.sub(r"[|\r\n\t=&?;]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()[:n].strip()


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "").lower())
    s = unicodedata.normalize("NFC", re.sub("[̀-ͯ]", "", s))
    return re.sub(r"^[\s\[(\"'“”‘’【「]+", "", s)


def build_pats(cfg):
    out = []
    for i, b in enumerate(cfg["brands"]):
        for p in b[1]:
            parts = [x for x in re.split(r"[^a-z0-9가-힣]+", norm(p)) if x]
            if parts:
                out.append((len(p), i, re.compile("[^a-z0-9가-힣]*".join(map(re.escape, parts)) + r"(?![a-z0-9가-힣])")))
    out.sort(key=lambda x: -x[0])
    return out


def brand_of(title, pats):
    t = norm(title)
    for _, i, rx in pats:
        if rx.match(t):
            return i
    return -1


# ───────────────────────── 페이지 ─────────────────────────

def price_of(box):
    """카드 가격(센트 · 모르면 0). '1 offer from' 카드는 소수점 글자를 비운 채 온다($9.99 → '$999') —
       그래서 정수부·소수부 칸이 따로 있으면 그걸로 만들고, 글자에서 읽을 땐 소수점이 있는 것만 믿는다(2026-12-16 · 트래커 10/11 과 같은 함정)."""
    el = box.select_one("[class*='p13n-sc-price_'], .p13n-sc-price")
    m = re.search(r"\$\s?(\d{1,3}(?:,\d{3})*\.\d{2})", el.get_text("", strip=True) if el else "")
    if m:
        v = round(float(m.group(1).replace(",", "")) * 100)
    else:
        w, f = box.select_one(".a-price .a-price-whole"), box.select_one(".a-price .a-price-fraction")
        if w and f and re.search(r"\d", w.get_text()) and re.search(r"\d", f.get_text()):
            v = int(re.sub(r"\D", "", w.get_text())) * 100 + int(re.sub(r"\D", "", f.get_text())[:2])
        else:
            m = re.search(r"\$\s?(\d{1,3}(?:,\d{3})*\.\d{2})", box.get_text(" ", strip=True))
            if not m:
                return 0
            v = round(float(m.group(1).replace(",", "")) * 100)
    return v if 100 <= v <= 100000 else 0


def cards(html, titles, prices):
    """카드마다 ASIN → 제목 · 가격(센트). 이미 있는 건 안 덮는다."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "html.parser")
    for el in soup.find_all(id=re.compile(r"^[A-Z0-9]{10}$")):
        a = el["id"]
        if a in titles:
            continue
        box = el.find_parent(id="gridItemRoot") or el.find_parent("li") or el
        img = box.select_one("img[alt]")
        t = (img["alt"] if img else "").strip()
        if not t:
            x = box.select_one("a span, a div")
            t = x.get_text(" ", strip=True) if x else ""
        if t:
            titles[a] = t
        c = price_of(box)
        if c and a not in prices:
            prices[a] = c
    return soup


class Client:
    def __init__(self):
        from curl_cffi import requests
        self.s = requests.Session(impersonate="chrome")          # scraper.make_session 과 같다
        self.s.cookies.set("i18n-prefs", "USD", domain=".amazon.com")
        self.req = 0
        self.ref = None

    def _do(self, method, url, **kw):
        if self.req:
            time.sleep(random.uniform(*PAUSE))
        self.req += 1
        h = {"Accept-Language": "en-US,en;q=0.9", **kw.pop("headers", {})}
        if self.ref:
            h["Referer"] = self.ref
        r = self.s.request(method, url, headers=h, timeout=45, **kw)
        if re.search(r"validateCaptcha|api-services-support@amazon\.com|Robot Check", r.text):
            raise Blocked(url)
        return r

    def page(self, cid, pg):
        base = f"{BASE}/Best-Sellers/zgbs/beauty" + ("" if cid == "beauty" else "/" + cid)
        url = base if pg == 1 else base + "?_encoding=UTF8&pg=2"
        r = self._do("GET", url)
        self.ref = url
        m = re.search(r'data-client-recs-list="([^"]+)"', r.text)
        if not m:
            return {"norecs": True, "status": r.status_code, "h1": "<h1" in r.text}
        recs = json.loads(htmllib.unescape(m.group(1)))
        titles, prices = {}, {}
        soup = cards(r.text, titles, prices)
        name = ""
        if pg == 1:
            hs = [h.get_text(" ", strip=True) for h in soup.find_all("h1")]
            h = next((x for x in hs if re.match(r"Best Sellers in ", x, re.I)), "")
            name = clean(re.sub(r"^Best Sellers in ", "", h, flags=re.I).replace("&", "＆"), 60)
        miss = [x for x in recs if x["id"] not in titles]
        acp = soup.select_one("[data-acp-params]")
        rel = soup.select_one("[data-client-recs-list]")
        if miss and acp:                    # 31~50위 — 페이지가 스크롤할 때 부르는 것과 같은 요청
            body = {"faceoutkataname": rel.get("data-faceoutkataname") or "GeneralFaceout",
                    "ids": [json.dumps(x, separators=(",", ":"), ensure_ascii=False) for x in miss],
                    "indexes": [recs.index(x) for x in miss], "linkparameters": "",
                    "offset": str(recs.index(miss[0])), "reftagprefix": rel.get("data-reftag") or "zg_bs_g_" + cid}
            u2 = (BASE + acp.get("data-acp-path", "") + "nextPage?page-type=zeitgeist&stamp="
                  + str(acp.get("data-acp-stamp") or int(time.time() * 1000)))
            r2 = self._do("POST", u2, data=json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode("utf-8"),
                          headers={"x-amz-acp-params": acp["data-acp-params"], "X-Requested-With": "XMLHttpRequest",
                                   "Accept": "text/html, application/json", "Content-Type": "application/json",
                                   "x-amz-amabot-click-attributes": "disable"})
            if r2.status_code == 200:
                cards(r2.text, titles, prices)
        return {"name": name, "recs": [{"a": x["id"], "r": int(x["metadataMap"]["render.zg.rank"]),
                                        "t": titles.get(x["id"], ""), "p": prices.get(x["id"], 0)} for x in recs]}

    def category(self, cid):
        """(이름, 1~100위) 또는 실패 사유 글자."""
        p1 = self.page(cid, 1)
        if p1.get("norecs"):
            return f"norecs{p1['status']}"
        out = list(p1["recs"])
        mx = max((x["r"] for x in out), default=0)
        if len(out) >= 45 or mx >= 45:
            p2 = self.page(cid, 2)
            if not p2.get("norecs"):
                seen = {x["a"] for x in out}
                out += [x for x in p2["recs"] if x["a"] not in seen and x["r"] > mx]
            elif not p2["h1"]:
                return "p2"
        return p1["name"], out


def digest(cfg, pats, i, name, recs):
    """100위 중 한국 브랜드 자리만 남긴다(collector.js absorb)."""
    d = {"n": len(recs), "nt": 0, "pos": [], "t": {}, "p": {}, "u": {}}
    for x in recs:
        if not x["t"]:
            d["nt"] += 1
            continue
        b = brand_of(x["t"], pats)
        if b < 0:
            if re.search(r"\bkorean\b|\bk-?beauty\b", x["t"], re.I):
                d["u"][x["a"]] = [x["r"], clean(x["t"], 64)]
            continue
        d["pos"].append([x["r"], b, x["a"]])
        d["t"][x["a"]] = clean(x["t"], 64)
        if x["p"]:
            d["p"][x["a"]] = x["p"]
    d["pos"].sort()
    if name and not cfg["cats"][i][1]:
        d["name"] = name
    return d


# ───────────────────────── 덤프 (collector.js build) ─────────────────────────

def build_dump(cfg, master, res, now):
    known = {row[0]: k for k, row in enumerate(master["list"])}
    b36, crc = ingest.b36, ingest.crc
    sealed = lambda *p: (lambda s: s + "|" + crc(s))("|".join(str(x) for x in p))
    idx = sorted(int(k) for k in res)
    L = ["|".join(str(x) for x in ("AMZSUB", 1, now.strftime("%Y-%m-%d"), now.strftime("%Y-%m-%dT%H:%M:%S"), len(idx), len(cfg["cats"]),
                                   sum(res[str(i)]["n"] for i in idx), sum(res[str(i)]["nt"] for i in idx), "pc", cfg["v"], len(known)))]
    newt, price, unk = {}, {}, {}
    for i in idx:
        R = res[str(i)]
        tok = []
        for r, b, a in R["pos"]:
            tok.append(f"{r}.{b36(known[a])}" if a in known else f"{r}.{b36(b)}.{a}")
            if a not in known:
                newt.setdefault(a, (b, R["t"][a]))
        for a, c in R["p"].items():
            price.setdefault(a, c)
        for a, (r, t) in R["u"].items():
            if a not in unk or unk[a][1] > r:
                unk[a] = (i, r, t)
        L.append(sealed("C", i, R["n"], R["nt"], ",".join(tok) or "-"))
    L += [sealed("N", i, res[str(i)]["name"]) for i in idx if res[str(i)].get("name")]
    L += [sealed("T", a, b36(newt[a][0]), newt[a][1]) for a in sorted(newt)]
    pk = sorted(price, key=lambda a: (known.get(a, 10 ** 9), a))
    for k, s in enumerate(range(0, len(pk), 120)):
        L.append(sealed("P", k, ",".join((b36(known[a]) if a in known else a) + "." + b36(price[a]) for a in pk[s:s + 120])))
    L += [sealed("U", a, *unk[a]) for a in sorted(unk, key=lambda a: unk[a][1])[:30]]
    L.append("|".join(("END", str(len(L) + 1), crc("\n".join(L)))))
    return "\n".join(L) + "\n"


# ───────────────────────── 실행 ─────────────────────────

def load_state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        return {"res": {}}


def save_state(st):
    CACHE.mkdir(exist_ok=True)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(STATE)
    # 진행 상황 — kr_collect.py 가 data/subcat/pc_progress.json 으로 올린다(2026-12-17 · 조각이 PC 안에만 있어 바깥에서 '도는지'를 못 봤다)
    try:
        ts = sorted(v["ts"] for v in st.get("res", {}).values())
        tot = len((ingest.load_json(ingest.CFG, None) or {}).get("cats") or [])
        prog = {"at": datetime.datetime.now(KST).isoformat(timespec="minutes"), "got": len(ts), "tot": tot,
                "first": ts[0][:16] if ts else None, "last": ts[-1][:16] if ts else None,
                "fail": len(st.get("fail") or {}), "blocks": st.get("blocks", 0), "until": (st.get("until") or "")[:16] or None}
        (CACHE / "subcat_progress.json").write_text(json.dumps(prog, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def age_h(ts, now):
    return (now - datetime.datetime.fromisoformat(ts)).total_seconds() / 3600


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=PER_RUN)
    ap.add_argument("--only")
    ap.add_argument("--clear", action="store_true")
    a = ap.parse_args()
    now = datetime.datetime.now(KST)
    cfg = ingest.load_json(ingest.CFG, None)
    pats = build_pats(cfg)

    if a.only:                              # 시험 — 저장하지 않는다
        c = Client()
        for i in map(int, a.only.split(",")):
            o = c.category(cfg["cats"][i][0])
            if isinstance(o, str):
                print(i, cfg["cats"][i], "실패", o); continue
            d = digest(cfg, pats, i, *o)
            print(f"{i} {cfg['cats'][i][1]}: {d['n']}위까지 · 제목 없음 {d['nt']} · 한국 {len(d['pos'])} · 가격 {len(d['p'])} · 요청 누적 {c.req}")
            print("   ", [(r, cfg["brands"][b][0], x, d["p"].get(x, 0) / 100) for r, b, x in d["pos"]][:12])
        return 0

    st = load_state()
    if a.clear:
        st["res"] = {}
        save_state(st)
        DUMP.unlink(missing_ok=True)
        print("[세부 카테고리] 조각 비움 — 다음 회차부터 새 바퀴"); return 0

    if st.get("until") and now < datetime.datetime.fromisoformat(st["until"]):
        print(f"[세부 카테고리] 막힌 뒤 쉬는 중 — {st['until'][:16]} 까지"); return 3
    st["res"] = {k: v for k, v in st["res"].items() if int(k) < len(cfg["cats"]) and age_h(v["ts"], now) <= MAX_AGE_H}
    todo = [i for i in range(len(cfg["cats"])) if str(i) not in st["res"]]
    # 지난 회차에 실패한 것부터
    bad = st.get("fail") or {}
    todo.sort(key=lambda i: (str(i) not in bad, i))
    soft = 0
    keep_awake(True)
    try:
        c = Client()
        for i in todo[:max(0, a.n)]:
            try:
                o = c.category(cfg["cats"][i][0])
            except Blocked:
                n = st.get("blocks", 0) + 1
                st.update(blocks=n, until=(now + datetime.timedelta(hours=COOL_H[min(n, 2) - 1])).isoformat())
                save_state(st)
                print(f"[세부 카테고리] 로봇 확인 화면 — 멈춤(요청 {c.req}번째 · 연속 {n}회). {st['until'][:16]} 까지 쉰다"); return 3
            except Exception as e:
                o = f"{type(e).__name__} {str(e)[:60]}"
            if isinstance(o, str):
                bad[str(i)] = o
                soft += 1
                print(f"  {i} {cfg['cats'][i][1]} 실패 {o}")
                if soft >= SOFT_MAX:
                    print("  연달아 실패 — 이번 회차는 여기까지"); break
                continue
            soft = 0
            bad.pop(str(i), None)
            st["blocks"] = 0
            st["res"][str(i)] = {**digest(cfg, pats, i, *o), "ts": datetime.datetime.now(KST).isoformat()}
            save_state({**st, "fail": bad})                  # 중간에 꺼져도 받은 것은 남는다
        st["fail"] = bad
        st.pop("until", None)
        save_state(st)
        got, tot = len(st["res"]), len(cfg["cats"])
        print(f"[세부 카테고리] {got}/{tot} · 이번 요청 {c.req}건 · 남은 실패 {len(bad)}")
        if got < tot:
            return 1 if soft >= SOFT_MAX else 0
        DUMP.write_text(build_dump(cfg, ingest.load_json(ingest.MASTER, {"list": []}), st["res"], datetime.datetime.now(KST)),
                        encoding="utf-8", newline="\n")
        print(f"[세부 카테고리] 한 바퀴 완료 — 덤프 {DUMP}"); return 10
    finally:
        keep_awake(False)


if __name__ == "__main__":
    sys.exit(main())
