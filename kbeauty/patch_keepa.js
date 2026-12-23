/* kbeauty/patch_keepa.js — 패치·겔마스크 SKU 전체(아마존 미국) · Keepa Product Finder (2026-12-23 · 사용자 "패치류·겔마스크류 싹 정리해서 SKU 전체 동향 추적")
   keepa.com #!finder 탭(미국 .com · 로그인)에 붙여 넣는다 → __PK.run() → __PK.st() 가 done → __PK.build({a,b1,b2}) → __PK.show(i) → get_page_text → kbeauty/patch.py
   질의 다섯(전부 '역대 월판매 배지 피크' 조건 · 월 200개 이상 팔린 적 있는 상품 · C 만 300):
     A 카테고리 = 눈가 마스크 11061971 · 주름 패드&패치 7730099011(아이패치가 섞여 있다)   ← 2026-12-23 여드름 패치 225284946011 · 코팩 7792936011 은 뺐다(사용자 "겔마스크 아닌 류들은 없애")
     B·G·C 카테고리 = 얼굴 마스크 11061121 + 제목 hydrogel / gel / collagen   (약 280 · 170 · 510줄)
     D 그 밖 스킨케어 카테고리 + 제목 patch   (약 600줄)
   한도 약 17%(4,400줄). 분류(아이패치·여드름패치·겔마스크 …)와 잡음 거르기는 patch.py 가 한다.
   나라(2026-12-23): __PK.use(2) 로 나라를 정하고(1 미 · 2 영 · 3 독 · 4 프 · 5 일 · 6 캐 · 8 이 · 9 스) __PK.run(질의들) — 행은 나라마다 따로(P.R[나라]) · build·show 는 지금 나라.
   판매량 식 = phase_keepa.js 와 같다: 그달 마지막 7일 배지 중앙값 → 배지 구간 안 자리를 그달 평균 순위로(부모 단위) → 배지 없는 달은 옵션당 49개 상한.
   곡선 {a,b1,b2} = 그 주 국면 회차(data/phase/<날짜>.json fit) 값을 그대로 넣는다(잣대를 바구니와 같게). */
