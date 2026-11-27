# 第 8 周 · Day 2 讲义：神经脉冲点过程统计、非齐次泊松似然与点过程广义线性模型（PP-GLM）

> **预计学习时间**：2.5 小时（讲义精读 110 分钟 + 凸性证明与当日课后题 40 分钟）  
> **前置基础**：概率论（泊松分布、指数分布、最大似然估计）、多元微积分（梯度、Hessian 矩阵半正定性与凸优化）  
> **核心学术参考**：Truccolo, Eden, Fellows, Donoghue, & Brown (2005), *J. Neurophysiol.*; Kass, Eden, & Brown (2014), *Analysis of Neural Data*; Paninski (2004), *Network: Comput. Neural Syst.*; Cunningham et al. (2011), *J. Neural Eng.*

---

## 一、为什么连续高斯假设在毫秒级单试次脉冲上会碰壁？

在 Day 1 的 OLE 与后续 Day 3 的卡尔曼滤波器中，我们将固定时间分箱（如 $\Delta t = 50\text{ ms}$）内的脉冲计数 $n_t \in \{0, 1, 2, \dots\}$ 近似看作带加性高斯白噪声的连续实数。当分箱较宽且神经元发放率较高（例如 $r = 60\text{ Hz}, \Delta t = 0.1\text{ s} \implies \mu = 6$，根据中心极限定理泊松分布逐渐趋近高斯）时，这一近似非常高效。

然而，一旦进入现代高性能神经科学分析与毫秒级精细解码（如 $\Delta t = 1\text{–}10\text{ ms}$，且皮层大量神经元平均发放率仅 $5\text{–}15\text{ Hz}$，即每毫秒均值 $\lambda \Delta t \approx 0.01 \ll 1$），高斯模型就会暴露出**四大结构性违背物理事实的缺陷**：

1. **非负整数离散性**：真实脉冲计数 $n_t \in \mathbb{N}_0$ 只能取 $0, 1, 2, \dots$，而线性高斯模型允许预测出负的发放率（如 $-3.2\text{ Hz}$）与连续小数。
2. **均值-方差耦合（信号依赖散粒噪声 Signal-Dependent Shot Noise）**：高斯回归假设噪声方差 $\sigma^2$ 是与信号均值无关的常数（同方差性 Homoscedasticity）；而真实神经元在峰值偏好方向高发放（$50\text{ Hz}$）时的计数涨落方差，比反偏好方向低发放（$2\text{ Hz}$）时大出整整一个数量级！
3. **绝对与相对不应期（Refractory Period）的短期历史依赖**：动作电位发放后的 $1\text{–}2\text{ ms}$ 内，由于电压门控 $\text{Na}^+$ 通道失活（复习第 1 周 Day 3 HH 模型 $h$ 门），再次发放的概率严格为 $0$；而在 $20\text{–}40\text{ ms}$ 后可能因节律性簇状放电（Bursting / Beta 振荡）出现条件发放概率反弹。
4. **神经元间精细毫秒级功能耦合**：局部微环路中神经元 A 发放后 $3\text{ ms}$ 对神经元 B 的单突触兴奋/抑制效应。

为了精确刻画上述全部特性，计算神经科学与高阶神经假体引入了严格的**随机点过程（Stochastic Point Process）**与**点过程广义线性模型（Point-Process Generalized Linear Model, PP-GLM, Truccolo et al., 2005）**。

---

## 二、齐次与非齐次泊松过程（Poisson Process）及变异度诊断指标

### 1. 连续时间条件强度函数（Conditional Intensity Function）
考虑观测区间 $(0, T]$ 内的有序动作电位到达时刻序列 $0 < u_1 < u_2 < \dots < u_K \le T$。记 $N(t)$ 为截至时刻 $t$ 的累积脉冲总数，$\mathcal{H}_t$ 为时刻 $t$ 之前的全部脉冲历史与外部协变量历史。任意点过程完全由其**条件强度函数（瞬时风险率 Instantaneous Firing Rate）** $\lambda(t \mid \mathcal{H}_t) \ge 0$ 唯一刻画：

