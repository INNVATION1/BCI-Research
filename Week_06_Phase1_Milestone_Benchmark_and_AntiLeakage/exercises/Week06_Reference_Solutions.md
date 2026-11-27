# 第 6 周（第一阶段毕业里程碑）课后习题详尽参考解析与标准代码

---

## Day 1 习题参考解析

### Q1.1 解析：22 行代码中的 4 处致命信息泄露 Bug 逐一拆解

这段看似规范的代码把 Day 1 总结的核心死罪犯了个遍，这就是为什么哪怕传入纯噪声它也能跑出 $>98\%$ 准确率：

1. **Bug 1（位于 `[Line A]`：`filtfilt` 全记录双向非因果滤波 $\rightarrow$ 对应 Sin #3 非因果跨边界时间涂抹）**：
   - `filtfilt` 在整条 10 分钟连续信号上先正向再反向扫描，将刺激后的诱发响应/运动伪迹反向泄露进刺激前及相邻试次边缘，且完全无法在线实时运行。
   - **修复**：改用因果前向 `sosfilt`（配合 `butter(..., output='sos')` 及状态寄存器 `zi`），或在按试次切分后仅执行纯前向因果滤波。
2. **Bug 2（位于 `[Line B]`：切分前在全数据集 1260 个窗口上求平均协方差 `R_inv_sqrt` $\rightarrow$ 对应 Sin #1C 无监督转导式超前偷看泄露）**：
   - `np.mean(covs, axis=0)` 融合了整个会话从头到尾（包括测试折/未来时刻）全部窗口的协方差分布信息。
   - **修复**：`R_inv_sqrt` 必须在每个交叉验证训练折 `tr_idx` 内部仅利用训练数据单独拟合（或在准在线流中仅用历史已到达窗口因果递推更新）。
3. **Bug 3（位于 `[Line D]`：切分前在全量特征与全量标签 `y_wins` 上调用 `SelectKBest(mutual_info_classif).fit_transform` $\rightarrow$ 对应 Sin #1B 有监督特征筛选致命泄露）**：
   - 测试集标签 `y_wins[te_idx]` 直接参与了从高维切空间（$16\times 17/2 = 136$ 维）中挑选互信息最高的 20 个特征！在纯随机噪声上也会挑出偶然在全数据集上与标签高相关的虚假特征。
   - **修复**：必须使用 `sklearn.pipeline.Pipeline([('ea', ...), ('ts', ...), ('sel', SelectKBest(...)), ('lda', LDA())])`，确保 `SelectKBest.fit` 100% 锁死在 `tr_idx` 内部！
4. **Bug 4（位于 `[Line E]`：对 $95\%$ 重叠滑动窗口使用 `KFold(n_splits=5, shuffle=True)` $\rightarrow$ 对应 Sin #2 重叠滑窗孪生克隆泄露）**：
   - $2.0\text{ s}$ 窗长、$0.1\text{ s}$ 步长意味着相邻窗口共享 **$95\%$（475/500 个采样点完全相同！）**。随机打乱后，几乎每个测试窗口在训练集里都有共享 $95\%$ 数据的孪生兄弟！
   - **修复**：必须记录每个子窗口所属的原始试次编号 `trial_groups`，改用 `GroupKFold(n_splits=5).split(X_wins, y_wins, groups=trial_groups)`，或直接采用“前 $70\%$ 试次训练 $\to$ 后 $30\%$ 试次测试”的严格时序切分！

---

### Q1.2 解析：重叠滑窗孪生跨折命中概率严格推导

1. **内部窗口（$2 \le m \le M-1$）的双侧孪生命中概率**：
   给定内部窗口 $w_m$ 已落入测试折，在大样本独立均匀分配近似下，左邻窗 $w_{m-1}$ 恰好**也**落入同一测试折（即未能进入训练折）的概率为 $\frac{1}{K}$；同理右邻窗 $w_{m+1}$ 落入测试折的概率也为 $\frac{1}{K}$。
   两者**同时落入测试折**（从而训练集里一个紧邻孪生都没有）的概率为 $\left(\frac{1}{K}\right)^2$。因此，**至少有一个紧邻 $90\%$ 重叠孪生窗潜伏在训练折中**的概率为：
   $$P_{\text{twin}}(K) = 1 - \frac{1}{K^2}$$
   - 当 $K = 5$（5 折随机交叉验证）时：$P_{\text{twin}}(5) = 1 - \frac{1}{25} = \frac{24}{25} = \mathbf{96.00\%}$！
   - 当 $K = 10$（10 折随机交叉验证）时：$P_{\text{twin}}(10) = 1 - \frac{1}{100} = \frac{99}{100} = \mathbf{99.00\%}$！（折数越多，泄露越彻底！）

2. **含首尾端点在内的全试次平均紧邻泄露占比 $\bar{P}_{\text{leak}}(M, K)$**：
   每个试次共有 $M$ 个窗口：
   - 首尾 2 个端点窗口（$m = 1$ 与 $m = M$）各自只有 1 个紧邻窗口，该唯一紧邻落入训练折的概率为 $1 - \frac{1}{K}$；
   - 中间 $M - 2$ 个内部窗口各自有 2 个紧邻窗口，至少一个紧邻落入训练折的概率为 $1 - \frac{1}{K^2}$。
   对全试次 $M$ 个窗口求均匀期望：
   $$\bar{P}_{\text{leak}}(M, K) = \frac{2\left(1 - \frac{1}{K}\right) + (M - 2)\left(1 - \frac{1}{K^2}\right)}{M} = 1 - \frac{2K + M - 2}{M K^2}$$
   代入 $M = 11, K = 5$：
   $$\bar{P}_{\text{leak}}(11, 5) = 1 - \frac{10 + 9}{11 \times 25} = 1 - \frac{19}{275} = \frac{256}{275} \approx \mathbf{93.09\%}$$
   整整 **$93.09\%$** 的测试样本在训练集里都有共享 $90\%$ 原始采样点的克隆双胞胎（更不用说相隔 2 步仍共享 $80\%$ 采样点的次近邻窗口！）——这就是为什么实验 1 中 `[Sin #2 Only]` 在纯噪声上轻松跑出了 `100.00%`！

---

### Q1.3 解析：Haufe 正向激活模式二通道解析反例证明

1. **求解完美解混空间滤波器 $\mathbf{w}$**：
   已知 $x_1(t) = s(t) + n(t), \; x_2(t) = n(t)$。为使 $\hat{s}(t) = w_1 x_1(t) + w_2 x_2(t) = w_1 s(t) + (w_1 + w_2) n(t) \equiv s(t)$，必须且只需满足 $w_1 = 1$ 且 $w_1 + w_2 = 0 \implies w_2 = -1$：
   $$\mathbf{w} = \begin{bmatrix} 1 \\ -1 \end{bmatrix}$$
   - **错误可视化空间滤波器的荒谬后果**：观察 $|w_1| = 1, |w_2| = 1$！如果研究者直接把空间滤波器权重绝对值画在头皮地形图上，会看到远端纯噪声通道 2 的权重与运动皮层通道 1 **一样大**，从而得出“大脑运动意图同时由通道 1 和通道 2 所在脑区共同编码产生”的完全错误的生理学伪结论！事实上，$w_2 = -1$ 的唯一作用是引入反向噪声相消（Noise Cancellation），通道 2 连一丁点脑信号都没有！

