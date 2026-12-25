#!/usr/bin/env python3
"""겔마스크류(아이패치 · 얼굴 겔마스크) SKU 전체 → public/data/patchgel.json
(2026-12-23 · 사용자 "겔마스크 아닌 류들은 없애 · 지역도 다 넓혀서 · sku 하나하나 누가 만드는지 레퍼런스 다 확인해서 쌓아야")

재료(data/patch/)
  keepa-<나라>.txt.gz   아마존 8개국(us uk ca de fr it es jp) — patch_keepa.js 덤프(36개월을 매번 통째로 다시 받는다 → 파일을 갈아 끼운다)
  tt-<나라>.json.gz     틱톡샵 — fastmoss_patch.js 덤프를 날짜로 이어 붙인 것(us gb de fr it es jp id vn th my ph sg mx)
  lines.tsv             제품 줄 — 브랜드·제목 정규식으로 SKU 를 한 제품으로 묶는다(손으로 고친다)
  makers.tsv            제품 줄 → 누가 만드나 + 근거 링크(손으로 고친다 · 한 줄 = 근거 하나)
  splits.tsv            한 제품에 제조사가 둘 이상일 때 누구 몫으로 세나(나라·시작달·비율 · 자료/가정 · 까닭 · 손으로 고친다)
  packs.tsv             한 상자에 몇 장·몇 쌍인지 제목으로 안 읽히는 SKU(손으로 확인 · 나머지는 patch_pack.py 가 제목에서 읽는다)
  filed.tsv             회사가 정기보고서에 적은 하이드로겔 생산실적(제닉·진코스텍·아이큐어)과 분기 매출(rev — 그 셋 + 코스맥스 그룹 하이드로겔 공장인 코스맥스비티아이) · 분기마다 손으로
  oy_makers.tsv         올리브영 상품정보제공고시 '화장품제조업자'(2026-12-23 270개 · makers.tsv 의 근거 원본)
  bpom_makers.tsv       인도네시아 식약청(BPOM) 등록 제조공장(2026-12-23 927건 · 근거 원본)
  anvisa_makers.tsv     브라질 위생감시국(ANVISA) 신고 제조공장(2026-12-24 110건 · 근거 원본)
쓰는 법
  python3 kbeauty/patch.py                       다시 만들기
  python3 kbeauty/patch.py --keepa <텍스트> [...]  Keepa 덤프 갈아 끼우고 다시(머리줄의 나라 번호로 파일을 고른다)
  python3 kbeauty/patch.py --tt <텍스트> [...]   틱톡샵 덤프 더하고 다시(상품 번호 앞 'GB:' 로 나라를 가른다 · 없으면 미국)
  python3 kbeauty/patch.py --todo                제조사를 모르는 제품을 판매액 큰 순으로 — 조사할 차례
  python3 kbeauty/patch.py --due                 정기 회차가 부른다
화면 = 화장품 트렌드 탭 '국면' 칸 맨 아래 #cosPatch(js/patchgel.js · 그 칸을 열 때만 받는다).

판매량 = 그달 배지('지난 달 N+ 구매') 구간 안을 판매 순위로 보정한 값(국면 지도와 같은 식) · 10만+ 배지는 위가 막혀 10만으로 센다(하한 · CLAUDE.md Keepa 원칙 4).
생산량 = 판매량 × 한 상자에 든 장·쌍(얼굴 겔마스크 = 장 · 아이패치 = 쌍 · 60매 = 30쌍) — 장과 쌍은 더하지 않는다. 우리가 보는 판매분만이라 공장 전체 생산량이 아니다(공시와 맞대 본 비율을 화면에 적는다).
제조사 = 네 단계로 적는다. 확정(제조사 이름이 적힌 자료) · 공급사(미국 수입 선하증권의 수출자 가운데 공장 허가가 없는 회사, 또는 신고서의 제조사 주소가 사무실인 회사 — 물건을 대 준 회사이고 공장은 다를 수 있다. 수출자가 공장 본인이면 확정) · 유력 · 원산지만.
"""
import collections, csv, datetime as dt, gzip, json, os, re, sys, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import patch_pack
D = os.path.join(HERE, "data", "patch")
OUT = os.path.join(HERE, "..", "public", "data", "patchgel.json")
CAP = 100000
# 나라 — 키 · 이름 · 통화 · 아마존 주소 · Keepa 번호 · 싣는 문턱(월 판매 배지 최고)
CC = [("us", "미국", "USD", "com", 1, 300), ("uk", "영국", "GBP", "co.uk", 2, 100), ("ca", "캐나다", "CAD", "ca", 6, 100), ("de", "독일", "EUR", "de", 3, 100),
      ("fr", "프랑스", "EUR", "fr", 4, 100), ("it", "이탈리아", "EUR", "it", 8, 100), ("es", "스페인", "EUR", "es", 9, 100), ("jp", "일본", "JPY", "co.jp", 5, 100)]
TTC = {"us": ("미국", "USD"), "gb": ("영국", "GBP"), "de": ("독일", "EUR"), "fr": ("프랑스", "EUR"), "it": ("이탈리아", "EUR"), "es": ("스페인", "EUR"), "jp": ("일본", "JPY"),
       "id": ("인도네시아", "IDR"), "vn": ("베트남", "VND"), "th": ("태국", "THB"), "my": ("말레이시아", "MYR"), "ph": ("필리핀", "PHP"), "sg": ("싱가포르", "SGD"), "mx": ("멕시코", "MXN"), "br": ("브라질", "BRL")}
VND = 1 / 26300          # 동은 ECB 에 없다 — 달러당 26,300 고정(kbeauty/phase.py 와 같게)


def H(t):                    # 브라우저의 charCodeAt 와 같게 — 이모지는 두 칸(UTF-16)으로 센다
    h, u = 0, t.encode("utf-16-le")
    for i in range(0, len(u), 2):
        h = (h * 31 + u[i] + 256 * u[i + 1]) % 1000000007
    return h


def I(p):
    return re.compile(p, re.I)