$$\lambda(t \mid \mathcal{H}_t) \triangleq \lim_{\Delta t \to 0^+} \frac{\Pr\big(N(t + \Delta t) - N(t) = 1 \;\big|\; \mathcal{H}_t\big)}{\Delta t}$$

当 $\Delta t$ 充分小时（例如 $\Delta t = 1\text{ ms}$，远小于绝对不应期，使单窗内发生 $\ge 2$ 个脉冲的概率为高阶无穷小 $o(\Delta t)$），无穷小区间内的发放服从伯努利近似：
- 产生 $1$ 个脉冲的概率：$\lambda(t \mid \mathcal{H}_t)\Delta t + o(\Delta t)$；
- 产生 $0$ 个脉冲的概率：$1 - \lambda(t \mid \mathcal{H}_t)\Delta t + o(\Delta t)$。

### 2. 齐次泊松过程（Homogeneous Poisson Process, $\lambda(t) \equiv \lambda_0$）的两大经典统计性质
若神经元无历史记忆且外部刺激恒定（$\lambda(t \mid \mathcal{H}_t) = \lambda_0$）：
1. **任意长度为 $\tau$ 的窗口内脉冲计数 $N(\tau) \sim \text{Poisson}(\lambda_0 \tau)$**：
   $$\Pr(N(\tau) = k) = \frac{(\lambda_0 \tau)^k e^{-\lambda_0 \tau}}{k!}, \qquad \mathbb{E}[N(\tau)] = \operatorname{Var}(N(\tau)) = \lambda_0 \tau$$
2. **相邻脉冲时间间隔（Inter-Spike Interval, $\text{ISI}_j = u_j - u_{j-1}$）独立同分布于指数分布 $\text{Exp}(\lambda_0)$**：
   $$f_{\text{ISI}}(\tau) = \lambda_0 e^{-\lambda_0 \tau} \quad (\tau \ge 0), \qquad \mathbb{E}[\tau] = \frac{1}{\lambda_0}, \quad \operatorname{Std}(\tau) = \frac{1}{\lambda_0}$$

### 3. 电生理质检双生指标：Fano 因子（FF）与 ISI 变异系数（CV）
在分析真实微电极脉冲序列时，我们常用以下两个无量纲统计量诊断神经元偏离理想齐次泊松过程的程度：

| 诊断指标 | 数学定义式 | 理想齐次泊松基准值 | 亚泊松（Sub-Poisson, $< 1$）的物理成因 | 超泊松（Super-Poisson, $> 1$）的物理成因 |
| :--- | :--- | :--- | :--- | :--- |
| **Fano 因子**<br>*(Fano Factor, FF)*<br>（计数域：方差均值比） | $$\text{FF}(\tau) = \frac{\operatorname{Var}[N(\tau)]}{\mathbb{E}[N(\tau)]}$$ | **$\text{FF} = 1$** | **不应期正则化效应**：在高发放率（如 $80\text{ Hz}$）下，每次放电强制休息 $2\text{ ms}$，使脉冲像节拍器一样均匀排列，计数方差显著小于均值（典型 $\text{FF} \approx 0.3\text{–}0.7$） | **跨试次状态非平稳 / 双重随机泊松过程（Doubly Stochastic / Cox Process）**：如注意力起伏、运动准备起始时刻抖动导致底层真实率 $\Lambda$ 自身存在跨试次方差 $\operatorname{Var}(\Lambda) > 0$，由全方差公式得 $\text{FF} = 1 + \tau \frac{\operatorname{Var}(\Lambda)}{\mathbb{E}[\Lambda]} > 1$！（Churchland et al., 2010 *Nat. Neurosci.* 发现运动起始瞬间全皮层 $\text{FF}$ 普遍骤降，标志着神经状态空间跨试次变异性收紧！） |
| **ISI 变异系数**<br>*(Coefficient of Variation, CV)*<br>（间隔域：标准差均值比） | $$\text{CV} = \frac{\operatorname{Std}(\text{ISI})}{\mathbb{E}[\text{ISI}]}$$ | **$\text{CV} = 1$** | **节律性等距起搏放电**（如小脑浦肯野细胞或强驱动规则放电锥体细胞，$\text{CV} \to 0$ 代表严格周期时钟） | **簇状爆发放电（Bursting）**：一串极短间隔（$3\text{ ms}$）紧跟着一段漫长静默（$300\text{ ms}$），长尾分布将标准差急剧拉大，实测常达 $\text{CV} \approx 1.2\text{–}2.0$ |

