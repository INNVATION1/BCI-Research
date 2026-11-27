# 第 10 周 · Day 1 讲义：流式（Streaming）vs. 批处理（Batch）范式重构、零分配环形缓冲与在线数值稳定归一化

> **预计学习时间**：2.0–2.5 小时（讲义精读 100 分钟 + 当日课后推导与编程题 40 分钟）  
> **前置衔接**：请先快速回顾 [第 1 周 Day 7 实验 2：Direct-Form II Transposed 状态保持因果滤波](../../Week_01_Foundations_and_BCI_System/lectures/Day07_Code_Lab_and_Weekly_Synthesis.md)，本讲将把它从单通道玩具脚本升级为工业级多通道 $7 \times 24$ 小时闭环流引擎。  
> **核心工程参考**：Welford (1962), *Technometrics*; Chan, Golub, & LeVeque (1979), *The American Statistician*; Knuth, *The Art of Computer Programming, Vol. 2* (Seminumerical Algorithms).

---

## 一、跨越“离线高分论文”到“在线实时产品”的第一道鸿沟：三时间尺度彻底解耦

在 Kaggle 或 BCI Competition 的离线数据集里，算法研究员面对的是已经切分得整整齐齐的三维静态数组 `X.shape == (N_trials, C, N_samples)`：你可以随意调用 `X - X.mean(axis=-1, keepdims=True)`、随意做 `scipy.signal.filtfilt` 双向滤波、随意分配几个 GB 的临时张量。

然而，当你走进脑机接口公司的临床实验室或产品固件仓库，真实世界只有源源不断涌入字节的硬件中断与网络套接字。**构建任何工业级在线闭环引擎的第一步，是在架构层面严格解耦以下三个完全独立的物理与算法时间尺度**：

```mermaid
flowchart LR
    HW["硬件采集与传输层\n到达块周期 T_chunk\n(如 4 ms 或 10 ms / 包)"] -->|"追加写入 O(1)\n状态因果滤波 zi"| RB["预分配零拷贝环形缓冲区\n(Ring Buffer, 容量 M >= N_win)"]
    RB -->|"每累计满 T_hop 触发一次\n零拷贝读取最近 T_win 窗"| FEAT["特征提取与在线归一化\n滑动窗长 T_win (如 500 ms)\n更新步长 T_hop (如 20 ms)"]
    FEAT -->|"输出速率 1 / T_hop (50 Hz)\n无偏无 NaN 特征向量"| DEC["实时解码与控制状态机\n(Kalman / LDA / PyTorch RNN)"]
```

### 1. 三个核心时间参数及其物理决定因素

设信号采样率为 $f_s$（单位：$\text{Hz}$），请建立如下严格的工程区分：

1. **硬件到达块周期 $T_{\text{chunk}} = \frac{N_{\text{chunk}}}{f_s}$（Arrival Chunk Size）**：  
   - **由谁决定**：底层物理通信协议与驱动中断粒度（如 SPI DMA 半满中断、以太网 UDP 最大传输单元 MTU、USB 批量传输帧或蓝牙 BLE 连接间隔）。例如 Blackrock NSP 每 $1\text{ ms}$ 发送 $30$ 个采样点（$f_s = 30\text{ kHz}$），OpenBCI / Neuracle 脑电帽可能每 $4\text{ ms}$ 或 $20\text{ ms}$ 推送一个数据包，甚至在 Wi-Fi 拥塞时**单次到达的样本数 $N_{\text{chunk}}(k)$ 是动态抖动变长的**！
   - **架构铁律**：**下游信号处理与解码逻辑的输出帧率绝对不能与硬件网络包大小 $N_{\text{chunk}}$ 硬编码绑定！** 否则一旦更换另一款放大器（从每包 $10$ 点换成每包 $32$ 点），整套解码器的控制增益与平滑时间常数将全盘错乱。

