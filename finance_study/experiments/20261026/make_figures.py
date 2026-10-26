#!/usr/bin/env python3
"""Export the notebook's reviewed scientific figures as Chinese PNG/SVG."""
from pathlib import Path
import argparse
import hashlib
import json
import io
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib import font_manager
from PIL import Image, ImageOps, ImageDraw

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'outputs'; FIG=ROOT/'figures'
C={'blue':'#245A81','gold':'#C28C25','pink':'#A95673','olive':'#6E8050','grey':'#606870','light':'#D9E5EE'}
NAMES={'OLS':'线性回归','Ridge':'岭回归','QuadraticRidge':'二次岭回归','HistGB':'梯度提升树',
       'MLP':'两隐层神经网络','HistoricalMean':'历史均值','Zero':'零缺口','OLS_Frozen2021':'2021年冻结线性模型',
       'OLS_no_ADR':'移除全部存托股信息','OLS_no_intraday':'移除存托股日内信息','OLS_no_industry':'移除行业信息',
       'SeasonalNaive':'去年同月值','GrowthPersistence':'延续最近同比增长','GrowthAR1':'同比增长AR(1)',
       'GrowthAR2Ridge':'同比增长AR(2)岭回归'}
INDEX=[]


def read(name,dates=()):return pd.read_csv(OUT/name,parse_dates=list(dates))


def style(font):
    font_manager.fontManager.addfont(str(font))
    family=font_manager.FontProperties(fname=str(font)).get_name()
    plt.rcParams.update({'font.family':family,'font.size':11,'axes.titlesize':14,'axes.labelsize':11,
        'figure.facecolor':'white','axes.spines.top':False,'axes.spines.right':False,
        'axes.edgecolor':'#69717A','axes.labelcolor':'#242A30','text.color':'#242A30',
        'xtick.color':'#424A52','ytick.color':'#424A52','axes.unicode_minus':False,
        'grid.color':'#E5E8EB','grid.linewidth':.7,'svg.fonttype':'path',
        'savefig.dpi':180,'svg.hashsalt':'semiconductor-20261026'})


def finish(fig,key,title,note,source):
    fig.suptitle(title,x=.07,ha='left',y=.98,fontsize=17,fontweight='bold')
    fig.subplots_adjust(left=.09,right=.97,bottom=.21,top=.85,wspace=.28,hspace=.38)
    fig.text(.07,.04,note,fontsize=10,color='#4F5963',ha='left',va='bottom')
    for ax in fig.axes:
        if ax.get_label()!='<colorbar>':ax.set_axisbelow(True)
    png=io.BytesIO()
    fig.savefig(png,format='png',bbox_inches='tight')
    (FIG/(key+'.png')).write_bytes(png.getvalue())
    fig.savefig(FIG/(key+'.svg'),bbox_inches='tight',metadata={'Date':'2026-10-26'})
    INDEX.append({'key':key,'title':title,'note':note,'source_tables':source})
    plt.close(fig)


def theory():
    fig,axes=plt.subplots(1,2,figsize=(13,6.2))
    k=np.linspace(.04,.14,201);g=np.linspace(0,.08,161)
    K,G=np.meshgrid(k,g);V=np.full_like(K,np.nan);np.divide(1,K-G,out=V,where=K-G>=.005)
    mesh=axes[0].pcolormesh(K*100,G*100,V,cmap='Blues',vmin=0,vmax=200,shading='auto')
    fig.colorbar(mesh,ax=axes[0],label='价格／下一期股利（倍）')
    axes[0].set(xlabel='股权必要收益率 k（%）',ylabel='长期增长率 g（%）',title='固定下一期股利的估值曲面')
    s=np.linspace(.02,.10,201)
    for power,label,color in [(1,'价格：反比',C['blue']),(2,'一阶敏感度：平方反比',C['gold']),(3,'二阶曲率：立方反比',C['pink'])]:
        axes[1].plot(s*100,(.05/s)**power,label=label,color=color,lw=2)
    axes[1].axhline(1,color=C['grey'],ls=':',lw=1)
    axes[1].set(xlabel='贴现率与增长率之差 k−g（百分点）',ylabel='相对水平（差值5个百分点时＝1）',title='同一理论中的一、二、三次幂')
    axes[1].legend(fontsize=9);axes[1].grid(axis='y')
    finish(fig,'01_theory_sensitivity','贴现模型的非线性：从公式推导敏感度',
           '理论参数演算，不是台积电实测估值。固定下一期股利，要求 k＞g；左图屏蔽 k−g＜0.5个百分点的区域。\n价格敏感度与曲率分别对应一阶、二阶导数的绝对值。',['Gordon growth model; parameter grid in make_figures.py'])


