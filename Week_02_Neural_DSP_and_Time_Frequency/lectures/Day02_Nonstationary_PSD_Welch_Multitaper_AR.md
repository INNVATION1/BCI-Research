# 第 2 周 · Day 2 讲义：非平稳神经信号功率谱密度（PSD）估计——Welch、Slepian 多锥度与 Burg 自回归模型

> **预计学习时间**：2.0 小时（讲义精读 90 分钟 + 当日课后题 30 分钟）  
> **前置基础**：离散傅里叶变换（DFT/FFT）、帕塞瓦尔能量守恒定理（Parseval's Theorem）、随机过程平稳性与自相关函数  
> **核心学术参考**：Welch (1967), *IEEE Trans. Audio Electroacoustics*; Thomson (1982), *Proc. IEEE* (Multitaper); Burg (1975); McFarland & Wolpaw (2008), *Journal of Neural Engineering* (AR vs. FFT in SMR BCI); Prerau et al. (2017), *Physiology* (Sleep EEG Multitaper Tutorial).

---

## 一、第一课就颠覆直觉：为什么对一段脑电直接做 `|FFT|^2`（周期图）是统计不一致的？

几乎所有初学信号处理的软件工程师在提取脑电频带功率（如枕叶 Alpha $8\text{–}13\text{ Hz}$ 或运动皮层 Beta $13\text{–}30\text{ Hz}$）时，第一反应都是写下这行代码：
`psd = (2.0 / (Fs * N)) * np.abs(np.fft.rfft(x)) ** 2` —— 即经典的**舒斯特周期图（Schuster Periodogram）**。

人们凭直觉认为：“我在大数定律里学过，样本量 $N$ 越大，统计估计越准；如果我把采集点数从 $N = 250$（$1\text{ s}$）增加 16 倍到 $N = 4000$（$16\text{ s}$），算出来的功率谱曲线肯定会变得极其平滑、方差趋近于 0 吧？”

**大错特错！周期图是一个非一致估计量（Inconsistent Estimator）：当 $N \to \infty$ 时，单点周期图的方差根本不会衰减到 0，它的标准差永远等于真实功率谱密度本身（相对误差恒为 $100\%$）！**

### 严格数学证明（面试白板加分王牌）
设 $x[n] \sim \mathcal{N}(0, \sigma^2)$ 为零均值独立同分布高斯白噪声，其真实双边功率谱密度为常数 $S_{xx}(f) = \frac{\sigma^2}{F_s}$。考虑长度为 $N$ 的离散傅里叶变换（在非零且非奈奎斯特内部频点 $k \in \{1, \dots, N/2-1\}$ 处）：

$$X[k] = \sum_{n=0}^{N-1} x[n] e^{-j \frac{2\pi k n}{N}} = A_k - j B_k$$

其中实部 $A_k = \sum_{n=0}^{N-1} x[n]\cos\left(\frac{2\pi k n}{N}\right)$，虚部 $B_k = \sum_{n=0}^{N-1} x[n]\sin\left(\frac{2\pi k n}{N}\right)$。利用三角函数在整周期网格上的精确正交归一恒等式 $\sum_{n=0}^{N-1}\cos^2\left(\frac{2\pi k n}{N}\right) = \frac{N}{2}$、$\sum_{n=0}^{N-1}\sin^2\left(\frac{2\pi k n}{N}\right) = \frac{N}{2}$ 以及 $\sum_{n=0}^{N-1}\cos(\cdot)\sin(\cdot) = 0$，立即得到：
1. $A_k$ 与 $B_k$ 是零均值联合高斯随机变量，且互不相关（因而相互独立）；
2. 它们的方差均为 $\text{Var}(A_k) = \text{Var}(B_k) = \frac{N}{2}\sigma^2$。

现在写出周期图估计量 $\hat{S}_{\text{per}}[k] = \frac{1}{N F_s}|X[k]|^2 = \frac{1}{N F_s}(A_k^2 + B_k^2)$，令标准正态变量 $Z_1 = \frac{A_k}{\sqrt{N/2}\sigma}, Z_2 = \frac{B_k}{\sqrt{N/2}\sigma} \stackrel{\text{i.i.d.}}{\sim} \mathcal{N}(0, 1)$，则：

$$\hat{S}_{\text{per}}[k] = \frac{1}{N F_s} \cdot \frac{N \sigma^2}{2} (Z_1^2 + Z_2^2) = \frac{\sigma^2}{2 F_s} \underbrace{(Z_1^2 + Z_2^2)}_{\sim \chi^2(2)} = \frac{S_{xx}(f_k)}{2} \chi^2(2)$$

