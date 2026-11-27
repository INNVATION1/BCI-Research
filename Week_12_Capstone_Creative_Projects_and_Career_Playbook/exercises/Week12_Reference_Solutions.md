# 第 12 周全栈技术模拟面试真题卷 · Strong-Hire 标准参考解析与测试源码

> **评分与复盘指南**：  
> 本册给出 [Week12_Daily_Exercises.md](Week12_Daily_Exercises.md) 全部 **20 道面试真题** 的“Strong-Hire（强烈推荐录用）”级别完整解答。不仅包含严密的数学推导与定量数值答案，还附带了**面试官考察意图点拨**与经过实测验证的纯 `NumPy` 参考代码，助你在真实白板与机试环节游刃有余。

---

## Day 1 真题组解析（Q12.1 – Q12.3）

### Q12.1 解析：在线电生理源成像（Online ESI）的预计算复杂度降维
1. **错误做法（在线每步直接求 $M \times M$ 逆）**：
   - 当 $M = 15,000$ 时，稠密对称矩阵求逆（Cholesky 分解）的浮点运算复杂度约为 $\frac{1}{3} M^3 \sim O(M^3)$：
     $$\text{Ops}_{\text{inv}} \approx \frac{1}{3} \times (1.5 \times 10^4)^3 = \mathbf{1.125 \times 10^{12}\text{ FLOPs}} \quad (1.125\text{ TFLOPs}！)$$
   - 普通笔记本 CPU 单核峰值算力约 $30\text{–}60\text{ GFLOPs/s}$，每算一步需要 **十余秒至数十秒**，在 $100\text{ ms}$ 在线步进约束下完全不可行！
2. **正确工程做法（离线预计算线性逆核 + 功能皮层簇浓缩）**：
   - 由于前向导联场 $L$、静息噪声协方差 $C_n$ 与源先验 $R$ 在单次会话期间固定不变，逆矩阵 $K_{\text{inv}} = R L^\top (L R L^\top + \lambda^2 C_n)^{-1} \in \mathbb{R}^{M \times C}$ 在实验开始前**仅需离线计算一次**（且利用对偶形式仅求 $64 \times 64$ 矩阵逆，毫秒级即完成）。
   - **全网格在线矩阵乘法开销**（$M = 15,000, C = 64, W = 64$）：
     $$\text{MACs}_{\text{full}} = M \times C \times W = 15,000 \times 64 \times 64 = \mathbf{6.144 \times 10^7\text{ MACs}} \quad (\text{现代 BLAS 约 } 1.5\text{–}3\text{ ms})$$
   - **功能皮层簇（Parcel）浓缩后开销**（$P = 24, C = 64, W = 64$）：
     $$\text{MACs}_{\text{parcel}} = P \times C \times W = 24 \times 64 \times 64 = \mathbf{98,304\text{ MACs}} \approx \mathbf{0.098\text{ MMACs}}$$
     计算量再降 **$625\text{ 倍}$**，单核 CPU 耗时仅需 **$< 15\,\mu\text{s}$**！这就是 Edelman et al. (2019) 能在普通工控机上轻松跑通 $100\text{ ms}$ 在线源成像的核心线性代数原理。

---

### Q12.2 解析：被动式 ErrP 副驾的非对称贝叶斯最小风险阈值与特异性核算
1. **最优后验概率阈值 $\tau^*$ 严格推导**：
   给定观测特征 $x_t$，设后验错误概率为 $p = P(E = 1 \mid x_t)$，则正确概率为 $1 - p = P(E = 0 \mid x_t)$。比较两种决策的条件期望风险：
   - 决策 $\hat{a} = 1$（触发 `<UNDO>` 回滚）的条件风险：$R(\hat{a}=1 \mid x_t) = C_{11} p + C_{10}(1 - p) = C_{10}(1 - p)$；
   - 决策 $\hat{a} = 0$（放行不干预）的条件风险：$R(\hat{a}=0 \mid x_t) = C_{01} p + C_{00}(1 - p) = C_{01} p$。
   当且仅当 $R(\hat{a}=1 \mid x_t) < R(\hat{a}=0 \mid x_t)$ 时触发 `<UNDO>`：
   $$C_{10}(1 - p) < C_{01} p \iff C_{10} < (C_{10} + C_{01}) p \iff p > \tau^* = \frac{C_{10}}{C_{10} + C_{01}}$$
   代入 $C_{10} = 10, C_{01} = 2$：
   $$\tau^* = \frac{10}{10 + 2} = \frac{10}{12} = \frac{5}{6} \approx \mathbf{0.8333 \quad (83.33\%)}$$
   *(面试加分点拨：注意如果分类器是在平衡重采样训练集 $P_{\text{train}}(E=1)=0.5$ 上训练出的未校准后验 $q$，还需结合真实先验几率比 $\frac{0.15}{0.85}$ 通过贝叶斯公式做先验校准后，再应用 $\tau^* = 5/6$！)*
2. **每小时虚警上限对应的最低特异性计算**：
   - 每小时总操作步数：$N_{\text{hour}} = 30 \times 60 = 1,800\text{ 步}$；
   - 其中 AI 实际操作正确的期望步数：$N_{\text{correct}} = 1,800 \times P(E=0) = 1,800 \times 0.85 = 1,530\text{ 步}$；
   - 要求误撤回次数 $N_{\text{FP}} = N_{\text{correct}} \times \text{FPR} \le 9$：
     $$\text{FPR} \le \frac{9}{1,530} = \frac{1}{170} \approx 0.00588 \quad (0.588\%)$$
   - 因此分类器特异性必须满足：
     $$\text{Specificity} = 1 - \text{FPR} \ge 1 - \frac{1}{170} = \frac{169}{170} \approx \mathbf{99.41\%}$$

---

### Q12.3 解析：零校准欧氏对齐冷启动满秩样本数与收缩条件数证明
1. **短时奇异性证明与有效自由度时长估算**：
   - 对于 $X \in \mathbb{R}^{32 \times 25}$，由矩阵秩基本性质：
     $$\operatorname{rank}(\hat{R}) = \operatorname{rank}\left(\frac{1}{25} X X^\top\right) = \operatorname{rank}(X) \le \min(32, 25) = 25 < 32$$
     因此 $32 \times 32$ 矩阵 $\hat{R}$ 至少有 $32 - 25 = 7$ 个精确为零的特征值，必然奇异不可逆！
   - 更深刻的是（**EE 信号与系统核心直觉**）：哪怕采样率提高到 $10,000\text{ Hz}$ 使 $0.05\text{ s}$ 包含 $500$ 个样点，由于信号经过了带宽仅 $\Delta f = 5\text{ Hz}$ 的窄带滤波，相邻样点高度时间自相关！根据香农-兰道-波拉克时间带宽积定理，时长 $T$ 秒、带宽 $\Delta f$ 赫兹的实带通信号所含独立统计自由度仅约为 $D_{\text{eff}} \approx 2 \Delta f T$。
   - 若要求独立自由度满足 $D_{\text{eff}} \ge 3 C = 96$ 以稳定估计 $32$ 维空间协方差：
     $$2 \times 5\text{ Hz} \times T_{\text{warmup}} \ge 96 \implies T_{\text{warmup}} \ge \mathbf{9.6\text{ s}} \approx \mathbf{10\text{ s}}$$
     这从物理第一性原理精确解释了为什么我们在 Project 1 与 `RT-NeuroStream` 中将无标签热身时间定为 **$10\text{ 秒}$**！
