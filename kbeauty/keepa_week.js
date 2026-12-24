/* kbeauty/keepa_week.js — Keepa 주간 통합 수집 (2026-11-01 · 사용자 "깔끔하게 정리해봐 — 한도 아끼게")
   전엔 같은 Keepa 상품을 두 번 불렀다: 국면 지도(KBPH · 나라마다 Finder 1~2번)와 회사 채널 모델(KBCH · 브랜드×나라 과제마다 Finder 1번 · 230번).
   KBCH 는 '안 팔리는 상품'까지 다 받아(10/20 회차 상품 2.1만 개 · 미국 크림샵 1,326 · 미샤 1,212) 한도를 가장 많이 먹었다.
   이제 나라마다 Finder 를 두 번만 부르고(아래 A·B) 받은 상품 객체 하나로 두 계산을 다 한다 — 계산식은 그대로(keepa.js · phase_keepa.js · phase_keepa_eu.js).
     A = 브랜드 전부 · 역대 월판매 피크 ≥ 50(배지가 한 번이라도 붙은 상품) — 옛 국면 질의와 같다
     B = 브랜드 전부 · 지금 판매 순위 30만 위 안(배지 없는 세트·번들과 꼬리 상품) — 옛 국면 runNB(15만 위)보다 넓다(KBCH 꼬리용)
     빠지는 것 = 배지가 한 번도 없고 지금 순위가 30만 위 밖인 상품(사실상 안 팔리는 상품). KBCH 의 과거 달에 그 상품들이 순위 곡선으로 조금 들어가던 몫이 빠진다
       → 첫 회차에 옛 회차(10/20)와 같은 달끼리 견줘 차이를 잰다(kbeauty/week_recv.py --compare).
   쓰는 법 (keepa.com 탭 · Pro 웹 로그인 · CSP 가 외부 fetch 를 막아 붙여 넣는다):
     1) keepa.js · phase_keepa.js · phase_keepa_eu.js · 이 파일을 차례로 붙여 넣는다(주석을 지워도 된다)
     2) __KW.start(<keepa_tasks.json 내용>) → __KW.status() 를 'done' 까지(45초 넘는 호출은 끊기니 시작과 확인을 나눈다)
     3) __KW.build('full'|'recent') → KBCH(__KBK.L) · 국면 미국(KBPH dump) · 유럽·일본·캐나다(KBPHEU.save) 를 한 번에 짓는다
     4) __KW.bundle() → 길이·검산값 · __KW.show(i) 로 나눠 띄워 get_page_text(줄바꿈은 '~') → 파일 → python3 kbeauty/week_recv.py <파일>
        (이 PC 받기 서버가 있으면 __send('kw_'+날짜, __KW.text) 로 한 번에)
   v11 (2026-12-24 · 사용자 "합리적인지 고민하고 고쳐봐"): 짓기 전에 배지 이력에서 '잠깐 뜬 남의 배지'를 고친다(W.clean · 아래 설명) → bundle 에 @@FIX@@ 구획
       (week_recv.py 가 [배지 고침]·[배지 의심] 으로 찍고 data/badge_fix.csv 에 쌓는다). 세 계산(KBCH · 국면 미국 · 국면 유럽·일본·캐나다)이 같은 고친 이력을 읽는다.
   v10 (2026-12-20 · 사용자 "미용기기도 같이 — 다같이해봐"): slim 이 itemTypeKeyword · categoryTree 끝 두 칸을 남긴다 → 국면 덤프에 브랜드마다 기기 몫(dv · 유럽 줄 일곱·여덟째 칸).
   v9 (2026-12-17 · 클라우드 회차 이탈리아 묶음 1 A 3·4쪽부터 전부 미국 결과 → 묶음마다 -1 · 사용자 "왜 실패야 해결해 봐"):
     - 원인(같은 날 시험으로 확인): Finder 는 머리 줄 나라 버튼이 아니라 localStorage 'domain' 으로 질의한다.
       회차 도중 localStorage domain 이 '1'(미국)로 바뀌자 버튼은 .it 인 채로 결과만 미국이 왔다(run1 이 domainId 가 다른 첫 줄을 4분 기다리다 -1).
       시험: 버튼 .it 상태에서 localStorage domain=1 로 두면 zeroid 질의가 미국 19행 · 8 로 되돌리면 이탈리아 1행. 누가 1로 썼는지는 못 잡았다(같은 브라우저의 다른 keepa 탭·Keepa 설정 다시 읽기).
     - 고침: setDomain 이 버튼과 localStorage 를 둘 다 맞춘다 · 질의 넣기 전마다 localStorage 를 본다(어긋나면 되돌리고 W.dflip +1) ·
       표 첫 줄이 다른 나라면 4분 기다리지 않고 바로 되돌려 다시 넣는다(최대 3번) · 쪽을 채우다 다른 나라 줄이 보이면 그 질의를 처음부터 다시(최대 2번).
       다른 탭이 domain 을 쓰면 storage 이벤트로 바로 되돌린다(W.dlog 에 남김).
     - 같은 날: 덜 찬 쪽이 있어도 나라 전체에서 빠진 줄이 max(5, A+B 의 0.5%) 이하면 '불완전'으로 버리지 않는다(Keepa 줄 수가 실제보다 1~2줄 많은 쪽 때문에 나라 하나를 통째로 버렸다).
   v7 (2026-12-04 · 사용자 "진코스텍 SKU만 모아서 진코스텍(추정)으로 · 국면 탭에도"):
     - 미국 묶음이 끝나면 질의 C 하나 더 — 제조사 칸 = Jincostech(phase_keepa.js KBPH_QUERY_JC · 12/04 실측 46개 · 한도 0.2% 안팎).
     - C 로만 받은 상품(바구니 밖 브랜드 · 배지·순위 조건 밖)은 국면 미국 계산(KBPH.fromObjs 셋째 인자)에만 넘긴다 — KBCH·브랜드 합에는 안 들어간다.
     - slim 이 manufacturer 를 남긴다(바구니 안 상품도 진코스텍이면 표시).
   v6 (2026-12-01 · 11/30 밤 일본 회차가 1~3묶음 A 0·0·-1 로 망가짐 — 같은 질의가 다음 날 0시엔 2초에 1,587행):
     - 원인: Keepa 가 느린 시간대(한국 밤 = 미국 아침)엔 첫 쪽이 20초 넘게 빈 채로 있다 → v4 는 빈 표 20초에 0개로 적었다(거짓 0).
       앞 묶음 표가 그대로 남아 새 질의를 안 받은 경우는 2분 뒤 -1.
     - 고침: 빈 표 90초까지 기다림 · 전체 4분 · 2분째 앞 표가 그대로면 주소를 다시 넣음 · 0/-1 묶음은 A·B 한 번씩 다시(전엔 첫 묶음 A 만)
     - v5(같은 주): 덜 찬 쪽은 옆 쪽에 갔다 와서 두 번 더 읽는다.
   v2 (2026-11-03 · 사용자 "Keepa 사용량 관리 · 최적화"):
     - 한도 예산: __KW.start(tasks, {quota: <새 탭에서 본 남은 %>}) → 예산 = % × 260 상품(꽉 차면 약 2.6만 · 11/02 실측). 나라마다 예상 상품 수(EXP · 지난 회차 실측으로 덮어씀 opt.exp)를
       남은 예산과 견줘 모자라면 그 나라는 건너뛴다(중간에 끊겨 반쪽이 되느니 통째로 다음 회차로). 예산은 A·B 행을 따로 센다(겹친 상품도 두 번 · 보수적).
     - 끊김 감지: 질의가 0개거나 페이지가 덜 차면 그 나라를 '불완전'(W.bad)으로 두고 build 에서 뺀다(지난 회차 값이 남는다). 두 질의 연속 0개면 한도 소진으로 보고 멈춘다.
     - 나라 순서 = 중요도(미국 → 영국 → 독일 → 일본 → 프랑스 → 스페인 → 이탈리아 → 캐나다) — 한도가 모자라면 뒤에서부터 빠진다.
     - bundle 에 @@USE@@ 한 줄(나라별 A·B·합·초·불완전 · 시작 %) → week_recv.py 가 data/keepa_usage.csv 에 쌓는다 — 다음 회차 EXP 의 근거.
*/
(function () {
  'use strict';
  const W = window.__KW = {v: 11, state: 'idle', log: [], rows: {}, err: '', parts: {}};
  // Finder 브랜드 필터는 앞 50개 표기만 먹는다(2026-11-09 실측 — 79개를 넣으니 주소·결과에 앞 50개만 남아 아누아·조선미녀·스킨1004·토리든·토니모리 등
  // 19개 브랜드가 통째로 빠졌다). 그래서 50개씩 나눠 묶음마다 A·B 를 부르고 상품을 합친다(같은 상품은 asin 으로 한 번).
  const MAXB = 50;
  // v8(2026-12-13): 탭이 뒤로 가거나 창이 가려지면 크롬이 setTimeout 을 1분 단위로 묶는다(집중 제한) — 클라우드 회차에서 캐나다 쪽 채우기가 400ms 잠이 1분씩 늘어져 한 나라에 55분 걸렸다.
  //   keepa.js 와 같은 워커 타이머를 쓴다(워커가 막히면 그냥 setTimeout).
  let wk = null; const pend = {}; let seq = 0;
  try { wk = new Worker(URL.createObjectURL(new Blob(['onmessage=e=>setTimeout(()=>postMessage(e.data[0]),e.data[1])'], {type: 'text/javascript'}))); wk.onmessage = e => { const f = pend[e.data]; delete pend[e.data]; if (f) f(); }; } catch (e) { wk = null; }
  const sleep = ms => wk ? new Promise(r => { const id = ++seq; pend[id] = r; wk.postMessage([id, ms]); }) : new Promise(r => setTimeout(r, ms));
  const DOMS = [1, 2, 3, 5, 4, 9, 8, 6], MK = {1: 'us', 2: 'uk', 3: 'de', 4: 'fr', 8: 'it', 9: 'es', 5: 'jp', 6: 'ca'};
  const NAMES = {1: 'United States', 2: 'United Kingdom', 3: 'Germany', 4: 'France', 5: 'Japan', 6: 'Canada', 8: 'Italy', 9: 'Spain'};
  const RANK_B = 300000, RANK_NB = 150000;
  // 나라별 예상 행 수(A 행 + B 행) — 첫 통합 회차 전이라 옛 회사 채널 회차(10/20 · 브랜드×나라 전 상품) 크기로 넉넉히. 회차가 쌓이면 opt.exp 로 실측을 넘긴다.
  // 2026-12-16: 기본값을 최근 완전한 회차 실측(keepa_usage.csv a+b · 12/07~16)으로 — 옛 7700 이 남아 opt.exp 를 안 넘긴 회차가 한도 41% 로 미국(약 2만 행)을 시작했다가 0% 에서 끊겼다.
  const EXP = {1: 20500, 2: 6400, 3: 5700, 5: 18800, 4: 4600, 9: 4300, 8: 4500, 6: 5000}, PER_PCT = 260;
  // 국면 브랜드 목록 — 미국 = phase_keepa.js 의 BRANDS · 유럽·캐나다 = + d'alba · centellian24 · 일본 = 가타카나 표기 포함(RUNBOOK 1-d)
  const US = (window.BRANDS || []).slice();
  const EU = US.concat(["d'alba", 'centellian24']);
  const JP = ['アトパーム(atopalm)', 'センテリアン24', 'クリオ(clio)', 'コースアールエックス(cosrx)', 'イニスフリー(innisfree)', 'ラネージュ(laneige)', 'ミシャ(missha)', '雪花秀 ソルファス(sulwhasoo)',
    'abib', 'anua', 'axis-y', 'beauty of joseon', 'biodance', 'celimax', 'centellian 24', 'clio', 'clio professional', "d'alba piedmont", "d'alba", 'dr.althea', 'goodal', 'haruharu',
    'innisfree', 'isntree', 'laneige', 'ma:nyo', 'medi-peel', 'medicube', 'mixsoon', 'numbuzin', 'peripera', 'real barrier', 'rejuran', 'rom&nd', 'round lab', 'skin1004', 'some by mi',
    'sulwhasoo', 'tonymoly', 'torriden', 'vt cosmetics', 'zeroid', 'belif'].concat(window.LG_BRANDS || [], window.NEW26 || [], window.NEW26_JP || [], window.B501 || [], window.NEW27 || []);   // + LG생활건강(2026-11-03 · phase_keepa.js LG_BRANDS) + 2026-11-26 추가 브랜드(NEW26 · 일본 가타카나 표기 NEW26_JP)
  const phList = d => d === 1 ? US : d === 5 ? JP : EU;
  const low = a => new Set(a.map(x => String(x).toLowerCase()));

  const grid = () => { const c = document.querySelector('.ag-root-wrapper'); return (c && c.__agComponent && c.__agComponent.gridApi) || null; };
  const domain = () => { const b = document.querySelector('button.knav-mk[aria-current="true"]'); return b && b.getAttribute('data-domain') ? +b.getAttribute('data-domain') : 0; };
  // v9: Finder 는 localStorage 'domain' 으로 질의한다(머리 줄 버튼과 따로 놀 수 있다) — 둘 다 맞춘다.
  let wantD = 0;
  const lsDom = () => { try { return +localStorage.getItem('domain') || 0; } catch (e) { return 0; } };
  const fixLs = (d, why) => {
    if (!d || lsDom() === d) return false;
    const was = lsDom();
    try { localStorage.setItem('domain', String(d)); } catch (e) {}
    W.dflip = (W.dflip || 0) + 1;
    W.dlog = (W.dlog || []).concat([new Date().toISOString().slice(11, 19) + ' ' + (why || '') + ' ' + was + '→' + d]).slice(-30);
    return true;
  };
  if (!window.__kwDomWatch) {
    window.__kwDomWatch = 1;
    addEventListener('storage', e => { if (e.key === 'domain' && wantD && String(e.newValue) !== String(wantD)) fixLs(wantD, 'storage'); });
  }
  const setDomain = async d => {
    wantD = d;
    if (domain() !== d) {
      const b = document.querySelector('button.knav-mk[data-domain="' + d + '"]') || [...document.querySelectorAll('button.knav-mk')].find(x => x.textContent.includes(NAMES[d]));
      if (!b) return false;
      b.click();
      let ok = false;
      for (let i = 0; i < 30; i++) { await sleep(300); if (domain() === d) { await sleep(800); ok = true; break; } }
      if (!ok) return false;
    }
    if (lsDom() !== d) { try { localStorage.setItem('domain', String(d)); } catch (e) {} }
    return lsDom() === d;
  };
  // 상품 객체에서 계산에 쓰는 칸만 남긴다(메모리 · 세 계산이 읽는 칸 전부)
  const slim = o => { const s = o.stats || {}, k = {}; ['current', 'avg30', 'avg90', 'avg180', 'avg365'].forEach(x => { if (s[x]) k[x] = s[x]; });
    const bb = o.buyBoxSellerIdHistory || [];
    return {asin: o.asin, parentAsin: o.parentAsin, brand: o.brand, title: o.title, domainId: o.domainId, monthlySoldHistory: o.monthlySoldHistory || [],
      historicalSalesRankAverages: o.historicalSalesRankAverages || [], stats: k, buyBoxSellerIdHistory: bb.slice(-2), COUNT_NEW_current: o.COUNT_NEW_current, salesRankReference: o.salesRankReference, manufacturer: o.manufacturer || '',
      itemTypeKeyword: o.itemTypeKeyword || '', categoryTree: (o.categoryTree || []).slice(-2)}; };   // 미용기기 가리기(2026-12-20 · phase_keepa.js KDEV)
  const rankOf = o => { const c = o.stats && o.stats.current; return c && c[3] > 0 ? c[3] : 0; };

  // 한 질의 — 결과 표를 끝까지 넘기며 상품 객체를 모은다. stopRank 가 있으면(순위 오름차순) 그 순위를 넘는 쪽에서 멈춘다(필터 키가 안 먹을 때 대비).
  // want = 이번 묶음의 브랜드 — 첫 줄이 이 묶음 브랜드여야 새 결과로 본다(앞 묶음 결과가 남아 있는 표를 새 결과로 읽지 않게).
  // 표 서명(줄 수 · 첫 줄 asin · 쪽 수) — 앞 질의 결과가 아직 떠 있는지 가린다.
  const sig = () => { const g = grid(); if (!g) return ''; const n = g.getDisplayedRowCount(), r = n > 0 ? g.getDisplayedRowAtIndex(0) : null;
    return n + '|' + (r && r.data ? r.data.asin : '') + '|' + (g.paginationGetTotalPages ? g.paginationGetTotalPages() : ''); };
  const run1 = async (d, q, tag, stopRank, want, again) => {
    want = want || low(W.brands); again = again || 0;
    fixLs(d, 'pre-' + tag);   // v9: 질의 넣기 전에 나라를 다시 본다
    const prev = sig();
    location.hash = '#!finder/' + encodeURIComponent(JSON.stringify(q));
    let g = null, zero = 0, wrong = 0;
    for (let i = 0; ; i++) {
      await sleep(500); g = grid();
      if (i > 480) return {n: -1};   // v4: 45초 → 2분 · v6(2026-12-01): 2분 → 4분(11/30 밤 일본 회차 — Keepa 가 느려 첫 쪽이 1분 넘게 늦었다)
      // v6: 2분째에도 앞 질의 표가 그대로면 Keepa 가 새 질의를 놓친 것 — 주소를 한 번 비웠다 다시 넣는다
      if (i === 240) { location.hash = '#!finder'; await sleep(1500); location.hash = '#!finder/' + encodeURIComponent(JSON.stringify(q)); W.reissue = (W.reissue || 0) + 1; }
      if (!g) continue;
      // 앞 질의 표가 그대로면 아직 새 결과가 아니다(2026-11-09 시험: 이탈리아 B 가 바로 앞 A 의 301줄을 그대로 읽었다 — 정상은 1,000줄 안팎).
      // 결과가 정말 같을 수도 있어 12초 뒤엔 받아들인다.
      if (prev && i < 24 && sig() === prev) continue;
      const n = g.getDisplayedRowCount(), r = n > 0 ? g.getDisplayedRowAtIndex(0) : null;
      if (r && r.data && r.data.asin && r.data.domainId === d && want.has(String(r.data.brand || '').toLowerCase())) break;
      // v9: 다른 나라 결과인데 localStorage 나라도 어긋났으면 기다리지 말고 되돌려 다시 넣는다
      if (r && r.data && r.data.asin && r.data.domainId !== d && lsDom() !== d) {
        if (++wrong > 3) return {n: -1};
        fixLs(d, 'grid-' + tag); await sleep(1000);
        location.hash = '#!finder'; await sleep(1500); location.hash = '#!finder/' + encodeURIComponent(JSON.stringify(q));
        W.reissue = (W.reissue || 0) + 1; i = 0; continue;
      }
      zero = n === 0 ? zero + 1 : 0; if (zero >= 180) return {n: 0};   // v6: 빈 표 20초 → 90초(11/30 밤 일본 '거짓 0' — 빈 표인 채로 20초가 지나 0으로 적었다)
    }
    const M = W.rows[d] = W.rows[d] || {};
    const pages = Math.max(1, g.paginationGetTotalPages ? g.paginationGetTotalPages() : 1);
    let got = 0, stop = false, short = 0, flip = false;
    for (let p = 0; p < pages && !stop; p++) {
      if (lsDom() !== d) { flip = true; break; }   // v9: 쪽을 채우는 중 나라가 바뀌었다 → 이 질의를 처음부터
      if (p > 0) g.paginationGoToPage(p);
      const st = p * 100, en = Math.min(st + 100, g.getDisplayedRowCount());
      let c = 0;
      // v4(2026-11-15): 쪽마다 20초 → 90초까지 기다린다. 한도를 많이 쓴 뒤엔 Keepa 가 쪽을 30~60초에 채워 20초에 끊으면 그 쪽이 통째로 빠지고 나라가 '불완전'이 됐다(11/15 아침 영국 · 저녁 영·프 — 같은 회차를 90초로 다시 돌리니 short 0).
      const fill = async lim => { for (let k = 0; k < lim; k++) { if (lsDom() !== d) return; c = 0; for (let i = st; i < en; i++) { const r = g.getDisplayedRowAtIndex(i); if (r && r.data && r.data.asin && r.data.domainId === d) c++; } if (c >= en - st) break; await sleep(400); } };
      await fill(225);
      if (lsDom() !== d) { flip = true; break; }
      // v5(2026-11-30): 덜 찬 쪽은 옆 쪽에 갔다 돌아와 두 번 더 읽는다(쪽 하나가 통째로 안 오는 일이 있었다)
      for (let t = 0; t < 2 && c < en - st; t++) {
        g.paginationGoToPage(p > 0 ? p - 1 : Math.min(p + 1, pages - 1)); await sleep(2000);
        g.paginationGoToPage(p); await fill(150);
        W.retry = (W.retry || 0) + 1;
      }
      if (c < en - st) { short++; W.miss = (W.miss || 0) + (en - st - c); }
      for (let i = st; i < en; i++) {
        const r = g.getDisplayedRowAtIndex(i); if (!r || !r.data || !r.data.asin || r.data.domainId !== d) continue;
        const o = r.data; if (stopRank && rankOf(o) > stopRank) { stop = true; continue; }
        const e = M[o.asin] || (M[o.asin] = {o: slim(o), a: 0, b: 0}); e[tag] = 1; got++;
      }
      W.cur = MK[d] + ' ' + tag + ' ' + (p + 1) + '/' + pages;
    }
    if (pages > 1) g.paginationGoToPage(0);
    if (!flip && lsDom() !== d) flip = true;
    if (flip) {
      fixLs(d, 'page-' + tag);
      if (again >= 2) return {n: got, pages, short: short + 1};
      await sleep(2000);
      return run1(d, q, tag, stopRank, want, again + 1);
    }
    return {n: got, pages, short};
  };

  W.start = (tasks, opt) => {
    W.tasks = tasks; W.opt = opt || {}; W.rows = {}; W.log = []; W.err = ''; W.state = 'run'; W.t0 = Date.now(); W.parts = {}; W.text = ''; W.fix = null; window.__kwBF = 0;
    W.bad = {}; W.use = {}; W.spent = 0; const exp = Object.assign({}, EXP, W.opt.exp || {});
    const budget = W.opt.quota > 0 ? W.opt.quota * PER_PCT * 0.95 : Infinity;   // 5% 여유
    const B = new Set(); tasks.forEach(t => t.b.forEach(x => B.add(x))); US.concat(EU, JP).forEach(x => B.add(x));
    W.brands = [...B];
    W.chunks = []; for (let i = 0; i < W.brands.length; i += MAXB) W.chunks.push(W.brands.slice(i, i + MAXB));
    const doms = (W.opt.doms || DOMS);
    (async () => {
      let zeros = 0;
      for (const d of doms) {
        const t0 = Date.now();
        if (W.spent + exp[d] > budget) { W.log.push(MK[d] + ' 건너뜀(예산 ' + Math.round(budget - W.spent) + ' < 예상 ' + exp[d] + ')'); W.use[MK[d]] = {skip: 1}; continue; }
        if (!(await setDomain(d))) { W.log.push(MK[d] + ' domain-fail'); W.use[MK[d]] = {fail: 'domain'}; continue; }
        // 묶음마다 A·B. 뒤 묶음(작은 브랜드)은 그 나라에 상품이 없어 0개일 수 있다 — 0 이 '실패'인지는 첫 묶음과 나라 합계로만 본다.
        const a = {n: 0, short: 0}, b = {n: 0, short: 0}; let first = null, fail = 0; const miss0 = W.miss || 0;
        for (let ci = 0; ci < W.chunks.length; ci++) {
          const ch = W.chunks[ci], want = low(ch), tg = W.chunks.length > 1 ? (ci + 1) + '/' + W.chunks.length : '';
          const base = {productType: {values: ['0'], filterType: 'set'}, brand: {filterType: 'autocomplete', filter: ch.join('###'), type: 'isOneOf'}};
          const qa = {f: Object.assign({}, base, {monthlySoldPeak: {filterType: 'number', type: 'greaterThanOrEqual', filter: 50, filterTo: null}}), s: [{colId: 'monthlySold', sort: 'desc'}], t: 'g'};
          let ra = await run1(d, qa, 'a', 0, want);
          if (ra.n <= 0) { await sleep(5000); ra = await run1(d, qa, 'a', 0, want); }   // v6: 첫 묶음만 → 모든 묶음(11/30 밤 일본은 1~3묶음 A 가 0·0·-1)
          await sleep(1500);
          let rb = await run1(d, {f: Object.assign({}, base, {SALES_current: {filterType: 'number', type: 'inRange', filter: 1, filterTo: RANK_B}}), s: [{colId: 'SALES_current', sort: 'asc'}], t: 'g'}, 'b', RANK_B, want);
          if (rb.n <= 0 && ra.n > 0) { await sleep(5000); rb = await run1(d, {f: Object.assign({}, base, {SALES_current: {filterType: 'number', type: 'inRange', filter: 1, filterTo: RANK_B}}), s: [{colId: 'SALES_current', sort: 'asc'}], t: 'g'}, 'b', RANK_B, want); }   // v6
          if (ra.n < 0 || rb.n < 0) fail++;
          if (ci === 0) first = {a: ra.n, b: rb.n};
          a.n += Math.max(0, ra.n); b.n += Math.max(0, rb.n); a.short += ra.short || 0; b.short += rb.short || 0;
          if (tg) W.log.push(MK[d] + ' 묶음 ' + tg + ' A ' + ra.n + ' B ' + rb.n + ' short ' + (ra.short || 0) + '/' + (rb.short || 0));
          await sleep(1500);
        }
        // v7: 미국이면 진코스텍 질의 C(브랜드 조건 없음 · 첫 줄 브랜드 확인을 건너뛴다) — 실패해도 나라를 '불완전'으로 두지 않는다(국면 진코스텍 묶음만 지난 값)
        if (d === 1 && window.KBPH_QUERY_JC) {
          await sleep(1500);
          let rc = await run1(d, window.KBPH_QUERY_JC, 'c', 0, {has: () => true});
          if (rc.n <= 0) { await sleep(5000); rc = await run1(d, window.KBPH_QUERY_JC, 'c', 0, {has: () => true}); }
          W.jc = rc.n; W.log.push('us 진코스텍 C ' + rc.n);
        }
        const M = W.rows[d] || {}, all = Object.values(M), sec = Math.round((Date.now() - t0) / 1000);
        W.spent += a.n + b.n + (d === 1 ? Math.max(0, W.jc || 0) : 0);
        // v9: 덜 찬 쪽이 있어도 빠진 줄이 몇 개뿐이면 받은 것으로 본다 — Keepa 가 줄 수를 실제보다 1~2줄 많게 세는 쪽이 있다(12/13 캐나다 2줄 · 12/17 이탈리아 B 3쪽 5줄).
        //   빠진 줄 ≤ max(5, A+B 의 0.5%) 면 통과(그 줄은 계산에서 빠진다 — 브랜드 합 0.5% 안쪽). 그보다 많으면 예전처럼 '불완전'.
        const missC = (W.miss || 0) - miss0, missOk = missC <= Math.max(5, 0.005 * (a.n + b.n));
        const bad = fail || first.a <= 0 || first.b <= 0 || a.n <= 0 || b.n <= 0 || ((a.short || b.short) && !missOk);
        if (bad) W.bad[d] = 1;
        W.use[MK[d]] = {a: a.n, b: b.n, u: all.length, s: sec, bad: bad ? 1 : 0};
        W.log.push(MK[d] + ' A ' + a.n + ' B ' + b.n + ' 합 ' + all.length + ' (B만 ' + all.filter(e => !e.a).length + ') ' + sec + 's' + (missC ? ' 빠진 줄 ' + missC : '') + (bad ? ' 불완전' : ''));
        for (const r of [a, b]) zeros = r.n <= 0 ? zeros + 1 : 0;   // 질의 연속 0개 수(나라를 넘어 이어 센다)
        if (zeros >= 2) { W.log.push('멈춤 — 두 질의 연속 0개(한도 소진 의심)'); break; }
        await sleep(1500);
      }
      W.state = 'done'; W.t1 = Date.now();
    })().catch(e => { W.err = String(e && e.message || e).slice(0, 120); W.state = 'done'; });
    return 'started · 나라 ' + doms.length + ' · 브랜드 표기 ' + W.brands.length;
  };
  W.status = () => W.state + ' · ' + Math.round(((W.t1 || Date.now()) - (W.t0 || Date.now())) / 1000) + 's · ' + (W.cur || '') + ' · ' + W.log.join(' / ') + (W.err ? ' · ERR ' + W.err : '') + (W.dflip ? ' · 나라 되돌림 ' + W.dflip + '번' : '');

  // ── 잠깐 뜬 남의 배지 고치기 (v11 · 2026-12-24) ─────────────────────────────────────────────
  //   배지('지난달 N개 구매')는 30일 합계다. 진짜로 팔린 수라면 한번 뛴 값이 3주 안에 4분의 1 밑으로 꺼질 수가 없다 — 뛴 날의 판매가 30일 동안 합계에 남기 때문이다.
  //   그런 짧은 계단은 새 옵션이나 새로 묶인 옵션에 아마존이 잠깐 식구(같은 부모) 합계·형제 값을 보여 준 것이다.
  //   실제 예 — 메디큐브 NAD EGF 겔마스크(B0GYX9GFWH): 후기 13~26개 · 뷰티 50~170위인데 2026-07-21~08-04 '10만+' → 사라짐 → 08-18 '6,000+'(진짜 10만+ 는 12월 · 그때 순위 4~5위).
  //     그 두 주 때문에 메디큐브 미국 2026-07 이 국면 지도 5% · 회사 채널 모델 7% 부풀어 있었다.
  //   ① 30일 합 규칙: 앞 값을 아는 채로(이력 맨 첫 점이면 ②의 형제 증거가 있을 때만) 4배 넘게 뛰었다가, 뛴 날부터 18일 안에 다시 4분의 1 밑의 '아는 값'으로 → 그 계단을 뒤 값으로(18일 = 30일에서 Keepa 가 늦게 본 날을 넉넉히 뺀 것 · 실제 사례는 1~15일).
  //   ② 식구 배지 규칙: 뛴 값이 18일 안에 사라지고(배지 없음) 다시 나온 값이 4분의 1 밑이거나 21일 넘게 안 나옴
  //      + 그때 이미 30일 넘게 팔리던 형제가 있고, 값이 형제 하나와 같거나 형제 합의 0.9배 이상 → 뒤 값(없으면 앞 값·0)으로.
  //   아직 안 꺼진 계단은 손대지 않는다 — 겔마스크 8개국에서 '형제와 같거나 형제 합만 한 첫 배지' 11개 중 9개는 그 뒤로도 유지된 진짜 판매였다(지우면 신제품 초기 신호를 놓친다).
  //      10배 넘게 뛰어 5만 이상이거나 형제 값을 그대로 단 1만 이상만 '의심'으로 적는다. 다음 회차가 36개월을 다시 받으니 꺼지면 그때 저절로 고쳐진다.
  //   시험: 우리 트래커의 날짜별 배지(5개국 · 2026-08~12 · 1천 이상 1,174개 상품)에 ①을 대면 진짜 급증(빅딜데이·블프로 30일 뛴 것)은 하나도 안 걸렸다.
  const BD = 1440, SHORT = 18 * BD, KNOW = () => Math.floor(Date.now() / 60000) - 21564000;
  const lvl = (h, t) => { let v = 0; for (let i = 0; i + 1 < h.length && h[i] <= t; i += 2) v = h[i + 1] > 0 ? h[i + 1] : 0; return v; };
  // h = [분, 값, 분, 값 …](제자리에서 고친다) · sibs = 같은 부모 다른 상품들의 원래 이력 → [{t0, t1, v, rep, b, why, sb}] (why: 30 · fam · ?)
  W.fixHist = (h, sibs, now) => {
    const out = [], n = h.length >> 1, T = i => h[2 * i], V = i => h[2 * i + 1] > 0 ? h[2 * i + 1] : 0;
    // 형제 값: t 때 이미 30일 넘게 팔리던 형제의 그때 배지들
    const est = t => sibs.filter(s => lvl(s, t - 30 * BD) > 0).map(s => lvl(s, t)).filter(x => x > 0).sort((x, y) => y - x);
    const same = (v, a) => a.length > 0 && a.includes(v), fam = (v, a) => a.length > 0 && (a.includes(v) || v >= 0.9 * a.reduce((x, y) => x + y, 0));
    for (let i = 0; i < n; i++) {
      const v = V(i); if (v < 1000) continue;
      let b = 0;   // 뛰기 전 값 — 바로 앞이 빈칸이면 60일 안의 마지막 값
      for (let k = i - 1; k >= 0; k--) if (V(k) > 0) { if (k === i - 1 || T(i) - T(k + 1) <= 60 * BD) b = V(k); break; }
      if (b > v / 4) continue;
      let j = i + 1, gap = -1, af = -1;
      for (; j < n; j++) { const w = V(j); if (w >= v / 2) gap = -1; else if (w > 0) { af = j; break; } else if (gap < 0) gap = j; }
      const end = gap >= 0 ? T(gap) : af >= 0 ? T(af) : now, last = (gap >= 0 ? gap : af >= 0 ? af : n) - 1;
      if (end - T(i) > SHORT) continue;
      if (gap < 0 && af < 0) {   // 아직 안 꺼졌다 — 적기만
        const a = est(T(i)); if ((v >= 50000 && b <= v / 10) || (v >= 10000 && same(v, a))) out.push({t0: T(i), t1: now, v, rep: v, b, why: '?', sb: a.slice(0, 4)});
        continue;
      }
      let why = '', rep = 0; const kin = () => v >= 2000 && [T(i), (T(i) + end) / 2, end - 1].some(t => fam(v, est(t)));
      // 이력의 맨 첫 점(i = 0)은 그 앞을 모른다 — Keepa 가 그때부터 본 것일 수 있어 30일 합 규칙만으로는 못 가린다 → 형제 증거가 있어야
      if (af >= 0 && V(af) <= v / 4 && T(af) - T(i) <= SHORT) { if (i > 0) why = '30'; else if (kin()) why = 'fam'; rep = V(af); }
      else if (gap >= 0) {
        const back = af >= 0 && T(af) - T(gap) <= 90 * BD;
        if ((back ? V(af) <= v / 4 : now - T(gap) >= 21 * BD) && kin()) { why = 'fam'; rep = back ? V(af) : b; }
      }
      if (!why) continue;
      out.push({t0: T(i), t1: end, v, rep, b, why, sb: est(T(i)).slice(0, 4)});
      for (let k = i; k <= last; k++) if (V(k) >= v / 2) h[2 * k + 1] = rep;
      i = last;
    }
    return out;
  };
  // 나라마다 한 번 — 고친 상품이 1천 이상 상품의 15% 를 넘으면(규칙이나 Keepa 이력 형식이 이상한 것) 그 나라는 손대지 않고 적기만 한다.
  W.clean = () => {
    W.fix = W.fix || {}; const now = KNOW(), msg = [];
    for (const d in W.rows) {
      if (W.fix[d]) continue;   // build 를 두 번 불러도 한 번만
      try {   // 여기서 틀어져도 회차는 살린다 — 그 나라는 원래 이력 그대로 간다
        const es = Object.values(W.rows[d]), P = {}, orig = {}, L = []; let big = 0;
        es.forEach(e => { const o = e.o; orig[o.asin] = (o.monthlySoldHistory || []).slice(); (P[o.parentAsin || o.asin] = P[o.parentAsin || o.asin] || []).push(o.asin); });
        const done = [];
        es.forEach(e => { const o = e.o, h0 = orig[o.asin]; if (!h0.some((x, i) => i % 2 && x >= 1000)) return; big++;
          const h = h0.slice(), r = W.fixHist(h, P[o.parentAsin || o.asin].filter(a => a !== o.asin).map(a => orig[a]), now);
          if (r.some(x => x.why !== '?')) done.push([o, h]);
          r.forEach(x => L.push(Object.assign({a: o.asin, p: o.parentAsin || '', br: String(o.brand || ''), t: String(o.title || '')}, x))); });
        const over = done.length > Math.max(10, 0.15 * big);
        if (!over) done.forEach(([o, h]) => { o.monthlySoldHistory = h; });
        W.fix[d] = {n: done.length, big, over: over ? 1 : 0, L};
        msg.push(MK[d] + ' ' + done.length + '/' + big + (over ? ' 너무 많아 안 고침' : ''));
      } catch (e) {
        W.fix[d] = {n: 0, big: 0, over: 1, err: String(e && e.message || e).slice(0, 80), L: []};
        msg.push(MK[d] + ' 고침 실패(' + W.fix[d].err + ') — 원래 이력 그대로');
      }
    }
    window.__kwBF = W.fix[1] && !W.fix[1].over ? W.v : 0;   // 국면 미국 덤프의 bf 칸(phase_keepa.js) — phase.py 가 손으로 적은 고침표(BADGE_FIX)를 겹쳐 쓰지 않게
    return msg.join(' · ');
  };
  const fixText = () => {
    const D = k => Number.isFinite(k) ? new Date((k + 21564000) * 60000).toISOString().slice(0, 10) : '', c = s => String(s).replace(/[|\r\n~@]+/g, ' ').slice(0, 60);
    return Object.keys(W.fix || {}).map(d => { const F = W.fix[d];
      return ['S|' + d + '|' + F.n + '|' + F.big + '|' + F.over + (F.err ? '|' + c(F.err) : '')].concat(F.L.map(x => ['F', d, x.a, x.p, c(x.br), D(x.t0), D(x.t1), x.v, x.rep, x.b, x.why, x.sb.join(','), c(x.t)].join('|'))).join('\n'); }).join('\n');
  };

  // 세 계산을 한 번에 — mode = KBCH 의 'full'(36개월) | 'recent'(최근 두 완결 월 + 30일)
  W.build = mode => {
    const out = [];
    out.push('배지 고침 ' + W.clean());   // v11 — 세 계산이 읽기 전에
    // ① KBCH — 나라마다 A∪B 전부
    const ok = d => W.rows[d] && !W.bad[d];   // 불완전한 나라는 뺀다 — 지난 회차 값이 남는다
    if (Object.keys(W.bad).length) out.push('불완전 ' + Object.keys(W.bad).map(d => MK[d]).join(','));
    if (window.__KBK && W.tasks) {
      const byD = {}; for (const d in W.rows) if (ok(d)) byD[d] = Object.values(W.rows[d]).filter(e => e.a || e.b).map(e => e.o);   // v7: 진코스텍 질의(C)로만 받은 상품은 뺀다
      out.push('KBCH ' + window.__KBK.fromRows(W.tasks, Object.assign({}, W.opt, {mode: mode || W.opt.mode || 'full'}), byD));
      W.parts.kbch = window.__KBK.L.join('\n');
    }
    // ② 국면 미국 — A(국면 브랜드) + B 만(배지 한 번도 없음 · 15만 위 안) → 옛 질의 두 번과 같은 행
    if (window.KBPH && window.KBPH.fromObjs && ok(1)) {
      const L = low(US), es = Object.values(W.rows[1]).filter(e => L.has(String(e.o.brand || '').toLowerCase()));
      const A = es.filter(e => e.a).map(e => e.o), Bo = es.filter(e => !e.a && rankOf(e.o) > 0 && rankOf(e.o) <= RANK_NB).map(e => e.o);
      const Cj = Object.values(W.rows[1]).filter(e => e.c).map(e => e.o);   // v7: 진코스텍(추정) — 제조사 칸 질의
      window.KBPH.fromObjs(A, Bo, Cj); window.KBPH.dump();
      W.parts.us = document.getElementById('__dump').textContent;
      out.push('US A ' + A.length + ' NB ' + Bo.length + ' JC ' + Cj.length + ' fit ' + JSON.stringify(window.KBPH.fit || null));
    }
    // ③ 국면 유럽 5개국 · 일본 · 캐나다 — A(그 나라 국면 브랜드 목록)만 · 옛 질의와 같다
    if (window.KBPHEU && window.KBPHEU.fromObjs) {
      const sv = {};
      for (const d of [2, 3, 4, 8, 9, 5, 6]) {
        if (!ok(d)) continue;
        const L = low(phList(d)), A = Object.values(W.rows[d]).filter(e => e.a && L.has(String(e.o.brand || '').toLowerCase())).map(e => e.o);
        window.KBPHEU.fromObjs(A); out.push(window.KBPHEU.save(MK[d])); sv[MK[d]] = sessionStorage.getItem('kbeu_' + MK[d]) || '';
      }
      W.parts.eu = ['uk', 'de', 'fr', 'it', 'es'].map(m => sv[m]).filter(Boolean).join('\n') + '\n@@JPCA@@\n' + ['jp', 'ca'].map(m => sv[m]).filter(Boolean).join('\n');
    }
    return out.join(' | ');
  };
  // 한 덩어리 — 구획 표시 줄로 나눈다(week_recv.py 가 나눈다)
  const jh = t => { let h = 0; for (let i = 0; i < t.length; i++) h = (h * 31 + t.charCodeAt(i)) % 1000000007; return h; };
  W.bundle = () => {
    const P = W.parts, s = [];
    if (P.kbch) s.push('@@KBCH@@\n' + P.kbch);
    if (P.us) s.push('@@US@@\n' + P.us);
    if (P.eu) s.push('@@EU@@\n' + P.eu);
    if (W.fix) s.push('@@FIX@@\n' + fixText());
    s.push('@@USE@@\n' + JSON.stringify({q: W.opt.quota || null, spent: W.spent, sec: Math.round(((W.t1 || Date.now()) - W.t0) / 1000), c: W.use}));
    W.text = s.join('\n') + '\n@@END@@';
    return 'len ' + W.text.length + ' h ' + jh(W.text) + ' · 덩어리(2.2만 자) ' + Math.ceil(W.text.length / 22000);
  };
  W.show = (i, n) => {
    const t = W.text, k = n || Math.ceil(t.length / 22000), L = Math.ceil(t.length / k), c = t.slice(i * L, (i + 1) * L);
    let el = document.getElementById('__kwdump'); if (!el) { document.body.innerHTML = ''; el = document.createElement('pre'); el.id = '__kwdump'; el.style.whiteSpace = 'pre-wrap'; document.body.appendChild(el); }
    el.textContent = 'PART' + i + '|' + c.length + '|' + jh(c) + '|' + c.replace(/\n/g, '~') + '|ENDPART';
    return 'part ' + i + '/' + k + ' len ' + c.length + ' h ' + jh(c);
  };
  // 한도 재기용 — 나라별 받은 상품 수
  W.count = () => Object.keys(W.rows).map(d => MK[d] + ' ' + Object.keys(W.rows[d]).length).join(' · ');
  return 'kw v' + W.v + ' ready';
})();