2. **特征观测窗口长度 $T_{\text{win}} = \frac{N_{\text{win}}}{f_s}$（Feature Extraction Window）**：  
   - **由谁决定**：傅里叶测不准原理（频率分辨率 $\Delta f \approx \frac{1}{T_{\text{win}}}$）与信噪比积分时间。例如提取头皮运动想象 $8\text{–}13\text{ Hz}$ $\mu$ 节律协方差矩阵通常需要 $T_{\text{win}} \in [500, 1000]\text{ ms}$；而侵入式皮层内脉冲发放率（Spike Binning）单步观测窗可短至 $10\text{–}20\text{ ms}$（若送入序列 Transformer 如 NDT，则截取最近 $30$ 个 Bin 共 $300\text{ ms}$ 历史上下文）。

3. **解码器步进周期 / 步长 $T_{\text{hop}} = \frac{N_{\text{hop}}}{f_s}$（Decoder Hop / Stride）**：  
   - **由谁决定**：闭环外设的控制刷新率（Update Rate $f_{\text{ctrl}} = \frac{1}{T_{\text{hop}}}$）与算力预算。例如连续光标或机械臂平滑控制通常要求 $f_{\text{ctrl}} = 50\text{–}100\text{ Hz}$（即 $T_{\text{hop}} = 10\text{–}20\text{ ms}$）。
   - 相邻两次特征窗之间的**时间重叠率（Overlap Ratio）**为：
     $$\rho = 1 - \frac{T_{\text{hop}}}{T_{\text{win}}} = 1 - \frac{N_{\text{hop}}}{N_{\text{win}}}$$
     当 $T_{\text{win}} = 500\text{ ms}, T_{\text{hop}} = 20\text{ ms}$ 时，重叠率高达 $\rho = 96\%$！

### 2. 当 $N_{\text{chunk}}$ 与 $N_{\text{hop}}$ 不可整除时的精确节拍器逻辑

假设 $f_s = 1000\text{ Hz}$，无线脑电头环因蓝牙分包每次推送 $N_{\text{chunk}} = 7$ 个样本，而解码器要求严格每 $N_{\text{hop}} = 20$ 个样本（$20\text{ ms}$）输出一次控制指令。工业级流引擎采用**“采样计数累加器（Sample Counter Accumulator）”**精确解耦：
- 每次收到包含 $m$ 个新样本的 `chunk`：
  1. 先对这 $m$ 个新样本**就地执行逐样本状态因果滤波（Stateful IIR/FIR）**——注意：**时域线性滤波永远只在最新到达的 `chunk` 上算一次（复杂度 $O(C \cdot m)$），绝不在截取出来的 $N_{\text{win}}$ 长窗上重复滤波（否则算力浪费 $N_{\text{win}}/N_{\text{hop}} = 25$ 倍且破坏滤波器边界状态）！**
  2. 将滤波后的 $m$ 个干净样本推入环形缓冲区，并更新未消费样本计数 `pending_samples += m`。
  3. 使用 `while pending_samples >= N_hop:` 循环（而非 `if`！以应对突发大包一次涌入 $50$ 个样本时追赶多帧）：每次回溯读取对应时刻的 $N_{\text{win}}$ 窗口并执行一次推断，同时 `pending_samples -= N_hop`。

> **EE 控制论细节**：步长 $T_{\text{hop}}$ 不仅决定输出刷新率，还引入了固有**采样保持阶梯延迟（Zero-Order Hold Delay）**。一个发生在随机时刻的神经突变，平均需要等待 $\frac{1}{2}T_{\text{hop}}$（最坏 $T_{\text{hop}}$）才能触发下一次解码步，其触发抖动服从均匀分布 $\mathcal{U}[0, T_{\text{hop}}]$。

---

## 二、零内存分配环形缓冲区（Zero-Allocation Circular Ring Buffer）的两种极致实现