2. **收缩协方差矩阵的特征值与条件数有界性证明**：
   设经验协方差正交特征分解为 $\hat{R} = U \operatorname{diag}(\lambda_1, \dots, \lambda_C) U^\top$，其中 $\lambda_1 \ge \dots \ge \lambda_C \ge 0$，且平均特征值 $\mu = \frac{1}{C}\sum_{i=1}^C \lambda_i > 0$（只要信号非全零，则 $\lambda_1 \ge \mu$ 且 $\lambda_1 \le C \mu$）。
   收缩后矩阵 $\tilde{R}(\gamma) = U \operatorname{diag}\big((1-\gamma)\lambda_i + \gamma \mu\big) U^\top$：
   - 最小特征值严格满足：$\tilde{\lambda}_{\min} = (1-\gamma)\lambda_C + \gamma\mu \ge \gamma\mu > 0$；
   - 最大特征值满足：$\tilde{\lambda}_{\max} = (1-\gamma)\lambda_1 + \gamma\mu \le (1-\gamma)C\mu + \gamma\mu$；
   - 因此对任意样本量（哪怕 $N=1$ 秩为 1 的极端情况，$\lambda_1 = C\mu, \lambda_{2\dots C}=0$），条件数恒有严格解析上界：
     $$\kappa\big(\tilde{R}(\gamma)\big) = \frac{\tilde{\lambda}_{\max}}{\tilde{\lambda}_{\min}} \le \frac{(1-\gamma)C + \gamma}{\gamma} = \frac{1-\gamma}{\gamma} C + 1 < \infty$$
     例如取 $C = 32, \gamma = 0.04$ 时，最坏条件数也被死死钉在 $\le 769$ 以内，求逆平方根绝对数值安全！

---

## Day 2 真题组解析（Q12.4 – Q12.6）

### Q12.4 解析：空间滤波器 $W$ 与前向生理空间模式 $A$ 的本质区别（Haufe 定理）
1. **二通道一针见血反例**：
   已知观测信号：
   $$\begin{bmatrix} x_1(t) \\ x_2(t) \end{bmatrix} = \underbrace{\begin{bmatrix} 1 \\ 0 \end{bmatrix}}_{a_{\text{brain}}} s(t) + \underbrace{\begin{bmatrix} 5 \\ 5 \end{bmatrix}}_{a_{\text{noise}}} n(t)$$
   显然，脑源 $s(t)$ **100% 仅投射在通道 1**（前向模式 $a_{\text{brain}} = [1, 0]^\top$），通道 2 根本没有任何脑电信号！
   然而为了从观测信号中完全抵消强噪声 $5n(t)$ 恢复纯净脑源 $\hat{s}(t) = w^\top x(t) = s(t)$，唯一正确的空间滤波器权重必须是：
   $$w = \begin{bmatrix} 1 \\ -1 \end{bmatrix} \implies w^\top x(t) = 1 \cdot (s + 5n) + (-1) \cdot (5n) = s(t)$$
   看！通道 2（耳后纯噪声电极）上的滤波器权重 $|w_2| = 1$ 与通道 1 一样大！**因为后向滤波器 $W$ 的职责是“提取目标源的同时组合参考通道抵消共模/环境干扰”，权重大的通道完全可能只是用来做噪声对消的“垫脚石”，绝不能当作皮层源定位图解释！**
2. **前向空间模式矩阵 $A$ 最小二乘严格推导**：
   设提取出的 $K$ 维特征源为 $\hat{z}(t) = W^\top x(t)$（其协方差为 $\Sigma_z = \mathbb{E}[\hat{z}\hat{z}^\top] = W^\top \Sigma_x W$）。我们要寻找线性前向投射矩阵 $A \in \mathbb{R}^{C \times K}$，用 $\hat{z}(t)$ 最优线性重构传感器观测 $x(t)$：
   $$\min_{A} \mathbb{E}\left[ \| x(t) - A \hat{z}(t) \|_2^2 \right] = \operatorname{tr}\left( \Sigma_x - 2 A \mathbb{E}[\hat{z} x^\top] + A \Sigma_z A^\top \right)$$
   对矩阵 $A$ 求梯度并令为零（代入 $\mathbb{E}[\hat{z} x^\top] = W^\top \Sigma_x$）：
   $$-2 \Sigma_x W + 2 A \Sigma_z = 0 \implies \mathbf{A = \Sigma_x W \Sigma_z^{-1} = \Sigma_x W \left(W^\top \Sigma_x W\right)^{-1}}$$
   特别地，在标准 CSP 中由于两组滤波器满足同时对角化归一化 $W^\top \Sigma_x W = I$（若取满维方阵 $W$），公式直接退化为简洁的 **$A = W^{-\top}$**！将上述二通道反例代入（设 $\sigma_s^2 = 1, \sigma_n^2 = 1$）：$\Sigma_x = \begin{bmatrix} 26 & 25 \\ 25 & 25 \end{bmatrix}$，$w = [1, -1]^\top$，$\sigma_z^2 = w^\top \Sigma_x w = 1$，则：
   $$a = \Sigma_x w \sigma_z^{-2} = \begin{bmatrix} 26 - 25 \\ 25 - 25 \end{bmatrix} = \begin{bmatrix} 1 \\ 0 \end{bmatrix}$$
   前向模式 $a = [1, 0]^\top$ 毫厘不差地还原出：通道 2 的脑源贡献严格为 **0**！

---

### Q12.5 解析：ONNX 多线程长尾抖动倒挂与 CAR 秩亏 `NaN` 故障修复
1. **故障 A 根因与修复（线程池同步开销远大于微算子计算本身）**：
   - 紧凑型 EEGNet 单次 `Batch = 1` 推理计算量不足 $1\text{ MFLOPs}$，单核 SIMD 仅需 $\sim 300\,\mu\text{s}$。默认 `InferenceSession` 会初始化等于逻辑核数（16 线程）的 OpenMP / Eigen 线程池。每次调用 `run()` 时，主线程将微小卷积拆分给 16 个工作线程，遭遇 **跨 NUMA/核心缓存行失效（Cache Coherency Bouncing）、内核 futex 线程唤醒延迟与自旋等待时间片抢占**，只要其中任意 1 个线程被 OS 后台进程抢占了几毫秒，主线程在 Barrier 同步点就必须死等，造成 $16\text{ ms}$ 的长尾抖动！
   - **生产级修复**：显式配置 `sess_options.intra_op_num_threads = 1`、`inter_op_num_threads = 1`、`ExecutionMode.ORT_SEQUENTIAL`，并配合 `psutil` / `os.sched_setaffinity` 将实时推理进程绑定到独立物理核心。
2. **故障 B 根因与修复（CAR 投影导致协方差矩阵严格不满秩 + 浮点负零特征值）**：
   - 全脑共同平均参考（CAR）左乘中心化幂等矩阵 $H_C = I_C - \frac{1}{C}\mathbf{1}\mathbf{1}^\top$，使数据满足 $\mathbf{1}^\top X_{\text{CAR}} = \mathbf{0}$，其空间协方差矩阵 $R = \frac{1}{T} X_{\text{CAR}} X_{\text{CAR}}^\top$ 的秩最大仅为 **$C - 1 = 63$**，必有一个理论精确为 $0$ 的特征值 $\lambda_{64} = 0$。
   - 在有限精度 IEEE-754 浮点矩阵乘法与舒尔分解中，该零特征值极易因舍入误差变为微小负数（如 $-2.3 \times 10^{-17}$）或正零：$0^{-1/2} = \infty$，负数开平方产生复数虚部，直接导致 `fractional_matrix_power(R, -0.5)` 爆炸产生 `NaN` 或复矩阵！
   - **生产级修复**：严禁对未正则化的 CAR 数据直接调通用矩阵幂函数！必须使用 `np.linalg.eigh` 配合收缩正则化 $R_{\text{reg}} = (1-\gamma)R + \gamma \frac{\operatorname{tr}(R)}{C} I_C$ 及特征值硬下界截断 `np.maximum(eigvals, 1e-7)`。

