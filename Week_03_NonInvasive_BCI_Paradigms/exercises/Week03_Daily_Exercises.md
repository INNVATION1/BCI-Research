# 第 3 周课后习题集（Day 1 – Day 7 每日同步练习）

> **做题须知**：  
> 1. 本习题集共 **20 道精编硬核习题**，严格对齐本周每日讲义核心知识点，覆盖**随机信号数学证明、显示采样混叠核算、组合编码与马尔可夫链严格推导、数据泄漏代码审计、顶刊文献批判及生产级实时解码器编程**。  
> 2. **请务必先独立完成作答与代码编写**，全部完成后再翻阅独立参考答案分册 [Week03_Reference_Solutions.md](Week03_Reference_Solutions.md) 逐题核对评分。

---

## Day 1 习题组：运动想象电生理机制、动觉想象与 Graz 协议

### Q1.1 【非锁相节律算子不可交换性严格证明】
设在运动想象实验的 $K$ 个独立试次中（$k = 1, 2, \dots, K$），`C3` 导联经 $8\text{–}13\text{ Hz}$ 窄带滤波后的单试次信号可建模为：
$$x_k(t) = A(t)\cos(2\pi f_0 t + \theta_k) + n_k(t)$$
其中 $A(t) > 0$ 为受运动意图调制的确定性慢包络，$\theta_k \stackrel{\text{i.i.d.}}{\sim} \mathcal{U}[0, 2\pi)$ 为各试次相互独立的均匀随机初相，$n_k(t)$ 为与 $\theta_k$ 独立、跨试次互不相关的零均值背景高斯噪声（$\mathbb{E}[n_k(t)] = 0, \mathbb{E}[n_k^2(t)] = \sigma_n^2$）。
1. **错误做法（先跨试次时域平均、再平方求功率）**：定义 $P_{\text{wrong}}(t) = \left(\frac{1}{K}\sum_{k=1}^K x_k(t)\right)^2$。严格推导其数学期望 $\mathbb{E}[P_{\text{wrong}}(t)]$，并求当 $K \to \infty$ 时的极限。
2. **正确做法（先单试次平方检波、再跨试次平均）**：定义 $P_{\text{correct}}(t) = \frac{1}{K}\sum_{k=1}^K x_k^2(t)$。严格推导其数学期望 $\mathbb{E}[P_{\text{correct}}(t)]$，说明若想得到无偏纯信号包络功率 $\frac{1}{2}A^2(t)$，静息基线参考窗应如何配合扣除或归一化。

### Q1.2 【Graz 同步协议切窗灾难诊断】
某实习生在复现四分类 Graz 运动想象实验（$t = 0\text{ s}$ 十字准星，$t = 2.0\text{ s}$ 屏幕中央弹出左/右/上/下方向箭头并持续至 $t = 3.25\text{ s}$，$t = 6.0\text{ s}$ 想象结束）时，将带通滤波器设为宽带 `1–40 Hz`，并直接截取箭头刚弹出的 **`[1.9, 3.4] s`** 全脑 22 导数据送入线性分类器，在交叉验证中跑出了惊人的 **$94.2\%$ 四分类准确率**！然而第二天部署到**无箭头自由光标控制在线测试**时，同一位受试者的在线准确率瞬间崩盘跌至 **$51.0\%$（接近二分类瞎猜水平）**。
请指出该实习生的流水线至少犯了哪 **3 个致命的协议/预处理错误**，并解释离线 $94.2\%$ 虚假高分究竟偷学了哪两种非运动想象信号？

### Q1.3 【临床脑卒中患者入组快筛与防作弊 SOP 设计】
假设你入职一家神经康复医疗器械公司，负责制定脑卒中上肢偏瘫患者首次使用运动想象外骨骼前的 **15 分钟标准化评估与引导协议**。请结合 Day 1 所学的 **(i) KMI vs. VMI 指导语差异**、**(ii) Blankertz 静息态 $1/f$ SMR 信噪比预测指标**、以及 **(iii) 表面肌电（sEMG）代偿监控**，设计一套可落地的四步临床操作流程，并说明当某位患者静息 `C3/C4` $\mu$ 峰完全平坦但运动停止后 `18–24 Hz` PMBR 显著时应如何调整解码策略。

