// 진코스텍(추정) 틱톡샵 상품 16개 — FastMoss 상품 상세 '최근 90일' 일별 (2026-12-14 · 사용자 "진코스텍 트렌드 왜 업데이트가 안 돼")
//   12/04 손으로 한 번 받은 뒤 아무 회차도 안 받아서 카드 아래 '틱톡샵 미국 · 같은 상품 라인 · 주별'이 12/03 에서 멈췄다 → 일요일 회차(RUNBOOK 1-c-4 끝)에 붙인다.
//   쓰는 법(로그인된 fastmoss.com 탭 · 아무 페이지): 이 파일을 붙여 넣고 → __JC.run() → __JC.st() 가 'done' 이면 → __JC.show() → get_page_text
//     → kbeauty/data/phase/add/<UTC 오늘>-tt-jc.txt 에 그대로 저장 → __JC.st() 가 준 len·h 와 맞춰 본다(phase.py sk_extra 가 가장 최근 파일을 읽는다).
//   화면이 부른 응답만 엿듣는다(상품 상세 → '최근 90일' 버튼 → /api/goods/v3/overview 의 chart_list) — API 를 직접 부르지 않는다.
//   줄: 상품ID|브랜드|이름|첫날|판매량 90개|판매액(USD 정수) 90개 — 상품을 더하려면 아래 L 에 한 줄(아마존 제조사 칸이 Jincostech 인 SKU 와 이름이 같은 틱톡샵 상품).
(() => {
  const L = `1731280687915962949|abib|[Abib Official] PDRN Firming Eye Patch (60 Patches)
1731400068557345349|abib|[Abib Official] PDRN Retinal, Collagen & Glutathione Eye Patch Duo/Trio
1732293120796430956|abib|[Abib] PDRN Retinal Eye Patch Glow Jelly 60pcs (StyleKorean)
1732370736733459062|mediheal|[MEDIHEAL] Retinol Collagen Eye Ampoule Patch
1732370659804811894|mediheal|[MEDIHEAL] Vita Collagen Eye Ampoule Patch
1732605423632552566|mediheal|[MEDIHEAL] PDRN Capsule Patch Peptide Multi Solution
1732477655251522166|mediheal|[MEDIHEAL] 24/7 Day & Night Eye Care Duo (Retinol + Vit C)
1732501139651793526|mediheal|[MEDIHEAL] Collagen Capsule Patch Retinol
1732501092600156790|mediheal|[MEDIHEAL] Collagen Capsule Patch Vitamin C
1732472240182628741|vt cosmetics|[VT COSMETICS] PDRN Hydrogel Eye Patch
1732490059406152069|vt cosmetics|[VT COSMETICS] Lift & Firm Eye DUO (PDRN Hydrogel Eye Patch)
1730641828535374632|mixsoon|[mixsoon] Bean Collagen Hydrogel Face Mask Sheet
1730965319944672040|mixsoon|[mixsoon] Collagen Hydrogel Eye Patches, 60ea
1730965627804357416|mixsoon|[mixsoon] Bean Hydrogel Eye Patches, 30 Pairs
1732205046976844584|mixsoon|[mixsoon] Bean Collagen Hydrogel Mask Duo (5 Masks)
1730969014456718120|mixsoon|[mixsoon] Cica Hyaluronic Hydrogel Under Eye Patch`.split('\n').map(l => l.split('|'));
  const J = window.__JC = {cap: [], out: {}, state: 'idle', text: ''};
  if (!window.__JCH) {
    window.__JCH = 1;
    const o = XMLHttpRequest.prototype.open, s = XMLHttpRequest.prototype.send;
    XMLHttpRequest.prototype.open = function (m, u) { this.__u = u; return o.apply(this, arguments); };
    XMLHttpRequest.prototype.send = function () {
      this.addEventListener('load', () => { try { if (/goods\/v3\/overview/.test(this.__u)) window.__JC.cap.push({u: String(this.__u), t: this.responseText}); } catch (e) { /* */ } });
      return s.apply(this, arguments);
    };
  }
  const sl = ms => new Promise(r => setTimeout(r, ms));
  J.run = () => {
    J.state = 'run'; J.out = {};
    (async () => {
      for (const [id, b, n] of L) {
        let res = 'fail';
        for (let t = 0; t < 2 && !res.startsWith('ok'); t++) {
          await window.next.router.push('/ko/dashboard'); await sl(2500); J.cap.length = 0;
          await window.next.router.push('/ko/e-commerce/detail/' + id);
          for (let k = 0; k < 60; k++) { await sl(300); if (location.pathname.includes(id) && J.cap.some(c => c.u.includes(id))) break; }
          await sl(1500);
          const lab = [...document.querySelectorAll('span.ant-radio-button-label')].find(e => /최근 90일|90 days/i.test(e.textContent));
          if (!lab) { res = 'no-90-button'; continue; }
          J.cap.length = 0; lab.click();
          let ov = null; for (let k = 0; k < 60 && !ov; k++) { await sl(300); ov = J.cap.find(c => c.u.includes(id)); }
          if (!ov) { res = 'no-response'; continue; }
          const cl = ((JSON.parse(ov.t) || {}).data || {}).chart_list || [];
          if (cl.length < 80) { res = 'short ' + cl.length; continue; }
          J.out[id] = {b, n, cl: cl.map(r => [r.dt, r.inc_sold_count || 0, Math.round(r.inc_sale_amount || 0)])};
          res = 'ok ' + cl.length + ' ' + cl[0].dt + '~' + cl[cl.length - 1].dt;
        }
        (J.out[id] = J.out[id] || {}).res = res;
        await sl(3000);
      }
      // 받은 날(UTC) 과 그 뒤는 뺀다 — 진행 중인 날
      const today = new Date().toISOString().slice(0, 10);
      J.text = L.filter(([id]) => J.out[id] && J.out[id].cl).map(([id, b, n]) => {
        const c = J.out[id].cl.filter(r => r[0] < today);
        return [id, b, n, c[0][0], c.map(r => r[1]).join(','), c.map(r => r[2]).join(',')].join('|');
      }).join('\n');
      J.state = 'done';
    })().catch(e => { J.state = 'done'; J.err = String(e && e.message || e); });
    return 'started · 상품 ' + L.length;
  };
  J.st = () => {
    let h = 0; for (let i = 0; i < J.text.length; i++) h = (h * 31 + J.text.charCodeAt(i)) % 1000000007;
    return J.state + (J.err ? ' ERR ' + J.err : '') + ' · ' + Object.entries(J.out).map(([k, v]) => k.slice(-4) + ':' + v.res).join(' ; ')
      + (J.state === 'done' ? ' · len ' + J.text.length + ' h ' + h + ' 줄 ' + (J.text ? J.text.split('\n').length : 0) + '/' + L.length : '');
  };
  J.show = () => { document.body.innerHTML = '<pre>' + J.text.replace(/&/g, '&amp;').replace(/</g, '&lt;') + '</pre>'; return 'shown ' + J.text.length; };
  return 'jc ready · 상품 ' + L.length;
})();
