# -*- coding: utf-8 -*-
"""
소비재 신규상장주 락업(의무보유) 해제 일정 — DART 원문 자동 수집 · 해제 7일·3일 전 텔레그램 (2026-12-11 · → LOCKUP)

사용자(진): "ㅇㅇ 만들고 실시간으로 반영해줘" · "다섯 개 다, 대시보드로" · "데이터 오류가 없게 조심해서 수집".

출처(모두 DART OpenAPI · DART_API_KEY)
  ① 최종 [기재정정]투자설명서 — '상장 후 유통제한 및 유통가능주식수 현황' 주주별 표(주주·관계·매각제한물량·매각제한기간)
     + '상장 후 (시점별) 유통가능 주식수 현황' 누적 표(상장일·1개월 뒤·… 누적 주식수) → 검증용.
  ② 증권발행실적보고서 — 상장일(매매개시일) · 기관투자자 의무보유확약기간별 배정 수량(15일·1·3·6개월 · 표의 '합계' 열).
     · 상장주선인 의무인수분·의무취득분(추가인수분) 수량 → 투자설명서에 판본이 둘(추가 의무인수 있을 때/없을 때)일 때 고르는 기준.

해제일 = 상장일 + 기간(개월은 같은 날짜, 그 날짜가 없으면 다음 달 1일 · 일은 달력일) → 휴장이면 다음 거래일.
  (예: 매드업 상장 2026-07-01 → 3개월 2026-10-01. 휴장일 표는 lockup_parse.HOLI)

검증 단계(블록 lvl · 화면 '검증' 칸)
  A = 주주별 표의 기간별 합이 누적 표를 주 단위까지 그대로 재현 (기관 확약은 누적 표에 원래 안 들어가 따로 더한다)
  B = 누적 표가 없거나 어긋나지만, 주주별 표 행의 합 = 표의 합계 행 (어긋난 주식수는 note 에 남긴다)
  C = 그 밖(합계 행 없음·기간 못 읽은 행 있음) → 화면에 '원문 확인' 표시 · 알림에도 표시
범위: 소비재(화장품·음식료·유통·의류·게임엔터·호텔레저·미용의료기기) + 커버리지 종목. 스팩·스팩합병·이전상장 공모 없는 건 제외.

  python fetch_lockup.py                     # 최근 21일 발행공시만 훑어 새 상장 반영 → LOCKUP 갱신 → D-7·D-3 알림
  python fetch_lockup.py --backfill 20230701 # 그날부터 다시 훑기(처음 한 번 · 90일 창 · 창당 1분 남짓)
  python fetch_lockup.py --offline           # DART 안 묻고 lockup/ipos.json 으로 블록만 다시 쓰기
  python fetch_lockup.py --no-alert          # 알림 없이
⚠ 공개 저장소다. API 키·요청 주소는 출력·저장하지 않는다(_safe).
"""
import os, sys, re, io, json, time, zipfile, datetime, collections, urllib.request

import lockup_parse as LP

try:
    from collector_health import note_health
except Exception:
    def note_health(*a, **k):
        print("[health]", *a)

HTML = "public/index.html"
IDX = "lockup/ipos.json"          # 판별·파싱 결과 캐시(상장사별) + 소비재 아님/공모 아님 목록
SENT = "lockup/sent.json"         # 보낸 알림(중복 방지)
KST = datetime.timezone(datetime.timedelta(hours=9))
K = os.environ.get("DART_API_KEY", "")
LABEL = "락업해제"
BUDGET_S = int(os.environ.get("LOCKUP_BUDGET_S", "900"))

# 업종 코드(KSIC 앞자리) → 소비재 소분류. 길게 맞는 것 먼저.
KSIC = [("20423", "화장품"), ("20422", "화장품"), ("20421", "화장품"), ("5821", "게임"),
        ("5911", "엔터"), ("5912", "엔터"), ("5920", "엔터"), ("591", "엔터"), ("90", "엔터"),
        ("10", "음식료"), ("11", "음식료"), ("12", "음식료"), ("463", "음식료"), ("56", "음식료"),
        ("13", "의류"), ("14", "의류"), ("15", "의류"), ("4641", "의류"), ("4642", "의류"),
        ("47", "유통"), ("55", "호텔레저"), ("91", "호텔레저")]
