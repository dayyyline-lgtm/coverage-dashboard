# -*- coding: utf-8 -*-
"""해외 소비재 52주 신고가 → 텔레그램 (2026-12-23 · 사용자 "해외 소비재 신고가 나는 거 다 감시해서 봇으로 보내줘")

흐름(하루 2번 · Claude 예약 작업 '해외 소비재 신고가 텔레그램'이 이끈다)
  ① 예약 작업이 request.json({"id","slot"}) 을 push → newhigh_global.yml 이 --push (장 마감 데이터 수집 · latest_<slot>.json · log.csv)
  ② 예약 작업이 종목마다 이유를 찾아 notes/<session>.json 을 push → --push (표 + 차트 발송)
  백업 cron(--backup)은 ②가 안 온 회차를 이유 없이라도 보낸다. 같은 회차는 한 번만(state.json).
  slot: asia = 일본·중국·홍콩·대만·호주·싱가포르(KST 17:38) / west = 미국·유럽·캐나다·브라질·멕시코·인도(KST 06:38)

기준: 그날 장중 고가 = 52주 최고가 · 시총 3억 달러 이상 · 본상장 · 장외(OTC) 제외 · 그 시장의 마지막 거래일 봉만.
  52주 값은 TradingView 스크리너의 high / price_52_week_high. 이미 처리한 거래일이면(휴장) 그 시장은 건너뛴다.

notes 모양: {"summary": ["…"], "order": ["TSE:7267", …], "items": {"TSE:7267": {"ko","biz","why","kr"}}}  글자 안에서는 <b>·<u> 만 쓴다.
점검: python newhigh_global/newhigh.py --dry <폴더> --slot asia   (msg.html · 차트만 만들고 안 보낸다)
"""
import argparse, collections, csv, datetime as dt, html, json, os, re, sys, time, urllib.request
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
KST = ZoneInfo("Asia/Seoul")
LCOL = ["date", "slot", "market", "ticker", "name", "cat", "industry", "close", "chg", "high", "perf1m", "mcap_eok", "ath"]
MIN_USD = 3e8

MK = {  # 시장: (한글, 시간대)
    "japan": ("일본", "Asia/Tokyo"), "china": ("중국", "Asia/Shanghai"), "hongkong": ("홍콩", "Asia/Hong_Kong"),
    "taiwan": ("대만", "Asia/Taipei"), "australia": ("호주", "Australia/Sydney"), "singapore": ("싱가포르", "Asia/Singapore"),
    "america": ("미국", "America/New_York"), "canada": ("캐나다", "America/Toronto"), "brazil": ("브라질", "America/Sao_Paulo"),
    "mexico": ("멕시코", "America/Mexico_City"), "india": ("인도", "Asia/Kolkata"), "uk": ("영국", "Europe/London"),
    "france": ("프랑스", "Europe/Paris"), "germany": ("독일", "Europe/Berlin"), "italy": ("이탈리아", "Europe/Rome"),
    "spain": ("스페인", "Europe/Madrid"), "switzerland": ("스위스", "Europe/Zurich"), "netherlands": ("네덜란드", "Europe/Amsterdam"),
    "belgium": ("벨기에", "Europe/Brussels"), "sweden": ("스웨덴", "Europe/Stockholm"), "denmark": ("덴마크", "Europe/Copenhagen"),
    "norway": ("노르웨이", "Europe/Oslo"), "finland": ("핀란드", "Europe/Helsinki"), "poland": ("폴란드", "Europe/Warsaw"),
}
ASIA = ["japan", "china", "hongkong", "taiwan", "australia", "singapore"]
SLOT = {"asia": ASIA, "west": [m for m in MK if m not in ASIA]}
SLOT_KO = {"asia": "아시아", "west": "미국·유럽"}

