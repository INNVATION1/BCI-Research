# 第 4 周课后习题集（Day 1 – Day 7 每日同步精炼 · 共 21 题）

> **做题须知**：  
> 1. 本习题集按每日讲义严格配套编排（每日 3 题，共 **21 道硬核真题**），全面覆盖**数学定理严格证明、手算小矩阵推演、数值线性代数复杂度优化、硬件同步误差核算、生产代码泄露找茬与顶刊审稿级思辨**，直接对标一线 BCI 研发企业高级算法工程师技术面难度。  
> 2. **请务必先独立完成作答与代码编写**，全部做完后再打开独立参考答案卷 [Week04_Reference_Solutions.md](Week04_Reference_Solutions.md) 逐题核对评分。

---

## Day 1 习题组：共空间模式（CSP）、同步对角化与 Haufe 空间模式定理

### Q1.1 【瑞利商单调等价性与 CAR 秩亏白化推演】
设 $\Sigma_1, \Sigma_2 \in \mathcal{P}_C$ 为两类严格对称正定的空间协方差矩阵。
1. 证明最大化对总方差的广义瑞利商 $J(\mathbf{w}) = \frac{\mathbf{w}^\top \Sigma_1 \mathbf{w}}{\mathbf{w}^\top (\Sigma_1 + \Sigma_2)\mathbf{w}}$ 与直接最大化两类方差之比 $\tilde{J}(\mathbf{w}) = \frac{\mathbf{w}^\top \Sigma_1 \mathbf{w}}{\mathbf{w}^\top \Sigma_2 \mathbf{w}}$ 具有**完全相同的驻点特征向量集且保持严格一致的特征值排序**，并写出两者的特征值 $\lambda_j$ 与 $\mu_j$ 之间的精确双射换算式。
2. 若在计算协方差前对 $C$ 导联信号执行了**全脑共同平均参考（CAR）**：$\tilde{\mathbf{x}}(t) = H \mathbf{x}(t)$，其中中心化投影矩阵 $H = I_C - \frac{1}{C}\mathbf{1}\mathbf{1}^\top$。证明复合协方差 $\tilde{\Sigma}_c = H(\Sigma_1 + \Sigma_2)H^\top$ 必存在至少一个严格为零的特征值（给出该零特征值对应的显式特征向量！），并写出在不加对角正则项的前提下，如何修改复合白化矩阵 $P$ 的维度使其在 $(C-1)$ 维有效子空间内安全完成同步对角化。

### Q1.2 【Haufe 定理必考手算题：为什么空间滤波器权重反向欺骗了你？】
设双通道脑电信号 $\mathbf{x}(t) = [x_1(t), x_2(t)]^\top$ 由零均值且统计独立的单位方差目标皮层源 $s(t)$（$\mathbb{E}[s^2(t)] = 1$）与强共模干扰源 $n(t)$（$\mathbb{E}[n^2(t)] = \sigma_n^2 = 10$，$\mathbb{E}[s(t)n(t)] = 0$）按如下正向物理导出场生成：
$$\mathbf{x}(t) = \begin{bmatrix} 2 \\ 0 \end{bmatrix} s(t) + \begin{bmatrix} 1 \\ 1 \end{bmatrix} n(t)$$
（即目标皮层源**只投射在通道 1**，通道 2 完全没有目标源，但两通道受到等幅共模干扰 $n(t)$）。
1. 求观测信号的总协方差矩阵 $\Sigma_x = \mathbb{E}[\mathbf{x}(t)\mathbf{x}(t)^\top]$。
2. 验证线性空间滤波器 $\mathbf{w} = [\frac{1}{2}, -\frac{1}{2}]^\top$ 能够 100% 完美恢复目标源 $\hat{s}(t) = \mathbf{w}^\top \mathbf{x}(t) = s(t)$。若某研究员直接将 $\mathbf{w}$ 画成头皮拓扑图，他会得出什么错误生理结论？
3. 将 $\Sigma_x$ 与 $\mathbf{w} = [\frac{1}{2}, -\frac{1}{2}]^\top$ 代入 Haufe et al. (2014) 正向空间模式公式 $\mathbf{a} = \Sigma_x \mathbf{w} (\mathbf{w}^\top \Sigma_x \mathbf{w})^{-1}$，逐步手算求得 $\mathbf{a}$，验证其是否一分不差地还原了真实目标导出场列向量 $[2, 0]^\top$！