2. **计算 Haufe 正向空间激活模式 $\mathbf{a} = \Sigma_X \mathbf{w} \Sigma_{\hat{s}}^{-1}$**：
   - 计算传感器协方差矩阵 $\Sigma_X$（利用 $\mathbb{E}[sn]=0, \sigma_s^2=1, \sigma_n^2=10$）：
     $$\Sigma_{11} = \mathbb{E}[(s+n)^2] = \sigma_s^2 + \sigma_n^2 = 1 + 10 = 11$$
     $$\Sigma_{12} = \Sigma_{21} = \mathbb{E}[(s+n)n] = \sigma_n^2 = 10, \qquad \Sigma_{22} = \mathbb{E}[n^2] = \sigma_n^2 = 10$$
     即：
     $$\Sigma_X = \begin{bmatrix} 11 & 10 \\ 10 & 10 \end{bmatrix}$$
   - 计算估计源方差 $\Sigma_{\hat{s}}$：因 $\hat{s}(t) = s(t)$，故 $\Sigma_{\hat{s}} = \sigma_s^2 = 1 \implies \Sigma_{\hat{s}}^{-1} = 1$。
   - 代入 Haufe 公式：
     $$\mathbf{a} = \Sigma_X \mathbf{w} \Sigma_{\hat{s}}^{-1} = \begin{bmatrix} 11 & 10 \\ 10 & 10 \end{bmatrix} \begin{bmatrix} 1 \\ -1 \end{bmatrix} \cdot 1 = \begin{bmatrix} 11 - 10 \\ 10 - 10 \end{bmatrix} = \mathbf{\begin{bmatrix} 1 \\ 0 \end{bmatrix}}!$$
   $a_1 = 1, a_2 = 0$！Haufe 公式毫厘不爽地将背景干扰协方差剥离干净，精确指认皮层源 $100\%$ 仅投射在通道 1 上，通道 2 的正向投射系数严格等于 **$0$**！

---

## Day 2 习题参考解析

### Q2.1 解析：临床床旁 20 试次显著性手算与正态近似误差

1. **精确二项分布尾部概率计算（$n=20, p_0=0.5, 2^{20} = 1,048,576$）**：
   先算各项组合数 $\binom{20}{k}$：
   - $\binom{20}{20} = 1$
   - $\binom{20}{19} = 20$
   - $\binom{20}{18} = \frac{20 \times 19}{2} = 190$
   - $\binom{20}{17} = \frac{20 \times 19 \times 18}{6} = 1,140$
   - $\binom{20}{16} = \frac{1140 \times 17}{4} = 4,845$
   - $\binom{20}{15} = \frac{4845 \times 16}{5} = 15,504$
   - $\binom{20}{14} = \frac{15504 \times 15}{6} = 38,760$

   累加分子求和：
   - 从 $k = 15$ 到 $20$ 的总路径数：$15504 + 4845 + 1140 + 190 + 20 + 1 = 21,700$：
     $$\mathbb{P}(K \ge 15 \mid H_0) = \frac{21,700}{1,048,576} \approx \mathbf{0.0207} \le 0.05 \quad (\text{显著！})$$
   - 从 $k = 14$ 到 $20$ 的总路径数：$21,700 + 38,760 = 60,460$：
     $$\mathbb{P}(K \ge 14 \mid H_0) = \frac{60,460}{1,048,576} \approx \mathbf{0.0577} > 0.05 \quad (\text{不显著！})$$
   因此，$14/20 = 70.0\%$ 的假阳性率高达 $5.77\%$，未过 $\alpha = 0.05$ 检验线；最低必须答对 $15$ 次（**$75.00\%$**）！

2. **高斯正态近似误差对比**：
   - **二分类（$N=2, p_0=0.5, n=20$）**：
     $$\text{Acc}_{\text{approx}} = 0.50 + 1.6449 \sqrt{\frac{0.5 \times 0.5}{20}} = 0.50 + 1.6449 \times 0.11180 = \mathbf{68.39\%}$$
     对比精确值 **$75.00\%$**：未加离散连续性修正的正态近似足足低估了 **$6.61$ 个百分点**（会把原本不显著的 $14/20 = 70\%$ 错误放行成显著！）。
   - **四分类（$N=4, p_0=0.25, n=20$）**：
     $$\text{Acc}_{\text{approx}} = 0.25 + 1.6449 \sqrt{\frac{0.25 \times 0.75}{20}} = 0.25 + 1.6449 \times 0.09682 = \mathbf{40.93\%}$$
     对比精确值 **$45.00\%$（$9/20$）**（实际上 $\mathbb{P}(K \ge 8) = 0.1018 > 0.05$，只有 $9/20 = 45\%$ 时 $p = 0.0409 \le 0.05$）：正态近似同样因为忽略离散格点跳变与右偏性而**偏宽松（膨胀 I 类假阳性错误率）**！

---

### Q2.2 解析：异步脑控开关虚警率与 $4$-of-$5$ 多数表决门控

1. **裸跑单帧触发的灾难表现**：
   - 空闲期每小时总帧数约为 $N_{\text{idle}} \approx 14,320$ 帧，单帧误报率 $p_{\text{fp}} = 0.01$：
     $$\text{FP/h}_{\text{raw}} = 14,320 \times 0.01 = \mathbf{143.2\text{ 次/小时}} \quad (\text{平均每 } 25.1\text{ 秒误动作一次！})$$
   - 假设用户 10 次真实意图中有 $10 \times 0.85 = 8.5$ 次成功触发，事件级查准率仅为：
     $$\text{Precision}_{\text{raw}} \approx \frac{8.5}{8.5 + 143.2} = \mathbf{5.60\%}!$$
     尽管单帧 `ROC-AUC = 0.95` 看似极高，但系统完全不可用！

2. **启用 $4$-of-$5$ 滑动驻留门控后的指数级抑噪效果**：
   对长度为 $5$ 的二项伯努利试验，至少命中 $4$ 次的概率公式为 $g(p) = \binom{5}{4} p^4 (1-p) + \binom{5}{5} p^5 = 5 p^4 (1-p) + p^5$：
   - **空闲期新单窗误报率**（代入 $p = p_{\text{fp}} = 0.01$）：
     $$P_{\text{fp, gated}} = 5 \times (0.01)^4 \times 0.99 + (0.01)^5 = 4.95 \times 10^{-8} + 10^{-10} = \mathbf{4.96 \times 10^{-8}}!$$
   - **持续意图期新检出率**（代入 $p = p_{\text{tp}} = 0.85$）：
     $$P_{\text{tp, gated}} = 5 \times (0.85)^4 \times 0.15 + (0.85)^5 = 5 \times 0.5220 \times 0.15 + 0.4437 = 0.3915 + 0.4437 = \mathbf{83.52\%}!$$
   - **每小时误触发估算**：$14,320 \times 4.96 \times 10^{-8} \approx \mathbf{0.00071\text{ 次/小时}}$（即便真实脑电帧间存在残余正自相关使独立假设打折两个数量级，配合 $1.5\text{ s}$ 冷却锁定期后误报率也从 $143\text{ 次/h}$ 骤降至 **$< 0.1\text{ 次/h}$**，而真实灵敏度几乎无损地保持在 **$83.5\%$**！）。

---

### Q2.3 解析：Stouffer-Lipták 加权元分析与 Bonferroni 校正

1. **未加权 vs. 样本量平方根加权统计量计算**：
   - **不加权 Stouffer 统计量**：
     $$Z_{\text{unweighted}} = \frac{3.00 + 2.00 + 0.50}{\sqrt{3}} = \frac{5.50}{1.73205} = \mathbf{+3.175}$$
   - **Lipták 加权权重**：$w_1 = \sqrt{9} = 3, \; w_2 = \sqrt{36} = 6, \; w_3 = \sqrt{100} = 10$，分母 $\sqrt{N_1 + N_2 + N_3} = \sqrt{9 + 36 + 100} = \sqrt{145} \approx 12.0416$：
     $$Z_{\text{weighted}} = \frac{3 \times 3.00 + 6 \times 2.00 + 10 \times 0.50}{\sqrt{145}} = \frac{9.0 + 12.0 + 5.0}{12.0416} = \frac{26.0}{12.0416} = \mathbf{+2.159}$$
   - **科学机理**：在不加权合并中，仅有 9 个人的微型数据集 1（$Z_1 = 3.0$）与拥有 100 个人的大型数据集 3（$Z_3 = 0.5$，效果极微弱）平起平坐，强行拉高了 $Z$ 值；而 Lipták 加权赋予百人大集 $10:3$ 的合理权重，客观反映了该算法在广泛普通人群上增益平庸的事实。

