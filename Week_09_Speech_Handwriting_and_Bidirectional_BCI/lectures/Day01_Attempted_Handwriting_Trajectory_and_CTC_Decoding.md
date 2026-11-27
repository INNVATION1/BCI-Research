# 第 9 周 · Day 1 讲义：尝试手写速度轨迹的时空可分性几何证明与连接时序分类（CTC）解码

> **预计学习时间**：2.0 小时  
> **前置基础**：第 1 周 Day 2（初级运动皮层 BA4/BA6 背外侧手结区 Hand Knob 解剖）、第 8 周（运动皮层群体向量调谐、低维神经流形与闭环卡尔曼光标控制）  
> **核心学术参考**：Willett, F. R., Avansino, D. T., Hochberg, L. R., Henderson, J. M., & Shenoy, K. V. (2021). High-performance brain-to-text communication via handwriting. *Nature*, 593(7858), 249–254 (`PMC8163299`); Graves, A., Fernández, S., Gomez, F., & Schmidhuber, J. (2006). Connectionist temporal classification: labelling unsegmented sequence data with recurrent neural networks. *ICML*, 369–376; Williams, A. H., et al. (2020). Discovering precise temporal patterns in large-scale neural recordings through robust and interpretable time warping. *Neuron*, 105(2), 246–259.

---

## 一、通信 BCI 的速度天花板之谜：为什么连续二维光标打字卡在了 40 字符/分钟？

在第 8 周中，我们学习了侵入式连续光标控制的巅峰算法 **ReFIT-KF**（Gilja et al., 2012）及其人类临床转化版本（Pandarinath et al., 2017, *eLife*）。受试者（如高位颈髓损伤患者 T5）利用植入在左半球中央前回**手结区（Hand Knob，见 [Week 01 Day 02](../../Week_01_Foundations_and_BCI_System/lectures/Day02_Neuroanatomy_and_10_20_System.md)）**的两块 96 通道 Utah 微电极阵列，在屏幕虚拟键盘上移动二维光标“指点选字（Point-and-Click）”，创下了当时皮层内 BCI 的最高纪录——约 **$40\text{ 正确字符/分钟}$（自由打字约 $24.4\text{ 正确字符/分钟}$）**。

从控制系统工程视角看，为什么不能简单地把卡尔曼滤波器的速度增益放大 $2.5$ 倍，让光标飞到 $100\text{ 字符/分钟}$ 呢？
- **菲茨定律（Fitts's Law）与增益失稳死结**：单键点击周期受限于神经反应与闭环视觉修正延迟（约 $150\text{–}250\text{ ms}$）。当工程师强行调高光标增益时，神经群体放电的泊松/高斯涨落噪声被同步放大，光标在目标键位附近剧烈震荡过冲（Overshoot），导致误触率呈指数级飙升。
- **2021 年范式跃迁（Willett et al., 2021, *Nature*）**：同一位受试者 T5（颈 4 脊髓损伤瘫痪多年，手部仅剩完全无功能的微弱抽动）、使用完全相同的两块手结区微电极阵列（共 192 通道），仅仅将实验范式从“控制二维光标沿直线移向目标键”切换为**“在脑海中想象握笔在横格纸上原位叠写印刷体字母 `a–z`（Attempted Handwriting）”**，配合循环神经网络（RNN）序列解码，在线实时打字速度瞬间翻倍跃升至 **$90\text{ 字符/分钟}$**（在线原始字符准确率 **$94.1\%$** / 错误率 $5.9\%$，离线叠加通用语言模型自动纠错后字符准确率 **$> 99\%$**，CER 降至 **$0.89\%$**，双向非因果上限 CER 甚至低至 **$0.17\%$**）！

这引出了一个极其深刻的信号检测与信息论问题：**同样是 192 个通道、同样的信噪比预算、同样的动作时长，为什么复杂的曲线手写轨迹反而比简单的点对点直线轨迹更容易被分类器精确区分？**

---

## 二、几何与信号检测严格证明：为什么高频时变速度轨迹更能抵抗神经噪声？