### Q1.3 【SWE 代码审计：纯高斯白噪声跑出 88% 准确率的幽灵泄露】
某实习生提交了如下评估 64 通道二分类运动想象（共 80 个试次，每类 40 个）的 Python 评测代码，兴奋地向团队汇报在某公开数据集乃至纯随机矩阵 `np.random.randn(80, 64, 250)` 上交叉验证准确率都超过了 $85\%$：
```python
# X: shape (80, 64, 250), y: shape (80,) with 40 zeros and 40 ones
W_full, _, _, _ = fit_csp_simultaneous_diag(X[y == 0], X[y == 1], cov_shrinkage=0.01)
features = extract_csp_logvar_features(X, W_full, m_pairs=3)  # shape (80, 6)

# 5-Fold Stratified Cross Validation
for fold in range(5):
    test_mask = np.arange(80) % 5 == fold
    clf = BinaryLDA(use_shrinkage=True).fit(features[~test_mask], y[~test_mask])
    acc_fold = np.mean(clf.predict(features[test_mask]) == y[test_mask])
```
1. 从高维统计自由度角度精确解释：为什么当输入 `X` 是毫无类别差异的纯高斯白噪声时，上面这段代码依然能稳定跑出 $>85\%$ 的测试折准确率？
2. 写出消除全部信息泄露的正确 5 折交叉验证实现代码。

---

## Day 2 习题组：正则化 CSP（RCSP）与滤波器组 CSP（FBCSP）

### Q2.1 【解析收缩对矩阵条件数 $\kappa(\tilde{\Sigma})$ 的严格锁界证明】
设 $C \times C$ 经验协方差矩阵 $\hat{\Sigma}$ 为半正定矩阵（最小特征值可能退化为 $\hat{\lambda}_{\min} = 0$，最大特征值为 $\hat{\lambda}_{\max} > 0$，迹为 $\operatorname{tr}(\hat{\Sigma}) = C\nu > 0$，其中 $\nu = \frac{1}{C}\sum_{i=1}^C \hat{\lambda}_i$）。对其实施收缩参数为 $\gamma \in (0, 1]$ 的球面线性收缩：
$$\tilde{\Sigma}(\gamma) = (1 - \gamma)\hat{\Sigma} + \gamma \nu I_C$$
1. 用 $\hat{\lambda}_{\max}, \hat{\lambda}_{\min}, \nu, \gamma$ 写出收缩后矩阵 $\tilde{\Sigma}(\gamma)$ 的谱二范数条件数 $\kappa(\tilde{\Sigma}(\gamma)) = \frac{\lambda_{\max}(\tilde{\Sigma})}{\lambda_{\min}(\tilde{\Sigma})}$ 的精确表达式。
2. 利用 $\hat{\lambda}_{\min} \ge 0$ 与 $\hat{\lambda}_{\max} \le \operatorname{tr}(\hat{\Sigma}) = C\nu$，严格证明无论原始样本协方差多么病态甚至严重秩亏，收缩后条件数恒满足与样本无关的紧上界：
   $$\kappa\big(\tilde{\Sigma}(\gamma)\big) \le 1 + \frac{1 - \gamma}{\gamma} C$$
   并据此计算当 $C = 32, \gamma = 0.10$ 时条件数的最坏理论上限。

### Q2.2 【图拉普拉斯空间平滑惩罚二次型推导与双趟求解机制】
在空间正则化 CSP（SRCSP, Lotte & Guan, 2011）中，给定对称非负电极邻接权重矩阵 $W_G \in \mathbb{R}^{C \times C}$（$[W_G]_{ij} = [W_G]_{ji} \ge 0$）与度对角矩阵 $D_G = \operatorname{diag}(\sum_{j=1}^C [W_G]_{1j}, \dots, \sum_{j=1}^C [W_G]_{Cj})$，定义图拉普拉斯矩阵 $L_G = D_G - W_G$。
1. 严格代数证明对任意空间滤波器向量 $\mathbf{w} \in \mathbb{R}^C$，恒有：
   $$\mathbf{w}^\top L_G \mathbf{w} = \frac{1}{2} \sum_{i=1}^C \sum_{j=1}^C [W_G]_{ij} (w_i - w_j)^2 \ge 0$$
