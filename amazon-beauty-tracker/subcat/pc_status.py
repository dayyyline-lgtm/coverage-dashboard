# -*- coding: utf-8 -*-
"""아마존 대체 수집(PC) 상태 점검 — 아침 크롬 회차가 아마존 대신 부른다 (2026-12-22).

Claude in Chrome 이 아마존 전 도메인을 막은 뒤(2026-12-06~) 아마존은 PC 두 길로만 들어온다(루트 CLAUDE.md 맨 위):
  AMZL  = PC 트래커 history.csv → amazon_trk_fill.yml 의 lists.py --from-trk  (days.csv read 칸 'trk')
  AMZSUB = KrCollect 가 부르는 subcat/collect.py  (pc_progress.json · 한 바퀴 끝나면 subcat/days.csv 한 줄)
크롬 차단은 우회하지 않는다 — 대신 이 두 길이 살아 있는지 보고, 죽었으면 어디를 봐야 하는지 적는다.

  python3 amazon-beauty-tracker/subcat/pc_status.py     # 보고 줄 · 종료코드 0 정상 / 1 손봐야 함
"""
import csv
import datetime as dt
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
DATA = HERE.parent / "data"
KST = dt.timezone(dt.timedelta(hours=9))
FRESH_H = 96          # 신선도 한도(셋 다 · CLAUDE.md)
PROG_H = 30           # pc_progress.json 이 이보다 오래 안 바뀌면 KrCollect 가 안 도는 것(하루 3조각)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def hours_since(t, now):
    return (now - t).total_seconds() / 3600


def main():
    now = dt.datetime.now(KST)
    bad = []
    out = []

    # AMZL — 7개국 Top100 (트래커로 채움)
    rows = list(csv.DictReader(open(DATA / "lists" / "days.csv", encoding="utf-8")))
    trk = [r for r in rows if r.get("read") == "trk"]
    if trk:
        last = max(r["date"] for r in trk)
        mk = [r for r in trk if r["date"] == last]
        ok = sum(r["status"] == "ok" for r in mk)
        age = hours_since(dt.datetime.fromisoformat(last + "T07:00").replace(tzinfo=KST), now)
        kpos = " ".join(f"{r['market']}{r['kpos']}" for r in mk)
        out.append(f"[AMZL·트래커] 마지막 {last} · {len(mk)}개국(ok {ok}) · 한국 자리 {kpos}")
        if age > FRESH_H:
            bad.append(f"AMZL 트래커 값이 {age:.0f}시간째 없음 — PC 트래커(AmazonBeautyTracker 05:15) 또는 amazon_trk_fill.yml 확인")
    else:
        bad.append("AMZL 트래커 값이 한 번도 없음")

    # AMZSUB — 미국 세부 카테고리 (PC collect.py)
    srows = list(csv.DictReader(open(DATA / "subcat" / "days.csv", encoding="utf-8")))
    lap = max((r["date"] for r in srows if r.get("partial") == "0"), default=None)
    try:
        p = json.load(open(DATA / "subcat" / "pc_progress.json", encoding="utf-8"))
    except Exception:
        p = {}
    line = f"[AMZSUB·PC] 마지막 한 바퀴 {lap or '없음'}"
    if p:
        at = dt.datetime.fromisoformat(p["at"])
        line += f" · 지금 {p.get('got')}/{p.get('tot')}(마지막 조각 {at:%m/%d %H:%M})"
        if p.get("until"):
            line += f" · 쉬는 중 ~{p['until']}"
        if p.get("blocks"):
            line += f" · 로봇 확인 {p['blocks']}"
        if hours_since(at, now) > PROG_H and not p.get("until"):
            bad.append(f"AMZSUB PC 수집이 {hours_since(at, now):.0f}시간째 안 돎 — PC 의 KrCollect 작업 확인")
        # rc 10 = 한 바퀴를 막 끝냄(정상) · 3 = 로봇 확인으로 쉬는 중(정상 · 다시 돌리지 않는다) · 1 = 오류
        if p.get("rc") not in (0, 3, 10, None):
            bad.append(f"AMZSUB PC 수집 rc={p.get('rc')} · {p.get('why', '')[:80]}")
    else:
        bad.append("pc_progress.json 이 없음")
    out.append(line)
    if lap:
        age = hours_since(dt.datetime.fromisoformat(lap + "T20:00").replace(tzinfo=KST), now)
        if age > FRESH_H and not (p and p.get("until")):
            bad.append(f"AMZSUB 마지막 한 바퀴가 {age:.0f}시간 전 — 이틀에 한 바퀴라 96시간을 넘으면 늦은 것")

    for l in out:
        print(l)
    for b in bad:
        print("⚠ " + b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