让我们把大脑运动皮层（M1 / PMd 手结区）视作一个**多输入多输出（MIMO）基带调制发射机**，用通信工程中的**星座图最小欧氏距离（Minimum Nearest-Neighbor Euclidean Distance, $d_{\min}$）**给出严格数学证明。

### 1. 线性速度调谐下的神经轨迹能量约束模型
根据第 8 周学过的运动皮层速度群体编码定律，以及 Willett et al. (2021) 的实证结果（笔尖二维速度可解释手结区群体神经总方差的 **$30\%$**，跨验证线性重构即可还原清晰可读的 31 个字符轨迹），设在离散时间步 $t \in \{1, 2, \dots, T\}$ 上，受试者意图执行的第 $m \in \{1, \dots, M\}$ 类动作的二维速度轨迹为 $\mathbf{v}^{(m)}_t \in \mathbb{R}^2$。

假设 $N$ 个神经元对该运动学变量的无噪调谐响应矩阵为 $\mathbf{X}^{(m)} \in \mathbb{R}^{N \times T}$：
$$\mathbf{X}^{(m)} = \mathbf{B} \mathbf{V}^{(m)}, \quad \text{其中 } \mathbf{B} \in \mathbb{R}^{N \times 2} \text{ 为神经元优选方向编码矩阵}, \; \mathbf{V}^{(m)} = \begin{bmatrix} \mathbf{v}^{(m)}_1 & \dots & \mathbf{v}^{(m)}_T \end{bmatrix} \in \mathbb{R}^{2 \times T}$$
为公平比较，所有候选动作均受限于相同的持续时间 $T$ 与总能量/动态范围上界 $\|\mathbf{X}^{(m)}\|_F^2 \le E_{\max}$（即神经元最大发放率有生理饱和上限）。单试次观测为叠加零均值噪声张量 $\mathbf{Z} \in \mathbb{R}^{N \times T}$ 后的矩阵 $\mathbf{Y} = \mathbf{X}^{(m)} + \mathbf{Z}$。

在各向同性高斯白噪声 $\text{vec}(\mathbf{Z}) \sim \mathcal{N}(\mathbf{0}, \sigma^2 \mathbf{I}_{NT})$ 下，最大似然（ML）分类器等价于最小化 Frobenius 范数距离 $\|\mathbf{Y} - \mathbf{X}^{(m)}\|_F$。决定高噪声区误判率上界（Union Bound）的核心几何量不是类别间的平均距离，而是**最近邻距离（Nearest-Neighbor Distance）**：
$$d_{\min} = \min_{m} \min_{k \neq m} \left\| \mathbf{X}^{(m)} - \mathbf{X}^{(k)} \right\|_F, \quad P_{\text{error}} \lesssim Q\!\left(\frac{d_{\min}}{2\sigma}\right)$$

### 2. 一维空间玩具模型的解析推导：从直线（1D 时间维）到折返时变（2D+ 时间维）
为了最直观地看清“时间维度多样性（Temporal Variety）”的威力，我们精确复现并推广 Willett et al. (2021) 图 4f–h 的几何证明：
假设有两个神经元，其调谐方向被严格约束在**同一个一维空间子空间** $\mathbf{u} \in \mathbb{R}^N$（$\|\mathbf{u}\|_2 = 1$）上，且每时刻标量激活幅值受限于 $|s_t| \le A$（即总轨迹能量上限 $\|\mathbf{X}\|_F \le A\sqrt{T}$）。现需设计 $M = 4$ 个不同类别的动作轨迹 $\mathbf{X}^{(m)} = \mathbf{u} (\mathbf{s}^{(m)})^\top$：