SECTORS = ["Consumer Non-Durables", "Consumer Durables", "Consumer Services", "Retail Trade"]
IND_EXTRA = ["Airlines", "Food Distributors"]
# 업종 분류가 기술·헬스케어 쪽이라 위 섹터로는 안 걸리는 게임·플랫폼·미용 회사
EXTRA = {
    "america": ["NASDAQ:EA", "NASDAQ:TTWO", "NYSE:RBLX", "NYSE:U", "NYSE:SE", "NASDAQ:NTES", "NASDAQ:BILI", "NASDAQ:PLTK", "NYSE:SPOT", "NASDAQ:INMD",
                "NASDAQ:ABNB", "NASDAQ:BKNG", "NASDAQ:DASH", "NYSE:UBER"],
    "japan": ["TSE:3659", "TSE:9766", "TSE:9697", "TSE:9684", "TSE:7832", "TSE:6460", "TSE:3635", "TSE:4751", "TSE:2432", "TSE:3765", "TSE:7974", "TSE:6758"],
    "hongkong": ["HKEX:700", "HKEX:9999", "HKEX:3690", "HKEX:9626", "HKEX:3888", "HKEX:9992", "HKEX:2400"],
    "france": ["EURONEXT:UBI", "EURONEXT:EL"], "netherlands": ["EURONEXT:UMG"], "sweden": ["OMXSTO:EMBRAC_B"], "poland": ["GPW:CDR"], "switzerland": ["SIX:GALD"],
}
# 업종은 소비재로 잡히지만 아닌 것: 코단(방산 통신) · 테온(야간투시경) · 버거킹 모회사 교환용 지분
DENY = {"ASX:CDA", "EURONEXT:THEON", "TSX:QSP.UN"}
CATS = [("항공", "Airlines"), ("자동차", "Motor Vehicles|Automotive|Auto Parts"), ("호텔·카지노·여행", "Hotels|Casinos|Cruise|Travel"),
        ("외식", "Restaurants"), ("미디어·엔터·게임", "Broadcast|Cable|Movies|Media|Publishing|Software|Recreational"),
        ("화장품·생활용품", "Household/Personal|Medical|Pharma|Biotech"), ("음식료·담배", "Food: |Beverages|Tobacco|Food Distributors|Agricultural"),
        ("의류·신발", "Apparel|Footwear|Textile"), ("유통", "Store|Retail|Chains|Distribution|Discount"),
        ("주택·가구", "Homebuilding|Home Furnish"), ("가전·전자", "Electronics|Appliances|Tools")]
CAT_NAMES = [k for k, _ in CATS] + ["기타 소비재"]

COL = ["name", "description", "close", "change", "high", "price_52_week_high", "High.All", "market_cap_basic",
       "fundamental_currency_code", "sector", "industry", "Perf.1M", "exchange", "is_primary", "time"]


def path(*a):
    return os.path.join(HERE, *a)


def jload(p, d):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return d


def jsave(p, o):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False, indent=1)


def state():
    return jload(path("state.json"), {"last": {}, "sent": {}, "req": ""})