# 업종 코드만으론 갈리지 않는 칸(화장품·화학 '204' · 의료기기 '27') — 투자설명서 본문 낱말 수로 가른다.
AMBIG = [("204", [("화장품", "화장품", 40)]), ("27", [("미용", "미용의료기기", 40)])]
MANUAL = {"에스팀": "엔터", "더본코리아": "음식료", "폴레드": "유통", "매드업": "광고"}   # 업종 코드가 사업과 어긋나는 곳(투자설명서 사업 개요 확인)
NOT_CONSUMER = set()


def _safe(s):
    s = str(s)
    if K:
        s = s.replace(K, "***")
    return re.sub(r"crtfc_key=[^&\s]+", "crtfc_key=***", s)


def get(path, t=40):
    u = f"https://opendart.fss.or.kr/api/{path}" + ("&" if "?" in path else "?") + f"crtfc_key={K}"
    last = None
    for i in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=t).read()
        except Exception as e:
            last = type(e).__name__
            time.sleep(2 + i * 2)
    raise RuntimeError("DART 요청 실패 " + path.split("?")[0] + " " + _safe(last))


def lst(**p):
    out, page = [], 1
    while True:
        q = "&".join(f"{k}={v}" for k, v in p.items())
        d = json.loads(get(f"list.json?{q}&page_no={page}&page_count=100"))
        st = d.get("status")
        if st == "013":       # 조회 결과 없음
            break
        if st != "000":
            raise RuntimeError("list.json " + str(st) + " " + _safe(d.get("message")))
        out += d["list"]
        if page >= int(d.get("total_page", 1)):
            break
        page += 1
        time.sleep(0.12)
    return out


def doc(rcp):
    z = zipfile.ZipFile(io.BytesIO(get(f"document.xml?rcept_no={rcp}", 120)))
    parts = []
    for n in z.namelist():
        b = z.read(n)
        for enc in ("utf-8", "cp949"):
            try:
                parts.append(b.decode(enc)); break
            except UnicodeDecodeError:
                pass
    return "\n".join(parts)


clean = lambda n: re.sub(r"\[.*?\]", "", n or "").replace(" ", "").strip()


COVER_SEC = {("게임", "개발"): "게임", ("엔터/미디어", "기획"): "엔터", ("호텔", "레져"): "호텔레저", ("소비재", "미용"): "미용의료기기"}


def coverage_names(html):
    m = re.search(r"const DATA = (\{.*?\});\n", html, re.S)
    try:
        return {r["name"]: COVER_SEC.get((r.get("sector"), r.get("sub"))) or r.get("sub") or r.get("sector")
                for r in json.loads(m.group(1))["records"]}
    except Exception:
        return {}


def sector_of(name, ind, cover, pros_text=None):
    """소비재면 소분류, 아니면 None. 업종 코드가 애매하면 pros_text 가 있어야 판정('?')."""
    if name in MANUAL:
        return MANUAL[name]
    if name in cover:
        return cover[name]
    ind = ind or ""
    for pre, s in KSIC:
        if ind.startswith(pre):
            return s
    for pre, rules in AMBIG:
        if ind.startswith(pre):
            if pros_text is None:
                return "?"
            t = LP._txt(pros_text)
            for kw, s, n in rules:
                if t.count(kw) >= n:
                    return s
            return None
    return None


# ---------------- 주체 분류 ----------------
def holder_cat(r):
    s = (r["gubun"] + " " + r["name"] + " " + r["rel"]).replace(" ", "")
    if re.search(r"최대주주|특수관계|2대주주", s):
        return "최대주주 등"
    if "우리사주" in s:
        return "우리사주"
    if re.search(r"의무인수|의무취득|추가인수|주관사의무", s) or \
            (re.search(r"상장주선인|주관회사", s) and "투자자" not in r["rel"]):   # 상장 전부터 주주인 주관사(전문투자자)는 재무적투자자
        return "상장주선인"
    if re.search(r"임원|직원|이사|임직원|등기", r["rel"].replace(" ", "")):
        return "임직원"
    if re.search(r"벤처|전문투자|FI|투자조합|조합|펀드|파트너스|인베스트|캐피탈|벤처스|신기술|사모|PE|자산운용|증권|투자|금융|은행|보험|기관", s):
        return "재무적투자자"
    return "기타 주주"


