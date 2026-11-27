# 第 9 周课后习题集（Day 1 – Day 7 每日同步精练 · 共 21 题）

> **做题须知**：  
> 1. 本习题集严格对标国内外头部侵入式/半侵入式脑机接口企业（Neuralink、Paradromics、Precision Neuroscience、脑虎科技、阶梯医疗、博睿康）的**神经解码算法岗与闭环系统软件岗**技术面深度，涵盖几何信息论证明、CTC 动态规划手推、语音大模型融合、电化学安全硬件核算、伪迹子空间线性代数证明与生产级流式无锁校准架构。  
> 2. 请务必先不看答案独立推导与编码；全部完成后再对照独立解析分册 [Week09_Reference_Solutions.md](Week09_Reference_Solutions.md) 逐题批改订正。

---

## Day 1 习题组：尝试手写时空可分性几何与连接时序分类（CTC）

### Q1.1 【时间参与比（Participation Ratio）与高维超立方体最近邻距离增益证明】
1. 设对两组不同运动范式的类别平均时间序列做主成分分析，其时间协方差矩阵的总迹（总能量）均为 $\text{Tr}(\mathbf{\Sigma}) = 10.0$，前 4 个特征值分别为：
   - **点对点直线运动组**：$\boldsymbol{\lambda}_{\text{line}} = [8.0, \, 2.0, \, 0.0, \, 0.0]$；
   - **尝试手写字符组**：$\boldsymbol{\lambda}_{\text{char}} = [3.0, \, 3.0, \, 2.0, \, 2.0]$。  
   分别计算两组的参与比 $\text{PR} = \frac{(\sum_i \lambda_i)^2}{\sum_i \lambda_i^2}$ 及其比值 $\text{PR}_{\text{char}} / \text{PR}_{\text{line}}$（保留两位小数），并与 Willett et al. (2021) 实测的 $2.65\times$ 时间维数增益对照。
2. 推广 Day 1 讲义中的玩具几何模型：设神经元活动受限于同一一维空间方向 $\mathbf{u}$（$\|\mathbf{u}\|_2=1$），每帧标量激活绝对值受限于 $|s_t| \le A$，总帧数为 $T$（假设 $T$ 是 4 的倍数），现需编码 $M = 16$ 个不同类别的动作：
   - **方案一（1D 恒定速度）**：全时段保持常值 $s_t \equiv c_m \in [-A, +A]$；
   - **方案二（4 段分段常值时变轨迹）**：将时间窗等分为 4 段（每段 $T/4$ 帧），每段独立取值 $+A$ 或 $-A$（恰好构成四维超立方体的 $2^4 = 16$ 个顶点！）。  
   求两种方案下的类别间最小欧氏最近邻距离 $d_{\min}^{(1)}$、$d_{\min}^{(2)}$，并计算在不增加单时刻最大发放率与通道数的前提下，方案二带来的最近邻距离倍数提升与等效信噪比增益（单位：$\text{dB}$）。

### Q1.2 【CTC 最短合法帧数下界通项与前向递推手推验算】
1. 给定非空目标符号序列 $\mathbf{y} = (y_1, y_2, \dots, y_U) \in \mathcal{L}^U$，定义相邻重复对计数 $R = \sum_{u=1}^{U-1} \mathbb{I}(y_u = y_{u+1})$。严格给出使 $P(\mathbf{y} \mid \mathbf{X}) > 0$ 所需的输入序列最短帧数下界 $T_{\min}(U, R)$，并据此计算英文单词 `"on"`、`"too"` 与 `"bookkeeper"`（字母级）各自的 $T_{\min}$。
2. 设扩展词表为 $\mathcal{L}' = \{\epsilon, \text{o}, \text{n}\}$，输入帧数 $T = 3$，编码器在每一帧 $t \in \{1, 2, 3\}$ 均输出恒定概率分布：
   $$p_t(\epsilon) = 0.2, \qquad p_t(\text{o}) = 0.5, \qquad p_t(\text{n}) = 0.3$$
   请按 Day 1 的 CTC 前向动态规划变量 $\alpha_t(s)$ 逐步列出 $t=1, 2, 3$ 的状态表，精确计算 $P(\mathbf{y}=\text{"oo"} \mid \mathbf{X})$ 与 $P(\mathbf{y}=\text{"on"} \mid \mathbf{X})$；并指出若某程序员在编写递推代码时漏写了条件 `ext[s] != ext[s-2]`，算出的虚假 $P(\text{"oo"} \mid \mathbf{X})$ 会变成多少？

