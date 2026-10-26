#!/usr/bin/env python3
"""Build the research supplement and executable notebook from reviewed outputs."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import nbformat as nbf

ROOT=Path(__file__).resolve().parent;OUT=ROOT/'outputs'


def read(name):return pd.read_csv(OUT/name)


def mdtable(frame):
    columns=list(frame.columns)
    rows=['| '+' | '.join(columns)+' |','| '+' | '.join(['---']*len(columns))+' |']
    for row in frame.itertuples(index=False,name=None):rows.append('| '+' | '.join(str(x) for x in row)+' |')
    return '\n'.join(rows)


def fig(key,caption):return f'\n![{caption}](figures/{key}.png)\n\n*{caption}。可编辑矢量版：[SVG](figures/{key}.svg)。*\n'


def main(build_notebook=True):
    tests=read('hypothesis_tests.csv');coef=read('event_coefficients.csv')
    metrics=read('daily_metrics.csv');daily=metrics[metrics.period.eq('2022-2025')].set_index('model')
    monthly=read('monthly_metrics.csv');future=read('future_revenue_forecasts.csv');future=future[future.selected]
    comparisons=read('daily_paired_error_comparison.csv');powers=read('power_exponents.csv')
    state=coef[(coef.family=='revenue')&(coef.outcome=='TSM')&(coef.model=='yield_state')].set_index('term')
    obs=read('monthly_combined_observations.csv');g=np.log(obs.revenue_ntd_million).diff(12).dropna().to_numpy()
    ar=np.linalg.lstsq(np.column_stack([np.ones(len(g)-1),g[:-1]]),g[1:],rcond=None)[0]
    summary=json.loads((OUT/'run_summary.json').read_text())
    cn={'OLS':'年度更新线性回归','OLS_Frozen2021':'2021年冻结线性回归','Ridge':'岭回归','QuadraticRidge':'二次岭回归','HistGB':'梯度提升树','MLP':'两隐层神经网络','HistoricalMean':'年度历史均值'}
    dtable=[]
    for name in cn:
        r=daily.loc[name];dtable.append({'模型':cn[name],'RMSE（百分点）':f'{r.rmse:.4f}','MAE（百分点）':f'{r.mae:.4f}','样本外R²':f'{r.oos_r2:.4f}'})
    ttable=tests.copy();ttable['对象']=ttable.family.map({'revenue':'营收','policy':'政策','opening':'开盘'})+'／'+ttable.outcome
    ttable['模型']=ttable.model.map({'quadratic':'新增平方项','cubic':'平方、立方联合','asymmetric':'正负不对称','yield_state':'利率状态交互','volatility_state':'波动状态交互'})
    ttable['原始p']=ttable.p.map(lambda v:f'{v:.4f}');ttable['本轮BH q']=ttable.BH_q.map(lambda v:f'{v:.4f}')
    ttable=ttable[['对象','模型','原始p','本轮BH q']]
    forecasts=[]
    for r in future.itertuples():forecasts.append({'营收月份':r.date[:7],'类型':'当期估计' if r.type=='nowcast' else '未来预测','点估计':f'{r.median_million_ntd/1000:.1f}','80%经验区间':f'[{r.low80/1000:.1f}, {r.high80/1000:.1f}]','95%经验区间':f'[{r.low95/1000:.1f}, {r.high95/1000:.1f}]','隐含同比':f'{r.implied_yoy_pct:.1f}%'})
    mtable=[]
    mnames={'SeasonalNaive':'去年同月值','GrowthPersistence':'延续最近同比增长','GrowthAR1':'同比增长AR(1)','GrowthAR2Ridge':'同比增长AR(2)岭回归'}
    for name in mnames:
        a=monthly[(monthly.model==name)&(monthly.period=='2022-2025')&monthly.horizon.eq(1)].iloc[0]
        b=monthly[(monthly.model==name)&(monthly.period=='2026-01_to_09')&monthly.horizon.eq(1)].iloc[0]
        mtable.append({'模型':mnames[name],'2022—2025 MAPE':f'{a.mape_pct:.2f}%','2026年1—9月 MAPE':f'{b.mape_pct:.2f}%'})
    mc=read('management_guidance_comparison.csv').set_index('measure').value
    checks_count=len(summary['checks'])
    text=rf'''# 非线性、利率状态与营收预测：半导体跨市场研究扩展实验

实验日期：2026年10月26日。本文是原报告的研究补充稿；全部结果由同目录程序重新计算，图表使用中文标签。股票历史样本截至2025年，新增营收数据截至2026年9月。

## 结果概览

本轮增加18幅中文图（主实验14幅、数学补充4幅）、13项新增假设检验，以及开盘预测和月营收预测两套模型比较。结果支持继续研究**营收信息的状态差异**，但没有建立普遍的平方律、立方律，也没有发现复杂模型必然优于线性模型。

- 台积电营收更新与公告日收益的关联，在较高的公告前国债收益率状态下更强。交互系数为0.1526，本轮13项检验的BH校正q为0.0336；这是样本条件关联，不能解释为利率的因果作用。
- 在相同901个开盘日上，年度更新线性模型RMSE为{daily.loc['OLS','rmse']:.4f}个百分点，两隐层神经网络为{daily.loc['MLP','rmse']:.4f}。神经网络的早期验证优势没有持续到后期；差异的重抽样区间跨零，不能据此断言神经网络普遍更差。
- 只用已公布月营收的AR(1)模型，产生了2026年10月当期估计及11—12月未来预测。其三个月点估计之和约为{mc['monthly_point_sum_billion_ntd']:.1f}十亿新台币，低于公司已公开第四季度指引中值换算数约{abs(mc['relative_gap_to_guidance_midpoint_pct']):.1f}%。这些数值应作为**可复核的统计基线**，尚不足以作为最终经营判断。

新增[幅度、速度、加速度与概率分布补充](mathematical_dynamics.md)：一至三阶导数、月度差分、动态闭式解、历史频率及未来营收概率表。

所有候选、弱结果、数值收敛修订及敏感性检查均保留。研究方案见[PROTOCOL.md](PROTOCOL.md)，可执行伴随笔记本见[research_notebook.ipynb](research_notebook.ipynb)。

## 一、数据与信息时点

| 部分 | 数据范围与样本 | 用途 |
| --- | --- | --- |
| 营收事件 | 2014—2025年，142次有效公告 | 经营消息、非线性和利率状态关联 |
| 政策事件 | 2010—2025年，133个有效事件 | 利率期货修正的非线性与不对称 |
| 台积电开盘 | 2014—2025年，2766个有效开盘样本 | 截至2021年1865个；2022—2025年901个 |
| 月营收 | 2013年1月至2026年9月，165个月 | 2018—2021验证；2022—2025回测；2026新增历史检验 |

旧数据使用冻结STATISTICS版本并逐文件核对Git blob及SHA-256。新数据取自[台积电2026年月营收表](https://investor.tsmc.com/english/monthly-revenue/2026)，9个月合计3,898,727百万新台币，并与2025年对应月份复核同比。2026年数据未经审计。来源清单位于[sources](sources/)，运行环境和校验结果见[run_summary.json](outputs/run_summary.json)。

事件回归控制同期大盘与行业收益，因此用于解释公告日表现；这些变量不被当作公告之前已知的信息。开盘模型的美国价格已经先于台湾目标开盘实现。宏观状态只匹配事件日以前的记录。历史营收表不是逐期修订档案，不能完全还原每个历史时刻的数据版本。

2022—2025年行情在原研究中已经被查看。本轮虽然把调参严格限制在2022年之前，其成绩仍属于探索性历史回测，不称为独立盲测。2026年营收没有用于本轮选模型，但制定方案时已读取官方数值，也不是事前登记的实时预测实验。

## 二、从金融理论推导反比、平方与立方

稳定增长股利模型为：

$$P=\frac{{D_1}}{{k-g}},\qquad k>g.$$

固定下一期股利$D_1$与长期增长率$g$，对股权必要收益率$k$求导：

$$\frac{{\partial P}}{{\partial k}}=-\frac{{D_1}}{{(k-g)^2}},\qquad
\frac{{\partial^2 P}}{{\partial k^2}}=\frac{{2D_1}}{{(k-g)^3}}.$$

价格与贴现率和增长率之差成反比；一阶敏感度绝对值与该差值平方成反比；二阶曲率与该差值立方成反比。这是既有理论在明确假设下的数学结论，不能把公式中的必要收益率直接替换为政策利率或国债收益率，更不能把一次拟合称为新定律。

这套推导的实证价值，在于提示我们检查不同状态下的信息响应，而不是预先规定真实股票必须服从某个整数幂。
'''+fig('01_theory_sensitivity','图1：理论参数演算与敏感度')+rf'''
## 三、营收和政策关系是否存在稳定非线性

以营收更新$u$为例，$u=1$表示营收同比增速较上月提高10个百分点。基本模型控制大盘收益$M$与行业相对收益$S$。新增平方、立方项可写为：

$$r=\alpha+\beta_M M+\beta_S S+\theta_1u+\theta_2u^2+\theta_3u^3+\varepsilon.$$

正负不对称模型使用$\theta u+\delta|u|$，正更新斜率为$\theta+\delta$，负更新斜率为$\theta-\delta$；检验$\delta=0$比把正负样本各自是否显著进行比较更直接。政策事件对应地使用季度期货隐含利率修正，并控制当次目标利率意外。

13项新增假设的完整结果如下。营收、政策、日模型分别使用HAC滞后3、1、5；联合检验使用渐近Wald卡方近似。BH校正仅对应这13项预先列出的本轮新增检验，不代表整个项目全部历史探索的错误率都受到控制。

{mdtable(ttable)}

台积电三次多项式的原始p值约0.026，但校正后q约0.168；不能仅选择原始显著结果。政策事件的弯曲、不对称与波动状态交互也未得到本轮校正后的显著支持。未拒绝零假设不等于证明关系严格线性。
'''+fig('02_revenue_curves','图2：营收更新的不同函数形式')+rf'''
另估计带符号幂函数：

$$r=\alpha+\beta_M M+\beta_S S+\theta\,\operatorname{{sgn}}(u)|u|^p+\varepsilon,\quad 0.25\leq p\leq3.$$

这种形式允许更新为负，避免对负收益或负更新直接取对数。台积电指数点估计为{powers.iloc[0].exponent:.2f}，400次事件移动块重抽样的95%范围为[{powers.iloc[0].low:.2f}, {powers.iloc[0].high:.2f}]；ASML对应{powers.iloc[1].exponent:.2f}与[{powers.iloc[1].low:.2f}, {powers.iloc[1].high:.2f}]。两家公司分别有{powers.iloc[0].boundary_fraction*100:.1f}%、{powers.iloc[1].boundary_fraction*100:.1f}%的重抽样估计落在约束边界附近。

因此，本轮没有辨识出稳定的平方律、立方律或其他固定幂律。指数不确定性与边界堆积比某个点估计接近1/2、1或2更值得报告。
'''+fig('03_power_uncertainty','图3：幂指数的重抽样分布')+fig('04_policy_curves','图4：政策路径的非线性检验')+rf'''
## 四、一个可继续检验的发现：营收响应与利率状态

令$i$为公告前最近记录的美国10年期国债收益率，按百分数数值输入，例如4%记为4。它是经验状态变量，与前述理论的股权必要收益率$k$含义不同。台积电估计式为：

$$\widehat r=0.2135+0.7684M+0.8238S+0.2713u+0.2138(i-3)+0.1526u(i-3).$$

由此得到营收更新的条件边际斜率：

$$\frac{{\partial\widehat r}}{{\partial u}}=0.2713+0.1526(i-3).$$

在其他模型变量相同的条件下，国债收益率状态为2%、3%、4%时，营收同比增速上修10个百分点所对应的收益差点估计分别约为0.119、0.271、0.424个百分点。利率状态提高1个百分点，对应这一更新斜率增加约0.153个百分点；交互项95%HAC区间为[0.0525, 0.2528]。

这是一条具体可复算的经验关系，但不是“加息会使营收利好更有效”的因果结论，也不是对Gordon模型导数的直接估计。
'''+fig('05_state_dependence','图5：利率状态下的营收响应及敏感性')+rf'''
发现交互信号后，补做逐年剔除、极端更新排除、HC3标准误、不同HAC滞后、年份固定效应及线性趋势诊断。逐年剔除得到的交互系数范围为0.117—0.176；剔除三次最大更新后为0.132；加入年份固定效应后为0.151。完整表见[yield_state_sensitivity.csv](outputs/yield_state_sensitivity.csv)。这些检查是在初始结果之后设计的，不能算作独立确认实验。

分时期结果揭示了重要限制：2022年之前94次公告的交互系数为0.022，区间跨零；2022—2025年48次公告的系数为0.313，区间较宽。较高利率集中在后期，产业需求、投资者结构与其他时代变化可能共同影响结果。ASML的同类交互没有通过检验。因此，合适的表述是“台积电样本中的状态依赖关联”，仍需新的事件数据验证其稳定性。
'''+fig('06_state_stability','图6：逐年剔除与利率状态覆盖')+rf'''
## 五、机器学习能否提高开盘预测

五个特征固定为台积电存托股日内收益、隔夜收益、本地前期收益、美国大盘收益、行业相对收益。超参数仅在2019、2020、2021三个向前验证年度选取；随后每年使用之前的数据重新训练。标准化和多项式变换均在训练管线内执行。

神经网络采用16、8两个隐层、tanh激活与L-BFGS优化，使用固定随机种子。首轮1200次迭代上限触发收敛警告；全部候选统一提高到6000次后重新运行，最终无收敛警告。首轮记录保留在[diagnostics/iteration_1200](diagnostics/iteration_1200/)，修订没有改变候选集合、验证窗口或根据后期成绩调参。

{mdtable(pd.DataFrame(dtable))}

所有分数使用同一901个开盘日。样本外$R^2$以截至2021年的训练均值为共同基准；RMSE和MAE的单位均为对数收益百分点。

$$R^2_{{OOS}}=1-\frac{{\sum(y-\widehat y)^2}}{{\sum(y-\bar y_{{2014:2021}})^2}}.$$

神经网络在2019—2021年验证期的RMSE为0.9704，低于线性模型的1.0103，因此是当时可选出的领先模型；2022—2025年却没有保持优势。它相对年度更新线性模型的RMSE差为{comparisons[comparisons.model.eq('MLP')].iloc[0].rmse_difference:.4f}个百分点，95%配对移动块重抽样区间为[{comparisons[comparisons.model.eq('MLP')].iloc[0].low:.4f}, {comparisons[comparisons.model.eq('MLP')].iloc[0].high:.4f}]，跨越零。

这说明本轮没有取得神经网络优越性的证据。结论只适用于当前五特征、小型网络、时间划分与样本；不能推广为“深度学习不适合金融”。
'''+fig('07_rolling_coefficients','图7：滚动价格关联')+fig('08_prediction_models','图8：共同样本上的模型比较')+fig('09_yearly_errors','图9：各年度预测误差')+rf'''
删除全部存托股信息后，线性模型RMSE从0.9823上升到1.1674；只删除行业变量则上升到0.9885。相同发行人的美国价格信息在这套特征中提供了较大的增量。删变量比较不等于因果贡献分解，且增量大小依赖剩余特征集合。
'''+fig('10_information_and_uncertainty','图10：信息增量与误差差异区间')+rf'''
根据2022年前验证成绩选出的神经网络，还生成了逐日80%与95%经验预测区间。区间仅使用此前已实现误差，并随历史波动变化。实际覆盖率约80.5%与94.7%。这项校准结果不等于点预测领先，也不意味着未来覆盖保证。

预测目标是开盘相对前收盘的缺口。开盘信息会进入可成交价格，这些成绩不直接等于开盘后收益，更不等于扣除成本后的交易利润。本轮未新增2026年日行情，不发布当前股价或下一开盘的实时预测。
'''+fig('11_opening_prediction_intervals','图11：历史预测与经验区间')+rf'''
## 六、月营收模型与新增2026年检验

设$R_m$为月营收，定义同比对数增长$g_m=\ln R_m-\ln R_{{m-12}}$。AR(1)模型为：

$$g_m=a+\phi g_{{m-1}}+\varepsilon_m,\qquad
\widehat R_{{m+h}}=R_{{m+h-12}}\exp(\widehat g_{{m+h}}).$$

多个未来月份递归计算增长率，不使用尚未公布的中间月份实际值。对数模型反变换是中位数型中心预测，未将其误称为算术条件均值。

四个候选均从2018年开始逐月向前计算。模型选择只使用2018—2021年一步对数预测误差，选出AR(1)，即使后期AR(2)岭回归的点成绩更好，也不事后更换。一步营收预测的全部后期结果如下：

{mdtable(pd.DataFrame(mtable))}

2026年新增检验只有9个月。AR(1)的MAPE由2022—2025年的9.93%上升至12.35%，平均绝对误差约53.43十亿新台币；这应当与未来点预测一同呈现。
'''+fig('12_revenue_backtest','图12：月营收的回测和2026年新增检验')+rf'''
## 七、2026年10月当期估计与11—12月未来预测

发布时点为2026年10月26日，最新已公布月份为9月，最新月营收公告日为10月8日。10月已经部分发生，因此其结果标为当期估计；11—12月是未来月份预测。模型只使用已公布月营收，没有吸收季度指引、订单或分析师一致预期。

用截至2026年9月的全部营收重新估计，得到：

$$\widehat g_{{m+1}}={ar[0]:.6f}+{ar[1]:.6f}g_m.$$

下表单位为**十亿新台币**。区间依据相应步长最近60个已实现绝对对数预测误差校准，属于带名义覆盖水平的经验区间；非平稳时间序列不具备无条件覆盖保证。

{mdtable(pd.DataFrame(forecasts))}

完整精度及所有候选的未来结果保存在[future_revenue_forecasts.csv](outputs/future_revenue_forecasts.csv)。数据生成时尚无10—12月的实际营收，后续应保留本次快照，与公告后的实际值逐项比较，不回写本次预测数字。

还有一个不可忽略的公开基准：台积电在10月15日财报中给出的第四季度营收指引为52.3—54.3十亿美元。采用该发布稿列示的31.8新台币／美元汇率假设作分析换算，为1663.1—1726.7十亿新台币。该换算是情景参照，不是公司另行公布的新台币指引。

本模型三个月点估计之和为1428.4十亿新台币，低于换算后的指引中值约15.7%。公司指引不是已经实现的事实，但它包含这套单变量历史模型遗漏的前瞻经营信息。因此，本轮数值适合作为统计基线及后续误差检验对象，当前不应优先于已有经营信息成为主预测结论。

三个月中位数型点估计之和不一定等于季度总额的中位数；各月95%区间也不能直接相加得到季度95%区间。公司指引范围与统计预测区间的性质同样不同。
'''+fig('13_future_revenue','图13：未来营收试算与季度指引参照')+rf'''
历史区间覆盖情况显示，月营收一步95%区间在2022—2025年覆盖45/48个月，在2026年覆盖8/9个月；80%区间分别覆盖36/48、7/9个月。预测区间应同时报告名义水平、实际覆盖率和区间宽度，不能仅展示平滑的未来曲线。
'''+fig('14_interval_calibration','图14：预测区间的实际覆盖率')+rf'''
## 八、能够写进课程报告的研究结论

本轮将现金流信息、贴现理论与跨市场价格发现联系起来，并通过不同模型和样本验证其适用范围。理论可以严格推出给定假设下的反比、平方与立方敏感度；真实股票数据则更适合检验有误差、可能随状态变化的条件关系。台积电营收更新与利率状态的交互值得进一步检验，其他非线性没有形成同样稳健的证据。

模型比较显示，相同发行人的美国价格信息具有较高增量，而增加多项式、树模型或神经网络并未自动提高后期预测表现。未来营收能够给出可复算数值，但预测误差、区间覆盖和公开经营指引必须共同参与判断。这个研究过程的价值在于明确哪些关系得到支持、哪些结论仍有不确定性，而非预先承诺发现全新定律或准确预知价格。

## 九、复算与文件索引

从仓库根目录恢复旧输入（仅恢复列出的文件），随后执行：

```bash
git switch ANALYSIS
git restore --source 55b9a128b1392e5f3aafe48d97cf36220a5ff7fb -- finance_study/extension/data/TSMC_intraday_panel.csv finance_study/extension/data/revenue_event_panel.csv finance_study/extension/data/policy_robust_panel.csv finance_study/data/fred_DGS10.csv finance_study/extension/data/fred_VIXCLS.csv finance_study/data/tsmc_monthly_revenue.csv
cd finance_study/experiments/20261026
python -m pip install -r requirements.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python run_experiments.py
python check_state_robustness.py
python make_figures.py --font /path/to/NotoSansCJKsc-Regular.otf
python validate_results.py
python mathematical_dynamics.py --font /path/to/NotoSansCJKsc-Regular.otf
python validate_dynamics.py
```

也可直接从头运行伴随笔记本；其准备单元会检查中文字体，并从公开Noto字体源取得缺少的字体。脚本不自动下载或刷新市场数据。

| 文件 | 内容 |
| --- | --- |
| [PROTOCOL.md](PROTOCOL.md) | 初始问题、全部候选、时间划分与数值修订 |
| [run_experiments.py](run_experiments.py) | HAC、幂函数、模型比较、区间校准与未来营收计算 |
| [check_state_robustness.py](check_state_robustness.py) | 对发现的利率状态关联作事后敏感性诊断 |
| [make_figures.py](make_figures.py) | 14幅可编辑中文科学图表 |
| [mathematical_dynamics.py](mathematical_dynamics.py) | 幅度、速度、三阶变化、分布列与4幅补充图 |
| [research_notebook.ipynb](research_notebook.ipynb) | 已执行的计算与图表伴随笔记本 |
| [outputs](outputs/) | 全部系数、检验、逐日及逐月预测、区间与校验 |
| [sources](sources/) | 旧数据身份、新增官方数据与季度指引来源 |

主计算完成{checks_count}项输入及时间顺序检查，并重现旧报告901日冻结线性模型RMSE与R²。额外独立复算、输入完整性与图表清单校验见[validation.json](outputs/validation.json)。中文图已经逐幅检查；所有MLP最终拟合均完成收敛。模型的局限仍以正文列示的范围为准。

## 方法与数据来源

1. [台积电2026年月营收](https://investor.tsmc.com/english/monthly-revenue/2026)，读取于2026-10-26；未审计。
2. [台积电2026年9月营收公告](https://pr.tsmc.com/english/news/3343)，2026-10-08。
3. [台积电第三季度财报及第四季度指引](https://investor.tsmc.com/chinese/encrypt/files/encrypt_file/reports/2026-10/526b65af7305df2dde6b9ece6812b1fdf1e49f9b/3Q26%20EarningsRelease.pdf)，2026-10-15，第1页。
4. [冻结历史数据及原始来源](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/tree/STATISTICS)，Git引用与逐文件哈希见sources/frozen_inputs.json。
5. [Damodaran：Dividend Discount Models](https://pages.stern.nyu.edu/~adamodar/pdfiles/ddm.pdf)，用于稳定增长模型的理论背景；本文导数由该公式直接推导。
6. [Hyndman与Athanasopoulos：Forecasting工具章](https://otexts.com/fpp3/toolbox.html)，用于向前验证、预测误差和预测区间的方法背景。
7. [scikit-learn：MLPRegressor](https://scikit-learn.org/stable/modules/generated/sklearn.neural_network.MLPRegressor.html)与[时间序列划分](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html)。本次实际软件版本保存在run_summary.json。
'''
    (ROOT/'README.md').write_text(text,encoding='utf-8')
    if not build_notebook:
        return
    cells=[]
    def md(s):cells.append(nbf.v4.new_markdown_cell(s))
    def code(s):cells.append(nbf.v4.new_code_cell(s))
    md('# 半导体非线性、市场状态与预测实验\n\n## 结果摘要\n\n本笔记本从冻结输入重算全部实验。台积电营收更新的利率状态交互通过本轮13项检验的BH校正；神经网络没有在后期回测中保持早期优势。未来营收估计是一套统计基线，其季度合计低于已公开公司指引约16%。全部结果与限制见同目录README.md。')
    md('## 背景与方法\n\n### 关键假设\n\n旧行情止于2025年；新增月营收止于2026年9月。2022—2025年已被前轮探索查看，不能称盲测。同期事件回归、开盘前预测与未来营收预测分别解释。月营收采用现行历史序列，不能完全重建逐期修订版本。\n\n调参只使用2022年前的时间验证；每年使用之前的价格样本重训。神经网络为16、8两隐层。80%与95%区间是按过去误差校准的经验区间，覆盖率须另行检验。')
    code("from pathlib import Path\nimport os, json, io, contextlib, hashlib, urllib.request\nimport pandas as pd\nfrom IPython.display import display, Image, Markdown\nROOT = Path.cwd()\nif not (ROOT/'run_experiments.py').exists():\n    ROOT = ROOT/'finance_study/experiments/20261026'\nassert (ROOT/'run_experiments.py').exists(), '请在实验目录或仓库根目录启动笔记本'\nos.chdir(ROOT)\nos.environ['OPENBLAS_NUM_THREADS']='1'\nos.environ['OMP_NUM_THREADS']='1'\nimport sys\nsys.path.insert(0,str(ROOT))\nOUT=ROOT/'outputs'\nFONT=Path(os.environ.get('FINANCE_FONT_PATH',str(ROOT.parents[1]/'fonts/NotoSansCJKsc-Regular.otf')))\nif not FONT.exists():\n    FONT.parent.mkdir(parents=True,exist_ok=True)\n    FONT.write_bytes(urllib.request.urlopen('https://raw.githubusercontent.com/notofonts/noto-cjk/main/Sans/OTF/SimplifiedChinese/NotoSansCJKsc-Regular.otf',timeout=60).read())\nassert hashlib.sha256(FONT.read_bytes()).hexdigest()=='2c76254f6fc379fddfce0a7e84fb5385bb135d3e399294f6eeb6680d0365b74b'\nprint('工作目录与中文字体准备完成')")
    md('## 数据\n\n输入身份及原始分支版本如下。首次克隆后先按README恢复六个历史CSV；新营收来源已随本实验保存。')
    code("display(pd.DataFrame(json.loads((ROOT/'sources/frozen_inputs.json').read_text()))[['path','commit','git_blob']])\ndisplay(pd.read_csv(ROOT/'sources/tsmc_monthly_revenue_2026.csv')[['date','revenue_ntd_million','published_yoy_pct']])")
    md('### 完整重算\n\n以下运行同目录可编辑源代码，重新生成检验、参数选择、预测和区间。运行日志另存，避免长输出打断阅读。')
    code("import run_experiments as experiment\nimport check_state_robustness as robustness\nexperiment.CHECKS.clear(); experiment.WARNINGS.clear()\nlog=io.StringIO()\nwith contextlib.redirect_stdout(log):\n    experiment.main()\n    robustness.main()\n(ROOT/'notebook_execution.log').write_text(log.getvalue())\nsummary=json.loads((OUT/'run_summary.json').read_text())\nprint('检查通过：',len(summary['checks']),'；最终训练警告：',len(summary['warnings']))")
    md('## 结果\n\n### 理论与非线性\n\n金融理论给出明确假设下的反比、平方和立方敏感度。真实数据的幂次估计则具有较大不确定性；13项新增检验完整保留。绘图函数可在make_figures.py中直接编辑。')
    code("import make_figures as plots\nplots.style(FONT)\nplots.theory(); plots.response_figures(); plots.powers()\ndisplay(pd.read_csv(OUT/'hypothesis_tests.csv')[['family','outcome','model','n','p','BH_q']].round(4))\ndisplay(Image(filename=str(ROOT/'figures/01_theory_sensitivity.png')))\ndisplay(Image(filename=str(ROOT/'figures/02_revenue_curves.png')))")
    code("display(pd.read_csv(OUT/'power_exponents.csv').round(4))\ndisplay(Image(filename=str(ROOT/'figures/03_power_uncertainty.png')))\ndisplay(Image(filename=str(ROOT/'figures/04_policy_curves.png')))")
    md('### 利率状态关联及敏感性\n\n交互系数约0.153；逐年剔除后保持正值，但分时期结果不同。此处宏观状态与时代变化难以完全分开，不能解释为因果效应。敏感性检查是在看到初始结果后设计的。')
    code("plots.state()\ndisplay(pd.read_csv(OUT/'yield_state_sensitivity.csv').round(4))\ndisplay(Image(filename=str(ROOT/'figures/05_state_dependence.png')))\ndisplay(Image(filename=str(ROOT/'figures/06_state_stability.png')))")
    md('### 开盘模型比较\n\n神经网络由早期验证选择，但年度更新线性模型的后期RMSE更低。所有模型使用同一901个目标日期；此处不据此推导交易利润。')
    code("plots.daily()\ndaily=pd.read_csv(OUT/'daily_metrics.csv')\ndisplay(daily[daily.period.eq('2022-2025')][['model','n','rmse','mae','oos_r2']].round(4))\ndisplay(Image(filename=str(ROOT/'figures/08_prediction_models.png')))\ndisplay(Image(filename=str(ROOT/'figures/09_yearly_errors.png')))")
    code("display(pd.read_csv(OUT/'daily_paired_error_comparison.csv').round(4))\ndisplay(Image(filename=str(ROOT/'figures/10_information_and_uncertainty.png')))\ndisplay(Image(filename=str(ROOT/'figures/07_rolling_coefficients.png')))\ndisplay(Image(filename=str(ROOT/'figures/11_opening_prediction_intervals.png')))")
    md('### 月营收预测及公开经营信息\n\nAR(1)只用已公布月营收。10月是尚未公布的当期估计，11—12月是未来预测；点估计为中位数型中心，表格原始单位为百万新台币。公司指引是独立参照，不是训练标签，也不是已经实现的事实。')
    code("plots.monthly()\nmonthly=pd.read_csv(OUT/'monthly_metrics.csv')\ndisplay(monthly[(monthly.horizon==1)&monthly.period.ne('2018-2021')].round(4))\nforecast=pd.read_csv(OUT/'future_revenue_forecasts.csv')\ndisplay(forecast[forecast.selected][['date','type','median_million_ntd','low80','high80','low95','high95']].round(1))\ndisplay(Image(filename=str(ROOT/'figures/12_revenue_backtest.png')))\ndisplay(Image(filename=str(ROOT/'figures/13_future_revenue.png')))")
    code("display(pd.read_csv(OUT/'monthly_interval_coverage.csv').round(4))\ndisplay(Image(filename=str(ROOT/'figures/14_interval_calibration.png')))\n(ROOT/'figures/index.json').write_text(json.dumps(plots.INDEX,ensure_ascii=False,indent=2)+'\\n')")
    md('## 结论与验证\n\n可继续研究营收信息的利率状态差异；当前证据不能确立普遍幂律。复杂模型没有取得稳定的预测优势。未来数值已冻结供后续公告核验，但历史序列基线明显低于公开季度指引，当前不作为主预测结论。\n\n数据、完整方法、来源链接和全部结果见README.md及outputs目录。')
    code("import validate_results\nvalidate_results.main()\nprint('独立复算与输出完整性验证完成')")
    nb=nbf.v4.new_notebook(cells=cells,metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},'language_info':{'name':'python'}})
    nbf.validate(nb);nbf.write(nb,ROOT/'research_notebook.ipynb')
    import extend_notebook
    extend_notebook.main()
    print('Report characters',len(text),'Notebook cells',len(cells))


if __name__=='__main__':
    import sys
    main(build_notebook='--report-only' not in sys.argv)
