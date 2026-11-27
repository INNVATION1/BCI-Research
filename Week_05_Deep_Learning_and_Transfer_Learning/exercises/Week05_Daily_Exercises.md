# 第 5 周课后习题集（Day 1 – Day 7 每日同步精练 · 共 21 题）

> **做题须知**：  
> 1. 本习题集严格对标一线脑机接口研发岗（算法研究员 / 实时推理系统工程师）笔试与深水区技术面试深度，涵盖**张量拓扑数学证明、单标量级参数与算力核算、因果流式算子推导、数据增强投毒故障审计、矩阵极分解与秩亏求逆证明、顶刊审稿级批判以及纯 NumPy 生产级代码实现**。  
> 2. 请务必先合上讲义在草稿纸与编辑器中独立作答，全部完成后再翻阅独立答案册 [Week05_Reference_Solutions.md](Week05_Reference_Solutions.md) 逐步骤核对。

---

## Day 1 习题组：通用 CNN 失效机理与 ShallowConvNet-FBCSP 数学同构

### Q1.1 【导联行置换等变性严格证明与 `3×3` 卷积反例构造】
设单试次多通道脑电矩阵为 $X \in \mathbb{R}^{C \times T}$，$P \in \{0, 1\}^{C \times C}$ 为任意行置换矩阵（满足 $P^\top P = P P^\top = I_C$，代表仅仅改变数据文件中 $C$ 个电极通道的存储行顺序）。
1. 证明：核尺寸为 $(C, 1)$ 的全通道空间滤波算子 $f_{\mathbf{w}}(X) = \mathbf{w}^\top X$（其中 $\mathbf{w} \in \mathbb{R}^C$）在参数空间上对任意置换 $P$ 严格重参数化等价（即总存在唯一变换后的核 $\tilde{\mathbf{w}}$ 使得对一切输入 $X$ 恒有 $f_{\tilde{\mathbf{w}}}(PX) = f_{\mathbf{w}}(X)$）。
2. 构造一个极简的具体数值反例：设 $C = 4, T = 1$，通道向量为 $\mathbf{x} = [x_1, x_2, x_3, x_4]^\top$，使用不补零（`valid`）的一维沿通道局部共享卷积核 $\mathbf{k} = [1, -1]^\top$（尺寸 $2 \times 1$，模拟局部相邻行差分）。写出原始顺序下的输出向量 $\mathbf{y} \in \mathbb{R}^3$，以及将第 2 行与第 3 行交换（置换为 $[x_1, x_3, x_2, x_4]^\top$）后任意重排该长度为 2 的共享卷积核能否恢复原输出集合？由此一针见血总结为什么把 10-20 电极列表直接喂给图像局部卷积属于拓扑建模错误。

### Q1.2 【跨采样率部署超参数物理换算】
你在复现一套开源 `ShallowConvNet` 模型，原仓库针对 $F_s = 250\text{ Hz}$ 脑电设定的标准结构为：
- 输入试次窗长 $2.0\text{ s}$（$C = 32, T = 500$）；
- 第 1 层时域卷积：`40` 个核，尺寸 `(1, 25)`，`padding='valid'`，带偏置；
- 第 2 层空间卷积：`40` 个核，尺寸 `(32, 1)`，`padding='valid'`，无偏置 + `BatchNorm(40)`；
- 池化层：`Square -> AvgPool2D(kernel=(1, 75), stride=(1, 15)) -> Log`；
- 分类头：`Flatten -> Dense(2, bias=True)`。

现在医院合作方发来的新设备数据采样率为 **$F_s' = 1000\text{ Hz}$**（同样截取 $2.0\text{ s}$ 试次，即 $T' = 2000$，且不允许先降采样，要求直接在 $1000\text{ Hz}$ 原始流上保持**完全一致的物理频率分辨率、池化积分时长与滑动时间步长**）：
1. 写出在 $F_s' = 1000\text{ Hz}$ 下应当修改的时域卷积核尺寸 $K_t'$、池化窗尺寸 $L_p'$ 与池化步长 $S_p'$；
2. 精确计算出修改后该网络在 $F_s' = 1000\text{ Hz}$ 下的**展平特征维度**与**全网可训练标量参数总数**（对比原 $250\text{ Hz}$ 版本增加了多少个参数，多在哪里？）。

