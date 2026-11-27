# 第 8 周 · Day 4 讲义：离线 $R^2$ 幻觉与闭环控制算法革命 —— ReFIT 卡尔曼滤波器（Gilja et al., 2012）完全解析

> **预计学习时间**：2.5 小时（讲义精读 110 分钟 + 分块协方差清零代数推导与当日课后题 40 分钟）  
> **前置基础**：Day 3 状态空间卡尔曼滤波、自动控制原理基础（纯延时环节相位滞后、闭环阻尼与超调）  
> **核心学术参考**：Gilja, Nuyujukian, Chestek, Cunningham, Yu, Fan, Churchland, Kaufman, Kao, Ryu, & Shenoy (2012), *Nature Neuroscience*, 15(12), 1752–1757; Chase, Schwartz, & Kass (2009), *J. Neurosci.*; Cunningham et al. (2011), *J. Neural Eng.*; Willett et al. (2019), *J. Neural Eng.*

---

## 一、震动整个领域的认知觉醒：为什么离线重建 $R^2$ 越高，在线闭环光标反而可能越难用？

在 2010 年以前，绝大多数机器学习背景的研究者把侵入式运动脑机接口当成一个标准的**离线监督回归竞赛（Offline Trajectory Reconstruction）**：录一段猴子伸手抓目标的脉冲序列 $Y$ 和手部轨迹 $X$，切分训练集和测试集，比拼谁的模型预测手速的决定系数 $R^2$ 更高。

然而，卡内基梅隆大学与匹兹堡大学的 Chase, Schwartz, & Kass (2009) 以及斯坦福大学 Krishna Shenoy 团队（Cunningham et al., 2011; Gilja et al., 2012）通过严谨的同日 A-B-A 对照实验揭开了**离线重建与在线闭环控制之间惊人的结构性割裂（The Offline-Online Disconnect）**：

### 1. 自动控制环路视角：大脑不是死磁带播放机，而是高频纠偏控制器！
在离线评测中，神经信号 $\mathbf{y}_t$ 是录制好的死数据，不管解码器输出偏了多少度、慢了多少百毫秒，$\mathbf{y}_{t+1}$ 都不会发生任何改变。但在**在线闭环（Closed-Loop Prosthetic Control）**中，真正运行的是如下人机串联反馈控制回路：

```mermaid
flowchart LR
    GOAL(("目标位置 g")) -->|"+"| DIFF(("视觉误差\ng - p_{t-L}"))
    DIFF -->|"大脑内部控制律\n生成真实运动意图 v_t^int"| CORTEX["运动皮层 M1/PMd\n编码意图 v_t^int + 姿态混杂 p_t\n+ 泊松脉冲散粒噪声"]
    CORTEX -->|"50 Hz 脉冲计数 y_t"| DEC["BCI 解码器 (KF)\n等效低通惯性时间常数 τ_KF"]
    DEC -->|"解码速度 v_hat_t\n积分更新 p_t = p_{t-1} + v_hat_t Δt"| PLANT["屏幕光标受控对象\n(纯积分器 1/s)"]
    PLANT -->|"视觉传输与皮层处理纯延迟\nτ_vis ≈ 100–150 ms (e^{-s τ_vis})"| VIS["受试者感知的滞后光标\np_{t-L}"]
    VIS -->|"-"| DIFF
```

用你的 **EE 自动控制原理（Bode 图与相位裕度 Phase Margin）** 一眼就能看穿三大离线陷阱：

1. **陷阱一：重度时间平滑刷高离线 $R^2$，却摧毁闭环相位裕度！**  
   离线测试时，自然伸臂轨迹极其光滑（能量集中在 $< 2\text{ Hz}$ 低频）。如果把卡尔曼滤波器的速度持久系数调到 $\alpha_v = 0.985$（或拼接 $500\text{ ms}$ 滑动平滑窗），高频泊松噪声被滤得干干净净，**离线 $R^2$ 轻松从 $0.65$ 飙升到 $0.85$**！  
   但一旦上线闭环：受控光标本身已经是一个纯积分器 $\frac{1}{j\omega}$（自带 $-90^\circ$ 相移），人类视觉皮层到 M1 的反馈回路又存在不可消除的生理纯延迟 $\tau_{\text{vis}} \approx 100\text{–}150\text{ ms}$（相移 $-\omega \tau_{\text{vis}}$）。此时解码器再叠加上一个时间常数 $\tau_{\text{KF}} \approx 300\text{ ms}$ 的一阶滞后环节 $\frac{1}{1 + j\omega \tau_{\text{KF}}}$，开环总相移在不到 $1.5\text{ Hz}$ 处就跌破 $-180^\circ$！后果就是：**光标像失控的保龄球一样疯狂冲过目标（Overshoot），受试者往回拉又反向冲过头，在目标框周围来回震荡（Dial-in Time 暴涨数倍）！**
