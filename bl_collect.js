// 미국 B/L(ImportYeti) 크롬 수집기 — 2026-12-13. 러너 IP 가 403 이라 사용자 크롬(같은 출처 fetch)에서 받는다.
// 쓰는 법: importyeti.com 아무 페이지 탭에서
//   new Function(await (await fetch('https://raw.githubusercontent.com/dayyyline-lgtm/coverage-dashboard/main/bl_collect.js',{cache:'no-store'})).text())(); await window.__BLC.run()
// → 요약 한 줄 반환 + 본문에 덤프 → get_page_text → 파일 → python fetch_bl.py --dump 파일
// 페이지 목록은 fetch_bl.py SOURCES 와 같게 둘 것. 한 IP 20장 넘게 열면 빈 화면이라 12장 + 3초 간격.
(function(){
const SRC=["company/samyang-america","company/nongshim-america","supplier/nongshim","supplier/binggrae","supplier/cj-cheiljedang","company/us-amorepacific-warehouse","supplier/cosrx","supplier/lg-h-h","supplier/cosmax","supplier/silicon2","company/tonymoly-usa","supplier/able-c-c"];
function flight(h){const re=/self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)/g;let m,o="";while((m=re.exec(h)))o+=JSON.parse('"'+m[1]+'"');return o;}
function grab(fl,key){let i=fl.indexOf('"'+key+'":{');if(i<0)return null;i=fl.indexOf("{",i);let d=0,ins=false,esc=false;for(let j=i;j<fl.length;j++){const c=fl[j];if(ins){if(esc)esc=false;else if(c=="\\")esc=true;else if(c=='"')ins=false;}else if(c=='"')ins=true;else if(c=="{")d++;else if(c=="}"){d--;if(d==0)return JSON.parse(fl.slice(i,j+1));}}return null;}
const H=b=>{let h=0;for(const c of b)h=(h*31+c.charCodeAt(0))%1000000007;return h;};
window.__BLC={out:[],err:[],
 async run(){this.out=[];this.err=[];
  for(const p of SRC){try{const h=await (await fetch('/'+p,{credentials:'include'})).text();const fl=flight(h);const u=fl.match(/"databaseUpdated":"(\d\d)\/(\d\d)\/(\d{4})"/);const d=u?grab(fl,"data"):null;
    if(!u||!d){this.err.push(p+':blank');if(this.err.length>=2)break;continue;}
    const ms=Object.entries(d).map(([k,v])=>{const m=k.match(/\d\d\/(\d\d)\/(\d{4})$/);return m?`${m[2]}-${m[1]}:${v.shipments||0},${v.weight||0},${v.teu||0}`:null}).filter(Boolean);
    this.out.push(`S|${p}|${u[3]}-${u[1]}-${u[2]}|${ms.join(';')}`);}catch(e){this.err.push(p+':'+e.message)}
   await new Promise(r=>setTimeout(r,3000));}
  this.show();return `ok ${this.out.length}/${SRC.length} · err ${this.err.join(' / ')||'-'} · upd ${[...new Set(this.out.map(l=>l.split('|')[2]))].join(',')} · hash ${this.out.map(H).join(' ')}`;},
 show(){const t=this.out.map(l=>l+'|L'+l.length).join('\n')+'\nEND|'+this.out.length;document.open();document.write('<pre id="d"></pre>');document.close();document.getElementById('d').textContent=t;return t.length;}};
})();
