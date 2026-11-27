# 第 8 周 · Day 3 讲义：皮层内运动状态空间解码、最大似然标定与稳态卡尔曼滤波（Steady-State KF）超低延迟工程优化

> **预计学习时间**：2.5 小时（讲义精读 110 分钟 + 矩阵求导与 DARE 推导 40 分钟）  
> **前置基础**：线性代数（分块矩阵、迹运算导数 $\frac{\partial}{\partial X}\operatorname{tr}(AX^\top)$、Woodbury 矩阵求逆引理）、多元高斯条件分布  
> **核心学术参考**：Wu, Gao, Bienenstock, Donoghue, & Black (2006), *Neural Computation*; Malik et al. (2011), *IEEE TBME*; Fraser et al. (2009), *J. Neural Eng.*; Simon (2006), *Optimal State Estimation*.

---

## 一、为什么单帧 OLE 与多时滞 Wiener 滤波器不够完美？

回顾 Day 1 的两种线性解码器，它们在真实闭环光标控制中各自面临明显的工程瓶颈：
1. **单帧无记忆 OLE（$\hat{\mathbf{v}}_t = W_{\text{OLE}}^\top \tilde{\mathbf{r}}_t$）**：完全抛弃了物理世界最基本的先验知识——**手与光标的运动速度是连续演化的（物理惯性与平滑性）**！在 $\Delta t = 20\text{ ms}$ 短窗内，单个神经元平均只发放 $0\text{–}2$ 个脉冲，泊松散粒噪声极大，无记忆逐帧解码会让光标剧烈高频颤抖。
2. **多时滞 FIR Wiener 滤波器（拼接 $L=10\text{–}20$ 个历史窗）**：为了平滑噪声被迫塞入 $NL \approx 1000+$ 个自由参数，没有区分“运动学内在演化规律”与“神经观测编码规律”，既容易在小样本校准中过拟合，又引入笨重的延迟缓冲。

2002–2006 年间，布朗大学 BrainGate 团队的 Wu 等人（Wu et al., 2006, *Neural Computation*, 18(1), 80–118）将现代控制论皇冠上的明珠——**线性高斯状态空间模型与卡尔曼滤波器（Kalman Filter, KF）**引入皮层内运动解码，用区区几个状态转移参数就优雅融合了**“运动学物理平滑先验（Generative Dynamics Model）”**与**“多通道神经脉冲似然（Neural Observation Model）”**，迅速成为侵入式运动 BCI 长达二十年的工业基石！

---

## 二、运动解码的增广线性高斯状态空间建模（Wu et al., 2006）

### 1. 绝妙的“常数 $1$ 增广状态”设计技巧
在二维平面光标任务中，时刻 $t$（离散步长 $\Delta t$，典型值 $20\text{ ms}$ 或 $50\text{ ms}$）的物理运动学变量包含位置 $(p_{x,t}, p_{y,t})$ 与速度 $(v_{x,t}, v_{y,t})$（若做三维机械臂则扩充 $z$ 轴及抓握开合度）。

回忆 Day 1 的余弦调谐方程：第 $i$ 个通道在分箱 $\Delta t$ 内的期望脉冲计数为 $y_{i,t} \approx c_{p,ix} p_{x,t} + c_{p,iy} p_{y,t} + c_{v,ix} v_{x,t} + c_{v,iy} v_{y,t} + b_{0,i} + q_{i,t}$，存在一个非零**基线偏置向量 $\mathbf{b}_0 \in \mathbb{R}^N$**。为了免去在每个预测-更新步骤中到处携带额外的仿射偏置项，工业界标准实现将常数 $1$ 直接拼入状态向量末尾，定义 $d = 5$ 维**增广运动状态向量**：

$$\mathbf{x}_t = \begin{bmatrix} p_{x,t} & p_{y,t} & v_{x,t} & v_{y,t} & 1 \end{bmatrix}^\top \in \mathbb{R}^5$$

由此建立**双方程线性高斯状态空间生成模型**：

