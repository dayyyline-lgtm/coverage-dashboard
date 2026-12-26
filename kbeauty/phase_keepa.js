/* K뷰티 브랜드 국면 지도(KBPH) 수집 — keepa.com Product Finder 탭에서 javascript_tool 로 붙여 넣는다 (2026-10-21).
   keepa.com 은 CSP 로 외부 fetch 가 막혀 있어 이 파일을 받아 오지 못한다 → 내용을 그대로 붙여 넣을 것.

   0) 결과 표를 연다 — 주소 해시에 필터를 직접 넣는다(브랜드 = config 아래 BRANDS · 역대 월판매 피크 ≥ 50):
        location.hash = '#!finder/' + encodeURIComponent(JSON.stringify(KBPH_QUERY))
      (KBPH_QUERY 는 아래. BSR 로 거르지 않는다 — 지금 순위로 거르면 '예전엔 팔렸지만 지금 죽은 SKU'가 빠져 과거가 과소계상된다)
   1) 표가 차면 KBPH.run() → 33페이지 안팎을 백그라운드로 넘기며 행(상품 객체)을 모은다. KBPH.status() 로 진행 확인.
   1-b) 끝나면 location.hash = '#!finder/' + encodeURIComponent(JSON.stringify(KBPH_QUERY_NB)) → 표가 차면 KBPH.runNB() — 배지가 한 번도 없는 세트·번들(아래 설명). 이미 받은 ASIN 은 건너뛴다.
   2) KBPH.dump() → 본문 맨 앞 <article id="__dump"> 에 브랜드 × 월 집계 JSON 을 띄운다 → get_page_text 로 읽어
      kbeauty/data/phase/<날짜>.json 에 저장(형식은 2026-10-20.json) → python3 kbeauty/phase.py
   ⚠ javascript_tool 반환은 1천 자 남짓에서 잘리고 '= & ? ;' 가 든 반환은 가려진다 — 덤프는 꼭 get_page_text 로.
   ⚠ CLIO 는 동명 브랜드(요거트바·낚싯대 거치대·방수포 집게·샤워 발판)가 섞이고 카테고리(salesRankReference)로도 안 갈린다 — 제목이 'CLIO'로 시작하는 화장품만 남긴다(2026-10-21 · 110개 중 17개).
     클리오 본 상품은 브랜드 표기가 'CLIO PROFESSIONAL' 이다(킬래쉬 마스카라·프로 아이 팔레트·킬커버 쿠션 — 2025-04 부터 거의 다 이쪽) → 받아서 clio 로 합친다(제목 거르기 없이).
   ⚠ 행의 monthlySoldHistory 는 '바뀐 날만' 찍힌 계단 이력이다(마지막 값이 오늘까지 이어진다). historicalSalesRankAverages 는 36칸 순환 버퍼
     (칸 = (연×12+월(0부터)) mod 36 · 2026-09 = 20번 칸 — 진행 중인 달 칸은 달이 끝나야 채워져 3년 전 값이 남아 있다.
     10/22 확인: 배지가 바뀐 달에 순위가 같은 방향으로 움직인 비율이 이 칸 매칭이면 84%, 한 칸 어긋나면 47%) — 화면에선 '최고 순위'를 안 쓰므로(CLAUDE.md) 지금은 집계하지 않는다. */
