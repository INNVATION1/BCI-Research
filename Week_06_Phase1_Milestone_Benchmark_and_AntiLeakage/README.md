# 第 6 周（第一阶段里程碑）：可信基准评测、信息泄露取证与准在线流式解码架构

欢迎来到第 6 周——这也是整个 12 周课程体系**第一阶段（Phase 1：神经电生理物理基础、无创脑机接口全范式与流形/深度解码）的收官里程碑周**！

在前五周掌握了各类强大解码器之后，本周我们将解决决定你能否通过头部 BCI 企业终面、以及你写的算法上线后究竟是“稳如泰山”还是“当场归零”的核心工程分水岭：**如何揪出让离线准确率虚高至 98% 的五大信息泄露死罪？如何用精确二项分布与非参数元分析建立无懈可击的统计证据？如何避开微伏级脑电的 INT8 定点量化灭绝陷阱，并用软件 API 契约构建微秒级（$< 1\text{ ms}$）零泄露准在线流解码引擎？**

---

## 一、本周每日学习计划表（共计约 18.0 小时）

| 天数 | 建议时长 | 核心讲义 / 资料 | 学习重点与产出目标 |
| :--- | :--- | :--- | :--- |
| **Day 1** | 2.0 h | [Day01_Five_Deadly_Data_Leakage_Sins_in_BCI_Research.md](lectures/Day01_Five_Deadly_Data_Leakage_Sins_in_BCI_Research.md) | 法医级拆解脑电五大信息泄露死罪（切分前全局 CSP/EA、`90%` 重叠窗随机 K-Fold、`filtfilt` 跨边界涂抹、Li et al. 2021 分块采集慢漂移时钟效应、眼电/肌电伪迹混杂及 Haufe 正向激活模式审计） |
| **Day 2** | 2.0 h | [Day02_Trustworthy_Evaluation_Protocols_and_Statistics.md](lectures/Day02_Trustworthy_Evaluation_Protocols_and_Statistics.md) | 掌握会话内时序切分、跨会话与因果零样本 LOSO 三级协议；推导 Cohen's $\kappa$ 并辨析异步检测下 ROC-AUC vs. PR-AUC/FP-per-hour 陷阱；证明小样本精确二项随机阈值（Müller-Putz 2008）与 MOABB 加权 Stouffer 元分析 |
| **Day 3** | 2.0 h | [Day03_Edge_Deployment_Quantization_and_Microbenchmarking.md](lectures/Day03_Edge_Deployment_Quantization_and_Microbenchmarking.md) | 掌握 `[C, T]` 缓存友好内存布局、`float32` 协方差条件数平方陷阱、EEGNet 推理期 BatchNorm 无损折叠、微伏脑电直接 `INT8`/`FP16` 量化的死区与溢出机理（及 EA 白化救场），建立 P50/P95/P99 微秒级测试规范 |
| **Day 4** | 2.0 h | [Day04_Modular_Decoder_SDK_Architecture_Design.md](lectures/Day04_Modular_Decoder_SDK_Architecture_Design.md) | 设计“三平面分离”防泄露解码 SDK：冻结校准工件 `FrozenModelArtifact`、纯因果逐包入口 `process_stream_chunk`、黎曼土豆伪迹门控、施密特驻留消抖冷却状态机及 `PseudoOnlineReplayEngine` 回放竞技场 |
| **Day 5** | 2.0 h | [Day05_Phase1_Grand_Comparison_CSP_Riemannian_EA_EEGNet.md](lectures/Day05_Phase1_Grand_Comparison_CSP_Riemannian_EA_EEGNet.md) | 横向贯通 `FBCSP`、`CCA/eTRCA`、`xDAWN`、`黎曼切空间` 与 `EA + EEGNet` 的 8 维工业选型矩阵；用矩阵左极分解定理严格证明无监督 EA 的对称形变消除能力与正交置换盲区 |
| **Day 6** | 4.0 h | [Day06_Paper_Reading_Guide.md](lectures/Day06_Paper_Reading_Guide.md)<br>[Paper01_Jayaram_Barachant_2018_MOABB_Notes_CN.md](papers/Paper01_Jayaram_Barachant_2018_MOABB_Notes_CN.md)<br>[Paper02_Statistical_Chance_and_CrossSession_Evaluation_CN.md](papers/Paper02_Statistical_Chance_and_CrossSession_Evaluation_CN.md) | 结合 Jayaram & Barachant (2018) *MOABB* 275 人跨数据集基准精读笔记；对照研读 Barachant (2012) 黎曼流形、Blankertz (2008) 空间滤波秘诀与小样本统计显著性精确查表体系 |
| **Day 7** | 4.0 h | [Day07_Code_Lab_and_Weekly_Synthesis.md](lectures/Day07_Code_Lab_and_Weekly_Synthesis.md)<br>[week06_lab_anti_leakage_benchmark.py](labs/week06_lab_anti_leakage_benchmark.py)<br>[Week06_Daily_Exercises.md](exercises/Week06_Daily_Exercises.md) | 运行并剖析纯 `numpy` 第一阶段里程碑三合一实验（纯粉红噪声伪造 98%–100% 泄露复现、精确二项/置换阈值生成、三级准在线微秒级算法大横评），闭卷完成 21 道考核题并核对 [参考答案](exercises/Week06_Reference_Solutions.md) |

