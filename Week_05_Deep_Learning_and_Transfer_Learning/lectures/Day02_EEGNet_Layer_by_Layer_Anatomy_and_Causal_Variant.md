# 第 5 周 · Day 2 讲义：EEGNet 逐层解剖、单标量级参数核算与实时因果流式（Causal Streaming）改造

> **预计学习时间**：2.0–2.5 小时（讲义精读 100 分钟 + 当日课后题 40 分钟）  
> **前置基础**：Day 1 时空解耦原理与 ShallowConvNet、第 2 周线性相位/因果 FIR 滤波器与 FFT 谱分析、第 3 周 Haufe 正向空间模式变换  
> **核心学术参考**：Lawhern et al. (2018), *EEGNet: a compact convolutional neural network for EEG-based brain–computer interfaces*, **Journal of Neural Engineering**, 15(5), 056013; Chollet (2017), *Xception: Deep Learning with Depthwise Separable Convolutions*, **CVPR**; Haufe et al. (2014), **NeuroImage**.

---

## 一、EEGNet 的历史坐标：为什么它是脑机接口深度学习的“基准宪法”？

在 Day 1 的结尾我们看到：ShallowConvNet 为振荡信号量身定制了平方对数能量层，却牺牲了 P300/ERN 等锁相诱发电位（ERP）的幅度极性；DeepConvNet 虽具备通用性，却背负着二十多万参数，在每名受试者仅有 200 个试次的场景下举步维艰。

2018 年，美国陆军研究实验室（US Army Research Laboratory, ARL）的 Vernon J. Lawhern 等人在 *Journal of Neural Engineering* 发表了 **EEGNet**。这篇论文之所以成为迄今为止 BCI 深度学习领域引用最高、工业界必跑的第一基线（Baseline），是因为它同时做到了三件事：
1. **极致紧凑（Ultra-Compact）**：利用**深度卷积（Depthwise Convolution）**与**深度可分离卷积（Depthwise Separable Convolution）**，将四分类运动想象模型的总参数量从 DeepConvNet 的 $15\text{–}27\text{ 万}$、ShallowConvNet 的 $4.06\text{ 万}$，暴砍两个数量级至惊人的 **$1,716 \sim 2,908$ 个标量参数**（装进一颗几块钱的 ARM Cortex-M4 单片机 SRAM 甚至绰绰有余，权重仅占 $\sim 7\text{–}11\text{ KB}$ FP32 或 $< 3\text{ KB}$ INT8）！
2. **跨范式大一统（Cross-Paradigm Generalization）**：同一套网络结构不改一行代码，在 **P300、反馈错误相关负波（ERN）、运动相关皮层电位（MRCP）以及感觉运动节律（SMR）** 四大横跨“锁相波形 + 非锁相振荡”的范式上全面匹敌甚至超越各自领域的传统冠军算法（xDAWN+RG 与 FBCSP）。
3. **神经生理可解释性（Neurophysiological Interpretability）**：通过限制跨特征图连接，使每一个空间滤波器严格绑定在唯一一个时域频带滤波器之上，彻底打开了深度学习的黑箱。

---

## 二、EEGNet-8,2 逐层精密解剖与单标量级参数账本

在工程面试与自己复现论文时，“大概知道有几层卷积”是远远不够的——你必须能够精确写出每一层输入输出的四维张量形状 `(Batch, Filters, Height, Width)`，并把参数算准到**个位数**！

设输入脑电试次具有 $C$ 个导联、$T$ 个采样点（采样率 $F_s$），重塑为 `(1, C, T)`（这里借用二维卷积框架，将 $C$ 视为高度维 Height、$T$ 视为宽度维 Width、初始特征图通道数为 $1$）。标准配置记为 **`EEGNet-F_1, D`**，最常用的黄金默认值为 **$F_1 = 8, D = 2, F_2 = F_1 \times D = 16$**，且**所有卷积层均不设偏置项（`bias=False`，因紧跟 BatchNorm 中心化，偏置完全冗余）**，仅最后一层 Softmax 全连接分类器保留偏置 `bias=True`。

