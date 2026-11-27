# 第 8 周 · Day 1 讲义：初级运动皮层（M1）余弦调谐、群体向量算法（PVA）偏差严格证明与最优线性估计（OLE）

> **预计学习时间**：2.5 小时（讲义精读 110 分钟 + 推导复现与当日课后题 40 分钟）  
> **前置基础**：线性代数（正交投影、Gram 矩阵、特征值分解、岭回归）、微积分与随机变量期望  
> **核心学术参考**：Georgopoulos et al. (1982), *J. Neurosci.*; Georgopoulos, Schwartz, & Kettner (1986), *Science*; Salinas & Abbott (1994), *J. Comput. Neurosci.*; Moran & Schwartz (1999), *J. Neurophysiol.*; Gilja et al. (2012), *Nature Neuroscience*.

---

## 一、从“单神经元精准指令”幻想走向群体编码（Population Coding）

在 20 世纪 70–80 年代以前，运动生理学界曾长期争论初级运动皮层（Primary Motor Cortex, M1，Brodmann 4 区）第 V 层锥体神经元究竟在编码单块肌肉的收缩力（Evarts, 1968），还是编码宏观空间运动学参数。当 Apostolos P. Georgopoulos 团队在恒河猴执行平面八方向中心向外（Center-Out）伸臂任务（1982）及三维立体八方向伸臂任务（1986, *Science*）中逐一记录臂区 M1 单神经元活动时，他们发现了一个极具反差感的自然设计法则：

1. **单个神经元的宽泛调谐（Broad Directional Tuning）与高噪声**：没有任何一个 M1 神经元只在手臂向正右方（$0^\circ$）运动时才放电、而在 $30^\circ$ 时完全静默。相反，几乎每个任务相关神经元都在横跨整整 $180^\circ\text{–}360^\circ$ 的宽广方向范围内改变发放率，且单次试次（Single Trial）脉冲计数充满随机涨落。
2. **宏观行为的亚毫米级精度**：尽管微观元件如此“粗线条且嘈杂”，灵长类动物却能极其精准地将指尖伸向任意三维空间目标。

> **EE 阵列信号处理直觉桥接**：这与相控阵雷达（Phased-Array Antenna）或多麦克风波束成形（Beamforming）异曲同工——单个全向/宽波束阵元的方向分辨率极差且信噪比低，但将数十至数百个具有不同空间指向性的阵元输出按特定权重相干合成，就能实现窄波束高精度定向且随机热噪声按 $1/\sqrt{N}$ 衰减！

---

## 二、Georgopoulos 余弦方向调谐模型与速度点积等价性

### 1. 纯方向余弦调谐方程（定速伸臂条件）
在固定目标距离的二维平面伸臂任务中，记运动方向角为 $\theta \in [0, 2\pi)$。Georgopoulos 等人（1982）发现第 $i$ 个 M1 神经元的平均稳态发放率 $r_i(\theta)$（单位：$\text{spikes/s}$ 或 $\text{Hz}$）满足经典的**余弦调谐曲线（Cosine Tuning Curve）**：

$$r_i(\theta) = b_{0,i} + b_{1,i} \cos(\theta - \theta_{\text{PD}, i})$$

其中三个生理参数的物理意义分别为：
- $b_{0,i} > 0$：**基线发放率（Baseline / Offset Firing Rate）**，即手臂静止或在全方向等概平均下的背景放电水平（M1 典型值约 $10\text{–}30\text{ Hz}$）；
- $\theta_{\text{PD}, i} \in [0, 2\pi)$：该神经元的**偏好方向（Preferred Direction, PD）**，当实际运动方向 $\theta = \theta_{\text{PD}, i}$ 时，神经元达到峰值发放率 $r_{\max, i} = b_{0,i} + b_{1,i}$；当运动方向恰好相反（$\theta = \theta_{\text{PD}, i} + \pi$，反偏好方向 Anti-Preferred Direction）时，发放率降至谷值 $\max(0, b_{0,i} - b_{1,i})$；
- $b_{1,i} \ge 0$：**调谐深度（Modulation Depth）**，衡量该神经元对运动方向变化的敏感度。

