# 第 4 周 · Day 4 讲义：事件相关电位（ERP）空间滤波 —— xDAWN 算法（QR+SVD 稳定解法）与解析收缩 LDA

> **预计学习时间**：2.5 小时  
> **前置基础**：最小二乘线性回归与正交投影算子、矩阵 QR 与 SVD 分解、高斯贝叶斯线性判别分析（LDA）  
> **核心学术参考**：Rivet, B., Souloumiac, A., Attina, V., & Gibert, G. (2009), "xDAWN Algorithm to Enhance Evoked Potentials: Application to Brain–Computer Interface", *IEEE Transactions on Biomedical Engineering*, 56(8), 2035–2043 (`DOI: 10.1109/TBME.2009.2012869`); Blankertz, B., Lemm, S., Treder, M., Haufe, S., & Müller, K.-R. (2011), "Single-trial analysis and classification of ERP components — A tutorial", *NeuroImage*, 56(2), 814–825 (`DOI: 10.1016/j.neuroimage.2010.06.048`).

---

## 一、从第一性原理发问：为什么大名鼎鼎的 CSP 在 P300 / ERP 上会彻底失效？

在前三天我们看到，运动想象（ERD/ERS）属于**锁时但不锁相（Time-Locked, Non-Phase-Locked）**的频带振荡能量调制，CSP 靠对比两类空间协方差矩阵 $\Sigma_1$ 和 $\Sigma_2$ 大杀四方。许多初学者自然会问：“那在 P300 矩阵拼写器、快速序列视觉呈现（RSVP）目标检测或错误相关电位（ErrP，大脑发现机器出错后 $250\text{ ms}$ 冒出的负正双峰实时纠错信号！）上，直接套一套二分类 CSP 行不行？”

**答案是：几乎完全无效（单试次分类 AUC 接近随机抛硬币 $0.50$）！** 原因可以通过一个仅需两行的严格代数定理彻底证穿：

### 【时间置换不变性定理（Time-Permutation Invariance of Spatial Covariance）】

设单试次多通道脑电片段为 $X = [\mathbf{x}(1), \mathbf{x}(2), \dots, \mathbf{x}(T)] \in \mathbb{R}^{C \times T}$。任取一个 $T \times T$ **置换矩阵（Permutation Matrix）** $\Pi$（满足正交性 $\Pi \Pi^\top = I_T$），把该试次内的 $T$ 个时间采样点顺序彻底随机打乱洗牌，生成毫无时间波形结构的乱序矩阵 $\tilde{X} = X \Pi$。计算打乱后的空间样本协方差矩阵：

$$\hat{\Sigma}_{\tilde{X}} = \frac{1}{T-1} \tilde{X} \tilde{X}^\top = \frac{1}{T-1} (X \Pi)(\Pi^\top X^\top) = \frac{1}{T-1} X (\Pi \Pi^\top) X^\top = \frac{1}{T-1} X X^\top = \hat{\Sigma}_X$$

**一字不差，完全不变！** 这揭示了两个致命事实：
1. **丢失 100% 锁时锁相波形结构**：ERP 的核心判别特征恰恰在于**精确潜伏期上的瞬态时域波形极性与形态**（例如视觉靶刺激后约 $180\text{–}220\text{ ms}$ 在枕颞区出现负向波谷 **N200**，随后在 $300\text{–}450\text{ ms}$ 在顶中央区 `Pz/Cz` 涌起正向宽峰 **P300**）。纯空间协方差 $X X^\top$ 把时间轴直接内积求和积分掉了，无论正峰在 $300\text{ ms}$ 还是负峰在 $300\text{ ms}$、甚至把整段波形倒放或随机打碎，其空间协方差完全一样！
2. **单试次能量微弱**：单试次 P300 峰值仅 $2\text{–}8\,\mu\text{V}$ 且持续仅约 $150\text{ ms}$，而背景自发脑电（$1\text{–}16\text{ Hz}$）均方根幅度高达 $15\text{–}40\,\mu\text{V}$；靶试次（Target）与非靶试次（Non-Target）的总空间协方差几乎均由同分布的背景脑电主导，$\Sigma_{\text{target}} \approx \Sigma_{\text{non-target}}$，导致 CSP 完全找不到差异方向！