在每 $10\text{ ms}$ 执行一次的热路径（Hot Path）中，新手最常犯的致命性能错误是在循环里写：
```python
# ❌ 灾难级反面教材：每 10 ms 触发整块堆内存分配 + O(C * N_win) 全量数据搬移 + 诱发 GC 停顿！
buffer = np.concatenate([buffer[:, m:], new_chunk], axis=1)
```
对于 $1024$ 通道、$30\text{ kHz}$ 采样、保存 $1\text{ s}$ 历史的缓冲区，这块内存大小是 $1024 \times 30000 \times 4\text{ Bytes} \approx 122.88\text{ MB}$。如果每 $1\text{ ms}$ 调用一次 `np.concatenate` 搬移 $122\text{ MB}$，每秒钟就要产生 **$122\text{ GB/s}$ 的无效内存带宽拷贝**，单这一行代码就会把双通道 DDR5 内存总线直接打爆！

真正的实时系统必须在启动阶段（Cold Start）一次性预分配固定大小的连续内存，在运行期实现 **$O(C \cdot m)$ 追加写入、零堆内存分配（Zero Heap Allocation）**。下面掌握工业界最经典的两种环形缓冲结构：

### 方案 A：2 的幂容量位掩码环形缓冲（Power-of-Two Bitmask Ring Buffer）

将缓冲区容量向上取整为满足 $M = 2^k \ge N_{\text{win}}$ 的最小 2 的整数次幂（例如 $N_{\text{win}} = 500 \implies M = 512 = 2^9$）。
- **核心硬件优化**：在 CPU 指令集中，任意整数除法取模 `idx % M`（如 `div` 指令）需要 **15–40 个时钟周期** 且无法流水化；而当 $M = 2^k$ 时，模运算等价于单周期按位与指令（**1 个时钟周期**）：
  $$p \bmod 2^k \equiv p \mathbin{\&} (2^k - 1)$$
- **写入与跨界拆分（Wrap-Around Split）**：维护单调递增的 64 位无符号总写计数 `write_count`（永远不回绕归零，便于下游检测丢帧！），物理槽位为 `head = write_count & mask`。当写入块跨越物理数组末尾 $M$ 时，仅需在边界处拆成两段 `memcpy`：第一段写 `M - head` 个点到末尾，第二段写剩余 `m - (M - head)` 个点到开头 `0`。
- **局限**：当下游需要读取最近 $N_{\text{win}}$ 个样本送给要求**内存物理连续（C-Contiguous）**的底层 BLAS 矩阵乘法、FFTW 或 PyTorch Tensor 时，若窗口跨越了数组边界，读取端仍需一次 `O(C * N_win)` 拷贝拼合到预分配的 `out_scratch` 缓冲区中。

### 方案 B：双倍镜像环形缓冲（Double-Mapped / Mirrored Ring Buffer —— 零拷贝读取神器！）

能否让**任意时刻读取最近 $N_{\text{win}}$ 个样本永远是一段物理连续的内存切片（Zero-Copy View, $O(1)$ 时间复杂度）**，连拼合拷贝都彻底省掉？答案是肯定的！

```
物理内存布局 (总长度 = 2 * M，其中 M >= N_win)：
┌───────────────────────────────┬───────────────────────────────┐
│      左半区 [0 ... M-1]        │     右镜像区 [M ... 2M-1]      │
│  ...  [x_{t-3}][x_{t-2}]      │  ...  [x_{t-3}][x_{t-2}]      │
└───────────────────▲───────────┴───────────▲───────────────────┘
                    │                       │
         每次写入槽位 p 时，同步写入 p 与 p + M！
         读取任意长度 W <= M 的最新窗口时，直接切片 [head + M - W : head + M]，
         100% 落在连续内存区间内，零内存拷贝直接返回 numpy 视图！
```