# ── 분류: 'eye' 아이패치 · 'face' 얼굴 겔마스크 · '-이유' 는 뺀다 ─────────────
TYPES = [("eye", "아이패치"), ("face", "얼굴 겔마스크")]
X = [
    ("수면안대·온열·냉찜질·기기", I(r"sleep(ing)? (eye )?mask(?!.*(gel|collagen|hydrogel))|blackout|blindfold|heated(?! skin)|\bsteam\b|warm(ing)? eye|\bled\b|red light|(silk|satin).{0,25}(eye|sleep)|(eye|sleep) mask.{0,20}(silk|satin)|weighted|electric|massager|\busb\b|reusable.{0,30}(cooling|gel bead|ice)|gel bead|\bice (pack|mask)|cooling (gel )?(eye|face) mask.{0,40}(reusable|ice|bead)|cold (compress|pack)|hot (&|and)? ?cold|microcurrent|ice roller|contact lens|eye wash|dry eye|compress(?!ed)|3d cooling|"
                              r"schlafmaske|schlafbrille|wärm|dampf|kühlbrille|kühlmaske|heizung|chauffant|masque de sommeil|masque pour dormir|vapeur|bandeau|mascherina|per dormire|riscalda|vapore|antifaz|(?<!gel )para dormir|\bgorra\b|ojos bordados|máscara de sono|fones? de ouvido|tapa.?olhos|térmic|frío|self.?(cooling|heating)|jade (eye|stone|mask)|stone eye|cooling face mask and cooling eye|gewichts|aromatherap|benda per occh|ambliop|\bplush\b|migraine|hand cream|睡眠|安眠|遮光|ホットアイ|蒸気|スチーム|シルク|温熱|あずき|めぐりズム|refrigerant|raffreddant|冷却ジェルマスク|アイスマスク|イラスト|仮装|cooling gel mask for|gel eye mask cold|beevines|beeves|bean bag|goggle|xông hơi|hơi nước|trọng lực|che sáng|dễ ngủ|bịt mắt|mắt ngủ|ngủ tự nhiên|kompres|gel dingin|penutup|anti cahaya|ปิดตา|ประคบ|ไอน้|hot water|gift basket|duvet|therian|eye mesh|furry|นอนหลับ|มาส์กนอน|พักผ่อน|ตุ๊กตา|ไอซ์คูล|ไอซ์อาย")),
    ("재사용 실리콘·벨트", I(r"silicone|silikon|silicona|reusable|wiederverwendbar|réutilisable|riutilizzabil|reutilizable|シリコン|\bdieux\b|forever eye|face (belt|strap|lift(ing)? (tape|strap|belt))|v.?line (belt|strap|mask|band)|v shape|v-shape|chin.?strap|double chin|scar (sheet|tape|patch|gel)|mouth tape|kinesi|\bbra\b|lifting tape|nastro lifting|テープ|小顔ベルト")),
    ("헤어·바디·속눈썹·의약", I(r"\bhair\b(?!.*removal)|foot (mask|patch|peel)|\bfoot\b|hand (mask|pack|patch)|\bgloves?\b|(eye ?shadow|make.?up|eyeliner) shield|lash (extension|lift|pad)|eyelash|lashes? (extension|pad)|wimpern|\bcils\b|ciglia|pestañas|まつ ?げ|まつエク|golf|sunscreen patch|lash curler|c[íi]lios|r[íi]mel\b|delineador|sobrancelha|motion sickness|nicotine|weight loss|sleep patch|melatonin(?!some)|vitamin patch|energy patch|detox patch|pain relie|callus|\bcorn\b|\bwarts?\b|bunion|bug bite|mosquito|tattoo|iron.on|embroider|sew.on|nipple|sticker sheet|lidocaine|menopause|hormone|\bglp|castor oil pack|adhesive eye patch|lazy eye|amblyop|occhio pigro|cartoon|pirate|piratas|kacamata|cotton swab|wattestäb|\blobes?\b|glasses|brillen|lutein|blueberry sleep|ต่อขนตา|(cough|flu|snore) patch")),
    ("여드름·점 패치", I(r"pimple|\bacne|\bzit|blemish|breakout|spot (patch|dot|treatment patch|cover)|hydrocolloid|hydrokolloid|hydrocolloïde|idrocolloid|hidrocoloide|starface|mighty patch|hydro.?star|whitehead|master patch|invisible patch|pickel|\bbouton|granos|espinill|brufoli|ニキビ|ニキピ|スポット|アクネ|ハイドロコロイド|ポイントパッチ|トラブルパッチ|cicaパッチ|spotpatch|dark spot.*patch|spot serum patch|cold sore|jerawat|mụn|สิว")),
    ("마이크로니들", I(r"micro.?(needle|dart|point|structure|spear|cone|crystal|channel|nadel|aiguille|aguj|aghi)|microneedling|dissolv(ing|able).{0,20}(needle|patch|dart)|needle patch|spicule|spikul|ニードル|針|ไมโครนีด|puri reju|vi kim|jarum mikro")),
    ("코팩·모공", I(r"pore (strip|cleans|patch)|nose (strip|patch|pore|mask)|blackhead|mitesser|points noirs|puntos negros|punti neri|鼻パック|鼻用|角栓|毛穴パック|毛穴すっきり|komedo|mụn đầu đen")),
    ("주름·목·입술 패치", I(r"forehead|smile line|nasolabial|laugh line|frown|wrinkle (patch|pad|tape|remover patch)|face tape|facial (patch|tape)|11 line|elevens|\bneck\b|\bchin\b|\bchest\b|decollet|décollet|\bjaw|\bcheek|melting patch|anti.?wrinkle patch|anti.?falten.?(patch|pad|pflaster)|stirn|zornesfalte|\bhals\b|\bfront\b|\bcou\b|fronte|\bcollo\b|frente|entrecejo|cuello|escote|antiarrugas (frente|frownies)|parches antiarrugas|parches para arrugas|patch antirughe|cerotti antirughe|しわ|シワ|ほうれい|法令線|眉間|おでこ|首|デコルテ|リップ|唇|口元ほほ|ほほ用|(mascarillas?|parches?) ([\wáéíóúñ]+ ){0,3}(para |de )?(los )?labios(?!.*ojos)|labiais|máscaras? labial|lábios|"
                          r"\blips?\b.{0,20}(mask|patch|gel|sheet)(?!.*eye)|lip (mask|patch)(?!.*eye)")),
]
EYE = I(r"under.?eye|\beyes?\b|eye (gel|patch|mask|pad)|dark circle|puffy|crow.?s? feet|augen|yeux|cernes|oculaire|occhi|occhiaie|\bojos\b|ojeras|contorno de ojo\b|ocular|アイ(パッチ|マスク|シート|ゲル|ジェル|ケア|パック|アンプル|ゾーン)|目元|目もと|目の下|目尻|クマ|masker mata|\bmata\b|mặt nạ mắt|\bmắt\b|ใต้ตา|รอบดวงตา|มาส์กตา|แผ่นตา|olhos|olheiras|mia ?make.{0,60}hydro ?gel pads|hidrogel pads mia ?make|mediheal.{0,20}collagen capsule patch")
EYEFORM = I(r"patch|mask|pad\b|pads\b|padz|strip|sheet|\bgels\b|film|jelly|jellies|maske|pflaster|masque|coussinet|maschera|cerott|cuscinett|dischett|parche|mascarilla|máscara|almohadill|パッチ|マスク|シート|パック|フィルム|stickers?\b|collagen eye|eye collagen|\bpairs?\b|pcs\b|pezzi|piezas|pièces|stück|mặt nạ|miếng|มาส์ก|แผ่น")
FACEFORM = I(r"mask\b|masks\b|maske|masque|maschera|mascarilla|máscara|マスク|パック|masken|gelmask|masker|mặt nạ|มาส์ก|\bmasks?er\b")
GEL = I(r"deep collagen|gel sheet|ไฮโดรเจล|h[iy]?dro.?gel|idro.?gel|ハイドロゲル|ゲル|ジェル|\bgel\b|gelmask|gelmaske|\bjelly\b|jellied|bio.?[ck]ollag|バイオコラーゲン|melting|transparent|rejuvenating mask|glow boosting mask|régénérant avancé pdrn|rejuvenecedora avanzada pdrn|overnight collagen|collagen overnight|deep (collagen )?mask|real deep|リアルディープ|collagen (over ?night|night|real deep|deep)|ディープ ?コラーゲン|glass skin.{0,12}(mask|hydrogel)")
SHEET = I(r"sheet mask|tuchmaske|en tissu|in tessuto|de tela|シートマスク|シート ?マスク|cotton|tissue mask|フェイスシート")
HG = I(r"h[iy]?dro.?gel|idro.?gel|ハイドロゲル|gel mask|gelmask|ゲルマスク|ジェルマスク|gel maske|gel sheet|masque gel|deep collagen.{0,40}(overnight|mask)|bio.?[ck]ollag|jelly gel|ゲルシート|ゲルパック|เจลมาส์ก|ไฮโดรเจล")
PEEL = I(r"disposable capsules|peel.?off|peeling off|wrapping|wrap mask|wickelmaske|abzieh|peelable|ラッピング|ラップ|剥が|塗る|clay|\bmud\b|rubber mask|modeling|modelling|powder|pulver|poudre|polvere|polvo|charcoal|bubble|wash.?off|rinse|cleanser|cleansing|reiniger|nettoyant|detergente|limpiador|洗顔|クレンジング|scrub|\btool\b|vacuum|extractor|applicat|brush|pinsel|pinceau|headband|spatula|toner pad|\btoner\b|トナーパッド|拭き取り|ふき取り|ふきとり|化粧水|tube|チューブ|sleeping mask|スリーピング|cushion|makeup|make.?up|foundation|\bprimer\b|holder|storage|container|tray")
CREAM = I(r"\b(cream|creme|crème|crema|serum|siero|sérum|lotion|moisturi[sz]er|ampoules?|essence|stick|roller|roll.on|oil|balm|sunscreen|capsules?|gummies|supplement|peptides? drink)\b|クリーム|美容液$")
NOTG = I(r"ccskin|overnight repair mask|aqua.?gel\)|bed ready overnight|gel.?cream|co2lift|carboxy|facials professional|sleep mask with|eye tightener|cucumber.{0,30}(gel|jelly) mask|chlorophyll|(?<!hydro)(?<!hydro[ -])gel facial mask|jelly mask powder|water sleeping|\bjar\b.{0,10}mask|tub\b|glad2glow.{0,60}gel mask(?!.*(sheet|pcs|hydro))|moisture gel\+|jelly mask masker muka|face and body gel|face mask gel aloe|serum mask pad|hot (\+|and|&) cold|komfymed")
FIBER = I(r"lyocell|tencel|\bcotton\b|non.?woven|bio.?cellulose|biocellulose|コットン|不織布")          # 젤이 아니라 천·셀룰로오스 시트
VOL = I(r"\d(\.\d+)? ?(ml|fl\.? ?oz|oz)\b|sleeping mask|night mask|sleep(ing)? (jelly|gel)")             # 튜브·단지에 든 바르는 마스크
VNG = I(r"mặt nạ (thạch|thu[ỷy] ?tinh|th[uủ]y ?tinh)")                # 베트남 '젤리 마스크' — 장수(miếng·hộp N·combo N·35g x 5)가 적힌 것만 겔마스크로(단지 150g 는 바르는 젤리)
VNC = I(r"miếng|gel mask|\d+ ?g ?x ?\d|hộp ?\d|combo ?\d|\d ?pcs")
CNT = I(r"\d ?(ea|pcs?|pieces?|count|ct|cts|pairs?|sheets?|packs?|pads?|patches|masks|sachets|x)\b|\bx ?\d|(set|box|pack) of \d|\bpairs?\b|\d ?枚|\d ?(stück|stk|paare|pièces|paires|pezzi|paia|piezas|pares|unidades|lembar|miếng|แผ่น|คู่)|\blot de \d")
COUNT = I(CNT.pattern + r"|h[iy]?dro.?gel")


# 제목에 '겔'이 없지만 하이드로겔인 제품 — 브랜드 상품 설명으로 하나씩 확인한 것만(2026-12-23 · 아누아 쌀·복숭아·어성초 70 = 1mm 하이드로겔 · 피치앤릴리 40g 투명해지는 마스크 · 토니모리 Mask Melt · 메디힐 하이퍼)
GELN = I(r"anua.{0,60}((rice|peach|heartleaf|ライス|桃|ドクダミ).{0,40}|vita |ceramide barrier )(collagen|kollagen|コラーゲン)|glass skin ginseng collagen mask|tony ?moly.{0,20}mask melt(?!.*wrapping)|mediheal.{0,30}(hyper|ハイパー).{0,30}(mask|マスク)|plantifique korean collagen mask|mascarilla.{0,40}bio.?col[aá]geno(?!.*(cabello|capilar))|col[aá]geno profundo.{0,60}(bajo peso molecular|transparente)|mascarilla nocturna de col[aá]geno.{0,110}\b4 piezas|medicube pdrn rosa|biodance dual mask combo|biodance (collagen )?masks? ?\(?\d+ ?(ea|sheets?)|バイオダンス ?マスクパック|cosrx glow.?boosting face mask limited gift set|arocell.{0,20}super (collagen|power)(?!.*(wrapping|peel))")


# 여러 화장품을 묶은 세트 — 아이패치·겔마스크는 그중 하나일 뿐이라 판매액이 부푼다. '세트' 말이 있고 다른 화장품이 두 갈래 이상(루틴·부스터 세트는 하나 이상)이면 뺀다 · 둘짜리(멀티밤 + 아이패치)는 남긴다
SETW = I(r"\b(sets?|kits?|trio|routine|bundle|regimen|cofanetto|coffret|collection|gift ?box)\b|\d ?-?(piece|teilig|pezzi|piezas|pièces)|스킨케어 세트|combo|paket|セット|ชุด|เซ็ต")
OTH = [I(r"\b(serums?|sérums?|seren|sier[oi]|ampoules?|essence|mist|shake|toner|tónico|tonico)\b|huyết thanh|เซรั่ม|美容液"), I(r"\b(cream|creme|crème|crema|moisturi[sz]er|lotion|krim|pelembab)\b|kem dưỡng|ครีม|クリーム"), I(r"\b(balm|balsam|bálsamo|balsamo)\b"),
       I(r"\b(cleanser|cleansing|foam|detergente|limpiador|nettoyant|reiniger|facial wash|face wash)\b|sữa rửa mặt|洗顔"), I(r"\b(mascara|eyeliner|palette|lipstick|cushion|foundation)\b"), I(r"\bneck cream|hand cream|body (wash|lotion|scrub)\b")]


MIXR = I(r"advent calendar(?!.*eye (p|m))|(rostro|mascarillas?).{0,60}labios.{0,40}ojos.{0,20}(parches|kit|belleza|$)|labios.{0,60}\by parches.{0,40}ojos|surtidas ?\+|\bkit\b.{0,60}\b(spray|b[áa]lsamo|crema)\b")      # 스페인어 묶음(얼굴·입술·눈 팩 여러 장, 크림·스프레이 + 패치)


