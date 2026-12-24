# -*- coding: utf-8 -*-
"""주간 전체 점검 — 대시보드의 모든 계열을 훑어 좋아지는 종목 10 · 나빠지는 종목 7 을 월요일 아침 텔레그램으로 (2026-12-24 신설).

사용자: "특이 트렌드가 유의미하게 뜨는 종목을 모아서 순위 매겨 10위까지" → "모든 데이터를 다 파악해줘" → "매주 보내줘".

재료
  · 트렌드 탭의 모든 계열(화면이 만드는 TREND.groups 그대로 — 헤드리스 브라우저로 페이지를 열어 꺼낸다.
    파이썬으로 다시 만들면 주입 함수 30여 개를 두 벌로 관리하게 된다)
  · 아마존 판매(KBPH · 90일 창 · 미국+일곱 나라) · 네이버 월별 검색(ISMSRCH) · 주가(LIVE) · 컨센(CONSHIST) · 수출 잠정치(TRADE_PRELIM)

판정 — 숫자가 커도 '진짜 변화'가 아닌 것을 거르는 게 핵심이다(12/23 손 점검에서 걸러낸 것들을 규칙으로):
  ① 기저    뛴 지 반년이 넘었고 그 뒤로 제자리(CJ 선적) · 지금은 평소 수준인데 작년만 꺼져 있었다(한국콜마 세종) — 둘 다 뺀다
  ② 들쭉날쭉 최근 1년에 0 인 달이 있거나 한 달만 튀었으면 뺀다(KT&G 몽골)
  ③ 계절     작년 값이 있으면 작년 같은 때와 견준다. 작년이 없는 일별 자료는 무게를 반으로(티니핑 크리스마스)
  ④ 하루     한 날이 그 주 합의 절반을 넘으면 뺀다
  ⑤ 참고 등급(채용·갤 순위·누적)·신호 안 쓰는 계열(sigIdx 밖 — 호텔 선행가 등)·경쟁사(TREND_OWNER 에 주인 없음)·여러 종목이 같이 쓰는 업종 지표는 안 쓴다
점수 = 자료 종류(수출·아마존·매출순위·동접·검색 …)마다 가장 센 신호 하나 → 센 순으로 1 · 0.55 · 0.3 배 합 − 반대 방향 합 × 0.7.
같은 종류를 여러 번 세지 않는다. 주가·목표가는 점수에 안 넣고 '걸리는 점'에만 적는다.

보내기: 월요일 데일리 레터 뒤(weekly_scan.yml). 같은 주(ISO)엔 한 번(weekly_scan_state.json — 지난주 순위도 여기 · 지우지 말 것).
  python weekly_scan.py                # 계산해서 출력만
  python weekly_scan.py --html 파일    # 보낼 메시지를 파일로
  python weekly_scan.py --send [--force]
"""
import datetime, functools, http.server, json, math, re, socket, statistics, sys, threading

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HTML, STATE = "public/index.html", "weekly_scan_state.json"
KST = datetime.timezone(datetime.timedelta(hours=9))
TOP, LOW = 10, 7
SRCH = {"리투오": "앨엔씨바이오", "리쥬란": "파마리서치", "메디큐브": "에이피알", "롬앤": "아이패밀리에스씨", "클리오": "클리오", "마녀공장": "마녀공장",
        "토니모리": "토니모리", "네오팜": "네오팜", "리들샷": "브이티", "아로마티카": "아로마티카", "비플레인": "코스리거글로벌", "TS샴푸": "TS트릴리온",
        "달바": "달바글로벌", "티니핑": "SAMG엔터", "센텔리안24": "동국제약", "에스트라": "아모레퍼시픽", "설화수": "아모레퍼시픽"}