1. **纯用户态数组双写法与物理内存步长（Stride）黄金法则（纯 Python / NumPy / C++ 通用）**：  
   预分配形状为 `(C, 2 * M)` 且**列主序（`order='F'`，等价于 C 行主序的采样帧交织 `(2 * M, C)`）**的数组 `buf`。为什么要指定 `order='F'`？因为在默认行主序 `(C, 2 * M)` 下，相邻两行之间隔着 `2 * M` 个元素，截取子时间窗 `[:, start:stop]` 在二维行与行之间存在 `2 * M - W` 的内存跳跃空洞（非整块连续）；而采用 `order='F'` 让同一时刻 $t$ 的全部 $C$ 个通道在物理 RAM 中紧密相邻后，不仅每次写入 `chunk` 是单次整块连续 `memcpy`，而且每次读取长度 $W \le M$ 的窗口时：
   $$\text{view} = \text{buf}[:, \, (\text{head} + M - W) : (\text{head} + M)]$$
   由于 $\text{head} \in [0, M)$ 且 $W \le M$，起始下标 $\text{head} + M - W \ge 0$，终止下标 $\text{head} + M < 2M$，**返回的二维视图在物理内存中是百分百无间隙的整块连续字节（`F_CONTIGUOUS == True`，转置 `.T` 为 `C_CONTIGUOUS == True`），耗时恒为常数级 $\sim 0.2\,\mu\text{s}$！**
2. **OS 内核页表级魔法（POSIX `mmap` 虚拟地址双映射）**：  
   在 C/C++ 高性能底层库（如 GNU Radio 与神经采集引擎）中，甚至连“写两次”都可以省掉！只要令缓冲区字节数为操作系统页大小（通常 $4096\text{ Bytes}$）的整数倍，先用 `mmap(NULL, 2 * byte_size, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0)` 预留一段连续两倍长的虚拟地址空间 `[addr, addr + 2*S)`，然后将同一个匿名共享内存文件描述符 `fd` 用 `MAP_FIXED` 分别映射到 `[addr, addr + S)` 与 `[addr + S, addr + 2*S)`。此时**CPU 硬件 MMU 页表将两段相邻虚拟地址指向完全相同的物理内存页帧**——写入一次，镜像区在硬件层面自动同步！

---

## 三、毫伏级偏置下的浮点灾难：为什么朴素在线方差会让闭环解码器当场崩溃？

在实时 BCI 系统中，特征在送入线性判别器（LDA）、岭回归（OLE）或循环神经网络（RNN/LSTM）之前，必须经过**在线零均值单位方差标准化（Running Z-Score Normalization）**：
$$z_t = \frac{x_t - \mu_t}{\sqrt{\sigma_t^2 + \epsilon}}$$
很多工程师不假思索地写出教科书概率论里的“单遍平方和公式”来维护滑动或累积方差：
$$\hat{\sigma}_{\text{naive}}^2 = \frac{1}{n}\sum_{i=1}^n x_i^2 - \left(\frac{1}{n}\sum_{i=1}^n x_i\right)^2$$
在离线归一化好的合成零均值高斯随机数上，这行代码跑得风平浪静；**但一旦接上真实的直流耦合脑电放大器（如 TI ADS1299 或尚未完全滤净基线漂移的特征流），并运行在 GPU/嵌入式常用的 IEEE-754 单精度浮点数（`float32`）上，这行代码就是一颗定时炸弹！**

### 1. 灾难性相消（Catastrophic Cancellation）的严格误差界推导

回忆第 1 周学过的电极-电解质界面物理：Ag/AgCl 或金微电极与人体组织接触会产生 **$V_{\text{DC}} \approx \pm 50\text{–}150\text{ mV}$** 的半电池极化电位，而有效头皮脑电信号的标准差仅为 **$\sigma \approx 10\text{–}20\,\mu\text{V}$**。

让我们取一组完全真实的典型参数代入算账：
- 直流均值 $\mu = +100\text{ mV} = 100,000\,\mu\text{V} = 10^5\,\mu\text{V}$；
- 真实脑电标准差 $\sigma = 15\,\mu\text{V} \implies$ 真实方差 $\sigma^2 = 225\,\mu\text{V}^2$。

