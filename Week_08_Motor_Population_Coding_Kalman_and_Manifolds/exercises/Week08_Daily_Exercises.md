# 第 8 周课后习题集（Day 1 – Day 7 每日同步练习 · 共 21 题）

> **做题须知**：  
> 1. 本习题集严格对标国内外一线侵入式与高端脑机接口企业（Neuralink、Synchron、Blackrock、脑虎科技、阶梯医疗、博睿康等）**运动解码算法工程师 / 实时控制系统研发岗**技术终面深度，覆盖几何偏置严格证明、点过程凸优化推导、微秒级稳态矩阵数值工程、闭环反馈相位裕度核算、顶刊审稿级思辨与纯 `numpy` 生产级编码。  
> 2. **请务必先合上答案独立推导与编写代码**，全部作答完毕后再对照独立解析分册 [Week08_Reference_Solutions.md](Week08_Reference_Solutions.md) 逐题核验。

---

## Day 1 习题组：M1 余弦调谐、PVA 非均匀偏置证明与 Fitts's Law

### Q1.1 【数学严格证明：非均匀偏好方向下 PVA 的最大系统角度偏折定理】
设二维平面运动皮层群体共有 $N$ 个无噪声余弦调谐神经元 $r_i(\mathbf{v}) = b_{0,i} + m_i (\mathbf{u}_i^\top \mathbf{v})$，朴素群体向量解码器定义为 $\hat{\mathbf{v}}_{\text{PVA}} = \frac{2}{N} \sum_{i=1}^N \frac{r_i - b_{0,i}}{m_i} \mathbf{u}_i$。假设由于微电极阵列仅覆盖局部脑回，算得的偏好方向二阶散度矩阵在正交主轴坐标系下为对角各向异性矩阵：
$$2 S_{\text{PD}} = \frac{2}{N} \sum_{i=1}^N \mathbf{u}_i \mathbf{u}_i^\top = \begin{bmatrix} \sigma_1 & 0 \\ 0 & \sigma_2 \end{bmatrix}, \qquad \sigma_1 > \sigma_2 > 0, \quad \sigma_1 + \sigma_2 = 2$$
1. 设真实运动方向角为 $\theta \in [0, \pi/2]$（即 $\mathbf{v} = [\cos\theta, \sin\theta]^\top$），记解码向量 $\hat{\mathbf{v}}_{\text{PVA}}$ 的方向角为 $\hat{\theta}$，利用三角差角正切公式 $\tan(\theta - \hat{\theta})$ 严格证明：当 $\theta$ 遍历 $[0, \pi/2]$ 时，最大角度偏折误差 $\Delta\theta_{\max} = \max_\theta |\hat{\theta} - \theta|$ 在 $\tan\theta^* = \sqrt{\sigma_1 / \sigma_2}$ 处取到，且精确极值为：
   $$\Delta\theta_{\max} = \arctan\left( \frac{\sigma_1 - \sigma_2}{2\sqrt{\sigma_1 \sigma_2}} \right)$$
2. 代入本周实验 1 的实测各向异性比（设 $\sigma_1 = 0.67 \times 2 = 1.34$，$\sigma_2 = 0.33 \times 2 = 0.66$），计算理论最大系统性偏折角 $\Delta\theta_{\max}$（精确到 $0.1^\circ$），并与实验 1 实测结果对照。

### Q1.2 【反直觉信号处理证明：为什么 OLE 会给“零运动调谐神经元”分配非零权重？】
考虑一个极简双神经元一维速度 $v \in \mathbb{R}$（设先验 $\mathbb{E}[v]=0, \mathbb{E}[v^2]=1$）解码问题：
- **神经元 1（信号+共模噪声）**：$r_1 = v + \eta + \epsilon_1$（运动调谐增益 $m_1 = 1$）；
- **神经元 2（纯共模干扰参考通道，零运动调谐！）**：$r_2 = 0 \cdot v + \eta + \epsilon_2$（运动调谐增益 $m_2 = 0$！）。
其中 $\eta \sim \mathcal{N}(0, \sigma_\eta^2)$ 是两个神经元共享的皮层背景觉醒度共模涨落，$\epsilon_1, \epsilon_2 \stackrel{\text{i.i.d.}}{\sim} \mathcal{N}(0, \sigma_\epsilon^2)$ 为独立私有噪声，且与 $v, \eta$ 相互独立。
1. 若采用朴素群体向量 / 单变量调谐加权解码（权重正比于调谐增益 $m_i$），神经元 2 的权重 $w_2^{\text{PVA}}$ 是多少？若令比例缩放保证无偏，估计均方误差 $\text{MSE}_{\text{PVA}}$ 是多少？
2. 严格推导大样本线性最小均方误差估计器（即 $\lambda \to 0$ 时的 OLE）$\hat{v}_{\text{OLE}} = w_1^* r_1 + w_2^* r_2$ 的精确最优权重 $(w_1^*, w_2^*)$。当共享背景涨落很大（$\sigma_\eta^2 = 10, \sigma_\epsilon^2 = 0.1$）时，算出具体的 $(w_1^*, w_2^*)$ 与 $\text{MSE}_{\text{OLE}}$，并用 EE“自适应共模干扰对消器”原理解释为何“毫无运动调谐的神经元”反而让解码精度飙升了一个数量级！

