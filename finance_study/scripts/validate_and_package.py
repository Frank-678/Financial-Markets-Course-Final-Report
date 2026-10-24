"""Validate independent source and numerical checks, then build the research bundle."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
import zipfile

import numpy as np
import pandas as pd
from lxml import html
from docx import Document

from analyze import fit
from build_manuscripts import REFS, long_content, course_content

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'outputs'

DEFINITIONS = [
    ('date','auction/daily','日期','YYYY-MM-DD','拍卖日或真实股票交易日，具体单位由文件决定'),
    ('cusip','auction','证券标识','文本','同一CUSIP可以有续发行，不作为逐场拍卖唯一键'),
    ('tenor','auction','当期发行期限组','年','按到期日至发行日的剩余期限归为2、3、5、7、10、20、30年'),
    ('original_tenor','auction','原始证券期限','年','从原始证券期限字段读取，另保留与当期归组差异'),
    ('remaining_years','auction','实际剩余期限','年','到期日减发行日，天数除以365.25'),
    ('offering','auction','公告公众发行规模','美元面值','原始offeringAmount'),
    ('offer_bn','auction','公告发行规模','十亿美元面值','offering/1e9'),
    ('log_offer','auction','发行规模自然对数','无量纲','ln(offer_bn)'),
    ('high_yield','auction','边际中标收益率','百分数','原始highYield，4.519表示4.519%'),
    ('median_yield','auction','中位中标收益率','百分数','原始medianYield'),
    ('high_median_bp','auction','中标报价分布宽度','基点','100×(high_yield−median_yield)，不是WI尾差'),
    ('btc','auction','公告投标倍数','倍','公告值保留两位小数'),
    ('public_tendered','auction','公众投标额','美元面值','竞争性投标额加非竞争性获配额，按公告数据重构'),
    ('public_accepted','auction','公众获配额','美元面值','竞争性与非竞争性获配额之和，排除SOMA附加配售'),
    ('btc_recomputed','auction','重构投标倍数','倍','public_tendered/public_accepted'),
    ('comp_accepted','auction','竞争性获配额','美元面值','三类竞争性投标者份额的共同分母'),
    ('dealer_share','auction','一级交易商获配份额','百分数','100×一级交易商竞争性获配额/comp_accepted'),
    ('direct_share','auction','直接投标者获配份额','百分数','按投标渠道分类'),
    ('indirect_share','auction','间接投标者获配份额','百分数','按投标渠道分类，包含境内与境外投资者'),
    ('btc_z','auction','历史标准化投标倍数','标准差','相对前24场同期限观测，至少12场，样本标准差ddof=1'),
    ('high_median_bp_z','auction','标准化报价宽度','标准差','使用同样的事前24场窗口'),
    ('dealer_share_z','auction','标准化交易商份额','标准差','使用同样的事前24场窗口'),
    ('indirect_share_z','auction','标准化间接份额','标准差','使用同样的事前24场窗口'),
    ('reopen','auction','续发行标记','0/1','原始reopening等于Yes'),
    ('fed_lag','daily/auction','事前目标区间上限','百分数','前一美股交易日DFEDTARU，不是政策意外'),
    ('yield_lag','daily/auction','事前十年期参考收益率','百分数','前一美股交易日DGS10，不填补缺失'),
    ('interaction','auction','政策交互项','标准差×百分点','btc_z×fed_lag'),
    ('trend','daily/auction','线性时间趋势','年','年份减2010，加年内日序除以365.25'),
    ('adj_close','daily','TSM复权收盘价','美元/存托股','行情供应商的复权价格，可能随后续公司行为修订'),
    ('close','daily','TSM未复权收盘价','美元/存托股','用于两地价格比，不与台湾复权价格混用'),
    ('ret','daily/auction','TSM交易日收益','对数百分点','100×ln(adj_close/前交易日adj_close)'),
    ('r_SPY','daily/auction','SPY收益','对数百分点','对应ETF复权价计算'),
    ('r_SOXX','daily/auction','SOXX收益','对数百分点','对应ETF复权价计算'),
    ('r_IEF','daily/auction','IEF收益','对数百分点','对应ETF复权价计算'),
    ('rel_spy','daily/auction','TSM相对SPY收益','对数百分点','ret−r_SPY，并非完整剔除系统风险后的因果残差'),
    ('ar_market','daily/auction','滚动市场模型残差','对数百分点','事前[-250,-21]交易日估计，至少100个配对样本'),
    ('DGS10','daily/auction','十年期恒定期限国债收益率','百分数','日度二级市场参考值'),
    ('dy_DGS10','daily/auction','十年期参考收益率日变化','基点','100×相邻股票交易日DGS10差，保持真实缺失'),
    ('DFF','daily/auction','有效联邦基金利率','百分数','原始FRED DFF为日历日，年度均值也按原始日历日计算'),
    ('DFEDTARU','daily/auction','联邦基金目标区间上限','百分数','政策参数，原始为日历日'),
    ('DEXTAUS','daily/auction','新台币每美元汇率','新台币/美元','FRED纽约午间买入汇率，原始观测不填补'),
    ('fx_ret','daily/auction','汇率日变化','对数百分点','仅相邻股票交易日均有原始汇率时计算'),
    ('fx_reference','daily/auction','估值用最近公布汇率','新台币/美元','仅组合估值允许延用最近值'),
    ('ret_ntd','daily/auction','TSM折算新台币收益','对数百分点','ret+fx_reference_ret'),
    ('tw_reference_close','daily/auction','台湾最近交易日收盘价','新台币/普通股','同日或此前最近台湾交易日的未复权价'),
    ('tw_reference_date','daily/auction','台湾参考交易日','YYYY-MM-DD','保存跨时点价格比使用的实际台湾日期'),
    ('tw_reference_age_days','daily/auction','台湾参考价格相隔日数','日历天','美国交易日期减台湾参考交易日期'),
    ('cross_time_ratio_pct','daily/auction','跨时点相对价格比','百分数','100×[close×DEXTAUS/(5×tw_reference_close)−1]'),
    ('tw_next_date','daily/auction','台湾后续交易日','YYYY-MM-DD','美国事件日期之后第一个真实台湾交易日'),
    ('tw_next_gap','daily/auction','台湾后续开盘缺口','对数百分点','100×ln(未复权开盘/前台湾交易日未复权收盘)，含除息调整'),
    ('tw_next_dividend','daily/auction','台湾后续交易日每股股利','新台币/普通股','来自行情中的除息日事件记录'),
    ('fomc_day','auction','同日政策公告标记','布尔值','政策意外事件日期及美联储日历中的实际公告日期'),
    ('tsmc_event_day','auction','同日公司日历事件','布尔值','公司公开日历实际提供的2014年后日期'),
    ('MPS_ORTH','fomc','正交化政策意外','原始供应商单位','只使用下载文件实际覆盖至2023年12月的更新工作表'),
    ('mps_z','fomc','标准化政策意外','标准差','以文件2010—2023年事件的均值和样本标准差标准化'),
    ('revenue_ntd_million','monthly','台积电合并月营收','新台币百万元','2013—2025年；季度及年度报告数值可能因舍入不同'),
]


def validate():
    raw = pd.read_csv(ROOT/'data/treasury_all_auctions.csv', low_memory=False)
    a = pd.read_csv(ROOT/'data/auction_event_panel.csv', parse_dates=['date'])
    main = a[a.tenor.eq(10)]
    d = pd.read_csv(ROOT/'data/daily_panel.csv', parse_dates=['date'])
    checks = pd.read_csv(OUT/'price_source_crosscheck.csv')
    summary = json.loads((OUT/'summary.json').read_text())
    reported = pd.read_csv(OUT/'primary_regressions.csv')
    assert len(raw)==5433 and len(a)==1220 and len(main)==192
    assert a[['date','cusip']].duplicated().sum()==0
    award_error = (a.dealer+a.direct+a.indirect-a.comp_accepted).abs().max()
    btc_error = (a.btc-a.public_tendered/a.public_accepted).abs().max()
    assert award_error==0 and btc_error<.005
    assert len(checks)==22 and checks.abs_error.max()==0
    # An independent QR solve checks the numerical least-squares coefficient vector.
    pred = ['btc_z','fed_lag','interaction','log_offer','yield_lag','reopen','trend']
    z = main[['ret']+pred].replace([np.inf,-np.inf],np.nan).dropna()
    X = np.column_stack([np.ones(len(z)),z[pred].to_numpy(float)])
    Y = z.ret.to_numpy(float)
    q,r = np.linalg.qr(X, mode='reduced')
    qr_beta = np.linalg.solve(r,q.T@Y)
    saved = summary['main_regressions']['tsm']
    saved_beta = np.array([saved['coefficients'][n] for n in saved['names']])
    qr_difference = float(np.max(np.abs(qr_beta-saved_beta)))
    assert np.linalg.matrix_rank(X)==X.shape[1] and qr_difference<1e-8
    assert len(z)==177 and len(reported)==8
    min_eig = float(np.linalg.eigvalsh(np.array(saved['cov'])).min())
    assert min_eig > -1e-10
    # Check monthly row coverage against each primary company annual page.
    revenue = pd.read_csv(ROOT/'data/tsmc_monthly_revenue.csv',parse_dates=['date'])
    assert len(revenue)==156 and not revenue.date.duplicated().any()
    rrows = []
    for year,g in revenue.groupby(revenue.date.dt.year):
        assert len(g)==12
        tree = html.fromstring((ROOT/f'raw/tsmc_revenue_{year}.html').read_bytes())
        totals = []
        for tr in tree.xpath('//table//tr'):
            cells = [' '.join(' '.join(c.itertext()).split()) for c in tr.xpath('./td')]
            if len(cells)>1 and cells[0].lower().startswith('total'):
                totals.append(float(cells[1].replace(',','').replace('*','')))
        assert len(totals)==1
        monthly_sum = float(g.revenue_ntd_million.sum())
        rrows.append({'year':int(year),'monthly_sum_million':monthly_sum,
                      'page_total_million':totals[0],
                      'rounding_difference_million':monthly_sum-totals[0]})
    rounding = pd.DataFrame(rrows)
    assert rounding.rounding_difference_million.abs().max()<=6
    rounding.to_csv(OUT/'revenue_rounding_check.csv', index=False)
    # Validate final Word math and figure counts without changing the documents.
    metrics = json.loads((OUT/'manuscript_metrics.json').read_text())
    doc_checks=[]
    for item in metrics:
        document = Document(OUT/item['filename'])
        assert len(document.inline_shapes)==item['figures']
        assert len(document.tables)==item['tables']
        assert len(document.element.xpath('.//m:oMathPara'))==item['equations']
        doc_checks.append({k:item[k] for k in ['filename','body_chinese_characters','equations','figures','tables','references']})
    audit={'raw_auction_rows':len(raw),'regular_nominal_auctions':len(a),
           'main_10y_events':len(main),'main_complete_regression_n':len(z),
           'duplicate_auction_date_cusip_keys':int(a[['date','cusip']].duplicated().sum()),
           'small_value_tests_excluded':summary['small_value_tests_excluded'],
           'btc_max_abs_rounding_error':float(btc_error),
           'competitive_award_sum_max_error_usd':float(award_error),
           'competitive_share_sum_max_error_pct':summary['share_sum_max_error'],
           'twse_crosscheck_trading_days':len(checks),'twse_max_close_error_ntd':float(checks.abs_error.max()),
           'independent_qr_max_abs_coefficient_difference':qr_difference,
           'design_rank':int(np.linalg.matrix_rank(X)),'design_columns':int(X.shape[1]),
           'HAC_covariance_smallest_eigenvalue':min_eig,
           'primary_hypotheses_count':len(reported),
           'primary_Holm_pvalues_below_005':int((reported.p_holm<.05).sum()),
           'revenue_months':len(revenue),
           'revenue_annual_max_abs_rounding_difference_million_ntd':float(rounding.rounding_difference_million.abs().max()),
           'cross_time_reference_age_max_days':int(d.tw_reference_age_days.max()),
           'policy_surprise_file_last_event':summary['mps_range'][1],
           'documents':doc_checks}
    (OUT/'validation_report.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2))
    pd.DataFrame(DEFINITIONS, columns=['variable','table','description','unit','definition']).to_csv(ROOT/'data/data_dictionary.csv',index=False)
    references=[REFS[k] for k in long_content().cited]
    (OUT/'source_catalog.json').write_text(json.dumps(references,ensure_ascii=False,indent=2))
    provenance={}
    for name in ['manifest.json','supplement_manifest.json','references_manifest.json']:
        provenance.update(json.loads((ROOT/'raw'/name).read_text()))
    for item in provenance.values():
        path=ROOT/item['file']
        if path.exists():
            item['saved_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
            item['saved_bytes']=path.stat().st_size
    (OUT/'input_provenance.json').write_text(json.dumps(provenance,ensure_ascii=False,indent=2))
    figrows=[]
    for manuscript in [long_content(),course_content()]:
        nums=[b[1] for b in manuscript.blocks if b[0]=='fig']
        for index,n in enumerate(nums,1):
            figrows.append({'manuscript':manuscript.name,'figure_number':index,'file':f'figures/fig_{n:02d}.png','catalog_number':n})
    pd.DataFrame(figrows).to_csv(OUT/'figure_number_mapping.csv',index=False)
    packages=['numpy','pandas','scipy','matplotlib','openpyxl','lxml','python-docx','pypdf','Pillow']
    (ROOT/'requirements.txt').write_text('\n'.join(f'{p}=={importlib.metadata.version(p)}' for p in packages)+'\n')
    print(json.dumps(audit,ensure_ascii=False,indent=2))
    return audit


def bundle():
    dest=OUT/'金融市场学_数据图表与复算代码.zip'
    files=set()
    for directory in ['data','figures','scripts']:
        for p in (ROOT/directory).rglob('*'):
            if p.is_file() and '__pycache__' not in p.parts:files.add(p)
    for suffix in ['*.csv','*.json','金融市场学_*.md']:
        files.update(OUT.glob(suffix))
    for pattern in ['treasury_*.json','yahoo_*.json','fred_*.download','*manifest.json',
                    'mps.xlsx','twse_202512.json','tsmc_calendar.html','tsmc_revenue_*.html','ref_fomc_calendar.html']:
        files.update((ROOT/'raw').glob(pattern))
    files.update([ROOT/'README.md',ROOT/'requirements.txt',ROOT/'references/catalog.json'])
    with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(files):z.write(p,Path('finance_study')/p.relative_to(ROOT))
        records=[{'file':str(p.relative_to(ROOT)),'bytes':p.stat().st_size,
                  'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(files)]
        z.writestr('finance_study/package_file_manifest.json',json.dumps(records,ensure_ascii=False,indent=2))
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None
    print(json.dumps({'bundle':str(dest),'files':len(files)+1,'bytes':dest.stat().st_size},ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--validate-only',action='store_true')
    args=parser.parse_args()
    validate()
    if not args.validate_only:bundle()
