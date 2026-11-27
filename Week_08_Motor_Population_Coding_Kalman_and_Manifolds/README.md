# 第 8 周：运动皮层群体编码、闭环 ReFIT 卡尔曼滤波与神经流形动力学（LFADS）

欢迎进入第 8 周学习！上周（第 7 周）我们完成了皮层内宽带微电极记录前端、动作电位检测与脉冲分选（Spike Sorting / 阈值穿越）工程链路；本周我们将正式踏入**侵入式运动脑机接口（Intracortical Motor BCI / BMI）最核心的控制与解码引擎深水区**。

对于拥有 **EE（状态空间估计、最优滤波、自动控制反馈环路稳定性）** 与 **SWE（超低延迟矩阵流处理、数值线性代数、高维序列神经网络）** 双重背景的工程师而言，本周将是整个 12 周课程中最令人血脉偾张的一章：你将亲眼看到，脑机接口如何从 1986 年简单的“神经元向量投票（PVA）”，一路进化为微秒级实时运行的**稳态卡尔曼滤波器（Steady-State KF）**、深刻融汇人机视觉反馈控制论的 **ReFIT-KF（Gilja et al., 2012 *Nature Neuroscience*）**，直至揭示大脑内在低维旋转流形与单试次隐动力学的 **LFADS 序列变分自编码器（Pandarinath et al., 2018 *Nature Methods*）**。

---

## 一、本周每日学习计划表（共计约 18.0–20.0 小时）