---

## 二、第一阶段毕业通关能力自检清单（Phase 1 Graduation Checklist）

在迈入第 7 周侵入式微电极脑机接口之前，请确认你能够不翻阅讲义、条理清晰地回答以下终面级核心问题：

- [ ] **【泄露取证】** 给一段真实互信息严格为 $0$ 的多通道 $1/f$ 粉红噪声切取 $90\%$ 重叠滑动窗口，即便把归一化与分类器训练严格关在交叉验证折内，为什么 `KFold(shuffle=True)` 依然能让近邻/非线性分类器跑出接近 $100\%$ 的准确率？
- [ ] **【范式防坑】** 什么是 **Block-Design Temporal Drift Confound（分块采集时间漂移混杂，Li et al., 2021）**？为什么在采集训练数据时必须将不同类别做伪随机交错排列？
- [ ] **【伪迹防伪】** 为什么绝对不能直接画空间滤波器权重向量 $\mathbf{w}$ 的头皮地形图来证明信号源自运动皮层？写出 **Haufe 正向激活空间模式矩阵 $A$** 的精确线性代数公式。
- [ ] **【统计红线】** 在 $n = 40$ 个独立测试试次的二分类脑机接口实验中，某候选人跑出了 $60.0\%$ 的准确率并声称“优于 $50\%$ 随机水平”；在显著性水平 $\alpha = 0.05$ 下他的结论成立吗？最低需要答对多少个试次（百分之几）才算统计显著？
- [ ] **【异步指标】** 在正负样本比为 $1:350$ 的全天候异步脑控轮椅开关中，为什么一个 `ROC-AUC = 0.96` 的模型上线后仍可能每半分钟误急刹一次？应改用哪两个核心指标并配以怎样的状态机消抖机制？
- [ ] **【端侧量化】** 为什么对未经白化的微伏级头皮 EEG 直接做对称 `INT8` 训练后量化会把皮层节律抹零、做 `FP16` 协方差累加可能溢出 `NaN`？前置因果高通 + 在线欧氏对齐（EA）为何能一举化解该难题？
- [ ] **【理论边界】** 利用矩阵极分解 $M = P U$ 解释：为什么无监督欧氏对齐（$\bar{R}^{-1/2}X$）能跨被试消除头骨电导模糊与电极阻抗失配，却在“脑电帽左右戴反”或“皮层内微电极无固定神经元对应”时彻底失效？

---

## 三、💡 本周求职趣味项目灵感火花（Portfolio Spark #06）

> **灵感主题：「BCI-Leakage-Linter & Arena」—— 脑电论文代码防信息泄露自动审计器与准在线流回放评测竞技场**  
> 在面试任何一家严肃的脑机接口企业（无论算法岗还是平台软件工程岗）时，展示你亲手打造的这套**“脑电防作弊质检 + 准在线流式沙盘”双剑合璧开源套件**，杀伤力堪称降维打击：
> 1. **静态 + 动态双引擎防泄露审计器（`bci-leak-linter`）**：
>    - **AST 静态代码扫描**：自动解析待审 Python 脚本或 Notebook，精准定位并标红“切分前调用 `.fit_transform()` / 全局协方差计算”、“对三维滑窗张量启用 `shuffle=True`”以及“在推理路径中使用非因果 `filtfilt`”等反模式；
>    - **纯 $1/f$ 粉红噪声盲测注入（Null-Hypothesis Monkey Test）**：一键将待测流水线的输入替换为同谱斜率、零互信息的合成多通道漂移粉红噪声——凡是跑出超越精确二项分布 $\alpha = 0.01$ 阈值的结果，自动出具法医级漏洞定位报告！
> 2. **准在线微数据包回放竞技场（`bci-stream-arena`）**：
>    - 将公开连续多小时脑电数据封装为黑盒硬件仿真流，严格以 $20\text{ ms}$ 切片按序喂入实现了 `process_stream_chunk(chunk, ts_ns)` 契约的候选解码器，完全物理隔绝未来样本与事件标签；
>    - 实时同屏输出工业四维雷达图：**任务窗 Cohen's $\kappa$ / 实用 ITR**、**空闲静息期每小时虚警次数（FP/h）**、**Haufe 皮层激活拓扑防伪图**以及 **P50 / P99 微秒级推理延迟直方图**。这套项目能在一分钟内让面试官确信：你不仅懂前沿数学模型，更是能直接扛起公司核心评测基建与实时上线质量的成熟工程师！