2. **陷阱二：开环偏差在闭环中被人类主动补偿掩盖，而未建模混杂项却在目标悬停时致命爆发！**  
   如果解码器存在 $10^\circ$ 的恒定方向偏角，离线测试时轨迹会一路歪到天边（$R^2$ 暴跌），但在线闭环中人眼在 $150\text{ ms}$ 后看到偏航，大脑只需稍微把意图往反方向偏 $10^\circ$（瞄准提前量）就能轻松走出直线！**真正让人类崩溃的，是当光标到达外周目标 $\mathbf{p}_t = \mathbf{g}$ 需要静止保持 $500\text{ ms}$ 时，解码器却因为未建模的位置调谐混杂（Position Confound）在零意图下凭空输出非零漂移速度！**
3. **陷阱三：受控对象失配（Plant Mismatch）与开环-闭环调谐迁移**：  
   原生手臂有质量、肌腱黏弹性、科里奥利力与本体感觉（Proprioception）反馈；而屏幕光标是一个零质量、纯视觉反馈的无摩擦积分点。神经生理学实验证实，当受试者从“挥动手臂/被动观察（Stage 0）”切换到“主动脑控光标（Stage 1）”的瞬间，许多神经元的基线发放率、调谐深度乃至偏好方向都会发生显著重映射！

---

## 二、ReFIT-KF（Gilja et al., 2012 *Nature Neuroscience*）两大核心创新严格推导

为了正面攻克上述三大闭环痛点，斯坦福大学 Vikash Gilja、Paul Nuyujukian 与 Krishna Shenoy 等人（2012）彻底抛弃离线拟合思维，提出了**重校准反馈意图训练卡尔曼滤波器（Recalibrated Feedback Intention-Trained Kalman Filter, ReFIT-KF）**。在一举将恒河猴捕获目标耗时**缩短一半以上**、拨入稳定耗时（Dial-in Time）压缩一个数量级的同时，实现了长达 4 年无需脉冲分选的高稳定控制。

ReFIT-KF 的全部威力浓缩在**两项高度互补的控制论创新**之中：

---

### 创新一：基于闭环控制轨迹的两阶段“意图速度旋转 + 框内归零”重校准（Intention-Trained Calibration）

ReFIT-KF 采用清晰的两阶段标定流水线（支持完全瘫痪患者零肢体运动校准）：
- **第一阶段（Stage 1 · 初始闭环试飞）**：先通过自然手臂运动，或让瘫痪受试者观察/尝试跟随自动移动的计算机光标（Observation-Based Training），拟合一个初始卡尔曼解码器（如标准 Velocity-KF）。随后让受试者用该初始解码器在线闭环操控光标执行数分钟的 **中心向外再返回（Center-Out-and-Back）** 任务，同步录制闭环下的**真实屏幕光标位置 $\mathbf{p}_t$、初始解码速度 $\mathbf{v}_t^{\text{dec}}$、当前目标圆心 $\mathbf{g}_t$ 以及神经脉冲计数 $\mathbf{y}_t$**。

现在进入最关键的灵魂拷问：**在刚刚录完的 Stage-1 闭环数据中，当第 $t$ 帧屏幕光标 $\mathbf{p}_t$ 被噪声吹歪到了目标偏下方，且初始解码速度 $\mathbf{v}_t^{\text{dec}}$ 正歪歪扭扭指向右上方时，受试者大脑在那一瞬间真正的“运动意图速度 $\tilde{\mathbf{v}}_t^{\text{int}}$”到底指向哪里？！**

显然**绝不是**沿着带噪声的错误解码速度 $\mathbf{v}_t^{\text{dec}}$，也**绝不是**沿着原点到目标的连线 $\mathbf{g}_t - \mathbf{0}$！一个理性的闭环操控者看到光标在 $\mathbf{p}_t$，他唯一最优的控制意图必然是**从当前光标位置 $\mathbf{p}_t$ 笔直指向目标中心 $\mathbf{g}_t$**！而一旦光标已经踏入目标接收框内（$\|\mathbf{g}_t - \mathbf{p}_t\|_2 \le R_{\text{target}}$），为了满足 $500\text{ ms}$ 悬停领奖条件，受试者的真实意图必然是**立刻刹停（发出零速度指令 $\mathbf{0}$）**！

