# -*- coding: utf-8 -*-
"""배포 전 렌더 점검 — 진짜 브라우저로 열어 탭을 전부 눌러 본다.

왜 정적 점검만으로는 부족한가
  화면 코드를 js/app.js 로 뗀 뒤로, app.js 는 index.html 의 상수를 **이름으로만**
  참조한다. 그 연결이 끊겨도 파일 둘 다 문법은 멀쩡하다 — 브라우저에서 열어야
  ReferenceError 로 터진다. 정적 분석으로 잡으려 해 봤지만 오탐이 122건 나왔다
  (hex 색상·함수 내부 변수가 전부 '정의 없는 대문자 이름'으로 잡힌다).
  실행이 유일한 판별법이다.

무엇을 보나
  1. 첫 화면에서 잡히지 않은 JS 예외가 있는가
  2. 탭 12개를 하나씩 눌렀을 때 각각 예외가 나는가 — '더보기 ▾' 안의 7개는 더보기를 먼저 펼친다
     (탭 전환은 그때그때 renderX() 를 부른다 — 안 눌러 보면 절반이 실행조차 안 된다)
  3. 각 탭에 실제로 내용이 그려졌는가 (예외 없이 백지인 경우가 있다)
  4. 주소(#탭)로 새로 열 때 · 종목 페이지(#stock/이름)를 열고 그 안의 탭을 눌렀을 때 예외가 나는가

  python check_render.py            # 점검
  python check_render.py --shot DIR # 탭별 스크린샷도 남긴다

주의
  file:// 로 열면 안 된다 — 외부 스크립트가 CORS 로 막힌다(CLAUDE.md 규칙).
  그래서 여기서 임시 HTTP 서버를 띄운다.

준비물
  pip install playwright && python -m playwright install chromium
  없으면 점검을 건너뛰고 종료코드 0 을 낸다 — 정적 점검까지 같이 죽이지 않기 위해서다.
"""
import functools
import http.server
import os
import socket
import sys
import threading

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from urllib.parse import quote

ROOT = "public"
# 종목 페이지 점검 대상 — 분기 모델 섹션을 빌려 오는 종목(컴투스·대원미디어·카카오게임즈)과 아마존 바로가기가 붙는 화장품 하나
STOCKS = ["컴투스", "대원미디어", "카카오게임즈", "에이피알", "디어유", "롯데쇼핑", "호텔신라", "녹십자웰빙", "삼립", "코스리거글로벌"]  # 롯데쇼핑 = 산업부 유통 섹션(RETAIL · 업태 3개 전환) · 호텔신라 = 호텔 ADR 추적(ADR · 2026-10-29) · 녹십자웰빙 = 전용 분기 모델(gcwbmodel.js · 2026-11-02) · 삼립 = 해외(코스트코) 추적(samlip.js · 2026-11-17)
TABS = ["overview", "coverage", "valuation", "preview", "calendar", "news",
        "reports", "trends", "toptoon", "boxoffice", "altdata", "amazon"]   # 2026-09-26 boxoffice 되살림(영화 흥행)

# 로고·폰트 같은 외부 리소스가 못 뜨는 것은 화면 고장이 아니다.
# 토스 CDN 은 커버리지 밖 종목에서 404 를 내는 게 정상이고(이니셜 배지로 폴백),
# CI 러너에서는 외부 도메인이 통째로 막히기도 한다. 우리가 보려는 건 '우리 코드의 예외'다.
NOISE = ("Failed to load resource", "net::ERR", "favicon",
         "static.toss.im", "ERR_NAME_NOT_RESOLVED", "ERR_CONNECTION")


def serve(root):
    """빈 포트에 조용한 정적 서버를 띄우고 (포트, 종료함수) 를 준다."""
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):      # 요청 로그를 끈다 — 점검 결과만 보이게
            pass
    handler = functools.partial(Quiet, directory=root)
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return port, httpd.shutdown