```mermaid
flowchart LR
    IN["输入张量\n(1, C, T)"] --> B1_T["Block 1: 时域卷积\nConv2D(1->F1, 1 x K1)\n[FIR 选频滤波器组]\n输出: (F1, C, T)"]
    B1_T --> B1_S["Block 1: 深度空间卷积\nDepthwiseConv2D(C x 1)\ngroups=F1, D 个空间核/频带\n范数约束 ||w||_2 <= 1\n输出: (D*F1, 1, T)"]
    B1_S --> B1_P["BN + ELU + AvgPool(1, 4)\n+ Dropout\n采样率降至 Fs/4\n输出: (D*F1, 1, T//4)"]
    B1_P --> B2_DW["Block 2: 可分离卷积(上)\nDepthwise(1 x 16, groups=D*F1)\n[~500ms 逐通道时序摘要]\n输出: (D*F1, 1, T//4)"]
    B2_DW --> B2_PW["Block 2: 可分离卷积(下)\nPointwise Conv(1 x 1)\n[跨频带-空间特征最优融合]\n输出: (F2, 1, T//4)"]
    B2_PW --> B2_P["BN + ELU + AvgPool(1, 8)\n+ Dropout\n总时间降采样 32 倍\n输出: (F2, 1, T//32)"]
    B2_P --> CLS["Flatten + Dense(N)\n最大范数约束 <= 0.25\nSoftmax 输出 N 类概率"]
```

### 1. Block 1：频带专属空间滤波提取器（物理灵魂层）

- **Step 1.1 时域选频卷积 `Conv2D(1 -> F_1, kernel=(1, K_1), padding='same', bias=False)` + `BatchNorm(F_1)`**
  - **核长度物理准则**：标准设定取采样率的一半 $K_1 = \lfloor F_s / 2 \rfloor$（例如 $F_s = 128\text{ Hz}$ 时 $K_1 = 64$；$F_s = 250\text{ Hz}$ 时 $K_1 = 125$）。根据瑞利频率分辨率公式 $\Delta f = \frac{F_s}{K_1} = 2\text{ Hz}$，该核恰好涵盖 $0.5\text{ s}$ 窗长，足以分辨 $2\text{ Hz}$ 以上的全部 $\delta/\theta/\alpha/\beta/\gamma$ 节律！（注：在 Lawhern 原文 SMR 数据集上，由于预处理已做 $4\text{ Hz}$ 高通滤波，最低感兴趣频率为 $4\text{ Hz}$，故作者将 $K_1$ 进一步减半至 $32$ 个点，即 $0.25\text{ s} \implies \Delta f = 4\text{ Hz}$）。
  - **参数量**：卷积核 $F_1 \times K_1$ + BatchNorm 可训练缩放平移参数 $(\gamma, \beta)$ 共 $2 F_1$ 个（注意：BN 的滑动均值 `running_mean` 与滑动方差 `running_var` 各占 $F_1$ 个非梯度统计缓冲区，不计入可训练参数 `trainable_params`）。

- **Step 1.2 深度空间卷积 `DepthwiseConv2D(kernel=(C, 1), groups=F_1, depth_multiplier=D, padding='valid', bias=False)` + 最大范数约束 $\|\mathbf{w}\|_2 \le 1$**
  - **为什么用 `groups = F_1`（Depthwise）而不是普通二维卷积？**  
    在普通卷积（如 ShallowConvNet）中，每个输出空间滤波器要同时对所有 $F_1$ 个频带输入求和，参数量为 $F_{\text{out}} \times F_1 \times C$，不仅参数暴增 $F_1$ 倍，而且把不同频带混成了一锅粥。而在 PyTorch 中设置 `nn.Conv2d(in_channels=F_1, out_channels=D*F_1, kernel_size=(C, 1), groups=F_1, bias=False)`，意味着**第 $f \in \{1,\dots,F_1\}$ 个窄带特征图只拥有属于自己的 $D$ 个专属空间滤波器 $\mathbf{w}^{(f, 1)}, \dots, \mathbf{w}^{(f, D)} \in \mathbb{R}^C$**！
    - 这与经典 FBCSP“先分频带，再在**每个子频带内部独立训练一对或多对 CSP 空间滤波器**”的物理思想 $100\%$ 严丝合缝！
    - 参数量直接降为 $C \times D \times F_1$（当 $C=22, F_1=8, D=2$ 时，仅需 **$352$ 个参数**，相比 ShallowConvNet 的 $35,200$ 个空间卷积参数足足缩小了 **$100$ 倍**！）。
  - **权重最大范数约束（Max-Norm Regularization, $\|\mathbf{w}^{(f,d)}\|_2 \le 1$）**：  
    注意 Lawhern 2018 原文正文曾有一处笔误印成了 $\|w\|^2 < 1$（平方与范数在阈值为 $1$ 时数值等价，对应 Keras `max_norm(1.)` 即欧氏 $L_2$ 范数上限为 $1$）。每次梯度更新后，若某个空间滤波器向量范数超过 $1$，即投影回单位球内：$\mathbf{w} \leftarrow \mathbf{w} / \max(1, \|\mathbf{w}\|_2)$。这防止了某个受伪迹污染的高幅值通道权重无限膨胀主导下游特征。