// 2026-11-03 LG생활건강 K뷰티 브랜드 추가(사용자 "lg생건 브랜드사 통합으로 뜨게") — 더페이스샵·CNP·VDL·힌스·오휘·후·숨37·닥터그루트(빌리프는 원래 있음).
//   더크렘샵(미국 태생 · 미국 SKU 1,300여 개)·피지오겔(유럽 태생)은 K뷰티 비중의 분모를 키워 넣지 않는다. 표기 여럿 → LGV 로 하나로 합친다.
var LG_BRANDS=["the face shop","cnp","cnp laboratory","vdl","hince","o hui","ohui","whoo","the history of whoo","su:m37","sum37","dr.groot","dr. groot"];
var LGV={"cnp laboratory":"cnp","ohui":"o hui","the history of whoo":"whoo","sum37":"su:m37","dr. groot":"dr.groot"};
// 2026-11-26 상장사 2·3선 브랜드 추가(사용자 "내 화장품 유니버스에 왜 아로마티카는 없음 — keepa·틱톡" → "다 넣어보는게 좋을듯 묶기 버튼도") — 11/03 LG 때 찾고 묻힌 목록 전부:
//   아로마티카 · 에이피알 에이프릴스킨 · 아모레퍼시픽 일리윤·에스트라·미쟝센·려·헤라·아이오페·프리메라 · 아모레퍼시픽홀딩스 에뛰드·에스쁘아 · 구다이글로벌 티르티르·라카·스킨푸드 · 에이블씨엔씨 어퓨.
//   11/26 미국 Finder(배지 피크 ≥ 50)로 표기 확인: 실제 잡힌 것 = aromatica·aprilskin·illiyoon·aestura·mise en scene·ryo·hera·iope·primera·etude·espoir·tirtir·laka·skinfood 1957·a'pieu
//   (스킨푸드는 아마존 브랜드가 'SKINFOOD 1957' — 'skinfood' 단독은 없다 · 나머지 변형은 0개지만 표기가 생기면 저절로 합쳐지게 넣어 둔다).
//   ⚠ 동명 상품: 프리메라 = 라벨 프린터 잉크 카트리지(Primera Technology) · 헤라 = 사프란 · 아이오페 = 남의 세럼(Moptrek) — 제목으로 뺀다(NEW26_X).
var NEW26=["aromatica","aprilskin","april skin","illiyoon","aestura","mise en scene","miseenscene","mise en scène","ryo","hera","iope","primera","etude","etude house","espoir","tirtir","laka","skinfood","skinfood 1957","a'pieu","apieu"];
var NEW26V={"april skin":"aprilskin","miseenscene":"mise en scene","mise en scène":"mise en scene","etude house":"etude","skinfood 1957":"skinfood","apieu":"a'pieu"};
var NEW26_X=/saffron|\bspice|\bink\b|cartridge|printer|moptrek|\bwipes?\b/i;
// 일본 표기(keepa_week.js 의 JP 목록에 붙는다) — 11/26 .co.jp 자동완성: 어퓨는 가타카나 'アピュー'(199개 · a'pieu 는 없다) · 티르티르·에뛰드·라카·아로마티카·에이프릴스킨·미쟝센·스킨푸드(1957)는 미국과 같은 라틴 표기
var NEW26_JP=["アピュー"];
// 2026-11-26 브랜드501(비상장 · 사용자 "브랜드501 산하 애들도 해봐 합쳐주기 넣고") — 닥터멜락신·바버501·호토미·메종드펜세·시리즈와이(미국 상표 주인 Brand501 Corp).
//   Keepa 자동완성(11/26 · 8개국): dr.melaxin 은 8개국 다 · barber501·hotomi 는 일본만 · 메종드펜세·시리즈와이는 어디에도 없다(표기가 생기면 저절로 들어오게 넣어 둔다).
var B501=["dr.melaxin","dr. melaxin","melaxin","barber501","barber 501","hotomi","maison de p:ensee","maison de pensee","series y","seriesy"];
var B501V={"dr. melaxin":"dr.melaxin","melaxin":"dr.melaxin","barber 501":"barber501","maison de pensee":"maison de p:ensee","seriesy":"series y"};
// 2026-11-27 틱톡샵에만 있던 한국 브랜드 81개(phase.py TT_META)의 아마존 짝 — 사용자 "누락된 브랜드들 keepa로 그동안의 데이터 싹 채워봐". 키 = 틱톡샵 바구니 키(TT_MAP 값)라 국면 행이 하나로 합쳐진다.
//   표기는 11/27 미국 자동완성 + 실제 질의로 확인(자동완성 "없음"은 못 믿는다 · 0개 변형도 표기가 생기면 들어오게 남겨 둔다). 흔한 낱말 브랜드(ts·amuse·benton·leaders·lagom·kahi·2an·siot …)는 동명 상품이 섞여 NEW27_CAT(뷰티 카테고리)만 남긴다.
var NEW27=["sungboon editor", "sungboon", "sung boon editor", "dr.g", "dr. g", "drg", "gowoonsesang", "bioheal boh", "biohealboh", "bio heal boh", "bio-heal boh", "arencia", "colorgram", "dr.rejuall", "rejuall", "dr. rejuall", "drrejuall", "beplain", "be plain", "oganacell", "growus", "grow us", "ongredients", "mediheal", "banila co", "banila co.", "banilaco", "elroel", "dr.forhair", "dr. forhair", "drforhair", "dr forhair", "ohora", "nooni", "hetras.", "hetras", "iunik", "ilso", "dr.jart+", "dr. jart+", "dr.jart", "dr jart+", "klairs", "dear, klairs", "dear klairs", "dear,klairs", "i'm from", "im from", "i’m from", "wellage", "pyunkang yul", "pyunkangyul", "terez & honor", "terez&honor", "terez and honor", "cell fusion c", "cellfusionc", "cellfusion c", "amuse", "tfit", "purcell", "pur cell", "2an", "thome", "t-home", "siot", "lactomedi", "beaund", "age20's", "age 20's", "age20s", "ts", "ts shampoo", "tstrillion", "easydew", "easy dew", "purito", "purito seoul", "benton", "jung saem mool", "jungsaemmool", "heimish", "mary&may", "mary & may", "marymay", "holika holika", "nature republic", "dr.ceuracle", "dr. ceuracle", "dermafirm", "derma firm", "jayjun", "jayjun jj", "papa recipe", "paparecipe", "unove", "un:ove", "dr.different", "dr. different", "jmsolution", "jm solution", "rovectin", "wishtrend", "wish trend", "too cool for school", "meditherapy", "frudia", "dr.pepti", "dr. pepti", "drpepti", "koelf", "petitfee", "touch in sol", "touchinsol", "demaf", "leaders", "leaders insolution", "dear dahlia", "make p:rem", "makeprem", "make prem", "tocobo", "jumiso", "kundal", "needly", "skin&lab", "skin & lab", "mizon", "kahi", "dashu", "cosnori", "wonjin effect", "wonjin", "lagom", "hanskin", "neogen", "neogen dermalogy", "obge", "aplb", "kocostar", "klavuu", "bonajour", "ogana cell", "deardahlia"];
var NEW27V={"sungboon editor": "sungboon", "sung boon editor": "sungboon", "dr.g": "drg", "dr. g": "drg", "gowoonsesang": "drg", "bioheal boh": "biohealboh", "bio heal boh": "biohealboh", "bio-heal boh": "biohealboh", "dr.rejuall": "drrejuall", "rejuall": "drrejuall", "dr. rejuall": "drrejuall", "be plain": "beplain", "grow us": "growus", "banila co": "banilaco", "banila co.": "banilaco", "dr.forhair": "drforhair", "dr. forhair": "drforhair", "dr forhair": "drforhair", "hetras.": "hetras", "dr.jart+": "drjart", "dr. jart+": "drjart", "dr.jart": "drjart", "dr jart+": "drjart", "dear, klairs": "klairs", "dear klairs": "klairs", "dear,klairs": "klairs", "i'm from": "imfrom", "im from": "imfrom", "i’m from": "imfrom", "pyunkang yul": "pyunkangyul", "terez & honor": "terezhonor", "terez&honor": "terezhonor", "terez and honor": "terezhonor", "cell fusion c": "cellfusionc", "cellfusion c": "cellfusionc", "pur cell": "purcell", "t-home": "thome", "age20's": "age20s", "age 20's": "age20s", "ts": "tsshampoo", "ts shampoo": "tsshampoo", "tstrillion": "tsshampoo", "easy dew": "easydew", "purito seoul": "purito", "jung saem mool": "jsm", "jungsaemmool": "jsm", "mary&may": "marymay", "mary & may": "marymay", "holika holika": "holika", "nature republic": "naturerepublic", "dr.ceuracle": "drceuracle", "dr. ceuracle": "drceuracle", "derma firm": "dermafirm", "jayjun jj": "jayjun", "papa recipe": "paparecipe", "un:ove": "unove", "dr.different": "drdifferent", "dr. different": "drdifferent", "jm solution": "jmsolution", "wish trend": "wishtrend", "too cool for school": "tcfs", "dr.pepti": "drpepti", "dr. pepti": "drpepti", "petitfee": "koelf", "touch in sol": "touchinsol", "leaders insolution": "leaders", "dear dahlia": "deardahlia", "make p:rem": "makeprem", "make prem": "makeprem", "skin&lab": "skinlab", "skin & lab": "skinlab", "wonjin effect": "wonjin", "neogen dermalogy": "neogen", "ogana cell": "oganacell"};
// 동명 상품 거르기(11/27 미국 실측): 카테고리 = 뷰티 3760911 · 순위 없음(-1 · 닥터자르트·오호라 세트 상당수) · 건강 3760901(락토메디 유산균) · 유아 165796011(편강율 아토) ·
//   홈 1055398·자동차 15684181(헤트라스 디퓨저 — 한국 향 브랜드라 남긴다)만 남기고 음반(dr.g 52개)·의류(ts 28개)·실험실·반려동물(neogen)·식품(benton 과자)·공구(lagom 톱)는 뺀다.
//   흔한 낱말 브랜드(NEW27_RISK)는 뷰티 카테고리 밖이면 제목에 화장품 낱말이 있어야 남긴다.
var NEW27_CAT=[3760911,-1,0,3760901,165796011,1055398,15684181];
var NEW27_RISK=['ts','amuse','benton','leaders','lagom','kahi','2an','siot','ilso','thome','obge','dashu','neogen','dr.g','drg','kundal','needly','tfit','purcell','growus','nooni','wonjin','bonajour','beaund','unove','iunik'];
var NEW27_W=/serum|cream|toner|mask|shampoo|essence|ampoule|cleans|sunscreen|sun stick|spf|lotion|moistur|skin|hair|\blip|makeup|cushion|foundation|\bpads?\b|balm|gel\b|\boil\b|patch|nail|treatment|conditioner|scalp|mist|\beye|face|facial|body wash|peel|perfume|fragrance|diffuser|tint|mascara|brow|blush|beauty|cosmetic/i;
var NEW27_OK=r=>!NEW27.includes(r.rb)||(NEW27_CAT.includes(r.cat||0)&&(r.cat===3760911||!NEW27_RISK.includes(r.rb)||NEW27_W.test(r.t)));
var BRANDS=["abib","anua","atopalm","axis-y","beauty of joseon","belif","biodance","celimax","centellian 24","clio","clio professional","cosrx","d'alba piedmont","dr.althea","eqqualberry","equalberry","goodal","haruharu","innisfree","isntree","laneige","ma:nyo","medi-peel","medicube","missha","mixsoon","numbuzin","peripera","real barrier","rejuran","rom&nd","round lab","skin1004","some by mi","sulwhasoo","tonymoly","torriden","vt cosmetics","zeroid"].concat(LG_BRANDS,NEW26,B501,NEW27);   // ⚠ 83개 — Finder 브랜드 칸은 앞 50개만 먹는다: 주간 통합(keepa_week.js)은 50개씩 나눠 부른다 · 아래 KBPH_QUERY 를 손으로 쓸 땐 나눠서
var KBPH_QUERY={f:{productType:{values:["0"],filterType:"set"},brand:{filterType:"autocomplete",filter:BRANDS.join("###"),type:"isOneOf"},monthlySoldPeak:{filterType:"number",type:"greaterThanOrEqual",filter:50,filterTo:null}},s:[{colId:"monthlySold",sort:"desc"}],t:"g"};
// 배지 없는 상품(세트·듀오·번들) 두 번째 질의(2026-10-23 · 사용자 "Keepa 번들 놓치는 거 개선 안 됨?") — 아마존이 세트 상품엔 '지난달 N개 구매' 배지를 안 붙여서
//   위 질의(역대 배지 피크 ≥ 50)에 아예 안 걸린다. 10/22 확인: 세부 카테고리 Top100 에 든 바구니 브랜드 SKU 488개 중 68개(14%)가 바구니 밖이었고 거의 다 세트·번들
//   (AMZSUB 추정 매출로 메디큐브 Top100 물량의 9% · 셀리맥스 20% · 아누아 5%). 지금 순위 15만 위 안쪽만 받는다(곡선상 월 50개 안팎 — 그 밖은 0 에 가깝다).
//   순서: 위 질의로 KBPH.run() 이 끝나면 → location.hash 를 이 질의로 → 표가 차면 KBPH.runNB() → 끝나면 dump(). 이미 받은 ASIN 은 건너뛴다.
//   ⚠ 'SALES_current' 필터 키가 안 먹으면(표가 브랜드 전 상품으로 뜨면) 정렬만 남기고 15만 위를 넘는 페이지에서 멈춘다(runNB 가 순위를 보고 스스로 멈춘다).
var KBPH_QUERY_NB={f:{productType:{values:["0"],filterType:"set"},brand:{filterType:"autocomplete",filter:BRANDS.join("###"),type:"isOneOf"},SALES_current:{filterType:"number",type:"inRange",filter:1,filterTo:150000}},s:[{colId:"SALES_current",sort:"asc"}],t:"g"};
// 2026-12-04 진코스텍(추정) — 사용자 "진코스텍 제품 SKU들만 쫙 모아서 브랜드처럼 · 브랜드 이름은 진코스텍(추정) · 국면 탭에도".
//   정의 = 아마존 미국 상품 상세의 Manufacturer 칸이 Jincostech 인 상품(12/04 Finder 실측 46개 · 메디힐·아비브·VT·믹순·메디테라피·메리앤메이·모다모다 …).
//   Keepa 는 제조사 값을 소문자로 바꿔 '정확히 같은 값' 목록(isOneOf)으로만 걸린다 — 표기 변형을 다 적는다(새 표기가 보이면 여기 한 줄).
//   이 상품들은 메디힐·아비브·VT 브랜드 합에도 이미 들어 있다 → 브랜드 바구니(b)에는 더하지 않고 덤프의 sk 에 따로 싣는다(비중 분모 이중 계산 방지).
//   바구니 밖 브랜드(메리앤메이 등) 상품은 xo 표시 — 곡선 맞추기·브랜드 합에서 빼고 sk 에만 넣는다.
var JC_MAN=['jincostech','jincostech co., ltd.','jincostech co., ltd','jincostech co.,ltd','jincostech co.,ltd.','jincostech co ltd','jincostech inc.','jincostech corp.'];
var KBPH_QUERY_JC={f:{productType:{values:["0"],filterType:"set"},manufacturer:{filterType:"autocomplete",filter:JC_MAN.join("###"),type:"isOneOf"}},s:[{colId:"monthlySold",sort:"desc"}],t:"g"};
var JC_RE=/jin\s*cos\s*tech/i;
// 2026-12-20 미용기기 나눔(사용자 "미용기기도 같이 가능인가 — 메디큐브같은건 미용기기도 있는데" → "다같이해봐") — 상품마다 기기인가를 가린다.
//   Keepa 상품 객체의 itemTypeKeyword(아마존 품목 유형 · 나라와 무관하게 영어 · 메디큐브 부스터 프로 = wrinkle-and-anti-aging-devices) → 카테고리 맨 끝 이름 → (둘 다 없으면) 제목.
//   12/20 미국 메디큐브 600개 시험: 기기 45개(부스터 프로 X2·미니 부스터 프로·AGE-R 울트라 튠 …) · 헤어브러시('Styling Tools & Appliances' 아래)·실리콘 세안 브러시는 안 걸린다.
//   마사지기는 제목에 전동·충전·LED·EMS 같은 말이 있을 때만(실리콘 두피 마사지 브러시는 기기가 아니다). keepa_week.js slim 이 itemTypeKeyword·categoryTree 끝 두 칸을 남긴다.
window.KDEV=function(d){ const kw=String(d.itemTypeKeyword||'').toLowerCase(), ct=d.categoryTree||[], leaf=String((ct[ct.length-1]||{}).name||''), t=String(d.title||'');
  const MS=/massag|マッサージ/i, EL=/electric|vibrat|recharg|cordless|\busb\b|\bled\b|\bems\b|microcurrent|galvanic|heated|電動|振動|充電/i;
  if(MS.test(kw)||MS.test(leaf)) return EL.test(t);
  if(/(^|-)devices?($|-)|steamer|hair-dryer|blow-dryer|straightener|flat-iron|curling-iron|curling-wand|hot-air-brush|epilator|hair-removal|light-therapy|microdermabrasion|microcurrent|electric-/.test(kw)) return true;
  if(/devices?$|geräte|appareil|dispositiv|aparato|美顔器|steamer|hair dryer|straightener|flat iron|curling iron|epilator|hair removal|light therapy|microdermabrasion/i.test(leaf)) return true;
  return !kw&&/booster ?pro\b|\bage-?r\b|derma ?air|microcurrent|galvanic|red light therapy|led (face|facial) mask|美顔器|ブースタープロ/i.test(t); };
