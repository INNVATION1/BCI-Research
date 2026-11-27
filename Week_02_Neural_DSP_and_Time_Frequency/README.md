# 第 2 周：神经数字信号处理（Neural DSP）——因果滤波、非平稳谱估计、时频分析与盲源分离

欢迎进入第 2 周学习！如果说第 1 周帮我们打通了“从离子通道到 ADC 芯片”的硬件物理底座，那么本周则是连接**原始微伏级电压流**与**下游机器学习解码器**的咽喉要道——**神经数字信号处理（Neural Digital Signal Processing, Neural DSP）**。

许多拥有传统通信/语音 DSP 或通用机器学习背景的工程师刚进入脑机接口行业时，常犯一个致命错误：把脑电（EEG/LFP/ECoG）当成平稳正弦波或普通音频来处理——随手套一个 `1.5 Hz` 高通滤波器结果把慢速 P300 扭曲成虚假的负正双相波；在 `0.5 s` 实时滑动窗上硬套分段 Welch 导致相邻节律彻底糊成一团；或者先把 40 个试次时域求平均再算频谱，结果把运动想象最核心的诱导型去同步（Induced ERD）彻底抵消归零！本周我们将从数学第一性原理与生产级流式工程视角，一次性清扫全部信号处理暗礁。

---

## 一、本周每日学习计划表（共计约 16.5–18 小时）

| 天数 | 建议时长 | 核心讲义 / 资料 | 学习重点与产出目标 |
| :--- | :--- | :--- | :--- |
| **Day 1** | 2.0 h | [Day01_FIR_IIR_Filtering_and_Ringing_Pitfalls.md](lectures/Day01_FIR_IIR_Filtering_and_Ringing_Pitfalls.md) | 掌握 FIR（窗函数法 / Parks-McClellan 严格线性相位）与 IIR（Butterworth / Chebyshev / Bessel）选型准则；吃透高通截止频率过高捏造虚假 ERP 旁瓣的物理机制（Luck, 2014）及 50/60 Hz 陷波器极点半径、Q 值与瞬态振铃时长的定量权衡 |
| **Day 2** | 2.0 h | [Day02_Nonstationary_PSD_Welch_Multitaper_AR.md](lectures/Day02_Nonstationary_PSD_Welch_Multitaper_AR.md) | 严格证明原始周期图方差不随 $N$ 衰减的不一致性；精通 Welch 加窗重叠平均、Slepian 离散长球序列多锥度谱（DPSS Multitaper，$K = 2NW - 1$）以及面向 $0.25\text{–}0.5\text{ s}$ 在线极短窗的 Yule-Walker / Burg 最大熵自回归谱 $\text{AR}(p)$（BCI2000 标准算法） |
| **Day 3** | 2.0 h | [Day03_Time_Frequency_STFT_Morlet_Hilbert.md](lectures/Day03_Time_Frequency_STFT_Morlet_Hilbert.md) | 掌握海森堡-加博尔时频不确定性下界 $\sigma_t \sigma_f \ge \frac{1}{4\pi}$；推导动态循环数复 Morlet 小波 $n_{\text{cycles}} = 2\pi f \sigma_t$ 与 $O(N\log N)$ 快速频域卷积（Cohen, 2014）；利用 FFT 解析信号与 Hilbert 变换提取瞬时包络、瞬时相位及相位-幅值耦合（PAC） |
| **Day 4** | 2.0 h | [Day04_ERD_ERS_and_Phase_Coherence_ITPC.md](lectures/Day04_ERD_ERS_and_Phase_Coherence_ITPC.md) | 吃透 Pfurtscheller & Lopes da Silva (1999) 的 ERD/ERS 定量管线；严格对比百分比基线归一化（右偏态分布陷阱）与分贝（dB）对数变换；用试次间相位一致性（ITPC）彻底厘清锁相诱发响应（Evoked）与非锁相诱导振荡（Induced） |
| **Day 5** | 2.0 h | [Day05_Blind_Source_Separation_ICA_and_Online_Artifact_Removal.md](lectures/Day05_Blind_Source_Separation_ICA_and_Online_Artifact_Removal.md) | 从鸡尾酒会线性混叠 $X = AS$ 出发，理解为何 PCA 白化后仍差一个正交旋转矩阵 $U$，推导基于非高斯性最大化（峰度/负熵）的 FastICA 不动点迭代；掌握眼电/心电/肌电独立成分拓扑判读，以及**零延迟在线空间投影矩阵 $P_{\text{clean}} = I - A_{\text{art}}W_{\text{art}}$ 与递归最小二乘（RLS）自适应滤波部署** |
| **Day 6** | 4.0 h | [Day06_Paper_Reading_Guide.md](lectures/Day06_Paper_Reading_Guide.md)<br>[Paper01_Gramfort_2013_MNE_Python_Full_CN.md](papers/Paper01_Gramfort_2013_MNE_Python_Full_CN.md)<br>[Paper02_Pfurtscheller_1999_ERD_ERS_CN.md](papers/Paper02_Pfurtscheller_1999_ERD_ERS_CN.md) | 逐段精读神经电生理开源工业标准 `MNE-Python` 架构奠基论文（Gramfort et al., 2013）完整中译本，对照研读 ERD/ERS 神经生理圣经（Pfurtscheller & Lopes da Silva, 1999）的官方摘要精译与数学体系重构 |
| **Day 7** | 4.0 h | [Day07_Code_Lab_and_Weekly_Synthesis.md](lectures/Day07_Code_Lab_and_Weekly_Synthesis.md)<br>[week02_lab_neural_dsp.py](labs/week02_lab_neural_dsp.py)<br>[Week02_Daily_Exercises.md](exercises/Week02_Daily_Exercises.md) | 动手运行纯 `NumPy` 从零实现的四合一神经 DSP 基准实验（高通伪瓣量化、0.5s 短窗 Burg AR vs. Welch/Multitaper、Morlet 小波 + ITPC、对称 FastICA 零延迟在线投影 + RLS 自适应去眼电），闭卷完成全周习题并核对 [参考答案](exercises/Week02_Reference_Solutions.md) |

