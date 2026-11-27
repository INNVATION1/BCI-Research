# 第 2 周 · Day 3 讲义：时频联合表征——海森堡-加博尔极限、复 Morlet 小波快速卷积与 Hilbert 解析信号

> **预计学习时间**：2.0 小时（讲义精读 90 分钟 + 当日课后题 30 分钟）  
> **前置基础**：傅里叶变换对偶性质（高斯函数的傅里叶变换仍为高斯函数）、线性卷积与圆周卷积定理、复数欧拉公式 $z = A e^{j\phi}$  
> **核心学术参考**：Cohen (2014), *Analyzing Neural Time Series Data: Theory and Practice* (Ch. 12–14, MIT Press); Gabor (1946); Bruns (2004), *Journal of Neuroscience Methods* (Wavelet vs. Hilbert vs. STFT Equivalence); Tort et al. (2010) (Phase-Amplitude Coupling).

---

## 一、海森堡-加博尔时频不确定性原理（Heisenberg-Gabor Uncertainty Principle）

Day 2 所学的 Welch、Multitaper 与 Burg AR 将整段窗口压缩成一张一维静态功率谱 $S(f)$，丢失了“节律究竟是在哪几十毫秒突然涌现或消失”的时间动态。然而大脑皮层信号是高度**非平稳（Non-stationary）**的：在一次 2 秒的抓取动作中，运动前 $200\text{ ms}$ 出现 $\mu$ 节律骤降，发力瞬间 $80\text{ Hz}$ High-Gamma 爆发持续 $150\text{ ms}$，松手后 $400\text{ ms}$ 涌现 $20\text{ Hz}$ $\beta$ 反跳。

当我们试图同时测量神经信号在**任意时刻 $t$** 与**任意频率 $f$** 上的能量 $P(t, f)$ 时，立刻撞上信号处理的最高物理铁律——由 Dennis Gabor (1946) 引入通信与信号理论的**海森堡-加博尔时频不确定性下界**。

### 1. 数学表述与物理解读
对任意单位能量分析核函数 $\psi(t)$（$\int_{-\infty}^{\infty} |\psi(t)|^2 dt = 1$）及其傅里叶变换 $\Psi(f) = \int_{-\infty}^{\infty} \psi(t) e^{-j 2\pi f t} dt$，定义其时域有效标准差（时间扩展度）$\sigma_t$ 与频域有效标准差（频率扩展度）$\sigma_f$：

$$\sigma_t^2 = \int_{-\infty}^{\infty} (t - \mu_t)^2 |\psi(t)|^2 \, dt, \qquad \sigma_f^2 = \int_{-\infty}^{\infty} (f - \mu_f)^2 |\Psi(f)|^2 \, df$$

利用柯西-施瓦茨不等式与帕塞瓦尔定理可严格证明：

$$\sigma_t \cdot \sigma_f \ge \frac{1}{4\pi} \approx 0.0796 \quad \Big(\text{若用角频率 }\sigma_\omega = 2\pi\sigma_f \text{ 表述，则为 }\sigma_t \sigma_\omega \ge \frac{1}{2}\Big)$$

- **时频瓦片（Heisenberg Box）面积守恒**：在 $(t, f)$ 二维平面上，没有任何线性变换能造出面积小于 $\frac{1}{4\pi}$ 的“针尖探测器”！想把时间定位精度 $\sigma_t$ 压缩一半（看清 $20\text{ ms}$ 级的快速跳变），频率模糊度 $\sigma_f$ 必然被迫膨胀至少一倍！
- **唯一达到理论等号下界的最优核函数**：当且仅当 $\psi(t)$ 是**高斯包络调制的复正弦波（Gabor Atom / 复 Morlet 小波）**时，不等式取严格等号 $\sigma_t \sigma_f = \frac{1}{4\pi}$！这就是为什么复 Morlet 小波在神经科学时频分析中享有无可替代的统治地位——它在物理学允许的极限边缘实现了最小的时频联合模糊面积。

---

## 二、短时傅里叶变换（STFT）的固定窗困局 vs. 复 Morlet 小波的多尺度自适应

### 1. STFT 为何在跨倍频程脑电（1–150 Hz）上顾此失彼？
短时傅里叶变换（Spectrogram）选定一个**固定长度** $T_w$ 的窗函数 $w(\tau)$ 沿时间轴滑动：

