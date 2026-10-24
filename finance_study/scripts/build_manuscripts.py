"""Build native-math Word manuscripts and an inspectable Markdown source.

The long version contains the full research exposition and all exhibits.
The course version concentrates the same evidence into the course word budget.
"""
from __future__ import annotations
import copy, json, re, subprocess
from pathlib import Path
import numpy as np
import pandas as pd
from docx import Document
from docx.shared import Cm,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION_START
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'outputs';DATA=ROOT/'data';FIG=ROOT/'figures'
SUMMARY=json.loads((OUT/'summary.json').read_text())
ASTAT=pd.read_csv(OUT/'auction_tenor_statistics.csv',index_col=0)
ANNUAL=pd.read_csv(OUT/'annual_market_statistics.csv',index_col=0)
REG=pd.read_csv(OUT/'primary_regressions.csv')
ROB=pd.read_csv(OUT/'robustness.csv');ALT=pd.read_csv(OUT/'alternative_indicators.csv')
CASES=pd.read_csv(OUT/'selected_case_auctions.csv')
FIGMETA={x['number']:x for x in json.loads((FIG/'figure_catalog.json').read_text())}

EQUATIONS={
'bill':r'P=F\left(1-d\frac{n}{360}\right),\qquad r_{365}=\frac{F-P}{P}\frac{365}{n}',
'stop':r'y^{*}=\inf\left\{y:\sum_{i:y_i\leq y}q_i\geq Q_c\right\}',
'allocation':r'q_i^{\mathrm{win}}=q_i\frac{Q_c-\sum_{j:y_j<y^{*}}q_j}{\sum_{j:y_j=y^{*}}q_j}\quad(y_i=y^{*})',
'btc':r'B_t=\frac{T_t^{\mathrm{public}}}{Q_t^{\mathrm{public}}},\qquad \Delta\ln B_t=\Delta\ln T_t^{\mathrm{public}}-\Delta\ln Q_t^{\mathrm{public}}',
'shares':r's_{D,t}+s_{I,t}+s_{P,t}=1,\qquad s_{g,t}=\frac{Q_{g,t}^{\mathrm{comp}}}{Q_t^{\mathrm{comp}}}',
'spread':r'w_t=100\left(y_t^{*}-y_t^{\mathrm{median}}\right)\quad\mathrm{bp}\quad\text{(yields in percent)}',
'bond':r'P(y)=\sum_{k=1}^{2n}\frac{Fc/2}{(1+y/2)^k}+\frac{F}{(1+y/2)^{2n}}',
'duration':r'D_{\mathrm{mod}}=-\frac{1}{P}\frac{\partial P}{\partial y},\qquad C=\frac{1}{P}\frac{\partial^2P}{\partial y^2}',
'convex':r'\frac{\Delta P}{P}\simeq-D_{\mathrm{mod}}\Delta y+\frac{1}{2}C(\Delta y)^2,\qquad DV01=P D_{\mathrm{mod}}10^{-4}',
'stock':r'P_0=\sum_{k=1}^{\infty}\frac{\mathbb{E}_0[D_k]}{(1+k_e)^k},\qquad k_e=r_f+\rho',
'gordon':r'P_0=\frac{D_1}{k_e-g},\qquad \frac{\partial\ln P_0}{\partial r_f}=-\frac{1}{k_e-g}\quad(k_e>g)',
'rates':r'y_t^{(n)}\simeq\frac{1}{n}\sum_{j=0}^{n-1}\mathbb{E}_t[r_{t+j}]+TP_t^{(n)}',
'fxreturn':r'1+R_{\mathrm{NTD}}=(1+R_{\mathrm{USD}})\frac{E_1}{E_0},\qquad r_{\mathrm{NTD}}=r_{\mathrm{USD}}+\Delta\ln E',
'adr':r'\pi_{t}^{\mathrm{obs}}=\frac{5^{-1}P_{t,\mathrm{TSM}}E_t}{P_{t,2330}}-1',
'cip':r'F_{\mathrm{NTD/USD}}=S_{\mathrm{NTD/USD}}\frac{1+i_{\mathrm{NTD}}T}{1+i_{\mathrm{USD}}T}',
'futures':r'Z=100-\overline r,\qquad \overline r=\frac{1}{N}\sum_{d=1}^{N}r_d',
'monthly':r'\overline r=\frac{n_0r_0+n_1r_1}{N},\qquad \Delta r_1=\frac{N}{n_1}\Delta\overline r',
'vmargin':r'\mathrm{VM}_t=N_c M(F_t-F_{t-1}),\qquad W_t=W_{t-1}+\mathrm{VM}_t+I_t-C_t',
'margin':r'L_t=\max\{0,H_t-W_t\},\qquad \tau=\inf\{t:W_t<H_t\}',
'hedge':r'N_f\simeq\frac{DV01_{\mathrm{portfolio}}}{DV01_{\mathrm{futures}}},\qquad DV01_{\mathrm{futures}}\simeq\frac{DV01_{\mathrm{CTD}}}{CF_{\mathrm{CTD}}}',
'basis':r'b=P_{\mathrm{cash}}-F_{\mathrm{futures}}CF',
'return':r'r_t=100\ln\left(\frac{P_t^{\mathrm{adj}}}{P_{t-1}^{\mathrm{adj}}}\right),\qquad x_t=r_t^{\mathrm{TSM}}-r_t^{\mathrm{SPY}}',
'standard':r'A_t=\frac{B_t-\overline B_{t-24:t-1}}{s_{t-24:t-1}}',
'regression':r'Y_t=\alpha+\beta A_t+\gamma F_{t-1}+\delta A_tF_{t-1}+\theta^{\prime}X_t+\varepsilon_t',
'marginal':r'\frac{\partial\mathbb{E}[Y_t\mid A_t,F_{t-1},X_t]}{\partial A_t}=\beta+\delta F_{t-1}',
'ols':r'\widehat\theta=(X^{\prime}X)^{-1}X^{\prime}Y',
'hac':r'\begin{aligned}\widehat V&=\frac{T}{T-K}(X^{\prime}X)^{-1}\widehat S(X^{\prime}X)^{-1}\\\widehat S&=\sum_tz_tz_t^{\prime}+\sum_{j=1}^{L}\left(1-\frac{j}{L+1}\right)\sum_{t=j+1}^{T}(z_tz_{t-j}^{\prime}+z_{t-j}z_t^{\prime})\end{aligned}',
'ci':r'CI_{0.95}(f)=\widehat\beta+f\widehat\delta\ \pm\ t_{0.975,T-K}\sqrt{V_{\beta\beta}+f^2V_{\delta\delta}+2fV_{\beta\delta}}',
'holm':r'\widetilde p_{(i)}=\min\left\{1,\max_{j\leq i}\left[(m-j+1)p_{(j)}\right]\right\}',
'car':r'CAR_e(h)=\sum_{j=-3}^{h}\left(r_{e+j}^{\mathrm{TSM}}-r_{e+j}^{\mathrm{SPY}}\right)',
'revfx':r'1+g_{\mathrm{NTD}}=(1+g_{\mathrm{USD}})\frac{E_1^{\mathrm{eff}}}{E_0^{\mathrm{eff}}}',
'adrdecomp':r'\Delta\ln P_{\mathrm{TSM}}=\Delta\ln P_{2330}-\Delta\ln E+\Delta\ln(1+\pi^{\mathrm{obs}})',
'bondderiv':r'\frac{\partial P}{\partial y}=-\sum_{k=1}^{2n}\frac{(k/2)CF_k}{(1+y/2)^{k+1}}<0\quad(CF_k>0)',
}

EXTRA_REFS=[
 ('treasury_api','U.S. Treasury','Treasury Securities Auction Query Data','https://www.treasurydirect.gov/TA_WS/securities/search?format=json'),
 ('fred_rates','Federal Reserve Bank of St. Louis','FRED DGS2 DGS5 DGS10 DGS30 and DTB3','https://fred.stlouisfed.org/series/DGS10'),
 ('fred_policy','Federal Reserve Bank of St. Louis','FRED DFF DFEDTARU and DFEDTARL','https://fred.stlouisfed.org/series/DFEDTARU'),
 ('fred_fx','Federal Reserve Bank of St. Louis','Taiwan Dollars to U.S. Dollar Spot Exchange Rate DEXTAUS','https://fred.stlouisfed.org/series/DEXTAUS'),
 ('fred_assets','Federal Reserve Bank of St. Louis','Total Assets of the Federal Reserve WALCL','https://fred.stlouisfed.org/series/WALCL'),
 ('prices','Yahoo Finance','Daily Historical Price Data TSM 2330.TW SPY SOXX IEF NVDA ASML and ZN=F','https://query1.finance.yahoo.com/v8/finance/chart/TSM'),
 ('twse','Taiwan Stock Exchange','2330 Daily Trading Information December 2025','https://www.twse.com.tw/exchangeReport/STOCK_DAY?response=json&date=20251201&stockNo=2330'),
 ('monthly','TSMC','Historical Monthly Revenue 2013–2025','https://investor.tsmc.com/english/monthly-revenue/2025'),
 ('calendar','TSMC','Financial Calendar','https://investor.tsmc.com/english/financial-calendar'),
 ('mpsfile','Federal Reserve Bank of San Francisco','Monetary Policy Surprises Data Updated Through December 2023','https://www.frbsf.org/wp-content/uploads/monetary-policy-surprises-data.xlsx'),
]
REFS={x['key']:x for x in json.loads((ROOT/'references/catalog.json').read_text())}
for key,author,title,url in EXTRA_REFS:REFS[key]={'key':key,'author':author,'title':title,'url':url}
REFS['bernanke_kuttner']['title']="What Explains the Stock Market's Reaction to Federal Reserve Policy?"
REFS['phillot']['title']='US Treasury Auctions: A High-Frequency Identification of Supply Shocks'
REFS['auction_strategy']['title']='Bid Shading and Bidder Surplus in the US Treasury Auction System'
REFS['uniform1998']['title']='Uniform-Price Auctions: Update of the Treasury Experience'
for key,pub in {
 'auction_strategy':'American Economic Review, 2018, 108(1):147–169. DOI:10.1257/aer.20160675',
 'phillot':'American Economic Journal Macroeconomics, 2025, 17(1):245–273. DOI:10.1257/mac.20210243',
 'gss':'Finance and Economics Discussion Series, 2004-66; International Journal of Central Banking, 2005',
 'bernanke_kuttner':'Federal Reserve Bank of New York Staff Report 174, 2003; Journal of Finance, 2005, 60(3):1221–1257',
 'bauer_swanson':'Working paper, May 2022; published version DOI:10.1086/723574',
 'auction_pressure':'Federal Reserve Bank of New York Staff Reports 1188, March 2026, revised July 2026',
 'newey_west':'Econometrica, 1987, 55(3):703–708. DOI:10.2307/1913610',
 'holm':'Scandinavian Journal of Statistics, 1979, 6(2):65–70. DOI:10.2307/4615733',
 'mackinlay':'Journal of Economic Literature, 1997, 35(1):13–39',
 'uniform1998':'U.S. Treasury, October 1998', 'uniform1995':'U.S. Treasury, October 1995',
 'gao2026':'GAO-26-107529, 2026',
}.items():
 if key in REFS:REFS[key]['publication']=pub

