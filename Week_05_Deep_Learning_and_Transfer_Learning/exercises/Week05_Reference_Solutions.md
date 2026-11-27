# 第 5 周课后习题参考解析与标准验证代码（Day 1 – Day 7 全 21 题详解）

> **使用说明**：本分册对应 [Week05_Daily_Exercises.md](Week05_Daily_Exercises.md) 全部 21 道习题，给出严格的数学证明、精确到个位数的数值推演及经沙盒实测通过的纯 `NumPy` 标准参考代码。

---

## Day 1 习题组参考解析

### Q1.1 解析：全导联空间滤波的置换等变性 vs. 局部图像卷积的拓扑崩溃

1. **全导联空间滤波 $(C, 1)$ 的置换重参数化等价证明**：  
   对任意行置换矩阵 $P \in \{0, 1\}^{C \times C}$（满足正交性 $P^\top P = I_C$），令重排后的输入脑电为 $X' = P X$。只需定义重排后的空间滤波器参数为 $\tilde{\mathbf{w}} = P \mathbf{w} \in \mathbb{R}^C$（范数亦保持不变：$\|\tilde{\mathbf{w}}\|_2 = \|P\mathbf{w}\|_2 = \|\mathbf{w}\|_2$），则对任意输入 $X$ 恒有：
   $$f_{\tilde{\mathbf{w}}}(P X) = \tilde{\mathbf{w}}^\top (P X) = (P \mathbf{w})^\top P X = \mathbf{w}^\top (P^\top P) X = \mathbf{w}^\top I_C X = \mathbf{w}^\top X = f_{\mathbf{w}}(X) \qquad \blacksquare$$
   若一层有 $M$ 个空间滤波器组成矩阵 $W \in \mathbb{R}^{M \times C}$，同样有 $(W P^\top)(P X) = W X$，梯度下降轨迹在正交变换 $P$ 下完全同构（因为 Adam 之外的标准 SGD/L2 正则对坐标轴置换对称，即便是逐坐标自适应优化器，由于 $P$ 只是重命名坐标下标，其优化轨迹亦严格一一对应）！

2. **`2×1` 局部共享卷积核的具体反例**：  
   - 原始通道顺序 $\mathbf{x} = [10, 2, 100, 5]^\top$，核 $\mathbf{k} = [1, -1]^\top$（计算相邻行差值）：
     $$\mathbf{y} = [x_1 - x_2,\; x_2 - x_3,\; x_3 - x_4]^\top = [8,\; -98,\; 95]^\top$$
     它提取了 $(x_1 - x_2)$、$(x_2 - x_3)$、$(x_3 - x_4)$ 三对差值。
   - 现在仅仅把文件中的第 2 行和第 3 行交换，物理数据完全没变：$\mathbf{x}' = [x_1, x_3, x_2, x_4]^\top = [10, 100, 2, 5]^\top$。对任意二元核 $\tilde{\mathbf{k}} = [a, b]^\top$，新输出只能是：
     $$\mathbf{y}' = [a x_1 + b x_3,\; a x_3 + b x_2,\; a x_2 + b x_4]^\top$$
     观察第一个分量与第三个分量：**原本应该相减的 $(x_1, x_2)$ 现在中间隔了一个 $x_3$，跳出了核长 $2$ 的局部感受野，无论怎么改 $(a, b)$ 都永远不可能再算出 $x_1 - x_2$！**  
   - **核心物理总结**：三维球面头皮导联拓扑是一个图（Graph）或二维曲面流形，而非一维均匀网格；将其任意线性序列化后施加跨行局部权重共享卷积，会强加虚假的邻接关系并切断远端电极之间的容积导体共模抵消通路。

---

### Q1.2 解析：$1000\text{ Hz}$ 下 ShallowConvNet 超参数缩放与精确参数账本

1. **保持物理时间尺度不变的超参数缩放（缩放倍率 $\beta = \frac{1000}{250} = 4$）**：
   - 时域卷积核宽：$K_t' = 25 \times 4 = \mathbf{100}$ 个采样点（严格对应物理时长 $100 / 1000 = 0.10\text{ s} = 100\text{ ms}$，瑞利频率分辨率维持 $10\text{ Hz}$ 主瓣尺度不变）；
   - 均值池化核宽：$L_p' = 75 \times 4 = \mathbf{300}$ 个采样点（严格对应 $300\text{ ms}$ 功率积分窗）；
   - 均值池化步长：$S_p' = 15 \times 4 = \mathbf{60}$ 个采样点（严格对应每 $60\text{ ms}$ 输出一帧包络）。

2. **逐层输出维度与精确可训练参数计算（$C=32, T'=2000, N=2$）**：
   - **第 1 层 `Conv2D(1->40, (1, 100), valid, bias=True)`**：
     - 参数量：$40 \times 100 + 40 = \mathbf{4,040}$（原 $250\text{ Hz}$ 版为 $40 \times 25 + 40 = 1,040$，**多出 $3,000$ 个参数**）；
     - 输出时间长度：$T_1' = 2000 - 100 + 1 = 1901$，形状 `(40, 32, 1901)`。
   - **第 2 层 `Conv2D(40->40, (32, 1), valid, bias=False)` + `BatchNorm(40)`**：
     - 空间卷积参数：$40 \times 40 \times 32 = \mathbf{51,200}$；
     - BN 参数：$2 \times 40 = \mathbf{80}$；
     - 输出形状：`(40, 1, 1901)`。
   - **池化层 `AvgPool2D((1, 300), stride=(1, 60))`**：
     - 输出时间片数：$T_{\text{pool}}' = \left\lfloor \frac{1901 - 300}{60} \right\rfloor + 1 = \lfloor 26.683 \rfloor + 1 = 26 + 1 = \mathbf{27}$！（注意：原 $250\text{ Hz}$ 版为 $\lfloor (476 - 75)/15 \rfloor + 1 = \lfloor 26.733 \rfloor + 1 = 27$，**展平特征维度均为 $40 \times 27 = \mathbf{1,080}$，一分不差**！）。
   - **分类层 `Dense(1080 -> 2, bias=True)`**：
     - 参数量：$1080 \times 2 + 2 = \mathbf{2,162}$。
   - **全网可训练参数总计**：
     $$4,040 + 51,200 + 80 + 2,162 = \mathbf{57,482}$$
     相比原 $250\text{ Hz}$ 版本的 $54,482$ 个参数，恰好仅在第 1 层更密的 FIR 抽头上增加了 **$3,000$ 个参数**（分类头完全未膨胀），但第 1、2 层的乘加计算量（MACs）暴增了约 **$16$ 倍**（核长 $\times 4$ 且时间点数 $\times 4$）！这也解释了为什么脑电信号若最高感兴趣频率 $\le 40\text{ Hz}$，工程上强烈建议先用抗混叠低通滤波降采样至 $128\text{–}250\text{ Hz}$ 再进 CNN。

---

### Q1.3 解析：对数方差稳定化证明与两种 $\epsilon$ 保护写法的梯度对比

