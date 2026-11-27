# 第 7 周 · Day 3 讲义：鲁棒脉冲检测——为什么传统标准差会“自爆”？Quiroga 中值绝对偏差（MAD）严格证明与非线性能量算子（NEO）

> **预计学习时间**：2.0 小时  
> **前置基础**：概率论与数理统计（高斯累积分布函数 $\Phi(z)$、混合分布矩、顺序统计量）、离散时间信号处理  
> **核心学术参考**：Quian Quiroga, Nadasdy, & Ben-Shaul (2004), *Neural Computation*, 16(8), 1661–1687; Kaiser (1990), *Proc. IEEE ICASSP*, 381–384; Mukhopadhyay & Ray (1998), *IEEE Trans. Biomed. Eng.*, 45(2), 180–187; Jain & Chlamtac (1985, $P^2$ Algorithm), *Commun. ACM*, 28(10), 1076–1085.

---

## 一、脉冲检测的统计假设检验建模与传统均方根 $\hat{\sigma}_{\text{RMS}}$ 的“自杀式膨胀”

经过 Day 2 的共同中值参考（CMR）与 $300\text{–}3000\text{ Hz}$ 因果带通滤波后，单通道离散信号 $x[n]$ 可以建模为**零均值高斯背景底噪 $w[n] \sim \mathcal{N}(0, \sigma_n^2)$**（热噪声 + 远场数百个微弱神经元的中心极限定理加性总和）与**稀疏高幅动作电位脉冲串**的叠加：

$$\begin{cases} \mathcal{H}_0\text{（静息背景态）}: & x[n] = w[n] \\ \mathcal{H}_1\text{（脉冲触发态）}: & x[n] = \sum_{k} s_k[n - n_k] + w[n] \end{cases}$$

在工业界与电生理学界，最直观的阈值规则是取背景底噪标准差 $\sigma_n$ 的负向倍数作为检测门限（因为胞体快钠电流汇使主波谷朝负向尖锐突出）：

$$x[n] < -\gamma \cdot \sigma_n \qquad (\text{典型经验系数 } \gamma \in [3.5, 5.0]\text{，如 Blackrock 默认 } \gamma = 4.5)$$

*(概率校验：在纯高斯底噪 $\mathcal{H}_0$ 下，单侧穿越 $-4.5\sigma_n$ 的单点概率为 $\Phi(-4.5) \approx 3.40 \times 10^{-6}$；在 $f_s = 30\text{ kHz}$ 且考虑带通相关宽度约 $4$ 个采样点时，背景假阳性率仅约为 $0.025\text{ Hz}$，即每 $40$ 秒才偶发 1 次噪声误报！)*

**致命问题来了：在线系统事先并不知道真实底噪 $\sigma_n$ 是多少，只能从采集到的混合信号 $x[n]$ 本身去估计它！** 如果一位缺乏电生理经验的软件工程师直接调用 `np.std(x)`（即样本均方根 $\hat{\sigma}_{\text{RMS}} = \sqrt{\frac{1}{N}\sum_{n=1}^N x^2[n]}$），会发生什么灾难？

### 1. 脉冲占空比污染方差的严格解析推导

设通道背景真底噪方差为 $\sigma_n^2$。假设电极附近有一颗高信噪比第 V 层大锥体神经元（记为神经元 A），每个脉冲波形持续有效宽度为 $W_s$（秒，典型值 $W_s = 1.5\text{ ms} = 0.0015\text{ s}$），脉冲持续期间波形本身的均方根幅度为 $A_{\text{rms}} = \kappa \sigma_n$（例如负峰高达 $-180\,\mu\text{V}$、底噪 $\sigma_n = 15\,\mu\text{V}$ 时，峰值信噪比为 $12$，波形段整体均方根约为 $\kappa \approx 6.0$）。当该神经元以平均发放率 $r$（$\text{Hz}$）放电时，脉冲占用的时间比例（占空比 Duty Cycle）为 $\epsilon = r W_s$。

由于脉冲波形与随机热噪声统计独立，整段信号二阶矩（即 $\hat{\sigma}_{\text{RMS}}^2$ 的数学期望）严格满足混合方差公式：

$$\mathbb{E}\left[\hat{\sigma}_{\text{RMS}}^2\right] = (1 - \epsilon)\sigma_n^2 + \epsilon\left(\sigma_n^2 + A_{\text{rms}}^2\right) = \sigma_n^2 + \epsilon A_{\text{rms}}^2 = \sigma_n^2 \left(1 + r \, W_s \, \kappa^2\right)$$

