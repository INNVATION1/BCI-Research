# 第 2 周 · Day 7 讲义：第 2 周编程实验手册（高通伪瓣量化、0.5s 短窗 Burg AR、复 Morlet + ITPC 与零延迟在线 ICA/RLS）及全周复盘

> **预计学习时间**：4.0 小时（源码精读、运行调试与拓展改造 2 小时 + 全周课后题独立闭卷与订正 2 小时）  
> **配套可运行源码**：[week02_lab_neural_dsp.py](../labs/week02_lab_neural_dsp.py)

---

## 一、实验设计哲学与一键运行指南

在真实的脑机接口算法与嵌入式/上位机研发岗面试中，仅仅会调一行 `mne.time_frequency.tfr_morlet` 或 `sklearn.decomposition.FastICA` 远远不够——当需要将特征提取器移植到 C++/Rust 低延迟引擎，或者排查线上波形畸变时，你必须对算法内部每一行矩阵变换了如指掌。

因此，本周实验脚本 [week02_lab_neural_dsp.py](../labs/week02_lab_neural_dsp.py) **零黑盒依赖（仅使用 Python 标准库与纯 `numpy`）**，从最底层亲手实现了：
1. 模拟极点预畸变双线性变换 Butterworth 二阶节（SOS）设计器 + DF2T 因果/零相位滤波器；
2. Slepian 对称三对角交换矩阵求 DPSS 正交多锥度窗 + Burg 格型前后向残差最大熵自回归谱 $\text{AR}(p)$；
3. $O(N\log N)$ 频域单位峰值归一化复 Morlet 小波卷积 + 8 行精确 FFT-Hilbert 解析信号构造器；
4. 对称不动点牛顿迭代 FastICA + 零延迟在线空间净化矩阵 $P_{\text{clean}} = I - A_{\text{art}}W_{\text{art}}$ + 递归最小二乘（RLS）时变眼电抵消器。

在工作区根目录直接运行（若本地虚拟环境安装了 `matplotlib`，脚本还将自动导出四宫格高清结果对比图 `week02_lab_results.png`）：

```bash
python3 Week_02_Neural_DSP_and_Time_Frequency/labs/week02_lab_neural_dsp.py
```

---

## 二、四大实验实测控制台数值逐项深度复盘

下面逐节对照脚本真实运行输出的精确指标，剖析每一个数字背后的信号处理物理定律：

### 实验 1：高通截止频率陷阱（Luck, 2014）与 50 Hz 陷波器振铃账本

实测控制台输出如下：
```text
  Ground-Truth P300      : Peak = + 12.00 uV @ 0.350 s | Min anywhere =   0.00 uV (purely monophasic!)
  0.1 Hz Zero-Phase HPF  : Peak = + 11.96 uV | Early [0,0.22s] min =  +0.06 uV | Late min =  -0.01 uV
  1.5 Hz Zero-Phase HPF  : Peak = +  3.73 uV (-68.9%) | FAKE Early N2 lobe =  -1.94 uV | FAKE Late lobe =  -1.94 uV
  1.5 Hz Causal HPF      : Peak = +  2.76 uV @ 0.260 s (phase-lead shift -90 ms!) | FAKE Late undershoot =  -5.01 uV
  50 Hz Notch (Q = 35.0) : -3dB BW =  1.43 Hz | Pole radius r = 0.98220 | Transient ringing (>0.5 uV) = 420.0 ms
  50 Hz Notch (Q =  5.0) : -3dB BW = 10.00 Hz | Pole radius r = 0.88073 | Transient ringing (>0.5 uV) = 120.0 ms
```