def log_rows():
    if not os.path.exists(path("log.csv")):
        return []
    with open(path("log.csv"), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


# ── 수집 ─────────────────────────────────────────────
def scan(market, body):
    err = None
    for i in range(3):
        try:
            req = urllib.request.Request(f"https://scanner.tradingview.com/{market}/scan", data=json.dumps(body).encode(),
                                         headers={"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())["data"] or []
        except Exception as e:
            err = e
            time.sleep(4 * (i + 1))
    raise err


def query(market, flt=(), tickers=None, n=300):
    b = {"columns": COL, "filter": list(flt), "sort": {"sortBy": "market_cap_basic", "sortOrder": "desc"}, "range": [0, n],
         "options": {"lang": "en"}, "markets": [market]}
    if tickers:
        b["symbols"] = {"tickers": tickers}
    return [dict(zip(COL, r["d"]), id=r["s"]) for r in scan(market, b)]


def fx():
    """1달러 = 외화 얼마."""
    cur = ["KRW", "JPY", "CNY", "HKD", "TWD", "AUD", "SGD", "CAD", "BRL", "MXN", "INR", "GBP", "EUR", "CHF", "SEK", "DKK", "NOK", "PLN"]
    rows = scan("forex", {"columns": ["close"], "symbols": {"tickers": [f"FX_IDC:USD{c}" for c in cur]}, "range": [0, 50]})
    per = {r["s"][-3:]: r["d"][0] for r in rows if r["d"][0]}
    if "KRW" not in per:
        sys.exit("원/달러 환율을 못 받음")
    if set(cur) - set(per):
        print("환율 없음:", sorted(set(cur) - set(per)))
    per["USD"] = 1.0
    return per


def cat(ind):
    return next((k for k, rx in CATS if re.search(rx, ind or "")), "기타 소비재")


def collect(slot, markets=None):
    st, per, old = state(), fx(), log_rows()
    is_hi = {"left": "high", "operation": "egreater", "right": "price_52_week_high"}
    prim = {"left": "is_primary", "operation": "equal", "right": True}
    items, done, skipped, failed, nofx = [], {}, [], [], set()
    for m in markets or SLOT[slot]:
        ko, tz = MK[m]

        def day(r):
            return dt.datetime.fromtimestamp(r["time"], ZoneInfo(tz)).date().isoformat()
        try:
            last = max(day(r) for r in query(m, [prim], n=30) if r["time"])
            if st["last"].get(m, "") >= last:
                skipped.append(ko)
                continue
            rows = query(m, [{"left": "sector", "operation": "in_range", "right": SECTORS}, is_hi, prim])
            rows += query(m, [{"left": "industry", "operation": "in_range", "right": IND_EXTRA}, is_hi, prim])
            if m in EXTRA:
                rows += [r for r in query(m, tickers=EXTRA[m]) if r["high"] and r["price_52_week_high"] and r["high"] >= r["price_52_week_high"]]
        except Exception as e:
            failed.append(ko)
            print(m, "실패", repr(e)[:200])
            continue
        done[m], seen = last, set()
        for r in rows:
            c, mc = r["fundamental_currency_code"], r["market_cap_basic"]
            if r["id"] in seen or r["id"] in DENY or not mc or r["exchange"] == "OTC" or not r["time"] or day(r) != last:
                continue
            seen.add(r["id"])
            if c not in per:
                nofx.add(c)
                continue
            if mc / per[c] < MIN_USD or abs(r["change"] or 0) > 100:      # 100% 넘는 등락 = 액면병합 등 데이터 오류
                continue
            items.append({"date": last, "slot": slot, "market": m, "ticker": r["id"], "name": r["description"], "cat": cat(r["industry"]),
                          "industry": r["industry"], "close": r["close"], "chg": round(r["change"] or 0, 2), "high": r["high"],
                          "perf1m": None if r["Perf.1M"] is None else round(r["Perf.1M"], 1), "mcap_eok": round(mc / per[c] * per["KRW"] / 1e8),
                          "ath": int(bool(r["High.All"]) and r["high"] >= r["High.All"])})
        time.sleep(1)
    if nofx:
        print("환율이 없어 뺀 통화:", nofx)
    if failed and not done and not skipped:
        sys.exit("모든 시장 실패: " + ", ".join(failed))
    days = collections.defaultdict(set)          # 최근 30일 안에 몇 번째 신고가 날인지
    for r in old:
        days[r["ticker"]].add(r["date"])
    for x in items:
        lo = (dt.date.fromisoformat(x["date"]) - dt.timedelta(days=30)).isoformat()
        x["nth"] = sum(lo <= d < x["date"] for d in days[x["ticker"]]) + 1
    items.sort(key=lambda x: -x["mcap_eok"])
    now = dt.datetime.now(KST)
    out = {"session": now.strftime("%Y-%m-%d-") + slot, "slot": slot, "at": now.strftime("%Y-%m-%d %H:%M"), "markets": done,
           "skipped": skipped, "failed": failed, "krw": round(per["KRW"], 1), "items": items}
    prev = jload(path(f"latest_{slot}.json"), {})
    if not (not done and prev.get("session") == out["session"]):      # 같은 날 다시 불러도 앞서 받은 목록을 지우지 않는다
        jsave(path(f"latest_{slot}.json"), out)
    st["last"].update(done)
    jsave(path("state.json"), st)
    if items:
        new = not os.path.exists(path("log.csv"))
        with open(path("log.csv"), "a", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, LCOL, extrasaction="ignore")
            if new:
                w.writeheader()
            w.writerows(items)
    print(out["session"], len(items), "종목 · 시장", done, "· 건너뜀", skipped, "· 실패", failed)
    return out


# ── 메시지 ───────────────────────────────────────────
def esc(s):
    return re.sub(r"&lt;(/?[bu])&gt;", r"<\1>", html.escape(str(s or ""), quote=False))


def won(e):
    return f"{e / 1e4:,.1f}조" if e >= 1e4 else f"{e:,.0f}억"


def tag(x):
    first = " · 처음" if x["date"] >= "2027-01-23" else ""      # 기록이 30일 쌓이기 전엔 '처음'이라고 못 한다
    return ("사상 최고" if x["ath"] else "52주") + (first if x["nth"] == 1 else f" · {x['nth']}번째")


def table(items, notes, cap):
    th = "".join(f'<th align="{a}" valign="top">{t}</th>' for t, a in
                 [("종목", "left"), ("시장", "left"), ("등락", "right"), ("1개월", "right"), ("시총", "right"), ("신고가", "left"), ("업종", "left")])
    h = f"<table bordered><caption>{esc(cap)}</caption><tr>{th}</tr>"
    for x in items:
        n = notes.get(x["ticker"], {})
        c = [(f"<b>{esc(n.get('ko') or x['name'])}</b>", "left"), (MK[x["market"]][0], "left"), (f"{x['chg']:+.1f}%", "right"),
             ("-" if x["perf1m"] is None else f"{x['perf1m']:+.0f}%", "right"), (won(x["mcap_eok"]), "right"), (tag(x), "left"), (esc(x["cat"]), "left")]
        h += "<tr>" + "".join(f'<td align="{a}" valign="top">{v}</td>' for v, a in c) + "</tr>"
        b = [f"• {k}: {esc(n[f])}" for k, f in (("사업", "biz"), ("이유", "why"), ("국내", "kr")) if n.get(f)]
        if b:
            h += f'<tr><td colspan="7" align="left" valign="top">{"<br>".join(b)}</td></tr>'
    return h + "</table>"


def where(d):
    return SLOT_KO[d["slot"]] + ("·미국" if d["slot"] == "asia" and "america" in d["markets"] else "")


def md(s):
    return f"{int(s[5:7])}/{int(s[8:10])}"


def build(d, notes):
    nt, rank = notes.get("items", {}), {t: i for i, t in enumerate(notes.get("order", []))}
    it = sorted(d["items"], key=lambda x: (rank.get(x["ticker"], 999), x["nth"] != 1, -x["mcap_eok"]))
    when = sorted(set(d["markets"].values()))
    title = md(when[0]) + (f"~{md(when[-1])}" if len(when) > 1 else "")
    cnt = collections.Counter(MK[x["market"]][0] for x in it)
    head = [f"{len(it)}종목 (" + ", ".join(f"{k} {v}" for k, v in cnt.most_common()) + ")"] + notes.get("summary", [])
    if not nt:
        head.append("이유 리서치가 아직 없어서 목록만 먼저 보내")
    if d["failed"]:
        head.append("못 받은 시장: " + ", ".join(d["failed"]))
    parts, cur, size = [], [], 0
    for x in it:                                  # 메시지 하나가 3만 자를 넘지 않게
        s = 700 + sum(len(str(v)) for v in nt.get(x["ticker"], {}).values())
        if cur and size + s > 24000:
            parts.append(cur)
            cur, size = [], 0
        cur.append(x)
        size += s
    parts.append(cur)
    out = []
    for i, part in enumerate(parts):
        h = f"<h2>{title} 해외 소비재 신고가 · {where(d)}" + (f" ({i + 1}/{len(parts)})" if len(parts) > 1 else "") + "</h2>"
        if i == 0:
            h += "<p>" + "<br>".join("• " + esc(s) for s in head) + "</p>"
        h += table(part, nt, "52주 신고가 종목 " + ("(중요도 순)" if rank else "(시총 순)"))
        if i == len(parts) - 1:
            h += "<p>• 기준: 장중 고가가 52주 최고, 시총 3억 달러 이상<br>• n번째 = 최근 30일 안에 신고가를 낸 날 수(12/23부터 기록)</p>"
        out.append(h)
    return out


def plain(h):
    h = re.sub(r"</(?:h2|p|tr|table|caption)>|<br>", "\n", h)
    return html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"</t[dh]>", "  ", h)))[:4000]


