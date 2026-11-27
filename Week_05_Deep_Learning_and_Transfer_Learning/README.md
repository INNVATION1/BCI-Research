# 第 5 周：面向神经信号的紧凑型深度学习架构与跨被试无监督迁移学习

欢迎进入第 5 周学习！在前四周中，我们已经打通了从**生物物理与采集前端（第 1 周）**、**神经数字信号处理（第 2 周）**，到**经典特征范式 CSP/FBCSP、TRCA、xDAWN 以及黎曼流形切空间解码（第 3–4 周）**的完整经典算法栈。

进入本周，我们将直面每位具有 **EE + SWE** 背景的工程师在踏入现代脑机接口研发岗时最容易产生的两大核心疑问与工程挑战：
1. **架构之问（Day 1 – Day 3）**：为什么在计算机视觉与语音识别中战无不胜的通用大模型（如 ResNet-50、标准 ViT）直接搬到脑电（EEG）张量 `(C, T)` 上会遭遇灾难性过拟合？为什么参数量仅有 **$\sim 1.7\text{k–}2.9\text{k}$** 的紧凑型网络（如 **ShallowConvNet**、**EEGNet**、**FBCNet**）能与经典 FBCSP 数学同构并实现跨范式泛化？在实时流（Streaming）上线时，如何消除 `padding='same'` 偷看未来样本的因果性漏洞？
2. **落地之痛（Day 4 – Day 5）**：为什么实验室里对受试者 A 准确率高达 $90\%$ 的解码器，直接戴到新用户 B 头上（Zero-Shot Cross-Subject）准确率会瞬间跌破 $55\%$ 沦为盲猜？如何利用 **欧氏空间对齐（Euclidean Alignment, EA）** 在 **零目标域标签、毫秒级 $O(C^3)$ 开销** 下拉平颅骨电导率与导联偏移引发的协变量偏移（Covariate Shift），以及如何客观评估近年大火的“脑电基础大模型（Neural Foundation Models）”在可穿戴低功耗硬件上的真实投入产出比？

---

## 一、本周每日学习计划表（共计约 17.5–19 小时）

| 天数 | 建议时长 | 核心讲义 / 资料 | 学习重点与产出目标 |
| :--- | :--- | :--- | :--- |
| **Day 1** | 2.0 h | [Day01_Why_Generic_CNNs_Fail_on_EEG_and_ShallowConvNet.md](lectures/Day01_Why_Generic_CNNs_Fail_on_EEG_and_ShallowConvNet.md) | 剖析通用视觉 CNN 在脑电上溃败的四大物理根源（$\text{SNR} \ll 0\text{ dB}$、$N \sim 200$ 极小样本、非欧导联行排列非平移不变性、时域卷积核 $K_t$ 与采样率 $F_s$ 物理耦合）；严格证明 **ShallowConvNet** 与经典 **FBCSP** 的数学同构性，对比 **DeepConvNet** |
| **Day 2** | 2.0–2.5 h | [Day02_EEGNet_Layer_by_Layer_Anatomy_and_Causal_Variant.md](lectures/Day02_EEGNet_Layer_by_Layer_Anatomy_and_Causal_Variant.md) | 逐层解剖 **EEGNet-8,2** 精确张量维度与单标量级参数账本（时域 FIR 卷积、`groups=F_1` 深度空间卷积、最大范数约束、深度可分离卷积）；手把手改造**因果左填充流式 EEGNet（Causal Streaming EEGNet）**；掌握卷积核 FFT 与 Haufe/DeepLIFT 归因可解释性 |
| **Day 3** | 2.0 h | [Day03_Modern_Architectures_FBCNet_Conformer_and_Augmentation.md](lectures/Day03_Modern_Architectures_FBCNet_Conformer_and_Augmentation.md) | 掌握多视图滤波器组网络 **FBCNet**（证明 `LogVarLayer` 对零均值振荡功率提取为何完胜 `AvgPool`）与局部-全局混合架构 **EEG-Conformer**；系统掌握生理合法数据增强（Cropped Training、时频 S&R、平滑掩码）并排查反转生理真值的**致命增强 Bug** |
| **Day 4** | 2.5 h | [Day04_Covariate_Shift_and_Euclidean_Alignment_EA.md](lectures/Day04_Covariate_Shift_and_Euclidean_Alignment_EA.md) | 建立跨被试/跨天头皮容积导体偏移物理模型 $X^{(k)} \approx M_k S^{(k)}$；对比黎曼对齐（RA）与**欧氏空间对齐（EA, He & Wu, 2020）**，严格证明对齐后平均协方差等于单位阵 $I_C$，设计抗 CAR 秩亏爆炸的**在线滑动窗口因果收缩 EA** |
| **Day 5** | 2.0 h | [Day05_Foundation_Models_for_Neural_Signals_Critique.md](lectures/Day05_Foundation_Models_for_Neural_Signals_Critique.md) | 深度横评神经基础大模型（**BENDR**、**BIOT** 跨导联生物信号 Token 化、**LaBraM** 向量量化神经频谱码本）；从工业界可穿戴延迟、内存与电池功耗账本出发，建立“何时上预训练大模型 vs. 何时坚守 `EA + EEGNet / 黎曼切空间`”的架构师决策矩阵 |
| **Day 6** | 4.0 h | [Day06_Paper_Reading_Guide.md](lectures/Day06_Paper_Reading_Guide.md)<br>[Paper01_He_Wu_2020_Euclidean_Alignment_Notes_CN.md](papers/Paper01_He_Wu_2020_Euclidean_Alignment_Notes_CN.md)<br>[Paper02_Lawhern_2018_EEGNet_Full_Breakdown_CN.md](papers/Paper02_Lawhern_2018_EEGNet_Full_Breakdown_CN.md) | 逐节精读 He & Wu (2020, *IEEE TBME*) 欧氏对齐全文完整忠实中译本，对照精研 Lawhern et al. (2018, *JNE*) EEGNet 完整架构规范、四范式基准对比与可解释性消融实验 |
| **Day 7** | 4.0 h | [Day07_Code_Lab_and_Weekly_Synthesis.md](lectures/Day07_Code_Lab_and_Weekly_Synthesis.md)<br>[week05_lab_eegnet_ea_transfer.py](labs/week05_lab_eegnet_ea_transfer.py)<br>[Week05_Daily_Exercises.md](exercises/Week05_Daily_Exercises.md) | 运行并拆解纯 `NumPy` 手写的三合一验证套件（精确到个位数的参数/MACs 审计、因果/非因果 EEGNet 解析反向传播与流式环形缓冲区等价性验证、6 被试 LOSO 零样本跨被试 EA 迁移与 CAR 秩亏救援），闭卷完成每日习题并对照 [参考解析](exercises/Week05_Reference_Solutions.md) |