### 4. 非齐次泊松过程（Inhomogeneous Poisson Process）的离散分箱对数似然推导
将时间轴离散化为 $T$ 个宽度为 $\Delta t$ 的非重叠分箱，记第 $t$ 箱观测到的脉冲数为 $n_t \in \{0, 1, 2, \dots\}$，箱内瞬时发放率为 $\lambda_t > 0$。在条件独立假设下，整条序列 $N_{1:T} = (n_1, \dots, n_T)$ 的联合概率为：

$$p(N_{1:T} \mid \lambda_{1:T}) = \prod_{t=1}^T \frac{(\lambda_t \Delta t)^{n_t} \exp(-\lambda_t \Delta t)}{n_t!}$$

取自然对数，即得到贯穿现代神经编码（GLM）、点过程滤波与深度潜变量模型（LFADS 重建损失！）的**标准泊松对数似然函数（Poisson Log-Likelihood）**：

$$\mathcal{L}(\lambda_{1:T}) = \log p(N_{1:T} \mid \lambda_{1:T}) = \sum_{t=1}^T \Big[ n_t \log(\lambda_t \Delta t) - \lambda_t \Delta t - \log(n_t!) \Big]$$

> **精细极限核验（连续时间积分公式）**：当 $\Delta t \to 0^+$ 时，最多只有 $K$ 个含脉冲的无穷小箱满足 $n_{t_k} = 1$（其余箱 $n_t = 0, \log(0!)=0$），求和项 $\sum_t \lambda_t \Delta t \to \int_0^T \lambda(t)\,dt$，扣去与参数 $\lambda$ 无关的常数 $K\log\Delta t$ 后，精准收敛至连续时间点过程似然密度定理（Daley & Vere-Jones）：
> $$\log p(u_1, \dots, u_K) = \sum_{k=1}^K \log \lambda(u_k \mid \mathcal{H}_{u_k}) - \int_0^T \lambda(t \mid \mathcal{H}_t)\,dt$$
> 物理图景一目了然：**第一项奖励模型在真实脉冲发生的瞬间给出高发放率 $\lambda(u_k)$，第二项惩罚模型在没有脉冲的静默区间瞎报高发放率！**

---

## 三、实时发放率平滑的工程权衡：非因果高斯核 vs. 因果指数衰减核

在将离散脉冲序列送入连续解码器或绘制围刺激时间直方图（PSTH）之前，工程师常通过核卷积 $\hat{r}(t) = \int_{-\infty}^{\infty} \kappa(\tau) s(t - \tau)\,d\tau$（其中 $s(t) = \sum_k \delta(t - u_k)$ 为狄拉克脉冲串）估计瞬时发放率。**离线神经科学与在线实时 BCI 在这里存在一道生死分界线**：