1. **运动学状态转移方程（State Transition Model）**：
   $$\mathbf{x}_t = A \mathbf{x}_{t-1} + \mathbf{w}_t, \qquad \mathbf{w}_t \sim \mathcal{N}(\mathbf{0}, W)$$
   其中典范物理结构（或由数据拟合）下的 $5 \times 5$ 转移矩阵 $A$ 与过程噪声协方差 $W$ 具有清晰的分块结构：
   $$A = \begin{bmatrix} \alpha_p & 0 & \Delta t & 0 & 0 \\ 0 & \alpha_p & 0 & \Delta t & 0 \\ 0 & 0 & \alpha_v & 0 & 0 \\ 0 & 0 & 0 & \alpha_v & 0 \\ 0 & 0 & 0 & 0 & 1 \end{bmatrix}, \qquad W = \begin{bmatrix} W_{pp} & W_{pv} & \mathbf{0} \\ W_{vp} & W_{vv} & \mathbf{0} \\ \mathbf{0}^\top & \mathbf{0}^\top & 0 \end{bmatrix}$$
   - **关键约束核验**：$A$ 的第 5 行为 $[0, 0, 0, 0, 1]$，且 $W$ 的第 5 行与第 5 列严格全为 $0$！这保证了无论迭代多少万步，状态第 5 维永远精确保持 $x_{5,t} \equiv 1$ 且方差恒为 $0$！
   - $\alpha_v \in (0, 1)$（如 $\Delta t = 20\text{ ms}$ 时典型值 $0.88\text{–}0.94$）刻画速度的平滑阻尼自相关性（Ornstein-Uhlenbeck 过程，等效时间常数 $\tau_v = -\Delta t / \ln \alpha_v$）；$\alpha_p = 1$ 对应严格牛顿积分 $p_t = p_{t-1} + v_{t-1}\Delta t$（注：在有界屏幕中心对称数据上做无约束回归时，$\alpha_p \approx 0.97\text{–}0.99$ 反映了光标倾向于留在屏幕工作区内的弱回复先验）。

2. **多通道神经脉冲观测方程（Neural Observation / Generative Tuning Model）**：
   $$\mathbf{y}_t = C \mathbf{x}_t + \mathbf{q}_t, \qquad \mathbf{q}_t \sim \mathcal{N}(\mathbf{0}, Q)$$
   其中 $\mathbf{y}_t \in \mathbb{R}^N$ 为当前时间窗内 $N$ 个电极通道的阈值穿越脉冲计数（如 $N = 96$），观测编码矩阵 $C = \begin{bmatrix} C_p & C_v & \mathbf{b}_0 \end{bmatrix} \in \mathbb{R}^{N \times 5}$ 的**最后一列恰好自动吸收了全部 $N$ 个通道的基线发放率 $\mathbf{b}_0$**！$Q \in \mathbb{R}^{N \times N}$ 为对称正定（SPD）观测噪声协方差矩阵，其非对角元天然刻画了神经元群体间的同步背景涨落（Noise Correlations）。

> **方向反转的贝叶斯精髓（编码 vs. 解码）**：  
> 请注意！OLE 与 Wiener 滤波器是**判别式反向回归**（强行用高维嘈杂神经信号 $N=96$ 作自变量去回归低维速度 $d=2$，参数矩阵是 $96 \times 2$ 甚至 $960 \times 2$，每次求逆都要面对 $N \times N$ 神经协方差矩阵病态问题）；而状态空间模型是**生成式正向建模**——先用超低维干净的运动状态 $\mathbf{x}_t \in \mathbb{R}^5$ 作自变量去正向拟合每个独立通道的调谐曲线 $\mathbf{y}_t = C\mathbf{x}_t + \mathbf{q}_t$（设计矩阵只有 $5 \times 5$，条件数极佳！），再由贝叶斯定理自动反演出最优因果后验状态估计！

---

## 三、参数 $(A, W, C, Q)$ 的闭式最大似然（ML）标定推导

在初始校准阶段（Stage 0 / Stage 1），系统同步录制了时长为 $T$ 帧的已知运动轨迹序列 $X_{1:T} = \{\mathbf{x}_1, \dots, \mathbf{x}_T\}$ 与多通道脉冲计数序列 $Y_{1:T} = \{\mathbf{y}_1, \dots, \mathbf{y}_T\}$。为什么这里不需要耗时的期望最大化（EM）迭代算法？**因为在校准阶段隐藏状态 $\mathbf{x}_t$ 是完全被观测到的已知真值！**

根据马尔可夫性质，完整数据联合对数似然精确解耦为“状态转移似然”与“观测发射似然”两项独立之和：