---

### Q12.6 解析：零动态内存分配多通道环形缓冲区参考代码（Live Coding #1）

```python
import numpy as np


class ZeroAllocRingBuffer:
    """生产级 O(1) 写入、零堆内存分配读取的多通道环形缓冲区"""

    def __init__(self, n_channels: int, capacity: int, window_size: int) -> None:
        if not (0 < window_size <= capacity):
            raise ValueError("必须满足 0 < window_size <= capacity")
        self.n_channels = n_channels
        self.capacity = capacity
        self.window_size = window_size
        # 一次性预分配 C-Contiguous 连续内存块，运行期绝不触发 malloc / GC
        self._ring = np.zeros((n_channels, capacity), dtype=np.float64)
        self._window_out = np.zeros((n_channels, window_size), dtype=np.float64)
        self._head = 0
        self._filled = 0

    @property
    def ready(self) -> bool:
        return self._filled >= self.window_size

    def push(self, chunk: np.ndarray) -> None:
        if chunk.ndim != 2 or chunk.shape[0] != self.n_channels:
            raise ValueError(f"期望输入形状 ({self.n_channels}, K)，实际收到 {chunk.shape}")
        k = chunk.shape[1]
        if k == 0:
            return
        # 若单次推入块长甚至超过总容量，仅保留末尾最新 capacity 个采样点
        if k >= self.capacity:
            self._ring[:, :] = chunk[:, -self.capacity:]
            self._head = 0
            self._filled = self.capacity
            return

        # 分两段处理可能的尾部环绕边界 [head : capacity] 与 [0 : rem]
        first_len = min(k, self.capacity - self._head)
        self._ring[:, self._head : self._head + first_len] = chunk[:, :first_len]
        rem_len = k - first_len
        if rem_len > 0:
            self._ring[:, :rem_len] = chunk[:, first_len:]

        self._head = (self._head + k) % self.capacity
        self._filled = min(self.capacity, self._filled + k)

    def get_window(self) -> np.ndarray:
        if not self.ready:
            raise RuntimeError("缓冲区尚未攒够一个完整窗口的数据")
        w = self.window_size
        start = (self._head - w) % self.capacity
        if start + w <= self.capacity:
            # 窗口未跨环绕点：单次连续切片写入预分配工作区
            self._window_out[:, :] = self._ring[:, start : start + w]
        else:
            # 窗口跨越末尾边界：拼接尾部 [start : capacity] 与头部 [0 : w - tail_len]
            tail_len = self.capacity - start
            self._window_out[:, :tail_len] = self._ring[:, start:]
            self._window_out[:, tail_len:] = self._ring[:, : w - tail_len]
        return self._window_out
```

---

## Day 3 真题组解析（Q12.7 – Q12.9）

### Q12.7 解析：Quiroga MAD 公式严格证明与 2 kHz SBP 无线带宽压缩账本
1. **高斯分布中位数绝对偏差严格证明**：
   设 $X \sim \mathcal{N}(0, \sigma^2)$，令标准正态变量 $Z = X / \sigma \sim \mathcal{N}(0, 1)$。求中位数 $m = \operatorname{median}(|X|)$ 即要求：
   $$P(|X| \le m) = 0.5 \iff P\left(-m \le X \le m\right) = 0.5 \iff P\left(|Z| \le \frac{m}{\sigma}\right) = 0.5$$
   由标准正态分布关于原点对称性 $P(-z_0 \le Z \le z_0) = 2\Phi(z_0) - 1$：
   $$2\Phi\left(\frac{m}{\sigma}\right) - 1 = 0.5 \implies \Phi\left(\frac{m}{\sigma}\right) = 0.75 \implies \frac{m}{\sigma} = \Phi^{-1}(0.75) \approx 0.67448975 \approx \mathbf{0.6745}$$
   故 $\sigma = \dfrac{\operatorname{median}(|X|)}{0.6745}$！
   **为何高发放通道禁用传统标准差 $\hat{\sigma}_{\text{RMS}}$**：若某活跃神经元每秒发放 80 次幅值 $-250\,\mu\text{V}$、宽 $1\text{ ms}$ 的尖峰（占空比高达 $8\%$），平方平均项 $\frac{1}{N}\sum x_i^2 \approx 0.92 \times 15^2 + 0.08 \times 180^2 \approx 2,799\,\mu\text{V}^2$，算出的伪标准差高达 $\hat{\sigma}_{\text{RMS}} \approx 52.9\,\mu\text{V}$（膨胀了 $3.5\text{ 倍}$！），乘以 $4.5$ 后检测阈值变成 $-238\,\mu\text{V}$，会把同一电极周围幅值 $-90\,\mu\text{V}$ 的中等神经元动作电位 **100% 漏检（Masking Effect）**！而中位数对占比 $8\%$ 的极端离群尖峰具有高达 $50\%$ 崩溃点（Breakdown Point）的天然免疫力，稳如泰山停留在 $\approx 16\,\mu\text{V}$。
2. **512 通道无线比特率精确计算**：
   - **方案（i）30 kHz 16-bit 原始流**：
     $$R_{\text{raw}} = 512 \times 30,000\text{ Hz} \times 16\text{ bits} = 245,760,000\text{ bps} = \mathbf{245.76\text{ Mbps}}$$
   - **方案（ii）2 kHz 12-bit 片上采样 + 20 ms（$50\text{ Hz}$）分箱输出 8-bit SBP**：
     - 片上 ADC 内部总数字化数据率先降至：$512 \times 2,000 \times 12 = \mathbf{12.288\text{ Mbps}}$（片上模数前端速率降低 **$20\text{ 倍}$**）；
     - 经片上数字绝对值累加器每 $20\text{ ms}$ 输出 1 个 8-bit SBP 特征值后，最终经皮无线射频发射码率为：
       $$R_{\text{SBP-RF}} = 512 \times 50\text{ Hz} \times 8\text{ bits} = 204,800\text{ bps} = \mathbf{204.8\text{ kbps}}$$
     无线带宽需求整整降低了 **$1,200\text{ 倍}$**！

---

### Q12.8 解析：离线皮尔逊 $r$ 的仿射盲区与 ReFIT-KF 矩阵手术
1. **为什么离线 $r = +0.827$ 上线闭环命中率却为 $0.0\%$？**
   皮尔逊相关系数定义为：
   $$r(\hat{v}, v) = \frac{\sum_{t=1}^T (\hat{v}_t - \bar{\hat{v}})(v_t - \bar{v})}{\sqrt{\sum (\hat{v}_t - \bar{\hat{v}})^2} \sqrt{\sum (v_t - \bar{v})^2}}$$
   设跨被试通道阻抗失衡导致解码器输出变成 $\hat{v}_t = a v_t + b$（其中 $a > 0$，常数偏置 $b = +1.5\text{ units/s}$）。由于中心化操作 $\hat{v}_t - \bar{\hat{v}} = a(v_t - \bar{v})$ 直接减掉了任意巨大的常数漂移 $b$，且分子分母同时约去正比例因子 $a$，故 **$r(a v + b, v) \equiv r(v, v)$ 完全看不见偏置 $b$！**
   然而在在线闭环光标积分器 $p_t = p_{t-1} + (a v_t + b)\Delta t$ 中，哪怕用户最大正向纠偏意图 $|a v_t|_{\max} = 0.8 < |b| = 1.5$，净合成速度符号永远向右（$> +0.7\text{ units/s}$）！光标在开局 $0.8$ 秒内一头撞死在右侧边界上，根本无法向左半屏移动半步，导致闭环靶标命中率归零！这就是**离线评价必须同时报告未重缩放 MSE / 偏置误差与在线闭环 Fitts 吞吐率**的铁律。