开方得到传统标准差估计器的**膨胀倍率公式**：

$$\frac{\hat{\sigma}_{\text{RMS}}}{\sigma_n} \approx \sqrt{1 + r \, W_s \, \kappa^2}$$

请代入真实运动皮层生理参数算一笔触目惊心的账（设真底噪 $\sigma_n = 15.0\,\mu\text{V}$，大神经元 A 满足 $\kappa = 6.0, W_s = 1.5\text{ ms}$，同时旁边 $75\,\mu\text{m}$ 处还有一颗编码手指精细屈伸的中等幅度神经元 B，其负谷峰值为 **$-85\,\mu\text{V} \approx -5.67\sigma_n$**）：

| 运动皮层状态 | 大神经元 A 发放率 $r$ | 脉冲时间占空比 $\epsilon = r W_s$ | 膨胀后的 $\hat{\sigma}_{\text{RMS}}$ | 错误的 $-4.5\hat{\sigma}_{\text{RMS}}$ 阈值 | 对 $-85\,\mu\text{V}$ 神经元 B 的后果 |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **纯底噪（无神经元）** | $0\text{ Hz}$ | $0.0\%$ | $15.0\,\mu\text{V}$ | **$-67.5\,\mu\text{V}$** | 完美检出（峰值 $-85 < -67.5$） |
| **静息低频自发放电** | $5\text{ Hz}$ | $0.75\%$ | $16.9\,\mu\text{V}$（$+12.7\%$） | **$-76.1\,\mu\text{V}$** | 勉强擦边检出，部分噪声谷漏检 |
| **常规伸手运动态** | $40\text{ Hz}$ | $6.0\%$ | $26.7\,\mu\text{V}$（$+78.0\%$） | **$-120.2\,\mu\text{V}$** | **神经元 B 被 $100\%$ 彻底抹杀漏检！** |
| **剧烈抓握高频爆发态** | $80\text{ Hz}$ | $12.0\%$ | **$34.6\,\mu\text{V}$（$+130.6\%$！）** | **$-155.7\,\mu\text{V}$** | **不仅 B 全军覆没，连大神经元 A 自身都开始漏检！** |

> **两大工程灾难总结**：  
> 1. **“大树底下寸草不生”效应**：通道信噪比越好、主神经元越强，$\hat{\sigma}_{\text{RMS}}$ 就越被主神经元自己“撑爆”，导致同一电极上中等幅度的第 2、第 3 颗神经元被活活屏蔽！  
> 2. **在线自适应滑窗的“运动负反馈锁死”Bug**：如果在线系统每 $2$ 秒用滑动窗口重算一次 `std(x)` 来更新阈值，那么**每当患者意图运动、皮层神经元开始高频放电时，阈值就会同步暴涨两倍把放电掐断**——相当于给解码器装了一个专跟患者运动意图对着干的自动增益压缩器！

---

## 二、Quiroga (2004) 中值绝对偏差（MAD）噪声估计器的完整数学证明

为了在不剔除未知脉冲的前提下直接从混合信号 $x[n]$ 中精确剥离出纯高斯底噪标准差 $\sigma_n$，Quian Quiroga, Nadasdy, & Ben-Shaul (2004) 引入了稳健统计学（Robust Statistics）中的基石公式——**中值绝对偏差（Median Absolute Deviation, MAD）**：

$$\hat{\sigma}_n = \operatorname{median}\left(\frac{|x|}{0.6745}\right) = \frac{\operatorname{median}(|x|)}{0.6745}$$

为什么分母偏偏是神秘常数 **$0.6745$**？作为硬核工程师，绝不能死记硬背魔术数字，下面我们从标准正态分布第一性原理给出 4 行严格证明！

### 1. 神秘常数 $\Phi^{-1}(0.75) \approx 0.67449$ 的严格推导

**定理**：设随机变量 $X \sim \mathcal{N}(0, \sigma_n^2)$ 服从零均值正态分布，记其绝对值 $Y = |X|$（服从折叠正态分布 / 半正态分布 Half-Normal Distribution）的理论中位数为 $m = \operatorname{median}(|X|)$，则必有 $m = \Phi^{-1}(0.75)\,\sigma_n \approx 0.67448975\,\sigma_n$。