### Q1.3 【连续运动控制指标核算：Fitts's Law 双口径与零保持时间作弊剖析】
在一项二维光标评测中，8 个外周圆形目标中心距屏幕原点 $D_{\text{center}} = 10.0\text{ cm}$，目标接收圆半径为 $R = 1.25\text{ cm}$（接收窗口宽度 $W = 2R = 2.5\text{ cm}$，忽略光标点半径），要求连续保持 $T_{\text{hold}} = 0.50\text{ s}$。受试者在 100% 成功率下，测得从目标亮起到首次触碰接收圆边缘的平均时间为 $0.55\text{ s}$，首次触碰后因轻微超调平均又花费了 $0.25\text{ s}$ 拨入时间（Dial-in Time）才开始最后一次连续满 $0.50\text{ s}$ 的成功悬停（总试次历时 $T_{\text{total}} = 0.55 + 0.25 + 0.50 = 1.30\text{ s}$）。
1. 分别按 **标准中心距离香农式（$\text{ID}_{\text{Shannon}}$）** 与 **Gilja et al. (2012) 净边缘距离式（$\text{ID}_{\text{Gilja}}$）** 计算任务难度指数 $\text{ID}$（单位：$\text{bits}$，保留三位小数）及对应的菲茨吞吐率 $\text{Throughput}$（单位：$\text{bits/s}$，注意获取时间 $T_{\text{acq}}$ 的规范定义！）。
2. 某初创团队为宣传“全球最快光标”，把测试协议改成了 $T_{\text{hold}} = 0\text{ s}$（光标擦过目标圆边缘的瞬间即判成功跳下一题），并把解码器输出速度直接乘以放大系数 $\gamma = 4.0$，刷出了 $T_{\text{acq}} = 0.18\text{ s}$ 的惊人数据。请从临床实际点击图标/打字交互的角度指出该测试协议为何完全失真。

---

## Day 2 习题组：点过程统计、因果平滑核与 PP-GLM 凸优化

### Q2.1 【概率论严格证明：双重随机泊松过程（Cox Process）的超泊松 Fano 因子定律】
在真实运动皮层实验中，即使外部指令同为“向 $0^\circ$ 伸手”，由于受试者每试次的注意力、准备起始潜伏期存在微小波动，时间窗 $\tau$ 内的底层平均发放率本身是一个非负随机变量 $\Lambda$（跨试次期望 $\mathbb{E}[\Lambda] = \mu_\lambda > 0$，跨试次方差 $\operatorname{Var}(\Lambda) = \sigma_\lambda^2 > 0$）；在给定某次试次 $\Lambda = \lambda$ 的条件下，窗内脉冲计数服从泊松分布 $N(\tau) \mid \Lambda = \lambda \sim \text{Poisson}(\lambda \tau)$。
1. 利用条件期望恒等式 $\mathbb{E}[N] = \mathbb{E}[\mathbb{E}[N \mid \Lambda]]$ 与全方差公式（Law of Total Variance）$\operatorname{Var}(N) = \mathbb{E}[\operatorname{Var}(N \mid \Lambda)] + \operatorname{Var}(\mathbb{E}[N \mid \Lambda])$，严格证明跨试次 Fano 因子满足：
   $$\text{FF}(\tau) = \frac{\operatorname{Var}[N(\tau)]}{\mathbb{E}[N(\tau)]} = 1 + \tau \frac{\sigma_\lambda^2}{\mu_\lambda}$$