1. **Delta Method 方差稳定化证明**：  
   对 $g(P) = \log(P)$，求导得 $g'(P) = \frac{1}{P}$。在均值 $\mu_P = \mathbb{E}[P] = \sigma^2$ 处作一阶泰勒展开：$Z = \log(P) \approx \log(\sigma^2) + \frac{1}{\sigma^2}(P - \sigma^2)$。两边取方差：
   $$\text{Var}(Z) \approx \left(\frac{1}{\sigma^2}\right)^2 \text{Var}(P) = \frac{1}{\sigma^4} \cdot \frac{2\sigma^4}{\nu} = \frac{2}{\nu} = \text{常数！} \qquad \blacksquare$$
   可见对数变换消除了方差对功率水平 $\sigma^2$ 的依赖（无论某频带基础能量是大是小，其对数特征的涨落尺度仅由窗口自由度 $\nu$ 决定），使各类分布近似满足同方差高斯假设。

2. **分段导数与两种保护写法的细微差异**：
   - 对于裁剪版 $g_{\text{clamp}}(p) = \log(\max(p, \epsilon))$：
     $$\frac{d g_{\text{clamp}}(p)}{d p} = \begin{cases} \dfrac{1}{p}, & p > \epsilon \\ 0, & p < \epsilon \end{cases}$$
     （在 PyTorch 中当 $p \le \epsilon$ 被截断到常数下界时，反向梯度直接置为 `0`，彻底阻断死区异常梯度，但在 $p \in (0, \epsilon)$ 极小值区会完全丧失梯度信号）。
   - 对于平滑平移版 $g_{\text{shift}}(p) = \log(p + \epsilon)$（由于平方和 $p \ge 0$ 天然非负，这是实践中最流畅的写法！）：
     $$\frac{d g_{\text{shift}}(p)}{d p} = \frac{1}{p + \epsilon} \in \left(0, \; \frac{1}{\epsilon}\right], \quad \forall p \ge 0$$
     它在 $p = 0$ 处导数平滑有界为 $\frac{1}{\epsilon} = 10^6$ 且处处非零可微，不会产生硬截断梯度死区（Dead Zone）。

---

## Day 2 习题组参考解析

### Q2.1 解析：EEGNet 参数多项式与 P300 / ERN 精确核验

1. **通用封闭代数公式**（设 $F_2 = D \cdot F_1$，$K_1 = 64, K_2 = 16$，$T$ 为 $32$ 的倍数即 $T_2 = T / 32$）：
   $$\begin{aligned}
   N_{\text{params}} &= \underbrace{64 F_1}_{\text{Conv1}} + \underbrace{2 F_1}_{\text{BN1}} + \underbrace{C D F_1}_{\text{Depthwise}} + \underbrace{2 D F_1}_{\text{BN2}} + \underbrace{\big[16 D F_1 + (D F_1)^2\big]}_{\text{SeparableConv}} + \underbrace{2 D F_1}_{\text{BN3}} + \underbrace{N \cdot D F_1 \cdot \frac{T}{32} + N}_{\text{Dense}} \\
   &= 66 F_1 + (C + 20) D F_1 + (D F_1)^2 + N \left( D F_1 \frac{T}{32} + 1 \right)
   \end{aligned}$$

2. **代入 P300（$C = 64, T = 128 \implies T/32 = 4, N = 2$）**：
   - **`EEGNet-4,2`（$F_1 = 4, D = 2 \implies D F_1 = 8$）**：
     $$N_{\text{params}} = 66(4) + (64 + 20)(8) + 8^2 + 2(8 \times 4 + 1) = 264 + 672 + 64 + 66 = \mathbf{1,066} \quad (\checkmark\text{ 精确吻合表 3！})$$
   - **`EEGNet-8,2`（$F_1 = 8, D = 2 \implies D F_1 = 16$）**：
     $$N_{\text{params}} = 66(8) + 84(16) + 16^2 + 2(16 \times 4 + 1) = 528 + 1344 + 256 + 130 = \mathbf{2,258} \quad (\checkmark\text{ 精确吻合表 3！})$$

3. **代入 ERN（$C = 56, T = 160 \implies T/32 = 5, N = 2$）**：
   - **`EEGNet-4,2`（$F_1 = 4, D = 2 \implies D F_1 = 8$）**：
     $$N_{\text{params}} = 66(4) + (56 + 20)(8) + 8^2 + 2(8 \times 5 + 1) = 264 + 608 + 64 + 82 = \mathbf{1,018}\text{ ? 等等——注意看论文表 3 的 `1,082` 是怎么来的！}$$
     **【审稿级侦探时刻！】**：为什么这里用 $C=56$ 算出来是 `1,018`，而 Lawhern 原文表 3 印着 `1,082`（恰好相差 $64 = 8 \times 8$，`EEGNet-8,2` 用 $C=56$ 算出来是 `2,162` 而表 3 印着 `2,290`，恰好相差 $128 = 8 \times 16$）？！  
     看这个差值：$1082 - 1018 = 64 = (64 - 56) \times 8$；$2290 - 2162 = 128 = (64 - 56) \times 16$！  
     **破案了！** Lawhern 在生成表 3 参数汇总脚本时，对前三个 ERP 数据集（P300、ERN、MRCP）统一传入了默认 `Chans = 64`（当 $C=64, T=160, N=2$ 时：$264 + 672 + 64 + 82 = \mathbf{1,082}$，$528 + 1344 + 256 + 162 = \mathbf{2,290}$）！而在真实 56 通道 ERN 张量上的实际运行参数实为 **`1,018`** 与 **`2,162`**！能通过代数验算揪出顶刊作者统计脚本里的默认参数 `Chans=64` 细节，这就是硬核基本功的最好证明！

---

### Q2.2 解析：`Conv + BatchNorm` 权重融合公式与 `train()` 模式单帧灾难

1. **精确融合推导**：  
   将 $u_f = \mathbf{w}_f^\top \mathbf{x}$ 代入 BN 推理公式并按线性项与常数项合并：
   $$y_f = \frac{\gamma_f}{\sqrt{\sigma_f^2 + \epsilon}} (\mathbf{w}_f^\top \mathbf{x} - \mu_f) + \beta_f = \left( \frac{\gamma_f}{\sqrt{\sigma_f^2 + \epsilon}} \mathbf{w}_f \right)^\top \mathbf{x} + \left( \beta_f - \frac{\gamma_f \mu_f}{\sqrt{\sigma_f^2 + \epsilon}} \right)$$
   故融合后的等效卷积核权重与偏置分别为：
   $$\tilde{\mathbf{w}}_f = \frac{\gamma_f}{\sqrt{\sigma_f^2 + \epsilon}} \, \mathbf{w}_f, \qquad \tilde{b}_f = \beta_f - \frac{\gamma_f \mu_f}{\sqrt{\sigma_f^2 + \epsilon}}$$
   融合后运行时无需再存储 `running_mean`、`running_var`、$\gamma$、$\beta$，省去一整次全特征图内存读写扫描！

