# 第 2 周课后习题完整参考解析与经验证源码（Day 1 – Day 7 全部 21 题）

> **使用说明**：本分册提供 [Week02_Daily_Exercises.md](Week02_Daily_Exercises.md) 全部 21 道题目的严密数学推导、精确数值算账与通过机器精度单测验证的纯 `NumPy` 参考实现。

---

## Day 1 习题组解析

### Q1.1 解析：【在线 FIR 高通群延迟灾难与低延迟重设计】
1. **阶数、抽头数与固有群延迟计算**：
   - 代入 Hamming 窗经验公式：$M \approx \frac{3.3 \times 1000\text{ Hz}}{0.1\text{ Hz}} = \mathbf{33,000\text{ 阶}}$（偶整数），总抽头数 $L = M + 1 = \mathbf{33,001\text{ 个抽头}}$。
   - Type I 对称线性相位 FIR 的因果常数群延迟为：
     $$\tau_g = \frac{M}{2 F_s} = \frac{33,000}{2 \times 1000\text{ Hz}} = \mathbf{16.5\text{ 秒}}$$
   - **可用性结论**：**在实时闭环 BCI 中完全不可用！** 用户想一个指令要等 16.5 秒波形才从滤波器里流出来，闭环反馈彻底瘫痪。
2. **每秒浮点乘加算力开销**：
   $$\text{MACs/s} = 64\text{ ch} \times 1000\text{ samples/s} \times 33,001\text{ taps} = \mathbf{2.112 \times 10^9\text{ MACs/s}}\;(\approx 2.11\text{ GMAC/s})$$
   仅一个去直流步骤就白白烧掉嵌入式处理器逾 20 亿次乘加/秒！
3. **工业级低延迟（$< 20\text{ ms}$）替代架构**：
   - **针对在线 P300 / ErrP 慢波检测**：采用 **2 阶（单节 Biquad SOS）因果 Butterworth 高通滤波器（$f_c = 0.1\text{–}0.2\text{ Hz}$）+ 刺激前 `[-200, 0] ms` 滑动均值基线扣除**。计算开销骤降 $6,600$ 倍（每样本每通道仅 5 次乘加），通带中高频群延迟近乎 $0\text{ ms}$，且二阶节浮点数值绝对稳定。
   - **针对在线 $8\text{–}30\text{ Hz}$ 运动想象节律检测**：无需单独跑 $0.1\text{ Hz}$ 高通！先用轻量抗混叠滤波器将 $1000\text{ Hz}$ **8 倍抽取降采样（Decimate）至 $125\text{ Hz}$**，随后直接施加 **2–4 阶因果 Butterworth SOS 子带带通滤波器（如 $8\text{–}13\text{ Hz}$ 与 $13\text{–}30\text{ Hz}$）**（带通在 $\omega=0$ 处自带高阶传输零点，天然彻底滤除直流偏置！）。

---

### Q1.2 解析：【高通滤波器输出积分面积恒为零与必然产生反极性伪瓣严格证明】
1. **净积分面积恒为零证明**：
   由连续时间傅里叶变换定义 $Y(j\omega) = \int_{-\infty}^{\infty} y(t) e^{-j\omega t}\,dt$，令角频率 $\omega = 0$，则 $e^{-j 0 \cdot t} = 1$，故时域全轴积分严格等于频谱在直流 $\omega = 0$ 处的值：
   $$\int_{-\infty}^{\infty} y(t)\,dt = Y(j0)$$
   由时域卷积定理 $Y(j\omega) = H_{\text{HP}}(j\omega) X(j\omega)$，代入高通滤波器的直流阻断条件 $H_{\text{HP}}(j0) = 0$（且 $X(j0) = \int_{-\infty}^{\infty} x(t)\,dt = A_x < \infty$ 有限），立得：
   $$\int_{-\infty}^{\infty} y(t)\,dt = H_{\text{HP}}(j0) \cdot X(j0) = 0 \cdot A_x = \mathbf{0} \qquad \blacksquare$$
2. **反极性负旁瓣必然存在推论**：
   将输出波形拆分为正值部分 $y^+(t) = \max(y(t), 0) \ge 0$ 与负值幅值部分 $y^-(t) = \max(-y(t), 0) \ge 0$，即 $y(t) = y^+(t) - y^-(t)$。由第 1 问结论：
   $$\int_{-\infty}^{\infty} y^+(t)\,dt - \int_{-\infty}^{\infty} y^-(t)\,dt = 0 \quad \Longrightarrow \quad \int_{-\infty}^{\infty} y^-(t)\,dt = \int_{-\infty}^{\infty} y^+(t)\,dt$$
   只要滤波后 P300 主峰尚未被彻底削成全零（即连续函数 $y^+(t)$ 在主峰区间严格大于零，正面积 $\int y^+(t)dt > 0$），则**负偏转总面积 $\int y^-(t)dt$ 必然严格大于零且精确等于正主峰面积**！在零相位滤波中该负面积平摊在主峰前后两侧形成虚假早/晚负波；在因果滤波中则全部倾泻在主峰之后形成巨幅负向回弹坑。

---

### Q1.3 解析：【50 Hz 二阶陷波器极点半径与 $1\%$ 振铃衰减时长算账】
1. **$-3\text{ dB}$ 带宽与极点半径计算**（已知 $F_s = 500\text{ Hz}, f_0 = 50\text{ Hz}$）：
   - **窄凹口 $Q_1 = 35$**：
     $$\Delta f_{-3\text{dB}, 1} = \frac{50}{35} = \mathbf{1.43\text{ Hz}}, \qquad r_1 \approx 1 - \frac{\pi \times 1.42857}{500} = \mathbf{0.99102}$$
   - **宽凹口 $Q_2 = 5$**：
     $$\Delta f_{-3\text{dB}, 2} = \frac{50}{5} = \mathbf{10.00\text{ Hz}}, \qquad r_2 \approx 1 - \frac{\pi \times 10.0}{500} = \mathbf{0.93717}$$