现在观察朴素公式中的被减数与减数：
$$\mathbb{E}[X^2] = \mu^2 + \sigma^2 = 10^{10} + 225 = 10,000,000,225\,\mu\text{V}^2, \qquad (\mathbb{E}[X])^2 = \mu^2 = 10,000,000,000\,\mu\text{V}^2$$
两者的相对差异仅为：
$$\frac{\sigma^2}{\mu^2} = \frac{225}{10^{10}} = \mathbf{2.25 \times 10^{-8}}$$
而 **IEEE-754 `float32` 格式仅有 1 位符号位 + 8 位指数位 + 23 位显式尾数位（共 24 bit 有效精度）**，其机器精度（Machine Epsilon，即 $1.0$ 与下一个可表示浮点数之间的相对间距）为：
$$\epsilon_{\text{float32}} = 2^{-23} \approx \mathbf{1.192 \times 10^{-7}} \gg 2.25 \times 10^{-8} \text{！}$$
看看在 $10^{10} \approx 2^{33.22}$ 附近，相邻两个 `float32` 浮点数之间的最小绝对刻度（Unit in the Last Place, $\text{ULP}$）有多大：
$$\text{ULP}(10^{10}) = 2^{\lfloor \log_2(10^{10}) \rfloor - 23} = 2^{33 - 23} = 2^{10} = \mathbf{1024\,\mu\text{V}^2} \text{！}$$
**惊人的物理结论诞生了**：在 `float32` 的世界里，$10^{10}$ 附近的最小数字台阶是 **$1024\,\mu\text{V}^2$**，而我们苦苦追寻的真实脑电总方差只有 **$225\,\mu\text{V}^2$**（不到半个台阶）！更致命的是，在逐样本累加 $\sum_{i=1}^n x_i^2$ 的过程中，当 $n > 1000$ 时累加和膨胀到 $10^{13}$ 量级（$\text{ULP}(10^{13}) = 2^{43-23} = 1,048,576\,\mu\text{V}^2$），新加进去的 $x_i^2 \approx 10^{10}$ 低位被彻底截断舍入；最后两项大数相减，$\hat{\sigma}_{\text{naive}}^2$ 不仅相对误差超过 **$1000\%$**，而且有极高概率因为舍入方向不对称算出 **$\hat{\sigma}_{\text{naive}}^2 = -2048.0 < 0$**！紧接着下一步 `np.sqrt(var)` 当场吐出 `NaN`，顺着神经网络权重瞬间传染整个隐藏层状态 $h_t$，导致受试者眼前的光标或机械臂瞬间失控锁死！

从数值分析视角，计算方差问题的条件数（Condition Number）为：
$$\kappa = \sqrt{1 + \frac{\mu^2}{\sigma^2}} \approx \frac{|\mu|}{\sigma} = \frac{10^5}{15} \approx 6667$$
问题本身只有约 $4$ 位十进制数字的条件数恶化，但朴素平方和公式人为把数据平方后再相减，将条件数**平方恶化**到了 $\kappa^2 \approx 4.4 \times 10^7$，直接击穿了 `float32` 的 $7.2$ 位十进制有效数字极限！

---

## 四、Welford 在线递推算法与非平稳指数加权方差（EWMA / EWMVar）

如何始终在先减去当前均值估计的一阶残差空间 $(x_n - \mu)$ 中累加平方和，将条件数牢牢锁回 $\kappa$ 而非 $\kappa^2$？

### 1. Welford (1962) 单样本精确递推恒等式推导

设前 $n$ 个样本的样本均值为 $\mu_n = \frac{1}{n}\sum_{i=1}^n x_i$，中心化离差平方和为 $M_{2,n} = \sum_{i=1}^n (x_i - \mu_n)^2$（样本无偏方差为 $s_n^2 = \frac{M_{2,n}}{n-1}$，总体方差为 $\sigma_n^2 = \frac{M_{2,n}}{n}$）。

**定理**：当第 $n$ 个新样本 $x_n$ 到达时，令入站前残差 $\delta_n = x_n - \mu_{n-1}$，则：
$$\mu_n = \mu_{n-1} + \frac{\delta_n}{n}$$
令更新后残差 $\delta_n' = x_n - \mu_n$，则离差平方和满足**无损精确代数递推**：
$$M_{2,n} = M_{2,n-1} + \delta_n \cdot \delta_n' = M_{2,n-1} + (x_n - \mu_{n-1})(x_n - \mu_n)$$

