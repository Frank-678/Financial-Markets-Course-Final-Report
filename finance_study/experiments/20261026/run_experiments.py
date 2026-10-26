#!/usr/bin/env python3
"""Frozen-data nonlinear tests and chronological forecasting experiments.

Run from any directory. No market downloads and no fitting on future labels.
See PROTOCOL.md for the exploratory scope and the complete candidate set.
"""
from __future__ import annotations

import hashlib
import json
import platform
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
from scipy import linalg, optimize, stats
import sklearn
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler

ROOT = Path(__file__).resolve().parent
STUDY = ROOT.parents[1]
REPO = STUDY.parent
OUT = ROOT / 'outputs'
SEED = 17
FEATURES = ['TSM_intraday', 'TSM_overnight', 'previous_ret', 'r_SPY', 'industry']
WARNINGS = []
CHECKS = []


def save(name, data):
    data.to_csv(OUT / name, index=False, float_format='%.12g')


def check(name, condition, **detail):
    assert condition, (name, detail)
    CHECKS.append({'check': name, 'status': 'passed', **detail})


def fit_hac(frame, y, terms, lag):
    d = frame.dropna(subset=[y] + terms).copy()
    X = np.column_stack([np.ones(len(d)), d[terms].to_numpy(float)])
    Y = d[y].to_numpy(float)
    n, k = X.shape
    assert np.linalg.matrix_rank(X) == k and n > k
    b = np.linalg.lstsq(X, Y, rcond=None)[0]
    qr = linalg.lstsq(X, Y, lapack_driver='gelsy')[0]
    np.testing.assert_allclose(b, qr, atol=1e-8, rtol=1e-8)
    e = Y - X @ b
    bread = np.linalg.pinv(X.T @ X)
    score = X * e[:, None]
    meat = score.T @ score
    for j in range(1, min(lag, n - 1) + 1):
        cross = score[j:].T @ score[:-j]
        meat += (1 - j / (lag + 1)) * (cross + cross.T)
    cov = bread @ meat @ bread * n / (n - k)
    se = np.sqrt(np.maximum(np.diag(cov), 0))
    critical = stats.t.ppf(.975, n - k)
    names = ['const'] + terms
    table = pd.DataFrame({'term': names, 'beta': b, 'se': se,
                          'low': b - critical * se, 'high': b + critical * se,
                          'p': 2 * stats.t.sf(abs(b / se), n - k), 'n': n})
    return {'data': d, 'X': X, 'y': Y, 'beta': b, 'cov': cov,
            'residual': e, 'terms': names, 'table': table,
            'r2': 1 - e @ e / ((Y - Y.mean()) @ (Y - Y.mean()))}


def wald(fit, terms):
    ids = [fit['terms'].index(t) for t in terms]
    b = fit['beta'][ids]
    c = fit['cov'][np.ix_(ids, ids)]
    W = float(b @ np.linalg.pinv(c) @ b)
    return W, float(stats.chi2.sf(W, len(ids)))


def adjust_bh(values):
    p = np.array(values, dtype=float)
    order = np.argsort(p)
    a = np.minimum.accumulate((p[order] * len(p) / np.arange(1, len(p) + 1))[::-1])[::-1]
    out = np.empty(len(p)); out[order] = np.minimum(a, 1)
    return out


def block_indices(n, length, rng):
    starts = rng.integers(0, n - length + 1, int(np.ceil(n / length)))
    return np.concatenate([np.arange(s, s + length) for s in starts])[:n]


def lagged_macro(d, macro, column, name):
    m = macro[['date', column]].dropna().rename(columns={'date': name + '_date', column: name})
    z = pd.merge_asof(d.sort_values('date'), m.sort_values(name + '_date'),
                      left_on='date', right_on=name + '_date', direction='backward',
                      allow_exact_matches=False)
    check(name + '_strictly_prior', bool((z[name + '_date'] < z.date).all()))
    return z


