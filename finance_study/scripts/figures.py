from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from analyze import bond_price

ROOT=Path(__file__).resolve().parents[1]; DATA=ROOT/'data'; OUT=ROOT/'outputs'; FIG=ROOT/'figures'
FIG.mkdir(exist_ok=True)
font_candidates=list((ROOT/'fonts').glob('*.otf'))+list(Path('/root/.local/share/fonts/finance_review').glob('*.otf'))
for font in font_candidates:fm.fontManager.addfont(str(font))
plt.rcParams.update({'font.family':['Noto Sans CJK SC','DejaVu Sans'], 'font.size':9,
 'axes.spines.top':False,'axes.spines.right':False,'axes.labelcolor':'#243342',
 'axes.titleweight':'medium','axes.titlesize':10,'grid.color':'#DCE2E8','grid.linewidth':.55,
 'axes.axisbelow':True,'figure.facecolor':'white','savefig.facecolor':'white',
 'legend.frameon':False,'axes.unicode_minus':False})
C=['#173F66','#008879','#CC6C36','#7C6AA4','#6F879B','#A66A80','#5C8F52']
meta=[]
d=pd.read_csv(DATA/'daily_panel.csv',parse_dates=['date']).set_index('date')
a=pd.read_csv(DATA/'auction_event_panel.csv',parse_dates=['date']);m=a[a.tenor==10].copy()
f=pd.read_csv(DATA/'fred_combined.csv',parse_dates=['date']).set_index('date')
s=json.loads((OUT/'summary.json').read_text())
ann=pd.read_csv(OUT/'annual_market_statistics.csv',index_col=0)

def save(fig,num,title,note=''):
    fig.tight_layout(pad=1.2)
    path=FIG/f'fig_{num:02d}.png';fig.savefig(path,dpi=230,bbox_inches='tight');plt.close(fig)
    meta.append({'number':num,'title':title,'file':path.name,'note':note})

fig,ax=plt.subplots(3,1,figsize=(7.2,6.0),sharex=True)
ax[0].plot(f.index,f.DFEDTARU,color=C[0],lw=1);ax[0].set_ylabel('目标区间上限（%）')
ax[1].plot(f.index,f.DGS2,label='2年',color=C[1],lw=.8);ax[1].plot(f.index,f.DGS10,label='10年',color=C[0],lw=.8);ax[1].set_ylabel('国债收益率（%）');ax[1].legend(ncol=2)
ax[2].plot(d.index,d.adj_close/d.adj_close.iloc[0]*100,color=C[2],lw=1);ax[2].set_yscale('log');ax[2].set_ylabel('TSM复权价格指数\n首日=100，对数刻度')
for x in ax:x.grid(True,alpha=.7)
save(fig,1,'美联储政策利率 国债收益率与台积电价格的长期变化','2010—2025年；各变量分面绘制，价格指数为对数刻度。')

fig,ax=plt.subplots(figsize=(6.8,3.6))
for i,date in enumerate(['2019-12-31','2020-12-31','2022-12-30','2025-12-31']):
 vals=f.loc[pd.Timestamp(date),['DGS2','DGS5','DGS10','DGS30']].astype(float)
 ax.plot([2,5,10,30],vals,marker='o',label=date,color=C[i])
ax.set(xlabel='剩余期限（年）',ylabel='平价国债收益率（%）');ax.legend(ncol=2);ax.grid()
save(fig,2,'不同日期的国债收益率期限结构')

fig,ax=plt.subplots(figsize=(6.8,3.6))
terms=[2,3,5,7,10,20,30]
bp=ax.boxplot([a.loc[a.tenor==t,'btc'] for t in terms],tick_labels=[str(t) for t in terms],patch_artist=True,showfliers=True,flierprops={'markersize':2})
for b in bp['boxes']:b.set_facecolor('#D5E4EF')
ax.set(xlabel='当期发行期限组（年）',ylabel='投标倍数（倍）');ax.grid(axis='y')
save(fig,3,'各期限常规国债拍卖的投标倍数分布','20年期自2020年恢复发行后起算，其余期限覆盖2010—2025年。')