JS = r"""() => {
  const own={}; Object.entries(TREND_STOCK).forEach(([s,gs])=>gs.forEach(g=>(own[g]=own[g]||[]).push(s)));
  const out=[];
  for(const g of Object.keys(TREND.groups)){
    const st=own[g]; if(!st) continue;
    const G=TREND.groups[g], f=nativeFreq(G), src=(G.only==="google"||!G.naver)?"google":"naver", S=G[src]||[];
    const n0=(G.months||TREND.months||[]).length, P=(src==="google"&&G.productsGoogle)||G.products||[];
    const cut=a=>{ a=(a||[]).slice(); if(G.estMask) for(let i=0;i<a.length;i++) if(G.estMask[i]) a[i]=null; while(a.length&&a[a.length-1]==null) a.pop(); return a; };
    const fm=v=>{ try{ return trendRealFmt(G,v); }catch(e){ return ""; } };
    const push=(lab,raw,o)=>{ const r=cut(raw); if(r.filter(v=>v!=null).length<3) return;
      const m=r.slice(-7).filter(v=>v!=null), l7=m.length?m.reduce((x,y)=>x+y,0)/m.length:null;
      out.push(Object.assign({g,f,lab,own:st.length===1||TREND_OWNER[g]?trendOwnerOf(g,lab,st[0]):null, shared:st.length, tier:topicTier(g), kind:topicKind(g), rank:G.rankN||0, lag:G.yoyLag||12,
        stale:n0-r.length, raw:r.slice(f==="date"?-430:f==="week"?-120:-40), last:fm(r[r.length-1]), avg:fm(l7), srch:!G.srcName}, o||{})); };
    if(G.stack){ const N=n0; push("합계",[...Array(N)].map((_,j)=>{ let t=null; S.forEach(s=>{ if(s&&s[j]!=null) t=(t||0)+s[j]; }); return t; }),{stack:1,pi:0}); continue; }
    S.forEach((a,pi)=>{ const cas=/카지노 월 공시/.test(g)&&pi===0; if(G.sigIdx&&!G.sigIdx.includes(pi)&&!cas) return;
      push(P[pi]||g,(G.rawFull&&G.rawFull[pi])||(G.rawSer&&G.rawSer[pi])||(G.rankN?a.map((_,i)=>trendReal(G,pi,i,src)):a),{pi}); });
  }
  const pre=(typeof TRADE_PRELIM!=="undefined"&&TRADE_PRELIM["화장품 전체"])||null;
  return {s:out, pre, stocks:DATA.records.map(r=>r.name), n:Object.keys(TREND.groups).length};
}"""


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def extract():
    from playwright.sync_api import sync_playwright

    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Q, directory="public"))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            try:
                b = p.chromium.launch()
            except Exception:                              # 이 PC 엔 playwright 브라우저가 없다 — 깔린 Edge·크롬으로(러너는 위에서 끝난다)
                try:
                    b = p.chromium.launch(channel="msedge")
                except Exception:
                    b = p.chromium.launch(channel="chrome")
            pg = b.new_page()
            pg.goto(f"http://127.0.0.1:{port}/index.html", wait_until="load", timeout=90000)
            pg.wait_for_timeout(1500)
            d = pg.evaluate(JS)
            b.close()
            return d
    finally:
        srv.shutdown()


def block(h, name):
    m = re.search(r"^const %s\s*=\s*([\{\[].*?[\}\]]);\s*$" % name, h, re.M | re.S)
    return json.loads(m.group(1)) if m else None


def mean(a):
    a = [v for v in a if v is not None]
    return sum(a) / len(a) if a else None


def pct(a, b):
    return (a / b - 1) * 100 if a is not None and b and b > 0 else None


def sg(v):
    if v >= 400:
        return f"{v / 100 + 1:.1f}배"
    return f"{v:+.0f}%"


def strength(v):
    """전년비 % → 0~2.2. 두 배 = 1 · 네 배 = 2 (로그). 내려간 쪽도 같은 잣대: 반토막 = −1."""
    r = max(0.05, 1 + v / 100)
    return max(-2.2, min(2.2, math.log2(r)))


def klass(g, srch):
    for k, pat in (("수출", "수출"), ("선적", "선적"), ("아마존", "아마존"), ("매출순위", "매출순위|판매순위"), ("동접", "동접"), ("앨범", "앨범판매"), ("카지노", "카지노"),
                   ("수입", "수입"), ("업계", "업계 매출"), ("시청", r"시청\("), ("틱톡", "틱톡"), ("스트리밍", "스트림|청취자|조회수"), ("극장", "극장"),
                   ("대화", "탑툰챗 대화"), ("게임경제", "게임머니|거래대금|평균시세"), ("커뮤니티", "디시"), ("리뷰", "리뷰")):
        if re.search(pat, g):
            return k
    return "검색" if srch else "기타"