### 2. 速率-方向联合线性内积形式（Moran & Schwartz, 1999）
如果手臂不仅改变方向，还改变运动速率 $\|\mathbf{v}\|_2$ 呢？Moran 与 Schwartz (1999) 进一步证实 M1 神经元的调谐幅度随手部速率近似线性缩放。定义第 $i$ 个神经元的**单位偏好方向向量** $\mathbf{u}_i = [\cos\theta_{\text{PD},i}, \sin\theta_{\text{PD},i}]^\top \in \mathbb{R}^2$（三维空间则为 $\mathbf{u}_i \in \mathbb{S}^2 \subset \mathbb{R}^3$），以及手部瞬时速度向量 $\mathbf{v} = \|\mathbf{v}\|_2 [\cos\theta, \sin\theta]^\top = [v_x, v_y]^\top$。利用三角恒等式 $\cos(\theta - \theta_{\text{PD}, i}) = \cos\theta\cos\theta_{\text{PD},i} + \sin\theta\sin\theta_{\text{PD},i}$，模型直接化为极其优美的**笛卡尔速度线性内积形式**：

$$r_i(\mathbf{v}) = b_{0,i} + m_i (\mathbf{u}_i^\top \mathbf{v}) = b_{0,i} + \mathbf{m}_i^\top \mathbf{v} = b_{0,i} + m_{x,i} v_x + m_{y,i} v_y$$

其中 $\mathbf{m}_i = m_i \mathbf{u}_i = [m_{x,i}, m_{y,i}]^\top$ 称为该神经元的**首选速度编码向量（Preferred Velocity / Tuning Vector）**，其模长 $\|\mathbf{m}_i\|_2 = m_i$ 为单位速率下的调谐增益 $[\text{Hz}/(\text{cm/s})]$，其方向 $\text{atan2}(m_{y,i}, m_{x,i}) = \theta_{\text{PD}, i}$ 即为偏好方向！

> **SWE 参数标定技巧（化非线性角度拟合为三元线性回归！）**：  
> 初学者看到 $b_{0,i} + b_{1,i}\cos(\theta - \theta_{\text{PD},i})$ 常以为需要调用非线性优化器（如 Levenberg-Marquardt）去搜索相位角 $\theta_{\text{PD},i}$。实际上，把它展开为 $r_i = b_{0,i} \cdot 1 + m_{x,i} v_x + m_{y,i} v_y$ 后，设计矩阵 $X = [\mathbf{1}, \mathbf{v}_x, \mathbf{v}_y] \in \mathbb{R}^{T \times 3}$ 对未知参数 $\boldsymbol{\beta}_i = [b_{0,i}, m_{x,i}, m_{y,i}]^\top$ 是 **100% 严格的普通线性最小二乘问题**！一次矩阵伪逆即可同时闭式求出全部 $N$ 个神经元的基线、调谐深度 $m_i = \sqrt{m_{x,i}^2 + m_{y,i}^2}$ 与偏好方向 $\mathbf{u}_i = \mathbf{m}_i / m_i$。

---

## 三、群体向量算法（Population Vector Algorithm, PVA）与非均匀 PD 偏差严格证明

### 1. PVA 的几何构造（Georgopoulos et al., 1986）
已知群体中 $N$ 个神经元的基线 $b_{0,i}$、调谐增益 $m_i$ 与单位偏好方向 $\mathbf{u}_i$，当观测到某一时间窗内的瞬时发放率向量 $\mathbf{r} = [r_1, \dots, r_N]^\top$ 时，如何解码出当前运动速度向量 $\hat{\mathbf{v}}$？

Georgopoulos 等人提出了极其直观的“民主向量加权投票法”——让每个神经元沿着自己的单位偏好方向 $\mathbf{u}_i$ 投出一票，票重 $w_i$ 正比于其相对基线的归一化净发放变化 $(r_i - b_{0,i}) / m_i$，对全群体求和（2D 空间乘以归一化常数 $\frac{2}{N}$，3D 空间乘以 $\frac{3}{N}$）：