g=m.groupby(m.date.dt.year)[['dealer_share','direct_share','indirect_share']].mean()
fig,ax=plt.subplots(figsize=(7.0,3.7));bottom=np.zeros(len(g))
for i,(col,label) in enumerate(zip(g.columns,['一级交易商','直接投标者','间接投标者'])):
 ax.bar(g.index,g[col],bottom=bottom,label=label,color=C[i],width=.75);bottom+=g[col]
ax.set(xlabel='年份',ylabel='竞争性获配份额（%）',ylim=(0,105));ax.legend(ncol=3,loc='upper center',bbox_to_anchor=(.5,1.16))
save(fig,4,'十年期国债拍卖投资者获配结构','各年逐场算术平均；分母为竞争性获配总额。间接投标者包含境内和境外投资者。')

fig,ax=plt.subplots(figsize=(7,3.6))
ax.plot(m.date,m.high_yield,label='拍卖边际中标收益率',color=C[0],lw=.9)
ax.plot(d.index,d.DGS10,label='十年期日度收益率参考值',color=C[2],lw=.65,alpha=.7)
ax.set(ylabel='收益率（%）',xlabel='日期');ax.legend();ax.grid()
save(fig,5,'拍卖边际中标收益率与二级市场日度参考收益率','日度参考值属于恒定期限收益率；二者差额不作为拍卖前WI尾差。')

fig,ax=plt.subplots(figsize=(6.8,3.8))
for i,t in enumerate(terms):
 z=a[a.tenor==t];ax.scatter(z.offer_bn,z.btc,s=9,alpha=.45,label=f'{t}年',color=C[i])
ax.set(xlabel='公告发行面额（十亿美元）',ylabel='投标倍数（倍）');ax.legend(ncol=4,fontsize=8);ax.grid()
save(fig,6,'发行规模与投标倍数的联合分布','不同期限分色；散点关系同时包含供给规模和市场环境差异。')

fig,ax=plt.subplots(figsize=(6.8,3.5))
ax.hist(m.high_median_bp,bins=18,color=C[0],edgecolor='white');ax.set(xlabel='边际收益率减中位中标收益率（基点）',ylabel='拍卖场次');ax.grid(axis='y')
save(fig,7,'十年期拍卖中标收益率分布宽度','该指标刻画中标报价分布，不等同于拍卖收益率相对事前WI收益率的尾差。')

ev=pd.read_csv(OUT/'event_paths_long.csv',parse_dates=['event_date'])
fig,ax=plt.subplots(figsize=(6.8,3.8))
for col,(group,label) in enumerate([('above_recent_mean','投标倍数高于近期均值'),('below_recent_mean','投标倍数低于近期均值')]):
 e=ev[ev.group==group].pivot(index='event_date',columns='h',values='rel_spy').dropna()
 car=e.cumsum(axis=1);mean=car.mean();se=car.std()/np.sqrt(len(car));crit=stats.t.ppf(.975,len(car)-1)
 ax.plot(mean.index,mean,label=f'{label}（n={len(e)}）',color=C[col],marker='o',ms=3)
 ax.fill_between(mean.index,mean-crit*se,mean+crit*se,color=C[col],alpha=.12)
ax.axvline(0,color='#777',ls='--',lw=.7);ax.axhline(0,color='#777',lw=.6)
ax.set(xlabel='相对拍卖日的美股交易日',ylabel='累计相对SPY对数收益（百分点）');ax.legend(fontsize=8);ax.grid()
save(fig,8,'拍卖日前后台积电相对大盘的累计收益','从事件日-3前一收盘起累计；阴影为逐点95%区间，不是联合置信带。')

def scatterfit(ax,x,y,color=C[0]):
 z=pd.DataFrame({'x':x,'y':y}).dropna();ax.scatter(z.x,z.y,s=13,alpha=.55,color=color)
 b=np.polyfit(z.x,z.y,1);xx=np.linspace(z.x.min(),z.x.max(),100);ax.plot(xx,np.polyval(b,xx),color=C[2],lw=1.2);ax.grid()
