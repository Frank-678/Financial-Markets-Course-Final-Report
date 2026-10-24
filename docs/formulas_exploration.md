# 半导体扩展研究：变量与计算公式

这里记录既有分析采用的定义与估计方法，不构成新版论文。收益单位为百分点；增长率与基点按各式说明。

## 1. 股票收益与行业相对收益

$$r_{i,t}=100\ln(P^{adj}_{i,t}/P^{adj}_{i,t-1}),\qquad S_t=r_{SOXX,t}-r_{SPY,t}.$$

行业相对收益是可观测价格共同因素，不是纯技术冲击。

## 2. 亚洲开盘缺口

$$gap_{i,d}=100\ln(O_{i,d}/C_{i,d-1}).$$

美国收盘严格早于目标亚洲开盘；假期间美国收益累积后映射到唯一目标日期。除息日及新股初期按既有规则排除。

## 3. 营收增长与公告更新

$$g_m=100(R_m/R_{m-12}-1),\qquad u_m=(g_m-g_{m-1})/10.$$

一单位更新表示同比增速较上月提高10个百分点；并非营收环比增长10%，也不是分析师预期差。AR(1)参考更新使用此前最多36个月、至少25个月的已发布增长数据。

$$g_m=a+\phi g_{m-1}+e_m,\qquad u_m^{AR}=(g_m-\widehat g_m)/10.$$

## 4. 国债收益率与汇率单位

$$Y_t=\Delta y_{10y,t}/10\mathrm{bp},\qquad FX_t=100\Delta\ln(\mathrm{TWD/USD})_t.$$

FX正值表示新台币对美元贬值；官方日度汇率的发布时间与严格开盘前预测分别处理。

## 5. 营收事件回归

$$r_{i,t}=\alpha_i+\beta_{M,i}r_{SPY,t}+\beta_{S,i}S_t+\theta_i u_m+\varepsilon_{i,t}.$$

142次公告，2014—2025年。台积电更新系数0.213641，ASML为0.136334；完整区间及校正p值见`information_coefficients.csv`和`combined_coefficients.csv`。不同企业系数差异应另做直接比较检验。

## 6. 利率期货政策事件回归

$$T_t=MP1_t/0.25,\qquad F_t=ED4_t/0.10,$$
$$r_{i,t}=\alpha_i+b_{T,i}T_t+b_{F,i}F_t+\varepsilon_{i,t}.$$

MP1与ED4源单位为利率百分点。一单位T为25基点当次目标意外；一单位F为10基点季度期货隐含利率修正。期货变量取政策公告窗口，股票取全日收益。台积电bF=-0.808397；这不是美联储实际加息10基点的因果效应。

## 7. 跨市场开盘模型

$$gap_{i,next}=\alpha_i+\beta_{M,i}r_{SPY,US}+\beta_{S,i}S_{US}+\rho_i r_{i,prev}+\varepsilon_{i,next}.$$

八只股票共同日期样本1,019天；训练期276天，2022—2025年留出期743天。个股自身美股日内与隔夜分解的台积电模型另有901个留出目标日，不与共同样本混用。

## 8. 最小二乘估计

$$\widehat\beta=(X'X)^{-1}X'y,\qquad \widehat e=y-X\widehat\beta.$$

实现采用NumPy最小二乘解及秩检查，独立SciPy QR解进行系数复核。

## 9. HAC协方差与区间

$$\widehat V=\frac{n}{n-k}(X'X)^{-1}\left[\Gamma_0+\sum_{\ell=1}^{L}\left(1-\frac{\ell}{L+1}\right)(\Gamma_\ell+\Gamma_\ell')\right](X'X)^{-1},$$
$$\Gamma_\ell=\sum_{t=\ell+1}^{n}x_t\widehat e_t\widehat e_{t-\ell}x_{t-\ell}',\qquad CI_j=\widehat\beta_j\pm t_{n-k,0.975}\sqrt{\widehat V_{jj}}.$$

日模型及亚洲模型L=5，营收事件L=3，政策事件L=1；另保留HC3敏感性结果。

## 10. 残差图与FWL斜率

$$M_Z=I-Z(Z'Z)^{-1}Z',\qquad\widehat\theta=\frac{x'M_Zy}{x'M_Zx}.$$

营收图剔除大盘和行业共同波动，政策图剔除当次目标利率意外；残差图横纵轴仍分别沿用各自单位。

## 11. 留出评分

$$R^2_{OOS}=1-\frac{\sum_{test}(y_t-\widehat y_t)^2}{\sum_{test}(y_t-\overline y_{train})^2},\qquad RMSE=\sqrt{\frac1{n_{test}}\sum_{test}(y_t-\widehat y_t)^2}.$$

R²不是方向命中率；可为负数。台积电纯价格日内分解模型的既有留出R²为0.650361，预测对象为下一开盘缺口。2022—2025年已在探索中查看，不作为未经触及的独立确认样本。

## 12. 多重检验与模型数量

BH和Holm校正以代码中定义的检验家族实施，另对827个全样本非常数系数保留合并校正。274组模型为探索设定，不能视为274条独立经济规律。估计方法包括OLS回归与AR(1)参考时序模型。