### Q1.3 【对数方差稳定化（Variance-Stabilizing Transform）与梯度奇点推导】
设窄带高斯脑电经空间滤波与长度 $L$ 窗口均方池化后的频带样本功率服从缩放卡方分布 $P \sim \frac{\sigma^2}{\nu} \chi^2_\nu$（已知其期望 $\mathbb{E}[P] = \sigma^2$，方差 $\text{Var}(P) = \frac{2\sigma^4}{\nu}$）。
1. 利用一阶泰勒展开（Delta Method：$\text{Var}(g(P)) \approx [g'(\mathbb{E}[P])]^2 \text{Var}(P)$），证明经过对数激活 $Z = \log(P)$ 后，$Z$ 的渐近方差**不再依赖真实功率水平 $\sigma^2$**（即实现了异方差向同方差的转换）！
2. 写出安全对数激活函数 $g_\epsilon(p) = \log(\max(p, \epsilon))$（$\epsilon = 10^{-6}$）关于输入 $p$ 的精确分段导数 $\frac{dg_\epsilon(p)}{dp}$，并对比说明 `torch.log(torch.clamp(p, min=1e-6))` 与 `torch.log(p + 1e-6)` 在 $p = 0$ 处的梯度差异。

---

## Day 2 习题组：EEGNet 精确解剖、算子融合与因果流式改造

### Q2.1 【EEGNet 表 3 全参数手工复现（精确到个位数）】
依据 Lawhern et al. (2018) 表 2 的官方定义（所有卷积层 `bias=False`，`BatchNorm` 含 $\gamma,\beta$，仅 `Dense` 层 `bias=True`，取 $F_2 = D \cdot F_1$，$K_1 = 64, K_2 = 16, P_1 = 4, P_2 = 8$）：
1. 推导出可训练总参数量关于 $(C, T, F_1, D, N)$ 的封闭代数多项式（设 $T$ 为 $32$ 的整数倍）。
2. 代入 64 通道 P300 数据集参数（$C = 64, T = 128, N = 2$），分别手工算出 `EEGNet-4,2` 与 `EEGNet-8,2` 的总参数量，验证是否精确等于论文表 3 中的 **`1,066`** 与 **`2,258`**！
3. 代入 56 通道 ERN 数据集参数（$C = 56, T = 160, N = 2$），验证是否精确等于论文表 3 中的 **`1,082`** 与 **`2,290`**！

### Q2.2 【嵌入式推理加速：`Conv + BatchNorm` 零开销代数权重融合】
在将训练好的 `EEGNet` 部署到移动端或单片机进行在线推理（`eval` 模式）时，第 $f$ 个无偏置卷积通道输出为 $u_f = \mathbf{w}_f^\top \mathbf{x}$，紧随其后的 `BatchNorm` 层执行固定归一化变换：
$$y_f = \gamma_f \cdot \frac{u_f - \mu_f}{\sqrt{\sigma_f^2 + \epsilon}} + \beta_f$$
其中 $\mu_f, \sigma_f^2$ 为训练阶段统计完毕并冻结的全局均值与方差，$\gamma_f, \beta_f$ 为学到的缩放与平移参数。
1. 推导如何将这两步合并为**单层带偏置的等效卷积** $y_f = \tilde{\mathbf{w}}_f^\top \mathbf{x} + \tilde{b}_f$，给出 $\tilde{\mathbf{w}}_f$ 与 $\tilde{b}_f$ 的精确表达式。
2. 如果某个初级工程师在线上实时单帧推理（每次只喂入 1 个最新试次 `batch_size = 1`）时忘记调用 `model.eval()`，使网络依然处于 `model.train()` 模式，请分析 `BatchNorm` 在 Block 1 空间卷积输出 `(1, D*F_1, 1, T)` 上到底干了什么，以及为什么这会严重破坏“振幅编码强度”的判别信息？

### Q2.3 【两级因果膨胀 EEGNet 的总历史感受野与环形缓冲区尺寸设计】
假设你构建了一个实时流式因果版 **Causal-Dilated-EEGNet**，采样率 $F_s = 250\text{ Hz}$：
- 第 1 级：因果时域卷积核长 $K_1 = 65$，膨胀率 $d_1 = 1$，步长 $1$；
- 紧接因果无重叠均值池化 `AvgPool(kernel=4, stride=4)`（每攒够 4 个点输出 1 个降采样点）；
- 第 2 级：在 $62.5\text{ Hz}$ 特征流上串联两层因果膨胀深度可分离卷积，核长均为 $K_2 = 9$，膨胀率依次为 $d_{2,a} = 1$ 和 $d_{2,b} = 2$。
1. 分别写出第 1 级、第 2a 级和第 2b 级卷积各自所需的**左填充零样本数**（即各级 FIFO 状态缓冲区的最小历史槽位数）。
2. 计算第 2b 级最后一个输出点在原始 $250\text{ Hz}$ 输入序列上跨越的**总历史有效感受野（Receptive Field）采样点数与物理秒数**，并说明为什么“拥有 $1.2\text{ s}$ 历史感受野”**并不意味着**在线系统有 $1.2\text{ s}$ 的输出延迟！

---

## Day 3 习题组：FBCNet、EEG-Conformer 与生理合法数据增强审计

### Q3.1 【FBCNet `LogVarLayer` 反向传播链式求导与常数信号退化边界】
设某空间滤波通道在一个含 $L$ 个采样点的时间子窗内的输入序列为 $\mathbf{u} = [u_1, u_2, \dots, u_L]^\top \in \mathbb{R}^L$，局部均值为 $\bar{u} = \frac{1}{L}\sum_{t=1}^L u_t$，局部方差为 $s^2 = \frac{1}{L}\sum_{t=1}^L (u_t - \bar{u})^2$，对数方差输出定义为：
$$v = \log(s^2 + \epsilon), \quad (\epsilon > 0)$$
1. 严格推导输出标量 $v$ 对第 $k$ 个时间采样点 $u_k$ 的精确偏导数 $\frac{\partial v}{\partial u_k}$（注意 $\bar{u}$ 本身也是 $u_k$ 的函数，务必验证 $\sum_{k=1}^L \frac{\partial v}{\partial u_k} = 0$！）。
2. 物理意义诠释：$\sum_{k=1}^L \frac{\partial v}{\partial u_k} = 0$ 这一梯度零和恒等式，意味着反向传播回前一层空间滤波器的梯度自动滤除了什么频段的干扰？

### Q3.2 【纯 Transformer vs. EEG-Conformer 算力与显存悬殊账本】
设单试次脑电有 $C = 64$ 导联，时长 $4.0\text{ s}$，采样率 $F_s = 250\text{ Hz}$（总点数 $T = 1000$），自注意力嵌入维度 $d = 64$（单头简化计算）：
- **方案甲（Naive Raw-Sample Transformer）**：直接将每个时刻 $t \in \{1,\dots,1000\}$ 的 64 导联向量线性投影为 Token，序列长度 $L_{\text{甲}} = 1000$；
- **方案乙（EEG-Conformer）**：先经 `(1, 25)` `valid` 时域卷积 $\rightarrow$ `(64, 1)` 空间卷积 $\rightarrow$ `AvgPool(kernel=(1, 75), stride=(1, 15))` 提取局部 Patch Token，序列长度为 $L_{\text{乙}}$。
1. 精确计算 $L_{\text{乙}}$ 的整数值；
2. 计算单层自注意力核心矩阵乘法（$Q K^\top$ 与 $\text{Attn} \cdot V$，合计约 $2 L^2 d$ 次乘加）在方案甲与方案乙下的 MACs 比值，以及存储 FP32 注意力权重矩阵 $A \in \mathbb{R}^{B \times H \times L \times L}$（设 `Batch=32, Heads=8`）各自的显存占用字节数！

### Q3.3 【生产级 Code Review：揪出数据增强管线中的 3 处致命投毒/泄露 Bug】
审查下面这段某候选人提交的“四分类运动想象（`0:左手, 1:右手, 2:双足, 3:舌头`）+ P300 通用高分增强预处理脚本”，精准指出其中隐藏的 **3 处严重方法论/神经物理错误**，并说明每一处会导致测试指标虚高还是测试性能崩溃，最后给出正确修复方案：

```python
def prepare_bci_dataset_buggy(X_continuous_trials, y_labels, lr_swap_indices, is_erp=False):
    # X_continuous_trials: (N, C, 1000) @ 250 Hz; y_labels: (N,) in {0, 1, 2, 3}
    X_aug, y_aug = [], []
    for x, y in zip(X_continuous_trials, y_labels):
        # 1) 密集滑动窗口裁剪 (窗长 500 点, 步长 25 点 -> 95% 重叠!)
        for start in range(0, 501, 25):
            crop = x[:, start : start + 500]
            X_aug.append(crop)
            y_aug.append(y)
            # 2) 幅值极性翻转增强
            X_aug.append(-crop)
            y_aug.append(y)
            # 3) 左右半球对称导联镜像交换 (如 C3 <-> C4)
            X_aug.append(crop[lr_swap_indices, :])
            y_aug.append(y)

    X_all = np.stack(X_aug)
    y_all = np.array(y_aug)
    # 随机打乱 8:2 划分训练集与测试集
    perm = np.random.permutation(len(y_all))
    split = int(0.8 * len(y_all))
    return X_all[perm[:split]], y_all[perm[:split]], X_all[perm[split:]], y_all[perm[split:]]
```

---

## Day 4 习题组：欧氏空间对齐（EA）线性代数定理、旋转盲区与秩亏修复

### Q4.1 【EA 单被试内 CSP 谱不变性与跨被试协方差中心统一证明】
设某受试者有两类运动想象试次，第 $c \in \{1, 2\}$ 类的类平均空间协方差矩阵为 $\Sigma_c = \frac{1}{n_c}\sum_{i \in \mathcal{I}_c} X_i X_i^\top \succ 0$，假设两类样本数相等（$n_1 = n_2 = n/2$），故全试次算术平均参考矩阵为 $\bar{R} = \frac{1}{2}(\Sigma_1 + \Sigma_2)$。
1. 证明：对该受试者全体试次施加欧氏对齐 $\tilde{X}_i = \bar{R}^{-1/2} X_i$ 后，对齐空间内的两类平均协方差满足 $\tilde{\Sigma}_1 + \tilde{\Sigma}_2 = 2 I_C$！
2. 由此证明：在对齐后的空间求解广义特征值问题 $\tilde{\Sigma}_1 \tilde{\mathbf{w}} = \lambda (\tilde{\Sigma}_1 + \tilde{\Sigma}_2) \tilde{\mathbf{w}}$，直接退化为对单个实对称矩阵 $\frac{1}{2}\tilde{\Sigma}_1$ 的**标准正交特征值分解**，且其特征值谱 $\{\lambda_k\}_{k=1}^C$ 与原始未对齐 CSP 广义特征值 $\Sigma_1 \mathbf{w} = \lambda (\Sigma_1 + \Sigma_2) \mathbf{w}$ **完全相等**（且 $\tilde{\mathbf{w}} \propto \bar{R}^{1/2} \mathbf{w}$）！既然单被试内特征值完全不变，为什么在跨被试场景下 `EA-CSP-LDA` 却远胜于未对齐的 `CSP-LDA`？

### Q4.2 【极分解视角下的 EA 正交旋转盲区（Concept Shift）定量反例】
考虑一个简化的双通道脑电模型（通道 1 为 `C3`，通道 2 为 `C4`）：
- 源域标准受试者：左手想象（$y=0$）时两通道独立零均值振荡功率为 $\Sigma^{(S)}_{y=0} = \text{diag}(2.0, 0.5)$；右手想象（$y=1$）时为 $\Sigma^{(S)}_{y=1} = \text{diag}(0.5, 2.0)$（两类等概出现）。
- 目标新受试者：皮层生理完全相同，但实验员不小心把电极帽顺时针旋转了角度 $\theta$，即目标观测信号为 $X^{(T)} = Q(\theta) S$，其中二维旋转矩阵 $Q(\theta) = \begin{bmatrix} \cos\theta & -\sin\theta \\ \sin\theta & \cos\theta \end{bmatrix}$。
1. 计算源域受试者的 EA 参考矩阵 $\bar{R}_S$ 与目标受试者的 EA 参考矩阵 $\bar{R}_T$（用 $\theta$ 表示，利用 $\cos^2\theta + \sin^2\theta = 1$ 化简！）。
2. 根据第 1 问结果，写出 EA 对目标受试者施加的变换矩阵 $\bar{R}_T^{-1/2}$——它是否改变了目标受试者的任何一丁点信号？当旋转角跨越什么临界值 $\theta_c$ 时，源域最优分类器（比较通道 1 与通道 2 的功率大小）在目标受试者上的分类准确率会从 $100\%$ 瞬间跌成 $0\%$？

### Q4.3 【全脑共同平均参考（CAR）下的子空间伪逆欧氏对齐严格推导】
设原始满秩脑电试次先经过了 $C$ 通道共同平均参考 $X_{\text{CAR}, i} = H_C X_i$，其中中心化正交投影阵 $H_C = I_C - \frac{1}{C}\mathbf{1}_C \mathbf{1}_C^\top$。记 $\bar{R}_{\text{CAR}} = \frac{1}{n}\sum_{i=1}^n X_{\text{CAR}, i} X_{\text{CAR}, i}^\top$，已知其在零和子空间 $\mathcal{V} = \{\mathbf{v} \in \mathbb{R}^C : \mathbf{1}_C^\top \mathbf{v} = 0\}$ 上严格正定，特征分解为：
$$\bar{R}_{\text{CAR}} = \sum_{k=1}^{C-1} \lambda_k \mathbf{u}_k \mathbf{u}_k^\top + 0 \cdot \mathbf{u}_C \mathbf{u}_C^\top, \qquad \text{其中 } \lambda_1, \dots, \lambda_{C-1} > 0,\; \mathbf{u}_C = \frac{1}{\sqrt{C}}\mathbf{1}_C$$
定义摩尔-彭罗斯伪逆半幂算子为 $\bar{R}_{\text{CAR}}^{+1/2} = \sum_{k=1}^{C-1} \lambda_k^{-1/2} \mathbf{u}_k \mathbf{u}_k^\top$，令对齐后试次为 $\tilde{X}_i = \bar{R}_{\text{CAR}}^{+1/2} X_{\text{CAR}, i}$。
1. 严格证明对齐后所有试次的平均协方差矩阵满足：$\frac{1}{n}\sum_{i=1}^n \tilde{X}_i \tilde{X}_i^\top = H_C$（而非 $I_C$，但精确等于 $(C-1)$ 维有效无参考子空间上的单位恒等算子！）。
2. 对比该伪逆截断法与添加收缩项 $(\bar{R}_{\text{CAR}} + \gamma I_C)^{-1/2}$ 在下游衔接 `EEGNet` 时的异同与各自工程优势。

---

## Day 5 习题组：神经基础大模型机制剖析与边缘端硬件算账

### Q5.1 【BIOT 扁平化导联-时间 Token 的标准注意力 vs. 线性注意力复杂度核算】
在 ICU 连续脑电监测中，输入为 $C = 64$ 导联、时长 $10\text{ s}$、按 $1\text{ s}$ 窗长与 $0.5\text{ s}$ 重叠步长切分 Patch（每条导联产生 $W = \frac{10 - 1}{0.5} + 1 = 19$ 个时间 Patch），总扁平化序列长度 $N = C \times W = 1216$，隐藏层维度 $d = 256$。
1. 若某次采集中有 $8$ 个电极导联脱落损坏，BIOT 模型的新序列长度 $N'$ 变为多少？是否需要修改模型任何权重维度？
2. 在完整 64 导联（$N = 1216$）下，对比单层标准自注意力（复杂度 $2 N^2 d$）与低秩核投影维 $r = 32$ 的线性自注意力（复杂度约 $2 N r d$）的乘加运算次数与压缩比。

### Q5.2 【为什么 LaBraM 拒绝直接在原始低信噪比时域波形上做掩码 MSE 重建？】
设被掩码的 $1\text{ s}$ 脑电片段真实信号由一个幅度固定为 $A > 0$、频率固定为 $\omega_0$、但**试次间相位完全均匀随机**（未锁相于掩码边界，$\phi \sim \mathcal{U}[0, 2\pi)$，且与上下文未掩码窗口因非平稳相位滑移而条件独立）的神经节律加上零均值独立噪声 $\eta(t)$ 组成：
$$x(t) = A \cos(\omega_0 t + \phi) + \eta(t)$$
1. 若自监督编码-解码器在无法获知随机初相 $\phi$ 的条件下，被迫输出一个确定性时域预测波形 $\hat{x}(t)$ 以最小化期望时域均方误差 $\mathcal{L}_{\text{time}} = \mathbb{E}_{\phi, \eta}\!\left[\int_0^1 (\hat{x}(t) - x(t))^2 dt\right]$，用变分/求导证明**全局最优预测波形竟然恒为零函数 $\hat{x}^*(t) \equiv 0$**（即所谓的“均值坍缩 / 相位抹杀效应”）！
2. 反之，若像 LaBraM 的神经分词器一样，将重建目标改为傅里叶幅度谱 $|X(\omega)|$ 的均方误差，最优预测 $\hat{M}^*(\omega_0)$ 收敛到什么非零物理量？

### Q5.3 【可穿戴蓝牙脑电头环 MCU 内存与实时延迟可行性决算】
某消费级专注力与运动想象双模头环搭载一颗超低功耗微控制器（MCU，配置：**$256\text{ KB}$ 片上 SRAM**、$1\text{ MB}$ Flash，CPU 主频 **$64\text{ MHz}$**，利用 CMSIS-NN DSP 指令每时钟周期可完成约 $1.5$ 次 INT8 乘加运算，即有效算力约 $96\text{ MMAC/s}$）。采集参数为 $C = 8$ 通道，$F_s = 128\text{ Hz}$，滑动推理窗 $T = 256$（$2\text{ s}$），每 $125\text{ ms}$ 输出一次 4 分类指令（要求单次推理耗时 $< 15\text{ ms}$）：
1. 核算 `LaBraM-Base`（$5.8\text{ M}$ 参数，约 $600\text{ MMAC}$/次）即便压缩为 INT8（每参数 1 字节），其静态权重体积与单次推理时间分别是 MCU Flash/SRAM 容量上限与 $15\text{ ms}$ 延迟红线的多少倍？
2. 精确核算 **INT8 量化版 `Online-EA + Causal-EEGNet-8,2`**（$C=8, T=256, K_1=32, K_2=16, F_1=8, D=2, F_2=16, N=4$）的：（i）`Online-EA` 参考阵及白化阵内存占用；（ii）`EEGNet` INT8 权重字节数与最大中间层激活缓冲区字节数；（iii）单次端到端总推理耗时（毫秒）！用铁一般的数字证明它为何能轻松塞进一颗 \$3 美元的蓝牙芯片！

---

## Day 6 习题组：本周双篇奠基顶刊审稿级深度思考

### Q6.1 【离群坏试次（Outlier Trial）对算术均值参考阵 $\bar{R}$ 的杠杆破坏与鲁棒改进（基于 He & Wu 2020）】
在 [Paper01](../papers/Paper01_He_Wu_2020_Euclidean_Alignment_Notes_CN.md) 第七节中，作者指出个别受试者性能下降的潜在原因是坏试次/离群值污染了 $\bar{R} = \frac{1}{n}\sum_{i=1}^n X_i X_i^\top$。
1. 定量算账：假设某受试者有 $n = 100$ 个试次，其中 $99$ 个正常试次各通道标准差均为 $10\,\mu\text{V}$（对应对角协方差项约为 $100\,\mu\text{V}^2 \cdot T$），仅第 $100$ 个试次因受试者抬手抓挠碰到了 `C3` 电极，产生了标准差为 $500\,\mu\text{V}$ 的接触伪迹。计算这**仅仅 $1\%$ 的单个坏试次**使算术平均 $\bar{R}$ 中 `C3` 通道方差项膨胀了多少倍？经 $\bar{R}^{-1/2}$ 对齐后，其余 $99$ 个正常试次的 `C3` 有效神经信号幅值被错误压扁到了原来的百分之几？！
2. 请设计两种零标签、低计算开销的工程改进策略，使在线/离线 EA 彻底免疫此类偶发坏试次污染。

### Q6.2 【为什么无标签 ERP 场景下 `RA-MDRM` 寸步难行，而 `EA` 畅通无阻？（基于 He & Wu 2020）】
结合 Paper 01 第二节式 (6)、式 (8)–(9) 与第五节 C 部分，清晰剖析在快速序列视觉呈现（RSVP，目标:非目标 $= 1:9$，每秒 5 张图无休息间隙）的新受试者零校准任务中：
1. 为什么 `RA-MDRM` 同时在“参考矩阵计算”与“增广协方差矩阵构建”两个环节卡死在标签依赖上？
2. 如果在无标签新受试者上直接用全部混合试次（含 $10\%$ 目标 + $90\%$ 非目标）计算欧氏对齐参考阵 $\bar{R}_{\text{EA}}$，当不同受试者的目标比例 $p_{\text{tgt}}$ 从 $10\%$ 剧烈变成 $50\%$ 时，这属于第七节定义的哪一种数据集偏移？它会对 $\bar{R}_{\text{EA}}$ 产生什么微妙偏差？

### Q6.3 【混杂行为伪迹剥离验证法（基于 Lawhern et al. 2018 表 4）】
在 [Paper02](../papers/Paper02_Lawhern_2018_EEGNet_Full_Breakdown_CN.md) 的 P300 RSVP 数据集中，实验协议要求受试者发现目标图像时**用右手按下按钮**。
1. 从实验范式设计角度，为什么这种“Target 绑定按键，Non-Target 不按键”的设计在训练黑盒深度学习分类器时暗藏巨大的临床转化陷阱？
2. 复盘 Lawhern 等人如何结合小波时频差值地形图与表 4 的滤波器组合置零消融实验（Filter Ablation），严谨量化了“纯视觉 P300 贡献”与“右手按键运动皮层去同步贡献”？如果你今天来重新设计这场实验采集协议，如何从源头上彻底解耦这两者？

---

## Day 7 习题组：生产级算法手写与跨被试流式中间件实战

### Q7.1 【在线指数移动平均（EMA）收缩欧氏对齐与逆平方根摊销更新器】
在 `128 Hz`、$C = 32$ 通道的实时流式 BCI 中，每 $0.25\text{ s}$ 滑出一个新脑电块 $X_t \in \mathbb{R}^{C \times L}$，采用遗忘因子 $\alpha = 0.02$ 更新参考协方差 $\hat{R}_t = (1 - \alpha)\hat{R}_{t-1} + \alpha (X_t X_t^\top)$ 并施加收缩正则化 $\gamma = 0.01$。
1. 请用纯 `NumPy` 编写一个工业级无状态泄露的类 `OnlineShrinkageEA(n_channels, alpha=0.02, shrinkage=0.01, update_every=4, max_ptp_uv=150.0)`，同时包含：
   - **峰峰值伪迹门控（Artifact Gate）**：若当前块任意通道峰峰值 $\max_t X_{c,t} - \min_t X_{c,t} > \text{max\_ptp\_uv}$，**拒绝用该脏块污染更新 $\hat{R}_t$**（但仍用上一有效白化矩阵 $\hat{W}_{t-1}$ 输出对齐波形）！
   - **特征值分解摊销（Amortized Eigendecomposition）**：每 `update_every` 个有效块才重算一次 $O(C^3)$ 的 `eigh` 更新白化算子 $\hat{W}$，中间帧直接执行极速 $O(C^2 L)$ 矩阵乘法。
2. 编写测试代码验证：注入一个幅值 $1000\,\mu\text{V}$ 的巨幅伪迹块时，内部参考阵 $\hat{R}_t$ 纹丝不动不受污染，且正常块的稳态输出协方差趋近单位阵。

### Q7.2 【纯 NumPy 实现带自动填充校验的因果深度可分离一维卷积块】
不调用任何深度学习库，用纯 `NumPy` 编写 `CausalSeparableConv1D` 的前向推理函数 `causal_separable_conv1d(X, W_depth, W_point, dilation=1)`，其中：
- 输入 `X` 形状为 `(B, C_in, T)`；
- 逐通道时序卷积核 `W_depth` 形状为 `(C_in, K)`，膨胀率为 `dilation`；
- 逐点跨通道混合核 `W_point` 形状为 `(C_out, C_in)`（代表 `1×1` 卷积）。
要求：输出形状严格保持 `(B, C_out, T)`，且严格满足因果性（改变任意时刻 $t_0$ 之后的输入 `X[:, :, t_0:]`，对 $t < t_0$ 的输出影响严格为 `0.0`）！

### Q7.3 【从反向空间滤波器 $\mathbf{w}$ 恢复 Haufe 正向神经源拓扑图 $\mathbf{a}$】
在阅读了本周实验 2 后，某同学直接把 `EEGNet` 学出的第 $f$ 个频带空间滤波器权重向量 $\mathbf{w} = [1.0, -1.0]^\top$ 画在头皮图上，声称：“通道 1 和通道 2 下面各有一个反向对称的强脑源！”  
然而真实底层物理生成过程其实是：
- 通道 1 测得：$x_1(t) = s_{\text{task}}(t) + n_{\text{common}}(t)$（含真实任务源 $s_{\text{task}}$ + 强公共干扰 $n_{\text{common}}$）；
- 通道 2 测得：$x_2(t) = 0 \cdot s_{\text{task}}(t) + n_{\text{common}}(t)$（**纯公共噪声参考电极，底下根本没有任何任务脑源！**）。
设 $\text{Var}(s_{\text{task}}) = 1$，$\text{Var}(n_{\text{common}}) = 10$，且两者统计独立。
1. 验证为什么最优解混空间滤波器确实是 $\mathbf{w} = [1, -1]^\top$（计算滤波后输出 $\mathbf{w}^\top \mathbf{x}(t)$ 是什么）！
2. 写出观测信号协方差矩阵 $\Sigma_x = \mathbb{E}[\mathbf{x}\mathbf{x}^\top]$，并代入 Haufe 正向激活模式公式 $\mathbf{a} = \Sigma_x \mathbf{w} (\mathbf{w}^\top \Sigma_x \mathbf{w})^{-1}$ 精确算出 $\mathbf{a}$——看看 $\mathbf{a}$ 的第 2 个分量算出来等于多少？！体会这一结果对所有神经网络权重可视化工作的警醒意义！