据此，ReFIT-KF 对 Stage-1 录制的所有时间步 $t$ 施加如下确定性非线性几何变换，构造**估计意图速度序列 $\{\tilde{\mathbf{v}}_t^{\text{int}}\}$**（注：仅在训练重校准集上离线使用目标位置 $\mathbf{g}_t$；一旦重校准完毕上线运行，在线解码器完全不知道屏幕目标在哪里！）：

$$\tilde{\mathbf{v}}_t^{\text{int}} = \begin{cases} \|\mathbf{v}_t^{\text{dec}}\|_2 \cdot \dfrac{\mathbf{g}_t - \mathbf{p}_t}{\|\mathbf{g}_t - \mathbf{p}_t\|_2}, & \text{若 } \|\mathbf{g}_t - \mathbf{p}_t\|_2 > R_{\text{target}} \quad \text{（保留瞬时速率模长，将方向旋转对准目标圆心！）} \\[12pt] \mathbf{0}, & \text{若 } \|\mathbf{g}_t - \mathbf{p}_t\|_2 \le R_{\text{target}} \quad \text{（目标接收窗内强制归零，教会解码器精准急停！）} \end{cases}$$

```mermaid
flowchart LR
    S1["Stage 1 闭环录制轨迹\n当前光标 p_t · 错误解码速度 v_t^dec (红箭头)\n目标圆心 g_t (半径 R)"] --> CHECK{"光标是否已进入\n目标接收窗?\n||g_t - p_t|| ≤ R"}
    CHECK -->|"否 (窗外追赶期)"| ROT["创新 1a: 纯方向旋转纠偏\nv_tilde_t = ||v_t^dec|| · (g_t - p_t) / ||g_t - p_t||\n(蓝箭头: 保持速率，笔直指向靶心!)"]
    CHECK -->|"是 (窗内悬停期)"| ZERO["创新 1b: 零速制动标定\nv_tilde_t = [0, 0]^T\n(抹除框内残余漂移噪声，确立零速发放锚点!)"]
    ROT --> FIT["连同真实光标位置 p_t 与脉冲 y_t\n闭式拟合 Stage-2 ReFIT-KF 参数 (A, W, C, Q)"]
    ZERO --> FIT
```

> **深度数学洞察：为什么校准任务必须用「Center-Out-and-Back（中心向外再返回）」而非仅向外？**  
> 在下一步创新二中，我们将同时用位置 $\mathbf{p}_t$ 和意图速度 $\tilde{\mathbf{v}}_t^{\text{int}}$ 对神经发放 $\mathbf{y}_t$ 做多元线性回归：$\mathbf{y}_t = C_p \mathbf{p}_t + C_v \tilde{\mathbf{v}}_t^{\text{int}} + \mathbf{b}_0 + \mathbf{q}_t$。  
> 如果只收集“从原点 $(0,0)$ 向外飞往 $+\mathbf{g}$”的单向试次，那么在 $+\mathbf{g}$ 半轴上速度永远朝外（$+\mathbf{g}$ 方向），导致协变量 $\mathbf{p}_t$ 与 $\tilde{\mathbf{v}}_t^{\text{int}}$ 强共线性（Multicollinearity），回归会把一部分速度调谐错误分摊给 $C_p$！而采用**去程（$\mathbf{0} \to \mathbf{g}$）+ 返程（$\mathbf{g} \to \mathbf{0}$）成对交替**后，在空间任意位置点 $\mathbf{p}$ 上，向外飞时速度为 $+\mathbf{u}$，往回飞时速度为 $-\mathbf{u}$，两者正负完美抵消（$\sum_t \mathbf{p}_t (\tilde{\mathbf{v}}_t^{\text{int}})^\top \approx \mathbf{0}$），使位置编码矩阵 $C_p$ 与速度编码矩阵 $C_v$ 实现**严格正交解耦识别**！

---

### 创新二：因果视觉反馈位置条件化 —— 在线清零 $P_{t\mid t-1}$ 位置协方差的精妙分块矩阵证明