- **情形 A：点对点恒定速度直线运动（时间自由度 $D_{\text{temp}} = 1$）**  
  整个时间窗 $t = 1, \dots, T$ 内速度恒定不变，即 $\mathbf{s}^{(m)} = c_m \mathbf{1}_T$，其中标量幅值 $c_m \in [-A, +A]$。  
  将 4 个点塞进一维闭区间 $[-A, +A]$ 内，使任意相邻两点间距最大的唯一最优排布是等距排列：
  $$c_1 = -A, \quad c_2 = -\frac{A}{3}, \quad c_3 = +\frac{A}{3}, \quad c_4 = +A$$
  此时任意类别的最近邻 Frobenius 距离严格被锁死在：
  $$d_{\min}^{\text{(const)}} = \left\| \mathbf{u} (c_{m+1} - c_m) \mathbf{1}_T^\top \right\|_F = \frac{2A}{3}\sqrt{T} \approx 0.667\, A\sqrt{T}$$

- **情形 B：允许轨迹在中途变向一次（时间自由度 $D_{\text{temp}} = 2$，模拟手写笔画拐弯！）**  
  将时间窗对半分为前半段 $t \in [1, T/2]$（取常值 $a_m \in [-A, +A]$）与后半段 $t \in (T/2, T]$（取常值 $b_m \in [-A, +A]$）。注意此时单时刻神经元动态范围约束 $|s_t| \le A$ 与最大总能量约束 $\|\mathbf{X}^{(m)}\|_F \le A\sqrt{T}$ **完全没有增加半分**！  
  但 4 个动作现在可以放置在二维正方体顶点 $(a_m, b_m) \in \{(-A, -A), (-A, +A), (+A, -A), (+A, +A)\}$ 上！任意两个不同动作至少在半个时间窗内相差 $2A$，其最近邻距离跃升为：
  $$d_{\min}^{\text{(time-varying)}} = \sqrt{\frac{T}{2} (2A)^2 + \frac{T}{2} (0)^2} = \sqrt{2}\, A\sqrt{T} \approx 1.414\, A\sqrt{T}$$

> **惊人的信噪比白捡增益**：在完全不增加空间电极数、不突破神经元最大发放率上限的前提下，仅仅允许动作在时间上拐一次弯，$d_{\min}$ 就扩大到了原来的 $\frac{\sqrt{2}}{2/3} = \frac{3\sqrt{2}}{2} \approx \mathbf{2.12\text{ 倍}}$（等效信噪比提升 $+6.5\text{ dB}$）！若要区分 $M = 26$ 个英文字母：在二维平面上画 26 条等角度辐射直线，相邻夹角仅 $\Delta\theta = \frac{2\pi}{26} \approx 13.8^\circ$，弦长系数 $2\sin(\pi/26) \approx 0.241$，极易在噪声下相互串台；而 26 个字母拥有上挑、下竖、顺逆时针圆弧的多段时序组合，直接将 26 个类别摊开到了高维时空超球面上！

### 3. 参与比（Participation Ratio）实测印证与时间相关红噪声优势
为定量度量真实神经记录的空间与时间有效维数，计算神经科学使用特征值谱的**参与比（Participation Ratio, PR）**：对展开后的类别平均神经响应协方差特征值 $\{\lambda_i\}$，定义
$$\text{PR} = \frac{\left(\sum_{i} \lambda_i\right)^2}{\sum_{i} \lambda_i^2}$$
（直观检验：若仅 1 个特征值非零，则 $\text{PR}=1$；若 $K$ 个特征值相等，则 $\text{PR}=K$）。Willett et al. (2021) 在受试者 T5 身上对比 16 个一笔写成的字母与 16 条直线运动，实测发现：
- **空间维度（Spatial Dimensionality）**：手写字母仅为直线运动的 **$1.24\text{ 倍}$**（95% CI $[1.19, 1.30]$）——因为两者共享同一低维手部运动流形；
- **时间维度（Temporal Dimensionality）**：手写字母高达直线运动的 **$2.65\text{ 倍}$**（95% CI $[2.58, 2.72]$），直接驱动了实测最近邻欧氏距离提升 **$72\%$**（95% CI $[60\%, 86\%]$）！
- **抗时间相关慢漂移噪声（EE 频域滤波直觉）**：真实大脑皮层的背景神经噪声并非白噪声，而是集中在低频段的粉红/慢涨落噪声（协方差 $\Sigma_{\text{time}}$ 的大特征值集中在直流与 $< 2\text{ Hz}$ 低频基函数上）。点对点直线运动的速度信号近似矩形方波（能量同样集中在低频直流附近），与低频相关噪声正面撞车，马氏距离（Mahalanobis Distance）$\sqrt{\Delta\mathbf{x}^\top \Sigma^{-1} \Delta\mathbf{x}}$ 严重缩水；而手写笔画包含 $3\text{–}8\text{ Hz}$ 的高频笔尖速度交替反转，把信号能量调制到了噪声功率谱密度 $\Sigma(\omega)$ 较低的高频正交子空间中！