---

## 二、本周通关能力自检清单（Checklist）

完成本周学习后，请确认你能够不翻阅资料回答以下技术面试高频问题：
- [ ] 对单相正偏转的 P300 慢波误用 `1.5 Hz` 高通滤波（无论是离线零相位 `filtfilt` 还是在线因果 IIR），会在主峰前后捏造出什么样的虚假电位？为什么因果高通滤波反而会让波形峰值出现“相位超前（时间提前）”？
- [ ] 为什么把单段采集点数从 $N = 250$ 增加到 $N = 4000$，原始周期图（Periodogram）在白噪声频点上的估计方差完全不会减小？在线运动想象系统仅有 $0.5\text{ s}$ 数据窗时，为什么 Burg 自回归谱 $\text{AR}(p)$ 要先对高采样率信号做降采样（Decimation）？
- [ ] 在复 Morlet 小波时频分解中，如果固定小波持续时长 $\sigma_t$ 不变，它退化成了什么变换？为什么工程上通常令循环数 $n_{\text{cycles}}$ 随频率 $f$ 从 $3\text{–}4$ 递增至 $8\text{–}12$？
- [ ] 为什么先对 40 个试次求时域平均得到 ERP、再对 ERP 做小波变换，会导致运动想象的 $10\text{ Hz}$ $\mu$ 节律去同步（ERD）和运动后 $\beta$ 反跳（ERS）彻底消失？
- [ ] 独立成分分析（ICA）通常需要数秒至数十秒数据做迭代批优化，那么在要求延迟 $< 5\text{ ms}$ 的在线闭环 BCI 中，如何利用离线校准好的 $(A, W)$ 对每一个新到达的时间采样点实现 $O(C^2)$ 零延迟伪迹剔除？如果佩戴过程中出汗导致眼电耦合系数突变 2 倍，固定空间投影失效时该用什么自适应算法救场？

---

## 三、💡 本周求职趣味项目灵感火花（Portfolio Spark #02）

> **灵感主题：「NeuroSynth-Live」—— 实时脑波交响与多频段专注度三维瀑布流声景台（WebAudio / WebGL + 零延迟神经 DSP 引擎）**  
> 在面试消费级脑机交互（如强脑科技 BrainCo、柔灵科技）或医疗神经反馈产品岗时，面试官最怕看到枯燥的静态折线图。等学完 12 周课程后，你可以利用本周掌握的核心算法打造一个极具视听震撼力的实时交互作品：
> 1. **零延迟声画闭环引擎**：后端用状态保持因果滤波器组 + 在线 **RLS / 预校准 FastICA 空间投影矩阵 $P_{\text{clean}}$** 实时剥离眨眼巨浪（甚至可以把剥离出来的眨眼独立成分映射为重低音鼓点 Kick Drum 彩蛋！），再用 **$0.4\text{ s}$ 滑窗 Burg 最大熵 $\text{AR}(16)$ 谱**与 **FFT-Hilbert 包络跟踪器**以 $25\text{ Hz}$ 帧率输出枕叶 $\alpha$（8–13 Hz 冥想松弛度）、额中线 $\theta$（4–7 Hz 深度内省）与感觉运动 $\beta/\theta$ 专注比。
> 2. **三维时频瀑布流与生成式环境音乐**：前端用 WebGL 渲染可旋转三维时频地形瀑布（支持一键切换 STFT 固定窗 vs. 动态循环数 Morlet 小波对比分辨率差异），并通过 WebAudio 合成器将实时 dB 归一化频带能量映射为大调和弦泛音厚度与混响空间感——闭上双眼 2 秒钟，枕叶 $\alpha$ 节律同步（ERS）瞬间点亮金色山峰并奏响温暖的合成器弦乐！这一项目能让你在 3 分钟演示内把相位保真、短窗高分辨谱估计与零延迟盲源去噪讲得淋漓尽致。