$$\log p(X_{1:T}, Y_{1:T} \mid A, W, C, Q) = \log p(\mathbf{x}_1) + \underbrace{\sum_{t=2}^T \log \mathcal{N}(\mathbf{x}_t \mid A\mathbf{x}_{t-1}, W)}_{\text{仅含 }(A, W)} + \underbrace{\sum_{t=1}^T \log \mathcal{N}(\mathbf{y}_t \mid C\mathbf{x}_t, Q)}_{\text{仅含 }(C, Q)}$$

### 1. 观测参数 $(C, Q)$ 的闭式最大似然解
展开第二项（共 $T$ 个样本）：
$$\mathcal{L}_{\text{obs}}(C, Q) = -\frac{TN}{2}\log(2\pi) - \frac{T}{2}\log|Q| - \frac{1}{2}\sum_{t=1}^T (\mathbf{y}_t - C\mathbf{x}_t)^\top Q^{-1} (\mathbf{y}_t - C\mathbf{x}_t)$$

利用迹循环置换恒等式 $\mathbf{u}^\top Q^{-1}\mathbf{u} = \operatorname{tr}(Q^{-1}\mathbf{u}\mathbf{u}^\top)$，对矩阵 $C$ 求导并令其为零：
$$\frac{\partial \mathcal{L}_{\text{obs}}}{\partial C} = Q^{-1} \sum_{t=1}^T (\mathbf{y}_t - C\mathbf{x}_t)\mathbf{x}_t^\top = 0 \implies \hat{C}_{\text{ML}} = \left(\sum_{t=1}^T \mathbf{y}_t \mathbf{x}_t^\top\right) \left(\sum_{t=1}^T \mathbf{x}_t \mathbf{x}_t^\top\right)^{-1}$$

将 $\hat{C}_{\text{ML}}$ 代回，对精度矩阵 $Q^{-1}$ 求导（利用 $\frac{\partial \log|Q^{-1}|}{\partial Q^{-1}} = Q$），立即求得残差经验协方差矩阵：
$$\hat{Q}_{\text{ML}} = \frac{1}{T} \sum_{t=1}^T (\mathbf{y}_t - \hat{C}_{\text{ML}}\mathbf{x}_t)(\mathbf{y}_t - \hat{C}_{\text{ML}}\mathbf{x}_t)^\top$$

### 2. 状态转移参数 $(A, W)$ 的闭式最大似然解
同理，对前 $4$ 维动态运动分量 $\tilde{\mathbf{x}}_t = [p_{x,t}, p_{y,t}, v_{x,t}, v_{y,t}]^\top$（保持第 5 维确定性恒为 $1$），最大化转移对数似然立即给出（若有跨试次拼接，注意求和下标必须跳过试次边界点，严禁把上一试次终点连到下一试次起点！）：

$$\hat{A}_{1:4, 1:4} = \left(\sum_{t \in \mathcal{T}_{\text{valid}}} \tilde{\mathbf{x}}_t \tilde{\mathbf{x}}_{t-1}^\top\right) \left(\sum_{t \in \mathcal{T}_{\text{valid}}} \tilde{\mathbf{x}}_{t-1} \tilde{\mathbf{x}}_{t-1}^\top\right)^{-1}$$

$$\hat{W}_{1:4, 1:4} = \frac{1}{|\mathcal{T}_{\text{valid}}|} \sum_{t \in \mathcal{T}_{\text{valid}}} \left(\tilde{\mathbf{x}}_t - \hat{A}_{1:4,1:4}\tilde{\mathbf{x}}_{t-1}\right)\left(\tilde{\mathbf{x}}_t - \hat{A}_{1:4,1:4}\tilde{\mathbf{x}}_{t-1}\right)^\top$$

