# 第 5 周 · Day 4 讲义：跨被试协变量偏移的物理根源与欧氏空间对齐（Euclidean Alignment, EA）严格线性代数推导

> **预计学习时间**：2.5 小时（讲义精读 110 分钟 + 当日课后题 40 分钟）  
> **前置基础**：第 1 周准静态容积导体正向模型与 CAR 秩亏矩阵、第 4 周对称正定（SPD）协方差流形与黎曼测地线距离  
> **核心学术参考**：He & Wu (2020), *Transfer Learning for Brain–Computer Interfaces: A Euclidean Space Data Alignment Approach*, **IEEE Transactions on Biomedical Engineering**, 67(2), 399–410 (`arXiv:1808.05464`); Zanini et al. (2018), **IEEE TBME**, 65(5), 1107–1116; Sun, Feng, & Saenko (2016), *CORAL*, **AAAI**.

---

## 一、商业化落地的头号拦路虎：为什么跨被试零校准（Zero-Calibration）如此困难？

在前三天里，我们掌握了 EEGNet、FBCNet、Conformer 等强大解码器。但当你真正进入一家脑机接口公司参与产品化时，会立刻撞上一堵冰冷的南墙：
- 在实验室论文的 **被试内评估（Within-Subject）** 中，受试者先老老实实坐着采集 20 分钟带标签校准数据（Calibration Session），训练出的专属模型测试准确率高达 $85\%$；
- 但如果直接拿前 50 名老用户的数据联合训练一个“通用大模型”，让第 51 名新用户直接戴上头环开玩（**零样本跨被试 Zero-Shot Cross-Subject**），甚至哪怕是**同一名老用户第二天洗完头重新戴一次脑电帽（Cross-Session）**——**模型准确率经常瞬间暴跌 $20\%\text{–}35\%$，甚至在部分受试者上跌到 $50.00\%$（二分类完全偏向单一类别）！** 在迁移学习领域，源域数据反而拖累目标域表现的现象称为**负迁移（Negative Transfer）**。

### 从电磁物理视角拆解“域偏移（Domain Shift）”的三大罪魁祸首

回忆第 1 周推导的头皮脑电线性瞬时容积导体生成方程：对于第 $k$ 名受试者，头皮 $C$ 通道观测脑电 $X^{(k)} \in \mathbb{R}^{C \times T}$ 由皮层神经电流偶极子源活动 $S^{(k)} \in \mathbb{R}^{D_s \times T}$ 经个体化正向导联场矩阵（Leadfield Matrix）$M_k \in \mathbb{R}^{C \times D_s}$ 投影叠加传感器噪声 $E^{(k)}$ 而成：

$$X^{(k)} = M_k S^{(k)} + E^{(k)}$$

为什么不同受试者（或跨天佩戴）的混合矩阵 $M_k$ 差异巨大？
1. **颅骨厚度与电导率的巨大个体差异（各向异性尺度拉伸）**：成年人颅骨厚度在 $3\text{ mm} \sim 9\text{ mm}$ 之间剧烈波动，且骨缝、板障电导率因年龄与生理状态相差数倍。颅骨较厚的受试者整体脑电幅值可能只有颅骨较薄者的 $1/3$，且左右颞顶骨不对称会导致左右半球通道增益天然失衡！
2. **脑沟回折叠几何个体差异（偶极子空间指向旋转）**：人类大脑皮层二级/三级脑沟折叠高度个体化。同样是初级运动皮层手部结节（Hand Knob），受试者 A 的第 V 层锥体细胞偶极子可能偏径向指向 `C3` 正上方，而受试者 B 因中央沟前壁倾斜角偏转了 $15^\circ$，其偶极子最大头皮正负投射极值向前后偏移到了 `FC3` 与 `CP3`！
3. **跨天戴帽位移与接触阻抗漂移（刚体微旋与对角缩放）**：脑电帽每次穿戴偏转 $1\text{ cm}$ 或某个电极导电膏干涸引起分压变化，等效于在 $M_k$ 左乘一个通道增益与局部插值混合矩阵。

