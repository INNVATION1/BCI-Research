# 第 3 周：非侵入式脑机接口四大核心实验范式、显示刺激编码与基准数据集工程

欢迎进入第 3 周学习！经过第 1 周（神经电生理与硬件全栈架构）与第 2 周（神经数字信号处理、时频分析与盲源去噪）的锤炼，你已经掌握了“如何干净地读取并变换脑电信号”。本周我们将站上**脑机接口系统架构师与实验范式设计师**的高度，深入剖析当今全球非侵入式 BCI 企业（如博睿康 Neuracle、强脑科技 BrainCo、g.tec、Bitbrain 等）最核心的四大支柱范式：**运动想象（Motor Imagery, MI）**、**稳态/编码视觉诱发电位（SSVEP / c-VEP）**、**事件相关电位（P300 Oddball）**，以及**混合式与错误相关电位（Hybrid BCI & ErrP）**，并打通工业级公开基准数据集与 `MOABB` 评测架构。

对具有 **EE + SWE** 背景的你而言，本周最大的认知跃迁在于：**高性能 BCI 绝非只靠后端分类器“硬炼丹”，前端物理刺激编码（频率-相位正交调制、伪随机 $m$ 序列自相关设计、棋盘格无碰撞调度）与人机闭环状态机（贝叶斯动态早停、被动式 ErrP 自动撤回）往往能直接带来翻倍的信息传输率（ITR）提升！**

---

## 一、本周每日学习计划表（共计约 17.5–19 小时）

| 天数 | 建议时长 | 核心讲义 / 资料 | 学习重点与产出目标 |
| :--- | :--- | :--- | :--- |
| **Day 1** | 2.0–2.5 h | [Day01_Motor_Imagery_SMR_Physiology_and_Graz_Protocol.md](lectures/Day01_Motor_Imagery_SMR_Physiology_and_Graz_Protocol.md) | 吃透感觉运动节律（$\mu$ 8–13 Hz、$\beta$ 13–30 Hz）对侧 ERD / 同侧 ERS 与运动后 $\beta$ 反跳（PMBR）；辨析**第一人称动觉想象（KMI）vs. 第三人称视觉想象（VMI）**的皮层招募差异；掌握 Graz 同步实验时序、偏侧化指数与“BCI 盲（BCI Deficiency）”的物理成因及自适应对策 |
| **Day 2** | 2.0–2.5 h | [Day02_SSVEP_and_cVEP_Visual_Coding_Engineering.md](lectures/Day02_SSVEP_and_cVEP_Visual_Coding_Engineering.md) | 掌握初级视皮层（`Oz/POz/O1/O2`）非线性谐波响应与 $\sim 135\text{ ms}$ 视觉通路群延迟；攻克 $60\text{ Hz}$ 刷新率显示器平方波混叠瓶颈，推导**采样正弦刺激（Sampled Sinusoidal Stimulation）**与 **联合频率-相位调制（JFPM）40 目标编码**；掌握基于循环移位 $m$ 序列的 **c-VEP** 脉冲自相关原理 |
| **Day 3** | 2.0–2.5 h | [Day03_ERP_P300_Oddball_and_SNR_Averaging_Law.md](lectures/Day03_ERP_P300_Oddball_and_SNR_Averaging_Law.md) | 区分外源性与内源性 ERP、P3a vs. P3b 及枕颞区 N200（人脸/运动拼写器）；严格证明 $K$ 次叠加信噪比 $\sqrt{K}$ 定律与**贝叶斯动态早停（Bayesian Dynamic Stopping）**；解剖经典 $6\times 6$ 行列拼写器的两大死穴（邻近干扰与双闪注意瞬脱）及 **棋盘格范式（Checkerboard Paradigm）** 的组合数学根治方案 |
| **Day 4** | 2.0 h | [Day04_Hybrid_Passive_and_Error_Related_Potentials_ErrP.md](lectures/Day04_Hybrid_Passive_and_Error_Related_Potentials_ErrP.md) | 构建主动/反应/被动 BCI 产品设计矩阵；掌握串行与并行混合 BCI（MI+SSVEP、EEG+fNIRS 神经血管互补、EEG+EOG/sEMG）；深入前扣带回皮层（ACC）产生的**错误相关电位（ErrP：ERN / Pe）**，用生灭马尔可夫链定量证明闭环自动撤回（Auto-Undo）何时带来净效用增益、何时反噬高准确率系统 |
| **Day 5** | 2.0 h | [Day05_Public_Benchmark_Datasets_and_MOABB_Architecture.md](lectures/Day05_Public_Benchmark_Datasets_and_MOABB_Architecture.md) | 建立标准公开数据集工程全景图（BCI Competition IV 2a/2b、清华 35 人 40 目标 SSVEP Benchmark、BNCI Horizon 2020 P300/ErrP）；辨析硬件 TTL 打标（`STI 014`）vs. 软件时间戳抖动对锁相范式的致命摧毁；掌握分段基线校正准则与 `MOABB` 零泄漏评测架构 |
| **Day 6** | 4.0 h | [Day06_Paper_Reading_Guide.md](lectures/Day06_Paper_Reading_Guide.md)<br>[Paper01_Nakanishi_2015_CCA_SSVEP_Comparison_Full_CN.md](papers/Paper01_Nakanishi_2015_CCA_SSVEP_Comparison_Full_CN.md)<br>[Paper02_Chen_2015_PNAS_and_Farwell_1988_P300_CN.md](papers/Paper02_Chen_2015_PNAS_and_Farwell_1988_P300_CN.md) | 逐节精读 Nakanishi et al. (2015, *PLOS ONE*) 七种 CCA 类 SSVEP 算法横评全文中译本；跨 27 年时空对照研读 Farwell & Donchin (1988, $12.0\text{ bits/min}$) 与清华 Chen et al. (2015, *PNAS*, 峰值 $5.32\text{ bps} \approx 319\text{ bits/min}$) 两座通信脑机接口里程碑 |
| **Day 7** | 4.0 h | [Day07_Code_Lab_and_Weekly_Synthesis.md](lectures/Day07_Code_Lab_and_Weekly_Synthesis.md)<br>[week03_lab_paradigms.py](labs/week03_lab_paradigms.py)<br>[Week03_Daily_Exercises.md](exercises/Week03_Daily_Exercises.md) | 运行并剖析纯 `numpy` 三合一范式仿真源码（40 目标 JFPM 与 31 位 LFSR $m$ 序列谱分析、P300 棋盘格+贝叶斯动态早停、ErrP 马尔可夫链闭环效用验证），闭卷完成 20 道课后题并对照 [参考解析](exercises/Week03_Reference_Solutions.md) 订正 |