| 平滑核类型 | 核函数表达式 $\kappa(\tau)$（归一化满足 $\int \kappa(\tau)d\tau = 1$） | 因果性与在线可实现性 | 等效时间滞后（质心群延迟 $\tau_{\text{delay}}$） | 在线软件复杂度与内存开销 |
| :--- | :--- | :--- | :--- | :--- |
| **非因果对称高斯核**<br>*(Acausal Gaussian Kernel)* | $$\kappa_G(\tau) = \frac{1}{\sqrt{2\pi}\sigma} \exp\left(-\frac{\tau^2}{2\sigma^2}\right), \quad \tau \in (-\infty, +\infty)$$ | **非因果（偷看未来！）**；离线分析 PSTH / jPCA 标准工具；若在线强行截断右半边移位，则必须引入至少 $2\sigma\text{–}3\sigma$ 缓冲等待延迟！ | 离线零相位滞后（$0\text{ ms}$）；但若在线因果移位截断，滞后高达 **$2\sigma\text{–}3\sigma$**（如 $\sigma=40\text{ ms}$ 时白白浪费 $100\text{ ms}$ 延迟预算！） | 需维护长滑动历史缓冲窗，$O(M)$ 乘加/通道 |
| **因果单边指数核**<br>*(Causal Exponential / Synaptic Alpha Kernel)* | $$\kappa_E(\tau) = \frac{1}{\tau_s} \exp\left(-\frac{\tau}{\tau_s}\right) u(\tau), \quad \tau \ge 0$$ | **100% 严格因果**（物理上完全等价于生物突触后膜 $RC$ 电流积分器！） | 冲激响应质心延迟恰好等于时间常数：<br>$$\tau_{\text{delay}} = \int_0^\infty \tau \kappa_E(\tau)\,d\tau = \tau_s$$<br>（方差-延迟折衷：$\operatorname{Var}[\hat{r}] = \frac{\lambda}{2\tau_s}$，平滑越狠 $\tau_s$ 越大，闭环延迟线性恶化！） | **一阶 IIR 极简递推 $O(1)$**：设 $\alpha = e^{-\Delta t / \tau_s}$，每步仅需一行代码：<br>`r[t] = alpha * r[t-1] + (1 - alpha) * (n[t] / dt)`！ |

> **Cunningham et al. (2011 *J. Neural Eng.*) 闭环最优时间常数结论**：为什么离线重建手部轨迹时，取 $\tau_s = 100\text{–}150\text{ ms}$（甚至长窗高斯平滑）能把离线 $R^2$ 刷到最高，但在线闭环测试时受试者却觉得光标像灌了铅一样难用？因为人脑自身就是一个高频反馈控制器，它宁可容忍光标带一点高频微抖动（人类视觉可自行积分平均），也绝不能容忍 $> 100\text{ ms}$ 的额外滤波器相位滞后！这正是 Gilja et al. (2012) 在 ReFIT-KF 中坚持使用 **单帧短窗 $50\text{ ms}$（零额外历史时滞）** 的直接物理依据。

---

## 四、点过程广义线性模型（PP-GLM, Truccolo et al., 2005）与全局凸性严格证明

### 1. PP-GLM 统一架构：同时建模外部运动学、自身不应期与跨神经元耦合
Truccolo 等人（2005）将广义线性模型（GLM）引入单毫秒级脉冲序列（设精细分箱 $\Delta t = 1\text{ ms}$，$n_{i,t} \in \{0, 1\}$），利用**指数逆连接函数（Exponential Inverse Canonical Link，$\log \lambda \mapsto \lambda = \exp(\cdot) > 0$）**将三类驱动源相加后映射为严格正的瞬时发放率：

$$\lambda_{i,t} = \exp\left( \underbrace{\beta_{0,i}}_{\text{基线对数率}} + \underbrace{\boldsymbol{\beta}_{v,i}^\top \mathbf{v}_t}_{\text{外部运动学协变量}} + \underbrace{\sum_{k=1}^{H_{\text{hist}}} \gamma_{i,k} n_{i, t-k}}_{\text{自身脉冲历史滤波 (不应期/Burst)}} + \underbrace{\sum_{j \neq i} \sum_{l=1}^{H_{\text{coup}}} \omega_{ij, l} n_{j, t-l}}_{\text{群体跨神经元突触/功能耦合}} \right)$$

