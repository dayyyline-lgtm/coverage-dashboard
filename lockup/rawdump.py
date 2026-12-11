# -*- coding: utf-8 -*-
"""개발용(일회성) — 이름 목록의 투자설명서·실적보고서 원문을 lockup/probe/raw2/ 에 gz 로 저장. 키는 출력·저장하지 않는다."""
import os, re, io, json, gzip, zipfile, sys
sys.path.insert(0, ".")
import fetch_lockup as F
clean = lambda n: re.sub(r"\[.*?\]", "", n or "").replace(" ", "")
it = json.load(open("lockup/probe/items_eq.json", encoding="utf-8"))
os.makedirs("lockup/probe/raw2", exist_ok=True)
for n in os.environ["DUMP_NAMES"].split(","):
    fs = sorted((i for i in it if i["corp_name"] == n and clean(i["report_nm"]) in ("투자설명서", "증권발행실적보고서")), key=lambda i: i["rcept_no"])
    for i in fs[-4:]:
        try:
            t = F.doc(i["rcept_no"])
        except Exception as e:
            print(n, i["rcept_no"], "실패", F._safe(e)); continue
        tag = "pros" if clean(i["report_nm"]) == "투자설명서" else "rep"
        gzip.open(f"lockup/probe/raw2/{n}_{tag}_{i['rcept_no']}.xml.gz", "wt", encoding="utf-8").write(F._safe(t))
        print(n, tag, i["rcept_no"], len(t), flush=True)
