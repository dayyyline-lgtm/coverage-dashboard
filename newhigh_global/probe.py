import json,urllib.request,time
H={"User-Agent":"Mozilla/5.0","Content-Type":"application/json"}
SEC=["Consumer Non-Durables","Consumer Durables","Consumer Services","Retail Trade"]
COL=["name","description","close","change","high","price_52_week_high","High.All","market_cap_basic","currency","fundamental_currency_code","sector","industry","Perf.1M","volume","relative_volume_10d_calc","is_primary","type","typespecs","update_mode","time"]
def q(m,flt,n=400):
    b={"columns":COL,"filter":flt,"sort":{"sortBy":"market_cap_basic","sortOrder":"desc"},"range":[0,n],"options":{"lang":"en"},"markets":[m]}
    r=urllib.request.Request(f"https://scanner.tradingview.com/{m}/scan",data=json.dumps(b).encode(),headers=H)
    return json.loads(urllib.request.urlopen(r,timeout=30).read())
out={}
for m in ["america","japan","china","hongkong","taiwan","india","uk","france","germany","italy","spain","switzerland","netherlands","sweden","denmark","canada","brazil"]:
    try:
        d=q(m,[{"left":"sector","operation":"in_range","right":SEC},{"left":"high","operation":"egreater","right":"price_52_week_high"},{"left":"is_primary","operation":"equal","right":True}])
        big=q(m,[{"left":"sector","operation":"in_range","right":SEC},{"left":"is_primary","operation":"equal","right":True}],3)
        out[m]={"n":d["totalCount"],"rows":[x["d"] for x in d["data"]][:60],"big":[x["d"] for x in big["data"]]}
    except Exception as e:
        out[m]={"err":repr(e)[:300]}
    print(m,out[m].get("n"),out[m].get("err")); time.sleep(1)
print("JSONSTART"+json.dumps(out,ensure_ascii=False))