class Manuscript:
 def __init__(self,name):self.name=name;self.blocks=[];self.cited=[]
 def c(self,*keys):
  nums=[]
  for key in keys:
   if key not in self.cited:self.cited.append(key)
   nums.append(str(self.cited.index(key)+1))
  return '['+','.join(nums)+']'
 def p(self,text):self.blocks.append(('p',text))
 def h(self,text,level=1):self.blocks.append(('h',level,text))
 def eq(self,key):self.blocks.append(('eq',key))
 def fig(self,n):self.blocks.append(('fig',n))
 def table(self,title,headers,rows,note=''):self.blocks.append(('table',title,headers,rows,note))

def hfloat(v,d=3):return f'{float(v):.{d}f}'
def regrows():
 labels={'yield':'十年期收益率变化','tsm':'TSM当日收益','market_adjusted':'TSM相对SPY收益','taiwan_gap':'台股次日开盘缺口'}
 return [[labels[r.model],('投标倍数' if r.term=='btc_z' else '投标倍数×政策利率'),f'{r.coefficient:.3f}',f'[{r.lo:.3f}, {r.hi:.3f}]',f'{r.p:.4f}',f'{r.p_holm:.4f}'] for r in REG.itertuples()]

def long_content():
 m=Manuscript('扩展研究稿');c=m.c
 m.h('一、问题提出与金融市场联系')
 m.p('美联储政策、美国国债发行和台积电股票分别属于货币政策、债券一级市场和国际股票市场。三者通过资金价格、资产配置和跨境计价联系起来。货币政策影响短期美元资金的机会成本，国债发行把政府融资需求转化为可交易的债权，台积电股票则把企业未来收益预期转化为当期股权价格。研究这一联系，需要同时解释价格如何形成、不同价格怎样比较，以及金融风险怎样在市场之间传递。')
 m.p('本文围绕一个具体问题展开：在不同美联储政策利率环境下，美国十年期国债荷兰式拍卖所反映的投标需求和发行定价，与台积电当日及跨时区股票收益呈现怎样的统计联系。十年期国债作为主样本，兼具长期融资与利率定价的代表性；台积电同时存在台湾普通股2330与美国存托股TSM，便于观察外汇换算和交易时差。本文将拍卖规则、债券现值、股票收益、汇率换算和期货结算连接起来，采用课程五章知识解释实际数据。'+c('auction_rules','tsmc_faq'))
 m.p('金融市场概述提供了区分融资、交易、定价与风险转移的框架。一级市场发行直接形成发行人的融资收入；二级市场中投资者之间转让既有证券，成交金额通常不直接进入发行人账户。二级市场的流动性和价格会影响投资者参与新发行的条件，一级市场的新增供给又会改变二级市场的资产配置。台积电美股在某次国债拍卖后上涨，并不意味着该公司从这笔股票交易中获得新增经营资金；相应地，国债成交活跃也不等于财政部在同一天新增发行了等量债务。')
 m.table('课程知识与研究任务的对应关系',['课程章节','主要知识','本文中的具体运用'],[
 ['金融市场概述','融资与交易、市场功能、主体和中介','区分财政部、美联储、交易商与企业；连接一级和二级市场'],
 ['货币市场','短期资金价格、国库券、回购与银行间资金','解释政策利率、EFFR、SOFR与短券收益口径'],
 ['资本市场','国债发行、债券收益、股票定价','推导统一价格拍卖、债券现值及台积电收益'],
 ['外汇市场','汇率标价、币种换算、远期与汇率风险','分解美元和新台币收益，分析两地价格比'],
 ['期货市场','期货报价、逐日结算、保证金与套期保值','解释政策预期的期货表达及利率风险管理']])
 m.p('数据范围固定为2010年1月至2025年12月，避免把尚未结束的2026年与完整年度混合。研究保留5,433条原始拍卖记录；经证券类型和测试交易筛选，得到1,220场常规名义固定利率附息国债拍卖，其中十年期192场。TSM有4,024条交易日价格，2330有3,913条；收益率和汇率分别保留原始频率及缺失状态。数据条数按各自观察单位列示，不将不同市场的行数相加后称作独立样本量。'+c('treasury_api','prices','fred_rates','fred_policy','fred_fx'))
 m.fig(1)
 m.p('本文的经济解释以课堂知识为主体。统计估计用于核对这些知识在实际市场中的表现，参数估计、样本清洗和完整检验置于后续数据分析及附录。制度演算使用明确设定的数字，历史事实使用原始记录，两类数值分别标明。')

 m.h('二、货币市场中的政策利率与资金价格')
 m.h('（一）政策目标与市场成交利率',2)
 m.p('美联储确定联邦基金利率目标区间，并通过货币政策执行工具影响短期资金价格。有效联邦基金利率EFFR是市场交易形成的利率统计值，目标区间上限则是政策参数，二者具有不同含义。SOFR反映以美国国债为抵押的隔夜融资交易，同无抵押资金交易也存在信用、抵押品和交易主体差异。将三者混称为同一种利率，会把政策设置与市场运行结果混合。'+c('policy_implementation','effr','sofr'))
 m.p('在准备金充裕框架下，准备金余额利率IORB和隔夜逆回购工具提供的投资选择影响资金持有者的机会成本。对能够获得IORB的银行而言，向其他主体出借资金需要考虑放弃持有准备金所得的收益；更广泛的合格交易对手可通过隔夜逆回购取得投资收益，从而帮助约束隔夜利率的下行压力。不同主体的准入资格、资产负债表成本和抵押安排，使市场利率围绕政策工具运行，而非在每一时点完全相等。'+c('iorb','onrrp'))
 m.p('国债拍卖的发行主体是财政部，美联储负责货币政策，纽约联储还承担财政代理和政策执行方面的职责。系统公开市场账户SOMA持有到期国债的续作，属于与到期资产管理有关的附加配售安排。研究公众投标需求时，需要把这类续作与公众投标分别记账。因此，本文投标倍数重构使用公众投标额与公众获配额，投资者份额使用竞争性获配总额为分母。'+c('fed_treasuries','auction_faq'))
 m.h('（二）短期国库券的贴现报价',2)
 m.p('短期国库券通常以低于面值的价格发行，到期按面值偿还，投资收益来自两者差额。银行贴现收益率以面值为基数并采用360天年化；投资收益率以实际支付价格为基数，年化天数也需注明。相同一笔现金收益，使用不同基数会产生不同的利率数值。'+c('treasury_pricing'))
 m.eq('bill')
 m.p('式中，面值为F，发行价格为P，银行贴现率为d，剩余天数为n。设面值10,000美元、剩余91天、银行贴现率5%，价格为9,873.61美元，现金收益126.39美元。按365天和实际投资金额计算，投资收益率为5.1343%。5%与5.1343%的差异由报价口径产生，并不代表两个投资机会之间存在额外套利收益。')
 m.p('本文对名义附息国债使用到期收益率，对短期国库券保留贴现收益率原口径，通胀保值国债和浮息国债不并入名义固定利率拍卖样本。SOFR序列从2018年开始有公开历史，周度美联储总资产WALCL也不直接填充为日度独立观测。这些处理使市场工具的差异先在数据定义中得到体现。'+c('fred_assets'))
 m.fig(25)
 m.h('（三）政策利率与长期收益率',2)
 m.p('短期政策利率不等于十年期国债到期收益率。长期债券将未来多个时期的资金机会成本汇集到当期价格，投资者还考虑承担长期价格波动的补偿。在近似表达中，长期收益率由未来短期利率预期的平均值与期限溢价组成。')
 m.eq('rates')
 m.p('美联储提高当前政策利率时，若市场同时下调远期经济增长预期和未来短期利率路径，长期收益率的变化可以与当次调整方向不同。期限结构因此提供了比单一政策利率更完整的信息。图2显示，不同年度末的2年、5年、10年和30年收益率曲线具有不同斜率；这些曲线是同一日期的二级市场参考值，未将不同日期的拍卖利率拼成同一条期限曲线。')
 m.fig(2)
 m.table('关键年度的资金价格与台积电收益',['年份','日历日平均EFFR %','十年期平均收益率 %','TSM复权收益 %','新台币/美元变动 %'],[
 [str(y),f'{ANNUAL.loc[y,"DFF"]:.3f}',f'{ANNUAL.loc[y,"DGS10"]:.3f}',f'{ANNUAL.loc[y,"ret_simple_pct"]:.2f}',f'{ANNUAL.loc[y,"fx_ret_simple_pct"]:.2f}'] for y in [2019,2020,2021,2022,2023,2024,2025]],
 '利率按各自原始非缺失频率计算；股票收益由复权价格计算，汇率变动按估值日最近可得观测计算。资料来源：FRED、Yahoo Finance，作者计算。')
 m.p('2022年平均EFFR为1.692%，TSM复权收益为−36.75%；2023年平均EFFR升至5.026%，TSM收益转为42.33%；2024年平均EFFR为5.142%，TSM收益为92.58%。这些观测同时展示了政策环境与股票回报的变化，股价解释仍需进一步分析增长预期、风险补偿与汇率，年度均值本身不承担单一因素的因果解释。')

 m.h('三、荷兰式拍卖的发行定价机制')
 m.h('（一）从竞争性投标到边际中标收益率',2)
 m.p('本研究中的荷兰式拍卖指国债统一价格招标。对名义附息国债，竞争性投标者提交希望购买的数量及愿意接受的收益率。财政部先接受较低收益率的投标，逐档提高接受收益率，直至满足竞争性发行数量。边际档如超过剩余发行量，按比例配售；获配证券以边际中标收益率对应的统一价格结算。'+c('auction_how'))
 m.eq('stop');m.eq('allocation')
 m.p('Q_c表示扣除相应非竞争性配售后的竞争性发行量。低收益率报价意味着在给定现金流下愿意支付较高价格，因此排序体现发行人的融资成本约束。边际中标收益率由最后满足发行数量的报价档位决定，并非投标收益率的简单算术平均。统一价格也不意味着所有投标者获得相同数量：报价排序决定中标资格，边际档的数量约束决定获配比例。')
 m.table('统一价格招标的规则演算',['投标档','要求收益率 %','投标量','累计投标量','实际获配量'],[
 ['A','4.00','30','30','30'],['B','4.05','25','55','25'],['C','4.08','35','90','35'],['D','4.12','30','120','10']],
 '数值设定用于规则演算；竞争性发行量100，边际收益率4.12%，D档配售比例为1/3，各中标档按统一价格结算。')
 m.fig(26)
 m.p('在该演算中，总投标量120、发行量100，投标倍数为1.20。若只观察这一比值，无法区分新增投标集中在低收益率档还是边际收益率附近。两组同为120的投标需求，可以形成不同的边际收益率，发行规模相同也可以出现不同的配售结构。因此，数量指标、价格指标和投资者结构应同时进入观察。')
 m.h('（二）统一价格下的策略性报价',2)
 m.p('统一价格把支付规则与投标者自己报出的单一价格分开，但参与者仍然需要选择整条数量与收益率的投标计划。投标者既考虑获得证券的边际价值，也考虑自己的数量可能改变最终中标档。对多单位证券而言，统一价格不自动等于所有投标者逐单位如实报告估值。发行人希望吸引更广泛的竞争，投标者则在获配概率、支付价格和后续交易之间进行权衡。')
 m.p('美国财政部对统一价格实验的早期研究，分别考察融资收入和发行获配分布，研究结果对获配分布与融资收入的结论强度并不相同。Hortaçsu、Kastl和Zhang进一步利用详细投标记录分析交易商的报价调整及信息优势。这类研究表明，评价拍卖机制需要同时考虑支付规则和规则下的投标行为；固定一组报价比较两种支付金额，只完成了结算计算。'+c('uniform1995','uniform1998','auction_strategy'))
 m.h('（三）投标倍数的分子与分母',2)
 m.eq('btc')
 m.p('投标倍数B_t是公众投标额T_t与公众获配额Q_t之比。取对数后，相邻时期投标倍数的变化可分解为投标额变化与获配额变化之差。若公众投标额从100增加到110，而发行获配额从40增加到50，绝对投标额增长10%，投标倍数却从2.50降为2.20。反过来，投标额不变而发行量缩小，也会提高投标倍数。由此，投标倍数需要与发行规模共同解释。')
 m.p('本文对1,220场常规附息国债拍卖逐笔重构投标倍数，重构值与公告两位小数投标倍数的最大绝对差为0.0049994，落在四舍五入误差范围内。SOMA附加配售从公众分母中分离，避免把央行资产到期续作解释为公众需求的增长。GAO对国债发行的分析同样强调发行规模、投标倍数和获配结构的联合观察。'+c('gao2026'))
 m.fig(6)
 m.h('（四）期限差异与投资者获配结构',2)
 m.table('常规名义固定利率国债拍卖统计',['期限 年','场次','平均投标倍数','平均收益率 %','平均报价宽度 bp','交易商份额 %','间接份额 %'],[
 [str(t),str(int(ASTAT.loc[t,'n'])),f'{ASTAT.loc[t,"btc_mean"]:.3f}',f'{ASTAT.loc[t,"high_yield_mean"]:.3f}',f'{ASTAT.loc[t,"high_median_bp_mean"]:.3f}',f'{ASTAT.loc[t,"dealer_pct"]:.2f}',f'{ASTAT.loc[t,"indirect_pct"]:.2f}'] for t in ASTAT.index],
 '逐场算术平均；报价宽度为边际中标收益率减中位中标收益率。20年期为2020—2025年。资料来源：美国财政部，作者计算。')
 m.p('2010—2025年，2年期平均投标倍数为2.939，5年期为2.537，10年期为2.630，30年期为2.413。不同期限的投资者需求、利率敏感性与发行规模各异，不能用一个统一阈值替代期限比较。20年期自2020年恢复发行，68场样本与其余期限192场样本覆盖期不同，其均值应结合这一时间结构解读。')
 m.fig(3)
 m.eq('shares')
 m.p('获配结构将竞争性中标数量分成一级交易商、直接投标者和间接投标者三类。三类份额合计为100%，因此份额之间包含数学上的构成约束。间接投标者按委托投标方式划分，既可包括外国机构，也可包括本国投资者。把间接份额直接称为外资份额，会改变统计变量的真实定义。十年期样本的平均一级交易商份额为27.76%，间接份额为57.72%，图4进一步显示这一结构随年份变化。')
 m.fig(4)
 m.eq('spread')
 m.p('边际收益率减中位中标收益率刻画中标报价的分布宽度。十年期样本均值为5.138个基点。以百分数记录的两种收益率相减后乘100，才得到基点；4.519%与4.470%之差为4.9个基点。本文将这一指标称作报价宽度。拍卖尾差另需同期拍卖前的when-issued收益率，其经济含义是结果相对事前市场价格的偏离。')
 m.fig(7)

 m.h('四、资本市场中的国债与股票定价')
 m.h('（一）附息国债的现金流现值',2)
 m.p('债券到期收益率是使未来约定现金流现值等于当期价格的贴现率。对半年付息、年票面利率c、面值F和剩余n年的标准债券，价格由每期票息现值与到期本金现值相加得到。续发行还涉及应计利息和实际剩余付息期数，精确结算需要使用对应日期规则。'+c('treasury_pricing'))
 m.eq('bond')
 m.p('票面利率在发行确定后通常固定，市场要求的到期收益率可以随交易变化；因此票息、收益率和持有期收益属于三个不同概念。投资者在到期前出售债券时，成交价格由新的收益率和剩余现金流决定。按约还本付息描述现金流履约，期间价格风险则来自折现率变化。')
 m.eq('bondderiv')
 m.p('上述导数把债券价格与收益率的反向关系落实为逐项现金流计算。每个正现金流的现值随贴现率上升而下降，越远期现金流包含越高的期数权重。该结论的条件是约定现金流不变；它可以直接用于固定票息国债，却不能不加调整地移植到经营收益同时变化的股票。二阶导数为正又给出价格曲线的凸性，因而同等幅度的收益率下降和上升，对价格的绝对影响并不完全对称。')
 m.fig(18)
 m.p('设面值100、年票息4.5%、剩余10年并半年付息，基准收益率4.519%，模型价格为99.8485。收益率上升100个基点至5.519%时，价格降至92.2486，跌幅约7.61%。这一计算固定了现金流和剩余期限，用于单独展示贴现率变化的价格作用。国债拍卖的边际收益率通过同一现值关系转换为发行价格，因而拍卖结果与二级市场定价具有共同的现金流基础。')
 m.eq('duration');m.eq('convex')
 m.p('该债券修正久期为7.9795，凸性为76.1744，每100面值的DV01约0.07967。久期一阶近似给出收益率上升100个基点时价格变动−7.98%，加入凸性后的近似为−7.60%，与精确定价结果接近。久期表示对收益率的局部敏感性，收益率变动较大时，二阶曲率项开始影响误差。')
 m.fig(19)
 m.h('（二）股票价格中的现金流与折现率',2)
 m.p('股票不具有与固定票息国债相同的约定现金流。企业股利及可分配收益取决于经营表现、投资和分配政策，股权必要收益率还包含风险补偿。用未来股利现值表达股价，可以将无风险利率、股权风险溢价和增长预期分别放入定价过程。')
 m.eq('stock');m.eq('gordon')
 m.p('在稳定增长模型中，下一期股利为1、无风险利率4.5%、股权风险溢价5%、长期增长率4%，对应价格为18.1818。若仅无风险利率上升25个基点，价格降至17.3913，跌幅4.35%；若长期增长预期同时上升25个基点，分母恢复原水平。该演算说明贴现率对价格的偏导数与市场上同时变化的总结果具有不同含义。图20保持股利和风险溢价不变，列示利率与增长率共同变化的情景。')
 m.fig(20)
 m.p('台积电的增长信息需要进入企业层面的解释。公司披露2024年合并营收为新台币2,894.31十亿元、2025年为3,809.05十亿元；稀释每股收益由45.25新台币升至66.25新台币。月营收156个月的连续记录提供了2013—2025年统一合并口径的经营背景。股价因而同时反映资本成本与盈利预期，而不会仅由某个国债指标机械决定。'+c('tsmc2025','monthly'))
 m.fig(17)
 m.h('（三）国债拍卖如何联系到股票市场',2)
 m.p('拍卖前，投资者依据发行公告、现券交易和资金条件形成报价；结果公布后，市场获得边际收益率、投标数量与获配结构等信息。若这些信息改变了对国债供需的判断，收益率曲线及风险资产价格可能随之调整。交易商还需要管理库存和融资，其资产负债表容量影响吸收新增债券及后续分销的过程。')
 m.p('Phillot利用国债拍卖相关公告及期货价格变化研究供给信息对金融市场的影响。Fleming、Liu和Nguyen的高频研究则区分拍卖前价格压力与拍卖后的回转，并分析交易商风险承担约束。两项研究分别提供供给信息和交易中介角度的解释，本文以日度公开数据考察台积电的跨市场对应关系。'+c('phillot','auction_pressure'))
 m.fig(5)
 m.p('国债收益率上升对台积电可能同时涉及估值贴现、持有债券的价格、利息收入及融资条件。公司年报将利率风险联系到投资组合和债务，并披露多数债务为固定利率；因此，将利率上升等同于全部既有债务利息立即增加，会忽略合同的固定现金流。投资组合的会计分类也会影响公允价值变化进入损益或其他综合收益的方式。'+c('tsmc2024'))

 m.h('五、外汇市场中的币种换算与两地交易')
 m.h('（一）收益率的币种分解',2)
 m.p('以E表示每美元可兑换的新台币数量，E上升意味着美元相对新台币升值。新台币投资者持有美元计价资产，期末价值同时取决于美元资产价格和美元兑换新台币的比价。换算关系在简单收益率下表现为乘积，在对数收益率下可精确写成加总。')
 m.eq('fxreturn')
 m.p('2022年TSM复权美元收益为−36.75%，同期新台币/美元变动为10.78%，按同一估值规则折算的新台币收益约−29.93%。美元升值减轻了新台币口径的跌幅，但并未把负收益变为正收益。2025年TSM美元收益为55.95%，新台币/美元下降4.33%，折算新台币收益约49.20%。这两组计算均使用完整乘积，而非直接把两个简单百分比相加。'+c('fred_fx','prices'))
 m.fig(13)
 m.h('（二）美国存托股与台湾普通股的价格比',2)
 m.p('每一单位TSM美国存托股对应5股台积电普通股。因此比较两地价格时，应先处理股数对应和币种，再处理交易时间。美国存托股还涉及存托安排、费用、投资者准入及证券转换等具体规则。'+c('adr_sec','tsmc2024'))
 m.eq('adr')
 m.p('本文采用美国当日收盘价、同日或此前最近的台湾收盘价和纽约午间汇率构造观测价格比，并将其命名为跨时点相对价格比。该指标包含美国交易时段新出现的信息，也可能包含不同投资者群体的定价差异。2024年和2025年的样本年度中位数分别为16.49%和22.83%。比较其长期分布有助于呈现市场分割，但计算同步可成交套利收益还需一致时点、双向交易成本和证券转换条件。')
 m.eq('adrdecomp')
 m.p('将价格比定义移项后，可把美国存托股价格的对数变化精确拆成台湾普通股变化、汇率变化和相对价格比变化三部分。这里的美元升值在固定台湾股价条件下压低美元换算价格，而持有既定美元资产的新台币投资者会获得正的汇率换算收益；两个方向分别对应不同的固定条件和持仓币种。这一恒等式提供的是计价分解，时差信息和市场分割因素仍保留在相对价格比中。')
 m.fig(14)
 m.p('跨时区分析按真实交易日完成：对每个美国拍卖日，寻找其后第一个台湾交易日，计算该日开盘价相对台湾上一交易日收盘价的变化。周末、两地不同节假日和台股停市会改变间隔长度，因此使用交易日日历而非简单给日期加一天。台股下一交易日开盘缺口与美国当日TSM收益的散点关系见图15，这一对应包含美国交易时段的共同消息。')
 m.fig(15)
 m.h('（三）企业经营汇率风险与远期定价',2)
 m.p('台积电的汇率风险既存在于投资者计价，也存在于企业经营。公司2024年Form 20-F披露，销售收入主要以美元计价，资本支出中相当部分以非新台币货币计价；按2024年经营结构进行的敏感性分析显示，美元对新台币贬值1%对应营业利润率下降约0.4个百分点。这个数值属于该年经营结构下的局部敏感性，不等于每一个年份的恒定关系。'+c('tsmc2024'))
 m.eq('revfx')
 m.p('2025年公司列示的新台币营收增长31.6%，美元营收增长35.9%。有效换算比价E_eff反映两种报告口径的换算关系。该差异展示了币种对增长率表达的影响；实际经营风险还取决于收入、成本、资本开支及套期保值的币种和时间分布，单一资产价格换算不能替代这些经营现金流。')
 m.eq('cip')
 m.p('在可自由借贷、可交割且忽略交易成本的无套利模型中，远期汇率由即期汇率和两种货币的利率共同决定。设即期汇率32新台币/美元，新台币年利率2%、美元年利率5%、期限半年，则理论远期汇率为31.5317新台币/美元。它表达持有两种货币的融资机会成本，不是对半年后即期汇率的直接预测。美元收入企业可通过卖出美元远期锁定未来换汇条件，实际合约仍应与现金流金额和期限匹配。')
 m.fig(24)

 m.h('六、期货市场中的政策预期与风险转移')
 m.h('（一）联邦基金期货的报价与最终结算',2)
 m.p('联邦基金期货以100减去对应月份日均有效联邦基金利率的形式报价，最终现金结算使用该合约月份日历日的平均利率。每个基点对应的标准合约金额为41.67美元。价格上涨代表所隐含的月均利率下降，理解报价方向需要区分指数价格与利率本身。'+c('fedfutures','fedfutures_rules'))
 m.eq('futures');m.eq('monthly')
 m.p('若会议前后各有15个日历日，会议前利率5%，会议后预期利率4.75%，则月均利率为4.875%，对应指数95.125。与整月5%的指数95相比，指数变动0.125点，即12.5个基点；由于只有一半月份受新利率影响，这对应会议后利率下降25个基点。将当月合约的12.5个基点直接当作会后调整幅度，会漏掉月内加权。')
 m.table('按日历日EFFR复算的联邦基金期货结算指数',['合约月份','日历日数','月均EFFR %','100减月均利率'],[
 ['2022年3月','31','0.200968','99.799032'],['2023年7月','31','5.120000','94.880000'],['2024年9月','30','5.130000','94.870000']],
 '按FRED DFF日历日数据和合约平均公式复算，不作为当时市场交易报价。资料来源：FRED、CME合约规则，作者计算。')
 m.fig(21)
 m.h('（二）政策调整与政策意外',2)
 m.p('期货价格在政策公布前已经吸收市场对未来利率的判断。政策结果对资产价格的影响因此取决于结果相对事前预期的变化。Gürkaynak、Sack和Swanson区分当前利率目标与未来政策路径信息；Bernanke和Kuttner从非预期政策变化分析股票市场反应。对某次加息幅度的记录，并不直接给出它相对市场预期的大小。'+c('gss','bernanke_kuttner'))
 m.p('旧金山联储政策意外公开文件的更新版工作表覆盖至2023年12月；2010—2023年有118条FOMC事件记录。文件使用公告前后30分钟的货币市场期货利率变化，并提供剔除部分公告前可预测变化后的政策意外指标。其期货基础在2022年末以前使用欧洲美元期货，2023年起使用SOFR期货；文件同时列出的前两个月联邦基金期货变化并非该政策意外主成分的全部构成。'+c('policy_surprises','mpsfile','bauer_swanson'))
 m.p('政策意外补充检验采用上述实际覆盖期；2024—2025年的政策状态来自目标利率序列。补充回归中，正交化政策意外提高该文件2010—2023年事件记录的一个标准差，与TSM当日收益的估计关联为−0.296个百分点，95%区间为[−0.663,0.071]，完整配对观测106条。政策指标源于30分钟窗口，股票结果使用整日收益，二者频率分别列明。')
 m.fig(16)
 m.h('（三）国债期货的利率风险管理',2)
 m.p('国债期货把未来交割条件标准化，合约可交割债券的票息和剩余期限不同，需要转换因子进行调整。实物交割涉及可交割券篮子与最便宜可交割券CTD，套保比例通常按DV01匹配。仅比较现券市值和期货名义面值，会遗漏两者对利率变化的敏感度差异。'+c('treasury_futures','treasury_basis'))
 m.eq('hedge');m.eq('basis')
 m.p('若一个债券组合DV01为8,000美元，某期货合约估算DV01为80美元，近似需要100份反向合约匹配利率敏感性。实际误差来自收益率曲线非平行变动、CTD变化、基差、融资成本及头寸取整。台积电股票现金流具有增长和经营风险，国债期货匹配的是估计利率暴露，不能直接抵消全部企业股权风险。')
 m.fig(22)
 m.h('（四）逐日结算与保证金的现金流约束',2)
 m.eq('vmargin');m.eq('margin')
 m.p('式中，N_c为带方向的合约份数，M为报价乘数，W为账户权益，I为补充资金，C为手续费等支出，H为维持保证金要求。即使持仓方向与最终价格变动相同，中途的不利变化仍会先形成现金流支出。套期保值收益的经济抵消与保证金支付的时间安排属于不同约束：现货价值变化未必即时形成可支付现金，期货变动保证金却需要按照结算安排支付。')
 m.p('图23设定一个纯规则情景：初始期货价格110点，每点对应1,000美元，初始账户权益5,000美元，维持保证金4,000美元。价格降至107点时，未补资权益为2,000美元，资金缺口2,000美元；价格随后升至111点，最终方向判断仍可能与中途资金约束相冲突。图中参数为教学设定，实际合约保证金由交易所、清算和经纪安排决定。')
 m.fig(23)

 m.h('七、拍卖事件与台积电收益的实证分析')
 m.h('（一）样本构造与时点',2)
 m.p('主样本使用192场十年期常规拍卖。证券期限按发行日至到期日的实际剩余期限归组，保留原始期限字段用于核对；18条常规附息记录的原始期限与当期发行期限归组不同，避免将续发行的历史期限直接用于当期比较。2019年6月21日和2021年12月2日的2,500万美元小额测试拍卖单列保存，常规融资样本采用公告发行额不低于10亿美元的筛选规则。2019年的专门公告明确其应急拍卖系统测试性质。'+c('contingency2019'))
 m.p('股价收益按复权价计算，美元和新台币分别保留原始币种。主要事件结果包括十年期参考收益率日变化、TSM收益、TSM相对SPY收益和台湾下一交易日开盘缺口。SPY相对收益直接相减，不预先假定它已完全剔除台积电的全部系统风险；滚动市场模型残差另外保留在数据文件中。')
 m.eq('return');m.eq('standard')
 m.p('标准化拍卖指标以当次以前24场同期限拍卖的均值和标准差计算，至少需要12场历史记录。这样，每次拍卖只使用当时已经出现的历史投标倍数；不同期限也不共享一个全样本均值。政策利率使用前一美股交易日的目标区间上限，避免把拍卖后公布的当日政策结果当作事前信息。收益率缺失时保留缺失，不跨休市日构造伪造的单日收益率变化。')
 m.h('（二）主要回归与政策状态',2)
 m.eq('regression');m.eq('marginal')
 m.p('被解释变量Y依次取四种市场结果；A为投标倍数历史标准化偏离，F为拍卖前政策利率上限，控制项X包括公告发行规模对数、拍卖前十年期参考收益率、续发行标记和线性时间趋势。交互项用于刻画相同拍卖指标在不同政策环境中的关联差异。该回归估计公开日度观测中的条件关联，结果不替代逐分钟公告研究的识别对象。')
 m.p('四个模型均有177条完整配对观测。标准误使用按事件顺序3阶Newey–West异方差与自相关稳健协方差，并作有限样本修正。四个模型各检验投标倍数主项和政策交互项，合计8项主要假设；同时报告原始p值与Holm调整值。表中投标倍数主项是政策利率为0%的参数化系数，实际政策水平的解释按式中的边际系数计算。'+c('newey_west','holm'))
 m.table('十年期拍卖主要模型估计',['结果变量','解释项','系数','95%区间','原始p值','Holm p值'],regrows(),
 '各模型n=177。收益率变化单位为基点，股票及开盘缺口单位为百分点。协方差使用HAC(3)，置信区间为单项区间。资料来源：原始数据，作者计算。')
 m.fig(11)
 m.p('十年期收益率变化模型中，投标倍数主项为−1.057个基点，95%区间[−1.986,−0.129]，原始p值0.0259，8项联合检验的Holm调整值0.1622。TSM收益模型中，主项为−0.078个百分点，区间[−0.362,0.206]；交互项为0.138，区间[−0.033,0.308]。台股次日开盘缺口的两个解释项原始p值较小，调整后分别为0.0866与0.1622。按统一采用的5%家族错误率标准，8项主要假设均未达到拒绝阈值。')
 m.p('这一结果区分了拍卖市场的价格信息与单家企业股价的反应。债券需求、美元资金机会成本和股票贴现具有明确机制联系，但本样本中投标倍数不能单独提供台积电收益的固定方向判据。企业股价还同时反映增长、行业及共同市场消息。把所有拍卖结果直接翻译成台积电买卖方向，会超出这些日度估计的含义。')
 m.fig(9);m.fig(10);m.fig(12)
 m.h('（三）事件窗口与替代指标',2)
 m.eq('car')
 m.p('事件窗口采用拍卖前3个交易日至后3个交易日，分别列示投标倍数高于或低于近期均值的事件。累计相对SPY收益从窗口起点以前一日的收盘起算，阴影为逐点95%区间。分组比较保留拍卖前的价格路径，便于观察事件前是否已经存在共同变化。事件日还可能包含其他经济消息，因此窗口图的曲线名称保持为拍卖日前后收益。'+c('mackinlay'))
 m.fig(8)
 m.p('替代指标分别使用报价宽度、一级交易商份额和间接投标份额的历史标准化偏离；各指标单独估计，避免把合计为100%的三类份额同时作为独立解释项。附录列出全部替代模型，稳健性分析包括HAC阶数变化、HC3标准误、剔除2020年、剔除同日FOMC、在2014年后剔除公司日历事件、前后子样本和1%双侧缩尾。另以2年、5年和30年拍卖重复比较，完整记录各模型样本量。')
 m.h('（四）典型日期与共同消息',2)
 m.table('选定十年期拍卖日期的市场结果',['日期','中标收益率 %','投标倍数','间接份额 %','十年期变化 bp','TSM收益 %','SPY收益 %'],[
 [str(r.date)[:10],f'{r.high_yield:.3f}',f'{r.btc:.2f}',f'{r.indirect_share:.2f}',f'{r.dy_DGS10:.1f}',f'{r.ret:.2f}',f'{r.r_SPY:.2f}'] for r in CASES.itertuples()],
 '日期用于对照不同市场阶段；股票收益为整日对数变动，不解释为仅由拍卖造成。资料来源：美国财政部、FRED、Yahoo Finance，作者计算。')
 m.p('2023年11月8日，十年期拍卖边际收益率为4.519%，投标倍数2.45，间接获配份额69.73%；当日十年期参考收益率下降9个基点，TSM收益约−0.44%，SPY约0.07%。同一天的债券收益率下降与个股收益下跌并存，说明贴现方向以外的股票信息仍在发挥作用。')
 m.p('2025年4月9日，投标倍数2.67，间接获配份额87.90%，十年期参考收益率上升8个基点；TSM与SPY整日收益分别约11.60%和9.99%。这组数据中，个股与大盘都发生了幅度很大的共同变化。将全部个股回报归给某一场拍卖，会同时遗漏共同市场成分和日内其他消息。实际分析因此同时保留原始收益与相对收益。')

 m.h('八、五类课程知识的综合解释')
 m.h('（一）资金流量与资产价值变化',2)
 m.p('将一次国债发行放进交易双方的资产负债表，可以进一步区分流动性与财富。公众以资金换取国债，财政部取得发行收入，投资者增加债权资产。投资者并非仅仅失去一笔财富，而是改变了资产的流动性、期限与风险构成。财政资金的后续支出又对应另一组资金流，因而发行规模本身不能完整表示整个金融体系永久减少了多少可用资金。回购融资和货币市场工具使国债既可作为长期债权，也可在符合条件时支持短期融资，融资能力还取决于抵押折扣和中介机构的资产负债表。')
 m.p('台积电的股价变化同样需要与经营现金流区分。二级市场价格下跌会降低股东所持资产的市场价值，但不会自动减少企业银行账户中相同数额的现金；新股发行、借款和资本支出才直接进入企业融资与投资现金流。价格持续变化可能通过融资条件、管理决策和投资者预期进一步影响经营，这是一条需要具体交易和行为才能完成的联系。金融市场价格通过机会成本影响决策，同时又与实际资金流量保持不同的统计边界。')
 m.h('（二）共同消息与资产价格的不同反应',2)
 m.p('全部日度样本中，TSM对数收益与十年期收益率变化的相关系数约为0.166，与SPY收益的相关系数约为0.615，与SOXX收益的相关系数约为0.749。相应地，中期国债ETF IEF收益与十年期收益率变化的相关系数约为−0.970。股票和固定现金流债券呈现的相关结构不同，与前文现值模型的条件差异一致。相关系数描述样本中的共同变化，不将其中某个变量单独定义为其他变量的外生决定因素。')
 m.p('若一项共同消息提高经济增长与企业盈利预期，同时抬高未来短期利率预期，国债收益率与股票价格可以同步上升；若消息主要提高贴现率而盈利路径不变，股票现值则承受下行作用。对同一个台积电价格，需要先辨认消息改变的是现金流、贴现率、汇率还是风险补偿，再讨论总价格结果。将美联储、荷兰式拍卖和台积电放入同一研究问题，正是为了在具体制度和数据中逐项区分这些作用。')
 m.h('（三）市场功能与定量判断',2)
 m.p('金融市场概述中的市场联系，为三类对象提供统一位置。美联储改变美元短期资金的政策环境，财政部依照统一价格规则发行债券，台积电股权价格反映企业未来收益与资本成本。中介机构在不同市场之间配置资产和承担库存，一级发行的数量约束通过边际价格转换为可比较的收益率。')
 m.p('货币市场知识解释资金机会成本，资本市场知识解释不同现金流的现值。收益率曲线将多个未来时期的短期利率预期和长期风险补偿汇集起来，债券久期将收益率变化转换为价格敏感性，股票增长模型则把同一利率变化放回不断更新的盈利预期之中。固定现金流债券与企业股票因现金流性质不同，对相同宏观消息可以呈现不同方向的总反应。')
 m.p('外汇市场知识解释同一资产的币种收益和企业经营暴露。美元收益需要乘以汇率比价才能得到新台币收益，美国存托股比较还必须加入5股对应关系和交易时差。企业美元收入、非新台币资本支出与套期保值安排决定实际经营敏感性；报告币种的数值增长与真实产品需求的变化应分别解释。')
 m.p('期货市场知识将预期与现金流约束纳入上述联系。联邦基金期货的月均报价使政策预期具有可观察的市场表达，公告前后的期货变化又为政策意外提供测量基础。国债期货可用于匹配利率风险，但交割、基差和保证金使风险转移同时产生支付时点问题。统一价格拍卖、证券现值与逐日结算共同说明：金融价格既受预期收益影响，也受制度规则和资金安排影响。')
 m.p('本研究的结论由制度推导和样本计算共同构成。统一价格拍卖用边际中标收益率协调发行数量与投标需求；政策利率、期限结构与汇率共同参与台积电的跨市场定价。1,220场常规附息拍卖、192场十年期事件及4,024条TSM价格提供了可复算的观察基础。177条完整事件回归和8项主要假设的统一校正，显示投标倍数与台积电收益之间的方向关系需要结合政策状态和共同市场信息解释，单一拍卖指标不构成稳定的个股方向判断。')

 m.h('附录一、数据定义与复算规则')
 m.table('数据文件与观察单位',['数据','覆盖期或数量','观察单位与口径'],[
 ['原始拍卖记录','5,433条','美国财政部逐场发行记录，包含不同证券类型'],
 ['常规名义附息拍卖','1,220场','排除通胀保值、浮息与小额测试交易'],
 ['十年期主样本','192场','每月常规拍卖，2010—2025年'],
 ['TSM及SPY等美股序列','各4,024条价格','真实美股交易日；首个收益观测需前日价格'],
 ['2330台湾普通股','3,913条价格','真实台湾交易日'],
 ['国债收益率','各4,001条非缺失','原始日度恒定期限参考值'],
 ['美元兑新台币','4,001条非缺失','每美元的新台币数量，纽约午间观测'],
 ['日历日EFFR及政策目标','各5,844条','保留周末与节假日'],
 ['SOFR','1,935条非缺失','2018年起公开历史，抵押融资口径'],
 ['美联储总资产','835条','周度，不转换成日度独立样本'],
 ['政策意外','118条事件记录','2010—2023年，完整股票配对回归106条'],
 ['台积电合并月营收','156个月','2013—2025年统一合并口径']])
 m.p('价格来源交叉核验选择台湾证交所2025年12月原始2330各日成交资料，共22个交易日，逐日核对Yahoo Finance未复权收盘价，最大绝对差为0。该核验覆盖所列月份，不外推为全历史逐笔交易审计。原始数据保留来源地址、文件长度与SHA-256摘要，清洗后的拍卖和日度面板分别保存。'+c('twse'))
 m.p('月营收以公司年度页面逐月读取，1月至12月各保留一条，年度合计与12个月之和核对；月度数值按百万元列示，逐月之和与页面全年总数的最大差为200万元，分别保留两者的舍入结果。2013年以前公司披露口径存在历史变化，本文月营收图从统一合并口径起点开始。公司财务日历仅使用实际提供的2014年后事件日期，剔除公司事件的稳健性检验也对应这一覆盖期。'+c('calendar'))
 m.p('汇率用于两类不同任务。日度回归中的汇率变化要求相邻股票交易日都有原始汇率观测，缺失保持缺失；组合估值中的币种换算允许沿用最近已公布汇率并明确为估值参考。年度收益按后一规则计算，以免把节假日前后遗漏的汇率变化从年度收益中丢失。跨时点价格比另保留原始观察时点，不把它解释为同步成交价。')
 m.h('附录二、估计方法与完整结果')
 m.eq('ols');m.eq('hac')
 m.p('OLS采用数值最小二乘求解。协方差矩阵中z_t为解释变量向量与回归残差之积，L=3，并乘以T/(T−K)作有限样本修正。事件样本按拍卖日期排序，3阶表示3场相邻事件，不是3个日历日。各项p值和区间采用T−K自由度的t分布。HC3替代结果根据杠杆值调整残差平方。')
 m.eq('ci');m.eq('holm')
 m.p('政策状态边际系数的区间同时使用主项、交互项的方差及其协方差。图12的阴影为逐点区间，未将不同政策水平的多次观察解释成一个整体显著性结论。Holm程序对8项主要假设的p值排序，逐步调整，以统一控制家族错误率。')
 variant_names={'baseline':'基准HAC(3)','HAC6':'HAC(6)','HC3':'异方差稳健HC3','exclude_2020':'剔除2020年','exclude_FOMC':'剔除FOMC同日','exclude_company_events_2014plus':'2014年后剔除公司事件','first_half':'2010—2017年','second_half':'2018—2025年','winsor_1pct':'双侧1%缩尾','tenor_2':'2年期对照','tenor_5':'5年期对照','tenor_30':'30年期对照'}
 m.table('TSM收益模型稳健性检验',['设定','解释项','系数','95%区间','p值','样本量'],[
 [variant_names[r.variant],('投标倍数' if r.term=='btc_z' else '交互项'),f'{r.coefficient:.3f}',f'[{r.lo:.3f}, {r.hi:.3f}]',f'{r.p:.4f}',str(r.n)] for r in ROB.itertuples()],
 '完整列示，不按显著性筛选；替代设定属于补充分析，p值未另作全表多重检验校正。')
 m.table('替代拍卖指标的估计',['指标','结果','系数','95%区间','p值','样本量'],[
 [{'high_median_bp_z':'报价宽度','dealer_share_z':'交易商份额','indirect_share_z':'间接份额'}[r.variable],('国债收益率变化' if r.outcome=='yield' else 'TSM收益'),f'{r.beta:.3f}',f'[{r.lo:.3f}, {r.hi:.3f}]',f'{r.p:.4f}',str(r.n)] for r in ALT.itertuples()],
 '每种指标相对过去24场同期限拍卖标准化；结果单位分别为基点和百分点。')
 m.h('附录三、课程体会')
 m.p('计算机科学训练强调数据结构、算法过程与结果复现，金融市场分析则要求进一步明确数据所代表的金融权利、现金流和制度条件。将投标倍数写入程序以前，需要确定公众获配与央行续作的边界；计算两地股价以前，需要处理每份存托股对应股数、币种和交易时间；分析期货盈亏以前，需要区分最终方向、逐日结算和保证金支付。课程五章内容因此形成一条连续的分析路径：市场功能确定主体与交易关系，货币市场提供短期资金价格，资本市场完成现金流定价，外汇市场处理跨币种收益，期货市场解释预期与风险转移。定量方法的作用，是把这些概念转化为可核对的计算，并使每一个结论与相应观察相对应。')
 return m