$$\hat{\mathbf{v}}_{\text{PVA}} = \frac{d}{N} \sum_{i=1}^N \left(\frac{r_i - b_{0,i}}{m_i}\right) \mathbf{u}_i \qquad (d \in \{2, 3\})$$

### 2. 定理与严格数学证明：PVA 何时无偏？何时产生严重系统性方向扭曲？
设真实瞬时发放率含零均值噪声 $\epsilon_i$（$\mathbb{E}[\epsilon_i \mid \mathbf{v}] = 0$）：
$$r_i = b_{0,i} + m_i \mathbf{u}_i^\top \mathbf{v} + \epsilon_i$$

将上式代入二维（$d = 2$）PVA 解码器并对噪声取条件数学期望：

$$\mathbb{E}[\hat{\mathbf{v}}_{\text{PVA}} \mid \mathbf{v}] = \frac{2}{N} \sum_{i=1}^N \mathbb{E}\left[\frac{m_i \mathbf{u}_i^\top \mathbf{v} + \epsilon_i}{m_i}\right] \mathbf{u}_i = \frac{2}{N} \sum_{i=1}^N \mathbf{u}_i (\mathbf{u}_i^\top \mathbf{v}) = \underbrace{\left(\frac{2}{N} \sum_{i=1}^N \mathbf{u}_i \mathbf{u}_i^\top\right)}_{\triangleq \, 2 S_{\text{PD}}} \mathbf{v}$$

请仔细审视括号中的 $2 \times 2$ 矩阵 $S_{\text{PD}} \triangleq \frac{1}{N} \sum_{i=1}^N \mathbf{u}_i \mathbf{u}_i^\top = \frac{1}{N} U^\top U$（其中 $U = [\mathbf{u}_1, \dots, \mathbf{u}_N]^\top \in \mathbb{R}^{N \times 2}$）：

1. **理想均匀分布条件（PVA 无偏的充要条件）**：  
   若偏好方向 $\theta_{\text{PD}, i}$ 在 $[0, 2\pi)$ 圆周上均匀分布（或严格等间隔对称采样），当 $N$ 足够大时：
   $$S_{\text{PD}} = \begin{bmatrix} \frac{1}{N}\sum \cos^2\theta_{\text{PD},i} & \frac{1}{N}\sum \cos\theta_{\text{PD},i}\sin\theta_{\text{PD},i} \\ \frac{1}{N}\sum \sin\theta_{\text{PD},i}\cos\theta_{\text{PD},i} & \frac{1}{N}\sum \sin^2\theta_{\text{PD},i} \end{bmatrix} \longrightarrow \begin{bmatrix} \frac{1}{2\pi}\int_0^{2\pi}\cos^2\theta\,d\theta & \frac{1}{2\pi}\int_0^{2\pi}\cos\theta\sin\theta\,d\theta \\ \frac{1}{2\pi}\int_0^{2\pi}\sin\theta\cos\theta\,d\theta & \frac{1}{2\pi}\int_0^{2\pi}\sin^2\theta\,d\theta \end{bmatrix} = \frac{1}{2} I_2$$
   此时 $2 S_{\text{PD}} = I_2$，故 $\mathbb{E}[\hat{\mathbf{v}}_{\text{PVA}} \mid \mathbf{v}] = I_2 \mathbf{v} = \mathbf{v}$，解码严格无偏（三维球面均匀分布同理有 $\mathbb{E}[\mathbf{u}\mathbf{u}^\top] = \frac{1}{3}I_3$，故前系数为 $\frac{3}{N}$）。

