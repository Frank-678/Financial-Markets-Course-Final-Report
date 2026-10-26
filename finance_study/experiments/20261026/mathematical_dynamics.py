#!/usr/bin/env python3
"""Compute response derivatives, time differences and empirical forecast laws.

This is a user-requested descriptive extension after the initial experiment.
No new model selection, no additional claim of independently confirmed discovery.
"""
from pathlib import Path
import argparse
import json
import math
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import run_experiments as core
import make_figures as charts

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'outputs'


def save(name, frame):
    frame.to_csv(OUT / name, index=False, float_format='%.12g')


def table(frame):
    return '\n'.join(['| ' + ' | '.join(frame.columns) + ' |',
                     '| ' + ' | '.join(['---'] * len(frame.columns)) + ' |'] +
                    ['| ' + ' | '.join(map(str, row)) + ' |'
                     for row in frame.itertuples(index=False, name=None)])


def compute():
    d = pd.read_csv(OUT/'monthly_combined_observations.csv', parse_dates=['date'])
    d['revenue_billion_ntd'] = d.revenue_ntd_million / 1000
    d['log_yoy'] = np.log(d.revenue_ntd_million).diff(12)
    d['yoy_pct'] = 100 * np.expm1(d.log_yoy)
    for n in range(1, 4):
        d['revenue_d' + str(n)] = pd.Series(np.r_[np.repeat(np.nan, n),
            np.diff(d.revenue_billion_ntd, n=n)], index=d.index)
        d['log_yoy_d' + str(n)] = d.log_yoy
        for _ in range(n):
            d['log_yoy_d' + str(n)] = d['log_yoy_d' + str(n)].diff()
    d['yoy_change_pp'] = d.yoy_pct.diff()
    save('monthly_dynamics.csv', d)
    g = d.log_yoy.dropna().to_numpy()
    ar_frame = pd.DataFrame({'target': g[1:], 'lag1': g[:-1]})
    ar = core.fit_hac(ar_frame, 'target', ['lag1'], 12)
    a, phi = ar['beta']; equilibrium = a / (1 - phi)
    excess = g[-1] - equilibrium
    h = np.arange(13)
    path = pd.DataFrame({'h': h, 'log_yoy_path': equilibrium + excess * phi ** h})
    path['implied_yoy_pct'] = 100 * np.expm1(path.log_yoy_path)
    for n in range(1, 4):
        path['forward_d' + str(n)] = excess * (phi - 1) ** n * phi ** h
    save('ar1_dynamic_path.csv', path)
    save('ar1_parameter_uncertainty.csv', ar['table'])
    params = {'a': float(a), 'phi': float(phi), 'equilibrium_log_growth': float(equilibrium),
              'last_log_growth': float(g[-1]), 'excess': float(excess),
              'monthly_excess_decay_pct': float(100 * (1-phi)),
              'half_life_months': float(np.log(.5)/np.log(phi)),
              'equilibrium_simple_yoy_pct': float(100*np.expm1(equilibrium)),
              'scope': 'Fixed-parameter AR1 conditional central path, not a structural law',
              'long_horizon_plot': 'Algebraic illustration only; published revenue forecasts stop at h=3'}
    (OUT/'dynamic_parameters.json').write_text(json.dumps(params, ensure_ascii=False, indent=2)+'\n')

    events = pd.read_csv(OUT/'revenue_event_inputs.csv').dropna(
        subset=['ret','r_SPY','industry','u','prior_yield'])
    fit = core.fit_hac(events, 'ret', ['r_SPY','industry','u','u2','u3'], 3)
    u_low, u_high = np.quantile(events.u, [.05,.95])
    grid = np.unique(np.r_[np.linspace(u_low,u_high,121), -1.,0.,1.])
    derivatives = []
    critical = stats.t.ppf(.975, len(events)-len(fit['beta']))
    for u in grid:
        for order, weights in [
            (1, [0,0,0,1,2*u,3*u*u]),
            (2, [0,0,0,0,2,6*u]),
            (3, [0,0,0,0,0,6])]:
            w=np.array(weights)
            value=float(w@fit['beta'])
            se=float(np.sqrt(w@fit['cov']@w))
            derivatives.append({'u':u,'order':order,'value':value,'se':se,
                'low':value-critical*se,'high':value+critical*se,
                'in_central_90pct_support':bool(u_low<=u<=u_high)})
    derivatives=pd.DataFrame(derivatives)
    save('response_derivatives.csv', derivatives)
    save('cubic_derivative_coefficients.csv', fit['table'])

    daily=pd.read_csv(OUT/'daily_predictions.csv',parse_dates=['date'])
    daily=daily[daily.model.eq('OLS')].copy()
    series={'actual_opening_gap_pp':daily.actual.to_numpy(),
            'OLS_prediction_error_pp':(daily.actual-daily.prediction).to_numpy()}
    stats_rows=[];bins_rows=[]
    edges=np.array([-np.inf,-2.,-1.,0.,1.,2.,np.inf])
    labels=['小于−2','[−2, −1)','[−1, 0)','[0, 1)','[1, 2)','不小于2']
    for name, values in series.items():
        stats_rows.append({'series':name,'n':len(values),'mean':values.mean(),
            'sd':values.std(ddof=1),'skewness':stats.skew(values,bias=False),
            'excess_kurtosis':stats.kurtosis(values,bias=False),
            'q05':np.quantile(values,.05),'median':np.median(values),'q95':np.quantile(values,.95)})
        count=np.histogram(values,bins=edges)[0]
        for label,n in zip(labels,count):
            bins_rows.append({'series':name,'band_pp':label,'count':int(n),
                'denominator':len(values),'empirical_frequency':n/len(values)})
    save('observed_distribution_summary.csv',pd.DataFrame(stats_rows))
    save('observed_distribution_bins.csv',pd.DataFrame(bins_rows))

    back=pd.read_csv(OUT/'monthly_backtest_predictions.csv',parse_dates=['date','origin'])
    back=back[back.model.eq('GrowthAR1')].copy()
    future=pd.read_csv(OUT/'future_revenue_forecasts.csv',parse_dates=['date'])
    future=future[future.selected].copy()
    scenarios=[];quantiles=[];probabilities=[]
    edges=np.array([0,350,450,550,np.inf])
    labels=['低于350','[350, 450)','[450, 550)','不低于550']
    for row in future.itertuples():
        known=back[(back.horizon==row.horizon)&back.date.le(d.date.max())].tail(60)
        values=row.median_million_ntd/1000*np.exp(known.log_error.to_numpy())
        for source,value in zip(known.itertuples(),values):
            scenarios.append({'target_month':row.date,'horizon':row.horizon,
                'historical_origin':source.origin,'historical_target':source.date,
                'historical_log_error':source.log_error,'revenue_billion_ntd':value,
                'weight':1/len(known),'information_cutoff':d.date.max()})
        qq=np.quantile(values,[.025,.1,.5,.9,.975],method='inverted_cdf')
        quantiles.append({'date':row.date,'horizon':row.horizon,'n_errors':len(known),
            'unadjusted_central_forecast':row.median_million_ntd/1000,
            'q025':qq[0],'q10':qq[1],'empirical_median':qq[2],'q90':qq[3],'q975':qq[4]})
        counts=np.histogram(values,bins=edges)[0]
        for label,n in zip(labels,counts):
            probabilities.append({'date':row.date,'horizon':row.horizon,'band_billion_ntd':label,
                                  'count':int(n),'n_errors':len(known),'model_probability':n/len(known)})
    save('forecast_empirical_scenarios.csv',pd.DataFrame(scenarios))
    save('forecast_empirical_quantiles.csv',pd.DataFrame(quantiles))
    save('forecast_probability_table.csv',pd.DataFrame(probabilities))

    # Chronological checking of this newly added signed-error transport scheme.
    # It does not reuse future target errors, reselect the model, or prove calibration.
    coverage=[]
    for row in back[back.date.ge('2022-01-01')].itertuples():
        known=back[(back.horizon==row.horizon)&back.date.le(row.origin)].tail(60)
        if len(known)<24:continue
        values=row.prediction*np.exp(known.log_error.to_numpy())
        for level,tail in [(80,.1),(95,.025)]:
            low,high=np.quantile(values,[tail,1-tail],method='inverted_cdf')
            coverage.append({'date':row.date,'origin':row.origin,'horizon':row.horizon,
                'level':level,'n_errors':len(known),'latest_error_target':known.date.max(),
                'low':low,'high':high,'actual':row.actual,
                'covered':bool(low<=row.actual<=high),
                'period':'2022-2025' if row.date.year<2026 else '2026-01_to_09'})
    cover=pd.DataFrame(coverage)
    save('empirical_distribution_backtest.csv',cover)
    agg=cover.groupby(['period','horizon','level']).covered.agg(['count','sum','mean']).reset_index()
    agg.columns=['period','horizon','level','n','covered_n','coverage']
    save('empirical_distribution_coverage.csv',agg)
    return d,path,derivatives,pd.DataFrame(scenarios),pd.DataFrame(probabilities),params