自由度为 $2$ 的卡方分布 $\chi^2(2)$ 满足 $\mathbb{E}[\chi^2(2)] = 2$ 且 $\text{Var}(\chi^2(2)) = 2 \times 2 = 4$！代入即得惊人结论：

$$\mathbb{E}\big[\hat{S}_{\text{per}}[k]\big] = S_{xx}(f_k), \qquad \mathbf{\text{Var}\big(\hat{S}_{\text{per}}[k]\big) = S_{xx}^2(f_k) \quad (\text{与 } N \text{ 完全无关！})}$$

- **直观物理揭秘**：为什么样本数 $N$ 增加 16 倍，每个频点的方差却一丝一毫都没降？因为当你把时间点数从 $250$ 增加到 $4000$ 时，FFT **把这 16 倍的新增自由度全部拿去加密频率网格了**（频点数也增加了 16 倍，$\Delta f = F_s / N$ 从 $1\text{ Hz}$ 细化到了 $0.0625\text{ Hz}$），**分摊到每一个独立频点上的有效自由度始终只有可怜的 $\nu = 2$（一个实部、一个虚部）**！
- **第二个致命缺陷——矩形窗频谱泄露（Spectral Leakage）**：有限长截取等价于乘以矩形窗，频域卷积了核函数 $|\text{ Dirichlet / sinc }|^2$，其第一旁瓣仅比主瓣低 **$-13.3\text{ dB}$** 且按 $1/f^2$ 缓慢衰减。由于真实脑电功率谱普遍遵循 **$1/f^\chi$（$\chi \approx 1\text{–}2$）粉红噪声幂律**（$1\text{ Hz}$ 慢波能量往往比 $40\text{ Hz}$ Gamma 高出 $20\text{–}30\text{ dB}$！），矩形窗的高旁瓣会把巨大的低频漂移和 $50\text{ Hz}$ 工频能量泄露涂抹到全频段，彻底淹没微弱的皮层节律！

---

## 二、非参数平滑路线一：Welch 加窗重叠分段平均法（1967）

既然单次 FFT 每个频点只有 $2$ 个自由度，最自然的降方差思路就是**“牺牲过剩的频率分辨率，换取统计自由度的倍增”**——这就是 **Welch 方法**（`scipy.signal.welch` / `mne.time_frequency.psd_array_welch`）：

1. **重叠分段（Overlapping Segmentation）**：将总长 $N$ 的信号切分为 $K$ 段长度为 $L$（$L < N$）、相邻重叠步长为 $D$（通常取 **$50\%$ 重叠**，即 $D = L/2$）的子窗口：$x_m[n] = x[n + mD], \; n=0,\dots,L-1$。
2. **加平滑锥窗（Window Tapering）与能量守恒归一化**：为什么必须重叠 $50\%$？因为每段乘上 **Hann 窗** $w[n] = \frac{1}{2}\left(1 - \cos\frac{2\pi n}{L-1}\right)$ 或 **Hamming 窗**抑制 $-13\text{ dB}$ 旁瓣泄露（Hann 窗第一旁瓣压低至 **$-31.5\text{ dB}$**，渐近按 $1/f^6$ 极速衰减！）时，每段两端接近 $0$ 的数据几乎被丢弃浪费了；**$50\%$ 重叠恰好把上一段两端被窗函数压扁的神经活动放在下一段的正中央救回来**！  
   第 $m$ 段的修正周期图（单边谱，$0 < k < L/2$）严格归一化为：
   $$\hat{S}_m[k] = \frac{2}{F_s \sum_{n=0}^{L-1} w^2[n]} \left| \sum_{n=0}^{L-1} w[n] \big(x_m[n] - \bar{x}_m\big) e^{-j \frac{2\pi k n}{L}} \right|^2$$
   *工程细节*：分母必须是窗函数平方和 $U = \sum_{n=0}^{L-1} w^2[n]$ 以补偿窗函数削弱的信号总功率（满足帕塞瓦尔定理 $\sum_k \hat{S}[k] \Delta f \approx \text{Var}(x)$）！
3. **跨段求均值**：$\hat{S}_{\text{Welch}}[k] = \frac{1}{K}\sum_{m=0}^{K-1} \hat{S}_m[k]$。在 $50\%$ 重叠 Hann 窗下，估计方差近似下降约 $\frac{9}{8K} \approx \frac{1}{K}$ 倍！