2. 据此解释：（i）为什么实测皮层神经元跨试次 Fano 因子几乎总是大于 $1$（如 $1.2\text{–}1.8$），且随统计窗口 $\tau$ 从 $10\text{ ms}$ 拉宽到 $200\text{ ms}$ 而单调递增？（ii）Churchland et al. (2010, *Nature Neuroscience*) 著名的全脑现象“目标提示亮起后 Fano 因子骤降（Quenching of Neural Variability）”在状态空间里意味着 $\sigma_\lambda^2$ 发生了什么变化？

### Q2.2 【实时 DSP 定量权衡：因果指数核的方差衰减 vs. 群延迟代价】
设某神经元以恒定速率 $\lambda_0 = 25\text{ Hz}$ 进行齐次泊松放电，我们将连续狄拉克脉冲串 $s(t) = \sum_k \delta(t - u_k)$ 通过归一化因果一阶指数滤波器 $\kappa_E(t) = \frac{1}{\tau_s} e^{-t/\tau_s} u(t)$ 得到实时发放率估计 $\hat{r}(t) = (\kappa_E * s)(t)$。
1. 利用坎贝尔定理（Campbell's Theorem：泊松散粒噪声滤波均值 $\mathbb{E}[\hat{r}] = \lambda_0 \int_0^\infty \kappa_E(t)\,dt$，方差 $\operatorname{Var}[\hat{r}] = \lambda_0 \int_0^\infty \kappa_E^2(t)\,dt$），推导稳态估计的标准差 $\operatorname{Std}[\hat{r}]$ 与信噪比 $\text{SNR} = \mathbb{E}[\hat{r}] / \operatorname{Std}[\hat{r}]$ 关于 $\tau_s$ 的解析表达式。
2. 若算法工程师要求单神经元瞬时率估计的相对波动误差不超过 $20\%$（即 $\text{SNR} \ge 5$），$\tau_s$ 至少要设为多少毫秒？这会给闭环光标控制回路硬塞进多大的质心群延迟？由此说明为什么在线闭环 BCI 必须依靠“多神经元空间群体平均（$N$ 通道）”而不是“单通道长时间拖尾平滑（大 $\tau_s$）”来提升信噪比！

### Q2.3 【纯 NumPy 算法编程：手写 $L_2$-正则化 PP-GLM 牛顿-拉夫逊（IRLS）求解器】
请仅使用 `numpy` 编写函数 `fit_pp_glm_newton(X, n_counts, dt, l2_alpha=1e-2, tol=1e-7, max_iter=50)`，通过精确二阶梯度与 Hessian 矩阵迭代最小化正则化泊松负对数似然：
$$J(\boldsymbol{\theta}) = \sum_{t=1}^T \big[\exp(\mathbf{x}_t^\top \boldsymbol{\theta})\Delta t - n_t (\mathbf{x}_t^\top \boldsymbol{\theta})\big] + \frac{\alpha}{2} \|\boldsymbol{\theta}\|_2^2$$
并在一段时长 $20\text{ s}$（$\Delta t = 1\text{ ms}, T = 20,000$ 步）、含真实基线 + 二维正弦速度调谐 + **$2\text{ ms}$ 绝对不应期（真实生成时前 $2\text{ ms}$ 有脉冲则强制清零概率）**的合成数据上运行你的函数，验证：（i）目标函数 $J(\boldsymbol{\theta})$ 每步单调下降并在 10 步内收敛；（ii）准确恢复出前两阶历史抑制系数 $\hat{\gamma}_1, \hat{\gamma}_2 \ll 0$！

---

## Day 3 习题组：状态空间最大似然标定、DARE 与微秒级稳态卡尔曼工程

### Q3.1 【高维通道加速证明：Woodbury 信息滤波等价性与 FLOPs 算力账本】
在标准卡尔曼滤波更新步中，直接计算 $K_t = P_{t\mid t-1} C^\top (C P_{t\mid t-1} C^\top + Q)^{-1}$ 需要对 $N \times N$ 矩阵求逆。假设当前状态子空间可逆（动态维度 $d_0 = 4 \ll N$，如 Neuralink N1 系统 $N = 1024$ 通道）且 $Q \succ 0$（对角或已完成离线预白化 $Q^{-1}$）：
1. 利用矩阵求逆引理 $(U + V W Z)^{-1} = U^{-1} - U^{-1} V (W^{-1} + Z U^{-1} V)^{-1} Z U^{-1}$，严格证明：
   $$P_{t\mid t} = \left(P_{t\mid t-1}^{-1} + C^\top Q^{-1} C\right)^{-1}, \qquad K_t = P_{t\mid t} C^\top Q^{-1}$$
