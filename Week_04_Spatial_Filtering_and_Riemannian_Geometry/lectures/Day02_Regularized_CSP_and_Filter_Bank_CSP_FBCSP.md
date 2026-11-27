# 第 4 周 · Day 2 讲义：小样本协方差畸变、正则化 CSP（RCSP）谱系与滤波器组 CSP（FBCSP）

> **预计学习时间**：2.5 小时  
> **前置基础**：Day 1 标准 CSP 同步对角化、香农互信息 $I(X; Y)$、IIR/FIR 带通滤波器组  
> **核心学术参考**：Lotte, F., & Guan, C. (2011), "Regularizing Common Spatial Patterns to Improve BCI Designs: Unified Theory and New Algorithms", *IEEE Transactions on Biomedical Engineering*, 58(2), 355–362 (`DOI: 10.1109/TBME.2010.2082539`); Ledoit, O., & Wolf, M. (2004), *Journal of Multivariate Analysis*, 88(2), 365–411; Ang, K. K., Chin, Z. Y., Zhang, H., & Guan, C. (2008), "Filter Bank Common Spatial Pattern (FBCSP) in Brain-Computer Interface", *IEEE IJCNN*, 2390–2397; Grosse-Wentrup, M., & Buss, M. (2008), *IEEE TBME*, 55(8), 1991–2000.

---

## 一、为什么经典 CSP 在真实小样本与消费级头环上极其脆弱？

Day 1 推导的标准（Vanilla）CSP 在大样本、干净湿电极实验室数据上表现惊艳；但一旦进入真实临床康复或消费级产品场景——**用户只愿意配合 1–2 分钟快速校准（每类仅 $8\text{–}15$ 个试次）**，且使用 $C = 32\text{–}64$ 导高密度脑电帽或易松动的干电极——Vanilla CSP 的性能常常断崖式崩塌。其背后有两大严格的统计与物理病根：

### 1. 小样本协方差特征值谱扩散畸变（Marchenko-Pastur Eigenvalue Distortion）

在高维随机矩阵理论（Random Matrix Theory）中，著名的 **Marchenko-Pastur 定律** 揭示了一个违背朴素直觉的事实：即使真实总体协方差矩阵是完美的单位阵 $\Sigma_{\text{true}} = I_C$（所有真实特征值全部等于 $1$），只要通道维度与有效独立样本数之比 $q = \frac{C}{N_{\text{eff}}}$ 不可忽略（注意脑电经过窄带滤波后相邻采样点高度时间相关，$1\text{ s}$ 窄带信号的有效独立自由度 $N_{\text{eff}} \approx 2 B T$ 往往只有十几个！），经验样本协方差矩阵 $\hat{\Sigma}$ 的特征值虽然无偏（迹不变），但其分布会向两端剧烈劈裂扩散：
- **最大样本特征值被系统性高估**：$\hat{\lambda}_{\max} \approx (1 + \sqrt{q})^2 > 1$；
- **最小样本特征值被系统性低估并挤压向 $0$**：$\hat{\lambda}_{\min} \approx (1 - \sqrt{q})^2 \to 0$（当 $C \ge N_{\text{eff}}$ 时严格退化为 $0$！）。

现在回看 Day 1 的白化矩阵 $P = \hat{\Lambda}_c^{-1/2} \hat{U}_c^\top$：**无正则 CSP 恰恰要对复合协方差求逆平方根 $\hat{\lambda}_j^{-1/2}$！** 那些因有限样本涨落被偶然压低到接近 $0$ 的噪声子空间方向，被 $\hat{\lambda}_{\min}^{-1/2}$ 放大了数十倍，接着 CSP 在这些噪声方向上轻易找到“碰巧在训练集第 1 类的 8 个试次里方差略大、在第 2 类的 8 个试次里方差接近零”的伪判别方向——**训练集特征分离得无比漂亮，一上测试集立刻崩溃过拟合！**

### 2. 二范数平方对离群伪迹与跨场次电极微移的高敏感性