2. **$1\%$ 衰减振铃时长 $T_{1\%}$ 推导与计算**：
   令 $r^n = 0.01 \implies n = \frac{\ln(0.01)}{\ln r}$，换算为毫秒 $T_{1\%} = \frac{1000 \cdot n}{F_s}$：
   - **精确公式**：$T_{1\%} = \frac{1000 \ln(0.01)}{F_s \ln r} = \frac{-1000 \ln(100)}{F_s \ln r}\;[\text{ms}]$；
   - **近似普适公式**（利用 $\ln r \approx -(1 - r) \approx -\frac{\pi f_0}{Q F_s}$，$F_s$ 完美约消！）：
     $$T_{1\%} \approx \frac{1000 \ln(100) \cdot Q}{\pi f_0} \approx \frac{4605.17 \cdot Q}{\pi f_0}\;[\text{ms}]$$
   - 代入数值：
     - 当 $Q_1 = 35$ 时：精确值 $T_{1\%, 1} = \mathbf{1021.50\text{ ms}}$（近似式 $1026.11\text{ ms}$）——**一次尖峰伪迹竟引发长达整整 1 秒钟的 50 Hz 振铃！**
     - 当 $Q_2 = 5$ 时：精确值 $T_{1\%, 2} = \mathbf{141.93\text{ ms}}$（近似式 $146.59\text{ ms}$）。

---

## Day 2 习题组解析

### Q2.1 解析：【平均谱 $\chi^2(2K)$ 分布与分贝谱同方差性（Homoscedasticity）证明】
1. **分布、均值、方差与最小段数 $K$**：
   独立卡方随机变量可加性：设 $U_m \stackrel{\text{i.i.d.}}{\sim} \chi^2(2)$，则 $\hat{S}^{(m)}(f) = \frac{S(f)}{2} U_m$，于是：
   $$\hat{S}_K(f) = \frac{1}{K}\sum_{m=1}^K \frac{S(f)}{2} U_m = \frac{S(f)}{2K} \underbrace{\sum_{m=1}^K U_m}_{\sim \chi^2(2K)}$$
   由 $\mathbb{E}[\chi^2(2K)] = 2K$，$\text{Var}(\chi^2(2K)) = 4K$，得：
   $$\mathbb{E}[\hat{S}_K(f)] = \frac{S(f)}{2K}(2K) = \mathbf{S(f)}, \qquad \text{Var}(\hat{S}_K(f)) = \left(\frac{S(f)}{2K}\right)^2 (4K) = \mathbf{\frac{S^2(f)}{K}}$$
   变异系数 $\text{CV} = \frac{S(f)/\sqrt{K}}{S(f)} = \frac{1}{\sqrt{K}}$。令 $\frac{1}{\sqrt{K}} \le 0.20 \implies \sqrt{K} \ge 5 \implies \mathbf{K \ge 25\text{ 段}}$！
2. **分贝尺度置信带与绝对功率无关证明**：
   将 $\hat{S}_K(f) = S(f) \cdot \frac{Q}{2K}$（其中 $Q \sim \chi^2(2K)$ 是一个分布完全固定、不含任何未知参数的枢轴随机变量 Pivotal Quantity！）代入分贝误差：
   $$Y(f) = 10\log_{10}\left( S(f)\cdot\frac{Q}{2K} \right) - 10\log_{10} S(f) = \mathbf{10\log_{10}\left(\frac{Q}{2K}\right)}$$
   $S(f)$ 被对数减法 $100\%$ 抵消！无论在 $10\text{ Hz}$ 高峰（$100\,\mu\text{V}^2/\text{Hz}$）还是 $80\text{ Hz}$ 谷底（$0.01\,\mu\text{V}^2/\text{Hz}$），分贝估计误差的方差与 $95\%$ 置信带宽度（由 $\chi^2_{0.025}(2K)$ 与 $\chi^2_{0.975}(2K)$ 决定）在全频段处处恒定相等！

---

### Q2.2 解析：【ECoG High-Gamma 多锥度参数设计】
1. **时间-半带宽积 $NW$ 与正交锥窗数 $K$**：
   给定窗口时长 $T_{\text{win}} = 1.5\text{ s}$，主瓣半带宽上限 $f_W = 4.0\text{ Hz}$（此时 $95\text{ Hz}$ 评估窗覆盖 $[91, 99]\text{ Hz}$，恰好把 $100\text{ Hz}$ 工频二次谐波挡在主瓣盒外！）：
   $$NW = T_{\text{win}} \cdot f_W = 1.5\text{ s} \times 4.0\text{ Hz} = \mathbf{6.0}$$
   推荐使用的正交 Slepian 锥窗个数：
   $$K = 2NW - 1 = 2 \times 6 - 1 = \mathbf{11\text{ 个}}$$
2. **自由度与方差压缩比**：
   单次试次单频点的等效卡方自由度高达 $\nu = 2K = \mathbf{22}$；相比单窗矩形周期图（$\nu = 2$），估计方差直接降低了 **$11$ 倍**！

---