$$\text{STFT}_x(t, f) = \int_{-\infty}^{\infty} x(\tau) w(\tau - t) e^{-j 2\pi f \tau} \, d\tau$$

由于窗长 $T_w$ 与频率 $f$ 无关，它在整个时频平面上铺满了**长宽比完全一致的矩形格子**：
- 若选短窗 $T_w = 200\text{ ms}$：对于 $80\text{ Hz}$ High-Gamma 包含了 $16$ 个完整振荡周期，测量很准；但对于 $4\text{ Hz}$ Theta 波，窗内连 $1$ 个完整周期（$250\text{ ms}$）都装不下，且频率主瓣宽达 $10\text{–}20\text{ Hz}$，导致 $\delta/\theta/\alpha$ 低频段彻底糊成一片！
- 若选长窗 $T_w = 1000\text{ ms}$：低频终于分清了，但仅持续 $100\text{ ms}$ 的高频 Gamma 爆发在时间轴上被生生拉宽成 $1\text{ s}$ 的横条，瞬态时间分辨率荡然无存！

### 2. 复 Morlet 小波（Complex Morlet Wavelet）：按“周期数”自适应伸缩时频瓦片！

Michael X. Cohen 在其经典专著《Analyzing Neural Time Series Data》（2014）中给出的标准**复 Morlet 小波**定义为：一个中心频率为 $f$ 的复指数载波 $e^{j 2\pi f t}$（欧拉展开为实部余弦波 + 虚部正弦波！）乘以零均值高斯窗：

$$w(t, f) = A \cdot \exp\left( -\frac{t^2}{2\sigma_t^2} \right) \exp\left( j 2\pi f t \right)$$

为什么它必须是一个**复数（Complex-valued）**小波，而不能只用实数余弦小波？
- 如果只用实数余弦小波与脑电 $10\text{ Hz}$ 正弦波卷积，卷积结果仍然是一个每秒正负过零 20 次的 $10\text{ Hz}$ 振荡波——在波谷过零点处平方值竟为 $0$，你无法知道这一毫秒到底是“$10\text{ Hz}$ 节律消失了”还是“恰好走到了相位过零点”！
- 引入正交的虚部 $j\sin(2\pi f t)$ 后，实部 $\text{Re}\{W\} = M \cos\phi(t)$ 与虚部 $\text{Im}\{W\} = M \sin\phi(t)$ 构成复平面旋转相量（Phasor）$W(t, f) = M(t, f) e^{j\phi(t, f)}$：
  1. **瞬时幅值包络**：$M(t, f) = |W(t, f)| = \sqrt{\text{Re}^2 + \text{Im}^2}$ 平滑贴合振荡波峰，完全消除了载波过零纹波！
  2. **瞬时功率**：$P(t, f) = |W(t, f)|^2$；
  3. **瞬时相位角**：$\phi(t, f) = \text{atan2}\big(\text{Im}\{W\}, \text{Re}\{W\}\big) \in (-\pi, \pi]$。

### 3. 核心控制旋钮：小波循环数（Number of Cycles, $n_{\text{cycles}}$）推导
不直接指定秒数 $\sigma_t$，而是指定高斯窗宽度包含多少个当前频率周期——定义无量纲**循环数 $n_{\text{cycles}}$（文献中也常记为小波参数 $c$ 或 $f_0/\sigma_f$）**：

$$\sigma_t(f) = \frac{n_{\text{cycles}}}{2\pi f} \quad \Longleftrightarrow \quad n_{\text{cycles}} = 2\pi f \sigma_t(f)$$

将 $\sigma_t(f)$ 代入高斯函数的最小不确定性等式 $\sigma_t \sigma_f = \frac{1}{4\pi}$，立即推导出频域高斯包络的标准差 $\sigma_f(f)$（注意复 Morlet 小波的频谱正是以 $+f$ 为中心、标准差为 $\sigma_f$ 的纯正频高斯钟形带通滤波器！）：

$$\sigma_f(f) = \frac{1}{4\pi \sigma_t(f)} = \frac{f}{2 n_{\text{cycles}}}$$