def chart(d, png):
    import matplotlib
    matplotlib.use("Agg")
    import koreanize_matplotlib  # noqa: F401
    import matplotlib.pyplot as plt
    pal = ["#4f86c6", "#b07d2b", "#c8644b", "#5f9a80", "#a8678a", "#e09a9a", "#8a9a3c", "#6d5fa8", "#3f9a9a", "#c79a6b", "#7d8894", "#c9cdd2"]
    col, rows = dict(zip(CAT_NAMES, pal)), log_rows()
    ds = sorted({r["date"] for r in rows})[-20:]
    fig, ax = plt.subplots(figsize=(8, 4.8), dpi=180)
    if len(ds) >= 5:                              # 5거래일 쌓이면 날짜별 누적 막대로
        c, base = collections.Counter((r["date"], r["cat"]) for r in rows), [0] * len(ds)
        for k in CAT_NAMES:
            v = [c[(x, k)] for x in ds]
            if sum(v):
                ax.bar(range(len(ds)), v, bottom=base, color=col[k], label=k, width=.72, edgecolor="white", linewidth=.6)
                base = [a + b for a, b in zip(base, v)]
        ax.set_xticks(range(len(ds)), [md(x) for x in ds], fontsize=8)
        ax.legend(fontsize=8, frameon=False, loc="upper left", bbox_to_anchor=(1.0, 1.0))
        ax.set_title("해외 소비재 52주 신고가 종목 수 · 날짜별 업종", loc="left", fontsize=12, fontweight="bold")
        ax.spines[["top", "right"]].set_visible(False)
    else:
        c = collections.Counter(x["cat"] for x in d["items"]).most_common()[::-1]
        ax.barh([k for k, _ in c], [v for _, v in c], color="#b07d2b", height=.62)
        for i, (_, v) in enumerate(c):
            ax.text(v + .05, i, f"{v}", va="center", fontsize=10)
        ax.set_title(f"해외 소비재 52주 신고가 · 업종별 종목 수 ({where(d)} {len(d['items'])}종목)", loc="left", fontsize=12, fontweight="bold")
        ax.spines[["top", "right", "bottom"]].set_visible(False)
        ax.set_xticks([])
    ax.tick_params(length=0)
    fig.tight_layout()
    fig.savefig(png)