2. 解释为什么在目标函数加入惩罚项 $\alpha \mathbf{w}^\top K \mathbf{w}$（$\alpha > 0$）后，广义特征方程 $\Sigma_1 \mathbf{w} = \lambda (\Sigma_2 + \alpha K)\mathbf{w}$ 的**最小特征向量**不再等价于最大化 $J_{P_2}(\mathbf{w}) = \frac{\mathbf{w}^\top \Sigma_2 \mathbf{w}}{\mathbf{w}^\top (\Sigma_1 + \alpha K)\mathbf{w}}$ 的最大特征向量（即为什么 RCSP 必须交换 $\Sigma_1 \leftrightarrow \Sigma_2$ 执行两次特征分解）？

### Q2.3 【ERD 与谐波 ERS 正负抵消定量计算：宽带 CSP vs. FBCSP】
某受试者在执行右手运动想象（类别 2）对比静息/左手（类别 1）时，左侧运动导联虚拟源通道在两个相邻频带表现出**方向相反**的节律调制（设两频带正交不相关）：
- 在 **$\mu$ 频带（$8\text{–}12\text{ Hz}$）**：类别 1 功率为 $\sigma_{\mu, 1}^2 = 12\,\mu\text{V}^2$，类别 2 发生强烈 ERD 降至 $\sigma_{\mu, 2}^2 = 4\,\mu\text{V}^2$；
- 在 **$\beta$ 频带（$18\text{–}22\text{ Hz}$）**：类别 1 功率为 $\sigma_{\beta, 1}^2 = 4\,\mu\text{V}^2$，类别 2 发生反跳/谐波同步升高至 $\sigma_{\beta, 2}^2 = 12\,\mu\text{V}^2$；
- 其余频带（$12\text{–}18\text{ Hz}$ 与 $22\text{–}30\text{ Hz}$）两类背景噪声功率恒为 $\sigma_{\text{noise}}^2 = 8\,\mu\text{V}^2$。
1. 计算传统单一宽带（$8\text{–}30\text{ Hz}$）下该空间通道在类别 1 与类别 2 下的总方差 $\sigma_{\text{wide}, 1}^2$ 与 $\sigma_{\text{wide}, 2}^2$ 及其对数方差差 $|\ln(\sigma_{\text{wide}, 1}^2 / \sigma_{\text{wide}, 2}^2)|$——发生了什么现象？
2. 若改用 9 子带 **FBCSP**，分别计算 $8\text{–}12\text{ Hz}$ 子带与 $18\text{–}22\text{ Hz}$ 子带上的对数方差绝对判别间距 $|\Delta f|$，说明 FBCSP + MIBIF 如何彻底挽救该名“伪 BCI 盲”用户。

---

## Day 3 习题组：SSVEP 高速解码（CCA、FBCCA 与 Ensemble TRCA）

### Q3.1 【标准 CCA 的任意恒定相移不变性严格证明】
设目标频率为 $f$，标准单谐波正余弦参考矩阵为 $Y_f = \begin{bmatrix} \sin(2\pi f \mathbf{t}^\top) \\ \cos(2\pi f \mathbf{t}^\top) \end{bmatrix} \in \mathbb{R}^{2 \times T}$；若将参考模板整体平移任意未知相位角 $\theta \in [0, 2\pi)$ 得到相移模板 $Y_{f, \theta} = \begin{bmatrix} \sin(2\pi f \mathbf{t}^\top + \theta) \\ \cos(2\pi f \mathbf{t}^\top + \theta) \end{bmatrix}$。
1. 写出满足 $Y_{f, \theta} = R(\theta) Y_f$ 的显式 $2 \times 2$ 正交旋转矩阵 $R(\theta)$。
2. 严格证明任意给定脑电试次 $X \in \mathbb{R}^{C \times T}$ 与 $Y_{f, \theta}$ 之间的全部典型相关系数与 $\theta$ 完全无关：$\rho(X, Y_{f, \theta}) \equiv \rho(X, Y_f)$。并据此一句话指出：若某双目标 SSVEP 界面包含按键 A（$10\text{ Hz}, \phi_A = 0$）和按键 B（$10\text{ Hz}, \phi_B = \pi$），标准免校准 CCA 的最高理论二分类准确率是多少？