def response_figures():
    curves=read('response_curves.csv');colors={'linear':C['blue'],'quadratic':C['gold'],'asymmetric':C['pink']}
    labels={'linear':'线性','quadratic':'二次项','asymmetric':'正负不对称'}
    fig,axes=plt.subplots(1,2,figsize=(13,6.2))
    for ax,company in zip(axes,['TSM','ASML']):
        for spec in colors:
            g=curves[(curves.family=='revenue')&(curves.outcome==company)&(curves.model==spec)]
            ax.plot(g.x,g.effect,label=labels[spec],color=colors[spec],lw=2,ls='--' if spec=='asymmetric' else '-')
            if spec=='quadratic':ax.fill_between(g.x,g.low,g.high,color=colors[spec],alpha=.14,label='二次模型95%区间')
        ax.axhline(0,color=C['grey'],lw=.8);ax.axvline(0,color=C['grey'],lw=.8,ls=':');ax.grid(axis='y')
        ax.set(title='台积电' if company=='TSM' else 'ASML',xlabel='营收同比增速更新（10个百分点）',ylabel='相对零更新的拟合收益差（百分点）')
    axes[0].legend(fontsize=9)
    finish(fig,'02_revenue_curves','营收更新的线性、弯曲与不对称响应',
        '2014—2025年，各142次公告；控制同期大盘与行业收益，曲线以零更新为参照，不含截距。\n仅展示更新量2.5%—97.5%分位范围；置信带采用HAC(3)，不是未来单次收益的预测区间。',['response_curves.csv'])
    fig,ax=plt.subplots(figsize=(10.8,6))
    for spec in colors:
        g=curves[(curves.family=='policy')&(curves.model==spec)]
        ax.plot(g.x,g.effect,label=labels[spec],color=colors[spec],lw=2,ls='--' if spec=='asymmetric' else '-')
        if spec=='quadratic':ax.fill_between(g.x,g.low,g.high,color=colors[spec],alpha=.15,label='二次模型95%区间')
    ax.axhline(0,color=C['grey'],lw=.8);ax.axvline(0,color=C['grey'],ls=':',lw=.8);ax.grid(axis='y')
    ax.set(xlabel='季度期货隐含利率修正（10基点）',ylabel='相对零修正的拟合收益差（百分点）');ax.legend(fontsize=10)
    finish(fig,'04_policy_curves','政策路径修正的非线性与不对称检验',
        '2010—2025年，133个政策事件；控制当次目标利率意外，置信带为HAC(1)条件均值区间。\n期货为政策沟通窗口，股票为全日收益；曲线不能解释为识别出的因果冲击响应。',['response_curves.csv'])


def powers():
    d=read('power_bootstrap.csv');s=read('power_exponents.csv').set_index('outcome')
    fig,axes=plt.subplots(1,2,figsize=(13,6))
    for ax,company in zip(axes,['TSM','ASML']):
        z=d[d.outcome.eq(company)].exponent;row=s.loc[company]
        ax.hist(z,bins=np.linspace(.25,3,23),color=C['blue'],alpha=.8,edgecolor='white')
        ax.axvline(1,color=C['grey'],ls='--',lw=1.5,label='线性指数1')
        ax.axvline(row.exponent,color=C['gold'],lw=2,label=f'样本估计 {row.exponent:.2f}')
        ax.set(title=('台积电' if company=='TSM' else 'ASML')+f'：95%重抽样范围 [{row.low:.2f}, {row.high:.2f}]',
               xlabel='带符号幂函数指数 p',ylabel='重抽样次数');ax.legend(fontsize=9)
    finish(fig,'03_power_uncertainty','幂次估计的不确定性',
        '函数为 sgn(u)|u|^p，允许营收更新为负；400次长度6的事件移动块重抽样，p约束在[0.25,3]。\n大量结果落在约束边界，表明形状辨识较弱；点估计不能据此确立平方律或其他普遍幂律。',['power_bootstrap.csv','power_exponents.csv'])