# 다른 화장품 하나(밤·아이크림·세럼·미스트)와 한 상자에 든 겔패치·겔마스크 — 판매액을 절반만 센다(낱개 값이 서로 비슷하다). 장수는 그대로.
# (2026-12-24 · 닥터멜락신 '멀티밤 + 아이패치 60매' 가 틱톡샵 미국에서 1년 806만 달러였다 — 상자 값 $24~42 · 아이패치만 사면 $15~21)
DUO = I(r"multi ?balm( stick)? ?(\+|&|and) ?[\w& -]{0,40}patch|\beye (cream|serum) ?(\+|&|and|/) ?([\w&-]+ ){0,3}(eye )?patch|patch(es)? ?(\+|&|and) ?([\w&-]+ ){0,2}eye (cream|serum)\b|"
        r"with 8% caffeine eye cream|fill-it cream (\+|&|and) |cream (\+|&|and) (collagen remodeling|retinal|\w+) eye patch|(\+|&|and|mask,) jelly serum mist|hydrogel glow mask and glass skin|cleanser [^+]{0,24}\+ peptide hydrogel eye patch|"
        r"serum \d+ ?ml ?\+ ?egf nad|eye patch & 3d eye|egf serum \d+ ?ml|pairs ?\+ ?\d+ ?g eye serum|cream mask (\+|&|and) .{0,40}hydrogel")


def mixed(t):
    if MIXR.search(t):
        return True
    k = sum(bool(p.search(t)) for p in OTH)
    return bool(k and re.search(r"with free .{0,40}mask", t, re.I)) or bool(SETW.search(t)) and (k >= 2 or (k >= 1 and bool(re.search(r"routine|booster set|bestseller trio|\b([5-9]|1\d|2\d) ?-?(piece|pcs|pezzi)\b.{0,30}(skin ?care|care set)|sakura|\b(1\d|[5-9]) ?in ?1\b", t, re.I))))


# 하이드로겔 얼굴 마스크가 확실한 말 — '슬리핑 마스크'·'아이스 마스크'·'나이트 랩핑'·'시술 뒤에' 같은 꾸밈말 하나 때문에 빠지지 않게 한다
# (2026-12-24 · 바이오던스 16매 묶음들이 'K-beauty Sleeping Mask' 때문에 틱톡샵에서 통째로 빠져 있었다)
HG2 = I(r"h[iy]?dro.?gel|idro.?gel|ハイドロゲル|real deep|bio.?[ck]ollag|deep collagen")
HGFACE = I(r"^(?!.*(wrapping|wickel)).*real deep|h[iy]?dro.?gel.{0,14}(face|facial|overnight).{0,12}masks?\b|overnight h[iy]?dro.?gel mask")
SOFT = I(r"sleep(ing)? mask|\bice mask\b|schlafmaske|masque de sommeil|máscara de sono")
WEAK = ("-일반 시트마스크·그 밖 마스크", "-그 밖", "-바르는 마스크(튜브·단지)", "-필오프·패드·도구")     # 이렇게 빠진 상품은 다른 나라 제목에 하이드로겔이라고 적혀 있으면 그쪽을 믿는다


def norm(t):
    return unicodedata.normalize("NFKC", t or "")


def classify(t):
    t = re.sub(r"with smile line patch(es)?|(post|after)[ -]?(procedure[ ,/-]*)?micro ?-?needling", "", norm(t), flags=re.I)          # 얼굴 겔마스크에 덤으로 든 팔자주름 패치 · '시술(마이크로니들링) 뒤에 쓴다'는 설명
    ey, hg = bool(EYE.search(t)), bool(HG.search(t))
    hf = not ey and bool(HG2.search(t) or GELN.search(t)) and bool(FACEFORM.search(t))
    for n, p in X:
        m = p.search(t)
        if not m:
            continue
        if hf and n.startswith("수면안대") and not p.search(SOFT.sub(" ", t)):
            continue
        if hf and n == "여드름·점 패치" and not re.search(r"patch|parche|pflaster|hydrocolloid|\bspots?\b(?! ?(care|&|and))|パッチ|シート(?!マスク)", t, re.I):          # '블레미시 케어' 겔마스크
            continue
        if hf and n == "마이크로니들" and not re.search(r"patch|parche|dissolv|needle mask", t, re.I):          # 스피큘이 든 하이드로겔 마스크 · 시술 뒤에 쓰는 마스크
            continue
        if n == "주름·목·입술 패치":       # 아이패치 설명에 '목에도 붙인다' · 겔마스크 설명에 '얼굴·목' 이 붙은 것은 살린다
            if ey and hg and re.search(r"アイ ?(パッチ|マスク)", t) and not re.search(r"ほうれい線(パッチ|シート|テープ|パック|用)|おでこ|眉間|フレキシブル", t):
                continue
            if ey and re.search(r"under.?eye|eye (patch|mask|gel|pad)|augen(pad|patch|maske|pflaster)|patchs? (pour )?(les )?(contour des )?yeux|patch (per )?(gli )?occhi|contorno occhi|parches? (de |para |pour )?(los )?ojos|アイパッチ|アイマスク|目元", t, re.I) and not re.search(r"frownies|forehead|stirn|zornes|frente|fronte|entrecejo|おでこ|眉間|ほうれい|neck patch(es)? for neck|nasolabial patch", t, re.I):
                continue
            if ey and re.fullmatch(r".*lip.*", m[0], re.I) and re.search(r"eye.{0,14}(mask|patch|pad|gel)|collagen (crystal )?eye", t, re.I) and not re.search(r"forehead|\bneck\b|chin", t, re.I):
                continue
            if hg and re.search(r"face|facial|visage|gesicht|viso|rostro|フェイス|mask", t, re.I) and not re.search(r"patch|parche|for neck|neck (mask|patch|sheet)|chin|lip mask|リップ(マスク|パック)|唇パック|forehead|パッチ|tape", t, re.I):
                continue
        if n == "여드름·점 패치" and ey and re.search(r"under.?eye|eye patch|eye mask", t, re.I) and not re.search(r"pimple|acne|zit|spot", t, re.I):
            continue
        return "-" + n
    if ey and EYEFORM.search(t):
        if re.search(r"toner|トナーパッド|holder|storage|container|tray|spatula only|applicat", t, re.I):
            return "-필오프·패드·도구"
        if CREAM.search(t) and not re.search(r"patch|mask|pads?\b|strip|gels\b|sheet|maske|pflaster|masque|cerott|cuscin|parche|mascar|パッチ|マスク|シート|パック|pairs?", t, re.I):
            return "-크림·세럼"
        if FIBER.search(t) and not hg:
            return "-천·셀룰로오스 시트"
        if (VOL.search(t) or re.search(r"(eye|optic) cream", t, re.I)) and not COUNT.search(t) and not re.search(r"patch|pads?\b", t, re.I):
            return "-바르는 마스크(튜브·단지)"
        return "-여러 화장품을 묶은 세트" if mixed(t) else "eye"
    if re.search(r"デイリー ?マスク|\d+枚\(\d+ ?ml\)", t, re.I):          # 이니스프리 데일리 마스크 30매(320mL 통) — 제목에 'gel mask' 가 붙었지만 천 시트
        return "-천·셀룰로오스 시트"
    if GELN.search(t) or (VNG.search(t) and VNC.search(t) and not FIBER.search(t)):
        return "face"
    if FACEFORM.search(t) and GEL.search(t) and not NOTG.search(t):
        if PEEL.search(t) and not (hf and (CNT.search(t) or HGFACE.search(t)) and not re.search(r"peel.?off|abzieh|toner|トナー|powder|clay|modeling|modelling|\bjar\b|tube|brush|cushion|make.?up|charcoal|scrub|cleans|nettoy|polish|\d ?ml\b", t, re.I)) and not (hg and not re.search(r"peel.?off|wrapping|wrap mask|wickel|abzieh|ラッピング|ラップ|cleans|powder|nettoy|clay|modeling|rubber(?!tm)|brush|cushion|make.?up|toner|sleeping|charcoal|scrub|polish|wash.?off", t, re.I)):
            return "-필오프·패드·도구"
        if (SHEET.search(t) or FIBER.search(t)) and not hg:
            return "-천·셀룰로오스 시트"
        if VOL.search(t) and not COUNT.search(t) and not (HG2.search(t) and (SHEET.search(t) or re.search(r"real deep", t, re.I))):
            return "-바르는 마스크(튜브·단지)"
        return "-여러 화장품을 묶은 세트" if mixed(t) else "face"
    if FACEFORM.search(t) or SHEET.search(t):
        return "-필오프·패드·도구" if PEEL.search(t) else "-일반 시트마스크·그 밖 마스크"
    return "-그 밖"


# 제목엔 하이드로겔이라고 적혔는데 뺀 상품 — 빌드 끝에 큰 것부터 '[뺀 것 확인]' 으로 보여 준다(잘못 뺀 게 있으면 위 규칙을 고칠 것). 목·토너패드·속눈썹 시술용·화면 보호필름처럼 알고 빼는 말은 거른다
OUTCHK = []
KNOWNX = I(r"\bneck|toner|lash|extension|screen|phone|\blens|compress|mouth|forehead|\bchin|v.?line|spot|peel.?off|cleans|routine|serum|cream|balm|\bjar\b|\d ?ml\b|トナー|首|おでこ|ほうれい線パッチ|\bfilm|ฟิล์ม|ngực|cool ?down patch")


def outchk(where, won, ty, t):
    t = norm(t)
    if won > 0 and re.search(r"h[iy]?dro.?gel|idro.?gel|ハイドロゲル|real deep|bio.?[ck]ollag", t, re.I) and (FACEFORM.search(t) or EYEFORM.search(t)) and not KNOWNX.search(t):
        OUTCHK.append((won, where, ty[1:], re.sub(r"\s+", " ", t)[:110]))


# ── 브랜드 ───────────────────────────────────────────────────────────
nm = lambda s: re.sub(r"[^a-z0-9]", "", "".join(c for c in unicodedata.normalize("NFKD", s or "") if not unicodedata.combining(c)).lower())
JPB = {"アイソイ": "isoi", "バイオダンス": "biodance", "メディキューブ": "medicube", "アヌア": "anua", "コスアールエックス": "cosrx", "アビブ": "abib", "メディヒール": "mediheal", "イニスフリー": "innisfree", "グーダル": "goodal", "ナンバーズイン": "numbuzin", "トリデン": "torriden", "プリメラ": "primera", "バイオヒールボ": "biohealboh", "ラネージュ": "laneige", "リジュラン": "rejuran"}
ALIAS = {"sungbooneditor": "sungboon", "vt": "vtcosmetics", "terezandhonor": "terezhonor", "manyofactory": "manyo", "centellian": "centellian24", "dalbapiedmont": "dalba", "aprilskinus": "aprilskin", "klairs": "dearklairs", "graceandstella": "gracestella", "drjart": "drjart", "miseensceneofficial": "miseenscene",
         "medihealofficial": "mediheal", "yeokoe": "peauamie", "enaskinnaturals": "enaskin", "loreal": "lorealparis", "celorcosmetics": "celor", "pky": "pyunkangyul", "thefaceshoplghh": "thefaceshop", "novoy": "llvyuo", "koreanaskin": "koreanaskin", "garcestella": "gracestella"}