**严格证明**：
1. 根据连续型随机变量**中位数（Median / 50% 分位数）**的定义，$m > 0$ 是唯一满足 $|X|$ 落入 $[0, m]$ 概率恰好等于 $\frac{1}{2}$ 的实数：
   $$\mathbb{P}\left(|X| \le m\right) = \frac{1}{2}$$
2. 将绝对值不等式展开，并作标准化变换 $Z = \frac{X}{\sigma_n} \sim \mathcal{N}(0, 1)$（记标准正态累积分布函数为 $\Phi(z) = \frac{1}{\sqrt{2\pi}}\int_{-\infty}^z e^{-u^2/2}\,du$）：
   $$\mathbb{P}\left(-m \le X \le m\right) = \mathbb{P}\left(-\frac{m}{\sigma_n} \le Z \le \frac{m}{\sigma_n}\right) = \Phi\left(\frac{m}{\sigma_n}\right) - \Phi\left(-\frac{m}{\sigma_n}\right) = \frac{1}{2}$$
3. 利用标准正态密度函数关于原点的偶对称性 $\Phi(-z) = 1 - \Phi(z)$，代入上式：
   $$\Phi\left(\frac{m}{\sigma_n}\right) - \left[1 - \Phi\left(\frac{m}{\sigma_n}\right)\right] = 2\Phi\left(\frac{m}{\sigma_n}\right) - 1 = \frac{1}{2} \implies \Phi\left(\frac{m}{\sigma_n}\right) = \frac{3}{4} = \mathbf{0.75}$$
4. 两端取标准正态逆累积分布函数 $\Phi^{-1}(\cdot)$（亦可用误差函数表示为 $\Phi(z) = \frac{1}{2}\left[1 + \operatorname{erf}\left(\frac{z}{\sqrt{2}}\right)\right]$）：
   $$\frac{m}{\sigma_n} = \Phi^{-1}(0.75) = \sqrt{2}\,\operatorname{erf}^{-1}(0.5) \approx \mathbf{0.674489750196\dots} \approx 0.6745$$
   移项即得高斯底噪标准差的无偏一致稳健估计量：
   $$\sigma_n = \frac{m}{\Phi^{-1}(0.75)} \approx \frac{\operatorname{median}(|X|)}{0.6745} \qquad \blacksquare$$

### 2. 为什么即使神经元狂飙到 $80\text{ Hz}$，MAD 依然稳如泰山？（污染上界解析证明）

让我们对 MAD 做同样严苛的极端压力测试！假设比例为 $\epsilon = r W_s$ 的脉冲样本幅值大到**正无穷大（$|X_{\text{spike}}| = +\infty$）**，而其余 $(1 - \epsilon)$ 比例为纯高斯底噪 $X_0 \sim \mathcal{N}(0, \sigma_n^2)$。此时混合信号绝对值的中位数 $m_\epsilon$ 满足：

$$\mathbb{P}(|X| \le m_\epsilon) = (1 - \epsilon)\mathbb{P}(|X_0| \le m_\epsilon) + \epsilon \cdot \underbrace{\mathbb{P}(+\infty \le m_\epsilon)}_{= \, 0} = 0.50$$

$$\implies 2\Phi\left(\frac{m_\epsilon}{\sigma_n}\right) - 1 = \frac{0.50}{1 - \epsilon} \implies \frac{\hat{\sigma}_{\text{MAD}}(\epsilon)}{\sigma_n} = \frac{\Phi^{-1}\!\left(\frac{1}{2} + \frac{1}{4(1 - \epsilon)}\right)}{\Phi^{-1}(0.75)}$$

把刚才令 $\hat{\sigma}_{\text{RMS}}$ 暴涨 **$+130.6\%$** 的极端 $80\text{ Hz}$ 爆发占空比（$\epsilon = 0.12$，且真实脉冲波形中还有过零点并非点点无穷大，有效大值占空比通常仅 $\epsilon_{\text{eff}} \approx 0.05$）代入上式：
- 当 $\epsilon_{\text{eff}} = 0.05$ 时：$\frac{1}{2} + \frac{1}{4 \times 0.95} = 0.76316 \implies \Phi^{-1}(0.76316) / 0.6745 = 0.7165 / 0.6745 = \mathbf{1.062}$（偏差仅 **$+6.2\%$**！）；
- 且**该上界与脉冲幅度 $\kappa$ 完全无关**——不管这颗神经元是 $6\sigma_n$ 还是 $100\sigma_n$（甚至混入了电刺激伪迹尖峰），MAD 估计值纹丝不动！