### Q2.3 解析：【$\text{AR}(2)$ 共轭极点系数映射与谐振峰增益计算】
1. **$(a_1, a_2)$ 精确推导与数值计算**：
   展开分母多项式 $(1 - r e^{j\omega_0} z^{-1})(1 - r e^{-j\omega_0} z^{-1}) = 1 - 2r\cos\omega_0 z^{-1} + r^2 z^{-2}$，对比 $1 + a_1 z^{-1} + a_2 z^{-2}$ 得：
   $$a_1 = -2r\cos\omega_0, \qquad a_2 = r^2$$
   代入 $F_s = 125\text{ Hz}, f_0 = 10.0\text{ Hz} \implies \omega_0 = \frac{2\pi \times 10}{125} = 0.16\pi \approx 0.50265\text{ rad}$，及 $r = 0.95$：
   $$a_1 = -2(0.95)\cos(0.16\pi) = \mathbf{-1.66498}, \qquad a_2 = 0.95^2 = \mathbf{+0.90250}$$
2. **$10\text{ Hz}$ 谐振峰与直流 $0\text{ Hz}$ 功率谱密度比值**：
   单边谱公式 $\hat{S}_{\text{AR}}(f) = \frac{2\sigma_e^2 / F_s}{|1 + a_1 e^{-j\omega} + a_2 e^{-j2\omega}|^2}$：
   - 在 $\omega = \omega_0$（$10\text{ Hz}$）处：$|A(e^{j\omega_0})|^2 = |(1 - r)(1 - r e^{j2\omega_0})|^2 = (1 - r)^2(1 - 2r\cos(2\omega_0) + r^2) = 0.05^2 \times 0.88443 = 0.002211$，故 $\hat{S}_{\text{AR}}(10\text{ Hz}) = \frac{2/125}{0.002211} = \mathbf{7.2363\,\mu\text{V}^2/\text{Hz}}$；
   - 在 $\omega = 0$（$0\text{ Hz}$）处：$|A(e^{j0})|^2 = (1 + a_1 + a_2)^2 = (1 - 1.66498 + 0.90250)^2 = 0.056416$，故 $\hat{S}_{\text{AR}}(0\text{ Hz}) = \frac{2/125}{0.056416} = \mathbf{0.2836\,\mu\text{V}^2/\text{Hz}}$；
   - 比值为 $\frac{7.2363}{0.2836} = \mathbf{25.51\text{ 倍}}$，合 **$+14.07\text{ dB}$**！

---

## Day 3 习题组解析

### Q3.1 解析：【复 Morlet 小波时频 FWHM 与 Epoch 边界 COI 规划】
1. **两组参数精确计算**（利用 $\sigma_t = \frac{n_{\text{cycles}}}{2\pi f}$，$\sigma_f = \frac{f}{2 n_{\text{cycles}}}$，$\text{FWHM} = 2.35482\,\sigma$）：
   - **低频组（$f_1 = 5.0\text{ Hz}, n_{\text{cycles}} = 4$）**：
     - $\sigma_t = \frac{4}{10\pi} = \mathbf{127.32\text{ ms}}$，$\Delta t_{\text{FWHM}} = \mathbf{299.83\text{ ms}}$；
     - $\sigma_f = \frac{5.0}{8} = \mathbf{0.625\text{ Hz}}$，$\Delta f_{\text{FWHM}} = \mathbf{1.472\text{ Hz}}$。
   - **高频组（$f_2 = 80.0\text{ Hz}, n_{\text{cycles}} = 10$）**：
     - $\sigma_t = \frac{10}{160\pi} = \mathbf{19.89\text{ ms}}$，$\Delta t_{\text{FWHM}} = \mathbf{46.85\text{ ms}}$；
     - $\sigma_f = \frac{80.0}{20} = \mathbf{4.000\text{ Hz}}$，$\Delta f_{\text{FWHM}} = \mathbf{9.419\text{ Hz}}$。
2. **安全无伪迹切分段 `[tmin, tmax]` 规划**：
   全频段最宽影响锥由最低频 $5.0\text{ Hz}$ 决定：$3\sigma_t(5\text{ Hz}) = 3 \times 0.12732\text{ s} = \mathbf{0.382\text{ s}}$。  
   为确保 $[-0.5, +1.5]\text{ s}$ 全程免受边界零填充影响，原始 `Epochs` 至少应外扩切取 **`[-0.882, +1.882] s`**（工程习惯规整取 **`tmin = -1.0 s, tmax = +2.0 s`**，小波卷积完毕后再 `crop(-0.5, 1.5)`！）。

---

### Q3.2 解析：【PAC 高频滤波过窄抹杀调制边带的严格证明】
1. **调幅信号三角恒等展开**：
   利用 $\cos\alpha\cos\beta = \frac{1}{2}[\cos(\alpha-\beta) + \cos(\alpha+\beta)]$：
   $$x(t) = \cos(2\pi f_A t) + \frac{m}{2}\cos\big(2\pi(f_A - f_P)t\big) + \frac{m}{2}\cos\big(2\pi(f_A + f_P)t\big)$$
   代入 $f_A = 80\text{ Hz}, f_P = 6\text{ Hz}$，信号精确由**三条离散谱线**构成：中心载波 **$80\text{ Hz}$（幅度 $1$）**、下边带 **$74\text{ Hz}$（幅度 $m/2$）** 与上边带 **$86\text{ Hz}$（幅度 $m/2$）**！时域包络之所以会以 $6\text{ Hz}$ 起伏，100% 靠的是上下两条边带与载波拍频干涉！