def pkey(p):
    return p[1] / 30.0 if p[0] == "D" else float(p[1])


def choose(pros, rep_text):
    """투자설명서 표 판본 고르기 + 검증 단계."""
    H = [h for h in LP.holder_table(pros) if any(r["post"] for r in h["rows"])]
    C = LP.cum_table(pros)
    t = LP._txt(rep_text)
    nU = sum(int(x.replace(",", "")) for x in re.findall(r"(?:의무인수분|의무인수\s*수량)\s*\(?\s*([\d,]{3,})\s*주", t)[:1])
    nX = sum(int(x.replace(",", "")) for x in re.findall(r"(?:의무취득분|추가인수분|추가\s*의무인수분?)\s*\(?\s*([\d,]{3,})\s*주", t)[:1])

    def summary(h):
        tot = h["total"] or {}
        rows = [r for r in h["rows"] if r["lock"] > 0]
        post = tot.get("post") or sum(r["post"] or 0 for r in h["rows"])
        lock = sum(r["lock"] for r in rows)
        bad = [r["raw_per"] for r in rows if not r["per"]]
        under = sum(r["lock"] for r in rows if holder_cat(r) == "상장주선인")
        return dict(h=h, rows=rows, post=int(post), lock=int(lock), sum_ok=(tot.get("lock") is not None and int(tot["lock"]) == int(lock)),
                    bad=bad, under=int(under))

    S = [summary(h) for h in H]
    S = [s for s in S if s["post"] > 0]
    if not S:
        return None

    def cum_match(s):
        best = None
        for c in C:
            if c[-1][1] != s["post"]:
                continue
            diffs = []
            for p, q, _ in c:
                exp = s["post"] - s["lock"] + sum(r["lock"] for r in s["rows"] if r["per"] and pkey(r["per"]) <= pkey(p))
                if int(exp) != q:
                    diffs.append((LP.plabel(p) if p[1] else "상장일", q, int(exp)))
            if best is None or len(diffs) < len(best):
                best = diffs
        return best          # None = 같은 총주식수의 누적 표 없음 · [] = 완전 일치

    for s in S:
        s["cum"] = cum_match(s)
    pool = [s for s in S if s["cum"] == []] or [s for s in S if s["sum_ok"]] or S
    # 판본이 여럿이면(추가 의무인수 있을 때/없을 때) — 실적보고서의 의무인수·의무취득 수량과 같은 판본
    if len({(s["post"], s["lock"]) for s in pool}) > 1:
        want = nU + nX
        hit = [s for s in pool if want and s["under"] == want] or [s for s in pool if nX and s["post"] == min(x["post"] for x in pool) + nX]
        pool = hit or pool
        multi = not hit
    else:
        multi = False
    s = pool[0]
    if s["cum"] == [] and not s["bad"]:
        lvl, note = "A", ""
    elif s["sum_ok"] and not s["bad"]:
        lvl = "B"
        note = ("누적 표와 어긋남: " + ", ".join(f"{a} 표 {q:,} · 계산 {e:,}" for a, q, e in s["cum"][:3])) if s["cum"] else "누적 표 없음 · 합계 행 대조"
    else:
        lvl = "C"
        note = "기간 못 읽은 행 " + str(len(s["bad"])) if s["bad"] else (
            "합계 행과 안 맞음" if (s["h"]["total"] or {}).get("lock") is not None else "제한 물량 합계 행 없음 · 누적 표와도 못 맞춤")
    if multi:
        lvl = "C" if lvl == "A" else lvl
        note = (note + " · " if note else "") + "표 판본 여럿(추가 의무인수 여부 불확실)"
    return s, lvl, note


