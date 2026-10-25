"""Build documented report tables from frozen outputs, without refitting models."""
from pathlib import Path
import csv
import hashlib
import io
import json
import re
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
import argparse
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--results-dir', type=Path, default=ROOT/'outputs')
parser.add_argument('--output-dir', type=Path, default=ROOT/'outputs'/'extended_report_evidence')
args = parser.parse_args()
INPUT = args.results_dir
OUT = args.output_dir
OUT.mkdir(parents=True, exist_ok=True)
m = pd.read_csv(INPUT/'combined_models.csv')
c = pd.read_csv(INPUT/'combined_coefficients.csv')
p = pd.read_csv(INPUT/'partial_contributions.csv')
inventory = pd.read_csv(INPUT/'company_data_inventory.csv')
exclusions = pd.read_csv(INPUT/'data_quality_exclusions.csv')
balanced = pd.read_csv(INPUT/'incremental_sector_contribution.csv')
models = pd.read_csv(INPUT/'comparison_models.csv')
projection = pd.read_csv(INPUT/'policy_projection_identity.csv')
assert len(m) == 274
assert len(c[(c.term != 'const') & ~c.family.str.endswith('_train')]) == 827
assert inventory.rows.sum() == 43679 and len(inventory) == 13
assert len(exclusions) == 6
tables = {}
metadata = {}

def table(name, frame, source):
    frame.to_csv(OUT/(name.lower()+'.csv'), index=False)
    tables[name] = frame
    metadata[name] = {'rows': len(frame), 'source': source, 'columns': list(frame.columns)}

def render(frame):
    def cell(value):
        if isinstance(value, (float,np.floating)):
            if not np.isfinite(value): return '—'
            if abs(value) < 0.0001 and value != 0: return f'{value:.3g}'
            return f'{value:.6f}'.rstrip('0').rstrip('.')
        return str(value).replace('|', '\\|').replace('\n',' ')
    rows = ['| '+' | '.join(map(str,frame.columns))+' |', '| '+' | '.join(['---']*len(frame.columns))+' |']
    rows += ['| '+' | '.join(cell(x) for x in row)+' |' for row in frame.itertuples(index=False,name=None)]
    return '\n'.join(rows)

names = {'TSM':'台积电美国存托股','2330.TW':'台积电台湾普通股','NVDA':'英伟达','ASML':'ASML美国上市股票','AMD':'AMD','INTC':'英特尔','0981.HK':'中芯国际港股','1347.HK':'华虹半导体港股','688981.SS':'中芯国际A股','688012.SS':'中微公司','002371.SZ':'北方华创','603986.SS':'兆易创新','005930.KS':'三星电子'}
v=inventory.copy();v['公司/证券']=v.symbol.map(names)
v=v[['公司/证券','symbol','rows','first','last']].rename(columns={'symbol':'代码','rows':'原始记录数','first':'首日','last':'末日'})
table('TABLE_UNIVERSE',v,'company_data_inventory.csv')
table('TABLE_SAMPLE',pd.DataFrame([
 ['日收益共同模型','交易日',2925,'2014—2025年','同期共同价格与宏观控制'],
 ['营收更新','公告对应美国交易日',142,'2014—2025年','实际公布后与同日收益对应'],
 ['AR(1)参考更新','公告对应美国交易日',118,'足够历史的公告子样本','最多36个月已发布数据'],
 ['政策股票事件','政策事件美国交易日',133,'2010—2025年','期货沟通窗口、股票全日'],
 ['亚洲共同日期','每只股票目标开盘',1019,'2020-08-13至2025-12-30','276训练＋743留出'],
 ['台积电日内分解','目标台湾开盘',2766,'2014—2025年','1865训练＋901留出'],
 ['中芯国际配对','两地共同开盘差值',1146,'完整控制变量样本','297训练＋849留出']
 ],columns=['分析','观察单位','样本量','范围','信息口径']), 'combined_models.csv;comparison_models.csv')
table('TABLE_VARIABLES',pd.DataFrame([
 ['r_i','100 ln(复权价/前复权价)','对数收益百分点','公司/ETF日收益'],
 ['M','r_SPY','对数收益百分点','美国大盘价格共同因素'],
 ['S','r_SOXX−r_SPY','对数收益百分点','行业相对价格共同因素'],
 ['Y','十年期收益率变化/10bp','1单位=10bp','日度国债收益率变化'],
 ['FX','100 Δln(TWD/USD)','对数变化百分点','正值为新台币贬值'],
 ['g_m','100(营收/去年同月营收−1)','百分比','月度同比增长率'],
 ['u_m','(g_m−g_(m−1))/10','1单位=10个百分点','同比增速较上月更新'],
 ['u_AR','(g_m−AR参考预测)/10','1单位=10个百分点','机械历史预测更新'],
 ['T','MP1/0.25','1单位=25bp','当次目标利率意外'],
 ['F','ED4/0.10','1单位=10bp','季度合约利率修正'],
 ['gap','100 ln(开盘/前收盘)','对数收益百分点','目标亚洲开盘缺口'],
 ['ADS日内','100 ln(收盘/开盘)','对数收益百分点','美国市场日内价格变化'],
 ['ADS隔夜','100 ln(开盘/前收盘)','对数收益百分点','美国市场隔夜价格变化'],
 ['r_prev','本地前一交易日收益','对数收益百分点','目标日前已实现本地变化'],
 ['DXY','USMPD原事件窗口收益','原数据库百分比','美元指数高频结果'],
 ['Δgap','港股gap−A股gap','对数收益百分点','同公司两地开盘差值']
 ],columns=['变量','定义','单位','金融含义']), 'Frozen variable definitions and formulas')