- **Step 1.3 非线性、时间降采样与空间 Dropout：`BatchNorm(D*F_1) -> ELU -> AvgPool2D(1, 4) -> Dropout`**
  - **为什么用 `ELU` 而非 `Square`？**  
    指数线性单元 $\text{ELU}(x) = \begin{cases} x, & x > 0 \\ \alpha(e^x - 1), & x \le 0 \end{cases}$ 是非对称光滑函数：对于正负锁相的 ERP 大波幅偏转，正半轴保持线性不失真、负半轴保留负值极性区分（不会像 `ReLU` 那样把负半波死区归零，也不会像 `x^2` 那样把负波翻成正波！）；而对于高频零均值振荡信号，由于正半轴斜率为 $1$ 而负半轴饱和在 $-\alpha$，一个完整正弦周期经过 `ELU` 再经 `AvgPool(1, 4)` 平均后，**输出均值严格随振荡包络振幅单调递增（充当半波整流包络检波器 Envelope Detector）**！一举两得，这正是 EEGNet 能同时通吃 ERP 与 MI 振荡的微观数学秘密！
  - **Spatial Dropout vs. 普通 Dropout**：在小样本被试内训练设 $p=0.5$，大样本跨被试训练设 $p=0.25$。由于相邻采样点在时域高度自相关，若用逐元素独立置零的普通 `Dropout`，相邻点插值就能轻易绕过正则化；工业改进版常采用 `Dropout2d`（按整条特征图通道随机置零），强迫网络不依赖单一频带-空间分支。

### 2. Block 2：深度可分离时序整合块（Depthwise Separable Convolution）

经过 `AvgPool(1, 4)` 后，时间采样率已降至 $F_s / 4$（在 $128\text{ Hz}$ 原文中降至 $32\text{ Hz}$）。此时接入源自 Xception / MobileNet 的**深度可分离卷积**：
1. **逐通道时序深度卷积 `DepthwiseConv2D(in=D*F_1, out=D*F_1, kernel=(1, K_2), groups=D*F_1, padding='same', bias=False)`**：  
   取 $K_2 = 16$（在 $32\text{ Hz}$ 下恰好跨越 $16 / 32 = 0.5\text{ s} = 500\text{ ms}$ 时窗！），对 $D \cdot F_1$ 条特征流**各自独立**学习一个 $500\text{ ms}$ 的时序匹配模板（例如匹配 P300 的慢波上升下降包络，或匹配 ERD 的持续下陷趋势），参数量仅为 $K_2 \times (D \cdot F_1)$。
2. **逐点跨通道融合卷积 `PointwiseConv2D(in=D*F_1, out=F_2, kernel=(1, 1), bias=False)`**：  
   用 $1\times 1$ 卷积将 $D \cdot F_1$ 条独立的频带-空间摘要最优线性组合成 $F_2$ 条高层特征，参数量为 $(D \cdot F_1) \times F_2$。
   - **参数节省比核算**：若使用标准卷积直接从 $D \cdot F_1 = 16$ 映射到 $F_2 = 16$（核宽 $16$），需 $16 \times 16 \times 16 = 4,096$ 个参数；拆分为可分离卷积后仅需 $16 \times 16 + 16 \times 16 = \mathbf{512}$ 个参数，直接压缩 **$87.5\%$（$8$ 倍）**！
3. 随后经 `BatchNorm(F_2) -> ELU -> AvgPool2D(1, 8) -> Dropout`，总时间长度被压缩为 $T_2 = \lfloor \lfloor T / 4 \rfloor / 8 \rfloor = \lfloor T / 32 \rfloor$（在 $128\text{ Hz}$ 下每秒仅剩 $4$ 个高度浓缩的时间特征点！）。

### 3. Classifier：无隐藏层直连最大范数约束分类头
展平为长度 $F_2 \times T_2$ 的一维向量，**不加任何中间全连接隐藏层**，直接送入输出维度为 $N$ 的 `Dense` 层（带偏置 `bias=True` 与权重最大范数约束 $\|\mathbf{w}_c\|_2 \le 0.25$）加 `Softmax`。