空间协方差基于二次项 $X X^\top$，若校准阶段某一个电极（如 `FC5`）接触不良产生了几次接触电势跳变（Pop Artifact），或者第二次佩戴脑电帽时导联整体偏移了 $5\text{ mm}$，Vanilla CSP 学出的空间滤波器往往带有正负剧烈振荡的尖峰大权重（即 $\|\mathbf{w}\|_2$ 极大、空间极其不平滑），对微小导联位移毫无抵抗力。

---

## 二、正则化 CSP（Regularized CSP, RCSP）统一双层分类体系（Lotte & Guan, 2011）

法国国家信息与自动化研究所（Inria）的 Fabien Lotte 与新加坡资讯通信研究院（I2R）的关存太（Cuntai Guan）在 2011 年 *IEEE TBME* 经典论文中，将文献中十余种零散改进统一归纳为**两个正交层级的正则化框架**：

```mermaid
flowchart TD
    Raw["小样本校准试次 X_{c,i}"] --> L1["层级一：协方差矩阵估计正则化\n(修正谱畸变 · 融合跨被试先验)"]
    L1 --> Shrink["1A. 解析收缩 (Ledoit-Wolf / OAS)\nΣ̃_c = (1-γ)Σ̂_c + γ(tr(Σ̂_c)/C)·I_C"]
    L1 --> Generic["1B. 跨被试先验混合\nΣ̌_c = (1-β)Σ_c + β G_c"]
    Shrink --> L2["层级二：瑞利商目标函数惩罚正则化\nJ_{P1}(w) = (w^T Σ̃₁ w) / (w^T Σ̃₂ w + α w^T K w)"]
    Generic --> L2
    L2 --> K1["K = I_C : Tikhonov 权重范数抑制 (TRCSP)"]
    L2 --> K2["K = D_G - W_G : 电极图拉普拉斯空间平滑 (SRCSP)"]
    L2 --> K3["K = Σ_artifact : 眨眼/咬牙伪迹子空间定向压制"]
```

### 层级一：协方差矩阵估计层面的正则化（Covariance Matrix Estimation Regularization）

1. **解析向球面收缩（Analytical Shrinkage / Ledoit-Wolf, 2004）**：  
   将病态的经验协方差 $\hat{\Sigma}_c$ 与条件数为 $1$ 的各向同性球面目标矩阵 $T = \nu I_C$（其中 $\nu = \frac{\operatorname{tr}(\hat{\Sigma}_c)}{C}$ 为平均特征值）做凸组合：
   $$\tilde{\Sigma}_c(\gamma) = (1 - \gamma)\hat{\Sigma}_c + \gamma \frac{\operatorname{tr}(\hat{\Sigma}_c)}{C} I_C, \quad \gamma \in [0, 1]$$
   - **谱几何效果**：所有特征向量保持不变，第 $j$ 个特征值被线性拉向均值 $\tilde{\lambda}_j = (1 - \gamma)\hat{\lambda}_j + \gamma \nu$！原本趋近于 $0$ 的病态小特征值被垫高了至少 $\gamma \nu$，矩阵条件数上限被严格锁死在 $\kappa(\tilde{\Sigma}_c) \le \frac{(1-\gamma)\hat{\lambda}_{\max} + \gamma \nu}{\gamma \nu} < 1 + \frac{C(1-\gamma)}{\gamma}$，彻底根除了白化求逆爆炸！
   - **免调参优势**：借助 Ledoit-Wolf (2004) 定理（我们将在 Day 4 给出完整均方误差导数推导，并在实验脚本中从零实现），最优收缩强度 $\gamma^*$ 可直接由样本四阶矩一步闭式算出，**无需耗时的网格搜索交叉验证**！

2. **跨被试通用协方差先验收缩（Generic Learning Shrinkage）**：  
   若有历史数据库中的 $M$ 名其他受试者同任务协方差均值 $G_c$，可先做跨被试融合 $\check{\Sigma}_c(\beta) = (1 - \beta)\hat{\Sigma}_c + \beta G_c$，再施加球面收缩 $\gamma$。当新用户校准试次极少（如每类仅 5 次）时，较大的 $\beta$ 提供稳健的先验运动区拓扑骨架。