def state():
    d=read('yield_state_marginal_response.csv');raw=read('revenue_event_inputs.csv')
    s=read('yield_state_sensitivity.csv')
    fig,axes=plt.subplots(1,2,figsize=(13,6.2))
    axes[0].plot(d.prior_yield,d.slope,color=C['blue'],lw=2)
    axes[0].fill_between(d.prior_yield,d.low,d.high,color=C['blue'],alpha=.15,label='95% HAC区间')
    axes[0].axhline(0,color=C['grey'],lw=.8);axes[0].grid(axis='y');axes[0].legend(fontsize=9)
    axes[0].set(xlabel='公告前最近记录的美国10年期国债收益率（%）',ylabel='更新10个百分点对应的收益差（百分点）',title='营收更新的条件边际响应')
    labels=['基准','剔除最大3次更新','HC3标准误','加入年份固定效应','加入趋势及更新×趋势','仅2022年之前','仅2022—2025年']
    specs=['baseline_HAC3','exclude_3_largest_updates','HC3','year_fixed_effects','linear_time_trend_and_u_trend','pre_2022_only','2022_2025_only']
    sub=s.set_index('specification').loc[specs];y=np.arange(len(sub))
    axes[1].errorbar(sub.beta,y,xerr=[sub.beta-sub.low,sub.high-sub.beta],fmt='o',color=C['blue'],capsize=3,lw=1.5)
    axes[1].set_yticks(y,labels,fontsize=9);axes[1].invert_yaxis();axes[1].axvline(0,color=C['grey'],ls='--')
    axes[1].set(xlabel='营收更新 × 利率状态的交互系数',title='事后敏感性诊断：95%区间');axes[1].grid(axis='x')
    fig.subplots_adjust(wspace=.5)
    finish(fig,'05_state_dependence','利率状态与营收信息响应',
        '基准142次公告，u按10个百分点计，利率按百分点计；本轮13项新增检验的BH校正q＝0.0336。\n右侧为发现信号后补做的诊断，非独立确认样本；分时期表现不同，不能解释为利率的因果作用。',['yield_state_marginal_response.csv','yield_state_sensitivity.csv'])
    fig,axes=plt.subplots(1,2,figsize=(13,5.8))
    leave=s[s.specification.str.match(r'exclude_20\d\d$')].copy()
    x=leave.specification.str[-4:]
    axes[0].errorbar(x,leave.beta,yerr=[leave.beta-leave.low,leave.high-leave.beta],fmt='o-',color=C['blue'],capsize=3)
    axes[0].axhline(0,color=C['grey'],ls='--');axes[0].set(xlabel='剔除的年份',ylabel='交互系数及95%区间',title='逐年剔除诊断');axes[0].tick_params(axis='x',labelrotation=45);axes[0].grid(axis='y')
    for label,mask,color in [('2014—2021',raw.date.lt('2022-01-01'),C['blue']),('2022—2025',raw.date.ge('2022-01-01'),C['gold'])]:
        axes[1].hist(raw.loc[mask,'prior_yield'].dropna(),bins=np.arange(.5,5.51,.5),alpha=.5,label=label,color=color,edgecolor='white')
    axes[1].legend(fontsize=10);axes[1].set(xlabel='公告前10年期国债收益率（%）',ylabel='事件数量',title='各阶段利率状态的覆盖')
    finish(fig,'06_state_stability','利率状态关系的稳定性与样本分布',
        '逐年剔除后仍以剩余事件估计相同模型；区间使用HAC(3)。\n较高利率集中在后期，利率状态与时代背景难以完全分开；所有诊断均保留，未另行挑选样本。',['yield_state_sensitivity.csv','revenue_event_inputs.csv'])