### Q3.2 【TRCA 跨试次互协方差 $O(N_t)$ 快速公式与诱发平均瑞利商等价性证明】
给定同一闪烁目标下的 $N_t$（$N_t \ge 2$）个零均值校准试次 $X^{(1)}, \dots, X^{(N_t)} \in \mathbb{R}^{C \times T}$，记试次算术平均模板为 $\bar{X} = \frac{1}{N_t}\sum_{h=1}^{N_t} X^{(h)}$，单试次平均总协方差为 $Q = \frac{1}{N_t T} \sum_{h=1}^{N_t} X^{(h)}(X^{(h)})^\top \succ 0$，TRCA 跨试次互协方差矩阵定义为 $S = \frac{1}{T} \sum_{h_1=1}^{N_t} \sum_{h_2 \neq h_1} X^{(h_1)}(X^{(h_2)})^\top$。
1. 证明 $S = \frac{1}{T}\left( N_t^2 \bar{X}\bar{X}^\top - N_t T Q \right)$，并对比按原始双重求和定义与按该恒等式计算 $S$ 所需的浮点乘加运算阶数（FLOPs）。
2. 利用第 1 问结果，证明对任意非零空间滤波器 $\mathbf{w} \in \mathbb{R}^C$，TRCA 瑞利商满足：
   $$\frac{\mathbf{w}^\top S \mathbf{w}}{\mathbf{w}^\top Q \mathbf{w}} = N_t^2 \frac{\mathbf{w}^\top \left(\frac{1}{T}\bar{X}\bar{X}^\top\right) \mathbf{w}}{\mathbf{w}^\top Q \mathbf{w}} - N_t$$
   从而严格证明：**TRCA 广义特征值问题 $S\mathbf{w} = \lambda Q\mathbf{w}$ 的全部特征值实数性、特征向量完备性及下界 $\lambda_{\min} \ge -N_t$ 恒成立**！

### Q3.3 【硬件光电同步 vs. 蓝牙软打标：触发抖动对高次谐波相干平均的毁灭性定量核算】
在部署一套 40 目标 FB-eTRCA 拼写系统时，最高被利用的三次谐波频率达到 $f_3 = 45\text{ Hz}$。假设由于上位机未使用硬件光电二极管打标，每次试次截取起点存在独立同分布的高斯时间戳抖动 $\Delta t_h \sim \mathcal{N}(0, \sigma_t^2)$，使得第 $h$ 个试次的三次谐波信号变为 $s_3^{(h)}(t) = A_3 \sin\big(2\pi f_3 (t + \Delta t_h) + \phi_0\big)$。
1. 利用高斯特征函数公式 $\mathbb{E}[e^{i \omega \Delta t}] = \exp\!\left(-\frac{1}{2}\omega^2 \sigma_t^2\right)$，证明大量试次锁相平均模板 $\mathbb{E}_h[s_3^{(h)}(t)]$ 的幅度衰减因子精确等于 $\eta(\sigma_t) = \exp\!\left(-2\pi^2 f_3^2 \sigma_t^2\right)$。
2. 计算：（i）若采用劣质蓝牙串口软触发，抖动标准差 $\sigma_t = 8.0\text{ ms}$ 时，$45\text{ Hz}$ 三次谐波幅度还剩原来的百分之几？（ii）若工程验收标准要求 $45\text{ Hz}$ 谐波平均幅度损耗不超过 $10\%$（即 $\eta(\sigma_t) \ge 0.90$），触发时间戳抖动标准差 $\sigma_t$ 最大允许多少毫秒？

---

## Day 4 习题组：ERP 空间滤波（xDAWN）与高维解析收缩 LDA

### Q4.1 【xDAWN 托普利茨设计矩阵：非混叠退化与重叠刺激线性解卷积】
在连续脑电记录 $X \in \mathbb{R}^{N_t \times C}$ 上，设共有 $K_1$ 次靶刺激闪烁，起始采样时刻依次为 $0 \le \tau_1 < \tau_2 < \dots < \tau_{K_1} \le N_t - N_e$，构造设计矩阵 $D_1 \in \mathbb{R}^{N_t \times N_e}$（满足 $[D_1]_{t, \ell} = \sum_{m=1}^{K_1} \delta_{t, \, \tau_m + \ell}$，$\ell \in \{0, \dots, N_e-1\}$）。
1. **无重叠情形**：若任意两次相邻靶刺激间隔均满足 $\tau_{m+1} - \tau_m \ge N_e$，证明 Gram 矩阵严格对角：$D_1^\top D_1 = K_1 I_{N_e}$，且最小二乘估计 $\hat{A}_1 = (D_1^\top D_1)^{-1} D_1^\top X$ 逐样本精确等于全部 $K_1$ 个切分试次的算术平均 $\frac{1}{K_1}\sum_{m=1}^{K_1} X_{[\tau_m : \tau_m + N_e)}$。
2. **高速重叠情形**：设 $N_e = 3$，连续发生了两次紧密相邻的靶刺激（$\tau_1 = 0, \tau_2 = 1$，总长 $N_t = 4$），写出显式的 $4 \times 3$ 矩阵 $D_1$ 及其三对角 Gram 矩阵 $D_1^\top D_1 \in \mathbb{R}^{3 \times 3}$，说明为什么此时简单切分试次算术平均 $\frac{1}{2}(X_{[0:3)} + X_{[1:4)})$ 是有偏估计，而 $(D_1^\top D_1)^{-1} D_1^\top X$ 是无偏估计！

