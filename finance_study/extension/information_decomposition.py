"""Separate announcement updates, price comovement, and conditional projections."""
from pathlib import Path
import numpy as np
import pandas as pd
import analyze_extension as a

R=Path(__file__).resolve().parent

def main():
    rev=pd.read_csv(R/'data'/'revenue_event_panel.csv',parse_dates=['date'])
    cal=pd.read_csv(R.parent/'data'/'tsmc_event_calendar.csv',parse_dates=['date'])
    earn=cal[cal.title.str.contains('Results|Earnings',case=False,regex=True)].date.to_numpy()
    rev['near_earnings']=[np.any(np.abs((earn-np.datetime64(x)).astype('timedelta64[D]').astype(int))<=1) for x in rev.date]
    for y in ['ret','r_ASML','r_NVDA','r_AMD','r_INTC']:
        for x in ['acceleration10','ar_innovation10']:
            a.record('revenue_peer_sector',y+'_'+x,rev,y,['r_SPY','industry',x],lag=3)
    masks={'all':pd.Series(True,index=rev.index),'exclude2020':rev.date.dt.year.ne(2020),
           'exclude2025':rev.date.dt.year.ne(2025),'exclude_near_earnings':~rev.near_earnings,
           'exclude3_largest_updates':~rev.acceleration10.abs().rank(ascending=False,method='first').le(3)}
    for label,mask in masks.items():
        a.record('revenue_robustness',label,rev[mask],'ret',['r_SPY','industry','acceleration10'],lag=3)
    d=pd.read_csv(R/'data'/'extended_daily.csv',parse_dates=['date'])
    e=pd.read_csv(R/'data'/'policy_robust_panel.csv',parse_dates=['date'])
    e['industry']=e.r_SOXX-e.r_SPY
    z=e.dropna(subset=['ret','r_SPY','industry','fx_ret','path10','target25'])
    for label,xs in {'total_projection':['target25','path10'],
                     'market_conditioned':['target25','path10','r_SPY'],
                     'market_sector_conditioned':['target25','path10','r_SPY','industry'],
                     'market_sector_FX_conditioned':['target25','path10','r_SPY','industry','fx_ret']}.items():
        a.record('policy_projection_decomposition',label,z,'ret',xs,lag=1)
    for label,y in [('market','r_SPY'),('sector','industry'),('FX','fx_ret')]:
        a.record('policy_component_associations',label,z,y,['target25','path10'],lag=1)
    # Exact linear projection identity for a common sample, not causal mediation.
    total=a.ols(z,'ret',['target25','path10'],lag=1)
    full=a.ols(z,'ret',['target25','path10','r_SPY','industry','fx_ret'],lag=1)
    contributions=[]
    for i,y in enumerate(['r_SPY','industry','fx_ret']):
        response=a.ols(z,y,['target25','path10'],lag=1)['beta'][2]
        contributions.append(dict(component=y,component_path_beta=response,
                                  TSM_conditional_beta=full['beta'][3+i],
                                  projected_path_contribution=response*full['beta'][3+i]))
    tab=pd.DataFrame(contributions)
    assert np.isclose(tab.projected_path_contribution.sum()+full['beta'][2],total['beta'][2],atol=1e-9)
    tab['n']=len(z)
    tab.to_csv(R/'outputs'/'policy_projection_identity.csv',index=False)
    co=pd.DataFrame(a.COEFS);co['BH_p']=np.nan;co['Holm_p']=np.nan
    for fam,ii in co[co.term.ne('const')].groupby('family').groups.items():
        co.loc[ii,'BH_p']=a.adjust(co.loc[ii,'p']);co.loc[ii,'Holm_p']=a.adjust(co.loc[ii,'p'],'Holm')
    co.to_csv(R/'outputs'/'information_coefficients.csv',index=False)
    pd.DataFrame(a.MODELS).to_csv(R/'outputs'/'information_models.csv',index=False)
    print(co[~co.family.str.endswith('_train')&co.term.isin(['acceleration10','ar_innovation10','path10'])][['family','model','term','n','beta','low','high','p','BH_p']].round(6).to_string(index=False))
    print(tab.round(6).to_string(index=False))

if __name__=='__main__':main()