---

## 三、瘫痪患者无物理轨迹时的“鸡蛋死锁”破解：时间扭曲（Time-Warping）与强制对齐

现在进入 SWE 算法落地的第一个核心难题：**T5 的手完全瘫痪，手里根本没有真笔和数位板！** 当屏幕上提示句子 `"few black taxis drive..."`，T5 在心里默写完这串句子，我们录到了长达十余秒的 $192$ 通道脉冲序列 $\mathbf{X}_{1:T}$，但**我们完全不知道他在哪一毫秒开始写 `'f'`、哪一毫秒写完 `'e'` 进入 `'w'`！** 没有帧级标签 $y_t$，如何训练序列神经网络？

Willett et al. (2021) 与现代语音/手写 BCI 确立了两条互补技术路径：

### 路径一：分阶段“孤立字时间扭曲模板 $\to$ HMM 强制对齐 $\to$ 切片重组增强”（Willett 2021 方案）
1. **孤立单字符试次仿射/分段线性时间扭曲（Time-Warping Alignment, Williams et al., 2020）**：  
   先让患者按 `Go` 提示逐个独立默写单字符（每个字符重复 27 次）。由于人类每次默写的反应潜伏期与快慢节奏有 $\pm 20\%$ 波动，若直接跨试次平均，波峰波谷会相互抵消抹平！通过无监督时间扭曲优化每个试次的递增时间映射函数 $\omega_k(t) \approx a_k t + b_k$（满足单调因果约束），最小化试次神经活动 $\mathbf{X}^{(k)}(\omega_k(t))$ 与类别共享时空模板 $\bar{\mathbf{M}}^{(c)}(t)$ 的均方误差，即可对齐并提炼出 31 个字符的高信噪比神经模板！
2. **隐马尔可夫模型（Forced-Alignment HMM）自动打标与合成句子切片库（Snippet Library）**：  
   用上述单字符神经模板初始化左到右 HMM 状态机，对整句无对齐神经流做 Viterbi 强制对齐，精准定位整句中每个字母的起始时刻；更绝妙的是，在小样本防过拟合中，将已切分出的真实单字符神经片段存入切片库，随机抽取、在时间轴上人工拉伸/压缩至多 $30\%$ 并重新拼接成海量**合成神经句子（Synthetic Sentences）**，再叠加输入高斯白噪声与慢变特征均值随机游走偏置（Artificial Mean Drift Noise），使两层 GRU 网络在仅有数小时真实神经数据时也能获得极强的泛化能力！

### 路径二：端到端连接时序分类（CTC, Graves et al., 2006）—— 彻底解放帧级对齐！
到了 2023 年的语音神经假体（Willett et al., 2023; Metzger et al., 2023），面对每秒涌出十余个连读音素、根本不存在清晰音素边界的连续语音流，工业界全面转向了端到端 **Connectionist Temporal Classification (CTC)** 损失函数。

---

## 四、CTC（连接时序分类）核心数学原理与 $O(T \cdot |\mathbf{y}|)$ 前向动态规划严格推导

设输入神经特征序列为 $\mathbf{X} = (\mathbf{x}_1, \dots, \mathbf{x}_T)$（例如按 $20\text{ ms}$ 或 $80\text{ ms}$ 帧步长采样的特征流，总帧数 $T$），目标离散符号序列（字母或音素）为 $\mathbf{y} = (y_1, y_2, \dots, y_U)$，其中词表符号集为 $\mathcal{L}$，且满足序列长度远小于帧数 $U \le T$。