2. **窄带通 $[77, 83]\text{ Hz}$ 的毁灭性后果**：
   $74\text{ Hz}$ 下边带与 $86\text{ Hz}$ 上边带双双落在 $[77, 83]\text{ Hz}$ 阻带之外被彻底切零！滤波输出退化为纯未调制余弦波：
   $$x_{\text{high}}(t) = \cos(2\pi \cdot 80 t) \quad \Longrightarrow \quad z_{\text{high}}(t) = e^{j 2\pi \cdot 80 t} \quad \Longrightarrow \quad A_{\text{high}}(t) = |z_{\text{high}}(t)| \equiv \mathbf{1.0\text{（常数直线！）}}$$
   算出来的 PAC 调制指数恒等于 **$0$**（完全假阴性）！  
   **PAC 边带铁律（Aru et al., 2015）**：高频带通滤波器的总带宽必须严格大于**两倍最高低频调制频率**，即 **$\Delta f_A > 2 f_{P, \max}$**（本例至少覆盖 $[72, 88]\text{ Hz}$ 即 $\Delta f_A \ge 16\text{ Hz}$）！

---

### Q3.3 解析：【离散 FFT-Hilbert 奇偶对称性证明与奈奎斯特翻倍误差】
1. **实部严格还原 $x[n]$ 证明**：
   实序列逆 DFT 为 $x[n] = \frac{1}{N}\sum_{k=0}^{N-1} X[k] W_N^{kn}$（记 $W_N = e^{j2\pi/N}$）。利用 $X[N-k] = X^*[k]$ 及 $W_N^{(N-k)n} = W_N^{-kn} = (W_N^{kn})^*$，每一对共轭对称频点 $(k, N-k)$ 满足：
   $$X[k]W_N^{kn} + X[N-k]W_N^{(N-k)n} = X[k]W_N^{kn} + \big(X[k]W_N^{kn}\big)^* = 2\,\text{Re}\big\{X[k]W_N^{kn}\big\}$$
   而在构造 $Z[k] = h[k] X[k]$ 时，把负频 $X[N-k]$ 置 $0$、正频 $X[k]$ 乘 $2$，得到 $2 X[k] W_N^{kn}$，取其实部恰好仍是 $\text{Re}\{2 X[k] W_N^{kn}\} = 2\,\text{Re}\{X[k]W_N^{kn}\}$！至于直流 $k=0$（$X[0] \in \mathbb{R}$，$W_N^0=1$）和偶数 $N$ 独有的自共轭奈奎斯特频点 $k=N/2$（$X[N/2] = \sum x[n](-1)^n \in \mathbb{R}$，$W_N^{(N/2)n} = (-1)^n \in \mathbb{R}$，没有与之配对的负频伙伴！），保持乘子 $h=1$ 即可使其在实部中不增不减地精确保留。因此对任意奇偶 $N$，恒有 $\text{Re}\{z[n]\} \equiv x[n]$。
2. **误设 $h[N/2] = 2$ 的后果**：奈奎斯特实分量被多加了一倍，导致还原实部出现交错高频波纹误差：$\text{Re}\{z_{\text{bug}}[n]\} = x[n] + \frac{1}{N} X[N/2] (-1)^n$！

---

## Day 4 习题组解析

### Q4.1 解析：【基线窗被涂抹抬高制造虚假 ERD 算账】
1. **表观百分比与分贝计算**（真实信号恒为 $P = 10\,\mu\text{V}^2$，受污染基线 $B = 16\,\mu\text{V}^2$）：
   $$\text{ERD}_{\%} = \frac{10 - 16}{16} \times 100\% = \mathbf{-37.50\%}$$
   $$\text{ERD}_{\text{dB}} = 10 \log_{10}\left(\frac{10}{16}\right) = \mathbf{-2.04\text{ dB}}$$
   大脑明明一丝一毫都没动，仅仅因为基线分母被刺激瞬间的能量反向涂抹抬高了 $60\%$，后面整整一秒钟平地凭空冒出了 $-37.5\%$ 的“显著持续去同步”！
2. **两条防污染硬规范**：
   - **规范一（基线右端点后退安全缓冲）**：绝不可将时频基线右端点贴死在 `0.0 s`！必须左移至少 $1.5 \sim 2\sigma_t(f_{\min})$（例如取 **`[-0.50, -0.20] s`** 或 **`[-0.60, -0.15] s`**）。
   - **规范二（先扣除锁相 ERP 计算纯 Induced Power / IV）**：在求时频功率前先从单试次中减去跨试次平均波形 `epochs_ind = epochs - epochs.mean(axis=0)`，直接拔除 $t=0\text{ s}$ 锁相大振幅视觉诱发瞬态这个污染源！

---

### Q4.2 解析：【无偏成对相位一致性 PPC 闭合公式与零期望证明】
1. **$O(K)$ 闭合恒等式证明**：
   由定义 $\text{ITPC}^2 = \left|\frac{1}{K}\sum_{k=1}^K e^{j\phi_k}\right|^2 = \frac{1}{K^2} \sum_{i=1}^K \sum_{j=1}^K e^{j(\phi_i - \phi_j)}$。将双重求和拆为对角线项（$i = j$，共 $K$ 项，每项 $e^{j0} = 1$）与非对角对称配对项（$i \neq j$，利用 $e^{j\Delta} + e^{-j\Delta} = 2\cos\Delta$）：
   $$K^2 \cdot \text{ITPC}^2 = K + 2 \sum_{i=1}^{K-1} \sum_{j=i+1}^K \cos(\phi_i - \phi_j)$$
   移项两边同除以 $K(K - 1)$：
   $$\frac{2}{K(K - 1)} \sum_{i=1}^{K-1} \sum_{j=i+1}^K \cos(\phi_i - \phi_j) = \frac{K^2 \cdot \text{ITPC}^2 - K}{K(K - 1)} = \mathbf{\frac{K \cdot \text{ITPC}^2 - 1}{K - 1}} \equiv \text{PPC} \qquad \blacksquare$$