请品味指数连接带来的**乘性调制物理美感**：和式的指数等于指数的乘积！
$$\lambda_{i,t} = e^{\beta_{0,i}} \cdot \exp(\boldsymbol{\beta}_{v,i}^\top \mathbf{v}_t) \cdot \prod_{k=1}^{H_{\text{hist}}} e^{\gamma_{i,k} n_{i,t-k}} \cdot \prod_{j \neq i} \prod_{l=1}^{H_{\text{coup}}} e^{\omega_{ij,l} n_{j,t-l}}$$

- **精确刻画绝对与相对不应期**：若神经元在 $1\text{ ms}$ 前刚刚发放过脉冲（$n_{i, t-1} = 1$），只要模型学到 $\gamma_{i,1} = -15$（趋向 $-\infty$），乘积因子 $e^{-15} \approx 3 \times 10^{-7} \to 0$ 就**无条件将当前毫秒发放率清零**（无论外部运动驱动 $\boldsymbol{\beta}_{v,i}^\top \mathbf{v}_t$ 有多大，都无法违背生物绝对不应期！——这是任何加性线性模型永远做不到的！）。
- **刻画簇状放电与皮层节律**：若 $\gamma_{i, 3} = +0.8 > 0$，则脉冲后 $3\text{ ms}$ 触发短促双发簇（Doublet Burst）；若 $\gamma_{i, 40} > 0$（对应 $40\text{ ms}$ 周期），则自发涌现出 $25\text{ Hz}$ Beta 节律锁相振荡！

```mermaid
flowchart LR
    KIN["外部运动学协变量 v_t\n(手速 / 位置 / 加速度)"] -->|"线性调谐 β_v^T v_t"| SUM(("线性预测器 η_t\n(+)"))
    HIST["自身脉冲历史 n_{i, t-1:t-H}\n(绝对不应期 γ_1 ≪ 0 · Burst γ_k > 0)"] -->|"自回归滤波 γ^T h_t"| SUM
    COUP["同步记录群体脉冲 n_{j≠i, t-1:t-L}\n(兴奋/抑制功能耦合 ω_{ij})"] -->|"交叉耦合滤波"| SUM
    BIAS["基线偏置 β_0"] --> SUM
    SUM -->|"指数正则逆连接\nλ_t = exp(η_t) > 0"| POIS["非齐次泊松采样\nn_{i,t} ~ Poisson(λ_{i,t} Δt)"]
```

### 2. 严格数学证明：为什么指数-泊松 PP-GLM 的负对数似然是全局凸函数？
将所有待估参数合并记为列向量 $\boldsymbol{\theta} = [\beta_0, \boldsymbol{\beta}_v^\top, \boldsymbol{\gamma}^\top, \boldsymbol{\omega}^\top]^\top \in \mathbb{R}^p$，对应时刻 $t$ 的已知设计特征（运动学 + 确定性历史脉冲计数）合并记为 $\mathbf{x}_t \in \mathbb{R}^p$，线性预测器为 $\eta_t(\boldsymbol{\theta}) = \mathbf{x}_t^\top \boldsymbol{\theta}$，故 $\lambda_t(\boldsymbol{\theta}) = \exp(\mathbf{x}_t^\top \boldsymbol{\theta})$。

忽略与 $\boldsymbol{\theta}$ 无关的常数项 $\log(n_t!) - n_t \log\Delta t$，我们要**最小化**的负对数似然目标函数 $J(\boldsymbol{\theta})$ 为：

$$J(\boldsymbol{\theta}) = \sum_{t=1}^T \Big[ \exp(\mathbf{x}_t^\top \boldsymbol{\theta})\Delta t - n_t (\mathbf{x}_t^\top \boldsymbol{\theta}) \Big]$$