在机器学习分布偏移分类学（Dataset Shift Taxonomy）中，这同时诱发了三重偏移（设特征/输入为 $X$，意图标签为 $y$，联合分布 $P_k(X, y) = P_k(y \mid X) P_k(X)$）：
- **协变量偏移（Covariate Shift）**：边际输入分布剧烈改变 $P_{\text{src}}(X) \neq P_{\text{tgt}}(X)$（例如目标被试整体方差变大、背景枕叶 $\alpha$ 协方差椭球主轴发生偏转）；
- **先验概率偏移（Prior Probability Shift）**：类别比例变化 $P_{\text{src}}(y) \neq P_{\text{tgt}}(y)$；
- **概念偏移（Concept Shift）**：条件判别映射改变 $P_{\text{src}}(y \mid X) \neq P_{\text{tgt}}(y \mid X)$（例如不同受试者采用视觉想象 vs. 动觉想象策略，或导联空间严重大角度错位）。

其中，**由物理容积导体矩阵 $M_k$ 引起的二阶空间协方差整体漂移（主导协变量偏移）占了跨被试性能崩溃的绝大部分比重**——而好消息是：**消除二阶空间协方差偏移，完全不需要新受试者的任何一丁点类别标签 $y$！**

---

## 二、前奏：黎曼空间对齐（Riemannian Alignment, RA, Zanini et al., 2018）及其三大工程痛点

在第 4 周我们学过，单试次脑电空间协方差矩阵 $\Sigma_i = X_i X_i^\top \in \mathcal{S}_{++}^C$（或除以 $T-1$，仅差常数因子）位于对称正定（SPD）黎曼流形上，两点间仿射不变测地线距离满足**合同不变性（Congruence Invariance）**：对任意可逆矩阵 $W \in \text{GL}(C)$，有

$$\delta_R\big(W \Sigma_1 W^\top, \; W \Sigma_2 W^\top\big) = \delta_R(\Sigma_1, \Sigma_2)$$

Zanini 等人（2018, *IEEE TBME*）据此提出了 **黎曼对齐（RA）**：
1. 采集每位受试者在**静息态（Resting State）**下的若干协方差矩阵 $\{R_j\}_{j=1}^m$，通过流形梯度下降迭代求出其**黎曼几何均值（Riemannian / Karcher Mean）** $\bar{R}_{\text{Riem}} = \arg\min_{R \succ 0} \sum_{j=1}^m \delta_R^2(R, R_j)$；
2. 对该受试者的所有任务试次协方差矩阵执行合同白化变换：
   $$\tilde{\Sigma}_i = \bar{R}_{\text{Riem}}^{-1/2} \, \Sigma_i \, \bar{R}_{\text{Riem}}^{-1/2}$$
   对齐后，每位受试者的静息态几何中心都被精确搬移到了流形原点——**单位矩阵 $I_C$** 处！

**然而，站在工业系统架构师角度，RA 存在三大致命掣肘（He & Wu, 2020 切中要害的立论起点）**：
1. **锁死下游分类器生态（只对齐协方差，无法还原时域波形！）**：RA 的输出是 $C \times C$ 的协方差矩阵 $\tilde{\Sigma}_i$，而不是 $C \times T$ 的时域脑电序列！这意味着你**根本无法在 RA 之后接 EEGNet、ShallowConvNet、EEG-Conformer、xDAWN 或标准时频小波特征**，只能被迫绑定在少数几个基于协方差流形的分类器（如 MDRM）上！
2. **黎曼均值无闭式解，高通道下计算昂贵**：当 $C = 64$ 或 $128$ 时，反复计算矩阵对数 $\log(\cdot)$ 与矩阵指数 $\exp(\cdot)$ 迭代求解 $\bar{R}_{\text{Riem}}$ 耗时比算术平均慢数倍至近二十倍（He & Wu 实测在 59 通道数据集上慢 **19.5 倍**）。
3. **在快速 ERP / RSVP 任务中丧失纯无监督性**：在每秒闪烁 5–10 张图片的快速序列视觉呈现（RSVP）中，刺激紧挨着刺激，根本找不到独立的“静息态窗口”；Zanini (2018) 被迫用已知标签的“非目标试次（Non-target）”充当参考态——这就破坏了“零校准标签”的前提！

---

## 三、破局神来之笔：欧氏空间数据对齐（Euclidean Alignment, EA, He & Wu, 2020）

华中科技大学伍冬睿教授团队（He & Wu, 2020, *IEEE TBME*）提出了一个极其简洁、优雅到令人拍案叫绝的方案：**直接在时域脑电矩阵 $X_i \in \mathbb{R}^{C \times T}$ 左乘算术平均协方差矩阵的逆平方根！**

