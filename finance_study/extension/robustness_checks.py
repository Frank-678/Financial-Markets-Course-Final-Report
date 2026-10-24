"""Robustness and incremental predictive contribution; retain all results."""
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
import analyze_extension as a

R=Path(__file__).resolve().parent
O=R/'outputs'

def loss_comparison(y,base,aug,lag=5):
    # Diebold-Mariano style HAC mean-loss comparison for fixed trained models.
    loss=(y-base)**2-(y-aug)**2
    f=a.ols(pd.DataFrame({'loss':loss}),'loss',[],lag=lag)
    return dict(mean_squared_loss_reduction=loss.mean(),p_two_sided=f['p'][0],
                loss_reduction_low=f['low'][0],loss_reduction_high=f['high'][0])

def incremental():
    allp=pd.read_csv(R/'data'/'asian_open_panel.csv',parse_dates=['date'])
    balanced=pd.read_csv(R/'data'/'asian_balanced_panel.csv',parse_dates=['date'])
    records=[]
    for scope,p in [('long',allp),('balanced',balanced)]:
        for name,z in p.groupby('company'):
            xs=['r_SPY','previous_ret'];aug=xs+['industry']
            z=z.dropna(subset=['gap']+aug).sort_values('date')
            tr=z[z.date<=a.SPLIT];te=z[z.date>a.SPLIT]
            f=a.ols(z,'gap',aug)
            b=a.ols(z,'gap',xs)
            train_base=a.ols(tr,'gap',xs);train_aug=a.ols(tr,'gap',aug)
            yp=np.column_stack([np.ones(len(te)),te[xs].to_numpy()])@train_base['beta']
            yq=np.column_stack([np.ones(len(te)),te[aug].to_numpy()])@train_aug['beta']
            y=te.gap.to_numpy()
            mb=np.mean((y-yp)**2);mq=np.mean((y-yq)**2)
            bench=np.mean((y-tr.gap.mean())**2)
            row=dict(scope=scope,company=name,n=len(z),start=str(z.date.min().date()),end=str(z.date.max().date()),
                     train_n=len(tr),test_n=len(te),beta_sector=f['beta'][-1],low=f['low'][-1],high=f['high'][-1],
                     raw_p=f['p'][-1],incremental_r2=f['r2']-b['r2'],
                     test_base_r2=1-mb/bench,test_aug_r2=1-mq/bench,
                     test_incremental_r2=(mb-mq)/bench,rmse_reduction_percent=100*(1-np.sqrt(mq/mb)))
            row.update(loss_comparison(y,yp,yq))
            records.append(row)
    tab=pd.DataFrame(records)
    tab['BH_predictive_p']=a.adjust(tab.p_two_sided)
    tab.to_csv(O/'incremental_sector_contribution.csv',index=False)

def policy_robustness():
    raw=pd.read_excel(R/'raw'/'USMPD.xlsx',sheet_name='Monetary Events').rename(columns={'Date':'date'})
    raw['date']=pd.to_datetime(raw.date)
    e=pd.read_csv(R/'data'/'policy_event_panel.csv',parse_dates=['date'])
    d=pd.read_csv(R/'data'/'extended_daily.csv',parse_dates=['date'])
    assert {'Unscheduled','MP1','ED4'}.issubset(e.columns)
    e=e.merge(d[['date','r_SPY']],on='date',how='left',validate='one_to_one')
    e['target25']=e.MP1/.25
    e['path10']=e.ED4/.1
    e['TSM_relative']=e.ret-e.r_SPY
    e['TSM_vs_sector']=e.ret-e.r_SOXX
    masks={
      'all2010_2025':pd.Series(True,index=e.index),
      'since2014':e.date.ge('2014-01-01'),
      'scheduled_only':e.Unscheduled.eq(0),
      'exclude2020':e.date.dt.year.ne(2020),
      'exclude5_largest_surprises':~e.surprise10.abs().rank(method='first',ascending=False).le(5),
      'pre2018':e.date.lt('2018-01-01'),
      '2018_2021':e.date.between('2018-01-01','2021-12-31'),
      '2022_2025':e.date.ge('2022-01-01')}
    for label,mask in masks.items():
        for y in ['ret','r_SOXX','r_ASML','DXY']:
            a.record('policy_robustness',label+'_'+y,e[mask],y,['surprise10'],lag=1)
    for y in ['ret','r_SOXX','r_NVDA','r_ASML','TSM_relative','TSM_vs_sector','DXY']:
        a.record('policy_path','path_only_'+y,e,y,['path10'],lag=1)
        a.record('policy_path','target_and_path_'+y,e,y,['target25','path10'],lag=1)
    # Model curvature in the policy shock, estimated entirely within event observations.
    e['shock_squared']=e.surprise10**2
    for y in ['ret','r_SOXX','DXY']:
        a.record('policy_nonlinearity','quadratic_'+y,e,y,['surprise10','shock_squared'],lag=1)
    e.to_csv(R/'data'/'policy_robust_panel.csv',index=False)

def funding(d):
    cols=['r_SPY','industry','yield10','fx_ret','repo_lag10']
    z=d[d.date.ge('2018-01-01')].dropna(subset=cols+['ret'])
    for label,xs in {'without_funding':cols[:-1],'with_funding':cols,
                     'repo_only':['repo_lag10'],'repo_sector_interaction':cols+['repo_sector']}.items():
        z=z.copy();z['repo_sector']=z.repo_lag10*z.industry
        a.record('funding_conditions',label,z,'ret',xs,lag=5)

def main():
    incremental();policy_robustness()
    funding(pd.read_csv(R/'data'/'extended_daily.csv',parse_dates=['date']))
    c=pd.DataFrame(a.COEFS)
    c['BH_p']=np.nan;c['Holm_p']=np.nan
    for fam,ii in c[c.term.ne('const')].groupby('family').groups.items():
        c.loc[ii,'BH_p']=a.adjust(c.loc[ii,'p']);c.loc[ii,'Holm_p']=a.adjust(c.loc[ii,'p'],'Holm')
    c.to_csv(O/'robustness_coefficients.csv',index=False)
    pd.DataFrame(a.MODELS).to_csv(O/'robustness_models.csv',index=False)
    print(pd.read_csv(O/'incremental_sector_contribution.csv').round(6).to_string(index=False))
    print(c[c.term.eq('surprise10')&c.model.str.endswith('_ret')&c.family.eq('policy_robustness')][['model','n','beta','low','high','p','BH_p']].round(6).to_string(index=False))
    print(c[c.term.eq('path10')&c.family.eq('policy_path')][['model','n','beta','low','high','p','BH_p']].round(6).to_string(index=False))

if __name__=='__main__':main()