现在来解开第二个更深邃的谜题：运动皮层 M1/PMd 神经元的放电不仅与意图速度 $\mathbf{v}_t$ 相关，还不可避免地受到当前光标空间位置/眼球注视点/姿态预期的调制（即真实的神经生成模型为 $\mathbf{y}_t = C_p \mathbf{p}_t + C_v \mathbf{v}_t + \mathbf{b}_0 + \mathbf{q}_t$，其中 $C_p \neq \mathbf{0}$）。

看看过去两派传统算法为什么都栽了跟头：
- **纯速度卡尔曼滤波（Velocity-KF，状态仅含 $[v_x, v_y, 1]^\top$）**：强行假装 $C_p = \mathbf{0}$。当光标飞抵外周目标 $\mathbf{p}_t = \mathbf{g}$（如距中心 $8\text{ cm}$）且受试者意图静止（$\mathbf{v}_t^{\text{int}} = \mathbf{0}$）时，神经元实际发出的脉冲包含了位置调制偏置 $C_p \mathbf{g}$。Velocity-KF 不认识 $C_p \mathbf{g}$，误将其解码为非零速度 $\Delta\hat{\mathbf{v}} = K_v C_p \mathbf{g} \neq \mathbf{0}$，**把原本已经停稳的光标活生生推出了目标框**！
- **传统位置-速度联合卡尔曼滤波（Pos/Vel-KF, Wu et al., 2006）**：把 $[p_x, p_y, v_x, v_y, 1]^\top$ 全当作未知随机变量去从脉冲 $\mathbf{y}_t$ 中联合估计。结果因为 $K_p \neq \mathbf{0}$，每 $20\text{ ms}$ 的泊松脉冲噪声都会直接叠加到估计位置 $\hat{\mathbf{p}}_{t\mid t}$ 上，让屏幕光标像瞬移闪烁一样疯狂跳动，且错误的位置不确定度 $P_{pv}$ 还会反向污染速度增益！

**Gilja 等人（2012）一针见血地指出了闭环系统的物理真相**：
> 在闭环脑控中，**屏幕上的光标位置 $\mathbf{p}_{t-1}$ 是由我们自己的计算机上一帧确定性积分画出来的，受试者也正通过眼睛（及内部前向模型）看着它——因此对于控制系统而言，当前光标位置是 100% 精确已知的确定性反馈量（Known Causal Feedback），其估计误差方差严格为零！唯一真正未知的隐藏意图只有速度 $\mathbf{v}_t$！**

如何在标准 5 维状态空间 $\mathbf{x}_t = [\mathbf{p}_t^\top, \mathbf{v}_t^\top, 1]^\top$（其中状态更新矩阵 $A$ 用积分律 $\mathbf{p}_t = \mathbf{p}_{t-1} + \mathbf{v}_{t-1}\Delta t$，过程噪声仅作用于速度子块 $W = \operatorname{blkdiag}(\mathbf{0}_{2\times 2}, W_{vv}, 0)$）中把这一物理洞见翻译成数学操作？

**只需在每次黎卡提递推计算卡尔曼增益 $K_t$ 之前，将先验误差协方差矩阵 $P_{t\mid t-1}$ 中与位置（第 1、2 行及第 1、2 列）和常数 1（第 5 行及第 5 列）相关的所有元素强制清零（Conditioning on Known Position）！**

让我们把清零后的分块先验协方差矩阵代进卡尔曼公式，亲手推导出奇迹发生的那一刻：

1. **分块先验协方差结构**：
   令已知位置与常数项不确定度归零后，$5 \times 5$ 先验协方差仅剩中间 $2 \times 2$ 速度不确定度子块 $\Sigma_v \triangleq P_{vv, t\mid t-1} \succ 0$：
   $$\tilde{P}_{t\mid t-1} = \begin{bmatrix} \mathbf{0}_{2\times 2} & \mathbf{0}_{2\times 2} & \mathbf{0}_{2\times 1} \\ \mathbf{0}_{2\times 2} & \Sigma_v & \mathbf{0}_{2\times 1} \\ \mathbf{0}_{1\times 2} & \mathbf{0}_{1\times 2} & 0 \end{bmatrix}$$