| 天数 | 建议时长 | 核心讲义 / 资料 | 学习重点与产出目标 |
| :--- | :--- | :--- | :--- |
| **Day 1** | 2.5 h | [Day01_M1_Cosine_Tuning_PVA_and_Optimal_Linear_Estimation.md](lectures/Day01_M1_Cosine_Tuning_PVA_and_Optimal_Linear_Estimation.md) | 掌握 Georgopoulos (1986) 初级运动皮层（M1）余弦方向调谐模型；严格证明非均匀偏好方向（PD）分布下群体向量算法（PVA）的系统性角度偏差；推导最优线性估计器（OLE）与多时滞 Wiener 滤波器；掌握连续光标控制黄金标尺 **Fitts's Law 难度指数（ID）与比特率（Throughput）** |
| **Day 2** | 2.5 h | [Day02_Point_Process_Statistics_Poisson_and_GLM.md](lectures/Day02_Point_Process_Statistics_Poisson_and_GLM.md) | 建立离散分箱脉冲计数与连续时间点过程（Point Process）桥梁；推导非齐次泊松过程对数似然、Fano 因子与 ISI 变异系数（CV）诊断；对比因果指数平滑核与非因果高斯核的群延迟代价；推导点过程广义线性模型（PP-GLM, Truccolo et al., 2005）并严格证明泊松负对数似然的全局凸性 |
| **Day 3** | 2.5 h | [Day03_State_Space_Kinematic_Decoding_and_Steady_State_Kalman.md](lectures/Day03_State_Space_Kinematic_Decoding_and_Steady_State_Kalman.md) | 建立皮层内运动控制线性高斯状态空间方程（Wu et al., 2006，吃透增广常数项 $1$ 吸收基线发放率的矩阵技巧）；推导 $(A,W,C,Q)$ 闭式最大似然估计与完整卡尔曼预测-更新递推；证明增益 $K_t$ 与观测数据无关并经离散代数黎卡提方程（DARE）指数收敛至**稳态卡尔曼增益 $K_\infty$**，实现 $< 2\,\mu\text{s}$ 零矩阵求逆超低延迟实时解码 |
| **Day 4** | 2.5 h | [Day04_Closed_Loop_Control_Design_ReFIT_Kalman_Filter.md](lectures/Day04_Closed_Loop_Control_Design_ReFIT_Kalman_Filter.md) | 彻底洞穿**“离线重建 $R^2$ 与在线闭环控制性能的根本割裂”**；完整推导 **ReFIT-KF（Gilja et al., 2012）** 两大控制论突破：① 意图速度向量朝目标中心旋转校准 + 目标框内归零制动假设；② 因果视觉反馈位置条件化（在线将先验协方差 $P_{t\mid t-1}$ 位置行列清零，精确剥离姿态位置编码混杂且杜绝位置噪声抖动） |
| **Day 5** | 2.5 h | [Day05_Neural_Manifolds_Rotational_Dynamics_and_LFADS.md](lectures/Day05_Neural_Manifolds_Rotational_Dynamics_and_LFADS.md) | 完成从“单神经元表征调谐”到**“群体动力系统与神经流形”**的范式跃迁（Churchland et al., 2012 jPCA 旋转动力学；Sadtler et al., 2014 *Nature* 流形内 vs. 流形外学习边界）；系统横评 PCA / FA / GPFA / **LFADS（Pandarinath et al., 2018）** 架构（双向编码器 $\to \mathbf{g}_0$ 变分后验 + 控制器推断外部输入 $\mathbf{u}_t \to$ 生成器动力学 RNN $\to$ 泊松发放率）及跨会话动态神经缝合（Dynamic Neural Stitching） |
| **Day 6** | 4.0 h | [Day06_Paper_Reading_Guide.md](lectures/Day06_Paper_Reading_Guide.md)<br>[Paper01_Gilja_Shenoy_2012_ReFIT_KF_Notes_CN.md](papers/Paper01_Gilja_Shenoy_2012_ReFIT_KF_Notes_CN.md)<br>[Paper02_Georgopoulos_1986_and_Pandarinath_2018_LFADS_CN.md](papers/Paper02_Georgopoulos_1986_and_Pandarinath_2018_LFADS_CN.md) | 结合 Gilja & Shenoy (2012 *Nature Neuroscience*) ReFIT-KF 精读笔记拆解两阶段意图重校准与已知位置扣除原理；对照研读 Georgopoulos et al. (1986 *Science*) 与 Pandarinath & Sussillo (2018 *Nature Methods*) 跨越 32 年的三代运动解码范式演进及“问题—方法—边界”深度拆解 |
| **Day 7** | 4.0 h | [Day07_Code_Lab_and_Weekly_Synthesis.md](lectures/Day07_Code_Lab_and_Weekly_Synthesis.md)<br>[week08_lab_kalman_refit_closed_loop.py](labs/week08_lab_kalman_refit_closed_loop.py)<br>[Week08_Daily_Exercises.md](exercises/Week08_Daily_Exercises.md) | 动手运行纯 `numpy` 三合一闭环控制实验脚本（非均匀 PD 下 PVA vs. OLE 偏差验证、96 通道稳态卡尔曼 DARE 极速收敛与 $50\times+$ 加速基准、带 $100\text{ ms}$ 视觉延迟与姿态混杂的 8 目标闭环 Velocity-KF vs. ReFIT-KF 对决），独立完成全部 21 道课后习题并对照 [参考答案](exercises/Week08_Reference_Solutions.md) 批改复盘 |

---

## 二、本周通关能力自检清单（Checklist）