def build_company(meta, pros, rep):
    info = LP.report_info(rep)
    ch = choose(pros, rep)
    if not ch:
        return None
    s, lvl, note = ch
    listing = info["listing"]
    if not listing:
        return None
    total = s["post"]
    R = collections.defaultdict(lambda: collections.Counter())
    for r in s["rows"]:
        if r["per"] and r["per"][1] > 0:
            R[r["per"]][holder_cat(r)] += int(r["lock"])
    for lab, q in info["commits"].items():
        if lab in ("none", "total") or not q:
            continue
        p = LP.period(lab)
        if p:
            R[p]["공모 기관확약"] += int(q)
    rounds = []
    for p in sorted(R, key=pkey):
        by = {k: v for k, v in R[p].items() if v}
        q = sum(by.values())
        if not q:
            continue
        rounds.append({"d": LP.release_date(listing, p).isoformat(), "per": LP.plabel(p), "qty": q,
                       "pct": round(q / total * 100, 2), "by": by})
    float0 = total - s["lock"] - sum(v for k, v in info["commits"].items() if k not in ("none", "total"))
    return {"co": meta["name"], "code": meta.get("stock") or "", "mkt": {"Y": "코스피", "K": "코스닥"}.get(meta.get("cls"), meta.get("cls")),
            "sec": meta["sec"], "listing": listing, "total": total, "float0": float0, "lvl": lvl, "note": note,
            "pros": meta["pros"], "rep": meta["rep"], "rounds": rounds}


# ---------------- 수집 ----------------
def scan(bgn, end):
    """[bgn, end] 발행공시(C) 목록 — 90일 창."""
    out = []
    a = datetime.datetime.strptime(bgn, "%Y%m%d").date()
    z = datetime.datetime.strptime(end, "%Y%m%d").date()
    while a <= z:
        b = min(z, a + datetime.timedelta(days=89))
        out += lst(bgn_de=a.strftime("%Y%m%d"), end_de=b.strftime("%Y%m%d"), pblntf_ty="C")
        a = b + datetime.timedelta(days=1)
    return out


def corp_filings(cc, until):
    b = (datetime.datetime.strptime(until, "%Y%m%d") - datetime.timedelta(days=200)).strftime("%Y%m%d")
    return lst(corp_code=cc, bgn_de=b, end_de=until, pblntf_ty="C")


def refresh(idx, items, cover, t0):
    by = collections.defaultdict(list)
    for i in items:
        by[i["corp_code"]].append(i)
    done = 0
    # 새 상장이 먼저(다가오는 해제가 급하다) — 시간 예산이 끝나도 최근 것부터 채워진다
    for cc, its in sorted(by.items(), key=lambda kv: -int(max(i["rcept_no"] for i in kv[1]))):
        nm = its[0]["corp_name"]
        names = [clean(i["report_nm"]) for i in its]
        if "증권발행실적보고서" not in names or not any(n == "투자설명서" for n in names):
            continue
        if "스팩" in nm or "기업인수목적" in nm:
            continue
        rep = max((i for i in its if clean(i["report_nm"]) == "증권발행실적보고서"), key=lambda x: x["rcept_no"])["rcept_no"]
        old = idx["cos"].get(cc) or idx["skip"].get(cc)
        if old and old.get("rep") == rep:
            continue
        if cc in idx["skip"] and idx["skip"][cc]["why"].startswith("소비재 아님"):
            continue                    # 업종으로 뺀 회사 — 회사채를 또 내도 다시 볼 필요 없음
        if cc in idx["cos"] and idx["cos"][cc]["listing"] < f"{rep[:4]}-{rep[4:6]}-{rep[6:8]}":
            continue                    # 이미 상장한 회사의 뒤 발행(유상증자 등) — 상장 공모가 아님
        if time.time() - t0 > BUDGET_S:
            print("  시간 예산 끝 — 나머지는 다음 회차"); break
        # 투자설명서는 실적보고서보다 앞 — 같은 목록에 없으면 회사 목록에서 찾는다
        allf = its if any(clean(i["report_nm"]) == "투자설명서" and i["rcept_no"] < rep for i in its) else corp_filings(cc, rep[:8])
        pr = [i for i in allf if clean(i["report_nm"]) == "투자설명서" and i["rcept_no"] < rep]
        if not pr:
            continue
        pros_rcp = max(pr, key=lambda x: x["rcept_no"])["rcept_no"]
        eq = lambda L: any(clean(i["report_nm"]).startswith("증권신고서(지분증권)") for i in L)
        if not eq(allf) and not eq(corp_filings(cc, rep[:8]) if allf is its else []):
            idx["skip"][cc] = {"name": nm, "rep": rep, "why": "지분증권 신고서 없음(회사채 등)"}
            continue
        c = json.loads(get(f"company.json?corp_code={cc}"))
        meta = {"name": c.get("stock_name") or nm, "stock": c.get("stock_code"), "cls": c.get("corp_cls"), "ind": c.get("induty_code"),
                "pros": pros_rcp, "rep": rep}
        sec = sector_of(meta["name"], meta["ind"], cover)
        if sec is None:
            idx["skip"][cc] = {"name": meta["name"], "rep": rep, "why": "소비재 아님 " + str(meta["ind"])}
            continue
        pros = doc(pros_rcp)
        if sec == "?":
            sec = sector_of(meta["name"], meta["ind"], cover, pros)
            if sec is None:
                idx["skip"][cc] = {"name": meta["name"], "rep": rep, "why": "소비재 아님(본문 낱말) " + str(meta["ind"])}
                continue
        if "유통가능" not in pros or not LP.holder_table(pros):
            idx["skip"][cc] = {"name": meta["name"], "rep": rep, "why": "상장 공모 아님(유통제한 표 없음)"}
            continue
        meta["sec"] = sec
        r = doc(rep)
        co = build_company(meta, pros, r)
        if not co:
            idx["skip"][cc] = {"name": meta["name"], "rep": rep, "why": "표·상장일 못 읽음 — 원문 확인"}
            continue
        idx["cos"][cc] = co
        idx["skip"].pop(cc, None)
        done += 1
        print(f"  + {co['co']}({co['sec']}) 상장 {co['listing']} 검증 {co['lvl']} {co['note']} · 회차 {len(co['rounds'])}")
        time.sleep(0.3)
    return done