**严格代数证明**：
先证均值递推：$n\mu_n = (n-1)\mu_{n-1} + x_n \implies n(\mu_n - \mu_{n-1}) = x_n - \mu_{n-1} = \delta_n \implies \mu_n = \mu_{n-1} + \frac{\delta_n}{n}$。同时移项可得关键关系 $(n-1)(\mu_n - \mu_{n-1}) = x_n - \mu_n$。
展开 $M_{2,n}$ 并在前 $n-1$ 项中插入 $-\mu_{n-1} + \mu_{n-1}$：
$$\begin{aligned}
M_{2,n} &= \sum_{i=1}^{n-1} \big[(x_i - \mu_{n-1}) - (\mu_n - \mu_{n-1})\big]^2 + (x_n - \mu_n)^2 \\
&= \sum_{i=1}^{n-1}(x_i - \mu_{n-1})^2 - 2(\mu_n - \mu_{n-1})\underbrace{\sum_{i=1}^{n-1}(x_i - \mu_{n-1})}_{=\,0} + (n-1)(\mu_n - \mu_{n-1})^2 + (x_n - \mu_n)^2 \\
&= M_{2,n-1} + \underbrace{(n-1)(\mu_n - \mu_{n-1})}_{=\,x_n - \mu_n}(\mu_n - \mu_{n-1}) + (x_n - \mu_n)^2 \\
&= M_{2,n-1} + (x_n - \mu_n)\big[(\mu_n - \mu_{n-1}) + (x_n - \mu_n)\big] \\
&= M_{2,n-1} + (x_n - \mu_n)(x_n - \mu_{n-1}) \quad \blacksquare
\end{aligned}$$
请品味这个公式的精妙之处：即使 $x_n = 100,015\,\mu\text{V}$、$\mu_{n-1} = 100,000\,\mu\text{V}$，减法发生在第一步，$\delta_n = +15\,\mu\text{V}$，后续相乘的只是 $15 \times 14.99 \approx 225\,\mu\text{V}^2$，**全程没有任何 $10^{10}$ 量级的数字出现！**（注：工业界实现时，状态累加器 $(\mu, M_2)$ 内部律用 `float64` 保存，哪怕输入流是 `float32` 或 `int16`，内存开销仅 `2 * C * 8` 字节，对于 1024 通道也只有 $16\text{ KB}$，完全驻留 L1 Cache！）

### 2. Chan et al. (1979) 分块向量化合并（Chunk-Wise Parallel Welford）

在线系统中数据按块 `chunk`（形状 `(C, m)`）到达，如果在 Python 中对 $m$ 个点写 `for` 循环调用单步 Welford 会损失 SIMD 向量化速度。利用 **Chan 并行合并公式**，设历史已累计样本数 $n_A$、均值 $\mu_A$、离差平方和 $M_{2,A}$；当前到达块含 $n_B = m$ 个样本，块内先用向量化中心化计算 $\mu_B = \frac{1}{n_B}\sum_{j=1}^{n_B} x_j$ 与 $M_{2,B} = \sum_{j=1}^{n_B} (x_j - \mu_B)^2$，记 $n_{AB} = n_A + n_B$ 及块间均值差 $\Delta = \mu_B - \mu_A$，则一次向量化操作即可精确合并：
$$\mu_{AB} = \mu_A + \Delta \cdot \frac{n_B}{n_{AB}}, \qquad M_{2,AB} = M_{2,A} + M_{2,B} + \Delta^2 \cdot \frac{n_A n_B}{n_{AB}}$$
当 $n_B = 1$ 时（此时 $M_{2,B} = 0, \mu_B = x_n$），上式退化为 $\Delta^2 \frac{n-1}{n} = \Delta \big(\Delta - \frac{\Delta}{n}\big) = (x_n - \mu_{n-1})(x_n - \mu_n)$，与单步 Welford 完全等价！

