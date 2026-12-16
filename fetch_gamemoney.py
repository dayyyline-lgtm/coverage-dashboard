# -*- coding: utf-8 -*-
"""아이템매니아 게임머니 시세 수집 -> index.html 의  const GAMEMONEY = {...};

왜 이걸 보나 (2026-09-02 신설)
  MMORPG 의 게임머니 시세는 '게임 경제의 온도계'다. 게임머니 원화 가격이 오르면
  사려는 사람(신규·복귀 유저)이 파는 사람보다 많다는 뜻이고, 내리면 반대다.
  아이온2 실측: 7/4 890원 → 9/1 390원(-56%) — 검색은 해외에서 뛰는데 국내 경제는 식는 중.
  컴투스 신작 '제우스: 오만의 신'(8/26 출시)이 이 방식의 첫 실전 대상이다.

무엇을 받나
  ★ 2026-12-15 사이트가 통째로 개편돼(Next.js) 옛 XML 주소가 404 가 됐다. 지금은 공개 페이지 두 장을 읽는다:
      /game-info/money?gameCode=G  → 그 게임 전 서버의 어제 평균가(avgPrice · moneyMultiple)가 본문 JSON 에 들어 있다
      /game-info/rank              → 거래순위 TOP30(todayData)
    ⚠ 새 사이트의 /api/… 는 robots.txt 가 막아 두었다 — 쓰지 않는다. 그래서 **하루 한 점만** 받고 과거를 못 채운다(빠진 날은 빈다).
  (옛 경로) /_xml/gamemoney_avg.xml.php?gamecode=G&servercode=S&count=N → 일별 N일치
  price = 게임머니 multiple(100·1,000·10,000)당 원.
  ⚠ amount 는 거래량이 아니다 — **전일 대비 가격 변동액**이다(2026-09-02 확인). 시세 페이지 JS 가
    amount_type(up/down/none)에 따라 ▲▼ 아이콘 옆에 찍는 값이고, 7,630→7,790 일 때 amount=160 이었다.
    저장 필드 a 는 그래서 '등락'이지 '거래량'이 아니다. 거래량은 다른 페이지(순위정보)를 봐야 한다.

어디를 보나
  '서버전체' 옵션이 없어서 게임마다 대표 서버 몇 개를 정해 평균낸다. 리니지M 은 232서버라
  전부 받을 수 없다 — 1번 서버(데포로쥬)로 대표. 아이온2 는 '월드거래소' 가 사실상 전체 시장.
  게임코드는 /game_info/js/gamelist.js 에 박혀 있다(제우스 6027 · 아이온2 5799 · 리니지M 3449 ·
  리니지W 4763 · TL 5092). 서버가 바뀌면 그 파일에서 다시 찾는다.

주의
  · 막히거나 페이지 구조가 바뀌면 note_health 로 남긴다.
  · 값이 그대로면 파일을 건드리지 않는다 — 비교는 deepcopy 한 원본과 한다(탑툰챗 사고 재발 방지).

  python fetch_gamemoney.py            # 수집·기록
  python fetch_gamemoney.py --dry-run  # 출력만
"""
import re, json, sys, gzip, copy, datetime, socket, urllib.request

from collector_health import ua, nap, note_health, looks_blocked

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HTML = "public/index.html"
KST = datetime.timezone(datetime.timedelta(hours=9))
BASE = "https://www.itemmania.com"
DAYS = 400

# 종목 · 게임 · 대표 서버. 시세는 서버별 평균, a(등락)는 합.
# 거래량은 시세 XML 에 없다 → 아래 fetch_rank() 의 거래순위 TOP30 이 그 대용이다.
GAMES = [
    {"stock": "컴투스", "game": "제우스:오만의신", "code": 6027,
     "servers": [(24868, "아테나1"), (24869, "아테나2"), (24870, "아테나3"), (24871, "아레스1")],
     "note": "8/26 출시 MMORPG · 초기 4서버 평균"},
    {"stock": "NC", "game": "아이온2", "code": 5799,
     "servers": [(24084, "월드거래소(천족)"), (24085, "월드거래소(마족)")],
     "note": "월드거래소 = 사실상 전체 시장"},
    {"stock": "NC", "game": "리니지M", "code": 3449,
     "servers": [(14060, "데포로쥬")], "note": "232서버 중 1번 서버로 대표"},
    {"stock": "NC", "game": "리니지W", "code": 4763,
     "servers": [(18506, "군터")], "note": "196서버 중 1번 서버로 대표"},
    {"stock": "NC", "game": "TL", "code": 5092,
     "servers": [(21535, "베니")], "note": ""},
]