2. **原始 $p_{\text{meta}}$ 与 Bonferroni 校正后结论（$K = 15$）**：
   - 对于 $Z_{\text{weighted}} = +2.159$，查标准正态上尾概率得 $p_{\text{meta}} = 1 - \Phi(2.159) \approx \mathbf{0.0154}$；
   - 经 $K = 15$ 次成对假设的 **Bonferroni 校正**：
     $$p_{\text{bonf}} = \min(1.0, \; 15 \times 0.0154) = \mathbf{0.231} > 0.05$$
   **结论**：在控制家族假阳性率 $\alpha_{\text{FWER}} = 0.05$ 下，**不能拒绝原假设**（无法宣称 `Algo-X` 跨数据集显著优于 `CSP`；注：若当初错用了不加权 $Z_{\text{unweighted}} = 3.175 \implies p = 0.00075 \implies p_{\text{bonf}} = 0.011 < 0.05$，就会得出错误的假阳性显著结论！）。

---

## Day 3 习题参考解析

### Q3.1 解析：INT8 定点量化信噪比（SQNR）对比核算

1. **方案一：未白化直接对称 INT8 量化（$x_{\max} = 508\,\mu\text{V}$）**：
   - 量化步长：$\Delta_{\text{raw}} = \frac{508\,\mu\text{V}}{127} = \mathbf{4.00\,\mu\text{V / LSB}}$。
   - 量化噪声功率（近似）：$\sigma_{q,\text{raw}}^2 = \frac{4.00^2}{12} = \frac{16}{12} = \mathbf{1.333\,\mu\text{V}^2}$。
   - 有效脑电功率：$\sigma_{\text{brain}}^2 = 3.0^2 = 9.00\,\mu\text{V}^2$。
   - 量化信噪比：
     $$\text{SQNR}_{\text{raw}} = 10 \log_{10}\!\left(\frac{9.00}{1.333}\right) = 10 \log_{10}(6.75) = \mathbf{+8.29\text{ dB}}$$
   - 对于峰值仅 $1.8\,\mu\text{V}$ 的精细谐波分量：$\text{round}(1.8 / 4.0) = \text{round}(0.45) = \mathbf{0}$！**整条谐波波形被完全死区抹零！**

2. **方案二：前置 FP32 限幅 + 在线因果 EA 白化后 INT8 量化（$\tilde{x}_{\max} = 3.81, \; \sigma_{\text{brain,ea}} = 0.50$）**：
   - 量化步长：$\Delta_{\text{ea}} = \frac{3.81}{127} = \mathbf{0.0300 / \text{LSB}}$。
   - 量化噪声功率：$\sigma_{q,\text{ea}}^2 = \frac{0.0300^2}{12} = \mathbf{7.50 \times 10^{-5}}$。
   - 有效脑电无量纲功率：$\sigma_{\text{brain,ea}}^2 = 0.50^2 = 0.250$。
   - 量化信噪比：
     $$\text{SQNR}_{\text{ea}} = 10 \log_{10}\!\left(\frac{0.250}{7.50 \times 10^{-5}}\right) = 10 \log_{10}(3333.3) = \mathbf{+35.23\text{ dB}}$$
   - **净收益对比**：量化信噪比暴涨了 $\Delta \text{SQNR} = 35.23 - 8.29 = \mathbf{+26.94\text{ dB}}$！按照每 $6.02\text{ dB}$ 对应 $1\text{ bit}$ 有效分辨率换算，前置 EA 白化相当于为 `INT8` 硬件凭空挽回了 **$26.94 / 6.02 \approx 4.48\text{ bits}$ 的有效动态位数（ENOB）**！

---

### Q3.2 解析：EEGNet 空间卷积 + BatchNorm 折叠公式与内存流量节省

1. **精确代数折叠推导**：
   将 $u_m[t] = \sum_{c=1}^C w_{m,c} \, z_{g(m), c}[t]$（记 $g(m) = \lfloor (m-1)/D \rfloor$）代入 BN 推理方程：
   $$y_m[t] = \frac{\gamma_m}{\sqrt{\sigma_m^2 + \epsilon}} \left( \sum_{c=1}^C w_{m,c} \, z_{g(m), c}[t] - \mu_m \right) + \beta_m = \sum_{c=1}^C \underbrace{\left( \frac{\gamma_m}{\sqrt{\sigma_m^2 + \epsilon}} w_{m,c} \right)}_{\tilde{w}_{m,c}} z_{g(m), c}[t] + \underbrace{\left( \beta_m - \frac{\gamma_m \mu_m}{\sqrt{\sigma_m^2 + \epsilon}} \right)}_{\tilde{b}_m}$$
   因此折叠后的静态权重与偏置为：
   $$\tilde{w}_{m,c} = \frac{\gamma_m}{\sqrt{\sigma_m^2 + \epsilon}} w_{m,c}, \qquad \tilde{b}_m = \beta_m - \frac{\gamma_m \mu_m}{\sqrt{\sigma_m^2 + \epsilon}}$$
   （若原卷积层自带偏置 $b_m$，则 $\tilde{b}_m = \beta_m + \frac{\gamma_m (b_m - \mu_m)}{\sqrt{\sigma_m^2 + \epsilon}}$）。

2. **SRAM 内存读写字节数节省核算**：
   特征图形状为 $F_2 \times T = 16 \times 500 = 8,000$ 个 `float32` 元素，单张特征图体积为 $8,000 \times 4 = 32,000\text{ Bytes}$（$31.25\text{ KB}$）。
   - **未折叠时**：卷积算子写 $u$（$32,000\text{ B}$）+ BN 算子读 $u$（$32,000\text{ B}$）+ BN 算子写 $y$（$32,000\text{ B}$）$= 96,000\text{ B}$；
   - **折叠后**：融合卷积算子在累加寄存器内直接加上 $\tilde{b}_m$ 并一次性写出 $y$（$32,000\text{ B}$）；
   - **单次推理净省内存总线流量**：$96,000 - 32,000 = \mathbf{64,000\text{ Bytes} \; (62.5\text{ KB})}$（同时还省去了 $32\text{ KB}$ 中间激活缓冲区 RAM 峰值占用！）。

---

### Q3.3 解析：64 通道 $O(C^3)$ 膨胀与双缓冲无锁双线程架构

1. **算力膨胀核算**：
   - 通道数扩大倍数为 $\frac{64}{16} = 4$ 倍；
   - 对称特征分解 $O(C^3)$ 算力开销膨胀倍数为 $4^3 = \mathbf{64\text{ 倍}}$！
   - 若 $C=16$ 时单次求 $\bar{R}_t^{-1/2}$ 耗时 $80\,\mu\text{s}$，则 $C=64$ 时单次耗时跃升至 $80\,\mu\text{s} \times 64 = 5,120\,\mu\text{s} \approx \mathbf{5.12\text{ ms}}$（若做双频段则超过 $10\text{ ms}$，直接吞掉 $20\text{ ms}$ 帧预算的一半以上！）。
   - 反观快路径矩阵乘法 $W_{\text{EA}} X_{\text{chunk}}$（$64 \times 64$ 乘 $64 \times 5$）：仅需 $64^2 \times 5 = 20,480$ 次乘加（FMA），在现代 SIMD 处理器上耗时 **$< 15\,\mu\text{s}$**！

