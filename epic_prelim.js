/* 수출 잠정치 수집기 — Epic Finance(bigfinance.co.kr) 크롬 탭에서 실행 (2026-12-01 · 부분월 2026-12-17)
   로그인된 bigfinance.co.kr 탭에서 이 파일 내용을 javascript_tool 로 붙여 넣고:
     await __EP.run("202611")                // 완월(다음 달 1일 낮부터) — 그룹 26 + 세부 품목 + 지역 22
     await __EP.run("202612", 10, "202611")  // 1~10일 누계(11일부터) · 20 = 1~20일(21일부터) · 셋째 = 검산할 확정 달(TRADE 마지막 달)
     __EP.chunk(0), __EP.chunk(1) …          // 결과 JSON 을 900자씩(도구 출력이 1천 자에서 잘린다)
   받은 조각을 이어 붙여 파일로 → python3 prelim_epic.py --dump <파일>   (무엇을 돌릴지는 python3 prelim_epic.py --plan)
   ⚠ 커스텀 그룹은 미래에셋 공용 계정의 것이다 — 이 스크립트는 읽기만 한다(그룹을 만들거나 지우지 않는다).
   ⚠ 값은 달러 원값. 그룹 차트는 순별 누계(10·20·말일)라 부분월은 그룹·세부 품목만 된다 —
     지역(시군구)은 Epic 이 '지역별 월 잠정수출'(월말 점)만 줘서 부분월 회차는 지역을 건너뛴다(2026-12-17 확인).
   값 배열 = [대상 기간, 검산 달 말일] · 부분월이면 셋째에 작년 같은 기간(1~10일·1~20일) — 화면이 같은 기간끼리 전년비를 낸다. */