- **第一步：求一阶梯度向量 $\nabla_{\boldsymbol{\theta}} J(\boldsymbol{\theta})$**
  $$\nabla_{\boldsymbol{\theta}} J(\boldsymbol{\theta}) = \sum_{t=1}^T \Big( \underbrace{\exp(\mathbf{x}_t^\top \boldsymbol{\theta})\Delta t}_{\hat{\mu}_t = \lambda_t \Delta t} - n_t \Big) \mathbf{x}_t = X^\top (\hat{\boldsymbol{\mu}}(\boldsymbol{\theta}) - \mathbf{n})$$
  注意一阶最优性条件 $X^\top (\hat{\boldsymbol{\mu}} - \mathbf{n}) = \mathbf{0}$ 的直觉含义：预测脉冲数与真实脉冲数之间的残差向量与全部特征列正交！

- **第二步：求二阶 Hessian 矩阵 $\nabla_{\boldsymbol{\theta}}^2 J(\boldsymbol{\theta})$**
  对 $\boldsymbol{\theta}$ 再次求导（注意真实计数 $n_t$ 对 $\boldsymbol{\theta}$ 导数为 $0$）：
  $$H(\boldsymbol{\theta}) = \nabla_{\boldsymbol{\theta}}^2 J(\boldsymbol{\theta}) = \sum_{t=1}^T \big[\exp(\mathbf{x}_t^\top \boldsymbol{\theta})\Delta t\big] \mathbf{x}_t \mathbf{x}_t^\top = X^\top \Lambda(\boldsymbol{\theta}) X$$
  其中 $\Lambda(\boldsymbol{\theta}) = \operatorname{diag}(\lambda_1 \Delta t, \lambda_2 \Delta t, \dots, \lambda_T \Delta t)$。

- **第三步：判定全局半正定性 / 严格正定性**
  对任意非零向量 $\mathbf{z} \in \mathbb{R}^p \setminus \{\mathbf{0}\}$：
  $$\mathbf{z}^\top H(\boldsymbol{\theta}) \mathbf{z} = \sum_{t=1}^T \underbrace{\exp(\mathbf{x}_t^\top \boldsymbol{\theta})\Delta t}_{> \, 0 \; (\text{处处严格为正!})} (\mathbf{x}_t^\top \mathbf{z})^2 \ge 0$$
  因此 $H(\boldsymbol{\theta}) \succeq 0$ 在整个 $\mathbb{R}^p$ 空间上恒成立，即 $J(\boldsymbol{\theta})$ 是**全局凸函数（Convex Function）**！进一步地，只要设计矩阵 $X \in \mathbb{R}^{T \times p}$ 列满秩（$\operatorname{rank}(X) = p$，故对任意 $\mathbf{z} \neq \mathbf{0}$ 必存在某个 $t$ 使 $\mathbf{x}_t^\top \mathbf{z} \neq 0$），或者加上任意微小的 $L_2$ 正则项 $\frac{\alpha}{2}\|\boldsymbol{\theta}\|_2^2$（使 $H_{\text{reg}} = X^\top \Lambda X + \alpha I_p \succ 0$），目标函数就是**全局严格凸函数（Strictly Convex）**！
  - **工程红利（Paninski, 2004）**：这意味着无论有多少个历史时滞或耦合通道，用牛顿-拉夫逊法（Newton-Raphson / 迭代重加权最小二乘 IRLS）或 L-BFGS 优化，**永远不会陷入糟糕的局部极小值，必收敛于全局唯一最优解**！