```mermaid
flowchart LR
    subgraph Source_Domain["源域辅助被试 s = 1..K (离线已完成)"]
        S_RAW["被试 s 原始试次集\n{X_i^(s)}"] --> S_REF["算术平均协方差\nR_bar_s = (1/n_s) sum X_i X_i^T"]
        S_REF --> S_ALIGN["时域左乘白化\nX_tilde_i^(s) = R_bar_s^(-1/2) X_i^(s)"]
    end

    subgraph Target_Domain["目标新被试 t (零标签无监督!)"]
        T_RAW["新被试无标签试次流\n{X_j^(t)}"] --> T_REF["无标签估计参考阵\nR_bar_t = (1/n_t) sum X_j X_j^T"]
        T_REF --> T_ALIGN["时域左乘白化\nX_tilde_j^(t) = R_bar_t^(-1/2) X_j^(t)"]
    end

    S_ALIGN --> POOL["二阶统计分布严格对齐至单位阵 I_C\n解锁任意下游算法:\nEEGNet / Conformer / CSP+LDA / xDAWN+SVM"]
    T_ALIGN --> POOL
```

### 1. EA 的两步闭式算法定义
设某受试者（无论是源域某位历史被试，还是刚戴上设备的目标新被试）拥有 $n$ 个（**完全无需标签**的）已带通滤波零均值脑电试次 $\{X_i \in \mathbb{R}^{C \times T}\}_{i=1}^n$：

- **第 1 步（计算欧氏算术平均参考协方差矩阵 $\bar{R}$）**：
  $$\bar{R} = \frac{1}{n} \sum_{i=1}^n X_i X_i^\top \in \mathbb{R}^{C \times C}$$
  > *注*：无论协方差定义为 $X_i X_i^\top$ 还是样本协方差 $\frac{1}{T} X_i X_i^\top$，两者仅相差全局正标量因子 $1/T$，对下游具备尺度不变性的 CSP、BatchNorm 或标准化分类器完全等价；实现时只需源域与目标域保持统一约定即可。

- **第 2 步（计算对称正定逆平方根并直接对齐时域试次 $\tilde{X}_i$）**：  
  对实对称正定矩阵 $\bar{R}$ 做正交特征值分解 $\bar{R} = U \Lambda U^\top$（其中 $U^\top U = I_C$，$\Lambda = \text{diag}(\lambda_1, \dots, \lambda_C)$，$\lambda_c > 0$），构造唯一对称正定逆平方根：
  $$\bar{R}^{-1/2} = U \Lambda^{-1/2} U^\top = U \, \text{diag}\!\left(\lambda_1^{-1/2}, \dots, \lambda_C^{-1/2}\right) U^\top$$
  随后直接左乘每一个时域脑电试次矩阵：
  $$\tilde{X}_i = \bar{R}^{-1/2} X_i \in \mathbb{R}^{C \times T}, \qquad \forall i = 1, \dots, n$$

### 2. 核心定理与三行严格线性代数证明

> **定理 1（EA 全局二阶统计中心化恒等式）**：对任意受试者，只要其算术平均协方差 $\bar{R} \succ 0$ 严格正定，经 $\tilde{X}_i = \bar{R}^{-1/2} X_i$ 变换后，所有对齐试次的算术平均空间协方差矩阵**恒精确等于 $C$ 阶单位矩阵 $I_C$**！

**【严格证明】**：  
首先注意对称性：$(\bar{R}^{-1/2})^\top = (U \Lambda^{-1/2} U^\top)^\top = U \Lambda^{-1/2} U^\top = \bar{R}^{-1/2}$，且 $\bar{R}^{-1/2} \bar{R} \bar{R}^{-1/2} = U \Lambda^{-1/2} U^\top U \Lambda U^\top U \Lambda^{-1/2} U^\top = U \Lambda^0 U^\top = I_C$。由矩阵乘法的线性分配律：