def load_inputs():
    for row in json.loads((ROOT / 'sources/frozen_inputs.json').read_text()):
        raw = (REPO / row['path']).read_bytes()
        actual = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        check('source_' + Path(row['path']).name, actual == row['git_blob'],
              git_blob=actual, sha256=hashlib.sha256(raw).hexdigest())
    paths = {'revenue': 'extension/data/revenue_event_panel.csv',
             'policy': 'extension/data/policy_robust_panel.csv',
             'daily': 'extension/data/TSMC_intraday_panel.csv',
             'yield': 'data/fred_DGS10.csv', 'vix': 'extension/data/fred_VIXCLS.csv',
             'monthly': 'data/tsmc_monthly_revenue.csv'}
    data = {k: pd.read_csv(STUDY / p, parse_dates=['date']).sort_values('date')
            for k, p in paths.items()}
    for name, d in data.items():
        check(name + '_unique_dates', bool(d.date.is_unique))
    return data


def signed_power_fit(x, y, controls):
    def loss(p, give_beta=False):
        X = np.column_stack([controls, np.sign(x) * abs(x) ** p])
        b = np.linalg.lstsq(X, y, rcond=None)[0]
        e = y - X @ b
        return (float(e @ e), b) if give_beta else float(e @ e)
    grid = np.linspace(.25, 3, 56)
    k = int(np.argmin([loss(p) for p in grid]))
    opt = optimize.minimize_scalar(loss, bounds=(grid[max(0, k-1)], grid[min(55, k+1)]),
                                   method='bounded', options={'xatol': 1e-5})
    choices = [(loss(grid[k]), grid[k]), (opt.fun, opt.x)]
    sse, p = min(choices)
    return float(p), float(sse), loss(p, True)[1]


