"""Download public research inputs; retain source bytes and a provenance manifest.

Run with Python 3.11+ and pandas. No credentials or paid-data dependencies.
"""
from __future__ import annotations
import concurrent.futures as cf
import datetime as dt
import hashlib
import io
import json
from pathlib import Path
import time
import urllib.parse
import urllib.request
import zipfile
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, DATA = ROOT / 'raw', ROOT / 'data'
RAW.mkdir(exist_ok=True); DATA.mkdir(exist_ok=True)
MANIFEST = {}
START, END = '2010-01-01', '2026-01-01'

def fetch(name, url, suffix='.bin'):
    path = RAW / (name + suffix)
    if not path.exists():
        last = None
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 AcademicResearch/1.0'})
                with urllib.request.urlopen(req, timeout=45) as res:
                    b = res.read()
                path.write_bytes(b)
                break
            except Exception as exc:
                last = exc
                if attempt == 2: raise last
                time.sleep(attempt + 1)
    b = path.read_bytes()
    MANIFEST[name] = {'url': url, 'file': str(path.relative_to(ROOT)),
                      'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest(),
                      'retrieved_utc': dt.datetime.now(dt.timezone.utc).isoformat()}
    return b

def yahoo(symbol):
    a = int(pd.Timestamp(START, tz='UTC').timestamp())
    z = int(pd.Timestamp(END, tz='UTC').timestamp())
    url = ('https://query1.finance.yahoo.com/v8/finance/chart/' + urllib.parse.quote(symbol)
           + f'?period1={a}&period2={z}&interval=1d&events=div%2Csplits&includeAdjustedClose=true')
    name = 'yahoo_' + symbol.replace('=', '_').replace('^', '')
    obj = json.loads(fetch(name, url, '.json'))
    item = obj['chart']['result'][0]
    q = item['indicators']['quote'][0]
    adj = item['indicators'].get('adjclose', [{}])[0].get('adjclose')
    dates = pd.to_datetime(item['timestamp'], unit='s', utc=True).tz_convert(item['meta']['exchangeTimezoneName'])
    out = pd.DataFrame(q)
    out['adj_close'] = adj if adj else out['close']
    out['date'] = dates.strftime('%Y-%m-%d')
    out['open_time_utc'] = pd.to_datetime(item['timestamp'], unit='s', utc=True).astype(str)
    out['dividend'] = 0.0
    for v in item.get('events', {}).get('dividends', {}).values():
        day = pd.Timestamp(v['date'], unit='s', tz='UTC').tz_convert(item['meta']['exchangeTimezoneName']).strftime('%Y-%m-%d')
        out.loc[out['date'] == day, 'dividend'] = v['amount']
    out = out.loc[(out['date'] >= START) & (out['date'] < END)].dropna(subset=['close'])
    out.to_csv(DATA / (name + '.csv'), index=False)
    print('price', symbol, len(out), out['date'].min(), out['date'].max(), flush=True)

def fred(series):
    url = 'https://fred.stlouisfed.org/graph/fredgraph.csv?' + urllib.parse.urlencode({'id':series, 'cosd':START, 'coed':'2025-12-31'})
    b = fetch('fred_' + series, url, '.download')
    if b[:2] == b'PK':
        archive = zipfile.ZipFile(io.BytesIO(b))
        candidates = [n for n in archive.namelist() if n.endswith('.csv')]
        if len(candidates) != 1:
            raise ValueError((series, candidates))
        b = archive.read(candidates[0])
    out = pd.read_csv(io.BytesIO(b))
    out.rename(columns={out.columns[0]:'date'}, inplace=True)
    out = out.loc[(out['date'] >= START) & (out['date'] < END)]
    out.to_csv(DATA / ('fred_' + series + '.csv'), index=False)
    print('fred', series, len(out), flush=True)

def auctions():
    frames = []
    def year_load(year):
        params = {'format':'json', 'startDate': f'{year}-01-01', 'endDate':f'{year}-12-31'}
        url = 'https://www.treasurydirect.gov/TA_WS/securities/search?' + urllib.parse.urlencode(params)
        rows = json.loads(fetch(f'treasury_{year}', url, '.json'))
        frame = pd.DataFrame(rows)
        print('auction year', year, len(frame), flush=True)
        return frame
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        frames = list(ex.map(year_load, range(2010, 2026)))
    out = pd.concat(frames, ignore_index=True)
    out.to_csv(DATA / 'treasury_all_auctions.csv', index=False)
    datecol = 'competitiveAuctionCloseDate'
    print('auction raw date range', out[datecol].min(), out[datecol].max(), 'rows',len(out), flush=True)

if __name__ == '__main__':
    tasks = []
    with cf.ThreadPoolExecutor(max_workers=5) as ex:
        tasks.append(ex.submit(auctions))
        for name,url,suffix in [
            ('mps','https://www.frbsf.org/wp-content/uploads/monetary-policy-surprises-data.xlsx','.xlsx'),
            ('twse_202512','https://www.twse.com.tw/exchangeReport/STOCK_DAY?response=json&date=20251201&stockNo=2330','.json'),
            ('tsmc_calendar','https://investor.tsmc.com/english/financial-calendar','.html')]:
            tasks.append(ex.submit(fetch,name,url,suffix))
        for s in ['TSM','2330.TW','SPY','SOXX','IEF','NVDA','ASML','ZN=F']:
            tasks.append(ex.submit(yahoo, s))
        for s in ['DGS2','DGS5','DGS10','DGS30','DFF','DFEDTARU','DFEDTARL','DEXTAUS','SOFR','DTB3','WALCL']:
            tasks.append(ex.submit(fred, s))
        errors = []
        for future in cf.as_completed(tasks):
            try: future.result()
            except Exception as exc: errors.append(repr(exc)); print('ERROR',repr(exc),flush=True)
    (RAW / 'manifest.json').write_text(json.dumps(MANIFEST, ensure_ascii=False, indent=2))
    print('FINISHED ERRORS',errors,flush=True)
    if errors:raise RuntimeError('One or more public data downloads failed; see error list.')