$$\begin{aligned}
\frac{1}{n} \sum_{i=1}^n \tilde{X}_i \tilde{X}_i^\top &= \frac{1}{n} \sum_{i=1}^n \left(\bar{R}^{-1/2} X_i\right) \left(\bar{R}^{-1/2} X_i\right)^\top \\
&= \frac{1}{n} \sum_{i=1}^n \bar{R}^{-1/2} \left(X_i X_i^\top\right) \bar{R}^{-1/2} \\
&= \bar{R}^{-1/2} \left( \frac{1}{n} \sum_{i=1}^n X_i X_i^\top \right) \bar{R}^{-1/2} = \bar{R}^{-1/2} \bar{R} \bar{R}^{-1/2} = I_C \qquad \blacksquare
\end{aligned}$$

> **定理 2（被试内黎曼几何结构无损保持性）**：EA 在拉平跨被试分布中心的同时，**严格保持同一受试者内部任意两个试次协方差矩阵之间的黎曼测地线距离一分一毫不改变**！  
> **【证明】**：第 $i$ 个对齐试次的协方差为 $\tilde{\Sigma}_i = \tilde{X}_i \tilde{X}_i^\top = \bar{R}^{-1/2} \Sigma_i \bar{R}^{-1/2}$。令 $C_{\text{inv}} = \bar{R}^{-1/2}$（可逆对称阵），直接调用黎曼距离合同不变性即得 $\delta_R(\tilde{\Sigma}_i, \tilde{\Sigma}_j) = \delta_R(\Sigma_i, \Sigma_j)$。$\blacksquare$

### 3. 深度几何穿透：EA 到底消除了哪部分物理失真？它的理论边界（残余正交旋转模糊度）在哪里？

这是区分“普通调包研究生”与“顶尖 BCI 算法科学家”的分水岭——让我们把容积导体模型 $X^{(k)} = M_k S^{(k)}$ 代入 EA，看看矩阵极分解（Polar Decomposition）揭示了什么惊人真相！

假设皮层潜源在全试次上的平均协方差为 $\bar{\Sigma}_S = \frac{1}{n}\sum_{i=1}^n S_i S_i^\top$。不妨先将源吸收归一化为 $\tilde{S} = \bar{\Sigma}_S^{1/2} S$（满足源平均协方差为单位阵 $I_C$），记等效总混合矩阵为 $G_k = M_k \bar{\Sigma}_S^{1/2} \in \text{GL}(C)$，于是 $X_i^{(k)} = G_k \tilde{S}_i^{(k)}$，从而：
$$\bar{R}_k = G_k I_C G_k^\top = G_k G_k^\top$$

根据线性代数**极分解定理（Polar Decomposition）**，任意可逆实矩阵 $G_k$ 都可唯一分解为一个对称正定拉伸混叠矩阵 $P_k = (G_k G_k^\top)^{1/2} \succ 0$ 与一个正交旋转/反射矩阵 $Q_k \in O(C)$ 的乘积：$G_k = P_k Q_k$。于是 $\bar{R}_k = P_k Q_k Q_k^\top P_k^\top = P_k^2 \implies \bar{R}_k^{-1/2} = P_k^{-1}$！代入 EA 变换式：

$$\tilde{X}_i^{(k)} = \bar{R}_k^{-1/2} X_i^{(k)} = P_k^{-1} (P_k Q_k \tilde{S}_i^{(k)}) = Q_k \tilde{S}_i^{(k)}$$

**请对着这个极其漂亮的等式 $\tilde{X}_i^{(k)} = Q_k \tilde{S}_i^{(k)}$ 思考三秒钟！它一次性解释了 EA 的全部威力与全部理论边界**：
1. **为什么 EA 威力巨大？** 因为头皮脑电跨被试差异的主体——包括颅骨厚薄导致的整体/区域衰减、接触阻抗失配、参考电极不对称以及对称容积导体空间模糊——全部体现在对称正定因子 $P_k$ 中，**被 $\bar{R}_k^{-1/2} = P_k^{-1}$ 一刀彻底精确抵消了**！只要所有受试者遵循国际 10-20 规则规范戴帽（`C3` 都在左运动区、`C4` 都在右运动区），跨被试的相对正交偏转 $Q_{\text{src}}^\top Q_{\text{tgt}} \approx I_C$ 非常接近单位阵，因此源域分类器直接在 $\tilde{X}^{(t)}$ 上就能取得极高的零样本准确率（如 Day 7 实验 3 实测：从 `65.62%` 直接飙升至 **`97.40%`**！）。
2. **EA 在什么极端情况下会失效？（概念偏移与正交旋转盲区）**  
   因为对任意正交阵 $Q \in O(C)$，$(Q \tilde{S})(Q \tilde{S})^\top = Q I_C Q^\top = I_C$，**仅靠无标签二阶统计量 $\bar{R}_k$ 永远无法感知纯正交旋转 $Q_k$**！如果某位马虎的实验员把受试者的脑电帽**前后戴反了 $180^\circ$**（相当于把左半球 `C3` 和右半球 `C4` 正交对调，$Q_{\text{tgt}} \neq Q_{\text{src}}$），EA 对齐后的协方差依然完美等于 $I_C$，但左手和右手的空间方向彻底反了（这就是 He & Wu 2020 第七节深刻指出的 **Concept Shift 概念偏移**！要消除大幅度正交旋转 $Q_k$，就必须引入少量有标签样本做有监督流形普氏对齐 Riemannian Procrustes Analysis, RPA，Rodrigues et al., 2019）。

