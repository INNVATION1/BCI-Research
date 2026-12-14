# BCI-Research：面向 EE + 软件工程师的脑机接口（BCI）12 周从零入门全栈课程库

![License: MIT + CC BY-NC-SA 4.0](https://img.shields.io/badge/License-MIT%20(Code)%20%2B%20CC%20BY--NC--SA%204.0%20(Docs)-blue)
![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)
![Zero Heavy Deps](https://img.shields.io/badge/Core%20Labs-Pure%20NumPy-013243?logo=numpy&logoColor=white)
![Status: Learn in Public](https://img.shields.io/badge/Progress-Week%2001%20Day%2002%20Active-brightgreen)

欢迎来到 **BCI-Research** 全栈知识库与实验工程仓！本仓库专为具备 **电子工程（EE）学术背景 + 软件开发工程师（SWE）从业经验**、以**系统入门脑机接口并成长为神经解码算法 / 实时闭环系统工程师**为目标的自学者打造。

> **全库交付规模**：**12 周完整模块 · 84 篇每日深度讲义 · 24 份顶刊文献精读与“问题 / 方法 / 边界”剖析（含 5 篇经出版商元数据核验的 CC-BY 开源论文全文完整中译 + 19 份原创中文结构化精读笔记） · 240+ 道每日习题与分步参考解析 · 12 套纯 `numpy` 即可直接运行的仿真实验脚本**。

---

## 一、关于本项目与“公开学习（Learn in Public）”声明

- **协作与编撰透明度**：本项目由一名 EE 出身的在职软件工程师基于自身转型学习路线设计架构，并借助 AI 工具协同完成一手文献元数据核验、讲义初稿整理与仿真代码脚手架搭建。**所有学术数据、公式与论文许可均经由 PubMed / PMC / DOI 一手来源核验，绝不杜撰闭源论文内容**；作者正按天逐篇精读、补充高精原创原理图、记录深度 `Q&A` 并持续修订勘误。
- **当前作者实测精读进度**：
  - ✅ **Week 01 · Day 01**：已完成精读 + 工业界实时闭环延迟真实案例调研与核验（见 [Day01 Q&A](Week_01_Foundations_and_BCI_System/qa/Day01_BCI_Landscape_and_ITR_QA.md)）
  - ✅ **Week 01 · Day 02**：已完成精读 + **2 张原创高精解剖/导联图解**与深度问答（见 [Day02 Q&A](Week_01_Foundations_and_BCI_System/qa/Day02_Neuroanatomy_and_10_20_System_QA.md)）
  - 📝 **Week 01 · Day 03 – Week 12**：全部讲义、合规论文笔记、习题与 12 套可运行纯 `numpy` 实验已完备并通过 CI 自动校验，将随学习节奏持续补图、勘误并补充真实公开数据集复现实验。

<details>
<summary>🖼️ <b>点击预览已产出的原创高精原理图（Week 01 Day 02）</b></summary>

#### 1. 新皮层六层微观构筑（L1–L6）、锥体细胞开放场 vs. 星状细胞闭合场与 BCI 记录深度
![新皮层六层微观构筑与BCI深度](Week_01_Foundations_and_BCI_System/assets/Day02_Neocortex_L1_L6_Pyramidal_Dipole.jpg)

#### 2. 国际 10–20 / 10–10 头皮脑电导联空间几何规范与四大 BCI 热点图谱
![国际10-20导联系统四视图](Week_01_Foundations_and_BCI_System/assets/Day02_International_10_20_System.png)

</details>

---

## 二、核心设计理念：发挥“EE + SWE”复合护城河

1. **用 EE 第一性原理直通电生理底层**：从细胞膜脂质双分子层电容、Hodgkin-Huxley 四维非线性电导微分方程、三维容积导体准静态泊松方程（$\mathbf{x}(t)=L\mathbf{s}(t)+\mathbf{n}(t)$），一直贯通到电极双电层 Randles 模型、右腿驱动（DRL）以及 **TI ADS1299（24-bit 直流耦合）vs. Intan RHD / Neuralink ASIC（片上模拟隔直超低功耗）** 的芯片架构权衡。
2. **打通“非侵入打底 → 侵入式前沿”算法主干**：
   - **第一阶段（Weeks 01–06）**：因果时频数字信号处理、MI / SSVEP / P300 / ErrP 范式机制、广义特征值空间滤波族（CSP / FBCSP / CCA / eTRCA / xDAWN）、对称正定（SPD）矩阵黎曼几何、紧凑深度网络（因果流式 `EEGNet`）与零标签跨被试迁移（欧氏对齐 `EA`），以及防信息泄露基准取证（`MOABB`）。
   - **第二阶段（Weeks 07–09）**：30 kHz 皮层内微电极宽带信号处理、Quiroga MAD 鲁棒脉冲检测、小波脉冲分选、低功耗脉冲频带功率（2 kSPS `SBP`）、闭环重校准卡尔曼滤波（`ReFIT-KF`）、神经流形（`LFADS`）、高速手写与双轨语音神经假体（`GRU + CTC + WFST/LLM`）及双向微电流刺激（`ICMS` 电荷平衡与 `ERAASR` 去伪迹）。
3. **筑牢 SWE 专属的“毫秒级实时闭环 + 医疗合规”壁垒**：
   - **第三阶段（Weeks 10–12）**：无锁/双映射零拷贝环形缓冲、Welford 抗单精度灾难性抵消在线归一化、`LSL` 四时间戳最小 RTT 滤波与晶振漂移线性回归、`BCI2000` vs. `BRAND`（Redis Streams 多进程异步图）架构、光电二极管硬件环回 P99 延迟测试、`EEG-BIDS` / `NWB` 数据标准、`IEC 60601-1` / `IEC 62304` 医疗安全联锁，以及求职作品集与技术面试全攻略。

---

## 三、12 周完整课程模块一键导航总表

全局学习路线与验收标准请先阅读：[00_Master_Plan_12_Weeks.md](00_Master_Plan_12_Weeks.md)

| 周次与阶段 | 模块导引与 7 天讲义入口 | 精读论文 01（标注许可类型） | 精读论文 02（经典拆解与横评） | 习题 / 解析 / 实验脚本 |
| :--- | :--- | :--- | :--- | :--- |
| **Week 01**<br>电生理与系统底座 | [Week_01 导引与讲义](Week_01_Foundations_and_BCI_System/README.md) · [Q&A](Week_01_Foundations_and_BCI_System/qa/Day02_Neuroanatomy_and_10_20_System_QA.md) | [Musk & Neuralink (2019) 千通道平台精读笔记](Week_01_Foundations_and_BCI_System/papers/Paper01_Musk_Neuralink_2019_Notes_CN.md) *(合规笔记 · 原文 CC BY-ND)* | [Wolpaw (2002) & Shih (2012)](Week_01_Foundations_and_BCI_System/papers/Paper02_Wolpaw_2002_and_Shih_2012_CN.md) | [习题](Week_01_Foundations_and_BCI_System/exercises/Week01_Daily_Exercises.md) · [解析](Week_01_Foundations_and_BCI_System/exercises/Week01_Reference_Solutions.md) · [Lab01](Week_01_Foundations_and_BCI_System/labs/week01_lab_simulation.py) |
| **Week 02**<br>神经 DSP 与时频 | [Week_02 导引与讲义](Week_02_Neural_DSP_and_Time_Frequency/README.md) | [Gramfort et al. (2013) MNE-Python 全文中译](Week_02_Neural_DSP_and_Time_Frequency/papers/Paper01_Gramfort_2013_MNE_Python_Full_CN.md) *(CC BY 3.0 全文)* | [Pfurtscheller & Lopes da Silva (1999) ERD/ERS](Week_02_Neural_DSP_and_Time_Frequency/papers/Paper02_Pfurtscheller_1999_ERD_ERS_CN.md) | [习题](Week_02_Neural_DSP_and_Time_Frequency/exercises/Week02_Daily_Exercises.md) · [解析](Week_02_Neural_DSP_and_Time_Frequency/exercises/Week02_Reference_Solutions.md) · [Lab02](Week_02_Neural_DSP_and_Time_Frequency/labs/week02_lab_neural_dsp.py) |
| **Week 03**<br>非侵入范式工程 | [Week_03 导引与讲义](Week_03_NonInvasive_BCI_Paradigms/README.md) | [Nakanishi et al. (2015) SSVEP-CCA 全文中译](Week_03_NonInvasive_BCI_Paradigms/papers/Paper01_Nakanishi_2015_CCA_SSVEP_Comparison_Full_CN.md) *(CC BY 4.0 全文)* | [Chen (2015 PNAS) & Farwell-Donchin (1988)](Week_03_NonInvasive_BCI_Paradigms/papers/Paper02_Chen_2015_PNAS_and_Farwell_1988_P300_CN.md) | [习题](Week_03_NonInvasive_BCI_Paradigms/exercises/Week03_Daily_Exercises.md) · [解析](Week_03_NonInvasive_BCI_Paradigms/exercises/Week03_Reference_Solutions.md) · [Lab03](Week_03_NonInvasive_BCI_Paradigms/labs/week03_lab_paradigms.py) |
| **Week 04**<br>空间滤波与黎曼几何 | [Week_04 导引与讲义](Week_04_Spatial_Filtering_and_Riemannian_Geometry/README.md) | [Congedo & Barachant (2013) 新一代黎曼 BCI 精读笔记](Week_04_Spatial_Filtering_and_Riemannian_Geometry/papers/Paper01_Congedo_Barachant_2013_Riemannian_BCI_Notes_CN.md) *(合规笔记)* | [Blankertz (2008), Barachant (2012) & Nakanishi (2018)](Week_04_Spatial_Filtering_and_Riemannian_Geometry/papers/Paper02_Blankertz_2008_Barachant_2012_Nakanishi_2018_CN.md) | [习题](Week_04_Spatial_Filtering_and_Riemannian_Geometry/exercises/Week04_Daily_Exercises.md) · [解析](Week_04_Spatial_Filtering_and_Riemannian_Geometry/exercises/Week04_Reference_Solutions.md) · [Lab04](Week_04_Spatial_Filtering_and_Riemannian_Geometry/labs/week04_lab_spatial_riemannian.py) |
| **Week 05**<br>深度网络与迁移对齐 | [Week_05 导引与讲义](Week_05_Deep_Learning_and_Transfer_Learning/README.md) | [He & Wu (2020) 欧氏空间数据对齐 EA 精读笔记](Week_05_Deep_Learning_and_Transfer_Learning/papers/Paper01_He_Wu_2020_Euclidean_Alignment_Notes_CN.md) *(合规笔记)* | [Lawhern et al. (2018) EEGNet 架构拆解](Week_05_Deep_Learning_and_Transfer_Learning/papers/Paper02_Lawhern_2018_EEGNet_Full_Breakdown_CN.md) | [习题](Week_05_Deep_Learning_and_Transfer_Learning/exercises/Week05_Daily_Exercises.md) · [解析](Week_05_Deep_Learning_and_Transfer_Learning/exercises/Week05_Reference_Solutions.md) · [Lab05](Week_05_Deep_Learning_and_Transfer_Learning/labs/week05_lab_eegnet_ea_transfer.py) |
| **Week 06**<br>防泄露取证与里程碑 | [Week_06 导引与讲义](Week_06_Phase1_Milestone_Benchmark_and_AntiLeakage/README.md) | [Jayaram & Barachant (2018) MOABB 精读笔记](Week_06_Phase1_Milestone_Benchmark_and_AntiLeakage/papers/Paper01_Jayaram_Barachant_2018_MOABB_Notes_CN.md) *(合规笔记)* | [统计显著性阈值与跨日评测准则拆解](Week_06_Phase1_Milestone_Benchmark_and_AntiLeakage/papers/Paper02_Statistical_Chance_and_CrossSession_Evaluation_CN.md) | [习题](Week_06_Phase1_Milestone_Benchmark_and_AntiLeakage/exercises/Week06_Daily_Exercises.md) · [解析](Week_06_Phase1_Milestone_Benchmark_and_AntiLeakage/exercises/Week06_Reference_Solutions.md) · [Lab06](Week_06_Phase1_Milestone_Benchmark_and_AntiLeakage/labs/week06_lab_anti_leakage_benchmark.py) |
| **Week 07**<br>皮层内记录与脉冲分选 | [Week_07 导引与讲义](Week_07_Intracortical_Recording_and_Spike_Sorting/README.md) | [Nason & Chestek (2020) 低功耗 SBP 精读笔记](Week_07_Intracortical_Recording_and_Spike_Sorting/papers/Paper01_Nason_Chestek_2020_Spiking_Band_Power_Notes_CN.md) *(合规笔记)* | [Quiroga et al. (2004) 小波与超顺磁脉冲分选](Week_07_Intracortical_Recording_and_Spike_Sorting/papers/Paper02_Quiroga_2004_Wavelet_SPC_Spike_Sorting_CN.md) | [习题](Week_07_Intracortical_Recording_and_Spike_Sorting/exercises/Week07_Daily_Exercises.md) · [解析](Week_07_Intracortical_Recording_and_Spike_Sorting/exercises/Week07_Reference_Solutions.md) · [Lab07](Week_07_Intracortical_Recording_and_Spike_Sorting/labs/week07_lab_spikes_and_sbp.py) |
| **Week 08**<br>群体编码与闭环卡尔曼 | [Week_08 导引与讲义](Week_08_Motor_Population_Coding_Kalman_and_Manifolds/README.md) | [Gilja & Shenoy (2012) ReFIT-KF 精读笔记](Week_08_Motor_Population_Coding_Kalman_and_Manifolds/papers/Paper01_Gilja_Shenoy_2012_ReFIT_KF_Notes_CN.md) *(合规笔记)* | [Georgopoulos (1986) & Pandarinath (2018 LFADS)](Week_08_Motor_Population_Coding_Kalman_and_Manifolds/papers/Paper02_Georgopoulos_1986_and_Pandarinath_2018_LFADS_CN.md) | [习题](Week_08_Motor_Population_Coding_Kalman_and_Manifolds/exercises/Week08_Daily_Exercises.md) · [解析](Week_08_Motor_Population_Coding_Kalman_and_Manifolds/exercises/Week08_Reference_Solutions.md) · [Lab08](Week_08_Motor_Population_Coding_Kalman_and_Manifolds/labs/week08_lab_kalman_refit_closed_loop.py) |
| **Week 09**<br>语音手写与双向刺激 | [Week_09 导引与讲义](Week_09_Speech_Handwriting_and_Bidirectional_BCI/README.md) | [Willett et al. (2023 Nature) 语音假体全文中译](Week_09_Speech_Handwriting_and_Bidirectional_BCI/papers/Paper01_Willett_2023_Speech_Neuroprosthesis_Full_CN.md) *(CC BY 4.0 全文)* | [Willett (2021 手写) & Metzger (2023 ECoG 语音分身)](Week_09_Speech_Handwriting_and_Bidirectional_BCI/papers/Paper02_Willett_2021_Handwriting_and_Metzger_2023_ECoG_Avatar_CN.md) | [习题](Week_09_Speech_Handwriting_and_Bidirectional_BCI/exercises/Week09_Daily_Exercises.md) · [解析](Week_09_Speech_Handwriting_and_Bidirectional_BCI/exercises/Week09_Reference_Solutions.md) · [Lab09](Week_09_Speech_Handwriting_and_Bidirectional_BCI/labs/week09_lab_ctc_speech_and_icms.py) |
| **Week 10**<br>毫秒级实时闭环工程 | [Week_10 导引与讲义](Week_10_RealTime_ClosedLoop_Software_Engineering/README.md) | [Ali & Pandarinath (2024) BRAND 闭环平台全文中译](Week_10_RealTime_ClosedLoop_Software_Engineering/papers/Paper01_Ali_Pandarinath_2024_BRAND_Platform_Full_CN.md) *(CC BY 4.0 全文)* | [Schalk (2004 BCI2000) & Kothe (2025 LSL)](Week_10_RealTime_ClosedLoop_Software_Engineering/papers/Paper02_Schalk_2004_BCI2000_and_Kothe_2025_LSL_CN.md) | [习题](Week_10_RealTime_ClosedLoop_Software_Engineering/exercises/Week10_Daily_Exercises.md) · [解析](Week_10_RealTime_ClosedLoop_Software_Engineering/exercises/Week10_Reference_Solutions.md) · [Lab10](Week_10_RealTime_ClosedLoop_Software_Engineering/labs/week10_lab_realtime_lsl_ringbuffer.py) |
| **Week 11**<br>数据标准与医疗合规 | [Week_11 导引与讲义](Week_11_Neurodata_Standards_Medical_Safety_and_Compliance/README.md) | [Pernet et al. (2019) EEG-BIDS 标准全文中译](Week_11_Neurodata_Standards_Medical_Safety_and_Compliance/papers/Paper01_Pernet_2019_EEG_BIDS_Full_CN.md) *(CC BY 4.0 全文)* | [Rübel (2022 NWB) & Shannon (1992 安全刺激模型)](Week_11_Neurodata_Standards_Medical_Safety_and_Compliance/papers/Paper02_Rubel_2022_NWB_and_Shannon_1992_Safety_CN.md) | [习题](Week_11_Neurodata_Standards_Medical_Safety_and_Compliance/exercises/Week11_Daily_Exercises.md) · [解析](Week_11_Neurodata_Standards_Medical_Safety_and_Compliance/exercises/Week11_Reference_Solutions.md) · [Lab11](Week_11_Neurodata_Standards_Medical_Safety_and_Compliance/labs/week11_lab_bids_nwb_and_safety_interlock.py) |
| **Week 12**<br>趣味作品集与面试决胜 | [Week_12 导引与讲义](Week_12_Capstone_Creative_Projects_and_Career_Playbook/README.md) | [Edelman & He (2019) 无创连续机械臂控制精读笔记](Week_12_Capstone_Creative_Projects_and_Career_Playbook/papers/Paper01_Edelman_He_2019_Continuous_Robotic_Arm_BCI_Notes_CN.md) *(合规笔记)* | [73 年 29 篇奠基文献演进图谱与三要素总表](Week_12_Capstone_Creative_Projects_and_Career_Playbook/papers/Paper02_Twelve_Week_Landmark_Atlas_and_Evolution_CN.md) | [面试真题](Week_12_Capstone_Creative_Projects_and_Career_Playbook/exercises/Week12_Daily_Exercises.md) · [解析](Week_12_Capstone_Creative_Projects_and_Career_Playbook/exercises/Week12_Reference_Solutions.md) · [Lab12](Week_12_Capstone_Creative_Projects_and_Career_Playbook/labs/week12_lab_end_to_end_capstone_prototype.py) |

---

## 四、🚀 两大独立实时脑机语音开源工程与求职作品集孵化（Monorepo + `git subtree` 双独立镜像仓）

除了 12 周基础理论与纯 `numpy` 仿真实验外，本仓库采用 **「母仓全量保留（Single Source of Truth） + `git subtree` 无损同步双独立镜像仓 + 三端主页双向互链」** 架构，完整开源了 **2 个既可在母仓内直接运行、亦可单独轻量克隆（自带独立 `.gitignore`、`LICENSE`、GitHub Actions `CI` 与全套单元测试）的实时流式脑机语音合成工程**：

| 子项目目录与独立镜像仓入口 | 核心技术路线与实测亮点 | 硬件兼容与极速上手 |
| :--- | :--- | :--- |
| **母仓目录**：[Project_NeuroVocal_Stream](./Project_NeuroVocal_Stream/README.md)<br>**独立镜像仓**：[`NeuroChimera-Stream`](https://github.com/INNVATION1/NeuroChimera-Stream) | **双流神经解码 × 物理声道 / 神经音素双合成闭环系统**<br>• `Stream A` 离散音素流（`GRU-CTC` + `< 2 ms` `CMUdict` 流式纠错；6-Sess `PER 9.33%` / `WER 15.97%`，全量 45-Sess 722 句 `PER 16.45%` / `WER 24.66%`）<br>• `Stream B` `50 Hz × 8D` 连续发声器官运动学直驱 **Rust/Wasm 2D 物理声道 (`CHIMERA`)**<br>• 横跨皮层内微电极（`B2T25`）、立体定向 `sEEG`（`Dutch-iBIDS`）与无创头皮 `EEG`（`KaraOne` 四档肌电消融） | 支持 **NVIDIA GPU (`CUDA`) / Apple Silicon (`MPS`) / 纯 `CPU`**<br>👉 含**零脑电数据 3 分钟浏览器实时 2D 物理声道动画 Demo**，详见 [Project_NeuroVocal_Stream/README.md](./Project_NeuroVocal_Stream/README.md) |
| **母仓目录**：[Project_NeuroFlow_Voice](./Project_NeuroFlow_Voice/README.md)<br>**独立镜像仓**：[`NeuroFlow-Voice`](https://github.com/INNVATION1/NeuroFlow-Voice)<br>**里程碑状态**：`🏁 v5.1.0 正式封版`<br>**开源权重**：[🤗 `v5`](https://huggingface.co/TYTYZhu/NeuroFlow-Voice-v5) · [🤗 `Clinical-iEEG`](https://huggingface.co/TYTYZhu/NeuroFlow-Voice-v5-Clinical-iEEG) · [🤗 `v6-v7`](https://huggingface.co/TYTYZhu/NeuroFlow-Voice-v6-v7)<br>**在线推理**：[🧠 `HF Space Live Demo (3-Modality WASM)`](https://huggingface.co/spaces/TYTYZhu/NeuroFlow-Voice-v5-Demo) | **多头因果神经编码 × 45D `SAPPI` × 160 人 `2-Step MeanFlow` 实时脑机语音系统（`🏁 v5.1.0 正式封版`）**<br>• **`v5` 核心主干（`Plan A` 双锚点）**：`B2V25` Raw `PER 9.71%`（留出日 `day195` 25 句 `8.51%`），`Mode S2` **`Text WER 6.03%`** / 女声 2-Step **`Whisper WER 9.98%`**，零 LM `Mode S1-Dense` **`33.62 ms / Whisper 40.68%`**<br>• **`v5 × Universal Brain` 临床 `iEEG` 新主线（[09 白皮书](./Project_NeuroFlow_Voice/09_V5_UniversalBrain_Clinical_iEEG_Report.md)）**：100% 冻结复用 `v5` `100h` 声学底座 + Meta `113k` 小时脑基座微调与 `0.0 ms` 零泄露因果蒸馏（CPU ONNX `6.54–7.21 ms`），在 `Angrick 2025` `128-ch` ALS `50words` 上达成 **`57.67% WER / 66.28% PER`**（较从零训练 **`-12.00 / -10.97 pp`**，`25%` 低数据 **`-16.69 pp PER`**），在 `Dutch` 10 人 `3D-sEEG` 未见新脑（`sub-03 / sub-08`）与 `Bouchard 2013` `256-ch` vSMC `EC2`（**`63.36% PER / 47.45%` 帧准确率，`+5.74 pp`**）上全面胜出<br>• **`v5.1` 可追溯消融、15 脑 `3D-MNI`、空间标度律与 `$0` 三模态 WASM 升级（[10 白皮书](./Project_NeuroFlow_Voice/10_V5_1_TimeDecoupled_MultiCohort_iEEG_Report.md)，`🏁 v5.1.0 正式封版`）**：严格 `val` 门控贪心链 `A0→A3` 在 `Angrick 50words` 上借仅训练集梅尔 Viterbi 对齐实现 `A2 test_PER 66.22%`（`-10.86 pp vs A0`）与 `A3 val_PER 69.48%`；`12` 脑共享 `B1` 零样本迁移未见 `GP33 80.67% PER`（10 试次 `C→V MAE -90.88 ms`）与 `sub-03`（10 词 `-7.54 pp PER / +9.42 pp AUROC`）；`12 mm` 稀疏 `18` 导 `UBM` 空间补偿 **`+35.59 pp`** 反超 `128` 导从零训练 `7.48 pp`；`INT8 Q8` `3.61×` 压缩至 **`13.87–13.91 MB` / `2.70–3.34 ms P50`**（`4/4` 零泄露与 `≤ 0.34 pp WER`，`3/4` 贪心 `PER` 并诚实披露无音频 `Bouchard A1`、`B2` 跨语种软靶标冲突与 `GP31` 量化边界），配套零服务器成本三模态 + `50 FPS 3D MNI` 浏览器 WASM Space；鉴于当前全球公开临床 `ECoG/sEEG` 仅含孤立词/音节短会话而无多小时公开英文连续句语料，项目正式封版定格于 `v5.1.0`（未来 `v6+` 临床连续句迭代待 `>= 3–5 h` 开源连续句临床 `iEEG` 发布后启动）<br>• *历史边界探索反思归档（`v6 / v7`）*：坦诚复盘在单一微电极患者 `T15` 小样本上叠加副语言残差（`WER 9.98% -> 17.04%`）、无监督自愈（`-0.53 pp` 宏平均）及 `125k` 纯默想直接合成（`88.99% WER`）的边际收益递减教训（详见子仓导航复盘与 [07](./Project_NeuroFlow_Voice/07_V6_Expressive_And_SelfHeal_Report.md) / [08](./Project_NeuroFlow_Voice/08_V7_InnerSpeech_And_Privacy_Report.md) 归档报告） | 支持 **NVIDIA GPU (`CUDA`) / Apple Silicon (`MPS`) / 纯 `CPU`**<br>👉 含 [**在线脑电合成试听页**](https://innvation1.github.io/NeuroFlow-Voice/#v5-ubm-ieeg-demo) 与全套零泄露单测，详见 [Project_NeuroFlow_Voice/README.md](./Project_NeuroFlow_Voice/README.md) |

此外，每篇核心讲义均嵌入了 **「💡 求职项目灵感火花（Portfolio Spark）」**，并在 [Week 12 Day 01 蓝图手册](Week_12_Capstone_Creative_Projects_and_Career_Playbook/lectures/Day01_Creative_Portfolio_Menu_Six_Showstopper_Projects.md) 中提供 **6 套可落地作品集方案**（另见架构设计文档 [Project_NeuroVocal_Stream/00_Architecture_Design.md](Project_NeuroVocal_Stream/00_Architecture_Design.md) 与 [Project_NeuroFlow_Voice/00_Architecture_Spec.md](Project_NeuroFlow_Voice/00_Architecture_Spec.md)）：

1. **MindArcade（零校准脑控街机）**：10 秒静默 `OnlineEA` 热启动 + 黎曼 / SSVEP + `LSL` 实时 P99 延迟 HUD。
2. **AI-ErrP Co-Pilot（脑电潜意识纠错副驾）**：捕获用户目睹 AI 犯错后 $250\text{ ms}$ 内单试次 ErrP 自动触发 `<Undo>`。
3. **MindScribe-LLM / NeuroChimera-Stream / NeuroFlow-Voice（实时流式脑机语音假体）**：对接公开 `NWB` / `HDF5` 语音脑电数据集实现毫秒级流式音素解码与高自然度实时发声。
4. **CursorArena（闭环光标与神经漂移自愈沙盘）**：现场注入 $40\%$ 微电极漂移，直观对比传统卡尔曼与 `ReFIT-KF` 自愈。
5. **NeuroBus-ZeroCopy（微秒级共享内存神经流总线）**：POSIX `shared_memory` 无锁 SPSC 环形缓冲 + `LSL` 晶振漂移回归 + `IEC 62304` 安全看门狗。
6. **Continuous-NeuroArm-3D（无创皮层溯源连续机械臂追逐）**：最小范数皮层溯源核 + 状态空间平滑驱动虚拟机械臂。

---

## 五、快速开始与全仓自动化自检（Quickstart & CI）

### 1. 30 秒跑通 12 周纯 NumPy 仿真实验（零重型依赖、无需 GPU）

全部 12 周实验脚本仅依赖 **Python 3.9+ 与 `numpy`**：

```bash
# 克隆仓库
git clone https://github.com/INNVATION1/BCI-Research.git
cd BCI-Research

# 方式 A：使用标准 venv + pip（通用）
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 方式 B：使用 uv（极速推荐）
# uv venv .venv && source .venv/bin/activate && uv pip install -r requirements.txt

# 运行全仓自动化检查（隐私检查 + 断链检查 + 版权白名单检查 + 全部 12 周仿真实验）
python3 scripts/verify_repo.py

# 单独运行任意一周实验（例如第 12 周全栈闭环原型引擎）
python3 Week_12_Capstone_Creative_Projects_and_Career_Playbook/labs/week12_lab_end_to_end_capstone_prototype.py
```

如需在课程实验中进一步读取真实公开 EEG / NWB 数据集或绘图，可按需安装可选依赖 `pip install -r requirements-optional.txt`。

### 2. 运行两大实时脑机语音子项目与本地 `git subtree` 双镜像同步

两个实战工程均使用各自子目录内的独立虚拟环境（`pyproject.toml`），互不干扰：

* **体验双流物理声道 / 神经音素语音合成**：进入 `cd Project_NeuroVocal_Stream`（或独立克隆 [`NeuroChimera-Stream`](https://github.com/INNVATION1/NeuroChimera-Stream)），按 [Project_NeuroVocal_Stream/README.md](./Project_NeuroVocal_Stream/README.md) 三档指南运行。
* **体验真人多说话人 `1-Step MeanFlow` 与跨月/跨被试脑机语音合成**：进入 `cd Project_NeuroFlow_Voice`（或独立克隆 [`NeuroFlow-Voice`](https://github.com/INNVATION1/NeuroFlow-Voice)），按 [Project_NeuroFlow_Voice/README.md](./Project_NeuroFlow_Voice/README.md) 三档指南运行。
* **Google Colab GPU（L4 / A100）云端一键并行复现**：提供开箱即用 Notebook [Colab_GPU_Full_Reproduction.ipynb](./notebooks/Colab_GPU_Full_Reproduction.ipynb)、并行编排器 [colab_reproduce_all.py](./scripts/colab_reproduce_all.py) 与完整操作手册 [Colab_GPU_Cloud_Reproduction_Guide.md](./docs/Colab_GPU_Cloud_Reproduction_Guide.md)（支持 Drive 预处理缓存分类归档与双工程 GPU 并行执行）。
* **一键在本地切分/同步 2 个独立镜像分支（默认纯本地操作，不推送远程仓库）**：
  ```bash
  # 自动校验独立仓无断链/无越界引用，并更新本地分支 subtree/neurovocal-stream 与 subtree/neuroflow-voice
  bash scripts/sync_subtrees.sh
  ```

---

## 六、开源许可与学术版权合规声明（Licensing & Copyright）

本仓库严格执行**双协议 + 学术版权零越界规范**（详见根目录 [LICENSE](LICENSE)）：

- **全部实验与验证代码（`*.py`、`scripts/`、`.github/`）**：采用 **[MIT License](LICENSE-CODE)**，欢迎自由复用与二次开发。
- **原创讲义、习题、Q&A、架构设计与原创配图**：采用 **[CC BY-NC-SA 4.0](LICENSE-DOCS)**（署名-非商业性使用-相同方式共享 4.0 国际许可）。
- **第三方论文合规策略**：
  - 仅对经出版商 XML / 官网明确核验为 **CC BY 3.0 / CC BY 4.0** 的 5 篇开放获取论文提供中文全文学习译本（文首均完整保留原作者署名、DOI 与原 CC-BY 协议，并沿用原协议）。
  - 对于 **CC BY-ND**（如 Neuralink 2019 *JMIR*）、**arXiv 默认非独占许可**、**NIH/PMC 非 CC-BY 稿件**以及 **Elsevier / IEEE / Nature / Science / PNAS / MIT Press** 等受版权保护文献，本仓库**绝不公开转载全文译本或闭源摘要逐字原文**，仅提供 100% 原创中文结构化精读笔记、数学公式重构与官方 DOI / PubMed / PMC / arXiv 直达链接。

欢迎通过 Issue 或 Pull Request 参与勘误与共建，详见 [CONTRIBUTING.md](CONTRIBUTING.md)。