# 화면 이름 · 한국 브랜드 · 상장 주인 — 국면 바구니(KBPH)에 없는 것만. 해외 브랜드는 원래 이름 그대로 둔다
BR = {"snp": ("SNP", 1, ""), "petitfee": ("쁘띠페", 1, ""), "genabelle": ("제나벨", 1, ""), "tonymoly": ("토니모리", 1, "토니모리"), "drrejuall": ("닥터리쥬올", 1, ""), "dearklairs": ("클레어스", 1, ""), "verafect": ("베라펙트", 1, ""), "bringgreen": ("브링그린", 1, "CJ올리브영"), "ootd": ("#OOTD", 1, ""),
      "luvum": ("러븀", 1, ""), "bewants": ("비원츠", 1, "HK이노엔"), "houseofb": ("하우스오브비", 1, ""), "arocell": ("아로셀", 1, ""), "pyunkangyul": ("편강율", 1, ""), "heimish": ("헤이미시", 1, ""), "benton": ("벤튼", 1, ""), "ksecret": ("케이시크릿", 1, ""), "nacific": ("네시픽", 1, ""), "ariul": ("아리얼", 1, ""),
      "wellderma": ("웰더마", 1, ""), "purederm": ("퓨어덤", 1, ""), "thankyoufarmer": ("땡큐파머", 1, ""), "lapcos": ("랩코스", 1, ""), "avajar": ("아바자르", 1, ""), "misoli": ("미솔리", 1, ""), "bano": ("바노", 1, ""), "anotherface": ("어나더페이스", 1, ""), "cosnori": ("코스노리", 1, ""), "isoi": ("아이소이", 1, ""),
      "koelf": ("코엘프", 1, ""), "jayjun": ("제이준", 1, ""), "dermal": ("더말", 1, ""), "idewcare": ("아이듀케어", 1, ""), "thecremeshop": ("더크렘샵", 0, "LG생활건강"), "lorealparis": ("L'Oréal Paris", 0, "로레알"), "garnier": ("Garnier", 0, "로레알"), "elemis": ("ELEMIS", 0, "록시땅"), "neutrogena": ("Neutrogena", 0, "켄뷰"),
      "gracestella": ("grace & stella", 0, ""), "terezhonor": ("TEREZ & HONOR", 0, ""), "peauamie": ("PEAUAMIE", 0, ""), "drmtlgy": ("DRMTLGY", 0, ""), "celor": ("CÉLOR", 0, ""), "enaskin": ("Enaskin Naturals", 0, ""), "llvyuo": ("Novoy(LLVYUO)", 0, ""),
      "lanbena": ("LANBENA", 0, ""), "eldore": ("ELDORE", 0, ""), "cindynal": ("CINDYNAL", 0, ""), "dermatica": ("DR.dermatica", 0, ""), "charmix": ("CHARMIX", 0, ""), "dikiki": ("DIKIKI", 0, ""), "colorkey": ("Colorkey", 0, ""), "allphv": ("ALLPHV", 0, ""), "ampelia": ("AMPELIA", 0, ""),
      "medianswer": ("메디앤서", 1, ""), "melalogy": ("멜라로지", 1, ""), "banobagi": ("바노바기", 1, ""), "shangpree": ("샹프리", 1, ""), "ckdguaranteed": ("CKD 개런티드", 1, ""), "cosmura": ("코스무라", 1, ""),
      "mumuki": ("MUMUKI", 0, ""), "rojukiss": ("ROJUKISS", 0, ""), "glowrecipe": ("Glow Recipe", 0, ""), "soulgirl": ("SOULGIRL", 0, ""), "duiiduii94": ("Dr.DN(Duiiduii94)", 0, ""), "qustere": ("ISTON(QUSTERE)", 0, ""), "iston": ("ISTON(QUSTERE)", 0, ""), "seyoul": ("SEYOUL", 0, ""), "hadabirei": ("HADABIREI", 0, ""), "thisaskin": ("THIS A SKIN", 0, ""), "seongsu": ("SEONGSU", 0, ""), "pinkcat": ("PINK CAT", 0, ""), "eyehoo": ("eyehoo", 0, ""), "kyogoku": ("KYOGOKU", 0, ""), "axxzia": ("AXXZIA", 0, ""), "vibrantglamour": ("Vibrant Glamour", 0, ""), "disunie": ("Disunie", 0, "")}


def kbph():
    s = open(os.path.join(HERE, "..", "public", "index.html"), encoding="utf-8").read()
    m = re.search(r"const KBPH\s*=\s*(\{.*?\});?\s*$", s, re.M)
    d = json.loads(m[1])
    o = {}
    for k, v in list((d.get("meta") or {}).items()) + list(d["b"].items()):
        o[ALIAS.get(nm(k), nm(k))] = (v.get("ko") or k, 1, v.get("co") or "")
    o["biodance"] = ("바이오던스", 1, "")
    return o


def bkey(raw, title=""):
    """브랜드 칸 → 키. 라틴 글자가 있으면 그것만, 일본어뿐이면 JPB, 비었으면 제목 앞쪽에서"""
    k = nm(raw)
    if len(k) < 2:
        k = next((v for j, v in JPB.items() if j in norm(raw)), "")
    k = ALIAS.get(k, k)
    if k == "southoffrance" and "petitfee" in nm(title):      # 아마존 브랜드 칸이 틀린 쁘띠페 골드 아이패치
        k = "petitfee"
    if not k or k in ("generic", "generico", "generique", "china", "unbranded"):
        t = nm(title)
        k = next((a for a in ("medicube", "biodance", "topicals", "abib", "cosrx", "mediheal", "gracestella", "peterthomasroth", "maskiss") if t.startswith(a) or a in t[:40]), "") or next((v for j, v in JPB.items() if j in norm(title)[:40]), "")
    return k


def bname(k, raw, KB):
    if not k:
        return "(브랜드 칸 없음)", 0, ""
    if k in BR:
        return BR[k]
    if k in KB:
        return KB[k]
    return (re.sub(r"\s+", " ", raw or k).strip()[:28], 0, "")


# ── 누가 만드나 ──────────────────────────────────────────────────────
FAC = [  # 아마존 Manufacturer 칸에 적힌 공장 이름 → 회사 · 종목코드
    ("진코스텍", I(r"jin\s*cos\s*tech")), ("이미인", I(r"\bim[i1]ne\b")), ("제닉", I(r"\bgenic\b")), ("코스맥스", I(r"\bcosmax\b")), ("한국콜마", I(r"\bkolm(ar|ask)|korea kolmar")), ("코스메카코리아", I(r"\bcosmecc?a\b")), ("엔코스", I(r"\b(ancors|encos)\b")),
    ("아이큐어", I(r"\bicure\b")), ("씨엔에프", I(r"\bcnf\b")), ("씨앤텍", I(r"\bc ?& ?tech|\bcntech\b")), ("코바스", I(r"\bkovas\b")), ("제이티", I(r"^jt\b|\bjt co\b")), ("뷰티맥스", I(r"beauty ?max\b")), ("뷰티화장품", I(r"beauty cosmetic co")), ("피코스텍", I(r"picostech")), ("메가코스", I(r"\bmegacos\b")),
    ("코스온", I(r"\bcoson\b")), ("엘에스화장품", I(r"\bls cosmetic")), ("미스킨", I(r"\bmiskin\b")), ("라파스", I(r"\braphas\b")), ("셀바이오휴먼텍", I(r"cell\s*bio\s*human")), ("본느", I(r"^bonne\b")),
    ("허베이 허우더한팡", I(r"hou ?de han ?fang")), ("광저우 웨이신 바이오", I(r"guangzhou wei ?xin bio"))]
CODE = {"제닉": "123330", "코스맥스비티아이": "044820", "진코스텍": "250030", "한국화장품제조": "003350", "코스맥스차이나": "코스맥스 중국법인", "TCI(대만)": "대만 8436", "시세이도": "일본", "June Jacobs Labs": "미국", "코스맥스": "192820", "한국콜마": "161890", "코스메카코리아": "241710", "아이큐어": "175250", "라파스": "214260", "셀바이오휴먼텍": "318160", "본느": "226340", "메가코스": "토니모리 자회사",
        "퍼스트마켓(코코스타)": "비상장", "아이랩스코리아": "비상장", "애드윈코리아": "비상장", "한웅": "비상장", "제이앤디(JND)": "수출자", "마크앤팀스": "수출자", "에이팩벤처스코리아": "수출자", "허베이 허우더한팡": "중국", "광저우 마이커리야": "중국", "장저우 앨릴리": "중국", "광저우 스페이": "중국", "광저우 보판": "중국", "광저우 웨이신 바이오": "중국", "광둥 베스트 바이오": "중국", "광저우 싸이메이캉": "중국", "뷰티온라인 바이오(광둥)": "중국", "광둥 조이안 바이오": "중국", "광둥 즈옌 바이오": "중국", "광저우 구위안": "중국", "프레스코 인터내셔널": "스페인", "뉴트리케어 코스메틱": "비상장", "원즈(ONES)": "비상장", "광저우 오차드": "중국", "광저우 위메이": "중국", "광저우 광이 바이오": "중국", "광둥 충성 제약": "중국", "광저우 마오예": "중국", "제이코스(태국)": "태국", "퓨어앤텍": "비상장", "이씨스코스메틱": "비상장", "한솔바이오텍": "비상장", "코스리거": "코스리거글로벌 자회사", "싱푸 바이오(광둥)": "중국", "산터우 잉러우": "중국", "광저우 아이롄": "중국", "샹양 테크놀로지": "인도네시아", "에센스 칸티카 인도네시아": "인도네시아", "코스맥스아이큐어": "코스맥스 계열", "코스메덱스 바이오": "미국", "중산 푸린": "중국", "중산 센웰바이오": "중국", "에이치앤비(HNB)": "비상장", "레인보우(인천)": "비상장", "퉁링 제야": "중국", "광저우 쉬존": "중국", "중산 메이도": "중국", "선전 첸쯔메이": "중국", "광저우 더로이": "중국",
        "(한국산)": "공장 모름", "(중국산)": "공장 모름", "(프랑스산)": "공장 모름", "(한국 배합 표기)": "공장 모름"}