### 4. 逐层参数核验总表（以 `EEGNet-8,2` 为例）

让我们把通用公式代入两个标准场景，验证到每一颗标量权重（与 Day 7 实验 1 代码运行结果 100% 吻合）：

| 模块与层名称 | 通用参数量精确代数式 | Lawhern SMR 原文配置<br>($C=22, T=256, K_1=32, N=4$) | 250 Hz 原生配置<br>($C=22, T=500, K_1=125, N=4$) |
| :--- | :--- | :---: | :---: |
| **B1: Temporal Conv2D** `(1, K_1)` | $F_1 \cdot K_1$ | $8 \times 32 = 256$ | $8 \times 125 = 1,000$ |
| **B1: BatchNorm 1** | $2 \cdot F_1$ | $2 \times 8 = 16$ | $2 \times 8 = 16$ |
| **B1: Depthwise Spatial** `(C, 1)` | $C \cdot D \cdot F_1$ | $22 \times 2 \times 8 = 352$ | $22 \times 2 \times 8 = 352$ |
| **B1: BatchNorm 2** | $2 \cdot D \cdot F_1$ | $2 \times 16 = 32$ | $2 \times 16 = 32$ |
| **B2: Separable Depthwise** `(1, K_2)` | $K_2 \cdot (D \cdot F_1)$ | $16 \times 16 = 256$ | $16 \times 16 = 256$ |
| **B2: Separable Pointwise** `(1, 1)` | $(D \cdot F_1) \cdot F_2$ | $16 \times 16 = 256$ | $16 \times 16 = 256$ |
| **B2: BatchNorm 3** | $2 \cdot F_2$ | $2 \times 16 = 32$ | $2 \times 16 = 32$ |
| **Classifier: Dense** `(F_2*T_2 -> N)` | $N \cdot (F_2 \cdot T_2) + N$ | $4 \times (16 \times 8) + 4 = 516$ | $4 \times (16 \times 15) + 4 = 964$ |
| **全网可训练参数总计** | **精确求和** | **$1,716$**（与原文表 2 一字不差！） | **$2,908$** |

---

## 三、SWE 实时流工程生死改造：从非因果 `padding='same'` 到因果流式（Causal Streaming）EEGNet

现在请切换回**高级实时系统软件工程师（Real-TimeBCI SWE）**视角，审视原版 EEGNet 代码里的两行 `padding='same'`（Block 1 的 `(1, K_1)` 卷积和 Block 2 的 `(1, K_2)` 卷积）：

### 1. 为什么离线代码里的 `padding='same'` 在实时流中是“时空穿越漏洞”？
对于长度为 $K_t$（步长 $1$、膨胀率 $d=1$）的一维时域卷积，对称 `padding='same'` 会在序列左端补 $\lfloor (K_t - 1)/2 \rfloor$ 个零，**在序列右端（未来方向！）补 $\lceil (K_t - 1)/2 \rceil$ 个零**，使得时刻 $t$ 的输出计算式为：

$$y_{\text{same}}[t] = \sum_{\tau = -\lfloor(K_t-1)/2\rfloor}^{+\lceil(K_t-1)/2\rceil} \tilde{h}[\tau] \cdot x[t + \tau]$$

看清楚那个下标 $t + \tau$（当 $\tau > 0$ 时）！
- 当 $K_1 = 125$（$250\text{ Hz}$）时，计算当前时刻 $t$ 的第 1 层特征就已经**偷看了未来 $62$ 个采样点（即未来 $+248\text{ ms}$）的脑电数据**！
- 再加上第 2 层降采样 4 倍后的 `K_2 = 16` 对称填充又偷看了未来 $8 \times 4 = 32$ 个原始采样点（$+128\text{ ms}$）！
- **严重后果**：
  1. **事件前伪泄露（Pre-Stimulus Leakage）**：正如我们在 Day 7 实验 2 中实测证明的那样，若外部刺激或运动意图在 $t = 0.750\text{ s}$ 才真实发生，非因果 `same` 模型在刺激尚未出现的 $t \in [0.625, 0.750)\text{ s}$ 区间内就会产生高达 `4.156` 幅值的超前响应！如果你用这种网络做运动意图超前预测（Movement Readiness Detection）论文，审稿人一眼就会毙掉——你以为预测了大脑意图，其实是卷积核右半边偷看了肌肉已经动起来之后的信号！
  2. **在线环形缓冲区额外等待延迟**：若强行把 `same` 模型搬到线上逐帧滑动推理，为了填满卷积核右半边的未来点，系统必须硬生生多攒够 $248 + 128 = 376\text{ ms}$ 的滞后缓冲区才能吐出时刻 $t$ 的判断，直接撑爆第 1 周确立的 $100\text{ ms}$ 闭环延迟预算！