def main():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("렌더 점검 건너뜀 — playwright 가 없습니다 "
              "(pip install playwright && python -m playwright install chromium)")
        return 0

    def opt(flag, default=None):
        if flag in sys.argv:
            i = sys.argv.index(flag)
            return sys.argv[i + 1] if len(sys.argv) > i + 1 else default
        return None

    root = opt("--root") or ROOT      # 사본을 점검할 때 쓴다(경보가 실제로 울리는지 시험)
    shot_dir = opt("--shot", "shots")
    if not os.path.isdir(root):
        print(f"  ✗ {root}/ 가 없습니다")
        return 1
    if shot_dir:
        os.makedirs(shot_dir, exist_ok=True)

    port, stop = serve(root)
    errs = []          # (탭, 종류, 메시지)
    empty = []
    seen = set()       # 같은 예외가 탭마다 되풀이되면 한 번만 센다

    def note(tab, kind, msg):
        msg = " ".join(str(msg).split())[:300]
        if any(n in msg for n in NOISE):
            return
        if msg in seen:
            return
        seen.add(msg)
        errs.append((tab, kind, msg))

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            cur = {"tab": "(로딩)"}
            page.on("pageerror", lambda e: note(cur["tab"], "예외", e))
            page.on("console", lambda m: note(cur["tab"], "콘솔", m.text)
                    if m.type == "error" else None)

            page.goto(f"http://127.0.0.1:{port}/index.html", wait_until="load", timeout=60000)
            page.wait_for_timeout(1500)

            # 탭 버튼만 센다 — 2026-10-18 부터 탭 줄 끝에 '더보기 ▾'(data-more) 버튼이 하나 더 있다
            n = page.locator("nav.tabs button[data-k]").count()
            if n != len(TABS):
                errs.append(("(로딩)", "구조",
                             f"탭 버튼이 {n}개입니다 (TABS 는 {len(TABS)}개) — "
                             f"app.js 가 TABS 를 못 읽었을 수 있습니다"))
            if shot_dir:
                page.screenshot(path=os.path.join(shot_dir, "00-load.png"), full_page=False)

            for i, k in enumerate(TABS, 1):
                cur["tab"] = k
                btn = page.locator(f'nav.tabs button[data-k="{k}"]')
                if not btn.count():
                    errs.append((k, "구조", "탭 버튼이 없습니다"))
                    continue
                # 덜 쓰는 탭 7개는 '더보기 ▾' 안에 숨어 있다(2026-10-18) — 사람처럼 더보기를 먼저 펼친다.
                # 이걸 안 하면 숨은 버튼을 30초 기다리다 점검 자체가 죽는다(10/18 오후 '배포 전 점검 실패' 6번).
                if not btn.is_visible():
                    more = page.locator("nav.tabs button[data-more]")
                    if more.count() and more.is_visible():
                        more.click()
                        page.wait_for_timeout(200)
                    if not btn.is_visible():
                        errs.append((k, "구조", "더보기를 펼쳐도 탭 버튼이 안 보입니다"))
                        continue
                btn.click()
                page.wait_for_timeout(900)          # 차트·비동기 렌더가 끝날 틈

                view = page.locator(f'section.view[data-view="{k}"]')
                if not view.count():
                    errs.append((k, "구조", "이 탭의 화면(section.view)이 없습니다"))
                    continue
                txt = (view.inner_text() or "").strip()
                if len(txt) < 40:
                    empty.append((k, len(txt)))
                if shot_dir:
                    page.screenshot(path=os.path.join(shot_dir, f"{i:02d}-{k}.png"))
            page.close()

            # ── 2차: 탭마다 '#해시로 새로 여는' 경로도 본다.
            #
            # 클릭으로 여는 것과 주소로 여는 것은 **다른 코드 경로**다. 주소로 열면
            # 스크립트를 평가하는 도중에 렌더가 불리므로, 아래쪽에 선언된 const 를
            # 건드리면 TDZ 로 죽는다. 2026-08-08 에 이 버그가 배포까지 나갔다.
            #
            # ⚠ 반드시 **새 페이지**로 열 것. 이미 떠 있는 페이지에서 해시만 바꾸면
            #    같은 문서 내 이동이라 스크립트가 재평가되지 않아 이 버그가 안 보인다.
            #    (처음 놓친 이유가 정확히 이것이다.)
            for k in TABS:
                pg = browser.new_page(viewport={"width": 1440, "height": 900})
                cur["tab"] = "#" + k
                pg.on("pageerror", lambda e, _k=k: note("#" + _k, "예외", e))
                pg.on("console", lambda m, _k=k: note("#" + _k, "콘솔", m.text)
                      if m.type == "error" else None)
                pg.goto(f"http://127.0.0.1:{port}/index.html#{k}",
                        wait_until="load", timeout=60000)
                pg.wait_for_timeout(700)
                shown = pg.evaluate("() => { const a = document.querySelector('section.view.active');"
                                    "        return a ? a.dataset.view : null; }")
                if shown != k:
                    errs.append(("#" + k, "라우팅",
                                 f"주소로 열었을 때 '{shown}' 이 떴습니다 — 링크가 엉뚱한 탭을 엽니다"))
                pg.close()

            # ── 3차: 종목 페이지(#stock/이름 · 2026-10-18). 탭 줄에 없는 화면이라 위 두 바퀴가 안 지나간다.
            #    분기 모델이 있는 종목은 다른 탭의 섹션을 손익 탭으로 빌려 오므로(DOM 이동) 따로 본다.
            pg = browser.new_page(viewport={"width": 1440, "height": 900})
            pg.goto(f"http://127.0.0.1:{port}/index.html", wait_until="load", timeout=60000)
            names = pg.evaluate("() => (typeof DATA !== 'undefined' && Array.isArray(DATA.records) ? DATA.records.map(d => d.name) : [])") or []
            pg.close()
            want = [s for s in STOCKS if s in names] or names[:3]
            if not names:
                errs.append(("#stock", "구조", "DATA 를 못 읽어 종목 페이지를 점검하지 못했습니다"))
            for si, nm in enumerate(want, 1):
                pg = browser.new_page(viewport={"width": 1440, "height": 900})
                tag = f"#stock/{nm}"
                cur["tab"] = tag
                pg.on("pageerror", lambda e, _t=tag: note(_t, "예외", e))
                pg.on("console", lambda m, _t=tag: note(_t, "콘솔", m.text)
                      if m.type == "error" else None)
                pg.goto(f"http://127.0.0.1:{port}/index.html#stock/{quote(nm)}",
                        wait_until="load", timeout=60000)
                pg.wait_for_timeout(1200)
                shown = pg.evaluate("() => { const a = document.querySelector('section.view.active');"
                                    "        return a ? a.dataset.view : null; }")
                if shown != "stock":
                    errs.append((tag, "라우팅", f"종목 주소로 열었을 때 '{shown}' 이 떴습니다"))
                    pg.close()
                    continue
                view = pg.locator('section.view[data-view="stock"]')
                if len((view.inner_text() or "").strip()) < 40:
                    empty.append((tag, len((view.inner_text() or "").strip())))
                sp = pg.locator("#spTabs [data-sp]")
                for j in range(sp.count()):
                    b = sp.nth(j)
                    if b.is_visible():
                        b.click()
                        pg.wait_for_timeout(600)
                if shot_dir:
                    pg.screenshot(path=os.path.join(shot_dir, f"stock-{si:02d}.png"))
                pg.close()

            browser.close()
    finally:
        stop()

    print(f"렌더 점검 · 탭 {len(TABS)}개 확인" + (f" · 스크린샷 {shot_dir}/" if shot_dir else ""))
    for k, cnt in empty:
        print(f"  ⚠ [{k}] 화면이 거의 비어 있습니다 (글자 {cnt}자) — 예외는 없지만 확인하세요")
    for tab, kind, msg in errs:
        print(f"  ✗ [{tab}] {kind}: {msg}")
    if errs:
        print(f"\n실패 {len(errs)}건 — 배포하면 화면이 깨집니다.")
        return 1
    print("  ✓ JS 예외 0건" + (f" (빈 화면 경고 {len(empty)}건)" if empty else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