2. 当 $N = 1024, d_0 = 4$ 时，对比：（i）在线每步直接求 $1024 \times 1024$ 矩阵逆；（ii）用信息形式求 $4 \times 4$ 矩阵逆；（iii）离线求好稳态增益 $K_\infty$ 后在线运行 $\hat{\mathbf{x}}_t = M_{\text{state}}\hat{\mathbf{x}}_{t-1} + K_\infty \mathbf{y}_t$ 三种方案每帧所需的浮点乘加运算次数（FLOPs 数量级），说明为何方案（iii）是嵌入式植入芯片的唯一最优解。

### Q3.2 【线上故障诊断：校准拼接忘记剔除试次跳变边界引发的灾难】
某初级工程师编写校准代码时，将 100 个中心向外试次（每试次 50 帧，起点 $(0,0)$，终点停在外周半径 $8\text{ cm}$ 处，结束瞬间下一试次直接重置回 $(0,0)$）简单竖直拼接成一个 $5000 \times 5$ 的大矩阵 `X`，随后直接写 `X_prev = X[:-1]; X_curr = X[1:]` 来拟合位置-速度状态转移矩阵 $\hat{A}$ 与过程噪声协方差 $\hat{W}$。
1. 在那 99 个跨试次拼接点上，位置差分 $\mathbf{p}_{t} - \mathbf{p}_{t-1}$ 的模长高达 $8\text{ cm}$（而正常帧间位移仅为 $\sim 0.3\text{ cm}$！）。请定量估算这 99 个脏样本会让位置过程噪声方差估计值 $\hat{W}_{pp}$ 膨胀大约多少倍？
2. 当膨胀了几十倍的 $\hat{W}_{pp}$ 代入黎卡提方程求解稳态卡尔曼增益 $K_\infty$ 时，滤波器会过度信任“运动学积分先验”还是过度信任“单帧嘈杂神经脉冲观测”？上线后屏幕光标会出现什么肉眼可见的故障表现？

### Q3.3 【线性系统稳定性与频域直觉：稳态卡尔曼作为 MIMO 一阶状态空间低通器】
考虑最简一维纯速度稳态卡尔曼滤波器：标量速度状态 $v_t = \alpha v_{t-1} + w_t$（$0 < \alpha < 1$，$w_t \sim \mathcal{N}(0, \sigma_w^2)$），单通道零基线神经观测 $y_t = c v_t + q_t$（$q_t \sim \mathcal{N}(0, \sigma_q^2), c \neq 0$）。
1. 列出标量稳态先验方差 $p_\infty = \lim_{t\to\infty} P_{t\mid t-1}$ 满足的一元二次离散代数黎卡提方程（DARE），解出唯一正根 $p_\infty > 0$ 与稳态增益 $k_\infty = \frac{p_\infty c}{c^2 p_\infty + \sigma_q^2}$。
2. 写出在线稳态递推式 $\hat{v}_t = \lambda_{\text{pole}} \hat{v}_{t-1} + k_\infty y_t$，严格证明闭环滤波极点满足 $0 < \lambda_{\text{pole}} = (1 - k_\infty c)\alpha < \alpha < 1$（永远渐近稳定，且神经信噪比 $c^2 \sigma_w^2 / \sigma_q^2$ 越高，极点 $\lambda_{\text{pole}}$ 越小、滤波器响应越快、时间滞后越短！）。

---

## Day 4 习题组：离线-在线割裂、闭环相位裕度与 ReFIT-KF 机制