---

## 二、本周通关能力自检清单（Checklist）

完成本周学习后，请确认你能够不翻阅资料回答并手推以下核心问题：
- [ ] 把形状为 `(1, C=22, T=500)` 的脑电试次当成灰度图片输入标准 `Conv2D(kernel_size=(3, 3))`，为什么仅仅把矩阵里通道行的存储顺序打乱（Permutation），网络提取的特征意义就会面目全非？
- [ ] 在 **ShallowConvNet** 中，`Temporal Conv -> Spatial Conv -> Square(x^2) -> MeanPool -> Log` 这五步流水线中的每一步，分别精确对应经典 **FBCSP** 算法中的哪一个数学算子？为什么把 `Log` 去掉会导致线性分类器性能显著退化？
- [ ] 请默算出 **EEGNet-8,2** 在 `C=22, T=256 (Fs=128 Hz, K1=32), N=4` 配置下的精确可训练标量参数总数（提示：`1,716`），并指出 `DepthwiseConv2D(groups=F_1)` 与 `SeparableConv2D` 各自砍掉了哪一维度的冗余全连接？
- [ ] 为什么在离线代码中常见的 `Conv1d(..., padding='same')` 直接部署到实时脑机接口中属于严重的**非因果（Acausal）信息泄露**？对于长度 $K_t=65$、膨胀率 $d=2$ 的卷积核，左填充（Left-Padding）的零样本数严格等于多少？
- [ ] 在运动想象与 P300 数据集上做数据增强时，为什么沿用语音/图像的“幅值取反 `-X`”会彻底摧毁 ERP 锁相极性，而“左右对称导联镜像对调（`C3 <-> C4`）”若不同步翻转左右手标签会直接制造 $100\%$ 错误的毒样本？
- [ ] 写出 **欧氏空间对齐（EA）** 的参考矩阵 $\bar{R}$ 与对齐公式 $\tilde{X}_i = \bar{R}^{-1/2} X_i$，三行以内严格证明对齐后所有试次的算术平均协方差恒等于单位矩阵 $I_C$；若上游预处理刚做过全脑共同平均参考（CAR），直接求 $\bar{R}^{-1/2}$ 会发生什么灾难，如何用收缩正则化（Shrinkage）一行代码修复？

---

## 三、💡 本周求职趣味项目灵感火花（Portfolio Spark #05）

> **灵感主题：「ZeroCalib-Plug&Play」—— 10 秒静默热启动跨被试脑机中间件与流形对齐动态可视化器**  
> 在面试非侵入式消费级头环（如强脑科技 BrainCo、博睿康 Neuracle）或临床快速筛查脑机系统研发岗时，产品经理和算法总监最头疼的用户劝退点永远是：**“新用户刚戴上头环，居然要先盯着屏幕枯燥地做 20 分钟左右手校准（Calibration）才能开始玩！”**  
> 学完第 12 周全部课程后，你可以利用本周的核心技术打造一个极具视觉冲击力的面试杀手锏作品：
> 1. **核心中间件引擎（LSL / WebSocket 零拷贝流式插件）**：在开源公开多被试数据集（如 BCI Competition IV-2a 或 PhysioNet MI）回放流与下游紧凑型 **Causal-EEGNet** 推理引擎之间，挂载一个**无监督在线因果收缩欧氏对齐器（Online Shrinkage-EA Middleware）**。新被试戴上设备只需静默看屏幕或随意活动 **10–15 秒**（零按键、零标签！），中间件即可利用指数移动协方差缓冲区与自适应 Ledoit-Wolf 收缩在线收敛出白化算子 $\hat{R}_t^{-1/2}$。
> 2. **实时双分屏流形对齐动画（面试现场一秒征服全场）**：左侧窗口用增量 PCA / UMAP 实时渲染“未对齐原始特征空间”——新被试的散点云像孤岛一样漂浮在源域决策超平面之外，分类器疯狂误判；右侧窗口同步渲染经 `ZeroCalib-Plug&Play` 实时白化后的特征流——随着前 10 秒无标签波形流入，新被试的散点云肉眼可见地像磁铁一样平滑滑入源域多被试簇中心，零样本解码准确率从 $\sim 55\%$ 实时跃升突破 $85\%$，同时底部仪表盘实时展示单帧推理耗时（$< 0.4\text{ ms}$ CPU 占用）与矩阵条件数监控绿灯！