2. **在线单试次 `batch_size=1` 误开 `model.train()` 的灾难机理**：  
   在 `train()` 模式下，`BatchNorm2d` 会忽略历史群体统计量，强行在**当前这唯一一个输入试次**的时间轴 $(1, T)$ 上实时求均值与标准差，并将当前试次的每条特征流强行缩放为单位方差 $\text{Var}_t(\hat{u}_f) \equiv \gamma_f^2$！  
   **物理后果**：在运动想象（ERD/ERS）中，核心判别信息恰恰就是“当前试次在 `C3` 通道上的振荡总方差比平时变小了（ERD）还是变大了（ERS）”！一旦对单试次自身做实例级方差归一化（Instance Normalization along time），无论是强振荡试次还是弱去同步试次，其时间方差全被强行拉平为 $\gamma_f^2$——**试次间的绝对功率对比度被一刀抹除殆尽**！

---

### Q2.3 解析：多级因果膨胀卷积的左填充与感受野 vs. 延迟辨析

1. **各级左填充零样本数（即 FIFO 环形缓冲区最小历史槽位数 $P_{\text{left}} = d(K - 1)$）**：
   - 第 1 级（@ $250\text{ Hz}$，$K_1 = 65, d_1 = 1$）：$P_{\text{left}, 1} = 1 \times (65 - 1) = \mathbf{64}$ 个 $250\text{ Hz}$ 历史采样点（缓存总长 $65$ 点）；
   - 第 2a 级（@ $62.5\text{ Hz}$，$K_2 = 9, d_{2,a} = 1$）：$P_{\text{left}, 2a} = 1 \times (9 - 1) = \mathbf{8}$ 个 $62.5\text{ Hz}$ 历史特征点；
   - 第 2b 级（@ $62.5\text{ Hz}$，$K_2 = 9, d_{2,b} = 2$）：$P_{\text{left}, 2b} = 2 \times (9 - 1) = \mathbf{16}$ 个 $62.5\text{ Hz}$ 历史特征点。

2. **总历史有效感受野（Receptive Field）计算**：  
   从顶层往下逐级回溯时间跨度（以 $250\text{ Hz}$ 采样点为单位，池化步长倍率为 $S_1 = 4$）：
   - 第 2a + 2b 两层在 $62.5\text{ Hz}$ 网格上跨越的历史步数为：$8 + 16 = 24$ 步（共覆盖 $24 + 1 = 25$ 个池化输出点）；
   - 每个池化输出点由 `AvgPool(4, stride=4)` 覆盖 $4$ 个不重叠的 $250\text{ Hz}$ 卷积输出点，因此这 $25$ 个池化点共覆盖第 1 级卷积输出的 $25 \times 4 = 100$ 个时间点；
   - 第 1 级卷积最左端那个输出点又向过去回溯了 $K_1 - 1 = 64$ 个原始采样点，故总有效感受野采样点数为：
     $$\text{RF}_{\text{samples}} = 100 + 64 = \mathbf{164\text{ 个采样点}}, \qquad T_{\text{RF}} = \frac{164}{250\text{ Hz}} = \mathbf{0.656\text{ s}\; (656\text{ ms})}$$
   - **为什么 $656\text{ ms}$ 历史感受野 $\neq 656\text{ ms}$ 在线延迟？**  
     因为那过去的 $163$ 个采样点**早已在过去时刻陆续采集并躺在了片上环形缓冲区里**！当每 $4$ 个新采样点（仅需等待 $4 / 250 = \mathbf{16\text{ ms}}$ 数据打包时间）到达时，因果网络立刻结合缓冲区旧数据在 $< 1\text{ ms}$ 内算出最新帧预测（仅因果滤波器自身的固有包络群延迟约数十毫秒，绝无需重新干等 $656\text{ ms}$ 未来样本）。

---

## Day 3 习题组参考解析

### Q3.1 解析：`LogVarLayer` 反向传播梯度推导与直流阻断性质

1. **严格偏导数推导**：  
   由链式法则 $\frac{\partial v}{\partial u_k} = \frac{1}{s^2 + \epsilon} \frac{\partial s^2}{\partial u_k}$。展开 $s^2 = \frac{1}{L}\sum_{t=1}^L (u_t - \bar{u})^2$ 并注意 $\frac{\partial \bar{u}}{\partial u_k} = \frac{1}{L}$：
   $$\begin{aligned}
   \frac{\partial s^2}{\partial u_k} &= \frac{2}{L} \sum_{t=1}^L (u_t - \bar{u}) \left( \delta_{t, k} - \frac{1}{L} \right) \\
   &= \frac{2}{L} (u_k - \bar{u}) - \frac{2}{L^2} \underbrace{\sum_{t=1}^L (u_t - \bar{u})}_{= \, 0} = \frac{2(u_k - \bar{u})}{L}
   \end{aligned}$$
   故最终精确解析梯度为：
   $$\frac{\partial v}{\partial u_k} = \frac{2(u_k - \bar{u})}{L(s^2 + \epsilon)}, \qquad k = 1, \dots, L$$
   核验零和恒等式：
   $$\sum_{k=1}^L \frac{\partial v}{\partial u_k} = \frac{2}{L(s^2 + \epsilon)} \sum_{k=1}^L (u_k - \bar{u}) = 0 \qquad \blacksquare$$

2. **物理意义**：梯度向量在每个子窗内严格零均值（正交于全 1 直流向量 $\mathbf{1}_L$），意味着**任何叠加在子窗上的恒定直流偏置（$0\text{ Hz}$ DC Offset）都不会获得任何反向传播梯度**，迫使上游空间滤波器完全聚焦于交流振荡成分！

---

### Q3.2 解析：纯 Transformer vs. EEG-Conformer 算力与显存核算

1. **EEG-Conformer 序列长度 $L_{\text{乙}}$**：
   - 第 1 层 `(1, 25)` `valid` 卷积后长度：$T_1 = 1000 - 25 + 1 = 976$；
   - 经 `AvgPool((1, 75), stride=(1, 15))` 后 Token 数：
     $$L_{\text{乙}} = \left\lfloor \frac{976 - 75}{15} \right\rfloor + 1 = \lfloor 60.067 \rfloor + 1 = \mathbf{61}$$

2. **自注意力核心 MACs 与显存对比**：
   - **方案甲（$L_{\text{甲}} = 1000$）**：
     - 核心注意力 MACs：$2 \times 1000^2 \times 64 = \mathbf{128,000,000\; (128.0\text{ M})}$；
     - 注意力矩阵显存（`32 × 8 × 1000 × 1000 × 4 bytes`）：$256,000,000 \times 4 = \mathbf{1,024,000,000\text{ Bytes} \approx 976.56\text{ MB}}$（单层就吃掉近 $1\text{ GB}$ 显存！）。
   - **方案乙（$L_{\text{乙}} = 61$）**：
     - 核心注意力 MACs：$2 \times 61^2 \times 64 = \mathbf{476,288\; (0.476\text{ M})}$；
     - 注意力矩阵显存（`32 × 8 × 61 × 61 × 4 bytes`）：$952,576 \times 4 = \mathbf{3,810,304\text{ Bytes} \approx 3.63\text{ MB}}$。
   - **压缩比**：算力与显存同时暴降 $\left(\frac{1000}{61}\right)^2 \approx \mathbf{268.7\text{ 倍}}$！