def short(g, lab, k):
    if k in ("수출", "수입"):
        return re.sub(r"^KT&G 한국발 |\(240220\)|\(2403\)|\(국가별\)", "", g) + ("" if lab in g or lab == g or "국가별" not in g else f" {lab}")
    if k == "선적":
        return "미국행 배 선적"
    if k == "앨범":
        return "앨범 판매"
    if k == "카지노":
        return "카지노 매출"
    if k == "아마존":
        return re.sub(r"아마존 Top100 제품 수\((.*)\)", r"아마존 Top100 \1 제품 수", g)
    if k == "업계":
        return g.split("업계 매출 · ")[-1] + " 업계 매출"
    if k == "틱톡":
        return f"틱톡 {lab} " + ("새 홍보 영상" if "영상" in g else "새 홍보 크리에이터")
    for a, b in (("勝利の女神", "니케"), ("天堂M", "리니지M"), ("奧丁", "오딘")):
        lab = lab.replace(a, b)
    if k == "검색":
        if "국가별" in g:                                  # '아이온2 국가별' 의 '대만(출시)' → '아이온2 대만 검색'
            return f"{g.split(' 국가별')[0]} {re.sub(r'[(].*', '', lab)} 검색"
        return f"{lab}{' 러시아' if '러시아' in g else ''} 검색"
    if k == "매출순위" and "판매순위" in g:                 # '붉은사막 판매순위(PS 스토어)' 의 '한국'
        return re.sub(r" 판매순위[(](PS|Steam).*", lambda m: f" {lab} {'스팀' if m.group(1) == 'Steam' else 'PS'} 판매순위", g)
    if k == "커뮤니티":
        return f"디시 {lab} 글 수" if "글" in g else f"{g} {lab}"
    if k == "리뷰":
        return g.replace("리뷰↑", "새 리뷰")
    if k == "스트리밍":
        return ("유튜브 조회수" if "YouTube" in g else "스포티파이 청취자" if "청취자" in g else "스포티파이 재생")
    if k == "매출순위":
        mk = "구글" if "구글" in g else "애플" if "앱스토어" in g else "스팀" if "Steam" in g else "PS" if "PS" in g else ""
        return f"{lab} {mk} {'매출' if '매출순위' in g else '판매'}순위"
    if k == "동접":
        return g.replace(" 동접", "") + " 동시접속"
    return re.sub(r"\((치지직|SOOP|트위치)\)", r" \1", g) if k == "시청" else f"{g} {lab}" if lab not in g else g


# ── 계열 하나 → 신호 {w 부호 있는 세기, t 문구, drop 거른 이유} ───────────────────────────
def month_sig(x):
    r, L = x["raw"], x["lag"]
    n = len(r)
    if n < L + 3 or any(v is None for v in r[-3:]):
        return None
    s = lambda e: sum(r[e - 3:e]) if e >= 3 and all(v is not None for v in r[e - 3:e]) else None
    y1, y3 = pct(r[-1], r[-1 - L]), pct(s(n), s(n - L))
    y3p = pct(s(n - 3), s(n - 3 - L)) if n >= L + 6 else None
    if y3 is None:
        return None
    vals = [v for v in r if v is not None]
    hi = r[-1] >= max(vals)
    yr = [v or 0 for v in r[-12:]]
    if min(yr) <= 0 or max(yr) > 3.2 * (statistics.median(yr) or 1):
        return {"w": strength(y3), "drop": "달마다 들쭉날쭉"} if abs(y3) > 60 else None
    if y3 >= 20 and (y1 or 0) > 0:
        now3, ly3, med = s(n) / 3, s(n - L) / 3, statistics.median(vals[-24:])
        if not hi and n >= L + 9 and all(v is not None for v in r[-9:] + r[-9 - L:-L]):
            p6, l6 = sum(r[-9:-3]), sum(r[-9 - L:-3 - L])
            if l6 and p6 >= 1.5 * l6 and now3 <= 1.05 * p6 / 6:      # 뛴 건 반년도 더 전이고 그 뒤로 안 늘었다
                return {"w": strength(y3), "drop": "오른 지 오래고 그 뒤로 제자리"}
        if not hi and ly3 < 0.68 * med and now3 < 1.25 * med:       # 지금은 평소 수준인데 작년만 꺼졌다
            return {"w": strength(y3), "drop": "작년 값이 유독 낮았음"}
        w = strength((y3 + min(y1 or y3, 400)) / 2) + (0.35 if hi else 0) + (0.25 if y3p is not None and y3 > y3p + 10 else 0)
        return {"w": w, "t": f"{x['last']} {sg(y1)}" + (" · 최고" if hi else "")}
    if y3 < 0 and s(n - L) / 3 > 1.7 * statistics.median(vals[-24:]):
        return {"w": strength(y3), "drop": "작년이 유독 높았음"} if y3 < -40 else None
    if y3 <= -12 and (y1 if y1 is not None else 0) < -8 or (y1 is not None and y1 <= -25 and y3 < 0):
        return {"w": strength(min(y3, (y1 + y3) / 2)) - 0.1, "t": f"{x['last']} {sg(y1)}"}
    return None


