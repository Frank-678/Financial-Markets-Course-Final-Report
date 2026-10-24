"""Reproducible exploratory associations, controls, and chronological holdout checks.

Daily same-session fits are labelled conditional, never forecasts. Asian opening
gap models use only US information preceding the target Asian session. Revenue
features enter strictly after their actual release dates. Percent means 1=1%;
yield10 means 1=10 basis points. No model is chosen by significance alone.
"""
from pathlib import Path
import json
import re
import calendar
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent/'data'
OUT = ROOT/'outputs'
OUT.mkdir(exist_ok=True)
SPLIT = pd.Timestamp('2021-12-31')
COEFS, MODELS, DETAILS = [], [], {}

def adjust(p, method='BH'):
    a = np.asarray(p, dtype=float)
    out = np.full(len(a), np.nan)
    ii = np.flatnonzero(np.isfinite(a))
    order = ii[np.argsort(a[ii])]
    n = len(order)
    if n:
        q = a[order]*n/np.arange(1,n+1) if method=='BH' else a[order]*(n-np.arange(n))
        q = np.minimum.accumulate(q[::-1])[::-1] if method=='BH' else np.maximum.accumulate(q)
        out[order] = np.clip(q,0,1)
    return out

def ols(frame, y, xs, lag=5):
    d = frame.dropna(subset=[y]+xs).copy()
    X = np.column_stack([np.ones(len(d)),d[xs].to_numpy(float)])
    Y = d[y].to_numpy(float)
    if len(d)<max(20,3*X.shape[1]):
        raise ValueError('Insufficient observations')
    if np.linalg.matrix_rank(X)<X.shape[1]:
        raise ValueError(('Rank deficient', xs))
    beta = np.linalg.lstsq(X,Y,rcond=None)[0]
    residual = Y-X@beta
    inv = np.linalg.pinv(X.T@X)
    xe = X*residual[:,None]
    meat = xe.T@xe
    for j in range(1,min(lag,len(d)-1)+1):
        cross = xe[j:].T@xe[:-j]
        meat += (1-j/(lag+1))*(cross+cross.T)
    n,k = X.shape
    covariance = inv@meat@inv*n/(n-k)
    se = np.sqrt(np.maximum(np.diag(covariance),0))
    t = beta/se
    p = 2*stats.t.sf(np.abs(t),n-k)
    critical = stats.t.ppf(.975,n-k)
    sst = np.sum((Y-Y.mean())**2)
    return dict(d=d,X=X,Y=Y,beta=beta,resid=residual,se=se,p=p,
                low=beta-critical*se,high=beta+critical*se,
                r2=1-np.sum(residual**2)/sst,n=n,k=k,cov=covariance)

def record(family, name, frame, y, xs, lag=5, split=SPLIT, save_predictions=False):
    d = frame.dropna(subset=[y]+xs).reset_index(drop=True).sort_values('date').copy()
    f = ols(d,y,xs,lag)
    test = d[d.date>split]
    train = d[d.date<=split]
    result = dict(family=family,model=name,outcome=y,n=f['n'],r2=f['r2'],
                  train_n=len(train),test_n=len(test),columns=';'.join(xs))
    for i,term in enumerate(['const']+xs):
        COEFS.append(dict(family=family,model=name,outcome=y,term=term,
                          beta=f['beta'][i],se=f['se'][i],p=f['p'][i],
                          low=f['low'][i],high=f['high'][i],n=f['n']))
    training_design=np.column_stack([np.ones(len(train)),train[xs].to_numpy(float)])
    full_training_rank=np.linalg.matrix_rank(training_design)==len(xs)+1 if len(train) else False
    if len(test)>=15 and len(train)>max(30,3*(len(xs)+1)) and full_training_rank:
        tr = ols(train,y,xs,lag)
        Xtest = np.column_stack([np.ones(len(test)),test[xs].to_numpy(float)])
        prediction = Xtest@tr['beta']
        error = test[y].to_numpy()-prediction
        result.update(train_r2=tr['r2'],test_rmse=np.sqrt(np.mean(error**2)),
                      test_r2=1-np.sum(error**2)/np.sum((test[y]-test[y].mean())**2),
                      test_oos_r2=1-np.sum(error**2)/np.sum((test[y]-train[y].mean())**2))
        if save_predictions:
            test = test[['date',y]].copy()
            test['prediction'] = prediction
            test.to_csv(OUT/f'predictions_{name}.csv',index=False)
        for i,term in enumerate(['const']+xs):
            COEFS.append(dict(family=family+'_train',model=name,outcome=y,term=term,
                              beta=tr['beta'][i],se=tr['se'][i],p=tr['p'][i],
                              low=tr['low'][i],high=tr['high'][i],n=tr['n']))
    MODELS.append(result)
    return f