### Q1.3 【朴素贪心 CTC 折叠（Greedy Collapse）失效的数学反例构造】
考虑仅含空白符与单字母的极简扩展词表 $\mathcal{L}' = \{\epsilon, \text{a}\}$，序列长度 $T = 2$ 帧，且两帧发射概率完全相同：$p_t(\epsilon) = 0.55, \; p_t(\text{a}) = 0.45$（$t = 1, 2$）。
1. 写出朴素贪心解码（每帧独立取 $\arg\max_k p_t(k)$ 后执行 $\mathcal{B}$ 折叠）输出的序列 $\hat{\mathbf{y}}_{\text{greedy}}$ 及其真实的边缘后验概率 $P(\hat{\mathbf{y}}_{\text{greedy}} \mid \mathbf{X})$。
2. 计算非空序列 $\mathbf{y} = \text{"a"}$ 的真实边缘后验概率 $P(\text{"a"} \mid \mathbf{X})$，解释为何贪心解码选出了概率不到真实最优解一半的错误结果，并说明前缀束搜索（Prefix Beam Search）为何必须把每个候选前缀拆分为 $(P_{\text{blank}}, P_{\text{non-blank}})$ 两个分量分别维护。

---

## Day 2 习题组：高速语音神经假体双路线（BA6v 微电极 vs. vSMC 高密度 ECoG）

### Q2.1 【通道数翻倍对数线性缩放律（Log-Linear Scaling Law）硬件规划核算】
Willett et al. (2023) 在图 4b 中实证发现：在腹侧前运动皮层（BA6v）中，语音解码词错误率（WER）与微电极通道数 $N$ 近似满足对数线性关系——**通道数每翻一倍（$N \to 2N$），WER 乘以缩减因子 $\gamma = 0.57$**。已知当前使用两块 64 通道 6v 阵列（共 $N_0 = 128$ 通道）时，125,000 词大词表的**在线实时 WER 为 $23.8\%$**，而**离线改进语言模型 + 近邻测试集（消除日内漂移后）的 WER 为 $11.8\%$**。
1. 假设该对数线性缩放律持续成立，若要达到商用语音识别系统实用金标准 $\text{WER}_{\text{target}} = 4.5\%$，分别以 $23.8\%$（纯靠堆通道）和 $11.8\%$（算法升级 + 在线自适应消除漂移后）为起点，计算各自所需的有效 6v 电极通道数 $N$（向上取整）。
2. 从神经生物物理与容积导体角度思考：如果在同一块 $3.2 \times 3.2\text{ mm}^2$ 皮层区域内无限加密电极（例如塞入 $100,000$ 个间距 $10\,\mu\text{m}$ 的触点），$\gamma = 0.57$ 的对数线性下降趋势为何必然在某一临界密度发生平顶饱和？

### Q2.2 【两阶段 LLM 重打分中的长度偏差陷阱与流式前瞻（Chunked Lookahead）延迟预算】
1. 在两阶段重打分公式 $\mathcal{S}(\mathbf{w}) = \log P_{\text{CTC}}(\mathbf{w} \mid \mathbf{X}) + \alpha \log P_{\text{LLM}}(\mathbf{w}) + \beta |\mathbf{w}|$ 中，若令词插入奖励 $\beta = 0$ 且调大语言模型权重 $\alpha > 0$，证明解码器在面对声学模糊段时会系统性偏向**漏词/缩短句子（Deletion Bias）**。
2. 对比两条语音路线：Willett (2023) 采用 5 层单向因果 GRU（每 $80\text{ ms}$ 步进一次），而 Metzger (2023) 采用整句双向 GRU（最长 $7.5\text{ s}$ 窗口或句末连续 $960\text{ ms}$ 静音截断）。现假设你负责将双向 GRU 改造为适用于实时全双工视频通话的**块流式受限右上下文架构（Chunked Streaming GRU/Conformer）**：底层特征采样率 $50\text{ Hz}$（$20\text{ ms}$/帧），每次打包 $K=4$ 帧为一个推理块，允许向右偷看未来 $L=3$ 个块（Right Context Lookahead），单次神经网络 + WFST 束搜索 CPU/GPU 推理耗时 $18\text{ ms}$。求该流式架构从某音素发生到首次触发解码输出的算法+计算总延迟预算，并评价其是否满足实时自然对话感知阈值（$< 350\text{ ms}$）。

