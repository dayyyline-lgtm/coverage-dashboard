/* 방한 외래관광객 — 같은 달 3개년 카드(2026-12-11 · 사용자 "방한 외래객 월간 트래커 · 대시보드로").
   호텔·카지노·면세 8종목 종목 페이지 손익 탭 `#spTour`. 데이터는 TOURISM 블록 그대로(fetch_tourism.py · refresh.yml 이 매달 25일부터 자동 반영).
   사용자 저장 형식: 국가·항목 탭 + 최근 3개년 같은 달 묶음 막대 + 올해 막대 위 YoY% + KPI 3개(최신월·누계·전년 연간) — 차트 1개.
   빈칸 규칙: 보여 주는 3개년 안에 빈 달이 끼면 그 탭을 안 띄운다(끝에서 아직 공표 전인 달만 잘라 낸다 — 속보 달의 미국·캐나다 등). */
const TOUR_STOCKS = new Set(["파라다이스","롯데관광개발","GKL","호텔신라","GS피앤엘","서부T&D","현대백화점","신세계"]);
let tourSt = (()=>{ try{ return JSON.parse(localStorage.getItem("tourSt")||"{}")||{}; }catch(e){ return {}; } })();
const tourSave = ()=>{ try{ localStorage.setItem("tourSt", JSON.stringify(tourSt)); }catch(e){} };
const tourMan = v=>v==null?"—":v>=1e4?(v/1e4).toLocaleString("ko-KR",{minimumFractionDigits:1,maximumFractionDigits:1})+"만":Math.round(v).toLocaleString("ko-KR");
const tourEok = v=>v==null?"—":v>=1e4?(v/1e4).toLocaleString("ko-KR",{minimumFractionDigits:2,maximumFractionDigits:2})+"조":Math.round(v).toLocaleString("ko-KR")+"억";

/* 항목 → 하위 탭(계열). 계열 = {k, lab, M:[YYYYMM], v:[], unit, fmt} */
function tourItems(){
  const T = TOURISM, M = T.months||[], out = [];
  const ppl = {unit:"명", fmt:tourMan};
  const vis = [{k:"all", lab:"전체", M, v:T.total, ...ppl}];
  const N = T.nat;
  if(N && N.months && N.v){
    const at = Object.fromEntries(N.months.map((m,i)=>[m,i])), codes = Object.keys(N.v);
    const row = c=>M.map(m=>at[m]==null?null:N.v[c][at[m]]);
    const rows = codes.map(c=>({k:c, lab:(N.names||{})[c]||c, M, v:row(c), ...ppl}));
    rows.push({k:"etc", lab:"그 밖", M, ...ppl, v:M.map((m,j)=>at[m]==null||codes.some(c=>N.v[c][at[m]]==null)||T.total[j]==null?null:Math.max(0,T.total[j]-codes.reduce((t,c)=>t+(N.v[c][at[m]]||0),0)))});
    vis.push(...rows);
  }
  out.push({k:"vis", lab:"방한객 · 국적", subs:vis});
  const P = T.ports;
  if(P && P.v) out.push({k:"port", lab:"입국 공항·항구", subs:P.names.map((n,i)=>({k:P.keys[i], lab:n, M, v:P.v[i], ...ppl}))});
  const C = T.card;
  if(C && C.months && C.v) out.push({k:"card", lab:"외국인 카드 소비", subs:[{k:"all", lab:"전체", M:C.months, v:C.v, unit:"원", fmt:tourEok}]});
  return out;
}

/* 끝의 아직 공표 전인 달(null)을 잘라 내고, 그 앞 3개년(1월~)에 빈 달이 있으면 null — 차트에 빈칸을 안 만든다 */
function tourTrim(s){
  let li = s.v.length-1; while(li>=0 && s.v[li]==null) li--;
  if(li<0) return null;
  const y = +s.M[li].slice(0,4), i0 = s.M.indexOf(`${y-2}01`);
  if(i0<0) return null;
  for(let j=i0;j<=li;j++) if(s.v[j]==null) return null;
  return {...s, li, y, mo:+s.M[li].slice(4,6)};
}