---

## Day 2 习题组：SSVEP / c-VEP 视觉编码与显示器混叠工程

### Q2.1 【由多频点相位斜率无创测算人类视觉通路群延迟 $\tau_{\text{vis}}$】
在一项个体校准实验中，我们在 $60\text{ Hz}$ 屏幕上依次以零初相（$\phi_0 = 0$）呈现四个采样正弦闪烁频率 $f \in \{10.0, 11.0, 12.0, 13.0\}\text{ Hz}$，从刺激亮起时刻 $t = 0$ 起直接截取长窗稳态 `Oz` 脑电，测得基频分量相对于零初相基准波的主值相位滞后 $\psi_{\text{wrapped}}(f) \in (-\pi, \pi]$ 分别为：
- $f_1 = 10.0\text{ Hz}: \psi_1 = -2.199\text{ rad}$
- $f_2 = 11.0\text{ Hz}: \psi_2 = -3.047\text{ rad}$
- $f_3 = 12.0\text{ Hz}: \psi_3 = +2.388\text{ rad}$
- $f_4 = 13.0\text{ Hz}: \psi_4 = +1.539\text{ rad}$

1. 为什么从 $11.0\text{ Hz}$ 到 $12.0\text{ Hz}$ 测得的主值相位突然从负数跳变成了正数？请执行一维**相位解缠绕（Phase Unwrapping）**写出四个频点相对于 $10.0\text{ Hz}$ 连续展开的相位序列 $\psi_{\text{unwrapped}}(f)$（提示：视觉传导延迟必然引起随频率单调递减的负向相位滞后 $\Delta\psi(f) = -2\pi \Delta f \tau_{\text{vis}}$）。
2. 根据解缠绕后的相位序列计算线性斜率 $\frac{d\psi}{df}$，求出该受试者视网膜至初级视皮层的真实神经传导群延迟 $\tau_{\text{vis}}$（单位：$\text{ms}$，保留一位小数），并与 Nakanishi et al. (2015) 选用的经验切窗偏移值进行对照！

### Q2.2 【$60\text{ Hz}$ 显示器可变占空比方波的奇次谐波混叠定量定位】
在刷新率 $F_{\text{refresh}} = 60.0\text{ Hz}$ 的普通显示器上，若不使用采样正弦灰度调制，而是用二值硬阈值方波呈现非整除频率 $f_0 = 13.0\text{ Hz}$ 的闪烁刺激：
1. 理想连续对称方波只含奇次谐波 $(2k - 1)f_0$（$k = 1, 2, 3, 4, 5$，对应基频、3 次、5 次、7 次、9 次谐波）。请逐一计算这前五项频率在经过 $F_s = 60.0\text{ Hz}$ 离散帧采样后，在主奈奎斯特区间 $[0, 30.0]\text{ Hz}$ 内实际出现的表观频率（Aliased Frequencies）各是多少 $\text{Hz}$？
2. 如果同一键盘上恰好还布置了频率为 $9.0\text{ Hz}$、$21.0\text{ Hz}$ 和 $26.0\text{ Hz}$ 的其他按键，上述混叠杂散会对哪几个按键的基频或二次谐波造成直接同频串扰？

### Q2.3 【4 级 LFSR 15 位 $m$ 序列手推生成与自相关定理核验】
考虑伽罗瓦域 $\text{GF}(2)$ 上的 4 级本原多项式 $g(x) = x^4 + x + 1$。设移位寄存器状态为 $[r_0, r_1, r_2, r_3]$，初值种子为 `[1, 0, 0, 0]`，每拍输出最右端比特 `out = r_3`，新推入最左端 `r_0` 的反馈比特为 `fb = r_3 XOR r_0`（对应 $x^4$ 与 $x^1$ 抽头）：
1. 完整写出一个周期 $L = 2^4 - 1 = 15$ 拍内依次输出的二进制序列 $b[0..14] \in \{0, 1\}^{15}$ 及其双极性映射序列 $c[n] = 2b[n] - 1 \in \{-1, +1\}^{15}$。
2. 核验该序列的 **平衡性**（`$+1$` 与 `$-1$` 的个数）与 **游程分布特性（Run-Length Property）**，并手动计算延迟 $\tau = 1$ 与 $\tau = 4$ 时的归一化循环自相关值 $R_{cc}[\tau] = \frac{1}{15}\sum_{n=0}^{14} c[n]c[(n-\tau)\bmod 15]$ 是否严格等于 $-1/15$。