---

## 三、面向全植入式低功耗芯片（ASIC / MCU）的 $O(1)$ 流式分位数近似算法

在离线 Python 脚本里写一句 `np.median(np.abs(x)) / 0.6745` 轻而易举。但请切换到 **Neuralink / 脑虎 / 阶梯医疗 芯片系统架构师视角**：
> 假设你要在一颗面积仅 $4 \times 4\text{ mm}^2$、总功耗预算 $< 10\text{ mW}$ 的 1024 通道植入式 ASIC 上实现每通道自适应 MAD 阈值跟踪。如果每通道缓存 $2$ 秒（$60,000$ 个 `int16` 样本）做排序求中值，光片上 SRAM 就要占用 $1024 \times 60,000 \times 2\text{ B} \approx \mathbf{122.9\text{ MB}}$——这在毫米级低功耗硅片上根本是天方夜谭！

工业界在嵌入式 C/DSP 与超大规模集成电路（VLSI）中有两套绝妙的 **$O(1)$ 内存（零历史数组缓存！）流式中值跟踪方案**：

### 1. 方案 A：微控制器/上位机 C++ 首选——Jain & Chlamtac (1985) $P^2$ 五标尺抛物线流式分位数算法
对于每个通道，仅需维护 **5 个浮点高度变量 $q_1 \le q_2 \le q_3 \le q_4 \le q_5$** 和 **5 个整数样本计数位置 $n_1 \dots n_5$**（分别对应最小值、$25\%$ 四分位数、**$50\%$ 中位数 $q_3$**、$75\%$ 四分位数与最大值，每通道仅占 $40\text{ Bytes}$！）。每流入一个新样本 $|x[n]|$：
1. 判断 $|x[n]|$ 落入哪两个相邻标尺 $[q_k, q_{k+1})$ 之间，将所有高于该区间的标尺计数 $n_i$ 加 $1$；
2. 若内部标尺当前实际计数 $n_i$ 偏离理想分位数位置 $n_i' = 1 + (N-1)p_i$ 超过 $\pm 1$，则利用过 $(n_{i-1}, q_{i-1}), (n_i, q_i), (n_{i+1}, q_{i+1})$ 三点的**分段抛物线插值（Piecewise-Parabolic $P^2$ Formula）**微调标尺高度 $q_i$（若抛物线越界则退化为线性插值）。$q_3 / 0.6745$ 即为高精度的实时 $\hat{\sigma}_n$！

### 2. 方案 B：全定制数字 ASIC 硬件逻辑首选——随机符号反馈分位数跟踪器（Robbins-Monro Sign-Tracker）
在数字集成电路（Verilog RTL）中连乘除法器都嫌奢侈时，每个通道只需 **1 个累加寄存器 $\hat{m}[n]$、1 个比较器和 1 个加减步长 $\eta$**：

$$\hat{m}[n] = \hat{m}[n-1] + \eta \cdot \operatorname{sign}\left( |x[n]| - \hat{m}[n-1] \right)$$

为什么这么极简的一行加减法就能精确锁定中位数 $\operatorname{median}(|x|)$？！让我们验证其稳态不动点 $\hat{m}^*$（令期望漂移为零 $\mathbb{E}\left[\hat{m}[n] - \hat{m}[n-1] \mid \hat{m}^*\right] = 0$）：

$$\eta \cdot \left[ (+1)\cdot \mathbb{P}\left(|X| > \hat{m}^*\right) + (-1)\cdot \mathbb{P}\left(|X| < \hat{m}^*\right) \right] = 0 \iff \mathbb{P}\left(|X| < \hat{m}^*\right) = \mathbb{P}\left(|X| > \hat{m}^*\right) = \mathbf{0.50}$$

**稳态期望不动点严格就是中位数 $\operatorname{median}(|X|)$！**（芯片实战中还可做非对称任意 $p$-分位数推广：若 $|x| > \hat{m}$ 加 $p\eta$，若 $|x| < \hat{m}$ 减 $(1-p)\eta$，则直接收敛到任意第 $p$ 分位数，连最后的除以 $0.6745$ 都合并进定点移位器里了！我们将在 Day 7 代码实验 1 中实测这一算法的惊人准度！）

---

