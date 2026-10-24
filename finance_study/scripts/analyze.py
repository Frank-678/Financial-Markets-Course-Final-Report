"""Reproducible descriptive analysis and event-date regressions.

All regressions are observational. HAC lag counts refer to ordered auction
events, not calendar days. Multiple primary hypotheses use Holm correction.
"""
from __future__ import annotations
import json, math, re
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
from lxml import html

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data'; OUT=ROOT/'outputs'
OUT.mkdir(exist_ok=True)

def clean_json(x):
    if isinstance(x,dict):return {str(k):clean_json(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [clean_json(v) for v in x]
    if isinstance(x,(np.integer,)):return int(x)
    if isinstance(x,(np.floating,float)):return None if not np.isfinite(x) else float(x)
    if isinstance(x,(pd.Timestamp,)):return x.strftime('%Y-%m-%d')
    return x

def fit(frame,y,x,lag=3,cov='HAC'):
    z=frame[[y]+x].replace([np.inf,-np.inf],np.nan).dropna()
    Y=z[y].to_numpy(float); X=np.column_stack([np.ones(len(z)),z[x].to_numpy(float)])
    n,k=X.shape
    b=np.linalg.lstsq(X,Y,rcond=None)[0]; u=Y-X@b
    inv=np.linalg.pinv(X.T@X)
    if cov=='HC3':
        h=np.einsum('ij,jk,ik->i',X,inv,X)
        score=X*(u/np.maximum(1-h,1e-9))[:,None]
        V=inv@(score.T@score)@inv
    else:
        score=X*u[:,None]; S=score.T@score
        for j in range(1,min(lag,n-1)+1):
            G=score[j:].T@score[:-j]
            S+=(1-j/(lag+1))*(G+G.T)
        V=inv@S@inv*n/(n-k)
    se=np.sqrt(np.maximum(np.diag(V),0)); crit=stats.t.ppf(.975,n-k)
    t=np.divide(b,se,out=np.zeros_like(b),where=se>0)
    p=2*stats.t.sf(np.abs(t),n-k)
    names=['constant']+x
    return {'n':n,'k':k,'r2':1-(u@u)/((Y-Y.mean())@(Y-Y.mean())),
            'covariance':cov,'lag':lag,'coefficients':dict(zip(names,b)),
            'se':dict(zip(names,se)),'p':dict(zip(names,p)),
            'lo':dict(zip(names,b-crit*se)),'hi':dict(zip(names,b+crit*se)),
            'cov':V.tolist(),'names':names,'condition_number':float(np.linalg.cond(X))}

def holm(p):
    p=np.asarray(p); order=np.argsort(p); out=np.empty_like(p)
    adjusted=np.maximum.accumulate((len(p)-np.arange(len(p)))*p[order])
    out[order]=np.minimum(adjusted,1)
    return out.tolist()

def prices(symbol):
    f=DATA/('yahoo_'+symbol.replace('=','_').replace('^','')+'.csv')
    d=pd.read_csv(f,parse_dates=['date']).set_index('date').sort_index()
    d['ret']=100*np.log(d.adj_close/d.adj_close.shift())
    d['intraday']=100*np.log(d.close/d.open)
    d['overnight']=100*np.log(d.open/d.close.shift())
    return d

def bond_price(y,c=.045,years=10,face=100):
    t=np.arange(1,int(2*years)+1)
    cf=np.repeat(face*c/2,len(t));cf[-1]+=face
    return float(np.sum(cf/(1+y/2)**t))

def main():
    series=['DGS2','DGS5','DGS10','DGS30','DFF','DFEDTARU','DFEDTARL','DEXTAUS','SOFR','DTB3','WALCL']
    fred=[]
    for s in series:
        x=pd.read_csv(DATA/f'fred_{s}.csv',parse_dates=['date']).set_index('date')
        x[s]=pd.to_numeric(x[s],errors='coerce');fred.append(x[[s]])
    f=pd.concat(fred,axis=1).sort_index()
    f.to_csv(DATA/'fred_combined.csv')
    px={s:prices(s) for s in ['TSM','2330.TW','SPY','SOXX','IEF','NVDA','ASML','ZN=F']}
    d=px['TSM'].copy()
    for s in ['SPY','SOXX','IEF','NVDA','ASML','ZN=F']:
        code=s.replace('=','_')
        d[f'r_{code}']=px[s]['ret'];d[f'close_{code}']=px[s]['close']
    d=d.join(f.reindex(d.index))
    # Rate observations are never forward-filled before taking changes.
    for s in ['DGS2','DGS5','DGS10','DGS30']:
        d['dy_'+s]=100*d[s].diff()
    d['fx_ret']=100*np.log(d.DEXTAUS/d.DEXTAUS.shift())
    d['fx_reference']=f.DEXTAUS.ffill().reindex(d.index)
    d['fx_reference_ret']=100*np.log(d.fx_reference/d.fx_reference.shift())
    d['ret_ntd']=d['ret']+d.fx_reference_ret
    d['rel_spy']=d.ret-d.r_SPY;d['rel_soxx']=d.ret-d.r_SOXX
    d['fed_lag']=d.DFEDTARU.shift();d['yield_lag']=d.DGS10.shift()
    d['ret_lag']=d.ret.shift();d['trend']=(d.index.year-2010)+(d.index.dayofyear-1)/365.25
    # Rolling market model, estimation observations [-250,-21], no future prices.
    d['ar_market']=np.nan
    for i in range(120,len(d)):
        train=d.iloc[max(0,i-250):max(0,i-20)][['ret','r_SPY']].dropna()
        if len(train)>=100 and pd.notna(d.iloc[i].r_SPY):
            coef=np.linalg.lstsq(np.column_stack([np.ones(len(train)),train.r_SPY]),train.ret,rcond=None)[0]
            d.loc[d.index[i],'ar_market']=d.iloc[i].ret-coef[0]-coef[1]*d.iloc[i].r_SPY
    tw=px['2330.TW']
    next_idx=tw.index.searchsorted(d.index,side='right')
    next_dates=[tw.index[i] if i<len(tw) else pd.NaT for i in next_idx]
    d['tw_next_date']=next_dates
    d['tw_next_ret']=[tw.loc[t,'ret'] if pd.notna(t) else np.nan for t in next_dates]
    d['tw_next_gap']=[tw.loc[t,'overnight'] if pd.notna(t) else np.nan for t in next_dates]
    d['tw_next_dividend']=[tw.loc[t,'dividend'] if pd.notna(t) else np.nan for t in next_dates]
    # Same calendar day TW close is earlier than NY close; label as a cross-time price ratio.
    tw_prev=tw[['close']].reindex(d.index,method='ffill')['close']
    d['tw_reference_close']=tw_prev
    ref_dates=pd.Series(tw.index,index=tw.index).reindex(d.index,method='ffill')
    d['tw_reference_date']=ref_dates
    d['tw_reference_age_days']=(d.index.to_series()-ref_dates).dt.days
    d['cross_time_ratio_pct']=100*(d.close*d.DEXTAUS/(5*tw_prev)-1)
    d['log_price_ratio']=np.log(d.close*d.DEXTAUS/(5*tw_prev))
    d.to_csv(DATA/'daily_panel.csv')

    raw=pd.read_csv(DATA/'treasury_all_auctions.csv',low_memory=False)
    a=raw.loc[raw.securityType.isin(['Note','Bond'])&(raw.inflationProtected=='No')&(raw.floatingRate=='No')].copy()
    a['date']=pd.to_datetime(a.competitiveAuctionCloseDate)
    a['remaining_years']=(pd.to_datetime(a.maturityDate)-pd.to_datetime(a.issueDate)).dt.days/365.25
    tenors=[2,3,5,7,10,20,30]
    a['tenor']=a.remaining_years.map(lambda v:min(tenors,key=lambda t:abs(t-v)))
    a['original_tenor']=a.originalSecurityTerm.str.extract(r'(\d+)')[0].astype(int)
    a['tenor_field_difference']=(a.tenor!=a.original_tenor)
    cols={'highYield':'high_yield','medianYield':'median_yield','bidToCoverRatio':'btc',
          'offeringAmount':'offering','primaryDealersCompetitiveParAwarded':'dealer',
          'directBiddersCompetitiveParAwarded':'direct','indirectBiddersCompetitiveParAwarded':'indirect',
          'subtotalCompetitiveParAwardedInsideOfOfferingAmount':'comp_accepted',
          'subtotalCompetitiveParRecognizedInsideOfOfferingAmount':'comp_tendered',
          'subtotalNoncompetitiveParAwardedInsideOfOfferingAmount':'noncomp_accepted'}
    a.rename(columns=cols,inplace=True)
    for c in cols.values():a[c]=pd.to_numeric(a[c],errors='coerce')
    # Operational contingency test auctions are not regular funding events.
    excluded_tests=a.loc[a.offering<1e9].copy()
    excluded_tests.to_csv(OUT/'excluded_small_value_tests.csv',index=False)
    a=a.loc[a.offering>=1e9].copy()
    a['public_accepted']=a.comp_accepted+a.noncomp_accepted
    a['public_tendered']=a.comp_tendered+a.noncomp_accepted
    a['btc_recomputed']=a.public_tendered/a.public_accepted
    a['btc_rounding_error']=a.btc-a.btc_recomputed
    for c in ['dealer','direct','indirect']:a[c+'_share']=100*a[c]/a.comp_accepted
    a['high_median_bp']=100*(a.high_yield-a.median_yield)
    a['offer_bn']=a.offering/1e9;a['log_offer']=np.log(a.offer_bn)
    a['reopen']=(a.reopening=='Yes').astype(int)
    a=a.sort_values(['tenor','date'])
    for var in ['btc','high_median_bp','dealer_share','indirect_share']:
        grouped=a.groupby('tenor')[var]
        mu=grouped.transform(lambda x:x.shift().rolling(24,min_periods=12).mean())
        sd=grouped.transform(lambda x:x.shift().rolling(24,min_periods=12).std())
        a[var+'_z']=(a[var]-mu)/sd
    a=a.merge(d.reset_index(),on='date',how='left',validate='many_to_one')
    a['interaction']=a.btc_z*a.fed_lag
    a['auction_close_time']=a.competitiveAuctionCloseTime
    a=a.sort_values(['date','tenor']).reset_index(drop=True)

    mps=pd.read_excel(ROOT/'raw/mps.xlsx',sheet_name='FOMC (update 2023)')
    mps.rename(columns={'Date':'date'},inplace=True)
    mps=mps.loc[(mps.date>='2010-01-01')&(mps.date<='2025-12-31')].copy()
    mps['mps_z']=(mps.MPS_ORTH-mps.MPS_ORTH.mean())/mps.MPS_ORTH.std()
    fm_dates=set(mps.date)
    fp=ROOT/'raw/ref_fomc_calendar.html'
    if fp.exists():
        txt=fp.read_text(errors='replace')
        for s in re.findall(r'monetary(20\d{6})[a-z]\.htm',txt):
            z=pd.to_datetime(s,format='%Y%m%d',errors='coerce')
            if pd.notna(z) and z<=pd.Timestamp('2025-12-31') and z>=pd.Timestamp('2010-01-01'):fm_dates.add(z)
    a['fomc_day']=a.date.isin(fm_dates)
    calfile=DATA/'tsmc_event_calendar.csv'
    if calfile.exists():
        cal=pd.read_csv(calfile,parse_dates=['date'])
        event_dates=set(cal.loc[(cal.date>='2014-01-01')&(cal.date<='2025-12-31'),'date'])
        a['tsmc_event_day']=a.date.isin(event_dates)
    else:a['tsmc_event_day']=False
    a.to_csv(DATA/'auction_event_panel.csv',index=False)
    mps=mps.merge(d.reset_index(),on='date',how='left',validate='many_to_one').sort_values('date')
    mps.to_csv(DATA/'fomc_event_panel.csv',index=False)

    main=a[a.tenor==10].copy()
    pred=['btc_z','fed_lag','interaction','log_offer','yield_lag','reopen','trend']
    models={}
    for name,y in [('yield','dy_DGS10'),('tsm','ret'),('market_adjusted','rel_spy'),('taiwan_gap','tw_next_gap')]:
        models[name]=fit(main,y,pred)
    rows=[]
    for name,res in models.items():
        for term in ['btc_z','interaction']:
            rows.append({'model':name,'term':term,'coefficient':res['coefficients'][term],
                         'se':res['se'][term],'lo':res['lo'][term],'hi':res['hi'][term],
                         'p':res['p'][term],'n':res['n'],'r2':res['r2']})
    adj=holm([r['p'] for r in rows])
    for r,p in zip(rows,adj):r['p_holm']=p
    pd.DataFrame(rows).to_csv(OUT/'primary_regressions.csv',index=False)
    robust=[]
    variants=[('baseline',main,3,'HAC'),('HAC6',main,6,'HAC'),('HC3',main,0,'HC3'),
              ('exclude_2020',main[main.date.dt.year!=2020],3,'HAC'),
              ('exclude_FOMC',main[~main.fomc_day],3,'HAC'),
              ('exclude_company_events_2014plus',main[(main.date>='2014-01-01')&~main.tsmc_event_day],3,'HAC'),
              ('first_half',main[main.date<'2018-01-01'],3,'HAC'),
              ('second_half',main[main.date>='2018-01-01'],3,'HAC')]
    win=main.copy()
    win['ret']=win.ret.clip(win.ret.quantile(.01),win.ret.quantile(.99))
    variants.append(('winsor_1pct',win,3,'HAC'))
    for label,frame,lag,cov in variants:
        res=fit(frame,'ret',pred,lag,cov)
        for t in ['btc_z','interaction']:
            robust.append({'variant':label,'term':t,'coefficient':res['coefficients'][t],
                           'lo':res['lo'][t],'hi':res['hi'][t],'p':res['p'][t],'n':res['n']})
    for tenor in [2,5,30]:
        frame=a[a.tenor==tenor].copy();res=fit(frame,'ret',pred)
        for t in ['btc_z','interaction']:
            robust.append({'variant':f'tenor_{tenor}','term':t,'coefficient':res['coefficients'][t],
                           'lo':res['lo'][t],'hi':res['hi'][t],'p':res['p'][t],'n':res['n']})
    pd.DataFrame(robust).to_csv(OUT/'robustness.csv',index=False)
    alternative=[]
    for v in ['high_median_bp_z','dealer_share_z','indirect_share_z']:
        af=main.copy();af['indicator']=af[v];af['interaction_alt']=af[v]*af.fed_lag
        xr=['indicator','fed_lag','interaction_alt','log_offer','yield_lag','reopen','trend']
        for name,y in [('yield','dy_DGS10'),('tsm','ret')]:
            res=fit(af,y,xr)
            alternative.append({'variable':v,'outcome':name,'n':res['n'],
                                'beta':res['coefficients']['indicator'],'lo':res['lo']['indicator'],
                                'hi':res['hi']['indicator'],'p':res['p']['indicator']})
    pd.DataFrame(alternative).to_csv(OUT/'alternative_indicators.csv',index=False)
    mpsmodels={y:fit(mps,y,['mps_z'],lag=3) for y in ['ret','rel_spy','dy_DGS10']}
    # Event profiles; event [-3,+3] dates are US trading sessions.
    erows=[]
    for _,ev in main.dropna(subset=['btc_z']).iterrows():
        if ev.date not in d.index:continue
        pos=d.index.get_loc(ev.date)
        if pos<3 or pos+3>=len(d):continue
        for h in range(-3,4):
            erows.append({'event_date':ev.date,'h':h,'group':'above_recent_mean' if ev.btc_z>=0 else 'below_recent_mean',
                          'rel_spy':d.iloc[pos+h].rel_spy,'ret':d.iloc[pos+h].ret,
                          'yield_change':d.iloc[pos+h].dy_DGS10})
    event=pd.DataFrame(erows);event.to_csv(OUT/'event_paths_long.csv',index=False)
    groupstats=[]
    for group,g in main.dropna(subset=['btc_z']).groupby(main.btc_z.ge(0).map({True:'above_recent_mean',False:'below_recent_mean'})):
        for col in ['ret','rel_spy','dy_DGS10','tw_next_gap']:
            z=g[col].dropna();se=z.std()/np.sqrt(len(z));crit=stats.t.ppf(.975,len(z)-1)
            groupstats.append({'group':group,'variable':col,'n':len(z),'mean':z.mean(),'lo':z.mean()-crit*se,'hi':z.mean()+crit*se})
    pd.DataFrame(groupstats).to_csv(OUT/'event_group_stats.csv',index=False)
    annual=d.groupby(d.index.year).agg({'DFF':'mean','DGS2':'mean','DGS10':'mean','DEXTAUS':'mean','ret':'sum','r_SPY':'sum','r_SOXX':'sum','fx_ret':'sum','cross_time_ratio_pct':'median'})
    for s in ['DFF','DGS2','DGS10','DEXTAUS']:
        annual[s]=f[s].groupby(f.index.year).mean()
    # Portfolio translation uses last available FX marks on bank holidays;
    # regression FX changes above remain pairwise-observed and unfilled.
    annual['fx_ret']=d.fx_reference_ret.groupby(d.index.year).sum()
    for col in ['ret','r_SPY','r_SOXX','fx_ret']:
        annual[col+'_simple_pct']=100*np.expm1(annual[col]/100)
    annual['tsm_vol_ann']=d.ret.groupby(d.index.year).std()*np.sqrt(252)
    annual['tsm_mdd_pct']=d.adj_close.groupby(d.index.year).apply(lambda s:100*(s/s.cummax()-1).min())
    annual.to_csv(OUT/'annual_market_statistics.csv')
    auctionstats=a.groupby('tenor').agg(n=('date','size'),btc_mean=('btc','mean'),btc_std=('btc','std'),
              high_yield_mean=('high_yield','mean'),high_median_bp_mean=('high_median_bp','mean'),
              dealer_pct=('dealer_share','mean'),direct_pct=('direct_share','mean'),indirect_pct=('indirect_share','mean'),
              total_offering_usd_trillion=('offering',lambda s:s.sum()/1e12))
    auctionstats.to_csv(OUT/'auction_tenor_statistics.csv')
    yearauction=a.groupby(a.date.dt.year).agg(n=('date','size'),offering_trillion=('offering',lambda s:s.sum()/1e12),
                btc=('btc','mean'),dealer=('dealer_share','mean'),indirect=('indirect_share','mean'))
    yearauction.to_csv(OUT/'annual_auction_statistics.csv')
    corr=d[['ret','r_SPY','r_SOXX','r_IEF','dy_DGS10','fx_ret']].corr()
    corr.to_csv(OUT/'daily_correlations.csv')
    cases=main.loc[main.date.isin(pd.to_datetime(['2020-03-11','2022-03-09','2023-11-08','2024-09-11','2025-04-09']))]
    cases.to_csv(OUT/'selected_case_auctions.csv',index=False)
    # Recompute a reported 2025 month against the primary exchange.
    check=json.loads((ROOT/'raw/twse_202512.json').read_text())
    checks=[]
    for row in check['data']:
        y,m,dd=map(int,row[0].split('/'));day=pd.Timestamp(y+1911,m,dd)
        close=float(row[6].replace(',',''));other=tw.loc[day,'close']
        checks.append({'date':day,'TWSE_close':close,'Yahoo_close':other,'abs_error':abs(close-other)})
    pd.DataFrame(checks).to_csv(OUT/'price_source_crosscheck.csv',index=False)
    # Textbook numerical demonstrations, explicitly hypothetical inputs.
    base=.04519;bp=bond_price(base); h=1e-5
    deriv=(bond_price(base+h)-bond_price(base-h))/(2*h)
    second=(bond_price(base+h)-2*bp+bond_price(base-h))/h**2
    duration=-deriv/bp;convexity=second/bp
    theory={'bond_base_yield':base,'coupon':.045,'years':10,'face':100,'price':bp,
            'modified_duration':duration,'convexity':convexity,'dv01_per100':duration*bp*.0001,
            'price_yield_up_100bp':bond_price(base+.01),'duration_only_pct':-duration*.01*100,
            'duration_convexity_pct':(-duration*.01+.5*convexity*.01**2)*100,
            'bill_face':10000,'bill_days':91,'bill_discount_rate':.05,
            'bill_price':10000*(1-.05*91/360),
            'fx_spot_assumed':32,'fx_forward_assumed':32*(1+.02*.5)/(1+.05*.5)}
    theory['bill_investment_yield_365']=(10000/theory['bill_price']-1)*365/91
    monthly=d[['DFF']].copy()
    ff=f['DFF'].dropna().resample('MS').agg(['mean','count'])
    ff['computed_final_index']=100-ff['mean'];ff.to_csv(OUT/'fed_futures_settlement_reconstruction.csv')
    q=a.loc[a.tenor==10,['date','tenor_field_difference','remaining_years','originalSecurityTerm','securityTerm']]
    unexpected=q.groupby(q.date.dt.to_period('M')).size();extra_months=[str(x) for x in unexpected[unexpected>1].index]
    summary={'raw_auction_rows':len(raw),'nominal_auction_rows':len(a),'main_10y_events':len(main),
         'small_value_tests_excluded':len(excluded_tests),
         'main_dates':[main.date.min(),main.date.max()],
         'price_rows':{s:len(x) for s,x in px.items()},'fred_nonmissing':{s:int(f[s].notna().sum()) for s in series},
         'main_regressions':models,'primary_regression_rows':rows,'mps_regressions':mpsmodels,
         'mps_events':len(mps),'mps_range':[mps.date.min(),mps.date.max()],
         'btc_reconstruction_max_error':float(a.btc_rounding_error.abs().max()),
         'share_sum_max_error':float((a[['dealer_share','direct_share','indirect_share']].sum(axis=1)-100).abs().max()),
         'tenor_reclassified_rows':int(a.tenor_field_difference.sum()),'extra_10y_months':extra_months,
         'twse_checks':len(checks),'twse_max_error':max(x['abs_error'] for x in checks),
         'main_fomc_overlap':int(main.fomc_day.sum()),'known_company_events':int(main.tsmc_event_day.sum()),
         'theory':theory,'retrieved_utc':pd.Timestamp.now(tz='UTC').isoformat()}
    (OUT/'summary.json').write_text(json.dumps(clean_json(summary),ensure_ascii=False,indent=2))
    print(json.dumps(clean_json({k:v for k,v in summary.items() if k not in ['main_regressions','mps_regressions','primary_regression_rows']}),ensure_ascii=False,indent=2))
    print(pd.DataFrame(rows).to_string(index=False))
    print('AUCTION STATS\n',auctionstats.to_string())
    print('ANNUAL\n',annual[['DFF','DGS10','ret_simple_pct','fx_ret_simple_pct']].tail(7).to_string())
    return summary

if __name__=='__main__':main()