### Q4.1 【自动控制硬核定量题：视觉纯延迟 + 解码器平滑惯性如何引爆闭环超调振荡？】
将连续时间近似下的人机闭环一维光标系统建模为单位负反馈回路：
- **屏幕光标积分器**：$G_{\text{cursor}}(s) = \frac{1}{s}$；
- **卡尔曼解码器等效一阶低通环节**：$G_{\text{KF}}(s) = \frac{1}{1 + \tau_f s}$（其中 $\tau_f$ 为滤波器平滑时间常数）；
- **人类受试者带视觉传导纯延迟的比例控制器**：$C_{\text{human}}(s) = k_p e^{-\tau_d s}$（其中视觉纯延迟 $\tau_d = 0.10\text{ s}$，$k_p > 0$ 为受试者追求快速到达目标的反馈增益 $[\text{s}^{-1}]$）。
系统的开环传递函数为 $L(s) = \frac{k_p e^{-\tau_d s}}{s(1 + \tau_f s)}$。
1. 写出频率 $\omega > 0$ 处的开环幅频特性 $|L(j\omega)|$ 与相频特性 $\angle L(j\omega)$，求出系统发生等幅持续振荡（相位裕度归零：$\angle L(j\omega_c) = -\pi$ 且 $|L(j\omega_c)| = 1$）时的临界穿越频率方程与最大允许稳定比例增益上限 $k_{p, \max}$。
2. 分别计算：**（方案 A：短窗低延迟 ReFIT 风格，$\tau_f = 0.05\text{ s}$）** 与 **（方案 B：为刷高离线 $R^2$ 采用重度平滑，$\tau_f = 0.30\text{ s}$）** 两种情况下的临界频率 $\omega_c$ 及最大稳定增益上限 $k_{p, \max}$（保留两位小数）！若受试者习惯以正常手速增益 $k_p = 4.5\text{ s}^{-1}$ 控光标，方案 B 会发生什么后果？

### Q4.2 【矩阵代数严格推演：ReFIT-KF 创新二为何既无位置跳变又能精准消去姿态混杂？】
设真实神经生成过程在离散步 $t$ 满足 $\mathbf{y}_t = C_p \mathbf{p}_t + C_v \mathbf{v}_t + \mathbf{b}_0 + \mathbf{q}_t$（$\mathbb{E}[\mathbf{q}_t] = \mathbf{0}$）。在线闭环光标到达外周目标中心 $\mathbf{p}_t \equiv \mathbf{g} \neq \mathbf{0}$，受试者意图静止保持（真实 $\mathbf{v}_t^{\text{int}} \equiv \mathbf{0}$），且校准已准确获得真实 $C = [C_p, C_v, \mathbf{b}_0]$ 与 $A_{vv} = \alpha_v I_2$（$0 < \alpha_v < 1$）。
1. 在 **Full ReFIT-KF**（先验协方差令位置与常数行列清零，仅保留 $P_{vv} = \Sigma_v \succ 0$）下，求当光标位于 $\mathbf{p}_t = \mathbf{g}$ 且受试者持续发出零速度意图 $\mathbf{v}_t^{\text{int}} = \mathbf{0}$ 时，解码器稳态期望输出速度 $\lim_{t \to \infty} \mathbb{E}[\hat{\mathbf{v}}_{t\mid t}]$ 是多少？
2. 若某位工程师自作聪明地想：“既然光标位置都是已知的，我干脆把位置状态从 $\mathbf{x}_t$ 里彻底删掉，只建 3 维状态 $[v_x, v_y, 1]^\top$ 和 $N \times 3$ 矩阵 $\tilde{C} = [C_v, \mathbf{b}_0]$ 就行了！” 请推导此时在外周目标 $\mathbf{p}_t = \mathbf{g}$ 处，解码器的稳态期望漂移速度 $\lim_{t \to \infty} \mathbb{E}[\hat{\mathbf{v}}_{t}^{\text{wrong}}]$ 的精确解析式，指出它为何非零！

### Q4.3 【开放场景产品架构设计：无显式靶点下的“神经点击触发式隐式 ReFIT 自校准”】
在实验室八目标测试中，系统预先知道屏幕哪个圆圈是当前目标 $\mathbf{g}_t$，因而可以在离线重校准时旋转速度向量。然而当渐冻症患者用脑机接口在家里自由浏览网页、操作微信或 Photoshop 时，**系统事先根本不知道患者下一秒想点击屏幕上的哪一个按钮**！  
请结合 Gilja et al. (2012) *Discussion* 第六段的设想（及后续 Jarosiewicz et al., 2015 *Sci. Transl. Med.* 的临床落地架构），设计一套结合**并行离散“神经点击解码器（Neural Click Decoder）”**的后台回顾式缓冲区（Retrospective Ring Buffer）无感 ReFIT 自校准状态机：明确说明（i）环形缓冲区存什么数据；（ii）当时刻 $t_{\text{click}}$ 触发一次点击时，如何回溯截取哪段时间窗构造伪目标 $\hat{\mathbf{g}}$、旋转区与静止悬停区；（iii）如何防范误点击（False Click）把解码器带崩？

