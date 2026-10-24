"""Monthly revenue updates as a semiconductor-specific information variable.

These are mechanical reference surprises, not analyst-consensus surprises.
The day's return is an event association, not a forecast tradable before release.
"""
from pathlib import Path
import numpy as np
import pandas as pd
import analyze_extension as a

R=Path(__file__).resolve().parent

def main():
    g=pd.read_csv(R/'data'/'growth_releases.csv',parse_dates=['release_date','revenue_month']).sort_values('release_date')
    g=g.reset_index(drop=True)
    assert (g.release_date>g.revenue_month).all()
    g['acceleration10']=g.growth_yoy.diff()/10
    g['ar_forecast']=np.nan
    g['past_mean_forecast']=np.nan
    g['previous_growth']=g.growth_yoy.shift()
    for i in range(25,len(g)):
        # Fit AR(1) on the preceding 36 (at most) released observations only.
        z=g.iloc[max(1,i-36):i].dropna(subset=['growth_yoy','previous_growth'])
        X=np.column_stack([np.ones(len(z)),z.previous_growth])
        b=np.linalg.lstsq(X,z.growth_yoy.to_numpy(),rcond=None)[0]
        g.loc[i,'ar_forecast']=b[0]+b[1]*g.loc[i,'previous_growth']
        g.loc[i,'past_mean_forecast']=z.growth_yoy.mean()
    g['ar_innovation10']=(g.growth_yoy-g.ar_forecast)/10
    g['mean_innovation10']=(g.growth_yoy-g.past_mean_forecast)/10
    d=pd.read_csv(R/'data'/'extended_daily.csv',parse_dates=['date']).sort_values('date').reset_index(drop=True)
    pos=np.searchsorted(d.date.to_numpy(),g.release_date.to_numpy(),side='left')
    valid=pos<len(d)
    g=g[valid].copy();pos=pos[valid]
    g['date']=d.date.iloc[pos].to_numpy()
    g['release_to_US_trading_days']=(g.date-g.release_date).dt.days
    e=g.merge(d[['date','ret','r_SPY','industry','r_SOXX','r_NVDA','r_ASML','r_AMD','r_INTC','fx_ret']],
              on='date',validate='one_to_one')
    e['idiosyncratic']=np.nan
    for j in e.index:
        day=e.loc[j,'date']
        prior=d[d.date<day].tail(120).dropna(subset=['ret','r_SPY','industry'])
        if len(prior)<60:continue
        fit=a.ols(prior,'ret',['r_SPY','industry'],lag=5)
        e.loc[j,'idiosyncratic']=e.loc[j,'ret']-np.dot([1,e.loc[j,'r_SPY'],e.loc[j,'industry']],fit['beta'])
    for y in ['ret','r_SOXX','r_NVDA','r_ASML','r_AMD','r_INTC','idiosyncratic']:
        for x in ['acceleration10','ar_innovation10','mean_innovation10']:
            a.record('revenue_event_univariate',y+'_'+x,e,y,[x],lag=3)
        if y!='idiosyncratic':
            a.record('revenue_event_market_control',y+'_acceleration',e,y,
                     ['r_SPY','acceleration10'],lag=3)
    for x in ['acceleration10','ar_innovation10','mean_innovation10']:
        a.record('revenue_event_sector_control','TSM_'+x,e,'ret',
                 ['r_SPY','industry',x],lag=3)
    # Retain the conservative zero-gap calendar subset: no ambiguous release-to-session assignment.
    same=e[e.release_to_US_trading_days.eq(0)]
    a.record('revenue_event_same_day','TSM_same_day',same,'ret',
             ['r_SPY','industry','acceleration10'],lag=3)
    e.to_csv(R/'data'/'revenue_event_panel.csv',index=False)
    co=pd.DataFrame(a.COEFS);co['BH_p']=np.nan;co['Holm_p']=np.nan
    for fam,ii in co[co.term.ne('const')].groupby('family').groups.items():
        co.loc[ii,'BH_p']=a.adjust(co.loc[ii,'p']);co.loc[ii,'Holm_p']=a.adjust(co.loc[ii,'p'],'Holm')
    co.to_csv(R/'outputs'/'revenue_coefficients.csv',index=False)
    pd.DataFrame(a.MODELS).to_csv(R/'outputs'/'revenue_models.csv',index=False)
    print(co[co.term.isin(['acceleration10','ar_innovation10','mean_innovation10'])&~co.family.str.endswith('_train')][['family','model','n','beta','low','high','p','BH_p']].round(6).to_string(index=False))

if __name__=='__main__':main()