def event_analysis(data):
    coefs, tests, curves, summaries, boot_rows, powers = [], [], [], [], [], []
    r = lagged_macro(data['revenue'], data['yield'], 'DGS10', 'prior_yield')
    r['yield_centered'] = r.prior_yield - 3
    r['u'] = r.acceleration10
    r['u2'], r['u3'], r['abs_u'] = r.u ** 2, r.u ** 3, abs(r.u)
    r['u_yield'] = r.u * r.yield_centered
    for label, y in [('TSM', 'ret'), ('ASML', 'r_ASML')]:
        common = r.dropna(subset=[y, 'r_SPY', 'industry', 'u', 'prior_yield']).copy()
        base = ['r_SPY', 'industry', 'u']
        specs = {'linear': base, 'quadratic': base + ['u2'],
                 'cubic': base + ['u2', 'u3'], 'asymmetric': base + ['abs_u'],
                 'yield_state': base + ['yield_centered', 'u_yield']}
        tested = {'quadratic': ['u2'], 'cubic': ['u2', 'u3'],
                  'asymmetric': ['abs_u'], 'yield_state': ['u_yield']}
        for spec, terms in specs.items():
            f = fit_hac(common, y, terms, 3)
            coefs.append(f['table'].assign(family='revenue', outcome=label, model=spec))
            summaries.append(dict(family='revenue', outcome=label, model=spec,
                                  n=len(common), r2=f['r2']))
            if spec in tested:
                W, p = wald(f, tested[spec]); tests.append(dict(family='revenue', outcome=label,
                    model=spec, hypothesis='+'.join(tested[spec]) + '=0', wald=W, p=p, n=len(common)))
            if spec in ['linear', 'quadratic', 'asymmetric']:
                for x in np.linspace(common.u.quantile(.025), common.u.quantile(.975), 101):
                    v = np.array([{'u': x, 'u2': x*x, 'abs_u': abs(x)}.get(t, 0)
                                  for t in f['terms']])
                    effect = float(v @ f['beta']); se = np.sqrt(max(0, v @ f['cov'] @ v))
                    crit = stats.t.ppf(.975, len(common)-len(v))
                    curves.append(dict(family='revenue', outcome=label, model=spec, x=x,
                                       effect=effect, low=effect-crit*se, high=effect+crit*se))
        controls = np.column_stack([np.ones(len(common)), common[['r_SPY', 'industry']]])
        x = common.u.to_numpy(); Y = common[y].to_numpy()
        p, sse, b = signed_power_fit(x, Y, controls)
        rng = np.random.default_rng(SEED)
        bp = []
        for j in range(400):
            ids = block_indices(len(x), 6, rng)
            p_b, _, _ = signed_power_fit(x[ids], Y[ids], controls[ids])
            bp.append(p_b); boot_rows.append(dict(outcome=label, draw=j, exponent=p_b))
        powers.append(dict(outcome=label, exponent=p, low=np.quantile(bp, .025),
                           high=np.quantile(bp, .975), multiplier=b[-1], n=len(x),
                           boundary_fraction=np.mean((np.array(bp)<.251)|(np.array(bp)>2.999))))
    save('revenue_event_inputs.csv', r)

    p = lagged_macro(data['policy'], data['vix'], 'VIXCLS', 'prior_vix')
    p = p.dropna(subset=['ret', 'target25', 'path10', 'r_SPY', 'r_SOXX', 'fx_ret', 'prior_vix']).copy()
    p['x'] = p.path10; p['x2'] = p.x**2; p['x3'] = p.x**3; p['abs_x'] = abs(p.x)
    p['vix_centered'] = (p.prior_vix - 20) / 10
    p['x_vix'] = p.x*p.vix_centered
    specs = {'linear':['target25', 'x'], 'quadratic':['target25','x','x2'],
             'cubic':['target25','x','x2','x3'], 'asymmetric':['target25','x','abs_x'],
             'volatility_state':['target25','x','vix_centered','x_vix']}
    tested = {'quadratic':['x2'], 'cubic':['x2','x3'], 'asymmetric':['abs_x'],
              'volatility_state':['x_vix']}
    for spec, terms in specs.items():
        f = fit_hac(p, 'ret', terms, 1)
        coefs.append(f['table'].assign(family='policy', outcome='TSM', model=spec))
        summaries.append(dict(family='policy', outcome='TSM', model=spec, n=len(p), r2=f['r2']))
        if spec in tested:
            W, pv = wald(f, tested[spec]); tests.append(dict(family='policy', outcome='TSM',
                model=spec, hypothesis='+'.join(tested[spec])+'=0', wald=W, p=pv, n=len(p)))
        if spec in ['linear','quadratic','asymmetric']:
            for x in np.linspace(p.x.quantile(.025),p.x.quantile(.975),101):
                v = np.array([{'x':x,'x2':x*x,'abs_x':abs(x)}.get(t,0) for t in f['terms']])
                effect = float(v @ f['beta']); se=np.sqrt(max(0,v @ f['cov'] @ v))
                crit = stats.t.ppf(.975,len(p)-len(v))
                curves.append(dict(family='policy',outcome='TSM',model=spec,x=x,
                                   effect=effect,low=effect-crit*se,high=effect+crit*se))
    save('policy_event_inputs.csv', p)

    d = data['daily'].copy()
    d['past_vol20'] = d.gap.shift(1).rolling(20,min_periods=20).std()
    center = d.loc[d.date<'2022-01-01','past_vol20'].median()
    d['vol_centered'] = d.past_vol20-center
    d['adr_vol'] = d.TSM_intraday*d.vol_centered
    d['industry_vol'] = d.industry*d.vol_centered
    f = fit_hac(d,'gap',FEATURES+['vol_centered','adr_vol','industry_vol'],5)
    coefs.append(f['table'].assign(family='opening',outcome='TSM',model='volatility_state'))
    W,pv=wald(f,['adr_vol','industry_vol'])
    tests.append(dict(family='opening',outcome='TSM',model='volatility_state',
                      hypothesis='adr_vol=industry_vol=0',wald=W,p=pv,n=len(f['data'])))
    t=pd.DataFrame(tests); t['BH_q']=adjust_bh(t.p)
    check('13_predeclared_added_term_tests',len(t)==13)
    save('hypothesis_tests.csv',t);save('event_coefficients.csv',pd.concat(coefs))
    save('event_models.csv',pd.DataFrame(summaries));save('response_curves.csv',pd.DataFrame(curves))
    save('power_exponents.csv',pd.DataFrame(powers));save('power_bootstrap.csv',pd.DataFrame(boot_rows))
    rolling=[]
    for end in range(252,len(d)+1,20):
        sub=d.iloc[end-252:end];f=fit_hac(sub,'gap',FEATURES,5)
        for term in ['TSM_intraday','industry']:
            row=f['table'].set_index('term').loc[term].to_dict()
            rolling.append(dict(date=sub.date.iloc[-1],term=term,**row))
    save('rolling_coefficients.csv',pd.DataFrame(rolling))
    print('Event tests completed:',t[['family','outcome','model','p','BH_q']].to_string(index=False),flush=True)
    return d