function renderTourism(name, host){
  if(!host || typeof TOURISM==="undefined" || !TOURISM.total || !TOUR_STOCKS.has(name)) return;
  const items = tourItems().map(it=>({...it, subs:it.subs.map(tourTrim).filter(Boolean)})).filter(it=>it.subs.length);
  if(!items.length){ host.innerHTML=""; return; }
  const it = items.find(x=>x.k===tourSt.i) || items[0];
  // 하위 탭 순서 = 최신 달 값 큰 순(전체·그 밖은 앞뒤 고정)
  const ref = Math.min(...it.subs.map(x=>x.li));   // 모두가 있는 마지막 달 값으로 줄 세운다(속보 달엔 미국·캐나다가 한 달 늦다)
  const subs = it.subs.slice().sort((a,b)=>(a.k==="all")?-1:(b.k==="all")?1:(a.k==="etc")?1:(b.k==="etc")?-1:(b.v[ref]||0)-(a.v[ref]||0));
  const s = subs.find(x=>x.k===(tourSt.s||{})[it.k]) || subs[0];
  const FL = TOURISM.flash && TOURISM.flash.ym===s.M[s.li] && it.k!=="card" ? TOURISM.flash : null;
  const by = {}; s.M.forEach((m,i)=>{ by[m]=s.v[i]; });
  const ym = (y,m)=>`${y}${String(m).padStart(2,"0")}`;
  const sum = (y,m1,m2)=>{ let t=0; for(let m=m1;m<=m2;m++){ const v=by[ym(y,m)]; if(v==null) return null; t+=v; } return t; };
  const pct = (a,b)=>a!=null&&b>0?(a/b-1)*100:null;
  const pc = v=>v==null?"—":`<span class="${v>0?"up":v<0?"down":""}">${v>0?"+":""}${v.toFixed(1)}%</span>`;
  const Y = s.y, mo = s.mo, f = s.fmt, u = s.unit;
  const cur = by[ym(Y,mo)], curP = by[ym(Y-1,mo)], ytd = sum(Y,1,mo), ytdP = sum(Y-1,1,mo), fy = sum(Y-1,1,12), fyP = sum(Y-2,1,12);
  const nm = mo%12+1, nxt = `${nm}월분은 보통 ${nm%12+1}월 말`;   // 한국관광공사 = 그달 말에 전월분(10월분 11/26 · 9월분 10/28)
  const btn = (k,v,t,on)=>`<button data-tour${k}="${attr(v)}" class="${on?"active":""}">${attr(t)}</button>`;
  const lab = t=>`<span class="g" style="font-size:11.5px;align-self:center;padding:0 6px 0 2px">${t}</span>`;
  const kpi = (k,v,d)=>`<div class="kpi" style="padding:12px 14px"><div class="k">${k}</div><div class="v" style="font-size:21px">${v}<small>${u}</small></div><div class="d">${d}</div></div>`;
  let h = `<div class="sub-h">방한 외래관광객 — 같은 달 3개년 <span class="th-sub" style="display:inline">${it.k==="card"?"외국인 신용카드 관광소비(전국) · 간편결제·현금 제외":"한국관광통계(법무부 출입국 · 승무원 제외 · 교포 포함)"} · 한국관광 데이터랩 · ${String(Y)}.${mo}까지 · 갱신 ${fmtUpd(TOURISM.asOf)} · 다음 발표: ${nxt}</span></div>`
    + `<div style="display:flex;flex-direction:column;gap:6px;margin-bottom:8px">`
    + `<div class="seg" style="margin-bottom:0">${lab("항목")}${items.map(x=>btn("i",x.k,x.lab,x.k===it.k)).join("")}</div>`
    + (subs.length>1?`<div class="seg" style="margin-bottom:0">${lab(it.k==="vis"?"국적":"구분")}${subs.map(x=>btn("s",x.k,x.lab,x.k===s.k)).join("")}</div>`:"")
    + `</div>`
    + `<div class="kpis" style="grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:6px 0 10px">`
    + kpi(`${Y}년 ${mo}월${FL?" (속보)":""}`, f(cur), `작년 같은 달 ${f(curP)}${u} · YoY ${pc(pct(cur,curP))}`)
    + kpi(`${Y}년 1~${mo}월 누계`, f(ytd), `작년 같은 기간 ${f(ytdP)}${u} · YoY ${pc(pct(ytd,ytdP))}`)
    + kpi(`${Y-1}년 연간`, f(fy), `${Y-2}년 ${f(fyP)}${u} · YoY ${pc(pct(fy,fyP))}`)
    + `</div><div id="tourBars" class="chart-box"></div>`
    + `<p class="note">${it.k==="vis"&&s.k==="etc"?"그 밖 = 총계 − 상위 12개국. ":""}${it.k==="port"?"입국한 공항·항구 기준 — 아홉 곳 합이 총계와 한 명까지 같다. ":""}${it.k==="card"?"문체부 '관광 분야 카드 소비액' 합계와 같은 값. 업종별(쇼핑·숙박·의료웰니스·식음료)은 트렌드 탭 '외국인 카드 관광소비 · 업종별'(2025년 이전은 추정). ":""}${FL?`${mo}월은 문체부 보도자료 속보치(누계 − 데이터랩 앞 달) — 데이터랩 공식치가 올라오면 저절로 바뀐다. `:""}수집은 자동(매달 25일부터 지난달이 들어올 때까지 매시간 확인). 긴 시계열은 트렌드 탭 '방한 외래관광객'.</p>`;
  host.innerHTML = h;
  tourBars(host.querySelector("#tourBars"), {by, Y, f, u, flash:FL?ym(Y,mo):null, lab:it.k==="card"?"카드 소비":s.lab});
  host.querySelectorAll("[data-touri]").forEach(b=>b.onclick=()=>{ tourSt.i=b.dataset.touri; tourSave(); renderTourism(name, host); });
  host.querySelectorAll("[data-tours]").forEach(b=>b.onclick=()=>{ tourSt.s=Object.assign({},tourSt.s,{[it.k]:b.dataset.tours}); tourSave(); renderTourism(name, host); });
}

