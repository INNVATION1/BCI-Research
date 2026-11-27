# 第 5 周 · Day 3 讲义：后 EEGNet 时代的架构演进（FBCNet、EEG-Conformer）与生理合法数据增强铁律

> **预计学习时间**：2.0 小时（讲义精读 90 分钟 + 当日课后题 30 分钟）  
> **前置基础**：Day 1–2 ShallowConvNet 与 EEGNet 架构、第 2 周带通滤波与谱功率、第 3 周对侧感觉运动皮层映射（`C3/C4`）与 P300 极性  
> **核心学术参考**：Mane et al. (2021), *FBCNet: A Multi-view Convolutional Neural Network for Brain-Computer Interface*, `arXiv:2104.01233`; Song et al. (2022), *EEG Conformer: Convolutional Transformer for EEG Decoding and Visualization*, **IEEE TNSRE**, 31, 710–719; Rommel et al. (2022), *Data augmentation for learning predictive models on EEG: a systematic comparison*, **JNE**, 19(6), 066020.

---

## 一、2019–2025 神经解码架构的两次关键进化

EEGNet（2018）奠定了“轻量化时空深度可分离卷积”的黄金基线后，学术界与工业界很快发现了它在两类场景下的性能天花板：
1. **在极低信噪比运动想象（特别是脑卒中偏瘫患者康复 BCI）中**：EEGNet 第一层的短 FIR 时域核仅靠几百个含噪试次的梯度下降，往往难以学出阻带衰减高达 $-50\text{ dB}$ 的陡峭零泄露带通滤波器；此外，其使用的 `ELU + AvgPool` 只是振荡幅度的近似半波检波，在提取纯二阶方差能量上不如显式方差算子精准。这催生了新加坡南洋理工大学关存太（Cuntai Guan）团队提出的 **FBCNet（Filter-Bank Convolutional Network, Mane et al., 2021）**。
2. **在长时窗复杂认知/长程运动序列解码中**：无论是 ShallowConvNet 还是 EEGNet，局部卷积池化核的有效感受野通常只有 $0.5\text{–}1.0\text{ s}$，难以动态捕捉跨数秒试次的非平稳注意力起伏与长程时间依赖（例如前 $0.5\text{ s}$ 准备电位与第 $2.5\text{ s}$ 节律回弹之间的非局部关联）。这催生了结合局部 CNN 前端与多头自注意力（Multi-Head Self-Attention, MHSA）的混合架构 **EEG-Conformer（Song et al., 2022）**。

让我们先透彻拆解这两大现代主力架构，再攻克深度学习在小样本脑电上成败攸关的另一半——**生理合法的数据增强（Physiologically Valid Data Augmentation）与致命增强 Bug 审计**。

---

## 二、FBCNet：多视图窄带解耦与时域对数方差层（`LogVarLayer`）的数学优越性

### 1. 架构核心哲学：“能用精确 DSP 算准的物理量，绝不浪费神经网络参数去硬猜！”
FBCNet 放弃了让神经网络第一层从零去学习时域 FIR 带通滤波器，而是采用**“经典多视图数字滤波器组前端 + 逐频带深度空间卷积 + 时域对数方差池化”**的三段式混合设计：

```mermaid
flowchart LR
    RAW["原始多通道 EEG\n(C, T)"] --> FB["固定高精度 Chebyshev II 型\n多频带滤波器组 (N_b=9 个频带:\n4-8, 8-12, ..., 36-40 Hz)\n多视图张量: (N_b, C, T)"]
    FB --> SCB["空间卷积块 (SCB)\nDepthwiseConv2D(C x 1, groups=N_b)\n每频带学 m 个空间滤波器 + BN + Swish\n输出: (m * N_b, 1, T)"]
    SCB --> LOGVAR["时域方差层 (LogVarLayer)\n切分为 W 个不重叠时间窗 (如 4x1s)\n计算 log(Var_t(u) + eps)\n输出: (m * N_b, W)"]
    LOGVAR --> FC["Flatten + 约束全连接层\nSoftmax 分类输出"]
```

### 2. 严格数学证明：为什么提取振荡功率时 `LogVarLayer` 远胜于 `AvgPool`？