def course_content():
 m=Manuscript('课程研究稿');c=m.c
 m.h('一、问题提出与市场联系')
 m.p('美联储政策、国债荷兰式拍卖和台积电股票，分别体现短期资金定价、政府融资与企业股权定价。三者通过利率、资产配置和汇率联系起来。本文研究不同政策环境下，十年期国债拍卖所反映的投标需求与台积电收益的对应关系，并以课程中的货币市场、资本市场、外汇市场和期货市场知识解释其机制。')
 m.p('国债一级市场为财政部募集资金，二级市场为投资者提供债权转让和价格信息。台积电既有台湾普通股2330，也有美国存托股TSM，因此能够进一步观察币种与交易时差。股价上涨反映既有股权重新定价，通常不直接形成企业新增经营资金；国债二级成交也应与财政部新发行分别统计。'+c('auction_rules','tsmc_faq'))
 m.p('样本覆盖2010—2025年，原始拍卖记录5,433条，筛选得到1,220场常规名义附息国债拍卖，主样本为192场十年期拍卖。TSM与台股分别有4,024条和3,913条交易日价格。利率、汇率和股价按各自观察单位保存，回归使用完整配对样本。'+c('treasury_api','prices','fred_rates','fred_policy','fred_fx'))
 m.fig(1)
 m.h('二、货币市场与美联储政策环境')
 m.p('美联储确定联邦基金利率目标区间，EFFR则是市场交易形成的有效利率。准备金余额利率IORB和隔夜逆回购工具影响资金持有者的机会成本，帮助政策目标传递到隔夜资金市场。SOFR衡量以国债为抵押的融资，其交易条件与无抵押的联邦基金交易不同，不能与政策目标混为同一统计变量。'+c('policy_implementation','effr','sofr','iorb'))
 m.p('短期国库券以贴现方式定价，银行贴现率采用面值和360天基数，投资收益率则以实际支付金额为基数。设面值10,000美元、剩余91天、贴现率5%，价格为9,873.61美元；按365天折算的投资收益率为5.1343%。报价口径差异需要先于收益比较处理。'+c('treasury_pricing'))
 m.eq('bill')
 m.p('长期国债收益率还包含未来短期利率预期和期限风险补偿，因而不与当前政策利率保持固定差额。2022、2023和2024年平均EFFR分别为1.692%、5.026%和5.142%，TSM同期复权收益分别为−36.75%、42.33%和92.58%。这些年度事实要求把资金价格与企业增长信息共同纳入解释。')
 m.p('政策利率上限是事前可知的政策参数，公告所带来的政策意外则依赖市场此前预期。当前利率不变，也可能因未来政策路径信息改变而影响长期收益率。本文用前一交易日政策上限刻画拍卖时的资金环境，并把政策意外另列补充检验，避免将两类信息赋予相同含义。')
 m.p('财政部决定国债的发行规模与期限，美联储管理政策工具和所持资产，两类主体通过国债市场联系。SOMA续作对到期资产进行交换，公众则以资金取得新增证券，分清交易性质才能衡量市场承担的发行数量。一级市场完成融资，二级市场和回购融资提供价格与流动性条件，市场联系由此落实到具体金融权利。')
 m.p('回购市场连接长期债券与短期融资。假设交易商持有市值100的国债，抵押折扣为2%，可取得的融资为98，其余2由自有资金承担。若价格降至95，而折扣保持2%，对应融资能力变为93.1，减少4.9。即使债券将按合同支付，期间价格下降仍会收紧抵押融资。这一设定说明，国债需求既受预期收益影响，也受融资能力约束，政策资金价格可通过中介机构传到拍卖报价。')
 m.fig(2)
 m.h('三、荷兰式拍卖与资本市场定价')
 m.p('美国国债荷兰式招标采用统一价格规则。竞争性投标按要求收益率由低到高接受，直到满足发行量；边际档超额时按比例配售。低收益率报价对应较高债券价格，边际中标收益率因此协调发行人的融资需求与投资者愿意提供资金的条件，所有中标者按相应统一价格结算。'+c('auction_how'))
 m.eq('stop')
 m.p('设竞争性发行量100，四档投标收益率依次为4.00%、4.05%、4.08%、4.12%，数量为30、25、35、30。前三档累计90，最后一档获配10，配售比例1/3，边际收益率4.12%。该演算表明，中标收益率是边际数量条件确定的价格变量，不能用投标收益率简单平均替代。')
 m.p('统一价格只规定中标者支付相同的结算价格，并未消除投标排序。在固定现金流下，要求收益率越低，愿付价格越高，较积极的报价因此先获得配售。若上述最后一档要求收益率改为4.20%，总投标量与投标倍数均不变，边际收益率却升至4.20%。这一比较将需求数量与愿付价格分开，使拍卖信息的解释具有明确的数量基础。')
 m.p('投标倍数由公众投标额除以公众获配额得到。若投标额由100增至110，而发行量由40增至50，投标倍数会由2.50降至2.20，尽管绝对投标需求增加。因此，判断需求应同时考察发行规模、收益率和获配结构。美联储SOMA到期续作属于附加配售，本文重构公众投标倍数时将其分离。'+c('fed_treasuries','auction_faq'))
 m.eq('btc')
 m.p('统一价格下的参与者仍会权衡获配数量、支付价格和后续交易。财政部的机制实验与后续投标研究分别讨论融资收入、获配分布和策略性报价，说明支付规则与规则下的行为需要共同分析。'+c('uniform1998','auction_strategy'))
 m.table('不同期限常规国债拍卖的比较',['期限 年','场次','平均投标倍数','交易商份额 %','间接份额 %'],[
 [str(t),str(int(ASTAT.loc[t,'n'])),f'{ASTAT.loc[t,"btc_mean"]:.3f}',f'{ASTAT.loc[t,"dealer_pct"]:.2f}',f'{ASTAT.loc[t,"indirect_pct"]:.2f}'] for t in [2,5,10,30]],
 '2010—2025年逐场算术平均；获配份额以竞争性中标额为分母。美国财政部数据，作者计算。')
 m.p('十年期平均投标倍数2.630，平均一级交易商份额27.76%，间接份额57.72%。间接投标者按委托渠道定义，并非境外投资者的同义词。各期限平均投标倍数不同，需要使用同期限历史作为比较基准。本文1,220场公众投标倍数重构误差均在两位小数舍入范围内，竞争性获配份额逐笔合计为100%。')
 m.fig(4)
 m.p('债券价格等于约定票息和本金的贴现值。票息由合同确定，市场收益率变化则改变当前现值。设年票息4.5%、面值100、剩余10年且半年付息，收益率4.519%时价格99.8485；收益率上升100个基点后价格为92.2486。信用履约与期间价格波动由不同机制决定。')
 m.eq('bond')
 m.p('该债券修正久期7.9795、凸性76.1744。久期一阶近似给出−7.98%的价格变化，加入凸性后为−7.60%，与现金流精确定价接近。期限越长，远期现金流占比通常越大，利率变化对现值的影响也更明显。')
 m.p('这一反向关系可以直接对现金流现值逐项求导：各期正现金流的导数均为负，期数越大，相应敏感性权重越高。收益率表示购买价格与全部未来现金流之间的贴现关系，票面利率决定合同票息，持有期收益还取决于卖出价格和期间收入。用其中一个数值替代其他两项，会把合同条件、市场定价和投资结果混为一体。')
 m.eq('convex');m.fig(19)
 m.p('股票价格还取决于未来收益增长与股权风险补偿。稳定增长模型将下一期股利除以必要收益率与增长率之差。在其他条件固定时，无风险利率提高压低现值；当盈利预期同时改善，总价格变化还取决于两者相对幅度。台积电2025年营收增长31.6%，稀释每股收益由2024年的45.25新台币增至66.25新台币，为企业增长信息提供了直接资料。'+c('tsmc2025'))
 m.p('设下一期股利1、必要收益率9.5%、长期增长率4%，模型价格为18.1818；其他条件不变而必要收益率提高25个基点，价格降至17.3913。若增长率也提高25个基点，分母恢复原值。这一演算将利率与增长预期分开，解释了实际股价为何可能与只改变贴现率的局部结果不同。')
 m.eq('gordon')
 m.p('这种现金流差异还决定利率风险管理的对象。固定票息国债在发行后仍按合同支付，市场利率变化首先重新分配其现值；台积电的收入与盈利同时随产品需求、成本和投资发生变化。若共同消息提高盈利增长预期，又抬高未来利率预期，股价和国债收益率就可能同向变动。分析国债拍卖与个股的联系，需要同时保留折现率与经营现金流两条作用路径。')
 m.h('四、外汇市场与台积电两地价格')
 m.p('以E表示每美元的新台币数量，新台币投资者的美元资产收益同时包含股票收益和汇率变动，简单收益使用乘积，对数收益可以加总。2022年TSM美元收益为−36.75%，美元对新台币升值10.78%，折算新台币收益约−29.93%；2025年美元收益55.95%，美元对新台币变动−4.33%，折算收益约49.20%。')
 m.eq('fxreturn');m.fig(13)
 m.p('每单位TSM美国存托股对应5股普通股，比较两地价格必须处理股数和币种。本文跨时点价格比使用美国收盘、同日或此前最近的台湾收盘和纽约午间汇率，其2024年、2025年中位数分别为16.49%、22.83%。该比值包含信息更新与市场分割，同步套利计算还需相同时点与转换成本。台湾反应则按美国事件后第一个实际交易日匹配。'+c('tsmc2024','adr_sec'))
 m.eq('adr');m.eq('adrdecomp')
 m.p('该分解由两地价格比定义直接得到，分别保留台股变化、汇率变化和相对价格比变化。固定台湾股价时，美元升值降低其美元换算价格；固定美元资产价格时，新台币投资者则取得正的汇率收益。两个结论对应不同的持仓和固定条件，说明币种分析必须先明确资产和投资者的计价基础。')
 m.p('企业经营也存在汇率暴露。台积电2024年披露，按该年经营结构，美元对新台币贬值1%对应营业利润率下降约0.4个百分点。销售、成本及资本支出的币种分布决定经营敏感性。无套利模型下，远期汇率由即期汇率和两种货币利率共同决定；即期32、半年期限、新台币利率2%、美元利率5%时，理论远期为31.5317新台币/美元，表达融资成本关系。')
 m.p('2025年公司新台币营收增长31.6%，美元营收增长35.9%，体现报告币种对增长率的影响。企业可通过远期锁定未来美元收入的换汇条件，但套保金额与期限应匹配相应收入，资本支出和外币债务还可能形成自然抵消。财务报告中的局部敏感性用于说明经营结构，市场价格中的币种换算用于说明投资收益，两者分别计算。')
 m.eq('cip')
 m.p('远期汇率的方向可以通过融资复制核对。以新台币借款买入一美元，再将美元投资至到期，其本息金额取决于美元利率；将新台币借款本息除以美元投资本息，即得到同期限远期的无套利比价。本例美元利率较高，分母增长较快，远期的新台币每美元报价低于即期。对未来收入卖出美元远期所锁定的是换汇条件，企业仍需承担销售数量和回款时间变化。')
 m.h('五、期货预期与逐日结算')
 m.p('联邦基金期货以100减对应月份日历日平均EFFR报价，因此期货指数上涨代表所隐含平均利率下降。若月内前后各15天，前期利率5%、后期预期4.75%，月均为4.875%，指数95.125。当月指数变化12.5个基点对应会后利率下降25个基点，差异来自月内加权。'+c('fedfutures','fedfutures_rules'))
 m.eq('futures')
 m.p('货币市场期货也用于测量政策意外。实际下载的政策意外文件截止2023年12月，本文补充样本限于这一覆盖期；2024—2025年使用政策利率状态，不延伸政策意外数据。期货公告窗口与股票整日收益分别保留其观察频率。'+c('policy_surprises','mpsfile'))
 m.p('按日历日EFFR复算，2022年3月平均利率为0.200968%，对应最终结算指数99.799032；2023年7月和2024年9月分别为94.880000和94.870000。这些数值是合约结算公式的历史复算，公告前交易的期货价格还包含当时预期。将预期报价与实现后的结算指数区分，才能讨论市场是否提前反映政策。')
 m.p('国债期货可按DV01匹配债券利率敏感性，套保仍涉及转换因子、交割券和基差。逐日结算将每天盈亏转化为现金流，保证金使持有能力取决于价格路径。设期货初价110点、每点1,000美元，初始权益5,000美元、维持保证金4,000美元；跌至107点时权益2,000美元，需要补充资金。最终涨至111点，并不消除此前资金支付要求。这是明确参数下的规则演算。'+c('treasury_futures'))
 m.p('若债券组合每个基点价值8,000美元，期货每份合约对应80美元，可用约100份反向合约匹配一阶利率敏感性。台积电股票还包含经营和增长风险，其风险并非由国债期货全部复制。套期保值需要明确被管理的暴露，逐日保证金则要求另外安排流动资金，即使现货和期货最终价值变化相互抵消，支付时点也可能不同。')
 m.eq('vmargin')
 m.p('式中，N_c为带方向的合约数量，M为每点价值，W为账户权益，I为补充资金，C为费用。未补资权益路径直接揭示实际支付需求，最终盈亏则取决于开仓与平仓的价格差。')
 m.fig(23)
 m.p('现货债券投资者若担心收益率上升导致价格下降，可卖出国债期货，以期货价格下降时的盈利抵补现货损失；担心未来购债成本上升的投资者则可采用相反方向。套保方向由未来买卖需求决定。即使按DV01匹配，收益率曲线不同期限的变化幅度、可交割券变化及基差波动仍会产生误差，因此合约数量与现金准备应共同安排。')
 m.h('六、样本结果与综合判断')
 m.p('十年期拍卖指标按过去24场同期限均值和标准差计算，至少需要12场历史。政策变量使用拍卖前一交易日目标区间上限，模型控制发行规模、事前十年期收益率、续发行和时间趋势。四类结果变量分别为国债收益率变化、TSM收益、相对SPY收益与台股次日开盘缺口，均有177条完整观测。')
 m.p('两场2,500万美元的小额应急测试拍卖从常规发行中单列，证券期限按当期剩余期限归组。台股2025年12月22个交易日的收盘价逐日与证交所核对，最大差为0；这是一项具体月份的来源交叉核验。回归保留缺失值边界，未把跨市场不同日历造成的空缺写成实际观测。'+c('twse','contingency2019'))
 m.eq('regression')
 m.p('式中，A为标准化投标倍数，F为事前政策利率，X为上述控制变量，Y为相应市场结果。交互项使投标倍数的边际系数随政策状态变化，避免将所有利率环境合并为一个固定斜率。')
 m.table('主样本估计结果摘要',['结果','投标倍数系数','95%区间','原始p值','Holm p值'],[
 [lab,f'{SUMMARY["main_regressions"][key]["coefficients"]["btc_z"]:.3f}',f'[{SUMMARY["main_regressions"][key]["lo"]["btc_z"]:.3f}, {SUMMARY["main_regressions"][key]["hi"]["btc_z"]:.3f}]',f'{SUMMARY["main_regressions"][key]["p"]["btc_z"]:.4f}',f'{REG[(REG.model==key)&(REG.term=="btc_z")].iloc[0].p_holm:.4f}'] for key,lab in [('yield','国债收益率变化 bp'),('tsm','TSM收益 %'),('market_adjusted','相对SPY收益 %'),('taiwan_gap','台股开盘缺口 %')]],
 'HAC(3)标准误；各模型n=177。主项为政策上限0%的参数化系数，实际政策水平按主项加交互项解释；Holm校正同时覆盖四模型的主项与交互项8项假设。')
 m.p('TSM收益模型主项为−0.078个百分点，95%区间[−0.362,0.206]；政策交互项为0.138，区间[−0.033,0.308]。8项主要假设经Holm校正后，在统一5%家族错误率标准下均未达到拒绝阈值。正文据此保留政策、拍卖与个股之间的机制分析，同时将投标倍数解释为需要结合其他信息观察的需求指标。'+c('newey_west','holm'))
 m.p('制度与样本共同表明：美联储影响资金机会成本，荷兰式拍卖把发行数量与投标需求汇集到边际定价，台积电则同时承受增长预期、折现率与汇率变化。国债收益率下降与个股上涨之间并非固定对应。完整数据分析保留替代指标、窗口、子样本和标准误设定，逐项核对结果的适用口径。')
 m.p('2023年11月8日拍卖收益率4.519%、投标倍数2.45，当日十年期参考收益率下降9个基点，TSM对数收益约−0.44%；2025年4月9日投标倍数2.67，国债收益率上升8个基点，TSM与SPY对数收益约11.60%和9.99%。这些整日结果要求同时考察共同消息和企业信息，拍卖结果不能代替完整的市场解释。')
 m.h('七、课程体会')
 m.p('计算机科学训练强调数据结构与结果复现，金融市场分析还要求明确数据代表的金融权利和现金流。投标倍数计算需要区分公众认购与央行续作，两地股价比较需要处理股数、币种和时点，期货分析需要同时计算收益与支付能力。五章知识由此形成连续路径：市场功能确定交易关系，货币市场提供资金价格，资本市场完成现值定价，外汇市场解释跨币种收益，期货市场处理预期和风险转移。定量计算的作用，是使这些概念相互核对，并将每个判断对应到具体观测。')
 return m