CHN = I(r"\b(guangdong|guangzhou|shenzhen|foshan|hebei|zhuhai|yiwu|shantou|zhejiang|jinhua|jiangmen|zhangzhou|chengdu)\b.*(co\b|ltd|company|technology|bio|cosmetic)")
SURE = {"확정": 0, "공급사": 1, "유력": 2, "원산지": 3}
HOW = {"amz": "아마존 제조사 칸", "oy": "국내 상품고시(올리브영)", "shop": "공식몰·면세점 고시", "bpom": "인도네시아 식약청 등록", "npra": "말레이시아 규제청(NPRA) 신고 제조사", "thfda": "태국 식약청 신고 제조사(상세 페이지에 이름·주소)", "sfda": "사우디 식약청 신고 제조사", "anvisa": "브라질 위생감시국(ANVISA) 신고 제조사", "sds": "안전보건자료(미국 유통사 타깃이 공개한 SDS)의 제조사", "bl": "미국 수입 선하증권", "inci": "성분표 대조(제조사를 아는 제품과 배합이 같은가)", "mfds": "식약처 화장품 업체 등록(제조업이 있으면 공장)", "nmpa": "중국 약감국 화장품 생산허가", "news": "기사·리포트", "web": "판매 페이지·포장 표기"}
LK = {"oy": "https://www.oliveyoung.co.kr/store/goods/getGoodsDetail.do?goodsNo=%s", "bpom": "https://cekbpom.pom.go.id/all-produk?query=%s", "npra": "https://quest3plus.bpfk.gov.my/pmo2/detail.php?type=product&id=%s", "thfda": "https://cosmetica.fda.moph.go.th/CMT_SEARCH_FRONT_NEW/DetailNotify?regnos=%s&checkpage=2", "sfda": "https://www.sfda.gov.sa/en/details_data?nid=17579&id=%s", "anvisa": "https://consultas.anvisa.gov.br/#/cosmeticos/regularizados/25351%s/", "seair": "https://www.seair.co.in/us-import/%s.aspx", "iy": "https://www.importyeti.com/%s"}


def link(u):
    if u.startswith("http"):
        return u
    k, _, v = u.partition(":")
    if k == "amz":
        d, _, a = v.partition("/")
        return f"https://www.amazon.{d}/dp/{a}"
    if k not in LK:
        raise SystemExit("모르는 링크 줄임말: " + u)
    return LK[k] % v


def tables():
    rd = lambda f: [l.rstrip("\n").split("\t") for l in open(os.path.join(D, f), encoding="utf-8")][1:]
    L, seen = [], set()
    for r in rd("lines.tsv"):
        r += [""] * (6 - len(r))
        if r[0] in seen:
            raise SystemExit("lines.tsv id 겹침: " + r[0])
        seen.add(r[0])
        L.append({"id": r[0], "b": re.compile(r[1], re.I), "n": r[2], "k": r[3], "i": re.compile(r[4] or ".", re.I), "x": re.compile(r[5], re.I) if r[5] else None, "ev": [], "sp": []})
    by = {l["id"]: l for l in L}
    for r in rd("makers.tsv"):
        r += [""] * (6 - len(r))
        if r[0] not in by or r[2] not in SURE or r[3] not in HOW:
            raise SystemExit("makers.tsv 줄을 못 읽음: " + "|".join(r))
        by[r[0]]["ev"].append([r[1], SURE[r[2]], r[3], [link(u) for u in r[4].split()], r[5]])
    ok = {c[0] for c in CC} | set(TTC)
    for r in rd("splits.tsv"):         # 줄 id · 나라 · 시작달 · 몫 · 자료/가정 · 까닭 · 설명 · 링크
        r += [""] * (8 - len(r))
        q = [(m, float(v)) for m, v in (x.rsplit(":", 1) for x in r[3].split(","))]
        ev = {e[0] for e in by[r[0]]["ev"]} if r[0] in by else set()
        if r[0] not in by or abs(sum(v for _, v in q) - 1) > .001 or r[4] not in ("자료", "가정") or r[5] not in WHY or (r[1] and r[1].lstrip("-") not in ok) or [m for m, _ in q if m not in ev]:
            raise SystemExit("splits.tsv 줄을 못 읽음(제조사는 makers.tsv 에 근거가 있어야 한다): " + "|".join(r))
        by[r[0]]["sp"].append([r[1], r[2], q, int(r[4] == "가정"), WHY.index(r[5]), r[6], [link(u) for u in r[7].split()]])
    return L


GONE = {"코스온"}      # 문 닫은 회사 — 제조사 칸에 남아 있어도 안 따진다(2023년 10월 상장폐지)
WHY = ["지역", "시기", "구성", "동시"]      # 한 제품에 제조사가 여럿인 까닭 — 나라마다 다름 · 바뀜 · 묶음 상품 · 같은 때 나눠 만듦


def share(s, L, c, ym):
    """SKU 하나 · 나라 · 달 → ([(제조사, 몫)], 상태) — 화면(js/patchgel.js cpgShare)과 같은 식
    상태 0 한 곳 확정 · 1 여럿인데 자료로 가름 · 2 여럿인데 가정으로 나눔 · 3 공급사 · 4 유력 · 5 원산지만 · 9 모름"""
    R = [r for r in L[s["ln"]]["sp"] if not r[0] or (c != r[0][1:] if r[0][0] == "-" else c == r[0])] if s["ln"] >= 0 else []
    if R:
        r = max((r for r in R if r[1] <= ym), key=lambda r: r[1], default=R[0])
        lv = min(s["m"].get(m, 9) for m, _ in r[2])
        return r[2], (lv + 2 if lv in (1, 2, 3) else 2 if r[3] else 1)
    lv = min(s["m"].values(), default=9)
    A = [m for m, v in s["m"].items() if v == lv]
    return [(m, 1 / len(A)) for m in A], 9 if lv == 9 else 2 if len(A) > 1 and lv == 0 else 0 if lv == 0 else lv + 2


def filed():
    """공장 전체 숫자 — 생산실적(face·eye) · 하이드로겔 매출(rev 분기 · ytd 그해 1월부터 누계 · 억원) · 글(note). [[제조사, 종류, 단위, [[기간, 값, 접수번호·링크]…], 설명]…]"""
    o = {}
    for l in open(os.path.join(D, "filed.tsv"), encoding="utf-8").read().rstrip("\n").split("\n")[1:]:
        m, k, q, v, u, rc, why = l.split("\t")
        o.setdefault((m, k), [m, k, u, [], why])[3].append([q, float(v) if k in ("rev", "ytd") else int(v or 0), rc])
    return list(o.values())


def line_of(L, k, raw, titles, ty):
    b = k + " " + norm(raw).lower()
    for i, l in enumerate(L):
        if (l["k"] and l["k"] != ty) or not (l["b"].search(k) or l["b"].search(norm(raw))):
            continue
        for t in titles:
            t = norm(t)
            if l["i"].search(t) and not (l["x"] and l["x"].search(t)):
                return i
    return -1


def fac(man):
    man = re.sub(r"[\u200b-\u200f\ufeff]", "", man or "")          # 보이지 않는 글자(U+200E)가 붙어 같은 회사가 둘로 갈렸다
    f = [n for n, p in FAC if p.search(man or "")]
    if not f and CHN.search(man or ""):
        f = [" ".join(w.capitalize() if w.isupper() or w.islower() else w for w in re.sub(r"[,.]? ?(co|ltd|limited|inc|corp|company|cp)\b.*$", "", man, flags=re.I).strip(" ,.")[:34].split())]
    return f


# ── 아마존 ───────────────────────────────────────────────────────────
COL = "a par q b man leaf itk fb ld px rv rt rk bs m mf t".split()
d36 = lambda s: [int(x, 36) if x else 0 for x in s.split(",")]


def dump(c):
    f = os.path.join(D, f"keepa-{c}.txt.gz")
    if not os.path.exists(f):
        return None
    L = gzip.open(f, "rt", encoding="utf-8").read().split("\n")
    h, end = L[0].split("|"), L[-1].split("|")
    if end[0] != "END":
        raise SystemExit(f"{c}: 덤프 끝(END) 없음")
    y, m = map(int, h[3].split("-"))
    R = []
    for l in L[1:-1]:
        p = l.split("|", 16)
        if len(p) != 17:
            raise SystemExit(f"{c}: 칸 수 어긋남 " + l[:80])
        R.append(dict(zip(COL, p)))
    if len(R) != int(h[4]):
        raise SystemExit(f"{c}: 줄 수 어긋남")
    return h[2], [f"{y + (m - 1 + i) // 12}-{(m - 1 + i) % 12 + 1:02d}" for i in range(36)], R


def px_at(px, j):
    """그달 나이에 맞는 가격(30·90·180·365일 구간 평균) — patch_keepa.js 와 같은 규칙"""
    age = 0 if j == 35 else (35 - j) * 30.4 + 8
    i = 0 if j == 35 or age <= 45 else 1 if age <= 105 else 2 if age <= 195 else 3
    for k in [i] + [x for x in (0, 1, 2, 3) if x != i]:
        if px[k] > 0:
            return px[k]
    return 0


def fxt():
    F = {r["ym"]: {k: float(r[k]) for k in ("USD", "GBP", "EUR", "JPY", "CAD")} for r in csv.DictReader(open(os.path.join(HERE, "data", "fx_month.csv")))}
    for r in csv.DictReader(open(os.path.join(HERE, "data", "fx_tt.csv"))):
        F.setdefault(r["ym"], {}).update({k: float(v) for k, v in r.items() if k not in ("ym", "days") and v})
    for v in F.values():
        if "USD" in v:
            v["VND"] = v["USD"] * VND
    return F


def launch(R):
    """새 옵션이 첫 달에 형제 옵션의 배지(같은 값)나 10만+ 를 달았다가 다음 달부터 4분의 1 밑으로 꺼진 것 → 그 달은 다음 달 값으로.
    2026-12-23 메디큐브 NAD EGF 겔마스크 26.07 이 100,000 → 26.08 8,000 (같은 달 형제 PDRN 4만의 순위 보정값은 구간 맨 아래 = 부모가 더 팔린 달이 아니었다)"""
    par, out = collections.defaultdict(list), {}
    for r in R:
        par[r["par"] or r["a"]].append(r)
    for r in R:
        mf = d36(r["mf"])
        i = next((j for j, x in enumerate(mf) if x), None)
        if not i or i > 33 or mf[i] < 2000 or mf[i] < 4 * max(mf[i + 1], mf[i + 2], 1):
            continue
        sib = [d36(x["mf"])[i] for x in par[r["par"] or r["a"]] if x is not r]
        if sib and (mf[i] in sib or mf[i] >= CAP):
            out[r["a"]] = i
    return out