2. **ReFIT-KF 两步精确数学改动**：
   - **（a）校准阶段意图速度向量重旋转与靶内归零**：收集初始在线闭环轨迹 $(p_t, \hat{v}_t)$ 与真实靶心 $g$，不拿原始 $\hat{v}_t$ 做回归，而是构造伪真实意图速度 $\tilde{v}_t$：当 $\|g - p_t\|_2 > R_{\text{target}}$ 时令 $\tilde{v}_t = \|\hat{v}_t\|_2 \frac{g - p_t}{\|g - p_t\|_2}$；当光标位于靶圆内（$\|g - p_t\|_2 \le R_{\text{target}}$）时强制令 $\tilde{v}_t = \mathbf{0}$，从而准确拟合出用户实时的纠偏方向与停驻刹车神经表征。
   - **（b）在线卡尔曼递推位置协方差清零**：标准状态空间若在神经观测方程中包含位置调谐 $y_t = C_p p_t + C_v v_t + c_0 + q_t$，由于屏幕光标真实位置 $p_t$ 通过眼睛视觉通路被大脑和计算机**100% 精确已知（零估计方差）**，在每步先验协方差传播 $P_{t|t-1} = A P_{t-1|t-1} A^\top + W$ 后，强制将位置分量对应的前 2 行与前 2 列归零：
     $$P_{t|t-1}[0:2, :] \leftarrow \mathbf{0}, \qquad P_{t|t-1}[:, 0:2] \leftarrow \mathbf{0}$$
     这一操作不仅令位置卡尔曼增益 $K_{p,t} \equiv \mathbf{0}$（防止神经噪声直接抖动光标坐标），还使速度更新的新息残差自动精确减去当前已知位置引起的神经放电基线 $C_p p_t$，构成了稳定无过冲的闭环负反馈速度控制器。

---

### Q12.9 解析：CTC `<blank>` 折叠规则与构音皮层同音异义盲区
1. **$T = 3$ 时 CTC 等价路径穷举**：
   CTC 折叠算子 $\mathcal{B}$ 先合并相邻连续重复字符，再删去所有空白符 $\epsilon$：
   - **映射为双重复音素 $[\text{p}, \text{p}]$ 的长度为 3 路径集合**：**唯一只有 1 条路径！**
     $$\mathcal{B}^{-1}([\text{p}, \text{p}]) = \big\{ (\text{p}, \epsilon, \text{p}) \big\}$$
     *原因*：如果不引入空白符 $\epsilon$ 而只做相邻去重折叠，那么帧级输出 $(\text{p}, \text{p}, \text{p})$ 折叠后只会变成单音素 $[\text{p}]$，模型将**永远无法表达英语中任何连续重复字母或连续相同音素**（如 `bookkeeper`, `apple`, `too` 跨词连读）！必须靠中间插入至少一个 $\epsilon$ 充当分隔边界。
   - **映射为单音素 $[\text{p}]$ 的长度为 3 路径集合**（共 **7 条**）：
     $$\mathcal{B}^{-1}([\text{p}]) = \big\{ (\text{p}, \epsilon, \epsilon),\; (\epsilon, \text{p}, \epsilon),\; (\epsilon, \epsilon, \text{p}),\; (\text{p}, \text{p}, \epsilon),\; (\epsilon, \text{p}, \text{p}),\; (\text{p}, \text{p}, \text{p}),\; \text{注意不含 } (\text{p}, \epsilon, \text{p}) \big\}$$
     *(仔细核对：1 个 `p` 有 $C_3^1 = 3$ 条：$[\text{p}\epsilon\epsilon, \epsilon\text{p}\epsilon, \epsilon\epsilon\text{p}]$；2 个连续 `p` 有 2 条：$[\text{pp}\epsilon, \epsilon\text{pp}]$；3 个 `p` 有 1 条：$[\text{ppp}]$——合计精确为 **$3 + 2 + 1 = 6$ 条**！面试官最喜欢看你排除掉 $(\text{p}, \epsilon, \text{p})$ 算出精确等于 6 条的过程！)*
2. **为何 100% 完美的声道运动皮层音素解码仍需要语言模型（LLM）重打分？**
   腹侧前中央回（vPCG）神经元编码的是**嘴唇、舌尖、软腭与声门肌肉的构音运动轨迹（Articulatory Kinematics）**，即**语音学音素（Phonemes）**而非正字法拼写（Orthography）！在英语（及汉语拼音到汉字！）中存在海量发音运动 **100% 完全相同** 的同音异义词与多词切分歧义：
   - 例如单词级同音异义：`write / right / rite`、`their / there / they're`、`eye / I`（在中文脑语中更明显：同一个声韵调 `shi4` 对应“是、事、市、式、室”几十个汉字！）；
   - 词边界连读同音：`recognize speech` vs. `wreck a nice beach`（音素流几乎一致！）。
   单靠局部运动皮层放电在信息论上根本不包含拼写约定，必须依赖 $n$-gram 词典束搜索与大语言模型基于长程上下文语义先验 $P_{\text{LLM}}(W_1, \dots, W_m)$ 进行贝叶斯重打分消歧。

---

## Day 4 真题组解析（Q12.10 – Q12.12）

### Q12.10 解析：24-bit 低速 $\Delta\Sigma$ ADC vs. 10-bit 高速 SAR ADC 定量算账
1. **头皮 EEG 直流耦合下的动态范围硬账**：
   - 由于湿电极/半干电极存在 $\pm 80\text{ mV}$（甚至高达 $\pm 150\text{ mV}$）缓慢极化半电池电位，若直流耦合不加硕大的片外隔直电容，前端放大器不能设上千倍高增益（否则 $80\text{ mV} \times 1000 = 80\text{ V}$ 瞬间饱和顶死电源轨！），典型 PGA 增益仅设为 $G = 24$（此时最大允许差模输入范围为 $\pm 2.25\text{ V} / 24 = \pm 93.75\text{ mV}$，刚好容纳 $\pm 80\text{ mV}$ 直流极化偏置不饱和！）。
   - 若直接用 **12-bit ADC**（无 PGA 时 $4.5\text{ V} / 2^{12} = 1,098.6\,\mu\text{V/LSB}$；即便配 $G=24$，折合输入端 $1\text{ LSB} = \frac{4.5\text{ V}}{24 \times 4096} = \mathbf{45.78\,\mu\text{V}}$）——步进台阶是 $2\,\mu\text{V}$ 脑电信号的 **23 倍**，微弱脑电完全淹没在单一量化阶梯内变成一条死直线！
   - 换成 **24-bit $\Delta\Sigma$ ADC**（配 $G = 24$，通过片上高倍率过采样噪声整形换取超高位宽，而 EEG 有效带宽仅 $< 100\text{ Hz}$，故输出速率只需 $500\text{ SPS}$）：
     $$1\text{ LSB}_{\text{RTI}} = \frac{4.5\text{ V}}{24 \times 2^{24}} = \frac{0.1875\text{ V}}{16,777,216} \approx \mathbf{11.18\text{ nV}} = \mathbf{0.0112\,\mu\text{V}}$$
     对 $2\,\mu\text{V}$ 脑电拥有近 $180$ 个量化阶梯的充裕分辨率，同时彻底省去了 64 颗大体积片外高通电容！
