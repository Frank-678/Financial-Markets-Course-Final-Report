#!/usr/bin/env python3
"""Follow-up diagnostics of the selected revenue/rate-state interaction.

These checks were specified after observing the initial 13-test battery.
They are sensitivity diagnostics, not a new independent confirmation sample.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy import stats
from run_experiments import ROOT, OUT, fit_hac, save, block_indices


def main():
    d=pd.read_csv(OUT/'revenue_event_inputs.csv',parse_dates=['date'])
    terms=['r_SPY','industry','u','yield_centered','u_yield']
    d=d.dropna(subset=['ret']+terms).copy()
    results=[]

    def record(label,z,xs=terms,lag=3,hc3=False):
        f=fit_hac(z,'ret',xs,lag)
        if hc3:
            X=f['X'];bread=np.linalg.pinv(X.T@X)
            hat=np.sum((X@bread)*X,axis=1)
            score=X*(f['residual']/(1-hat))[:,None]
            cov=bread@(score.T@score)@bread
            j=f['terms'].index('u_yield');se=np.sqrt(cov[j,j]);b=f['beta'][j]
            crit=stats.t.ppf(.975,len(z)-X.shape[1])
            row=dict(beta=b,se=se,low=b-crit*se,high=b+crit*se,p=2*stats.t.sf(abs(b/se),len(z)-X.shape[1]),n=len(z))
        else:row=f['table'].set_index('term').loc['u_yield'].to_dict()
        results.append(dict(specification=label,**row))
        return f

    f=record('baseline_HAC3',d)
    for year in sorted(d.date.dt.year.unique()):record('exclude_'+str(year),d[d.date.dt.year.ne(year)])
    record('exclude_3_largest_updates',d.drop(d.u.abs().nlargest(3).index))
    record('HC3',d,hc3=True)
    record('HAC0',d,lag=0);record('HAC6',d,lag=6)
    for year in sorted(d.date.dt.year.unique())[1:]:d['year_'+str(year)]=d.date.dt.year.eq(year).astype(float)
    record('year_fixed_effects',d,terms+[c for c in d if c.startswith('year_')])
    d['trend']=(d.date-d.date.min()).dt.days/365.25
    d['u_trend']=d.u*d.trend
    record('linear_time_trend_and_u_trend',d,terms+['trend','u_trend'])
    record('pre_2022_only',d[d.date<'2022-01-01'])
    record('2022_2025_only',d[d.date>='2022-01-01'])
    save('yield_state_sensitivity.csv',pd.DataFrame(results))
    marginal=[]
    for k in np.linspace(d.prior_yield.min(),d.prior_yield.max(),100):
        v=np.zeros(len(f['terms']));v[f['terms'].index('u')]=1;v[f['terms'].index('u_yield')]=k-3
        value=float(v@f['beta']);se=np.sqrt(v@f['cov']@v)
        crit=stats.t.ppf(.975,len(d)-len(v))
        marginal.append(dict(prior_yield=k,slope=value,low=value-crit*se,high=value+crit*se))
    save('yield_state_marginal_response.csv',pd.DataFrame(marginal))
    (OUT/'followup_scope.json').write_text(json.dumps({'selected_after_initial_results':True,
       'purpose':'sensitivity; no independent confirmation','main_13_tests_unchanged':True},indent=2)+'\n')
    print(pd.DataFrame(results).to_string(index=False))


if __name__=='__main__':main()