def day_sig(x):
    f, r = x["f"], x["raw"]
    k = 7 if f == "date" else 1                        # 4주 = 28일 / 4칸
    a, b = mean(r[-4 * k:]), mean(r[-8 * k:-4 * k])
    last = mean(r[-k:]) if f == "date" else mean(r[-2:])
    w4 = mean(r[-5 * k:-4 * k]) if f == "date" else mean(r[-6:-4])
    if a is None or not b or last is None or not w4 or len(r) < 9 * k:
        return None
    if f == "date":
        wk = [v or 0 for v in r[-7:]]
        if sum(wk) > 0 and max(wk) > 0.5 * sum(wk):
            return {"w": 0, "drop": "하루만 튐"}
    ly = 364 if f == "date" else 52
    peak = max(mean(r[max(0, e - k):e]) or 0 for e in range(k, len(r) + 1, k))
    if max(last, w4) < 0.3 * peak:                      # 바닥에서 도는 작은 값의 %는 뉴스가 아니다
        return None
    m = pct(last, w4)
    if len(r) >= ly + 4 * k:
        y = pct(a, mean(r[-ly - 4 * k:len(r) - ly]))
        if y is None:
            return None
        if y >= 25 and m > -12:
            return {"w": strength(y) + (0.2 if m > 15 else 0), "t": f"작년보다 {sg(y)}"}
        if y <= -25 and m < 12:
            return {"w": strength(y), "t": f"작년보다 {sg(y)}"}
        return None
    q = mean(r[-13 * k:-9 * k]) if len(r) >= 13 * k else None
    if m >= 30 and (q is None or last > q):
        return {"w": 0.5 * strength(m) + (0.15 if last >= peak * 0.995 else 0), "t": f"4주 새 {sg(m)}"}
    if m <= -25 and (q is None or last < q):
        return {"w": 0.6 * strength(m), "t": f"4주 새 {sg(m)}"}
    return None


def rank_sig(x):
    """순위는 %가 뜻이 없다 → '몇 위면 얼마' 곡선(1/(순위+1)^0.84 · 컴투스 모델과 같은 모양)으로 매출 배수를 어림한다."""
    r = [v if v else None for v in x["raw"]]
    if len(r) < 32 or x["stale"] > 3:
        return None
    out = x["rank"] + 20
    q = lambda a: statistics.median([v if v is not None else out for v in a])
    now, w4 = q(r[-3:]), q(r[-31:-26])
    q3 = q(r[-90:-80]) if len(r) >= 90 else None
    est = lambda p: (2 / (p + 1)) ** 0.84
    if min(now, w4) > 30:
        return None
    big = 0.45 + 0.55 * est(min(now, w4)) ** 0.5       # 30위권 게임의 움직임은 1~5위보다 작다
    rr = est(now) / est(w4)
    lb = lambda p: "100위 밖" if p > x["rank"] else f"{p:.0f}위"
    if rr >= 1.35:
        return {"w": math.log2(rr) * big, "t": f"4주 새 {lb(w4)} → {lb(now)}"}
    if rr <= 0.7:
        return {"w": math.log2(rr) * big, "t": f"4주 새 {lb(w4)} → {lb(now)}"}
    if q3 is not None and now <= 3 and est(now) / est(q3) >= 1.5:
        return {"w": 0.7 * math.log2(est(now) / est(q3)) * big, "t": f"석 달 새 {lb(q3)} → {lb(now)}"}
    if now <= 1 and max(v or out for v in r[-14:]) <= 1:
        return {"w": 0.8, "t": "2주 넘게 1위"}
    return None