---

## 四、SWE 在线部署指南：滑动窗口因果流式 EA 与 CAR 秩亏防爆护栏

在离线竞赛中，你可以一次性拿到测试受试者的全部 $200$ 个无标签试次求全局 $\bar{R}$（这属于直推式迁移学习 Transductive TL）。但在**真实商业实时闭环系统**中，用户刚开机第 1 秒，未来试次根本还没发生！我们必须遵循以下两条工业级工程规范：

### 1. 在线因果缓冲区（Causal Sliding-Buffer / EMA EA）与冷启动自适应收缩
当目标新用户上线后，每到达一个新试次（或每 $1\text{–}2\text{ s}$ 无标签静息/活动滑动窗）$X_t$，仅使用截至当前时刻已到达的历史窗口更新参考协方差：
- **滑动队列或指数移动平均（EMA）更新**：
  $$\hat{R}_t = (1 - \alpha) \hat{R}_{t-1} + \alpha \left(X_t X_t^\top\right) \quad \text{或取最近 } B \text{ 个试次的算术均值}$$
  这还能顺带追踪用户连续佩戴 2 小时后因出汗或导电膏变干引起的慢速非平稳漂移（Non-Stationarity Adaptation）！
- **冷启动小样本病态风险（$t = 1, 2, 3$ 时）**：刚开机前几个窗口，样本时间点数有限，经验协方差 $\hat{R}_t$ 特征值估计方差极大，最小特征值偏小会导致 $\lambda_{\min}^{-1/2}$ 剧烈放大高频传感器底噪。必须引入随样本数 $m_t$ 递减的**自适应收缩正则化（Adaptive Shrinkage）**：
  $$\hat{R}_{t, \text{reg}} = (1 - \gamma_t) \hat{R}_t + \gamma_t \cdot \frac{\text{tr}(\hat{R}_t)}{C} I_C, \qquad \gamma_t = \max\!\left(\gamma_{\min}, \; \frac{\kappa_0}{m_t}\right)$$
  实测表明（见 Day 7 实验 3），仅需积累前 **10–20 个无标签试次（或约 15–30 秒自然脑电）**，在线因果 EA 即可恢复离线全局 EA **$95\%$ 以上**的迁移增益！