---

## Day 5 习题组：神经流形、jPCA 旋转动力学与 LFADS

### Q5.1 【线性代数严格证明：jPCA 反对称生成元 $M_{\text{skew}}$ 的模长守恒与纯虚谱定理】
在 Churchland et al. (2012) 的 jPCA 模型中，低维神经状态演化满足连续时间线性自治方程 $\frac{d\mathbf{z}(t)}{dt} = M \mathbf{z}(t)$，其中 $M \in \mathbb{R}^{2k \times 2k}$ 为实反对称矩阵（Skew-Symmetric Matrix），满足 $M^\top = -M$。
1. 证明：在任意状态点 $\mathbf{z}(t) \in \mathbb{R}^{2k}$ 处，瞬时相速度向量 $\dot{\mathbf{z}}(t)$ 与状态位矢 $\mathbf{z}(t)$ 处处严格正交（$\mathbf{z}(t)^\top \dot{\mathbf{z}}(t) = 0$），从而轨迹欧氏范数平方 $\|\mathbf{z}(t)\|_2^2$ 对任意时间 $t \ge 0$ 严格守恒（$\|\mathbf{z}(t)\|_2 \equiv \|\mathbf{z}(0)\|_2$）！
2. 设 $\lambda \in \mathbb{C}$ 为实反对称矩阵 $M$ 的任意特征值，对应非零复特征向量为 $\mathbf{v} \in \mathbb{C}^{2k}$（即 $M\mathbf{v} = \lambda \mathbf{v}$）。利用共轭转置内积 $\mathbf{v}^H M \mathbf{v}$（其中 $\mathbf{v}^H = \bar{\mathbf{v}}^\top$），严格证明 $\lambda$ 的实部必为零（$\operatorname{Re}(\lambda) = 0$），即所有非零特征值必成共轭纯虚数对 $\pm j\omega_m$ 出现！

### Q5.2 【深度学习模型诊断：LFADS 推断输入 $\mathbf{u}_t$ 的“恒等映射坍缩（Identity Collapse）”】
在训练含控制器（Controller）的 LFADS 模型时，某研究员为了追求极致的脉冲重建似然 $\mathcal{L}_x$，将推断输入维度设为与记录神经元通道数相等（$\dim(\mathbf{u}_t) = D = 202$），同时将变分 KL 散度项权重 $\beta_{\text{KL}}$ 设成了 $0$，并在训练集上跑出了接近满分的泊松对数似然！
1. 请剖析此时编码器—控制器—生成器内部学到了一条怎样的“平凡退化捷径（Trivial Shortcut）”？生成器 GRU 内部的循环连接权重 $W_{\text{rec}}$ 还是否学到了真实的运动皮层旋转动力学？
2. 如果拿这个“训练集重建似然满分”的模型去做论文图 2f 的 **留出神经元预测测试（Held-out Neuron Prediction）** 或 **留出角度条件泛化测试（Held-out Condition Generalization）**，会发生什么现象？工程上必须联合采取哪三项约束才能堵死这条作弊捷径？

### Q5.3 【神经可塑性与工程设计结合：Sadtler (2014) 流形约束对跨日解码器更新的启示】
假设一位植入 96 通道阵列的受试者经过一周使用，大脑已熟练掌握了一套基于 12 维内在流形投影 $L \in \mathbb{R}^{12 \times 96}$ 与流形上速度读出矩阵 $W_{\text{out}} \in \mathbb{R}^{2 \times 12}$ 的光标映射 $\mathbf{v}_t = W_{\text{out}} L \mathbf{y}_t$。第八天早上开机时，发现有 15 个电极因夜间微米级组织微动发生了基线与增益变化，导致光标略微偏航。
对比以下两种快速校准修复方案：（i）冻结或仅通过无监督子空间对齐微调流形基底 $L$，保持流形坐标定义一致；（ii）收集 30 秒极少量带噪试次，不加结构约束直接在 96 维原始通道空间用随机初始化重新拟合整张 $2 \times 96$ 矩阵。请结合 Sadtler et al. (2014 *Nature*) 的流形内（WMP）与流形外（OMP）学习时间尺度定律，阐明为什么方案（i）能让受试者在几分钟内无缝恢复巅峰控制，而方案（ii）极易引发人机互相拉扯恶化。