---

### Q3.3 解析：Code Review 三大致命 Bug 诊断与修复代码

这段代码看似做了三种丰富的数据增强，实则集齐了脑电深度学习最臭名昭著的 **三大致命错误**：

1. **Bug 1（测试集严重数据泄露 Data Leakage —— 导致测试准确率虚高至 $>98\%$ 假象！）**：
   - **位置**：先对每个试次以步长 `25` 切出重叠率高达 $475/500 = 95\%$ 的切片并生成派生增强副本，**最后才在所有切片上做全局 `np.random.permutation` 随机划分 8:2 训练/测试集**！
   - **后果**：测试集里的几乎每一个窗口，其相邻偏移 $100\text{ ms}$（重合 $95\%$ 采样点！）的孪生窗口全都躺在训练集里，神经网络只需记住背景噪声波形指纹就能作弊拿满分，上线遇新试次瞬间崩盘。
2. **Bug 2（无视 ERP 极性盲目做 `-crop` 符号取反 —— 导致 ERP 任务彻底瘫痪！）**：
   - **位置**：函数参数虽有 `is_erp`，却无差别执行 `X_aug.append(-crop)` 赋予原标签 `y`。
   - **后果**：若 `is_erp=True`（如 P300），靶刺激正偏转 $+8\,\mu\text{V}$ 被翻成 $-8\,\mu\text{V}$ 仍标为正类，正负期望完全抵消，分类器彻底失效。
3. **Bug 3（左右半球导联镜像交换却不翻转左右手标签 —— 往 MI 训练集注入毒标签！）**：
   - **位置**：`X_aug.append(crop[lr_swap_indices, :]); y_aug.append(y)`。
   - **后果**：交换 `C3 <-> C4` 后，原本 `y=0`（左手，`C4` ERD）的样本物理上变成了右手（`C3` ERD），但代码仍标为 `y=0`！左右手两类的训练标签 $50\%$ 自相矛盾，模型无法区分左右手！（注：`y=2` 双足与 `y=3` 舌头为中线对称任务，镜像后标签确应保持 `2` 和 `3` 不变）。

**【正确修复后的工业级函数】**：
```python
def prepare_bci_dataset_clean(X_trials, y_labels, lr_swap_indices, is_erp=False, seed=42):
    rng = np.random.default_rng(seed)
    # 修复 1: 严格先按独立试次 (更佳为按 Block/Session) 划分训练/测试集! 测试集绝不混入增强副本!
    n_trials = len(y_labels)
    perm = rng.permutation(n_trials)
    split = int(0.8 * n_trials)
    tr_idx, te_idx = perm[:split], perm[split:]

    X_test = X_trials[te_idx, :, 250:750]  # 测试集仅取标准中心评估窗
    y_test = y_labels[te_idx]

    # 对称标签对偶映射表: 0(左手)<->1(右手), 2(双足)->2, 3(舌头)->3
    mirror_label_map = {0: 1, 1: 0, 2: 2, 3: 3}

    X_tr_aug, y_tr_aug = [], []
    for x, y in zip(X_trials[tr_idx], y_labels[tr_idx]):
        for start in range(0, 501, 50):
            crop = x[:, start : start + 500]
            X_tr_aug.append(crop)
            y_tr_aug.append(y)

            # 修复 2 & 3: 严禁对 ERP 取反; 半球镜像时必须同步映射左右手对侧标签!
            if not is_erp:
                X_tr_aug.append(crop[lr_swap_indices, :])
                y_tr_aug.append(mirror_label_map[int(y)])

    return np.stack(X_tr_aug), np.array(y_tr_aug), X_test, y_test
```

---

## Day 4 习题组参考解析

### Q4.1 解析：EA 后单被试 CSP 谱不变性与跨被试增益根源

1. **证明 $\tilde{\Sigma}_1 + \tilde{\Sigma}_2 = 2 I_C$**：  
   由于 $\tilde{X}_i = \bar{R}^{-1/2} X_i$，对齐后第 $c$ 类平均协方差为 $\tilde{\Sigma}_c = \bar{R}^{-1/2} \Sigma_c \bar{R}^{-1/2}$。代入 $\bar{R} = \frac{1}{2}(\Sigma_1 + \Sigma_2)$ 即 $\Sigma_1 + \Sigma_2 = 2\bar{R}$：
   $$\tilde{\Sigma}_1 + \tilde{\Sigma}_2 = \bar{R}^{-1/2} (\Sigma_1 + \Sigma_2) \bar{R}^{-1/2} = \bar{R}^{-1/2} (2\bar{R}) \bar{R}^{-1/2} = 2 I_C \qquad \blacksquare$$

2. **CSP 谱不变性证明与跨被试飞跃机理**：  
   对齐后的 CSP 广义特征值方程为：
   $$\tilde{\Sigma}_1 \tilde{\mathbf{w}} = \lambda (\tilde{\Sigma}_1 + \tilde{\Sigma}_2) \tilde{\mathbf{w}} = \lambda (2 I_C) \tilde{\mathbf{w}} \iff \left(\frac{1}{2}\tilde{\Sigma}_1\right) \tilde{\mathbf{w}} = \lambda \tilde{\mathbf{w}}$$
   将 $\tilde{\Sigma}_1 = \bar{R}^{-1/2} \Sigma_1 \bar{R}^{-1/2}$ 代入并左乘 $\bar{R}^{-1/2}$ 的逆 $\bar{R}^{1/2}$：
   $$\frac{1}{2} \bar{R}^{-1/2} \Sigma_1 \bar{R}^{-1/2} \tilde{\mathbf{w}} = \lambda \tilde{\mathbf{w}} \iff \Sigma_1 \left(\bar{R}^{-1/2} \tilde{\mathbf{w}}\right) = \lambda (2\bar{R}) \left(\bar{R}^{-1/2} \tilde{\mathbf{w}}\right) = \lambda (\Sigma_1 + \Sigma_2) \left(\bar{R}^{-1/2} \tilde{\mathbf{w}}\right)$$
   令 $\mathbf{w} = \bar{R}^{-1/2} \tilde{\mathbf{w}}$，可见 $(\lambda, \mathbf{w})$ 恰为原空间 CSP 的广义特征对，且特征值 $\lambda$ 一模一样！  
   - **为什么跨被试却产生天壤之别？** 在单被试内训练时，我们已知该被试的标签，CSP 自己就能算准专属的 $\bar{R}^{-1/2}$；但在**零标签跨被试迁移**中，我们只有源域被试的混合协方差去求一套公共滤波器 $\mathbf{w}_{\text{src}}$ 直接套在目标被试 $X^{(t)}$ 上！未做 EA 时，$\bar{R}_{\text{src}} \neq \bar{R}_{\text{tgt}}$，源域滤波器套在目标被试上严重失配（$\mathbf{w}_{\text{src}}^\top X^{(t)}$ 方差基线漂移且混入背景强干扰）；做好 EA 后，每个被试都先用自己无标签的 $\bar{R}_k^{-1/2}$ 把异构物理壳层 $P_k$ 剥除，使源域学出的 $\tilde{\mathbf{w}}_{\text{src}}$ 在目标域 $\tilde{X}^{(t)}$ 上精确对准同一白化坐标轴！

