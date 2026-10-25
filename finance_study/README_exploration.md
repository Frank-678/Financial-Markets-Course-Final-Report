# 半导体跨市场关系：探索数据与复算

当前成果：[Markdown报告](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/blob/REPORT/finance_study/outputs/金融市场学_半导体跨市场定价报告.md)。分析与数字复核见[报告分析过程](../docs/report_analysis_process.md)；快速复核执行 `python extension/verify_report.py`。

数据包用途：比较候选研究问题、检查近似数学关系、选择后续研究主线。包内不含论文正文。

## 已完成的范围

- 11家企业、13只股票、43,679条原始企业交易日记录；总体历史窗口为2010—2025年，各企业按上市及数据可得时间取样。
- 企业：台积电、中芯国际、华虹半导体、中微公司、北方华创、兆易创新、三星电子、英伟达、AMD、英特尔、ASML。
- 台积电包含台湾普通股与美股ADS；中芯国际包含A股与香港上市股份。代码标识SMIC_H仅表示港股，并非将该红筹公司的港股严格归类为H股。
- ASML价格为其美国上市股票；三星电子包含多元业务，企业比较不等同于纯业务对照。
- 274组模型、827个全样本非常数系数检验。模型数量并不代表相互独立的经济证据。
- 142个营收公告对应的美国交易日；135次政策事件中133次与当日美股交易日匹配。
- 八只亚洲股票共同日期样本为1019天，2020-08-13至2025-12-30。

## 变量、单位与时序

`ret`、个股/ETF收益和开盘跳空均以100×自然对数比值计算。
`industry = r_SOXX - r_SPY`，为半导体相对大盘的收益，不是纯技术增长冲击。
`yield10 = dy_DGS10 / 10`，一单位为十年期国债收益率上升10基点。
`fx_ret = 100×Δln(每美元对应的新台币数)`，正值表示新台币对美元贬值。

营收同比增长率：`g_m = 100×(Revenue_m / Revenue_(m-12) - 1)`。
公告更新：`acceleration10 = (g_m - g_(m-1))/10`，一单位为同比增速较上月提高10个百分点。
`ar_innovation10`使用公告前最多36个月、至少25个月的已发布数据建立AR(1)参考预测，随后计算本次增长与参考预测的差额。
两者均为机械参考更新，不能写成分析师一致预期差。
每日已知营收变量严格滞后实际公告日；历史营收表采用现行可得口径，未将其冒充逐期归档的实时版本。

USMPD的`MP1`表示当前会议联邦基金目标利率意外，`target25 = MP1/0.25`，一单位为25基点。
`ED4`表示第4个季度货币市场期货合约的隐含利率变化，`path10 = ED4/0.1`，一单位为10基点。
数据库从2022年起使用SOFR期货替代Eurodollar期货。这是期货隐含利率变化，并不等同于实际政策利率变动，也包含风险溢价因素。
货币政策期货变化取公告沟通窗口；台积电等个股取当日全日收益，两个窗口在表述上予以区分。

跨市场开盘检验将美国收盘映射到严格晚于该美国交易日的下一亚洲交易日。
亚洲节假日期间的美国收益按目标开盘日累积，每个目标日只保留一个观测。
共同日期比较限定只有一个美国交易时段；每个企业对应相同目标日期和同一个美国交易日。
所有开盘模型均剔除本地现金除息日；日内分解模型还剔除美国除息日。
首个数据日期在2014年以后、属于新上市的股票，剔除最初20个本地交易日。

## 结果一：营收更新

在营收公告对应的美国交易日估计：

`r_i,t = alpha_i + beta_M,i×r_SPY,t + beta_S,i×industry_t + theta_i×acceleration10_m + error_i,t`。

台积电估计式：
`r_TSM ≈ 0.141159 + 0.720494×r_SPY + 0.864714×industry + 0.213641×acceleration10`。

ASML估计式：
`r_ASML ≈ -0.044078 + 1.063541×r_SPY + 0.884829×industry + 0.136334×acceleration10`。

下表界限为95% HAC区间；p为双侧检验，BH_p按该模型家族校正。

| outcome | beta | low | high | p | BH_p |
| --- | --- | --- | --- | --- | --- |
| ret | 0.213641 | 0.065739 | 0.361542 | 0.004951 | 0.007073 |
| r_ASML | 0.136334 | 0.03597 | 0.236699 | 0.00812 | 0.010591 |
| r_NVDA | -0.020645 | -0.305063 | 0.263774 | 0.886086 | 0.886086 |
| r_AMD | -0.085075 | -0.341056 | 0.170907 | 0.512178 | 0.60867 |
| r_INTC | -0.040005 | -0.175436 | 0.095426 | 0.560126 | 0.622362 |