def kinds(DP):
    """ASIN 하나는 어느 나라에서나 같은 종류 — 제목이 가장 온전한 미국(없으면 영국 · 캐나다 …) 것으로 정한다. 그 제목이 두루뭉술해서 빠졌으면(WEAK) 하이드로겔이라고 적힌 다른 나라 제목을 믿는다"""
    TY = {}
    for c in CC:
        for r in DP[c[0]][2] if DP[c[0]] else []:
            t, t0, ty = norm(r["t"]), TY.get(r["a"]), classify(r["t"])
            if t0 is None or (t0 in WEAK and ty[0] != "-" and HG2.search(t) and (t0 != WEAK[3] or CNT.search(t) or re.search(r"h[iy]?dro.?gel|idro.?gel", t, re.I))):
                TY[r["a"]] = ty
    return TY


def amazon(KB, L, F):
    """나라별 덤프 → SKU(ASIN) 하나에 나라 칸 여러 개"""
    S, asof, ex, n, M0, cnt = {}, {}, collections.defaultdict(lambda: [0, 0]), 0, None, {}
    DP = {c[0]: dump(c[0]) for c in CC}
    TY, FXL = kinds(DP), F[max(F)]
    for ci, (c, cn, cur, dom, _, thr) in enumerate(CC):
        x = DP[c]
        if not x:
            continue
        asof[c], M, R = x
        M0 = M0 or M
        if M != M0:
            raise SystemExit(f"{c}: 36개월 구간이 미국과 다르다({M[0]} ≠ {M0[0]}) — 같은 달에 받은 덤프로 맞출 것")
        cnt[c], LX = 0, launch(R)
        for r in R:
            ty = TY[r["a"]]
            bs = [int(v or 0) for v in r["bs"].split(",")]
            if ty[0] == "-":
                ex[ty[1:]][0] += 1
                ex[ty[1:]][1] += bs[0]
                outchk(cn + " " + r["a"], sum(d36(r["m"])[23:35]) * next((int(v) for v in r["px"].split(",") if int(v or 0) > 0), 0) / (1 if cur == "JPY" else 100) * FXL[cur] / 1e8, ty, r["t"])
                continue
            cnt[c] += 1
            n += 1
            mf = d36(r["mf"])
            u = [CAP if f >= CAP else v for v, f in zip(d36(r["m"]), mf)]
            if r["a"] in LX:
                j = LX[r["a"]]
                print(f"[첫 달 배지] {c} {r['a']} {M[j]} {mf[j]:,} → {mf[j + 1]:,} · {r['t'][:60]}")
                u[j], mf[j] = u[j + 1], mf[j + 1]
            px = [int(v or 0) / (1 if cur == "JPY" else 100) / (2 if DUO.search(r["t"]) else 1) for v in r["px"].split(",")]
            s = S.setdefault(r["a"], {"a": r["a"], "b": r["b"], "t": {}, "ty": ty, "c": {}, "am": []})
            s["b"] = s["b"] if len(nm(s["b"])) > 1 else r["b"]
            s["t"][c] = re.sub(r"\s+", " ", r["t"]).strip()
            s["c"][ci] = {"u": u, "mf": mf, "px": px, "r": [bs[0], bs[1], bs[6]], "rv": int(r["rv"] or 0), "rt": int(r["rt"] or 0), "fb": r["fb"], "fm": fac(r["man"])}
            for f in fac(r["man"]):
                if f not in [q[0] for q in s["am"]]:
                    s["am"].append([f, ci])
    for s in S.values():
        ts = [s["t"][c[0]] for c in CC if c[0] in s["t"]]
        s["ti"] = ts[0]
        s["k"] = bkey(s["b"], ts[0])
        s["ln"] = line_of(L, s["k"], s["b"], ts, s["ty"])
    return S, asof, ex, n, M0, cnt


# ── 틱톡샵 ───────────────────────────────────────────────────────────
TF = lambda c: os.path.join(D, f"tt-{c}.json.gz")


def tt_add(files):
    W = {}
    for f in files:
        L = open(f, encoding="utf-8").read().split("\n")
        hd, end = L[0].split("|"), L[-1].split("|")
        if hd[0] != "PT" or end[0] != "END" or int(end[2]) != H("\n".join(L[:-1])):
            raise SystemExit(f"{f}: 덤프 검산 어긋남")
        wins = [w.split("~") for w in hd[3].split(",")]
        for l in L[1:-1]:
            i, shop, sid, cat, price, lt, tu, tg, d0, us, gs, title = l.split("|", 11)
            c, _, k = i.rpartition(":")
            c = (c or "us").lower()
            o = W.get(c)
            if o is None:
                o = W[c] = json.load(gzip.open(TF(c), "rt", encoding="utf-8")) if os.path.exists(TF(c)) else {"win": [], "it": {}}
            x = o["it"].setdefault(k, {"d": {}})
            x.update(t=title, s=shop, sid=sid, c=cat, p=float(price or 0), lt=lt, tu=int(tu or 0), tg=float(tg or 0))
            a = dt.date.fromisoformat(d0)
            for j, (u, g) in enumerate(zip(us.split(","), gs.split(","))):
                if u or g:
                    x["d"][(a + dt.timedelta(j)).isoformat()] = [int(u or "0", 36), int(g or "0", 36)]
        for c, o in W.items():
            for w in wins:
                if w not in o["win"] and any(w[0] <= d <= w[1] for x in o["it"].values() for d in x["d"]):
                    o["win"].append(w)
    for c, o in W.items():
        o["win"].sort()
        with gzip.GzipFile(TF(c), "wb", 9, mtime=0) as g:
            g.write(json.dumps(o, ensure_ascii=False, separators=(",", ":")).encode())
        print("틱톡샵", c, len(o["it"]), "상품 · 구간", o["win"])


CATX = re.compile(r"의류|티셔츠|후드|스웨|신발|장난감|완구|주방|패션|반려|자동차|가방|여성복|남성복|탑|바지|드레스|잠옷|양말|모자|주얼리|베개|침구|수면|아이 마스크|안마|마사지|의료|보호|영양|건강|속눈썹|메이크업|네일|기기|파티|비상|차단복|휴대폰|자동차 용품|공구")
KW7 = [("eye", "patch"), ("hydrogel", "mask"), ("collagen", "mask"), ("eye", "mask"), ("gel", "mask")]
# ↑ 미국의 지난 구간(2026-12-23 에 한꺼번에 받은 셋)은 이 검색어로만 받았고 첫 구간만 17개였다 → 구간끼리는 제목이 이 조건에 드는 상품끼리만 견준다. 다른 나라는 세 구간을 같은 검색어로 받아서 이 조건을 안 건다
TMIN = {"us": 150}       # 구간끼리 견줄 때 두 구간 모두 이만큼 팔린 상품만(지난 구간은 꼬리를 덜 받았다) · 다른 나라는 60
TMON = {"us": 300, "gb": 150}   # 월별 추이를 만드는 나라(2026-12-24 · 사용자 "틱톡도 따로 붙여서 보여줘" — 미국·영국이 틱톡샵 판매액의 8할) · 30일 구간마다 이만큼 팔린 상품만 센다(구간마다 문턱이 같아야 달끼리 견줄 수 있다 · 겔마스크 판매량의 95~98%가 남는다)
TWK = 84                 # 주별 막대는 최근 12주까지만(지난 1년을 받은 나라도)


def tt_key(shop, title, names, amz):
    """틱톡샵은 브랜드 칸이 없다 → 샵 이름·제목 앞쪽에서 아는 브랜드를 찾는다(amz = 아마존에서 본 브랜드 · 샵 이름이 그걸로 시작할 때만). 못 찾으면 빈칸(샵 이름을 브랜드로 쓴다)"""
    a, b = nm(shop), nm(title)[:70]
    for k in names:
        if k == "enaskin" and "lanbena" in a + b:      # "LANBENA Skincare" 안에 enaskin 이 들어 있다
            continue
        if a.startswith(k) or b.startswith(k) or (len(k) >= 6 and (k in a or k in b)):
            return k
    return next((v for j, v in ALIAS.items() if len(j) >= 6 and (j in a or j in b[:30])), "") or next((k for k in amz if a.startswith(k)), "")