### Q2.3 【无声瘫痪患者直接语音合成：为什么连续梅尔谱 MSE 回归必败，而 HuBERT + CTC 能成？】
在 Metzger et al. (2023) 中，受试者失语 18 年无法发出任何目标语音波形，团队只能让一名健康播音员或 TTS 朗读同一提示句 `"Where was he trying to go?"` 作为参考音频（Basis Waveform）。
1. 假设某初级算法工程师试图绕开离散单元，直接将 ECoG 特征（$200\text{ Hz}$，时长 $4.0\text{ s}$）与参考音频梅尔频谱图（线性拉伸到相同 $4.0\text{ s}$）配对，用像素级均方误差（MSE Loss）端到端训练回归网络——请从时间对齐不确定性与条件期望 $\mathbb{E}[\mathbf{Y}_{\text{mel}} \mid \mathbf{X}]$ 的数学性质解释：训练出的合成语音听起来为什么会变成一团沉闷模糊的“嗡嗡平均噪声（Over-smoothed Buzz）”？
2. 解释“预训练 HuBERT 提取 100 类离散语音单元 + CTC Loss + 声码器”是如何从数学本质上解耦“时间流速弹性”与“声学纹理清晰度”的。

---

## Day 3 习题组：双向闭环 BCI 与 S1 皮层内微刺激（ICMS）电化学安全

### Q3.1 【微电极材料电荷注入容量（CIC）选型与刺激芯片高压合规电源（Compliance Voltage）核算】
设某用于初级体感皮层（S1）人工触觉反馈的圆锥尖端微电极，其几何表面积为 $A = 2,000\,\mu\text{m}^2$（注意单位换算：$1\text{ cm}^2 = 10^8\,\mu\text{m}^2$），采用阴极先导脉宽 $T_c = 200\,\mu\text{s}$。
1. 已知光滑铂（Smooth Pt）的安全可逆电荷注入容量上限约为 $\text{CIC}_{\text{Pt}} = 100\,\mu\text{C/cm}^2$，而溅射氧化铱薄膜（SIROF）可达 $\text{CIC}_{\text{IrOx}} = 2,000\,\mu\text{C/cm}^2$。分别计算两种电极材料在不越过水窗前提下允许注入的最大每相电荷量 $Q_{\max}$（单位：$\text{nC}$）与最大安全阴极刺激电流幅值 $I_{\max}$（单位：$\mu\text{A}$）。光滑铂能否满足临床 S1 ICMS 常用的 $10\text{–}100\,\mu\text{A}$ 触觉调制范围？
2. 采用上述 SIROF 电极，设在体组织访问电阻 $R_s = 60\text{ k}\Omega$，界面等效电容 $C_{\text{dl}} = 25\text{ nF}$（单脉冲期间 $R_{\text{ct}} \gg T_c/C_{\text{dl}}$ 可忽略漏流），当注入最大工作电流 $I_c = 80\,\mu\text{A}$（$T_c = 200\,\mu\text{s}$）时，求阴极相结束瞬间电极端总电压绝对值 $|V_{\text{total}}(T_c)|$。若片上恒流源晶体管保持饱和区恒流精度至少需要 $V_{\text{headroom}} = 0.60\text{ V}$ 管压降裕度，刺激器负向高压电源轨 $|V_{SS}|$ 至少需设计为多少伏？普通的 $3.3\text{ V}$ 数字 CMOS 供电能否直接驱动？