为了更直观地衡量物理平滑尺度，可写出其**半高全宽（Full-Width at Half-Maximum, FWHM，$\text{FWHM} = 2\sqrt{2\ln 2}\,\sigma \approx 2.355\sigma$）**：
- **时域分辨率 FWHM**：$\Delta t_{\text{FWHM}} = \frac{\sqrt{2\ln 2}}{\pi} \frac{n_{\text{cycles}}}{f} \approx 0.375 \frac{n_{\text{cycles}}}{f}$；
- **频域分辨率 FWHM**：$\Delta f_{\text{FWHM}} = \sqrt{2\ln 2} \frac{f}{n_{\text{cycles}}} \approx 1.177 \frac{f}{n_{\text{cycles}}}$。

> **工程黄金调参策略（动态递增 $n_{\text{cycles}}$）**：
> - 若在全频段固定 $n_{\text{cycles}} = 7$：在 $4\text{ Hz}$ 处，$\sigma_t = \frac{7}{8\pi} = 278\text{ ms}$，小波全长（$\pm 3\sigma_t$）长达 $1.67\text{ s}$，边界效应极大；而在 $80\text{ Hz}$ 处，$\sigma_f = \frac{80}{14} = 5.7\text{ Hz}$（半高宽达 $13.5\text{ Hz}$），频率又略显粗糙。
> - **MNE-Python 与 Cohen (2014) 最佳实践**：令 $n_{\text{cycles}}$ 随频率线性或对数递增！例如在 $4\text{ Hz}$ 处取 **$n_{\text{cycles}} = 3\text{–}4$**（确保低频时域紧凑，注意 $n_{\text{cycles}} < 3$ 时高斯窗太窄会导致小波均值偏离零，破坏零直流容许条件 Admissibility Condition！），在 $30\text{–}100\text{ Hz}$ 递增至 **$n_{\text{cycles}} = 8\text{–}12$**（兼顾高频精细频率刻画与毫秒级时间精度）。

```mermaid
flowchart LR
    subgraph STFT_GRID["STFT 固定窗 (如 Tw = 250 ms)"]
        S1["低频 4 Hz: 窗内不足1周期, 频域严重混叠"]
        S2["高频 80 Hz: 时间被强行拉宽至 250 ms"]
    end
    subgraph MORLET_GRID["动态循环数复 Morlet 小波 (n_cycles: 3.5 -> 10)"]
        M1["低频 4 Hz (n=3.5): 适度放宽时间窗以分离 Theta/Alpha"]
        M2["高频 80 Hz (n=10): 窄至数十毫秒精确定位 Gamma 瞬态爆发!"]
    end
```

---

## 三、面向 SWE 的性能优化：$O(N \log N)$ 快速频域小波卷积与影响锥（Cone of Influence）

在编写多通道、多试次、40 个频点的时频分解代码时，如果直接在时域对每个试次调用 `np.convolve(signal, wavelet)`，计算复杂度为 $O(K \cdot F \cdot N \cdot L_w)$，处理 64 导脑电慢如蜗牛。利用**卷积定理**与批处理矩阵广播（见 Day 7 `morlet_time_frequency` 实现），速度可提升 **20–100 倍**：

1. **线性卷积无混叠零填充长度**：设信号长度为 $N_x$，最宽小波核长度为 $L_w$（奇数，$L_w = 2 H + 1$），线性卷积精确长度为 $N_{\text{conv}} = N_x + L_w - 1$。取大于等于 $N_{\text{conv}}$ 的最小 2 的整数次幂 $N_{\text{FFT}} = 2^{\lceil \log_2 N_{\text{conv}} \rceil}$（使基-2 Cooley-Tukey FFT 达到极致缓存吞吐）。
2. **数据 FFT 仅算一次，跨全部频率复用！**：对整个二维试次矩阵 $X \in \mathbb{R}^{K \times N_x}$ 沿时间轴做**单次** `X_fft = np.fft.fft(X, n=N_fft, axis=1)`。
3. **频域峰值归一化（Unit-Peak Frequency Normalization）**：为什么很多初学者手写 Morlet 小波算出来的 $10\text{ Hz}$ 正弦波幅值随着频率升高越来越小？因为时域能量归一化或未归一化会让宽小波与窄小波的频域峰值增益不同！**Cohen (2014) 工程标准**：计算小波 FFT `W_fft = np.fft.fft(wavelet, n=N_fft)` 后，执行 **`W_fft /= np.max(np.abs(W_fft))`**，使该带通滤波器在中心频率 $f$ 处的增益严格等于 $1.0$——此时幅度为 $A$ 的纯余弦波 $A\cos(2\pi f t)$ 卷积后的解析模长 $|W(t, f)|$ 严格等于 $\frac{A}{2}$（若乘以 2 则精确等于物理微伏峰值 $A$！）。
4. **中心裁剪与边缘影响锥（Cone of Influence, COI）**：逆变换 `ifft(X_fft * W_fft)` 后，截取切片 `[H : H + N_x]` 即精确对齐原始时间轴。**切记边缘陷阱**：在 Epoch 首尾各约 $2\sigma_t(f) \sim 3\sigma_t(f)$ 宽度内，小波有一半悬空在零填充区外（产生边缘跌落或跳变振铃），这就是**影响锥（COI）**。正因如此，**做时频分析切取 Epoch 时，必须在真正关心的分析窗口前后各多切出 `0.5–1.0 s` 的缓冲余量（Buffer Padding），算完小波后再把首尾缓冲裁掉！**