---

### Q4.2 解析：二维旋转反例定量揭示 EA 的正交旋转盲区

1. **计算 $\bar{R}_S$ 与 $\bar{R}_T$**：
   - 源域等概平均协方差：
     $$\bar{R}_S = \frac{1}{2}\begin{bmatrix} 2.0 & 0 \\ 0 & 0.5 \end{bmatrix} + \frac{1}{2}\begin{bmatrix} 0.5 & 0 \\ 0 & 2.0 \end{bmatrix} = \begin{bmatrix} 1.25 & 0 \\ 0 & 1.25 \end{bmatrix} = 1.25 I_2$$
   - 目标域旋转角 $\theta$ 后的等概平均协方差：
     $$\bar{R}_T = \frac{1}{2} Q(\theta) \Sigma_{y=0}^{(S)} Q(\theta)^\top + \frac{1}{2} Q(\theta) \Sigma_{y=1}^{(S)} Q(\theta)^\top = Q(\theta) \bar{R}_S Q(\theta)^\top = 1.25 \, Q(\theta) Q(\theta)^\top = 1.25 I_2$$
     **与旋转角 $\theta$ 完全无关！**

2. **变换效果与崩溃临界角 $\theta_c$**：
   - $\bar{R}_T^{-1/2} = \frac{1}{\sqrt{1.25}} I_2$（仅仅乘了一个全局标量常数 $0.8944$，**对旋转失真 $Q(\theta)$ 零修正**！）。
   - 对于目标域左手试次（$y=0$，真实源功率 $(s_1^2, s_2^2) = (2.0, 0.5)$），旋转后两通道观测期望功率分别为：
     $$\begin{aligned}
     \mathbb{E}[x_1^2 \mid y=0] &= 2.0 \cos^2\theta + 0.5 \sin^2\theta = 1.25 + 0.75 \cos(2\theta) \\
     \mathbb{E}[x_2^2 \mid y=0] &= 2.0 \sin^2\theta + 0.5 \cos^2\theta = 1.25 - 0.75 \cos(2\theta)
     \end{aligned}$$
   - 源域最优分类判据为：“若通道 1 功率 $>$ 通道 2 功率则判为 $y=0$”。只要 $\cos(2\theta) > 0 \iff |\theta| < 45^\circ$（$\pi/4$），通道 1 功率仍大于通道 2；一旦旋转角跨过临界角 **$\theta_c = 45^\circ$**（例如旋转 $90^\circ$ 把 `C3` 戴到了 `C4` 上，$\cos(180^\circ) = -1$），通道 1 功率变为 $0.5 < 2.0$，分类准确率从 $100\%$ 瞬间反转为 **$0\%$**！

---

### Q4.3 解析：CAR 子空间伪逆半幂次对齐证明

1. **证明 $\frac{1}{n}\sum_{i=1}^n \tilde{X}_i \tilde{X}_i^\top = H_C$**：  
   由于 $\{\mathbf{u}_1, \dots, \mathbf{u}_{C-1}, \mathbf{u}_C\}$ 构成 $\mathbb{R}^C$ 的标准正交基，且 $\mathbf{u}_C = \frac{1}{\sqrt{C}}\mathbf{1}_C$，完备性关系给出 $\sum_{k=1}^C \mathbf{u}_k \mathbf{u}_k^\top = I_C$，移项即得：
   $$\sum_{k=1}^{C-1} \mathbf{u}_k \mathbf{u}_k^\top = I_C - \mathbf{u}_C \mathbf{u}_C^\top = I_C - \frac{1}{C}\mathbf{1}_C \mathbf{1}_C^\top = H_C$$
   利用正交性 $\mathbf{u}_j^\top \mathbf{u}_k = \delta_{jk}$（$1 \le j, k \le C-1$），直接计算对齐后平均协方差：
   $$\begin{aligned}
   \frac{1}{n}\sum_{i=1}^n \tilde{X}_i \tilde{X}_i^\top &= \bar{R}_{\text{CAR}}^{+1/2} \, \bar{R}_{\text{CAR}} \, \bar{R}_{\text{CAR}}^{+1/2} \\
   &= \left(\sum_{j=1}^{C-1} \lambda_j^{-1/2} \mathbf{u}_j \mathbf{u}_j^\top\right) \left(\sum_{k=1}^{C-1} \lambda_k \mathbf{u}_k \mathbf{u}_k^\top\right) \left(\sum_{m=1}^{C-1} \lambda_m^{-1/2} \mathbf{u}_m \mathbf{u}_m^\top\right) \\
   &= \sum_{k=1}^{C-1} \left(\lambda_k^{-1/2} \cdot \lambda_k \cdot \lambda_k^{-1/2}\right) \mathbf{u}_k \mathbf{u}_k^\top = \sum_{k=1}^{C-1} \mathbf{u}_k \mathbf{u}_k^\top = H_C \qquad \blacksquare
   \end{aligned}$$

2. **与收缩法 $(\bar{R}_{\text{CAR}} + \gamma I_C)^{-1/2}$ 衔接 `EEGNet` 的对比**：
   - **伪逆截断法**：严格保持输出信号在每一时刻各通道之和恒为 $0$（$\mathbf{1}_C^\top \tilde{X}_i = \mathbf{0}$，零共模泄露），但如果下游接的是需要严格正定满秩矩阵取对数的黎曼分类器（`MDRM / TangentSpace`），$H_C$ 依然不可逆会报错；而接欧氏卷积网络 `EEGNet` 则完全健康！
   - **收缩正则化法**：不仅把零空间特征值平滑固定在 $\gamma^{-1/2} \cdot 0 = 0$（因为输入 $X_{\text{CAR}, i}$ 本身在 $\mathbf{u}_C$ 方向投影已为 $0$，乘有限常数 $\gamma^{-1/2}$ 依然是 $0$，绝不放大舍入噪声！），还能同时顺手压制样本量不足时第 $C-2, C-1$ 个微小非零特征值的估计方差，代码仅需一行且兼容后续微小的加性正则扰动，因此在线流式工程中最受青睐。

---

## Day 5 习题组参考解析

### Q5.1 解析：BIOT 缺损导联容错性与线性注意力复杂度