### Q3.2 【CMOS 电流镜失配棘轮效应（Ratcheting Effect）稳态极化闭合公式严格推导】
考虑一阶 Randles 界面模型 $C_{\text{dl}} \frac{dV_p}{dt} + \frac{V_p}{R_{\text{ct}}} = I_{\text{stim}}(t)$，刺激脉冲重复频率为 $f_{\text{stim}} = 1 / T_p$，时间常数满足 $\tau = R_{\text{ct}} C_{\text{dl}} \gg T_p \gg (T_c + T_{\text{ip}} + T_a)$，且未配置脉冲间短接泄放开关。设每发双相脉冲因阴阳电流镜微小失配留下净残余电荷 $\Delta Q = I_a T_a - I_c T_c$（当阳极回收不足时 $\Delta Q < 0$），在单发双相脉冲极短时间内电容电位净增量为 $\Delta V_0 \approx \Delta Q / C_{\text{dl}}$。
1. 设第 $n$ 发脉冲刚开启前一刻的残余极化电压为 $V_{p,n}^-$，写出从 $V_{p,n}^-$ 到下一发脉冲前 $V_{p,n+1}^-$ 的精确一阶离散递推方程，并求无穷脉冲后的渐近稳态残余极化电压闭合解析解 $V_{p,\infty}^-$。
2. 利用泰勒展开 $1 - e^{-T_p/\tau} \approx T_p / \tau$（当 $T_p \ll \tau$ 时），证明稳态残余极化电压惊人地与界面电容 $C_{\text{dl}}$ 无关，而严格等于：
   $$V_{p,\infty}^- \approx f_{\text{stim}} \cdot \Delta Q \cdot R_{\text{ct}} = I_{\text{dc,net}} \cdot R_{\text{ct}}$$
   代入本周编程实验 3.1 的参数（$I_c=50\,\mu\text{A}, I_a=47.5\,\mu\text{A}, T_c=T_a=200\,\mu\text{s}, f_{\text{stim}}=100\text{ Hz}, R_{\text{ct}}=25\text{ M}\Omega$）计算理论极限，并与实验 3.1 实测的 `-1.2289 V` 对比解释其物理意义。

### Q3.3 【非对称电荷平衡双相脉冲（Asymmetric Charge-Balanced Waveform）工程设计题】
在许多现代植入式刺激器（如人工耳蜗与 S1 微刺激研究）中，工程师不采用 $1:1$ 对称方波（$I_a = I_c, T_a = T_c$），而是采用**“窄脉宽强阴极激发相 + 相间延迟 + 宽脉宽弱阳极回收相”**（例如 $I_c = 60\,\mu\text{A}, T_c = 200\,\mu\text{s}$；阳极幅值降为 $1/4$ 即 $I_a = 15\,\mu\text{A}$，脉宽拉长 4 倍至 $T_a = 800\,\mu\text{s}$）。
1. 验证该波形是否严格满足单周期零净电荷条件，并求 $f_{\text{stim}} = 200\text{ Hz}$ 下允许的最大阳极脉宽占空比硬上限。
2. 从（i）芯片正向高压电源轨 $V_{DD}$ 面积/功耗设计，以及（ii）避免阳极相本身意外激发邻近过路轴突（Anodic Break / Virtual Cathode Excitation）两个角度，阐述该非对称波形相比对称双相波形的工程优势。

---

## Day 4 习题组：读写同传刺激伪迹抑制与 ERAASR 子空间算法

### Q4.1 【消隐死区（Artifact Blanking）占空比对闭环运动解码信噪比的定量折损】
在双向机械臂抓握任务中，S1 触觉通道正以 $f_{\text{stim}} = 150\text{ Hz}$ 连续发放微刺激脉冲，同时 M1 运动阵列以 $\Delta T = 20\text{ ms}$ 分箱统计神经元阈值穿越计数解码手部速度。
1. 对比两种伪迹处理方案在每个 $20\text{ ms}$ 分箱内的有效记录时长占比（Live Duty Cycle $\eta$）：
   - **方案 A（纯硬件长消隐等待慢尾巴自然衰减）**：每发脉冲消隐死区 $T_{\text{blank},A} = 4.0\text{ ms}$；
   - **方案 B（短硬件快恢复消隐 + ERAASR 子空间去伪迹）**：每发脉冲消隐死区压缩至 $T_{\text{blank},B} = 0.8\text{ ms}$。