2. **独立均匀相位下严格零偏证明**：
   对任意 $i \neq j$，$\phi_i$ 与 $\phi_j$ 相互独立且服从 $\mathcal{U}[0, 2\pi)$，利用和差化积与独立随机变量乘积期望分解：
   $$\mathbb{E}[\cos(\phi_i - \phi_j)] = \mathbb{E}[\cos\phi_i]\mathbb{E}[\cos\phi_j] + \mathbb{E}[\sin\phi_i]\mathbb{E}[\sin\phi_j] = 0\cdot 0 + 0\cdot 0 = 0$$
   对全部 $\frac{K(K-1)}{2}$ 对零期望项取线性平均，对任意 $K \ge 2$ 恒有 **$\mathbb{E}[\text{PPC}] \equiv 0$**！

---

### Q4.3 解析：【早期锁相 ERP 掩盖效应与复小波勾股方差分解】
1. **生理机制诊断**：`[0.10, 0.35] s` 的高功率伴随高达 `0.78` 的强锁相 ITPC，说明它**根本不是自发感觉运动 $\mu$ 节律同步增强（真 ERS 的 ITPC 应接近随机水平 $\sim 0.1$）**，而是视觉提示箭头诱发的跨通道容积传导锁相视觉/注意 ERP（N1/P2/P3 复合慢波）在 $8\text{–}12\text{ Hz}$ 产生的频谱能量叠加，掩盖了刚起步的早期 $\mu$-ERD！
2. **三行 `NumPy` 精确分解与恒等证明**：
   ```python
   total_power        = np.mean(np.abs(W) ** 2, axis=0)                  # (F, T)
   evoked_power       = np.abs(np.mean(W, axis=0)) ** 2                  # (F, T)
   pure_induced_power = np.mean(np.abs(W - np.mean(W, axis=0, keepdims=True)) ** 2, axis=0)
   ```
   **代数恒等证明**：记复均值 $\bar{W} = \frac{1}{K}\sum_{k=1}^K W_k$，展开右侧诱导项：
   $$\frac{1}{K}\sum_{k=1}^K |W_k - \bar{W}|^2 = \frac{1}{K}\sum_{k=1}^K (W_k - \bar{W})(W_k^* - \bar{W}^*) = \frac{1}{K}\sum_{k=1}^K |W_k|^2 - \bar{W}\underbrace{\left(\frac{1}{K}\sum W_k^*\right)}_{\bar{W}^*} - \bar{W}^*\underbrace{\left(\frac{1}{K}\sum W_k\right)}_{\bar{W}} + |\bar{W}|^2 = \frac{1}{K}\sum_{k=1}^K |W_k|^2 - |\bar{W}|^2$$
   移项即得 $\text{Total Power} \equiv \text{Evoked Power} + \text{Pure Induced Power}$！（注：由于小波变换是线性算子，在复域减去 $\bar{W}$ 与在时域先减去平均 ERP 再做小波变换结果 **100% 比特级等价**！）

---

## Day 5 习题组解析

### Q5.1 解析：【在线空间净化矩阵 $P_{\text{clean}} = I - A_{\text{art}}W_{\text{art}}$ 代数谱分析】
1. **幂等性 $P_{\text{clean}}^2 = P_{\text{clean}}$ 证明**：
   由 $W A = I_C$ 知，$W_{\text{art}} A_{\text{art}} = I_m$。直接展开平方：
   $$P_{\text{clean}}^2 = (I_C - A_{\text{art}}W_{\text{art}})(I_C - A_{\text{art}}W_{\text{art}}) = I_C - 2 A_{\text{art}}W_{\text{art}} + A_{\text{art}}\underbrace{(W_{\text{art}}A_{\text{art}})}_{I_m}W_{\text{art}} = I_C - A_{\text{art}}W_{\text{art}} = P_{\text{clean}} \qquad \blacksquare$$
2. **斜投影（Oblique Projection）本质与优越性**：
   $P_{\text{clean}}^\top = I_C - W_{\text{art}}^\top A_{\text{art}}^\top$。一般而言，混叠矩阵 $A$ 的各列（真实眼电头皮导联场 $\mathbf{a}_{\text{EOG}}$ 与前额皮层脑源导联场 $\mathbf{a}_{\text{Fz}}$）在传感器欧氏空间中**并不正交（$A^\top A \neq I_C$）**，因此 $P_{\text{clean}}^\top \neq P_{\text{clean}}$，它是一个**沿着伪迹空间 $\text{span}(A_{\text{art}})$ 平行投向脑源空间 $\text{span}(A_{\text{brain}})$ 的斜投影算子**！  
   - 若强行使用正交投影（如 SSP：$P_{\text{SSP}} = I - U_{\text{art}}U_{\text{art}}^\top$），会把前额脑源在 $\mathbf{a}_{\text{EOG}}$ 方向上的非正交投影分量一刀误砍掉；
   - 而斜投影满足 $P_{\text{clean}} A_{\text{art}} = A_{\text{art}} - A_{\text{art}} I_m = \mathbf{0}$（伪迹 100% 归零），同时 $P_{\text{clean}} A_{\text{brain}} = A_{\text{brain}} - A_{\text{art}}\underbrace{(W_{\text{art}}A_{\text{brain}})}_{\mathbf{0}} = \mathbf{A_{\text{brain}}}$（**所有真实脑源拓扑零衰减完好保留！**）。
