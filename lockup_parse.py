# -*- coding: utf-8 -*-
"""DART 투자설명서·증권발행실적보고서 원문(XML)에서 락업(의무보유) 정보를 뽑는다 — 네트워크 없음 · 순수 파싱 (2026-12-11).
   fetch_lockup.py 가 쓴다. 표 고르는 규칙·검증 단계는 fetch_lockup.py 머리말."""
import re, html as _html, datetime, calendar

CELL = re.compile(r"<(TD|TH|TE|TU)(\s[^>]*)?>(.*?)</\1>", re.S | re.I)
ROW = re.compile(r"<TR[^>]*>(.*?)</TR>", re.S | re.I)
TABLE = re.compile(r"<TABLE[^>]*>(.*?)</TABLE>", re.S | re.I)


def _txt(s):
    s = re.sub(r"(?i)<br\s*/?>", " ", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = _html.unescape(s.replace("&cr;", " ").replace("&nbsp;", " "))
    return re.sub(r"\s+", " ", s).strip()


def _attr(a, k):
    m = re.search(k + r'\s*=\s*"?(\d+)', a or "", re.I)
    return int(m.group(1)) if m else 1


def grid(tbody):
    """표 하나 → 2차원 격자(행 병합·열 병합 펼침). 각 칸 = (글자, 머리칸 여부)."""
    out, carry = [], {}
    for r in ROW.findall(tbody):
        row, c = [], 0
        cells = CELL.findall(r)
        k = 0
        while k < len(cells) or carry.get(c):
            if carry.get(c):
                txt, hd, left = carry[c]
                row.append((txt, hd))
                carry[c] = (txt, hd, left - 1) if left > 1 else None
                c += 1
                continue
            tag, a, inner = cells[k]; k += 1
            rs, cs = _attr(a, "ROWSPAN"), _attr(a, "COLSPAN")
            t = _txt(inner)
            for j in range(cs):
                row.append((t, tag.upper() == "TH"))
                if rs > 1:
                    carry[c] = (t, tag.upper() == "TH", rs - 1)
                c += 1
        out.append(row)
    return out


def tables(doc):
    """문서의 표들을 (직전 글자 조각, 격자) 로. 직전 조각 = 표 바로 앞 600자(제목 표 포함)."""
    res = []
    for m in TABLE.finditer(doc):
        before = _txt(doc[max(0, m.start() - 1500):m.start()])[-300:]
        res.append((before, grid(m.group(1))))
    return res


def num(s):
    s = (s or "").replace(",", "").replace("주", "").replace("%", "").strip()
    m = re.fullmatch(r"\(?(-?\d+(?:\.\d+)?)\)?", s)
    return float(m.group(1)) if m else None


PER = re.compile(r"(?:(\d+)\s*년)?\s*(?:(\d+)\s*개월)?\s*(?:(\d+)\s*일)?")


def period(s):
    """'2년' '6개월' '1년 6개월' '상장일로부터 3개월' '15일' → ('M', 개월수) 또는 ('D', 일수). 못 읽으면 None."""
    s = (s or "").replace(" ", "")
    s = re.sub(r"\(.*?\)|주\d+\)?", "", s)
    s = s.replace("상장일로부터", "").replace("예탁일로부터", "").replace("상장일부터", "").replace("상장후", "").replace("상장일이후", "")
    m = re.match(r"^(?:(\d+)년)?(?:(\d+)개월)?(?:(\d+)일)?", s)
    if not m or not any(m.groups()):
        return None
    y, mo, d = (int(x) if x else 0 for x in m.groups())
    if d and not (y or mo):
        return ("D", d)
    if d:
        return None
    return ("M", y * 12 + mo)


def plabel(p):
    if p[0] == "D":
        return f"{p[1]}일"
    y, m = divmod(p[1], 12)
    return (f"{y}년" if y else "") + (f" {m}개월" if y and m else (f"{m}개월" if m else ""))


def _hdr(g):
    """머리 행 수와 열별 머리 글자(위에서 아래로 이음). 머리 = 숫자 칸이 2개 이상인 첫 행 앞까지."""
    n = 0
    for row in g:
        if sum(1 for c, _ in row if num(c) is not None) >= 2:
            break
        n += 1
    n = min(n, 4)
    w = max(len(r) for r in g[:n]) if g[:n] else 0
    cols = []
    for c in range(w):
        seen = []
        for r in g[:n]:
            if c < len(r) and r[c][0] and (not seen or seen[-1] != r[c][0]):
                seen.append(r[c][0])
        cols.append(" ".join(seen).replace(" ", ""))
    return n, cols


def tag_raw(r):
    return "".join(c for c, _ in r[:3]).replace(" ", "")


def holder_table(doc):
    """주주별 유통제한 표 → [{gubun,name,rel,post,lock,per,raw_per}], 합계행, 표 위치 설명."""
    cands = []
    for before, g in tables(doc):
        if len(g) < 4:
            continue
        n, cols = _hdr(g)
        joined = "|".join(cols)
        if ("기간" not in joined and "매도제한" not in joined) or \
                ("매각제한" not in joined and "의무보유" not in joined and "가능여부" not in joined):
            continue
        ci = lambda pred: next((i for i, h in enumerate(cols) if pred(h)), None)
        c_per = ci(lambda h: "기간" in h and ("제한" in h or "보유" in h))
        if c_per is None:
            c_per = ci(lambda h: "매도제한" in h or h == "기간")
        c_lock = ci(lambda h: ("매각제한물량" in h or "매각제한주식" in h or "의무보유" in h and "주식수" in h or "제한물량" in h) and "주식수" in h and "기간" not in h)
        if c_lock is None:
            c_lock = ci(lambda h: ("매각제한물량" in h or "(B)" in h) and "지분율" not in h and "기간" not in h)
        c_post = ci(lambda h: "공모후" in h and "주식수" in h and "제한" not in h and "유통" not in h)
        if c_post is None:
            c_post = ci(lambda h: ("총주식수" in h or "소유주식" in h or "보유주식" in h) and "주식수" in h and "제한" not in h and "유통" not in h)
        # 2024년 무렵 양식: 매각제한 수량 칸 없이 '유통가능여부' 칸(유통제한물량/유통가능물량)만 있고, 증여가 있으면 '증여후' 칸이 최종
        c_flag = ci(lambda h: "가능여부" in h) if c_lock is None else None
        if c_flag is not None:
            c_gift = ci(lambda h: "증여후" in h and "주식수" in h)
            c_post = c_gift if c_gift is not None else c_post
            c_lock = c_post
        c_g = ci(lambda h: h.startswith("구분"))
        c_nm = ci(lambda h: "주주명" in h or "성명" in h or h == "주주")
        c_rel = ci(lambda h: "관계" in h)
        if c_g is None and c_nm is not None and c_nm + 1 < len(cols) and cols[c_nm + 1] == cols[c_nm]:
            c_g, c_nm = c_nm, c_nm + 1      # '주주명' 머리칸이 두 칸(묶음 · 이름)으로 합쳐진 양식
        if c_per is None or c_lock is None:
            continue
        rows, tot = [], None
        for r in g[n:]:
            get = lambda i: r[i][0] if i is not None and i < len(r) else ""
            gub, nm = get(c_g), get(c_nm)
            lock = num(get(c_lock))
            if c_flag is not None and "제한" not in get(c_flag) and "합계" not in tag_raw(r):
                lock = None
            tag = (gub + nm).replace(" ", "")
            if "합계" in tag or "총계" in tag:
                tot = {"post": num(get(c_post)), "lock": None if c_flag is not None else lock}
                continue
            if "소계" in tag:
                continue
            if lock is None:
                continue
            rp = get(c_per)
            parts = re.findall(r"(\d+\s*년(?:\s*\d+\s*개월)?|\d+\s*개월|\d+\s*일)\s*\(\s*([\d,]+)\s*주\s*\)", rp)
            if len(parts) >= 2 and sum(num(q) or 0 for _, q in parts) == lock:   # 한 칸에 '1년(561,800주) 2년(2,247,200주)'
                for k, (pp, q) in enumerate(parts):
                    rows.append({"gubun": gub, "name": nm, "rel": get(c_rel), "post": num(get(c_post)) if k == 0 else 0,
                                 "lock": num(q), "raw_per": pp, "per": period(pp)})
                continue
            rows.append({"gubun": gub, "name": nm, "rel": get(c_rel), "post": num(get(c_post)), "lock": lock,
                         "raw_per": rp, "per": period(rp)})
        if rows:
            cands.append({"rows": rows, "total": tot, "before": before[-80:]})
    return cands


CUM_ROW = re.compile(r"(상장(?:당)?일|(?:\d+년\s*)?(?:\d+개월)|\d+년|\d+일)")


def cum_table(doc):
    """'상장 후 (시점별) 유통가능 주식수 현황' 누적 표 → [(기간, 누적 주식수, 누적 %)] (상장일 = ('M',0))."""
    out = []
    for before, g in tables(doc):
        flat = [[c for c, _ in r] for r in g]
        lab = [r[0] if r else "" for r in flat]
        if not any("상장" in x and "유통가능" in x for x in lab):
            continue
        pts = []
        for r in flat:
            if not r or "유통가능" not in r[0]:
                continue
            x = r[0].replace(" ", "")
            if re.search(r"상장(당)?일유통가능", x):
                p = ("M", 0)
            else:
                m = re.search(r"상장후?((?:\d+년)?(?:\d+개월)?(?:\d+일)?)뒤", x)
                p = period(m.group(1)) if m else None
            vals = [num(c) for c in r[1:]]
            vals = [v for v in vals if v is not None]
            if p and len(vals) >= 2:
                pts.append((p, int(vals[0]), vals[1]))
        if len(pts) >= 3:
            out.append(pts)
    return out


def report_info(doc):
    """증권발행실적보고서 → 상장일, 기관 확약 기간별 배정 수량."""
    t = _txt(doc)
    m = re.search(r"상장일\s*\(매매개시일\)\s*(\d{4})\s*년\s*(\d{1,2})\s*월\s*(\d{1,2})\s*일", t)
    listing = datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat() if m else None
    commits = {}
    for before, g in tables(doc):
        flat = [[c for c, _ in r] for r in g]
        if not any(r and "확약" in r[0] for r in flat) or not any(r and "미확약" in r[0].replace(" ", "") for r in flat):
            continue
        for r in flat:
            if not r:
                continue
            lab = r[0].replace(" ", "")
            vals = [0.0 if c.strip() in ("-", "–", "") else num(c) for c in r[1:]]
            if len(vals) < 4 or any(v is None for v in vals):
                continue
            q = vals[-2]  # 마지막 묶음 = 합계(수량, 비중)
            if lab.startswith("미확약"):
                commits["none"] = int(q)
            elif lab.startswith("합계") or lab == "계":
                commits["total"] = int(q)
            else:
                p = period(lab.replace("확약", "").replace("이상", ""))
                if p:
                    commits[plabel(p)] = int(q)
        if commits:
            break
    return {"listing": listing, "commits": commits}


# ---------------- 날짜 ----------------
HOLI = {  # 한국거래소 휴장일(주말 제외) — 2024~2028. 정부 공휴일·대체공휴일·근로자의날·연말 휴장. 2027~28은 음력 기준 계산값 — 해마다 12월에 거래소 확정분과 대조할 것(제헌절 공휴일 재지정 같은 변경 포함).
    "2024-01-01", "2024-02-09", "2024-02-12", "2024-03-01", "2024-04-10", "2024-05-01", "2024-05-06", "2024-05-15", "2024-06-06",
    "2024-08-15", "2024-09-16", "2024-09-17", "2024-09-18", "2024-10-01", "2024-10-03", "2024-10-09", "2024-12-25", "2024-12-31",
    "2025-01-01", "2025-01-27", "2025-01-28", "2025-01-29", "2025-01-30", "2025-03-03", "2025-05-01", "2025-05-05", "2025-05-06",
    "2025-06-03", "2025-06-06", "2025-08-15", "2025-10-03", "2025-10-06", "2025-10-07", "2025-10-08", "2025-10-09", "2025-12-25", "2025-12-31",
    "2026-01-01", "2026-02-16", "2026-02-17", "2026-02-18", "2026-03-02", "2026-05-01", "2026-05-05", "2026-05-25", "2026-06-03",
    "2026-08-17", "2026-09-24", "2026-09-25", "2026-10-05", "2026-10-09", "2026-12-25", "2026-12-31",
    "2027-01-01", "2027-02-05", "2027-02-08", "2027-03-01", "2027-05-05", "2027-05-13", "2027-08-16", "2027-09-14", "2027-09-15",
    "2027-09-16", "2027-10-04", "2027-10-11", "2027-12-27", "2027-12-31",
    "2028-01-25", "2028-01-26", "2028-01-27", "2028-03-01", "2028-04-12", "2028-05-01", "2028-05-02", "2028-05-05", "2028-06-06",
    "2028-08-15", "2028-10-02", "2028-10-03", "2028-10-04", "2028-10-05", "2028-10-09", "2028-12-25", "2028-12-29",
}


def bizday(d):
    while d.weekday() >= 5 or d.isoformat() in HOLI:
        d += datetime.timedelta(days=1)
    return d


def release_date(listing, p):
    """상장일 + 기간 → 매도 가능해지는 첫 거래일. 개월은 같은 날짜(없으면 다음 달 1일), 일은 달력일."""
    L = datetime.date.fromisoformat(listing)
    if p[0] == "D":
        d = L + datetime.timedelta(days=p[1])
    else:
        y, m = divmod(L.month - 1 + p[1], 12)
        y += L.year; m += 1
        last = calendar.monthrange(y, m)[1]
        d = datetime.date(y, m, L.day) if L.day <= last else (datetime.date(y, m, last) + datetime.timedelta(days=1))
    return bizday(d)