daily_order=['rate_only','macro','market','market_sector','market_sector_macro','growth_interaction','growth_rich','fuzzy_rate']
daily=m[(m.family=='daily_conditional') & m.model.isin(daily_order)].copy().set_index('model').loc[daily_order].reset_index()
daily_labels={'rate_only':'仅十年期收益率','macro':'利率＋汇率','market':'仅大盘','market_sector':'大盘＋行业','market_sector_macro':'大盘＋行业＋利率＋汇率','growth_interaction':'再加入营收增长及交互','growth_rich':'扩展经营增长控制','fuzzy_rate':'平滑状态利率设定'}
daily['模型']=daily.model.map(daily_labels)
table('TABLE_DAILY_MODELS',daily[['模型','n','r2']].rename(columns={'n':'共同样本量','r2':'同期R²'}),'combined_models.csv:daily_conditional')
table('TABLE_PARTIAL',p[['variable','full_r2','reduced_r2','incremental_r2','partial_r2','standardized_beta']].rename(columns={'variable':'删除变量','full_r2':'完整R²','reduced_r2':'删减R²','incremental_r2':'增量R²','partial_r2':'部分R²','standardized_beta':'标准化系数'}),'partial_contributions.csv')

def coeff(family, model, term):
    a=c[(c.family==family)&(c.model==model)&(c.term==term)]
    assert len(a)==1,(family,model,term)
    return a.iloc[0]

ys={'ret':'台积电','r_ASML':'ASML','r_NVDA':'英伟达','r_AMD':'AMD','r_INTC':'英特尔'}
rows=[]
for y,label in ys.items():
    r=coeff('revenue_peer_sector',y+'_acceleration10','acceleration10')
    rows.append([label,int(r.n),r.beta,r.low,r.high,r.p,r.BH_p])
table('TABLE_REVENUE',pd.DataFrame(rows,columns=['企业','n','系数','区间下限','区间上限','原始p','家族BH p']),'combined_coefficients.csv:revenue_peer_sector')
rows=[]
for y in ['ret','r_ASML']:
    for kind,label in [('acceleration10','同比增速更新'),('ar_innovation10','AR(1)参考更新')]:
        r=coeff('revenue_peer_sector',y+'_'+kind,kind)
        rows.append([ys[y],label,int(r.n),r.beta,r.low,r.high])
table('TABLE_REVENUE_AR',pd.DataFrame(rows,columns=['企业','更新定义','n','系数','区间下限','区间上限']),'combined_coefficients.csv:revenue_peer_sector')
rows=[]
for code,label in [('all','全部公告'),('exclude2020','剔除2020年'),('exclude2025','剔除2025年'),('exclude3_largest_updates','剔除三次最大更新')]:
    r=coeff('revenue_robustness',code,'acceleration10')
    rows.append([label,int(r.n),r.beta,r.low,r.high,r.p])
table('TABLE_REVENUE_SENSITIVITY',pd.DataFrame(rows,columns=['设定','n','系数','区间下限','区间上限','原始p']),'combined_coefficients.csv:revenue_robustness')
rows=[]
for y,label in [('ret','台积电'),('r_SOXX','SOXX'),('r_NVDA','英伟达'),('r_ASML','ASML'),('TSM_relative','台积电相对SPY'),('TSM_vs_sector','台积电相对SOXX'),('DXY','美元指数（政策窗口）')]:
    r=coeff('policy_path','target_and_path_'+y,'path10')
    rows.append([label,int(r.n),r.beta,r.low,r.high,r.p,r.BH_p])
table('TABLE_POLICY_PATH',pd.DataFrame(rows,columns=['结果','n','路径系数','区间下限','区间上限','原始p','家族BH p']),'combined_coefficients.csv:policy_path')
rows=[]
for code,label in [('total_projection','当次目标'),('market_conditioned','当次目标＋大盘'),('market_sector_conditioned','再加入行业'),('market_sector_FX_conditioned','再加入汇率')]:
    r=coeff('policy_projection_decomposition',code,'path10')
    rows.append([label,int(r.n),r.beta,r.low,r.high,r.p])