2. 设某 M1 神经元真实瞬时发放率为 $\lambda$（泊松点过程），在有效记录比例为 $\eta$ 的分箱内观测到的脉冲数为 $N_{\text{obs}} \sim \text{Poisson}(\eta \lambda \Delta T)$，经无偏缩放估计发放率 $\hat{\lambda} = \frac{N_{\text{obs}}}{\eta \Delta T}$。推导估计方差 $\text{Var}(\hat{\lambda})$ 与信噪比平方 $\text{SNR}^2 = \frac{\mathbb{E}[\hat{\lambda}]^2}{\text{Var}(\hat{\lambda})}$，证明方案 A 相比无刺激基准相当于直接报废了多少比例的植入电极？

### Q4.2 【ERAASR 留一排除原则（Leave-One-Out）的线性代数严格证明与高密度探针陷阱】
设 $C$ 个记录通道在某时刻观测向量为 $\mathbf{x} = \mathbf{a} + \mathbf{s} \in \mathbb{R}^C$，其中共享刺激伪迹满足秩-1 结构 $\mathbf{a} = \alpha \mathbf{v}$（单位空间特征向量 $\|\mathbf{v}\|_2 = 1$，各通道分量 $v_c \neq 0$），而第 $c$ 通道恰好发生一个仅局限于该单一通道的单神经元脉冲 $\mathbf{s} = \beta \mathbf{e}_c$（$\mathbf{e}_c$ 为第 $c$ 个标准基向量）。假设已知精确伪迹空间方向 $\mathbf{v}$：
1. **错误做法（未剔除通道 $c$ 直接正交投影）**：令 $\hat{\mathbf{x}}^{\text{(naive)}} = (\mathbf{I}_C - \mathbf{v}\mathbf{v}^\top)\mathbf{x}$。求清理后第 $c$ 通道的信号 $\hat{x}_c^{\text{(naive)}}$，证明伪迹虽被消除，但真实脉冲幅值 $\beta$ 被衰减成了 $(1 - v_c^2)\beta$，同时还把虚假的反相脉冲 $-v_j v_c \beta$ 污染泄露到了所有其他通道 $j \neq c$ 上！
2. **正确做法（留一通道回归）**：利用其余 $C-1$ 个通道估计共享标量因子 $\hat{\alpha}_{(-c)} = \frac{\sum_{j \neq c} v_j x_j}{\sum_{j \neq c} v_j^2}$，令 $\hat{x}_c^{\text{(LOO)}} = x_c - v_c \hat{\alpha}_{(-c)}$。证明 $\hat{x}_c^{\text{(LOO)}} \equiv \beta$（**100% 无损恢复真实脉冲且零跨通道假阳性串扰**）！
3. **高密度探针进阶**：若将硬件从间距 $400\,\mu\text{m}$ 的 Utah 阵列换成触点间距仅 $25\,\mu\text{m}$ 的柔性电极丝（同一个大锥体神经元的动作电位同时出现在通道 $c-1, c, c+1$ 上），直接使用单通道留一法 $\hat{\alpha}_{(-c)}$ 会发生什么严重事故？应如何修改留出集掩码？