---

## Day 6 习题组：三篇核心文献精读与审稿级批判

### Q6.1 【硬件实时链路审计：Gilja et al. (2012) 双机 Simulink/xPC 闭环延迟预算核算】
根据 [Paper01_Gilja_Shenoy_2012_ReFIT_KF_Notes_CN.md](../papers/Paper01_Gilja_Shenoy_2012_ReFIT_KF_Notes_CN.md) *Methods* 章节披露的精确硬件实测数据：
- 脉冲计数非重叠积分分箱宽度：$\Delta t_{\text{bin}} = 50\text{ ms}$；
- Cerebus 采集前端处理与传输延迟：$\tau_{\text{acq}} = 5 \pm 1\text{ ms}$；
- 双 PC 间 Simulink/xPC 通信与卡尔曼解码延迟：$\tau_{\text{pc}} < 3\text{ ms}$（取均值 $2\text{ ms}$）；
- $120\text{ Hz}$ 双 LCD 立体显示器帧更新延迟：$\tau_{\text{disp}} = 7 \pm 4\text{ ms}$。
1. 请计算：一个发生在当前 $50\text{ ms}$ 分箱**正中间时刻**（距分箱结束尚有 $25\text{ ms}$）的动作电位，从神经元放电起，直到其引起的光标位移真正亮在 LCD 屏幕像素上为止，所经历的**平均物理系统总延迟 $\tau_{\text{sys}}$** 是多少毫秒？其中哪一项占了绝对大头？
2. 如果保持硬件不变，将软件改为“每 $10\text{ ms}$ 滑动更新一次（仍统计过去 $50\text{ ms}$ 窗）” vs. “直接改用 $20\text{ ms}$ 非重叠短分箱”，各自的延迟与脉冲计数离散度会发生什么变化？

### Q6.2 【跨文献逻辑互证：ReFIT 的直线意图假设在弯曲迷宫任务中为何“能在线泛化却不能直接训练”？】
对比阅读 Gilja et al. (2012) 的迷宫避障实验（图 4）与 Pandarinath et al. (2018, LFADS) 在线方法第 346 行的专门评述：
1. 在 Gilja et al. (2012) 图 4 中，猴子必须绕过横亘在中心与外周目标正中间的品红色障碍墙（走出 U 形绕行弧线），为什么 ReFIT-KF 依然取得了 $75\%$ 的高成功率（接近真手的 $77\%$）？它的模型参数是用迷宫试次训练的，还是用无障碍中心向外试次训练的？
2. 假如某工程师直接在有障碍墙的迷宫试次上运行 ReFIT 创新一的“将所有窗外解码速度旋转直指终点靶心 $\mathbf{g} - \mathbf{p}_t$”来重训练解码器，在猴子正努力向上方绕开障碍墙的那一段轨迹上，标签旋转会犯下什么致命的指鹿为马错误？

### Q6.3 【跨会话动态缝合初始化推导：LFADS 如何用主成分回归（PCR）给不同天探针赋初值？】
在 Pandarinath et al. (2018) *Online Methods — Modifications to the LFADS algorithm for stitching* 中，作者跨 44 场独立 24 通道 V-probe 实验（每场神经元集合互不相交，第 $s$ 场含 $D_s$ 个单元，任务共有 $C = 8$ 个相同伸臂方向条件，每条件时间长度为 $T$）初始化读入矩阵 $W_s^{\text{input}} \in \mathbb{R}^{F \times D_s}$ 与读出矩阵 $W_s^{\text{rate}} \in \mathbb{R}^{D_s \times F}$。
请写出该**跨会话条件平均 PCA 回归初始化算法**的完整矩阵步骤（标明每一步张量展平后的精确矩阵维度！），并解释为什么若不做这一步初始化而完全随机初始化 44 套 $W_s^{\text{input}}$，不同会话的隐因子正负号或旋转基底可能会发生错位？

---

## Day 7 习题组：综合代码实验、共线性陷阱诊断与千通道系统架构