def _page(path):
    """공개 HTML 페이지 하나 → (Next.js 가 본문에 박아 둔 JSON 의 따옴표를 푼 글, 태그 벗긴 글)."""
    r = urllib.request.urlopen(urllib.request.Request(BASE + path, headers=ua(referer=BASE + "/", doc=True)), timeout=30)
    raw = r.read()
    if r.headers.get("Content-Encoding") == "gzip":
        raw = gzip.decompress(raw)
    h = raw.decode("utf-8", "replace")
    txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>", "", h, flags=re.S)))
    return h.replace('\\"', '"'), txt


def fetch_prices(code):
    """게임 하나의 서버별 평균가 — (날짜, {서버코드: 원}, 단위). 페이지 하나에 전 서버가 다 들어 있다."""
    u, txt = _page(f"/game-info/money?gameCode={code}")
    m = re.search(r"(\d{4})\.(\d{2})\.(\d{2}) 평균가", txt)
    if not m:
        raise RuntimeError("시세 날짜를 못 찾음(페이지 구조 변경?)")
    px, mult = {}, {}
    for sc, p, mu in re.findall(r'"serverCode":"?(\d+)"?,"serverName":"[^"]*","avgPrice":(\d+),"moneyMultiple":(\d+)', u):
        px[int(sc)], mult[int(sc)] = int(p), int(mu)
    if not px:
        raise RuntimeError("서버별 평균가를 못 찾음(페이지 구조 변경?)")
    return "-".join(m.groups()), px, mult


def fetch_rank():
    """거래순위 TOP30 (오늘). 절대 거래 건수는 안 주고 순위만 준다 — 거래량의 대용. 반환: (날짜, [(순위, 게임명)…], 어제 순위)"""
    u, _ = _page("/game-info/rank")
    m = re.search(r'"todayDate":"(\d{4}-\d\d-\d\d)","todayData":(\[.*?\])', u)
    if not m:
        raise RuntimeError("오늘 순위를 못 찾음(페이지 구조 변경?)")
    top = [(int(x["todayRank"]), x["gameName"].strip()) for x in json.loads(m.group(2)) if x.get("todayRank")]
    if len(top) < 10:
        raise RuntimeError(f"순위 {len(top)}개뿐(파싱 실패?)")
    y = re.search(r'"yesterdayData":(\[.*?\])', u)      # 같은 페이지에 어제 순위도 있다 — 어제 회차가 빠졌으면 이걸로 메운다
    try:
        prev = sorted((int(x["yesterdayRank"]), x["gameName"].strip()) for x in json.loads(y.group(1)) if x.get("yesterdayRank"))[:30]
    except Exception:
        prev = []
    return m.group(1), sorted(top), prev


def _put(html, name, obj):
    block = "const %s = %s;" % (name, json.dumps(obj, ensure_ascii=False, separators=(",", ":")))
    pat = re.compile(r"const %s\s*=\s*\{.*?\};" % re.escape(name), re.S)
    if pat.search(html):
        return pat.sub(lambda m: block, html, count=1)
    liv = re.search(r"const LIVE\s*=\s*\{.*?\};", html, re.S)
    if not liv:
        raise RuntimeError("삽입 기준(const LIVE)을 못 찾음")
    return html[:liv.end()] + "\n" + block + html[liv.end():]


def reachable(host="www.itemmania.com", port=443, timeout=5):
    """TCP 연결이 되는가 — 5초면 판가름 난다.

    2026-09-09 러너 진단(diag_probe.py)으로 확정: GitHub 러너(Microsoft AS8075 · 미국)에서는
    아이템매니아가 **TCP 연결 자체를 안 받는다**(80·443 모두 timed out). DNS 는 되고 다른 한국
    사이트(메가박스·올리브영·네이버·게임비트)는 열린다 — 아이템매니아만 클라우드 IP 대역을 통째로
    드롭하는 것이다. 헤더 문제가 아니었다(헤더 없는 curl 도 같은 결과).
    이걸 모르고 서버 12개 × 30초 타임아웃을 기다리면 회차마다 6분을 버린다. 먼저 5초로 판정한다.
    풀리면(언젠가 대역을 열어 주면) 그 회차부터 저절로 다시 받는다."""
    try:
        socket.create_connection((host, port), timeout=timeout).close()
        return True
    except OSError:
        return False