def load_prices(name):
    path = ROOT/'data'/f'yahoo_{name}.csv'
    if not path.exists(): path = DATA/f'yahoo_{name}.csv'
    d = pd.read_csv(path,parse_dates=['date']).sort_values('date')
    bad=((d.high+1e-5<d.low)|(d.high+1e-5<d.open)|(d.high+1e-5<d.close)
         |(d.low-1e-5>d.open)|(d.low-1e-5>d.close))
    d['source_ohlc_inconsistent']=bad
    # Preserve the trading date, but mark unusable prices as missing. This also
    # removes subsequent returns requiring that day's potentially wrong close.
    d.loc[bad,['open','high','low','close','adj_close']]=np.nan
    d['ret'] = 100*np.log(d.adj_close/d.adj_close.shift())
    d['gap'] = 100*np.log(d.open/d.close.shift())
    d['previous_ret'] = d.ret.shift()
    return d

def build_daily():
    d = pd.read_csv(DATA/'daily_panel.csv',parse_dates=['date'])
    d['industry'] = d.r_SOXX-d.r_SPY
    d['yield10'] = d.dy_DGS10/10
    d['yield2'] = d.dy_DGS2/10
    d['fed'] = d.DFEDTARU.shift()
    revenue = pd.read_csv(DATA/'tsmc_monthly_revenue.csv',parse_dates=['date'])
    revenue['growth_yoy'] = 100*(revenue.revenue_ntd_million/revenue.revenue_ntd_million.shift(12)-1)
    revenue['growth_accel'] = revenue.growth_yoy.diff()
    cal = pd.read_csv(DATA/'tsmc_event_calendar.csv',parse_dates=['date'])
    rows = []
    for _,r in cal.iterrows():
        m = re.search(r'Monthly Sales\s*-\s*([A-Za-z]+)\s+(\d{4})',r.title)
        if m:
            # The official historical calendar spells December 2018 "Decebmer".
            month_name = {'Decebmer':'December'}.get(m[1],m[1])
            mo = list(calendar.month_name).index(month_name)
            rows.append(dict(revenue_month=pd.Timestamp(int(m[2]),mo,1),release_date=r.date))
    releases = pd.DataFrame(rows).drop_duplicates('revenue_month')
    g = revenue.rename(columns={'date':'revenue_month'}).merge(releases,on='revenue_month',validate='one_to_one')
    g = g.dropna(subset=['growth_yoy']).sort_values('release_date')
    g.to_csv(ROOT/'data'/'growth_releases.csv',index=False)
    d = pd.merge_asof(d.sort_values('date'),g[['release_date','revenue_month','growth_yoy','growth_accel']],
                      left_on='date',right_on='release_date',direction='backward',allow_exact_matches=False)
    assert (d.release_date.dropna()<d.loc[d.release_date.notna(),'date']).all()
    d['growth10'] = d.growth_yoy/10
    center = d.loc[(d.date>='2014-01-01')&(d.date<=SPLIT),'growth10'].mean()
    d['G'] = d.growth10-center
    d['yield_G'] = d.yield10*d.G
    d['fx_G'] = d.fx_ret*d.G
    d['sector_G'] = d.industry*d.G
    d['yield_sq'] = d.yield10**2
    d['r_NVDA_ex'] = d.r_NVDA-d.r_SPY
    d['r_ASML_ex'] = d.r_ASML-d.r_SPY
    for s in ['AMD','INTC']:
        p = load_prices(s)[['date','ret']].rename(columns={'ret':'r_'+s})
        d = d.merge(p,on='date',how='left',validate='one_to_one')
        d['r_'+s+'_ex'] = d['r_'+s]-d.r_SPY
    for s in ['DFII10','VIXCLS','BAMLH0A0HYM2','DEXCHUS','DEXKOUS']:
        p = pd.read_csv(ROOT/'data'/f'fred_{s}.csv',parse_dates=['date'])
        p[s] = pd.to_numeric(p[s],errors='coerce')
        p = p.dropna(subset=[s])
        # Require consecutive US stock sessions for daily changes, no forward filled changes.
        p['source_previous_date'] = p.date.shift()
        p['delta_'+s] = p[s].diff()
        if s.startswith('DEX'):p['delta_'+s] = 100*np.log(p[s]/p[s].shift())
        d = d.merge(p[['date',s,'source_previous_date','delta_'+s]],on='date',how='left',validate='one_to_one')
        d.loc[d.source_previous_date.ne(d.date.shift()),'delta_'+s] = np.nan
        d = d.drop(columns='source_previous_date')
    d['real10'] = 10*d.delta_DFII10
    d['inflation10'] = d.yield10-d.real10
    d['vix_change'] = d.delta_VIXCLS
    d['credit10'] = 10*d.delta_BAMLH0A0HYM2
    d['repo_spread'] = 100*(d.SOFR-d.DFF)
    d['repo_lag10'] = d.repo_spread.shift()/10
    trainG = d.loc[(d.date>='2014-01-01')&(d.date<=SPLIT),'G'].dropna()
    centers = trainG.quantile([.2,.5,.8]).to_numpy()
    width = trainG.std()
    dist = np.exp(-.5*((d.G.to_numpy()[:,None]-centers)/width)**2)
    dist /= dist.sum(axis=1,keepdims=True)
    for i,label in enumerate(['weak','middle','strong']):
        d['w_'+label] = dist[:,i]
        d['yield_'+label] = d.yield10*d['w_'+label]
    DETAILS['growth_center_yoy_percent'] = center*10
    DETAILS['fuzzy_centers_yoy_percent'] = (centers+center).tolist()
    DETAILS['fuzzy_centers_yoy_percent'] = [v*10 for v in DETAILS['fuzzy_centers_yoy_percent']]
    DETAILS['fuzzy_width_yoy_percent'] = width*10
    temp=ROOT/'data'/'extended_daily.csv.partial'
    d.to_csv(temp,index=False)
    check=pd.read_csv(temp,usecols=['date'])
    assert len(check)==len(d) and check.date.iloc[-1]=='2025-12-31'
    temp.replace(ROOT/'data'/'extended_daily.csv')
    return d