### 1. 为什么必须引入空白标记 $\epsilon$（`<blk>`）？—— 折叠算子 $\mathcal{B}(\pi)$ 的拓扑必要性
初学者最爱问的问题是：*“既然一个字母 `'a'` 持续了 4 帧，为什么不直接定义一个只把连续重复字母合并的映射 `aaaa -> a`，省掉空白符 $\epsilon$？”*
- **致命反例**：考虑英语单词 `"too"`、`"book"`、`"need"`（字母级连写 `'o'` `'o'`、`'e'` `'e'`）或短语 `"good day"`（跨词音素 `/d/` `/d/` 连读）。如果折叠算子仅合并连续相同符号而没有空白符 $\epsilon$，那么无论帧级路径是 `t o o` 还是 `t o o o o`，折叠后统统变成 `"to"`，**模型在数学拓扑上永远无法输出任何包含相邻重复符号的合法序列！**
- **CTC 扩展字母表与两步多对一折叠算子 $\mathcal{B} : (\mathcal{L} \cup \{\epsilon\})^T \to \mathcal{L}^{\le T}$**：  
  在原始字母表 $\mathcal{L}$ 外扩充一个专用的**空白标记（Blank Token）$\epsilon$**（记 $\mathcal{L}' = \mathcal{L} \cup \{\epsilon\}$）。神经网络在每一帧 $t$ 经过 Softmax 输出 $|\mathcal{L}'|$ 维概率向量 $\mathbf{p}_t$，其中 $p_t(k \mid \mathbf{X})$ 表示第 $t$ 帧发射符号 $k \in \mathcal{L}'$ 的概率。对于任意长度为 $T$ 的帧级路径 $\pi = (\pi_1, \dots, \pi_T) \in (\mathcal{L}')^T$，算子 $\mathcal{B}(\pi)$ 按严格顺序执行**两步不可交换操作**：
  1. **第一步**：合并路径中所有**相邻连续相同**的符号（包括合并连续的 $\epsilon$，但尚未删除 $\epsilon$！）；
  2. **第二步**：删除剩余序列中所有的空白符 $\epsilon$。

  **实例验算**：
  - $\mathcal{B}(t, \epsilon, o, o, \epsilon, o) \xrightarrow{\text{第1步去重}} (t, \epsilon, o, \epsilon, o) \xrightarrow{\text{第2步删}\epsilon} (t, o, o) = \text{"too"}$（中间的 $\epsilon$ 成功充当了两个相同字母 `'o'` 之间的隔离墙！）；
  - $\mathcal{B}(t, \epsilon, o, o, o, \epsilon) \xrightarrow{\text{第1步去重}} (t, \epsilon, o, \epsilon) \xrightarrow{\text{第2步删}\epsilon} (t, o) = \text{"to"}$。
  > **注意易混淆概念**：在语音神经假体（如 Willett 2023 与 Metzger 2023）中，词表通常同时包含 **CTC 空白符 `<blk>`（$\epsilon$）** 与 **词间静音/分隔符 `<sil>`**！`<blk>` 是纯数学对齐辅助符，在 $\mathcal{B}(\pi)$ 中被彻底擦除，表示“当前帧无新音素跳变”；而 `<sil>` 是真实的显式输出标签（属于 $\mathcal{L}$），用于指示单词与单词之间的语法边界！

### 2. 条件独立假设下的指数级路径求和困境
在给定编码器（如 5 层 GRU）提取完上下文隐状态后，CTC 假设各帧发射在条件于 $\mathbf{X}$ 时相互独立：单条路径 $\pi$ 的概率为 $P(\pi \mid \mathbf{X}) = \prod_{t=1}^T p_t(\pi_t \mid \mathbf{X})$。目标标签序列 $\mathbf{y}$ 的总条件概率是所有能被 $\mathcal{B}$ 折叠为 $\mathbf{y}$ 的合法帧级路径集合 $\mathcal{B}^{-1}(\mathbf{y})$ 的概率之和：
$$P(\mathbf{y} \mid \mathbf{X}) = \sum_{\pi \in \mathcal{B}^{-1}(\mathbf{y})} \prod_{t=1}^{T} p_t(\pi_t \mid \mathbf{X})$$
若 $T = 100$，$|\mathcal{L}'| = 41$，总路径数高达 $41^{100} \approx 10^{161}$，直接穷举完全不可行！