### Welch 在实时闭环 BCI 中的“短窗死穴”
Welch 在分析数秒至数分钟的静息态脑电（如睡眠分期每帧 $30\text{ s}$）时无懈可击。但在**高速在线控制 BCI** 中，为了保证光标每 $50\text{ ms}$ 丝滑更新且响应延迟低，特征时间窗往往只有 **$T_{\text{win}} = 0.50\text{ s}$**！  
如果在 $0.50\text{ s}$ 内硬切 3 个 $50\%$ 重叠的 $0.25\text{ s}$ Hann 子窗：
- 瑞利频率栅格间距变为 $\frac{1}{0.25\text{ s}} = 4.0\text{ Hz}$，且 Hann 窗主瓣宽度是矩形窗的 2 倍（主瓣零点全宽达 $\frac{4}{0.25\text{ s}} = 16\text{ Hz}$，$-3\text{ dB}$ 半高宽约 $5.8\text{ Hz}$）！
- 正如我们在 Day 7 代码实验 2B 中实测验证的那样：面对相距 $2.5\text{ Hz}$ 的 $10.0\text{ Hz}$ $\mu$ 节律与 $12.5\text{ Hz}$ 低 $\beta$ 节律，Welch 在 $0.5\text{ s}$ 窗上的**单试次双峰分辨成功率为 $0\%$（两峰彻底融合成一个单鼓包，峰谷对比度 $-0.42\text{ dB}$）**！

---

## 三、非参数平滑路线二：Slepian 多锥度谱估计（DPSS Multitaper, Thomson 1982）

MNE-Python 在计算短固定时长试次（如 $1.0\text{–}2.0\text{ s}$ 运动或认知 Epoch）功率谱与相干性时，默认推荐的并非 Welch，而是现代非参数谱估计的巅峰之作——**多锥度法（Multitaper Method, MTM）**。

### 1. 核心思想：不切碎时间窗，而在同一个全长窗口上施加 $K$ 组正交最优窗！
既然把窗口切短会损失整段长度 $N$，Thomson (1982) 提出：能否保持完整窗口长度 $N$ 不切分，直接寻找一组**彼此严格正交**的窗函数序列 $\{v_k[n]\}_{k=0}^{K-1}$（满足 $\sum_{n=0}^{N-1} v_j[n] v_k[n] = \delta_{jk}$），分别与整段数据 $x[n]$ 相乘做 FFT 得到 $K$ 个统计近似独立的特征谱（Eigenspectra），再求平均？

### 2. Slepian 频谱能量集中度最大化问题与 $K = 2NW - 1$ 法则
什么样的正交窗序列泄露最小？David Slepian (1978) 提出了如下变分优化问题：在时间严格受限于 $[0, N-1]$ 的序列中，最大化落在目标半带宽 $[-W, +W]$（归一化频率 $0 < W < 0.5$，对应物理半带宽 $f_W = W \cdot F_s$）内的能量占比 $\lambda$：

$$\lambda_k = \frac{\int_{-W}^{W} |V_k(f)|^2 \, df}{\int_{-1/2}^{1/2} |V_k(f)|^2 \, df} \longrightarrow \max$$

该问题的精确解被称为 **离散长球序列（Discrete Prolate Spheroidal Sequences, DPSS，又称 Slepian Tapers）**！在算法实现上（见 Day 7 实验源码 `compute_dpss_tapers`），Slepian 证明该积分算子与一个**实对称三对角矩阵**精确可交换（对角元 $\left(\frac{N-1-2n}{2}\right)^2 \cos(2\pi W)$，次对角元 $\frac{n(N-n)}{2}$），仅需一次 `np.linalg.eigh` 即可在毫秒内求得机器精度特征向量！