# ---------------- 블록 ----------------
def _put(html, obj):
    block = "const LOCKUP = %s;" % json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    pat = re.compile(r"const LOCKUP\s*=\s*\{.*?\};(?=\n)", re.S)
    if pat.search(html):
        return pat.sub(lambda m: block, html, count=1)
    anchor = re.search(r"const DART_EVENTS\s*=\s*\[.*?\];(?=\n)", html, re.S)
    if not anchor:
        raise RuntimeError("LOCKUP 삽입 기준(const DART_EVENTS)을 못 찾음")
    return html[:anchor.end()] + "\n" + block + html[anchor.end():]


def block(idx, today):
    keep = (today - datetime.timedelta(days=45)).isoformat()
    cos = [c for c in idx["cos"].values() if any(r["d"] >= keep for r in c["rounds"])]
    cos.sort(key=lambda c: c["listing"], reverse=True)
    return {"asOf": datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"), "src": "DART 투자설명서 · 증권발행실적보고서",
            "since": idx.get("since"), "cos": cos}


# ---------------- 알림 ----------------
def alerts(blk, today, dry):
    try:
        sent = json.load(open(SENT, encoding="utf-8"))
    except Exception:
        sent = {}
    due = collections.defaultdict(list)
    for c in blk["cos"]:
        for r in c["rounds"]:
            n = (datetime.date.fromisoformat(r["d"]) - today).days
            if n < 0 or n > 7:
                continue
            k = f"{c['code'] or c['co']}|{r['d']}"
            tag = "3" if n <= 3 else "7"
            if tag in sent.get(k, []):
                continue
            due[r["d"]].append((c, r, n, k, tag))
    if not due:
        print("  알림 없음"); return
    dow = "월화수목금토일"
    lines = []
    for d in sorted(due):
        dd = datetime.date.fromisoformat(d)
        n = (dd - today).days
        lines.append(f"<b>🔓 락업 해제 D-{n} · {dd.month}/{dd.day}({dow[dd.weekday()]})</b>")
        for c, r, _, _, _ in sorted(due[d], key=lambda x: -x[1]["qty"]):
            by = " · ".join(f"{k} {v:,}" for k, v in sorted(r["by"].items(), key=lambda x: -x[1]))
            chk = "" if c["lvl"] == "A" else (" (합계 대조)" if c["lvl"] == "B" else " ⚠원문 확인")
            lines.append(f"{c['co']} {r['per']} — {r['qty']:,}주 · 상장주식의 {r['pct']:.1f}%{chk}\n  {by}"
                         f"\n  <a href=\"https://dart.fss.or.kr/dsaf001/main.do?rcpNo={c['pros']}\">투자설명서</a>")
        lines.append("")
    text = "\n".join(lines).strip()
    print(text)
    if dry:
        print("  (알림 보내지 않음)"); return
    import telegram_send
    if not telegram_send.configured():
        print("  텔레그램 설정 없음 — 보내지 않음"); return
    telegram_send.send(text, parse_mode="HTML")
    for d in due:
        for c, r, n, k, tag in due[d]:
            sent.setdefault(k, [])
            for t in (["7", "3"] if tag == "3" else ["7"]):
                if t not in sent[k]:
                    sent[k].append(t)
    cut = (today - datetime.timedelta(days=60)).isoformat()
    sent = {k: v for k, v in sent.items() if k.split("|")[-1] >= cut}
    json.dump(sent, open(SENT, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)


def main():
    t0 = time.time()
    today = datetime.datetime.now(KST).date()
    os.makedirs("lockup", exist_ok=True)
    try:
        idx = json.load(open(IDX, encoding="utf-8"))
    except Exception:
        idx = {"since": None, "cos": {}, "skip": {}}
    html = open(HTML, encoding="utf-8").read()
    if "--offline" not in sys.argv:
        if not K:
            note_health(LABEL, "DART_API_KEY 없음"); sys.exit(1)
        cover = coverage_names(html)
        if "--backfill" in sys.argv:
            bgn = sys.argv[sys.argv.index("--backfill") + 1]
            idx["since"] = min(filter(None, [idx.get("since"), bgn]))
        else:
            bgn = (today - datetime.timedelta(days=21)).strftime("%Y%m%d")
        if "--items" in sys.argv:      # 개발용: 이미 받아 둔 목록 + 그 앞 구간만 새로 받기
            items = json.load(open(sys.argv[sys.argv.index("--items") + 1], encoding="utf-8"))
            first = min(i["rcept_dt"] for i in items)
            if bgn < first:
                items += scan(bgn, (datetime.datetime.strptime(first, "%Y%m%d") - datetime.timedelta(days=1)).strftime("%Y%m%d"))
        else:
            items = scan(bgn, today.strftime("%Y%m%d"))
        print(f"[{LABEL}] 발행공시 {len(items)}건 ({bgn}~)")
        if os.environ.get("LOCKUP_DUMP_ITEMS"):   # 개발용: 되채우기를 이어 돌릴 때 목록을 다시 받지 않게(필요한 보고서만)
            keep = ("투자설명서", "증권발행실적보고서", "증권신고서(지분증권)")
            json.dump([i for i in items if clean(i["report_nm"]).startswith(keep)],
                      open(os.environ["LOCKUP_DUMP_ITEMS"], "w", encoding="utf-8"), ensure_ascii=False)
        n = refresh(idx, items, cover, t0)
        print(f"[{LABEL}] 새로 반영 {n}곳 · 보유 {len(idx['cos'])}곳 · 제외 {len(idx['skip'])}곳")
        json.dump(idx, open(IDX, "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)
    blk = block(idx, today)
    old = re.search(r"const LOCKUP\s*=\s*(\{.*?\});\n", html, re.S)
    oldb = json.loads(old.group(1)) if old else {}
    same = {k: v for k, v in oldb.items() if k != "asOf"} == {k: v for k, v in blk.items() if k != "asOf"}
    if same and (oldb.get("asOf") or "")[:10] == blk["asOf"][:10]:
        print(f"[{LABEL}] 바뀐 것 없음 — 파일 그대로")
    else:
        if "--dry-run" not in sys.argv:
            open(HTML, "w", encoding="utf-8").write(_put(html, blk))
        print(f"[{LABEL}] LOCKUP 갱신 · 종목 {len(blk['cos'])}")
    alerts(blk, today, dry=("--no-alert" in sys.argv or "--dry-run" in sys.argv))
    note_health(LABEL, None)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        note_health(LABEL, "실패: " + _safe(e)[:200])
        print("ERROR", _safe(e))
        sys.exit(1)