/* 같은 달 3개년 묶음 막대 — 올해는 강조색, 작년·재작년은 회색 두 톤. 올해 막대 위 = YoY(작년 같은 달 대비). */
function tourBars(el, o){
  if(!el) return;
  const {by, Y, f} = o, ys = [Y-2, Y-1, Y], ym = (y,m)=>`${y}${String(m).padStart(2,"0")}`;
  const W = Math.max(320, Math.min(980, el.clientWidth||760)), H = 240, p = {l:48, r:10, t:24, b:34}, nar = W<520;
  const gW = (W-p.l-p.r)/12, bw = Math.min(18, (gW-6)/3);
  const vals = ys.flatMap(y=>Array.from({length:12},(_,i)=>by[ym(y,i+1)]||0)), hi = Math.max(...vals)*1.16||1;
  const yOf = v=>H-p.b-v/hi*(H-p.t-p.b), xOf = (mi,yi)=>p.l+mi*gW+(gW-bw*3)/2+yi*bw;
  const shade = yi=>yi===2?"var(--accent)":yi===1?"color-mix(in srgb, var(--muted) 60%, var(--panel))":"color-mix(in srgb, var(--muted) 30%, var(--panel))";
  const st = (()=>{ const r=hi/4, mg=Math.pow(10,Math.floor(Math.log10(r))); return [1,2,2.5,5,10].map(x=>x*mg).find(x=>x>=r)||r; })();
  let g = `<svg viewBox="0 0 ${W} ${H}" width="100%" style="display:block" role="img" aria-label="${attr(o.lab)} 같은 달 3개년">`;
  for(let v=0; v<=hi; v+=st) g += `<line x1="${p.l}" x2="${W-p.r}" y1="${yOf(v).toFixed(1)}" y2="${yOf(v).toFixed(1)}" stroke="var(--line-soft)"/><text x="${p.l-5}" y="${(yOf(v)+3.5).toFixed(1)}" text-anchor="end" font-size="10" fill="var(--muted2)">${f(v)}</text>`;
  for(let mi=0; mi<12; mi++){
    g += `<text x="${(p.l+mi*gW+gW/2).toFixed(1)}" y="${H-p.b+14}" text-anchor="middle" font-size="10.5" fill="var(--muted2)">${mi+1}${nar?"":"월"}</text>`;
    ys.forEach((y,yi)=>{ const v = by[ym(y,mi+1)]; if(v==null) return;
      const x = xOf(mi,yi), fl = o.flash===ym(y,mi+1);
      g += `<rect x="${x.toFixed(1)}" y="${yOf(v).toFixed(1)}" width="${(bw-1.5).toFixed(1)}" height="${Math.max(0,yOf(0)-yOf(v)).toFixed(1)}" rx="1.5" fill="${shade(yi)}"${fl?' stroke="var(--text)" stroke-width="1" stroke-dasharray="3 2"':""}/>`;
      if(yi===2){ const pv = by[ym(y-1,mi+1)];
        if(pv>0){ const d = (v/pv-1)*100;
          g += `<text x="${(x+bw/2).toFixed(1)}" y="${(yOf(v)-4).toFixed(1)}" text-anchor="middle" font-size="${nar?8:9.5}" font-weight="700" fill="${d>=0?"var(--up)":"var(--down)"}">${d>=0?"+":""}${Math.round(d)}%</text>`; } } });
  }
  g += `</svg>`;
  el.innerHTML = g + `<div style="display:flex;flex-wrap:wrap;gap:12px;font-size:11.5px;color:var(--muted);margin-top:2px">${ys.map((y,yi)=>`<span><span style="display:inline-block;width:10px;height:10px;border-radius:2px;background:${shade(yi)};vertical-align:-1px"></span> ${y}</span>`).join("")}<span>% = ${Y}년 YoY(작년 같은 달 대비)</span>${o.flash?`<span>점선 테두리 = 보도자료 속보치</span>`:""}</div>`;
  attachChartTip(el, {W, H, pad:p, n:12, xOf:i=>p.l+i*gW+gW/2, xLab:i=>`${i+1}월`, pts:()=>[],
    html:i=>`<div class="tt-h">${i+1}월 · ${attr(o.lab)}</div>` + ys.map(y=>{ const v = by[ym(y,i+1)], pv = by[ym(y-1,i+1)];
      return v==null?"":`<div class="tt-r"><span class="k">${y}${o.flash===ym(y,i+1)?" (속보)":""}</span><span class="v">${f(v)}${o.u}${pv>0?` <span style="color:${v>=pv?"var(--up)":"var(--down)"}">${v>=pv?"+":""}${((v/pv-1)*100).toFixed(1)}%</span>`:""}</span></div>`; }).join("")});
}
