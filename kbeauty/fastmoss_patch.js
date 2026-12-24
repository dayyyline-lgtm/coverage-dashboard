/* kbeauty/fastmoss_patch.js — 패치·겔마스크 틱톡샵 미국 상품 전체 (2026-12-23 · 사용자 "패치류·겔마스크류 싹 정리해서 SKU 전체 동향 추적")
   FastMoss 상품 검색(/ko/product-rank · 로그인 탭)에서 검색어마다 '판매 수량' 순으로 쪽을 넘기며 화면이 부른 응답(/api/product/V2/search)만 엿듣는다 — API 를 직접 부르지 않는다.
   응답 한 줄(상품)에 그 구간 일별 판매량·판매액(trends)이 같이 온다 → 구간 = 한 번에 최대 30일. 구간을 이어 붙이면 상품마다 일별 시계열이 된다.
   쓰는 법: 이 파일을 붙여 넣고 → __PT.run(구간들[[시작,끝],…], 검색어들) → __PT.st() 가 done → __PT.text() 길이·해시 → 덤프 → kbeauty/patch.py
   멈추는 줄: 그 구간 판매량이 MIN 개 밑으로 내려가면 다음 쪽을 안 본다(꼬리). code 가 200 이 아니면(MSG_SAFE_0001 = 확인 창) 바로 멈춘다.
   ⚠ 2026-12-23 첫 시험: 쪽당 2초로 34쪽을 넘기자 확인 창이 떴다 → 쪽당 7~11초 + 20쪽마다 1분 쉼. 이 간격을 줄이지 말 것. 확인 창이 또 뜨면 그날은 받은 데까지만 쓴다.
   나라(2026-12-23 · 사용자 "지역도 미국만 하지 말고"): __PT.go(['GB','DE',…], 구간들, 검색어(없으면 P.KW[나라])) — 왼쪽 '국가' 칸을 눌러 바꾼다. 상품 열쇠 = 나라:상품번호(미국은 번호만) · 판매액은 현지 통화.
   받은 것은 칸마다 localStorage(__pt_items2)에 남긴다 — 페이지가 새로 열려도 이어받는다(끝낸 칸은 건너뛴다). */