---

## Day 3 习题组：ERP / P300 叠加定律、行列碰撞概率与动态早停

### Q3.1 【$\sqrt{K}$ 信噪比算账与试次间潜伏期抖动损耗】
1. 某渐冻症患者在 `Pz` 导联上的单次靶闪烁 P300 峰值幅度为 $A_1 = 5.4\,\mu\text{V}$，经过 $0.5\text{–}12\text{ Hz}$ 带通滤波后的背景脑电噪声均方根标准差为 $\sigma_n = 12.0\,\mu\text{V}$。若下游线性判别器要求叠加平均后的振幅信噪比达到 $\text{SNR}_{\text{amp}}(K) \ge 1.80$ 才能保证 $>95\%$ 字符准确率，在理想零潜伏期抖动且跨轮噪声独立的假设下，至少需要叠加多少轮靶闪烁 $K$？
2. 为什么随着拼写任务进行到第 30 分钟后，受试者疲劳导致“心里默数反应速度忽快忽慢”（单试次内源性 P300 峰值潜伏期在 $320\text{ ms} \sim 480\text{ ms}$ 之间剧烈随机游走）时，即便把叠加轮数翻倍到 $2K$，平均波形上的 P300 峰值依然变得扁平宽缓？

### Q3.2 【经典 $6 \times 6$ 行列拼写器背靠背双闪（`lag = 1`）精确解析概率证明】
在经典 Farwell-Donchin $6 \times 6$ 行列拼写器中，每一轮（Round）将 6 个行与 6 个列共 12 个闪烁组随机等概全排列（共 $12!$ 种等可能排列）。对于任意选定的目标字符 $(r^*, c^*)$，每轮恰有 2 个闪烁组（第 $r^*$ 行和第 $c^*$ 列）命中该目标。
1. **单轮内部碰撞概率**：求在单独一轮（12 次闪烁，含 11 个相邻步间隔）内，这两次靶闪烁恰好紧挨在一起（即背靠背 `lag = 1`）的精确理论概率 $P_{\text{intra}}$。
2. **跨轮交界碰撞概率与长序列渐近碰撞占比**：求第 $m$ 轮的最后一次闪烁（第 12 拍）恰好命中目标，**且**第 $m+1$ 轮的第一次闪烁（第 1 拍）又恰好命中目标的跨轮背靠背概率 $P_{\text{boundary}}$；由此推导在连续运行 $R$ 轮（共产生 $2R - 1$ 个靶间时间间隔）时，所有靶间间隔中出现 `lag = 1` 的精确期望比例（并用此解析值核对本周实验 2A 跑出的 $R=10$ 蒙特卡洛实测值 `10.03%`！）。

### Q3.3 【不等方差与等方差高斯贝叶斯动态早停对数似然比推导】
设 P300 标量分类器得分在靶闪烁（$H_1: c \in \mathcal{F}_t$）下服从高斯分布 $\mathcal{N}(\mu_1, \sigma_1^2)$，在非靶闪烁（$H_0: c \notin \mathcal{F}_t$）下服从 $\mathcal{N}(\mu_0, \sigma_0^2)$（注意真实脑电中靶闪烁因叠加了潜伏期波动，方差 $\sigma_1^2$ 往往略大于 $\sigma_0^2$！）。
1. 推导单步观测 $y_t$ 的精确对数似然比 $\text{LLR}(y_t) = \ln\frac{p(y_t \mid H_1)}{p(y_t \mid H_0)}$ 的一般二次型表达式，并验证当 $\sigma_1 = \sigma_0 = \sigma$ 时它退化为关于 $y_t$ 的严格线性函数。
2. 证明在在线递推维护长度为 $M$ 的对数非归一化后验数组 `log_q[0..M-1]` 时，每次闪烁仅需修改被点亮的 $|\mathcal{F}_t| = 6$ 个元素 `log_q[grp] += LLR(y_t)`（其余 30 个未点亮字符元素保持不变），归一化后的后验概率分布 $P_t(c)$ 与对全盘 36 个元素分别乘以 $p_1(y_t)$ 和 $p_0(y_t)$ 的原始贝叶斯公式**逐比特数学等价**！