## 四、非线性能量算子（NEO / Teager-Kaiser Operator）：用 3 个采样点同时放大“高幅 + 高频”瞬态尖峰！

单纯电压幅值阈值法有一个固有短板：当低频局部场电位（LFP）伪迹漏进通带，或者神经元脉冲幅值偏小但上升沿极陡峭（高频斜率大）时，仅靠瞬时幅值 $|x[n]|$ 信噪比不够理想。1990 年 James Kaiser 提出的 **Teager-Kaiser 非线性能量算子（Nonlinear Energy Operator, NEO）**（Mukhopadhyay & Ray, 1998 引入生物医学脉冲检测）提供了一种极其优雅的瞬时频幅联合增强器。

### 1. 连续与离散 NEO 定义及三角恒等式严格证明

- **连续时间形式**（物理灵感源自质量块-弹簧谐振子总机械能 $E = \frac{1}{2}m\dot{x}^2 + \frac{1}{2}kx^2 \propto A^2\omega_0^2$）：
  $$\Psi_c[x(t)] = \left(\frac{dx(t)}{dt}\right)^2 - x(t)\frac{d^2 x(t)}{dt^2}$$
- **离散时间三点局部算子**：
  $$\psi\big[x[n]\big] = x^2[n] - x[n-1]\,x[n+1]$$

**定理（频幅双平方律增益）**：对于任意单频余弦信号 $x[n] = A \cos(\omega_0 n + \phi)$（其中归一化数字角频率 $\omega_0 = 2\pi f_0 / f_s$），离散 NEO 的输出恒等于一个**与时间 $n$ 和初相 $\phi$ 均无关的常数** $A^2 \sin^2(\omega_0)$，且在过采样条件下近似等于 $A^2 \omega_0^2$！

**严格证明**：
记瞬时相位角 $\theta_n = \omega_0 n + \phi$，则 $x[n-1] = A\cos(\theta_n - \omega_0)$，$x[n+1] = A\cos(\theta_n + \omega_0)$。利用积化和差与倍角三角恒等式：
$$\begin{aligned}
x[n-1]\,x[n+1] &= A^2 \cos(\theta_n - \omega_0)\cos(\theta_n + \omega_0) \\
&= A^2 \left(\cos\theta_n\cos\omega_0 + \sin\theta_n\sin\omega_0\right)\left(\cos\theta_n\cos\omega_0 - \sin\theta_n\sin\omega_0\right) \\
&= A^2 \left[ \cos^2\theta_n \cos^2\omega_0 - \sin^2\theta_n \sin^2\omega_0 \right] \\
&= A^2 \left[ \cos^2\theta_n (1 - \sin^2\omega_0) - (1 - \cos^2\theta_n)\sin^2\omega_0 \right] \\
&= A^2 \left( \cos^2\theta_n - \sin^2\omega_0 \right)
\end{aligned}$$
将其代入 $\psi\big[x[n]\big]$ 定义式，$A^2\cos^2\theta_n$ 项完美相消：
$$\psi\big[x[n]\big] = A^2 \cos^2\theta_n - A^2\left(\cos^2\theta_n - \sin^2\omega_0\right) = \mathbf{A^2 \sin^2(\omega_0)}$$
当采样率远高于信号主频（例如 $f_s = 30\text{ kHz}$，脉冲主频 $f_0 \approx 1.2\text{ kHz} \implies \omega_0 = \frac{2\pi \times 1200}{30000} \approx 0.251\text{ rad}$），利用小角度近似 $\sin(\omega_0) \approx \omega_0$，即得：
$$\psi\big[x[n]\big] \approx \mathbf{A^2 \omega_0^2 = 4\pi^2 A^2 \left(\frac{f_0}{f_s}\right)^2} \qquad \blacksquare$$

### 2. EE 物理直觉与生产级避坑：为什么必须加平滑窗升级为 SNLEO？

看看 $A^2 \omega_0^2$ 这个公式有多美妙：
- 假设通道里残留了一个幅值 $A = 40\,\mu\text{V}$、频率 $f_{\text{LFP}} = 100\text{ Hz}$ 的慢波干扰，以及一个幅值同样为 $A = 40\,\mu\text{V}$、主频 $f_{\text{spike}} = 1500\text{ Hz}$ 的真神经元脉冲。
- 在普通平方能量器 $x^2[n]$ 眼里，两者能量完全相等（$1:1$），根本无法区分！
- 而在 **NEO 算子** 眼里，由于频率比是 $1500 / 100 = 15$ 倍，频率平方因子 $\omega_0^2$ 直接将真脉冲的瞬时能量相对于慢波**暴力放大了 $15^2 = 225$ 倍**！且每样本仅耗费 **2 次乘法 + 1 次减法**，延迟仅 **1 个采样点（$33.3\,\mu\text{s}$）**！