fig,ax=plt.subplots(figsize=(6.8,3.6));scatterfit(ax,m.btc_z,m.dy_DGS10)
ax.set(xlabel='投标倍数相对过去24场的标准化偏离',ylabel='当日十年期参考收益率变化（基点）')
save(fig,9,'拍卖投标倍数与国债日度收益率变化','拟合线为未控制其他因素的描述性线性拟合。')
fig,ax=plt.subplots(figsize=(6.8,3.6))
z=m[['btc_z','ret','fed_lag']].dropna();p=ax.scatter(z.btc_z,z.ret,c=z.fed_lag,cmap='viridis',s=19,alpha=.8)
fig.colorbar(p,ax=ax,label='拍卖前政策利率上限（%）');ax.axhline(0,color='#999',lw=.7);ax.grid();ax.set(xlabel='投标倍数标准化偏离',ylabel='TSM当日对数总收益（%）')
save(fig,10,'不同政策利率环境中的拍卖指标与台积电收益')

reg=pd.read_csv(OUT/'primary_regressions.csv');labels={'yield':'十年期收益率变化（bp）','tsm':'TSM收益（%）','market_adjusted':'TSM相对SPY（百分点）','taiwan_gap':'台股次日开盘缺口（%）'}
fig,axes=plt.subplots(1,2,figsize=(7.4,3.9),sharey=True)
for ax,term,title in zip(axes,['btc_z','interaction'],['投标倍数系数','投标倍数×政策利率']):
 z=reg[reg.term==term].reset_index(drop=True)
 ax.errorbar(z.coefficient,np.arange(len(z)),xerr=[z.coefficient-z.lo,z.hi-z.coefficient],fmt='o',color=C[0],capsize=3)
 ax.axvline(0,color='#888',ls='--',lw=.8);ax.set_yticks(range(len(z)),[labels[x] for x in z.model],fontsize=8);ax.set_title(title);ax.grid(axis='x')
save(fig,11,'主要模型的系数及95%置信区间','样本量和单位见回归表；各面板横轴单位随被解释变量变化，不比较绝对长度。')

res=s['main_regressions']['tsm'];names=res['names'];V=np.array(res['cov']);i=names.index('btc_z');j=names.index('interaction')
xx=np.linspace(.25,5.5,100);val=res['coefficients']['btc_z']+xx*res['coefficients']['interaction']
se=np.sqrt(V[i,i]+xx**2*V[j,j]+2*xx*V[i,j]);crit=stats.t.ppf(.975,res['n']-res['k'])
fig,ax=plt.subplots(figsize=(6.8,3.6));ax.plot(xx,val,color=C[0]);ax.fill_between(xx,val-crit*se,val+crit*se,color=C[0],alpha=.15)
ax.axhline(0,color='#888',ls='--',lw=.7);ax.set(xlabel='拍卖前政策利率上限（%）',ylabel='1单位标准化投标倍数对应的\nTSM收益差异（百分点）');ax.grid()
save(fig,12,'拍卖指标与台积电收益关联的政策状态差异','模型边际关联及逐点95%区间；政策利率为事前已知状态，不是政策意外。')

fig,ax=plt.subplots(figsize=(7.0,3.6));x=np.arange(len(ann));w=.26
ax.bar(x-w,ann.ret_simple_pct,width=w,label='TSM美元总收益',color=C[0]);ax.bar(x,ann.fx_ret_simple_pct,width=w,label='新台币/美元变动',color=C[1]);ntd=100*np.expm1((np.log1p(ann.ret_simple_pct/100)+np.log1p(ann.fx_ret_simple_pct/100)))
ax.bar(x+w,ntd,width=w,label='折算新台币总收益',color=C[2]);ax.set_xticks(x,ann.index,rotation=45);ax.set_ylabel('年度变动（%）');ax.legend(ncol=3,fontsize=8);ax.grid(axis='y')
save(fig,13,'台积电收益的美元口径与新台币口径分解','汇率采用估值日最近可得观测；2010年自首个样本交易日起算。')

fig,ax=plt.subplots(figsize=(7.1,3.6));yrs=sorted(d.index.year.unique())
bp=ax.boxplot([d.loc[d.index.year==y,'cross_time_ratio_pct'].dropna() for y in yrs],tick_labels=[str(y) for y in yrs],patch_artist=True,showfliers=False)
for x in bp['boxes']:x.set_facecolor('#D5E4EF')
ax.set_xticklabels(ax.get_xticklabels(),rotation=45);ax.set_ylabel('跨时点相对价格比（%）');ax.axhline(0,color='#999',lw=.7);ax.grid(axis='y')
save(fig,14,'台积电两地跨时点相对价格比的年度分布','美国收盘、同日或此前最近台湾收盘及纽约午间汇率；不能解释为可同步成交的套利利润。')