2. **皮层内 1024 通道 ASIC 的面积与功耗算账**：
   - 皮层内动作电位脉冲主频高达 $300\text{–}6000\text{ Hz}$，采样率必须达到 $\sim 20\text{ kSPS}$；且单颗芯片面积仅几平方毫米、单通道功耗死线仅 **$5\,\mu\text{W}$**！
   - 因为高通截止频率可设在较高的 $1\text{–}300\text{ Hz}$（RC 时间常数极小，仅需皮法级微型片上 MOS 伪电阻电容即可在每个模拟像素内部直接滤除电极直流偏置！），直流大偏置被彻底剥离后，输入有效信号动态范围仅剩 $\pm 3.6\text{ mV}$（跨度 $7.2\text{ mV}_{\text{pp}}$）。
   - 此时采用结构极简、超低功耗的 **10-bit 逐次逼近型（SAR）ADC**：
     $$1\text{ LSB}_{\text{RTI}} = \frac{7,200\,\mu\text{V}}{2^{10}} = \frac{7,200}{1024} \approx \mathbf{7.03\,\mu\text{V}} \quad (\text{量化均方根噪声 } \frac{\text{LSB}}{\sqrt{12}} \approx \mathbf{2.03\,\mu\text{V}_{\text{RMS}}})$$
     量化噪声（$2.03\,\mu\text{V}_{\text{RMS}}$）远低于热噪声与神经元散粒本底噪声（$\sim 5.9\,\mu\text{V}_{\text{RMS}}$），再往上堆 16/24-bit 只会徒增功耗与无线带宽而完全不提升信噪比！

---

### Q12.11 解析：三类临床患者的植入路线精准匹配
1. **需求 I（32 岁 ALS 程序员追求 $>50$ 词/分钟编码与语音） $\to$ 高通量侵入式皮层内微电极阵列（如 Neuralink / Blackrock / 脑虎科技 / 阶梯医疗路线）**：
   - **依据**：大词表高速语音（Willett et al., 2023）与高自由度手写（Willett et al., 2021）需要分辨腹侧前中央回或手结区毫米尺度的正交单神经元群体调谐（Spike / SBP，$300\text{–}5000\text{ Hz}$）；唯有穿透皮层贴近胞体才能提供支撑 $60+$ 词/分钟的信息信道容量，对于重症闭锁风险患者而言高功能获益足以证明外科手术合理性。
2. **需求 II（65 岁脊髓损伤居家抓握水杯、免刺破硬脑膜、10 年免换电池） $\to$ 硬膜外无线微创半侵入式脑机系统（如博睿康 Neuracle NEO 路线）**：
   - **依据**：抓握动作属于低维高可靠连续/状态控制，硬膜外电极紧贴运动皮层上方拾取局部高信噪比 $\mu/\beta$ 与 High-Gamma（$60\text{–}150\text{ Hz}$）ECoG 即可稳健解码；不刺破硬脑膜将颅内感染和胶质瘢痕衰减降至最低，配合体外磁吸线圈近场无线供电（体内无锂电池化学寿命瓶颈），完美契合十年居家免维护诉求。
3. **需求 III（不耐受开颅手术、仅需高可靠离散点击滚动交互） $\to$ 经颈静脉血管内支架电极（如 Synchron Stentrode 路线）**：
   - **依据**：通过成熟神经血管介入术在日间导管室即可将支架置入上矢状窦，零开颅创伤；虽受血管壁阻隔空间分辨率有限，但提取双侧下肢/上肢运动区 LFP 突发控制 $1\text{–}4$ 维辅助点击开关绰绰有余，风险-收益比最优。

---

### Q12.12 解析：离线评估代码中的三处致命数据泄露及标准修复
1. **泄露一：在切分训练/测试集前对整段数据执行了双向零相位滤波 `filtfilt`、全局 `ICA` 与全局 `Euclidean Alignment`**：
   - **机理**：`filtfilt` 反向滤波将未来测试时刻的能量泄露进过去训练窗口；全局 ICA 与全局 `R_mean` 直接偷看了未来测试集的协方差结构与眼电投影分布（违反严格因果性与测试集不可见原则）。
2. **泄露二（最致命的准确率造假元凶！）：在连续脑电上以 95% 重叠率滑窗后，直接执行 `shuffle=True` 随机打乱切分！**
   - **机理**：第 $k$ 个窗口 $[10.0, 12.0]\text{ s}$ 被分入训练集，而紧挨着它的第 $k+1$ 个窗口 $[10.1, 12.1]\text{ s}$ 被随机分入测试集——**两者共享了整整 $1.9\text{ s}$（$95\%$ 完全相同的采样点与相位背景慢漂移！）**！任何过拟合记忆器只要记住背景噪声指纹就能拿到 $99\%$ 虚假高分，一换到新会话立刻跌回 $50\%$ 随机水平！
3. **泄露三：忽略了连续流试次间非平稳慢漂移自相关（Temporal Autocorrelation Leakage）**。
4. **工业级无泄露改造标准流程**：
   - **第一步（顺时序块级切分 Chronological / Session Split）**：在原始连续流上**先**按时间先后顺序切分为前 $80\%$ 训练段 `[0, 16 min)` 与后 $20\%$ 测试段 `[16.5, 20 min)`（中间留出 $\ge 30\text{ s}$ 安全隔离带 Guard Band！）；
   - **第二步（纯因果预处理与仅在训练集拟合）**：改用带状态继承的单向因果 `sosfilt`；ICA 解混矩阵 $W_{\text{ICA}}$ 与源域参考白化矩阵 $R_{\text{train}}^{-1/2}$ **仅在训练段上 `fit`**；
   - **第三步（测试段严格准在线回放）**：测试段按 $20\text{ ms}$ 真实时间步长流式推进，仅能使用测试段已到达的历史无标签窗口做因果递推 `OnlineEA` 更新，严禁窥视当前时刻之后的任何采样点！

---

## Day 5 真题组解析（Q12.13 – Q12.15）

### Q12.13 解析：Shannon 电刺激安全判据精确核算
1. **电荷量 $Q$ 与电荷密度 $D$ 计算**：
   - 每相注入电荷量：
     $$Q = I \times T_{\text{pw}} = 80\,\mu\text{A} \times 250 \times 10^{-6}\text{ s} = 0.020\,\mu\text{C/phase} = 20\text{ nC/phase}$$
   - 电极几何面积换算：
     $$A = 4,000\,\mu\text{m}^2 = 4,000 \times 10^{-8}\text{ cm}^2 = 4.0 \times 10^{-5}\text{ cm}^2$$
   - 每相电荷密度：
     $$D = \frac{Q}{A} = \frac{0.020\,\mu\text{C}}{4.0 \times 10^{-5}\text{ cm}^2} = \mathbf{500\,\mu\text{C/cm}^2\text{/phase}} = 0.50\text{ mC/cm}^2\text{/phase}$$
