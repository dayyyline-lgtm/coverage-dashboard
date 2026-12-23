"""한국 IP 에서만 되는 수집기를 **이 PC 에서** 돌려 push 한다 (2026-09-09).

왜 이게 필요한가 — 러너 진단(diag_probe.py · diag/net_probe.json)으로 확정된 사실:
  GitHub 러너(Microsoft AS8075 · 미국)에서는 아이템매니아가 TCP 연결 자체를 안 받는다.
  DNS 는 되고 다른 한국 사이트는 다 열리는데 아이템매니아만 클라우드 대역을 드롭한다.
  헤더·재시도로는 절대 안 풀린다. 한국 가정용 IP(이 PC)에서는 0.1초에 200 이다.
  올리브영은 러너에서도 대체로 되지만(간헐 403) 여기서는 100% 라 같이 돌린다.

어떻게 push 하나 — CLAUDE.md 의 '합치지 말고 다시 주입' 규칙 그대로.
  수집기는 index.html 을 읽어 자기 블록만 바꿔 넣으므로, **원격 최신을 받은 뒤 수집하면 그게 곧 재주입**이다.
  push 가 밀리면(봇이 그 사이 커밋) 원격 최신을 다시 받고 재수집한다 — 수집이 4초라 재주입보다 단순하다.
  ⚠ 안전장치: 작업트리에 미커밋 변경이 있거나 push 안 된 로컬 커밋이 있으면 손대지 않고 끝낸다.
    (사람이 이 PC 에서 작업 중일 수 있다. `reset --hard` 는 그 둘이 없을 때만 실행된다.)

작업 스케줄러: kr_collect.bat 를 하루 1~2회(예: 08:30 · 13:30). 놓친 실행 보완 옵션을 켤 것.
  PC 가 꺼져 있던 날은 그날 데이터가 없다 — 러너 쪽 시도(events/refresh)는 그대로 두므로
  아이템매니아가 대역을 열어 주는 날엔 그쪽이 저절로 이어받는다.
"""
import datetime, glob, json, os, re, subprocess, sys, time

os.chdir(os.path.dirname(os.path.abspath(__file__)))
KST = datetime.timezone(datetime.timedelta(hours=9))
# 극장가(KOBIS) 추가(2026-10-04) — 러너에선 KOBIS 가 자주 timed out 인데 이 PC 에선 0.2초다.
#   주말엔 러너 회차가 12·20시 둘뿐이라 한 번 막히면 그날 예매·일별이 통째로 빈다(10/4 실제로 그랬다).
#   인자 없이 부르면 KOBIS 예매·일별만 받는다(좌석 --seats 는 boxseats.yml 몫).
COLLECTORS = [("게임머니", "fetch_gamemoney.py"), ("올리브영", "fetch_beauty.py"),
              ("극장가(KOBIS)", "fetch_boxoffice.py"),
              ("다이소몰", "fetch_daiso.py"),
              # 2026-12-23 — 통계청(kosis.kr)은 러너에서 접속이 끊기고, 서울 열린데이터 파일은 러너에서 5분 넘게 걸린다(이 PC 3초 · 25초).
              #   셋 다 새 자료가 나올 때가 된 날에만 요청한다(평소엔 요청 0).
              ("KOSIS 온라인쇼핑", "fetch_kosis.py"), ("서울 상권 추정매출", "fetch_seoul.py"),
              ("유럽 운송비", "fetch_freight.py --if-kcci-due")]

# 아마존 미국 세부 카테고리(2026-12-16 · 크롬 확장이 아마존을 막아 여기로 옮김) — 조각 수집이라 커밋 흐름이 따로다(subcat()).
SUB = "amazon-beauty-tracker/subcat/"
SUB_DATA = "amazon-beauty-tracker/data/subcat"
SUB_NAME = "아마존 세부 카테고리(PC)"
MINE = ("한국 IP 수집", "아마존 세부 카테고리")      # 이 스크립트가 만든 커밋의 머리말 — 못 올리고 남았으면 버려도 된다


def git(*a):
    return subprocess.run(["git", *a], capture_output=True, text=True, encoding="utf-8", errors="replace")


def quiet_slot():
    """곧 봇 배포가 따라오는 시간대인가 — 맞으면 배포 생략 표시를 단다(Pages 빌드 월 500)."""
    t = datetime.datetime.now(KST)
    return t.hour >= 7 and (t.weekday() < 5 or t.hour < 20)