在许多早期脑电网络（甚至部分魔改 EEGNet 变体）中，工程师习惯直接对线性激活或对称激活（如 `tanh`、线性输出）的特征图做 `AveragePooling`。让我们用两行期望运算看清这有多致命：

设经过带通与空间滤波后的窄带振荡信号为 $u(t) = A(t) \cos(2\pi f_0 t + \phi)$，其中包络振幅 $A(t) > 0$ 编码了核心运动意图（如左手 ERD 时 $A = 0.5$，静息时 $A = 2.0$），初始相位 $\phi \sim \mathcal{U}[0, 2\pi)$ 在不同试次间非锁相随机变化。

1. **直接线性均值池化（`AvgPool`）的相位抵消灾难**：  
   只要池化窗口长度 $L$ 包含若干个完整振荡周期（例如 $f_0 = 10\text{ Hz}$ 在 $L = 0.5\text{ s}$ 内包含 $5$ 个完整正弦周期）：
   $$\text{AvgPool}(u) = \frac{1}{L} \int_{t_0}^{t_0 + L} A \cos(2\pi f_0 t + \phi)\,dt \approx 0 \quad (\forall A > 0\text{ !!})$$
   **无论包络振幅 $A$ 是 $0.5$ 还是 $20.0$，正半周与负半周精确相消，均值池化输出恒接近 $0$！** 即便先过 `ELU` 或 `ReLU` 半波整流，$\mathbb{E}[\max(0, u(t))] = \frac{A}{\pi}$ 也只利用了一半极性的信息，且混入了直流偏置漂移 $\mu_u$ 的干扰。

2. **FBCNet 时域对数方差层（Temporal `LogVarLayer`）的纯二阶功率无偏性**：  
   FBCNet 将时间轴 $T$ 切分为 $W$ 个无重叠子窗（例如 $4\text{ s}$ 试次切分为 $W = 4$ 个 $1\text{ s}$ 窗），在每个子窗 $\mathcal{T}_w$（含 $L = T/W$ 个采样点）内显式减去局部时间均值 $\bar{u}_w = \frac{1}{L}\sum_{t \in \mathcal{T}_w} u[t]$，再求对数方差：
   $$v_w = \log\left( \frac{1}{L} \sum_{t \in \mathcal{T}_w} \big(u[t] - \bar{u}_w\big)^2 + \epsilon \right)$$
   代入 $u(t) = \mu_{\text{drift}} + A \cos(2\pi f_0 t + \phi)$：
   - 局部减均值 $(u[t] - \bar{u}_w)$ **自动滤除了残留的慢波基线漂移 $\mu_{\text{drift}}$**；
   - 平方平均 $\frac{1}{L}\sum (A\cos(\cdot))^2 \to \frac{A^2}{2}$ **完全免疫试次间随机初相 $\phi$ 的抖动**，精确提取帕塞瓦尔频带功率！
   - 参数量极度克制：以 `C=22, N_b=9, m=32, W=4, 4 分类` 为例，由于省去了第一层时域核与第二层可分离卷积，FBCNet 在脑卒中临床运动想象数据集上长期稳居单模型榜首梯队！

---

## 三、EEG-Conformer：局部时空卷积与全局多头自注意力（MHSA）的黄金联姻

### 1. 为什么纯 Transformer（直接把原始采样点当 Token）在 EEG 上必败？
假设 $F_s = 250\text{ Hz}$，一段 $4\text{ s}$ 的试次有 $T = 1000$ 个时间点。如果直接将每个采样点 $\mathbf{x}_t \in \mathbb{R}^C$ 作为一个 Token 送入标准 Transformer：
1. **二次方算力爆炸**：自注意力矩阵 $Q K^\top \in \mathbb{R}^{T \times T}$ 尺寸高达 $1000 \times 1000$，计算复杂度 $O(T^2 d)$ 极高；
2. **毫米级噪声互相关灾难**：单个时间采样点只代表 $4\text{ ms}$ 的瞬时电压（绝大部分是高频热噪声和 $1/f$ 背景），让第 $12\text{ ms}$ 的噪声点与第 $2836\text{ ms}$ 的噪声点算点积注意力，纯属在大海捞针中拟合虚假相关！