### 层级二：CSP 目标函数层面的二次惩罚正则化（Objective Function Regularization）

在标准方差比瑞利商的分母中显式加入二次型先验惩罚项 $P(\mathbf{w}) = \mathbf{w}^\top K \mathbf{w}$（其中 $K \succeq 0$ 为对称半正定惩罚矩阵，$\alpha \ge 0$ 为正则化超参数）：

$$\max_{\mathbf{w}} \; J_{P_1}(\mathbf{w}) = \frac{\mathbf{w}^\top \tilde{\Sigma}_1 \mathbf{w}}{\mathbf{w}^\top \tilde{\Sigma}_2 \mathbf{w} + \alpha \, \mathbf{w}^\top K \mathbf{w}} = \frac{\mathbf{w}^\top \tilde{\Sigma}_1 \mathbf{w}}{\mathbf{w}^\top (\tilde{\Sigma}_2 + \alpha K) \mathbf{w}}$$

> **关键代数差异注意（非对称双趟求解！）**：  
> 加入惩罚项 $\alpha K$ 后，最大化类别 1 对类别 2 的目标 $J_{P_1}(\mathbf{w})$ 对应广义特征值问题：
> $$\tilde{\Sigma}_1 \mathbf{w} = \lambda (\tilde{\Sigma}_2 + \alpha K) \mathbf{w} \quad \text{（取最大 } m \text{ 个特征向量）}$$
> 注意此时最小特征向量对应的是使**分子** $\mathbf{w}^\top \tilde{\Sigma}_1 \mathbf{w}$ 极小化，并**不自动等价于**同时压制惩罚项 $\mathbf{w}^\top K \mathbf{w}$ 并最大化类别 2！因此，在 RCSP 中必须对称地再解第 2 个广义特征值问题：
> $$\tilde{\Sigma}_2 \mathbf{w} = \lambda (\tilde{\Sigma}_1 + \alpha K) \mathbf{w} \quad \text{（同样取最大 } m \text{ 个特征向量）}$$
> 将两趟求出的前 $m$ 个特征向量拼成 $W_{2m} \in \mathbb{R}^{C \times 2m}$！

根据物理需求设计不同的惩罚核矩阵 $K$，便衍生出三大经典算法（Lotte & Guan, 2011 评测表明 **TRCSP** 在跨被试平均上最稳定高效）：

1. **Tikhonov 正则化 CSP（TRCSP，$K = I_C$）**：  
   惩罚 $\|\mathbf{w}\|_2^2 = \mathbf{w}^\top \mathbf{w}$，直接抑制过大的空间滤波器权重系数。在阵列波束成形（EE MVDR Beamforming）中，这等价于**对角加载（Diagonal Loading / White Noise Gain Constraint）**，防止为了对准微弱信号差而过度放大传感器独立热噪声！
2. **空间平滑正则化 CSP（SRCSP，$K = D_G - W_G$）**：  
   已知各电极三维头皮坐标 $\mathbf{r}_i \in \mathbb{R}^3$，构造高斯邻接亲和矩阵 $[W_G]_{ij} = \exp\!\left(-\frac{\|\mathbf{r}_i - \mathbf{r}_j\|_2^2}{2 r_0^2}\right)$ 及度对角阵 $[D_G]_{ii} = \sum_j [W_G]_{ij}$，令图拉普拉斯矩阵 $K = D_G - W_G$。根据图信号处理恒等式：
   $$\mathbf{w}^\top (D_G - W_G) \mathbf{w} = \frac{1}{2} \sum_{i=1}^C \sum_{j=1}^C [W_G]_{ij} (w_i - w_j)^2$$
   这迫使空间相邻电极的滤波权重光滑过渡，显著增强对**脑电帽每次佩戴轻微移位**的鲁棒性！
3. **伪迹不变 CSP（Artifact-Invariant CSP，$K = \hat{\Sigma}_{\text{art}}$）**：  
   校准开始前让用户故意眨眼 5 秒、咬牙 5 秒、轻微转头 5 秒，算出纯伪迹协方差 $\hat{\Sigma}_{\text{art}}$ 作为惩罚矩阵 $K$。最大化 $J_{P_1}$ 迫使分母中的 $\mathbf{w}^\top \hat{\Sigma}_{\text{art}} \mathbf{w} \to 0$，即在提取运动想象信号的同时自动将眼电和肌电投射进滤波器的零空间！