---

## Day 4 习题组：混合脑机接口与被动式 ErrP 马尔可夫链分析

### Q4.1 【生灭马尔可夫链首达期望步数与漂移增益恒等式完整证明】
设拼写器状态空间为当前待清除的末尾错误字符数 $d \in \{0, 1, 2, \dots\}$。在任意一步选择中，记目标操作（在 $d=0$ 时为打出目标字母，在 $d \ge 1$ 时为执行退格删除一个错字）成功生效且未被误撤回的概率为 $p_{\text{good}}$，错误字符新写入缓冲区的概率为 $q_{\text{bad}}$，操作被自动撤回使状态原地保持不变的概率为 $r_{\text{stay}} = 1 - p_{\text{good}} - q_{\text{bad}}$（其中 $p_{\text{good}} > q_{\text{bad}} \ge 0$）。
1. 利用马尔可夫链一步条件期望方程组，严格证明从 $d=1$ 首次消除错误回到 $d=0$ 的期望选择步数 $E_1 = \frac{1}{p_{\text{good}} - q_{\text{bad}}}$，并进一步证明在 $d=0$ 完整提交 1 个无错目标字符的期望选择步数 $E_0$ **同样严格等于** $\frac{1}{p_{\text{good}} - q_{\text{bad}}}$！
2. 代入手动退格（$p_{\text{good}} = P, q_{\text{bad}} = 1-P$）与被动式 ErrP 自动撤回（$p_{\text{good}} = P(1-\text{FPR}), q_{\text{bad}} = (1-P)(1-\text{TPR})$），证明净正向漂移增益恒等式 $\Delta\mu = (1-P)\,\text{TPR} - P\,\text{FPR}$。