def main():
    now = datetime.datetime.now(KST)
    if not reachable():
        # 러너에서 막히는 건 확정된 사실이다. PC(kr_collect.py)가 하루 안에 채워 뒀으면 고장이 아니다 —
        # 여기서 매번 사유를 남기면 watchdog 이 날마다 '게임머니 차단'을 울려 진짜 고장이 묻힌다(2026-10-04).
        m = re.search(r'const GAMEMONEY\s*=\s*\{\s*"asOf"\s*:\s*"([^"]+)"', open(HTML, encoding="utf-8").read())
        try:
            t = datetime.datetime.strptime(m.group(1).replace("KST", "").strip(), "%Y-%m-%d %H:%M").replace(tzinfo=KST)
            fresh = (now - t).total_seconds() < 30 * 3600
        except Exception:
            fresh = False
        if fresh:
            note_health("게임머니", None)
            print(f"[게임머니] 이 IP 는 막혀 있지만 PC 수집분({m.group(1)})이 신선하다 — 건너뜀")
            return
        note_health("게임머니", "러너 IP 차단 — 아이템매니아가 TCP 연결을 안 받음(클라우드 대역 드롭 · "
                              "2026-09-09 진단). 한국 IP(kr_collect.py)에서만 수집 가능")
        print("[게임머니] 아이템매니아 TCP 연결 불가 — 이 IP 에서는 수집할 수 없다(사유 기록 후 종료)")
        sys.exit(1)
    html = open(HTML, encoding="utf-8").read()
    m = re.search(r"const GAMEMONEY = (\{.*?\});", html, re.S)
    old = {}
    if m:
        try:
            old = json.loads(m.group(1))
        except json.JSONDecodeError:
            old = {}
    # ⚠ 제자리 수정 전에 복사 — 안 그러면 끝의 '변동 없음' 비교가 자기 자신과 비교가 된다.
    prev = {it["code"]: it for it in copy.deepcopy(old.get("items") or [])}

    items, fails, ok_any = [], [], False
    for g in GAMES:
        p = prev.get(g["code"]) or {"hist": []}
        hist = {h["d"]: h for h in (p.get("hist") or [])}
        try:
            d, px, mults = fetch_prices(g["code"])
            ps = [px[sc] for sc, _ in g["servers"] if px.get(sc)]
            if not ps:
                raise RuntimeError("대표 서버 값이 없음 — 서버 코드 확인")
            mult = mults[next(sc for sc, _ in g["servers"] if px.get(sc))]
        except Exception as e:
            fails.append(f"{g['game']} {type(e).__name__} {str(e)[:50]}")
            items.append(p if p.get("hist") else {**g, "hist": []}); continue
        nap(1.0)
        ok_any = True
        avg = round(sum(ps) / len(ps))
        # 등락(a) — 새 페이지는 전일 대비를 안 준다 → 하루 전 점이 있을 때만 그 차이 × 서버 수(옛 값도 서버별 등락의 합이었다)
        y = hist.get((datetime.date.fromisoformat(d) - datetime.timedelta(days=1)).isoformat())
        hist[d] = {"d": d, "p": avg, "a": abs(avg - y["p"]) * len(ps) if y else 0, "n": len(ps)}
        hs = [hist[k] for k in sorted(hist)][-DAYS:]
        items.append({"stock": g["stock"], "game": g["game"], "code": g["code"],
                      "servers": [s for _, s in g["servers"]], "mult": mult,
                      "note": g["note"], "hist": hs})
        last = hs[-1]
        print(f"  {g['game']:12s} {last['d']} {last['p']:,}원/{mult}머니 · 등락 {last['a']:+} · {len(hs)}일치")

    if not ok_any:
        note_health("게임머니", "전부 실패: " + "; ".join(fails)[:120])
        print("[실패] 수집 0건"); sys.exit(1)
    if fails:
        print("  일부 실패:", "; ".join(fails))
        note_health("게임머니", "일부 실패: " + "; ".join(fails)[:150])
    else:
        note_health("게임머니", None)

    ranks = [x for x in copy.deepcopy(old.get("ranks") or [])]
    try:
        d, top, yd = fetch_rank()
        y = (datetime.date.fromisoformat(d) - datetime.timedelta(days=1)).isoformat()
        if len(yd) >= 10 and not any(x.get("d") == y for x in ranks):
            ranks.append({"d": y, "top": [[r, n] for r, n in yd]})
        ranks = [x for x in ranks if x.get("d") != d] + [{"d": d, "top": [[r, n] for r, n in top]}]
        ranks = sorted(ranks, key=lambda x: x["d"])[-DAYS:]
        mine = {n: r for r, n in top if n in ("제우스:오만의신", "아이온2", "리니지M", "리니지W", "리니지클래식", "TL쓰론앤리버티")}
        print(f"  거래순위 {d}: " + " · ".join(f"{n} {r}위" for n, r in mine.items()))
    except Exception as e:
        fails.append(f"거래순위 {type(e).__name__} {str(e)[:40]}")

    out = {"asOf": now.strftime("%Y-%m-%d %H:%M KST"), "src": "아이템매니아 게임머니 시세",
           "items": items, "ranks": ranks}
    if "--dry-run" in sys.argv:
        print(json.dumps(out, ensure_ascii=False)[:800]); return
    if m:
        a, b = dict(old), dict(out); a.pop("asOf", None); b.pop("asOf", None)
        if a == b:
            print("[SKIP] 변동 없음"); return
    open(HTML, "w", encoding="utf-8").write(_put(html, "GAMEMONEY", out))
    print(f"[OK] GAMEMONEY 갱신 · 게임 {len(items)}개")


if __name__ == "__main__":
    main()
