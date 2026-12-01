import csv, json, time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlencode

def api(path, **params):
    for host in ("https://data-api.binance.vision", "https://api.binance.com"):
        try:
            with urlopen(host + path + "?" + urlencode(params), timeout=25) as r:
                return json.load(r)
        except Exception as e:
            last = e
    raise RuntimeError(str(last))

def main():
    now = int(time.time()*1000)
    symbols = {s["symbol"] for s in api("/api/v3/exchangeInfo")["symbols"] if s["status"]=="TRADING" and s["quoteAsset"]=="USDT" and s.get("isSpotTradingAllowed")}
    rows = []
    for t in api("/api/v3/ticker/24hr"):
        if t["symbol"] not in symbols:
            continue
        k = api("/api/v3/klines", symbol=t["symbol"], interval="1m", endTime=now-21600000, limit=1)
        if not k or abs(k[0][6]-(now-21600000))>120000:
            continue
        old = float(k[0][4])
        if old>0:
            rows.append(dict(symbol=t["symbol"],change6h=100*(float(t["lastPrice"])/old-1),change24h=float(t["priceChangePercent"]),volume=float(t["quoteVolume"])))
        time.sleep(.12)
    if not rows:
        raise RuntimeError("No eligible market data")
    rows.sort(key=lambda x:x["change6h"],reverse=True)
    snap=dict(time=datetime.fromtimestamp(now/1000,timezone.utc).isoformat(),count=len(rows),gainers=[r for r in rows if r["change6h"]>0][:10],losers=[r for r in reversed(rows) if r["change6h"]<0][:10])
    p=Path("docs/data"); p.mkdir(parents=True,exist_ok=True)
    h=p/"history.json"
    history=json.loads(h.read_text()) if h.exists() else []
    history=(history+[snap])[-180:]
    h.write_text(json.dumps(history,indent=2))
    (p/"latest.json").write_text(json.dumps(snap,indent=2))
    with (p/"history.csv").open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.writer(f); w.writerow(["التاريخ","الوقت (السعودية)","التصنيف","زوج التداول","التغير 6 ساعات","التغير 24 ساعة","حجم التداول 24 ساعة (USDT)"])
        for s in history:
            local = datetime.fromisoformat(s["time"]).astimezone(ZoneInfo("Asia/Riyadh"))
            for g in ("gainers","losers"):
                for r in s[g]: w.writerow([local.strftime("%Y-%m-%d"),local.strftime("%H:%M:%S"),"ارتفاع" if g=="gainers" else "انخفاض",r["symbol"],f'{r["change6h"]:+.2f}%',f'{r["change24h"]:+.2f}%',f'{r["volume"]:,.2f}'])
if __name__=="__main__":
    main()