3. **净化后协方差秩上限**：
   因 $P_{\text{clean}} = A W - A_{\text{art}} W_{\text{art}} = A_{\text{brain}} W_{\text{brain}}$，其中 $A_{\text{brain}} \in \mathbb{R}^{C \times (C-m)}$，$W_{\text{brain}} \in \mathbb{R}^{(C-m) \times C}$，故 $\text{rank}(P_{\text{clean}}) = C - m$，从而 $\Sigma_{\text{clean}} = P_{\text{clean}} \Sigma_x P_{\text{clean}}^\top$ 的秩至多为 **$C - m$**（其左零空间由 $W_{\text{art}}$ 的 $m$ 个行向量张成）。

---

### Q5.2 解析：【CAR 重参考后满维白化数值爆炸诊断】
1. **故障根因**：对 32 通道数据执行 CAR 后，所有通道之和恒等于零（$\mathbf{1}_{32}^\top X_{\text{car}} = \mathbf{0}$），协方差矩阵 $\Sigma_{\text{car}}$ 严格秩亏，仅剩 $31$ 个正特征值，最小特征值理论上为 $\lambda_{32} = 0$，在浮点舍入误差下表现为 $\lambda_{32} \approx 10^{-16}$（甚至微小负数）。若强行设 `n_components=32`，白化步乘以 $\lambda_{32}^{-1/2} \approx 10^{+8}$，会把双精度舍入噪声**暴力放大一亿倍**注入白化空间，彻底搅碎 FastICA 牛顿迭代！
2. **标准工程修复准则**：PCA 白化保留的最大主成分数必须严格不超过观测数据的**真实有效秩（Effective Rank）**：
   $$n_{\text{components}} \le C - 1_{\text{CAR}} - b_{\text{interpolated}}$$
   若 32 导数据做了 CAR（$-1$）且球面样条插值修复了 $b = 2$ 个坏导（插值通道是其余好通道的线性组合，不增加矩阵秩，再 $-2$！），则有效秩仅为 $32 - 1 - 2 = \mathbf{29}$，必须设置 `n_components <= 29`（MNE 内部自动通过特征值谱跳变检测有效秩截断）。

---

### Q5.3 解析：【RLS 遗忘因子过小导致真实脑电自毁机理与门控保护】
1. **等效记忆长度与时间窗计算**（无穷等比级数求和 $\sum_{k=0}^\infty \lambda^k = \frac{1}{1-\lambda}$）：
   - 当 $\lambda_1 = 0.998$ 时：$N_{\text{eff}} = \frac{1}{0.002} = \mathbf{500\text{ 个样本}}$，$T_{\text{eff}} = \frac{500}{250\text{ Hz}} = \mathbf{2.000\text{ s}}$（跨越 20 个 $10\text{ Hz}$ 周期，统计相关性充分平滑抵消）。
   - 当 $\lambda_2 = 0.850$ 时：$N_{\text{eff}} = \frac{1}{0.15} = \mathbf{6.7\text{ 个样本}}$，$T_{\text{eff}} = \frac{6.67}{250\text{ Hz}} = \mathbf{0.027\text{ s}\;(26.7\text{ ms})}$！
2. **“信号自毁（Signal Cancellation）”物理机制**：
   在わずか $26.7\text{ ms}$ 的极窄短窗内（仅四分之一个 $10\text{ Hz}$ 周期！），前额参考通道 $r[n]$ 中混入的微弱背景脑电或热噪声与主通道 `C3` 的 $10\text{ Hz}$ $\mu$ 波在局部瞬时碰巧同相或反相（短样本伪相关极高！）；超快适应的 RLS 权重 $w[n]$ 会立刻以 $10\text{ Hz}$ 速率疯狂摆动去拟合抵消主通道信号本身，把宝贵的皮层 $\mu$ 波当成误差抹平！  
   **工程门控绝招（Blink-Gated Adaptation，见 Q7.3 代码实现）**：仅当检测到 $|r[n]| > 60\,\mu\text{V}$（确凿无疑的大信噪比眨眼时刻）时才开启权重更新（且此时因眼电信噪比极高，可将门内活跃遗忘因子调快至 $\lambda_{\text{active}} \approx 0.96$ 实现“眨一次眼即锁定新阻抗”），而在无眨眼期冻结权重 $w$ 恒定输出！

---

## Day 6 习题组解析

### Q6.1 解析：【MNE-Python 源空间时频算力与内存压缩精算】
1. **RAM 内存账本**：
   - 全量实例化四维 `complex128` 数组：$100 \times 20,484 \times 30 \times 1024 \times 16\text{ B} = 1,006,829,568,000\text{ Bytes} \approx \mathbf{1006.83\text{ GB}}\;(\approx \mathbf{1.01\text{ TB}})$！任何单台科研工作站都会立即 `MemoryError` 崩溃！
   - 采用逐试次流式生成器（且单频带平均 $F'=1$）：$1 \times 20,484 \times 1 \times 1024 \times 16\text{ B} = \mathbf{335.61\text{ MB}}$，内存需求暴降 **$3,000$ 倍**！
2. **FFT 次数压缩比**：
   每个通道/源顶点需做 1 次正向 FFT + $F=30$ 次逆向 IFFT（共 31 次 1D FFT）。先做传感器时频变换再左乘 $K$ 相比先投射到源空间，FFT 调用总次数减少倍数为：
   $$\frac{V}{C} = \frac{20,484}{366} = \mathbf{55.97\text{ 倍}}$$