### 2. 因果左填充（Causal Left-Padding）与膨胀卷积（Dilated Causal Conv）精确公式
要把任意一维时域卷积（核长 $K_t$，膨胀率 $d \ge 1$，步长 $1$）改造为**严格因果滤波器（Strictly Causal Filter，即 $y[t]$ 仅依赖 $\{x[s] : s \le t\}$）**，标准操作是**右侧补零数严格设为 $0$，左侧补零数（或环形历史状态缓冲区长度）设为有效感受野减 1**：

$$P_{\text{left}} = d \cdot (K_t - 1), \qquad P_{\text{right}} = 0$$

此时输入张量从长度 $T$ 左填充为 $T + d(K_t - 1)$，再执行 `padding='valid'` 卷积，输出长度依然严丝合缝保持为 $T$，且时刻 $t$ 的输出严格为因果差分方程：

$$y_{\text{causal}}[t] = \sum_{m=0}^{K_t - 1} h[m] \cdot x[t - d \cdot m]$$

- **工程架构升级（Causal Dilated EEGNet / TCNet 思想）**：在 Block 2（甚至新增的轻量时序卷积残差块 TCN）中，通过令膨胀率按 $d = 1, 2, 4$ 指数递增配合左填充 $P_{\text{left}} = d(K_2 - 1)$，无需增加任何额外参数即可成倍扩大历史感受野，且每一层都可以直接转化为**固定大小的 FIFO 环形缓冲区（Ring Buffer）**，每次新数据包 $\Delta T$ 到达时只需增量计算最新几个点，避免对整个 $2\text{ s}$ 历史窗口重复做冗余卷积！
- **在线推理必检铁律**：训练完成后上线部署时，务必调用 `model.eval()` 冻结 `BatchNorm` 为全局固定仿射变换 $\hat{x} = \frac{x - \mu_{\text{pop}}}{\sqrt{\sigma_{\text{pop}}^2 + \epsilon}}\gamma + \beta$（甚至可直接把 BN 参数代数吸收进前一层的卷积权重中，实现零开销融合卷积 `Conv+BN Fusion`！），否则单样本 `batch_size=1` 在线推理时动态计算均值方差会直接引发数值除零或把直流信息抹平！

---

## 四、打开黑箱：EEGNet 的三大可解释性验真武器

在医疗器械注册审评（FDA / NMPA）与严肃神经科学应用中，光有高 AUC 是不够的——**你必须证明你的 CNN 解码的是真实的皮层脑电，而不是偷学了“受试者看到目标图片时不自觉眨眼/咬牙”的肌肉伪迹！**

1. **第一招：第 1 层时域核零填充 FFT 幅频响应检查**  
   提取训练好的第 $f$ 个时域核 $\mathbf{h}^{(f)} \in \mathbb{R}^{K_1}$，对其进行 $N_{\text{FFT}} = 512$ 点零填充快速傅里叶变换：
   $$H^{(f)}(f_k) = \left| \sum_{n=0}^{K_1 - 1} h^{(f)}[n] e^{-j 2\pi k n / N_{\text{FFT}}} \right|, \quad f_k = \frac{k \cdot F_s}{N_{\text{FFT}}}$$
   在运动想象任务中，健康的模型会自动分化出峰值对准 $8\text{–}13\text{ Hz}$（$\mu$ 带）和 $18\text{–}26\text{ Hz}$（$\beta$ 带）的窄带选频曲线；若发现大部分核全集中在 $> 35\text{ Hz}$ 高频端或 $< 2\text{ Hz}$ 极低频端，立刻拉响**肌电（EMG）或眼动漂移（EOG）伪迹污染警报**！