2. **无锁双缓冲快慢双线程协同伪代码（C++/Python 通用并发模式）**：

```python
# 预分配两块静态白化矩阵槽位 buffers[0], buffers[1]，均初始化为单位阵 I_64
whitener_buffers = [np.eye(64, dtype=np.float32), np.eye(64, dtype=np.float32)]
active_slot_idx = 0   # 原子整型索引 (C++ std::atomic<int> acquire/release)

# 【硬实时快线程 Real-Time Audio/BCI Thread: 每 20 ms 唤醒一次，零阻塞、零锁等待！】
def rt_fast_path_on_chunk(chunk_64x5: np.ndarray) -> DecodePacket:
    filt_chunk = sosfilt_inplace(chunk_64x5)
    if not is_artifact(filt_chunk):
        spsc_ring_queue.try_push(filt_chunk)          # 无锁单生产者单消费者队列投递给慢线程
    slot = atomic_load_acquire(active_slot_idx)       # O(1) 无锁读取当前生效白化阵
    W_current = whitener_buffers[slot]
    aligned_chunk = W_current @ filt_chunk            # 仅 20,480 次乘加 (< 15 us!)
    return downstream_fast_decode(aligned_chunk)

# 【后台低优慢线程 Background Adapter Thread: 每 2.0 s 异步重算一次白化矩阵】
def background_slow_ea_updater_loop():
    while running:
        wait_interval(2.0)
        R_bar = update_running_covariance_from_queue(spsc_ring_queue)
        inactive_slot = 1 - atomic_load_relaxed(active_slot_idx)
        # 在后台空闲槽位上从容花费 5.1 ms 完成 O(C^3) 特征分解，绝不触碰快线程正在读的槽位！
        whitener_buffers[inactive_slot][:] = spd_pow(R_bar, -0.5)
        # 单条原子写指令切换指针，快线程下一帧无缝用上最新白化阵！
        atomic_store_release(active_slot_idx, inactive_slot)
```

---

## Day 4 习题参考解析

### Q4.1 解析：零分配双倍镜像环形缓冲区（`MirroredRingBuffer`）完整可运行实现

```python
import numpy as np


class MirroredRingBuffer:
    """
    预分配 (C, 2 * T_win) 物理内存的双镜像环形缓冲区：
    任意时刻调用 get_latest_window_view() 均以 O(1) 返回零拷贝切片视图，零 np.concatenate 分配！
    """

    def __init__(self, n_channels: int, window_size: int, dtype=np.float64) -> None:
        assert n_channels > 0 and window_size > 0
        self.n_channels = n_channels
        self.window_size = window_size
        # 轴布局采用 (2 * T_win, C) 再转置或直接 (C, 2 * T_win) 切片视图
        self._buf = np.zeros((n_channels, 2 * window_size), dtype=dtype)
        self._write_pos = 0
        self._filled = 0

    def push_chunk(self, chunk: np.ndarray) -> None:
        c, k = chunk.shape
        assert c == self.n_channels
        W = self.window_size

        # 若单次涌入包长超过整窗大小，仅需保留最后 W 个样本
        if k >= W:
            tail = chunk[:, -W:]
            self._buf[:, :W] = tail
            self._buf[:, W : 2 * W] = tail
            self._write_pos = 0
            self._filled = W
            return

        w = self._write_pos
        first_part = min(k, W - w)
        # 写入第一段及其右侧镜像段
        self._buf[:, w : w + first_part] = chunk[:, :first_part]
        self._buf[:, w + W : w + W + first_part] = chunk[:, :first_part]

        # 若跨越环尾回绕到 0
        rem = k - first_part
        if rem > 0:
            self._buf[:, 0:rem] = chunk[:, first_part:]
            self._buf[:, W : W + rem] = chunk[:, first_part:]

        self._write_pos = (w + k) % W
        self._filled = min(W, self._filled + k)

    @property
    def is_ready(self) -> bool:
        return self._filled >= self.window_size

    def get_latest_window_view(self) -> np.ndarray:
        """O(1) 返回形状为 (C, W)、与底层 _buf 共享内存的零拷贝视图！"""
        w = self._write_pos
        view = self._buf[:, w : w + self.window_size]
        assert np.shares_memory(view, self._buf)
        return view
```

---

### Q4.2 解析：单次大伪迹对在线 EA 协方差的污染定量计算与黎曼门控

1. **未加门控时的灾难性畸变计算**：
   - 更新后第 1 通道对角方差：
     $$\bar{R}_{100}[0,0] = 0.99 \times 25.0 + 0.01 \times 250,000 = 24.75 + 2500.0 = \mathbf{2524.75\,\mu\text{V}^2}$$
   - 其余 15 个正常通道方差保持不变：$\bar{R}_{100}[j,j] = 25.0\,\mu\text{V}^2 \; (j=1,\dots,15)$。
   - **协方差谱条件数恶化倍数**：原本 $\kappa_2(\bar{R}_{99}) = 1.00$，污染后暴涨至：
     $$\kappa_2(\bar{R}_{100}) = \frac{2524.75}{25.0} \approx \mathbf{101.0\text{ 倍}}!$$
   - **对后续正常信号的错误压制**：正常通道白化增益为 $25.0^{-1/2} = 0.200\,\mu\text{V}^{-1}$（把 $5.0\,\mu\text{V}$ 信号恰当映射为 $1.00$）；而第 1 通道白化增益骤降为 $2524.75^{-1/2} \approx \mathbf{0.0199\,\mu\text{V}^{-1}}$——**第 1 通道随后的正常皮层脑电被硬生生压扁到了正常幅度的 $0.0199 / 0.200 = \mathbf{9.95\%}$（丢失超 $90\%$ 幅值），且需要上百个后续窗口才能缓慢稀释恢复！**

2. **黎曼土豆（Riemannian Potato）距离一招拦截**：
   - 计算白化商矩阵特征值：$\bar{R}_{99}^{-1/2} C_{100} \bar{R}_{99}^{-1/2} = \text{diag}\!\left(\frac{250,000}{25}, 1, 1, \dots, 1\right) = \text{diag}(10,000, 1, \dots, 1)$。
   - 仿射不变黎曼距离为：
     $$\delta_R(\bar{R}_{99}, C_{100}) = \sqrt{(\ln 10,000)^2 + 15 \times (\ln 1)^2} = \ln(10,000) \approx \mathbf{9.210}!$$
   - 反观正常脑电波动窗口（设 16 个特征值均在 $[0.8, 1.25]$ 之间正常起伏，$|\ln \lambda_i| \le 0.223$），正常黎曼距离约为 $\sqrt{16 \times 0.15^2} \approx \mathbf{0.60}$（一般 $3\sigma$ 门限设为 $z_{\text{th}} \approx 2.2 \sim 2.8$）。异常窗口距离 $9.210 \gg 2.5$，当场被黎曼土豆门控精准拒之门外！

---

### Q4.3 解析：施密特迟滞驻留与冷却状态机（`AsyncSwitchFSM`）完整实现与验证