### Q4.3 【解消隐边界与数字因果 IIR 高通滤波器的无缝无振铃状态预置设计】
假设某通道已完成跨通道低秩伪迹减除，但在硬件消隐区间 $n \in [n_0, n_1)$ 内采集数据无效（置零），在 $n = n_1$ 解消隐瞬间由于慢局部基线微偏移，干净宽带信号存在一个 $+80\,\mu\text{V}$ 的直流偏置基底（$x[n_1] \approx +80\,\mu\text{V}$）。若将 `[0, 0, ..., 0, +80.0, +79.8, ...]` 直接喂给一阶因果高通滤波器 $y[n] = \alpha(y[n-1] + x[n] - x[n-1])$，在 $n = n_1$ 处会立刻蹦出一个 $+80\alpha\,\mu\text{V}$ 的假正峰！请写出解消隐瞬间 $n = n_1$ 的**滤波器内部历史状态重置方程（State Reset / Sample-and-Hold Bridging）**，使其在 $n \ge n_1$ 上对任意常数直流偏置实现零阶跃瞬态平滑恢复。

---

## Day 5 习题组：慢性神经漂移、潜在流形对齐与自监督重校准

### Q5.1 【正交 Procrustes 流形对齐解析解 SVD 严格证明】
设第 1 天与第 $d$ 天的 $K$ 个类别在 $m$ 维潜在神经流形中的中心矩阵分别为 $\mathbf{B} \in \mathbb{R}^{K \times m}$ 与 $\mathbf{A} \in \mathbb{R}^{K \times m}$。证明带正交约束的矩阵最小二乘问题：
$$\mathbf{R}^* = \arg\min_{\mathbf{R} \in \mathbb{R}^{m \times m}, \, \mathbf{R}^\top \mathbf{R} = \mathbf{I}_m} \left\| \mathbf{A}\mathbf{R} - \mathbf{B} \right\|_F^2$$
的全局最优解为 $\mathbf{R}^* = \mathbf{U}\mathbf{V}^\top$，其中 $\mathbf{U} \mathbf{\Sigma} \mathbf{V}^\top = \text{SVD}(\mathbf{A}^\top \mathbf{B})$。（提示：展开 Frobenius 范数为迹 $\text{Tr}(\cdot)$，利用循环移位性质 $\text{Tr}(\mathbf{X}\mathbf{Y}) = \text{Tr}(\mathbf{Y}\mathbf{X})$ 以及正交矩阵列向量欧氏范数为 1 的上界性质）。若进一步要求 $\mathbf{R}^*$ 必须是纯旋转矩阵（不允许含镜像反射，即限定在特殊正交群 $\text{SO}(m)$：$\det(\mathbf{R}^*) = +1$），当 $\det(\mathbf{U}\mathbf{V}^\top) = -1$ 时应如何修正最后一个奇异向量符号（Kabsch 算法）？

### Q5.2 【Day-Specific 输入适配层的参数效率核算与小样本过拟合分析】
复现一套类似 Willett et al. (2023) 的皮层内语音解码网络：输入特征维数 $D_{\text{in}} = 256$（128 电极 $\times$ `[TX, SBP]` 双特征），前端接每日专属仿射输入层 $\mathbf{h}_t^{(0)} = \text{Softsign}(\mathbf{W}_{\text{day}} \mathbf{x}_t + \mathbf{b}_{\text{day}})$（输出同为 $256$ 维），后端接 **5 层单向 GRU**（每层隐状态维度 $H = 512$，按标准三门控参数量 $3 H (D_{\text{prev}} + H + 1)$ 计算每层参数）以及线性输出头（映射到 $V = 41$ 类音素/空白概率）。
1. 精确计算（i）单个 `Day-Specific Affine Input Layer` 的可训练参数量，与（ii）后端共享 `5 层 GRU + 线性输出头` 的总可训练参数量，并求两者的比值。
2. 若在新的一天用户仅愿花 2 分钟说 15 个校准短句（约 $45\text{ 秒}$ 有效语音，按 $20\text{ ms}$ 步长仅约 $2,250$ 帧高度时间相关的样本），为什么冻结 750 万参数的 GRU 主干、仅带单位阵锚定正则 $\lambda \|\mathbf{W}_{\text{day}} - \mathbf{I}\|_F^2$ 微调输入层能够迅速收敛，而放开全网微调会导致灾难性遗忘（Catastrophic Forgetting）？

