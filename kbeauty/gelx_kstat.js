/* 겔마스크 카드용 수출 — K-stat(stat.kita.net · 무료 회원 로그인) 지자체 수출입 > 품목별 화면에서 실행 (2026-12-24)
   열 곳: https://stat.kita.net/stat/kts/prod/ProdItemImpExpList.screen (오른쪽 위에 '로그아웃'이 보여야 한다)
     이 파일을 붙이고 → __GX.run("202612")  (마지막 확정 달 · 69줄 · 약 6분) → __GX.st() 가 done → __GX.show() → get_page_text → 파일
     → python3 kbeauty/gelx.py --merge 파일
   ⚠ 시군구 × HS 10단위는 K-stat 이 제공을 끊었다(화면이 막는다 · 서버는 답을 주지만 쓰지 않는다) — 시군구는 6단위만, 10단위는 전국만.
   ⚠ 월 표의 칸: 0 'n월' · 1 수출 천달러 · 3 수출 kg · 7 수입 천달러 · 14 달(두 자리). 13은 수지다. */
(function(){
  const A8=["US","GB","CA","DE","FR","IT","ES","JP"], J=[];
  ["138","135"].forEach(r=>["T"].concat(A8).forEach(c=>J.push([r,"330790",c])));                 // 송파 · 강남
  [["447","330790"],["429","330790"],["320","330790"],["320","330499"]].forEach(q=>J.push([...q,"T"]));   // 오산 · 시흥 · 논산
  ["T"].concat(A8).forEach(c=>J.push(["0","3307904000",c])); J.push(["0","330790","T"],["0","330790","US"],["612","330790","T"]);   // 전국 · 해운대
  // HS 코드별(2026-12-24 · "수출입 코드도 봐야지") — 겔은 3307904000 · 3307909000 · 3304.99 로 갈려 신고된다
  ["3307909000","3304991000","3304999000"].forEach(h=>["T"].concat(A8).forEach(c=>J.push(["0",h,c])));
  [["138","330499"],["135","330499"],["447","330499"],["429","330499"]].forEach(q=>["T","US"].forEach(c=>J.push([...q,c])));
  const U="/stat/kts/prod/ProdItemImpExpDetailPopup", W=ms=>new Promise(r=>setTimeout(r,ms)), S={n:0,N:0,err:[],out:{},ms:[]};
  const post=(u,o)=>fetch(u,{method:"POST",headers:{"Content-Type":"application/x-www-form-urlencoded"},body:new URLSearchParams(o).toString()}).then(r=>{ if(!r.ok) throw new Error(r.status); return r.text(); });
  const rows=x=>[...x.matchAll(/<TR[^>]*>([\s\S]*?)<\/TR>/g)].map(m=>[...m[1].matchAll(/<TD>(?:<!\[CDATA\[)?([\s\S]*?)(?:\]\]>)?<\/TD>/g)].map(z=>z[1].trim()));
  const crc=s=>{ let c=~0; for(let i=0;i<s.length;i++){ c^=s.charCodeAt(i); for(let k=0;k<8;k++) c=c&1?(c>>>1)^0xEDB88320:c>>>1; } return (~c>>>0).toString(16); };
  window.__GX={S, st:()=>`${S.n}/${S.N}${S.N&&S.n===S.N?" done":""} · 실패 ${S.err.length} ${S.err.join(" ")}`,
    async run(last,only){   // only = 정규식 — 그 줄만(예 /^0\|33(0790|04)9/)
      const Q=J.filter(j=>!only||only.test(j.join("|"))); S.N=Q.length; S.n=0; S.err=[]; S.out={}; S.ms=[]; for(let y=2023;y<=+last.slice(0,4);y++) for(let m=1;m<=12;m++){ const k=y+String(m).padStart(2,"0"); if(k<=last) S.ms.push(k); }
      const f=Object.fromEntries(new FormData(document.form1)), base={};
      const d=new DOMParser().parseFromString(await post(U+".screen",{...f,event_udap:"",p_item_cd:"3307904000",p_cond_gb:"HS",p_cond_nm:"x"}),"text/html"); d.querySelectorAll("form [name]").forEach(e=>{ base[e.name]=e.value; });
      for(const [p,h,c0] of Q){ const c=c0==="T"?"":c0, o={e:{},w:{},i:{}};
        try{ for(let y=2023;y<=+last.slice(0,4);y++){
            const r=rows(await post(U+"Worker.screen",{...base,event_udap:"SubSearch",searchType:"SHEET",s_year:String(y),s_prod_code:p,s_prod_name:"x",s_item_type:"HS",s_item_value:h,s_item_name:"x",s_ctr_code:c,s_ctr_name:c?"x":"",search_gbn:c?"Prod_Ctr":"Prod",s_term_gb:"M",s_monthsum_gb:"1",s_measure:"1000",h_item_type:"HS",h_item_value:h,h_term_gb:"M",h_monthsum_gb:"1",h_measure:"1000",h_prod_code:p,h_ctr_code:c}));
            r.forEach(t=>{ if(!/^\d\d$/.test(t[14])||t[0]!==(+t[14])+"월") return; const k=y+t[14]; o.e[k]=+t[1]||0; o.w[k]=+t[3]||0; o.i[k]=+t[7]||0; }); await W(130); }
          S.out[`${p}|${h}|${c0}`]=o;
        }catch(e){ S.err.push(`${p}|${h}|${c0}:${e.message}`); }
        S.n++; } },
    show(){ const L=Object.entries(S.out).map(([k,o])=>{ const v=(q,d)=>S.ms.map(m=>Math.round((o[q][m]||0)/d)).join(","), s=`${k};${v("e",1)};${v("w",100)}${k.startsWith("0|")&&k.endsWith("|T")?";"+v("i",1):""}`; return s+";"+crc(s); });
      document.body.innerHTML='<article><pre id="gx"></pre></article>'; document.getElementById("gx").textContent=L.join("\n"); return L.length+"줄"; }
  };
  return "__GX 준비됨";
})();