fig,ax=plt.subplots(figsize=(6.8,3.6));scatterfit(ax,m.ret,m.tw_next_gap,color=C[1]);ax.set(xlabel='拍卖日TSM收益（%）',ylabel='台湾下一交易日开盘缺口（%）')
save(fig,15,'美国交易日收益与台湾下一交易日开盘反应','按真实交易日映射；这一图包含整日共同消息，不单独归因于拍卖。')

mp=pd.read_csv(DATA/'fomc_event_panel.csv')
fig,ax=plt.subplots(figsize=(6.8,3.6));scatterfit(ax,mp.mps_z,mp.ret);ax.set(xlabel='正交化政策意外（样本标准差单位）',ylabel='TSM公告日总收益（%）')
save(fig,16,'政策意外与台积电公告日收益','实际可下载的政策意外文件截至2023年；股价为日度，政策意外源于30分钟期货窗口。')

rev=pd.read_csv(DATA/'tsmc_monthly_revenue.csv',parse_dates=['date']).set_index('date');yoy=100*(rev.revenue_ntd_million/rev.revenue_ntd_million.shift(12)-1)
fig,axes=plt.subplots(2,1,figsize=(7,4.7),sharex=True)
axes[0].plot(rev.index,rev.revenue_ntd_million/1000,color=C[0]);axes[0].set_ylabel('月营收（十亿新台币）')
axes[1].plot(yoy.index,yoy,color=C[1]);axes[1].axhline(0,color='#999',lw=.7);axes[1].set_ylabel('同比增长（%）')
for ax in axes:ax.grid()
save(fig,17,'台积电合并月营收及同比增长','2013—2025年，共156个月；2013年起统一为合并口径。')

fig,ax=plt.subplots(figsize=(6.8,3.6));yy=np.linspace(.005,.09,160)
for i,n in enumerate([2,10,30]):ax.plot(yy*100,[bond_price(v,c=.045,years=n) for v in yy],label=f'{n}年',color=C[i])
ax.set(xlabel='到期收益率（%）',ylabel='每100面值债券价格');ax.legend();ax.grid()
save(fig,18,'不同期限固定票息债券的价格与收益率关系','模型演算：面值100，年票息4.5%，半年付息；用于解释期限风险。')

th=s['theory'];delta=np.linspace(-.02,.02,160);p0=th['price'];D=th['modified_duration'];cv=th['convexity']
fig,ax=plt.subplots(figsize=(6.8,3.6));ax.plot(delta*10000,[100*(bond_price(.04519+x)/p0-1) for x in delta],color=C[0],label='现金流精确定价')
ax.plot(delta*10000,-100*D*delta,color=C[2],ls='--',label='久期近似');ax.plot(delta*10000,100*(-D*delta+.5*cv*delta**2),color=C[1],ls=':',label='久期与凸性近似')
ax.set(xlabel='收益率变化（基点）',ylabel='价格变化（%）');ax.legend();ax.grid()
save(fig,19,'债券久期与凸性近似的数值比较','模型演算；基准收益率4.519%，面值100，年票息4.5%，剩余10年，半年付息。')

rf=np.arange(2,6.01,.5);growth=np.arange(1,5.01,.5)
val=np.array([[1/((r+5-g)/100) for r in rf] for g in growth])
fig,ax=plt.subplots(figsize=(6.8,3.8));im=ax.imshow(val,origin='lower',aspect='auto',cmap='Blues');fig.colorbar(im,ax=ax,label='每1单位预期股利对应价格')
ax.set_xticks(range(len(rf)),[f'{v:g}' for v in rf]);ax.set_yticks(range(len(growth)),[f'{v:g}' for v in growth]);ax.set(xlabel='无风险利率（%）',ylabel='长期股利增长率（%）')
save(fig,20,'股票定价中利率与增长预期的共同作用','Gordon模型情景：股权风险溢价5%，下一期股利1；不作为台积电目标价。')

fig,axes=plt.subplots(1,3,figsize=(7.4,3.3))
for ax,month in zip(axes,['2022-03','2023-07','2024-09']):
 z=f.loc[month,'DFF'].dropna();ax.step(z.index.day,z,where='post',color=C[0]);ax.set_title(f'{month}\n月均EFFR={z.mean():.4f}%\n复算结算指数={100-z.mean():.4f}')
 ax.set_xlabel('日历日');ax.grid()