其特征值 $\lambda_k \in (0, 1)$ 呈现出神奇的阶跃分布：**前 $2NW$ 个特征值几乎严格等于 $1$（能量 $99.9\%$ 锁在 $[-W, +W]$ 内零泄露！），从第 $2NW$ 个起瞬间断崖式跌落至 $0$！**（为防最后一个临界锥窗边缘泄露，工程标准取 **$K = \lfloor 2NW \rfloor - 1$** 个正交锥窗）：
- 记**时间-半带宽积（Time-Half-Bandwidth Product）**为 $NW = T_{\text{win}} \cdot f_W$（全分辨率盒宽为 $2 f_W$）：
  - 若时长 $T_{\text{win}} = 2.0\text{ s}$，希望频率平滑全带宽为 $2 f_W = 4.0\text{ Hz}$（即 $f_W = 2.0\text{ Hz}$），则 $NW = 2.0 \times 2.0 = 4$，可用正交锥窗数 $K = 2(4) - 1 = \mathbf{7\text{ 个}}$！
  - 这意味着在单次 $2\text{ s}$ 试次内，无需任何切段，方差直接降低 $7$ 倍（自由度达 $2K = 14$），且旁瓣泄露压制达到惊人的 $-60\text{ dB}$ 以下！
- **适用边界认知**：Multitaper 的本质是将 $[f - f_W, f + f_W]$ 区间内的能量均匀平滑成一个平顶矩形台（Flat-top Boxcar）。它**最擅长估计宽带振荡（如 $30\text{–}80\text{ Hz}$ Gamma、$70\text{–}150\text{ Hz}$ ECoG High-Gamma 或睡眠纺锤波总能量）**；但若窗口仅 $0.5\text{ s}$ 且要分辨间距小于 $2 f_W$ 的两个尖锐正弦峰，平顶宽度 $2 f_W$ 同样会把双峰熨平。那极短窗高分辨窄带峰值靠谁解决？请看第四节！

---

## 四、参数化路线：自回归模型 $\text{AR}(p)$ 与 Burg 最大熵谱（BCI2000 在线 SMR 核心引擎！）

为什么傅里叶族方法（周期图、Welch、Multitaper）在 $T_{\text{win}} = 0.25\text{–}0.50\text{ s}$ 超短实时窗下频率分辨率永远受限于瑞利极限 $\Delta f \ge \frac{1}{T_{\text{win}}}$？  
**根本原因在于 FFT 隐式假设窗口外的信号要么全部为零（加窗），要么以 $T_{\text{win}}$ 为周期生硬拼接！**

如果我们换用物理生成视角：大脑皮层-丘脑反馈环路本质上是由兴奋性/抑制性神经元集群构成的**阻尼谐振器（Damped Oscillators）**，由背景突触白噪声 $e[n] \sim \mathcal{WN}(0, \sigma_e^2)$ 持续激励一个 $p$ 阶全极点线性时不变滤波器产生脑电 $x[n]$：

$$x[n] = -\sum_{k=1}^{p} a_k x[n - k] + e[n] \quad \Longleftrightarrow \quad H_{\text{AR}}(z) = \frac{1}{1 + \sum_{k=1}^{p} a_k z^{-k}}$$

一旦从短短 $0.4\text{–}0.5\text{ s}$ 观测样本中拟合出 $p$ 个反馈系数 $\{a_1, \dots, a_p\}$ 与残差方差 $\hat{\sigma}_e^2$，该系统便自然解析延拓至无穷时间轴（不再假设窗外为零！），其在任意连续频率 $f \in [0, F_s/2]$ 上的单边功率谱密度具有闭合解析解：

$$\hat{S}_{\text{AR}}(f) = \frac{2 \hat{\sigma}_e^2 / F_s}{\left| 1 + \sum_{k=1}^{p} \hat{a}_k e^{-j 2\pi f k / F_s} \right|^2}$$

这就是 John Parker Burg (1967, 1975) 提出的**最大熵谱估计（Maximum Entropy Spectral Estimation, MEM）**——它在满足前 $p$ 阶观测自相关约束的所有可能随机过程中，使信号的香农熵率最大化（即对未观测的窗外延迟滞后不做任何人为归零假设），因此也是经典开源实时脑机框架 **BCI2000**（Schalk et al., 2004; McFarland & Wolpaw, 2008）在线感觉运动节律（SMR）光标控制的默认标准算法！

### 1. Yule-Walker 自相关法 vs. Burg 格型递推法（为什么极短窗必须选 Burg？）
- **Yule-Walker 法**：对 $x[n]$ 与 $x[m]$ 乘积求偏置样本自相关 $\hat{r}_{xx}[k] = \frac{1}{N}\sum_{n=0}^{N-1-k} x[n+k]x[n]$，组建对称 Toeplitz 方程 $R_p \mathbf{a} = -\mathbf{r}$ 并用 $O(p^2)$ **Levinson-Durbin 递推**求解。  
  *短窗缺陷*：计算样本自相关时隐式给窗口两端补了零（等价于先乘了三角 Bartlett 窗），在 $N = 50$ 个点的极短窗下依然引入严重的边缘偏差，导致谱峰变钝。