(() => {
  if (!window.__pkw) { const w = new Worker(URL.createObjectURL(new Blob(['onmessage=e=>setTimeout(()=>postMessage(e.data[0]),e.data[1])'], {type: 'text/javascript'}))), cb = {}; let id = 0;
    w.onmessage = e => { const f = cb[e.data]; delete cb[e.data]; if (f) f(); }; window.__pkw = ms => new Promise(r => { const i = ++id; cb[i] = r; w.postMessage([i, ms]); }); }
  const sl = ms => window.__pkw(ms), P = window.__PK = window.__PK || {rows: {}, R: {}, dom: 1, log: [], state: 'idle'};
  P.use = d => { P.dom = d; P.rows = P.R[d] = P.R[d] || {}; return 'dom ' + d + ' rows ' + Object.keys(P.rows).length; };
  const gg = () => { const c = document.querySelector('.ag-root-wrapper'); return c && c.__agComponent && c.__agComponent.gridApi; };
  const sg = () => { const g = gg(); if (!g) return ''; const n = g.getDisplayedRowCount(), r = n > 0 ? g.getDisplayedRowAtIndex(0) : null; return n + '|' + (r && r.data ? r.data.asin : ''); };
  const F = (f, pk) => ({f: Object.assign({productType: {values: ['0'], filterType: 'set'}, monthlySoldPeak: {filterType: 'number', type: 'greaterThanOrEqual', filter: pk, filterTo: null}}, f), s: [{colId: 'monthlySold', sort: 'desc'}], t: 'g'});
  const C = ids => ({categories: {filterType: 'autocomplete', filter: ids.join('###'), type: 'isOneOf'}}), T = t => ({title: {filterType: 'text', type: 'contains', filter: t}});
  P.Q = [['A', F(C(['11061971', '7730099011']), 200)], ['B', F({...C(['11061121']), ...T('hydrogel')}, 200)], ['G', F({...C(['11061121']), ...T('gel')}, 200)],
    ['C', F({...C(['11061121']), ...T('collagen')}, 300)], ['D', F({...C(['11062031', '11060711', '21481429011', '7792277011', '13861662011', '23430160011', '7792493011']), ...T('patch')}, 200)]];
  const slim = o => { const s = o.stats || {}, k = {}; ['current', 'avg30', 'avg90', 'avg180', 'avg365'].forEach(x => { if (s[x]) k[x] = s[x]; });
    return {asin: o.asin, parentAsin: o.parentAsin, brand: o.brand, title: o.title, msh: o.monthlySoldHistory || [], hr: o.historicalSalesRankAverages || [], stats: k, ref: o.salesRankReference, man: o.manufacturer || '', itk: o.itemTypeKeyword || '',
      leaf: (o.categoryTree || []).slice(-1)[0] || {}, ls: o.listedSince || o.trackingSince || 0, no: o.COUNT_NEW_current, seller: (o.buyBoxSellerIdHistory || []).slice(-1)[0] || ''}; };
  // 화면 표에 채워진 줄을 거둔다 — 줄 한두 개가 끝내 안 와도 붙잡고 있지 않고, 끝에 빠진 쪽만 다시 연다(2026-12-23 · 전엔 쪽마다 1분씩 기다렸다)
  P.sweep = (tag, a, b) => { const g = gg(), DM = P.dom, N = g.getDisplayedRowCount(); let c = 0; const m = []; for (let i = a || 0; i < Math.min(b || N, N); i++) { const r = g.getDisplayedRowAtIndex(i); if (!r || !r.data || !r.data.asin || r.data.domainId !== DM) { m.push(i); continue; } const e = P.rows[r.data.asin] || (P.rows[r.data.asin] = {o: slim(r.data), q: {}}); e.q[tag] = 1; c++; } return [c, m, N]; };
  P.run = qs => { qs = qs || (P.dom === 1 ? P.Q : P.QM[P.dom]); P.state = 'run'; P.stop = false; P.err = ''; P.t0 = Date.now(); (async () => {
    for (const [tag, q] of qs) { const DM = P.dom; localStorage.setItem('domain', String(DM));
      const prev = sg(); location.hash = '#!finder'; await sl(1200); location.hash = '#!finder/' + encodeURIComponent(JSON.stringify(q)); let g, ok = false;
      for (let i = 0; i < 90 && !ok; i++) { await sl(500); g = gg(); if (!g || (sg() === prev && i < 12)) continue; const r = g.getDisplayedRowCount() > 0 && g.getDisplayedRowAtIndex(0); ok = !!(r && r.data && r.data.asin && r.data.domainId === DM); }
      if (!ok) { P.log.push(DM + ':' + tag + ' 표 없음(0개·나라·한도 확인)'); continue; }
      await sl(1000); const N = g.getDisplayedRowCount(), pages = Math.min(P.maxp || 999, g.paginationGetTotalPages());
      for (let p = 0; p < pages; p++) { if (P.stop) break; if (p > 0) g.paginationGoToPage(p); let m = []; for (let k = 0; k < 30; k++) { m = P.sweep(tag, p * 100, p * 100 + 100)[1]; if (!m.length || (k > 8 && m.length < 4)) break; await sl(400); } P.cur = tag + ' ' + (p + 1) + '/' + pages; await sl(300); }
      let w = P.sweep(tag, 0, pages * 100); for (let t = 0; t < 3 && w[1].length; t++) { for (const p of [...new Set(w[1].map(i => Math.floor(i / 100)))]) { g.paginationGoToPage(p); await sl(2500); } w = P.sweep(tag, 0, pages * 100); }
      P.log.push(DM + ':' + tag + ' ' + w[0] + '/' + N + ' miss ' + w[1].length); if (pages > 1) g.paginationGoToPage(0); await sl(1500); }
    P.state = 'done'; P.t1 = Date.now(); })().catch(e => { P.state = 'done'; P.err = String(e && e.message || e); }); return 'go'; };
  P.many = async doms => { P.mst = 'run'; for (const d of doms) { P.use(d); P.run(); while (P.state !== 'done') await sl(500); } P.mst = 'done'; };      // __PK.many([1,2,3,6,4,8,9,5])
  /* 나라별 질의 — A 눈가 마스크·패치 카테고리 전부(피크 50↑) · W 주름패치 카테고리 중 제목 eye(스페인은 전부) · F 얼굴 마스크 카테고리 + 제목 겔·콜라겐(콜라겐은 피크 100↑). ⚠ 제목 '포함'은 낱말 단위다 — 'collag' 처럼 잘라 넣으면 0개 */
  const CT = (ids, t, pk) => F(t ? {...C(ids), ...T(t)} : C(ids), pk || 50), fc = (id, ts) => ts.map(([t, pk], i) => ['F' + (i + 1), CT([id], t, pk)]);
  P.QM = {2: [['A', CT(['18918423031'])], ['W', CT(['27928846031'], 'eye')], ...fc('344268031', [['hydrogel'], ['gel'], ['collagen', 100]])],
    3: [['A', CT(['20633021031'])], ...fc('161313031', [['hydrogel'], ['gel'], ['kollagen', 100], ['collagen', 100]])],
    4: [['A', CT(['2953179031'])], ...fc('838555031', [['hydrogel'], ['gel'], ['collagène', 100], ['collagen', 100]])],
    9: [['A', CT(['20623707031'])], ['W', CT(['27928820031'])], ...fc('6397967031', [['hidrogel'], ['hydrogel'], ['gel'], ['colágeno', 100], ['collagen', 100]])],
    8: [['A', CT(['27928841031', '6306958031'])], ...fc('6306971031', [['hydrogel'], ['idrogel'], ['gel'], ['collagene', 100], ['collagen', 100]])],
    6: [['A', CT(['23738265011'])], ['W', CT(['23738264011', '16735203011'], 'eye')], ...fc('6344762011', [['hydrogel'], ['gel'], ['collagen', 100]])],
    5: [['A', CT(['5263228051', '5263253051'])], ...fc('170159011', [['ゲル'], ['ハイドロゲル'], ['コラーゲン', 100]])]};
  P.st = () => ((P.mst || '') + ' ' + P.state + ' ' + (P.cur || '') + ' rows ' + Object.entries(P.R).map(([d, r]) => d + ':' + Object.keys(r).length).join(' ') + ' ' + (P.err || '') + ' ' + P.log.join(' / ')).replace(/[=&?;]/g, '~');
  const H = t => { let h = 0; for (let i = 0; i < t.length; i++) h = (h * 31 + t.charCodeAt(i)) % 1000000007; return h; };
  P.build = CV => {
    const KM = k => (k + 21564000) * 60000, now = Date.now(), td = new Date(), months = [], ML = [];
    for (let j = 35; j >= 0; j--) { const d = new Date(Date.UTC(td.getUTCFullYear(), td.getUTCMonth() - j, 1)); months.push([d.getTime(), Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 1)]); ML.push(d.toISOString().slice(0, 7)); }
    const med = a => { a.sort((x, y) => x - y); const n = a.length; return n ? (n % 2 ? a[(n - 1) / 2] : (a[n / 2 - 1] + a[n / 2]) / 2) : 0; };
    const atK = (h, t) => { let v = 0; for (let i = 0; i < h.length; i += 2) { if (KM(h[i]) > t) break; v = Math.max(h[i + 1], 0); } return v; };
    const ms = h => months.map(([s, e]) => { e = Math.min(e, now); if (e <= s) return 0; const a = []; for (let k = 0; k < 7; k++) { const t = e - 1 - k * 864e5; if (t < s) break; a.push(atK(h, t)); } return Math.round(med(a)); });
    const prices = st => { const w = k => { if (!st[k]) return -1; for (const i of [18, 1, 0]) { const v = st[k][i]; if (v > 0) return v; } return -1; };
      const p30 = w('avg30'), p90 = w('avg90'), p180 = w('avg180'), p365 = w('avg365'), cur = w('current'), ok = (x, r) => x > 0 && r > 0 && x < r * 3 && x > r / 3, a = p30 > 0 ? p30 : cur;
      let s2 = (p90 > 0 && p30 > 0) ? (90 * p90 - 30 * p30) / 60 : p90; if (!ok(s2, p90)) s2 = p90 > 0 ? p90 : a;
      let s3 = (p180 > 0 && p90 > 0) ? (180 * p180 - 90 * p90) / 90 : p180; if (!ok(s3, p180)) s3 = p180 > 0 ? p180 : s2;
      let s4 = (p365 > 0 && p180 > 0) ? (365 * p365 - 180 * p180) / 185 : p365; if (!ok(s4, p365)) s4 = p365 > 0 ? p365 : s3; return [a, s2, s3, s4].map(Math.round); };
    const hiOf = v => v < 100 ? 100 : v < 1000 ? v + 100 : v < 10000 ? v + 1000 : v < 100000 ? v + 10000 : v * 2, X0 = Math.log(1000), XL = Math.log(20), XH = Math.log(30000);
    const f = x => Math.exp(CV.a + CV.b1 * Math.min(x, X0) + CV.b2 * Math.max(0, x - X0)), cur = r => { const x = Math.log(r); return x < XL ? f(XL) * Math.pow(20 / r, 0.35) : x > XH ? f(XH) * Math.pow(30000 / r, 1.4) : f(x); };
    const R = Object.values(P.rows).map(e => { const o = e.o, s = o.stats, c = s.current || [], a30 = (s.avg30 || [])[3]; const r = {o, q: Object.keys(e.q).join(''), p: o.parentAsin || o.asin, mf: ms(o.msh), pr: prices(s)}; r.m = r.mf.slice();
      r.rk = months.map(([t], j) => { let x; if (j < 35) { const d = new Date(t), M = d.getUTCFullYear() * 12 + d.getUTCMonth(); x = o.hr[((M % 36) + 36) % 36]; } else x = a30 > 0 ? a30 : c[3]; return x > 0 ? x : 0; }); return r; });
    const G = months.map((_, j) => { const g = {}; R.forEach(r => { const rk = r.rk[j]; if (!(rk > 0) || !(r.mf[j] > 0)) return; const k = r.p + '|' + Math.round(rk), o = g[k] = g[k] || {p: r.p, rk, lo: 0, hi: 0, kids: []}; o.lo += r.mf[j]; o.hi += hiOf(r.mf[j]); o.kids.push(r); }); return Object.values(g); });
    const off = {}, ko = {}; for (let j = 0; j < 35; j++) G[j].forEach(g => { if (g.lo >= 50) (off[g.p] = off[g.p] || []).push(Math.log(Math.sqrt(g.lo * g.hi) / cur(g.rk))); });
    for (const p in off) ko[p] = off[p].length >= 4 ? med(off[p]) : 0;
    for (let j = 0; j < 36; j++) { G[j].forEach(g => { const e = Math.min(Math.max(Math.exp(ko[g.p] || 0) * cur(g.rk), g.lo), g.hi * 0.999); g.kids.forEach(r => { r.m[j] = Math.round(e * r.mf[j] / g.lo); }); });
      const Z = {}; R.forEach(r => { const rk = r.rk[j]; if (!(rk > 0)) return; const k = r.p + '|' + Math.round(rk), o = Z[k] = Z[k] || {p: r.p, rk, bad: 0, kids: []}; if (r.mf[j] > 0) o.bad = 1; o.kids.push(r); });
      Object.values(Z).forEach(g => { if (g.bad) return; const e = Math.min(Math.exp(ko[g.p] || 0) * cur(g.rk), 49 * g.kids.length); if (e >= 1) g.kids.forEach(r => { r.m[j] = Math.round(e / g.kids.length); }); }); }
    const cl = (s, n) => String(s || '').normalize('NFKC').replace(/[|\r\n\t]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, n), b36 = a => a.map(x => x ? x.toString(36) : '').join(',');
    const L = R.sort((x, y) => (y.m[32] + y.m[33] + y.m[34]) - (x.m[32] + x.m[33] + x.m[34])).map(r => { const o = r.o, c = o.stats.current || []; let fi = ''; for (let i = 1; i < o.msh.length; i += 2) if (o.msh[i] > 0) { fi = new Date(KM(o.msh[i - 1])).toISOString().slice(0, 7); break; }
      return [o.asin, r.p === o.asin ? '' : r.p, r.q, cl(o.brand, 30), cl(o.man, 40), o.leaf.catId || '', cl(o.itk, 40), fi, o.ls ? new Date(KM(o.ls)).toISOString().slice(0, 7) : '', r.pr.join(','), c[17] || 0, c[16] || 0, c[3] || 0, [0, 30, 60, 90, 120, 150, 365, 395, 425].map(d => atK(o.msh, now - d * 864e5)).join(','), b36(r.m), b36(r.mf), cl(o.title, 130)].join('|'); });
    const head = 'PK|' + P.dom + '|' + new Date(now).toISOString().slice(0, 10) + '|' + ML[0] + '|' + L.length + '|' + JSON.stringify(CV); P.text = [head].concat(L).join('\n'); P.text += '\nEND|' + (L.length + 1) + '|' + H(P.text); return 'lines ' + L.length + ' len ' + P.text.length + ' h ' + H(P.text); };
  P.show = (i, n) => { n = n || 24000; const s = i == null ? P.text : P.text.slice(i * n, (i + 1) * n); document.body.innerHTML = '<main><article><pre id="__d"></pre></article></main>'; document.getElementById('__d').textContent = 'BEGIN>>' + s.replace(/\n/g, '~~') + '<<FIN'; return 'shown ' + s.length + ' h ' + H(s) + ' / ' + Math.ceil(P.text.length / n); };
  return 'pk ready';
})();
