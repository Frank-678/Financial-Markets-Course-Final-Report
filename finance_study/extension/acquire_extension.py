"""Public market inputs for a bounded semiconductor comparison, 2010--2025."""
from pathlib import Path
import concurrent.futures as cf
import datetime as dt
import hashlib
import io
import json
import time
import urllib.parse
import urllib.request
import zipfile
import pandas as pd

ROOT = Path(__file__).resolve().parent
MANIFEST = {}

def fetch(name, url):
    path = ROOT / 'raw' / (name + '.download')
    if not path.exists():
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req, timeout=35) as response:
                    path.write_bytes(response.read())
                break
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(attempt + 1)
    data = path.read_bytes()
    MANIFEST[name] = dict(url=url, file=str(path.relative_to(ROOT)), bytes=len(data),
                          sha256=hashlib.sha256(data).hexdigest(),
                          retrieved_utc=dt.datetime.now(dt.timezone.utc).isoformat())
    return data

def price(symbol):
    key = 'yahoo_' + symbol.replace('^', '').replace('=', '_')
    start = int(pd.Timestamp('2010-01-01', tz='UTC').timestamp())
    end = int(pd.Timestamp('2026-01-01', tz='UTC').timestamp())
    url = ('https://query1.finance.yahoo.com/v8/finance/chart/' + urllib.parse.quote(symbol)
           + f'?period1={start}&period2={end}&interval=1d&events=div%2Csplits&includeAdjustedClose=true')
    obj = json.loads(fetch(key, url))
    item = obj['chart']['result'][0]
    out = pd.DataFrame(item['indicators']['quote'][0])
    out['adj_close'] = item['indicators'].get('adjclose',[{}])[0].get('adjclose',out['close'])
    utc = pd.to_datetime(item['timestamp'], unit='s', utc=True)
    out['date'] = utc.tz_convert(item['meta']['exchangeTimezoneName']).strftime('%Y-%m-%d')
    out['open_time_utc'] = utc.astype(str)
    out['dividend'] = 0.0
    for v in item.get('events', {}).get('dividends', {}).values():
        day = pd.Timestamp(v['date'], unit='s', tz='UTC').tz_convert(item['meta']['exchangeTimezoneName']).strftime('%Y-%m-%d')
        out.loc[out['date'].eq(day), 'dividend'] = v['amount']
    out = out.dropna(subset=['close']).loc[lambda f:f['date'].lt('2026-01-01')]
    out.to_csv(ROOT/'data'/f'{key}.csv', index=False)
    return {'symbol':symbol, 'rows':len(out), 'first':out['date'].min(), 'last':out['date'].max()}

def fred(series):
    url = 'https://fred.stlouisfed.org/graph/fredgraph.csv?' + urllib.parse.urlencode(
        dict(id=series, cosd='2010-01-01', coed='2025-12-31'))
    data = fetch('fred_' + series, url)
    if data[:2] == b'PK':
        z = zipfile.ZipFile(io.BytesIO(data))
        names = [n for n in z.namelist() if n.endswith('.csv')]
        assert len(names) == 1
        data = z.read(names[0])
    out = pd.read_csv(io.BytesIO(data))
    out.rename(columns={out.columns[0]:'date'}, inplace=True)
    out = out.loc[out.date.between('2010-01-01','2025-12-31')]
    out.to_csv(ROOT/'data'/f'fred_{series}.csv', index=False)
    return {'series':series, 'rows':len(out)}

if __name__ == '__main__':
    errors = []
    with cf.ThreadPoolExecutor(max_workers=5) as ex:
        futures = [ex.submit(price, s) for s in ['AMD','INTC','0981.HK','1347.HK','688981.SS',
                   '688012.SS','002371.SZ','603986.SS','005930.KS','000001.SS','^HSI','^KS11']]
        futures += [ex.submit(fred, s) for s in ['DFII10','VIXCLS','BAMLH0A0HYM2','DEXCHUS','DEXKOUS']]
        for f in cf.as_completed(futures):
            try:
                print(json.dumps(f.result(), ensure_ascii=False), flush=True)
            except Exception as error:
                errors.append(repr(error))
                print('FAILED', repr(error), flush=True)
    (ROOT/'raw'/'extension_manifest.json').write_text(json.dumps(MANIFEST, ensure_ascii=False, indent=2))
    (ROOT/'raw'/'acquisition_errors.json').write_text(json.dumps(errors, indent=2))
    print('FINISHED',len(MANIFEST),'inputs; errors',errors, flush=True)