### 2. EEG-Conformer（Song et al., 2022）的三阶段协同设计
受语音识别 Conformer 启发，**EEG-Conformer** 用类似 **ShallowConvNet** 的前端充当“局部物理 Tokenizer”，先将含噪原始采样点压缩成高信噪比的短时频带功率 Patch Token，再交给自注意力模块建模跨秒级动态：

1. **Patch Embedding 模块（局部 CNN 前端）**：
   - `Conv2D(1 -> k, kernel=(1, 25))`（时域选频）$\rightarrow$ `Conv2D(k -> k, kernel=(C, 1))`（全导联空间滤波）$\rightarrow$ `BatchNorm + ELU` $\rightarrow$ `AvgPool2D(kernel=(1, 75), stride=(1, 15))` + `Dropout`。
   - 经过步长 $S = 15$（在 $250\text{ Hz}$ 下每 $60\text{ ms}$ 生成一个 Token）的池化后，原本 $T = 1000$ 的长序列被浓缩为仅 **$L_{\text{seq}} \approx 61$ 个语义明确的局部时空状态 Token** $Z_0 \in \mathbb{R}^{L_{\text{seq}} \times d_{\text{model}}}$（通常 $d_{\text{model}} = k = 40$）！此时自注意力矩阵大小仅 $61 \times 61$，计算量骤降 **$268$ 倍**！
2. **Transformer Encoder 模块（长程时间依赖建模）**：
   叠加 $N_{\text{enc}}$ 层（通常仅取浅层 $1 \sim 6$ 层，防止小样本过拟合）带残差连接与 LayerNorm 的多头自注意力（MHSA）：
   $$\text{Attention}(Q, K, V) = \text{Softmax}\left(\frac{Q K^\top}{\sqrt{d_h}}\right) V$$
   MHSA 能够自适应地赋予试次中“真正产生强烈 ERD 的黄金 $0.8\text{ s}$ 子区间”高权重，而自动抑制受试者分神或尚未进入状态的头尾静息噪声段！
3. **工程样本复杂度权衡（Sample Complexity Trade-off）**：
   - 在仅有 `< 150` 个训练试次的极小样本场景下，EEG-Conformer 的自注意力投影矩阵（参数量约数万至十余万）若不配合强 Dropout（$p=0.5$）与**数据增强**，极易过拟合；一旦配合下节的 **Segmentation & Recombination（S&R）** 数据增强，其在 BCI IV-2a / 2b 等基准上即可显著超越纯 CNN 模型。

---

## 四、脑电生理合法数据增强（EEG Data Augmentation）与“毒样本”死穴排查

在图像分类中，随手加一句 `RandomHorizontalFlip()` 或 `ColorJitter()` 几乎稳赚不赔。**但在脑机接口中，盲目照搬 CV/语音的数据增强，轻则毫无效果，重则直接把物理标签反转 $180^\circ$ 喂毒药毁掉整个模型！**

### 1. 四大经过严格验证的生理合法增强策略