改用AR(1)参考更新后，台积电的更新系数为0.230615、ASML为0.144803。
台积电更新系数在剔除2020年、剔除2025年、剔除三次最大更新后保持正值；所有设定均保留在information_coefficients.csv。
原始营收增长水平与利率的交互项、软阈值状态模型没有稳定提高留出表现，未将其选为主结论。

## 结果二：利率期货路径修正

政策事件样本中估计：`r_i = alpha_i + b_target,i×target25 + b_path,i×path10 + error_i`。

台积电完整估计式：`r_TSM ≈ 0.334391 + 1.237557×target25 - 0.808397×path10`。
其中当前目标利率意外系数区间包含0，不能仅据其点估计给出正向经济结论。
下表为控制当前目标意外后的期货路径系数。

| outcome | beta | low | high | p | BH_p |
| --- | --- | --- | --- | --- | --- |
| ret | -0.808397 | -1.23915 | -0.377644 | 0.000303 | 0.00212 |
| r_SOXX | -0.708795 | -1.238892 | -0.178698 | 0.009168 | 0.027505 |
| r_NVDA | -0.682535 | -1.505977 | 0.140907 | 0.103456 | 0.229698 |
| r_ASML | -0.86729 | -1.465929 | -0.268652 | 0.004847 | 0.016964 |
| TSM_relative | -0.201314 | -0.50995 | 0.107322 | 0.199189 | 0.321766 |
| TSM_vs_sector | -0.099601 | -0.414741 | 0.215539 | 0.532886 | 0.532886 |
| DXY | 0.488865 | 0.396262 | 0.581467 | 0.0 | 0.0 |

将大盘、行业和汇率的同期变化加入模型后，台积电路径系数绝对值下降。
policy_projection_identity.csv保留同一样本下的精确线性投影分解；该分解不是因果中介效应。
分时期、排除2020年、排除非例行会议、剔除最大意外值的结果全部保留。
2018—2021年与其余时期的政策反应估计差别较大，因此没有把一个 pooled 系数描述为恒定规律。

## 结果三：跨市场开盘与留出检验

共同日期模型：`gap_i,next = alpha_i + beta_M,i×r_SPY,US + beta_S,i×industry_US + rho_i×previous_local_return_i + error_i`。
训练至2021年12月31日，2022—2025年作为时间留出期。
`test_oos_r2 = 1 - Σ(y-test_prediction)^2 / Σ(y-training_mean)^2`，不是涨跌预测准确率。
该留出期已用于本次探索与模型比较，不是从未触及的独立确认样本。
下表的low/high仅对应beta_sector的95% HAC区间；测试期损失差另有自己的区间，未混用。

| company | n | train_n | test_n | beta_sector | low | high | test_base_r2 | test_aug_r2 | rmse_reduction_percent |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AMEC | 1019 | 276 | 743 | 0.09059 | 0.03777 | 0.1434 | 0.07418 | 0.06408 | -0.54441 |
| GigaDevice | 1019 | 276 | 743 | 0.19584 | 0.13364 | 0.25803 | 0.10757 | 0.1446 | 2.09681 |
| Hua_Hong | 1019 | 276 | 743 | 0.25523 | 0.17073 | 0.33974 | 0.119 | 0.04057 | -4.35653 |
| NAURA | 1019 | 276 | 743 | 0.09377 | 0.03068 | 0.15686 | -0.00287 | -0.02256 | -0.97686 |
| SMIC_A | 1019 | 276 | 743 | 0.06019 | 0.0126 | 0.10778 | 0.05578 | 0.05091 | -0.25735 |
| SMIC_H | 1019 | 276 | 743 | 0.11147 | 0.03806 | 0.18488 | 0.02952 | -0.01049 | -2.04026 |
| Samsung | 1019 | 276 | 743 | 0.22687 | 0.16327 | 0.29046 | 0.30305 | 0.36279 | 4.38205 |
| TSMC | 1019 | 276 | 743 | 0.39619 | 0.314 | 0.47838 | 0.35774 | 0.46843 | 9.02402 |

只含价格信息的台积电日内/隔夜分解模型在901个留出目标开盘日的R²为0.650361。
该模型未使用同期H.10官方汇率记录作为开盘前可得变量。
这是对下一开盘跳空的估计，没有转换为开盘后收益或扣除交易成本的可获利结论。
中芯国际的同公司配对显示港股与A股的反应存在差异，但差值模型的留出预测较弱；它保留为定价差异比较。

## 与五章课程知识的对应

| 章节 | 研究中的职责 | 数量证据 |
| --- | --- | --- |
| 金融市场概述 | 信息进入价格、资金配置、市场分割与价格发现 | 同公司跨市场配对和跨时区开盘检验 |
| 货币市场 | 短期美元利率及融资条件 | 当前利率意外、SOFR、回购利差；回购利差未被强行设为显著因素 |
| 资本市场 | 盈利预期、贴现率与股票收益 | 营收更新、个股和行业收益、风险控制 |
| 外汇市场 | 收益换算与汇率暴露 | USD/TWD变动、资本市场同期模型中的汇率系数 |
| 期货市场 | 价格发现、预期利率路径与风险转移 | MP1与ED4的公告窗口变化 |

