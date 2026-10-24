# 既有报告公式目录

从先前生成报告时保存的EQUATIONS字典逐项提取，不重写报告正文。标识保留源代码命名，公式的经济含义和单位见原稿及数据字典。

## 1. `bill`

$$
P=F\left(1-d\frac{n}{360}\right),\qquad r_{365}=\frac{F-P}{P}\frac{365}{n}
$$

## 2. `stop`

$$
y^{*}=\inf\left\{y:\sum_{i:y_i\leq y}q_i\geq Q_c\right\}
$$

## 3. `allocation`

$$
q_i^{\mathrm{win}}=q_i\frac{Q_c-\sum_{j:y_j<y^{*}}q_j}{\sum_{j:y_j=y^{*}}q_j}\quad(y_i=y^{*})
$$

## 4. `btc`

$$
B_t=\frac{T_t^{\mathrm{public}}}{Q_t^{\mathrm{public}}},\qquad \Delta\ln B_t=\Delta\ln T_t^{\mathrm{public}}-\Delta\ln Q_t^{\mathrm{public}}
$$

## 5. `shares`

$$
s_{D,t}+s_{I,t}+s_{P,t}=1,\qquad s_{g,t}=\frac{Q_{g,t}^{\mathrm{comp}}}{Q_t^{\mathrm{comp}}}
$$

## 6. `spread`

$$
w_t=100\left(y_t^{*}-y_t^{\mathrm{median}}\right)\quad\mathrm{bp}\quad\text{(yields in percent)}
$$

## 7. `bond`

$$
P(y)=\sum_{k=1}^{2n}\frac{Fc/2}{(1+y/2)^k}+\frac{F}{(1+y/2)^{2n}}
$$

## 8. `duration`

$$
D_{\mathrm{mod}}=-\frac{1}{P}\frac{\partial P}{\partial y},\qquad C=\frac{1}{P}\frac{\partial^2P}{\partial y^2}
$$

## 9. `convex`

$$
\frac{\Delta P}{P}\simeq-D_{\mathrm{mod}}\Delta y+\frac{1}{2}C(\Delta y)^2,\qquad DV01=P D_{\mathrm{mod}}10^{-4}
$$

## 10. `stock`

$$
P_0=\sum_{k=1}^{\infty}\frac{\mathbb{E}_0[D_k]}{(1+k_e)^k},\qquad k_e=r_f+\rho
$$

## 11. `gordon`

$$
P_0=\frac{D_1}{k_e-g},\qquad \frac{\partial\ln P_0}{\partial r_f}=-\frac{1}{k_e-g}\quad(k_e>g)
$$

## 12. `rates`

$$
y_t^{(n)}\simeq\frac{1}{n}\sum_{j=0}^{n-1}\mathbb{E}_t[r_{t+j}]+TP_t^{(n)}
$$

## 13. `fxreturn`

$$
1+R_{\mathrm{NTD}}=(1+R_{\mathrm{USD}})\frac{E_1}{E_0},\qquad r_{\mathrm{NTD}}=r_{\mathrm{USD}}+\Delta\ln E
$$

## 14. `adr`

$$
\pi_{t}^{\mathrm{obs}}=\frac{5^{-1}P_{t,\mathrm{TSM}}E_t}{P_{t,2330}}-1
$$

## 15. `cip`

$$
F_{\mathrm{NTD/USD}}=S_{\mathrm{NTD/USD}}\frac{1+i_{\mathrm{NTD}}T}{1+i_{\mathrm{USD}}T}
$$

## 16. `futures`

$$
Z=100-\overline r,\qquad \overline r=\frac{1}{N}\sum_{d=1}^{N}r_d
$$

## 17. `monthly`

$$
\overline r=\frac{n_0r_0+n_1r_1}{N},\qquad \Delta r_1=\frac{N}{n_1}\Delta\overline r
$$

## 18. `vmargin`

$$
\mathrm{VM}_t=N_c M(F_t-F_{t-1}),\qquad W_t=W_{t-1}+\mathrm{VM}_t+I_t-C_t
$$

## 19. `margin`

$$
L_t=\max\{0,H_t-W_t\},\qquad \tau=\inf\{t:W_t<H_t\}
$$

## 20. `hedge`

$$
N_f\simeq\frac{DV01_{\mathrm{portfolio}}}{DV01_{\mathrm{futures}}},\qquad DV01_{\mathrm{futures}}\simeq\frac{DV01_{\mathrm{CTD}}}{CF_{\mathrm{CTD}}}
$$

## 21. `basis`

$$
b=P_{\mathrm{cash}}-F_{\mathrm{futures}}CF
$$

## 22. `return`

$$
r_t=100\ln\left(\frac{P_t^{\mathrm{adj}}}{P_{t-1}^{\mathrm{adj}}}\right),\qquad x_t=r_t^{\mathrm{TSM}}-r_t^{\mathrm{SPY}}
$$

## 23. `standard`

$$
A_t=\frac{B_t-\overline B_{t-24:t-1}}{s_{t-24:t-1}}
$$

## 24. `regression`

$$
Y_t=\alpha+\beta A_t+\gamma F_{t-1}+\delta A_tF_{t-1}+\theta^{\prime}X_t+\varepsilon_t
$$

## 25. `marginal`

$$
\frac{\partial\mathbb{E}[Y_t\mid A_t,F_{t-1},X_t]}{\partial A_t}=\beta+\delta F_{t-1}
$$

## 26. `ols`

$$
\widehat\theta=(X^{\prime}X)^{-1}X^{\prime}Y
$$

## 27. `hac`

$$
\begin{aligned}\widehat V&=\frac{T}{T-K}(X^{\prime}X)^{-1}\widehat S(X^{\prime}X)^{-1}\\\widehat S&=\sum_tz_tz_t^{\prime}+\sum_{j=1}^{L}\left(1-\frac{j}{L+1}\right)\sum_{t=j+1}^{T}(z_tz_{t-j}^{\prime}+z_{t-j}z_t^{\prime})\end{aligned}
$$

## 28. `ci`

$$
CI_{0.95}(f)=\widehat\beta+f\widehat\delta\ \pm\ t_{0.975,T-K}\sqrt{V_{\beta\beta}+f^2V_{\delta\delta}+2fV_{\beta\delta}}
$$

## 29. `holm`

$$
\widetilde p_{(i)}=\min\left\{1,\max_{j\leq i}\left[(m-j+1)p_{(j)}\right]\right\}
$$

## 30. `car`

$$
CAR_e(h)=\sum_{j=-3}^{h}\left(r_{e+j}^{\mathrm{TSM}}-r_{e+j}^{\mathrm{SPY}}\right)
$$

## 31. `revfx`

$$
1+g_{\mathrm{NTD}}=(1+g_{\mathrm{USD}})\frac{E_1^{\mathrm{eff}}}{E_0^{\mathrm{eff}}}
$$

## 32. `adrdecomp`

$$
\Delta\ln P_{\mathrm{TSM}}=\Delta\ln P_{2330}-\Delta\ln E+\Delta\ln(1+\pi^{\mathrm{obs}})
$$

## 33. `bondderiv`

$$
\frac{\partial P}{\partial y}=-\sum_{k=1}^{2n}\frac{(k/2)CF_k}{(1+y/2)^{k+1}}<0\quad(CF_k>0)
$$