### 3. 面向 $7 \times 24$ 小时神经非平稳漂移：指数加权移动均值与方差（EWMA / EWMVar）

标准 Welford 对 3 小时前第 1 分钟的样本与刚刚第 180 分钟的样本赋予**完全相等的权重 $\frac{1}{n}$**。然而我们在第 9 周已经看到：由于导电膏干涸、电极微动或受试者疲劳，神经信号基线与背景幅值在数十分钟尺度上是缓慢漂移的！若 $n \to \infty$，更新步长 $\frac{1}{n} \to 0$，归一化器将“僵化”而无法追踪慢漂移。

因此在真实临床闭环系统（如 BrainGate 与商业康复 BCI）中，经过最初 $30\text{–}60\text{ s}$ 的校准预热（Warm-up）后，普遍切换为带**特征遗忘时间常数 $\tau_{\text{adapt}}$**（通常取 $\tau_{\text{adapt}} = 30\text{–}120\text{ s}$）的 **指数加权在线归一化（Finch, 2009 数值稳定形式）**。设特征更新周期为 $T_{\text{hop}}$，遗忘步长因子为：
$$\alpha = 1 - \exp\!\left(-\frac{T_{\text{hop}}}{\tau_{\text{adapt}}}\right) \approx \frac{T_{\text{hop}}}{\tau_{\text{adapt}}} \quad (\text{当 } T_{\text{hop}} \ll \tau_{\text{adapt}})$$
每步收到特征向量 $\mathbf{x}_t \in \mathbb{R}^D$ 时：
1. **先用上一时刻参数因果归一化当前帧**（严防把当前帧异常尖峰立刻吸收进分母掩盖信号，也严防未来信息泄露）：
   $$\mathbf{z}_t = \frac{\mathbf{x}_t - \boldsymbol{\mu}_{t-1}}{\sqrt{\boldsymbol{\sigma}_{t-1}^2 + \epsilon}}$$
2. **伪迹门控保护（Artifact Gating / Freeze）**：检查 $\|\mathbf{z}_t\|_\infty < \gamma_{\text{gate}}$（如 $\gamma_{\text{gate}} = 8.0$，排除电极脱落、电刺激饱和或剧烈咬牙伪迹！否则一次 $+5\text{ mV}$ 伪迹就会把 $\boldsymbol{\sigma}_t$ 撑大十倍，导致接下来整整 $\tau_{\text{adapt}}$ 秒内正常神经特征全被压扁成接近 $0$！）；仅对未触发伪迹门控的通道执行稳态更新：
   $$\boldsymbol{\delta}_t = \mathbf{x}_t - \boldsymbol{\mu}_{t-1}$$
   $$\boldsymbol{\mu}_t = \boldsymbol{\mu}_{t-1} + \alpha \boldsymbol{\delta}_t$$
   $$\boldsymbol{\sigma}_t^2 = (1 - \alpha)\boldsymbol{\sigma}_{t-1}^2 + \alpha (1 - \alpha)\boldsymbol{\delta}_t \odot \boldsymbol{\delta}_t \equiv (1 - \alpha)\boldsymbol{\sigma}_{t-1}^2 + \alpha \boldsymbol{\delta}_t \odot (\mathbf{x}_t - \boldsymbol{\mu}_t)$$
注意最后一步：因为 $\alpha \in (0, 1)$ 且 $\boldsymbol{\delta}_t \odot \boldsymbol{\delta}_t \ge 0$，只要初值 $\boldsymbol{\sigma}_0^2 > 0$，**$\boldsymbol{\sigma}_t^2$ 在数学与有限精度浮点算术上都严格保证恒正（Strictly Non-Negative），永远不可能出现负方差 `NaN`！**

