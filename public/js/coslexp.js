/* ══ 코스리거글로벌 수출 지역 추적 — 종목 페이지 손익 탭 `#spCosl` (2026-12-24) ════════════════════════════════
   사용자 "수출지역이 어디야 · 성동구 본사에서 나가는 거 아님? 찾아보고 대시보드에 넣어 봐". 재료는 셋이다.
     ① TRADE  '세안제'(3401300000 전국 · 나라별)와 '세안제(세종)'(340130) — fetch_trade.py 가 매달 저절로 갱신
     ② sj     세종 세안제의 중국행 — K-stat(로그인 필요)에서 손으로. 관세청 시군구 API 엔 나라 구분이 없다
     ③ geo·mom 회사 공시 — 연결 주석 '지역별 정보'(누적 → 차분) · 모먼츠컴퍼니 감사보고서 '지리적 시장'. 손으로
   왜 성동(모먼츠 본사)이 아니라 세종인가 — 시군구 수출은 「제조장소 우편번호」 기준이고, 녹두폼 제조사가 한국콜마(세종)다.
     2024-12-31 본점은 강남이었다. 본사가 성동으로 잡힌 뒤에도 성동의 아시아행은 월 $1.8M → $2.0M 로 거의 그대로고 늘어난 건 미국·브라질·키르기스 등이다.
   ⚠ 세종 세안제가 전부 비플레인이라는 확인은 없다(같은 공장의 다른 브랜드가 섞인다) — 화면에서 '후보'라는 말을 빼지 말 것. */