### Q4.2 【超高维小样本（$D \gg n$）下 Shrinkage LDA 的 Woodbury 对偶极速求解】
在高密度 128 导联 ERP 时空展平分类中，特征维度高达 $D = 128 \times 25 = 3200$，而快速校准试次总数仅为 $n = 160$（$D = 20 n$）。此时类内收缩协方差矩阵具有低秩加对角结构：
$$\tilde{\Sigma}_W = \alpha I_D + \beta R^\top R \in \mathbb{R}^{D \times D}$$
其中 $\alpha = \gamma \nu > 0$，$\beta = \frac{1 - \gamma}{n} > 0$，$R \in \mathbb{R}^{n \times D}$ 为中心化类内残差矩阵。
1. 直接在 $3200 \times 3200$ 矩阵上调用 Cholesky / 高斯消元求解 $\tilde{\Sigma}_W \mathbf{w} = \Delta\boldsymbol{\mu}$（其中 $\Delta\boldsymbol{\mu} = \hat{\boldsymbol{\mu}}_1 - \hat{\boldsymbol{\mu}}_0 \in \mathbb{R}^D$）的渐近时间复杂度 $O(D^3)$ 约为多少亿次浮点运算？
2. 利用 **Woodbury 矩阵求逆引理** $(\alpha I_D + \beta R^\top R)^{-1} = \frac{1}{\alpha} I_D - \frac{\beta}{\alpha^2} R^\top \left( I_n + \frac{\beta}{\alpha} R R^\top \right)^{-1} R$，推导出仅需对 **$n \times n$（$160 \times 160$）小核矩阵** 求线性方程组的极速精确等价算法，并用纯 `numpy` 写出 6 行以内的函数 `solve_slda_woodbury(R, delta_mu, alpha, beta)`，核算其加速比！