### Q5.3 【在线后台 LLM 伪标签自校准的双缓冲无锁热更新架构设计】
你正在用 Python / C++ 架构一套全天候免校准语音 BCI 上位机，系统存在两个并发执行流：
- **实时解码主线程（Real-Time Inference Thread，高优先级）**：严格每 $80\text{ ms}$ 读取环形缓冲区神经块，执行 `DayInputLayer -> FrozenGRU -> WFST Beam Search` 刷新屏幕，绝不允许因加互斥锁等待梯度反向传播而发生 $> 5\text{ ms}$ 的卡顿（Jitter）；
- **后台自校准工作进程/线程（Background Self-Training Worker，低优先级）**：在每句话结束时接收 $N$-best 候选句做本地 LLM 重打分，筛选高置信度伪标签通过 CTC Loss 更新 `DayInputLayer` 权重，并需具备防止“确认偏误恶性循环”的自动熔断回滚机制。  
请给出你的**双缓冲原子指针切换（Double-Buffering Atomic Swap）+ 置信度门控 + 锚定监控自动回滚**伪代码或模块化状态机设计。

---

## Day 6 习题组：三篇 *Nature* 顶刊审稿级精读与临床工程转化批判

### Q6.1 【Willett et al. (2023) 神经解剖与消融实验精准追问】
基于对 [Paper01_Willett_2023_Speech_Neuroprosthesis_Full_CN.md](../papers/Paper01_Willett_2023_Speech_Neuroprosthesis_Full_CN.md) 的精读，准确回答以下三个关键事实与机理问题：
1. 研究团队最初在 T12 左脑植入了哪两个皮层分区的共 4 块阵列？它们在口面部动作、音素、单词三项分类任务上的表现有何天壤之别？这如何改写了百年教科书对 Broca 区（BA44）在言语运动输出中作用的认知？
2. 观察原文表 1：在 125,000 词词汇表下，为什么原始音素错误率（PER）在 50 词集（$21.4\%$）和 125,000 词集（$19.7\%$）上几乎处于同一水平（约 $20\%$），但经过语言模型后的最终词错误率（WER）却相差高达 $2.6$ 倍（$9.1\%$ vs. $23.8\%$）？
3. 对比有声尝试说话（Vocalized）与无声口型默念（Silent "Mouthing"）：无声默念的 12.5 万词在线 WER 是多少？这一发现对晚期渐冻症气管切开（Tracheostomy）无法发声患者有何重大临床意义？

### Q6.2 【Metzger et al. (2023) 文本通路 vs. 直接声波合成通路的性能鸿沟剖析】
在 `PMC10826467` 的 1,024 词通用句子集（`1024-word-General`）实测中，同一批受试者无声尝试说话神经数据，走**文本解码通路**的中位词错误率（WER）为 **$25.5\%$**，而走**直接语音波形合成通路**后请真人众包盲听转写出的中位感知词错误率却高达 **$54.4\%$**（而在 50 句固定日常短语集上，盲听 WER 却仅有 **$8.20\%$**）！请从“词典/语言模型显式先验约束”与“声码器局部声学映射自由度”的差异深入剖析造成 $25.5\%$ vs. $54.4\%$ 巨大鸿沟的根本算法原因，并提出一种兼具“低词错误率”与“患者本人伤前嗓音韵律”的工程融合方案。

### Q6.3 【侵入式微电极 vs. 半侵入式高密度 ECoG 临床适应证选型架构题】
假设你在一家同时布局“高密度柔性皮层表面 $\mu$ECoG 产品线”与“千通道穿透式柔性微电极丝产品线”的脑机接口医疗器械公司担任临床转化架构师。面对以下两类真实患者画像，你会分别推荐哪条硬件技术路线，并从风险-获益比、免校准稳定性、空间覆盖与预期功能上限四个维度给出完整医学工程论证：
- **患者甲**：52 岁，脑干卒中后稳定期 10 年（预期寿命还有 25+ 年），四肢瘫痪伴构音不能，抗凝治疗史使得反复脑实质穿刺出血风险敏感，核心诉求是在家中无人维护条件下全天候免校准稳定使用语音交流并驱动视频通话数字分身。
- **患者乙**：45 岁，高位颈髓完全性损伤（C3 四肢全瘫，发音正常），核心诉求是精细操控七自由度仿生机械手完成独立进食、拧瓶盖与握笔写字，并获得五指独立精细触觉力反馈。