> 💡 **求职项目灵感火花（Portfolio Spark）**：  
> 你可以做一个名为 **「Offline-to-Online Parity Checker（离线-在线比特级一致性自动校验框架）」** 的开源测试工具：给定任意一段离线录制的多通道原始 `.edf`/`.xdf` 脑电文件，框架将其切碎成随机长度（$1\text{–}37$ 个样本不等）的微数据块逐包喂给流式管道（含 DF2T 状态滤波、双倍镜像环形缓冲、Chan 分块 Welford 归一化），同时与全量因果基准结果做逐采样点断言 `np.max(np.abs(y_stream - y_ref)) < 1e-12`，并故意提供一键注入“`float32` 朴素方差”、“忘记传递 `zi`”、“伪迹未门控污染方差”三种经典线上事故的对比可视化！在算法工程化（MLOps for BCI）面试中，这能直观展现你对线上线下一致性（Training-Serving Skew）的老辣把控。

---

## 五、流式系统状态管理全景对照表（面试必背 Checklist）

| 处理环节 | 离线批处理写法（在线禁用/剧毒） | 工业级实时流式（Stateful Streaming）规范写法 | 状态内存占用（设 $C$ 通道） |
| :--- | :--- | :--- | :--- |
| **带通 / 陷波滤波** | `scipy.signal.filtfilt(b, a, X)`（非因果前瞻泄露 + 边界瞬态） | 级联二阶节 DF2T `sosfilt(sos, chunk, zi=state)`，启动时用 `sosfilt_zi(sos) * x0` 吸收直流初值 | `C * N_sections * 2 * 8` Bytes |
| **滑动时间窗截取** | `buf = np.concatenate([buf[:, m:], chunk], axis=1)`（每次 $O(CN)$ 分配拷贝） | 预分配 2 的幂位掩码环形缓冲或 **`(C, 2*M)` 双倍镜像零拷贝环形缓冲** | `C * 2 * M * 4` Bytes |
| **重参考（CAR / Lap）** | 全数据矩阵扣除时空均值 | 无状态线性空间矩阵左乘 `H @ chunk`（每块独立即时完成，需先剔除坏道） | 静态矩阵 `C * C * 4` Bytes |
| **在线特征标准化** | $\frac{1}{N}\sum x^2 - \bar{x}^2$（`float32` 下毫伏偏置触发灾难性相消与负方差 `NaN`） | `float64` 状态累加器 + **Welford / Chan 分块递推** 或 **带伪迹门控冻结的 EWMVar** | `D * 2 * 8` Bytes |
| **周期触发节拍** | 假设每次 `recv()` 恰好等于步长 $N_{\text{hop}}$ | 维护 `pending_samples` 累加器，`while pending >= N_hop:` 彻底解耦 $T_{\text{chunk}}, T_{\text{win}}, T_{\text{hop}}$ | 2 个 64-bit 整型计数器 |

---

## 六、Day 1 核心小结与课后练习指引

- **今日核心公式与工程准则**：
  1. 实时流引擎必须严格分离到达块 $T_{\text{chunk}}$、观测窗 $T_{\text{win}}$ 与推断步长 $T_{\text{hop}}$；因果时域滤波永远只在入站 `chunk` 上执行一次。
  2. 双倍镜像环形缓冲（容量 $2M$）以微小的双写代价换取了**任意相位下 $O(1)$ 零拷贝连续内存视图**。
  3. 毫伏级直流偏置与微伏级脑电并存时，$\sigma^2 / \mu^2 \sim 10^{-8} < \epsilon_{\text{float32}}$，必须采用 Welford / Chan 或带伪迹冻结的指数加权递推方差。

- **今日课后任务**（请前往 [Week10_Daily_Exercises.md](../exercises/Week10_Daily_Exercises.md) 完成 **Day 1 习题组 Q1.1 – Q1.3**）：
  - **Q1.1**：精确推演可变到达块序列下的 `pending_samples` 窗口触发时刻与回溯索引边界。
  - **Q1.2**：定量计算 IEEE-754 `float32` 与 `float64` 在不同电极直流偏置下的 $\text{ULP}$ 台阶与朴素方差崩溃阈值。
  - **Q1.3**：严格证明 Chan 分块并行合并公式 $M_{2,AB} = M_{2,A} + M_{2,B} + \Delta^2 \frac{n_A n_B}{n_A + n_B}$。