### 3. 扩展状态图与 $O(T \cdot |\mathbf{y}'|)$ 前向动态规划（Forward Algorithm）严格推导
为利用动态规划消除重复子问题，我们在目标序列 $\mathbf{y} = (y_1, \dots, y_U)$ 的首尾及每两个字符之间都插入空白符 $\epsilon$，构造长度为 $S = 2U + 1$ 的**扩展目标序列 $\mathbf{y}'$**（下标从 $1$ 计到 $S$）：
$$\mathbf{y}' = (\epsilon, \; y_1, \; \epsilon, \; y_2, \; \epsilon, \; \dots, \; \epsilon, \; y_U, \; \epsilon)$$
即奇数位置 $y'_{2u+1} = \epsilon$，偶数位置 $y'_{2u} = y_u$。定义前向变量 $\alpha_t(s)$ 为：**前 $t$ 帧输出前缀子串恰好折叠匹配到扩展序列状态 $s \in \{1, \dots, S\}$ 的所有合法部分路径概率之和**。

```mermaid
flowchart LR
    s1["s=1: ε"] -->|"自环停留"| s1
    s1 -->|"s-1 → s"| s2["s=2: y₁"]
    s2 -->|"自环停留"| s2
    s2 -->|"s-1 → s"| s3["s=3: ε"]
    s3 -->|"自环停留"| s3
    s3 -->|"s-1 → s"| s4["s=4: y₂"]
    s2 -.->|"仅当 y₂ ≠ y₁ 时允许跳过 ε\n(s-2 → s)"| s4
    s4 -->|"自环停留"| s4
```

1. **边界初始化（$t = 1$）**：第 1 帧只能从开头的空白符 $s=1$（$\epsilon$）或第一个真实字符 $s=2$（$y_1$）起步，其余位置均为 $0$：
   $$\alpha_1(1) = p_1(\epsilon \mid \mathbf{X}), \qquad \alpha_1(2) = p_1(y_1 \mid \mathbf{X}), \qquad \alpha_1(s) = 0 \quad (\forall s > 2)$$