| 增强方法 | 核心数学与信号操作 | 为什么在电生理上合法且有效？ | 推荐适用范式 |
| :--- | :--- | :--- | :--- |
| **1. 裁剪密集训练**<br>*(Cropped Training, Schirrmeister 2017)* | 在长试次（如 $4\text{ s}$）上以短步长（如 $100\text{ ms}$）滑动截取大量重叠子窗（如 $2\text{ s}$），并将卷积网络改为步长对齐的稠密预测输出（Dense Prediction） | 运动想象节律贯穿整个想象时段，使有效训练样本数倍增 $10\text{–}20\times$，并强迫模型对意图起始时刻抖动（Onset Jitter）保持鲁棒 | MI / SMR、睡眠分期、情绪/负荷监测 |
| **2. 分段重组增强**<br>*(Segmentation & Recombination, S&R, Lotte 2015 / Song 2022)* | 将**同一受试者、同一类别**的若干训练试次等分为 $M$ 段（如每段 $0.5\text{ s}$），在对应时间槽内随机抽取不同试次的同槽片段拼接成新合成试次（亦可在小波/STFT 频带维度跨试次重组） | 保持了各类别在不同时间阶段（准备期、执行期、回弹期）的真实边际分布与空间协方差结构，样本组合空间呈指数级 $N_{\text{cls}}^M$ 扩展 | MI / SMR（EEG-Conformer 标配增强！） |
| **3. 平滑时间掩码**<br>*(Smooth Time Masking)* | 随机选取一段宽 $\Delta t \sim [100, 400]\text{ ms}$ 的时间区间，乘以光滑汉宁/高斯凹陷窗将其平滑衰减置零（类似语音 SpecAugment，但用光滑边缘避免阶跃高频振铃！） | 模拟在线场景中偶发的瞬态丢包或短暂伪迹剔除，防止分类器过度押宝某单一毫秒时刻 | ERP、MI、语音 BCI 通用 |
| **4. 导联随机丢弃 / 高斯微扰**<br>*(Channel Dropout & Sensor Noise)* | 训练时以概率 $p_{\text{ch}} \approx 0.1\text{–}0.2$ 将随机选中的整条导联置零，或注入幅值匹配传感器底噪的独立白/粉红噪声 | 模拟真实佩戴中个别干电极接触不良悬空或接触阻抗劣化，极大提升硬件容错率 | 全范式工业落地强烈推荐 |

### 2. ⛔ 两大绝对禁止的“致命毒增强 Bug”（面试代码审查必考题！）

请在你的工程笔记本上用红笔框出以下两条铁律：

#### 死穴 Bug 1：对 ERP / P300 / MRCP 数据集做“幅值符号翻转（Sign Flip: $\tilde{X} = -X$）”
- **错误来源**：在音频波形增强或非锁相纯功率谱任务中，有时有人使用随机乘以 $\pm 1$（因为 $(-X)(-X)^\top = X X^\top$，二阶协方差矩阵完全不变！）。
- **为什么在 ERP 上是毁灭性的？**  
  回顾第 1 周皮层大锥体细胞偶极子物理模型：P300 是靶刺激后约 $300\text{ ms}$ 在顶中央（`Pz/Cz`）出现的**锁相正电位偏转（$+5 \sim +10\,\mu\text{V}$）**，而 N200 或 ERN 错误负波是**锁相负电位偏转**。一旦对 Target 试次乘以 $-1$，原本代表“命中目标”的 $+8\,\mu\text{V}$ 正峰瞬间变成了 $-8\,\mu\text{V}$ 的巨大负谷！这相当于告诉分类器 $+8\,\mu\text{V}$ 和 $-8\,\mu\text{V}$ 都是正类，线性层与奇数阶激活层的期望梯度直接正负抵消归零（$\mathbb{E}[X \mid y=1] + \mathbb{E}[-X \mid y=1] = \mathbf{0}$），ERP 分类器当场瘫痪！

#### 死穴 Bug 2：对运动想象做“左右半球导联镜像翻转（Left-Right Montage Reflection）”却不翻转左右手标签！
- **错误来源**：照搬计算机视觉的 `RandomHorizontalFlip()`——把大脑左半球电极与右半球对称电极交换（`Fp1 <-> Fp2`, `F3 <-> F4`, `C3 <-> C4`, `P3 <-> P4`, `O1 <-> O2`，中线 `Fz, Cz, Pz` 不变），却保持原样本标签 `y` 不变！
- **为什么会制造 $100\%$ 毒标签？**  
  神经解剖学铁律（第 1 周 Day 2）：**皮层脊髓束在延髓锥体交叉——想象左手运动引发右侧感觉运动皮层 `C4` 的 $\mu/\beta$ 去同步（ERD），想象右手运动引发左侧 `C3` 的 ERD！**  
  如果你交换了 `C3` 与 `C4` 的波形，原本“左手运动（`C4` 能量低、`C3` 能量高）”的样本在物理上就**严丝合缝变成了一个真实的“右手运动（`C3` 能量低、`C4` 能量高）”样本**！若不把标签同步做对称映射（`Left_Hand <-> Right_Hand`，而中线对称的 `Both_Feet` 与 `Tongue` 标签保持不变！），你就是在往训练集里掺入 $50\%$ 颠倒黑白的错误标签！
  - **正确姿势（Label-Consistent Hemispheric Symmetry Augmentation）**：构造置换矩阵 $P_{\text{sym}}$ 交换所有左右对称导联对的同时，**必须同步执行标签对偶映射 $\pi(y)$**：
    $$(\tilde{X}, \tilde{y}) = \big(P_{\text{sym}} X, \; \pi(y)\big), \quad \text{其中 } \pi(\text{Left}) = \text{Right},\; \pi(\text{Right}) = \text{Left},\; \pi(\text{Feet}) = \text{Feet}$$