const COSLEXP={
  asOf:"2026-12-24",
  sj:{from:"202301",                       // 천 달러 · K-stat 품목별 지자체 수출입(세종 · HS 340130)
    t:[117,130,161,191,301,185,337,553,1294,1862,778,152, 1783,1948,740,773,1077,1339,482,300,1791,470,431,906, 694,1402,1600,2635,2120,2671,1575,1293,1250,544,347,155, 1336,761,1820,2126,2223,2237,1598,1650,733,1649,1169],
    cn:[15,7,0,5,18,34,143,419,1053,1698,452,9, 1682,1671,262,548,721,905,27,57,951,247,72,573, 466,970,1352,2197,1911,2382,817,589,1121,0,0,45, 964,509,1330,1564,1705,1518,1199,1449,413,1455,788]},
  // [기간, 비플레인 해외 매출(모먼츠 감사보고서), 세종→중국 세안제] 억원 · 그달 평균 환율
  yr:[["2023",91,51],["2024",250,104],["2025",446,167]],
  // [기간, 아시아, 북미, 기타, 세종→중국] 억원 · 연결(톡신·필러·ODM 포함). 1분기 보고서엔 지역 표가 없다
  geo:[["1H26",274,56,34,113],["3Q26",165,29,33,44]]
};
function renderCoslExp(host){
  if(!host) return;
  const S=COSLEXP, T=(typeof TRADE!=="undefined"&&TRADE.items)?TRADE:null;
  const css=k=>getComputedStyle(document.documentElement).getPropertyValue(k).trim();
  const C={ink:css("--text"), mut:css("--muted"), line:css("--line"), cn:css("--accent")||"#d8b46a", etc:"#6fa8dc", un:"#9aa5b1", yoy:"#e07a5f"};
  const pc=v=>v==null||!isFinite(v)?"—":`<span class="${v>0?"up":v<0?"down":"flat"}">${v>0?"+":""}${Math.round(v)}%</span>`;
  const usd=v=>v==null?"—":"$"+(v/1e6).toFixed(2)+"M";
  const ym=m=>`${m.slice(2,4)}.${m.slice(4,6)}`;
  const next=m=>{ let y=+m.slice(0,4), k=+m.slice(4)+1; if(k>12){k=1;y++;} return y+String(k).padStart(2,"0"); };
  const item=l=>T?T.items.find(i=>i.label===l):null, bc=(it,c)=>it?it.byCountry.find(b=>b.code===c)||null:null;
  // 세종 월별 — 손으로 넣은 달(중국/그 밖) 뒤는 TRADE '세안제(세종)' 합계로 잇는다(나라 미확인 = 회색)
  const D=[]; let m=S.sj.from; S.sj.t.forEach((t,i)=>{ D.push({m,cn:S.sj.cn[i]*1e3,et:(t-S.sj.cn[i])*1e3,un:0}); m=next(m); });
  const sj=item("세안제(세종)"), lastHand=D[D.length-1].m;
  if(sj) T.months.forEach((k,i)=>{ const v=sj.byCountry[0].exp[i]; if(k>lastHand&&v!=null) D.push({m:k,cn:null,et:0,un:v}); });
  const at=k=>D.find(d=>d.m===k), tot=d=>d?(d.cn||0)+d.et+d.un:null;
  const ly=k=>String(+k.slice(0,4)-1)+k.slice(4), yy=d=>{ const b=tot(at(ly(d.m))); return b?(tot(d)/b-1)*100:null; };
  const L=D[D.length-1], H=at(lastHand), g=S.geo[S.geo.length-1], g0=S.geo[0], gs=r=>r[1]+r[2]+r[3];
  const sum=(a,f)=>a.reduce((x,k)=>x+(at(k)?f(at(k)):0),0);
  const mos=D.filter(d=>d.cn!=null&&d.m.slice(0,4)===lastHand.slice(0,4)).map(d=>d.m);
  const c1=sum(mos,d=>d.cn), c0=sum(mos.map(ly),d=>d.cn);
  // 전국 세안제 — 같은 해 누계 전년비
  const nat=item("세안제"); let natK="";
  if(nat){ const e=bc(nat,"").exp; let li=e.length-1; while(li>0&&e[li]==null) li--; const y=li>=12&&e[li-12]?(e[li]/e[li-12]-1)*100:null;
    natK=`<div class="kpi"><div class="k">전국 세안제 수출 · ${ym(T.months[li])}</div><div class="v">$${(e[li]/1e6).toFixed(0)}M</div><div class="g" style="font-size:11.5px">전년 ${pc(y)} · 업계 합계(3401300000)</div></div>`; }

  const dot=(c,t)=>`<span><span style="display:inline-block;width:10px;height:10px;border-radius:2px;background:${c};margin-right:4px"></span>${t}</span>`;
  host.innerHTML=`<div class="sub-h" style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">수출 지역 추적 <span class="th-sub" style="display:inline">관세청 ${ym(L.m)}까지 · 회사 공시 ${g[0]}까지</span></div>
    <div class="kpis" style="margin:4px 0 10px">
      <div class="kpi"><div class="k">해외 매출 · ${g[0]}</div><div class="v">${gs(g)}<small>억</small></div><div class="g" style="font-size:11.5px">상반기 분기 평균 ${Math.round(gs(g0)/2)}억</div></div>
      <div class="kpi"><div class="k">아시아 비중 · ${g[0]}</div><div class="v">${Math.round(g[1]/gs(g)*100)}<small>%</small></div><div class="g" style="font-size:11.5px">북미 ${Math.round(g[2]/gs(g)*100)}% · 기타 ${Math.round(g[3]/gs(g)*100)}%</div></div>
      <div class="kpi"><div class="k">세종→중국 세안제 · ${ym(lastHand)}</div><div class="v">${usd(H.cn)}</div><div class="g" style="font-size:11.5px">1~${+lastHand.slice(4)}월 ${usd(c1)} (${pc(c0?(c1/c0-1)*100:null)})</div></div>
      ${natK}
    </div>
    <div class="sub-h" style="margin-top:8px">세종 세안제(340130) 월별 수출 <span class="th-sub" style="display:inline">백만 달러 · 비플레인 녹두폼 물량 후보 · 확정 아님</span></div>
    <div style="display:flex;gap:14px;flex-wrap:wrap;font-size:11.5px;color:var(--muted2);margin:0 0 4px">${dot(C.cn,"중국")}${dot(C.etc,"그 밖")}${D.some(d=>d.un)?dot(C.un,"나라 미확인"):""}</div>
    <div id="coslSj"></div>
    <div class="sub-h" style="margin-top:14px">회사 매출과 맞춰 보기 <span class="th-sub" style="display:inline">억원</span></div>
    <div class="tbl-wrap"><table class="mini-tbl"><thead><tr><th class="l">구분</th>${S.yr.map(r=>`<th class="ye">${r[0]}</th>`).join("")}</tr></thead><tbody>
      <tr><td class="l">비플레인 해외 매출</td>${S.yr.map(r=>`<td><b>${r[1]}</b></td>`).join("")}</tr>
      <tr><td class="l">세종→중국 세안제</td>${S.yr.map(r=>`<td>${r[2]}</td>`).join("")}</tr>
      <tr class="sub-row"><td class="l">└ 해외 매출 대비</td>${S.yr.map(r=>`<td>${Math.round(r[2]/r[1]*100)}%</td>`).join("")}</tr>
    </tbody></table></div>
    <div class="tbl-wrap" style="margin-top:8px"><table class="mini-tbl"><thead><tr><th class="l">연결 해외 매출</th>${S.geo.map(r=>`<th class="ye">${r[0]}</th>`).join("")}</tr></thead><tbody>
      ${["아시아","북미","기타"].map((n,k)=>`<tr><td class="l">${n}</td>${S.geo.map(r=>`<td>${r[k+1]}</td>`).join("")}</tr>`).join("")}
      <tr><td class="l"><b>합계</b></td>${S.geo.map(r=>`<td><b>${gs(r)}</b></td>`).join("")}</tr>
      <tr class="sub-row"><td class="l">세종→중국 세안제</td>${S.geo.map(r=>`<td>${r[4]}</td>`).join("")}</tr>
    </tbody></table></div>
    <p class="note">연결 해외 매출에는 톡신·필러와 ODM이 들어 있다. 3Q26은 아시아 매출이 늘었는데 세종→중국은 줄어, 분기 단위로는 아직 맞지 않는다.</p>
    <details class="fold" style="margin-top:8px"><summary>왜 본사(성동)가 아니라 세종인가 · 출처</summary><div style="padding:6px 2px 2px"><ul style="margin:0;padding-left:18px;font-size:12.5px;line-height:1.7">
      <li>시군구 수출은 제조장소 우편번호로 집계된다. 녹두폼 제조사는 한국콜마이고 공장이 세종이다(판매처 고시).</li>
      <li>세종→중국은 2022년 $0.2M에서 2025년 $11.9M으로 늘었다. 2025년 5월은 전년의 2.7배였고, 회사는 그달 중국·베트남 매출이 3배 가까이 늘었다고 발표했다.</li>
      <li>성동은 2026년에 크게 늘었지만 미국·브라질·키르기스 등이 늘린 것이다. 아시아행은 월 $1.8M에서 $2.0M로 거의 그대로다(2025 상반기 대비 2026년 4~9월).</li>
      <li>시흥(코스리거 공장)은 공장 가동 전부터 분기 187억이 나가던 곳이라 ODM 지표로 쓰지 않는다.</li>
      <li>한계: 세종에는 같은 품목을 만드는 다른 브랜드 물량이 섞인다. 중국행 구분은 K-stat에서 손으로 넣는다(${ym(lastHand)}까지).</li>
      <li>출처: 관세청·K-stat · 코스리거글로벌 반기·3분기보고서 · 모먼츠컴퍼니 감사보고서(2024·2025) · 뉴스1 2025-06-25</li>
    </ul></div></details>`;

  // ── 차트: 세종 월별(쌓은 막대) + 합계 전년비(선 · 오른쪽 축) ─────────────
  const box=host.querySelector("#coslSj"), n=D.length, W=Math.max(320,box.clientWidth||860), Hh=240, P={l:42,r:44,t:16,b:26};
  const mx=Math.max(...D.map(tot))/1e6, top=Math.ceil(mx/0.5)*0.5, sx=i=>P.l+(i+0.5)*(W-P.l-P.r)/n, bw=Math.max(3,(W-P.l-P.r)/n*0.68), sy=v=>Hh-P.b-v/top*(Hh-P.t-P.b);
  const CAP=300, LO=-100, ry=v=>Hh-P.b-(Math.min(CAP,v)-LO)/(CAP-LO)*(Hh-P.t-P.b);
  let s=`<svg viewBox="0 0 ${W} ${Hh}" width="100%" height="${Hh}" font-family="inherit" role="img" aria-label="세종 세안제 월별 수출, 중국과 그 밖">`;
  for(let v=0;v<=top+1e-9;v+=0.5){ const y=sy(v).toFixed(1); s+=`<line x1="${P.l}" y1="${y}" x2="${W-P.r}" y2="${y}" stroke="${C.line}"/><text x="${P.l-6}" y="${(+y+3).toFixed(1)}" text-anchor="end" font-size="10" fill="${C.mut}">$${v.toFixed(1)}M</text>`; }
  [-100,0,100,200,300].forEach(v=>{ s+=`<text x="${W-P.r+5}" y="${(ry(v)+3).toFixed(1)}" font-size="10" fill="${C.mut}">${v>0?"+":""}${v}%</text>`; });
  D.forEach((d,i)=>{ const x=(sx(i)-bw/2).toFixed(1); let b=0;
    [[d.cn||0,C.cn],[d.et,C.etc],[d.un,C.un]].forEach(([v,c])=>{ if(!v) return; const y1=sy((b+v)/1e6), y0=sy(b/1e6); s+=`<rect x="${x}" y="${y1.toFixed(1)}" width="${bw.toFixed(1)}" height="${(y0-y1).toFixed(1)}" fill="${c}"/>`; b+=v; });
    if(+d.m.slice(4)===1) s+=(i?`<line x1="${(sx(i)-(W-P.l-P.r)/n/2).toFixed(1)}" y1="${P.t}" x2="${(sx(i)-(W-P.l-P.r)/n/2).toFixed(1)}" y2="${Hh-P.b}" stroke="${C.line}" stroke-dasharray="2 3"/>`:"")+`<text x="${sx(i).toFixed(1)}" y="${Hh-P.b+14}" text-anchor="middle" font-size="10" fill="${C.mut}">${ym(d.m)}</text>`;
    else if(i===n-1) s+=`<text x="${sx(i).toFixed(1)}" y="${Hh-P.b+14}" text-anchor="middle" font-size="10" fill="${C.mut}">${ym(d.m)}</text>`; });
  let p="",on=false; D.forEach((d,i)=>{ const v=yy(d); if(v==null){on=false;return;} p+=`${on?"L":"M"}${sx(i).toFixed(1)},${ry(v).toFixed(1)}`; on=true; });
  s+=`<path d="${p}" fill="none" stroke="${C.yoy}" stroke-width="1.8" stroke-linejoin="round"/></svg>`;
  box.innerHTML=s+`<div class="g" style="font-size:11px;margin-top:2px">선 = 합계 전년비(오른쪽 축 · +300%에서 자름)</div>`;
  if(typeof attachChartTip==="function") attachChartTip(box,{W,H:Hh,pad:P,n,xOf:sx,
    xLab:i=>ym(D[i].m), yLab:Y=>"$"+(invLin(sy,Y)).toFixed(2)+"M",
    pts:i=>[{y:sy(tot(D[i])/1e6),c:C.ink}],
    html:i=>{ const d=D[i]; return `<b>${d.m.slice(0,4)}년 ${+d.m.slice(4)}월</b><br>${d.cn==null?"나라 미확인":`중국 ${usd(d.cn)}<br>그 밖 ${usd(d.et)}`}<br>합계 ${usd(tot(d))} <span class="g">(전년 ${pc(yy(d))})</span>`; }});
}