> **工业级数值防御三铁律**：
> 1. **跨试次边界污染 Bug**：在拼接 100 个校准试次形成矩阵时，如果直接写 `X_prev = X[:-1]; X_curr = X[1:]`，就会把第 $k$ 试次末尾在边缘目标 $(+8, 0)$ 的光标瞬间“瞬移”回第 $k+1$ 试次中心 $(0, 0)$ 当成一步物理转移，导致 $\hat{W}$ 爆炸 50 倍！务必按试次切片后再拼接（参考 [week08_lab_kalman_refit_closed_loop.py](../labs/week08_lab_kalman_refit_closed_loop.py) 第 450–460 行）。
> 2. **死通道（Dead / Silent Channels）导致 $\hat{Q}$ 奇异**：植入体常有若干电极在某整场校准中 $0$ 脉冲（全零行），此时 $\hat{Q}$ 出现全零行列而不可逆！上线前必须剔除发放率 $< 0.5\text{ Hz}$ 的死通道，并给 $\hat{Q}$ 加上微小对角正则收缩 $\hat{Q}_{\text{reg}} = \hat{Q}_{\text{ML}} + \epsilon I_N$（如 $\epsilon = 10^{-3}$）。
> 3. **物理结构约束**：在临床系统（如 Shenoy 实验室标准 Velocity-KF）中，常将速度子块约束为各向同性标量阻尼 $\hat{A}_{vv} = \alpha_v I_2, \hat{W}_{vv} = \sigma_w^2 I_2$，防止校准样本方向轻微不平衡引起某个象限光标滑行偏快。

---

## 四、完整时变卡尔曼滤波递推与 SWE 超低延迟稳态优化（Steady-State KF）

### 1. 标准预测-更新（Predict-Update）两步递推
给定上一时刻后验高斯分布 $p(\mathbf{x}_{t-1} \mid \mathbf{y}_{1:t-1}) = \mathcal{N}(\hat{\mathbf{x}}_{t-1\mid t-1}, P_{t-1\mid t-1})$，当第 $t$ 帧脉冲向量 $\mathbf{y}_t$ 到达时：

- **第一步：时间更新 / 运动学先验预测（Predict）**
  $$\hat{\mathbf{x}}_{t\mid t-1} = A \hat{\mathbf{x}}_{t-1\mid t-1}$$
  $$P_{t\mid t-1} = A P_{t-1\mid t-1} A^\top + W$$

- **第二步：测量更新 / 神经脉冲似然融合（Update）**
  1. 计算新息协方差（Innovation Covariance）：$S_t = C P_{t\mid t-1} C^\top + Q \in \mathbb{R}^{N \times N}$
  2. 计算最优**卡尔曼增益矩阵（Kalman Gain）**：
     $$K_t = P_{t\mid t-1} C^\top S_t^{-1} = P_{t\mid t-1} C^\top \left(C P_{t\mid t-1} C^\top + Q\right)^{-1} \in \mathbb{R}^{d \times N}$$
  3. 用神经预测残差（新息 Innovation $\boldsymbol{\nu}_t = \mathbf{y}_t - C\hat{\mathbf{x}}_{t\mid t-1}$）修正状态估计：
     $$\hat{\mathbf{x}}_{t\mid t} = \hat{\mathbf{x}}_{t\mid t-1} + K_t \left(\mathbf{y}_t - C \hat{\mathbf{x}}_{t\mid t-1}\right)$$
  4. 更新后验误差协方差（注：嵌入式浮点实现推荐右侧 **Joseph 对称稳定形式**，防止舍入误差破坏对称半正定性！）：
     $$P_{t\mid t} = (I_d - K_t C) P_{t\mid t-1} = (I_d - K_t C) P_{t\mid t-1} (I_d - K_t C)^\top + K_t Q K_t^\top$$

---

### 2. SWE 超低延迟核武器：稳态卡尔曼增益 $K_\infty$ 与离散代数黎卡提方程（DARE）

现在戴上**实时系统软件架构师**的帽子审视上面的循环：  
在 Neuralink N1（$N = 1024$ 通道）或双阵列 BrainGate（$N = 192$ 通道）以 $50\text{–}100\text{ Hz}$ 运行的嵌入式/边缘处理器上，如果每 $10\text{–}20\text{ ms}$ 在线对一个 $1024 \times 1024$ 的稠密矩阵 $S_t$ 做一次 Cholesky 分解求逆（复杂度 $O(N^3) \approx 10^9$ 次浮点运算！），不仅耗电发热惊人，还会引入数毫秒的实时抖动！

**请立刻观察递推式中最神奇的一条数学事实**：

> **核心定理（误差协方差与观测数据完全无关性）**：  
> 仔细检查 $P_{t\mid t-1}$、$K_t$ 与 $P_{t\mid t}$ 的全部计算公式——里面只出现了定常模型矩阵 $(A, W, C, Q)$ 和初始协方差 $P_{0\mid 0}$，**连半个神经脉冲观测值 $\mathbf{y}_t$ 的影子都没有**！这意味着哪怕受试者还没开始实验，第 1 步、第 10 步、第 10,000 步的卡尔曼增益 $K_t$ 早就已经是完全确定的常数序列了！