完成本周学习后，请确认你能够不翻阅讲义独立回答并推导以下核心面试与研发问题：
- [ ] 当微电极阵列记录到的 $N$ 个运动皮层神经元偏好方向（PD）并非均匀分布（即 $\frac{1}{N}\sum_{i=1}^N \mathbf{u}_i \mathbf{u}_i^\top \neq \frac{1}{2}I_2$）时，为什么朴素群体向量算法（PVA）会产生不可消除的系统性方向偏折？OLE 是如何通过逆空间散度/协方差结构消除该偏折的？
- [ ] 在点过程广义线性模型（PP-GLM）$\lambda_t = \exp(\beta_0 + \boldsymbol{\beta}_v^\top \mathbf{v}_t + \sum_{k=1}^H \gamma_k n_{t-k})$ 中，如何用一阶历史系数 $\gamma_1 \to -\infty$ 刻画生物绝对不应期？为什么指数连接函数配合泊松似然能保证参数优化不存在局部极小值陷阱？
- [ ] 在 96 通道（甚至 1024 通道）实时卡尔曼滤波中，为什么在线循环里**完全不需要调用任何矩阵求逆 `inv()`**？请写出将 $50\text{ Hz}$ 在线更新压缩为两次微小矩阵-向量乘法的稳态递推式，并说明前 $500\text{ ms}$ 内 $K_t \to K_\infty$ 的收敛性质。
- [ ] 为什么一个离线速度重建 $R^2 = 0.85$ 的平滑解码器，在接入真人闭环视觉反馈后可能因为“停不住（Dial-in Overshoot）”而惨败给离线 $R^2 = 0.72$ 但相位延迟更低的解码器？
- [ ] ReFIT-KF 的两项核心创新分别改写了校准阶段（Stage 2）的目标标签什么属性，以及在线黎卡提递推中先验误差协方差矩阵 $P_{t\mid t-1}$ 的哪几行哪几列？为什么把位置不确定度清零既消除了位置跳变抖动，又精确减去了神经信号中的姿态位置干扰项 $C_p \mathbf{p}_{t-1}$？
- [ ] Sadtler et al. (2014 *Nature*) 的流形内摄动（Within-Manifold Perturbation）与流形外摄动（Outside-Manifold Perturbation）实验证明了什么神经可塑性边界？标准双向编码器版本的 LFADS 为什么不能直接原封不动部署进 $20\text{ ms}$ 实时闭环光标解码链路？

---

## 三、💡 本周求职趣味项目灵感火花（Portfolio Spark #08）

> **灵感主题：「CursorArena-2D」—— 脑机闭环控制竞技沙盘：亲手操控带视觉延迟与泊松脉冲噪声的虚拟运动皮层，直观对比 PVA、Velocity-KF 与 ReFIT-KF 的悬停精度与 Fitts 比特率**  
> 在应聘 **Neuralink、Synchron、Blackrock Neurotech、脑虎科技（NeuroXess）、阶梯医疗（StairMed）或博睿康（Neuracle）** 的**运动解码算法工程师 / 闭环控制系统工程师**岗位时，绝大多数求职者简历上只有静态公开数据集上的离线 $R^2$ 跑分——而资深面试官一眼就会追问：*“你真正调过带人体视觉反馈延迟和目标保持时间（Hold-Time）的在线闭环光标吗？”*  
> 基于本周掌握的全套控制论与点过程模型，你可以用 Web（TypeScript + Canvas / WebGL）或 Python（PyQtGraph / Pygame）打造一个**让人一玩就上瘾的交互式“人脑充当虚拟运动皮层”闭环实验竞技场**：
> 1. **实时闭环游戏机制**：面试官用鼠标/触控板表达自己的“真实运动意图速度向量 $\mathbf{v}_t^{\text{int}}$”，后台引擎不直接移动光标，而是将意图喂入 **96 个带非均匀偏好方向、姿态位置混杂（$C_p \mathbf{p}_t$）与泊松散粒噪声的虚拟 M1 神经元脉冲发生器**（屏幕右侧实时滚动闪烁 96 通道光栅图 Raster Plot！），再经你手写的解码器驱动屏幕光标，并支持滑块动态调节 **$0\text{–}200\text{ ms}$ 视觉反馈延迟**与**通道随机失活比例**。
> 2. **三代算法同场竞技体验**：
>    - 切换到 **Naive PVA**：面试官会立刻感受到光标总是诡异地往神经元密集的第一/二象限“跑偏”；
>    - 切换到 **Stage-1 Velocity-KF**：冲向目标很快，但一进目标框就像踩在冰面上一样反复冲出边界（亲身体会什么叫高企的 **Dial-In Time**！）；
>    - 一键点击 **「Run Stage-2 ReFIT Recalibration」**：后台在 $50\text{ ms}$ 内对刚才面试官玩过的 30 个试次执行“意图向量朝目标中心旋转 + 框内归零 + DARE 位置协方差条件化求解”，再次上手时，光标如丝般顺滑地直刺圆心并稳稳刹停！顶部仪表盘实时跳动显示 **Fitts's Law Throughput (bits/s)**、**Dial-In Time** 与 **$< 2\,\mu\text{s}$ 单帧推理耗时**——这将成为技术面现场最具杀伤力的闭环控制硬核作品！