2. **真实微电极阵列的残酷现实——非均匀 PD 采样（Non-Uniform PD Bias）**：  
   在实际外科手术中，一片 $4 \times 4\text{ mm}^2$ 的 96 通道 Utah 阵列只能覆盖运动皮层冠部的一小块局部柱状区（且避开了中央沟深壁！）。真实电生理实验（Scott et al., 2001; Kurtzer et al., 2006）反复证实：局部皮层录到的神经元偏好方向往往呈显著的**双峰或扇区聚集（Bimodal / Clustered Distribution）**！
   - 设 $S_{\text{PD}} \neq \frac{1}{2} I_2$。因为 $S_{\text{PD}}$ 是实对称半正定矩阵，对其进行正交特征分解 $2 S_{\text{PD}} = Q \operatorname{diag}(\sigma_1, \sigma_2) Q^\top$，其中 $\sigma_1 > \sigma_2 > 0$（$\sigma_1 + \sigma_2 = \operatorname{tr}(2 S_{\text{PD}}) = \frac{2}{N}\sum \|\mathbf{u}_i\|_2^2 = 2$）。
   - 当真实运动方向沿着两个主轴的 $45^\circ$ 对角线（在主轴坐标系下 $\tilde{\mathbf{v}} = \frac{\|\mathbf{v}\|}{\sqrt{2}}[1, 1]^\top$）时，PVA 的期望输出变为 $\frac{\|\mathbf{v}\|}{\sqrt{2}}[\sigma_1, \sigma_2]^\top$——**解码向量被强行拉向神经元密集的主特征轴 $1$**！
   - 利用初等三角极值可严格求出 PVA 的**最大系统性角度偏折角 $\Delta\theta_{\max}$**：
     $$\tan(\Delta\theta_{\max}) = \frac{\sigma_1 - \sigma_2}{2\sqrt{\sigma_1 \sigma_2}}$$
   - **定量算账（对应本周 Day 7 实验 1）**：若 $70\%$ 的神经元聚集在第一、二象限上部扇区，导致 $S_{\text{PD}} \approx \operatorname{diag}(0.33, 0.67)$（即 $\sigma_1 = 1.34, \sigma_2 = 0.66$，各向异性比约 $2:1$），代入上式立即得出最大系统性偏差高达 $\arctan\left(\frac{0.68}{2\sqrt{0.8844}}\right) \approx \mathbf{19.9^\circ}$！无论受试者多么专注、积分时间拉得多长，哪怕完全消除泊松随机噪声（$T \to \infty$），这个近 $20^\circ$ 的结构性偏航也**永远不会消失**！

---

## 四、最优线性估计器（OLE, Salinas & Abbott, 1994）与多时滞 Wiener 滤波器

既然 PVA 的病根在于一厢情愿地把编码矩阵 $M = [\mathbf{m}_1, \dots, \mathbf{m}_N]^\top \in \mathbb{R}^{N \times d}$ 的转置当成了它的逆（即正交矩阵幻觉 $M^\top M \propto I_d$），作为 EE/SWE 工程师，根治方案呼之欲出：**直接用线性最小均方误差（LMMSE）或正则化最小二乘求它的最优解码矩阵！**

### 1. OLE 的解析推导与几何解耦意义
记去基线后的中心化发放率向量为 $\tilde{\mathbf{r}}_t = \mathbf{r}_t - \mathbf{b}_0 \in \mathbb{R}^N$，我们寻找线性解码矩阵 $W_{\text{OLE}} \in \mathbb{R}^{N \times d}$，使得预测速度 $\hat{\mathbf{v}}_t = W_{\text{OLE}}^\top \tilde{\mathbf{r}}_t$ 在校准数据集 $\{(\tilde{\mathbf{r}}_t, \mathbf{v}_t)\}_{t=1}^T$（堆叠为矩阵 $\tilde{R} \in \mathbb{R}^{T \times N}$ 与 $V \in \mathbb{R}^{T \times d}$）上最小化带 $L_2$ 岭正则（Ridge Regularization）的平方误差：

$$\min_{W_{\text{OLE}} \in \mathbb{R}^{N \times d}} \; \left\| V - \tilde{R} W_{\text{OLE}} \right\|_F^2 + \lambda \left\| W_{\text{OLE}} \right\|_F^2$$

对 $W_{\text{OLE}}$ 求矩阵导数并令其为零，立即得到唯一闭式解：

$$W_{\text{OLE}} = \left( \tilde{R}^\top \tilde{R} + \lambda I_N \right)^{-1} \tilde{R}^\top V$$

让我们在渐近大样本极限（$\frac{1}{T}\tilde{R}^\top \tilde{R} \to M \Sigma_v M^\top + \Sigma_\epsilon$，$\frac{1}{T}\tilde{R}^\top V \to M \Sigma_v$，设各方向等方差激励 $\Sigma_v = \sigma_v^2 I_d$）下剖析 OLE 究竟比 PVA 多做了哪两件大事：