# ── 발송 ─────────────────────────────────────────────
def send(slot, backup=False, dry=None):
    d = jload(path(f"latest_{slot}.json"), None)
    if not d or not d["items"]:
        print(slot, "보낼 것 없음")
        return
    ses, st = d["session"], state()
    notes = jload(path("notes", ses + ".json"), {})
    has, was = bool(notes.get("items")), st["sent"].get(ses)
    if not dry and (was == "notes" or (not has and (was or not backup))):
        print(ses, "안 보냄 · 발송 기록", was, "· 이유", has)
        return
    msgs, png = build(d, notes), os.path.join(dry or "/tmp", "newhigh_global.png")
    chart(d, png)
    if dry:
        with open(os.path.join(dry, "msg.html"), "w", encoding="utf-8") as f:
            f.write("\n<hr>\n".join(msgs))
        print("미리보기", [len(m) for m in msgs])
        return
    import telegram_send as T
    ok = [T.send_rich(m, fallback=plain(m)) for m in msgs]
    if not ok[0]:
        sys.exit("텔레그램 전송 실패")
    ph = T.send_photos([png])
    st["sent"][ses] = "notes" if has else "plain"
    st["sent"] = dict(sorted(st["sent"].items())[-60:])
    st["lastSend"] = {"session": ses, "at": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M"), "messages": f"{sum(ok)}/{len(ok)}",
                      "chart": bool(ph), "mode": T.RICH_MODE, "items": len(d["items"])}
    jsave(path("state.json"), st)
    print(st["lastSend"])


def on_push():
    """request.json 의 id 가 새것이면 수집, 이유가 올라온 회차가 있으면 발송."""
    rq, st = jload(path("request.json"), {}), state()
    if rq.get("id") and rq["id"] != st.get("req"):
        collect(rq["slot"], rq.get("markets"))
        st = state()
        st["req"] = rq["id"]
        jsave(path("state.json"), st)
    for s in SLOT:
        send(s)


def on_backup():
    """GitHub cron 은 몇 시간씩 밀린다 → 장중에 모으지 않게 시각 창 안에서만 수집하고, 발송은 최근 18시간 안의 안 보낸 회차만."""
    now = dt.datetime.now(KST)
    s = "west" if 7 <= now.hour < 16 else "asia" if 18 <= now.hour <= 23 else None
    fresh = None
    if s and jload(path(f"latest_{s}.json"), {}).get("session") != now.strftime("%Y-%m-%d-") + s:      # 예약 작업이 아예 안 돈 날
        collect(s)
        fresh = s
    for k in SLOT:
        d = jload(path(f"latest_{k}.json"), None)
        if not d:
            continue
        age = now - dt.datetime.strptime(d["at"], "%Y-%m-%d %H:%M").replace(tzinfo=KST)
        if k == fresh or dt.timedelta(minutes=100) <= age <= dt.timedelta(hours=18):      # 100분 = 이유 리서치를 기다리는 시간
            send(k, backup=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--push", action="store_true")
    a.add_argument("--backup", action="store_true")
    a.add_argument("--dry")
    a.add_argument("--slot", choices=list(SLOT), default="asia")
    o = a.parse_args()
    if o.dry:
        send(o.slot, dry=o.dry)
    elif o.backup:
        on_backup()
    elif o.push:
        on_push()