def model(name,param=None,seed=SEED):
    if name=='OLS':return LinearRegression()
    if name=='Ridge':return make_pipeline(StandardScaler(),Ridge(alpha=param))
    if name=='QuadraticRidge':return make_pipeline(StandardScaler(),PolynomialFeatures(2,include_bias=False),
                                                   StandardScaler(),Ridge(alpha=param))
    if name=='HistGB':return HistGradientBoostingRegressor(max_leaf_nodes=int(param),max_iter=180,
        learning_rate=.05,min_samples_leaf=40,l2_regularization=1,early_stopping=False,random_state=seed)
    if name=='MLP':return make_pipeline(StandardScaler(),MLPRegressor(hidden_layer_sizes=(16,8),
        activation='tanh',solver='lbfgs',alpha=param,max_iter=6000,max_fun=250000,tol=1e-6,random_state=seed))
    raise ValueError(name)


def train_predict(name,param,train,test,features=FEATURES,seed=SEED):
    m=model(name,param,seed)
    with warnings.catch_warnings(record=True) as ws:
        warnings.simplefilter('always')
        m.fit(train[features],train.gap)
        for w in ws:WARNINGS.append(dict(model=name,param=param,training_end=str(train.date.max().date()),message=str(w.message)))
    return m.predict(test[features])