```python
from collections import deque
from enum import Enum, auto


class SwitchState(Enum):
    ARMED_IDLE = auto()       # 已武装监听态
    COOLDOWN = auto()         # 冷却倒计时锁定态
    WAIT_RELEASE = auto()     # 冷却已满，等待概率回落至 tau_low 以下重新武装 (Schmitt Hysteresis)


class AsyncSwitchFSM:
    def __init__(
        self,
        tau_high: float = 0.75,
        tau_low: float = 0.45,
        dwell_n: int = 5,
        dwell_m: int = 4,
        cooldown_frames: int = 15,
    ) -> None:
        self.tau_high = tau_high
        self.tau_low = tau_low
        self.dwell_n = dwell_n
        self.dwell_m = dwell_m
        self.cooldown_frames = cooldown_frames
        self._win = deque(maxlen=dwell_n)
        self.state = SwitchState.ARMED_IDLE
        self._cd_rem = 0

    def step(self, prob: float, is_artifact: bool = False) -> bool:
        """单帧步进：仅在确认触发的那唯一一帧返回 True，其余所有帧返回 False。"""
        if is_artifact:
            self._win.append(0)  # 伪迹帧视为无效未命中，且不触发重武装释放
            if self.state == SwitchState.COOLDOWN and self._cd_rem > 0:
                self._cd_rem -= 1
                if self._cd_rem == 0:
                    self.state = SwitchState.WAIT_RELEASE
            return False

        if self.state == SwitchState.COOLDOWN:
            self._cd_rem -= 1
            if self._cd_rem <= 0:
                if prob < self.tau_low:
                    self.state = SwitchState.ARMED_IDLE
                    self._win.clear()
                else:
                    self.state = SwitchState.WAIT_RELEASE
            return False

        if self.state == SwitchState.WAIT_RELEASE:
            if prob < self.tau_low:
                self.state = SwitchState.ARMED_IDLE
                self._win.clear()
            return False

        # ARMED_IDLE 正常驻留判别
        self._win.append(1 if prob >= self.tau_high else 0)
        if len(self._win) == self.dwell_n and sum(self._win) >= self.dwell_m:
            self.state = SwitchState.COOLDOWN
            self._cd_rem = self.cooldown_frames
            self._win.clear()
            return True
        return False


# 边界单元测试验证
fsm = AsyncSwitchFSM(tau_high=0.75, tau_low=0.45, dwell_n=5, dwell_m=4, cooldown_frames=3)
# 1) 偶发2帧毛刺 -> 不触发
assert [fsm.step(p) for p in [0.2, 0.85, 0.90, 0.2, 0.2]] == [False] * 5
# 2) 5帧中4帧高概率 -> 第5帧精确触发唯一一次！
assert [fsm.step(p) for p in [0.80, 0.82, 0.60, 0.85, 0.90]] == [False, False, False, False, True]
# 3) 冷却3帧期间及冷却结束后仍维持 0.80 高位 -> 施密特锁死绝不连发！
assert [fsm.step(0.85) for _ in range(6)] == [False] * 6
# 4) 回落至 0.30 (< tau_low) 重新武装后再次持续高意图 -> 成功二次触发！
assert fsm.step(0.30) is False and fsm.state == SwitchState.ARMED_IDLE
assert [fsm.step(0.88) for _ in range(4)] == [False, False, False, False]
assert fsm.step(0.88) is True
```

---

## Day 5 习题参考解析

### Q5.1 解析：极分解定理严格证明无监督 EA 的正交盲区

1. **正交性严格证明**：
   已知 $R_x = \mathbb{E}[\mathbf{x}\mathbf{x}^\top] = M \mathbb{E}[\mathbf{s}\mathbf{s}^\top] M^\top = M M^\top$。因为 $M$ 可逆，故 $R_x$ 为对称正定矩阵，存在唯一的对称正定逆平方根 $R_x^{-1/2} = (R_x^{-1/2})^\top$ 且满足 $R_x^{-1/2} R_x R_x^{-1/2} = I_C$。
   令 $U = R_x^{-1/2} M$，则 $\tilde{\mathbf{x}}(t) = R_x^{-1/2} M \mathbf{s}(t) = U \mathbf{s}(t)$。检验 $U U^\top$：
   $$U U^\top = \left(R_x^{-1/2} M\right)\left(M^\top (R_x^{-1/2})^\top\right) = R_x^{-1/2} (M M^\top) R_x^{-1/2} = R_x^{-1/2} R_x R_x^{-1/2} = I_C$$
   对于有限维方阵，$U U^\top = I_C \iff U^\top U = I_C \iff U \in O(C)$。证毕！

2. **头环左右戴反时的判反崩溃证明**：
   设源域混合矩阵极分解为 $M_{\text{source}} = P_s U_s$（在标准对称导联下不妨设 $U_s = I_2$，源域对齐协方差为 $\tilde{C}_s = \Sigma_{s \mid y}$）。
   当目标被试戴反头环，$M_{\text{target}} = \Pi M_{\text{source}} = \Pi P_s I_2 = (\Pi P_s \Pi^\top) \Pi$。
   注意：因为置换矩阵 $\Pi = \begin{bmatrix} 0 & 1 \\ 1 & 0 \end{bmatrix}$ 本身是正交阵（$\Pi^\top \Pi = I_2$），$\Pi P_s \Pi^\top$ 依然是对称正定矩阵！根据极分解唯一性，目标域无监督协方差为 $R_{\text{target}} = (\Pi P_s \Pi^\top)^2$，故无监督 EA 学出的白化阵为 $R_{\text{target}}^{-1/2} = (\Pi P_s \Pi^\top)^{-1}$，对齐后的目标信号为：
   $$\tilde{\mathbf{x}}_{\text{target}}(t) = \Pi \mathbf{s}(t) = \begin{bmatrix} s_2(t) \\ s_1(t) \end{bmatrix}$$
   对应的单试次对齐协方差为 $\tilde{C}_{\text{target}} = \Pi \tilde{C}_s \Pi^\top$，其对角元恰好对调：$\tilde{C}_{\text{target}, 11} = \tilde{C}_{s, 22}, \; \tilde{C}_{\text{target}, 22} = \tilde{C}_{s, 11}$！
   代入源域分类器决策函数：
   $$f(\tilde{C}_{\text{target}}) = \tilde{C}_{\text{target}, 11} - \tilde{C}_{\text{target}, 22} = -\big(\tilde{C}_{s, 11} - \tilde{C}_{s, 22}\big) = -f(\tilde{C}_s)!$$
   所有类别的判别得分符号 **$100\%$ 彻底颠倒**（原本 $85\%$ 准确率直接暴跌为 $15\%$）！这从数学底层证明了无监督二阶对齐无法识别正交通道重排。

---

### Q5.2 解析：ERP 增广超协方差矩阵（Barachant & Congedo, 2014）证明

1. **普通空间协方差的极性盲区**：
   若 $X_i' = -X_i$，则：
   $$C_i' = \frac{1}{T} (-X_i)(-X_i)^\top = \frac{1}{T} X_i X_i^\top = C_i$$
   二次型乘积将负号完全平方抵消，不仅彻底丢失了波形正负极性，还把时间轴顺序任意置换（$X_i \Pi_T$）的信息全部抹除！

2. **增广超协方差矩阵的分块奇迹**：
   对 $\tilde{X}_i = \begin{bmatrix} P \\ X_i \end{bmatrix} \in \mathbb{R}^{2C \times T}$ 求协方差：
   $$\tilde{\Sigma}_i = \frac{1}{T} \begin{bmatrix} P \\ X_i \end{bmatrix} \begin{bmatrix} P^\top & X_i^\top \end{bmatrix} = \begin{bmatrix} \frac{1}{T} P P^\top & \frac{1}{T} P X_i^\top \\ \frac{1}{T} X_i P^\top & \frac{1}{T} X_i X_i^\top \end{bmatrix} \in \mathbb{R}^{2C \times 2C}$$
   剖析四个 $C \times C$ 分块的物理分工：
   - 左上块 $\frac{1}{T} P P^\top$：固定训练模板的自身能量基准；
   - 右下块 $\frac{1}{T} X_i X_i^\top$：当前单试次的背景与诱发空间协方差（捕获非锁相功率调制）；
   - **右上/左下交叉块 $C_{PX_i} = \frac{1}{T} P X_i^\top$**：其第 $(j, k)$ 个元素为 $\frac{1}{T}\sum_{t=1}^T P_j[t] X_{i,k}[t]$——**这正是通道间零滞后锁时波形互相关内积！**
     - 当 $X_i$ 出现同相锁时 $+P300$ 时，$C_{PX_i}$ 为显著正值；
     - 若极性翻转为 $-X_i$，交叉块立即变为 **$-C_{PX_i}$（黎曼测地距离瞬间大幅拉开！）**；
     - 当 $X_i$ 为非目标纯随机背景波（与模板 $P$ 不锁相正交）时，交叉块期望接近 $0$！
   通过这一个简单的纵向拼接，Barachant 将锁时一阶波形匹配完美嵌入到了二阶 SPD 黎曼流形中！