def set_font(obj,east='SimSun',latin='Times New Roman',size=12,bold=False):
 obj.font.name=latin;obj.font.size=Pt(size);obj.font.bold=bold;obj.font.color.rgb=RGBColor(0,0,0)
 rp=obj._element.get_or_add_rPr();fonts=rp.rFonts
 if fonts is None:fonts=OxmlElement('w:rFonts');rp.insert(0,fonts)
 for k,v in [('ascii',latin),('hAnsi',latin),('eastAsia',east),('cs',latin)]:fonts.set(qn('w:'+k),v)

def setup(doc):
 sec=doc.sections[0];sec.page_width=Cm(21);sec.page_height=Cm(29.7)
 sec.top_margin=Cm(2.4);sec.bottom_margin=Cm(2.2);sec.left_margin=Cm(2.6);sec.right_margin=Cm(2.4)
 sec.header_distance=Cm(1);sec.footer_distance=Cm(1)
 for n in ['Normal','Body Text']:
  st=doc.styles[n];set_font(st,size=12)
  st.paragraph_format.line_spacing=1.25;st.paragraph_format.space_after=Pt(5)
  st.paragraph_format.first_line_indent=Pt(24)
 for n in ['Heading 1','Heading 2','Heading 3']:
  st=doc.styles[n];set_font(st,east='SimHei',size=12,bold=False)
  st.paragraph_format.first_line_indent=Pt(0);st.paragraph_format.space_before=Pt(12);st.paragraph_format.space_after=Pt(6)
  st.paragraph_format.line_spacing=1.25;st.paragraph_format.keep_with_next=True
 set_font(doc.styles['Title'],east='SimHei',size=14)
 doc.styles['Title'].paragraph_format.first_line_indent=Pt(0)
 doc.styles['Title'].paragraph_format.alignment=WD_ALIGN_PARAGRAPH.CENTER
 doc.styles['Title'].paragraph_format.space_after=Pt(12)