> **SWE 实战踩坑预警（完全分离导致的发散问题 Hauck-Donner / Separation Phenomenon）**：  
> 既然无正则且列满秩时 $J(\boldsymbol{\theta})$ 严格凸，为什么手写不带正则化的纯牛顿法拟合 $1\text{ ms}$ PP-GLM 时，第一阶不应期参数 $\gamma_1$ 会导致程序报 `OverflowError` 崩溃？！  
> **原因**：因为在 $1\text{ ms}$ 绝对不应期内，整个数据集里所有满足 $n_{t-1} = 1$ 的时刻，无一例外全都有 $n_t = 0$！此时若令 $\gamma_1 \to -\infty$，$\exp(\dots + \gamma_1 \cdot 1)\Delta t \to 0$，对应时刻负对数似然项单调递减趋向 $0$，**有限实数域内不存在极小值驻点（最优解在 $-\infty$ 处！）**。工业界标准工程解法是**永远加上温和的 $L_2$ 岭正则项 $\frac{\alpha}{2}\|\boldsymbol{\theta}\|_2^2$**（如 $\alpha = 10^{-2}$），把 $\gamma_1$ 稳稳锚定在约 $-6 \sim -8$（对应 $e^{-7} \approx 0.0009$，物理上已等效于零发放，且 Hessian 最小特征值恒 $\ge \alpha$，牛顿法 6–8 步即超线性收敛）！

> 💡 **求职项目灵感火花（Portfolio Spark）**：  
> 开发一个 **「SpikeGLM-Inspector 微环路突触耦合反演工具」**：先用 10 个带已知单突触有向连接矩阵（比如神经元 $1 \xrightarrow{+3\text{ms 兴奋}} 2$，神经元 $2 \xrightarrow{+2\text{ms 抑制}} 3$，并全部带 $2\text{ ms}$ 绝对不应期）的泊松-GLM 生成合成多通道脉冲串；再写一个纯 NumPy 的 $L_2$-正则化 IRLS 求解器（耗时不到 0.2 秒！），把学出来的历史滤波器曲线 $e^{\gamma_k}$ 与有向功能连接热力图跟 Ground-Truth 并排对比，并用**时间重缩放定理（Time-Rescaling Theorem, Brown et al., 2002）** 绘制 KS 检验图验证拟合优度！这在计算神经科学实验室与侵入式脑机接口算法岗面试中是极有分量的统计建模基本功展示。

---

## 五、Day 2 核心小结与课后练习指引

- **今日核心公式与结论**：
  1. 齐次泊松过程满足计数方差等于均值（$\text{FF} = 1$）且脉冲间隔服从指数分布（$\text{CV} = 1$）；绝对不应期导致高率下 $\text{FF} < 1$，跨试次底层状态波动导致 $\text{FF} > 1$。
  2. 非齐次泊松离散对数似然为 $\sum_t [n_t \log(\lambda_t \Delta t) - \lambda_t \Delta t - \log(n_t!)]$，这同样也是 Day 5 LFADS 深度模型输出层的精确重建目标函数。
  3. 在线流处理必须使用因果平滑核（如一阶 IIR 指数衰减核，群延迟等于 $\tau_s$），严禁在线误用非因果对称高斯核或忽略滤波相位滞后。
  4. 指数连接 PP-GLM 能同时统一建模运动调谐、绝对不应期与跨通道耦合，其负对数似然 Hessian 矩阵 $X^\top \Lambda X \succeq 0$ 保证全局凸性，工程实现须配 $L_2$ 正则防止完全分离发散。

- **今日课后任务**（请前往 [Week08_Daily_Exercises.md](../exercises/Week08_Daily_Exercises.md) 完成 **Day 2 习题组 Q2.1 – Q2.3**）：
  - **Q2.1**：用全方差公式严格证明双重随机泊松过程（Cox Process）恒满足 $\text{FF}(\tau) = 1 + \tau \frac{\operatorname{Var}(\Lambda)}{\mathbb{E}[\Lambda]} \ge 1$，并解释为何拉长统计时间窗 $\tau$ 会使实测 $\text{FF}$ 线性上升。
  - **Q2.2**：定量计算因果指数平滑核的时间常数 $\tau_s$ 与输出估计方差、闭环群延迟之间的帕累托权衡曲线。
  - **Q2.3**：手写 15 行纯 `numpy` 带 $L_2$ 正则的 PP-GLM 牛顿法（IRLS）求解器，验证其从合成脉冲中精确恢复偏好方向与 $2\text{ ms}$ 不应期凹坑。