**硬核工程复盘**：
1. **为什么必须在切 Epoch 前对连续 `Raw` 滤波？** 源码第 155–175 行先生成了长达 $24.0\text{ s}$ 的连续信号（含 $+50\,\mu\text{V}$ 直流偏置与 $0.02\text{ Hz}$ 慢极化漂移），在连续流上执行 `0.1 Hz` 零相位高通后再切取 `[-0.5, 1.5] s` 窗口——不仅彻底滤除了慢漂移，且真实单相 P300 峰值保真在 **$+11.96\,\mu\text{V}$（误差仅 $0.3\%$）**，早晚期虚假负偏转不超过 **$0.06\,\mu\text{V}$**。
2. **亲眼见证 `1.5 Hz` 高通捏造“无中生有的早期 N2 负波”**：真实合成脑源在全时段严格 $\ge 0\,\mu\text{V}$，但误用 `1.5 Hz` 零相位高通后，主峰被削掉 **$68.9\%$**（仅剩 $+3.73\,\mu\text{V}$），且在主峰尚未到来的 `[0, 0.22] s` 区间硬生生制造出 **$-1.94\,\mu\text{V}$ 的虚假早负瓣**！而切换为在线 `1.5 Hz` 因果高通时，微分正相移效应将峰值时刻从 $350\text{ ms}$ **向前提早了整整 $90\text{ ms}$（移至 $260\text{ ms}$）**，并在主峰后砸出 **$-5.01\,\mu\text{V}$** 的巨大负向回弹坑！
3. **陷波器极点半径 $r$ 与振铃时长的铁律印证**：当 $Q = 35.0$ 时，极点半径逼近单位圆达 **`0.98220`**，面对一个 $100\,\mu\text{V}$ 的尖锐瞬态跳变，拖出了长达 **`420.0 ms`** 的 $50\text{ Hz}$ 衰减正弦伪波；将 $Q$ 压低至 $5.0$（$r = 0.88073$）虽将振铃缩短至 `120.0 ms`，却付出了挖空 `10.00 Hz` 宽频带的沉重代价。

---

### 实验 2：周期图方差不衰减证明与 0.5 秒极短窗双节律分辨对决

实测控制台输出如下：
```text
  [2A] White-Noise Periodogram Std (Theoretical PSD = 0.1280 uV^2/Hz):
       N =  250 samples ( 1.0 s) -> Empirical PSD Std = 0.1252 uV^2/Hz
       N = 4000 samples (16.0 s) -> Empirical PSD Std = 0.1268 uV^2/Hz (16x more data, ZERO variance reduction!)
  [2B] 0.50 s Short Window (Fs=100 Hz, N=50) Dual-Rhythm Resolution (10.0 Hz + 12.5 Hz, 100 Trials):
       Periodogram (Rect)       -> Peak/Valley Contrast =  +3.19 dB | Single-Trial Dual-Peak Rate =  65% | Noise Band CV = 0.960
       Welch (0.26s Hann x3)    -> Peak/Valley Contrast =  -0.42 dB | Single-Trial Dual-Peak Rate =   0% | Noise Band CV = 0.494
       Multitaper (NW=1.5, K=2) -> Peak/Valley Contrast =  -2.17 dB | Single-Trial Dual-Peak Rate =   0% | Noise Band CV = 0.718
       Burg AR(p=16 @ 100 Hz)   -> Peak/Valley Contrast =  +7.11 dB | Single-Trial Dual-Peak Rate =  99% | Noise Band CV = 0.950
       Burg AR(p=16 @ 500 Hz!)  -> Peak/Valley Contrast =  -9.89 dB | Single-Trial Dual-Peak Rate =   0% | Noise Band CV = 0.169
```

**硬核工程复盘**：
1. **卡方 $\chi^2(2)$ 理论与实测严丝合缝**：理论白噪声单边谱密度为 $2 \times 4^2 / 250 = 0.1280\,\mu\text{V}^2/\text{Hz}$，无论取 $1\text{ s}$（$N=250$）还是拉长 16 倍取 $16\text{ s}$（$N=4000$），实测周期图标准差始终钉死在 **`0.1252 ~ 0.1268 uV^2/Hz`**（等于均值本身）！
2. **BCI2000 在线 $0.50\text{ s}$ 短窗决胜局**：在仅有 $500\text{ ms}$ 观测时长、需分离 $10.0\text{ Hz}$ 与 $12.5\text{ Hz}$（频差 $\Delta f = 2.5\text{ Hz}$）的苛刻条件下：
   - **Welch** 虽把背景噪声变异系数（CV）压低了一半（`0.494`），但子窗缩短导致主瓣展宽，单试次双峰分辨成功率为 **`0%`**（峰谷差 `-0.42 dB`，中间反而鼓起）；**Multitaper** 同样因平顶平滑盒宽 $2f_W = 6.0\text{ Hz} > 2.5\text{ Hz}$ 将双峰熨平。
   - **`Burg AR(p=16 @ 100 Hz)` 一骑绝尘**：峰谷对比度高达 **`+7.11 dB`**，在 100 个含噪随机初相单试次中实现了惊人的 **`99%` 双峰清晰分离率**！
   - **生死级反例警示（最后一行 `Burg AR(p=16 @ 500 Hz!)`）**：完全相同的 $0.50\text{ s}$ 物理信号，仅仅因为采样率从 $100\text{ Hz}$ 换成了未降采样的 $500\text{ Hz}$ 且未调整阶数 $p=16$（模型记忆跨度从 $160\text{ ms}$ 缩水为 $32\text{ ms}$），峰谷对比度瞬间崩盘至 **`-9.89 dB`，双峰检出率跌至 `0%`**！这组对比数字足够让你在任何技术面中脱颖而出。