table('TABLE_POLICY_PROJECTION',pd.DataFrame(rows,columns=['控制集合','n','路径系数','区间下限','区间上限','原始p']),'combined_coefficients.csv:policy_projection_decomposition')
table('TABLE_POLICY_COMPONENTS',projection[['component','component_path_beta','TSM_conditional_beta','projected_path_contribution']].rename(columns={'component':'共同变量','component_path_beta':'变量对路径的系数','TSM_conditional_beta':'台积电条件系数','projected_path_contribution':'投影部分'}),'policy_projection_identity.csv')
balance=balanced[balanced.scope=='balanced'].copy()
order=['TSMC','Samsung','GigaDevice','Hua_Hong','AMEC','NAURA','SMIC_A','SMIC_H']
bnames={'TSMC':'台积电台湾股','Samsung':'三星电子','GigaDevice':'兆易创新','Hua_Hong':'华虹半导体港股','AMEC':'中微公司','NAURA':'北方华创','SMIC_A':'中芯国际A股','SMIC_H':'中芯国际港股'}
balance=balance.set_index('company').loc[order].reset_index();balance['股票']=balance.company.map(bnames)
table('TABLE_BALANCED_COEFFICIENTS',balance[['股票','n','beta_sector','low','high']].rename(columns={'n':'共同样本量','beta_sector':'行业系数','low':'区间下限','high':'区间上限'}),'incremental_sector_contribution.csv:balanced')
table('TABLE_BALANCED_HOLDOUT',balance[['股票','test_base_r2','test_aug_r2','rmse_reduction_percent','mean_squared_loss_reduction','BH_predictive_p']].rename(columns={'test_base_r2':'基础R²','test_aug_r2':'加入行业R²','rmse_reduction_percent':'RMSE下降%','mean_squared_loss_reduction':'平方损失减少','BH_predictive_p':'损失差BH p'}),'incremental_sector_contribution.csv:balanced')
order=['intraday_only','intraday_previous','intraday_overnight','intraday_full_without_FX']
rows=[]
labels={'intraday_only':'ADS日内','intraday_previous':'日内＋本地前期','intraday_overnight':'再加入ADS隔夜','intraday_full_without_FX':'再加入大盘与行业（纯价格）'}
for name in order:
    a=models[(models.family=='TSMC_intraday')&(models.model==name)].iloc[0]
    rows.append([labels[name],int(a.n),int(a.train_n),int(a.test_n),a.test_oos_r2,a.test_rmse])
table('TABLE_INTRADAY',pd.DataFrame(rows,columns=['模型','总n','训练n','留出n','留出R²','留出RMSE']),'comparison_models.csv:TSMC_intraday')
rows=[]
for name,label in [('pair_total','美国大盘＋行业'),('pair_previous','再加入两地前期收益和参考汇率'),('pair_local_market','再加入两地同期开盘市场变化')]:
    a=models[(models.family=='paired_issuer')&(models.model==name)].iloc[0]
    rows.append([label,int(a.n),int(a.train_n),int(a.test_n),a.r2,a.test_oos_r2])
table('TABLE_PAIRED',pd.DataFrame(rows,columns=['历史比较设定','总n','训练n','留出n','全样本R²','时间留出R²']),'comparison_models.csv:paired_issuer')
rows=[]
for fam,model,term,label in [('revenue_peer_sector','ret_acceleration10','acceleration10','台积电营收更新'),('revenue_peer_sector','r_ASML_acceleration10','acceleration10','ASML营收更新'),('policy_path','target_and_path_ret','path10','台积电期货路径')]:
    a=coeff(fam,model,term)
    rows.append([label,a.p,a.BH_p,a.BH_all_exploratory,a.Holm_all_exploratory])
table('TABLE_MULTIPLICITY',pd.DataFrame(rows,columns=['检验','原始p','家族BH p','全探索BH p','全探索Holm p']),'combined_coefficients.csv:827 exploratory tests')
table('TABLE_EXCLUSIONS',exclusions[['symbol','date']].rename(columns={'symbol':'代码','date':'日期'}),'data_quality_exclusions.csv')
families=m.groupby('family',sort=True).size().reset_index(name='规格数').rename(columns={'family':'模型家族'})
table('TABLE_MODEL_FAMILIES',families,'combined_models.csv')


sources = {}
for name in ['combined_models.csv','combined_coefficients.csv','partial_contributions.csv',
             'company_data_inventory.csv','data_quality_exclusions.csv',
             'incremental_sector_contribution.csv','comparison_models.csv','policy_projection_identity.csv']:
    sources[name] = hashlib.sha256((INPUT/name).read_bytes()).hexdigest()
result = {'status':'passed','tables':len(tables),'models':len(m),'full_sample_nonconstant_tests':827,
          'table_sources':metadata,'input_sha256':sources,
          'scope':'Frozen result extraction and consistency checks; no parameter search or market refresh.'}
(OUT/'table_extraction_validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'status':result['status'],'tables':len(tables),'models':len(m),'tests':827},ensure_ascii=False))