2. **计算分块卡尔曼增益 $K_t = \tilde{P}_{t\mid t-1} C^\top (C \tilde{P}_{t\mid t-1} C^\top + Q)^{-1}$**：
   记 $C = \begin{bmatrix} C_p & C_v & \mathbf{b}_0 \end{bmatrix}$。首先算新息协方差：
   $$C \tilde{P}_{t\mid t-1} C^\top + Q = \begin{bmatrix} C_p & C_v & \mathbf{b}_0 \end{bmatrix} \begin{bmatrix} \mathbf{0} \\ \Sigma_v C_v^\top \\ \mathbf{0}^\top \end{bmatrix} + Q = C_v \Sigma_v C_v^\top + Q$$
   再左乘 $\tilde{P}_{t\mid t-1} C^\top$，得到 $5 \times N$ 的 ReFIT 卡尔曼增益矩阵：
   $$K_t^{\text{ReFIT}} = \begin{bmatrix} \mathbf{0}_{2 \times N} \\[4pt] \Sigma_v C_v^\top (C_v \Sigma_v C_v^\top + Q)^{-1} \\[4pt] \mathbf{0}_{1 \times N} \end{bmatrix} \triangleq \begin{bmatrix} \mathbf{0}_{2 \times N} \\ K_{v,t} \\ \mathbf{0}_{1 \times N} \end{bmatrix}$$

3. **代入测量更新方程 $\hat{\mathbf{x}}_{t\mid t} = \hat{\mathbf{x}}_{t\mid t-1} + K_t^{\text{ReFIT}} (\mathbf{y}_t - C \hat{\mathbf{x}}_{t\mid t-1})$**：
   展开新息向量 $\boldsymbol{\nu}_t = \mathbf{y}_t - C\hat{\mathbf{x}}_{t\mid t-1} = \mathbf{y}_t - \big(C_p \mathbf{p}_{\text{screen}, t} + C_v A_{vv}\hat{\mathbf{v}}_{t-1\mid t-1} + \mathbf{b}_0\big)$，分块相乘得：
   $$\begin{cases} \hat{\mathbf{p}}_{\text{post}} = \mathbf{p}_{\text{screen}, t} + \mathbf{0}_{2\times N} \cdot \boldsymbol{\nu}_t = \mathbf{p}_{\text{screen}, t} & \textbf{（位置增益严格为 0，杜绝脉冲噪声引起光标瞬移闪烁！）} \\[10pt] \hat{\mathbf{v}}_{t\mid t} = A_{vv}\hat{\mathbf{v}}_{t-1\mid t-1} + K_{v,t} \Big( \mathbf{y}_t - \mathbf{b}_0 - \underbrace{C_p \mathbf{p}_{\text{screen}, t}}_{\textbf{精确剥离位置混杂!}} - C_v A_{vv}\hat{\mathbf{v}}_{t-1\mid t-1} \Big) & \textbf{（纯净解码真实速度意图！）} \end{cases}$$
   随后用刚求出的纯净后验速度做确定性积分更新下一帧屏幕光标：$\mathbf{p}_{\text{screen}, t+1} = \mathbf{p}_{\text{screen}, t} + \hat{\mathbf{v}}_{t\mid t}\Delta t$！

> **拍案叫绝的控制美学**：  
> 看到上面第二个式子里的 $-C_p \mathbf{p}_{\text{screen}, t}$ 了吗？！尽管位置行卡尔曼增益 $K_p \equiv \mathbf{0}$，但由于观测矩阵 $C$ 保留了 $C_p$ 列，当前精确已知的屏幕光标位置 $\mathbf{p}_{\text{screen}, t}$ 作为**确定性前馈抵消项（Feedforward Disturbance Cancellation）**，在脉冲向量进入速度增益 $K_{v,t}$ 之前，就把外周目标处恼人的姿态位置发放偏移 $C_p \mathbf{g}$ **一分不差地减掉了**！当受试者在目标框内发出零速度意图时，括号内残差均值为严格零向量，光标纹丝不动稳稳悬停满 $500\text{ ms}$！而且同样地，$K_{v,t}$ 也与观测数据无关，离线经位置清零约束的 DARE 一步收敛至稳态 $K_\infty^{\text{ReFIT}}$，在线依然保持 **$< 2\,\mu\text{s}$** 极速运行！

---

## 三、三种经典运动解码器的工程全景对比表