def daily():
    d=read('rolling_coefficients.csv',('date',));fig,axes=plt.subplots(2,1,figsize=(12,7),sharex=True)
    for ax,term,label in zip(axes,['TSM_intraday','industry'],['存托股日内收益','行业相对收益']):
        g=d[d.term.eq(term)];ax.plot(g.date,g.beta,color=C['blue'],lw=1.8);ax.fill_between(g.date,g.low,g.high,color=C['blue'],alpha=.15)
        ax.axhline(0,color=C['grey'],ls=':',lw=.8);ax.set(ylabel='回归斜率',title=label);ax.grid(axis='y')
    ticks=[d.date.min()]+[pd.Timestamp(f'{y}-01-01') for y in [2018,2020,2022,2024]]+[d.date.max()]
    axes[-1].set_xticks(ticks);axes[-1].set_xlim(d.date.min(),d.date.max());axes[-1].xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
    finish(fig,'07_rolling_coefficients','跨市场价格信息的滚动关联',
        '2014—2025年；每252个有效开盘样本估计一次，以20个样本为步长；阴影为95% HAC(5)区间。\n每个窗口同时包含五个既定价格特征；重叠窗口不构成相互独立的重复检验。',['rolling_coefficients.csv'])
    m=read('daily_metrics.csv');g=m[m.period.eq('2022-2025')].set_index('model')
    order=['HistoricalMean','HistGB','MLP','QuadraticRidge','Ridge','OLS_Frozen2021','OLS']
    fig,axes=plt.subplots(1,2,figsize=(13,6))
    axes[0].barh(np.arange(len(order)),g.loc[order,'rmse'],color=[C['gold'] if x=='OLS' else C['blue'] for x in order])
    axes[0].set_yticks(np.arange(len(order)),[NAMES[x] for x in order],fontsize=10);axes[0].invert_yaxis();axes[0].set(xlabel='均方根误差（收益百分点）',title='共同901个开盘日')
    for i,v in enumerate(g.loc[order,'rmse']):axes[0].text(v+.02,i,f'{v:.3f}',va='center',fontsize=10)
    axes[0].set_xlim(0,1.92);axes[0].grid(axis='x')
    cv=read('daily_selected_parameters.csv').set_index('model');names=['OLS','Ridge','QuadraticRidge','HistGB','MLP'];xx=np.arange(5)
    axes[1].bar(xx-.18,cv.loc[names,'cv_rmse'],width=.36,label='2019—2021验证',color=C['blue'])
    axes[1].bar(xx+.18,g.loc[names,'rmse'],width=.36,label='2022—2025回测',color=C['gold'])
    axes[1].set_xticks(xx,['线性','岭回归','二次岭','提升树','神经网络'],fontsize=10);axes[1].set(ylabel='均方根误差（收益百分点）',title='早期优势能否延续');axes[1].legend(fontsize=9);axes[1].grid(axis='y');axes[1].set_ylim(0,1.3)
    finish(fig,'08_prediction_models','预测模型的共同样本比较',
        '五个价格特征完全相同；超参数只使用2019—2021年向前验证；回测阶段按年更新训练集。\n2022—2025年已在前轮探索中查看，属于历史探索回测；R²与误差改善均不是交易收益。',['daily_metrics.csv','daily_selected_parameters.csv'])
    sub=m[m.period.isin(['2022','2023','2024','2025'])&m.model.isin(['OLS','Ridge','QuadraticRidge','HistGB','MLP'])]
    table=sub.pivot(index='model',columns='period',values='rmse').loc[['OLS','Ridge','QuadraticRidge','HistGB','MLP']]
    fig,ax=plt.subplots(figsize=(10,5.8));im=ax.imshow(table,cmap='Blues',vmin=0,vmax=table.to_numpy().max())
    for i in range(5):
        for j in range(4):ax.text(j,i,f'{table.iloc[i,j]:.3f}',ha='center',va='center',color='white' if table.iloc[i,j]>1 else '#242A30',fontsize=12)
    ax.set_yticks(range(5),[NAMES[x] for x in table.index]);ax.set_xticks(range(4),table.columns);fig.colorbar(im,ax=ax,label='均方根误差（收益百分点）')
    finish(fig,'09_yearly_errors','预测误差的年度差异',
        '每年模型仅使用此前的观测重新训练；不同模型比较同一组目标开盘日。\n各年样本数：2022年229、2023年222、2024年225、2025年225。',['daily_metrics.csv'])
    comp=read('daily_paired_error_comparison.csv');fig,axes=plt.subplots(1,2,figsize=(13,5.8))
    names=['OLS','OLS_no_industry','OLS_no_intraday','OLS_no_ADR'];vals=g.loc[names,'rmse']
    axes[0].barh(range(4),vals,color=[C['gold']]+[C['blue']]*3);axes[0].set_yticks(range(4),[NAMES[x] for x in names],fontsize=10);axes[0].invert_yaxis();axes[0].set(xlabel='均方根误差（收益百分点）',title='逐类删除价格信息');axes[0].set_xlim(0,1.4)
    for i,v in enumerate(vals):axes[0].text(v+.02,i,f'{v:.3f}',va='center')
    axes[1].errorbar(comp.rmse_difference,range(len(comp)),xerr=[comp.rmse_difference-comp.low,comp.high-comp.rmse_difference],fmt='o',capsize=3,color=C['blue'])
    axes[1].set_yticks(range(len(comp)),[NAMES[x] for x in comp.model],fontsize=10);axes[1].invert_yaxis();axes[1].axvline(0,color=C['grey'],ls='--');axes[1].set(xlabel='相对线性模型的RMSE差（正值为更差）',title='配对误差差异的95%重抽样区间')
    finish(fig,'10_information_and_uncertainty','信息增量与模型误差的不确定性',
        '左图使用相同年度划分重新训练删变量模型；右图为2000次长度20的配对移动块重抽样。\n区间条件于已拟合的预测，不包含重新选模型的不确定性；区间跨零时不判定存在稳定差异。',['daily_metrics.csv','daily_paired_error_comparison.csv'])
    p=read('daily_prediction_intervals.csv',('date',)).tail(80);fig,ax=plt.subplots(figsize=(12,6))
    ax.fill_between(p.date,p.low95,p.high95,color=C['blue'],alpha=.12,label='95%经验区间')
    ax.fill_between(p.date,p.low80,p.high80,color=C['blue'],alpha=.23,label='80%经验区间')
    ax.plot(p.date,p.prediction,color=C['blue'],lw=1.7,label='神经网络点预测');ax.plot(p.date,p.actual,color=C['gold'],lw=1,marker='.',ms=4,label='实际开盘缺口')
    ax.set(ylabel='开盘缺口（对数收益百分点）',xlabel='目标开盘日');ax.axhline(0,color=C['grey'],ls=':',lw=.8);ax.grid(axis='y');ax.legend(ncol=2,fontsize=10)
    ticks=[p.date.min()]+[t for t in pd.date_range(p.date.min(),p.date.max(),freq='MS') if (t-p.date.min()).days>7 and (p.date.max()-t).days>7]+[p.date.max()]
    ax.set_xticks(ticks);ax.set_xlim(p.date.min(),p.date.max());ax.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
    finish(fig,'11_opening_prediction_intervals','历史开盘预测及区间：最后80个回测样本',
        '模型由2022年之前的验证期选定，未因后期线性模型更优而换模。图中为2025年历史预测，不是当前市场预测。\n区间由此前252个已实现误差校准，并按预测前20个有效样本的波动率缩放。',['daily_prediction_intervals.csv'])