def daily_models(d):
    specs = {
      'rate_only':['yield10'],
      'macro':['yield10','fx_ret'],
      'market':['r_SPY'],
      'market_sector':['r_SPY','industry'],
      'market_sector_macro':['r_SPY','industry','yield10','fx_ret'],
      'growth_interaction':['r_SPY','industry','yield10','fx_ret','G','yield_G'],
      'growth_rich':['r_SPY','industry','yield10','fx_ret','G','yield_G','sector_G','fx_G','yield_sq'],
      'fuzzy_rate':['r_SPY','industry','fx_ret','G','yield_weak','yield_middle','yield_strong'],
      'peer_control':['r_SPY','r_NVDA_ex','r_ASML_ex','yield10','fx_ret','G','yield_G'],
    }
    common = d[d.date>='2014-01-01'].dropna(subset=sorted(set(sum(specs.values(),[])))+['ret'])
    for name,xs in specs.items():
        record('daily_conditional',name,common,'ret',xs,save_predictions=name=='growth_interaction')
    extra = common.dropna(subset=['real10','vix_change'])
    for name,xs in {
      'extended_baseline':['r_SPY','industry','yield10','fx_ret','G','yield_G'],
      'real_inflation':['r_SPY','industry','real10','inflation10','fx_ret','G'],
      'risk_controls':['r_SPY','industry','yield10','fx_ret','G','yield_G','vix_change']
    }.items():record('daily_risk_controls',name,extra,'ret',xs)
    credit = extra.dropna(subset=['credit10'])
    if len(credit)>80:
        record('daily_credit_recent','credit_controls',credit,'ret',['r_SPY','industry','yield10','fx_ret','G','yield_G','vix_change','credit10'])
    # Peer tests with identical dates and risk factors; G is TSMC demand state, not own-company growth.
    for name in ['TSM','NVDA','ASML','AMD','INTC']:
        y = 'ret' if name=='TSM' else 'r_'+name
        xs = ['r_SPY','industry','yield10','fx_ret','G','yield_G']
        record('daily_peers',name,common,y,xs)
    for start,end in [('2014','2017'),('2018','2021'),('2022','2025')]:
        sub = common[common.date.between(start+'-01-01',end+'-12-31')]
        record('daily_subperiod',start+'_'+end,sub,'ret',['r_SPY','industry','yield10','fx_ret','G','yield_G'])
    no2020 = common[common.date.dt.year.ne(2020)]
    record('daily_robustness','without_2020',no2020,'ret',['r_SPY','industry','yield10','fx_ret','G','yield_G'])
    # Gross revenue/yield correlations are tested in returns/changes, not trending price levels.
    correlations = common[['ret','r_SPY','industry','yield10','fx_ret','G','yield_G']].corr()
    correlations.to_csv(OUT/'daily_correlations.csv')

