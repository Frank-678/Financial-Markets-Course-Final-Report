"""Audit core results independently; export scientific figures and reviewed chart rows."""
from pathlib import Path
import hashlib
import json
import datetime as dt
import textwrap
import numpy as np
import pandas as pd
from scipy import linalg, stats
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image, ImageOps, ImageDraw
import analyze_extension as a

R=Path(__file__).resolve().parent
O=R/'outputs'
F=R/'figures'
F.mkdir(exist_ok=True)
NAMES={'TSMC':'台积电','Samsung':'三星电子','Hua_Hong':'华虹半导体','GigaDevice':'兆易创新',
       'SMIC_H':'中芯国际港股','SMIC_A':'中芯国际A股','AMEC':'中微公司','NAURA':'北方华创'}

def combined_results():
    cs=[];ms=[]
    for prefix in ['all','comparison','robustness','revenue','information']:
        c=pd.read_csv(O/f'{prefix}_coefficients.csv');c['result_file']=prefix
        m=pd.read_csv(O/f'{prefix}_models.csv');m['result_file']=prefix
        cs.append(c);ms.append(m)
    c=pd.concat(cs,ignore_index=True);m=pd.concat(ms,ignore_index=True)
    ix=c.index[c.term.ne('const')&~c.family.str.endswith('_train')]
    c['BH_all_exploratory']=np.nan;c['Holm_all_exploratory']=np.nan
    c.loc[ix,'BH_all_exploratory']=a.adjust(c.loc[ix,'p'])
    c.loc[ix,'Holm_all_exploratory']=a.adjust(c.loc[ix,'p'],'Holm')
    c.to_csv(O/'combined_coefficients.csv',index=False)
    m.to_csv(O/'combined_models.csv',index=False)
    return c,m

def residualize(frame,y,xs):
    X=np.column_stack([np.ones(len(frame)),frame[xs].to_numpy(float)])
    b=linalg.lstsq(X,frame[y].to_numpy(float),lapack_driver='gelsy')[0]
    return frame[y].to_numpy(float)-X@b