WT = {"수출": 1.0, "선적": 0.8, "아마존": 1.0, "매출순위": 1.0, "동접": 0.9, "카지노": 1.3, "앨범": 0.3, "수입": 0.8, "검색": 0.7, "업계": 0.8, "대화": 0.7}


SOFT = {"검색", "틱톡", "시청", "커뮤니티", "리뷰", "스트리밍", "기타", "게임경제"}


def signals(d, h):
    ev, dropped = {}, []

    def add(st, k, w, t, txt, pick=None):
        if st:
            ev.setdefault(st, []).append({"k": k, "w": round(w * WT.get(k, 0.4), 3), "t": t, "x": txt, "p": abs(pick if pick is not None else w)})
    best, exp = {}, {}
    for x in d["s"]:
        if x["tier"] == 3 or not x["own"] or x["stale"] > {"date": 6, "week": 3}.get(x["f"], 2) or re.search("카지노 3사|경유가|해상운임|웹툰앱|AI챗", x["g"]):
            continue
        k = klass(x["g"], x["srch"])
        if k == "수출" and x["pi"] and "국가별" not in x["g"]:       # 둘째 계열 = 전국
            continue
        if k == "선적" and x["pi"]:
            continue
        if k == "아마존" and x["pi"]:                              # 나라별 말고 합계만
            continue
        if x["f"] == "week" and k == "앨범":
            continue
        s = rank_sig(x) if x["rank"] else month_sig(x) if x["f"] == "month" else day_sig(x)
        if not s:
            if k == "수출":
                exp.setdefault(x["own"], []).append((mean(x["raw"][-3:]) or 0, 0))
            continue
        nm = short(x["g"], x["lab"], k)
        if k == "선적" and s["w"] < 0 and x["own"] in ("빙그레", "CJ제일제당", "LG생활건강", "코스맥스", "실리콘투"):
            continue                                              # 수출자 이름으로 받는 곳 — 이름이 가려지면 0 이 된다(fetch_bl.py)
        if "판매순위" in x["g"] and "매출순위" not in x["g"]:
            s["w"] *= 0.6
        if k == "수출":
            exp.setdefault(x["own"], []).append((mean(x["raw"][-3:]) or 0, s["w"] if not s.get("drop") else 0))
            s["v"] = mean(x["raw"][-3:]) or 0
        if s.get("drop"):
            if abs(s["w"]) >= 0.8:
                dropped.append((x["own"], nm, s["drop"]))
            continue
        key = (x["own"], x["g"] + (x["lab"] if k == "매출순위" else ""))
        if key not in best or abs(s["w"]) > abs(best[key][1]["w"]):
            best[key] = (x, s, k, nm)
    for (st, _), (x, s, k, nm) in best.items():
        w = s["w"]
        if k == "수출" and len(exp.get(st, [])) > 1:              # 수출 품목이 여럿이면 작은 품목 하나가 회사를 대표하지 않게 — 금액 가중 평균 7 : 고른 품목 3
            tot = sum(v for v, _ in exp[st]) or 1
            w = 0.3 * w + 0.7 * sum(v * z for v, z in exp[st]) / tot
        # 고를 땐 세기가 아니라 금액까지 본 몫으로(작은 샴푸 수출이 화장품 수출을 밀어내지 않게)
        add(st, k, w, nm, s["t"], (s["w"] * s["v"]) if "v" in s else None)
    amazon(h, add)
    # 네이버 월별 검색(3년치) — 전년비를 낼 수 있어 트렌드 탭의 석 달짜리 일별 검색보다 믿을 만하다
    S = block(h, "ISMSRCH") or {"s": {}, "months": []}
    for kw, st in SRCH.items():
        v = S["s"].get(kw)
        arr = next((a for a in v.values() if isinstance(a, list) and len(a) >= 15), None) if isinstance(v, dict) else v
        if not arr:
            continue
        s = month_sig({"raw": arr, "lag": 12, "last": "", "f": "month"})
        if s and not s.get("drop"):
            ev[st] = [e for e in ev.get(st, []) if not (e["k"] == "검색" and "러시아" not in e["t"])]
            add(st, "검색", s["w"], f"{kw} 국내 검색", s["t"].strip())
    return ev, dropped