### 2. ⚠️ 致命工程崩溃坑：对做过全脑共同平均参考（CAR）的数据直接跑无正则 EA！
把第 1 周 Day 5 的知识与今天串联起来——如果上游预处理工程师对 $C$ 通道脑电执行了全脑共同平均参考 $X_{\text{CAR}} = H_C X$（其中 $H_C = I_C - \frac{1}{C}\mathbf{1}_C \mathbf{1}_C^\top$）：
- 我们在第 1 周严格证明过：$\text{rank}(H_C) = C - 1$，全 1 向量 $\mathbf{1}_C$ 位于零空间（$H_C \mathbf{1}_C = \mathbf{0}$）！
- 因此，算术平均协方差 $\bar{R}_{\text{CAR}} = \frac{1}{n}\sum X_{\text{CAR}, i} X_{\text{CAR}, i}^\top$ **必然是秩亏奇异矩阵（$\text{rank} \le C - 1$）**，其理论最小特征值 $\lambda_1 = 0$，在 IEEE-754 双精度浮点下表现为 $\sim 10^{-15} \sim 10^{-12}$ 的舍入残差（条件数高达 $> 10^{16}$）！
- 若直接写 `eigvals ** (-0.5)`，则 $\lambda_1^{-1/2} \approx (10^{-14})^{-1/2} = 10^7$——**矩阵范数瞬间爆炸百万倍（Day 7 实验 3 实测高达 `7.143e+05`）**，把共模浮点舍入垃圾放大成毁天灭地的巨幅伪信号灌进 EEGNet！
- **两种标准工业级修复方案**：
  1. **收缩正则化法（最简单通用，推荐！）**：对 $\bar{R}$ 施加 $\gamma \in [10^{-3}, 10^{-2}]$ 的迹归一化球面收缩 $\bar{R}_{\text{shrunk}} = (1-\gamma)\bar{R} + \gamma \frac{\text{tr}(\bar{R})}{C} I_C$，将零特征值平稳抬升至 $\gamma \frac{\text{tr}(\bar{R})}{C}$；
  2. **子空间摩尔-彭罗斯伪逆平方根法（Subspace Pinched Inverse Square Root）**：截断剔除小于 $10^{-10} \cdot \lambda_{\max}$ 的零空间特征值（置其逆平方根因子为 $0$ 而非 $\infty$！），使对齐严格限制在 $(C-1)$ 维零和无参考子空间内，此时 $\frac{1}{n}\sum \tilde{X}_i \tilde{X}_i^\top = H_C$（子空间单位投影阵）！

> 💡 **求职项目灵感火花（Portfolio Spark）**：  
> **「Cross-Day Cap-Shift Simulator & Auto-Aligner（跨天歪戴脑电帽模拟器与自愈中间件）」**——利用球面谐波插值模拟用户第二天把脑电帽往左偏 $8^\circ$、并且某两个电极接触阻抗变差增益衰减 $60\%$ 的真实退化场景：展示普通预训练 EEGNet 准确率瞬间从 $88\%$ 跌至 $54\%$；随后一键开启你的 **Online Shrinkage-EA** 开关，看着屏幕右上角仅经过 12 秒无感静默阅读，系统自动锁死白化矩阵，控制光标重新恢复指哪打哪的丝滑跟手度！

---

## 五、Day 4 核心小结与课后练习指引

- **今日核心公式与结论**：
  1. 跨被试/跨天脑电分布偏移的物理主因是个体化导联场矩阵 $M_k$ 造成的空间协方差拉伸与混叠。
  2. **欧氏空间对齐（EA）** 通过 $\bar{R} = \frac{1}{n}\sum_{i=1}^n X_i X_i^\top$ 与 $\tilde{X}_i = \bar{R}^{-1/2} X_i$，以 **$O(C^3)$ 极低闭式开销、零目标域标签** 将任意受试者的平均空间协方差严格白化至单位阵 $I_C$，且因直接输出时域波形 $\tilde{X}_i$，完美兼容下游一切传统或深度模型（如 `EA + EEGNet`）。
  3. 工程落地上线必须配置**因果滑动窗口估计**（严禁偷看未来测试集试次）与**收缩正则化 / 零空间截断**（严防 CAR 重参考或坏导联导致的秩亏求逆爆炸），并清醒认识 EA 对纯正交大角度空间旋转（概念偏移）的理论盲区。

- **今日课后任务**（请前往 [Week05_Daily_Exercises.md](../exercises/Week05_Daily_Exercises.md) 完成 **Day 4 习题组 Q4.1 – Q4.3**）：
  - **Q4.1**：严格证明对任意可逆对称白化矩阵 $\bar{R}^{-1/2}$，EA 前后单被试内部的 CSP 广义特征值谱完全不变，并解释为什么它在**跨被试联合池化训练**时却能产生质的飞跃。
  - **Q4.2**：构造一个 $2\times 2$ 正交旋转反例矩阵 $Q(\theta)$，用代数证明当潜源各向同性时 $\bar{R} = I_2$ 对任意旋转角 $\theta$ 恒成立，从而定量导出当 $\theta > 90^\circ$ 时 EA 为何无法阻止准确率跌破 $50\%$。
  - **Q4.3**：推导在 $(C-1)$ 维 CAR 子空间上的伪逆半幂次算子 $\bar{R}^{+1/2}_{\text{pinv}}$，证明对齐后平均协方差精确等于中心化投影阵 $H_C$。