四个国债期限、两类结果共8组拍卖对照作为次要探索保留。国债拍卖不承担连接半导体主线的任务。

## 数据质量与推断口径

- 识别6条源行情OHLC不一致记录，价格字段设为缺失；相关当日和需要该价格的后续收益一并缺失。原始数据不改写，排除记录见data_quality_exclusions.csv。
- 官方历史日历中的“Decebmer 2018”按December 2018解析，实际公告日期仍取原日历2019-01-10。
- 核对公告日严格滞后、公司/日期主键、亚洲目标开盘日唯一性、美国交易时段匹配和样本末日。
- 核心系数由独立QR解法复核，最大差异小于1e-14；另保留HC3稳健误差敏感性结果。
- HAC使用Bartlett权重，常规日模型滞后5、营收事件3、政策事件1；细节见脚本。
- 文件保留各家族BH与Holm校正；combined_coefficients.csv还保留全部827个非常数全样本检验的合并校正。
- 同期条件拟合、公告事件关联与价格信息的时间留出检验分别解释，不把控制了价格共同因素后的系数当作政策总效应。
- H.10官方日度汇率有发布时间问题；只含价格信息的严格开盘检验另行报告。
- 营收增长和资金价格之间没有预设显著性门槛下必须出现的正负关系。

## 主要文件

`data/`：早期研究下载的原始数值表，作为本轮的基线输入。
`extension/data/`：新增企业行情、实际公告对齐、政策事件、配对与共同日期数据。
`extension/outputs/combined_models.csv`：全部274组模型。
`extension/outputs/combined_coefficients.csv`：全部系数、区间、样本量、原始与多重校正p值。
`extension/outputs/incremental_sector_contribution.csv`：增量R²、留出误差变化和损失差检验。
`extension/outputs/validation.json`：数值与时间对齐检查。
`extension/figures/`：6张科研图的PNG与SVG、图索引。
`extension/raw/`：本轮使用的官方数值文件、原始公开行情与来源清单。

## 离线复算

Python依赖见requirements.txt。解压后，从finance_study目录运行：

```bash
python extension/run_analysis.py
```

各阶段按顺序执行，日志保留在extension/outputs/run_logs。
run_analysis不会创建在线图形组件，也不依赖行情网络刷新。
acquire_extension.py单独用于公开源刷新，刷新后的复权历史和公司报告口径可能与冻结输入不同。

## 已读来源与数据归属

1. TSMC Financial Calendar：实际公告日期。https://investor.tsmc.com/english/financial-calendar
2. TSMC Monthly Revenue：2013—2025年各年表格。https://investor.tsmc.com/english/monthly-revenue/2025
3. Acosta et al. (2025), US Monetary Policy Event-Study Database，下载版本更新于2026-09-17；样本截至2025-12-31。https://www.frbsf.org/research-and-insights/data-and-indicators/us-monetary-policy-event-study-database/
4. CME, Understanding SOFR Futures：期货报价与隐含合约利率。https://www.cmegroup.com/education/articles-and-reports/understanding-sofr-futures
5. TSMC/ASML，2012年共同投资及长期合作公告。https://pr.tsmc.com/english/news/1734
6. SMIC 2025 Annual Report，股份分类、晶圆制造业务。https://www.hkexnews.hk/listedco/listconews/sehk/2026/0408/2026040801181.pdf
7. ASML 2025 Annual Report, Strategic Report：设备、先进逻辑与存储业务背景。https://ourbrand.asml.com/m/8ab959d4926657b/original/asml-2025-annual-report-strategic-report-section.pdf
8. 北方华创2025年年度报告：半导体设备业务背景。https://static.cninfo.com.cn/finalpage/2026-04-18/1225122918.PDF
9. FRED/Board of Governors：DGS2、DGS5、DGS10、DGS30、DFF、政策利率边界、DEXTAUS、DEXCHUS、DEXKOUS等。https://fred.stlouisfed.org/
10. New York Fed/FRED：SOFR。https://www.newyorkfed.org/markets/reference-rates/sofr
11. Yahoo Finance Chart公开接口：企业和ETF历史行情，为行情数据提供方而非公司财务报告。每个下载URL和SHA-256见来源清单。
12. TreasuryDirect：拍卖次要对照。https://www.treasurydirect.gov/auctions/announcements-data-results/

公司年报仅用于事实背景；包内未复制这些完整年报PDF。源码、来源清单、数值数据、参数和完整探索结果保留供复核。