### Q4.2 【高准确率主系统下的贝叶斯最优 ErrP ROC 阈值求解】
某高速拼写器主分类器单次准确率已优化至 $P = 0.88$（单次选择周期 $T_{\text{sel}} = 2.0\text{ s}$，有效符号数 $N - 1 = 32 \implies \log_2 32 = 5.0\text{ bits/char}$）。外挂的 `FCz/Cz` ErrP 线性分类器输出标量得分 $z$：
- 当主分类器输出**正确**时：$z \sim \mathcal{N}(0, 1)$；
- 当主分类器输出**错误**时：$z \sim \mathcal{N}(d', 1)$，其中实测可分性指数 $d' = 2.0$。

若判别规则为“当 $z > \theta$ 时判定出错并自动撤回”：
1. 若不假思索采用等错误率对称阈值 $\theta_{\text{sym}} = d'/2 = 1.0$（已知标准正态尾概率 $\Phi(-1.0) = 0.1587$），计算此时的 $\text{TPR}$、$\text{FPR}$ 以及开启 ErrP 后的净打字实用率（$\text{bits/min}$）相比关闭 ErrP（纯手动退格）是**赚了还是亏了**？差多少？
2. 对目标函数 $\Delta\mu(\theta) = (1 - P)\big[1 - \Phi(\theta - d')\big] - P\big[1 - \Phi(\theta)\big]$ 关于阈值 $\theta$ 求一阶导数并令其为 $0$，推导出使净实用率最大化的**解析最优阈值公式 $\theta^*(P, d')$**！代入 $P = 0.88, d' = 2.0$ 算出 $\theta^*$（保留三位小数），并验证在最优阈值下 ErrP 重新实现了正向增益（提示：$\Phi(-1.996) \approx 0.0230, \Phi(0.004) \approx 0.5016$）。

### Q4.3 【渐冻症全病程自适应多模态混合 BCI 状态机设计】
肌萎缩侧索硬化症（ALS）是一种进行性运动神经元退行性疾病：患者在**病程早期**仅手指无力，眼球转动、眨眼与咬肌微弱收缩尚完好；进入**病程中晚期**后咬肌瘫痪、眼球水平扫视变慢且易疲劳；最终进入**完全闭锁期（CLIS）**时包括眼外肌在内的全身骨骼肌完全麻痹。
请为一款旨在陪伴患者跨越全病程的临床沟通辅具，设计一套包含**早、中、晚三阶段无缝降级切换**的混合脑机接口（Hybrid / Multi-paradigm BCI）方案，明确每个阶段使用的主通道、异步防误触开关通道及生理依据。

---

## Day 5 习题组：公开基准数据集、触发同步抖动与防泄漏规范

### Q5.1 【高斯触发时间抖动的谱衰减推导与硬件指标反推】
设某高频 SSVEP 或 c-VEP 刺激包含频率为 $f$ 的锁相余弦响应 $s(t) = A\cos(2\pi f t) = \text{Re}\{A e^{j2\pi f t}\}$。由于无线上位机打标存在零均值高斯随机抖动 $\epsilon_k \stackrel{\text{i.i.d.}}{\sim} \mathcal{N}(0, \sigma_\tau^2)$，第 $k$ 个试次实际切出的信号为 $s(t + \epsilon_k)$。
1. 利用高斯随机变量的特征函数公式 $\mathbb{E}\big[e^{j\omega \epsilon}\big] = \exp\left(-\frac{1}{2}\omega^2 \sigma_\tau^2\right)$，严格证明跨大样本试次平均模板的幅度衰减因子为 $H(f) = \exp(-2\pi^2 f^2 \sigma_\tau^2)$。
2. **硬件验收红线计算**：你的团队正在研发一套支持 $40\text{ Hz}$ 高频无感闪烁 SSVEP（及其二次谐波 $80\text{ Hz}$）的便携采集系统。系统总师下达硬性指标：“由触发器同步抖动引起的 **$40\text{ Hz}$ 基频幅度衰减不得超过 $10\%$**（即要求 $H(40\text{ Hz}) \ge 0.90$）”。请问整套打标链路的触发时间抖动标准差 $\sigma_\tau$ 最大不得超过多少毫秒（精确到 $0.01\text{ ms}$）？普通未校准的蓝牙串口软打标（典型抖动 $8\text{–}20\text{ ms}$）能否达标？

### Q5.2 【公开数据集内存核算与“三处致命数据泄漏”代码审查】
1. **内存算账**：在 **BCI Competition IV Dataset 2a** 中，每位受试者单次会话含 $288$ 个试次，若截取 `25` 个全通道（22 EEG + 3 EOG）、采样率 $250\text{ Hz}$、每试次时长 $4.0\text{ s}$，并以 64 位双精度浮点数（`float64`，8 字节）加载全部 **9 名受试者 $\times$ 2 次会话** 的完整张量 `X` 进入内存，请写出张量 `X` 的四维形状 `(N_total_trials, N_channels, N_samples)` 并计算其精确字节数（MB）。
2. **代码捉虫（Code Review）**：某候选人在面试笔试中提交了如下运动想象评测代码片段并宣称“五折交叉验证准确率达 $89\%$”。请敏锐揪出其中潜伏的 **全部 3 处严重方法学/数据泄漏错误**，并说明该如何修正：
```python
# [问题代码片段 —— 请找出 3 处致命泄漏!]
# raw_cont 为单次连续 40 分钟采集的 22 导脑电 (250 Hz)
X_windows, y_labels = sliding_window_crop(raw_cont, win_sec=2.0, step_sec=0.1)  # 步长 0.1s 密集滑窗!
X_clean = run_ica_and_csp_transform(X_windows, y_labels, n_components=6)        # 全集预提取特征!
scaler = StandardScaler().fit(X_clean)
X_norm = scaler.transform(X_clean)
scores = cross_val_score(LDA(), X_norm, y_labels, cv=KFold(n_splits=5, shuffle=True, random_state=42))
```

### Q5.3 【ERP 基线校正窗口误配伪影证明】
设真实无偏单试次靶 ERP 信号为 $x_k(t) = b_k + s(t) + n_k(t)$，其中 $b_k$ 为第 $k$ 个试次的慢漂移常数直流偏置，$s(t)$ 在刺激前 $t \in [-200, 0]\text{ ms}$ 严格为 $0$，而在刺激后 $t \in [0, 600]\text{ ms}$ 内是一个面积为正的 P300 波（设其在 `[0, 600] ms` 上的时间平均值为 $\bar{s}_{[0,600]} = +4.0\,\mu\text{V}$，在潜伏期 $100\text{ ms}$ 处真实值为 $s(100\text{ ms}) = 0\,\mu\text{V}$，峰值 $s(380\text{ ms}) = +10.0\,\mu\text{V}$）。
如果某工程师在切窗时忘记保留刺激前 `[-200, 0] ms` 数据，只切了 `[0, 600] ms`，并直接调用 `epoch -= epoch.mean(axis=-1, keepdims=True)`（即用整个 `[0, 600] ms` 的均值做基线扣除！）：
请计算经过这种错误去均值后，叠加平均波形在 $t = 100\text{ ms}$ 和 $t = 380\text{ ms}$ 处的表观电压变成了多少 $\mu\text{V}$？这会让神经科学家产生什么荒谬的假象？

---

## Day 6 习题组：三篇里程碑论文审稿级深度剖析

### Q6.1 【标准 CCA“相位盲（Phase-Invariance）”性质的严格线性代数证明（基于 Nakanishi 2015）】
在 [Paper01_Nakanishi_2015_CCA_SSVEP_Comparison_Full_CN.md](../papers/Paper01_Nakanishi_2015_CCA_SSVEP_Comparison_Full_CN.md) 公式 (5) 中，单倍频（$N_h = 1$）下的零初相正余弦参考矩阵为 $Y_0 = \begin{bmatrix} \sin(2\pi f t) \\ \cos(2\pi f t) \end{bmatrix} \in \mathbb{R}^{2 \times N_s}$。现在假设对同一频率的另一个目标施加任意非零相位编码 $\phi \in (0, 2\pi)$，构造带初相的正余弦参考矩阵 $Y_\phi = \begin{bmatrix} \sin(2\pi f t + \phi) \\ \cos(2\pi f t + \phi) \end{bmatrix}$。
1. 写出满足 $Y_\phi = R(\phi) Y_0$ 的 $2 \times 2$ 正交旋转矩阵 $R(\phi)$，并利用矩阵可逆性严格证明：对任意测试脑电矩阵 $\hat{X}$，标准 CCA 计算出的最大典型相关系数满足恒等式 **$\rho(\hat{X}, Y_\phi) \equiv \rho(\hat{X}, Y_0)$**！
2. 结合该定理说明：如果两个目标采用相同频率 $f$、不同相位 $\phi_1 = 0$ 与 $\phi_2 = \pi$ 编码，纯标准 CCA 的理论最高二分类准确率是多少？Nakanishi (2015) 的组合方法（公式 14–15）又是如何打破这一不变性的？

### Q6.2 【Chen et al. (2015, *PNAS*) 通信容量核算与视线转移瓶颈剖析】
对照 [Paper02_Chen_2015_PNAS_and_Farwell_1988_P300_CN.md](../papers/Paper02_Chen_2015_PNAS_and_Farwell_1988_P300_CN.md) 中的 40 目标高速 SSVEP 拼写器参数（$N_f = 40$）：
1. 验证论文摘要中报道的最高峰值速率：当单试次闪烁时长 $T_{\text{stim}} = 0.5\text{ s}$、视线转移时长 $T_{\text{gaze}} = 0.5\text{ s}$（总选择周期 $T = 1.0\text{ s}$）且某位顶级受试者在线准确率达到 $P = 100\%$ 时，精确计算单秒信息传输率 $\text{ITR}_{\text{bps}}$（保留两位小数）与每分钟信息传输率 $\text{ITR}_{\text{bpm}}$。
2. 当群体受试者在 $T = 1.0\text{ s}$（$0.5\text{ s}$ 闪烁 + $0.5\text{ s}$ 视线转移）下实现平均准确率 $P = 91.0\%$ 时，计算此时的平均 $\text{ITR}_{\text{bpm}}$；并思考：若未来算法算力无限强，能用 $0.1\text{ s}$ 脑电就做到 $100\%$ 识别，只要仍依赖人眼物理扫视找键（$T_{\text{gaze}} \approx 0.4\text{–}0.5\text{ s}$ 生理下限），40 键视觉凝视拼写器的物理天花板速率被锁死在多少 $\text{bits/s}$ 附近？

### Q6.3 【离线 `filtfilt` vs. 在线因果滤波器组的落地改造审视（基于 Nakanishi 2015 & Chen 2015）】
Nakanishi et al. (2015) 在离线模拟在线评估中对切分好的 `[0.135, 0.135 + d] s` 短窗直接使用了零相位双向滤波 `filtfilt()`。假设你现在负责将该算法移植为 C++/Python 真在线实时拼写软件（硬件以 $250\text{ Hz}$ 流式推送数据包），请分析：
1. 为什么在连续流上维护状态保持的因果 IIR 带通滤波器（每帧实时滤波写入环形缓冲区），比“等收齐 $0.5\text{ s}$ 原始数据后再临时对这段短序列调一次 `filtfilt()`”在边缘瞬态伪影与群延迟控制上更规范？
2. 若在线采用因果带通滤波器（自身在 $8\text{–}16\text{ Hz}$ 通带引入约 $\tau_{\text{filter}} \approx 35\text{ ms}$ 滤波器群延迟），那么在线切片起点应从刺激亮起后 `135 ms` 调整为大约多少毫秒？校准集与在线流必须遵循什么一致性铁律？

---

## Day 7 习题组：生产级算法工程与综合编码实战

### Q7.1 【支持语言模型非均匀先验与不等方差的 `BayesianDynamicP300Decoder` 实现】
在 [week03_lab_paradigms.py](../labs/week03_lab_paradigms.py) 实验 2 的基础上，请用纯 `numpy` 编写一个工业级可复用的面向对象解码器类 `BayesianDynamicP300Decoder`：
- `__init__(self, n_symbols: int, mu_target: float, std_target: float, mu_nontarget: float, std_nontarget: float, p_stop: float = 0.95)`：支持靶/非靶不等方差 $\sigma_1 \neq \sigma_0$；
- `reset_character(self, language_prior: np.ndarray | None = None)`：支持传入来自外部 N-gram / LLM 的非均匀字符先验概率向量（需做合法性校验与零概率平滑保护 `np.clip(prior, 1e-9, 1.0)` 并重新归一化，若为 `None` 则默认均匀先验）；
- `update_flash(self, flashed_indices: np.ndarray, erp_score: float) -> np.ndarray`：执行数值绝对稳定的对数域二次型 $\text{LLR}$ 更新并返回当前归一化后验分布 `posterior`；
- `should_stop(self, current_round: int, max_rounds: int) -> tuple[bool, int, float]`：返回 `(stop_flag, best_symbol_idx, best_prob)`。
并编写一段自测脚本验证：当语言模型对真实目标赋予先验 $P_0(c^*) = 0.30$ 时，平均停止闪烁次数相比均匀先验显著下降！

### Q7.2 【自适应防退化 ErrP 阈值校准器 `calibrate_optimal_errp_threshold` 实现】
为彻底防止本周实验 3B 中暴露出的“当主分类器准确率 $P = 90\%$ 时，未校准固定阈值 ErrP 反而使净打字效用倒退 $-6.2\%$”的线上事故，请用纯 `numpy` 编写校准函数：
`calibrate_optimal_errp_threshold(scores_correct: np.ndarray, scores_error: np.ndarray, p_primary: float, t_sel_sec: float = 2.5, n_payload_symbols: int = 35)`
要求：
1. 在验证集实测正确试次得分数组 `scores_correct` 与错误试次得分数组 `scores_error` 上扫描候选阈值网格；
2. 对每个候选阈值计算经验 $\text{TPR}(\theta)$、$\text{FPR}(\theta)$ 及精确马尔可夫漂移增益 $\Delta\mu(\theta) = (1 - p_{\text{primary}})\,\text{TPR}(\theta) - p_{\text{primary}}\,\text{FPR}(\theta)$；
3. **自动熔断守卫（Safety Circuit Breaker）**：若所有有限阈值下的最大漂移增益 $\max_\theta \Delta\mu(\theta) \le 0$（例如 $p_{\text{primary}} = 0.99$ 且 ErrP 信噪比极差时），自动将阈值设为 $+\infty$（等效安全关闭自动撤回），确保开启该模块后的理论净效用**在任何 $p_{\text{primary}} \in (0, 1)$ 下永不劣于纯手动退格基线**！