def figures(result,font):
    charts.style(font)
    d,path,derivatives,scenarios,probabilities,params=result
    blue,gold,pink,grey=(charts.C[k] for k in ['blue','gold','pink','grey'])
    recent=d[d.date.ge('2024-01-01')]
    fig,axes=plt.subplots(2,2,figsize=(13,9))
    specs=[('revenue_billion_ntd','营收水平','十亿新台币'),
           ('revenue_d1','一阶差分：月度增量','十亿新台币／月'),
           ('revenue_d2','二阶差分：增量的变化','十亿新台币／月²'),
           ('revenue_d3','三阶差分：加速度的变化','十亿新台币／月³')]
    for ax,(col,title,unit) in zip(axes.flat,specs):
        ax.plot(recent.date,recent[col],color=blue,lw=1.6,marker='o',ms=3)
        if col!='revenue_billion_ntd':ax.axhline(0,color=grey,lw=.8)
        else:ax.set_ylim(bottom=0)
        ax.set(title=title,ylabel=unit)
        ax.set_xticks(pd.to_datetime(['2024-01-01','2025-01-01','2026-01-01','2026-09-01']))
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
        ax.grid(axis='y')
    charts.finish(fig,'15_time_derivatives','营收的水平、速度、加速度与三阶变化',
        '2013—2026年9月完整序列计算，展示2024年以来；每期为一个月，差分使用过去月份。\n各面板量纲不同。原始营收未作完整季节调整，高阶差分不能单独视为潜在经营趋势。',
        ['monthly_dynamics.csv'])

    fig,axes=plt.subplots(1,3,figsize=(15,6.4))
    for ax,order,title in zip(axes,[1,2,3],['一阶：边际响应','二阶：响应曲率','三阶：曲率的变化']):
        q=derivatives[(derivatives.order==order)&derivatives.in_central_90pct_support]
        ax.plot(q.u,q.value,color=blue)
        ax.fill_between(q.u,q.low,q.high,color=blue,alpha=.17)
        ax.axhline(0,color=grey,lw=.8)
        ax.set(title=title,xlabel='营收同比增速更新 u（10个百分点）',
               ylabel=f'收益百分点／u^{order}')
        ax.grid(axis='y')
    charts.finish(fig,'16_response_derivatives','三次拟合式的导数及其不确定性',
        '142次台积电公告；横轴限定样本更新的5%—95%范围；阴影为逐点95% HAC(3)区间，未经多重校正。\n新增平方、立方的联合检验BH q＝0.168，未通过本轮校正；图示曲率不是已经确立的规律。',
        ['response_derivatives.csv','hypothesis_tests.csv'])

    fig,axes=plt.subplots(1,2,figsize=(13,6.5))
    axes[0].plot(path.h,path.log_yoy_path*100,'o-',color=blue,label='固定参数条件中心路径')
    axes[0].axhline(params['equilibrium_log_growth']*100,color=grey,ls='--',label='模型均衡值')
    axes[0].axvspan(3,12,color=grey,alpha=.05,label='h＞3：仅为公式形状演示')
    axes[0].set(xlabel='从2026年9月起的月数 h',ylabel='同比对数增长（对数百分点）',title='偏离均衡的幅度按比例衰减')
    axes[0].legend(fontsize=8);axes[0].grid(axis='y')
    for order,color,label in [(1,blue,'一阶差分'),(2,gold,'二阶差分'),(3,pink,'三阶差分')]:
        normalized=path['forward_d'+str(order)]/path['forward_d'+str(order)].iloc[0]
        axes[1].plot(path.h,normalized,marker=['o','s','^'][order-1],
                     markevery=(order-1,3),ls=['-','--',':'][order-1],
                     color=color,label=label,ms=6,lw=1.8)
    axes[1].set(xlabel='月数 h',ylabel='相对各自 h＝0 的数值',title='各阶差分共享同一个衰减比率')
    axes[1].legend();axes[1].grid(axis='y')
    charts.finish(fig,'17_dynamic_decay','条件路径：偏离幅度每月保留70.8%',
        'φ＝0.707678，模型半衰期约2.00个月；这是同比对数增长偏离模型均衡的衰减，不是营收每月下降29.2%。\n三条标准化差分曲线完全重合是AR(1)的代数性质；h＞3不构成新增营收预测，未计入参数与结构变化。',
        ['ar1_dynamic_path.csv','dynamic_parameters.json'])

    fig,axes=plt.subplots(1,2,figsize=(13,6.5))
    bins=pd.read_csv(OUT/'observed_distribution_bins.csv')
    q=bins[bins.series.eq('actual_opening_gap_pp')]
    axes[0].bar(np.arange(len(q)),100*q.empirical_frequency,color=blue,width=.95)
    axes[0].set_xticks(np.arange(len(q)),['<−2','−2～−1','−1～0','0～1','1～2','≥2'])
    for i,row in enumerate(q.itertuples()):
        axes[0].text(i,row.empirical_frequency*100+.5,str(row.count),ha='center',fontsize=10)
    axes[0].set(title='2022—2025开盘缺口：901日',xlabel='缺口区间（收益百分点；左闭右开）',ylabel='历史频率（%）')
    axes[0].set_ylim(0,q.empirical_frequency.max()*115);axes[0].grid(axis='y')
    for h,color in [(1,blue),(2,gold),(3,pink)]:
        values=np.sort(scenarios[scenarios.horizon.eq(h)].revenue_billion_ntd)
        axes[1].step(values,np.arange(1,len(values)+1)/len(values)*100,where='post',
                     color=color,label=['10月当期估计','11月未来预测','12月未来预测'][h-1])
    axes[1].set(title='营收经验预测分布：每个步长60个误差',xlabel='月营收（十亿新台币）',ylabel='累计模型概率（%）',ylim=(0,100))
    axes[1].legend(fontsize=9);axes[1].grid(axis='y')
    charts.finish(fig,'18_probability_distributions','从一个点扩展到频率表与预测分布',
        '左：观测区间的历史频率，不直接等于下一次概率。右：按步长平移最近60个已实现对数预测误差。\n未预设正态分布；依赖误差机制可延续的假设。各月为边际分布，不据此推出季度联合概率。',
        ['observed_distribution_bins.csv','forecast_empirical_scenarios.csv'])
    index_path=ROOT/'figures/index.json'
    old=json.loads(index_path.read_text())
    old=[x for x in old if not x['key'].startswith(('15_','16_','17_','18_'))]
    new=[x for x in charts.INDEX if x['key'].startswith(('15_','16_','17_','18_'))]
    index_path.write_text(json.dumps(old+new,ensure_ascii=False,indent=2)+'\n')