- **Burg 最大熵算法（无边缘补零 + 严格保证全极点稳定！）**：  
  Burg 完全绕开了有偏自相关估计，直接第 $m = 1, \dots, p$ 阶递推最小化窗口内部真实的**前向预测误差 $f_m[n]$ 与后向预测误差 $b_m[n]$ 的均方能量之和**：
  $$\mathcal{E}_m = \sum_{n=m}^{N-1} \left( |f_m[n]|^2 + |b_m[n]|^2 \right), \quad \text{其中 } \begin{cases} f_m[n] = f_{m-1}[n] + k_m b_{m-1}[n-1] \\ b_m[n] = b_{m-1}[n-1] + k_m f_{m-1}[n] \end{cases}$$
  令 $\frac{\partial \mathcal{E}_m}{\partial k_m} = 0$，求得第 $m$ 阶反射系数（Reflection Coefficient / PARCOR）：
  $$k_m = \frac{-2 \sum_{n=m}^{N-1} f_{m-1}[n] b_{m-1}[n-1]}{\sum_{n=m}^{N-1} \big(|f_{m-1}[n]|^2 + |b_{m-1}[n-1]|^2\big)}$$
  **优美的代数保证**：由柯西-施瓦茨不等式 $2|u^\top v| \le \|u\|^2 + \|v\|^2$，只要信号不全为常数，**严格满足 $|k_m| < 1$**，从而保证生成模型的所有极点 $100\%$ 严格落在单位圆内部（绝对稳定）！每阶方差按 $\hat{\sigma}_m^2 = \hat{\sigma}_{m-1}^2 (1 - k_m^2)$ 单调递减。

### 2. 决定成败的两大 AR 工程调参铁律（80% 复现失败者都栽在第 2 条！）

1. **模型阶数 $p$ 的选取（欠拟合模糊 vs. 过拟合谱峰分裂 Line Splitting）**：  
   一对共轭复极点只能刻画 $1$ 个谐振频率峰（加上拟合 $1/f$ 背景斜率所需的实极点）。若 $p$ 太小（如 $p=4$），双峰被迫合并成单峰；若 $p$ 太大（如 $N=50$ 时取 $p=35$），多余极点去拟合随机白噪声毛刺，会产生大量虚假尖刺（Spurious Peaks / Line Splitting）。常用信息准则为 **Akaike 信息准则 $\text{AIC}(p) = N \ln \hat{\sigma}_p^2 + 2p$** 或 **贝叶斯信息准则 $\text{BIC}(p) = N \ln \hat{\sigma}_p^2 + p \ln N$**。
2. **采样率 $F_s$ 与有效记忆时间跨度 $\tau_{\text{AR}} = p / F_s$ 的生死耦合（McFarland & Wolpaw 黄金准则！）**：  
   请务必在笔记本上用红笔圈出这条定律：**固定阶数 $p = 16$ 在 $F_s = 100\text{ Hz}$ 和 $F_s = 1000\text{ Hz}$ 下代表完全不同的物理模型！**
   - 在 $F_s = 100\text{ Hz}$（或 $128/160\text{ Hz}$）下，$p = 16$ 跨越了 $\tau_{\text{AR}} = \frac{16}{100} = \mathbf{160\text{ ms}}$ 的历史记忆，足以完整观察近两个周期的 $10\text{ Hz}$ $\mu$ 波并分辨 $2.5\text{ Hz}$ 频差（Day 7 实测：**$99\%$ 的单试次成功分离双峰，峰谷对比度高达 $+7.11\text{ dB}$！**）。
   - 如果你的硬件以 $F_s = 500\text{ Hz}$ 或 $1000\text{ Hz}$ 采样，你不做抗混叠降采样（Decimation）就直接套书上的 `order=16`，那么 $16$ 个抽头仅仅跨越了 **$32\text{ ms}$（或 $16\text{ ms}$）**——连半个 $10\text{ Hz}$ 周期都没走完，且绝大部分极点自由度被 $[50, 250]\text{ Hz}$ 的高频白噪声吃光！Day 7 实测显示，同一段 $0.5\text{ s}$ 物理信号在 $500\text{ Hz}$ 下直接跑 `Burg AR(16)`，**双峰检出率从 $99\%$ 暴跌至 $0\%$（峰谷对比度跌至 $-9.89\text{ dB}$）**！
   - **生产规范**：在线 SMR / EEG 使用 Burg AR 前，务必先抗混叠低通并降采样至 **$100\text{–}160\text{ Hz}$**，选取 **$p \in [16, 24]$**！

