# 第 1 周：从神经元等效电路到脑机接口全栈闭环架构

欢迎进入第 1 周学习！本周是整个 12 周课程体系的**物理与工程地基**。我们将充分发挥你的 **EE（电路、电磁场、信号与系统、模数转换）** 与 **SWE（状态机、吞吐量与延迟预算、模块化接口）** 背景，在 7 天内完成从单个离子通道到 3072 通道脑机接口植入系统的认知贯通。

---

## 一、本周每日学习计划表（共计约 16.5–18 小时）

| 天数 | 建议时长 | 核心讲义 / 资料 | 学习重点与产出目标 |
| :--- | :--- | :--- | :--- |
| **Day 1** | 2.0 h | [Day01_BCI_Landscape_and_ITR.md](lectures/Day01_BCI_Landscape_and_ITR.md) | 掌握 Wolpaw 严格定义、六大闭环模块、侵入/半侵入/非侵入物理权衡；从香农离散对称信道推导出信息传输率（ITR）公式并掌握工程边界 |
| **Day 2** | 1.5–2.0 h | [Day02_Neuroanatomy_and_10_20_System.md](lectures/Day02_Neuroanatomy_and_10_20_System.md) | 建立皮层功能坐标图（BA4 M1、BA1-3 S1、BA17 V1、腹侧前中央回语音区）、新皮层 L1–L6 锥体细胞几何朝向及国际 10-20 导联空间规则 |
| **Day 3** | 2.0 h | [Day03_Membrane_Biophysics_and_HH_Model.md](lectures/Day03_Membrane_Biophysics_and_HH_Model.md) | 推导 Nernst 与 GHK 方程，吃透细胞膜并联 $RC$ 低通特性与 Hodgkin-Huxley 四维非线性常微分方程组，理解不应期决定的最高放电率极限 |
| **Day 4** | 2.0 h | [Day04_Synapses_Volume_Conduction_Multiscale.md](lectures/Day04_Synapses_Volume_Conduction_Multiscale.md) | 用准静态麦克斯韦方程与电流偶极子解释“为何头皮脑电主要反映突触后电位而非动作电位”，掌握 Spike/SBP/LFP/ECoG/EEG 全尺度定量参数 |
| **Day 5** | 2.0 h | [Day05_Acquisition_Hardware_Artifacts_Montage.md](lectures/Day05_Acquisition_Hardware_Artifacts_Montage.md) | 掌握电极 Randles 模型、CMRR 与阻抗失配、DRL 右腿驱动、TI ADS1299 vs. Intan RHD2132/2164 芯片对比、常见伪迹谱特征及重参考矩阵秩亏问题 |
| **Day 6** | 4.0 h | [Day06_Paper_Reading_Guide.md](lectures/Day06_Paper_Reading_Guide.md)<br>[Paper01_Musk_Neuralink_2019_Notes_CN.md](papers/Paper01_Musk_Neuralink_2019_Notes_CN.md)<br>[Paper02_Wolpaw_2002_and_Shih_2012_CN.md](papers/Paper02_Wolpaw_2002_and_Shih_2012_CN.md) | 精读 Neuralink (2019) 千通道系统白皮书结构化笔记与硬件规格剖析，对照研读 Wolpaw (2002) 与 Shih et al. (2012) 两篇学科奠基综述及其“问题/方法/边界”剖析 |
| **Day 7** | 4.0 h | [Day07_Code_Lab_and_Weekly_Synthesis.md](lectures/Day07_Code_Lab_and_Weekly_Synthesis.md)<br>[week01_lab_simulation.py](labs/week01_lab_simulation.py)<br>[Week01_Daily_Exercises.md](exercises/Week01_Daily_Exercises.md) | 动手运行并修改 Python 三合一仿真实验（HH 脉冲动力学、因果 vs. 零相位滤波延迟对比、ITR 权衡曲线），独立完成全部课后习题并对照 [参考答案](exercises/Week01_Reference_Solutions.md) 自检 |

---

## 二、本周通关能力自检清单（Checklist）

完成本周学习后，请确认你能够不翻阅资料回答以下核心问题：
- [ ] 为什么一个分类准确率高达 95%、但单次决策耗时 8 秒的二分类 BCI，其通信效率远低于准确率 80%、单次耗时 1 秒的 8 分类系统？（定量计算 ITR）
- [ ] 在国际 10-20 导联系统中，右手运动想象诱发的对侧感觉运动节律去同步（ERD）主要出现在 `C3` 还是 `C4`？双足运动想象为何出现在 `Cz` 附近？
- [ ] 单个神经元胞外动作电位幅值比单个突触后电位更大，为什么在头皮 EEG 上却几乎观测不到单个神经元的动作电位？
- [ ] 为什么头皮 EEG 放大器芯片（如 TI ADS1299）普遍采用 **24-bit $\Delta\Sigma$ ADC @ 250–1000 SPS**，而皮层内微电极芯片（如 Intan RHD2164 / Neuralink ASIC）却采用 **16-bit 或 10-bit ADC @ ~20–30 kSPS**？
- [ ] 对 $C$ 通道脑电信号做全脑共同平均参考（CAR）后，数据协方差矩阵的最大秩（Rank）是多少？直接对其求矩阵逆会发生什么故障？

---

## 三、💡 本周求职趣味项目灵感火花（Portfolio Spark #01）

> **灵感主题：「NeuroBench-Sim」—— 可交互神经元电生理与硬件伪迹数字孪生沙盒（Web / 桌面实时示波器）**  
> 在面试脑机接口公司的**系统软件或采集上位机研发岗**时，绝大多数候选人手里没有几万元的真脑电放大器来现场演示。但基于本周学到的物理规律，你可以构建一个**零硬件依赖、却高度符合真实物理定律的合成神经信号发生器与上位机示波器**：
> 1. **底层引擎**：实时耦合 Hodgkin-Huxley 脉冲群、多频段头皮 EEG 偶极子混叠（$\mathbf{x}(t)=L\mathbf{s}(t)$），并设置交互滑块实时注入“+80 mV 半电池直流漂移”、“接触阻抗失配引发的 50 Hz 共模干扰”、“前额眨眼 EOG”与“咬牙宽带 EMG”。
> 2. **实时工程亮点**：同屏分栏对比“无状态分块滤波崩溃画面” vs. “DF2T 状态保持滤波丝滑波形”，并实时滚动显示当前配置下的 **Wolpaw ITR 动态仪表盘**与**端到端延迟直方图**。这会直接向面试官证明你既懂底层模电/神经物理，又具备扎实的实时流软件可视化功底！