进一步地，将 $P_{t\mid t}$ 代入下一步 $P_{t+1\mid t}$，得到先验协方差的单步黎卡提映射：
$$P_{t+1\mid t} = A P_{t\mid t-1} A^\top - A P_{t\mid t-1} C^\top \left(C P_{t\mid t-1} C^\top + Q\right)^{-1} C P_{t\mid t-1} A^\top + W$$

在线性系统控制理论中（当动态子系统对 $(A, C)$ 可检测 Detectable、$(A, W^{1/2})$ 可镇定 Stabilizable 时），无论初始 $P_{0\mid 0} \succeq 0$ 取何值，$P_{t\mid t-1}$ 都将以**指数速率**收敛于唯一的半正定不动点 $P_\infty$，满足**离散代数黎卡提方程（Discrete Algebraic Riccati Equation, DARE）**：

$$P_\infty = A P_\infty A^\top - A P_\infty C^\top (C P_\infty C^\top + Q)^{-1} C P_\infty A^\top + W$$

对应的**稳态卡尔曼增益（Steady-State Kalman Gain）**为：

$$K_\infty = P_\infty C^\top (C P_\infty C^\top + Q)^{-1} \in \mathbb{R}^{d \times N}$$

#### 附赠加速秘笈：Woodbury 信息滤波器等价恒等式（离线求解 DARE 也能提速百倍！）
即便在校准结束的那一刻离线迭代求解 $K_\infty$，当 $N = 1024 \gg d = 5$ 时，我们也绝不傻算 $1024 \times 1024$ 求逆，而是利用矩阵求逆引理将卡尔曼增益与后验协方差恒等改写为**信息形式（Information Filter Form，仅对 $5 \times 5$ 微小矩阵求逆！）**：
$$P_{t\mid t}^{-1} = P_{t\mid t-1}^{-1} + C^\top Q^{-1} C \quad (\text{仅 } 5 \times 5 \text{ 矩阵求逆!}), \qquad K_t = P_{t\mid t} C^\top Q^{-1}$$

### 3. 在线实时解码器的终极形态：1.3 微秒线性状态空间滤波器！
一旦在校准完毕瞬间预算出稳态增益 $K_\infty$，再预乘出一个仅 $5 \times 5$ 的闭环状态传播矩阵 $M_{\text{state}} \triangleq (I_d - K_\infty C) A \in \mathbb{R}^{5 \times 5}$（其动态块谱半径严格满足 $\rho(M_{\text{state}, 1:4}) < 1$，天然渐近稳定！），整个在线 $50\text{–}100\text{ Hz}$ 实时循环退化为**一行纯矩阵-向量乘加（GEMV）**：

$$\hat{\mathbf{x}}_t = \underbrace{(I_d - K_\infty C) A}_{M_{\text{state}} \, (5 \times 5)} \hat{\mathbf{x}}_{t-1} + \underbrace{K_\infty}_{(5 \times N)} \mathbf{y}_t$$

让我们在 Day 7 实测基准上算清这笔工程账（详见 [week08_lab_kalman_refit_closed_loop.py](../labs/week08_lab_kalman_refit_closed_loop.py) 实验 2，$N = 96, d = 5, \Delta t = 20\text{ ms}$）：
1. **收敛有多快？** 仅需 **19 个时间步（$380\text{ ms} < 0.5\text{ s}$！）**，$\|K_t - K_\infty\|_F / \|K_\infty\|_F$ 就跌破 $10^{-3}$；到第 40 步（$800\text{ ms}$）已小于 $10^{-6}$！开机头半秒的微小过渡瞬态对长达数小时的光标使用毫无影响（Malik et al., 2011 临床实测证实稳态 KF 与时变 KF 在线控制性能完全无差异）。
2. **速度有多快？** 每步在线运算量仅 $5 \times 5 + 5 \times 96 = 505$ 次乘加（FLOPs $\approx 1010$）！在单核 Python/NumPy 中单帧延迟从时变矩阵求逆的 **$\sim 77\,\mu\text{s}$** 骤降至 **$1.34\,\mu\text{s}$（提速超 $57$ 倍，远低于 $20\,\mu\text{s}$ 硬实时指标）**，且**零动态内存分配、零奇异矩阵异常风险**，甚至可以直接烧进植入式芯片的毫瓦级 ARM Cortex-M4 DSP 核内原位运行！