def monthly_models(d):
    p = d.set_index('date')
    m = p[['ret','r_SPY','industry','r_NVDA','r_ASML']].resample('ME').sum(min_count=1)
    m['yield10'] = p.DGS10.resample('ME').last().diff()*10
    m['fx_ret'] = 100*np.log(p.fx_reference.resample('ME').last()).diff()
    m['G'] = p.G.resample('ME').last()
    m['growth_yoy'] = p.growth_yoy.resample('ME').last()
    m['growth_change'] = m.growth_yoy.diff()/10
    m['date'] = m.index
    m = m[m.date>='2014-01-01']
    scan=[]
    for x in ['growth_yoy','growth_change','industry','yield10','fx_ret']:
        for lag in range(7):
            m['candidate'] = m[x].shift(lag)
            sub=m.dropna(subset=['ret','candidate','r_SPY'])
            rp,pp=stats.pearsonr(sub['candidate'],sub.ret)
            rs,ps=stats.spearmanr(sub['candidate'],sub.ret)
            f = record('monthly_lags',f'{x}_lag{lag}',sub,'ret',['r_SPY','candidate'],lag=3)
            scan.append(dict(variable=x,lag=lag,n=len(sub),pearson=rp,pearson_p=pp,spearman=rs,
                             spearman_p=ps,partial_beta=f['beta'][-1],partial_p=f['p'][-1],r2=f['r2']))
    scan=pd.DataFrame(scan)
    scan['BH_p']=adjust(scan.partial_p)
    scan['Holm_p']=adjust(scan.partial_p,'Holm')
    scan.to_csv(OUT/'monthly_lag_scan.csv',index=False)
    # A genuine monthly forecast, all predictors lagged one full month.
    for x in ['ret','r_SPY','industry','yield10','fx_ret','G','growth_change']:
        m[x+'_lag'] = m[x].shift()
    xs=[x+'_lag' for x in ['ret','industry','yield10','fx_ret','G','growth_change']]
    record('monthly_forecast','lagged_information',m,'ret',xs,lag=3,save_predictions=True)
    m.to_csv(ROOT/'data'/'monthly_panel.csv',index=False)