---

## 二、本周通关能力自检清单（Checklist）

完成本周学习后，请确认你能够不翻阅资料清晰回答以下核心问题：
- [ ] 指导受试者做右手运动想象实验时，为什么必须要求其体验“手腕发力握拳的肌肉酸胀感（第一人称动觉想象 KMI）”，而严禁“像看电影一样想象一只手在动（第三人称视觉想象 VMI）”？两者分别激活哪块皮层？
- [ ] 在普通 $60\text{ Hz}$ 刷新率液晶显示器上，如果直接用黑白帧周期翻转（整数帧方波）生成闪烁块，在 $8\text{–}15.8\text{ Hz}$ 频段内总共只能产生哪几个离散频率？采样正弦刺激（Sampled Sinusoidal Stimulation）与 JFPM 是如何突破这一限制编码 40 个目标的？
- [ ] 为什么在 SSVEP 离线截取数据窗时，标准做法不是从刺激亮起的 $t = 0\text{ s}$ 开始切，而是丢弃前 $130\text{–}140\text{ ms}$ 从 `[0.135 s, 0.135 + d s]` 截取？
- [ ] 经典 $6 \times 6$ Farwell-Donchin 行列拼写器中，为什么会出现“双闪注意瞬脱（Attentional Blink）”与“邻近闪烁虚警”？Townsend (2010) 棋盘格范式是如何利用奇偶着色分块同时消灭这两大缺陷的？
- [ ] 假设某拼写器主分类器单次准确率为 $P = 90\%$，若外挂一个灵敏度 $\text{TPR} = 85\%$、特异度 $\text{TNR} = 85\%$（虚警率 $\text{FPR} = 15\%$）的被动式 ErrP 自动撤回模块，系统的净有效打字速率会**上升还是下降**？请写出精确判据不等式 $(1 - P)\,\text{TPR} > P\,\text{FPR}$！
- [ ] 为什么在录制 P300 或 c-VEP 数据集时，$15\text{ ms}$ 的操作系统蓝牙/网络事件时间戳随机抖动（Jitter）就会让诱发响应模板几乎完全抵消，而在运动想象 ERD 能量分析中却影响轻微？

---

## 三、💡 本周求职趣味项目灵感火花（Portfolio Spark #03）

> **灵感主题：「AI-ErrP Co-Pilot」—— 用人类前扣带回单试次“脑内纠错电位（ErrP）”实时撤回 AI 智能体或游戏机器人的失误动作**  
> 在面试前沿脑机接口公司（尤其是探索 **AI + BCI 人机协同 / 被动式脑机接口** 方向的团队）时，传统的“盯着闪烁方块打字”Demo 往往略显审美疲劳。利用本周 Day 4 的核心技术，你可以打造一个极具未来感与交互戏剧张力的面试杀手锏项目：
> 1. **痛点与创意切入**：当人类监督一个高速自主运行的 AI 智能体（如自动走位的贪吃蛇/扫雷 Agent、代码自动补全确认流、或机械臂分拣模拟环境）时，AI 偶尔会做出违背人类意图的愚蠢一步（例如光标拐向陷阱）。等人类意识到错误再去按键盘 `Ctrl+Z` 通常需要 $450\text{–}600\text{ ms}$；但在视觉看到 AI 走错步后的 **$180\text{–}300\text{ ms}$** 内，人类大脑前扣带回皮层（ACC）会在额中央导联（`FCz` / `Cz`）自动迸发出清晰的 **交互错误相关电位（Interaction ErrP）**！
> 2. **全栈系统架构**：
>    - **前端交互层（WebCanvas / PyGame + 硬件垂直同步打标）**：构建一个每 $800\text{ ms}$ 自主走一步的网格导航 AI Agent（故意注入 $20\%$ 失误率以诱发真实或合成 ErrP），并在每步落子帧精确记录 `t_action_onset` 时间戳。
>    - **实时信号流与双通道解耦引擎**：维护 `[0, 600] ms` 锁时滑动窗（$1\text{–}10\text{ Hz}$ 因果带通滤波保留慢波形态！），用空间滤波 + 正则化 LDA 计算后验错误概率，并动态应用本周实验 3 证明的 **贝叶斯似然比门限 $\frac{\text{TPR}}{\text{FPR}} > \frac{P_{\text{AI}}}{1 - P_{\text{AI}}}$** 决定是否触发无感自动撤回（Auto-Undo）并将该状态-动作对记为强化学习负奖励 $r_t = -1$ 更新 AI 策略表！
> 3. **为什么面试官会眼前一亮**：它不仅展示了你对锁时 ERP 低频相位保护、触发器微秒级对齐以及闭环马尔可夫效用边界的深刻工程把控，更直观演绎了 **“Human-in-the-Loop Implicit RL via Passive BCI”** 这一顶级学术与产业前沿范式！