---

## 三、滤波器组共空间模式（FBCSP, Ang et al., 2008）：统御 BCI 竞赛十年的工业级基准

### 1. 为什么要做频带细分？（个体节律响应频带的巨大差异）

在传统 CSP 中，人们习惯先用一个宽带滤波器（如 $8\text{–}30\text{ Hz}$）对所有受试者一刀切。但这在生理上存在严重缺陷：
- 受试者甲可能在窄频带 $9\text{–}12\text{ Hz}$ 有强烈的对侧 $\mu$-ERD，而在 $14\text{–}30\text{ Hz}$ 完全只有宽带肌电噪声；若用 $8\text{–}30\text{ Hz}$ 宽带算协方差，$14\text{–}30\text{ Hz}$ 的无用噪声直接污染了 $\Sigma_1, \Sigma_2$！
- 更棘手的是，受试者乙可能在 $10\text{ Hz}$ 发生 **ERD（功率下降）**，却同时在 $22\text{ Hz}$ 发生谐波或反跳 **ERS（功率上升）**！把这两个方向相反的频带混在一个宽带协方差里，一降一升互相抵消，宽带 CSP 直接变成“瞎子”！

关存太团队提出的 **滤波器组共空间模式（Filter Bank CSP, FBCSP, Ang et al., 2008 / 2012）** 横扫了 **BCI Competition IV Dataset 2a（四分类 MI）与 Dataset 2b（二分类 MI）全部第一名**，至今仍是所有深度学习模型（EEGNet / Conformer）在论文中必须对比的传统算法天花板！

### 2. FBCSP 四阶段流水线完整拆解

```mermaid
flowchart LR
    EEG["多通道原始脑电\nX ∈ R^{C×T}"] --> FB["Stage 1: 9 子带滤波器组\n4-8, 8-12, ..., 36-40 Hz\n(Chebyshev II / Butterworth)"]
    FB --> SubCSP["Stage 2: 逐子带独立 CSP\n第 b 带算 W^{(b)} ∈ R^{C×2m}\n提取 9×2m 维对数方差 v"]
    SubCSP --> MIBIF["Stage 3: 互信息特征选择\nMIBIF 选 Top-k 特征\n并强制补齐对称配对滤波器!"]
    MIBIF --> CLF["Stage 4: 模式分类器\n朴素贝叶斯 Parzen 窗\n或 Shrinkage LDA / SVM"]
```

1. **Stage 1：多子带时域滤波（Filter Bank Decomposition）**  
   使用 **9 个无重叠（或微重叠）带通滤波器** 覆盖 $4\text{–}40\text{ Hz}$，带宽步长 $4\text{ Hz}$：
   $$\mathcal{B} = \{[4, 8], [8, 12], [12, 16], [16, 20], [20, 24], [24, 28], [28, 32], [32, 36], [36, 40]\}\text{ Hz}$$
   （原论文离线采用零相位 Chebyshev Type II 阻带衰减 $30\text{ dB}$；**实时在线系统**必须改用低阶因果 Butterworth / Chebyshev 双二阶节级联 `sosfilt` 并在每个数据块间严格为全部 9 个子带独立维护状态张量 `zi`！）。

2. **Stage 2：子带独立空间滤波（Sub-band Spatial Filtering）**  
   对第 $b \in \{1, \dots, 9\}$ 个子带的数据集独立求解 CSP 投影矩阵 $W_{2m}^{(b)} \in \mathbb{R}^{C \times 2m}$（通常取 $m = 2$，即每子带 $4$ 个特征），提取对数方差特征向量 $\mathbf{f}^{(b)} \in \mathbb{R}^{2m}$。拼接全部 9 个子带得到联合高维特征向量：
   $$\mathbf{v} = \left[ (\mathbf{f}^{(1)})^\top, \, (\mathbf{f}^{(2)})^\top, \, \dots, \, (\mathbf{f}^{(9)})^\top \right]^\top \in \mathbb{R}^{9 \times 2m} \quad (m=2 \implies 36\text{ 维})$$

