# 第 7 周（第二阶段启动）：皮层内微电极采集、鲁棒脉冲检测、脉冲分选与脉冲频段功率（SBP）

欢迎进入课程体系的**第二阶段（Phase 2：侵入式与高带宽神经接口工程，Week 07 – Week 10）**！在前六周完成无创 EEG 信号处理、经典范式与黎曼/深度学习解码闭环后，本周我们将把空间分辨率直接推进三个数量级——从头皮厘米级宏观测微（$10\text{–}100\,\mu\text{V}$ 群体突触后电位）深入到大脑皮层第 V 层锥体神经元胞体身旁 **$50\text{–}140\,\mu\text{m}$** 的微米级现场，正面攻坚 **$30\text{ kHz}$ 宽带胞外动作电位（Extracellular Action Potentials / Spikes）** 的硬件物理界面、实时信号处理流水线、无监督脉冲分选算法，以及当代全植入无线低功耗临床系统的范式跃迁。

---

## 一、本周每日学习计划表（共计约 17.5–19 小时）

| 天数 | 建议时长 | 核心讲义 / 资料 | 学习重点与产出目标 |
| :--- | :--- | :--- | :--- |
| **Day 1** | 2.0–2.5 h | [Day01_Invasive_and_SemiInvasive_Electrode_Engineering.md](lectures/Day01_Invasive_and_SemiInvasive_Electrode_Engineering.md) | 贯通胞外负向双相脉冲物理起源与 $\sim 140\,\mu\text{m}$ 探测视界；横向拆解 Utah 硅针阵列、柔性聚酰亚胺丝（Neuralink / 脑虎 / 阶梯）、Neuropixels 有源 CMOS 探针、血管内支架 Stentrode（Synchron）、硬膜下薄膜 $\mu$ECoG（Precision）与硬膜外无线微创 NEO（清华/博睿康）；吃透血脑屏障破裂与胶质瘢痕包裹导致慢性失效的双重电磁机制 |
| **Day 2** | 2.0 h | [Day02_Broadband_30kHz_Processing_CMR_and_Spike_Filtering.md](lectures/Day02_Broadband_30kHz_Processing_CMR_and_Spike_Filtering.md) | 构建 $30\text{ kHz}$ 原始宽带双支路（LFP $<300\text{ Hz}$ 与 Spike $300\text{–}5000\text{ Hz}$）流处理架构；证明共同中值参考（CMR）为何能消除断线饱和与“幻影脉冲（Ghost Spikes）”；彻底排雷 Quiroga (2009) 经典相位失真陷阱——为何离线 `filtfilt` 训练出的脉冲模板上线遇到因果 IIR 滤波器会全线崩溃 |
| **Day 3** | 2.0 h | [Day03_Robust_Spike_Detection_Quiroga_MAD_and_NEO.md](lectures/Day03_Robust_Spike_Detection_Quiroga_MAD_and_NEO.md) | 定量推导高信噪比高发放率通道上传统均方根 $\hat{\sigma}_{\text{RMS}}$ 自膨胀漏检灾难；从标准正态分布逆累积分布函数 $\Phi^{-1}(0.75) \approx 0.67449$ 严格证明 Quiroga (2004) 中值绝对偏差（MAD）噪声估计器，掌握面向植入式芯片的 $O(1)$ 流式分位数跟踪器与非线性能量算子（NEO / Teager-Kaiser）的频幅联合平方律增强机制 |
| **Day 4** | 2.5 h | [Day04_Spike_Sorting_Wavelets_PCA_Clustering_and_Kilosort.md](lectures/Day04_Spike_Sorting_Wavelets_PCA_Clustering_and_Kilosort.md) | 拆解经典四阶段脉冲分选流水线：死区截取 $\rightarrow$ 亚采样抛物线/样条峰值对齐（消除 $33.3\,\mu\text{s}$ 采样相位抖动假簇）$\rightarrow$ PCA vs. Haar 小波 + KS 多模态特征优选 $\rightarrow$ GMM vs. 超顺磁聚类（SPC）；掌握 ISI 不应期违例率（$<1.5\text{ ms}$）与污染率换算；理解重叠脉冲（Overlapping Spikes）死结及现代 Kilosort GPU 时空模板匹配追踪反卷积原理 |
| **Day 5** | 2.0 h | [Day05_Clinical_Paradigm_Shift_Threshold_Crossings_and_SBP.md](lectures/Day05_Clinical_Paradigm_Shift_Threshold_Crossings_and_SBP.md) | 揭示当代临床运动/语音 BCI 为何普遍放弃在线单神经元分选：微动漂移、随机投影流形保持定理（Trautmann et al., 2019）与无分选阈值穿越（TC）；深入解析 Chestek 团队脉冲频段功率（SBP，$300\text{–}1000\text{ Hz}$ 全波整流 + $2\text{ kHz}$ 降采样）如何砍掉 $\sim 90\%$ 模拟前端与 ADC 功耗，并在低信噪比远端神经元上反超 $30\text{ kHz}$ 阈值法 |
| **Day 6** | 4.0 h | [Day06_Paper_Reading_Guide.md](lectures/Day06_Paper_Reading_Guide.md)<br>[Paper01_Nason_Chestek_2020_Spiking_Band_Power_Notes_CN.md](papers/Paper01_Nason_Chestek_2020_Spiking_Band_Power_Notes_CN.md)<br>[Paper02_Quiroga_2004_Wavelet_SPC_Spike_Sorting_CN.md](papers/Paper02_Quiroga_2004_Wavelet_SPC_Spike_Sorting_CN.md) | 逐段精读 Nason et al. & Chestek (2020, *Nature Biomedical Engineering*) 开源合规结构化精读笔记本，对照精研脉冲分选里程碑之作 Quiroga, Nadasdy, & Ben-Shaul (2004, *Neural Computation*) 官方摘要精译与 `wave_clus` 完整数学重构，打通离线神经科学与低功耗临床工程的认知边界 |
| **Day 7** | 4.0 h | [Day07_Code_Lab_and_Weekly_Synthesis.md](lectures/Day07_Code_Lab_and_Weekly_Synthesis.md)<br>[week07_lab_spikes_and_sbp.py](labs/week07_lab_spikes_and_sbp.py)<br>[Week07_Daily_Exercises.md](exercises/Week07_Daily_Exercises.md) | 动手运行纯 `numpy` 三合一皮层内仿真实验（高发放率下 MAD vs. RMS 稳健性实测、因果 IIR 失真与亚采样对齐 + Haar 小波分选及 ISI 不应期质检、低信噪比远端神经元下 Sorted vs. TC vs. 2 kHz SBP 连续速度解码对决），独立完成全部 21 道课后题并对照 [参考答案](exercises/Week07_Reference_Solutions.md) 自检 |