def amazon(h, add):
    """아마존 90일 판매량(미국 + 수집일이 사흘 안인 나라) — 회사별 합. ODM 고객사(sup)는 만드는 회사 몫으로."""
    K = block(h, "KBPH")
    if not K:
        return
    d0 = datetime.date.fromisoformat(K["asOf"][:10])
    srcs = [K["b"]] + [m["b"] for m in (K.get("mk") or {}).values() if abs((datetime.date.fromisoformat(m["asOf"][:10]) - d0).days) <= 3]
    meta = {k: v for k, v in K["b"].items()}
    U = {}
    for b in srcs:
        for k, v in b.items():
            r = (v.get("rw") or [None])[0]
            if r and len(r) >= 9:
                U[k] = [x + (y or 0) for x, y in zip(U.get(k, [0] * 9), r)]
    q3 = lambda a: (sum(a[0:3]), sum(a[3:6]), sum(a[6:9]))
    T = [sum(c) for c in zip(*(q3(a) for a in U.values()))]
    my, mq = pct(T[0], T[2]), pct(T[0], T[1])
    C = {}
    for k, a in U.items():
        m = meta.get(k, {})
        for who in {m.get("co"), m.get("sup")} - {None, ""}:
            C.setdefault(who, []).append((k, m.get("ko") or k, a))
    for co, L in C.items():
        n, p, y = [sum(c) for c in zip(*(q3(a) for _, _, a in L))]
        if n < 25000 or not y or not p:
            continue
        vy, vq = pct(n, y), pct(n, p)
        lead = max(L, key=lambda z: q3(z[2])[0] - q3(z[2])[2]) if vy > 0 else min(L, key=lambda z: q3(z[2])[0] - q3(z[2])[2])
        ly = pct(q3(lead[2])[0], q3(lead[2])[2])
        rel = strength(vy) - 0.6 * strength(my)          # 시장(추적 브랜드 합)이 다 같이 크는 몫은 덜어 낸다
        t = "아마존 판매" + (f"({lead[1]} {sg(ly)})" if len(L) > 1 and ly is not None else "")
        if vy >= 25 and rel > 0.15:
            add(co, "아마존", max(0.12, rel + (0.25 if vq > mq + 10 else 0) - (0.3 if vq < mq - 25 else 0)), t, f"작년보다 {sg(vy)}")
        elif vy <= -15 or (vy < 5 and vq < mq - 30):
            add(co, "아마존", min(-0.25, strength(vy) - 0.2), t, f"작년보다 {sg(vy)}")


def score(E):
    up, dn = {}, {}
    for e in E:
        b = up if e["w"] > 0 else dn
        if e["k"] not in b or e["p"] > b[e["k"]]["p"]:
            b[e["k"]] = e
    for b, sgn in ((up, 1), (dn, -1)):                     # 게임이 여럿인 회사 — 같은 방향으로 움직인 둘째 게임을 0.4 배 더한다
        if "매출순위" in b:
            m = b["매출순위"]
            o = [e for e in E if e["k"] == "매출순위" and e["w"] * sgn > 0 and e["t"].split()[0].split("(")[0] != m["t"].split()[0].split("(")[0]]
            if o:
                z = max(o, key=lambda e: e["w"] * sgn)
                b["매출순위"] = {**m, "w": m["w"] + 0.4 * z["w"], "x": f"{m['x']}, {z['t']} {z['x']}"}
        if "수출" in b:                                   # 둘째 수출 품목이 역대 최고면 문구에만 덧붙인다(에이피알 뷰티디바이스)
            m = b["수출"]
            o = [e for e in E if e["k"] == "수출" and e["w"] * sgn > 0 and e["t"] != m["t"] and "최고" in e["x"]]
            if o:
                b["수출"] = {**m, "x": f"{m['x']}, {o[0]['t']} {o[0]['x']}"}
    U = sorted(up.values(), key=lambda e: -e["w"])
    D = sorted(dn.values(), key=lambda e: e["w"])
    W = [1, .55, .3, .15, .1]
    su = sum(e["w"] * W[min(i, 4)] for i, e in enumerate(U))
    sd = -sum(e["w"] * W[min(i, 4)] for i, e in enumerate(D))
    if all(e["k"] in SOFT for e in U):                    # 돈이 오가는 자료(수출·판매·순위·매출)가 하나도 없으면 3분의 1만
        su *= 0.35
    if all(e["k"] in SOFT for e in D):
        sd *= 0.35
    return su, sd, U, D