要在 ERP 上实施最优空间滤波，我们的优化准则绝不能是“两类总方差之比”，而必须是**“锁时锁相诱发波形能量（Evoked Signal Power）与全记录总能量（Signal + Ongoing Noise Power）之比”**——这就是法国格勒诺布尔 GIPSA-lab 的 Bertrand Rivet 与 Antoine Souloumiac 于 2009 年提出的 **xDAWN 算法**！

---

## 二、xDAWN 空间滤波算法（Rivet et al., 2009）严格推导

### 1. 支持快速重叠刺激解卷积的连续时空线性生成模型

在经典的 P300 行列闪烁或 RSVP 图像快速搜寻中，为了追求高通信速率，相邻两次视觉闪烁的**刺激起始间隔（Stimulus Onset Asynchrony, SOA，典型仅 $100\text{–}175\text{ ms}$）远小于单次 P300 响应的持续长度（约 $600\text{–}1000\text{ ms}$）**！这意味着前一次闪烁诱发的慢波尾巴会直接叠加在后三次闪烁的脑电窗口上（**相邻试次波形混叠 Epoch Overlap**）。

xDAWN 没有局限于切分孤立试次，而是直接在**整段连续记录的脑电矩阵 $X \in \mathbb{R}^{N_t \times C}$**（注意约定：行数为全记录总采样点数 $N_t$，列数为通道数 $C$，已做 $1\text{–}16\text{ Hz}$ 带通零均值化）上建立托普利茨卷积生成方程：

$$X = D_1 A_1 + N$$

- $A_1 \in \mathbb{R}^{N_e \times C}$：待估计的真实**靶刺激诱发电位（Target ERP）时空响应矩阵**（持续 $N_e$ 个采样点，如 $1\text{ s} \times 128\text{ Hz} = 128$ 行）；
- $D_1 \in \mathbb{R}^{N_t \times N_e}$：已知的稀疏 0-1 **托普利茨刺激设计矩阵（Toeplitz Stimulus Design Matrix）**——若第 $m$ 次靶刺激在全局采样时刻 $\tau_m$ 亮起，则在 $D_1$ 的第 $\tau_m$ 行至 $\tau_m + N_e - 1$ 行嵌入一个 $N_e \times N_e$ 的单位矩阵 $I_{N_e}$（即 $[D_1]_{t, k} = 1 \iff \exists m \text{ s.t. } t - \tau_m = k$）；
- $N \in \mathbb{R}^{N_t \times C}$：零均值背景自发脑电与测量噪声。

> **进阶去混叠技巧（双设计矩阵版本 $X = D_1 A_1 + D_2 A_2 + N$）**：  
> 在极高速闪烁下，每一次闪烁（无论是不是用户盯着的靶目标！）都会在枕叶诱发通用的高频视觉闪烁诱发电位（Flash VEP，$A_2$），而只有靶闪烁会额外叠加认知 P300（$A_1$）。令联合设计矩阵 $D = [D_1, D_2] \in \mathbb{R}^{N_t \times 2N_e}$（$D_1$ 标记靶闪烁，$D_2$ 标记全部闪烁），通过最小二乘联立求解 $\hat{A} = [\hat{A}_1^\top, \hat{A}_2^\top]^\top = (D^\top D)^{-1} D^\top X$，就能在数学上自动把重影混叠的相邻闪烁 VEP 干净剥离（Linear Deconvolution）！当刺激间隔不重叠（$\text{SOA} \ge N_e$）时，$D_1^\top D_1 = K_1 I_{N_e}$（$K_1$ 为靶试次总数），最小二乘解自动退化为我们熟悉的**靶试次算术平均 ERP**：$\hat{A}_1 = (D_1^\top D_1)^{-1} D_1^\top X = \frac{1}{K_1} \sum_{m=1}^{K_1} X_{\text{epoch}, m}$！

### 2. 诱发信噪比（SSNR）瑞利商与“双薄 QR + SVD”零求逆稳定求解器

对于单靶矩阵情形 $\hat{A}_1 = (D_1^\top D_1)^{-1} D_1^\top X$，施加空间滤波器列向量 $\mathbf{u} \in \mathbb{R}^C$ 后：
- 整段重构出的靶诱发信号投影序列为 $\hat{\mathbf{s}}_{\text{evoked}} = D_1 \hat{A}_1 \mathbf{u} \in \mathbb{R}^{N_t}$，其总能量为 $\mathbf{u}^\top (\hat{A}_1^\top D_1^\top D_1 \hat{A}_1) \mathbf{u}$；
- 整段实际记录信号投影序列为 $\mathbf{z}_{\text{total}} = X \mathbf{u} \in \mathbb{R}^{N_t}$，其总能量为 $\mathbf{u}^\top (X^\top X) \mathbf{u}$。