def math_fragments():
 md='\n\n'.join(f'EQKEY_{key}\n\n$$\n{latex}\n$$' for key,latex in EQUATIONS.items())
 p=OUT/'equations.md';p.write_text(md)
 dest=OUT/'equations_native.docx'
 subprocess.run(['pandoc','--from=markdown','--to=docx',str(p),'-o',str(dest)],check=True,capture_output=True)
 mathdoc=Document(dest);out={};key=None
 for par in mathdoc.paragraphs:
  if par.text.startswith('EQKEY_'):key=par.text.removeprefix('EQKEY_')
  els=par._p.xpath('.//m:oMathPara') or par._p.xpath('.//m:oMath')
  if els and key:out[key]=copy.deepcopy(els[0])
 if len(out)!=len(EQUATIONS):raise RuntimeError(('math count',len(out),len(EQUATIONS)))
 return out

def note(doc,text):
 p=doc.add_paragraph();p.paragraph_format.first_line_indent=Pt(0);p.paragraph_format.space_after=Pt(6)
 for run in [p.add_run(text)]:set_font(run,size=9)
 return p

def table(doc,title,headers,rows,caption_n,note_text=''):
 p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Pt(0);p.paragraph_format.keep_with_next=True
 set_font(p.add_run(f'表{caption_n}　{title}'),size=10.5)
 tab=doc.add_table(rows=1,cols=len(headers));tab.autofit=False
 total=16.0
 lens=[max(len(str(h)),max([len(str(row[j])) for row in rows]+[1])) for j,h in enumerate(headers)]
 weights=np.sqrt(np.minimum(lens,28));widths=total*weights/weights.sum()
 for j,h in enumerate(headers):tab.rows[0].cells[j].text=str(h)
 for row in rows:
  cells=tab.add_row().cells
  for j,value in enumerate(row):cells[j].text=str(value)
 for i,row in enumerate(tab.rows):
  trpr=row._tr.get_or_add_trPr();cant=OxmlElement('w:cantSplit');trpr.append(cant)
  if i==0:
   rep=OxmlElement('w:tblHeader');trpr.append(rep)
  for j,cell in enumerate(row.cells):
   cell.width=Cm(float(widths[j]));cell.vertical_alignment=1
   tcpr=cell._tc.get_or_add_tcPr();borders=OxmlElement('w:tcBorders')
   for edge in ['top','left','bottom','right']:
    e=OxmlElement('w:'+edge);e.set(qn('w:val'),'single');e.set(qn('w:sz'),'4');e.set(qn('w:color'),'D9D9D9');borders.append(e)
   tcpr.append(borders)
   margins=OxmlElement('w:tcMar')
   for edge,val in [('top',65),('bottom',65),('left',85),('right',85)]:
    e=OxmlElement('w:'+edge);e.set(qn('w:w'),str(val));e.set(qn('w:type'),'dxa');margins.append(e)
   tcpr.append(margins)
   if i==0:
    sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'E8EEF3');tcpr.append(sh)
   for p in cell.paragraphs:
    p.paragraph_format.first_line_indent=Pt(0);p.paragraph_format.line_spacing=1.05;p.paragraph_format.space_after=Pt(1)
    p.alignment=WD_ALIGN_PARAGRAPH.LEFT if (j==0 or len(str(cell.text))>25) else WD_ALIGN_PARAGRAPH.CENTER
    for run in p.runs:set_font(run,size=9.5 if len(headers)>=6 else 10)
 if note_text:note(doc,note_text)