| 对比维度 | 多时滞 Wiener 滤波器 | 标准速度卡尔曼滤波（Velocity-KF） | 重校准反馈意图卡尔曼（ReFIT-KF） |
| :--- | :--- | :--- | :--- |
| **核心状态与校准标签** | 无显式状态空间；直接对开环/观察轨迹回归 $L$ 个历史窗 | 状态 $[v_x, v_y, 1]^\top$；用手臂运动或未修正解码速度标定 | 状态 $[p_x, p_y, v_x, v_y, 1]^\top$；用 **闭环意图旋转速度 + 框内归零** 标定 |
| **姿态/位置神经混杂处理** | 未显式解耦，外周静止时易漏为漂移 | 忽略位置编码（假设 $C_p=0$），外周目标处产生稳态速度偏置 | 显式拟合 $C_p$ 并在先验 $P_{t\mid t-1}$ 中清零位置不确定度，**零抖动精确前馈抵消 $C_p \mathbf{p}$** |
| **目标框内急停能力（Dial-In Time）** | 差（长 FIR 历史窗拖尾重） | 差（首次触靶快，但严重冲过头并反复折返，拨入耗时长） | **极佳（接近自然手臂！首次触靶几乎即刻刹停保持 $500\text{ ms}$）** |
| **跨任务泛化与持续工作时长** | 易过拟合校准轨迹分布 | 在高难度弹珠（Pinball）与避障迷宫任务中成功率跌破 $40\%$ | 仅用中心向外标定即可零修改泛化至随机弹珠与避障任务，连续稳定操控数小时 |

> 💡 **求职项目灵感火花（Portfolio Spark）**：  
> 在你的 **「CursorArena-2D」** 演示界面里加一个 **「Position-Confound X光透视开关」**：当运行普通 Velocity-KF 光标停在右侧靶心 $(+8, 0)$ 却不停往右上方滑出框外时，打开透视开关，在靶心上实时画出一个醒目的橙色干扰力场矢量 $\mathbf{v}_{\text{leak}} = K_v C_p \mathbf{p}_t$（直观标出“这就是未被减掉的皮层位置编码在推走你的光标！”）；随后切换至 ReFIT-KF，展示反向绿色抵消矢量 $-K_v C_p \mathbf{p}_t$ 如何将其瞬间归零！任何做过侵入式临床试验（BrainGate / Neuralink / 脑虎 / 阶梯）的面试官看到这一幕都会会心一笑，瞬间确认你是真正的行家里手。

---

## 四、Day 4 核心小结与课后练习指引

- **今日核心公式与结论**：
  1. 离线轨迹重建 $R^2$ 无法预测在线闭环性能：过度平滑虽提高离线 $R^2$，但在闭环中与 $100\text{–}150\text{ ms}$ 视觉反馈纯延时叠加，会耗尽相位裕度导致严重超调震荡。
  2. ReFIT-KF 创新一：在 Stage-1 闭环数据上，将窗外解码速度向量旋转对准 $\mathbf{g}_t - \mathbf{p}_t$，并将窗内意图速度强制置为 $\mathbf{0}$（配合 Center-Out-and-Back 正交解耦位置与速度）。
  3. ReFIT-KF 创新二：利用闭环光标位置确定性已知的物理事实，在每步黎卡提更新前令 $P_{t\mid t-1}$ 的位置行列归零，推导出 $K_p = \mathbf{0}$ 且速度更新精确减去 $-C_p \mathbf{p}_{\text{screen}, t}$。
  4. 工程落地配套三原则（Gilja et al., 2012）：**免脉冲分选采用 $-4.5\,\text{RMS}$ 阈值穿越计数**（保障跨月跨年稳定性）、**单帧短时间窗（$20\text{–}50\text{ ms}$）零历史滞后**、**Fitts 定律带保持时间评测**。

- **今日课后任务**（请前往 [Week08_Daily_Exercises.md](../exercises/Week08_Daily_Exercises.md) 完成 **Day 4 习题组 Q4.1 – Q4.3**）：
  - **Q4.1**：从一阶惯性 + 纯延时闭环传递函数 $L(s) = \frac{k_p e^{-s\tau_d}}{s(1 + s\tau_f)}$ 严格推导临界相位裕度崩溃条件，定量算出当视觉延迟 $\tau_d = 100\text{ ms}$、滤波器时间常数从 $40\text{ ms}$ 增至 $250\text{ ms}$ 时稳定增益上限缩水了多少倍。
  - **Q4.2**：独立手推分块先验协方差清零后的 ReFIT 卡尔曼增益表达式，并证明若误把 $C_p$ 列也从 $C$ 中删去，为什么创新二会彻底失效退化回普通 Velocity-KF。
  - **Q4.3**：思考进阶临床问题（Gilja et al. 2012 讨论节原题）：当瘫痪患者在家里自由使用桌面鼠标上网（没有预设高亮圆圈目标 $\mathbf{g}_t$！）时，如何结合“神经点击信号（Neural Click）”实现后台无感自适应 ReFIT 重校准？