---

### Q5.3 解析：CTO 架构评审否决理由与重构正解

1. **提案甲（前额双干电极 `Fp1/Fp2` 跑四分类运动想象控轮椅）$\rightarrow$ 坚决一票否决！**
   - *物理死穴*：手部与下肢初级运动皮层位于中央沟附近（`C3`, `Cz`, `C4`），舌运动区位于外侧裂上方腹侧中央前回；而 `Fp1/Fp2` 位于眼球正上方额极皮层，距离感觉运动皮层相隔十余厘米，容积导体衰减后运动节律信噪比趋近于零，测到的 $99\%$ 是眨眼、动眼与皱眉肌电！用额极控制轮椅实为危险的眼电/表情接口，受试者正常看路眨眼就会导致轮椅乱撞！
   - *正解架构*：若做运动想象辅助康复，必须覆盖中央运动带（如 `FC3, C3, CP3, Cz, FC4, C4, CP4`）；若做轮椅可靠方向控制且用户眼球/面部正常，应直接诚实定义为多模态混合 HMI（或采用顶枕区高频无闪烁感知 SSVEP / P300 目标导航 + 车载激光雷达自主避障底层控制，让 BCI 只发高层目标航点而非底层方向盘角速度！）。
2. **提案乙（向合并光敏性癫痫史的 ADHD 儿童播放 $10\text{–}15\text{ Hz}$ 全屏棋盘闪烁 SSVEP）$\rightarrow$ 严重医疗安全红线否决！**
   - *医学禁忌红线*：**$5\text{–}30\text{ Hz}$（尤以 $12\text{–}20\text{ Hz}$ 高对比度红蓝/黑白大面积闪烁最甚！）正是临床诱发光敏性癫痫发作（Photosensitive Epilepsy Seizure）的最危险频段！** 对有癫痫史儿童绝对禁用低频强闪烁 SSVEP！
   - *正解架构*：ADHD 神经反馈训练应采用**被动/内源性静息闭环神经反馈**（如监测额中线 Theta/Beta 功率比或感觉运动节律 SMR $12\text{–}15\text{ Hz}$，屏幕仅展示平滑移动的卡通小船/动画，**零频闪刺激**）；若需外源视觉选择，改用临界融合频率以上（$> 60\text{ Hz}$ 不可见微调制高频 SSVEP）或低对比度随机微运动视觉诱发（mVEP）。
3. **提案丙（25 人 $\times$ 30 试次从零训 1200 万参数 ViT + 95% 重叠随机切分报医疗证）$\rightarrow$ 科学欺诈级泄露否决！**
   - *工程与统计死穴*：$99.1\%$ 准确率完全是由 **Sin #2（$95\%$ 重叠窗口随机打乱克隆记忆）** 制造的虚假泡沫；在仅 $25 \times 30 = 750$ 个总独立试次上从头训练 $1.2 \times 10^7$ 参数巨型网络，参数样本比倒挂超 $16,000 : 1$，上线跨人测试必跌回随机水平，且端侧算力与功耗巨大。
   - *正解架构*：立即切换为 `LeaveOneSubjectOut` 或 `Cross-Session` 严格防泄露基准；改用参数量仅 $\sim 2,000$ 的 `Online Causal EA + Causal EEGNet` 或 `OAS 黎曼切空间分类器`（若需大模型表征，只能加载在数万小时公开无标签脑电上自监督预训练好的轻量冻结编码器 + 线性探针微调）。

---

## Day 6 习题参考解析

### Q6.1 解析：JNE 同行审稿专业拒稿意见（4 大致命缺陷 + 重做协议）

**Referee Major Criticisms (Recommendation: Reject)**：
1. **Fatal Flaw #1 — Block-Design Temporal Drift Confound (Sin #4, Li et al., 2021)**：十类情绪视频按固定顺序每类连续播放 3 分钟（Block Design）。8 层 CNN 取得的 $97.6\%$ 准确率极可能仅仅是在解码 30 分钟内单调演变的电极导电膏干涸阻抗、放大器慢漂移及受试者困倦度（充当“实验时间戳分类器”），而非情绪语义！
2. **Fatal Flaw #2 — 95% Overlapping Windows with Stratified Random 10-Fold CV (Sin #2)**：$2.0\text{ s}$ 窗长配 $0.1\text{ s}$ 步长产生 $95\%$ 原始样本重叠，随机 10 折打乱使 $>99\%$ 的测试窗口在训练集中拥有几乎完全相同的相邻克隆样本，彻底违背训练/测试独立性。
3. **Fatal Flaw #3 — Full-Session Pre-Split Normalization & Acausal Filtering (Sin #1 & Sin #3)**：在切分前对整场 30 分钟信号做全局零均值单位方差归一化与双向 `filtfilt`，泄露了未来测试分布并引入跨时间块非因果涂抹。
4. **Fatal Flaw #4 — Broad 1–80 Hz Passband Confounded by Facial EMG & EOG (Sin #5)**：观看搞笑/恐怖情绪视频天然诱发受试者微笑、皱眉（面部高频肌电 $20\text{–}80\text{ Hz}$）及视线追随视频画面移动（$1\text{–}4\text{ Hz}$ 眼电）。未提供任何 Haufe 空间激活模式图或高频/前额消融对照，极大概率是在做“面部微表情肌电分类”。

**Mandatory Re-evaluation Protocol**：
1. 必须在**跨被试留一验证（LOSO）**或**跨天独立会话（且第二天视频播放顺序完全随机打乱逆序！）**下重新评估；
2. 若在单人内评估，每类情绪必须拆分为至少 4–5 个随机交错播放的独立短视频片段，并按**独立视频片段（Video-Clip Grouped CV）**划分训练与验证集，严禁同一视频片段的窗口跨入训练与测试两端；
3. 改用因果滤波与折内归一化，并补充 `4–40 Hz` 去肌电频段对照与 Haufe 头皮源分布核验。

---

### Q6.2 解析：MOABB 中 `FBCSP` vs. `CSP` 反转与 `TS + optSVM` 夺冠机理

1. **`Physionet` 上的小样本维度灾难算账**：
   - `Physionet` 每名被试仅有 $40 \sim 60$ 个试次（取中位数 $50$ 个二分类试次，每类 $25$ 个）；在 5 折交叉验证下，每个训练折共有 $40$ 个试次，**每个类别平均仅有 $n_c = 20$ 个训练试次**！
   - 单个 $64 \times 64$ 对称协方差矩阵拥有 $\frac{64 \times 65}{2} = \mathbf{2,080}$ 个自由参数；`FBCSP` 在 6 个子带分别求解广义特征值问题 $C_1 \mathbf{w} = \lambda (C_0 + C_1)\mathbf{w}$，相当于要在仅 20 个试次上拟合 $6 \times 2080 = 12,480$ 个二阶统计量，随后再从 24 个空频特征中做有监督互信息 Top-10 选择与 SVM 超参网格搜索——多重有监督自由度叠加在 $n_c = 20$ 的极小样本上必然严重拟合采样噪声！