window.KBPH=window.KBPH||{};
(function(K){
  const api=()=>document.querySelector('.ag-root-wrapper').__agComponent.gridApi;
  K.rows={}; K.done=false; K.log=[]; K.nbq=false; K.nbMax=0; K.sn=new Set();
  K.collect=function(){ (window.__kwNodes?(f=>window.__kwNodes.forEach(d=>f({data:d}))):(f=>api().forEachNode(f)))(n=>{ const d=n.data; if(!d||!d.asin||d.domainId!==1) return; const s=d.stats||{}, g=(a,i)=>a&&a[i]!=null?a[i]:-1;
    if(K.nbq){ const rc=(s.current&&s.current[3])||-1; if(rc>K.nbMax) K.nbMax=rc; K.sn.add(d.asin); if(K.rows[d.asin]) return; }
    if(K.xoq&&K.rows[d.asin]){ if(JC_RE.test(d.manufacturer||'')) K.rows[d.asin].jc=1; return; }   // 진코스텍 질의(xo) — 이미 받은 바구니 상품이면 표시만
    K.rows[d.asin]={nbq:K.nbq?1:0,xo:K.xoq?1:0,dv:window.KDEV(d)?1:0,jc:JC_RE.test(d.manufacturer||'')?1:0,a:d.asin,p:d.parentAsin||d.asin,rb:(d.brand||'').toLowerCase(),b:(b=>b==='equalberry'?'eqqualberry':b==='clio professional'?'clio':(LGV[b]||NEW26V[b]||B501V[b]||NEW27V[b]||b))((d.brand||'').toLowerCase()),t:(d.title||'').slice(0,70),msh:d.monthlySoldHistory||[],
      bb:[g(s.current,18),g(s.avg90,18),g(s.avg365,18)],pr:K.prices(s),cat:d.salesRankReference||0,hr:d.historicalSalesRankAverages||[],r30:(s.avg30&&s.avg30[3])||-1,rc:(s.current&&s.current[3])||-1,
      bx:(h=>({s:h.length?String(h[h.length-1]):'',t:h.length>1?+h[h.length-2]:0}))(d.buyBoxSellerIdHistory||[]),no:d.COUNT_NEW_current==null?-1:d.COUNT_NEW_current,rv:(s.current&&s.current[17])||0,rt:(s.current&&s.current[16])||0}; }); };
  // 가격(센트) — 바이박스 → 신품 최저 → 아마존가 · 30·90·180·365일 평균을 구간으로 풀어 달 나이에 맞춘다(kbeauty/keepa.js 와 같은 식 · 2026-10-21 금액 환산)
  K.prices=function(st){ const w=k=>{ if(!st||!st[k]) return -1; for(const i of [18,1,0]){ const v=st[k][i]; if(v>0) return v; } return -1; };
    const p30=w('avg30'),p90=w('avg90'),p180=w('avg180'),p365=w('avg365'),cur=w('current'), ok=(x,r)=>x>0&&r>0&&x<r*3&&x>r/3, a=p30>0?p30:cur;
    let s2=(p90>0&&p30>0)?(90*p90-30*p30)/60:p90; if(!ok(s2,p90)) s2=p90>0?p90:a;
    let s3=(p180>0&&p90>0)?(180*p180-90*p90)/90:p180; if(!ok(s3,p180)) s3=p180>0?p180:s2;
    let s4=(p365>0&&p180>0)?(365*p365-180*p180)/185:p365; if(!ok(s4,p365)) s4=p365>0?p365:s3;
    return [a,s2,s3,s4]; };
  K.run=function(){ (async()=>{ const sl=ms=>new Promise(r=>setTimeout(r,ms)); K.collect(); const tp=api().paginationGetTotalPages();
    const cnt=()=>Object.keys(K.rows).length+K.sn.size;
    for(let p=1;p<tp;p++){ const b=cnt(); api().paginationGoToPage(p);
      for(let w=0;w<40;w++){ await sl(500); K.collect(); if(cnt()>b+60) break; }
      await sl(1000); K.collect(); K.log.push(p+':'+Object.keys(K.rows).length);
      if(K.nbq&&K.nbMax>150000) break; }
    K.done=true; })(); return 'started'; };
  // 주간 통합 수집(keepa_week.js · 2026-11-01)이 이미 받은 상품 객체로 행을 채운다 — 표를 다시 부르지 않는다.
  //   A = 배지 질의(역대 피크 ≥ 50)에 걸린 상품 · B = 순위 질의에만 걸린 상품(배지 없음 · 지금 순위 15만 위 안만 넘긴다 — 옛 runNB 와 같은 범위)
  K.fromObjs=function(A,B,C){ K.rows={}; K.sn=new Set(); K.nbMax=0; K.nbq=false; window.__kwNodes=A; K.collect(); K.nbq=true; window.__kwNodes=B||[]; K.collect(); K.nbq=false; K.xoq=true; window.__kwNodes=C||[]; K.collect(); K.xoq=false; window.__kwNodes=null; K.done=true; return Object.keys(K.rows).length; };
  // 진코스텍 질의만 따로(2026-12-04 · 손으로 붙일 때) — 표를 KBPH_QUERY_JC 로 연 뒤 K.runJC() → K.fixC 에 그 회차 곡선을 넣고 dump()
  K.runJC=function(){ K.xoq=true; K.collect(); K.xoq=false; K.done=true; return Object.values(K.rows).filter(r=>r.jc).length; };
  K.runNB=function(){ K.nbq=true; K.nbMax=0; K.sn=new Set(); K.done=false; return K.run(); };
  // 그달 가격(센트) — 달 가운데가 오늘에서 며칠 전인가로 구간을 고른다 · 1년 넘은 달은 185~365일 전 평균(그 앞 가격 이력은 Finder 행에 없다) · 가격을 모르면 0
  K.px=function(r,j,months){ const p=r.pr||[]; if(!(p[0]>0)) return 0; const age=(Date.now()-(months[j][0]+14*86400000))/86400000;
    const v=j===35||age<=45?p[0]:age<=105?p[1]:age<=195?p[2]:p[3]; return v>0?v:p[0]; };
  K.status=()=>JSON.stringify({n:Object.keys(K.rows).length,done:K.done,last:K.log.slice(-2)});  // ⚠ 마켓이 .com 이 아니면(유럽·일본 수집 뒤 그대로면) 행이 하나도 안 잡힌다 — 오른쪽 위 마켓 선택을 .com 으로(2026-10-22 일본 표를 미국으로 읽을 뻔했다)
  K.dump=function(){
    const KM=k=>(k+21564000)*60000, now=Date.now(), today=new Date(), months=[], ML=[];
    for(let j=35;j>=0;j--){ const d=new Date(Date.UTC(today.getUTCFullYear(),today.getUTCMonth()-j,1)); months.push([d.getTime(),Date.UTC(d.getUTCFullYear(),d.getUTCMonth()+1,1)]); ML.push(d.toISOString().slice(0,7)); }
    // ⚠ VDL 은 동명 브랜드(전기자전거·USB 케이블)가 섞인다(2026-11-03 · 15개 중 7개) — LG 브랜드는 제목으로 그런 상품을 뺀다.
    // 그달 판매량 = 그달 마지막 7일 배지의 중앙값(2026-10-22) — 배지는 '지난 30일 구매'라 월말 값이 곧 그달 한 달치다(kbeauty/keepa.js 와 같은 식).
    //   예전엔 그달 동안의 배지를 시간 평균했는데, 그러면 반 달 밀려 6월 하순 프라임데이가 7월로 넘어갔다(라네즈 2026-06 14.6만 → 7월 38.7만 · 월말식 42.1만 → 12.0만).
    //   진행 중인 달 = 지금까지 마지막 7일(= 최근 30일 한 달치).
    const ms=h=>{ const pts=[]; for(let i=0;i<h.length;i+=2) pts.push([KM(h[i]),h[i+1]]);
      const at=t=>{ let v=0; for(let i=0;i<pts.length&&pts[i][0]<=t;i++) v=Math.max(pts[i][1],0); return v; };
      return months.map(([s,e])=>{ e=Math.min(e,now); if(e<=s) return 0; const a=[]; for(let k=0;k<7;k++){ const t=e-1-k*86400000; if(t<s) break; a.push(at(t)); }
        a.sort((x,y)=>x-y); const n=a.length; return n?Math.round(n%2?a[(n-1)/2]:(a[n/2-1]+a[n/2])/2):0; }); };
    const B={}, rows=Object.values(K.rows).filter(NEW27_OK).filter(r=>!(NEW26.includes(r.rb)&&NEW26_X.test(r.t))).filter(r=>!(LG_BRANDS.includes(r.rb)&&/\bbike|bicycle|ebike|\bcable|charg|\busb\b|\btire|scooter|battery|phone case|motor|helmet|\bpedal/i.test(r.t))).filter(r=>r.b!=='clio'||r.rb==='clio professional'||(/^clio\b/i.test(r.t)&&!/yogurt|fishing|shower|kayak|grab bar|tarp|clip|foot rest|rod |hot chocolate/i.test(r.t)));
    rows.forEach(r=>{ r.mf=ms(r.msh); r.m=r.mf.slice(); for(let i=1;i<r.msh.length;i+=2) if(r.msh[i]>0){ r.first=KM(r.msh[i-1]); break; } r.nb=r.nbq&&!r.first?1:0; });
    // ── 배지 구간 안의 위치를 순위로 정한다(2026-10-22 · 사용자 "구간이 거칠다 — 20~30% 변화가 안 보인다") ──
    //   배지 = 구간 아랫값(50·100·200…900·1천·2천…9천·1만·2만…·10만+). 구간 안 어디쯤인지는 그달 평균 판매 순위(historicalSalesRankAverages · 이번 달 = 30일 평균)로 정한다:
    //   ① 순위 → 판매량 곡선(꺾은 멱함수 · 20~3만 위 · 최근 12개 완결 달 · 구간 가운데값에 맞춤) ② 상품(부모)마다 수준 보정(그 상품의 '가운데값 ÷ 곡선' 중앙값 —
    //   카테고리·옵션 차이를 흡수) ③ 보정한 곡선값을 그달 배지 구간 [아랫값, 윗값) 안으로 자른다. 배지가 없는 달(50개 미만)은 아래 '배지 없는 달 채우기'.
    //   옵션(자식 ASIN)이 순위를 같이 쓰면 묶음 단위로 구간을 더해 자르고 아랫값 비율로 나눈다.
    //   검증(10/22 미국 3,544개): 이웃 달을 뺀 보정으로 그달 구간을 맞힌 비율 54%(직전 달 구간을 그대로 쓰면 37%) · 중앙 오차 17%(직전 달 26%) ·
    //   배지가 그대로인데 순위가 15% 넘게 움직인 경우 다음 달 배지가 움직인 방향이 순위 쪽 70%.
    { const hiOf=v=>v<100?100:v<1000?v+100:v<10000?v+1000:v<100000?v+10000:v*2, X0=Math.log(1000), XL=Math.log(20), XH=Math.log(30000);
      const rkOf=(r,j)=>{ let x; if(j<35){ const d=new Date(months[j][0]); const M=d.getUTCFullYear()*12+d.getUTCMonth(); x=(r.hr||[])[((M%36)+36)%36]; } else x=r.r30>0?r.r30:r.rc; return x>0?x:0; };
      rows.forEach(r=>{ r.rk=[]; for(let j=0;j<36;j++) r.rk.push(rkOf(r,j)); });
      const grp=j=>{ const g={}; rows.forEach(r=>{ const rk=r.rk[j]; if(!(rk>0)||!(r.mf[j]>0)) return; const k=r.p+'|'+Math.round(rk); const o=g[k]=g[k]||{p:r.p,rk,lo:0,hi:0,kids:[],xo:1}; if(!r.xo) o.xo=0; o.lo+=r.mf[j]; o.hi+=hiOf(r.mf[j]); o.kids.push(r); }); return Object.values(g); };
      const G=[]; for(let j=0;j<36;j++) G.push(grp(j));
      const bins={}; for(let j=23;j<35;j++) G[j].forEach(g=>{ if(g.xo||g.lo<50||g.rk<20||g.rk>30000) return; const x=Math.log(g.rk), b=Math.floor(x/0.25); (bins[b]=bins[b]||[]).push(Math.log(Math.sqrt(g.lo*g.hi))); });
      const pts=[]; for(const b in bins){ const ys=bins[b].sort((p,q)=>p-q); if(ys.length<6) continue; pts.push([(+b+0.5)*0.25,ys[ys.length>>1],Math.sqrt(ys.length)]); }
      const S=[[0,0,0],[0,0,0],[0,0,0]],T=[0,0,0]; pts.forEach(([x,y,w])=>{ const z=[1,Math.min(x,X0),Math.max(0,x-X0)]; for(let i=0;i<3;i++){ T[i]+=w*z[i]*y; for(let k=0;k<3;k++) S[i][k]+=w*z[i]*z[k]; } });
      const det3=m=>m[0][0]*(m[1][1]*m[2][2]-m[1][2]*m[2][1])-m[0][1]*(m[1][0]*m[2][2]-m[1][2]*m[2][0])+m[0][2]*(m[1][0]*m[2][1]-m[1][1]*m[2][0]);
      const D=det3(S), C=K.fixC?[K.fixC.a,K.fixC.b1,K.fixC.b2]:Math.abs(D)>1e-9?[0,1,2].map(k=>det3(S.map((row,i)=>row.map((v,q)=>q===k?T[i]:v)))/D):null;
      // K.fixC = {a,b1,b2}(2026-11-26) — 브랜드 몇 개만 따로 받아 기존 회차 파일에 붙일 때 그 회차의 곡선(fit)을 그대로 쓴다(브랜드 몇 개로 곡선을 다시 맞추면 바구니와 잣대가 달라진다 · 11/03 LG 때 손으로 한 것)
      if(C&&(K.fixC||pts.length>=6)){ const f=x=>Math.exp(C[0]+C[1]*Math.min(x,X0)+C[2]*Math.max(0,x-X0));
        const cur=r=>{ const x=Math.log(r); return x<XL?f(XL)*Math.pow(20/r,0.35):x>XH?f(XH)*Math.pow(30000/r,1.4):f(x); };
        const off={}; for(let j=0;j<35;j++) G[j].forEach(g=>{ if(g.lo<50) return; (off[g.p]=off[g.p]||[]).push(Math.log(Math.sqrt(g.lo*g.hi)/cur(g.rk))); });
        const ko={}; for(const p in off){ const a=off[p].sort((x,y)=>x-y); ko[p]=a.length>=4?a[a.length>>1]:0; }
        let nIn=0,nAll=0; for(let j=0;j<36;j++) G[j].forEach(g=>{ const e=Math.min(Math.max(Math.exp(ko[g.p]||0)*cur(g.rk),g.lo),g.hi*0.999); nAll++; if(e>g.lo&&e<g.hi*0.999) nIn++; g.kids.forEach(r=>{ r.m[j]=Math.round(e*r.mf[j]/g.lo); }); });
        // 배지 없는 달 채우기(2026-10-22 · 사용자 '월판매량 추정 방식에 문제 있는 거 아니냐' — 네오팜) — 순위는 있는데 그 묶음에 배지가 하나도 없는 달(= 옵션마다 50개 미만)은
        //   0 이 아니라 곡선값(상품 수준 보정 포함) · 단 순위 있는 옵션당 49개 상한(KBCH keepa.js 와 같은 규칙). 0 으로 두면 작은 SKU 가 50개를 넘는 순간 '성장'으로 잡혔다 —
        //   KBCH 곡선식 대비 3Q26 전년비: 제로이드 +223% vs +138% · 리얼베리어 +16% vs −27% · 셀리맥스 +275% vs +201%(큰 브랜드는 ±5%p).
        { let nF=0; for(let j=0;j<36;j++){ const P={}; rows.forEach(r=>{ const rk=r.rk[j]; if(!(rk>0)||r.nb) return; const k=r.p+'|'+Math.round(rk); const o=P[k]=P[k]||{p:r.p,rk,bad:0,kids:[]}; if(r.mf[j]>0) o.bad=1; o.kids.push(r); });
          Object.values(P).forEach(g=>{ if(g.bad) return; const e=Math.min(Math.exp(ko[g.p]||0)*cur(g.rk),49*g.kids.length); if(!(e>=1)) return; g.kids.forEach(r=>{ r.m[j]=Math.round(e/g.kids.length); }); nF++; }); } K.nFill=nF; }
        // 배지가 한 번도 없는 상품(세트·번들 · 두 번째 질의로 받은 것) — 49개 상한 없이 곡선값. 수준 보정은 같은 브랜드 배지 상품들의 보정값 중앙값(자기 배지가 없어서).
        //   ⚠ 배지로 확인할 길이 없는 추정이라 브랜드 블록에 따로 ub 로 싣는다(화면이 비중을 적는다).
        { const pb={}; rows.forEach(r=>{ if(!r.nb&&ko[r.p]!=null) pb[r.b]=pb[r.b]||{}, pb[r.b][r.p]=ko[r.p]; });
          const kb={}; for(const b in pb){ const a=Object.values(pb[b]).sort((x,y)=>x-y); kb[b]=a.length?a[a.length>>1]:0; }
          // ⚠ 2026-11-24 고침 — 순위는 부모 것이다. 배지 있는 형제 옵션(같은 부모 · 같은 순위 ±2위/2%)이 있는 배지 없는 옵션은 세트가 아니다:
          //   그 순위는 형제들 판매가 만든 것이고 그 판매는 이미 배지로 셌다. 곡선값을 주면 같은 판매를 두 번 센다(바이오던스 Pack of 2 ×5 ·
          //   11/11 등록 · 부모 B0FPMN9D69 순위 2위를 물려받아 11/21 회차 54.7만 개 · 힌스·미샤·토니모리·롬앤·클리오 호수 옵션 15~66% 상시 과대).
          //   이런 옵션은 순위로는 판매를 알 수 없다 → 옵션당 49개 상한(배지 없는 달 채우기와 같은 규칙) · K.nNBs 로 센다.
          // ⚠ 2026-12-26 고침 — 100위 안에서는 같은 부모 순위도 읽은 시각에 따라 몇 칸씩 흔들린다: 닥터멜락신 새 옵션 Reju PDRN 멀티밤(B0HSMRGHN3 · 배지 없음 · 지금 51위)이
          //   배지 있는 형제(B0CNCL35CH 칼슘 멀티밤 · 100K+ · 55위 · 부모 B0HGM5N5L3)와 4칸 차이라 ±2위를 벗어나 곡선값 38.5만 개(12월 브랜드 판매의 37%)를 통째로 받았다 → 절대 폭을 5위로.
          const near=(x,y)=>x>0&&y>0&&Math.abs(x-y)<=Math.max(5,Math.min(x,y)*0.02);
          // ⚠ 2026-12-03 고침 — 새 옵션(11/11 등록 · 메디큐브 바디필샷 등 5개)은 지금 순위가 배지 있는 형제와 똑같은데(233·801·3,438·4,409위) 등록 달 평균 순위가
          //   부분 달(20일) 평균이라 ±2% 를 벗어났다(298 vs 263) → '자기 순위 세트'로 곡선값을 통째로 받아 메디큐브 11월 약 8.3만 개를 두 번 셌다.
          //   지금 순위(rc)가 배지 있는 형제와 같으면(±2위/2%) 그 옵션은 부모 순위를 쓰는 것 → 모든 달 옵션당 49개 상한(K.nNBr 로 센다).
          const RC={}; rows.forEach(r=>{ if(!r.nb&&r.rc>0) (RC[r.p]=RC[r.p]||[]).push(r.rc); });
          const shNow=r=>r.rc>0&&(RC[r.p]||[]).some(x=>near(x,r.rc));
          let nN=0, nS=0, nR=0; for(let j=0;j<36;j++){ const SB={}; rows.forEach(r=>{ if(r.nb) return; const rk=r.rk[j]; if(rk>0) (SB[r.p]=SB[r.p]||[]).push(rk); });
            const P={}; rows.forEach(r=>{ if(!r.nb) return; const rk=r.rk[j]; if(!(rk>0)) return; const k=r.p+'|'+Math.round(rk); (P[k]=P[k]||{p:r.p,rk,b:r.b,kids:[]}).kids.push(r); });
            Object.values(P).forEach(g=>{ const shM=(SB[g.p]||[]).some(x=>near(x,g.rk)), shR=!shM&&g.kids.some(shNow), sh=shM||shR; let e=Math.exp(kb[g.b]||0)*cur(g.rk); if(sh){ e=Math.min(e,49*g.kids.length); nS++; if(shR) nR++; } if(!(e>=1)) return; g.kids.forEach(r=>{ r.m[j]=Math.round(e/g.kids.length); }); nN++; }); } K.nNB=nN; K.nNBs=nS; K.nNBr=nR; }
        K.fit={a:+C[0].toFixed(3),b1:+C[1].toFixed(3),b2:+C[2].toFixed(3),bins:pts.length,inb:+(nIn/nAll).toFixed(3),fill:K.nFill,nb:K.nNB||0,nbShared:K.nNBs||0,nbSharedNow:K.nNBr||0,nbSku:rows.filter(r=>r.nb).length}; }
    }
    const mkA=()=>({u:Array(36).fill(0),uf:Array(36).fill(0),ub:Array(36).fill(0),v:Array(36).fill(0),up:Array(36).fill(0),n1k:Array(36).fill(0),nw:Array(36).fill(0),pw:[0,0],nsku:0,top:null,du:Array(36).fill(0),dvv:Array(36).fill(0),dn:0,dtop:null});
    const acc=(o,r)=>{ o.nsku++;
      if(r.dv){ o.dn++; for(let j=0;j<36;j++){ o.du[j]+=r.m[j]; o.dvv[j]+=r.m[j]*K.px(r,j,months); } const q=r.m[32]+r.m[33]+r.m[34]; if(!o.dtop||q>o.dtop.q) o.dtop={asin:r.a,t:r.t.slice(0,42),q}; }   // 미용기기 몫(2026-12-20) — 브랜드 합 u·v 안에 들어 있는 부분
      const f=r.first?((new Date(r.first).getUTCFullYear()*12+new Date(r.first).getUTCMonth())-(new Date(months[0][0]).getUTCFullYear()*12+new Date(months[0][0]).getUTCMonth())):99;
      for(let j=0;j<36;j++){ const u=r.m[j]; o.u[j]+=u; o.uf[j]+=r.mf[j]; if(r.nb) o.ub[j]+=u; const px=K.px(r,j,months); o.v[j]+=u*px; if(px>0) o.up[j]+=u; if(u>=1000) o.n1k[j]++; if(f<=j&&f>=j-11) o.nw[j]+=u; }
      const w=r.m[33]+r.m[34]; if(r.bb[0]>0&&r.bb[2]>0){ o.pw[0]+=w*r.bb[0]; o.pw[1]+=w*r.bb[2]; }
      const q=r.m[32]+r.m[33]+r.m[34]; if(!o.top||q>o.top.q) o.top={asin:r.a,t:r.t.slice(0,42),u:r.m[34],q}; };
    rows.forEach(r=>{ if(r.xo) return; acc(B[r.b]=B[r.b]||mkA(), r); });
    const JR=rows.filter(r=>r.jc), JA=mkA(); JR.forEach(r=>acc(JA,r));   // 진코스텍(추정) — 바구니 안팎 상관없이 제조사 칸 기준
    // 바이박스 없음·품절(2026-10-22 · 사용자 '센텔리안24 판매량 40% 가 바이박스 없음 — 무슨 이슈냐') — 최근 30일 판매량(r.m[35]) 기준으로 센다.
    //   품절 = 신품 판매자 0 · 바이박스 없음 = 판매자는 있는데 바이박스가 비어 있다(-1·-2 · 아마존이 '장바구니'를 내린 상태 — 가격 비교 등으로 억제).
    //   둘 다 장바구니 버튼이 없어 판매가 줄어든다. 행이 수집 시점 상태라 한 번의 스냅샷이다.
    const BX={}; rows.forEach(r=>{ const u=r.m[35]; if(r.xo||!(u>0)||!r.bx) return; const sup=(r.bx.s==='-1'||r.bx.s==='-2')&&r.no>0&&r.bx.t&&(now-KM(r.bx.t))>=3*86400000, oos=r.no===0; if(!sup&&!oos) return;  // 억제는 3일 넘게 이어진 것만(2026-10-22 — 센텔리안24 마데카 크림이 하루 억제됐다 돌아온 걸 '판매가 꺾인다'로 경고했다 · Keepa 30일 바이박스 통계로 억제·품절 4%뿐)
      const o=BX[r.b]=BX[r.b]||{s:0,o:0,top:null}; if(oos) o.o+=u; else o.s+=u; if(!o.top||u>o.top.u) o.top={asin:r.a,t:r.t.slice(0,42),u,k:oos?'o':'s',since:r.bx.t?new Date(KM(r.bx.t)).toISOString().slice(0,10):'',n:r.no}; });
    // 최근 30일 창(2026-10-24 · 사용자 "최근 7일·4주·3개월로 주는 게 좋을까" → 3개월은 완결 달, 조짐은 최근 30일 vs 직전 30일) —
    //   배지 = 그 시점까지 30일 합이라 '오늘 배지' = 최근 30일 · '30일 전 배지' = 직전 30일 · '365일 전'·'395일 전' = 작년 같은 두 창.
    //   보정 없이 배지 아랫값 합(하한)이다 — 비중(바구니 안 몫)으로만 쓰므로 하한 치우침은 대부분 상쇄. 배지 없는 세트(nb)는 0.
    const atK=(h,t)=>{ let v=0; for(let i=0;i<h.length;i+=2){ if(KM(h[i])>t) break; v=Math.max(h[i+1],0); } return v; };
    const R30=[0,30,365,395].map(d=>now-d*86400000), RB={};
    rows.forEach(r=>{ if(r.xo) return; const o=RB[r.b]=RB[r.b]||[0,0,0,0]; R30.forEach((t,i)=>{ o[i]+=atK(r.msh,t); }); });
    const JB=[0,0,0,0]; JR.forEach(r=>{ R30.forEach((t,i)=>{ JB[i]+=atK(r.msh,t); }); });
    // 3달·1달 창(2026-10-27 · 사용자 "국면 탭은 QoQ 가 아니라 3달이랑 1달로 — 주마다 데이터 쌓아서") — 기준점 = 지금부터 14일 간격 7개(최근 12주 · 지도 꼬리),
    //   기준점마다 [0·30·60·90·120·150·365·395·425일 전] 배지 아랫값 합. 3달 = 0+30+60일 전(최근 90일) vs 90+120+150(직전 90일) · 작년 같은 90일 = 365+395+425 ·
    //   1달 = 0 vs 30 · 작년 365. 배지 = 그 시점까지 30일 합이라 30일 간격 세 개를 더하면 90일이 빈틈없이 덮인다. 달력과 무관해 매주 수집할 때마다 창이 일주일씩 밀린다.
    const RWO=[0,30,60,90,120,150,365,395,425], RWN=7, RWS=14, RW={};
    const rwAdd=(o,r)=>{ for(let a=0;a<RWN;a++) RWO.forEach((d,i)=>{ o[a][i]+=atK(r.msh,now-(a*RWS+d)*86400000); }); };
    rows.forEach(r=>{ if(r.xo) return; rwAdd(RW[r.b]=RW[r.b]||Array.from({length:RWN},()=>RWO.map(()=>0)), r); });
    const JW=Array.from({length:RWN},()=>RWO.map(()=>0)); JR.forEach(r=>rwAdd(JW,r));
    const out={asOf:new Date().toISOString().slice(0,10),months:ML,partial:ML[35],fit:K.fit||null,r30t:new Date(now).toISOString().slice(0,10),rws:RWS,...(window.__kwBF?{bf:window.__kwBF}:{}),b:{}};   // bf = 잠깐 뜬 남의 배지를 고친 이력으로 지은 덤프(keepa_week.js v11 W.clean · 2026-12-24) — 없으면 phase.py 가 손으로 적은 고침표(BADGE_FIX)를 쓴다
    for(const k in B){ const o=B[k]; out.b[k]={u:o.u,uf:o.uf,...(o.ub.some(x=>x>0)?{ub:o.ub}:{}),v:o.v.map(x=>Math.round(x/100)),pc:o.u[34]?Math.round(o.up[34]/o.u[34]*1000)/1000:null,n1k:o.n1k,nw:o.nw,pi:o.pw[1]?Math.round(o.pw[0]/o.pw[1]*1000)/1000:null,nsku:o.nsku,top1:o.top?{asin:o.top.asin,t:o.top.t,u:o.top.u}:null,bx:BX[k]?{s:BX[k].s,o:BX[k].o,top:BX[k].top}:null,r30:RB[k]||[0,0,0,0],rw:RW[k]||null,
      ...(o.dn&&o.du.some(x=>x>0)?{dv:{u:o.du,v:o.dvv.map(x=>Math.round(x/100)),n:o.dn,top:o.dtop?{asin:o.dtop.asin,t:o.dtop.t}:null}}:{})}; }
    // 진코스텍(추정) — 브랜드 블록과 같은 칸 + SKU 목록(최근 3개 완결 월 합 순 · 40개까지)
    if(JR.length){ const o=JA; out.sk={jincostech:{ko:'진코스텍(추정)',co:'진코스텍',def:'아마존 미국 Manufacturer 칸 = Jincostech',u:o.u,uf:o.uf,...(o.ub.some(x=>x>0)?{ub:o.ub}:{}),v:o.v.map(x=>Math.round(x/100)),pc:o.u[34]?Math.round(o.up[34]/o.u[34]*1000)/1000:null,nsku:o.nsku,
      top1:o.top?{asin:o.top.asin,t:o.top.t,u:o.top.u}:null,r30:JB,rw:JW,
      // 2026-12-04 사용자 "판매액으로도 · 자세히" — SKU 마다 월 판매액(달러 · 24~35칸 = 최근 12개월)·지금 가격(센트→달러)·평점·리뷰, 브랜드별 36개월 판매량·판매액(br)
      br:(()=>{ const o={}; JR.forEach(r=>{ const k=r.rb||'?', x=o[k]=o[k]||{u:Array(36).fill(0),v:Array(36).fill(0),n:0}; x.n++; for(let j=0;j<36;j++){ x.u[j]+=r.m[j]; x.v[j]+=r.m[j]*K.px(r,j,months)/100; } });
        for(const k in o) o[k].v=o[k].v.map(Math.round); return o; })(),
      skus:JR.map(r=>({a:r.a,p:r.p,b:r.rb,t:r.t.slice(0,60),xo:r.xo,q:r.m[32]+r.m[33]+r.m[34],u:r.m.slice(24),v:r.m.slice(24).map((u,i)=>Math.round(u*K.px(r,24+i,months)/100)),px:(r.pr&&r.pr[0]>0)?Math.round(r.pr[0])/100:null,rv:r.rv||0,rt:r.rt||0,b30:atK(r.msh,now)})).sort((x,y)=>y.q-x.q||y.b30-x.b30).slice(0,60)}}; }
    let el=document.getElementById('__dump'); if(!el){ el=document.createElement('article'); el.id='__dump'; el.style.cssText='position:fixed;top:0;left:0;width:10px;height:10px;overflow:hidden;opacity:0.01;z-index:-1'; document.body.appendChild(el); }
    el.textContent='DUMPSTART'+JSON.stringify(out)+'DUMPEND'; return el.textContent.length; };
})(window.KBPH);
/* 이퀄베리는 아마존 브랜드 표기가 둘(EQQUALBERRY · 새 제품 EQUALBERRY)이라 수집 때 하나로 합친다(2026-10-21).
   덤프의 b[브랜드] 에는 ko(한글 이름)·co(상장사)가 없다 — 저장할 때 직전 kbeauty/data/phase/*.json 에서 옮겨 붙일 것(새 브랜드면 손으로). */