---

## 五、四大谱估计方法横向决策总表

| 谱估计方法 | 核心机制 | 频率分辨率极限 | 估计方差（平滑度） | 在线/离线典型首选场景 |
| :--- | :--- | :--- | :--- | :--- |
| **Periodogram** | 单窗矩形直接 $|\text{FFT}|^2$ | 最高（$\sim 1/T$），但 $-13\text{ dB}$ 旁瓣泄露极重 | **极差**（$\text{Std} \approx \text{Mean}$，不随 $N$ 收敛） | 仅用于受控严格整周期锁频稳态正弦测试，严禁直接用于宽带脑电 |
| **Welch** | 切分 $K$ 个重叠 Hann/Hamming 子窗求平均 | 较低（受限于子窗长度 $L/F_s$ 的 2 倍主瓣展宽） | **极佳**（方差按 $\propto 1/K$ 下降） | 长时程静息态 EEG（$\ge 4\text{–}30\text{ s}$）、睡眠分期、通道阻抗噪声巡检 |
| **DPSS Multitaper** | 全长窗乘 $K=2NW-1$ 个正交 Slepian 窗求平均 | 可控平顶盒宽 $2f_W$，旁瓣泄露全领域最低 | **佳**（单试次内方差降为 $1/K$） | $1\text{–}3\text{ s}$ 固定认知试次宽带高频能量（Gamma / High-Gamma）与源空间相干性（MNE 默认） |
| **Burg AR($p$)** | 全极点生成模型最小化前后向预测残差 | **超瑞利极限高分辨**（窗外最大熵自然延拓） | 中等（随阶数 $p/N$ 增大方差上升，忌评估绝对线性幅值） | **$0.25\text{–}0.50\text{ s}$ 超短滑动窗实时闭环 SMR 光标控制**（需先降采样至 $100\text{–}160\text{ Hz}$） |

> 💡 **求职项目灵感火花（Portfolio Spark）**：构建一个 **「0.4 秒极速脑控贪吃蛇 / 乒乓球（Ultra-Short-Window Burg-SMR Pong）」** 对比竞技台——界面左半屏用传统 Welch 估计 `C3/C4` $\mu$ 节律，右半屏用降采样 $125\text{ Hz}$ + `Burg AR(16)` 最大熵谱驱动同一个光标，实时记录两组特征的信噪比响应延迟差与 Fitts 定律目标捕获速率。面试 BCI 系统/算法岗时，直接向面试官展示你复现并改进了 BCI2000 经典内核！

---

## 六、Day 2 核心小结与课后练习指引

- **今日核心公式与结论**：
  1. 高斯白噪声周期图服从 $\frac{S(f)}{2}\chi^2(2)$，方差恒等于 $S^2(f)$，不随 $N$ 收敛。
  2. Welch 以牺牲子窗频率分辨率换取跨段平均降方差；DPSS Multitaper 在全长窗上用 $K = 2NW - 1$ 个正交锥窗实现零边缘浪费与极低旁瓣泄露。
  3. Burg $\text{AR}(p)$ 反射系数 $|k_m| < 1$ 严格保证极点稳定，在 $0.5\text{ s}$ 超短窗窄带节律追踪中具有压倒性分辨率优势，但必须匹配采样率使 $p / F_s \approx 0.15\text{–}0.25\text{ s}$。

- **今日课后任务**（请前往 [Week02_Daily_Exercises.md](../exercises/Week02_Daily_Exercises.md) 完成 **Day 2 习题组 Q2.1 – Q2.3**）：
  - **Q2.1**：证明 $K$ 个完全独立子段平均后周期图服从缩放 $\chi^2(2K)$ 分布，推导对数功率谱 $10\log_{10}\hat{S}(f)$ 的置信区间宽度为何不依赖于信号绝对功率大小。
  - **Q2.2**：Multitaper 参数设计实战——给定 $1.5\text{ s}$ ECoG High-Gamma（$70\text{–}110\text{ Hz}$）试次，计算最优 $NW$ 与锥窗数 $K$。
  - **Q2.3**：手推二阶自回归过程 $\text{AR}(2)$ 共轭极点半径 $r$、极角 $\omega_0$ 与系数 $(a_1, a_2)$ 的精确映射关系。