---

## 二、本周通关能力自检清单（Checklist）

完成本周学习后，请确认你能够不翻阅讲义独立回答以下硬核面试真题：
- [ ] 根据薄膜梁抗弯刚度公式 $D \propto E \cdot w \cdot h^3$，为什么将探针材料从硅（$E \approx 165\text{ GPa}$，厚 $100\,\mu\text{m}$）换成超薄聚酰亚胺（$E \approx 3\text{ GPa}$，厚 $5\,\mu\text{m}$），其弯曲刚度并非下降约 55 倍，而是暴降超过 **$4.4 \times 10^5$ 倍**？这又带来了什么外科植入代价？
- [ ] 在 64 通道微电极阵列上，若第 12 通道出现高幅值 $-600\,\mu\text{V}$ 神经元爆发或引线断裂满偏饱和，直接做共同平均参考（CAR）会在其余 63 个正常通道上制造什么假象？为什么共同中值参考（CMR）具有 $50\%$ 崩溃点（Breakdown Point）？
- [ ] 为什么离线用零相位双向滤波（`filtfilt`）会把真实的负-正双相胞外动作电位扭曲成“正-负-正”对称三相波？如果在离线用 `filtfilt` 提取模板、上线改用因果 `sosfilt` 实时匹配，会发生什么线上事故？
- [ ] 请徒手从标准正态分布 $Z \sim \mathcal{N}(0,1)$ 推导出 Quiroga 公式 $\sigma_n = \text{median}(|x| / 0.6745)$ 中的常数 $0.6745$，并写出无需缓存历史数组即可在植入式 ASIC 上追踪中值的单寄存器流式更新方程。
- [ ] 为什么即使不进行亚采样峰值对齐，同一个真实神经元在 $30\text{ kHz}$ 采样下也可能在 PCA 空间分裂成两个假聚类？为什么“方差最大的主成分方向”不一定等于“多神经元类别最可分的方向”？
- [ ] 既然无分选阈值穿越（TC）只需要每 $50\text{ ms}$ 发送几个比特的计数值，无线通信功耗已经很低了，为什么 Nason & Chestek (2020) 指出 TC 依然浪费了植入芯片约 **$90\%$** 的前端模拟放大与模数转换功耗，而 $300\text{–}1000\text{ Hz}$ 的 SBP 能够从物理根源解决它？

---

## 三、💡 本周求职趣味项目灵感火花（Portfolio Spark #07）

> **灵感主题：「SpikeScope-AudioLab」—— 30 kHz 皮层内微电极推进模拟器、听觉脉冲监听与实时分选质检台（WebAudio + WebGL / PyQt 交互工作台）**  
> 在真实的神经外科手术室（如帕金森 DBS 微电极记录定位核团）和侵入式电生理实验室里，电生理学家最经典的“第六感”工具其实是把 $300\text{–}5000\text{ Hz}$ 微电极宽带信号直接接入扬声器（**Audio Monitor**）：当微电极尖端推进到距离第 V 层锥体细胞 $150\,\mu\text{m} \to 40\,\mu\text{m}$ 时，背景热噪声的“沙沙白噪”中会突然爆发出清脆震撼的“噼啪爆米花声（Pop / Crackle）”！基于本周全套数学与算法，你可以毕业后打造一个让侵入式 BCI 面试官拍案叫绝的交互作品：
> 1. **三维虚拟皮层微推进器与 WebAudio 实时监听**：构建包含约 50 个三维随机排布神经元（锥体细胞宽波 + 中间神经元窄波 + 局部微血管）的皮层柱，用户转动鼠标滚轮以 $1\,\mu\text{m}$ 步进向下推进虚拟微电极（或 4 触点四极体 / Neuropixels 探针），实时按容积导体单极/偶极衰减定律合成 $30\text{ kHz}$ 宽带流并直接送入声卡实时播放！
> 2. **算法 A/B 实时盲测擂台**：同屏并列展示 ① 因果 IIR vs. 零相位滤波波形对比、② 传统 $\hat{\sigma}_{\text{RMS}}$ 阈值在高发放爆发时被“顶飞漏检” vs. 流式 MAD + NEO 稳如磐石、③ 开关“抛物线亚采样对齐”观察 PCA/Haar 小波散点簇瞬间收敛，并在右侧实时亮起 **ISI 不应期违例（$<1.5\text{ ms}$）红绿灯质检仪**与 **30 kHz TC vs. 2 kHz SBP 芯片模拟前端毫瓦级功耗表**。演示 3 分钟，你对侵入式信号链每一层的掌控力将一览无余！