3. **模平方不可与矩阵乘法交换反例证明**：
   复数模平方 $|\cdot|^2$ 是**二次非线性运算**！取最简 2 传感器反例：$K = [1, 1]$，$W_{\text{sens}} = [1, -1]^\top$。
   - 真实源功率：$|K W_{\text{sens}}|^2 = |1 + (-1)|^2 = \mathbf{0}$；
   - 错误偷懒算法：$(K \odot K) |W_{\text{sens}}|^2 = [1, 1] [1, 1]^\top = \mathbf{2 \neq 0}$！（漏掉了所有传感器之间的交叉互谱干涉项 $2\,\text{Re}\{K_{v,i} K_{v,j} W_i W_j^*\}$！注：若只需源功率，正确高效做法是在传感器空间先算 $C \times C$ 互谱密度矩阵 $C_{\text{CSD}} = W_{\text{sens}} W_{\text{sens}}^H$，再算二次型 $\text{diag}(K C_{\text{CSD}} K^\top)$！）

---

### Q6.2 解析：【MVPA 三重数据泄露审计与修复方案】
1. **漏洞一（全量 ICA 空间泄露）**：`ICA.fit(epochs)` 在训练+测试全集上联合估计解混矩阵 $W$，测试集空间协方差结构已提前泄露给预处理器。
2. **漏洞二（灾难性的 $95\%$ 重叠滑窗随机打乱泄露 —— 头号学术假高分元凶！）**：每隔 $50\text{ ms}$ 切取 $1000\text{ ms}$ 窗口，导致第 $t$ 个样本与第 $t+1$ 个样本有 **$950\text{ ms}$（$95\%$ 的采样点！）完全是同一段波形**！随后用 `ShuffleSplit` 随机打散，几乎每个测试窗口的左右邻居（重合 $95\%$）都躺在了训练集里，SVM 只需死记硬背局部噪声即可拿 $99\%$ 虚假准确率！
3. **漏洞三（全局 Z-score 均值方差泄露）**：在交叉验证循环外对全集做 `(X - X.mean()) / X.std()`。
- **彻底修复方案**：① 按**连续时间块或独立原始 Trial 分组切分**（使用 `Chronological Split` 或 `GroupKFold(groups=trial_id)`，严禁同一 Trial 的重叠子窗跨训练/测试集出现！）；② 将 `ICA / SpatialFilter` 与 `StandardScaler` 全部装入 `sklearn.pipeline.Pipeline`，确保仅在每折 `train` 子集上调用 `.fit()`，在 `test` 子集上只调 `.transform()`！

---

### Q6.3 解析：【90 秒新用户个体化频带校准与“BCI 盲”自动筛查协议】
1. **时间分段指令（共 90 秒）**：
   - `0–30 s`（睁眼自然注视 + 按提示眨眼 5 次）：同时用于拟合零延迟眼电去除投影与睁眼基线谱；
   - `30–60 s`（闭眼全身放松静息）：最大化激发枕叶/中央后部基础节律上限；
   - `60–90 s`（交替 3 次“5 秒抓握想象 + 5 秒休息”微测试）：检验对侧 `C3/C4` 调制响应度。
2. **$1/f^\chi$ 扣除与个体化 $\mu$ 峰 $f_\mu^*$ 定位算法（类 FOOOF / SpecParam 简化算法）**：
   - 在 `C3/C4` 局部拉普拉斯导联（如 `C3 - mean(FC3, CP3, C1, C5)` 提升空间信噪比）上用 **Welch（$2\text{ s}$ Hann 窗，$50\%$ 重叠）** 计算对数功率谱 $L(f) = 10\log_{10} S(f)$；
   - 利用 $[2, 4]\text{ Hz}$ 与 $[32, 40]\text{ Hz}$ 无谐振锚点区在线性对数坐标 $( \log_{10} f, L(f) )$ 上做鲁棒线性回归拟合 $1/f^\chi$ 粉红噪声底线 $\hat{L}_{\text{bg}}(f) = b - 10\chi \log_{10} f$；
   - 计算去趋势白化突出谱 $\Delta L(f) = L(f) - \hat{L}_{\text{bg}}(f)$，在宽搜寻窗 **$[6.0, 14.0]\text{ Hz}$**（覆盖老年/卒中慢化频段！）内定位最高局部峰 $f_\mu^* = \arg\max_{f \in [6, 14]} \Delta L(f)$ 及峰突出度 $\text{SNR}_\mu = \Delta L(f_\mu^*)$。
3. **自适应特征路由策略**：
   - **情况 A（$\text{SNR}_\mu \ge 3.0\text{ dB}$ 显著峰型用户）**：动态设定个体化主 $\mu$ 滤波器通带为 **$[f_\mu^* - 2.0\text{ Hz}, f_\mu^* + 2.0\text{ Hz}]$** + 谐波 $\beta$ 带 $[2 f_\mu^* - 3\text{ Hz}, 2 f_\mu^* + 5\text{ Hz}]$；
   - **情况 B（$\text{SNR}_\mu < 3.0\text{ dB}$ 平坦“地板效应”用户）**：提前预警纯 $\mu$-ERD 可能欠佳，解码器自动切换至**多子带滤波器组（FBCSP 覆盖 $6\text{–}32\text{ Hz}$ 全带捕捉纯 $\beta$ 反跳 ERS）+ 运动相关皮层慢电位（MRCP，$0.1\text{–}3\text{ Hz}$ 时域相位特征）融合模式**！

---

## Day 7 习题组参考源码（纯 NumPy 零依赖 · 已通过单测校验）