def audit():
    daily=pd.read_csv(R/'data'/'extended_daily.csv',parse_dates=['date','release_date'])
    asian=pd.read_csv(R/'data'/'asian_open_panel.csv',parse_dates=['date','last_US_date'])
    balanced=pd.read_csv(R/'data'/'asian_balanced_panel.csv',parse_dates=['date','last_US_date'])
    assert not daily.date.duplicated().any()
    assert len(daily)==4024 and daily.date.iloc[-1]==pd.Timestamp('2025-12-31')
    assert not asian[['company','date']].duplicated().any()
    assert (asian.date>asian.last_US_date).all()
    assert balanced.groupby('date').company.nunique().eq(8).all()
    assert balanced.groupby('date').last_US_date.nunique().eq(1).all()
    assert balanced.us_sessions.eq(1).all()
    have=daily.release_date.notna()
    assert (daily.loc[have,'release_date']<daily.loc[have,'date']).all()
    cases=[]
    common=daily[daily.date.ge('2014-01-01')].dropna(subset=['ret','r_SPY','industry','yield10','fx_ret','G'])
    cases.append(('daily',common,'ret',['r_SPY','industry','yield10','fx_ret'],5))
    rev=pd.read_csv(R/'data'/'revenue_event_panel.csv',parse_dates=['date'])
    cases.append(('revenue',rev,'ret',['r_SPY','industry','acceleration10'],3))
    pol=pd.read_csv(R/'data'/'policy_robust_panel.csv',parse_dates=['date'])
    cases.append(('policy_path',pol,'ret',['target25','path10'],1))
    paired=pd.read_csv(R/'data'/'SMIC_paired_panel.csv',parse_dates=['date'])
    cases.append(('same_issuer',paired,'gap_difference',['r_SPY','industry','previous_ret_H','previous_ret_A','CNY_FX_A'],5))
    checks=[]
    for name,frame,y,xs,lag in cases:
        f=a.ols(frame,y,xs,lag)
        b=linalg.lstsq(f['X'],f['Y'],lapack_driver='gelsy')[0]
        err=float(np.max(np.abs(f['beta']-b)))
        assert err<1e-9
        assert np.linalg.eigvalsh(f['cov']).min()>-1e-10
        assert np.all(f['low']<=f['beta']) and np.all(f['high']>=f['beta'])
        # Independent HC3 calculation for sensitivity to the covariance convention.
        X=f['X']; inv=linalg.inv(X.T@X)
        h=np.einsum('ij,jk,ik->i',X,inv,X)
        scores=X*(f['resid']/(1-h))[:,None]
        hc3=inv@(scores.T@scores)@inv
        se=np.sqrt(np.diag(hc3))
        i=len(xs)
        checks.append(dict(case=name,n=f['n'],max_beta_difference_QR=err,
                           focal_term=xs[-1],beta=f['beta'][i],HAC_p=f['p'][i],
                           HC3_p=2*stats.t.sf(abs(f['beta'][i]/se[i]),f['n']-f['k'])))
    # Frisch--Waugh--Lovell cross-check for the displayed revenue update slope.
    v=rev.dropna(subset=['ret','r_SPY','industry','acceleration10']).copy()
    x=residualize(v,'acceleration10',['r_SPY','industry'])
    y=residualize(v,'ret',['r_SPY','industry'])
    f=a.ols(v,'ret',['r_SPY','industry','acceleration10'],lag=3)
    assert np.isclose(x@y/(x@x),f['beta'][-1],atol=1e-10)
    v['residual_update']=x;v['residual_return']=y
    v[['date','residual_update','residual_return','growth_yoy','acceleration10']].to_csv(O/'chart_revenue_FWL.csv',index=False)
    q=pol.dropna(subset=['ret','target25','path10']).copy()
    q['residual_path']=residualize(q,'path10',['target25'])
    q['residual_return']=residualize(q,'ret',['target25'])
    q[['date','residual_path','residual_return','path10','target25']].to_csv(O/'chart_policy_FWL.csv',index=False)
    inventory=[];excluded=[]
    for symbol in ['TSM','2330.TW','NVDA','ASML','AMD','INTC','0981.HK','1347.HK','688981.SS',
                   '688012.SS','002371.SZ','603986.SS','005930.KS']:
        p=a.load_prices(symbol)
        assert not p.date.duplicated().any()
        assert p.close.dropna().gt(0).all() and p.adj_close.dropna().gt(0).all()
        for date in p.loc[p.source_ohlc_inconsistent,'date']:
            excluded.append(dict(symbol=symbol,date=str(date.date()),reason='Source OHLC ordering inconsistent; price fields marked missing.'))
        clean=p.dropna(subset=['open','high','low','close'])
        # Source rounding tolerances are small relative to share prices.
        assert (clean.high+1e-5>=clean.low).all()
        assert (clean.high+1e-5>=clean.open).all() and (clean.high+1e-5>=clean.close).all()
        assert (clean.low-1e-5<=clean.open).all() and (clean.low-1e-5<=clean.close).all()
        inventory.append(dict(symbol=symbol,rows=len(p),source_bad_ohlc_rows=int(p.source_ohlc_inconsistent.sum()),first=str(p.date.min().date()),last=str(p.date.max().date())))
    pd.DataFrame(inventory).to_csv(O/'company_data_inventory.csv',index=False)
    pd.DataFrame(excluded).to_csv(O/'data_quality_exclusions.csv',index=False)
    report={'numerical_checks':checks,'issuer_count':11,'security_count':13,
            'raw_company_daily_rows':sum(x['rows'] for x in inventory),
            'balanced_dates':balanced.date.nunique(),'balanced_first':str(balanced.date.min().date()),
            'balanced_last':str(balanced.date.max().date()),'date_alignment_passed':True,
            'price_OHLC_checks_passed_after_exclusions':True,'source_inconsistent_rows':len(excluded),
            'revenue_announcement_timing_passed':True,
            'revenue_vintage':'Current historical revenue tables; not an archived point-in-time database.',
            'FX_publication':'Daily H.10 fixings are historical observations; strict price-only forecasts are reported separately.',
            'ASML_instrument':'US-listed ASML shares, not the Amsterdam closing price.',
            'SMIC_labels':'SMIC_H is a code label for Hong Kong-listed shares, not a legal H-share classification.',
            'modeling_scope':'Exploratory conditional associations and price-only temporal holdouts are distinguished.'}
    (O/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    return report

def export_figure(fig,name):
    if len(fig.axes)==1:
        ax=fig.axes[0]
        longest=max([len(t.get_text()) for t in ax.get_yticklabels()]+[0])
        fig.subplots_adjust(left=.40 if longest>23 else .19,right=.97,top=.86,bottom=.31)
    else:
        fig.subplots_adjust(left=.08,right=.98,top=.86,bottom=.29,wspace=.30)
    for ax in fig.axes:
        ax.set_xlabel(textwrap.fill(ax.get_xlabel(),width=65))
        ax.set_title(textwrap.fill(ax.get_title(),width=72),pad=14)
    for note in fig.texts:
        note.set_position((.10,.015))
    fig.savefig(F/(name+'.png'),dpi=190,bbox_inches='tight')
    fig.savefig(F/(name+'.svg'),bbox_inches='tight')
    plt.close(fig)

def scientific_figures(c,m):
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,
                         'axes.spines.right':False,'axes.grid':True,'grid.alpha':.18,
                         'axes.titleweight':'medium','svg.fonttype':'none'})
    blue='#2563A6'; gold='#BE8C28'; charcoal='#333333'
    # Actual period-specific estimates, with HAC confidence intervals.
    z=c[c.family.eq('balanced_companies')&c.term.eq('industry')].sort_values('beta')
    fig,ax=plt.subplots(figsize=(8.4,5.4))
    ax.errorbar(z.beta,np.arange(len(z)),xerr=[z.beta-z.low,z.high-z.beta],fmt='o',color=blue,capsize=4)
    ax.set_yticks(np.arange(len(z)),z.model.str.replace('_',' ').str.replace('SMIC H','SMIC HK',regex=False))
    ax.axvline(0,color=charcoal,lw=.8)
    ax.set_xlabel('Next Asian opening gap (pp) per 1 pp US sector excess return')
    ax.set_title('Common dates: semiconductor transmission coefficients')
    fig.text(.12,-.01,f'2020-08-13 to 2025-12-30; {int(z.n.iloc[0]):,} dates per security; 95% HAC intervals.\nControls: S&P 500 return and prior local stock return. Estimates are associations.',fontsize=9)
    export_figure(fig,'01_balanced_transmission')
    z=pd.read_csv(O/'incremental_sector_contribution.csv').query("scope=='balanced'").sort_values('test_aug_r2')
    fig,ax=plt.subplots(figsize=(8.4,5.4));yy=np.arange(len(z))
    ax.barh(yy-.17,z.test_base_r2*100,height=.32,color=gold,label='Market + previous return')
    ax.barh(yy+.17,z.test_aug_r2*100,height=.32,color=blue,label='Plus semiconductor sector')
    ax.set_yticks(yy,z.company.str.replace('_',' ').str.replace('SMIC H','SMIC HK',regex=False));ax.axvline(0,color=charcoal,lw=.8)
    ax.set_xlabel('Holdout R-squared x 100; training-mean benchmark')
    ax.set_title('2022-2025 holdout: incremental sector information')
    ax.legend(loc='lower right',frameon=False)
    fig.text(.12,-.01,f'Same {int(z.test_n.iloc[0])} target sessions for all eight securities; trained on {int(z.train_n.iloc[0])} earlier sessions.\nNegative values indicate larger errors than the historical-mean forecast.',fontsize=9)
    export_figure(fig,'02_holdout_comparison')
    z=c[c.family.eq('revenue_peer_sector')&c.term.eq('acceleration10')].copy()
    labels={'ret':'TSMC','r_ASML':'ASML','r_NVDA':'Nvidia','r_AMD':'AMD','r_INTC':'Intel'}
    z['name']=z.outcome.map(labels);z=z.sort_values('beta')
    fig,ax=plt.subplots(figsize=(8.4,4.7))
    ax.errorbar(z.beta,np.arange(len(z)),xerr=[z.beta-z.low,z.high-z.beta],fmt='o',color=blue,capsize=4)
    ax.set_yticks(np.arange(len(z)),z.name);ax.axvline(0,color=charcoal,lw=.8)
    ax.set_xlabel('Announcement-day return (pp) per +10 pp update in TSMC revenue YoY growth')
    ax.set_title('Revenue updates, conditional on market and sector returns')
    fig.text(.12,-.01,'142 announcements, 2014-2025; 95% HAC intervals.\nUpdate = current reported YoY growth minus preceding month; not analyst-consensus surprise.',fontsize=9)
    export_figure(fig,'03_revenue_updates')
    z=c[c.family.eq('policy_path')&c.term.eq('path10')&c.model.str.startswith('target_and_path')&c.outcome.isin(['ret','r_SOXX','r_NVDA','r_ASML'])].copy()
    z['name']=z.outcome.map({'ret':'TSMC','r_SOXX':'SOXX','r_NVDA':'Nvidia','r_ASML':'ASML'})
    z=z.sort_values('beta')
    fig,ax=plt.subplots(figsize=(8.4,4.7))
    ax.errorbar(z.beta,np.arange(len(z)),xerr=[z.beta-z.low,z.high-z.beta],fmt='o',color=blue,capsize=4)
    ax.set_yticks(np.arange(len(z)),z.name);ax.axvline(0,color=charcoal,lw=.8)
    ax.set_xlabel('Full-day stock return (pp) per +10 bp quarterly futures rate revision')
    ax.set_title('Policy-event path revisions, controlling for current target surprise')
    fig.text(.12,-.01,'133 US trading-day events, 2010-2025; 95% HAC intervals.\nFutures changes use FOMC communication windows; stocks use the full trading day.\nEurodollar/SOFR instrument transition occurs in 2022 in USMPD.',fontsize=9)
    export_figure(fig,'04_policy_path')
    rev=pd.read_csv(O/'chart_revenue_FWL.csv')
    pol=pd.read_csv(O/'chart_policy_FWL.csv')
    fig,axs=plt.subplots(1,2,figsize=(12.5,4.8))
    rev_beta=float(c.loc[c.family.eq('revenue_peer_sector')&c.model.eq('ret_acceleration10')&c.term.eq('acceleration10'),'beta'].iloc[0])
    path_beta=float(c.loc[c.family.eq('policy_path')&c.model.eq('target_and_path_ret')&c.term.eq('path10'),'beta'].iloc[0])
    for ax,frame,x,y,slope,title,xlab in [
      (axs[0],rev,'residual_update','residual_return',rev_beta,f'Revenue announcement residuals (n={len(rev)})','Revenue-growth update, in 10 pp units'),
      (axs[1],pol,'residual_path','residual_return',path_beta,f'Policy event residuals (n={len(pol)})','Futures implied rate revision, in 10 bp units')]:
        ax.scatter(frame[x],frame[y],s=16,alpha=.55,color=blue)
        xx=np.array([frame[x].min(),frame[x].max()]);ax.plot(xx,xx*slope,color=charcoal,lw=1.3)
        ax.axhline(0,color=charcoal,lw=.6,alpha=.4);ax.axvline(0,color=charcoal,lw=.6,alpha=.4)
        ax.set_title(title,fontsize=11);ax.set_xlabel(xlab);ax.set_ylabel('Return residual (pp)')
    fig.text(.1,-.01,'Frisch-Waugh-Lovell residual plots. Left: remove S&P 500 and SOXX excess returns.\nRight: remove current target surprise. Lines show fitted slopes; these are conditional associations.',fontsize=9)
    fig.tight_layout();export_figure(fig,'05_information_residuals')
    z=m[m.family.eq('daily_conditional')&m.model.isin(['rate_only','market','market_sector','market_sector_macro','growth_interaction'])]
    labels={'rate_only':'Treasury yield only','market':'S&P 500 only','market_sector':'Market + sector',
            'market_sector_macro':'Market + sector + yield + FX','growth_interaction':'Plus growth and interaction'}
    fig,ax=plt.subplots(figsize=(8.4,4.6))
    ax.barh(z.model.map(labels),100*z.r2,color=blue)
    for i,v in enumerate(z.r2):ax.text(100*v+.6,i,f'{100*v:.2f}',va='center')
    ax.set_xlim(0,70);ax.set_xlabel('Same-sample conditional R-squared x 100')
    ax.set_title('TSMC daily return: explanatory contributions')
    fig.text(.12,-.01,'2,925 common daily observations, 2014-2025.\nContemporaneous conditional fits are not forecasts or causal variance shares.',fontsize=9)
    export_figure(fig,'06_daily_controls')
    # A visual review contact sheet; also retained as a compact figure index.
    paths=sorted(F.glob('0[1-6]_*.png'))
    thumbs=[]
    for path in paths:
        img=Image.open(path).convert('RGB');img.thumbnail((670,450))
        canvas=Image.new('RGB',(700,480),'white');canvas.paste(img,((700-img.width)//2,15))
        ImageDraw.Draw(canvas).text((12,458),path.name,fill='black')
        thumbs.append(canvas)
    contact=Image.new('RGB',(1400,480*((len(thumbs)+1)//2)),'#dddddd')
    for i,img in enumerate(thumbs):contact.paste(img,((i%2)*700,(i//2)*480))
    contact.save(F/'contact-sheet.png')

def inline_rows():
    snapshot=dt.datetime.now(dt.timezone.utc).isoformat()
    source={'label':'公开行情、公司月度营收和旧金山联储事件数据；本次计算',
            'files':[{'label':'finance_study/extension/outputs/combined_coefficients.csv'},
                     {'label':'finance_study/extension/outputs/validation.json'}],
            'caveats':['所有结果为探索估计；同期控制模型与开盘前信息的留出检验分别标注。',
                       '营收更新指同比增速相对上月的变化，不是分析师预期差。']}
    z=pd.read_csv(O/'incremental_sector_contribution.csv').query("scope=='balanced'").sort_values('test_aug_r2',ascending=False)
    rows=[]
    for _,r in z.iterrows():
        for label,key in [('大盘与前期收益','test_base_r2'),('加入半导体行业因素','test_aug_r2')]:
            rows.append({'企业':NAMES[r.company],'模型':label,'样本外R2':round(r[key]*100,4),'测试日期数':int(r.test_n)})
    b=dict(schemaVersion=1,id='semiconductor-holdout-comparison',queryId='balanced_price_only_holdout',
           title='相同留出日期：半导体行业信息的预测增量',
           description=f'2022—2025年{int(z.test_n.iloc[0])}个共同开盘日期；模型仅用2021年末以前{int(z.train_n.iloc[0])}个共同日期训练。',
           chart={'type':'horizontalBar','x':'企业','y':'样本外R2','series':'模型','showXAxisLabel':False,
                  'yLabel':'样本外R² ×100（训练期均值为基准）','showValues':True},rows=rows,
           source=source,generatedAt=snapshot,height=500)
    (O/'inline-holdout.json').write_text(json.dumps(b,ensure_ascii=False,indent=2))
    for name,x,y,title,desc,xlab,ylab in [
      ('revenue','residual_update','residual_return','营收公告：增长信息更新与台积电收益',
       '2014—2025年142次公告；两变量均剔除美股大盘与半导体行业共同波动。',
       '营收同比增速更新（10个百分点，残差）','台积电公告日收益残差（百分点）'),
      ('policy','residual_path','residual_return','政策公告：利率期货预期修正与台积电收益',
       '2010—2025年133个美国交易日事件；剔除当次目标利率意外。期货为公告窗口变化，股票为全日收益。',
       '期货隐含利率上修（10基点，残差）','台积电当日收益残差（百分点）')]:
        f=pd.read_csv(O/f'chart_{name}_FWL.csv')
        rows=[{'公告日期':r.date,'横轴':round(float(r[x]),6),'收益残差':round(float(r[y]),6)} for _,r in f.iterrows()]
        b=dict(schemaVersion=1,id='semiconductor-'+name+'-information',queryId=name+'_FWL_projection',
               title=title,description=desc,chart={'type':'scatter','x':'横轴','y':'收益残差',
               'xLabel':xlab,'yLabel':ylab},rows=rows,source=source,generatedAt=snapshot,height=390)
        (O/f'inline-{name}.json').write_text(json.dumps(b,ensure_ascii=False,indent=2))

def main():
    c,m=combined_results();report=audit();scientific_figures(c,m);inline_rows()
    print(json.dumps({'model_specifications':len(m),'full_sample_nonconstant_coefficients':int((~c.family.str.endswith('_train')&c.term.ne('const')).sum()),
                      'issuer_count':report['issuer_count'],'securities':report['security_count'],
                      'raw_company_daily_rows':report['raw_company_daily_rows'],
                      'checks':report['numerical_checks']},ensure_ascii=False,indent=2))

if __name__=='__main__':main()