def tracker_python():
    """curl_cffi 가 깔린 파이썬 — 같은 PC 의 트래커 클론(.venv)을 빌려 쓴다. 없으면 None.
       트래커 폴더는 작업 스케줄러 AmazonBeautyTracker 의 실행 파일 경로에서 찾고, 안 되면 이 폴더 옆을 본다."""
    cand = [sys.executable]
    try:
        x = subprocess.run(["schtasks", "/query", "/tn", "AmazonBeautyTracker", "/xml"], capture_output=True).stdout
        x = x.decode("utf-16" if x[:2] in (b"\xff\xfe", b"\xfe\xff") else "mbcs", "replace")
        for d in re.findall(r"<(?:Command|WorkingDirectory)>\s*\"?([^<\"]+)", x):
            d = d if os.path.isdir(d) else os.path.dirname(d)
            cand.append(os.path.join(d, ".venv", "Scripts", "python.exe"))
    except Exception:
        pass
    cand += sorted(glob.glob("../*/amazon-beauty-tracker/.venv/Scripts/python.exe"))
    for py in cand:
        try:
            if subprocess.run([py, "-c", "import curl_cffi, bs4"], capture_output=True).returncode == 0:
                return os.path.abspath(py)
        except OSError:
            continue
    return None


def subcat():
    """세부 카테고리 한 조각(26개)을 받고, 155개가 다 차면 저장·블록 갱신·push 까지. 막히면 collect.py 가 스스로 쉰다."""
    from collector_health import note_health
    now = datetime.datetime.now(KST)
    if now.hour < 8:
        print("[세부 카테고리] 새벽엔 트래커가 아마존을 쓰는 중 — 생략"); return
    if now.hour < 12:
        # 트래커(05:15~)가 아직 안 끝났으면 같은 IP 로 겹쳐 부르지 않는다
        log = git("log", "origin/main", "--since=12 hours ago", "--format=%s").stdout
        if f"data: amazon beauty bestsellers {now:%Y-%m-%d}" not in log:
            print("[세부 카테고리] 오늘 트래커 커밋이 아직 없다 — 겹치지 않게 생략"); return
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    py = tracker_python()
    if not py:
        rc, why = 1, "curl_cffi 가 깔린 파이썬을 못 찾음(트래커 .venv 확인)"
    else:
        try:
            r = subprocess.run([py, "-u", SUB + "collect.py"], env=env, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=40 * 60)
            print(r.stdout, r.stderr[-1500:])
            rc, why = r.returncode, (r.stdout.strip().splitlines() or r.stderr.strip().splitlines() or ["출력 없음"])[-1][:180]
        except subprocess.TimeoutExpired:
            rc, why = 1, "40분 초과로 끊음"
    for attempt in range(1, 6):
        git("fetch", "origin", "main")
        git("reset", "--hard", "origin/main")
        msg = None
        if rc == 10:
            g = subprocess.run([py, SUB + "ingest.py", ".cache/subcat_dump.txt"], env=env, capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
            print(g.stdout, g.stderr[-1500:])
            if g.returncode == 0:
                note_health(SUB_NAME, None)
                msg = f"아마존 세부 카테고리 {now:%Y-%m-%d} · PC 수집 한 바퀴"
            else:
                note_health(SUB_NAME, "덤프 저장 실패: " + " / ".join((g.stdout + g.stderr).strip().splitlines()[-2:])[:170])
        elif rc in (1, 3):
            note_health(SUB_NAME, why)
        else:
            note_health(SUB_NAME, None)
        try:                                     # 진행 상황 — 바깥(점검 예약 작업)에서 '돌고 있나'를 보게(2026-12-17)
            pg = os.path.join(".cache", "subcat_progress.json")
            if os.path.exists(pg):
                d = json.load(open(pg, encoding="utf-8"))
                d.update(rc=rc, why=why, run=now.isoformat(timespec="minutes"))
                with open(os.path.join(SUB_DATA, "pc_progress.json"), "w", encoding="utf-8") as f:
                    json.dump(d, f, ensure_ascii=False)
        except Exception as e:
            print("[세부 카테고리] 진행 기록 실패:", e)
        git("add", "public/index.html", "health.json", SUB_DATA, SUB + "config.json")
        if git("diff", "--cached", "--quiet").returncode == 0:
            break
        git("commit", "-m", (msg or "아마존 세부 카테고리 상태 기록") + (" [CI Skip]" if quiet_slot() or not msg else ""))
        if git("push", "origin", "main").returncode == 0:
            print("[세부 카테고리] push 완료", msg or "(상태만)")
            if msg:
                subprocess.run([py, SUB + "collect.py", "--clear"], env=env)
            return
        print(f"[세부 카테고리] push 밀림 {attempt}/5"); time.sleep(15 * attempt)
    git("reset", "--hard", "origin/main")       # 못 올렸으면 커밋을 남기지 않는다 — 조각은 .cache 에 있어 다음 회차가 다시 올린다


def main():
    rc = basic()
    if rc == 2:                                  # 사람 작업이 남아 있는 폴더 — 아무것도 안 건드린다
        return rc
    try:
        subcat()
    except Exception as e:
        print("[세부 카테고리] 오류:", type(e).__name__, str(e)[:200])
        git("reset", "--hard", "origin/main")
    return rc


def basic():
    now = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    print(f"===== kr_collect {now} KST")
    # 수집기 산출물(index.html·health.json)만 더러우면 이전 회차가 절전 등으로 끊긴 잔해다 — 버리고 진행.
    #   10/10 01:05 회차가 수집 도중 끊겨 index.html 을 남겼고, 10:44 회차가 그걸 '사람 작업'으로 보고 멈춰
    #   토요일 영화 일별이 통째로 비었다. 그 밖의 파일이 더러우면 여전히 사람 작업으로 보고 중단한다.
    dirty = [l[3:] for l in git("status", "--porcelain", "--untracked-files=no").stdout.splitlines() if l.strip()]
    # kr_collect.py 자체가 바뀐 건 클라우드 세션이 고친 판을 이 폴더에 직접 넣은 것이다(2026-11-29) — 아래 reset 이 원격 판으로 맞춘다.
    if dirty and all(d in ("public/index.html", "health.json", "kr_collect.py", SUB + "config.json")
                     or d.startswith(SUB_DATA + "/") for d in dirty):
        print("이전 회차 잔해(", ", ".join(dirty), ") — 버리고 진행")
        git("checkout", "--", *dirty)
    elif dirty:
        print("작업트리에 미커밋 변경이 있어 건드리지 않는다 — 중단"); return 2
    f = git("fetch", "origin", "main")
    if f.returncode != 0:
        print("fetch 실패:", f.stderr.strip()[:200]); return 1
    ahead = git("log", "--format=%s", "origin/main..HEAD").stdout.strip()
    # 내 커밋(이 스크립트가 만든 '한국 IP 수집 …')만 밀려 있으면 버리고 다시 받는다 — 원격 최신 위에서 재수집하면 같은 값이 다시 생긴다.
    #   2026-11-25 06:00 회차가 push 3회 실패로 자기 커밋을 남겼고, 그 뒤 닷새(11/25~11/29 · 18회) 회차가 그걸 '사람 작업'으로 보고 전부 멈췄다.
    #   사람이 만든 커밋이 하나라도 섞여 있으면 여전히 손대지 않는다.
    if ahead:
        subs = ahead.splitlines()
        if all(x.startswith(MINE) for x in subs):
            print(f"지난 회차가 못 올린 내 커밋 {len(subs)}개 — 버리고 다시 받는다")
        else:
            print("push 안 된 로컬 커밋이 있어 중단:", subs[0][:80]); return 2

    for attempt in (1, 2, 3):
        git("reset", "--hard", "origin/main")            # 원격 최신 = 재주입의 바탕
        for name, script in COLLECTORS:
            subprocess.run([sys.executable, "runstep.py", name, *script.split()],
                           env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        git("add", "public/index.html", "health.json")
        # Pages 빌드 한도(월 500)가 빠듯하다 — 봇이 곧 배포하는 시간대(평일 ~16시 · 주말 12~20시)엔 배포 생략 표시를
        # 달아 다음 봇 배포에 실려 가게 한다. 평일 저녁·주말 아침/밤 회차만 직접 배포(월 ~40건).
        #   (2026-10-10) 06:00 회차 신설 — 전날 KOBIS 일별을 아침 6시에 화면에 올리는 게 목적이라 이 회차는 항상 배포.
        #   대신 평일 20:30 은 생략(다음 날 06시 배포에 실림) · 주말 08:30 도 생략(06시 직후라 바뀐 게 적다) → 빌드 수 그대로.
        quiet = quiet_slot()
        c = git("commit", "-m", f"한국 IP 수집(게임머니·올리브영·KOBIS·다이소) {now} KST" + (" [CI Skip]" if quiet else ""))
        if "nothing to commit" in (c.stdout + c.stderr):
            print("변동 없음 — push 생략"); return 0
        p = git("push", "origin", "main")
        if p.returncode == 0:
            print("push 완료"); return 0
        print(f"push 밀림 — 원격 최신 위에서 재수집 ({attempt}/3):", (p.stderr or "").strip().splitlines()[-1:] )
        time.sleep(15 * attempt)                          # 봇 회차가 몰린 때라 바로 다시 밀리지 않게 조금 쉰다
        git("fetch", "origin", "main")
    git("reset", "--hard", "origin/main")                 # 못 올린 커밋을 남기지 않는다 — 다음 회차가 그대로 이어서 돈다
    print("push 3회 실패 — 로컬 커밋 버림(다음 회차가 다시 받는다)"); return 1


if __name__ == "__main__":
    sys.exit(main())