def build(m,mathmap,filename):
 doc=Document();setup(doc)
 doc.core_properties.title='美联储政策环境下国债荷兰式拍卖与台积电定价研究'
 doc.core_properties.author='';doc.core_properties.subject='金融市场学课程研究'
 # Remove inherited paragraph borders from the default template.
 for node in list(doc.styles.element.xpath('.//w:pBdr')):node.getparent().remove(node)
 p=doc.add_paragraph();p.paragraph_format.space_before=Pt(80);p.paragraph_format.first_line_indent=Pt(0)
 p.alignment=WD_ALIGN_PARAGRAPH.CENTER;set_font(p.add_run('《金融市场学》课程研究'),east='SimHei',size=20)
 p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Pt(0);p.paragraph_format.space_before=Pt(28)
 set_font(p.add_run('美联储政策环境下国债荷兰式拍卖\n与台积电定价研究'),east='SimHei',size=18)
 p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Pt(0);p.paragraph_format.space_before=Pt(18)
 set_font(p.add_run(m.name),size=14)
 for text in ['学生：________________','学号：________________','任课教师：王继东','学期：2026年秋季学期','数据样本：2010—2025年','资料核验日期：2026年10月23日']:
  p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Pt(0);set_font(p.add_run(text),size=12)
 sec=doc.add_section(WD_SECTION_START.NEW_PAGE);sec.footer.is_linked_to_previous=False
 pn=OxmlElement('w:pgNumType');pn.set(qn('w:start'),'1');sec._sectPr.append(pn)
 p=sec.footer.paragraphs[0];p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Pt(0)
 fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');p._p.append(fld)
 p=doc.add_paragraph('美联储政策环境下国债荷兰式拍卖与台积电定价研究',style='Title')
 for node in list(p._p.xpath('.//w:pBdr')):node.getparent().remove(node)
 abstract=('摘要：本文运用金融市场概述、货币市场、资本市场、外汇市场和期货市场知识，研究美联储政策环境、美国国债统一价格拍卖与台积电定价的联系。基于2010—2025年1,220场常规附息国债拍卖及两地股票、利率和汇率数据，以192场十年期拍卖为核心，结合现金流定价、币种收益分解和事件回归。结果表明，拍卖数量、边际价格与获配结构应联合解释；177条完整事件估计经多重检验校正后，单一投标倍数未形成台积电收益的稳定方向判据。股票增长预期、资金机会成本和汇率共同参与跨市场定价。')
 p=doc.add_paragraph(abstract);p.paragraph_format.first_line_indent=Pt(0)
 p=doc.add_paragraph('关键词：美联储；荷兰式拍卖；国债定价；台积电；跨市场联系');p.paragraph_format.first_line_indent=Pt(0)
 doc.add_paragraph()
 md=['# 美联储政策环境下国债荷兰式拍卖与台积电定价研究','',abstract,'','关键词：美联储；荷兰式拍卖；国债定价；台积电；跨市场联系','']
 eqn=0;tn=0;fn=0;bodycount=0;figmap={}
 for b in m.blocks:
  kind=b[0]
  if kind=='h':doc.add_paragraph(b[2],style='Heading '+str(b[1]));md.extend(['#'*(b[1]+1)+' '+b[2],''])
  elif kind=='p':
   p=doc.add_paragraph(b[1]);p.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY;bodycount+=len(re.findall(r'[\u4e00-\u9fff]',b[1]));md.extend([b[1],''])
  elif kind=='eq':
   eqn+=1;p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Pt(0);p.paragraph_format.space_before=Pt(3);p.paragraph_format.space_after=Pt(6)
   p._p.append(copy.deepcopy(mathmap[b[1]]));set_font(p.add_run(f'　（{eqn}）'),size=10)
   md.extend(['$$',EQUATIONS[b[1]],'$$',''])
  elif kind=='fig':
   fn+=1;num=b[1];figmap[num]=fn;fm=FIGMETA[num]
   p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Pt(0);p.paragraph_format.keep_with_next=True
   p.add_run().add_picture(str(FIG/fm['file']),width=Cm(15.4))
   p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Pt(0);p.paragraph_format.keep_with_next=True
   set_font(p.add_run(f'图{fn}　{fm["title"]}'),size=10.5)
   source_map={1:'FRED、Yahoo Finance',2:'FRED',3:'美国财政部',4:'美国财政部',5:'美国财政部、FRED',6:'美国财政部',7:'美国财政部',8:'美国财政部、Yahoo Finance',9:'美国财政部、FRED',10:'美国财政部、FRED、Yahoo Finance',11:'美国财政部、FRED、Yahoo Finance',12:'美国财政部、FRED、Yahoo Finance',13:'FRED、Yahoo Finance',14:'FRED、Yahoo Finance',15:'美国财政部、Yahoo Finance',16:'旧金山联储、Yahoo Finance',17:'台积电月营收公告',18:'本文明确设定的债券现金流模型',19:'本文明确设定的债券现金流模型',20:'本文明确设定的股利增长模型',21:'FRED、CME合约规则',22:'FRED、Yahoo Finance',23:'本文明确设定的逐日结算情景',24:'本文明确设定的利率平价情景',25:'FRED',26:'本文明确设定的统一价格拍卖演算'}
   note(doc,fm['note']+' 资料来源：'+source_map[num]+'，作者计算绘制。')
   md.extend([f'![图{fn} {fm["title"]}](../figures/{fm["file"]})',fm['note'],''])
  elif kind=='table':
   tn+=1;table(doc,b[1],b[2],b[3],tn,b[4]);md.extend([f'表{tn}　{b[1]}','|'+'|'.join(b[2])+'|','|'+'|'.join(['---']*len(b[2]))+'|'])
   md.extend('|'+'|'.join(map(str,row))+'|' for row in b[3]);md.extend([b[4],''])
 # Rewrite catalog figure mentions in prose to their actual manuscript numbers.
 # Placeholders are resolved in content before publication; exact matching handles
 # the few prose references whose original catalog ordering differs.
 if m.name=='扩展研究稿':
  replacements={'图2显示':f'图{figmap[2]}显示','图4进一步':f'图{figmap[4]}进一步','图20保持':f'图{figmap[20]}保持',
    '见图15':f'见图{figmap[15]}','图23设定':f'图{figmap[23]}设定','图12的阴影':f'图{figmap[12]}的阴影'}
  for p in doc.paragraphs:
   if p.style.name.startswith('Heading'):continue
   for old,new in replacements.items():
    if old in p.text:
     for run in p.runs:run.text=run.text.replace(old,new)
  for old,new in replacements.items():md=[x.replace(old,new) for x in md]
 doc.add_paragraph('参考文献',style='Heading 1');md.extend(['## 参考文献',''])
 for i,key in enumerate(m.cited,1):
  ref=REFS[key];pub=ref.get('publication','')
  kind='EB/OL'
  if key in ['auction_strategy','phillot','newey_west','holm','mackinlay']:kind='J/OL'
  elif key in ['uniform1995','uniform1998','bauer_swanson','gss','bernanke_kuttner','auction_pressure','long_rates_equity','gao2026','tsmc2024','tsmc2025']:kind='R/OL'
  elif key in [x[0] for x in EXTRA_REFS] and key not in ['calendar']:kind='DB/OL'
  text=f'[{i}] {ref["author"]}. {ref["title"]}[{kind}]. {pub} [2026-10-23]. {ref["url"]}'
  p=doc.add_paragraph();p.paragraph_format.first_line_indent=Pt(0);p.paragraph_format.line_spacing=1.1;p.paragraph_format.space_after=Pt(5)
  set_font(p.add_run(text),size=9.5);md.append(text)
 dest=OUT/filename;doc.save(dest)
 (OUT/filename.replace('.docx','.md')).write_text('\n'.join(md))
 statsout={'filename':filename,'body_chinese_characters':bodycount,'equations':eqn,'figures':fn,'tables':tn,'references':len(m.cited),'reference_keys':m.cited}
 (OUT/filename.replace('.docx','_metrics.json')).write_text(json.dumps(statsout,ensure_ascii=False,indent=2))
 print(json.dumps(statsout,ensure_ascii=False))
 return statsout

def main():
 mathmap=math_fragments()
 results=[build(long_content(),mathmap,'金融市场学_扩展研究稿.docx'),build(course_content(),mathmap,'金融市场学_课程研究稿.docx')]
 (OUT/'manuscript_metrics.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