### Q4.3 【P300 多轮闪烁得分累加的 $\sqrt{K_{\text{rep}}}$ 检出信噪比增益与 AUC 演进】
设在单次刺激闪烁上，收缩 LDA 判别得分 $y = \mathbf{w}^\top \mathbf{z} + b$ 在靶闪烁下服从 $\mathcal{N}(\mu_1, \sigma^2)$，在非靶闪烁下独立服从 $\mathcal{N}(\mu_0, \sigma^2)$（其中 $\mu_1 > \mu_0$，单闪判别可分性指标 $d'_1 = \frac{\mu_1 - \mu_0}{\sigma} = 0.85$）。
1. 利用二元高斯累积分布函数 $\Phi(\cdot)$，证明单次闪烁的理论 ROC-AUC 精确等于 $\operatorname{AUC}_1 = \Phi\!\left(\frac{d'_1}{\sqrt{2}}\right)$。
2. 当对每个候选按键独立重复闪烁 $K_{\text{rep}}$ 轮并将各轮连续得分相加得到累积得分 $S^{(K_{\text{rep}})} = \sum_{r=1}^{K_{\text{rep}}} y^{(r)}$ 时，证明累积可分性指标满足 $d'_{K_{\text{rep}}} = \sqrt{K_{\text{rep}}} \, d'_1$，并定量估算要使靶 vs. 非靶累积得分的 $\operatorname{AUC}_{K_{\text{rep}}} \ge 0.99$（对应标准正态分位点 $\Phi(2.326) \approx 0.99$），至少需要重复闪烁几轮？

---

## Day 5 习题组：SPD 流形与黎曼几何解码引擎

### Q5.1 【手算 $2 \times 2$ 正定矩阵测地线、黎曼距离与行列式膨胀效应】
给定流形 $\mathcal{P}_2$ 上的两个对角各向异性协方差矩阵：
$$P_1 = \begin{bmatrix} 4 & 0 \\ 0 & 1 \end{bmatrix}, \qquad P_2 = \begin{bmatrix} 1 & 0 \\ 0 & 9 \end{bmatrix}$$
1. 手算两者的**欧氏算术平均** $M_E = \frac{1}{2}(P_1 + P_2)$ 及其行列式 $\det(M_E)$。
2. 严格按测地线定义 $\gamma(t) = P_1^{1/2} (P_1^{-1/2} P_2 P_1^{-1/2})^t P_1^{1/2}$ 手算**黎曼几何均值（测地线中点 $t = 1/2$）** $M_R = P_1 \#_{1/2} P_2$ 及其行列式 $\det(M_R)$，验证 $\det(M_R) = \sqrt{\det(P_1)\det(P_2)} < \det(M_E)$。
3. 手算两者之间的精确仿射不变黎曼距离 $\delta_R(P_1, P_2)$（用自然对数表示并化为三位小数），并验证三角等分性质 $\delta_R(P_1, M_R) = \delta_R(M_R, P_2) = \frac{1}{2}\delta_R(P_1, P_2)$。

### Q5.2 【黎曼白化重中心化（Riemannian Alignment）流形质心归一定理严格证明】
设 $\{C_1, C_2, \dots, C_N\} \subset \mathcal{P}_C$ 为某受试者采集到的 $N$ 个脑电协方差矩阵，其唯一的 Fréchet / Karcher 黎曼几何均值记为 $P_{\mathcal{G}} = \arg\min_{P \in \mathcal{P}_C} \sum_{i=1}^N \delta_R^2(P, C_i)$。现对每个样本执行无监督黎曼白化对齐变换：
$$\check{C}_i = P_{\mathcal{G}}^{-1/2} C_i P_{\mathcal{G}}^{-1/2}, \quad i = 1, \dots, N$$
请利用**合同变换不变性**严格证明：对齐后的新样本集 $\{\check{C}_1, \dots, \check{C}_N\}$ 在流形 $\mathcal{P}_C$ 上的唯一黎曼几何均值**精确等于单位矩阵 $I_C$**！

### Q5.3 【为什么切空间半向量化漏乘 $\sqrt{2}$ 会破坏正交旋转不变性？】
设在单位阵 $P_{\mathcal{G}} = I_2$ 的切空间 $\mathcal{S}_2$ 上给定一个纯对角切矩阵 $S = \begin{bmatrix} 1 & 0 \\ 0 & -1 \end{bmatrix}$，并用 $45^\circ$ 二维正交旋转矩阵 $Q = \frac{1}{\sqrt{2}}\begin{bmatrix} 1 & 1 \\ -1 & 1 \end{bmatrix} \in O(2)$ 对传感器坐标系作正交基变换，得到旋转后的切矩阵 $S' = Q^\top S Q$。
1. 计算 $S'$ 的显式 $2 \times 2$ 元素，验证矩阵 Frobenius 范数严格保持不变：$\|S\|_F = \|S'\|_F = \sqrt{2}$。
2. 对比两种半向量化算子的欧氏二范数：
   - **正确定义**：$\mathbf{s}_{\text{iso}}(M) = [M_{11}, \, \sqrt{2} M_{12}, \, M_{22}]^\top$；
   - **错误定义（漏掉 $\sqrt{2}$）**：$\mathbf{s}_{\text{bug}}(M) = [M_{11}, \, M_{12}, \, M_{22}]^\top$。
   分别计算 $\|\mathbf{s}_{\text{iso}}(S)\|_2$ vs. $\|\mathbf{s}_{\text{iso}}(S')\|_2$ 以及 $\|\mathbf{s}_{\text{bug}}(S)\|_2$ vs. $\|\mathbf{s}_{\text{bug}}(S')\|_2$，直观说明漏乘 $\sqrt{2}$ 如何导致旋转角度改变特征向量长度并扭曲下游 $L_2$ 正则线性分类器！

---

## Day 6 习题组：顶刊文献批判性精读与多脑/自适应架构设计

### Q6.1 【多用户协同超级试次（`Paper01` 式 (14)–(15)）：跨脑锁相协方差为什么优于独立投票？】
在 `Paper01`（Congedo et al., 2013）第 14–15 页的双人协同 P300 超级试次协方差矩阵式 (15) 中：
$$C_z = \frac{1}{T - 1} \begin{pmatrix} \bar{X}_{(+)}\bar{X}_{(+)}^\top & \bar{X}_{(+)} X_{1z}^\top & \bar{X}_{(+)} X_{2z}^\top \\ X_{1z}\bar{X}_{(+)}^\top & X_{1z}X_{1z}^\top & X_{1z}X_{2z}^\top \\ X_{2z}\bar{X}_{(+)}^\top & X_{2z}X_{1z}^\top & X_{2z}X_{2z}^\top \end{pmatrix}$$
假设受试者 1 与受试者 2 同时观看同一屏幕闪烁，试次建模为 $X_{1z} = \alpha_z P_1 + N_1$，$X_{2z} = \alpha_z P_2 + N_2$，其中靶试次 $\alpha_+ = 1$、非靶试次 $\alpha_- = 0$，$P_1, P_2 \in \mathbb{R}^{N \times T}$ 为两人各自的锁相 P300 真信号，背景自发脑电 $N_1, N_2$ 零均值且**两人的背景自发脑电彼此完全独立不相关**（$\mathbb{E}[N_2 N_1^\top] = 0$）。
1. 求跨人非对角块 $\frac{1}{T-1} X_{2z} X_{1z}^\top$ 在靶试次（$z = +$）与非靶试次（$z = -$）下的统计数学期望！
2. 如果某工程师没有采用同步超级试次，而是让两台本地电脑各自独立跑单人 MDM 后把距离简单相加（等价于把式 (15) 中的 $X_{1z}X_{2z}^\top$ 和 $X_{2z}X_{1z}^\top$ 置零），在以下突发极端场景下会发生什么对比差异：**某天受试者 1 与受试者 2 的真实 P300 潜伏期因屏幕硬件升级统一整体推迟了 $+180\text{ ms}$，导致与旧数据库原型 $\bar{X}_{(+)}$ 正交失配（$P_1 \bar{X}_{(+)}^\top \approx 0, P_2 \bar{X}_{(+)}^\top \approx 0$）**？

### Q6.2 【文献横评诊断：`Paper01` 分块 SSVEP MDM vs. `Paper02` Nakanishi (2018) FB-eTRCA】
在 `Paper01` 第 25 页中，4 分类 SSVEP（静息、$12, 15, 20\text{ Hz}$，6 导联）采用式 (13) 分块对角协方差 MDM 在 $1\text{ s}$ 窗下的准确率仅为 $53.125\%$。
1. 从**有效统计自由度（时间-带宽积 $2BT$）**、**谐波信息损失**与**锁相相位信息损失**三个维度诊断该结果偏低的根本原因。
2. 按照 `Paper01` 第 14 页末尾作者留下的提示，请仿照 ERP 超级试次式 (9)，为免校准 SSVEP 设计一个**融合正余弦谐波参考矩阵 $Y_{f_k}$ 与窄带脑电 $X$ 的新型“锁频超级试次协方差矩阵”**，使得黎曼距离能够直接度量典型相关结构！

### Q6.3 【产品架构设计：从 *Brain Invaders* 有监督游戏走向真实无标签自由拼写器】
`Paper01` 结论节坦诚指出：*Brain Invaders* 在线自适应的成功依赖于游戏事先知道红眼靶外星人是谁（有监督更新），而真实临床 ALS 患者自由打字时系统并不知道用户想打哪个字母。
请你作为 BCI 算法架构师，为自由打字 P300 拼写器设计一套**安全抗漂移的“无监督黎曼背景对齐 + 高置信伪标签半监督黎曼均值更新”双层在线自适应方案**，重点说明：
1. 如何利用不依赖任何类别标签的**全局试次流几何均值**实时抵消导电膏变干或电极阻抗慢漂移？
2. 在用模型自身预测的“伪标签”更新靶类均值 $M_{(+)}$ 时，必须设置什么**后验置信度门控（Confidence Gating）**与**指数遗忘因子边界**，才能防止初期连续判错导致分类器自我锁死（Confirmation Bias Collapse）？

---

## Day 7 习题组：纯 NumPy 算法编程实战与综合性能测算

### Q7.1 【手写纯 NumPy 在线流式测地线增量更新 `riemann_mean_online_step`】
在实时自适应脑机接口（如 Portfolio Spark #04 的 *Brain Invaders*）中，如果每来一个新试次 $C_{k+1} \in \mathcal{P}_C$ 都把历史全部 $k+1$ 个矩阵重新跑一遍 15 轮 Karcher 迭代，延迟会随游戏时长线性增长 $O(k C^3)$！
在黎曼流形随机逼近理论（Bonnabel, 2013; Congedo et al., 2015）中，样本黎曼均值的精确一阶在线测地线递推步（Inductive / Geodesic Running Mean）仅需沿着当前均值 $M_k$ 指向新样本 $C_{k+1}$ 的测地线前进一步长 $w_{k+1} = \frac{1}{k+1}$（或非平稳指数遗忘步长 $w \in (0, 1)$）：
$$M_{k+1} = M_k \#_{w_{k+1}} C_{k+1} = M_k^{1/2} \left( M_k^{-1/2} C_{k+1} M_k^{-1/2} \right)^{w_{k+1}} M_k^{1/2}$$
1. 证明当 $k = 1$（即由 $M_1 = C_1$ 接收第 2 个样本 $C_2$，$w_2 = \frac{1}{2}$）时，$M_2$ **精确等于**两样本批处理黎曼几何均值！
2. 仅用 `numpy` 编写函数 `riemann_mean_online_step(M_prev, C_new, weight)`，并在 $N = 50$ 个随机生成的 $8 \times 8$ SPD 协方差流（围绕某一真实中心 $P_0$ 采样）上测试递推均值 $M_{50}$ 与完整批处理 Karcher 均值 $P_{\mathcal{G}}$ 之间的黎曼距离 $\delta_R(M_{50}, P_{\mathcal{G}})$ 及耗时对比。

### Q7.2 【纯 NumPy 实现一般连续重叠刺激版双 QR + SVD xDAWN】
在 [week04_lab_spatial_riemannian.py](../labs/week04_lab_spatial_riemannian.py) 中我们实现了非重叠分段试次特例下的快速 xDAWN。现在请你严格按照 Day 4 讲义的第二节通用推导，针对**任意可能发生严重试次时间重叠（如 $\text{SOA} = 12$ 个采样点 $< N_e = 32$ 个采样点！）的连续多通道记录 `X_cont`（形状 `(N_t, C)`）与靶刺激起始索引数组 `target_onsets`**：
1. 编写函数 `fit_xdawn_continuous_qr_svd(X_cont, target_onsets, epoch_len, n_components)`，构造显式托普利茨设计矩阵 $D_1 \in \mathbb{R}^{N_t \times N_e}$，通过双经济型 QR 分解（`Qx, Rx = qr(X_cont)`，`Qd, Rd = qr(D1)`）与 `svd(Qd.T @ Qx)` 求解空间滤波器 $U$ 与正向空间模式 $A$（全程零矩阵显式求逆 `np.linalg.inv`！）。
2. 在一段人工合成的重叠靶闪烁连续脑电上验证：估计出的去混叠诱发波形 $\hat{A}_1 = R_d^{-1} Q_d^\top X_{\text{cont}}$ 比直接切窗平均波形显著更忠实地还原了单次真实 ERP！

### Q7.3 【高密度脑电硬件端到端算力与内存带宽预算综合测算】
你正在一家侵入式/高密度头皮脑机接口企业主导设计一套运行在嵌入式边缘处理器（单核浮点峰值有效吞吐 $2.0\text{ GFLOP/s}$，帧延迟预算硬上限 $< 15\text{ ms}$）上的 **$C = 128$ 通道 P300 / ErrP 实时检测模块**（降采样后窗口长 $T = 64$ 个样本点）。对比以下两个候选架构：
- **架构甲（蛮力全维超级试次流形方案）**：直接按式 (9) 拼接 $128$ 导原型与 $128$ 导单试次构成 $256 \times 256$ 超级协方差矩阵，在线投射至切空间接线性分类器。
- **架构乙（xDAWN 预降维混合流形方案 —— Barachant & Congedo 2014 / Kaggle NER 2015 冠军架构！）**：离线学好靶类与非靶类各 $K = 4$ 个 xDAWN 空间滤波器（共 $8$ 列投影 $U \in \mathbb{R}^{128 \times 8}$），在线先将单试次投影为 $8 \times 64$，再与 $8 \times 64$ 的投影原型拼接构成 **$16 \times 16$ 精简超级试次协方差矩阵**，最后送入切空间分类器！

请分别计算架构甲与架构乙的：（1）切空间特征向量维度 $d$；（2）单次在线推理所需的矩阵乘法与实对称特征分解近似浮点运算量（按 $m \times m$ 实对称 EVD 约耗时 $\approx 9 m^3$ FLOPs 估算）；并给出你的最终架构选型结论！