2. **`TS + optSVM` 的三大防过拟合护城河**：
   - **护城河一（OAS 解析收缩）**：自适应高收缩率 $\rho$ 将病态样本协方差拉向良态球面阵，消除小样本零特征值与噪声特征方向膨胀；
   - **护城河二（零标签无监督特征映射）**：黎曼切空间投影点 $C_{\text{ref}}$ 由全部训练试次**不看类别标签**求几何均值得到，映射为切向量的全过程**没有任何有监督广义特征值求解或特征丢弃步骤**，彻底规避了空间滤波器层面的过拟合；
   - **护城河三（凸优化最大间隔 $L_2$ 正则化）**：在高维切空间（$2080$ 维）上，带强 $L_2$ 正则惩罚的线性核 SVM 仅优化单一全局超平面法向量（对偶空间变量个数仅等于训练样本数 $40$！），由统计学习理论间隔界保证小样本高维泛化！

---

### Q6.3 解析：极端不平衡测试集上的三指标定量对决

已知 $n = 100$，真实负类 $R_0 = 80$，真实正类 $R_1 = 20$。

1. **惰性死机分类器 A（全猜负类：$\text{TN}=80, \text{FP}=0, \text{FN}=20, \text{TP}=0$）**：
   - **原始准确率**：$\text{Acc}_A = \frac{80 + 0}{100} = \mathbf{80.0\%}$（看似高达八成！）；
   - **平衡准确率**：$\text{BalAcc}_A = \frac{1}{2}\left(\frac{80}{80} + \frac{0}{20}\right) = \frac{1.0 + 0.0}{2} = \mathbf{50.0\%}$（当场识破其等同瞎猜！）；
   - **Cohen's $\kappa$**：预测输出总数 $Q_0 = 100, Q_1 = 0$，观测一致率 $p_o = 0.80$，随机期望一致率 $p_e = \frac{80 \times 100 + 20 \times 0}{100^2} = 0.80$：
     $$\kappa_A = \frac{0.80 - 0.80}{1 - 0.80} = \mathbf{0.000}!$$

2. **有效分类器 B（$\text{TN}=72, \text{FP}=8, \text{FN}=6, \text{TP}=14$）**：
   - **原始准确率**：$\text{Acc}_B = \frac{72 + 14}{100} = \mathbf{86.0\%}$（仅比死机模型 A 高 $6\%$；若 B 的阈值稍偏重召回使 $\text{TN}=63, \text{TP}=16 \implies \text{Acc}=79\%$，按原始准确率甚至会淘汰真模型 B 而选死机模型 A！）；
   - **平衡准确率**：$\text{BalAcc}_B = \frac{1}{2}\left(\frac{72}{80} + \frac{14}{20}\right) = \frac{0.90 + 0.70}{2} = \mathbf{80.0\%}$（远高于 A 的 $50.0\%$！）；
   - **Cohen's $\kappa$**：预测输出总数 $Q_0 = 72 + 6 = 78, \; Q_1 = 8 + 14 = 22$，$p_o = 0.86$，随机期望一致率 $p_e = \frac{80 \times 78 + 20 \times 22}{10,000} = \frac{6240 + 440}{10,000} = 0.6680$：
     $$\kappa_B = \frac{0.860 - 0.668}{1 - 0.668} = \frac{0.192}{0.332} \approx \mathbf{+0.578}!$$
   $\kappa$ 从 `0.000` 跃升至 `+0.578`，清晰无误地量化了模型 B 真实的判别信息增益。

---

## Day 7 习题参考解析

### Q7.1 解析：跨被试 LOSO 中的“转导式超前偷看（Transductive Leak）”定位与修复

1. **漏洞精准定位**：
   问题出在 **`R_te_inv_sqrt = spd_pow(np.mean(covs_te, axis=0), -0.5)`** 这一行！
   虽然它完全没有触碰测试集标签 `y_all[test_idx]`（因此在离线机器学习论文中属于合法的“无监督批转导域适应 Unsupervised Batch Transductive Domain Adaptation”），但**它绝不能被称为“即戴即用在线零样本（Online Zero-Shot Plug-and-Play）”**！因为对测试集第 1 个试次 `X_te[0]` 做预测时，`np.mean(covs_te, axis=0)` 已经偷看了该新用户接下来 1 个小时内尚未发生的第 `2` 到第 `120` 个未来试次的协方差矩阵！

2. **严格因果在线零样本修复代码**：

```python
def evaluate_causal_online_zeroshot_loso(X_all, y_all, subject_ids):
    logo = LeaveOneGroupOut()
    scores = []
    n_channels = X_all.shape[1]
    for train_idx, test_idx in logo.split(X_all, y_all, groups=subject_ids):
        X_tr_aligned = align_per_subject(X_all[train_idx], subject_ids[train_idx])
        clf = train_riemannian_classifier(X_tr_aligned, y_all[train_idx])

        # 严格按真实时间顺序逐个试次流式因果对齐，绝不偷看 t 之后的任何未来试次！
        X_te = X_all[test_idx]
        y_te = y_all[test_idx]
        preds = np.empty(len(X_te), dtype=np.int64)
        running_cov = np.eye(n_channels)

        for t_idx, x_trial in enumerate(X_te):
            c_cur = estimate_oas_cov(x_trial)
            step = t_idx + 1
            running_cov = c_cur if step == 1 else ((step - 1) / step) * running_cov + (1.0 / step) * c_cur
            # 前几个试次向各向同性球面阵做先验平滑收缩，防止 step=1 时自白化退化为单位阵！
            w_prior = 2.0 / (step + 2.0)
            tr_avg = np.trace(running_cov) / n_channels
            R_causal = (1.0 - w_prior) * running_cov + w_prior * tr_avg * np.eye(n_channels)
            W_causal = spd_pow(R_causal, -0.5)

            x_aligned = W_causal @ x_trial
            preds[t_idx] = clf.predict(x_aligned[None, :, :])[0]

        scores.append(np.mean(preds == y_te))
    return np.mean(scores)
```

---

### Q7.2 解析：脑卒中康复外骨骼全栈延迟账本与 ITR 核算

1. **端到端闭环物理总延迟预算**：
   - **65 阶线性相位因果 FIR 滤波器群延迟**：
     $$\tau_{\text{FIR}} = \frac{N_{\text{taps}} - 1}{2 f_s} = \frac{65 - 1}{2 \times 250\text{ Hz}} = \frac{64}{500}\text{ s} = \mathbf{128.0\text{ ms}}$$
   - **各环节串联最坏/典型延迟加总**：
     - 首帧 5 个采样点攒包耗时：$\tau_{\text{pack}} = \frac{5}{250} = 20.0\text{ ms}$；
     - BLE 无线传输延迟：$\tau_{\text{BLE}} = 12.0\text{ ms}$；
     - 因果 FIR 包络群延迟：$\tau_{\text{FIR}} = 128.0\text{ ms}$；
     - 连续 4 帧驻留确认跨度（第 1 帧越限后还需再等 3 个 $40\text{ ms}$ 步长才满 4 连击）：$\tau_{\text{dwell}} = (4 - 1) \times 40.0\text{ ms} = 120.0\text{ ms}$；
     - 单次推理计算 P99：$\tau_{\text{compute}} = 0.65\text{ ms}$；
     - 气动电磁阀动作：$\tau_{\text{mech}} = 35.0\text{ ms}$。
     $$\tau_{\text{total}} = 20.0 + 12.0 + 128.0 + 120.0 + 0.65 + 35.0 = \mathbf{315.65\text{ ms}}!$$
   - **工程评审与削减 $80\text{ ms}+$ 优化处方**：
     实测 $\tau_{\text{total}} = 315.65\text{ ms}$ **微超 $< 300\text{ ms}$ 神经可塑性黄金重合上限**！其中最大的两个延迟大户是 **线性相位对称 FIR（$128\text{ ms}$）** 与 **4 帧驻留（$120\text{ ms}$）**！
     - **优化一（砍掉 $\sim 85\text{ ms}$ 滤波延迟）**：将 $65$ 阶对称线性相位 FIR 替换为 **二阶或四阶最小相位/因果 Butterworth IIR 级联滤波器（`sosfilt`，$8\text{–}30\text{ Hz}$ 宽带通带群延迟仅约 $35\text{–}42\text{ ms}$！）**，因为能量/协方差特征并不苛求严格线性相位，瞬间立省 **$\sim 88\text{ ms}$**，将总延迟压入 **$\approx 227\text{ ms} < 300\text{ ms}$**！
     - **优化二**：将推理步长从每 2 包（$40\text{ ms}$）加密至每 1 包（$20\text{ ms}$），进一步省下 $60\text{ ms}$ 驻留等待！

