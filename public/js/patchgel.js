/* 패치·겔마스크 SKU 전체 추적 (2026-12-23 · 사용자 "keepa 랑 fastmoss 에서 모든 패치류·겔마스크류 싹 정리해서 그 사업자들 SKU 전체의 동향을 추적 — 진코스텍 자리에, 진코스텍은 곁다리로")
   자료 = data/patchgel.json(kbeauty/patch.py 가 만든다 · 600KB 안팎이라 index.html 블록이 아니라 이 칸을 열 때만 받는다).
   화면 = 화장품 트렌드 탭 '국면' 칸 #cosPatch. 그 아래 진코스텍(추정) 카드는 접힘(#cosJcFold · renderCosJc 그대로).
   판매량 = 그달 배지 구간을 판매 순위로 보정한 추정 · 10만+ 배지는 10만으로 센다(하한). 최근 30일 증감은 배지 아랫값을 같은 날짜끼리(오늘 · 30일 전 · 365일 전) 견준다 —
   '12월'처럼 진행 중인 달의 막대는 오늘까지 30일이라 작년 12월 막대(12월 말까지 30일)와 날짜가 달라 % 는 같은 날짜 값으로 바꿔 단다(cosYoYBars 의 partYoY). */
let cpgT=cosLs("cpgT","all"), cpgU=cosLs("cpgU","u"), cpgS=cosLs("cpgS","now"), cpgD=null, cpgErr="", cpgAll=false;
const CPG_COL={eye:"#d8b46a", face:"#6fa8dc", acne:"#e07a5f", local:"#81b29a", micro:"#c98aa6", nose:"#9aa5b1"};
const CPG_PAL=["#d8b46a","#6fa8dc","#e07a5f","#81b29a","#c98aa6","#5fb3b3","#a8b561"], CPG_REST="#9aa5b1";
function cpgLoad(){
  if(cpgD||cpgLoad.p) return cpgLoad.p;
  cpgLoad.p=fetch("data/patchgel.json?h="+Math.floor(Date.now()/36e5)).then(r=>{ if(!r.ok) throw new Error("HTTP "+r.status); return r.json(); }).then(d=>{
    const n=d.months.length, at=(px,j)=>{ const age=j===n-1?0:(n-1-j)*30.4+8, i=j===n-1||age<=45?0:age<=105?1:age<=195?2:3; if(px[i]>0) return px[i]; for(const k of [0,1,2,3]) if(px[k]>0) return px[k]; return 0; };
    d.S=d.skus.map(s=>{ const u=s[5].split(",").map(x=>+x||0); return {a:s[0], b:s[1], bn:d.brands[s[1]][0], kr:d.brands[s[1]][1], co:d.brands[s[1]][2], t:d.types[s[2]][0], od:s[3], ti:s[4], u, v:u.map((x,j)=>x*at(s[6],j)), px:s[6][0]||s[6][1]||s[6][2]||s[6][3], r:s[7], rv:s[8], rt:s[9], fb:s[10], jt:s[11]}; });
    d.fx=d.months.map(m=>kbFx("USD",m)||1400);
    cpgD=d;
  }).catch(e=>{ cpgErr=String(e&&e.message||e); cpgLoad.p=null; });
  return cpgLoad.p;
}
const cpgIn=t=>cpgT==="all"||t===cpgT||(cpgT==="gel"&&(t==="eye"||t==="face"));
const cpgPc=(a,b,min)=>b>0?(x=>`<span style="color:${x>=0?"var(--up)":"var(--down)"}"${b<(min||0)?' class="g"':""}>${x>=9.995?Math.round(x+1).toLocaleString("ko-KR")+"배":(x>=0?"+":"")+Math.round(x*100)+"%"}</span>`)(a/b-1):a>0?'<span class="cos-q" style="background:color-mix(in srgb, var(--accent) 22%, transparent)">신규</span>':'<span class="g">—</span>';
function renderCosPatch(){
  const box=document.getElementById("cosPatch"); if(!box) return;
  if(!cpgD){ box.innerHTML=`<div class="chart-box" style="margin-top:14px"><div class="asd-h">패치·겔마스크 SKU 전체<span class="sub">${cpgErr?"자료를 못 받았습니다 — "+attr(cpgErr):"불러오는 중…"}</span></div></div>`;
    if(!cpgErr) { const p=cpgLoad(); if(p) p.then(renderCosPatch); } return; }
  const D=cpgD, M=D.months, n=M.length, L=n-1, P=n-2, TN=Object.fromEntries(D.types), S=D.S.filter(s=>cpgIn(s.t)), rk=D.types.map(t=>t[0]).filter(cpgIn);
  const conv=(u,v,j)=>cpgU==="u"?u:cpgU==="usd"?v:v*D.fx[j]/1e8, F=cpgU==="u"?cosNum:cpgU==="usd"?cosUsd:cosEok, U=cpgU==="u"?"개":"";
  const ser=(A,rest)=>M.map((_,j)=>A.reduce((t,s)=>t+conv(s.u[j],s.v[j],j),0)+(rest||[]).reduce((t,k)=>t+conv(D.rest[k][0][j],D.rest[k][1][j],j),0));
  const R=(A,i)=>A.reduce((t,s)=>t+s.r[i],0), sum=(a,i,k)=>a.slice(i,i+k).reduce((x,y)=>x+y,0);
  const tot=ser(S,rk), U0=M.map((_,j)=>S.reduce((t,s)=>t+s.u[j],0)+rk.reduce((t,k)=>t+D.rest[k][0][j],0));
  const r0=R(S,0), r1=R(S,1), r2=R(S,2), K=S.filter(s=>s.kr), kS=i=>R(K,i)/Math.max(1,R(S,i)), nAct=S.filter(s=>s.r[0]>0).length, cap=S.filter(s=>s.r[0]>=1e5);
  const d30=new Date(Date.parse(D.asOf)-30*864e5).toISOString().slice(5,10).replace("-","/"), dT=D.asOf.slice(5).replace("-","/");
  const seg=(at,cur,L)=>`<div class="seg">${L.map(([k,l])=>`<button data-${at}="${k}" class="${cur===k?"active":""}">${l}</button>`).join("")}</div>`;
  // 묶기 — 브랜드 · 제조 사업자
  const grp=(A,key)=>{ const g={}; A.forEach(s=>{ const k=key(s); (g[k]=g[k]||[]).push(s); }); return Object.entries(g).map(([k,a])=>({k, a, s:ser(a), r:[R(a,0),R(a,1),R(a,2)]})); };
  const br=grp(S,s=>s.bn).filter(x=>x.k!=="(브랜드 칸 없음)").sort((x,y)=>y.r[0]-x.r[0]||y.s[L]-x.s[L]);
  const od=grp(S.filter(s=>s.od>=0),s=>s.od).sort((x,y)=>y.r[0]-x.r[0]||sum(y.s,n-4,3)-sum(x.s,n-4,3));
  const row3=x=>`<td>${cosNum(x.r[0])}</td><td>${cpgPc(x.r[0],x.r[1],500)}</td><td>${cpgPc(x.r[0],x.r[2],500)}</td><td>${F(sum(x.s,n-4,3))}</td><td>${cpgPc(sum(x.s,n-4,3),sum(x.s,n-16,3),0)}</td>`;
  const hd3=`<th title="${d30}~${dT} · 배지 아랫값 합(10만+ 는 10만)">최근 30일</th><th title="직전 30일 대비">직전比</th><th title="작년 같은 30일 대비">YoY</th><th>${+M[n-4].slice(5)}~${+M[P].slice(5)}월</th><th>YoY</th>`;
  const mix=a=>{ const g={}; a.forEach(s=>g[s.t]=(g[s.t]||0)+s.r[0]); return Object.entries(g).filter(x=>x[1]/Math.max(1,R(a,0))>=0.005).sort((x,y)=>y[1]-x[1]).slice(0,3).map(([k,v])=>`${TN[k]} ${Math.round(v/Math.max(1,R(a,0))*100)}%`).join(" · "); };
  const nB=cpgAll?60:15;
  const bTbl=`<div class="tbl-wrap"><table class="mini-tbl"><thead><tr><th class="l">브랜드</th><th class="l">주인</th>${hd3}<th>몫</th><th>SKU</th><th class="l">구성(30일)</th></tr></thead><tbody>${br.slice(0,nB).map(x=>{ const s=x.a[0]; return `<tr><td class="l"><b>${attr(x.k)}</b>${s.kr?' <span class="g">한국</span>':""}</td><td class="l">${attr(s.co||"—")}</td>${row3(x)}<td>${(x.r[0]/Math.max(1,r0)*100).toFixed(1)}%</td><td>${x.a.filter(s=>s.r[0]>0).length}</td><td class="l g">${mix(x.a)}</td></tr>`; }).join("")}</tbody></table></div>
    <button class="g" data-cpgall="1" style="margin-top:6px;background:none;border:1px solid var(--line);border-radius:7px;padding:4px 10px;cursor:pointer;color:var(--muted)">${cpgAll?"상위 15개만":"60개까지 보기"} (전체 ${br.length}개 브랜드)</button>`;
  const oTbl=`<div class="tbl-wrap"><table class="mini-tbl"><thead><tr><th class="l">제조 사업자</th>${hd3}<th>SKU</th><th class="l">고객 브랜드(30일 순)</th></tr></thead><tbody>${od.map(x=>{ const o=D.odm[+x.k], c=grp(x.a,s=>s.bn).sort((a,b)=>b.r[0]-a.r[0]); return `<tr><td class="l"><b>${attr(o[0])}</b> <span class="g">${attr(o[1])}</span></td>${row3(x)}<td>${x.a.filter(s=>s.r[0]>0).length}/${x.a.length}</td><td class="l">${c.slice(0,6).map(q=>`${attr(q.k)} <span class="g">${cosNum(q.r[0])}</span>`).join(" · ")}${c.length>6?` <span class="g">외 ${c.length-6}</span>`:""}</td></tr>`; }).join("")}</tbody></table></div>`;
  // SKU 표 — 많이 팔린 순 · 많이 는 순 · 새로 나온 순(첫 배지 6개월 안)
  const m6=M[n-7], sk=(cpgS==="up"?S.slice().sort((a,b)=>(b.r[0]-b.r[2])-(a.r[0]-a.r[2])):cpgS==="dn"?S.slice().sort((a,b)=>(a.r[0]-a.r[2])-(b.r[0]-b.r[2])):cpgS==="new"?S.filter(s=>s.fb>=m6).sort((a,b)=>b.r[0]-a.r[0]):S.slice().sort((a,b)=>b.r[0]-a.r[0]||b.u[L]-a.u[L])).slice(0,60);
  const sTbl=`<div class="tbl-wrap"><table class="mini-tbl"><thead><tr><th class="l">상품</th><th class="l">브랜드</th><th class="l">종류</th><th class="l">제조</th><th>최근 30일</th><th>직전 30일</th><th>작년 30일</th>${[4,3,2].map(k=>`<th>${+M[n-k].slice(5)}월</th>`).join("")}<th>가격</th><th>첫 배지</th><th>리뷰</th></tr></thead><tbody>${sk.map(s=>`<tr><td class="l" style="max-width:360px;overflow:hidden;text-overflow:ellipsis" title="${attr(s.ti)}"><a href="https://www.amazon.com/dp/${attr(s.a)}" target="_blank" rel="noopener">${attr(s.ti)}</a></td><td class="l">${attr(s.bn)}</td><td class="l g">${TN[s.t]}</td><td class="l g">${s.od>=0?attr(D.odm[s.od][0]):"—"}</td><td><b>${s.r[0]?s.r[0].toLocaleString("ko-KR")+(s.r[0]>=1e5?"+":""):"—"}</b></td><td>${s.r[1]?s.r[1].toLocaleString("ko-KR"):"—"}</td><td>${s.r[2]?s.r[2].toLocaleString("ko-KR"):"—"}</td>${[4,3,2].map(k=>`<td>${cosNum(s.u[n-k])}</td>`).join("")}<td>${s.px?"$"+s.px.toFixed(2):"—"}</td><td>${s.fb?s.fb.slice(2).replace("-","."):"—"}</td><td>${s.rv?s.rv.toLocaleString("ko-KR")+(s.rt?` <span class="g">★${(s.rt/10).toFixed(1)}</span>`:""):"—"}</td></tr>`).join("")}</tbody></table></div>`;
  const kEye=D.S.filter(s=>s.t==="eye"), kr=(A,i)=>R(A.filter(s=>s.kr),i)/Math.max(1,R(A,i));
  const kv=(l,v,g)=>`<div><span class="g">${l}</span><br><b>${v}</b>${g?` <span class="g">${g}</span>`:""}</div>`;
  box.innerHTML=`<div class="chart-box" style="margin-top:14px">
    <div class="asd-h">패치·겔마스크 SKU 전체 · 미국<span class="sub">아이패치·얼굴 겔마스크·여드름패치·주름패치·마이크로니들·코패치 · 전 브랜드 · 아마존 ${D.n.toLocaleString("ko-KR")}개 SKU(Keepa ${D.asOf})${D.tt?` · 틱톡샵 ${D.tt.n.toLocaleString("ko-KR")}개 상품(FastMoss ${D.tt.end})`:""}</span></div>
    <div class="cp-bar" style="margin:8px 0 4px">${seg("cpgt",cpgT,[["all","전체"],["gel","겔(아이+얼굴)"],...D.types.map(t=>[t[0],t[1]])])}${seg("cpgu",cpgU,[["u","판매량"],["krw","판매액(억원)"],["usd","판매액($)"]])}</div>
    <div class="kv-row" style="display:flex;flex-wrap:wrap;gap:18px;margin:6px 0 8px;font-size:13px">
      ${kv(`아마존 최근 30일(${d30}~${dT})`,cosNum(U0[L])+"개",`10만+ SKU ${cap.length}개는 10만으로 셈`)}
      ${kv("작년 같은 30일 대비",cpgPc(r0,r2),"")}${kv("직전 30일 대비",cpgPc(r0,r1),"블프 포함")}
      ${kv(`${+M[P].slice(5)}월 판매액`,cpgU==="usd"?cosUsd(S.reduce((t,s)=>t+s.v[P],0)):cosEok(S.reduce((t,s)=>t+s.v[P],0)*D.fx[P]/1e8),"추정")}
      ${kv("한국 브랜드 몫(30일)",Math.round(kS(0)*100)+"%",`작년 ${Math.round(kS(2)*100)}%`)}${kv("팔리는 SKU",nAct.toLocaleString("ko-KR")+"개",`추적 ${S.length.toLocaleString("ko-KR")}개`)}
    </div>
    <div class="asd-duo"><div class="chart-box"><div class="asd-h">아마존 · 같은 달 3개년<span class="sub">${cpgT==="all"?"전체":cpgT==="gel"?"겔(아이+얼굴)":TN[cpgT]}</span></div><div id="cpgA"></div></div>
      <div class="chart-box"><div class="asd-h">${rk.length>1?"종류별":"브랜드별"} 월별 쌓기<span class="sub">최근 ${box.clientWidth<620?7:13}개월</span></div><div id="cpgB"></div></div></div>
    <div class="asd-duo"><div class="chart-box"><div class="asd-h">한국 브랜드 몫 · 월별<span class="sub">판매량 기준 · 3년</span></div><div id="cpgC"></div></div>
      <div class="chart-box"><div class="asd-h">제조 사업자별 월별 쌓기<span class="sub">아마존 제조사 칸에 공장 이름이 적힌 SKU 만</span></div><div id="cpgO"></div></div></div>
    <div class="asd-h" style="margin:12px 0 6px">브랜드<span class="sub">아마존 미국 · 최근 30일 순</span></div>${bTbl}
    <div class="asd-h" style="margin:14px 0 6px">겔마스크·패치 제조 사업자<span class="sub">누가 만들어 파는 제품이 느나</span></div>${oTbl}
    <div class="note" style="margin-top:4px">브랜드가 제조사 칸에 자기 이름이나 유통사를 적으면 안 잡힌다 — 메디큐브(APR 로 적음)·바이오던스·마이티패치가 그래서 여기 없다. 바이오던스는 제닉 등 여러 곳, 마이티패치는 티앤엘이 납품처로 알려져 있지만 상품별로는 가를 수 없다.</div>
    <details class="fold" data-fold="cpgSku"${foldOpen("cpgSku")}><summary>SKU 표 <span class="sub">아마존 · 60개 · 상품을 누르면 아마존</span></summary><div class="fold-b" style="padding-top:8px">${seg("cpgs",cpgS,[["now","많이 팔린 순"],["up","작년보다 많이 는 순"],["dn","많이 준 순"],["new","새 상품(6개월)"]])}${sTbl}</div></details>
    <div id="cpgTT"></div>
    <details class="fold" data-fold="cpgHow"${foldOpen("cpgHow")}><summary>방법·한계 <span class="sub">무엇을 넣고 뺐나</span></summary><div class="fold-b"><p class="note" style="line-height:1.7">
      <b>모은 법</b> — Keepa 에서 아이마스크·주름패치·여드름패치·코팩 카테고리 전부(월 판매 200개를 한 번이라도 넘은 상품) + 얼굴 마스크 카테고리에서 제목에 hydrogel·gel(200)·collagen(300) 이 든 것 + 페이셜 카테고리의 patch. 브랜드를 가리지 않는다.<br>
      <b>뺀 것(최근 30일 판매량)</b> — ${D.ex.map(e=>`${attr(e[0])} ${e[1]}개(${cosNum(e[2])})`).join(" · ")}. 메디큐브 랩핑 마스크처럼 튜브에 든 떼어 내는 마스크는 겔마스크 공장 제품이 아니라 뺐다.<br>
      <b>판매량</b> — 아마존 '지난 달 N+ 구매' 배지를 판매 순위로 구간 안에서 보정했다(국면 지도와 같은 식). 10만+ 는 위가 막혀 10만으로 센다 → 메디큐브·바이오던스·마이티패치의 증가는 실제보다 작게 보인다. 배지가 안 붙는 세트는 빠진다.<br>
      <b>증감</b> — 최근 30일은 배지 아랫값을 오늘·30일 전·1년 전 같은 날짜끼리 견준다. 진행 중인 달 막대는 오늘까지 30일치다.<br>
      <b>종류</b> — 상품 제목으로 나눴다. 마이크로니들 여드름패치는 마이크로니들에 넣었다. 월 500개를 넘은 적 없는 SKU ${Object.values(D.rest).reduce((t,x)=>t+x[2],0)}개는 합계에만 들어 있다.</p></div></details></div>`;
  const labs=i=>`${M[i].slice(2,4)}.${M[i].slice(5)}`, full=i=>`${M[i].slice(0,4)}년 ${+M[i].slice(5)}월`, run=(f,k)=>{ try{ f(); }catch(e){ console.error("패치·겔마스크 "+k,e); } }, el=i=>document.getElementById(i);
  run(()=>cosYoYBars(el("cpgA"),{months:M, u:tot, partial:M[L], asOf:D.asOf, partYoY:r2>0?r0/r2-1:null, partLab:`${+M[L].slice(5)}월 막대 = 오늘까지 30일(${d30}~${dT}) · % 는 작년 같은 30일과 비교`, ...(cpgU==="u"?{}:{fmt:F, vlab:"판매액"})}),"3개년");
  const W=box.clientWidth<620?7:13, ix=Array.from({length:W},(_,i)=>n-W+i), top=(G,k)=>{ const s=G.slice().sort((a,b)=>sum(b.s,n-13,13)-sum(a.s,n-13,13)); return [s.slice(0,k),s.slice(k)]; };
  run(()=>{ let rows; if(rk.length>1) rows=rk.map(k=>({name:TN[k], col:CPG_COL[k], v:(a=>ix.map(j=>a[j]))(ser(S.filter(s=>s.t===k),[k]))}));
    else { const [A]=top(br,6); rows=A.map((x,i)=>({name:x.k, col:CPG_PAL[i], v:ix.map(j=>x.s[j])})); rows.push({name:"그 밖", col:CPG_REST, v:ix.map((j,q)=>Math.max(0,tot[j]-rows.reduce((t,r)=>t+r.v[q],0)))}); }
    cosStackAbs(el("cpgB"),{labs:ix.map(labs), full:ix.map(full), pi:W-1, legend:true, fmt:F, unit:U, pctLab:"합계 MoM", rows, note:`${+M[L].slice(5)}월 = 오늘까지 30일`}); },"쌓기");
  run(()=>{ const T3=cpgT==="all"||cpgT==="gel"?["eye","face","acne"].filter(k=>cpgT==="all"||k!=="acne"):[cpgT], sh=(A)=>M.map((_,j)=>{ const t=A.reduce((x,s)=>x+s.u[j],0); return t>0?A.reduce((x,s)=>x+(s.kr?s.u[j]:0),0)/t*100:null; });
    cosLines(el("cpgC"),{labs:M.map((m,i)=>i%(box.clientWidth<620?12:6)===0||i===L?labs(i):""), full:M.map((_,i)=>full(i)), pi:L, fmt:v=>Math.round(v)+"%", series:T3.map(k=>({name:TN[k], col:CPG_COL[k], v:sh(D.S.filter(s=>s.t===k))})), note:"한국 브랜드 = 국면 바구니 136곳 + 손으로 더한 곳 · 점 = 최고"}); },"한국 몫");
  run(()=>{ if(!od.length){ el("cpgO").innerHTML='<p class="note">이 종류엔 공장 이름이 적힌 SKU 가 없습니다.</p>'; return; } const [A,Z]=top(od,5), rows=A.map((x,i)=>({name:D.odm[+x.k][0], col:CPG_PAL[i], v:ix.map(j=>x.s[j])})); if(Z.length) rows.push({name:`그 밖 ${Z.length}곳`, col:CPG_REST, v:ix.map(j=>Z.reduce((t,x)=>t+x.s[j],0))});
    cosStackAbs(el("cpgO"),{labs:ix.map(labs), full:ix.map(full), pi:W-1, legend:true, fmt:F, unit:U, pctLab:"합계 MoM", rows, note:"칸을 안 채운 상품이 많아 회사 전체 물량이 아니다"}); },"제조");
  if(D.tt) run(()=>cpgTikTok(D,el("cpgTT")),"틱톡샵");
  const on=(a,f)=>box.querySelectorAll(`[data-${a}]`).forEach(b=>b.addEventListener("click",()=>{ f(b.dataset[a]); renderCosPatch(); }));
  on("cpgt",v=>{ cpgT=v; cosSv("cpgT",v); }); on("cpgu",v=>{ cpgU=v; cosSv("cpgU",v); }); on("cpgs",v=>{ cpgS=v; cosSv("cpgS",v); }); on("cpgall",()=>{ cpgAll=!cpgAll; });
}
/* 틱톡샵 미국(FastMoss 상품 검색 · 검색어 17개) — 구간마다 30일 판매량·판매액 + 이어진 구간의 주별(또는 일별) 판매량. 지난 구간은 꼬리를 덜 받아서 증감은 두 구간 다 tmin 개 넘게 팔린 상품끼리만 */
function cpgTikTok(D,host){
  if(!host) return; const T=D.tt, TN=Object.fromEntries(D.types), I=T.it.map(r=>({id:r[0],t:D.types[r[1]][0],bn:r[2],kr:r[3],co:r[4],s:r[5],ti:r[6],px:r[7],lt:r[8],tu:r[9],q:r[10],g:r[11],k:r[14],u:r[12].split(",").map(x=>+x||0),v:r[13].split(",").map(x=>+x||0)})).filter(x=>cpgIn(x.t));
  const fx=D.fx[D.fx.length-1], mny=cpgU!=="u", F=cpgU==="u"?cosNum:cpgU==="usd"?cosUsd:cosEok, U=cpgU==="u"?"개":"", val=(x,k)=>mny?(cpgU==="usd"?x.v[k]:x.v[k]*fx/1e8):x.u[k];
  const c=(A,k)=>A.reduce((t,x)=>t+(x.k&&x.q[k]>=T.tmin?x.q[k]:0),0), gp=(a,k)=>{ const p=c(a,k), n=c(a,0); return p>0||!n?cpgPc(n,p,500):(a.every(x=>!x.k||!(x.q[0]>=T.tmin)||x.lt>T.win[k][1])?cpgPc(n,0):'<span class="g" title="그때는 '+T.tmin+'개 미만">미미</span>'); }, all=A=>A.reduce((t,x)=>t+x.q[0],0), gm=A=>A.reduce((t,x)=>t+x.g[0],0), W=T.win, md=d=>`${+d.slice(5,7)}/${+d.slice(8)}`, wl=w=>w?`${md(w[0])}~${md(w[1])}`:"";
  const gr={}; I.forEach(x=>(gr[x.bn]=gr[x.bn]||[]).push(x)); const G=Object.entries(gr).map(([k,a])=>({k,a,n:all(a),g:gm(a)})).sort((a,b)=>b.n-a.n), tot=all(I), K=I.filter(x=>x.kr);
  const pv=W[1]?a=>`<td>${gp(a,1)}</td>`:()=>"", ly=W[2]?a=>`<td>${gp(a,2)}</td>`:()=>"", hd=`${W[1]?`<th title="${wl(W[1])} 대비 · 두 구간 다 ${T.tmin}개 넘은 상품">직전比</th>`:""}${W[2]?`<th title="작년 ${wl(W[2])} 대비 · 두 구간 다 ${T.tmin}개 넘은 상품">YoY</th>`:""}`;
  const mix=a=>{ const g={}; a.forEach(x=>g[x.t]=(g[x.t]||0)+x.q[0]); return Object.entries(g).filter(x=>x[1]/Math.max(1,all(a))>=0.005).sort((x,y)=>y[1]-x[1]).slice(0,3).map(([k,v])=>`${TN[k]} ${Math.round(v/all(a)*100)}%`).join(" · "); };
  const kv=(l,v,g)=>`<div><span class="g">${l}</span><br><b>${v}</b>${g?` <span class="g">${g}</span>`:""}</div>`, ld=a=>a.reduce((m,x)=>x.lt>m?x.lt:m,"");
  const sk=I.slice().sort((a,b)=>b.q[0]-a.q[0]).slice(0,60);
  host.innerHTML=`<div class="asd-h" style="margin:16px 0 6px">틱톡샵 미국<span class="sub">FastMoss 상품 검색 · ${wl(W[0])} 30일 · ${I.length.toLocaleString("ko-KR")}개 상품</span></div>
    <div class="kv-row" style="display:flex;flex-wrap:wrap;gap:18px;margin:6px 0 8px;font-size:13px">${kv("30일 판매량",cosNum(tot)+"개","")}${kv("30일 판매액",cpgU==="usd"?cosUsd(gm(I)):cosEok(gm(I)*fx/1e8),"")}
      ${W[1]?kv("직전 30일 대비",cpgPc(c(I,0),c(I,1)),wl(W[1])):""}${W[2]?kv("작년 같은 30일 대비",cpgPc(c(I,0),c(I,2)),wl(W[2])):""}${kv("한국 브랜드 몫",Math.round(all(K)/Math.max(1,tot)*100)+"%",W[2]?`작년 ${Math.round(c(K,2)/Math.max(1,c(I,2))*100)}%`:"")}</div>
    <div class="chart-box"><div class="asd-h">${T.step===7?"주별":"일별"} ${mny?"판매액":"판매량"} 쌓기<span class="sub">${cpgT==="all"||cpgT==="gel"?"종류별":"브랜드별"} · 구간마다 같은 조건으로 잡힌 상품만</span></div><div id="cpgT1"></div></div>
    <div class="tbl-wrap" style="margin-top:10px"><table class="mini-tbl"><thead><tr><th class="l">브랜드(샵)</th><th class="l">주인</th><th>30일</th>${hd}<th>판매액</th><th>개당</th><th>몫</th><th>상품</th><th class="l">구성(30일)</th></tr></thead><tbody>${G.filter(x=>x.n>0).slice(0,15).map(x=>`<tr><td class="l"><b>${attr(x.k)}</b>${x.a[0].kr?' <span class="g">한국</span>':""}</td><td class="l">${attr(x.a[0].co||"—")}</td><td>${cosNum(x.n)}</td>${pv(x.a)}${ly(x.a)}<td>${cpgU==="usd"?cosUsd(x.g):cosEok(x.g*fx/1e8)}</td><td>${"$"+(x.g/Math.max(1,x.n)).toFixed(1)}</td><td>${(x.n/Math.max(1,tot)*100).toFixed(1)}%</td><td>${x.a.filter(q=>q.q[0]>0).length}</td><td class="l g">${mix(x.a)}</td></tr>`).join("")}</tbody></table></div>
    <details class="fold" data-fold="cpgTsku"${foldOpen("cpgTsku")}><summary>틱톡샵 상품 표 <span class="sub">60개 · 많이 팔린 순</span></summary><div class="fold-b"><div class="tbl-wrap"><table class="mini-tbl"><thead><tr><th class="l">상품</th><th class="l">브랜드</th><th class="l">종류</th><th class="l">샵</th><th>30일</th>${W[1]?"<th>직전 30일</th>":""}${W[2]?"<th>작년 30일</th>":""}<th>판매액</th><th>개당</th><th>누적</th><th>등록</th></tr></thead><tbody>${sk.map(x=>`<tr><td class="l" style="max-width:360px;overflow:hidden;text-overflow:ellipsis" title="${attr(x.ti)}"><a href="https://www.tiktok.com/shop/pdp/${attr(x.id)}" target="_blank" rel="noopener">${attr(x.ti)}</a></td><td class="l">${attr(x.bn)}</td><td class="l g">${TN[x.t]}</td><td class="l g">${attr(x.s)}</td><td><b>${x.q[0].toLocaleString("ko-KR")}</b></td>${W[1]?`<td>${x.q[1]?x.q[1].toLocaleString("ko-KR"):"—"}</td>`:""}${W[2]?`<td>${x.q[2]?x.q[2].toLocaleString("ko-KR"):"—"}</td>`:""}<td>${cosUsd(x.g[0])}</td><td>${x.q[0]?"$"+(x.g[0]/x.q[0]).toFixed(1):"—"}</td><td>${cosNum(x.tu)}</td><td>${x.lt?x.lt.slice(2,7).replace("-","."):"—"}</td></tr>`).join("")}</tbody></table></div></div></details>
    <p class="note">아마존과 값의 뜻이 다르다 — 틱톡샵은 FastMoss 가 센 주문 수량(할인 뒤 판매액), 아마존은 구매 배지 추정. 둘을 더하지 않는다. 검색어(아이패치·하이드로겔·콜라겐 마스크·여드름패치 …)에 걸리고 30일에 60개 넘게 팔린 상품만 · 지난 구간은 검색어 7개 · 30일 ${T.tmin}개 넘은 상품만 받아서, 증감과 주별 차트는 그 조건에 드는 상품끼리만 견준다.${W[2]?" 작년 구간은 FastMoss 에 잡힌 상품 수 자체가 적어(수집 범위가 좁았거나 그때 안 팔린 것 — 가를 수 없다) YoY 는 실제보다 크게 나올 수 있다.":""} 세럼·밤이 같이 든 세트도 들어 있어 판매액은 패치만의 값보다 크다 · 뺀 것 ${T.ex.slice(0,4).map(e=>`${attr(e[0])} ${cosNum(e[2])}`).join(" · ")}.</p>`;
  const n=T.bk.length, kinds=cpgT==="all"?D.types.map(t=>t[0]):cpgT==="gel"?["eye","face"]:null, S=A=>T.bk.map((_,k)=>A.reduce((t,x)=>t+val(x,k),0)); let rows;
  if(kinds) rows=kinds.map(k=>({name:TN[k],col:CPG_COL[k],v:S(I.filter(x=>x.t===k))})); else { const Z=S(I); rows=G.slice(0,6).map((x,i)=>({name:x.k,col:CPG_PAL[i],v:S(x.a)})); rows.push({name:"그 밖",col:CPG_REST,v:Z.map((v,k)=>Math.max(0,v-rows.reduce((t,r)=>t+r.v[k],0)))}); }
  const ev=Math.max(1,Math.ceil(n/(host.clientWidth<620?5:13))), end=d=>new Date(Date.parse(d)+(T.step-1)*864e5).toISOString().slice(0,10);
  cosStackAbs(document.getElementById("cpgT1"),{labs:T.bk.map((d,k)=>(n-1-k)%ev===0?md(d):""), full:T.bk.map(d=>T.step===7?`${d.slice(0,4)} ${md(d)}~${md(end(d))}`:d), pi:-1, legend:true, noPct:true, fmt:F, unit:U, pctLab:T.step===7?"WoW":"전일비", rows, note:T.step===7?"주 = 시작일 · 전부 끝난 주":""});
}
// 진코스텍 접힘을 펼치면 그때 폭으로 다시 그린다 · app.js 가 먼저 이 칸을 그리고 지나갔으면 여기서 한 번 더
document.addEventListener("toggle",e=>{ const d=e.target; if(d&&d.id==="cosJcFold"&&d.open) renderCosJc(); },true);
(()=>{ const f=document.getElementById("cosJcFold"); if(f&&foldOpen("cosJcSec")) f.open=true; const v=document.querySelector('section[data-view="amazon"]'); if(v&&v.offsetParent!==null&&cosTab==="phase") renderCosPatch(); })();