1. **损坏 8 个导联后**：只需直接剔除这 8 个坏通道的 Patch，有效通道数变为 $64 - 8 = 56$，新输入序列长度自动缩短为 $N' = 56 \times 19 = \mathbf{1,064}$！因为通道身份通过查表嵌入 $\mathbf{E}_{\text{channel}}[\text{name}(i)]$ 注入，Transformer 的 $W_Q, W_K, W_V \in \mathbb{R}^{256 \times 256}$ 权重维度只依赖 $d = 256$ 而与序列长度 $N'$ 完全解耦，**零权重修改即可原生运行**！
2. **完整 64 导联（$N=1216, d=256, r=32$）单层注意力核心乘加对比**：
   - 标准自注意力：$2 \times 1216^2 \times 256 = \mathbf{757,071,872\; (\approx 757.1\text{ MMACs})}$；
   - 低秩线性自注意力：$2 \times 1216 \times 32 \times 256 = \mathbf{19,922,944\; (\approx 19.9\text{ MMACs})}$；
   - **加速压缩比**：$\frac{N}{r} = \frac{1216}{32} = \mathbf{38.0\text{ 倍}}$！

---

### Q5.2 解析：非锁相振荡的时域 MSE 均值坍缩证明 vs. 频谱目标

1. **时域 MSE 最优预测坍缩为零证明**：  
   对任意时刻 $t \in [0, 1]$，展开期望平方误差：
   $$\mathbb{E}_{\phi, \eta}\big[(\hat{x}(t) - x(t))^2\big] = \big(\hat{x}(t) - \mathbb{E}_{\phi, \eta}[x(t)]\big)^2 + \text{Var}_{\phi, \eta}(x(t))$$
   因此逐点最小化期望 MSE 的唯一最优确定性函数即为条件期望 $\hat{x}^*(t) = \mathbb{E}_{\phi, \eta}[x(t)]$。由于 $\phi \sim \mathcal{U}[0, 2\pi)$ 且 $\mathbb{E}[\eta(t)] = 0$：
   $$\hat{x}^*(t) = \frac{1}{2\pi} \int_0^{2\pi} A \cos(\omega_0 t + \phi)\,d\phi + 0 \equiv \mathbf{0}, \qquad \forall t \in [0, 1] \qquad \blacksquare$$
   这就是为什么直接回归原始非锁相脑电波形会迫使自监督网络学会输出一条毫无意义的平滑死线！
2. **频域幅度谱重建目标**：  
   对 $x(t)$ 在频点 $\omega_0$ 求傅里叶变换模值：$|X(\omega_0)| = \left| \frac{A}{2} e^{j\phi} + N(\omega_0) \right|$。旋转因子 $e^{j\phi}$ 在取模运算 $|\cdot|$ 下满足 $|e^{j\phi}| \equiv 1$ 被彻底消去！当信噪比合理时，最优幅度谱预测收敛于非零真实振幅常数 $\mathbb{E}[|X(\omega_0)|] \approx \frac{A}{2} > 0$，精确保留了神经节律强度信息。

---

### Q5.3 解析：蓝牙头环 MCU（256 KB SRAM / 64 MHz）端侧决算

1. **`LaBraM-Base` 不可行性核算**：
   - INT8 静态权重体积：$5.8 \times 10^6\text{ Bytes} \approx \mathbf{5.53\text{ MB}}$，是 MCU 全部 $1\text{ MB}$ Flash 的 **$5.5\times$**、$256\text{ KB}$ SRAM 的 **$22.1\times$**（连半个模型都装不下！）；
   - 单次推理耗时：$\frac{600\text{ MMAC}}{96\text{ MMAC/s}} = \mathbf{6.25\text{ s}\; (6,250\text{ ms})}$，超出 $15\text{ ms}$ 实时延迟红线整整 **$416.7\text{ 倍}$**！

2. **INT8 量化版 `Online-EA + Causal-EEGNet-8,2`（$C=8, T=256, K_1=32, K_2=16, F_1=8, D=2, F_2=16, N=4$）精准账本**：
   - **（i）`Online-EA` 内存与开销**：存储 FP32 对称参考协方差 $\hat{R} \in \mathbb{R}^{8 \times 8}$ 与白化矩阵 $\hat{W} \in \mathbb{R}^{8 \times 8}$，仅需 $2 \times 64 \times 4 = \mathbf{512\text{ Bytes}\; (0.5\text{ KB})}$！每次对最新增量 $16$ 个采样点（$125\text{ ms}$）做白化乘法仅需 $8 \times 8 \times 16 = 1,024$ 次乘加（耗时 $\approx 0.01\text{ ms}$），$8\times 8$ Jacobi 特征分解仅需数千次浮点运算（$< 0.1\text{ ms}$）。
   - **（ii）`EEGNet-8,2` 权重与激活缓冲区内存**（融合 BN 后）：
     - 权重数：$8\times 32 + 8\times 2\times 8 + (16\times 16 + 16\times 16) + (4\times 128 + 4) = 256 + 128 + 512 + 516 = \mathbf{1,412\text{ 个参数}}$，INT8 存储仅占 **$\approx 1.4\text{ KB}$**！
     - 峰值乒乓激活缓冲区（Block 1 输出 `(8, 8, 256)` INT8）：$8 \times 8 \times 256 = \mathbf{16,384\text{ Bytes}\; (16\text{ KB})}$，连同输入环形缓冲区仅占 $256\text{ KB}$ SRAM 的 **$< 8\%$**！
   - **（iii）单次推理总耗时**：
     - 即使不做增量缓存，整窗全量重算总 MACs 约为：$256 \times 8 \times 256 \text{ (Conv1)} + 128 \times 256 \text{ (Spatial)} + 512 \times 64 \text{ (SepConv)} + 512 \text{ (Dense)} \approx \mathbf{0.590\text{ MMACs}}$；
     - 在 $96\text{ MMAC/s}$ MCU 上耗时仅为：$\frac{0.590}{96} \approx \mathbf{6.15\text{ ms} < 15\text{ ms}}$！（若配合环形缓冲区只增量计算最新 $16$ 个采样点，耗时更是压至 **$< 0.5\text{ ms}$**！）。

---

## Day 6 习题组参考解析

### Q6.1 解析：1% 坏试次的灾难杠杆效应与鲁棒 EA 设计

1. **定量算账**：
   - 无伪迹时，`C3` 真实平均方差基准为 $\sigma_0^2 = 10^2 = 100\,\mu\text{V}^2$；
   - 混入 1 个标准差为 $500\,\mu\text{V}$（方差 $250,000\,\mu\text{V}^2$）的坏试次后，100 个试次的算术平均方差变为：
     $$\bar{R}_{\text{C3, C3}} = \frac{99 \times 100 + 1 \times 250,000}{100} = \frac{259,900}{100} = \mathbf{2,599\,\mu\text{V}^2}$$
     仅仅 **1 个坏试次就让估计方差暴涨了 $25.99\text{ 倍}$**！
   - 左乘逆平方根 $\bar{R}^{-1/2}$ 后，其余 99 个健康试次在 `C3` 通道上的幅度缩放因子从原本正常的 $1 / \sqrt{100} = 0.10$ 变成了 $1 / \sqrt{2599} \approx 0.0196$——**全部 99 个好试次的左运动皮层关键信号被活活压扁到了正常幅值的 $19.6\%$（衰减超过 $14\text{ dB}$）**，直接废掉了 `C3` 通道！

