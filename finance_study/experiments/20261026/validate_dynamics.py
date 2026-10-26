#!/usr/bin/env python3
"""Independent checks for the added mathematics and empirical probabilities."""
from pathlib import Path
import json
import math
import re
import numpy as np
import pandas as pd
import statsmodels.api as sm
from PIL import Image

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'outputs'


def main():
    checks=[]
    def check(name,condition):
        assert condition,name
        checks.append({'check':name,'status':'passed'})
    def close(name,a,b,tol=1e-8):
        check(name,bool(np.allclose(a,b,atol=tol,rtol=tol,equal_nan=True)))
    d=pd.read_csv(OUT/'monthly_dynamics.csv')
    raw=pd.read_csv(OUT/'monthly_combined_observations.csv')
    close('level_units',d.revenue_billion_ntd,raw.revenue_ntd_million/1000)
    for n in range(1,4):
        values=raw.revenue_ntd_million.to_numpy()/1000
        direct=np.array([sum((-1)**k*math.comb(n,k)*values[t-k]
                            for k in range(n+1)) for t in range(n,len(values))])
        close('binomial_time_difference_'+str(n),d['revenue_d'+str(n)].iloc[n:],direct)
        check('noise_amplification_'+str(n),sum(math.comb(n,k)**2 for k in range(n+1))==math.comb(2*n,n))
    close('latest_three_differences',d[['revenue_d1','revenue_d2','revenue_d3']].iloc[-1],
          [-2.949,-50.175,-72.501])
    params=json.loads((OUT/'dynamic_parameters.json').read_text())
    path=pd.read_csv(OUT/'ar1_dynamic_path.csv')
    growth=np.log(raw.revenue_ntd_million).diff(12).dropna().to_numpy()
    ar=sm.OLS(growth[1:],sm.add_constant(growth[:-1])).fit(
        cov_type='HAC',cov_kwds={'maxlags':12,'use_correction':True},use_t=True)
    coef=pd.read_csv(OUT/'ar1_parameter_uncertainty.csv')
    close('independent_AR1_parameters',coef.beta,ar.params)
    close('independent_AR1_HAC_standard_errors',coef.se,ar.bse)
    values=[growth[-1]]
    for _ in range(15):values.append(float(ar.params[0]+ar.params[1]*values[-1]))
    close('closed_form_equals_recursion',path.log_yoy_path,values[:13])
    for n in range(1,4):
        close('forward_difference_identity_'+str(n),path['forward_d'+str(n)],np.diff(values,n=n)[:13])
    close('half_life',params['phi']**params['half_life_months'],.5)
    for x in [.5,1.,2.]:
        close('exact_valuation_change_'+str(x),(5/(.06-.01*x)-5/.06)/(5/.06),x/(6-x))
    check('theory_first_three_scaled_derivatives',all(abs(
        math.factorial(n)*5*.01**n/.06**(n+1)-v)<.0001
        for n,v in [(1,13.8889),(2,4.6296),(3,2.3148)]))

    r=pd.read_csv(OUT/'revenue_event_inputs.csv').dropna(subset=['ret','r_SPY','industry','u','prior_yield'])
    fit=sm.OLS(r.ret,sm.add_constant(r[['r_SPY','industry','u','u2','u3']])).fit(
        cov_type='HAC',cov_kwds={'maxlags':3,'use_correction':True},use_t=True)
    derivatives=pd.read_csv(OUT/'response_derivatives.csv')
    polynomial=np.polynomial.Polynomial([fit.params.const,fit.params.u,fit.params.u2,fit.params.u3])
    for n in range(1,4):
        z=derivatives[derivatives.order.eq(n)]
        close('polynomial_derivative_'+str(n),z.value,polynomial.deriv(n)(z.u))
    for n,contrast in [(1,[0,0,0,1,0,0]),(2,[0,0,0,0,2,0]),(3,[0,0,0,0,0,6])]:
        result=fit.t_test(contrast)
        row=derivatives[(derivatives.order==n)&derivatives.u.eq(0)].iloc[0]
        close('independent_derivative_CI_'+str(n),[row.low,row.high],result.conf_int()[0])

    scenarios=pd.read_csv(OUT/'forecast_empirical_scenarios.csv',parse_dates=['target_month','historical_origin','historical_target','information_cutoff'])
    future=pd.read_csv(OUT/'future_revenue_forecasts.csv',parse_dates=['date'])
    back=pd.read_csv(OUT/'monthly_backtest_predictions.csv',parse_dates=['date','origin'])
    for h in [1,2,3]:
        z=scenarios[scenarios.horizon.eq(h)]
        known=back[(back.model=='GrowthAR1')&(back.horizon==h)&back.date.le('2026-09-01')].tail(60)
        pp=future[future.selected&future.horizon.eq(h)].iloc[0].median_million_ntd/1000
        close('scenario_reconstruction_'+str(h),z.revenue_billion_ntd,pp*(known.actual/known.prediction))
        close('probability_weights_sum_'+str(h),z.weight.sum(),1.)
        check('scenario_times_'+str(h),bool((z.historical_target<=z.information_cutoff).all() and
                 (z.historical_origin<z.historical_target).all() and
                 (z.information_cutoff<z.target_month).all()))
        bins=pd.read_csv(OUT/'forecast_probability_table.csv')
        bins=bins[bins.horizon.eq(h)]
        edges=[0,350,450,550,np.inf]
        counts=[int(((z.revenue_billion_ntd>=lo)&(z.revenue_billion_ntd<hi)).sum())
                for lo,hi in zip(edges[:-1],edges[1:])]
        close('distribution_bin_counts_'+str(h),bins['count'],counts)
        close('distribution_probability_sum_'+str(h),bins.model_probability.sum(),1.)
    cover=pd.read_csv(OUT/'empirical_distribution_backtest.csv',parse_dates=['date','origin','latest_error_target'])
    check('coverage_uses_only_known_errors',bool((cover.latest_error_target<=cover.origin).all() and (cover.origin<cover.date).all()))
    check('coverage_calculation',bool((cover.covered==((cover.actual>=cover.low)&(cover.actual<=cover.high))).all()))
    # Reconstruct every historical quantile from input predictions independently.
    for row in cover.itertuples():
        known=back[(back.model=='GrowthAR1')&(back.horizon==row.horizon)&back.date.le(row.origin)].tail(60)
        pred=back[(back.model=='GrowthAR1')&(back.horizon==row.horizon)&back.date.eq(row.date)].iloc[0].prediction
        values=np.sort(pred*(known.actual/known.prediction).to_numpy())
        tail=.1 if row.level==80 else .025
        lower=values[max(0,math.ceil(len(values)*tail)-1)]
        upper=values[max(0,math.ceil(len(values)*(1-tail))-1)]
        assert np.allclose([row.low,row.high],[lower,upper],rtol=1e-9)
    check('all_empirical_backtest_quantiles',True)
    for f in sorted((ROOT/'figures').glob('1[5-8]*.png')):
        with Image.open(f) as im:im.verify()
    check('four_new_figure_files',len(list((ROOT/'figures').glob('1[5-8]*.png')))==4)
    for name in ['README.md','mathematical_dynamics.md']:
        text=(ROOT/name).read_text()
        check('no_hidden_control_characters_'+name,not any(ord(c)<32 and c not in '\n\t\r' for c in text))
        check('no_unexpanded_template_'+name,'@@' not in text and '§' not in text)
    result={'status':'passed','n_checks':len(checks),'checks':checks,
        'scope':'Independent finite differences, statsmodels derivative contrasts, AR1 recursion, exact empirical probabilities and historical quantiles. Mathematical rendering and visual checks are separate.'}
    (OUT/'dynamics_validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print('Dynamics validation:',len(checks),'checks passed')


if __name__=='__main__':main()