(() => {
  const P = window.__PT = window.__PT && window.__PT.items ? window.__PT : {items: {}, log: [], cover: {}, done: {}, state: 'idle', stop: false};
  P.MIN = P.MIN || 100; P.MAXP = 40; P.nreq = P.nreq || 0;
  const save = () => { try { localStorage.setItem('__pt_items2', JSON.stringify({items: P.items, done: P.done, log: P.log})); P.sv = 'ok'; } catch (e) { P.sv = 'save-fail'; } };
  if (!Object.keys(P.items).length) { try { const o = JSON.parse(localStorage.getItem('__pt_items2') || 'null'); if (o) { P.items = o.items; P.done = o.done; P.log = o.log; } } catch (e) { /* */ } }
  if (!window.__ptw) { const w = new Worker(URL.createObjectURL(new Blob(['onmessage=e=>setTimeout(()=>postMessage(e.data[0]),e.data[1])'], {type: 'text/javascript'}))); const cb = {}; let id = 0;
    w.onmessage = e => { const f = cb[e.data]; delete cb[e.data]; if (f) f(); }; window.__ptw = ms => new Promise(r => { const i = ++id; cb[i] = r; w.postMessage([i, ms]); }); }
  const sl = ms => window.__ptw(ms);
  const pace = async () => { P.nreq++; await sl(7000 + Math.random() * 4000); if (P.nreq % 20 === 0) await sl(60000); };
  window.__pcap = window.__pcap || [];
  if (!window.__pth) { window.__pth = 1; const o = XMLHttpRequest.prototype.open, s = XMLHttpRequest.prototype.send;
    XMLHttpRequest.prototype.open = function (m, u) { this.__pu = u; return o.apply(this, arguments); };
    XMLHttpRequest.prototype.send = function (b) { this.addEventListener('load', () => { try { if (/product\/V2\/search/.test(this.__pu)) window.__pcap.push({b: JSON.parse(b), t: this.responseText}); } catch (e) { /* */ } }); return s.apply(this, arguments); }; }
  const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
  const wait = async (f, n) => { for (let i = 0; i < n; i++) { const r = f(); if (r) return r; await sl(200); } return null; };
  const resp = (kw, a, b, pg) => wait(() => window.__pcap.find(c => c.b.keywords === kw && (c.b.region || 'US') === P.reg && c.b.start_date === a && c.b.end_date === b && c.b.page === pg), 125);
  const setDates = async (a, b) => {
    let f = $('button[aria-label="시작일"]');
    if (!f) { const d = $$('button,[role=button]').find(e => /^날짜/.test(e.textContent.trim())); if (!d) return 'no-date-filter'; d.click(); f = await wait(() => $('button[aria-label="시작일"]'), 20); }
    if (!f) return 'no-field'; if (!$('button[aria-label="-1 month"]')) f.click();
    if (!(await wait(() => $('button[aria-label="-1 month"]'), 20))) return 'no-cal';
    const go = async day => { for (let i = 0; i < 40; i++) { const c = $('button[aria-label="' + day + '"]'); if (c && !c.disabled) { c.click(); await sl(400); return true; }
        if (c && c.disabled) return false; const x = $$('button[aria-label^="20"]')[0]; const nav = $('button[aria-label="' + (x && x.getAttribute('aria-label') > day ? '-1' : '+1') + ' month"]'); if (!nav || nav.disabled) return false; nav.click(); await sl(250); } return false; };
    if (!(await go(a))) return 'no-start'; if (!(await go(b))) return 'no-end';
    const ap = $$('button').find(e => e.textContent.trim() === '적용'); if (!ap) return 'no-apply'; ap.click(); return '';
  };
  P.reg = P.reg || 'US';
  P.RN = {US: '미국', GB: '영국', DE: '독일', FR: '프랑스', IT: '이탈리아', ES: '스페인', JP: '일본', ID: '인도네시아', VN: '베트남', TH: '태국', MY: '말레이시아', PH: '필리핀', SG: '싱가포르', MX: '멕시코', BR: '브라질'};
  const EN = ['eye patch', 'eye mask', 'hydrogel', 'collagen mask', 'gel mask'];
  P.KW = {US: ['eye patch', 'hydrogel mask', 'collagen mask', 'eye mask', 'gel mask'], GB: EN, MY: EN, PH: EN, SG: EN, ID: ['eye patch', 'eye mask', 'hydrogel', 'collagen mask', 'masker mata'],
    DE: ['eye patch', 'augenpads', 'augenmaske', 'hydrogel', 'collagen mask', 'kollagen maske'], FR: ['eye patch', 'patch yeux', 'masque yeux', 'hydrogel', 'collagen mask', 'masque collagène'],
    IT: ['eye patch', 'patch occhi', 'maschera occhi', 'hydrogel', 'idrogel', 'collagen mask', 'maschera collagene'], ES: ['eye patch', 'parches ojos', 'mascarilla ojos', 'hydrogel', 'hidrogel', 'collagen mask', 'mascarilla colágeno'],
    MX: ['eye patch', 'parches ojos', 'mascarilla ojos', 'hidrogel', 'hydrogel', 'mascarilla colágeno'], BR: ['eye patch', 'máscara olhos', 'hidrogel', 'hydrogel', 'máscara colágeno'],
    JP: ['アイパッチ', 'アイマスク', '目元 パック', 'ハイドロゲル', 'コラーゲン マスク', 'ゲルマスク'], VN: ['eye patch', 'mặt nạ mắt', 'hydrogel', 'mặt nạ collagen', 'mặt nạ thạch'], TH: ['eye patch', 'มาส์กตา', 'แผ่นมาส์กใต้ตา', 'hydrogel', 'มาส์กคอลลาเจน']};
  const setReg = async r => { const f = () => $$('button').find(e => /^국가/.test(e.textContent.trim())), n = P.RN[r]; if (!f()) return 'no-country'; if (f().textContent.trim() === '국가' + n) { P.reg = r; return ''; }
    f().click(); const o = await wait(() => $$('button').find(e => e.textContent.trim() === n), 25); if (!o) return 'no-region ' + r; o.click(); await sl(3500); if (!f() || f().textContent.trim() !== '국가' + n) return 'region-not-set ' + r; P.reg = r; return ''; };
  const setKw = kw => { const i = $('input[placeholder^="상품 검색"]') || $('input[type=text]'); if (!i) return false; Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(i, kw); i.dispatchEvent(new Event('input', {bubbles: true}));
    const b = $$('button').find(e => e.textContent.trim() === '검색'); if (!b) return false; b.click(); return true; };
  const take = (c, kw, a) => { const j = JSON.parse(c.t); if (j.code !== 200) return {bad: 'code ' + j.code + ' ' + (j.msg || '')}; const l = (j.data && j.data.list) || [];
    l.forEach(x => { if ((x.region || 'US') !== P.reg) return; const ik = (P.reg === 'US' ? '' : P.reg + ':') + x.product_id; const o = P.items[ik] = P.items[ik] || {id: ik, u: {}, g: {}, k: {}};
      o.t = String(x.title || '').replace(/<[^>]+>/g, ''); o.s = (x.shop_info && (x.shop_info.name || x.shop_info.shop_name)) || ''; o.sid = (x.shop_info && (x.shop_info.seller_id || x.shop_info.id)) || ''; o.c = x.category_name || ''; o.p = x.floor_price || 0; o.lt = x.launch_time || 0; o.tu = x.total_units_sold || 0; o.tg = x.total_gmv || 0; o.k[kw] = 1;
      (x.trends || []).forEach(r => { o.u[r.dt] = r.units_sold || 0; o.g[r.dt] = Math.round(r.gmv || 0); }); });
    return {n: l.length, total: j.data.total, last: l.length ? l[l.length - 1].units_sold : 0}; };
  P.go = (regs, wins, kw) => P.run(wins, kw || null, regs);
  P.run = (wins, kwIn, regs) => { regs = regs || ['US']; P.state = 'run'; P.stop = false; P.err = ''; P.wins = wins; P.t0 = Date.now();
    (async () => {
      for (const rg of regs) { const kws = kwIn || P.KW[rg];
       if (wins.every(([a]) => kws.every(k => P.done[(rg === 'US' ? '' : rg + '|') + a + '|' + k]))) continue;
       await pace(); { const e = await setReg(rg); if (e) throw Error(e); }
       for (const [a, b] of wins) {
        let ds = false;
        for (const kw of kws) { const key = (rg === 'US' ? '' : rg + '|') + a + '|' + kw; if (P.done[key]) continue; if (P.stop) return;
          await pace(); if (!setKw(kw)) throw Error('no-search'); await sl(2500);
          if (!ds) { const e = await setDates(a, b); if (e) throw Error(e); ds = true; }
          let pg = 1, tot = 0, c = await resp(kw, a, b, 1); if (!c) { ds = false; P.log.push(key + ' 응답 없음'); P.cur = key; const e = await setDates(a, b); if (!e) c = await resp(kw, a, b, 1); if (!c) throw Error('no-resp ' + key); ds = true; }
          let r = null;
          for (;;) { r = take(c, kw, a); if (r.bad) throw Error(r.bad + ' @' + key + ' p' + pg); tot = r.total; P.cur = key + ' p' + pg; window.__pcap.length = 0;
            if (r.last < P.MIN || pg * 10 >= tot || pg >= P.MAXP || P.stop) break;
            await pace();
            const cur = $('[class*=ProductTableFooter_pageButton][aria-current="page"]'), nx = cur && $$('[class*=ProductTableFooter_pageButton]').find(e => e.textContent.trim() === String(pg + 1)) ;
            if (!nx) throw Error('no-next @' + key + ' p' + pg); nx.click(); pg++; c = await resp(kw, a, b, pg);
            // 서버가 15초 안에 답을 못 주면 화면이 요청을 끊는다. 그 사이 서버엔 답이 만들어져 있어 앞 쪽을 눌렀다가 다시 누르면 바로 온다(2026-12-24)
            for (let q = 0; !c && q < 3 && !P.stop; q++) { P.nrt = (P.nrt || 0) + 1; await sl(12000); const bt = n => $$('[class*=ProductTableFooter_pageButton]').find(e => e.textContent.trim() === String(n)), pb = bt(pg - 1); if (!pb) break; pb.click(); await resp(kw, a, b, pg - 1); await sl(4000); const nb = bt(pg); if (!nb) break; nb.click(); c = await resp(kw, a, b, pg); }
            if (!c) throw Error('no-resp @' + key + ' p' + pg); }
          P.done[key] = {pg, tot, last: r.last}; P.log.push(key + ' ' + pg + '쪽/' + tot + '개 끝 ' + r.last); save(); } } }
    })().then(() => { P.nre = 0; P.state = 'done'; }).catch(async e => { P.err = String(e && e.message || e); save();
      // 화면이 응답을 놓친 것(no-resp · no-next)만 1분 쉬고 그 칸부터 다시(8번까지) — 확인 창·한도(code …)면 그대로 멈춘다
      if (/^no-(resp|next)/.test(P.err) && !P.stop && (P.nre = (P.nre || 0) + 1) <= 8) { P.log.push('다시 ' + P.nre + ': ' + P.err); P.state = 'wait'; await sl(60000); if (!P.stop) { P.run(wins, kwIn, regs); return; } }
      P.state = 'done'; }); return 'started'; };
  P.st = () => (P.state + ' ' + Math.round((Date.now() - (P.t0 || Date.now())) / 1000) + 's · 상품 ' + Object.keys(P.items).length + ' · 끝낸 칸 ' + Object.keys(P.done).length + ' · ' + (P.cur || '') + (P.err ? ' ERR ' + P.err : '') + ' · ' + P.log.slice(-6).join(' / ')).replace(/[=&?;]/g, '~');
  /* 덤프 — PT|1|날짜|구간들|n · 상품 줄 = id|샵|샵id|카테고리|가격|출시|총판매|총판매액|첫날|일별 판매량(36진)|일별 판매액($·36진)|제목 · END|n|해시(patch.py --tt 가 검산) */
  P.text = () => { const c = s => String(s == null ? '' : s).replace(/[|\n\r~]/g, ' ').trim(), b = v => v ? Math.round(v).toString(36) : '', out = [];
    const W = [...new Set(Object.keys(P.done).map(k => k.split('|').slice(-2)[0]))].sort().map(a => a + '~' + new Date(Date.parse(a) + 29 * 864e5).toISOString().slice(0, 10));
    Object.values(P.items).forEach(x => { const ds = Object.keys(x.u).filter(d => x.u[d] || x.g[d]).sort(); if (!ds.length) return;
      const d0 = ds[0], n = Math.round((Date.parse(ds[ds.length - 1]) - Date.parse(d0)) / 864e5) + 1, day = i => new Date(Date.parse(d0) + i * 864e5).toISOString().slice(0, 10), u = [], g = [];
      for (let i = 0; i < n; i++) { u.push(b(x.u[day(i)])); g.push(b(x.g[day(i)])); }
      out.push([x.id, c(x.s), c(x.sid), c(x.c), x.p, c(x.lt), x.tu, x.tg, d0, u.join(','), g.join(','), c(x.t).slice(0, 160)].join('|')); });
    const body = ['PT|1|' + new Date().toISOString().slice(0, 10) + '|' + W.join(',') + '|' + out.length].concat(out).join('\n');
    let h = 0; for (let i = 0; i < body.length; i++) h = (h * 31 + body.charCodeAt(i)) % 1000000007;
    return body + '\nEND|' + out.length + '|' + h; };
  return 'pt ready';
})();