def report(result):
    d,path,derivatives,scenarios,probabilities,params=result
    recent=d.tail(4)[['date','revenue_billion_ntd','revenue_d1','revenue_d2','revenue_d3','yoy_pct','yoy_change_pp']].copy()
    recent.date=recent.date.dt.strftime('%Y-%m')
    for c in recent.columns[1:]:recent[c]=recent[c].map(lambda v:f'{v:.3f}')
    recent.columns=['月份','营收','一阶差分','二阶差分','三阶差分','同比（%）','同比变化（百分点）']
    p=probabilities[probabilities.horizon.eq(2)].copy()
    p['概率']=p.model_probability.map(lambda v:f'{100*v:.1f}%')
    p['历史误差情景数']=p['count'].astype(str)+'/60'
    p=p[['band_billion_ntd','历史误差情景数','概率']]
    p.columns=['11月营收区间（十亿新台币）','历史误差情景数','模型概率']
    bins=pd.read_csv(OUT/'observed_distribution_bins.csv')
    bins=bins[bins.series.eq('actual_opening_gap_pp')].copy()
    bins['频率']=bins.empirical_frequency.map(lambda v:f'{100*v:.2f}%')
    bins=bins[['band_pp','count','频率']];bins.columns=['开盘缺口（百分点）','次数','历史频率']
    deriv=derivatives[derivatives.u.eq(0)].copy()
    deriv['区间']=deriv.apply(lambda r:f'[{r.low:.4f}, {r.high:.4f}]',axis=1)
    deriv['点估计']=deriv.value.map(lambda v:f'{v:.4f}')
    deriv=deriv[['order','点估计','区间']];deriv.columns=['导数阶数','u＝0处点估计','逐点95% HAC区间']
    cover=pd.read_csv(OUT/'empirical_distribution_coverage.csv')
    cover=cover[cover.horizon.eq(1)].copy()
    cover['实际覆盖']=cover.covered_n.astype(str)+'/'+cover.n.astype(str)
    cover['覆盖率']=cover.coverage.map(lambda v:f'{v:.1%}')
    cover=cover[['period','level','实际覆盖','覆盖率']]
    cover.columns=['历史期间','名义水平（%）','实际覆盖','覆盖率']
    quant=pd.read_csv(OUT/'forecast_empirical_quantiles.csv')
    quant.date=quant.date.str[:7]
    quant=quant[['date','unadjusted_central_forecast','empirical_median','q10','q90']]
    for c in quant.columns[1:]:quant[c]=quant[c].map(lambda x:f'{x:.1f}')
    quant.columns=['月份','原模型中心','误差校正中位数','经验10%分位','经验90%分位']
    replacements={'RECENT':table(recent),'PROB':table(p),'BINS':table(bins),
        'DERIV':table(deriv),'COVER':table(cover),'QUANT':table(quant),
        'PHI':f"{params['phi']:.6f}",'EQ':f"{params['equilibrium_log_growth']:.6f}",
        'EXCESS':f"{params['excess']:.6f}",'HALF':f"{params['half_life_months']:.2f}"}
    text=(ROOT/'mathematical_dynamics_template.md').read_text().replace('§',chr(92))
    for key,value in replacements.items():text=text.replace('@@'+key+'@@',value)
    assert '@@' not in text
    (ROOT/'mathematical_dynamics.md').write_text(text)


def main(font):
    result=compute()
    figures(result,font)
    report(result)
    print('Completed time differences, response derivatives, empirical distributions and four figures')
    print(json.dumps(result[-1],ensure_ascii=False,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--font',type=Path,required=True)
    main(parser.parse_args().font)