2. **第二招：第 2 层空间滤波器权重 vs. Haufe 正向激活头皮地形图（切记第 3 周铁律！）**  
   回忆第 3 周 Haufe et al. (2014) 定理：**空间滤波向量 $\mathbf{w}^{(f,d)} \in \mathbb{R}^C$ 是“反向解混权重（Backward Extraction Filter）”而非“正向皮层源投影模式（Forward Activation Pattern）”**！$\mathbf{w}$ 在某电极上权重很大，可能只是为了相减抵消该电极上的强公共噪声。
   - 若要绘制真正反映皮层神经源分布的头皮地形图（Topoplot），对于经第 $f$ 个频带滤波后的窄带信号协方差 $\Sigma_f = \mathbb{E}[\mathbf{y}^{(f)}(t)(\mathbf{y}^{(f)}(t))^\top]$，其对应的物理正向激活模式应计算为：
     $$\mathbf{a}^{(f,d)} = \Sigma_f \mathbf{w}^{(f,d)} \left( (\mathbf{w}^{(f,d)})^\top \Sigma_f \mathbf{w}^{(f,d)} \right)^{-1} \propto \Sigma_f \mathbf{w}^{(f,d)}$$
   - Lawhern et al. (2018) 实验证明，在 8–12 Hz 频带内，EEGNet-8,2 学出的空间滤波器与经典 FBCSP 广义特征值解出的空间滤波器皮尔逊相关系数高达 **$|\rho| = 0.83 \sim 0.93$**！

3. **第三招：单试次归因显著图（DeepLIFT / Integrated Gradients）**  
   相比普通输入梯度 $\frac{\partial \text{logit}_c}{\partial X_{i,t}}$ 在饱和区易出现梯度消失或高频碎噪，**DeepLIFT（Shrikumar et al., 2017）** 或 **积分梯度（Integrated Gradients）** 比较当前试次 $X$ 相对于全零基线输入 $X_{\text{ref}} = \mathbf{0}$ 的逐层激活差值并按链式法则守恒分配归因分 $R_{c, t}$（满足完备性公理 $\sum_{c,t} R_{c,t} = f(X) - f(\mathbf{0})$）。将单试次归因热力图叠加在原始脑电波形上，即可一眼定位高置信度预测究竟是由 `300–450 ms` 的顶叶 `Pz/Cz` 正波驱动，还是由前额 `Fp1/Fp2` 的眨眼尖峰驱动！

> 💡 **求职项目灵感火花（Portfolio Spark）**：  
> **「Artifact-Detector Guardrail（神经网络伪迹作弊实时抓包审计仪）」**——构建一个基于 PyTorch + MNE Topoplot 的交互诊断面板：输入任意训练好的 EEGNet 模型与一段实时脑电，上半屏展示模型分类概率，下半屏实时渲染 **DeepLIFT 单试次时空归因热力图 + 频带能量贡献饼图**，并内置一条自动质检规则：一旦归因热力图超过 $40\%$ 的正向贡献落在前额眼电导联（`Fp1, Fp2, AF7, AF8`）或 $>35\text{ Hz}$ 颞肌导联（`T7, T8`），界面立刻弹出醒目的黄色 `⚠️ ARTIFACT CHEATING DETECTED` 警告徽章！这对于医疗级 BCI 算法验证岗位而言是极具说服力的工程亮点。

---

## 五、Day 2 核心小结与课后练习指引

- **今日核心公式与结论**：
  1. **EEGNet** 用 `Conv2D(1, K_1)` + `DepthwiseConv2D(C, 1, groups=F_1)` + `SeparableConv2D(1, K_2)` 构建了仅约 $1.7\text{k–}2.9\text{k}$ 参数的跨范式紧凑架构。
  2. `ELU + AvgPool` 既保留了锁相 ERP 的正负极性，又能对非锁相高频振荡起到半波整流包络检波作用。
  3. 上线实时流系统必须将非因果对称 `padding='same'` 改造为**严格因果左填充 $P_{\text{left}} = d(K_t - 1), P_{\text{right}} = 0$**，并利用 `Conv+BN` 融合与环形缓冲区实现零未来泄露的亚毫秒级增量推理。

- **今日课后任务**（请前往 [Week05_Daily_Exercises.md](../exercises/Week05_Daily_Exercises.md) 完成 **Day 2 习题组 Q2.1 – Q2.3**）：
  - **Q2.1**：手工推算 `EEGNet-4,2` 与 `EEGNet-8,2` 在 64 通道 P300 数据集（$C=64, T=128, N=2$）上的精确参数量，并与 Lawhern 论文表 2（`1,066` 与 `2,258`）逐项核对！
  - **Q2.2**：推导将 `Conv2D` 与紧随其后的 `BatchNorm` 在推理阶段合并为单一等效卷积权重 $\tilde{W}$ 与偏置 $\tilde{b}$ 的精确代数融合公式。
  - **Q2.3**：手写支持任意膨胀率 $d$ 的因果一维卷积模块，并证明分块环形缓冲区流式输出与整段因果前向严格零误差。