> **生产级避坑（高频白噪声放大陷阱与 SNLEO）**：  
> 既然 NEO 乘了 $\sin^2(\omega)$（在奈奎斯特频率 $\omega = \pi/2$ 即 $7.5\text{ kHz}$ 处达到最大增益 $1.0$），如果输入信号未滤除 $> 4\text{ kHz}$ 的高频热白噪声，裸 NEO 也会把高频热噪声尖刺猛烈放大！因此工业标准做法是构建 **平滑非线性能量算子（Smoothed NEO, SNLEO）**：
> 1. 前端确保已完成 $300\text{–}3000\text{ Hz}$ 带通限带；
> 2. 对 $\psi\big[x[n]\big]$ 卷积一个极短的 $M = 5 \sim 9$ 点巴特利特（三角）或汉明平滑窗 $w[m]$：$\psi_s[n] = \sum_{m} w[m]\,\psi\big[x[n-m]\big]$；
> 3. 结合稳健中值设定自适应门限：$\psi_s[n] > C_{\text{NEO}} \cdot \operatorname{median}\left(\psi_s\right)$（经验常数 $C_{\text{NEO}} \approx 12 \sim 18$）。

> 💡 **求职项目灵感火花（Portfolio Spark）**：  
> **「TinyASIC-SpikeDetector」—— 定点 Verilog / Rust 零浮点流式脉冲检测微核基准测试**  
> 想在投递 **芯片算法协同设计（Algorithm-Hardware Co-Design）或嵌入式固件岗** 时脱颖而出？你可以用不到 300 行纯定点 `int16` Rust/C（或开源 Verilator 仿真 Verilog）实现“DF2T 定点 Biquad + 单寄存器 Robbins-Monro 流式中值跟踪器 + 3 点 NEO 检测器”，并输出一份硬核的性能基准报告：对比浮点 `numpy` 离线管线在 $5\text{–}80\text{ Hz}$ 脉冲流上的 F1-Score 差异（$<0.3\%$）、每通道 SRAM 字节数（从 $120\text{ KB}$ 压至 **$16\text{ Bytes}$**）与单样本时钟周期数！

---

## 五、Day 3 核心小结与课后练习指引

- **今日核心收获**：
  1. 推导出混合脉冲流均方根膨胀公式 $\hat{\sigma}_{\text{RMS}} = \sigma_n\sqrt{1 + r W_s \kappa^2}$，彻底认清了高发放率下传统标准差导致阈值虚高漏检与在线负反馈失锁的根源。
  2. 从标准正态分布对称性 $2\Phi(m/\sigma_n)-1 = 0.5$ 严格证出了 Quiroga MAD 公式中的常数 $\Phi^{-1}(0.75) \approx 0.6745$ 及其抗高幅脉冲干扰上界。
  3. 掌握了面向资源受限植入式芯片的 $P^2$ 算法与单寄存器符号反馈中值跟踪器，并证明了 NEO 算子 $\psi[x(n)] = A^2\sin^2(\omega_0) \approx A^2\omega_0^2$ 的频幅联合增强特性。

- **今日课后任务**（详见 [Week07_Daily_Exercises.md](../exercises/Week07_Daily_Exercises.md) **Day 3 习题组 Q3.1 – Q3.3**）：
  - **Q3.1**：推广 Robbins-Monro 非对称流式分位数更新规则，直接一步到位收敛到 $4.0\sigma_n$ 阈值而无需额外乘除法器。
  - **Q3.2**：严格推导当输入信号为两个不同频率余弦叠加 $x[n] = A_1\cos(\omega_1 n) + A_2\cos(\omega_2 n)$ 时，非线性算子 NEO 产生的交叉调制项（Cross-Term）表达式。
  - **Q3.3**：定量计算题——对比同一段含 $60\text{ Hz}$ 强神经元发放与电刺激伪迹的通道上，$\hat{\sigma}_{\text{RMS}}$ 与 $\hat{\sigma}_{\text{MAD}}$ 对第二颗弱神经元的理论检出召回率差异。