def policy_models(d):
    e = pd.read_excel(ROOT/'raw'/'USMPD.xlsx',sheet_name='Monetary Events')
    e.rename(columns={'Date':'date'},inplace=True)
    e['date']=pd.to_datetime(e.date)
    m=pd.read_csv(ROOT/'raw'/'monetary_policy_surprises'/'mps.csv',parse_dates=['Date']).rename(columns={'Date':'date'})
    e=e.merge(m[['date','ME']],on='date',validate='one_to_one')
    e=e[e.date.between('2010-01-01','2025-12-31')].sort_values('date')
    e['surprise10']=e.ME/.1
    for x in ['UST2Y','UST10Y','UST5Y','UST30Y']:
        e[x+'_bp']=e[x]*100
    e=e.merge(d[['date','ret','r_SOXX','r_NVDA','r_ASML','fx_ret','G','tw_next_gap','tw_next_dividend']],
              on='date',how='left',validate='one_to_one')
    e['surprise_G']=e.surprise10*e.G
    for y in ['UST2Y_bp','UST10Y_bp','SP500','SPFUT','DXY','EURUSD','USDJPY','ret','r_SOXX','r_NVDA','r_ASML','tw_next_gap']:
        record('policy_events','surprise_to_'+y,e,y,['surprise10'],lag=1)
    for y in ['ret','r_SOXX','r_NVDA','r_ASML','tw_next_gap']:
        record('policy_growth','surprise_growth_to_'+y,e,y,['surprise10','G','surprise_G'],lag=1)
    e.to_csv(ROOT/'data'/'policy_event_panel.csv',index=False)

def asian_models(d):
    companies=[('2330.TW','TSMC','Taiwan',''),('0981.HK','SMIC_H','Hong Kong','HSI'),
               ('1347.HK','Hua_Hong','Hong Kong','HSI'),('688981.SS','SMIC_A','Mainland','000001.SS'),
               ('688012.SS','AMEC','Mainland','000001.SS'),('002371.SZ','NAURA','Mainland','000001.SS'),
               ('603986.SS','GigaDevice','Mainland','000001.SS'),('005930.KS','Samsung','Korea','KS11')]
    panels=[]
    for symbol,name,region,benchmark in companies:
        local=load_prices(symbol)
        # Each US close is mapped to the first strictly later Asian trading date.
        # Summing US returns across Asian holidays gives one observation per target session.
        base=d[['date','ret','r_SPY','industry','r_NVDA_ex','r_ASML_ex','yield10','fx_reference_ret',
                'delta_DEXCHUS','delta_DEXKOUS','G']].copy()
        dates=local.date.to_numpy()
        ix=np.searchsorted(dates,base.date.to_numpy(),side='right')
        valid=ix<len(dates)
        base=base[valid].copy()
        base['target_date']=dates[ix[valid]]
        aggcols=['ret','r_SPY','industry','r_NVDA_ex','r_ASML_ex','yield10','fx_reference_ret','delta_DEXCHUS','delta_DEXKOUS']
        ag=base.groupby('target_date')[aggcols].sum(min_count=1)
        ag=ag.rename(columns={'ret':'TSM_US','fx_reference_ret':'TWD_FX','delta_DEXCHUS':'CNY_FX','delta_DEXKOUS':'KRW_FX'})
        ag['G']=base.groupby('target_date').G.last()
        ag['last_US_date']=base.groupby('target_date').date.max()
        ag['us_sessions']=base.groupby('target_date').size()
        p=local[['date','gap','ret','dividend','previous_ret']].merge(ag,left_on='date',right_index=True,how='inner',validate='one_to_one')
        assert p.date.gt(p.last_US_date).all()
        p['TSM_G']=p.TSM_US*p.G
        p['sector_G']=p.industry*p.G
        p['yield_G']=p.yield10*p.G
        p['fx']=p['CNY_FX'] if region=='Mainland' else p['KRW_FX'] if region=='Korea' else p['TWD_FX'] if region=='Taiwan' else 0.
        if benchmark:
            b=load_prices(benchmark)[['date','gap','previous_ret']].rename(columns={'gap':'market_gap','previous_ret':'market_previous_ret'})
            p=p.merge(b,on='date',how='left',validate='one_to_one')
        else:
            p['market_gap']=np.nan
            p['market_previous_ret']=np.nan
        p=p[(p.date>='2014-01-01')&p.dividend.eq(0)].copy()
        if local.date.iloc[0]>=pd.Timestamp('2014-01-01'):
            # Remove first 20 local sessions where initial listing price discovery dominates.
            p=p[p.date>=local.date.iloc[20]]
        p['company']=name;p['region']=region
        xs_base=['r_SPY','industry','previous_ret']
        if region in ['Mainland','Korea','Taiwan']:xs_base+=['fx']
        if name=='TSMC':
            specs={'sector':xs_base,'ADR':['TSM_US'],
                   'ADR_controls':['TSM_US','r_SPY','industry','previous_ret','fx'],
                   'ADR_growth':['TSM_US','r_SPY','industry','previous_ret','fx','G','TSM_G'],
                   'peers':['r_SPY','r_NVDA_ex','r_ASML_ex','previous_ret','fx']}
        else:
            specs={'sector':xs_base,
                   'growth':xs_base+['G','sector_G'],
                   'rates':xs_base+['yield10','G','yield_G'],
                   'peers':['r_SPY','r_NVDA_ex','r_ASML_ex','previous_ret']+(['fx'] if region in ['Mainland','Korea'] else []),
                   'local_market':xs_base+['market_gap']}
        common=p.dropna(subset=sorted(set(sum(specs.values(),[])))+['gap'])
        for label,xs in specs.items():
            family='asian_conditional' if label=='local_market' else 'asian_forecast'
            record(family,name+'_'+label,common,'gap',xs,lag=5,save_predictions=label in ['sector','ADR_controls'])
        for period,mask in [('pre2022',common.date<=SPLIT),('post2021',common.date>SPLIT)]:
            if mask.sum()>40:
                record('asian_subperiod',name+'_'+period,common[mask],'gap',xs_base,lag=5)
        panels.append(p)
    pd.concat(panels,ignore_index=True).to_csv(ROOT/'data'/'asian_open_panel.csv',index=False)