2. **状态转移递推方程（$t = 2, \dots, T$）**：对于任意扩展位置 $s \in \{1, \dots, S\}$，仔细考察上一帧 $t-1$ 可以从哪些位置合法跳入 $s$：
   - **情形一**：当前状态 $s$ 是空白符（$y'_s = \epsilon$），**或者**当前真实字符与前一个真实字符**相同**（$y'_s = y'_{s-2}$，如 `"too"` 中的第二个 `'o'`！此时**严禁跳过中间隔离空白态 $s-1$**，否则两个连续 `'o'` 会粘连坍缩成一个 `'o'`！）：
     $$\alpha_t(s) = \big[\alpha_{t-1}(s) + \alpha_{t-1}(s-1)\big] \cdot p_t(y'_s \mid \mathbf{X})$$
   - **情形二**：当前状态 $s$ 是非空白符且与前一个真实字符**不同**（$y'_s \neq \epsilon$ 且 $y'_s \neq y'_{s-2}$）：此时既可以从前一个空白态 $s-1$ 走来，也可以不经过空白帧直接从上一个不同字符 $s-2$ 跳入：
     $$\alpha_t(s) = \big[\alpha_{t-1}(s) + \alpha_{t-1}(s-1) + \alpha_{t-1}(s-2)\big] \cdot p_t(y'_s \mid \mathbf{X})$$
   （约定越界项 $\alpha_{t-1}(0) = \alpha_{t-1}(-1) = 0$；注意若某字符序列包含 $R$ 对连续重复字符，其最短合法帧数下界为 $T_{\min} = U + R$，若 $T < U + R$ 则概率严格为 $0$！）。
3. **终止边缘求和（$t = T$）**：最后第 $T$ 帧既可以停在末尾的最后一个真实字符 $S-1$（$y_U$），也可以停在末尾空白符 $S$（$\epsilon$）：
   $$P(\mathbf{y} \mid \mathbf{X}) = \alpha_T(S) + \alpha_T(S-1), \qquad \mathcal{L}_{\text{CTC}} = -\log \big(\alpha_T(S) + \alpha_T(S-1)\big)$$

> **SWE 生产级实现铁律（对数域下溢防护）**：  
> 当帧数 $T = 200$ 时，概率连乘 $\prod p_t \sim 10^{-150}$ 极易在 `float32`（最小正规数 $\approx 1.18 \times 10^{-38}$）中直接下溢归零，导致 $-\log(0) = +\infty / \text{NaN}$ 炸毁反向传播梯度！因此工程手写 CTC 前向/束搜索时，**严禁存储线性概率 $\alpha_t(s)$**，必须全程存储对数概率 $\tilde{\alpha}_t(s) = \log \alpha_t(s)$，并用数值稳定的 `logsumexp(a, b) = max(a, b) + log1p(exp(-|a - b|))` 替代一切加法运算（详见本周 [week09_lab_ctc_speech_and_icms.py](../labs/week09_lab_ctc_speech_and_icms.py) 第 31–150 行的双精度零误差实现）！

> 💡 **求职项目灵感火花（Portfolio Spark）**：  
> 想做一个极具极客趣味的交互小作品？利用 Willett et al. (2021) 证明的**“最大化最近邻欧氏距离人工符号表（Optimized Neural Alphabet，见原文 Extended Data Fig. 6）”**思想，你可以用 Python / Web Canvas 写一个 **「Stenography-for-Brain 神经速记符号演化器」**：用梯度下降在二维速度空间自动演化出一套在相关神经粉红噪声下比拉丁字母 `a–z` 误码率低 $3\times$ 的“外星速记笔画集”，再配上手写板/鼠标模拟噪声神经通道+实时 CTC 解码竞赛小游戏——面试官玩上 30 秒就能瞬间记住你对高维信号几何与序列解码的深刻功力！

---

## 五、Day 1 核心小结与课后练习指引

- **今日核心收获**：
  1. 穿透线性调谐与星座图最近邻距离 $d_{\min}$ 严格证明了：手写等高曲率时变运动将时间参与比提高了 $2.65\times$、最近邻距离扩大了 $72\%$，从而在不增加电极数的条件下将通信速率推上 $90\text{ 字符/分钟}$。
  2. 掌握了解决瘫痪患者无物理时间戳的两大武器：孤立试次时间扭曲 + HMM 切片合成增强，以及端到端 CTC 损失函数。
  3. 吃透了 CTC 扩展序列 $\mathbf{y}'$、空白符 $\epsilon$ 解决连续相同字符粘连的拓扑机制，以及 $O(T\cdot U)$ 对数域前向动态规划递推方程。

- **今日课后任务**（详见 [Week09_Daily_Exercises.md](../exercises/Week09_Daily_Exercises.md) **Day 1 习题组 Q1.1 – Q1.3**）：
  - **Q1.1**：手算时间参与比（Participation Ratio）与二维/四维时变轨迹的最近邻距离增益比。
  - **Q1.2**：给定 $T=4$ 帧概率表，手推含重复字符 `"oo"` 与无重复字符 `"on"` 的精确 CTC 前向概率及最短所需帧数 $T_{\min}$ 通项公式。
  - **Q1.3**：剖析为何“朴素贪心 CTC 折叠（Greedy Collapse）”在面对跨 `<blk>` 分裂概率分布时会选错前缀，而前缀束搜索（Prefix Beam Search）能通过双状态 $(P_b, P_{nb})$ 修复该偏差。