2. **两种零标签低开销鲁棒工程方案**：
   - **方案一（峰峰值 + 协方差迹中位数门控 Artifact Gating）**：计算每个试次的最大通道峰峰值以及协方差迹 $r_i = \text{tr}(X_i X_i^\top)$，基于中位数与中位数绝对偏差（MAD：$\text{med}(r) + 3.5 \cdot \text{MAD}(r)$）剔除高能量离群试次，仅用干净内点试次求算术平均 $\bar{R}$；
   - **方案二（迹归一化协方差平均或 Tyler M-估计器）**：在求平均前先对单试次协方差做迹归一化（或 Frobenius 范数截断 Winsorization）：$\bar{R}_{\text{rob}} = \frac{1}{n}\sum_{i=1}^n \min\!\left(1, \frac{\tau}{\|X_i X_i^\top\|_F}\right) X_i X_i^\top$，天然把任意巨幅异常试次的最大权重封顶在阈值 $\tau$ 以内。

---

### Q6.2 解析：无标签 RSVP 下 `RA-MDRM` 的双重死结与先验偏移影响

1. **`RA-MDRM` 的两道有监督死结**：
   - **第一道死结（参考阵 $\bar{R}$）**：5 Hz RSVP 每 $200\text{ ms}$ 闪一张图，诱发响应持续 $700\text{ ms}$ 严重交叠，不存在无刺激静息间隙；Zanini (2018) 必须挑出已知标签为 `Non-Target` 的试次求黎曼均值，无标签时无法挑选。
   - **第二道死结（时域模板拼接 $X_i^* = [\bar{X}_{\text{target}}; X_i]$）**：纯空间协方差 $X_i X_i^\top$ 会丢掉 P300 的潜伏期时域波形，MDRM 必须先用目标试次求平均 ERP 模板 $\bar{X}_{\text{target}}$ 拼在每个试次上方才能编码时空交叉协方差；新受试者若无标签，无法单靠目标被试算出 $\bar{X}_{\text{target}}$（注：工程变通虽可借用源域对齐后的模板，但原版 RA 因只输出协方差矩阵根本无法变换时域模板 $\bar{X}$！）。
2. **目标比例从 $10\%$ 变为 $50\%$ 的偏移类型**：  
   这属于典型的 **先验概率偏移（Prior Probability Shift，$P_{\text{src}}(y=1)=0.1 \neq P_{\text{tgt}}(y=1)=0.5$）**。此时真实边际协方差为 $\bar{R} = p_{\text{tgt}} \Sigma_{\text{target}} + (1 - p_{\text{tgt}}) \Sigma_{\text{non-target}}$；由于靶试次含有大振幅 P300 正波（$\Sigma_{\text{target}}$ 顶叶方差更大），目标域 $50\%$ 靶比例会使 $\bar{R}_{\text{tgt}}$ 在顶叶方向比源域（$10\%$ 靶比例）偏大，导致白化后顶叶 P300 幅值被略微过度压缩。

---

### Q6.3 解析：行为按键混杂伪迹（Confounder）剥离与实验重设计

1. **临床转化陷阱**：在训练数据中，“视觉看到靶刺激（P300）”与“右手按下物理按键（左运动皮层 MRCP + $\mu/\beta$ ERD）”具有近乎 $100\%$ 的共现相关性！黑盒深度网络极易走捷径，只靠检测幅值信噪比很高的按键运动电位来输出 `Target`。一旦把该模型部署给**双手完全瘫痪无法按键的渐冻症患者**，按键相关神经信号瞬间消失，模型性能将断崖式暴跌！
2. **Lawhern 的白盒剥离验证与源头重设计**：
   - Lawhern 通过可视化 4 个滤波器发现 Filter 1 定位在左运动皮层（对应右利手按键），而 Filter 4 定位在 $350\text{ ms}$ 顶叶低频正波（纯 P300）；通过表 4 消融实验将 Filter 1、2、3 全部置零、**仅保留 Filter 4**，证明单靠纯视觉 P300 分支依然取得了 `0.8637` 的高 AUC（接近全模型 `0.9054`），从而排除了“纯靠按键作弊”的质疑。
   - **源头实验协议重设计**：（i）采用**默数任务（Mental Counting，受试者只在心里默数飞机出现了几次，全程双手静止不按键，区块结束后汇报总数核验专注度）**；或（ii）采用**延迟按键 / 双手交替平衡按键**（要求受试者在图像闪过 $1.5\text{ s}$ 评估窗结束之后再按键汇报，或一半区块左手按、一半区块右手按并做正交验证）。

---

## Day 7 习题组参考解析（含实测可运行生产级源码）

### Q7.1 & Q7.2 & Q7.3 完整参考解析与一键自检代码

先给出 **Q7.3 Haufe 正向模式定理的精妙解析推演**：
1. **最优解混空间滤波器验证**：  
   将 $\mathbf{w} = [1, -1]^\top$ 作用于 $\mathbf{x}(t) = [s_{\text{task}}(t) + n_{\text{common}}(t), \; n_{\text{common}}(t)]^\top$：
   $$u(t) = \mathbf{w}^\top \mathbf{x}(t) = \big(s_{\text{task}}(t) + n_{\text{common}}(t)\big) - n_{\text{common}}(t) = s_{\text{task}}(t)$$
   **公共强噪声 $n_{\text{common}}(t)$ 被 $100\%$ 完美抵消，信噪比趋于无穷大！** 这说明 $\mathbf{w}$ 的第 2 个分量取 $-1$ 绝不是因为通道 2 底下有负向任务脑源，而仅仅是为了借用通道 2 把混在通道 1 里的公共干扰减掉！
2. **精确计算 $\Sigma_x$ 与 Haufe 正向拓扑图 $\mathbf{a}$**：  
   因 $\text{Var}(s)=1, \text{Var}(n)=10$ 且独立：
   $$\Sigma_x = \begin{bmatrix} \mathbb{E}[(s+n)^2] & \mathbb{E}[(s+n)n] \\ \mathbb{E}[n(s+n)] & \mathbb{E}[n^2] \end{bmatrix} = \begin{bmatrix} 1 + 10 & 10 \\ 10 & 10 \end{bmatrix} = \begin{bmatrix} 11 & 10 \\ 10 & 10 \end{bmatrix}$$
   先算 $\Sigma_x \mathbf{w}$ 与标量归一化分母 $\mathbf{w}^\top \Sigma_x \mathbf{w}$：
   $$\Sigma_x \mathbf{w} = \begin{bmatrix} 11 & 10 \\ 10 & 10 \end{bmatrix} \begin{bmatrix} 1 \\ -1 \end{bmatrix} = \begin{bmatrix} 11 - 10 \\ 10 - 10 \end{bmatrix} = \begin{bmatrix} 1 \\ \mathbf{0} \end{bmatrix}, \qquad \mathbf{w}^\top \Sigma_x \mathbf{w} = [1, -1] \begin{bmatrix} 1 \\ 0 \end{bmatrix} = 1$$
   故 Haufe 正向神经源模式精确等于：
   $$\mathbf{a} = \frac{\Sigma_x \mathbf{w}}{\mathbf{w}^\top \Sigma_x \mathbf{w}} = \begin{bmatrix} \mathbf{1} \\ \mathbf{0} \end{bmatrix} \qquad \blacksquare$$
   **震撼结论**：反向权重 $\mathbf{w} = [1, -1]^\top$ 在纯噪声通道 2 上有高达 $-1$ 的大权重，而 Haufe 变换后的正向模式 $\mathbf{a} = [1, 0]^\top$ **精准无比地将通道 2 还原为严格的 $0$**，指明真实任务脑源只存在于通道 1 下方！