def glitch(x):
    """FastMoss 단가 튐 — 판매량은 평소인데 단가가 몇 배로 뛴 날(2026-10-10~30 메디큐브 아이패치 $79 vs 평소 $20.9). 그 상품 중앙 단가의 2.5배를 넘는 날은 판매량 × 중앙 단가로"""
    p = sorted(v[1] / v[0] for v in x["d"].values() if v[0] > 0 and v[1] > 0)
    if len(p) < 5:
        return 0
    md, cut = p[len(p) // 2], 0
    for v in x["d"].values():
        if v[0] > 0 and v[1] / v[0] > 2.5 * md:
            cut += v[1] - v[0] * md
            v[1] = round(v[0] * md)
    return cut


def tt_block(c, KB, L, F, S, AZ=()):
    o = json.load(gzip.open(TF(c), "rt", encoding="utf-8"))
    cur_ = TTC[c][1]
    tk = [t[0] for t in TYPES]
    ab = {s["k"]: s["b"] for s in S.values() if len(s["k"]) >= 6}
    names = sorted({k for k in list(KB) + list(BR) if len(k) >= 4} | {s["k"] for s in S.values() if s["ln"] >= 0 and len(s["k"]) >= 5}, key=len, reverse=True)
    amz = sorted(ab, key=len, reverse=True)
    D1 = lambda s, k: (dt.date.fromisoformat(s) + dt.timedelta(k)).isoformat()
    cov = {D1(a, k) for a, b in o["win"] for k in range((dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days + 1)}
    end = max(cov)
    w30 = lambda k: (lambda w: w if all(D1(w[0], i) in cov for i in range(30)) else None)([D1(end, -k - 29), D1(end, -k)])
    cur, prev, ly, tm = [D1(end, -29), end], w30(30), w30(365), TMIN.get(c, 60)
    a0 = end
    while D1(a0, -1) in cov:
        a0 = D1(a0, -1)
    mon, d = [], a0                       # 하루도 안 빠지고 덮인 달력 달 — 월별 추이의 칸
    while c in TMON:
        m1 = dt.date(int(d[:4]), int(d[5:7]), 1)
        m2 = (m1 + dt.timedelta(32)).replace(day=1)
        if str(m2 - dt.timedelta(1)) > end:
            break
        if str(m1) >= a0:
            mon.append(str(m1)[:7])
        d = str(m2)
    a0 = max(a0, D1(end, 1 - TWK))
    W = [cur, prev, ly]
    nd = (dt.date.fromisoformat(end) - dt.date.fromisoformat(a0)).days + 1
    step = 7 if nd >= 28 else 1
    nb = nd // step
    st = D1(end, -(nb * step) + 1)
    items, ex, cut, gv, pk, mrow = [], collections.defaultdict(lambda: [0, 0]), 0, 0, [], {}
    fx = lambda d: F.get(d[:7], F[max(F)]).get(cur_) or F[max(F)][cur_]
    up = lambda x: (lambda u, g: g / u if u else 0)(sum(v[0] for v in x["d"].values()), sum(v[1] for v in x["d"].values()))
    med = sorted(v for v in map(up, o["it"].values()) if v > 0)
    med = med[len(med) // 2] if med else 0
    for i, x in o["it"].items():
        gl = glitch(x)
        if DUO.search(x["t"]):
            for v in x["d"].values():
                v[1] = round(v[1] / 2)
        if up(x) * fx(end) > 3e5:           # 자리 표시용 값(가르니에 영국 £999 · 733개) — 그 나라 상품 단가의 가운데값으로
            for v in x["d"].values():
                gl += v[1] - v[0] * med
                v[1] = round(v[0] * med)
        q = lambda w: [sum(v[z] * (fx(d) if z else 1) for d, v in x["d"].items() if w[0] <= d <= w[1]) for z in (0, 1)] if w else [0, 0]
        w3 = [q(w) for w in W]
        ty = classify(x["t"])
        if ty[0] != "-" and (CATX.search(x["c"]) and not (re.search(r"h[iy]?dro.?gel|ไฮโดรเจล", norm(x["t"]), re.I) and "속눈썹" not in x["c"]) or re.search(r"balaclava|gaiter|mattress|diamond painting|superhero|moving eyes|pillow protector|fleece|headphone|winter sports|scarf|goggle|helmet|costume|masquerade|sequin|halloween.{0,40}(lace|kids)|\bn95\b|respirator|anti.?gas|anti uv|upf ?\d|ice silk|\bbayi\b|newborn|jemur|mata ikan|plester|rose quartz|ローズクォーツ|リカバリー", x["t"], re.I)):
            ty = "-카테고리가 다른 것(수면안대·베개 등)"
        if ty[0] == "-":
            ex[ty[1:]][0] += 1
            ex[ty[1:]][1] += w3[0][0]
            outchk("틱톡샵 " + TTC[c][0], w3[0][1] * 12 / 1e8, ty, x["t"])
            continue
        low = x["t"].lower()
        cmp_ = int(c != "us" or any(all(w in low for w in k) for k in KW7))
        u, g, seen = [0] * nb, [0] * nb, set()
        for w in o["win"] if cmp_ else []:
            if q(w)[0] < tm:
                continue
            for d, v in x["d"].items():
                if w[0] <= d <= w[1] and st <= d <= end and d not in seen:
                    seen.add(d)
                    k = (dt.date.fromisoformat(d) - dt.date.fromisoformat(st)).days // step
                    u[k] += v[0]
                    g[k] += v[1] * fx(d)
        if mon and cmp_:                  # 달마다 — 구간 판매량이 문턱을 넘은 구간의 날만
            ok = [w for w in o["win"] if q(w)[0] >= TMON[c]]
            z = [[0, 0] for _ in range(len(mon) + 2)]          # 달들 · 오늘까지 30일 · 작년 같은 30일
            for d, v in x["d"].items():
                if any(w[0] <= d <= w[1] for w in ok):
                    for j in ([mon.index(d[:7])] if d[:7] in mon else []) + ([len(mon)] if cur[0] <= d <= end else []) + ([len(mon) + 1] if ly and ly[0] <= d <= ly[1] else []):
                        z[j][0] += v[0]
                        z[j][1] += v[1] * fx(d)
            if any(a for a, _ in z):
                mrow[i] = z
        k = tt_key(x["s"], x["t"], names, amz)
        bn, kr, co = bname(k, ab.get(k, ""), KB) if k else (x["s"].strip()[:28], 0, "")
        gv += w3[0][1]
        cut += gl
        won = w3[0][1] / w3[0][0] if w3[0][0] else x["p"] * fx(end)
        gr = L[line_of(L, k, x["s"], [x["t"]], ty)]["id"] if k and line_of(L, k, x["s"], [x["t"]], ty) >= 0 else "b:" + (k or nm(x["s"]))
        pk.append({"id": i, "ty": ty, "titles": [x["t"]], "won": won, "grp": gr, "alt": "b:" + (k or nm(x["s"])), "w": w3[0][1] / 1e8})
        items.append([i, tk.index(ty), bn, kr, co, x["s"][:30], re.sub(r"\s+", " ", x["t"]).strip()[:92], x["p"], dt.datetime.fromtimestamp(int(x["lt"]), dt.timezone.utc).strftime("%Y-%m-%d") if x["lt"].isdigit() else x["lt"][:10], x["tu"],
                      [w[0] for w in w3], [round(w[1] / 1e4) for w in w3], ",".join(str(v) if v else "" for v in u), ",".join(str(round(v / 1e4)) if v else "" for v in g), cmp_, line_of(L, k, x["s"], [x["t"]], ty) if k else -1])
    R = patch_pack.fill(pk + AZ)              # 아마존 같은 제품 줄의 장수·값을 같이 넣어 제목에 장수가 없는 상품을 메운다
    for r in items:
        r += [int(R[r[0]][0]) if R[r[0]][0] == int(R[r[0]][0]) else R[r[0]][0], R[r[0]][1]]
    G = {}                                 # 월별은 (종류 · 제품 줄 · 브랜드 · 장수)로 묶어 싣는다
    for r in items:
        if r[0] in mrow:
            q = G.setdefault((r[1], r[15], r[2], r[3], r[16]), [[0, 0] for _ in mrow[r[0]]])
            for j, (a, b) in enumerate(mrow[r[0]]):
                q[j][0] += a
                q[j][1] += b
    S1 = lambda V, z: ",".join(str(round(v[z] / (1e4 if z else 1))) if round(v[z] / (1e4 if z else 1)) else "" for v in V)
    mo = {"m": mon, "tm": TMON[c], "it": [[*k, S1(v, 0), S1(v, 1)] for k, v in sorted(G.items(), key=lambda e: -sum(a[1] for a in e[1]))]} if mon else None
    items = [r for r in items if any(r[10]) or r[12].strip(",")]      # 석 달 안에 안 팔린 상품은 월별에만 남긴다
    items.sort(key=lambda r: -r[10][0])
    print(f"틱톡샵 {TTC[c][0]:<6} 상품 {len(items):>4} / {len(o['it'])} · 30일 {sum(r[10][0] for r in items):>9,}개 · {gv / 1e8:.1f}억원 · 작년 {sum(r[10][2] for r in items):,} · 단가 튐 {cut * fx(end) / 1e8:.2f}억원 고침 · 뺌 {sum(v[1] for v in ex.values()):,}" + (f" · 월별 {mon[0]}~{mon[-1]} {len(mo['it'])}줄" if mo else ""))
    return {"n": TTC[c][0], "cur": cur_, "end": end, "win": W, "step": step, "bk": [D1(st, i * step) for i in range(nb)], "tmin": tm, "cnt": len(items), "it": items, "ex": sorted(([k, v[0], v[1]] for k, v in ex.items()), key=lambda r: -r[2]), "cut": round(cut * fx(end) / 1e4), **({"mo": mo} if mo else {})}


# ── 묶기 ─────────────────────────────────────────────────────────────
def due():
    """정기 회차가 부른다 — 마지막 회차가 28일 넘었으면 1 과 받을 것, 아니면 0. 나라를 나눠 받으면 36개월 구간이 어긋나 build 가 멈춘다 → 아마존 8개국은 같은 달에 한꺼번에"""
    now = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=9)).date()
    ko = min((gzip.open(os.path.join(D, f"keepa-{c[0]}.txt.gz"), "rt", encoding="utf-8").readline().split("|")[2] if os.path.exists(os.path.join(D, f"keepa-{c[0]}.txt.gz")) else "2000-01-01") for c in CC)
    k = (now - dt.date.fromisoformat(ko)).days >= 28
    last = {c: max((w[1] for w in json.load(gzip.open(TF(c), "rt", encoding="utf-8"))["win"]), default="2000-01-01") for c in TTC if os.path.exists(TF(c))}
    la, e = dt.date.fromisoformat(min(last.values(), default="2000-01-01")), now - dt.timedelta(1)
    t, W, b = (now - la).days >= 27, [], e
    while b > la and len(W) < 3:          # 마지막 받은 날 다음 ~ 어제를 30일씩(조금 겹쳐도 된다)
        W.append([str(b - dt.timedelta(29)), str(b)])
        b -= dt.timedelta(30)
    W.append([str(e - dt.timedelta(394)), str(e - dt.timedelta(365))])       # 작년 같은 30일(YoY)
    day = lambda w: {str(dt.date.fromisoformat(w[0]) + dt.timedelta(i)) for i in range((dt.date.fromisoformat(w[1]) - dt.date.fromisoformat(w[0])).days + 1)}
    cov = {c: set().union(*map(day, json.load(gzip.open(TF(c), "rt", encoding="utf-8"))["win"] + (W if t else []))) for c in TMON}
    a, gap = max(min(min(v) for v in cov.values()), str(now - dt.timedelta(395))), ""
    for c, v in cov.items():              # 월별 그래프는 하루라도 비면 그 앞이 통째로 빠진다 → 지난 1년의 빈 날을 30일씩 덮는 구간도 적어 준다(2026-12-25 · 영국 지난 1년이 비어 있었다)
        G, b = [], la
        while str(b) >= a:
            if str(b) in v:
                b -= dt.timedelta(1)
            else:
                G.append([str(b - dt.timedelta(29)), str(b)])
                b -= dt.timedelta(30)
        gap += f" · 월별 빈 구간 {TTC[c][0]} {len(G)}개 __PT.MIN={TMON[c]}; __PT.MAXP=40; __PT.go(['{c.upper()}'], {json.dumps(G)})" if G else ""
    print(int(k or t), f"· 아마존 8개국 마지막 {ko}({'받기 __PK.many([1,2,3,6,4,8,9,5])' if k else '안 받음'}) · 틱톡샵 마지막 {la}("
          + (f"받기 __PT.go([{','.join(repr(c.upper()) for c in last)}], {json.dumps(W)})" if t else "안 받음") + ")" + gap)


def status(s, L):
    """SKU 하나 → [(제조사, 확실성)] · 손으로 적은 줄 + 아마존 제조사 칸"""
    m = {}
    for e in L[s["ln"]]["ev"] if s["ln"] >= 0 else []:
        m[e[0]] = min(m.get(e[0], 9), e[1])
    for f, _ in s["am"]:
        m[f] = 0
    return m


AZ = []          # build() 가 채운다 — 아마존 SKU 의 제목·값(틱톡샵 장수 메우기에도 쓴다)


def build():
    KB, L, F = kbph(), tables(), fxt()
    S, asof, ex, n, M, cnt = amazon(KB, L, F)
    lastfx = F[max(F)]
    fx = {k: [round(F.get(m, lastfx)[k], 6) for m in M] for k in ("USD", "GBP", "EUR", "JPY", "CAD")}
    val = lambda s: sum(x["u"][j] * px_at(x["px"], j) * fx[CC[ci][2]][j] / 1e8 for ci, x in s["c"].items() for j in range(23, 35))
    for s in S.values():
        s["v12"], s["m"] = val(s), status(s, L)

    def won(s):              # 가장 많이 팔린 나라의 상자 값(원) — 장수를 제목에서 못 읽을 때만 쓴다
        ci, x = max(s["c"].items(), key=lambda z: (sum(z[1]["u"][23:]), sum(z[1]["u"])))
        return px_at(x["px"], 34) * fx[CC[ci][2]][34]
    g = lambda s: L[s["ln"]]["id"] if s["ln"] >= 0 else "b:" + s["k"]
    AZ[:] = [{"id": s["a"], "ty": s["ty"], "titles": [s["t"][c[0]] for c in CC if c[0] in s["t"]], "won": won(s), "grp": g(s), "alt": "b:" + s["k"], "w": s["v12"]} for s in S.values()]
    R = patch_pack.fill(AZ)
    for s in S.values():
        s["n"], s["nh"] = R[s["a"]]
    return KB, L, F, S, asof, ex, n, M, cnt, fx


def main():
    a = sys.argv[1:]
    if a[:1] == ["--due"]:
        return due()
    os.makedirs(D, exist_ok=True)
    if a[:1] == ["--keepa"]:
        for f in a[1:]:
            t = open(f, encoding="utf-8").read()
            h = t.split("\n", 1)[0].split("|")
            c = next((x[0] for x in CC if str(x[4]) == h[1]), None)
            if h[0] != "PK" or not c or not t.split("\n")[-1].startswith("END|"):
                raise SystemExit(f"{f}: Keepa 덤프가 온전하지 않다")
            with gzip.GzipFile(os.path.join(D, f"keepa-{c}.txt.gz"), "wb", 9, mtime=0) as g:
                g.write(t.encode())
    if a[:1] == ["--tt"]:
        tt_add(a[1:])
    KB, L, F, S, asof, ex, n, M, cnt, fx = build()
    tot = sum(s["v12"] for s in S.values())
    if a[:1] == ["--todo"]:
        g = collections.defaultdict(lambda: [0, 0, "", 9])
        for s in S.values():
            k = (bname(s["k"], s["b"], KB)[0], s["ty"])
            b = min(s["m"].values(), default=9)
            if b == 0:
                continue
            x = g[k]
            x[0] += s["v12"]
            x[1] += 1
            x[2] = x[2] or s["ti"][:70]
            x[3] = min(x[3], b)
        for k, v in sorted(g.items(), key=lambda x: -x[1][0])[:80]:
            print(f"{v[0]:7.1f}억 {['확정', '공급사', '유력', '원산지만'][v[3]] if v[3] < 9 else '모름':5} {k[1]:4} {k[0]} · SKU {v[1]} · {v[2]}")
        print("── 공장이 둘 이상인데 똑같이 나눈 제품(자료를 찾으면 splits.tsv 에)")
        g = collections.Counter()
        for s in S.values():
            for ci, x in s["c"].items():
                if share(s, L, CC[ci][0], M[34])[1] == 2:
                    g[s["ln"]] += sum(x["u"][23:35]) * px_at(x["px"], 34) * fx[CC[ci][2]][34] / 1e8
        for i, v in g.most_common(20):
            print(f"{v:7.1f}억 {L[i]['id']:9} {L[i]['n']}")
        print("── 한 상자 장수를 짐작한 상품(상품 페이지에서 확인되면 packs.tsv 에)")
        for s in sorted((s for s in S.values() if s["nh"] == 2), key=lambda s: -s["v12"])[:25]:
            print(f"{s['v12']:7.1f}억 {s['a']} {s['ty']:4} ≈{s['n']:g} · {s['ti'][:90]}")
        return
    tk = [t[0] for t in TYPES]
    mk, mi = [], {}

    def M_(x):
        if x not in mi:
            mi[x] = len(mk)
            mk.append([x, CODE.get(x, "비상장" if re.search("[가-힣]", x) else "중국")])
        return mi[x]
    num = lambda v: int(v) if v == int(v) else v
    lines = [[l["n"], [[M_(e[0]), e[1], e[2], e[3], e[4]] for e in l["ev"]], [[r[0], r[1], [[M_(m), v] for m, v in r[2]], r[3], r[4], r[5], r[6]] for r in l["sp"]]] for l in L]
    brands, bi, skus = [], {}, []
    rest = {c[0]: {k: [[0] * 36, [0] * 36, 0, [0, 0, 0], [0] * 36, [0, 0, 0]] for k in tk} for c in CC}
    for s in sorted(S.values(), key=lambda s: -s["v12"]):
        big = {ci: x for ci, x in s["c"].items() if s["m"] or max(x["mf"]) >= CC[ci][5] or sum(x["u"][-24:]) >= CC[ci][5] * 3}
        for ci, x in s["c"].items():
            if ci not in big:
                q = rest[CC[ci][0]][s["ty"]]
                q[2] += 1
                for j in range(36):
                    q[0][j] += x["u"][j]
                    q[1][j] += x["u"][j] * px_at(x["px"], j)
                    q[4][j] += x["u"][j] * s["n"]
                for j in range(3):
                    q[3][j] += x["r"][j]
                    q[5][j] += x["r"][j] * s["n"]
        if not big:
            continue
        if s["k"] not in bi or not s["k"]:
            bi[s["k"]] = len(brands)
            brands.append(list(bname(s["k"], s["b"], KB)))
        rd = lambda p: [round(v) if v >= 1000 else round(v, 2) for v in p]
        skus.append([s["a"], bi[s["k"]], tk.index(s["ty"]), s["ln"], s["ti"][:92], [[M_(f), ci] for f, ci in s["am"]],
                     [[ci, ",".join(str(v) if v else "" for v in x["u"]), rd(x["px"]), x["r"], x["rv"], x["rt"], x["fb"]] for ci, x in sorted(big.items())], num(s["n"]), s["nh"]])
    o = {"asOf": asof, "months": M, "types": TYPES, "c": [[c[0], c[1], c[2], c[3]] for c in CC], "fx": fx, "mk": mk, "how": HOW, "lines": lines, "brands": brands, "skus": skus,
         "rest": {c: {k: [[round(x) for x in v[0]], [round(x) for x in v[1]], v[2], v[3], [round(x) for x in v[4]], [round(x) for x in v[5]]] for k, v in q.items()} for c, q in rest.items() if c in asof}, "why": WHY, "filed": [[M_(f[0]), tk.index(f[1]), f[2], f[3], f[4]] for f in filed() if f[1] in tk], **{k: [[M_(f[0]), f[3], f[4]] for f in filed() if f[1] == k] for k in ("rev", "ytd", "note")}, "n": n, "cnt": cnt,
         "ex": sorted(([k, v[0], v[1]] for k, v in ex.items()), key=lambda x: -x[2])}
    print(f"아마존 {len(S):,} ASIN({n:,}줄) · 실음 {len(skus):,} · 12개월 {tot:,.0f}억원 · 나라 {cnt}")
    # 검산 — 추정 ÷ 배지 아랫값(1.8배 넘으면 원인을 볼 것)
    for ci, c in enumerate(CC):
        U = [sum(s["c"][ci]["u"][j] for s in S.values() if ci in s["c"]) for j in range(36)]
        B = [sum(s["c"][ci]["mf"][j] for s in S.values() if ci in s["c"]) for j in range(36)]
        bad = [M[j] for j in range(12, 36) if B[j] and U[j] / B[j] > 1.8]
        if bad:
            print(f"[겔마스크 경고] {c[1]} 추정 ÷ 배지 1.8배 넘는 달 {bad[-6:]}")
    st = collections.Counter()
    for s in S.values():
        A = [m for m, v in s["m"].items() if v == 0]
        b = min(s["m"].values(), default=9)
        st["확정(한 곳)" if len(A) == 1 else "확정(여러 공장)" if A else {1: "공급사까지", 2: "유력", 3: "원산지만", 9: "모름"}[b]] += s["v12"]
    print("제조사 확인(12개월 판매액) " + " · ".join(f"{k} {v / tot * 100:.1f}%" for k, v in st.most_common()))
    for s in S.values():          # 아마존 제조사 칸에 손 표에 없는 공장이 보이면 알린다 → makers.tsv 를 고칠 것
        if s["ln"] >= 0 and L[s["ln"]]["ev"] and s["v12"] > 0.3:
            new = [f for f, _ in s["am"] if f not in [e[0] for e in L[s["ln"]]["ev"]]]
            if new:
                print(f"[제조사 확인] {s['a']} {L[s['ln']]['n']} — 아마존 칸에 {new} (표엔 {sorted({e[0] for e in L[s['ln']]['ev']})})")
    for s in S.values():          # 그 나라 제조사 칸에 적힌 공장이 지금 몫에 없으면 알린다 → splits.tsv 를 그 나라로 나눌 것(2026-12-24 바이오던스 독·이·스 = 엔코스, 아비브 미국 밖 = 코스맥스를 이걸로 찾았다)
        for ci, x in s["c"].items():
            v = sum(x["u"][j] * px_at(x["px"], j) * fx[CC[ci][2]][j] / 1e8 for j in range(23, 35)) if x["fm"] else 0
            miss = [f for f in x["fm"] if f not in GONE and f not in [m for m, _ in share(s, L, CC[ci][0], M[34])[0]]] if v > 1 else []
            if miss:
                print(f"[제조사 칸 어긋남] {CC[ci][1]} {s['a']} {s['ti'][:44]} · {v:.0f}억 — 칸엔 {miss} · 우리 몫은 {[m for m, _ in share(s, L, CC[ci][0], M[34])[0]]}")
    T = {c: tt_block(c, KB, L, F, S, AZ) for c in TTC if os.path.exists(TF(c))}
    if T:
        o["tt"] = T
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    s = json.dumps(o, ensure_ascii=False, separators=(",", ":"))
    open(OUT, "w", encoding="utf-8").write(s)
    print(f"→ patchgel.json {len(s.encode()) / 1e3:,.0f}KB")
    for won, w, ty, t in sorted(OUTCHK, reverse=True)[:12]:
        if won >= 0.5:
            print(f"[뺀 것 확인] {w} · 1년에 {won:.1f}억 · {ty} · {t}")


if __name__ == "__main__":
    main()