```python
import numpy as np


# =============================================================================
# Q7.1: Slepian DPSS Multitaper PSD Estimator (Satisfying Parseval's Theorem)
# =============================================================================
def multitaper_psd(x: np.ndarray, fs_hz: float, nw: float = 3.0, k_max: int = None):
    x0 = np.asarray(x, dtype=np.float64) - np.mean(x)
    n = x0.shape[0]
    if k_max is None:
        k_max = max(1, int(np.floor(2.0 * nw)) - 1)

    w_norm = nw / float(n)
    idx = np.arange(n, dtype=np.float64)
    diag = (((n - 1.0 - 2.0 * idx) / 2.0) ** 2) * np.cos(2.0 * np.pi * w_norm)
    off = (np.arange(1, n, dtype=np.float64) * (n - np.arange(1, n, dtype=np.float64))) / 2.0
    tri = np.diag(diag) + np.diag(off, k=1) + np.diag(off, k=-1)

    _, vecs = np.linalg.eigh(tri)
    tapers = vecs[:, ::-1][:, :k_max].T  # (K, N), unit L2-norm orthogonal rows

    freqs = np.fft.rfftfreq(n, d=1.0 / fs_hz)
    xf = np.fft.rfft(tapers * x0[None, :], axis=1)
    psd = np.mean(np.abs(xf) ** 2, axis=0) / fs_hz
    if n % 2 == 0:
        psd[1:-1] *= 2.0
    else:
        psd[1:] *= 2.0
    return freqs, psd


# =============================================================================
# Q7.2: Batch Complex Morlet ERD/ERS (Total vs Pure Induced dB) + Unbiased PPC + COI
# =============================================================================
def morlet_erd_and_ppc(epochs, t_sec, fs_hz, freqs_hz, n_cycles, baseline_window):
    k_trials, n_times = epochs.shape
    freqs_hz = np.asarray(freqs_hz, dtype=np.float64)
    n_cycles = np.asarray(n_cycles, dtype=np.float64)
    sigma_t_vec = n_cycles / (2.0 * np.pi * freqs_hz)

    half_wav = max(int(np.ceil(3.5 * np.max(sigma_t_vec) * fs_hz)), 16)
    t_wav = np.arange(-half_wav, half_wav + 1, dtype=np.float64) / fs_hz
    n_conv = n_times + t_wav.size - 1
    n_fft = 1 << (n_conv - 1).bit_length()

    x_fft = np.fft.fft(epochs, n=n_fft, axis=1)
    w_complex = np.zeros((k_trials, freqs_hz.size, n_times), dtype=np.complex128)

    for fi, (f, st) in enumerate(zip(freqs_hz, sigma_t_vec)):
        wav = np.exp(-0.5 * (t_wav / st) ** 2) * np.exp(1j * 2.0 * np.pi * f * t_wav)
        wf = np.fft.fft(wav, n=n_fft)
        wf /= np.max(np.abs(wf))
        conv = np.fft.ifft(x_fft * wf[None, :], axis=1)[:, :n_conv]
        w_complex[:, fi, :] = conv[:, half_wav:half_wav + n_times]

    bl_mask = (t_sec >= baseline_window[0]) & (t_sec <= baseline_window[1])

    tot_pow = np.mean(np.abs(w_complex) ** 2, axis=0)
    bl_tot = np.mean(tot_pow[:, bl_mask], axis=1, keepdims=True)
    erd_db = 10.0 * np.log10(tot_pow / np.maximum(bl_tot, 1e-18))

    w_mean = np.mean(w_complex, axis=0, keepdims=True)
    ind_pow = np.mean(np.abs(w_complex - w_mean) ** 2, axis=0)
    bl_ind = np.mean(ind_pow[:, bl_mask], axis=1, keepdims=True)
    pure_induced_db = 10.0 * np.log10(ind_pow / np.maximum(bl_ind, 1e-18))

    phasors = w_complex / np.maximum(np.abs(w_complex), 1e-15)
    itpc2 = np.abs(np.mean(phasors, axis=0)) ** 2
    ppc = (k_trials * itpc2 - 1.0) / float(k_trials - 1)

    coi_margin = 3.0 * sigma_t_vec[:, None]
    coi_valid_mask = (t_sec[None, :] >= (t_sec[0] + coi_margin)) & (
        t_sec[None, :] <= (t_sec[-1] - coi_margin)
    )
    return erd_db, pure_induced_db, ppc, coi_valid_mask


# =============================================================================
# Q7.3: Streaming Blink-Gated Multi-Channel RLS Adaptive Canceller
# =============================================================================
class OnlineBlinkGatedRLS:
    """
    Updates coupling weights ONLY during high-SNR blink intervals (|r[n]| > gate_threshold_uv)
    with fast active forgetting factor (e.g., 0.96 -> ~25 active blink samples = 1 single blink!),
    while keeping weights frozen during quiet periods to prevent EEG signal cancellation.
    """
    def __init__(
        self,
        n_eeg_channels: int,
        forgetting_factor: float = 0.96,
        gate_threshold_uv: float = 60.0,
    ):
        self.c = n_eeg_channels
        self.lam = forgetting_factor
        self.thresh = gate_threshold_uv
        self.w = np.zeros(n_eeg_channels, dtype=np.float64)
        self.p_inv = 100.0

    def process_chunk(self, eeg_chunk: np.ndarray, eog_ref_chunk: np.ndarray) -> np.ndarray:
        out = np.empty_like(eeg_chunk, dtype=np.float64)
        for n in range(eeg_chunk.shape[1]):
            r = float(eog_ref_chunk[n])
            d = eeg_chunk[:, n]
            err = d - self.w * r
            out[:, n] = err
            if abs(r) > self.thresh:
                k_gain = (self.p_inv * r) / (self.lam + r * self.p_inv * r)
                self.w = self.w + k_gain * err
                self.p_inv = (self.p_inv - k_gain * r * self.p_inv) / self.lam
        return out
```