3. **Stage 3：基于互信息的个体特征选择（MIBIF）及强制对称配对法则**  
   $36$ 维特征中往往只有 $2\text{–}3$ 个核心生理子带真正包含判别信息。**MIBIF（Mutual Information-Based Best Individual Feature）** 在**当前训练折内**对每个标量特征维度 $v_j$（$j=1,\dots,18m$）估计其与离散类别标签 $\omega \in \{1, 2\}$ 之间的香农互信息：
   $$I(v_j; \omega) = H(\omega) - H(\omega \mid v_j) = -\sum_{\omega=1}^2 P(\omega)\log_2 P(\omega) + \int_{-\infty}^{+\infty} \sum_{\omega=1}^2 p(\omega, v_j) \log_2 P(\omega \mid v_j) \, dv_j$$
   其中条件类概率密度 $p(v_j \mid \omega)$ 通过一维高斯核 Parzen 窗估计（核宽 $\sigma_h = \left(\frac{4}{3 N_\omega}\right)^{1/5} \hat{\sigma}_{v_j}$），再利用贝叶斯公式 $P(\omega \mid v_j) = \frac{p(v_j \mid \omega)P(\omega)}{\sum_{c=1}^2 p(v_j \mid c)P(c)}$ 在训练集样本点上求经验期望近似积分：
   $$\hat{I}(v_j; \omega) = H(\omega) + \frac{1}{N_{\text{train}}} \sum_{i=1}^{N_{\text{train}}} \log_2 \hat{P}(\omega_i \mid v_{i,j})$$
   - **FBCSP 最精妙的工程细节——成对补齐规则（Complementary Pairing Rule）**：  
     选出互信息最高的前 $k$ 个特征（原论文默认 $k = 4$）后，如果某个子带的第 $1$ 个特征（最大特征值方向 $\mathbf{w}_1^{(b)}$）被选中，而它对应的对称互补特征（最小特征值方向 $\mathbf{w}_C^{(b)}$）未被选入前 $k$ 名，**算法强制将其互补配对特征一并拉入特征集**！原因见 Day 1：单侧 ERD 特征与对侧互补特征构成对数方差差分对，能自动抵消该频带的全脑共模基线功率漂移！

4. **Stage 4：分类决策**  
   将筛选出的 $d \in [k, 2k]$ 维精炼特征送入朴素贝叶斯 Parzen 窗（NBPW）、Shrinkage LDA 或线性/RBF SVM 输出最终控制指令。

---

## 四、从二分类走向多分类 CSP（左手 · 右手 · 双足 · 舌头，$Z > 2$）

瑞利商广义特征值分解在数学上只对**一对矩阵 $(\Sigma_1, \Sigma_2)$** 存在精确闭式同步对角化解；当类别数 $Z \ge 3$（例如 BCI Competition IV-2a 的四分类：$1=\text{左手}, 2=\text{右手}, 3=\text{双足}, 4=\text{舌头}$）时，一般不存在单个可逆矩阵 $W$ 能同时精确对角化 3 个以上任意对称正定矩阵！工程上主要有三种扩展范式：

| 多分类策略 | 滤波器组数（$Z=4$） | 核心数学做法 | 工程优缺点对比 |
| :--- | :---: | :--- | :--- |
| **一对多（One-vs-Rest, OVR）** | $Z = 4$ 组 CSP | 第 $z$ 组求解 $\Sigma_z \mathbf{w} = \lambda \left(\Sigma_z + \frac{1}{Z-1}\sum_{k \neq z} \Sigma_k\right)\mathbf{w}$，共提取 $Z \times 2m$ 维特征送入多类分类器或 OVR 投票 | 计算最快、与 FBCSP 结合最成熟（Ang et al., 2012 多类冠军方案）；但混合余类协方差呈多模态分布 |
| **一对一（One-vs-One, OVO）** | $\binom{Z}{2} = 6$ 组 CSP | 每两类 $(z_1, z_2)$ 独立训练一组二分类 CSP + LDA，测试时由 $\binom{Z}{2}$ 个二分类器多数投票或概率耦合（Pairwise Coupling） | 每对类别边界最锐利；但随类别数按 $O(Z^2)$ 膨胀，当 $Z$ 较大时实时计算开销重 |
| **近似联合对角化（AJD, Grosse-Wentrup & Buss, 2008）** | $1$ 组共享 $W$ | 用 Pham / Cardoso JADE 迭代算法寻找近似联合对角化全部 $\{\Sigma_1, \dots, \Sigma_Z\}$ 的单一矩阵 $W$，再用互信息选出最具多类判别力的 $K$ 个分量 | 无需成倍堆叠 CSP 组，物理意义接近监督盲源分离（BSS）；但迭代优化耗时略高于闭式 EVD（详见 Day 6 `Paper01` 表 1 对比基准！） |