```mermaid
flowchart TD
    CALIB["离线/阶段间校准 (耗时 ~10 ms)\n1. 闭式 ML 估计 A, W, C, Q\n2. 迭代求解 DARE 得 P_∞ 与 K_∞\n3. 预计算 M_state = (I - K_∞ C) A"] --> STREAM["在线 50–100 Hz 硬实时中断循环"]
    SPIKE["硬件环形缓冲到达脉冲计数 y_t ∈ R^N"] --> STREAM
    STREAM --> GEMV["单行无分支定常矩阵乘加 (< 2 μs!):\nx_hat_t = M_state @ x_hat_{t-1} + K_∞ @ y_t"]
    GEMV --> SCREEN["120 Hz 显示器刷新光标位置\n(零 inv() 调用 · 严格渐近稳定 ρ(M) < 1)"]
```

> 💡 **求职项目灵感火花（Portfolio Spark）**：  
> 用 Rust 或无依赖 C++17（甚至纯定点 Q16.16 整数运算！）实现一个 **「Zero-Alloc Embedded Steady-State BCI Kalman Engine」**，通过 PyBind11 / WebAssembly 暴露给 Python 校准脚本，跑出一份“1024 通道模拟 Neuralink 流输入下 P99 尾延迟 $< 3\,\mu\text{s}$、零堆内存分配（Zero Heap Allocation）”的性能剖析火焰图与定点量化误差对比报告。面试脑机接口公司的**嵌入式算法部署 / 实时底层软件岗**时，这份报告就是秒杀全场实力的铁证！

---

## 五、Day 3 核心小结与课后练习指引

- **今日核心公式与结论**：
  1. 增广状态向量 $\mathbf{x}_t = [p_x, p_y, v_x, v_y, 1]^\top$ 将神经元基线发放率 $\mathbf{b}_0$ 无缝吸收进观测矩阵 $C$ 的第 5 列，但须严格保证 $A_{5,:} = [0,0,0,0,1]$ 且 $W_{5,:} = W_{:,5}^\top = \mathbf{0}$。
  2. 校准阶段状态已知，$(A, W, C, Q)$ 的最大似然估计完全解耦为两个闭式线性最小二乘问题，切忌跨试次边界错位拼接。
  3. 线性高斯卡尔曼滤波的协方差与增益演化完全独立于观测数据 $\mathbf{y}_t$，并经 DARE 指数收敛至稳态增益 $K_\infty$（$96$ 通道系统 $< 400\text{ ms}$ 即收敛至 $10^{-3}$ 精度内）。
  4. 预计算 $M_{\text{state}} = (I - K_\infty C)A$ 与 $K_\infty$ 将实时解码化简为两项一阶 IIR 矩阵-向量乘法，彻底消灭在线矩阵求逆，实现微秒级确定性低延迟。

- **今日课后任务**（请前往 [Week08_Daily_Exercises.md](../exercises/Week08_Daily_Exercises.md) 完成 **Day 3 习题组 Q3.1 – Q3.3**）：
  - **Q3.1**：利用 Woodbury 矩阵恒等式严格证明高维通道数下 $K_t = P_{t\mid t-1}C^\top(CP_{t\mid t-1}C^\top + Q)^{-1} \equiv (P_{t\mid t-1}^{-1} + C^\top Q^{-1} C)^{-1} C^\top Q^{-1}$，并对比 $N=1024, d=5$ 时的浮点复杂度数量级。
  - **Q3.2**：诊断一道经典线上故障：某实习生在校准代码里忘了剔除试次间瞬移跳变点，请定量推导这会对 $\hat{A}_{vv}$、$\hat{W}_{vv}$ 以及最终稳态卡尔曼滤波器带宽造成什么后果。
  - **Q3.3**：从频率响应视角解释稳态卡尔曼滤波器 $\hat{\mathbf{x}}_t = M_{\text{state}}\hat{\mathbf{x}}_{t-1} + K_\infty \mathbf{y}_t$ 如何等价于多输入多输出（MIMO）因果指数平滑器 + 最优线性投影的级联。