axes[0].set_ylabel('有效联邦基金利率（%）')
save(fig,21,'联邦基金期货结算指数的月内加权机制','以FRED日历日EFFR复算100减月均利率；不是历史市场期货报价。')

fig,axes=plt.subplots(2,1,figsize=(7,4.6),sharex=True)
axes[0].plot(d.index,d.close_ZN_F,color=C[0],lw=.8);axes[0].set_ylabel('十年期国债近月连续报价')
axes[1].plot(d.index,d.DGS10,color=C[2],lw=.8);axes[1].set_ylabel('十年期收益率（%）')
for ax in axes:ax.grid()
save(fig,22,'国债期货连续报价与现券收益率','连续合约含换月影响，仅作为报价背景；不据此计算可实现套保收益。')

# An explicitly specified teaching scenario with daily variation margin.
path=np.array([110,109.5,109,108,107,108.5,110,111]);q=1000;capital=5000;required=4000
equity=capital+q*(path-path[0]);deficit=np.maximum(required-equity,0)
fig,axes=plt.subplots(2,1,figsize=(6.8,4.4),sharex=True)
axes[0].plot(range(len(path)),path,marker='o',color=C[0]);axes[0].set_ylabel('假设期货价格（点）')
axes[1].plot(range(len(path)),equity,label='未补资账户权益',marker='o',color=C[1]);axes[1].axhline(required,label='假设维持保证金',ls='--',color=C[2]);axes[1].fill_between(range(len(path)),equity,required,where=equity<required,color=C[2],alpha=.2)
axes[1].set(xlabel='交易日序号',ylabel='美元');axes[1].legend(fontsize=8)
for ax in axes:ax.grid()
save(fig,23,'逐日结算下的价格路径与追加资金需求','纯规则情景：1点=1000美元，初始权益5000，维持保证金4000；不代表实际合约保证金标准。')

fig,ax=plt.subplots(figsize=(6.8,3.5))
usd=np.linspace(0,.07,100)
for i,dom in enumerate([.01,.02,.03]):ax.plot(usd*100,32*(1+dom*.5)/(1+usd*.5),color=C[i],label=f'新台币利率{dom*100:g}%')
ax.set(xlabel='美元利率（%）',ylabel='半年远期新台币/美元');ax.legend();ax.grid()
save(fig,24,'利率平价下利差与远期汇率的关系','无套利模型演算：即期32新台币/美元，期限半年，忽略交易成本和信用差异。')

fig,ax=plt.subplots(figsize=(7,3.7))
cover=[];labs=[]
for k in ['DGS10','DFF','DEXTAUS','SOFR','WALCL']:
 labs.append(k);cover.append(f[k].groupby(f.index.year).count().reindex(ann.index).fillna(0).to_numpy())
im=ax.imshow(np.array(cover),aspect='auto',cmap='Blues');ax.set_yticks(range(len(labs)),labs);ax.set_xticks(range(len(ann)),ann.index,rotation=45);fig.colorbar(im,ax=ax,label='各年非缺失观测数')
save(fig,25,'主要宏观序列的数据覆盖','频率不同：DFF为日历日，WALCL为周度，SOFR自2018年起有公开历史。')

fig,axes=plt.subplots(1,2,figsize=(7.2,3.5))
y=np.array([4.00,4.05,4.08,4.12]);q=np.array([30,25,35,30]);cum=q.cumsum()
axes[0].step(y,cum,where='post',color=C[0],lw=1.5);axes[0].scatter(y,cum,color=C[0],s=18);axes[0].axhline(100,color=C[2],ls='--',label='竞争性发行量100');axes[0].set(xlabel='投标收益率（%）',ylabel='累计投标量');axes[0].legend(fontsize=8)
axes[1].plot(yy*100,[bond_price(v,c=.04) for v in yy],color=C[1]);axes[1].axvline(4.12,color=C[2],ls='--');axes[1].set(xlabel='收益率（%）',ylabel='统一结算价格（每100面值）')
for ax in axes:ax.grid()
save(fig,26,'统一价格拍卖从数量排序到边际定价','规则演算：投标量依次30、25、35、30，总量120；发行100，边际档获配10/30。')

(FIG/'figure_catalog.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2))
print('figures',len(meta))