---

### 实验 3：复 Morlet 小波、ITPC 锁相诊断与分贝对数偏度消除

实测控制台输出如下：
```text
  [3A] Evoked 6 Hz Cue @ 0.25 s  : Total Power = +15.63 dB | ITPC = 0.970 (Phase-Locked! Chance=0.140)
  [3B] Induced 10 Hz Mu ERD      : Total Power =  -82.0% ( -7.60 dB) | ITPC = 0.196 (Non-Phase-Locked!)
       Single-Trial PowerFirst   : 10 Hz Baseline = 25.15 uV^2 -> MI =  4.52 uV^2 (Clear Mu rhythm & drop!)
       Rookie 'Average-First' Bug: 10 Hz Baseline =  1.52 uV^2 -> MI =  0.22 uV^2 (~98% rhythm destroyed by phase cancellation!)
  [3C] Induced 20 Hz Beta ERS    : Total Power = +280.8% ( +5.79 dB, 23.89 uV^2 vs ERP-only 0.26 uV^2) | ITPC = 0.093
  [3D] Single-Trial Distribution Skewness (2000 trials): Linear % Skewness = +8.543 (heavily right-skewed!) vs. Decibel dB Skewness = -0.048 (symmetric!)
  [3E] FFT Hilbert Analytic Envelope RMSE (interior) = 1.620e-03
```

**硬核工程复盘**：
1. **一张图看懂 Total Power 与 ITPC 联立判据**：
   - 在 $t = 0.25\text{ s}$ 视觉提示瞬间，$6\text{ Hz}$ 功率上升 `+15.63 dB` 且 **`ITPC = 0.970`**（远超 $K=40$ 瑞利随机均值 `0.140`），铁证锁定其为跨试次锁相的 **Evoked 诱发响应**；
   - 在运动想象期 `[0.70, 1.20] s`（$10\text{ Hz}$ 功率下降 **`-82.0% / -7.60 dB`**）与运动结束后 `[1.65, 1.85] s`（$20\text{ Hz}$ 功率反跳 **`+280.8% / +5.79 dB`**），对应的 ITPC 分别仅为 **`0.196`** 和 **`0.093`**（与随机水平无异），证明它们是纯粹的非锁相 **Induced 振荡调制**！一旦犯下“先求时域 ERP 再做小波”的新手错误，$25.15\,\mu\text{V}^2$ 的基线 $\mu$ 波和 $23.89\,\mu\text{V}^2$ 的 $\beta$ 反跳瞬间坍缩至 `1.52` 与 `0.26 uV^2` 的噪声残渣！
2. **偏度从 `+8.543` 到 `-0.048` 的质变**：2000 个单试次百分比特征呈现出极端偏斜（`+8.543`），直接喂给基于高斯等协方差假设的 LDA 分类器会严重拉偏超平面截距；而取 `10 * log10(P / B)` 后偏度降至 `-0.048`，分布完美对称。

---

### 实验 4：对称 FastICA 零延迟在线投影与抗突变 RLS 自适应去眼电

实测控制台输出如下：
```text
  [4A] FastICA Calibration (0..8s): Identified EOG IC #1 (|r|=0.999, kurt=5.2) & ECG IC #2 (kurt=7.2)
  [4B] Held-Out Online Stream (8..12s) Zero-Latency Spatial Projection P_clean = I - A_art W_art:
       Channel C3 SNR :  -1.06 dB (Raw) ->  +6.62 dB (Cleaned) | Gain =  +7.68 dB
       Channel Fz SNR :  -6.03 dB (Raw) -> +10.88 dB (Cleaned) | Gain = +16.91 dB
       Sample-by-Sample vs. Batch Max Diff = 5.151e-13 uV | Compute = 1.00 us/sample (0 ms delay!)
  [4C] Nonstationary EOG Coupling Jump (2x at t=6.0s), Post-Drift [7..12s] C3 SNR:
       Raw Corrupted =  -5.35 dB | Static Calibration =  +0.68 dB | Online RLS (lambda=0.996) = +11.45 dB
```