def daily_analysis(d):
    d=d.dropna(subset=['gap']+FEATURES).copy()
    train=d[d.date<'2022-01-01'];test=d[d.date>='2022-01-01']
    pred=train_predict('OLS',None,train,test)
    rmse=np.sqrt(np.mean((test.gap-pred)**2))
    r2=1-np.sum((test.gap-pred)**2)/np.sum((test.gap-train.gap.mean())**2)
    check('reproduce_original_901_day_holdout',len(test)==901 and abs(rmse-.9901124631)<1e-8
          and abs(r2-.6503611155)<1e-8,rmse=float(rmse),r2=float(r2))
    candidates={'OLS':[None],'Ridge':[1.,10.,100.],'QuadraticRidge':[10.,100.,1000.],
                'HistGB':[3,7],'MLP':[1.,10.,100.]}
    cv=[];cache={}
    for name,params in candidates.items():
        for param in params:
            rows=[]
            for year in [2019,2020,2021]:
                tr=d[d.date.dt.year<year];te=d[d.date.dt.year==year]
                pp=train_predict(name,param,tr,te)
                rows.append(pd.DataFrame({'date':te.date,'actual':te.gap,'prediction':pp,
                                          'past_vol20':te.past_vol20}))
                cv.append(dict(model=name,param=param,year=year,n=len(te),
                               mse=np.mean((te.gap-pp)**2),train_end=tr.date.max()))
            cache[(name,param)]=pd.concat(rows)
            print('CV',name,param,flush=True)
    cv=pd.DataFrame(cv);save('daily_cv_folds.csv',cv)
    selected={};select_rows=[]
    for name,params in candidates.items():
        losses=[]
        for param in params:
            c=cache[(name,param)];losses.append(np.mean((c.actual-c.prediction)**2))
        index=int(np.argmin(losses));param=params[index];selected[name]=param
        select_rows.append(dict(model=name,chosen_param=param,cv_rmse=np.sqrt(losses[index])))
    selected_table=pd.DataFrame(select_rows);save('daily_selected_parameters.csv',selected_table)
    winner=selected_table.sort_values('cv_rmse').iloc[0].model
    rows=[];folds=[]
    for year in [2022,2023,2024,2025]:
        tr=d[d.date.dt.year<year];te=d[d.date.dt.year==year]
        check('daily_train_precedes_'+str(year),tr.date.max()<te.date.min())
        folds.append(dict(year=year,train_n=len(tr),test_n=len(te),training_end=tr.date.max(),test_start=te.date.min()))
        for name,param in selected.items():
            pp=train_predict(name,param,tr,te)
            rows.append(pd.DataFrame({'date':te.date,'actual':te.gap,'model':name,'prediction':pp,
                                     'train_end':tr.date.max(),'past_vol20':te.past_vol20}))
        for name,pp in [('HistoricalMean',np.repeat(tr.gap.mean(),len(te))),('Zero',np.zeros(len(te)))]:
            rows.append(pd.DataFrame({'date':te.date,'actual':te.gap,'model':name,'prediction':pp,
                                     'train_end':tr.date.max(),'past_vol20':te.past_vol20}))
        for label,features in [('OLS_no_ADR',[x for x in FEATURES if not x.startswith('TSM_')]),
                               ('OLS_no_industry',[x for x in FEATURES if x!='industry']),
                               ('OLS_no_intraday',[x for x in FEATURES if x!='TSM_intraday'])]:
            pp=train_predict('OLS',None,tr,te,features)
            rows.append(pd.DataFrame({'date':te.date,'actual':te.gap,'model':label,'prediction':pp,
                                     'train_end':tr.date.max(),'past_vol20':te.past_vol20}))
        print('Test year',year,'completed',flush=True)
    rows.append(pd.DataFrame({'date':test.date,'actual':test.gap,'model':'OLS_Frozen2021','prediction':pred,
                             'train_end':train.date.max(),'past_vol20':test.past_vol20}))
    predictions=pd.concat(rows).sort_values(['model','date']).reset_index(drop=True)
    check('all_daily_forecasts_after_training',bool((predictions.train_end<predictions.date).all()))
    check('all_models_same_901_dates',bool(predictions.groupby('model').size().eq(901).all()))
    baseline=float(train.gap.mean());metrics=[]
    for (name,period),g in pd.concat([predictions.assign(period='2022-2025'),
             predictions.assign(period=predictions.date.dt.year.astype(str))]).groupby(['model','period']):
        e=g.actual-g.prediction;nonzero=g.actual.ne(0)
        metrics.append(dict(model=name,period=period,n=len(g),rmse=np.sqrt(np.mean(e**2)),mae=np.mean(abs(e)),
                             oos_r2=1-np.sum(e**2)/np.sum((g.actual-baseline)**2),
                             direction_accuracy_nonflat=np.mean(np.sign(g.actual[nonzero])==np.sign(g.prediction[nonzero])),
                             direction_n=int(nonzero.sum())))
    save('daily_metrics.csv',pd.DataFrame(metrics));save('daily_predictions.csv',predictions)
    save('daily_split_audit.csv',pd.DataFrame(folds))
    wide=predictions.pivot(index='date',columns='model',values='prediction')
    actual=test.set_index('date').gap.reindex(wide.index).to_numpy()
    olse=(actual-wide.OLS.to_numpy())**2;rng=np.random.default_rng(SEED);comp=[]
    for name in [x for x in selected if x!='OLS']:
        other=(actual-wide[name].to_numpy())**2
        draws=[]
        for _ in range(2000):
            ix=block_indices(len(wide),20,rng)
            draws.append(np.sqrt(other[ix].mean())-np.sqrt(olse[ix].mean()))
        comp.append(dict(model=name,minus='OLS',rmse_difference=np.sqrt(other.mean())-np.sqrt(olse.mean()),
                         low=np.quantile(draws,.025),high=np.quantile(draws,.975),bootstrap_n=2000,block_length=20))
    save('daily_paired_error_comparison.csv',pd.DataFrame(comp))
    calibration=cache[(winner,selected[winner])].sort_values('date').dropna()
    past=list(abs(calibration.actual-calibration.prediction)/np.maximum(calibration.past_vol20,.2))
    interval=[]
    for row in predictions[predictions.model.eq(winner)].sort_values('date').itertuples():
        scale=max(row.past_vol20,.2)
        q80,q95=np.quantile(past[-252:],[.8,.95],method='higher')*scale
        interval.append(dict(date=row.date,actual=row.actual,prediction=row.prediction,
                             low80=row.prediction-q80,high80=row.prediction+q80,
                             low95=row.prediction-q95,high95=row.prediction+q95,model=winner))
        past.append(abs(row.actual-row.prediction)/scale)
    intervals=pd.DataFrame(interval);save('daily_prediction_intervals.csv',intervals)
    cover=[]
    for level in [80,95]:
        for period,g in [('2022-2025',intervals)]+[(str(y),g) for y,g in intervals.groupby(intervals.date.dt.year)]:
            cover.append(dict(model=winner,period=period,level=level,n=len(g),
                              coverage=np.mean((g.actual>=g['low'+str(level)])&(g.actual<=g['high'+str(level)])),
                              mean_width=np.mean(g['high'+str(level)]-g['low'+str(level)])))
    save('daily_interval_coverage.csv',pd.DataFrame(cover))
    final=fit_hac(d,'gap',FEATURES,5);save('daily_final_OLS_formula.csv',final['table'])
    return {'selected_model_by_pre2022_cv':winner,'selected_parameters':selected,
            'benchmark_mean':baseline,'n_test':len(test),'n_train_2021':len(train)}