### Q7.1 【生产级纯 NumPy 编码实战：封装零求逆实时 `SteadyStateReFITDecoder` 类】
请用纯 `numpy` 编写一个工业级清晰自包含的 Python 类 `SteadyStateReFITDecoder(dt=0.020, target_radius=2.0)`，提供两个核心接口：
1. `fit(P_screen_list, V_dec_list, Y_list, target_list)`：接收 Stage-1 闭环试次列表，执行意图速度旋转 + 框内归零变换，闭式最大似然估计 $(A, W, C, Q)$，并通过**位置不确定度清零约束的黎卡提迭代**求得稳态增益 $K_\infty \in \mathbb{R}^{5 \times N}$；断言验证 `np.max(np.abs(K_inf[:2, :])) == 0.0`；
2. `step(screen_pos, y_t)`：维护内部二维速度状态，在零矩阵求逆、纯向量乘加下输出当前帧最优后验速度 `vel_post` 与积分更新后的下一帧光标位置 `next_pos`！编写简短自测脚本验证其单步输出无 `NaN` 且外周零意图下稳态漂移为零。

### Q7.2 【实验现象深度诊断：为什么单向 Center-Out 校准会诱发位置-速度共线性污染？】
在本周实验脚本 [week08_lab_kalman_refit_closed_loop.py](../labs/week08_lab_kalman_refit_closed_loop.py) 实验 3 中，Stage-1 校准默认采用了 `center_out_and_back=True`（去程 $\mathbf{0} \to \mathbf{g}$ 与返程 $\mathbf{g} \to \mathbf{0}$ 成对交替）。
1. 从数学上计算：考虑沿 $+x$ 轴从 $p(0) = 0$ 以恒定正速度 $v(t) \equiv v_0 > 0$ 匀速飞向 $p(T) = D$ 的单向去程轨迹，样本位置与速度的未中心化内积 $\frac{1}{T}\int_0^T p(t) v(t)\,dt$ 是多少？若加上对称返程（从 $D$ 以恒定负速度 $-v_0$ 飞回 $0$），总内积瞬间变成多少？
2. 当只用单向去程（且框内迅速置零）拟合 $\mathbf{y}_t \approx C_p \mathbf{p}_t + C_v \tilde{\mathbf{v}}_t + \mathbf{b}_0$ 时，如果因为正相关共线性导致真实速度调谐矩阵的一部分 $\delta C_v$ 被错误塞进了估计位置矩阵 $\hat{C}_p = C_p + \alpha C_v$（$\alpha > 0$），请推导在线运行 ReFIT-KF 飞近外周目标 $+\mathbf{g}$ 时，前馈抵消项 $-K_v \hat{C}_p \mathbf{p}_t$ 会变成人为制造的“顺风加速”还是“逆风弹簧阻力”？

### Q7.3 【终面系统架构设计大题：1024 通道全植入无线皮层内运动假体端到端链路设计】
你正在主导下一代 **1024 通道全植入无线运动神经假体**（靶向四肢瘫痪患者居家全天候操控平板电脑鼠标与点击交互）的算法与嵌入式流水线设计，给定以下三条铁律约束：
- **约束 A（体内植入芯片热功耗红线）**：颅骨内 ASIC + MCU 总无线发射可用数据带宽上限为 **$\le 1.2\text{ Mbps}$**（严禁把 $1024 \times 20\text{ kHz} \times 10\text{ bit} = 204.8\text{ Mbps}$ 原始波形直接无线射频发出来！）；
- **约束 B（闭环延迟红线）**：从分箱结束到平板屏幕光标刷新总计算+传输延迟 **$\le 15\text{ ms}$**；
- **约束 C（居家零技术员运维）**：患者手臂完全瘫痪，且早晚间存在轻微电极微动漂移。

请给出你完整的**五层端到端系统架构方案**（① 片上脉冲特征提取与位宽压缩算账 $\to$ ② 体外接收端解码时间窗与连续速度/离散点击双通路状态空间架构 $\to$ ③ 首日免肢体运动两阶段观察+ReFIT 引导流程 $\to$ ④ 日常流形约束 + 点击触发隐式后台自校准机制 $\to$ ⑤ 断连与异常放电安全守卫 Watchdog），算出每一层的精确带宽、矩阵维度与延迟账本！