1. **自动逆转非均匀偏好方向几何畸变**：在高信噪比极限（$\Sigma_\epsilon \to 0, \lambda \to 0$）下，$W_{\text{OLE}}^\top \to (M^\top M)^{-1} M^\top$（Moore-Penrose 左伪逆！）。此时：
   $$\mathbb{E}[\hat{\mathbf{v}}_{\text{OLE}} \mid \mathbf{v}] = (M^\top M)^{-1} M^\top (M \mathbf{v}) = I_d \mathbf{v} = \mathbf{v}$$
   稀疏方向上的神经元被自动赋予更高的解码权重，拥挤方向上的神经元权重被按比例压低，**彻底根除了非均匀 PD 的系统性偏差**！
2. **抑制相关神经噪声（Noise Correlations）并按单通道信噪比最优加权**：真实皮层神经元之间存在共享背景涨落（即噪声协方差 $\Sigma_\epsilon$ 非对角！）。在一般噪声下，利用矩阵求逆引理（Woodbury Identity），$W_{\text{OLE}} = (\sigma_v^2 M M^\top + \Sigma_\epsilon)^{-1} (\sigma_v^2 M) = \Sigma_\epsilon^{-1} M \big(M^\top \Sigma_\epsilon^{-1} M + \sigma_v^{-2} I_d\big)^{-1}$——它不仅自动压低高方差烂通道的权重，还利用 $\Sigma_\epsilon^{-1}$ 白化抵消了跨通道共模神经噪声（类似阵列信号处理的 MVDR 波束成形器）！

### 2. 多时滞 Wiener 滤波器（Multi-Lag Wiener Filter, Serruya et al., 2002; Hochberg et al., 2006）
运动皮层放电通常**超前**于外周手部实际运动约 $80\text{–}150\text{ ms}$（皮层脊髓传导 + 肌肉机电耦合延迟），且不同神经元的最佳超前时间存在个体差异。早期临床试验（如 BrainGate 首例人类四肢瘫痪临床试验，Hochberg et al., 2006 *Nature*）广泛采用因果有限冲激响应（FIR）形式的**多时滞 Wiener 滤波器**，将过去 $L$ 个时间分箱（如 $L = 10$，每箱 $50\text{ ms}$ 或 $100\text{ ms}$，回看 $0.5\text{–}1.0\text{ s}$ 历史）拼接为增广特征向量 $\mathbf{z}_t = [\tilde{\mathbf{r}}_t^\top, \tilde{\mathbf{r}}_{t-1}^\top, \dots, \tilde{\mathbf{r}}_{t-L+1}^\top]^\top \in \mathbb{R}^{NL}$：

$$\hat{\mathbf{v}}_t = \sum_{\tau=0}^{L-1} W_\tau^\top \tilde{\mathbf{r}}_{t-\tau} = W_{\text{Wiener}}^\top \mathbf{z}_t$$

- **SWE 维度灾难与延迟警示**：当 $N = 96$ 通道、$L = 10$ 时滞时，特征维数暴涨至 $NL = 960$ 维！若校准时长只有 3 分钟（$50\text{ ms}$ 分箱仅 $T = 3600$ 个强自相关样本），不加高强度岭正则 $\lambda$ 或弹性网（Elastic Net）极易严重过拟合；更致命的是（我们将在 Day 4 与 Paper 01 中深入剖析），长达 $500\text{–}1000\text{ ms}$ 的 FIR 滑动历史窗会在闭环控制中引入巨大的等效相位滞后，导致光标难以急停！