xDAWN 定义并最大化**信号对信号加噪声功率比（Signal-to-Signal-plus-Noise Ratio, SSNR）**：

$$\max_{\mathbf{u} \neq \mathbf{0}} \; \operatorname{SSNR}(\mathbf{u}) = \frac{\mathbf{u}^\top \left( \hat{A}_1^\top D_1^\top D_1 \hat{A}_1 \right) \mathbf{u}}{\mathbf{u}^\top \left( X^\top X \right) \mathbf{u}}$$

如果初级工程师直接写出 `inv(X.T @ X) @ (A1.T @ D1.T @ D1 @ A1)`，当 $N_t$ 很大或通道高共线时，$\kappa(X^\top X) = \kappa(X)^2$ 会损失一半有效浮点尾数位数！Rivet et al. (2009) 给出了堪称教科书典范的 **双薄 QR 分解 + 奇异值分解（QR + SVD）** 求解流：

```mermaid
flowchart LR
    Inputs["连续脑电 X ∈ R^{N_t×C}\n刺激设计矩阵 D₁ ∈ R^{N_t×N_e}"] --> QR["步骤 1：双薄 QR 正交分解\nX = Q_x R_x (Q_x^T Q_x = I_C)\nD₁ = Q_d R_d (Q_d^T Q_d = I_{N_e})"]
    QR --> Core["步骤 2：构造核心投影核\nM = Q_d^T Q_x ∈ R^{N_e×C}\n(条件数永不超过 1!)"]
    Core --> SVD["步骤 3：紧凑奇异值分解\nQ_d^T Q_x = Φ Σ Ψ^T"]
    SVD --> Out["步骤 4：三角回代得滤波器与模式\n空间滤波器 U = R_x^(-1) Ψ\n正向空间模式 A_pat = R_x^T Ψ"]
```

**【四步严格代数推导】**：
1. 对 $X \in \mathbb{R}^{N_t \times C}$ 与 $D_1 \in \mathbb{R}^{N_t \times N_e}$ 分别做经济型（Reduced）QR 分解：
   $$X = Q_x R_x \quad (Q_x \in \mathbb{R}^{N_t \times C}, \, R_x \in \mathbb{R}^{C \times C}\text{ 上三角可逆}), \qquad D_1 = Q_d R_d \quad (Q_d \in \mathbb{R}^{N_t \times N_e}, \, R_d \in \mathbb{R}^{N_e \times N_e}\text{ 上三角可逆})$$
2. 将最小二乘估计 $\hat{A}_1 = (D_1^\top D_1)^{-1} D_1^\top X$ 代入分子投影项 $D_1 \hat{A}_1$，利用 $Q_d^\top Q_d = I_{N_e}$ 消去全部 $R_d$：
   $$D_1 \hat{A}_1 = Q_d R_d (R_d^\top Q_d^\top Q_d R_d)^{-1} R_d^\top Q_d^\top X = Q_d R_d R_d^{-1} R_d^{-\top} R_d^\top Q_d^\top (Q_x R_x) = Q_d Q_d^\top Q_x R_x$$
   因此分子二次型简化为：
   $$\mathbf{u}^\top \hat{A}_1^\top D_1^\top D_1 \hat{A}_1 \mathbf{u} = \| D_1 \hat{A}_1 \mathbf{u} \|_2^2 = \| Q_d (Q_d^\top Q_x R_x \mathbf{u}) \|_2^2 = \| Q_d^\top Q_x R_x \mathbf{u} \|_2^2$$
   同时分母二次型简化为：
   $$\mathbf{u}^\top X^\top X \mathbf{u} = \| Q_x R_x \mathbf{u} \|_2^2 = \| R_x \mathbf{u} \|_2^2$$
3. 作白化坐标代换 $\mathbf{v} = R_x \mathbf{u} \iff \mathbf{u} = R_x^{-1} \mathbf{v}$，原广义瑞利商瞬间化为标准欧氏二范数奇异值问题：
   $$\max_{\mathbf{v} \neq \mathbf{0}} \; \frac{\| (Q_d^\top Q_x) \mathbf{v} \|_2^2}{\| \mathbf{v} \|_2^2}$$