---

## 四、滤波-希尔伯特变换法（Filter-Hilbert）与跨频段相位-幅值耦合（PAC）

除了复小波卷积，提取特定生理频带（如整个 $\alpha$ 频带 $8\text{–}13\text{ Hz}$，而不是单一频点 $10.0\text{ Hz}$）瞬时包络与瞬时相位的另一大工业级利器是 **带通滤波 + 希尔伯特变换（Filter-Hilbert Method）**。

### 1. 解析信号（Analytic Signal）的频域一步构造法
对实信号 $x(t)$，其希尔伯特变换 $\hat{x}(t) = \mathcal{H}\{x(t)\} = \frac{1}{\pi} \text{p.v.} \int_{-\infty}^{\infty} \frac{x(\tau)}{t - \tau} d\tau$ 本质上是一个**全通 $-90^\circ$ 相移器**：对所有正频率分量乘以 $-j$（相移 $-\pi/2$），对所有负频率分量乘以 $+j$（相移 $+\pi/2$）。

当我们构造复数**解析信号** $z(t) = x(t) + j \mathcal{H}\{x(t)\}$ 时，奇迹在频域发生了：
- 在正频率 $f > 0$ 处：$Z(f) = X(f) + j\big(-j X(f)\big) = \mathbf{2 X(f)}$（正频率翻倍！）；
- 在负频率 $f < 0$ 处：$Z(f) = X(f) + j\big(+j X(f)\big) = \mathbf{0}$（负频率彻底清零！）；
- 在直流 $f = 0$（及偶数长度奈奎斯特频点 $N/2$）处：$Z(0) = X(0)$（保持 1 倍）。

这就是 `scipy.signal.hilbert` 以及我们在 Day 7 手写的 `fft_hilbert_analytic(x)` 仅用 **8 行代码**实现机器精度解析信号的全部秘密：
1. 求 `Xf = fft(x)`；
2. 构造频域乘子向量 $h = [1, 2, 2, \dots, 2, 1, 0, 0, \dots, 0]$；
3. 求 `z = ifft(Xf * h)`！

> **致命误用警告（窄带前提条件 Bedrosian Theorem）**：**绝对不能对未带通滤波的宽带原始脑电直接调用 `hilbert(raw_eeg)` 求瞬时相位！** 因为宽带信号同时叠加了 $2\text{ Hz}$ 慢波、$10\text{ Hz}$ $\alpha$ 波和 $50\text{ Hz}$ 噪声，复平面轨迹会出现局部打结回环而不围绕原点单调旋转，算出的“瞬时频率 $\frac{1}{2\pi}\frac{d\phi}{dt}$”会出现荒谬的负频率尖刺！**必须先用窄带滤波器（如 $8\text{–}13\text{ Hz}$）滤出单一主导节律，再求 Hilbert 解析信号！**（注：Bruns 2004 严格证明了“高斯带通滤波 + Hilbert”与“复 Morlet 小波卷积”在数学上完全等价，Filter-Hilbert 的优势在于你可以自由选用平顶梯形 FIR 滤波器覆盖整个宽频带如 $70\text{–}150\text{ Hz}$ High-Gamma！）