def notes(h):
    """주가 60거래일 · 목표가 35일 변화 — 점수엔 안 넣고 옆에 적기만."""
    out, S = {}, (block(h, "LIVE") or {}).get("stocks", {})
    for n, v in S.items():
        px = v.get("px") or []
        if len(px) > 61:
            out.setdefault(n, {})["p"] = pct(px[-1], px[-61])
    for n, a in ((block(h, "CONSHIST") or {}).get("stocks") or {}).items():
        z = a[-1]
        t = (datetime.date.fromisoformat(z["d"]) - datetime.timedelta(days=35)).isoformat()
        b = next((x for x in reversed(a) if x["d"] <= t), a[0])
        if z.get("tp") and b.get("tp"):
            out.setdefault(n, {})["tp"] = pct(z["tp"], b["tp"])
    return out


def build():
    h = open(HTML, encoding="utf-8").read()
    d = extract()
    if len(d["s"]) < 400:
        raise RuntimeError(f"계열이 {len(d['s'])}개뿐 — 화면에서 자료를 못 꺼냈다")
    ev, dropped = signals(d, h)
    N, rows = notes(h), []
    for st, E in ev.items():
        if st in d["stocks"]:
            su, sd, U, D = score(E)
            rows.append({"n": st, "su": su, "sd": sd, "U": U, "D": D, "note": N.get(st, {})})
    up = sorted((r for r in rows if r["su"] - 0.7 * r["sd"] >= 0.45), key=lambda r: -(r["su"] - 0.7 * r["sd"]))[:TOP]
    dn = sorted((r for r in rows if r["sd"] - 0.7 * r["su"] >= 0.45), key=lambda r: -(r["sd"] - 0.7 * r["su"]))[:LOW]
    names = {r["n"] for r in up + dn}
    drop = [x for x in dropped if x[0] in d["stocks"] and x[0] not in names]
    pre = None
    if d.get("pre"):
        m = max((k for k in d["pre"] if k.isdigit()), default=None)
        c = d["pre"].get(m) or {}
        if m and c.get(""):
            pre = {"m": m, "d": c.get("_d"), "ly": c.get("_ly") or {}, "c": c}
    return {"up": up, "dn": dn, "drop": drop, "nser": len(d["s"]), "ngrp": len({x['g'] for x in d["s"]}), "pre": pre, "rows": rows}


def caution(r):
    c = [f"{e['t']} {e['x']}" for e in r["D"][:1] if e["w"] <= -0.12]
    n = r["note"]
    if n.get("tp") is not None and n["tp"] <= -8:
        c.append(f"목표가 한 달 새 {n['tp']:+.0f}%")
    if n.get("p") is not None and (n["p"] >= 25 or n["p"] <= -20):
        c.append(f"주가 석 달 {n['p']:+.0f}%")
    return " · ".join(c[:2]) or "—"


def comfort(r):
    c = [f"{e['t']} {e['x']}" for e in r["U"][:1] if e["w"] >= 0.12]
    n = r["note"]
    if n.get("p") is not None and abs(n["p"]) >= 20:
        c.append(f"주가 석 달 {n['p']:+.0f}%")
    return " · ".join(c[:2]) or "—"