```mermaid
flowchart LR
    SPIKE["N 通道瞬时发放率 r_t\n(非均匀 PD 采样 + 相关噪声)"] --> PVA["朴素 PVA (Georgopoulos 1986)\nv_hat = (2/N) U^T r_norm\n假设 (1/N) U^T U = 0.5 I"]
    SPIKE --> OLE["最优线性估计器 OLE (Salinas & Abbott 1994)\nv_hat = W_OLE^T (r_t - r_bar)\nW_OLE = (R^T R + λI)^{-1} R^T V"]
    SPIKE --> WF["多时滞 Wiener 滤波器\n拼接 L 个历史窗 z_t ∈ R^{NL}\n精细拟合时滞但增大参数量与闭环滞后"]
    PVA --> ERR["当 PD 聚集时产生 15°–30°\n不可消除的系统性偏折!"]
    OLE --> UNBIASED["自动白化噪声协方差 Σ_ε\n严格恢复各向同性无偏估计!"]
```

---

## 五、连续运动控制的黄金度量衡：菲茨定律（Fitts's Law）与有效吞吐率

在第 1 周 Day 1 中，我们推导了用于离散 $N$ 选 1 拼写器的 **Wolpaw ITR $[\text{bits/min}]$**。然而在二维/三维连续光标任务中，目标可以在屏幕任意距离 $D$ 处出现，目标接收框半径 $R$（宽度 $W = 2R$）也可大可小——显然，把光标移到 $12\text{ cm}$ 外直径 $1\text{ cm}$ 的针尖目标并稳稳停住，比移到 $4\text{ cm}$ 外直径 $6\text{ cm}$ 的大圆盘难得多！单报“平均到达时间 $T_{\text{acq}}$”根本无法跨实验室横向对比。

为此，皮层内运动 BCI 领域统一采用人机交互鼻祖 Paul Fitts (1954) 及 MacKenzie (1992) 建立的**香农形式菲茨定律（Shannon Formulation of Fitts's Law）**，将“空间距离与尺寸精度之比”折算为单次移动的**任务难度指数（Index of Difficulty, ID，单位：$\text{bits}$）**：

### 1. 两种权威文献口径的严格辨析（阅读顶刊与面试必考细节！）
设光标起始于原点，目标中心距离为 $D_{\text{center}}$，目标接收窗口宽度（直径）为 $W = 2R$：

| 公式口径 | 难度指数 $\text{ID}$ 定义式 $[\text{bits}]$ | 几何物理含义 | 代表采用文献与典型数值验算（$D_{\text{center}}=80\text{ mm}, W=40\text{ mm}, R=20\text{ mm}$） |
| :--- | :--- | :--- | :--- |
| **标准中心距离香农式**<br>*(Standard Center-to-Center Shannon ID)* | $$\text{ID}_{\text{Shannon}} = \log_2\left(\frac{D_{\text{center}} + W}{W}\right) = \log_2\left(1 + \frac{D_{\text{center}}}{2R}\right)$$ | 以起始点到目标**圆心**的距离 $D_{\text{center}}$ 作为有效振幅，恒正且满足香农信噪比 $\log_2(1 + S/N)$ 形式 | HCI 标准（MacKenzie, 1992）；代入得 $\log_2(1 + 80/40) = \log_2(3) = \mathbf{1.585\text{ bits}}$ |
| **有效净边缘距离式**<br>*(Gilja / Shenoy Effective-Edge ID)* | $$\text{ID}_{\text{Gilja}} = \log_2\left(\frac{D_{\text{edge}} + W}{W}\right) = \log_2\left(\frac{D_{\text{center}} + R}{2R}\right)$$ | 考虑到只要光标中心碰到目标**近侧边缘**即进入接收区，实际最短必走净距离为 $D_{\text{edge}} = D_{\text{center}} - R$（若光标自身还有半径 $R_c$，则 $W_{\text{eff}} = 2(R - R_c)$） | **Gilja et al. (2012 *Nat. Neurosci.* Table 1)**、Nuyujukian et al. (2015)；代入得 $\log_2\left(\frac{(80-20)+40}{40}\right) = \log_2(2.5) = \mathbf{1.322\text{ bits}}$（与原文表 1 `1.32 bits` 分毫不差！） |

### 2. 菲茨比特率（Fitts Throughput / Bit Rate）与时间扣除规范
定义单次成功捕获的**获取时间（Acquire Time, $T_{\text{acq}}$）**为：从目标亮起到光标**最后一次进入目标框并开始连续保持满 $T_{\text{hold}}$（如 $500\text{ ms}$）的那一瞬间**所消耗的时间（即 $T_{\text{acq}} = T_{\text{total}} - T_{\text{hold}}$，扣除强制静态等待的常数 $T_{\text{hold}}$，但**完整保留此前所有冲出目标再折返修正的拨入耗时 Dial-In Time**！）：

