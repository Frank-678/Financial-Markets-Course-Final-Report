"""Follow-up comparisons motivated by the first exploratory battery.

Every tested specification is retained. H/A comparisons use the same issuer,
target dates and previous US session; they measure market associations, not an
identified treatment effect. FOMC estimates use event-window futures prices.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy import stats
import analyze_extension as a

R = Path(__file__).resolve().parent
OUT=R/'outputs'

def market_pairs():
    p=pd.read_csv(R/'data'/'asian_open_panel.csv',parse_dates=['date','last_US_date'])
    h=p[p.company.eq('SMIC_H')]; c=p[p.company.eq('SMIC_A')]
    z=h.merge(c,on='date',suffixes=('_H','_A'),validate='one_to_one')
    # Avoid comparing different information windows across market-specific holidays.
    z=z[(z.us_sessions_H==1)&(z.us_sessions_A==1)&(z.last_US_date_H==z.last_US_date_A)].copy()
    for name in ['r_SPY','industry','yield10','G','last_US_date']:
        if name!='last_US_date':assert np.allclose(z[name+'_H'],z[name+'_A'],equal_nan=True)
        z[name]=z[name+'_H']
    z['gap_difference']=z.gap_H-z.gap_A
    z['previous_difference']=z.previous_ret_H-z.previous_ret_A
    z['market_difference']=z.market_gap_H-z.market_gap_A
    z['post2022']=z.date.ge('2022-10-10').astype(int)
    z['sector_post2022']=z.industry*z.post2022
    z['spy_post2022']=z.r_SPY*z.post2022
    z['after2023']=z.date.ge('2023-01-01').astype(int)
    z['sector_after2023']=z.industry*z.after2023
    z['market_sector']=z.industry
    for label,xs in {
      'pair_total':['r_SPY','industry'],
      'pair_previous':['r_SPY','industry','previous_ret_H','previous_ret_A','CNY_FX_A'],
      'pair_local_market':['r_SPY','industry','previous_ret_H','previous_ret_A','CNY_FX_A','market_gap_H','market_gap_A'],
      'pair_post2022':['r_SPY','industry','previous_ret_H','previous_ret_A','CNY_FX_A','post2022','sector_post2022','spy_post2022'],
      'pair_after2023':['r_SPY','industry','previous_ret_H','previous_ret_A','CNY_FX_A','after2023','sector_after2023']
    }.items():a.record('paired_issuer',label,z,'gap_difference',xs,lag=5,save_predictions=label=='pair_previous')
    common=z.dropna(subset=['gap_H','gap_A','previous_ret_H','previous_ret_A','CNY_FX_A','industry','r_SPY'])
    for side in ['H','A']:
        a.record('paired_levels','SMIC_'+side+'_same_dates',common,'gap_'+side,
                 ['r_SPY','industry','previous_ret_H','previous_ret_A','CNY_FX_A'],lag=5)
    z.to_csv(R/'data'/'SMIC_paired_panel.csv',index=False)
    # Balanced one-US-session comparison, first date set by the latest included IPO.
    one=p[p.us_sessions.eq(1)].dropna(subset=['gap','r_SPY','industry','previous_ret'])
    dates=one.groupby('date').company.nunique()
    dates=dates[dates.eq(8)].index
    balanced=one[one.date.isin(dates)]
    for name,sub in balanced.groupby('company'):
        a.record('balanced_companies',name,sub,'gap',['r_SPY','industry','previous_ret'],lag=5)
    balanced.to_csv(R/'data'/'asian_balanced_panel.csv',index=False)

def intraday_TSM():
    d=pd.read_csv(R/'data'/'extended_daily.csv',parse_dates=['date'])
    t=a.load_prices('TSM')
    t['TSM_intraday']=100*np.log(t.close/t.open)
    # Retains an explicit dividend flag for the US raw-price overnight return.
    t['TSM_overnight']=100*np.log(t.open/t.close.shift())
    us=d[['date','ret','r_SPY','industry','fx_reference_ret']].merge(
        t[['date','TSM_intraday','TSM_overnight','dividend']],on='date',validate='one_to_one')
    tw=a.load_prices('2330.TW')
    ix=np.searchsorted(tw.date.to_numpy(),us.date.to_numpy(),side='right')
    keep=ix<len(tw)
    us=us[keep].copy();us['target_date']=tw.date.to_numpy()[ix[keep]]
    ag=us.groupby('target_date')[['TSM_intraday','TSM_overnight','r_SPY','industry','fx_reference_ret']].sum(min_count=1)
    ag['US_dividend']=us.groupby('target_date').dividend.sum()
    ag['us_sessions']=us.groupby('target_date').size()
    g=tw[['date','gap','previous_ret','dividend']].merge(ag,left_on='date',right_index=True,validate='one_to_one')
    g=g[(g.date>='2014-01-01')&g.dividend.eq(0)&g.US_dividend.eq(0)]
    common=g.dropna(subset=['gap','TSM_intraday','TSM_overnight','r_SPY','industry','fx_reference_ret','previous_ret'])
    for label,xs in {
       'intraday_only':['TSM_intraday'],
       'intraday_previous':['TSM_intraday','previous_ret'],
       'intraday_overnight':['TSM_intraday','TSM_overnight','previous_ret'],
       'intraday_full':['TSM_intraday','TSM_overnight','previous_ret','r_SPY','industry','fx_reference_ret'],
       'intraday_full_without_FX':['TSM_intraday','TSM_overnight','previous_ret','r_SPY','industry']
    }.items():a.record('TSMC_intraday',label,common,'gap',xs,lag=5,save_predictions=label=='intraday_full')
    one=common[common.us_sessions.eq(1)]
    a.record('TSMC_intraday','intraday_full_one_US_session',one,'gap',
             ['TSM_intraday','TSM_overnight','previous_ret','r_SPY','industry','fx_reference_ret'],lag=5)
    common.to_csv(R/'data'/'TSMC_intraday_panel.csv',index=False)

def policy_asian():
    us=pd.read_csv(R/'data'/'policy_event_panel.csv',parse_dates=['date']).rename(columns={'date':'US_event_date'})
    p=pd.read_csv(R/'data'/'asian_open_panel.csv',parse_dates=['date','last_US_date'])
    # Exactly one US session per target, no duplicate Asian target on multi-day holidays.
    p=p[p.us_sessions.eq(1)]
    p=p.merge(us[['US_event_date','surprise10']],left_on='last_US_date',right_on='US_event_date',validate='many_to_one')
    p['surprise_G']=p.surprise10*p.G
    for name,sub in p.groupby('company'):
        if len(sub)>=35:
            a.record('policy_asian',name,sub,'gap',['surprise10'],lag=1)
    p.to_csv(R/'data'/'policy_asian_panel.csv',index=False)

def partial_contributions():
    d=pd.read_csv(R/'data'/'extended_daily.csv',parse_dates=['date'])
    xs=['r_SPY','industry','yield10','fx_ret']
    d=d[d.date.ge('2014-01-01')].dropna(subset=xs+['ret','G'])
    f=a.ols(d,'ret',xs)
    rows=[]
    for x in xs:
        z=a.ols(d,'ret',[s for s in xs if s!=x])
        rows.append(dict(variable=x,n=f['n'],full_r2=f['r2'],reduced_r2=z['r2'],
                         incremental_r2=f['r2']-z['r2'],
                         partial_r2=(f['r2']-z['r2'])/(1-z['r2']),
                         standardized_beta=f['beta'][1+xs.index(x)]*d[x].std()/d.ret.std()))
    pd.DataFrame(rows).to_csv(OUT/'partial_contributions.csv',index=False)

def main():
    market_pairs();intraday_TSM();policy_asian();partial_contributions()
    c=pd.DataFrame(a.COEFS)
    c['BH_p']=np.nan;c['Holm_p']=np.nan
    for fam,ii in c[c.term.ne('const')].groupby('family').groups.items():
        c.loc[ii,'BH_p']=a.adjust(c.loc[ii,'p']);c.loc[ii,'Holm_p']=a.adjust(c.loc[ii,'p'],'Holm')
    c.to_csv(OUT/'comparison_coefficients.csv',index=False)
    pd.DataFrame(a.MODELS).to_csv(OUT/'comparison_models.csv',index=False)
    print(pd.DataFrame(a.MODELS)[['family','model','n','r2','test_oos_r2']].to_string(index=False))
    print(c[c.term.isin(['industry','surprise10','sector_post2022','sector_after2023','TSM_intraday','TSM_overnight'])&~c.family.str.endswith('_train')][['family','model','term','n','beta','low','high','p','BH_p']].to_string(index=False))

if __name__=='__main__':main()