def message(R, prev, now):
    td = lambda s, a="left": f'<td align="{a}">{s}</td>'
    th = lambda s: f"<th>{s}</th>"
    pu = {n: i + 1 for i, n in enumerate(prev.get("up", []))}
    pd = set(prev.get("dn", []))

    def mv(i, n):
        if not pu and not pd:
            return ""
        if n in pd:
            return " (지난주 나쁨)"
        if n not in pu:
            return " (새로)"
        k = pu[n] - i
        return f" (▲{k})" if k > 0 else f" (▼{-k})" if k < 0 else ""
    what = lambda E: "<br>".join(f"{esc(e['t'])} <b>{esc(e['x'])}</b>" for e in E[:3])
    H = [f"<h2>주간 점검 {now.month}/{now.day}</h2>"]
    H.append(f"<p>대시보드 {R['nser']}개 계열을 훑은 결과입니다. 1위 <b>{esc(R['up'][0]['n'])}</b>" + (f", 2위 <b>{esc(R['up'][1]['n'])}</b>" if len(R["up"]) > 1 else "") + ".</p>" if R["up"] else "<p>이번 주는 뚜렷하게 좋아진 종목이 없습니다.</p>")
    if R["up"]:
        H.append("<h3>좋아지는 종목</h3><table bordered><tr>" + th("#") + th("종목") + th("좋아진 것") + th("걸리는 점") + "</tr>"
                 + "".join("<tr>" + td(i) + td(f"<b>{esc(r['n'])}</b>{mv(i, r['n'])}") + td(what(r["U"])) + td(esc(caution(r))) + "</tr>" for i, r in enumerate(R["up"], 1)) + "</table>")
    if R["dn"]:
        H.append("<h3>나빠지는 종목</h3><table bordered><tr>" + th("종목") + th("나빠진 것") + th("반대 신호") + "</tr>"
                 + "".join("<tr>" + td(f"<b>{esc(r['n'])}</b>" + ("" if not (pu or pd) or r["n"] in pd else " (새로)")) + td(what(r["D"])) + td(esc(comfort(r))) + "</tr>" for r in R["dn"]) + "</table>")
    P = R["pre"]
    if P and P["ly"].get(""):
        g = lambda k: pct(P["c"].get(k), P["ly"].get(k))
        z = [f"{nm} <b>{sg(g(k))}</b>" for k, nm in (("", "전체"), ("US", "미국"), ("EU9", "유럽")) if g(k) is not None]
        H.append(f"<p>화장품 수출 {int(P['m'][4:])}월 1~{P['d']}일: {' · '.join(z)}</p>")
    if R["drop"]:
        seen = []
        for st, nm, why in R["drop"]:
            if st not in [s[0] for s in seen]:
                seen.append((st, nm, why))
        H.append("<p>숫자는 컸지만 뺀 것: " + " · ".join(f"{esc(s)}({esc(n)} — {w})" for s, n, w in seen[:5]) + "</p>")
    H.append("<p><i>%는 따로 적지 않으면 작년 같은 때와 비교. 괄호는 지난주 순위와 비교. 정해진 규칙으로 고른 후보이니 투자 판단 전에 대시보드에서 확인하세요.</i></p>")
    html = "".join(H)
    plain = re.sub(r"<br>|</tr>|</p>|</h\d>", "\n", html)
    plain = re.sub(r"</t[dh]>", "  ", plain)
    plain = re.sub(r"<[^>]+>", "", plain).replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return html, plain


def main():
    now = datetime.datetime.now(KST)
    y, w, _ = now.isocalendar()
    week = f"{y}-W{w:02d}"
    try:
        st = json.load(open(STATE, encoding="utf-8"))
    except Exception:
        st = {}
    send, force = "--send" in sys.argv, "--force" in sys.argv
    if send and not force:
        if st.get("week") == week:
            print(f"{week} 는 이미 보냈다"); return 0
        if now.weekday() > 1:                          # 월·화에만 — 레터가 다른 요일에 이 스크립트를 깨워도 조용히
            print("월요일 회차가 아니다"); return 0
    R = build()
    prev = st if st.get("week") != week else st.get("prev", {})
    html, plain = message(R, prev, now)
    print(plain)
    if "--debug" in sys.argv:
        for r in sorted(R["rows"], key=lambda r: -(r["su"] - 0.7 * r["sd"])):
            print(f"{r['su'] - 0.7 * r['sd']:+.2f}", r["n"], [(e["k"], e["w"], e["t"], e["x"]) for e in r["U"] + r["D"]])
        print(R["drop"])
    if "--html" in sys.argv:
        open(sys.argv[sys.argv.index("--html") + 1], "w", encoding="utf-8").write("<meta charset=utf-8><style>table{border-collapse:collapse}td,th{border:1px solid #999;padding:4px 7px;vertical-align:top}body{font:14px sans-serif;max-width:900px}</style>" + html)
    if send:
        import telegram_send as tg
        if not tg.send_rich(html, plain[:4000]):
            print("전송 실패"); return 1
        keep = {k: prev.get(k) for k in ("week", "up", "dn")} if prev else {}
        json.dump({"week": week, "sent": now.strftime("%Y-%m-%d %H:%M KST"), "mode": tg.RICH_MODE, "up": [r["n"] for r in R["up"]], "dn": [r["n"] for r in R["dn"]], "prev": keep},
                  open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