4. 对小尺寸核心矩阵 $Q_d^\top Q_x \in \mathbb{R}^{N_e \times C}$（如 $128 \times 16$，两个列标准正交矩阵的内积，其奇异值必然严格落在 $[0, 1]$ 内！）做薄奇异值分解：
   $$Q_d^\top Q_x = \Phi \Sigma \Psi^\top, \quad \Sigma = \operatorname{diag}(\sigma_1, \dots, \sigma_C), \quad 1 \ge \sigma_1 \ge \dots \ge \sigma_C \ge 0$$
   立得全部按诱发信噪比 $\sigma_k^2$ 从高到低排列的最优空间滤波器矩阵 $U_{\text{xDAWN}} = R_x^{-1} \Psi \in \mathbb{R}^{C \times C}$（直接用上三角回代 `np.linalg.solve(Rx, Psi)` 求解！），而根据 Day 1 的 Haufe 定理（由于 $\Sigma_x \propto R_x^\top R_x$ 且 $U^\top R_x^\top R_x U = \Psi^\top \Psi = I_C$），对应的**正向生理空间模式矩阵**更是优雅到无需任何除法：$A_{\text{pattern}} \propto R_x^\top \Psi$！

在实际 P300 解码中，通常只需保留**前 $K = 2 \sim 4$ 列** xDAWN 空间滤波器，即可浓缩超过 $90\%$ 的诱发电位能量，将原始 $C = 32$ 或 $64$ 导脑电压缩了 $10\text{–}20$ 倍，同时滤除眨眼与自发 $\alpha$ 噪声！

---

## 三、高维时空 ERP 特征与解析收缩线性判别分析（Shrinkage LDA, Blankertz et al., 2011）

### 1. ERP 时空展平特征的“维度灾难（Small-$N$, Large-$D$）”

经过 xDAWN 降维（保留 $K$ 个虚拟通道，或直接取 $C$ 个原始通道）并抗混叠降采样至 $20\text{–}32\text{ Hz}$（根据采样定理，ERP 能量集中在 $0.5\text{–}12\text{ Hz}$，$24\text{–}32\text{ Hz}$ 采样率足以无损保留波形形态！）后，每个刺激后 $0\text{–}800\text{ ms}$ 试次拥有 $T_d \approx 20\text{–}26$ 个时间采样点。将其展平为**时空联合特征向量（Spatio-Temporal Feature Vector）**：

$$\mathbf{z}_i = \operatorname{vec}\!\left( U_K^\top X_i \right) \in \mathbb{R}^D, \quad D = K \times T_d \text{（或未空间降维时 } D = C \times T_d \approx 64 \times 20 = 1280\text{ 维！）}$$

早期 BCI2000 拼写器普遍使用 Farwell & Donchin (1988) / Krusienski et al. (2006) 的**逐步线性判别分析（Stepwise LDA, SWLDA）**——靠启发式前向/后向 $p$-value 检验硬挑 60 个特征来规避奇异性。但柏林脑机接口团队（Blankertz et al., *NeuroImage*, 2011）通过大规模严格评测证明：**SWLDA 不仅训练慢、在小样本下特征选择极不稳定（见 Day 6 `Paper01` 图 5 实测对比！），而且全面劣于保留全部特征但对类内协方差做解析收缩的 Shrinkage LDA（sLDA）！**

### 2. 解析收缩 LDA（Ledoit-Wolf / Schäfer-Strimmer 闭式最优 $\gamma^*$）完整数学推导

回忆二分类费希尔/高斯线性判别分析（LDA）：设正负两类特征均值分别为 $\hat{\boldsymbol{\mu}}_1, \hat{\boldsymbol{\mu}}_0 \in \mathbb{R}^D$，共享类内残差集为 $\{\tilde{\mathbf{z}}_k = \mathbf{z}_k - \hat{\boldsymbol{\mu}}_{y_k}\}_{k=1}^n$，经验类内协方差为 $\hat{\Sigma}_W = \frac{1}{n} \sum_{k=1}^n \tilde{\mathbf{z}}_k \tilde{\mathbf{z}}_k^\top$。
- **奇异性危机**：当校准样本数 $n = 150 < D = 500$ 时，$\operatorname{rank}(\hat{\Sigma}_W) \le n - 2 < D$，$\hat{\Sigma}_W$ 存在至少 $D - n + 2 = 352$ 个**严格等于 $0$ 的特征值**，经典公式 $\mathbf{w} = \hat{\Sigma}_W^{-1}(\hat{\boldsymbol{\mu}}_1 - \hat{\boldsymbol{\mu}}_0)$ 直接不可逆崩溃！