MONTHLY_MODELS=['SeasonalNaive','GrowthPersistence','GrowthAR1','GrowthAR2Ridge']


def monthly_predict(history,name,horizons=3):
    logv=np.log(np.asarray(history,float));growth=logv[12:]-logv[:-12]
    result=[];previous=list(growth)
    if name=='GrowthAR1':
        X=np.column_stack([np.ones(len(growth)-1),growth[:-1]])
        coeff=np.linalg.lstsq(X,growth[1:],rcond=None)[0]
    elif name=='GrowthAR2Ridge':
        X=np.column_stack([growth[1:-1],growth[:-2]])
        reg=make_pipeline(StandardScaler(),Ridge(alpha=1.)).fit(X,growth[2:])
    for h in range(1,horizons+1):
        if name=='SeasonalNaive':g=0.
        elif name=='GrowthPersistence':g=growth[-1]
        elif name=='GrowthAR1':g=coeff[0]+coeff[1]*previous[-1]
        elif name=='GrowthAR2Ridge':g=float(reg.predict(np.array([[previous[-1],previous[-2]]]))[0])
        else:raise ValueError(name)
        result.append(float(np.exp(logv[len(history)-12+h-1]+g)));previous.append(g)
    return result


def monthly_analysis(data):
    new=pd.read_csv(ROOT/'sources/tsmc_monthly_revenue_2026.csv',parse_dates=['date'])
    d=pd.concat([data['monthly'][['date','revenue_ntd_million']],new[['date','revenue_ntd_million']]])
    d=d.sort_values('date').reset_index(drop=True)
    check('monthly_complete_2013_to_202609',list(d.date)==list(pd.date_range('2013-01-01','2026-09-01',freq='MS')))
    check('new_source_sum',int(new.revenue_ntd_million.sum())==3898727)
    rows=[]
    for origin in range(59,len(d)-1):
        for name in MONTHLY_MODELS:
            preds=monthly_predict(d.revenue_ntd_million.iloc[:origin+1],name)
            for h,pp in enumerate(preds,1):
                if origin+h>=len(d):continue
                target=d.iloc[origin+h]
                rows.append(dict(model=name,origin=d.date.iloc[origin],date=target.date,horizon=h,
                                 actual=target.revenue_ntd_million,prediction=pp,
                                 log_error=np.log(target.revenue_ntd_million/pp)))
    p=pd.DataFrame(rows).sort_values(['model','horizon','date']).reset_index(drop=True)
    cv=p[p.date.lt('2022-01-01') & p.horizon.eq(1)]
    chosen=cv.groupby('model').log_error.apply(lambda a:np.sqrt(np.mean(a*a))).sort_values()
    winner=chosen.index[0]
    save('monthly_model_selection.csv',chosen.rename('validation_log_rmse').reset_index())
    metrics=[]
    for period,mask in [('2018-2021',p.date.lt('2022-01-01')),
                        ('2022-2025',p.date.ge('2022-01-01')&p.date.lt('2026-01-01')),
                        ('2026-01_to_09',p.date.ge('2026-01-01'))]:
        for (name,h),g in p[mask].groupby(['model','horizon']):
            e=g.actual-g.prediction
            metrics.append(dict(period=period,model=name,horizon=h,n=len(g),
                rmse_billion_ntd=np.sqrt(np.mean(e**2))/1000,mae_billion_ntd=np.mean(abs(e))/1000,
                mape_pct=100*np.mean(abs(e)/g.actual),log_rmse=np.sqrt(np.mean(g.log_error**2))))
    save('monthly_metrics.csv',pd.DataFrame(metrics));save('monthly_backtest_predictions.csv',p)
    intervals=[]
    selected=p[p.model.eq(winner)]
    for row in selected[selected.date.ge('2022-01-01')].itertuples():
        known=selected[(selected.horizon==row.horizon)&selected.date.le(row.origin)].tail(60)
        if len(known)<24:continue
        q80,q95=np.quantile(abs(known.log_error),[.8,.95],method='higher')
        intervals.append(dict(date=row.date,origin=row.origin,horizon=row.horizon,actual=row.actual,
           prediction=row.prediction,low80=row.prediction*np.exp(-q80),high80=row.prediction*np.exp(q80),
           low95=row.prediction*np.exp(-q95),high95=row.prediction*np.exp(q95),calibration_n=len(known)))
    intervals=pd.DataFrame(intervals);save('monthly_prediction_intervals.csv',intervals)
    covers=[]
    for period,sub in [('2022-2025',intervals[intervals.date.lt('2026-01-01')]),
                       ('2026-01_to_09',intervals[intervals.date.ge('2026-01-01')])]:
        for h,g in sub.groupby('horizon'):
            for level in [80,95]:
                covers.append(dict(period=period,horizon=h,level=level,n=len(g),
                    coverage=np.mean((g.actual>=g['low'+str(level)])&(g.actual<=g['high'+str(level)])),
                    width_billion_ntd=np.mean(g['high'+str(level)]-g['low'+str(level)])/1000))
    save('monthly_interval_coverage.csv',pd.DataFrame(covers))
    future=[];origin=d.date.max()
    for name in MONTHLY_MODELS:
        for h,pp in enumerate(monthly_predict(d.revenue_ntd_million,name),1):
            known=p[(p.model==name)&(p.horizon==h)&p.date.le(origin)].tail(60)
            q80,q95=np.quantile(abs(known.log_error),[.8,.95],method='higher')
            date=origin+pd.offsets.MonthBegin(h)
            lastyear=d.loc[d.date.eq(date-pd.DateOffset(years=1)),'revenue_ntd_million'].iloc[0]
            future.append(dict(issued_date='2026-10-26',latest_observed_month=origin,date=date,horizon=h,
                type='nowcast' if h==1 else 'forecast',model=name,selected=name==winner,
                median_million_ntd=pp,low80=pp*np.exp(-q80),high80=pp*np.exp(q80),
                low95=pp*np.exp(-q95),high95=pp*np.exp(q95),implied_yoy_pct=100*(pp/lastyear-1),
                calibration_n=len(known)))
    future=pd.DataFrame(future);save('future_revenue_forecasts.csv',future)
    check('forecast_unobserved_targets',future.date.min()>d.date.max())
    check('monthly_interval_order',bool(((future.low95<=future.low80)&(future.low80<=future.median_million_ntd)&
                 (future.median_million_ntd<=future.high80)&(future.high80<=future.high95)).all()))
    save('monthly_combined_observations.csv',d)
    print('Monthly selection:',winner,'\n',future[future.selected].to_string(index=False),flush=True)
    return {'selected_model_by_2018_2021_cv':winner,'latest_observed_month':'2026-09',
            'forecast_issue_date':'2026-10-26','n_historical':len(d),'point_type':'log-scale central/median-type'}


def main():
    OUT.mkdir(exist_ok=True,parents=True)
    data=load_inputs()
    daily=event_analysis(data)
    daily_summary=daily_analysis(daily)
    monthly_summary=monthly_analysis(data)
    summary={'daily':daily_summary,'monthly':monthly_summary,
             'status':'completed','exploratory':True,
             'protocol_sha256':hashlib.sha256((ROOT/'PROTOCOL.md').read_bytes()).hexdigest(),
             'versions':{'python':platform.python_version(),'numpy':np.__version__,'pandas':pd.__version__,
                         'scipy':scipy.__version__,'sklearn':sklearn.__version__},
             'warnings':WARNINGS,'checks':CHECKS}
    (OUT/'run_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    print('COMPLETE',len(CHECKS),'checks;',len(WARNINGS),'training warnings',flush=True)


if __name__=='__main__':main()