### 2. 前沿应用：跨频段相位-幅值耦合（Phase-Amplitude Coupling, PAC）
在人类海马记忆编码、帕金森病丘脑底核（STN-LFP）闭环脑深部电刺激（aDBS）以及癫痫致痫灶定位中，一个核心生物标志物是 **低频相位调制高频幅值（PAC）**——例如 **$4\text{–}8\text{ Hz}$ Theta 波的瞬时相位 $\phi_{\theta}(t)$ 像节拍器一样门控着 $80\text{–}150\text{ Hz}$ High-Gamma 脉冲群的瞬时幅值包络 $A_{\gamma}(t)$**（在帕金森病患者运动皮层中则表现为病理性过度增强的 $\beta\text{-Gamma}$ PAC，开启 DBS 电刺激后该病理性 PAC 迅速回落！）：
1. 用窄带带通 + Hilbert 从低频段提取瞬时相位序列 $\phi_{\text{low}}(t)$；
2. 用宽带带通 + Hilbert 从高频段（注意：**高频带通带宽必须大于 2 倍低频调制频率**，即 $\Delta f_{\text{high}} > 2 f_{\text{low}}$，否则调制边带 $f_{\text{high}} \pm f_{\text{low}}$ 会被滤波器自己切掉，PAC 恒等于 0！）提取瞬时幅值包络 $A_{\text{high}}(t)$；
3. 计算平均向量长度（Mean Vector Length, Canolty et al., 2006）$\text{MVL} = \left|\frac{1}{N}\sum_{n=1}^N A_{\text{high}}[n] e^{j\phi_{\text{low}}[n]}\right|$ 或 Tort 调制指数（Modulation Index，基于相位分箱幅值分布与均匀分布的 KL 散度）。

> 💡 **求职项目灵感火花（Portfolio Spark）**：面向神经调控医疗企业（如品驰医疗、景昱医疗、Medtronic aDBS 方向）求职时，可设计一个 **「aDBS-PAC 帕金森闭环生物标志物实时监测沙盒」**——回放公开人类皮层/STN 局部场电位数据，实时计算滚动窗 $\beta$ 爆发持续时长与 $\beta\text{-}\gamma$ 相位幅值耦合极坐标玫瑰图（Polar Phase-Amplitude Histogram），当病理耦合突破阈值时自动触发模拟自适应刺激脉冲并统计相比连续开环刺激节省了多少电池电量（功耗下降百分比）！

---

## 五、Day 3 核心小结与课后练习指引

- **今日核心公式与结论**：
  1. 海森堡-加博尔极限 $\sigma_t \sigma_f \ge \frac{1}{4\pi}$ 决定了时频分辨率不可兼得，复 Morlet 小波以高斯包络达到该理论最优下界。
  2. 循环数 $n_{\text{cycles}} = 2\pi f \sigma_t$ 控制时频权衡，工程上推荐随频率从 $3.5$ 递增至 $8\text{–}12$，并采用 $O(N\log N)$ 频域峰值归一化卷积及首尾 COI 缓冲裁剪。
  3. FFT-Hilbert 通过将正频乘 $2$、负频置 $0$ 一步构造解析信号 $z(t) = A(t)e^{j\phi(t)}$；计算 PAC 时高频滤波带宽必须满足 $\Delta f_{\text{high}} > 2 f_{\text{low}}$。

- **今日课后任务**（请前往 [Week02_Daily_Exercises.md](../exercises/Week02_Daily_Exercises.md) 完成 **Day 3 习题组 Q3.1 – Q3.3**）：
  - **Q3.1**：定量计算 $6\text{ Hz}$ Theta（$n_{\text{cycles}}=4$）与 $60\text{ Hz}$ Gamma（$n_{\text{cycles}}=10$）的 $\sigma_t, \sigma_f$、时频 FWHM 以及安全裁剪所需最小 Epoch 边界缓冲时长。
  - **Q3.2**：用三角积化和差公式证明为什么计算 $\theta\text{-}\gamma$ PAC（$f_\theta = 6\text{ Hz}, f_\gamma = 80\text{ Hz}$）时，如果高频带通只设成 $76\text{–}84\text{ Hz}$（带宽 $8\text{ Hz} < 2 \times 6\text{ Hz}$），幅度调制包络会被滤波器彻底抹平！
  - **Q3.3**：手写验证偶数 $N$ 与奇数 $N$ 下 FFT-Hilbert 频域乘子向量 $h[k]$ 的精确对称边界条件。