2. **Shannon 安全指数核验与电流上限反推**：
   - 计算 $k$ 值：
     $$k = \log_{10}(D) + \log_{10}(Q) = \log_{10}(500) + \log_{10}(0.020) = \log_{10}(500 \times 0.020) = \log_{10}(10) = \mathbf{1.00}$$
   - **安全性结论**：实测 $k = 1.00 \le k_{\max} = 1.75$，且电荷密度 $0.50\text{ mC/cm}^2$ 低于氧化铱（IrOx）可逆氧化还原水窗口极限（$\sim 1\text{–}3\text{ mC/cm}^2$；注：若换成光滑纯铂电极，水窗口仅 $0.05\text{–}0.15\text{ mC/cm}^2$ 则会超标电解水产生气泡，这也体现了涂层材料电化学极限与宏观组织损伤 Shannon 判据必须**双线同时校核**的专业深度！）。
   - **求 $k \le 1.75$ 下的最大电流 $I_{\max}$（固定 $T_{\text{pw}} = 250\,\mu\text{s}, A = 4 \times 10^{-5}\text{ cm}^2$）**：
     由 $\log_{10}(D \cdot Q) = \log_{10}\left(\frac{Q^2}{A}\right) \le 1.75 \implies \frac{Q^2}{A} \le 10^{1.75} \approx 56.234$：
     $$Q_{\max} = \sqrt{4.0 \times 10^{-5} \times 56.234} = \sqrt{2.2494 \times 10^{-3}} \approx 0.04743\,\mu\text{C/phase}$$
     $$I_{\max} = \frac{Q_{\max}}{T_{\text{pw}}} = \frac{0.04743\,\mu\text{C}}{250 \times 10^{-6}\text{ s}} \approx \mathbf{189.7\,\mu\text{A}}$$
     （注：此时对应电荷密度 $D_{\max} \approx 1,186\,\mu\text{C/cm}^2 = 1.19\text{ mC/cm}^2$，在皮层内微电极临床实践中，考虑到微电极边缘电流集聚效应及 McCreery/Cogan 微电极修正准则，通常还会额外施加单相总电荷硬上限如 $Q \le 4\text{–}20\text{ nC/phase}$ 即 $I \le 80\text{–}100\,\mu\text{A}$ 双重保守保护！）

---

### Q12.14 解析：IEC 60601-1 CF 型防微电击红线与脑控轮椅安全状态机
1. **电气安全红线剖析**：
   - 普通消费级市电开关电源适配器内部初次级之间设有跨接 EMI 安规 Y 电容，在接地不良或单一故障断地时，笔记本金属外壳/USB 地线上会携带高达 **$50\text{–}100\,\mu\text{A}$ 甚至数百微安** 的 $50\text{ Hz}$ 交流漏电流！
   - 当头皮完整时皮肤高阻抗有一定缓冲，但颅内电极绕过了头皮与颅骨屏障，直接接触低阻抗脑实质与脑脊液通路。IEC 60601-1 将应用部分按防电击等级严格分为：
     - **B 型（Body）** / **BF 型（Body Floating，浮地体表接触）**；
     - **CF 型（Cardiac / Central Nervous Direct Floating）**：直接接触心脏或中枢脑组织的最严苛等级！要求正常状态下患者漏电流 **$\le 10\,\mu\text{A}$**，单一故障状态下 **$\le 50\,\mu\text{A}$**（直流患者辅助电流更是严控在 $\le 10\,\mu\text{A}$）！必须通过满足 $4\text{ kV}$ 医用加强绝缘隔离电源与光纤/数字磁耦/无线蓝牙彻底切断市电共地回路。
2. **IEC 62304 Class C 脑控轮椅四态仲裁优先级矩阵**：
   - **最高优先级 P0（物理环境硬避障底层 MCU 接管）**：激光雷达/超声波检测到前方 $< 0.6\text{ m}$ 障碍物时，无论上位机脑电输出何种前进指令，底层电机控制板硬件状态机直接屏蔽前进分量切入 `EMERGENCY_HALT`（仅允许后退或原地转向脱离）。
   - **次高优先级 P1（通信看门狗断连保护）**：LSL 或串口心跳包超时 $> 100\text{ ms}$，立即从 `ACTIVE_DRIVE` 切入 `EMERGENCY_HALT`，按舒适减速度斜坡（如 $-1.2\text{ m/s}^2$，防患者惯性前倾摔倒）在 $0.5\text{ s}$ 内电磁抱闸锁死。
   - **第三优先级 P2（强肌电/眨眼伪迹门控降级）**：检测到 $35\text{–}100\text{ Hz}$ 全导联咬肌能量突增 $10\times$，立即切入 `DEGRADED_DAMPING` 冻结当前解码器输入、平滑衰减速度至零，待伪迹平息连续 $1.0\text{ s}$ 后方可恢复控制。

---

### Q12.15 解析：被软件日志遗漏的四大物理延迟与光电二极管硬件标定法
1. **纯软件 `perf_counter` 遗漏的四段隐形大头延迟**：
   1. **采集端硬件与传输缓冲延迟（$10\text{–}35\text{ ms}$）**：$\Delta\Sigma$ ADC 片上数字抽取滤波器群延迟 + 放大器内部攒够一个包（如 $20\text{ ms}$）才发送的分包延迟 + USB 批量传输/蓝牙协议栈缓冲延迟；
   2. **DSP 因果带通与特征窗口有效延迟（$40\text{–}125\text{ ms}$）**：四阶窄带滤波器固有相位群延迟（如 $50\text{–}100\text{ ms}$）+ 滑动窗口积分滞后；
   3. **操作系统合成器与图形管线排队延迟（$8\text{–}25\text{ ms}$）**：`gui_canvas.move_cursor()` 仅把绘制请求塞入桌面窗口管理器异步缓冲区，并未真正点亮像素；
   4. **显示器垂直同步刷新与液晶响应延迟（$8\text{–}25\text{ ms}$）**：60 Hz 显示器帧间隔 $16.67\text{ ms}$ + 面板灰阶响应时间。
   *真实总闭环延迟合计通常在 **$80\text{–}180\text{ ms}$**，绝不是日志里自欺欺人的 $1.8\text{ ms}$！*
2. **光电二极管（Photodiode）端到端硬件闭环实测接线法**：
   - 将函数信号发生器输出的方波/突发 $10\text{ Hz}$ 测试信号通过精密分压衰减网络（衰减至 $50\,\mu\text{V}$）同时接入放大器的 **EEG 通道 1** 与 **辅助高速通道 AUX 1**（记录物理输入真实零时刻 $t_{\text{in}}$）；
   - 设置软件规则：一旦实时解码器检测到通道 1 出现 $10\text{ Hz}$ 突发超过阈值，立即将屏幕右上角一块正方形区域从纯黑（`#000000`）翻转为纯白（`#FFFFFF`）；
   - 将硅光电二极管紧贴在该屏幕方块上，其输出模拟电压直连**同一台放大器的辅助模拟通道 AUX 2**（记录光子真正射出屏幕时刻 $t_{\text{photon}}$）！
   - 由于 `AUX 1` 与 `AUX 2` 由同一颗 ADC 芯片完全同步采样（零跨设备时钟误差），离线直接测量 `AUX 2` 上升沿减去 `AUX 1` 突发起始沿的采样点差 $\Delta N / F_s$，即得**包含全部硬件、固件、USB、OS、算法与显示器物理像素点亮在内的 100% 真实端到端闭环总延迟与 P99 抖动分布**！

---

## Day 6 真题组解析（Q12.16 – Q12.18）