---

## Day 7 习题组：纯 NumPy 算法手写实战与代码诊断（对标白板编程面）

### Q7.1 【编程实战：手写数值稳定对数域 CTC 前向-后向（Forward-Backward）算法与帧级梯度校验】
在 [week09_lab_ctc_speech_and_icms.py](../labs/week09_lab_ctc_speech_and_icms.py) 中，我们实现了精确的 CTC 前向递推 $\tilde{\alpha}_t(s) = \log \alpha_t(s)$。在训练神经网络时，我们还需要通过**后向变量 $\tilde{\beta}_t(s) = \log \beta_t(s)$** 在 $O(T \cdot |\mathbf{y}'|)$ 时间内直接求出 CTC 损失 $\mathcal{L}_{\text{CTC}} = -\log P(\mathbf{y} \mid \mathbf{X})$ 对每一帧未归一化输入 `logits[t, k]` 的精确解析梯度 $\frac{\partial \mathcal{L}_{\text{CTC}}}{\partial z_{t,k}} = p_t(k) - \frac{1}{P(\mathbf{y}\mid\mathbf{X})} \sum_{s : y'_s = k} \alpha_t(s)\beta_t(s) / p_t(k)$！
请用纯 `NumPy` 编写函数 `ctc_loss_and_grad(logits, target_ids, blank_id=0)`，并在随机生成的 `(T=8, V=5)` 张量上使用中心有限差分法（Central Finite Difference，$\epsilon = 10^{-6}$）逐元素校验你的解析梯度最大绝对误差 $< 10^{-8}$！

### Q7.2 【代码 Bug 侦探：找出这段“CTC 前缀束搜索”工业面试代码中的两处致命逻辑漏洞】
某候选人在白板上写出了如下纯声学 CTC 前缀束搜索片段，上线后发现：（1）凡是遇到 `"TOO"`、`"NEED"` 等含双写字母/音素的词，第二个重复字母永远丢失；（2）长句推理概率严重偏小。请精准指出代码中 **Bug #1** 与 **Bug #2** 的具体行逻辑错误并给出修复代码：

```python
# 【含两处高隐蔽致命 Bug 的问题代码】
beams = {(): 0.0}  # prefix -> log_prob (未区分 blank 结尾与 non-blank 结尾!)
for t in range(T):
    next_beams = {}
    for pref, lp in beams.items():
        # 1. 发射 blank
        next_beams[pref] = max(next_beams.get(pref, -1e30), lp + log_probs[t, 0])
        for c in range(1, V):
            if len(pref) > 0 and c == pref[-1]:
                # 延续相同末尾符号
                next_beams[pref] = max(next_beams.get(pref, -1e30), lp + log_probs[t, c])
            else:
                new_pref = pref + (c,)
                next_beams[new_pref] = max(next_beams.get(new_pref, -1e30), lp + log_probs[t, c])
    beams = dict(sorted(next_beams.items(), key=lambda x: x[1], reverse=True)[:beam_width])
```

### Q7.3 【编程实战：实现高密度探针的“空间邻域掩码 ERAASR（Spatial-Masked Leave-Group-Out PCA）”】
针对 Q4.2 第 3 问指出的高密度柔性电极丝（触点间距 $25\,\mu\text{m}$）场景：设一根 32 通道线性探针在刺激后存在双指数共享伪迹，同时位于第 `target_ch = 10` 附近的单个大锥体神经元在通道 `9, 10, 11` 上同步产生幅值为 `[-35, -75, -40] uV` 的空间扩散动作电位。请用纯 `NumPy` 编写对比脚本，定量展示**普通单通道留一法（仅排除通道 `10`）**因通道 `9, 11` 泄露目标脉冲而造成的严重脉冲幅值自衰减，并实现**空间邻域半径掩码留群法（排除 `|j - c| <= radius`，取 `radius=2`）**验证其无损恢复完整 `-75 uV` 脉冲波形！