### 3. ⚠️ 数据泄露头号杀手：先做全数据集 S&R / 滑动裁剪，再做 `train_test_split`！
这是无数低质量脑电深度学习水文虚报“准确率 $99.5\%$”的罪魁祸首：
- 如果你先把连续脑电按步长 $50\text{ ms}$ 切成高度重叠（重叠率 $95\%$！）的 $2\text{ s}$ 切片，或者先用全量数据做 S&R 拼接，**然后再随机打乱 `shuffle=True` 划分训练集和测试集**——那么测试集里的每一个窗口，都有 $95\%$ 的完全相同采样点（连同一个眨眼伪迹都一模一样！）已经躺在训练集里了！
- **工程审查铁律**：**永远先按独立时间块（Block-wise / Session-wise）或独立受试者（Subject-wise）严格切分训练/验证/测试集，数据增强（Cropped / S&R）只能且仅能在训练集（Training Fold）内部闭门执行！**

> 💡 **求职项目灵感火花（Portfolio Spark）**：  
> **「EEG-Augmentations Sanity Sandbox（脑电数据增强物理合法性交互式沙盒）」**——做一个可视化测试台：内置真实 P300 与左右手 MI 公开小数据集，提供勾选框开关各种增强算子（Cropped、S&R、Smooth Mask、Sign-Flip、Unflipped-Label Mirroring vs. Label-Flipped Mirroring、Leaky Split），一键对比训练曲线、类平均 ERP 波形与 `C3/C4` ERD 地形图变化。当面试官问你“你在小样本神经信号训练中怎么做数据增强、踩过什么坑”时，你不仅能背出方法名，还能把信号物理对称性与防泄露工程规范讲得滴水不漏！

---

## 五、Day 3 核心小结与课后练习指引

- **今日核心公式与结论**：
  1. **FBCNet** 用固定高精度多频带滤波器组取代可学习首层卷积，并用局部减均值的 **`LogVarLayer`** 精确提取相位无关的二阶频带对数功率，彻底避免了 `AvgPool` 的正负半周相消问题。
  2. **EEG-Conformer** 先用类 ShallowConvNet 前端将千点级高频采样流降维为数十个高信噪比时空 Patch Token，再用浅层多头自注意力捕捉秒级长程非平稳依赖。
  3. 脑电数据增强必须严格遵守**生理物理不变性/等变性**：严禁对 ERP 翻转电压极性，镜像翻转左右半球导联时必须同步对调左右手标签，且一切增强必须在数据集划分之后仅作用于训练集。

- **今日课后任务**（请前往 [Week05_Daily_Exercises.md](../exercises/Week05_Daily_Exercises.md) 完成 **Day 3 习题组 Q3.1 – Q3.3**）：
  - **Q3.1**：严格计算 `LogVarLayer` 对输入 $u[t]$ 的反向传播解析梯度 $\frac{\partial v_w}{\partial u[t]}$，分析当子窗信号接近常数时梯度为何可能数值不稳定及 $\epsilon$ 的精确保护位置。
  - **Q3.2**：定量核算一段 $4\text{ s}$（$1000$ 点）脑电直接进纯 Transformer vs. 经 EEG-Conformer 前端池化后的自注意力矩阵内存与 FLOPs 倍数差异。
  - **Q3.3**：代码找茬实战——从一段看似专业、实则暗藏 3 处致命物理/数据泄露 Bug 的 PyTorch 运动想象增强流水线中揪出全部故障并写出修复代码。