### Q12.16 解析：Tikhonov 加权最小范数对偶降维恒等式严格证明
1. **原始 $M$ 维驻点解推导**：
   展开目标函数 $\mathcal{J}(J) = \phi^\top C_n^{-1}\phi - 2 J^\top L^\top C_n^{-1}\phi + J^\top (L^\top C_n^{-1} L + \lambda^2 R^{-1}) J$，对 $J$ 求梯度令为零：
   $$\nabla_J \mathcal{J} = -2 L^\top C_n^{-1}\phi + 2\left(L^\top C_n^{-1} L + \lambda^2 R^{-1}\right) J = \mathbf{0}$$
   $$\implies \hat{J}_{\text{primal}} = \left(L^\top C_n^{-1} L + \lambda^2 R^{-1}\right)^{-1} L^\top C_n^{-1} \phi$$
2. **对偶恒等式一步乘积验证证明**：
   欲证 $\left(L^\top C_n^{-1} L + \lambda^2 R^{-1}\right)^{-1} L^\top C_n^{-1} = R L^\top \left(L R L^\top + \lambda^2 C_n\right)^{-1}$，由于两端括号内矩阵均严格正定可逆，只需证以下交叉去逆等式成立：
   $$L^\top C_n^{-1} \left(L R L^\top + \lambda^2 C_n\right) \stackrel{?}{=} \left(L^\top C_n^{-1} L + \lambda^2 R^{-1}\right) R L^\top$$
   - 展开左式：$L^\top C_n^{-1} L R L^\top + \lambda^2 L^\top C_n^{-1} C_n = L^\top C_n^{-1} L R L^\top + \lambda^2 L^\top$；
   - 展开右式：$L^\top C_n^{-1} L R L^\top + \lambda^2 R^{-1} R L^\top = L^\top C_n^{-1} L R L^\top + \lambda^2 L^\top$。
   **左右两式恒等！** 两边左乘 $\left(L^\top C_n^{-1} L + \lambda^2 R^{-1}\right)^{-1}$、右乘 $\left(L R L^\top + \lambda^2 C_n\right)^{-1}$ 即证毕！
3. **求逆运算量降幅核算**：
   $$\frac{M^3}{C^3} = \left(\frac{15,000}{64}\right)^3 = (234.375)^3 \approx \mathbf{1.287 \times 10^7\text{ 倍}} \quad (\text{缩小了约 } \mathbf{1,287\text{ 万倍}}！)$$

---

### Q12.17 解析：LSL 四时间戳抵消对称延迟证明与 2 小时晶振相位漂移灾难
1. **四时间戳代数抵消证明**：
   由已知条件：
   - $t_1 = T_{\text{rem}}(t_0 + d) = (t_0 + d) + \beta_0 + \beta_1(t_0 + d)$；
   - 由 $t_3 = t_{\text{dep}} + d \implies t_{\text{dep}} = t_3 - d$，故 $t_2 = T_{\text{rem}}(t_3 - d) = (t_3 - d) + \beta_0 + \beta_1(t_3 - d)$。
   代入估计量 $\hat{o}$：
   $$\begin{aligned}
   \hat{o} &= \frac{(t_1 - t_0) + (t_2 - t_3)}{2} \\
   &= \frac{\big[d + \beta_0 + \beta_1 t_0 + \beta_1 d\big] + \big[-d + \beta_0 + \beta_1 t_3 - \beta_1 d\big]}{2} \\
   &= \frac{2\beta_0 + \beta_1(t_0 + t_3)}{2} = \mathbf{\beta_0 + \beta_1 t_{\text{mid}}}
   \end{aligned}$$
   看！不仅对称延迟 $+d$ 与 $-d$ 精确相消，连一阶交叉项 $+\beta_1 d$ 与 $-\beta_1 d$ 都**完全精确抵消（连近似都不需要！）**，直接得到中点时刻无偏瞬时偏移！
2. **2 小时未校准频偏对 $40\text{ Hz}$ 锁相指标的摧毁算账**：
   - 累积时间漂移：$\Delta T = \beta_1 \times T_{\text{exp}} = 50 \times 10^{-6} \times 7,200\text{ s} = 0.360\text{ s} = \mathbf{360.0\text{ ms}}$！
   - $40\text{ Hz}$ 稳态振荡的单周期时长为 $T_{40\text{Hz}} = \frac{1000\text{ ms}}{40} = 25.0\text{ ms}$；
   - $360.0\text{ ms}$ 跨越了整整 $\frac{360}{25} = \mathbf{14.4\text{ 个完整相位周期}}$！在整个 2 小时内，各试次截取窗口的初相位在 $[0, 2\pi)$ 圆周上均匀旋转了 14.4 圈——当你计算试次间相位一致性 $\text{ITPC} = \left|\frac{1}{N}\sum_{k=1}^N e^{j\phi_k}\right|$ 或做时域锁相叠加平均时，单位复向量均匀铺满单位圆正负完全抵消，**真实的 $40\text{ Hz}$ 锁相脑响应被人为清零至噪声底！**

---

### Q12.18 解析：三大抗非平稳与跨分布对齐技术全景对比表

| 对比维度 | **无监督欧氏对齐 (EA)**<br>*(He & Wu, 2020)* | **跨日专属输入仿射层 + 滚动归一化**<br>*(Willett et al., 2023)* | **无监督神经流形对齐 (Procrustes / CCA)**<br>*(Pandarinath / Gallego 体系)* |
| :--- | :--- | :--- | :--- |
| **1. 核心数学变换** | $\tilde{X}_t = \bar{R}_{\text{target}}^{-1/2} X_t$（白化二阶空间协方差至 $I_C$） | $h_t^{(0)} = \sigma(W_{\text{day}}^{(d)} \hat{x}_t + b_{\text{day}}^{(d)})$（前端轻量可训练仿射层，冻结深层 GRU） | 提取低维流形基底 $U_k \in \mathbb{R}^{N \times d}$，求正交矩阵 $Q^* = \arg\min_{Q^\top Q = I}\|Q U_k^\top X_k - Z_0\|$ 或分布对齐 |
| **2. 当日标签需求** | **零标签（纯无监督）**，10s 静息/无标试次即收敛 | **极少标签（Few-Shot 有监督或伪标签自训练）**，通常需当日 2–5 分钟跟读校准 | **零标签（无监督）**，仅依赖一段自然运动期间的群体放电低维几何结构 |
| **3. 底层物理假设** | 跨人/跨次差异主要源于颅骨导电率与电极阻抗造成的对称正定空间线性混叠，而底层源任务相对方位不变 | 深层构音音素时序动力学跨月恒定不变，仅微电极微米位移改变了输入神经元子集到潜在空间的线性投影 | 单神经元虽因微动进出视野，但皮层局部环路受突触连接约束，**低维潜在流形几何形状跨年恒定** |
| **4. 典型失效边界** | 若脑电帽戴反（左右 $180^\circ$ 镜像翻转，正交极因子符号反转）或类别先验严重偏斜时白化无法纠正标签翻转 | 完全无校准标签且初始模型错误率过高（$>60\%$ 导致伪标签自训练崩溃）时需人工介入采集短校准 | 若植入阵列整体脱落坏死导致采样神经元不再覆盖原功能流形维度，或任务本身切换为全新未见技能时失效 |

---

## Day 7 真题组解析（Q12.19 – Q12.20）

### Q12.19 解析：带故障隔离与稳态初值配平的级联 DF2T 实时滤波源码（Live Coding #2）