2. **统计显著性与实用 ITR 核算（$N=2, n=40, T=4.0\text{ s}, P=0.80$）**：
   - **统计显著性核验**：查实验 2 精确二项表，$N=2, n=40$ 在 $\alpha = 0.01$ 下的临界准确率为 **$70.00\%$（$28/40$）**。患者实测 $80.0\%$（$32/40$）远高于 $70.00\%$，极显著超越随机水平（精确 $p = 8.98 \times 10^{-5} \ll 0.01$）！
   - **单次选择信息量 $B$ 与实用 $\text{ITR}$**：
     $$B = \log_2 2 + 0.80 \log_2(0.80) + 0.20 \log_2(0.20) = 1 - 0.25754 - 0.46439 = \mathbf{0.27807\text{ bits/trial}}$$
     $$\text{ITR} = 0.27807 \times \frac{60}{4.0} = \mathbf{4.17\text{ bits/min}}$$

---

### Q7.3 解析：纯 NumPy 自动防泄露黑盒审计探针（`audit_pipeline_with_null_noise`）完整可运行源码

以下代码已通过纯 `numpy` 实测验证，可直接集成到你的个人开源项目库中：

```python
import math
import numpy as np


def _exact_binom_sf(k_min: int, n: int, p0: float = 0.5) -> float:
    if k_min <= 0:
        return 1.0
    if k_min > n:
        return 0.0
    lp, lq = math.log(p0), math.log(1.0 - p0)
    return min(
        1.0,
        sum(
            math.exp(math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1) + k * lp + (n - k) * lq)
            for k in range(k_min, n + 1)
        ),
    )


def audit_pipeline_with_null_noise(
    user_eval_fn,
    n_trials: int = 80,
    n_channels: int = 16,
    n_samples: int = 500,
    alpha: float = 0.01,
    seed: int = 2026,
) -> dict:
    """用零互信息 1/f 漂移粉红噪声盲测任意用户评测函数是否存在信息泄露。"""
    rng = np.random.default_rng(seed)
    total_pts = n_trials * n_samples
    white = rng.standard_normal((n_channels, total_pts))
    freqs = np.fft.rfftfreq(total_pts, d=1.0 / 250.0)
    scale = np.where(freqs > 0, 1.0 / np.maximum(freqs, 1e-6) ** 0.65, 0.0)
    pink = np.fft.irfft(np.fft.rfft(white, axis=-1) * scale[None, :], n=total_pts, axis=-1)

    A_mix = rng.standard_normal((n_channels, n_channels)) / math.sqrt(n_channels)
    drift = 1.0 + rng.uniform(-0.4, 0.4, size=(n_channels, 1)) * np.linspace(0.0, 1.0, total_pts)[None, :]
    X_null = ((A_mix @ pink) * drift).reshape(n_trials, n_channels, n_samples)

    y_null = np.array([0, 1] * (n_trials // 2), dtype=np.int64)
    rng.shuffle(y_null)

    measured_acc = float(user_eval_fn(X_null, y_null))
    k_obs = int(round(measured_acc * n_trials))
    p_val = _exact_binom_sf(k_obs, n_trials, 0.5)
    k_crit = next(k for k in range(n_trials + 1) if _exact_binom_sf(k, n_trials, 0.5) <= alpha)
    crit_acc = k_crit / n_trials

    return {
        "verdict": "LEAK_DETECTED" if measured_acc >= crit_acc else "PASS",
        "measured_acc": measured_acc,
        "critical_acc": crit_acc,
        "exact_p_value": p_val,
    }


if __name__ == "__main__":
    # 1. 故意包含切分前全局特征筛选 Bug 的作弊函数
    def flawed_eval_fn(X, y):
        # 构造多频段空间协方差特征池并在切分前看全集标签挑 Top-20 (典型 Sin #1B)!
        spec = np.abs(np.fft.rfft(X, axis=-1))[:, :, 4:40]  # (N, C, 36)
        F_raw = spec.reshape(len(X), -1)                    # 576 维频谱空间特征
        F = (F_raw - F_raw.mean(0)) / (F_raw.std(0) + 1e-8)
        fisher = (F[y == 1].mean(0) - F[y == 0].mean(0)) ** 2 / (F[y == 1].var(0) + F[y == 0].var(0) + 1e-8)
        F_leak = F[:, np.argsort(fisher)[::-1][:20]]
        n_tr = int(0.7 * len(X))
        mu1, mu0 = F_leak[:n_tr][y[:n_tr] == 1].mean(0), F_leak[:n_tr][y[:n_tr] == 0].mean(0)
        w = mu1 - mu0
        b = -0.5 * np.dot(w, mu1 + mu0)
        return np.mean(((F_leak[n_tr:] @ w + b) >= 0) == y[n_tr:])

    # 2. 严格因果隔离的干净函数 (特征归一化与筛选 100% 锁死在训练段内部!)
    def clean_eval_fn(X, y):
        spec = np.abs(np.fft.rfft(X, axis=-1))[:, :, 4:40].reshape(len(X), -1)
        n_tr = int(0.7 * len(X))
        F_tr_raw, y_tr = spec[:n_tr], y[:n_tr]
        F_te_raw, y_te = spec[n_tr:], y[n_tr:]
        mu_f, sd_f = F_tr_raw.mean(0), F_tr_raw.std(0) + 1e-8
        F_tr = (F_tr_raw - mu_f) / sd_f
        F_te = (F_te_raw - mu_f) / sd_f
        fisher_tr = (F_tr[y_tr == 1].mean(0) - F_tr[y_tr == 0].mean(0)) ** 2 / (
            F_tr[y_tr == 1].var(0) + F_tr[y_tr == 0].var(0) + 1e-8
        )
        top = np.argsort(fisher_tr)[::-1][:20]
        mu1, mu0 = F_tr[:, top][y_tr == 1].mean(0), F_tr[:, top][y_tr == 0].mean(0)
        w = mu1 - mu0
        b = -0.5 * np.dot(w, mu1 + mu0)
        return np.mean(((F_te[:, top] @ w + b) >= 0) == y_te)

    res_flawed = audit_pipeline_with_null_noise(flawed_eval_fn)
    res_clean = audit_pipeline_with_null_noise(clean_eval_fn)
    print("Flawed Pipeline Audit :", res_flawed)
    print("Clean Pipeline Audit  :", res_clean)
    assert res_flawed["verdict"] == "LEAK_DETECTED"
    assert res_clean["verdict"] == "PASS"
```