---

## 五、SWE 实时流性能预算与交叉验证陷阱

1. **实时流滤波器组向量化优化**：  
   在 $f_s = 250\text{ Hz}, C = 32$ 通道、9 个四阶带通子带（每个四阶带通含 $4$ 个二阶节 SOS）下，若用 Python `for band in range(9): for ch in range(32):` 双重循环逐通道滤波，函数调度开销会导致单帧延迟飙升！在生产代码中，应将全部 9 个子带与 32 个通道展平为单一批次维度 `B = 9 * 32 = 288`，在一个紧凑的 `numpy` 向量化双二阶节循环（或 C++ Eigen SIMD）中同步推进，每 $40\text{ ms}$（$10$ 个采样点）耗时仅 **$< 0.3\text{ ms}$**！
2. **嵌套特征选择泄露警钟**：  
   FBCSP 包含**两个监督学习环节**（Stage 2 子带 CSP + Stage 3 互信息特征选择 MIBIF）。无论是 CSP 还是 MIBIF，都必须被严密包裹在 Scikit-Learn 风格的 `Pipeline([('fbcsp', FBCSP()), ('clf', ShrinkageLDA())])` 内部，严禁在全集上先挑出“最优的 4 个互信息子带”再做交叉验证！

> 💡 **求职项目灵感火花（Portfolio Spark）**：  
> **「MyRhythm-Profiler：个人感觉运动皮层响应式频带自动体检报告生成器」** —— 运动想象 BCI 领域著名的“BCI 盲（BCI Illiteracy，约 $15\%\text{–}30\%$ 初学者宽带准确率低于 $70\%$）”很大一部分其实是宽带滤波配错了个人的最佳响应频段！你可以开发一个 3 分钟快速运动想象评估工具：后台跑完 9 子带 Regularized FBCSP + MIBIF 后，自动为用户生成一份媲美医院检验单的可视化 PDF/HTML 体检卡——标出用户的**专属黄金共振频带**（例如 `11.2–14.8 Hz Upper-Mu` 与 `21.0–25.0 Hz Beta`）、**Haufe 运动区偶极子对称指数**以及**Ledoit-Wolf 电极噪声健康度评分**。这在康复医疗器械公司（如傅利叶、司羿智能、强脑、博睿康）面试中会极具杀伤力！

---

## 六、Day 2 课后练习指引

请打开 [Week04_Daily_Exercises.md](../exercises/Week04_Daily_Exercises.md) 完成 **Day 2 习题组（Q2.1 – Q2.3）**：
- **Q2.1**：推导收缩正则化后复合协方差矩阵条件数 $\kappa(\tilde{\Sigma}_c)$ 的精确解析上界；
- **Q2.2**：图拉普拉斯空间正则化恒等式 $\mathbf{w}^\top (D_G - W_G)\mathbf{w} = \frac{1}{2}\sum_{i,j} w_{ij}(w_i - w_j)^2$ 严格证明及非对称双趟 RCSP 求解推演；
- **Q2.3**：分析当一个受试者在 $10\text{ Hz}$ 发生 ERD（功率减半）同时在 $20\text{ Hz}$ 发生等能量 ERS（功率翻倍）时，宽带 CSP 与 FBCSP 的定量信噪比差异。