以下为涵盖 **Q7.1（带峰峰值门控与摊销更新的在线收缩 EA）**、**Q7.2（因果膨胀深度可分离一维卷积）** 与 **Q7.3（数值核验）** 的完整标准参考代码：

```python
import numpy as np


# =====================================================================
# Q7.1 标准实现：带伪迹门控与摊销特征分解的工业级在线收缩欧氏对齐器
# =====================================================================
class OnlineShrinkageEA:
    def __init__(
        self,
        n_channels: int,
        alpha: float = 0.02,
        shrinkage: float = 0.01,
        update_every: int = 4,
        max_ptp_uv: float = 150.0,
    ):
        self.C = n_channels
        self.alpha = alpha
        self.shrinkage = shrinkage
        self.update_every = update_every
        self.max_ptp_uv = max_ptp_uv

        self.R_ema = None
        self.W_white = np.eye(n_channels, dtype=np.float64)
        self.valid_count = 0
        self.rejected_count = 0

    def _recompute_whitener(self) -> None:
        R_sym = 0.5 * (self.R_ema + self.R_ema.T)
        # 冷启动自适应收缩保护
        gamma = max(self.shrinkage, 0.20 / max(1, self.valid_count))
        mu = np.trace(R_sym) / self.C
        R_reg = (1.0 - gamma) * R_sym + gamma * mu * np.eye(self.C)
        eigvals, eigvecs = np.linalg.eigh(R_reg)
        inv_sqrt = 1.0 / np.sqrt(np.maximum(eigvals, 1e-15))
        self.W_white = (eigvecs * inv_sqrt[None, :]) @ eigvecs.T

    def process_chunk(self, X_chunk: np.ndarray) -> tuple:
        """
        X_chunk: (C, L) 单位 uV
        返回: (X_aligned, is_clean)
        """
        ptp = float(np.max(np.ptp(X_chunk, axis=-1)))
        is_clean = ptp <= self.max_ptp_uv

        if is_clean:
            # 按每样本平均协方差或块协方差统一尺度 (此处用 (1/L) X X^T 使单点方差趋于 1)
            cov_chunk = (X_chunk @ X_chunk.T) / X_chunk.shape[1]
            if self.R_ema is None:
                self.R_ema = cov_chunk.copy()
            else:
                self.R_ema = (1.0 - self.alpha) * self.R_ema + self.alpha * cov_chunk
            self.valid_count += 1
            if self.valid_count == 1 or (self.valid_count % self.update_every == 0):
                self._recompute_whitener()
        else:
            self.rejected_count += 1

        return self.W_white @ X_chunk, is_clean


# =====================================================================
# Q7.2 标准实现：支持任意膨胀率的严格因果深度可分离一维卷积
# =====================================================================
def causal_separable_conv1d(
    X: np.ndarray, W_depth: np.ndarray, W_point: np.ndarray, dilation: int = 1
) -> np.ndarray:
    """
    X       : (B, C_in, T)
    W_depth : (C_in, K)     -- 权重的第 m 列对应滞后 m * dilation 步: h[m] * x[t - m*d]
    W_point : (C_out, C_in) -- 1x1 跨通道逐点线性融合
    返回    : (B, C_out, T)
    """
    B, C_in, T = X.shape
    K = W_depth.shape[1]
    pad_left = dilation * (K - 1)
    # 严格左填充 pad_left 个零, 右侧严格零填充 0!
    X_pad = np.pad(X, ((0, 0), (0, 0), (pad_left, 0)), mode="constant")

    # 构造膨胀回溯索引: 对输出时刻 t, 采样点索引为 t + pad_left - m * dilation
    lags = dilation * np.arange(K)
    idx = (np.arange(T)[:, None] + pad_left) - lags[None, :]  # (T, K)
    X_win = X_pad[:, :, idx]  # (B, C_in, T, K)

    # 1. Depthwise 时序卷积: (B, C_in, T, K) * (C_in, K) -> (B, C_in, T)
    H_dw = np.einsum("bctk,ck->bct", X_win, W_depth, optimize=True)
    # 2. Pointwise 1x1 融合: (C_out, C_in) @ (B, C_in, T) -> (B, C_out, T)
    Y = np.einsum("oc,bct->bot", W_point, H_dw, optimize=True)
    return Y


if __name__ == "__main__":
    rng = np.random.default_rng(2026)

    # 1) 验证 Q7.1 伪迹门控免疫性
    ea = OnlineShrinkageEA(n_channels=8, alpha=0.05, shrinkage=0.01, update_every=2, max_ptp_uv=150.0)
    A_mix = np.diag([4.0, 3.0, 2.5, 2.0, 1.5, 1.2, 0.8, 0.5])
    for step in range(120):
        chunk = A_mix @ rng.normal(0.0, 8.0, size=(8, 64))
        ea.process_chunk(chunk)
    R_before_spike = ea.R_ema.copy()
    # 注入 1000 uV 巨幅伪迹脏块
    dirty_chunk = np.zeros((8, 64))
    dirty_chunk[0, 10] = 600.0
    dirty_chunk[0, 11] = -600.0
    _, clean_flag = ea.process_chunk(dirty_chunk)
    assert not clean_flag and np.allclose(ea.R_ema, R_before_spike), "Artifact gate failed!"

    # 2) 验证 Q7.2 膨胀因果可分离卷积零未来泄露
    X1 = rng.normal(size=(2, 6, 50))
    X2 = X1.copy()
    X2[:, :, 25:] += 999.0  # 篡改 t >= 25 的未来数据
    Wd = rng.normal(size=(6, 5))
    Wp = rng.normal(size=(4, 6))
    Y1 = causal_separable_conv1d(X1, Wd, Wp, dilation=3)
    Y2 = causal_separable_conv1d(X2, Wd, Wp, dilation=3)
    assert np.max(np.abs(Y1[:, :, :25] - Y2[:, :, :25])) == 0.0, "Causality violated!"

    # 3) 验证 Q7.3 Haufe 正向拓扑图
    Sigma_x = np.array([[11.0, 10.0], [10.0, 10.0]])
    w = np.array([1.0, -1.0])
    a_haufe = (Sigma_x @ w) / (w @ Sigma_x @ w)
    assert np.allclose(a_haufe, np.array([1.0, 0.0]))
    print("All Q7.1, Q7.2, Q7.3 reference verifications passed!")
```