我们引入以缩放单位阵 $T = \nu I_D$（其中 $\nu = \frac{\operatorname{tr}(\hat{\Sigma}_W)}{D}$ 保证收缩前后矩阵迹完全守恒）为靶目标的线性收缩估计量：

$$\tilde{\Sigma}_W(\gamma) = (1 - \gamma)\hat{\Sigma}_W + \gamma \nu I_D, \quad \gamma \in [0, 1]$$

**【定理（Ledoit & Wolf, 2004）：Frobenius 均方风险最小化的闭式最优收缩率 $\gamma^*$】**  
寻找标量 $\gamma \in [0, 1]$ 最小化收缩估计量与未知真实总体协方差 $\Sigma$ 之间的期望 Frobenius 平方损失：

$$R(\gamma) = \mathbb{E}\!\left[ \left\| (1 - \gamma)\hat{\Sigma}_W + \gamma T - \Sigma \right\|_F^2 \right] = \mathbb{E}\!\left[ \left\| (\hat{\Sigma}_W - \Sigma) - \gamma (\hat{\Sigma}_W - T) \right\|_F^2 \right]$$

假设靶参数 $\nu = \frac{\operatorname{tr}(\Sigma)}{D}$ 估计误差高阶可忽略且 $\mathbb{E}[\hat{\Sigma}_W] = \Sigma$，展开内积并对 $\gamma$ 求一阶导数令其为零：

$$R(\gamma) = \mathbb{E}\!\left[\|\hat{\Sigma}_W - \Sigma\|_F^2\right] - 2\gamma \, \mathbb{E}\!\left[\langle \hat{\Sigma}_W - \Sigma, \, \hat{\Sigma}_W - \Sigma + \Sigma - T \rangle_F\right] + \gamma^2 \mathbb{E}\!\left[\|\hat{\Sigma}_W - T\|_F^2\right]$$

因无偏性 $\mathbb{E}[\langle \hat{\Sigma}_W - \Sigma, \, \Sigma - T \rangle_F] = \langle \mathbb{E}[\hat{\Sigma}_W - \Sigma], \, \Sigma - T \rangle_F = 0$，交叉项精确化简为 $-2\gamma \, \mathbb{E}[\|\hat{\Sigma}_W - \Sigma\|_F^2]$！故：

$$\frac{d R(\gamma)}{d\gamma} = -2 \, \mathbb{E}\!\left[\|\hat{\Sigma}_W - \Sigma\|_F^2\right] + 2\gamma \, \mathbb{E}\!\left[\|\hat{\Sigma}_W - T\|_F^2\right] = 0 \implies \gamma^* = \frac{\mathbb{E}\!\left[\|\hat{\Sigma}_W - \Sigma\|_F^2\right]}{\mathbb{E}\!\left[\|\hat{\Sigma}_W - T\|_F^2\right]}$$

多么透彻的物理比值！
- **分子 $\mathbb{E}[\|\hat{\Sigma}_W - \Sigma\|_F^2]$** 是有限样本经验协方差的总估计方差（可用单样本外积 $\mathbf{S}_k = \tilde{\mathbf{z}}_k \tilde{\mathbf{z}}_k^\top$ 对均值 $\hat{\Sigma}_W$ 的经验方差 $\hat{\beta}^2 = \frac{1}{n^2}\sum_{k=1}^n \|\tilde{\mathbf{z}}_k \tilde{\mathbf{z}}_k^\top - \hat{\Sigma}_W\|_F^2$ 一致无偏估计！）；
- **分母 $\mathbb{E}[\|\hat{\Sigma}_W - T\|_F^2]$** 是样本协方差偏离球面靶矩阵 $T = \nu I_D$ 的总各向异性距离（直接用 $\hat{\delta}^2 = \|\hat{\Sigma}_W - \nu I_D\|_F^2$ 估计！）。