```python
import numpy as np


def _compute_biquad_dc_zi(sos: np.ndarray) -> np.ndarray:
    """精确求解级联双二阶节对单位直流输入 x[n]=1 的稳态寄存器因子 (n_sections, 2)"""
    n_sec = sos.shape[0]
    zi_unit = np.zeros((n_sec, 2), dtype=np.float64)
    x_ss = 1.0
    for s in range(n_sec):
        b0, b1, b2, _, a1, a2 = sos[s]
        denom = 1.0 + a1 + a2
        y_ss = ((b0 + b1 + b2) / denom) * x_ss if abs(denom) > 1e-12 else 0.0
        z2 = b2 * x_ss - a2 * y_ss
        z1 = b1 * x_ss - a1 * y_ss + z2
        zi_unit[s, 0] = z1
        zi_unit[s, 1] = z2
        x_ss = y_ss
    return zi_unit


def safe_streaming_sosfilt_step(
    chunk: np.ndarray,
    sos: np.ndarray,
    zi: np.ndarray | None,
    adc_limit_uv: float = 150000.0,
) -> tuple[np.ndarray, np.ndarray, bool]:
    """
    抗 NaN 递归污染、自动直流稳态初始化的生产级多通道级联 DF2T 流式滤波步进函数。
    """
    n_channels, n_samples = chunk.shape
    n_sections = sos.shape[0]

    # 1. 前置安全校验：拦截 NaN / Inf / 超量程脏数据，绝不允许污染递归状态 zi！
    is_valid = bool(np.all(np.isfinite(chunk))) and (
        n_samples == 0 or float(np.max(np.abs(chunk))) <= adc_limit_uv
    )
    if not is_valid:
        safe_zi = (
            np.zeros((n_sections, n_channels, 2), dtype=np.float64)
            if zi is None
            else zi.copy()
        )
        return np.zeros_like(chunk, dtype=np.float64), safe_zi, False

    if n_samples == 0:
        safe_zi = (
            np.zeros((n_sections, n_channels, 2), dtype=np.float64)
            if zi is None
            else zi.copy()
        )
        return chunk.copy(), safe_zi, True

    # 2. 首次合法包自动执行稳态直流配平，消除毫伏级极化电位开机阶跃瞬态
    if zi is None:
        zi_unit = _compute_biquad_dc_zi(sos)
        zi_next = zi_unit[:, None, :] * chunk[None, :, 0:1]
    else:
        zi_next = zi.copy()

    # 3. Direct-Form II Transposed 逐节状态保持递推
    out = chunk.astype(np.float64, copy=True)
    for s in range(n_sections):
        b0, b1, b2, _, a1, a2 = sos[s]
        z1 = zi_next[s, :, 0]
        z2 = zi_next[s, :, 1]
        for n in range(n_samples):
            xn = out[:, n]
            yn = b0 * xn + z1
            z1[:] = b1 * xn - a1 * yn + z2
            z2[:] = b2 * xn - a2 * yn
            out[:, n] = yn

    return out, zi_next, True
```

---

### Q12.20 解析：首例人体临床试验（FIM）床旁闭环软件全栈架构与上线前 10 项生死 Checklist

#### 1. 生产级五进程隔离系统架构设计（对标 BRAND + 医疗合规升级）
256 通道 @ $10\text{ kHz}$、$16\text{-bit}$ 原始数据率为 $5.12\text{ MB/s}$，架构遵循**“热路径与慢 I/O 物理隔离、控制面与数据面解耦”**原则划分为五个独立操作系统进程：
1. **`AcqGateway`（C++ / Rust 高优实时进程，绑核 Core 0）**：通过千兆光纤以太网 UDP 或隔离 USB 读取前端放大器数据包，打上硬件帧序号与本地高精度单调时钟戳，原地写入 **POSIX 共享内存环形张量池（`SharedMemoryArena`）**，并通过轻量槽位通知唤醒下游。
2. **`ArchiverNWB`（独立异步落盘守护进程，绑核 Core 1）**：作为共享内存池的只读消费者，维护大容量 $64\text{ MB}$ 内存双缓冲队列，后台流式追加写入分块压缩 `.nwb` 文件（同步记录 `ElectricalSeries`、实验状态流、完整 YAML 参数快照与 Git Commit SHA），**确保哪怕磁盘发生 $200\text{ ms}$ fsync 阻塞也绝不卡顿实时解码主环路半微秒！**
3. **`FeatureAndDecoder`（Python + 单线程 ONNX / C++ 混合核心进程，绑核 Core 2，`gc.disable()`）**：执行 CMR 共中位数参考、状态保持 DF2T 滤波提取 SBP/High-Gamma、滚动块状 Z-Score 归一化，驱动 ReFIT 稳态卡尔曼光标控制器与拼音声韵母 CTC 束搜索解码器。
4. **`PatientTaskApp`（独立 120 Hz 高刷渲染进程）**：仅向受试者展示简洁低视觉疲劳的光标与候选词界面，并在屏幕边角预留 $1\text{ cm}^2$ 光电二极管硬件同步闪烁锚点。
5. **`ClinicianOperator & SafetyWatchdog`（医生监控台与独立联锁进程）**：向实验员实时展示 256 通道阻抗热力图、原始波形/脉冲光栅、P99 延迟仪表盘以及软件一键急停 `[EMERGENCY STOP]` 按钮。

#### 2. 接通患者前必过的 10 项生死上线核查清单（Pre-Flight Go/No-Go Checklist）
1. **[电气隔离合规核检]**：确认前端放大器供电处于医用电池供电或通过经检测合格的 IEC 60601-1 CF 级医用隔离变压器供电，严禁任何非隔离网线/USB 直连市电设备。
2. **[全通道接触阻抗扫描]**：运行 1 kHz 微弱正弦阻抗自检，确认记录电极与参考/地电极阻抗均处于合理生理区间（无断路悬空 $>2\text{ M}\Omega$ 或短路 $<1\text{ k}\Omega$），并将阻抗表自动写入当日 NWB 文件头。
3. **[版本与配置不可变锁定]**：校验 Git 工作区 `git status` 完全干净无未提交临时改动，自动将本次实验 YAML 配置文件哈希与模型权重 SHA256 写入审计日志。
4. **[磁盘空间与写入吞吐压测]**：确认 NVMe 固态硬盘剩余空间 $> 50\text{ GB}$（充足容纳数小时原始宽带流），且测试写入速率 $> 50\text{ MB/s}$ 无 I/O 报错。
5. **[LSL / 跨设备时钟收敛校验]**：检查放大器、眼动仪与任务刺激机之间的时钟偏移回归残差 RMS $< 0.5\text{ ms}$ 且光子打标通道（AUX Photodiode）脉冲正常。
6. **[流式与离线等价性冒烟自检]**：启动前自动用 2 秒内置测试向量跑一遍当前配置的 DSP 滤波与解码流水线，断言无 `NaN` 且单包 P99 耗时 $< 2.0\text{ ms}$。
7. **[看门狗断连与脏包故障演练]**：自动触发一次模拟丢包与超量程包自检，确认 `SafetyWatchdog` 在 $100\text{ ms}$ 内正确切入 `SAFE_HOLD` 且声光告警正常响应。
8. **[双向电刺激硬限幅复核（若含刺激模块）]**：硬件回读刺激芯片寄存器，二次确认单相最大电流、脉宽乘积严格低于当日批准 IRB 协议阈值及 Shannon $k \le 1.75$ 红线，且电荷泄放开关使能。
9. **[患者基线生理真信号目视确认]**：请受试者做一次眨眼、轻咬牙或握拳尝试，在监控屏上肉眼确认对应通道信噪比、50 Hz 工频抑制深度（$> 30\text{ dB}$）与极性方向正确无误。
10. **[床旁物理急停按钮可达性确认]**：确认物理断电/脱离急停开关就在主治医生与工程师触手可及之处，随时可一键无条件中止闭环输出。
