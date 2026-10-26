#!/usr/bin/env python3
"""Independent numerical checks of the evidence used in the supplement."""
from pathlib import Path
import json
import hashlib
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.multitest import multipletests
from PIL import Image

ROOT=Path(__file__).resolve().parent;OUT=ROOT/'outputs';STUDY=ROOT.parents[1]


def main():
    checks=[]
    def record(name,condition,**details):
        assert condition,(name,details)
        checks.append({'check':name,'status':'passed',**details})
    def close(name,a,b,atol=1e-7):
        err=float(np.max(np.abs(np.asarray(a)-np.asarray(b))))
        record(name,err<atol,max_abs_error=err)
    coefficients=pd.read_csv(OUT/'event_coefficients.csv')
    revenue=pd.read_csv(OUT/'revenue_event_inputs.csv',parse_dates=['date'])
    policy=pd.read_csv(OUT/'policy_event_inputs.csv',parse_dates=['date'])
    raw=pd.read_csv(STUDY/'extension/data/TSMC_intraday_panel.csv',parse_dates=['date'])
    raw['past_vol20']=raw.gap.shift(1).rolling(20,min_periods=20).std()
    raw['vol_centered']=raw.past_vol20-raw.loc[raw.date<'2022-01-01','past_vol20'].median()
    raw['adr_vol']=raw.TSM_intraday*raw.vol_centered;raw['industry_vol']=raw.industry*raw.vol_centered
    fits={}
    for (family,outcome,model),co in coefficients.groupby(['family','outcome','model'],sort=False):
        terms=co.loc[co.term.ne('const'),'term'].to_list()
        if family=='revenue':d=revenue;y='ret' if outcome=='TSM' else 'r_ASML';lag=3
        elif family=='policy':d=policy;y='ret';lag=1
        else:d=raw;y='gap';lag=5
        d=d.dropna(subset=terms+[y]).sort_values('date')
        X=sm.add_constant(d[terms],has_constant='add')
        fit=sm.OLS(d[y],X).fit(cov_type='HAC',cov_kwds={'maxlags':lag,'use_correction':True},use_t=True)
        fits[(family,outcome,model)]=fit
        for col,values in [('beta',fit.params),('se',fit.bse),('p',fit.pvalues)]:
            close('statsmodels_'+family+'_'+outcome+'_'+model+'_'+col,co[col],values)
    tests=pd.read_csv(OUT/'hypothesis_tests.csv')
    for row in tests.itertuples():
        fit=fits[(row.family,row.outcome,row.model)]
        names=fit.model.exog_names
        if row.family=='revenue':terms={'quadratic':['u2'],'cubic':['u2','u3'],'asymmetric':['abs_u'],'yield_state':['u_yield']}[row.model]
        elif row.family=='policy':terms={'quadratic':['x2'],'cubic':['x2','x3'],'asymmetric':['abs_x'],'volatility_state':['x_vix']}[row.model]
        else:terms=['adr_vol','industry_vol']
        R=np.zeros((len(terms),len(names)))
        for j,t in enumerate(terms):R[j,names.index(t)]=1
        p=float(fit.wald_test(R,use_f=False,scalar=True).pvalue)
        close('wald_'+row.family+'_'+row.outcome+'_'+row.model,row.p,p)
    close('independent_BH_adjustment',tests.BH_q,multipletests(tests.p,method='fdr_bh')[1])

    preds=pd.read_csv(OUT/'daily_predictions.csv',parse_dates=['date','train_end'])
    features=['TSM_intraday','TSM_overnight','previous_ret','r_SPY','industry']
    for year in [2022,2023,2024,2025]:
        tr=raw[raw.date.dt.year<year];te=raw[raw.date.dt.year==year]
        X=np.column_stack([np.ones(len(tr)),tr[features]]);Y=tr.gap.to_numpy()
        Q,R=np.linalg.qr(X);b=np.linalg.solve(R,Q.T@Y)
        pp=np.column_stack([np.ones(len(te)),te[features]])@b
        saved=preds[(preds.model=='OLS')&preds.date.dt.year.eq(year)].sort_values('date')
        close('independent_QR_predictions_'+str(year),pp,saved.prediction)
    metrics=pd.read_csv(OUT/'daily_metrics.csv');base=raw.loc[raw.date<'2022-01-01','gap'].mean()
    for row in metrics[metrics.period.eq('2022-2025')].itertuples():
        p=preds[preds.model.eq(row.model)];err=p.actual-p.prediction
        close('daily_score_'+row.model,[row.rmse,row.mae,row.oos_r2],
              [np.sqrt(np.mean(err**2)),np.mean(abs(err)),1-np.sum(err**2)/np.sum((p.actual-base)**2)])
    record('prediction_dates_unique_per_model',not preds.duplicated(['model','date']).any())
    record('prediction_training_strictly_prior',bool((preds.train_end<preds.date).all()))

    obs=pd.read_csv(OUT/'monthly_combined_observations.csv',parse_dates=['date'])
    future=pd.read_csv(OUT/'future_revenue_forecasts.csv',parse_dates=['date'])
    growth=np.log(obs.revenue_ntd_million).diff(12).dropna().to_numpy()
    x,y=growth[:-1],growth[1:]
    phi=np.sum((x-x.mean())*(y-y.mean()))/np.sum((x-x.mean())**2);a=y.mean()-phi*x.mean()
    mu=a/(1-phi)
    independent=[]
    for row in future[future.selected].itertuples():
        projected_growth=mu+phi**row.horizon*(growth[-1]-mu)
        base_month=row.date-pd.DateOffset(years=1)
        base_value=obs.loc[obs.date.eq(base_month),'revenue_ntd_million'].iloc[0]
        independent.append(base_value*np.exp(projected_growth))
    close('monthly_closed_form_future',independent,future[future.selected].median_million_ntd,atol=1e-5)
    record('future_months_not_observed',future.date.min()>obs.date.max())
    record('source_total_2026',int(obs.loc[obs.date.dt.year.eq(2026),'revenue_ntd_million'].sum())==3898727)
    backtest=pd.read_csv(OUT/'monthly_backtest_predictions.csv',parse_dates=['date','origin'])
    record('monthly_information_precedes_target',bool((backtest.origin<backtest.date).all()))
    for row in backtest[backtest.model.eq('GrowthAR1')].itertuples():
        history=obs[obs.date.le(row.origin)]
        g=np.log(history.revenue_ntd_million).diff(12).dropna().to_numpy();x,y=g[:-1],g[1:]
        b=np.sum((x-x.mean())*(y-y.mean()))/np.sum((x-x.mean())**2);a0=y.mean()-b*x.mean();mu0=a0/(1-b)
        gy=mu0+b**row.horizon*(g[-1]-mu0)
        rv=obs.loc[obs.date.eq(row.date-pd.DateOffset(years=1)),'revenue_ntd_million'].iloc[0]*np.exp(gy)
        assert abs(rv-row.prediction)<1e-5
    record('all_AR1_backtests_closed_form',True,n=int(backtest.model.eq('GrowthAR1').sum()))

    for name,summary_name in [('daily_prediction_intervals.csv','daily_interval_coverage.csv'),
                               ('monthly_prediction_intervals.csv','monthly_interval_coverage.csv')]:
        d=pd.read_csv(OUT/name,parse_dates=['date'])
        record(name+'_nested_intervals',bool(((d.low95<=d.low80)&(d.low80<=d.prediction)&(d.prediction<=d.high80)&(d.high80<=d.high95)).all()))
        scores=pd.read_csv(OUT/summary_name)
        for row in scores.itertuples():
            if name.startswith('daily'):z=d if row.period=='2022-2025' else d[d.date.dt.year.eq(int(row.period))]
            else:z=d[d.horizon.eq(row.horizon)&(d.date.lt('2026-01-01') if row.period=='2022-2025' else d.date.ge('2026-01-01'))]
            actual=((z.actual>=z['low'+str(row.level)])&(z.actual<=z['high'+str(row.level)])).mean()
            assert abs(actual-row.coverage)<1e-9
        record(summary_name+'_recalculated',True)
    index=json.loads((ROOT/'figures/index.json').read_text())
    index=[row for row in index if int(row['key'][:2])<=14]
    record('fourteen_figures',len(index)==14 and len({x['key'] for x in index})==14)
    for row in index:
        for suffix in ['png','svg']:assert (ROOT/'figures'/(row['key']+'.'+suffix)).is_file()
        im=Image.open(ROOT/'figures'/(row['key']+'.png'));im.verify()
    record('figure_files_integrity',True,n=28)
    result={'status':'passed','checks':checks,'n_checks':len(checks),
        'scope':'Independent statsmodels HAC/Wald/BH, QR price predictions, closed-form monthly forecasts, scores, dates and figure integrity. Visual checks are separate.',
        'final_training_warnings':len(json.loads((OUT/'run_summary.json').read_text())['warnings'])}
    (OUT/'validation.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
    print('Independent validation:',len(checks),'checks passed')


if __name__=='__main__':main()