将 $\hat{\gamma}^* = \operatorname{clip}_{[0, 1]}(\hat{\beta}^2 / \hat{\delta}^2)$ 代入线性方程组求解器 `w = np.linalg.solve(Sigma_tilde, mu1 - mu0)`：
- 当样本极少（$n \ll D$）噪声大时，分子估计方差 $\hat{\beta}^2$ 大，$\hat{\gamma}^* \to 1$，分类器平滑退化为极其稳健的**最近质心分类器（Nearest Centroid）**；
- 当样本充裕（$n \gg D$）时，$\hat{\beta}^2 \propto \frac{1}{n} \to 0 \implies \hat{\gamma}^* \to 0$，分类器渐近收敛回无偏最优的精确高斯 LDA！
- **全程零超参数、零交叉验证循环、毫秒级一次性闭式求完**！

---

## 四、SWE 实战红线：P300 强类别不平衡（1 : 5 乃至 1 : 35）下的评估与累计打分

在 $6 \times 6$ 行列闪烁拼写盘（每次闪 1 行或 1 列，共 12 次闪烁只有 2 次包含目标字符，正负样本比 $1 : 5$）或 36 目标逐个单闪范式中，**严禁使用二分类准确率（Accuracy）作为单次闪烁模型的优化或汇报指标**！
- 一个把所有试次全判为“非靶（0）”的废品模型，其单闪 Accuracy 天然高达 $5/6 = 83.33\%$（在 36 单闪下甚至高达 $97.2\%$！），却一个字都拼不出来！
- **标准离线单闪指标**：必须使用阈值无关的 **ROC 曲线下面积（ROC-AUC）** 或 **PR-AUC**。
- **在线多轮累加判决（Score Accumulation & Dynamic Stopping）**：  
  在拼写器在线推理时，二分类器千万不要输出硬阈值 `0/1` 标签，而要输出**连续线性判别得分（对数似然比 Log-Likelihood Ratio）** $y(\mathbf{z}) = \mathbf{w}_{\text{sLDA}}^\top \mathbf{z} + b$！经过 $R$ 轮重复闪烁后，直接对每个候选按键关联的所有闪烁连续得分累加求和，取总分最高者输出——若引入贝叶斯后验概率阈值（例如当前第一名候选字符的后验概率 $P(c^* \mid \text{data}_{1:r}) \ge 0.92$），即可提前终止本字符闪烁进入下一字，平均将打字速度翻倍！

> 💡 **求职项目灵感火花（Portfolio Spark）**：  
> **「Neuro-Undo：面向 AI 编程助手 / 游戏操作的无感错误相关电位（ErrP）实时撤回插件」** —— 人类大脑前扣带回皮层（ACC，位于中线 `FCz / Cz` 正下方！）有一个神奇的内置质检机制：当你操作光标或看到 AI 自动补全跳出违背你预期的错误动作时，哪怕你的手指还没来得及按 `Ctrl+Z`，在错误发生后 **$200\text{–}350\text{ ms}$** 内 `FCz` 就会自动迸发出一个极其鲜明的锁时锁相 **Error-Related Potential（ErrP）**！用今天学到的 **QR+SVD xDAWN + Shrinkage LDA**，仅需 4–8 个中央额区导联就能实现毫秒级单试次“大脑自动嫌弃并撤回机器错误动作”的闭环混合智能演示，绝对是人机共融（Human-AI Symbiosis）方向最吸睛的面试王炸项目！

---

## 五、Day 4 课后练习指引

请打开 [Week04_Daily_Exercises.md](../exercises/Week04_Daily_Exercises.md) 完成 **Day 4 习题组（Q4.1 – Q4.3）**：
- **Q4.1**：严格证明当相邻靶刺激间隔满足无混叠条件 $\tau_{m+1} - \tau_m \ge N_e$ 时，$D_1^\top D_1 = K_1 I_{N_e}$ 且最小二乘解 $\hat{A}_1$ 精确退化为算术平均 ERP；并说明混叠时 $(D_1^\top D_1)^{-1}$ 如何消除拖尾偏置；
- **Q4.2**：针对超高维时空特征（如 $D = 2000$ 维，校准样本仅 $n = 100$），利用 **Woodbury 矩阵求逆引理（Matrix Inversion Lemma）** 将 Shrinkage LDA 求解复杂度从 $O(D^3)$ 压缩至 $O(n^3 + n^2 D)$（提速近 $1000$ 倍！）；
- **Q4.3**：推导 6×6 行列闪烁拼写盘在给定单闪分类器均值差与方差下的 $R$ 轮重复累加信噪比增益 $\sqrt{R}$ 定律。