**硬核工程复盘**：
1. **严格防数据泄露时序切分**：FastICA 仅在 `[0, 8] s` 历史校准段上拟合，自动锁定超高斯眨眼源 IC `#1`（与参考眼电相关度 `0.999`，超额峰度 `5.2`）和尖锐心电 R 波源 IC `#2`（超额峰度高达 `7.2`）。
2. **零延迟单样本流式净化**：预计算 $6 \times 6$ 投影矩阵 $P_{\text{clean}} = I - A_{\text{art}} W_{\text{art}}$ 后，在完全未见过的 `[8, 12] s` 未来测试流上逐采样点乘算：单样本耗时仅约 **`1.00 us`**、群延迟严格 **`0 ms`**、与矩阵批处理逐点最大差异仅 **`5.151e-13 uV`**（浮点机器精度一致），使受重度污染的前额中线 `Fz` 信噪比从 `-6.03 dB` 飙升至 **`+10.88 dB`（净提升 `+16.91 dB`）**，运动区 `C3` 净提升 **`+7.68 dB`**！
3. **动态环境下的在线 RLS 救场**：当第 $6.0\text{ s}$ 模拟额头出汗导致眼电耦合系数突然翻倍后，静态校准系数立刻欠补偿（信噪比跌回 `+0.68 dB`），而遗忘因子 $\lambda = 0.996$ 的三抽头在线 RLS 在不到半秒内自动收敛至新增益，将后半段 `C3` 信噪比稳稳托举在 **`+11.45 dB`**！

---

## 三、今日动手拓展挑战（建议亲手改代码跑通验证）

1. **拓展挑战 A（寻找 Burg AR 的过拟合“谱峰分裂”临界点）**：  
   打开 `week02_lab_neural_dsp.py` 第 387 行，把 $F_s = 100\text{ Hz}, N = 50$ 下的 `order=16` 依次改为 `order=4`（严重欠拟合）、`order=16`（最优甜点）和 `order=38`（逼近样本长度 $N=50$ 的极端过拟合），观察背景噪声频段的变异系数 `Noise Band CV` 如何飙升，并尝试加入一行 `AIC(p) = N * np.log(sigma2) + 2 * p` 自动选出最优阶数！
2. **拓展挑战 B（体验固定循环数 vs. 自适应循环数 Morlet 小波）**：  
   在实验 3 第 519 行，将 `n_cycles = np.linspace(3.5, 8.5, freqs.size)` 改为全频段僵化常数 `n_cycles = np.full(freqs.size, 12.0)`，观察 $t = 0.25\text{ s}$ 处原本紧凑的 $6\text{ Hz}$ Theta 瞬态爆发在时间轴上被严重涂抹拉宽了多少倍，以及是否反向侵入了 `[-0.45, -0.15] s` 基线窗导致基线被污染！

---

## 四、第 2 周全周收官复盘：神经 DSP 知识拼图已就位！

回望这充实的 7 天，你已经建立起一套远超普通调包侠的工业级 **神经数字信号处理体系**：
- **滤波层（Day 1）**：懂相位线性度、懂 SOS 数值稳定、懂慢速 ERP `0.1 Hz` 红线与陷波器 $Q$ 值振铃代价；
- **静态谱估计层（Day 2）**：懂周期图 $\chi^2(2)$ 方差不收敛本质，能按窗口长短与带宽精准选用 Welch、DPSS Multitaper 或降采样 Burg $\text{AR}(p)$；
- **动态时频与锁相层（Day 3–4）**：精通 $O(N\log N)$ 复 Morlet 小波、FFT-Hilbert、对数 dB 偏度消除，绝不会犯“先时域平均毁灭 Induced ERD/ERS”或“忽视 ITPC 样本量瑞利底噪偏差”的低级错误；
- **多通道盲源净化与架构层（Day 5–6）**：吃透了 FastICA 非高斯最大化原理、MNE-Python 流式内存优化哲学，并掌握了 `$P_{\text{clean}}$ 零延迟空间投影 + 在线 RLS` 的真正在线化武器！

现在，请合上所有讲义，打开 [Week02_Daily_Exercises.md](../exercises/Week02_Daily_Exercises.md) 完成全部 21 道精编习题，随后对照 [Week02_Reference_Solutions.md](../exercises/Week02_Reference_Solutions.md) 逐题验收。下周（**第 3 周**），我们将正式运用这两周锤炼的物理与 DSP 利剑，全面攻克 **运动想象（MI）、稳态视觉诱发电位（SSVEP）与事件相关电位（P300）三大经典非侵入式 BCI 核心范式**！