def auction_minimal(d):
    a=pd.read_csv(DATA/'auction_event_panel.csv',parse_dates=['date'])
    cov=d[['date','G','repo_lag10']].copy()
    for tenor in [2,5,10,30]:cov['benchmark_lag_'+str(tenor)]=d['DGS'+str(tenor)].shift()
    a=a.merge(cov,on='date',how='left',validate='many_to_one')
    a['btc_G']=a.btc_z*a.G
    # Secondary comparison only: no required link to chip equities, full five-tenor tests retained.
    for tenor in [2,5,10,30]:
        z=a[a.tenor.eq(tenor)].copy()
        if len(z)<30:continue
        z['yield_lag']=z['benchmark_lag_'+str(tenor)]
        z['auction_change_bp']=100*(z.high_yield-z.yield_lag)
        xs=['btc_z','G','btc_G','fed_lag','yield_lag','log_offer','reopen','trend']
        for y in ['ret','auction_change_bp']:
            record('auction_secondary',str(tenor)+'y_'+y,z,y,xs,lag=3)

def main():
    d=build_daily();print('FEATURES',len(d),flush=True)
    daily_models(d);print('DAILY',len(MODELS),flush=True);checkpoint()
    monthly_models(d);print('MONTHLY',len(MODELS),flush=True);checkpoint()
    policy_models(d);print('POLICY',len(MODELS),flush=True);checkpoint()
    asian_models(d);print('ASIAN',len(MODELS),flush=True);checkpoint()
    auction_minimal(d)
    checkpoint()
    print(pd.DataFrame(MODELS).query("family in ['daily_conditional','policy_events','asian_forecast']")[['family','model','n','r2','test_oos_r2']].to_string(index=False),flush=True)

def checkpoint():
    c=pd.DataFrame(COEFS)
    # Corrections cover ALL nonconstant coefficients in each predeclared model family.
    c['BH_p']=np.nan;c['Holm_p']=np.nan
    for fam,ix in c[c.term.ne('const')].groupby('family').groups.items():
        c.loc[ix,'BH_p']=adjust(c.loc[ix,'p'])
        c.loc[ix,'Holm_p']=adjust(c.loc[ix,'p'],'Holm')
    c.to_csv(OUT/'all_coefficients.csv',index=False)
    pd.DataFrame(MODELS).to_csv(OUT/'all_models.csv',index=False)
    (OUT/'analysis_details.json').write_text(json.dumps(DETAILS,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