(function(){
  // 대시보드 TRADE.items label → Epic 커스텀 그룹 id(여럿이면 합). 2026-12-01 26.10 확정치와 ±0.8% 안 확인.
  const G={"화장품 전체":[1372],"기초":[1622],"라면":[2353],"가공유":[3156],"케이크":[8679],
    "색조-립":[8680],"색조-아이":[8681],"색조-파우더":[8682],"색조 합계":[8680,8681,8682,3146],
    "마스크팩":[6957],"기타 조제화장품":[8683],"궐련":[8684],"빙과":[8685],"만두":[8686],"마스크팩 전체":[8687],
    "매니큐어류":[8688],"샴푸":[8689],"린스":[8690],"향수·화장수":[8691],"헤어 총계":[8692],
    // 2026-12-24 — 기타 화장품류도 나라별로(26.11 말 누계가 확정치와 나라마다 일치) · 아래 다섯은 계정에 원래 있던 그룹(HS 정의 확인: 8523491040 · 8543702020 · 3005904000 · 90189081xx 외 · 2103)
    "기타 화장품류":[8693],"음반":[1360],"홈뷰티 기기":[1877],"창상피복재":[1776],"미용 의료기기":[5822],"소스":[5291]};
  const CC=["","US","JP","CN","GB","FR","DE","NL","PL","IT","ES","SE","BE"];
  const CA=[8679,6957,8683,8687,1622,1372,8680,8681,8682,3146,8688];   // 캐나다도 받는 그룹 — 케이크 + 겔마스크 카드(아마존 8개국)
  const XC={8684:["KZ","RU","UZ","KG","TJ","AM","MN"]};   // 궐련만 더 받는 나라 — KT&G 유라시아(KTG · 트렌드 탭 국가별 수출)
  // 지역 품목 — fetch_trade.REGION_ITEMS 와 같은 정의(시군구 × HS 6자리 · 시군구 이름 일부로 고른다)
  const C5=["330410","330420","330430","330491","330499"];
  const R=[["리쥬란(강릉 기타화장품)",["330499"],["강원 강릉"]],["창상피복재(안성)",["300510","300590"],["경기 안성"]],
    ["빙과(남양주)",["210500"],["경기 남양주"]],["바나나맛우유(남양주)",["040299"],["경기 남양주"]],
    ["삼양 라면(원주·밀양·익산)",["190230"],["강원 원주","경남 밀양","전북 익산"]],
    ["농심 라면(부산 사상·구미·안양)",["190230"],["부산 사상","경북 구미","경기 안양"]],
    ["화장품(송파)",["330410","330420","330430","330491","330499"],["서울 송파"]],
    ["마스크팩 전체(강남)",["330790"],["서울 강남"]],["케이크·빵(시흥)",["190590"],["경기 시흥"]],
    // 2026-12-01 종목별 지역 프록시 확장(fetch_trade.REGION_ITEMS 와 같은 정의)
    ["화장품(오산)",C5,["경기 오산"]],["화장품(청주)",C5,["충북 청주"]],["헤어(청주)",["330510","330590"],["충북 청주"]],
    ["화장품(화성)",C5,["경기 화성"]],["화장품(세종)",C5,["세종"]],["세안제(세종)",["340130"],["세종"]],["마스크팩·화장품(파주)",["330790"].concat(C5),["경기 파주"]],
    ["궐련(대전 대덕·영주·광주 북구)",["240220"],["대전 대덕","경북 영주","전남광주 북구"]],
    ["음반(성동)",["852349"],["서울 성동"]],["음반(마포)",["852349"],["서울 마포"]],
    // 2026-12-17 종목 전수 딥다이브 2차 — 인천 서구는 2026-07 서해구·검단구로 갈라졌다(둘 다 부르고 없는 쪽은 누락에만 남는다)
    ["뷰티디바이스 수출(송파)",["854370","850980"],["서울 송파"]],
    ["화장품 용기(인천 부평)",["392330","392350","392310","392390"],["인천 부평"]],
    ["화장품 용기(인천 서구·서해구)",["392330","392350","392310","392390"],["인천 서구","인천 서해구"]],
    ["정관장 수출(부여)",["121120","220299","210690","130219"],["충남 부여"]],
    // 2026-12-24 겔마스크 카드용(fetch_trade.REGION_ITEMS 와 같은 정의)
    ["마스크팩 전체(송파)",["330790"],["서울 송파"]],["마스크팩 전체(오산)",["330790"],["경기 오산"]],["마스크팩 전체(시흥)",["330790"],["경기 시흥"]],
    ["마스크팩 전체(해운대)",["330790"],["부산 해운대"]],["기타화장품(논산)",["330499"],["충남 논산"]]];
  const wait=ms=>new Promise(r=>setTimeout(r,ms));
  const j=u=>fetch(u,{credentials:"include"}).then(r=>{ if(!r.ok) throw new Error(r.status+" "+u); return r.json(); });
  const mEnd=ym=>{ const y=+ym.slice(0,4), m=+ym.slice(4); return ym+String(new Date(y,m,0).getDate()).padStart(2,"0"); };
  const prevYm=ym=>{ let y=+ym.slice(0,4), m=+ym.slice(4)-1; if(!m){m=12;y--;} return y+String(m).padStart(2,"0"); };
  const lyYm=ym=>String(+ym.slice(0,4)-1)+ym.slice(4);
  const out={v:2,at:new Date().toISOString(),ym:null,prev:null,d:null,g:{},r:{},ind:{},miss:[],note:null};
  window.__EP={out,
    async run(ym, day, chk){
      day=day?+day:null; if(day&&day!==10&&day!==20) throw new Error("day 는 10·20 만 (완월은 비워 둔다)");
      Object.assign(out,{at:new Date().toISOString(),g:{},r:{},ind:{},miss:[],note:null});   // 같은 탭에서 두 번 돌려도 앞 회차 값이 안 섞이게
      out.ym=ym; out.d=day; out.prev=chk||prevYm(ym);
      const dd=x=>x+String(day).padStart(2,"0");
      const e1=day?dd(ym):mEnd(ym), e0=mEnd(out.prev), eL=day?dd(lyYm(ym)):null;
      const ids=[...new Set(Object.values(G).flat())], cache={};
      for(const id of ids){ cache[id]={};
        for(const c of CC.concat(CA.includes(id)?["CA"]:[], XC[id]||[])){
          try{ const r=await j(`/api/launch-data/trade/custom/groups/${id}/dollar/chart?countryCode=${c}`);
            const a=Array.isArray(r.chartData)?r.chartData:(Array.isArray(r)?r:[]);
            const at=d=>{ const p=a.find(x=>String(x[0])===d); return p?p[1]:null; };
            cache[id][c||"T"]=day?[at(e1),at(e0),at(eL)]:[at(e1),at(e0)];
          }catch(err){ out.miss.push(`g${id}/${c}: ${err.message}`); }
          await wait(120);
        }
      }
      for(const [lab,gs] of Object.entries(G)){ const o={};
        for(const c of CC.concat(gs.every(x=>CA.includes(x))?["CA"]:[], gs.length===1?(XC[gs[0]]||[]):[])){ const k=c||"T";
          const rows=gs.map(id=>cache[id][k]); if(rows.some(x=>!x)) continue;
          const s=i=>rows.every(x=>x[i]==null)?null:rows.reduce((t,x)=>t+(x[i]||0),0);
          o[k]=day?[s(0),s(1),s(2)]:[s(0),s(1)];
        }
        out.g[lab]=o;
      }
      // 지역: 시군구마다 따로 불러 더한다(addressCodes 여러 개를 한 번에 주면 합치는지 확인 안 됨)
      const addr={};
      if(day) out.note="부분월 — 지역(시군구)은 Epic 이 월 잠정만 줘서 건너뜀";
      else for(const [lab,hs,areas] of R){ let cur=0,prv=0,nC=0,nP=0;
        for(const h of hs){
          if(!addr[h]){ try{ addr[h]=await j(`/api/launch-data/trade/hscodes/addresses?hsCode=${h}`); }catch(err){ addr[h]=[]; out.miss.push(`addr ${h}: ${err.message}`); } }
          for(const ar of areas){
            const hit=addr[h].filter(x=>x.addressName.startsWith(ar));
            if(hit.length!==1){ out.miss.push(`${lab} ${h} '${ar}' 주소 ${hit.length}개`); if(!hit.length) continue; }
            for(const x of hit){
              try{ const rs=await j(`/api/launch-data/trade/hscodes/estimate/export?hsCode=${h}&addressCodes=${x.addressCode}`);
                const f=d=>rs.find(q=>q.tradeDate===`${d.slice(0,4)}-${d.slice(4,6)}-${d.slice(6)}`);
                const a=f(e1), b=f(e0); if(a){cur+=a.dollar;nC++;} if(b){prv+=b.dollar;nP++;}
              }catch(err){ out.miss.push(`${lab} ${h} ${x.addressName}: ${err.message}`); }
              await wait(120);
            }
          }
        }
        out.r[lab]=[nC?cur:null,nP?prv:null];
      }
      // 기타 화장품류 — 품목별 잠정 표(정의가 우리 확정치와 +5% 달라 '전체'만 쓴다 · 26.11 까지와 같은 출처)
      try{ const r=await j(`/api/launch-data/trade/industries/estimate/export`);
        const h0=(r.headers||[])[0]||"", want=`${e1.slice(0,4)}.${e1.slice(4,6)}.${e1.slice(6)}`;
        if(h0!==want) out.miss.push(`industries 머리 ${h0} ≠ ${want}`);
        else for(const ind of r.values||[]) for(const row of ind.dataRows||[])
          if(row.productName==="화장품: 기타 화장품류")
            out.ind["기타 화장품류"]=day?[row.values[0],null,row.values[1]]   // 머리 = [이번, 작년 같은 기간, YoY, 전월 같은 기간 …]
              :[row.values[0], out.prev===prevYm(ym)?row.values[3]:null];
      }catch(err){ out.miss.push(`industries: ${err.message}`); }
      out.json=null; const s=JSON.stringify({...out,json:undefined});
      window.__EPs=s; return `완료 · ${s.length}자 · ${Math.ceil(s.length/900)}조각 · 누락 ${out.miss.length}`;
    },
    chunk(i){ return (window.__EPs||"").slice(i*900,(i+1)*900); }
  };
  return "__EP 준비됨 — await __EP.run('YYYYMM')";
})();