$$\text{Throughput} = \frac{\text{ID}}{T_{\text{acq}}} \quad [\text{bits/s}]$$

> **工程防作弊规范**：为什么在线临床评测（如 Gilja et al., 2012；Pandarinath et al., 2017 *eLife*）**严禁做“零保持时间（Zero Hold-Time，一擦边就算成功）”任务**？因为如果一擦边就算赢，只要把解码器增益调大 5 倍，让光标像疯狗一样以 $100\text{ cm/s}$ 横扫过靶心，虽然根本停不住，却能刷出虚假的超高获取速度！强制要求 **$500\text{ ms}$ 连续框内悬停（Hold Time）**（或神经点击 Click 选择），才是检验闭环运动解码器真正临床可用性的试金石！

> 💡 **求职项目灵感火花（Portfolio Spark）**：  
> 做一个 **「M1-Beamformer 交互可视化小组件」**：在网页圆盘上放置 64 个代表神经元的彩色箭头（允许面试官用鼠标拖拽把 80% 的神经元强行挤到右上角模拟微电极局部采样偏置），下方同步并排渲染两个虚拟光标去追逐圆周上的 8 个靶点——左屏运行 **Naive PVA**（肉眼可见水平运动严重往上歪斜，实时画出椭圆畸变的 $2S_{\text{PD}}$ 特征轴），右屏运行 **$L_2$-OLE**（通过实时展示 $(R^\top R + \lambda I)^{-1}$ 如何给左下角仅存的几个神经元放大 4 倍权重，完美走成正八边形星芒轨迹）！短短 30 秒交互演示，比背诵十页公式更能展现你对神经群体线性代数的透彻掌控。

---

## 六、Day 1 核心小结与课后练习指引

- **今日核心公式与结论**：
  1. M1 神经元方向余弦调谐等价于速度内积线性编码 $r_i(\mathbf{v}) = b_{0,i} + \mathbf{m}_i^\top \mathbf{v}$，参数标定本质是三元普通线性回归。
  2. 朴素 PVA 的条件期望为 $\left(\frac{d}{N}\sum \mathbf{u}_i\mathbf{u}_i^\top\right)\mathbf{v}$；一旦微电极采样导致偏好方向非均匀，PVA 将产生朝向密集主轴的系统性角度偏折。
  3. 最优线性估计器（OLE）$W_{\text{OLE}} = (\tilde{R}^\top \tilde{R} + \lambda I)^{-1}\tilde{R}^\top V$ 同时逆转了非均匀 PD 几何畸变并白化了跨通道神经噪声相关性。
  4. 连续运动控制以 **Fitts's Law $\text{ID}$ 与 Throughput $[\text{bits/s}]$** 为核心通用指标，务必区分中心距离式与边缘净距离式（Gilja 2012 口径），且必须配合强制悬停保持时间（Hold Time）测试急停能力。

- **今日课后任务**（请前往 [Week08_Daily_Exercises.md](../exercises/Week08_Daily_Exercises.md) 完成 **Day 1 习题组 Q1.1 – Q1.3**）：
  - **Q1.1**：严格推导各向异性散度矩阵 $\operatorname{diag}(\sigma_1, \sigma_2)$ 下 PVA 最大角度偏折极值公式 $\tan\Delta\theta_{\max} = \frac{|\sigma_1 - \sigma_2|}{2\sqrt{\sigma_1\sigma_2}}$ 并计算具体数值。
  - **Q1.2**：证明当两个神经元具有完全正相关的共享背景噪声时，OLE 为何甚至会给一个“完全不调谐（$\mathbf{m}_2 = \mathbf{0}$）的纯噪声参考神经元”赋予非零负权重（共模噪声对消器原理！）。
  - **Q1.3**：对比核算不同靶距、靶宽与悬停时间下的 Fitts ID（两种口径）与有效比特率。