def monthly():
    obs=read('monthly_combined_observations.csv',('date',));p=read('monthly_prediction_intervals.csv',('date',))
    p=p[p.horizon.eq(1)];fig,axes=plt.subplots(1,2,figsize=(13,6))
    axes[0].plot(p.date,p.actual/1000,color=C['blue'],lw=1.7,label='实际月营收')
    axes[0].plot(p.date,p.prediction/1000,color=C['gold'],lw=1.5,ls='--',label='AR(1)逐期预测')
    axes[0].set(ylabel='营收（十亿新台币）',xlabel='营收所属月份',title='2022—2026年9月');axes[0].legend(fontsize=9);axes[0].grid(axis='y');axes[0].set_xticks(list(pd.date_range(p.date.min(),p.date.max(),freq='YS'))+[p.date.max()]);axes[0].set_xlim(p.date.min(),p.date.max());axes[0].xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
    scores=read('monthly_metrics.csv');names=['SeasonalNaive','GrowthPersistence','GrowthAR1','GrowthAR2Ridge'];xx=np.arange(4)
    for off,period,label,color in [(-.18,'2022-2025','2022—2025，48个月',C['blue']),(.18,'2026-01_to_09','2026年1—9月，9个月',C['gold'])]:
        g=scores[(scores.period==period)&scores.horizon.eq(1)].set_index('model')
        axes[1].bar(xx+off,g.loc[names,'mape_pct'],width=.36,label=label,color=color)
    axes[1].set_xticks(xx,['去年同月','延续增长','AR(1)','AR(2)岭'],fontsize=10);axes[1].set(ylabel='平均绝对百分比误差（%）',title='全部候选的后期成绩');axes[1].legend(fontsize=9);axes[1].grid(axis='y')
    finish(fig,'12_revenue_backtest','月营收预测的历史检验与2026年新增数据',
        '模型依据2018—2021年验证误差选定为AR(1)，未根据2026年成绩改选。仅使用当时已公布月份及以前的营收。\n2026年官方数字未经审计；历史序列不是逐期修订档案，9个月的新检验不足以证明长期稳定性。',['monthly_prediction_intervals.csv','monthly_metrics.csv'])
    future=read('future_revenue_forecasts.csv',('date',));future=future[future.selected]
    fig,axes=plt.subplots(1,2,figsize=(13.5,6.5))
    hist=obs[obs.date.ge('2025-07-01')]
    ax=axes[0];ax.plot(hist.date,hist.revenue_ntd_million/1000,color=C['blue'],lw=2,label='已公布营收')
    ax.fill_between(future.date,future.low95/1000,future.high95/1000,color=C['gold'],alpha=.15,label='95%经验区间')
    ax.fill_between(future.date,future.low80/1000,future.high80/1000,color=C['gold'],alpha=.28,label='80%经验区间')
    line_dates=pd.concat([hist.tail(1).date,future.date]);line_values=pd.concat([hist.tail(1).revenue_ntd_million,future.median_million_ntd])/1000
    ax.plot(line_dates,line_values,color=C['gold'],lw=2,marker='o',ls='--',label='中位数型点估计')
    for row in future.itertuples():ax.annotate(f'{row.date.month}月 {row.median_million_ntd/1000:.1f}',(row.date,row.median_million_ntd/1000),xytext=(0,12),textcoords='offset points',ha='center',fontsize=10)
    ax.set(ylabel='营收（十亿新台币）',title='2026-10-26发布的实验基线');ax.legend(fontsize=9,loc='upper left');ax.grid(axis='y');ax.set_xticks([hist.date.min(),pd.Timestamp('2026-01-01'),pd.Timestamp('2026-07-01'),future.date.max()]);ax.set_xlim(hist.date.min(),future.date.max()+pd.Timedelta(days=14));ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
    guidance=json.loads((ROOT/'sources/management_guidance_2026q4.json').read_text())
    lo=guidance['revenue_low_billion_usd']*guidance['fx_assumption_ntd_per_usd'];hi=guidance['revenue_high_billion_usd']*guidance['fx_assumption_ntd_per_usd'];point=future.median_million_ntd.sum()/1000
    axes[1].barh([0],[point],height=.45,color=C['blue']);axes[1].barh([1],[(lo+hi)/2],height=.45,color=C['gold'])
    axes[1].errorbar([(lo+hi)/2],[1],xerr=[[(hi-lo)/2],[(hi-lo)/2]],fmt='none',color='#242A30',capsize=7,lw=2)
    axes[1].set_yticks([0,1],['月度点估计之和','公司季度指引换算'],fontsize=10);axes[1].invert_yaxis();axes[1].set(xlabel='2026年第四季度营收（十亿新台币）',title='已公开季度指引的独立参照');axes[1].set_xlim(0,1980)
    axes[1].text(point+25,0,f'{point:.1f}',va='center');axes[1].text(hi+25,1,f'{lo:.1f}—{hi:.1f}',va='center',fontsize=9);axes[1].grid(axis='x')
    finish(fig,'13_future_revenue','尚未公布的营收估计、未来预测与公开指引',
        '10月为当期估计，11—12月为未来预测；只使用截至9月已公布的月营收，区间按各步长历史误差校准。\n公司指引为52.3—54.3十亿美元，按发布稿汇率假设31.8换算；指引范围不是统计区间。\n三个月点估计之和不是季度分布中位数，月度区间不可直接相加为季度预测区间。',['future_revenue_forecasts.csv','monthly_combined_observations.csv','sources/management_guidance_2026q4.json'])
    compare=pd.DataFrame([{'measure':'monthly_point_sum_billion_ntd','value':point},{'measure':'guidance_low_billion_ntd_at_31_8','value':lo},{'measure':'guidance_high_billion_ntd_at_31_8','value':hi},{'measure':'relative_gap_to_guidance_midpoint_pct','value':100*(point/((lo+hi)/2)-1)}]);compare.to_csv(OUT/'management_guidance_comparison.csv',index=False)
    daily=read('daily_interval_coverage.csv');monthly=read('monthly_interval_coverage.csv')
    fig,axes=plt.subplots(1,2,figsize=(13,5.8))
    for ax,title,sets in [(axes[0],'80%经验区间',80),(axes[1],'95%经验区间',95)]:
        values=[daily[(daily.period=='2022-2025')&daily.level.eq(sets)].coverage.iloc[0],monthly[(monthly.period=='2022-2025')&monthly.horizon.eq(1)&monthly.level.eq(sets)].coverage.iloc[0],monthly[(monthly.period=='2026-01_to_09')&monthly.horizon.eq(1)&monthly.level.eq(sets)].coverage.iloc[0]]
        ax.bar(range(3),np.array(values)*100,color=[C['blue'],C['gold'],C['pink']]);ax.axhline(sets,color=C['grey'],ls='--',label='名义覆盖率');ax.set_xticks(range(3),['日开盘\n901个样本','月营收2022—2025\n48个月','月营收2026\n9个月'],fontsize=10);ax.set(ylim=(0,105),ylabel='实际覆盖比例（%）',title=title);ax.legend(fontsize=9)
        for i,v in enumerate(values):ax.text(i,v*100+2,f'{v*100:.1f}%',ha='center')
    finish(fig,'14_interval_calibration','预测区间的实际覆盖率',
        '所有区间只用预测时已经实现的误差校准；月营收图示一步预测，其他步长完整结果保存在CSV。\n名义95%不代表保证覆盖95%；2026年月营收一步区间只覆盖8/9个月，样本仍很小。',['daily_interval_coverage.csv','monthly_interval_coverage.csv'])


def contact_sheets():
    paths=sorted(FIG.glob('*.png'))
    for offset in range(0,len(paths),4):
        sheet=Image.new('RGB',(1800,1400),'#e9edf0')
        for j,p in enumerate(paths[offset:offset+4]):
            im=Image.open(p).convert('RGB');im.thumbnail((880,670))
            x=(j%2)*900+(900-im.width)//2;y=(j//2)*700+15
            sheet.paste(im,(x,y))
        sheet.save(ROOT/f'qa_sheet_{offset//4+1}.png')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--font',type=Path,required=True);args=parser.parse_args()
    style(args.font);FIG.mkdir(exist_ok=True)
    theory();response_figures();powers();state();daily();monthly()
    (FIG/'index.json').write_text(json.dumps(INDEX,ensure_ascii=False,indent=2)+'\n')
    contact_sheets();print('Rendered',len(INDEX),'figures')


if __name__=='__main__':main()
