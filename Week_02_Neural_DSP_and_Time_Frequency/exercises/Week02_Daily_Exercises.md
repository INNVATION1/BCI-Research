# 第 2 周课后习题集（Day 1 – Day 7 每日同步练习 · 共 21 题）

> **做题须知**：  
> 1. 本习题集按每日讲义严格配套编排（每日 3 题，共 21 题），全面覆盖**数学定理严格证明、滤波器与谱估计定量工程算账、时频与统计伪迹排障、顶刊软件架构剖析及纯 NumPy 核心算法手写**，精准对标国内外头部 BCI 企业（Neuralink、Blackrock、博睿康、脑虎科技、阶梯医疗、强脑科技）算法与实时系统研发岗面试深度。  
> 2. **请务必先独立在草稿纸或代码编辑器中完成推导与编码**，全部作答完毕后再打开独立解析分册 [Week02_Reference_Solutions.md](Week02_Reference_Solutions.md) 逐题核对。

---

## Day 1 习题组：FIR / IIR 滤波器设计、高通伪瓣证明与工频陷波器振铃

### Q1.1 【在线 FIR 高通群延迟灾难定量核算与架构重设计】
某脑电采集设备以采样率 $F_s = 1000\text{ Hz}$ 输出实时数据流。一位刚从离线音频分析转岗过来的工程师希望去除 $< 0.1\text{ Hz}$ 的电极直流极化漂移，直接采用 Hamming 窗函数法设计了一个对称线性相位（Type I）FIR 高通滤波器，要求过渡带宽为 $\Delta f = 0.1\text{ Hz}$。
1. 利用 Hamming 窗阶数经验公式 $M \approx \frac{3.3 F_s}{\Delta f}$（取偶整数），计算该 FIR 滤波器的阶数 $M$、抽头总数 $L = M + 1$，以及将其直接放入在线因果数据流时引入的**固有常数群延迟 $\tau_g$（单位：秒）**！这个延迟在实时闭环 BCI 中可用吗？
2. 计算在 64 通道 @ $1000\text{ Hz}$ 下，直接时域执行该 FIR 滤波器每秒钟消耗多少次浮点乘加运算（MACs/sec）？
3. 作为资深实时 BCI 系统工程师，请给出两种**将闭环预处理延迟压缩至 $< 20\text{ ms}$ 且数值绝对稳定**的工程替代方案（分别针对在线 P300 慢波检测与在线 $8\text{–}30\text{ Hz}$ 运动想象节律检测）。

### Q1.2 【高通滤波器必然制造反极性旁瓣的严格积分面积零和定理证明】
设连续时间（或离散时间）实因果/非因果稳定高通滤波器的冲激响应为 $h_{\text{HP}}(t)$，其频率响应在直流 $\omega = 0$ 处严格阻断，即 $H_{\text{HP}}(j0) = 0$。假设输入信号 $x(t)$ 是一个持续时间有限的**纯单极性非负慢波**（例如理想单相正 P300：对一切 $t \in \mathbb{R}$ 有 $x(t) \ge 0$，且总积分面积 $A_x = \int_{-\infty}^{\infty} x(t)\,dt > 0$）。记滤波输出为 $y(t) = (h_{\text{HP}} * x)(t)$。
1. 利用傅里叶变换在 $\omega = 0$ 处的卷积性质，严格证明输出波形在整个时间轴上的有向净积分面积恒等于零：
   $$\int_{-\infty}^{\infty} y(t)\,dt = 0$$
2. 由第 1 问结论直接推证：**只要滤波后的正主峰仍然大于零，输出波形 $y(t)$ 就绝对不可能保持非负——它必然在其他时间段产生负向偏转（虚假负旁瓣），且所有虚假负旁瓣包围的总面积严格等于残存正峰的总面积！**

### Q1.3 【50 Hz 二阶 IIR 陷波器极点半径与 $1\%$ 衰减振铃时长精确算账】
考虑采样率 $F_s = 500\text{ Hz}$ 下的 $f_0 = 50\text{ Hz}$ 二阶 IIR 工频陷波器，其共轭极点位于 $p_{1,2} = r e^{\pm j\omega_0}$（$0 < r < 1, \omega_0 = 2\pi f_0 / F_s$），$-3\text{ dB}$ 凹口带宽近似满足 $\Delta f_{-3\text{dB}} \approx \frac{(1 - r) F_s}{\pi}$，品质因数 $Q = \frac{f_0}{\Delta f_{-3\text{dB}}}$。
1. 分别针对窄凹口 **$Q_1 = 35$** 与宽凹口 **$Q_2 = 5$**，计算对应的 $-3\text{ dB}$ 带宽 $\Delta f_{-3\text{dB}}$（Hz）以及极点半径 $r$（保留 5 位小数）。
2. 当输入端出现一个突发阶跃或微电刺激尖峰伪迹时，陷波器自由响应包络按 $r^n$ 衰减。定义**$1\%$ 振铃消退时间 $T_{1\%}$** 为包络衰减至初始激励幅度 $1\%$（即 $r^n = 0.01$，衰减 $-40\text{ dB}$）所需的毫秒数。推导 $T_{1\%}$ 关于 $(r, F_s)$ 的精确公式及关于 $(Q, f_0)$ 的近似公式，并算出 $Q_1 = 35$ 与 $Q_2 = 5$ 各自的 $T_{1\%}$（单位：$\text{ms}$）。

---

## Day 2 习题组：周期图统计分布、Slepian 多锥度与 Burg 自回归谱

### Q2.1 【分段平均谱的 $\chi^2(2K)$ 分布与对数谱等方差同方差性证明】
设将一段高斯平稳脑电切分为 $K$ 个**互不重叠（统计独立）**的等长子段求平均周期图 $\hat{S}_K(f) = \frac{1}{K}\sum_{m=1}^K \hat{S}^{(m)}(f)$，已知单段内部频点满足 $\hat{S}^{(m)}(f) \stackrel{\text{i.i.d.}}{\sim} \frac{S(f)}{2}\chi^2(2)$，其中 $S(f)$ 为真实功率谱密度。
1. 证明平均谱 $\hat{S}_K(f)$ 服从缩放卡方分布 $\frac{S(f)}{2K}\chi^2(2K)$，并求出其期望 $\mathbb{E}[\hat{S}_K(f)]$、方差 $\text{Var}(\hat{S}_K(f))$ 以及变异系数 $\text{CV} = \frac{\sqrt{\text{Var}}}{\mathbb{E}}$。要使单频点功率估计的标准差降到真实均值的 $20\%$ 以内，至少需要多少个独立子段 $K$？
2. **为什么画功率谱置信带时永远推荐画在分贝尺度 $10\log_{10}\hat{S}_K(f)$ 上？** 证明随机变量 $Y(f) = 10\log_{10}\hat{S}_K(f) - 10\log_{10}S(f)$ 的概率分布（因而其 $95\%$ 置信区间上下宽度，单位 dB）**仅取决于平均段数 $K$，而与该频点真实功率 $S(f)$ 是 $100\,\mu\text{V}^2/\text{Hz}$ 还是 $0.01\,\mu\text{V}^2/\text{Hz}$ 完全无关**！

### Q2.2 【Slepian DPSS 多锥度（Multitaper）参数工程设计】
你在分析一段硬膜下皮层脑电（ECoG）手部抓握实验数据，采样率 $F_s = 1000\text{ Hz}$，每个试次截取运动执行窗口时长为 $T_{\text{win}} = 1.5\text{ s}$（$N = 1500$ 点）。你关注的生理特征是宽带 **High-Gamma（$70\text{–}110\text{ Hz}$，频带中心 $90\text{ Hz}$，总宽 $40\text{ Hz}$）**，同时附近 $50\text{ Hz}$ 存在强工频线噪声，邻近 $100\text{ Hz}$ 存在工频二次谐波。
1. 若你希望在 $70\text{–}95\text{ Hz}$ 子带内估计平滑功率，要求多锥度主瓣半带宽 $f_W$ 严格不超过 $4.0\text{ Hz}$（防止 $100\text{ Hz}$ 二次谐波泄露进 $95\text{ Hz}$ 以下区间！），计算此时最大允许的时间-半带宽积 $NW = T_{\text{win}} f_W$ 以及推荐使用的正交 Slepian 锥窗个数 $K = 2NW - 1$。
2. 在该配置下，单次 $1.5\text{ s}$ 试次在单频点上的等效卡方自由度 $\nu = 2K$ 是多少？相比单窗矩形周期图，方差降低了多少倍？

### Q2.3 【$\text{AR}(2)$ 二阶谐振模型极点坐标与谱峰频率精确映射推导】
考虑由零均值白噪声 $e[n] \sim \mathcal{WN}(0, \sigma_e^2)$ 驱动的实系数二阶自回归过程：
$$x[n] + a_1 x[n-1] + a_2 x[n-2] = e[n]$$
假设该模型用于拟合采样率 $F_s = 125\text{ Hz}$ 下的 $10.0\text{ Hz}$ 窄带皮层 $\mu$ 节律，其传递函数 $H(z) = \frac{1}{1 + a_1 z^{-1} + a_2 z^{-2}}$ 具有一对单位圆内的共轭复极点 $p_{1,2} = r e^{\pm j\omega_0}$（设极点模长 $r = 0.95$，$\omega_0 = 2\pi f_0 / F_s$）。
1. 导出实自回归系数 $(a_1, a_2)$ 关于 $(r, \omega_0)$ 的精确表达式，并代入 $F_s = 125\text{ Hz}, f_0 = 10.0\text{ Hz}, r = 0.95$ 算出数值（保留 5 位小数）。
2. 计算当 $\sigma_e^2 = 1.0\,\mu\text{V}^2$ 时，该 $\text{AR}(2)$ 模型在谐振频率 $f_0 = 10.0\text{ Hz}$ 处的单边功率谱密度 $\hat{S}_{\text{AR}}(10\text{ Hz})$ 是直流 $f = 0\text{ Hz}$ 处功率谱密度 $\hat{S}_{\text{AR}}(0\text{ Hz})$ 的多少倍（并换算为 dB 差值）？

---

## Day 3 习题组：复 Morlet 小波时频权衡、PAC 带宽陷阱与 FFT-Hilbert

### Q3.1 【复 Morlet 小波时频 FWHM 与边缘影响锥（COI）定量规划】
使用中心频率为 $f$、循环数为 $n_{\text{cycles}}$ 的标准复 Morlet 小波 $w(t,f) = A e^{-t^2/(2\sigma_t^2)} e^{j2\pi f t}$（其中 $\sigma_t = \frac{n_{\text{cycles}}}{2\pi f}$，$\sigma_f = \frac{f}{2 n_{\text{cycles}}}$，高斯半高全宽 $\text{FWHM} = 2\sqrt{2\ln 2}\,\sigma \approx 2.3548\sigma$）。
1. 分别计算下列两组参数下的时域标准差 $\sigma_t$（ms）、时域半高全宽 $\Delta t_{\text{FWHM}}$（ms）、频域标准差 $\sigma_f$（Hz）与频域半高全宽 $\Delta f_{\text{FWHM}}$（Hz）：
   - **低频组**：$f_1 = 5.0\text{ Hz}$（Theta 波），取 $n_{\text{cycles}} = 4$；
   - **高频组**：$f_2 = 80.0\text{ Hz}$（ECoG High-Gamma），取 $n_{\text{cycles}} = 10$。
2. 科研级无伪迹切分段规划：假设实验真正需要展示和做统计检验的有效时频窗口是刺激前 $-0.5\text{ s}$ 到刺激后 $+1.5\text{ s}$（即 $[-0.5, +1.5]\text{ s}$，最低分析频率为 $5.0\text{ Hz}, n_{\text{cycles}}=4$）。若按严格工程标准要求在有效窗口边界处剔除至少 **$3\sigma_t$** 的影响锥（COI）边缘效应，你在从连续 `Raw` 数据中切取原始 `Epochs` 时，起止时刻 `[tmin, tmax]` 至少应向两侧外扩到多少秒？

### Q3.2 【相位-幅值耦合（PAC）的高频滤波带宽死穴严格数学证明】
为研究海马/皮层中 $f_P = 6\text{ Hz}$ Theta 相位对 $f_A = 80\text{ Hz}$ High-Gamma 幅值的调制（PAC），构造一个理想的 $100\%$ 深度锁相调幅合成测试信号：
$$x(t) = \big[ 1 + m \cos(2\pi f_P t) \big] \cos(2\pi f_A t), \qquad (0 < m \le 1)$$
1. 利用积化和差三角恒等式将 $x(t)$ 展开为纯余弦频率分量之和，写出 $x(t)$ 在频域中包含的全部精确离散频率成分及其幅度。
2. 假设一位粗心的研究员为了“把 $80\text{ Hz}$ 滤得更干净”，用了一个极窄的零相位理想砖墙带通滤波器（通带范围 $[77\text{ Hz}, 83\text{ Hz}]$，带宽仅 $6\text{ Hz}$）去提取高频信号 $x_{\text{high}}(t)$，随后求 Hilbert 包络 $A_{\text{high}}(t) = |z_{\text{high}}(t)|$。请推导滤波后的 $x_{\text{high}}(t)$ 和包络 $A_{\text{high}}(t)$ 变成了什么？！算出来的 PAC 调制指数是多少？由此总结计算跨频段 PAC 时高频带通带宽 $\Delta f_A$ 必须满足的最低奈奎斯特边带准则。

### Q3.3 【奇偶序列长度下离散 FFT-Hilbert 乘子对称性推导】
在离散有限长序列 $x[0], x[1], \dots, x[N-1]$ 上通过 `ifft(fft(x) * h)` 构造解析信号 $z[n] = x[n] + j\hat{x}[n]$ 时，必须保证复序列 $z[n]$ 的**实部 $\text{Re}\{z[n]\}$ 逐点严格等于原实信号 $x[n]$**。
1. 利用实序列 DFT 的共轭对称性 $X[N - k] = X^*[k]$，证明：无论是当 $N$ 为偶数（取 $h[0]=1, h[N/2]=1, h[1\dots N/2-1]=2, h[N/2+1\dots N-1]=0$）还是当 $N$ 为奇数（取 $h[0]=1, h[1\dots (N-1)/2]=2, h[(N+1)/2\dots N-1]=0$），逆 DFT 后的实部 $\text{Re}\{z[n]\}$ 均严格还原 $x[n]$！
2. 如果在 $N$ 为偶数时不小心把奈奎斯特频点 $k = N/2$ 的乘子也写成了 $h[N/2] = 2$（而不是 $1$），会导致 $\text{Re}\{z[n]\}$ 与原始 $x[n]$ 之间产生什么样的误差？

---

## Day 4 习题组：ERD/ERS 基线污染、无偏相位一致性 PPC 与诱发泄露剥离

### Q4.1 【基线窗口过近导致“虚假去同步（Illusory ERD）”的定量灾难算账】
某受试者的大脑在实验全程实际上**只维持着恒定功率 $P_0 = 10\,\mu\text{V}^2$ 的背景 $10\text{ Hz}$ 节律（真实运动想象期间完全没有任何 ERD 变化，$P_{\text{task}} = 10\,\mu\text{V}^2$）**。然而在 $t = 0.0\text{ s}$ 屏幕闪光瞬间，出现了一个极强的视觉诱发瞬态，其小波时频能量向刺激前方向涂抹泄露了 $150\text{ ms}$，导致粗心选在 $[-0.20, 0.00]\text{ s}$ 的基线窗口平均功率被人为抬高到了 $B_{\text{contaminated}} = 16\,\mu\text{V}^2$！
1. 计算此时在完全没有变化的刺激后平稳区间 $t \in [0.5, 1.5]\text{ s}$（$P(t) = 10\,\mu\text{V}^2$）上，软件算出来的表观百分比 $\text{ERD}_{\%}$ 和分贝 $\text{ERD}_{\text{dB}}$ 分别是多少？！
2. 这位实验者看到长达 1 秒钟稳定的 $-37.5\%$ 蓝色条带，欣喜若狂地认为发现了持续运动去同步。请写出防止此类“基线反向污染伪 ERD”的两条硬性实验分析规范。

### Q4.2 【无偏成对相位一致性（Pairwise Phase Consistency, PPC）严格恒等证明】
如 Day 4 讲义所述，传统 $\text{ITPC} = \left|\frac{1}{K}\sum_{k=1}^K e^{j\phi_k}\right|$ 在小样本下存在严重的正向随机偏差（$\mathbb{E}[\text{ITPC}_{\text{rand}}] \approx \sqrt{\frac{\pi}{4K}} > 0$）。Vinck et al. (2010) 提出了所有不同试次对 $(i, j)$ 之间相位差余弦的平均值作为无偏指标 **PPC**：
$$\text{PPC} = \frac{2}{K(K - 1)} \sum_{i=1}^{K-1} \sum_{j=i+1}^{K} \cos(\phi_i - \phi_j)$$
1. 利用复数模平方展开 $\left|\sum_{k=1}^K e^{j\phi_k}\right|^2 = \left(\sum_{i=1}^K e^{j\phi_i}\right)\left(\sum_{j=1}^K e^{-j\phi_j}\right)$，严格证明无需双重循环（把 $O(K^2)$ 降为 $O(K)$！）的闭合代数恒等式：
   $$\text{PPC} \equiv \frac{K \cdot \text{ITPC}^2 - 1}{K - 1}$$
2. 证明当各试次相位独立且服从均匀分布 $\phi_k \stackrel{\text{i.i.d.}}{\sim} \mathcal{U}[0, 2\pi)$ 时，对任意试次数 $K \ge 2$，恒有 **$\mathbb{E}[\text{PPC}] \equiv 0$**！

### Q4.3 【审稿实战：剥离早期锁相 ERP 以恢复被掩盖的早期 $\mu$-ERD】
在一次视觉提示手部运动想象实验中，你在 `C3` 导联 $t \in [0.10, 0.35]\text{ s}$、频率 $8\text{–}12\text{ Hz}$ 处观察到了 $+4.5\text{ dB}$ 的强烈功率升高（看似早期 ERS），同时发现该时频区域的 $\text{ITPC} = 0.78$；而在 $t \in [0.50, 1.50]\text{ s}$ 同一频带则表现为 $-6.0\text{ dB}$ 的功率下降且 $\text{ITPC} = 0.12$。
1. 如何从电生理机制上解释 $t \in [0.10, 0.35]\text{ s}$ 出现的“高功率 + 高 ITPC”现象？它真的是感觉运动 $\mu$ 节律发生了同步增强吗？
2. 写出基于复小波系数张量 `W`（形状 `(K, F, T)`）同时分解出 **`total_power`**、**`evoked_power`** 与 **`pure_induced_power`** 的三行精简 `NumPy` 表达式，并证明三者在样本均值意义下满足精确勾股/方差分解恒等式：
   $$\frac{1}{K}\sum_{k=1}^K |W_k|^2 = \left|\frac{1}{K}\sum_{k=1}^K W_k\right|^2 + \frac{1}{K}\sum_{k=1}^K \left|W_k - \bar{W}\right|^2$$

---

## Day 5 习题组：ICA 空间投影矩阵代数、CAR 秩亏崩溃与在线 RLS

### Q5.1 【零延迟在线空间净化矩阵 $P_{\text{clean}} = I - A_{\text{art}}W_{\text{art}}$ 谱性质严格证明】
设全满秩混叠矩阵 $A \in \mathbb{R}^{C \times C}$ 与解混矩阵 $W = A^{-1} \in \mathbb{R}^{C \times C}$（满足 $W A = A W = I_C$）。假设有 $m$ 个独立成分（$1 \le m < C$）被判定为伪迹（如眨眼与心电），记其余 $C - m$ 个洁净脑源下标集为 $\mathcal{I}_{\text{brain}}$，伪迹下标集为 $\mathcal{I}_{\text{art}}$。定义子矩阵 $A_{\text{art}} = A_{:, \mathcal{I}_{\text{art}}} \in \mathbb{R}^{C \times m}$，$W_{\text{art}} = W_{\mathcal{I}_{\text{art}}, :} \in \mathbb{R}^{m \times C}$，以及在线空间净化矩阵：
$$P_{\text{clean}} = I_C - A_{\text{art}} W_{\text{art}}$$
1. 利用 $W A = I_C$ 蕴含的块正交关系 $W_{\text{art}} A_{\text{art}} = I_m$ 与 $W_{\text{art}} A_{\text{brain}} = \mathbf{0}$，严格证明 $P_{\text{clean}}$ 是一个**幂等投影矩阵（Idempotent Projection Matrix）**：$P_{\text{clean}}^2 = P_{\text{clean}}$。
2. $P_{\text{clean}}$ 一定是实对称矩阵（正交投影 $P_{\text{clean}}^\top = P_{\text{clean}}$）吗？什么时候它是斜投影（Oblique Projection）？为什么斜投影在去除眼电上远优于传感器空间正交投影（SSP）？
3. 证明经 $P_{\text{clean}}$ 净化后的脑电信号 $\mathbf{x}_{\text{clean}} = P_{\text{clean}} \mathbf{x}$ 的协方差矩阵 $\Sigma_{\text{clean}}$ 的秩至多为 $C - m$（即存在 $m$ 个严格等于 $0$ 的特征值）！

### Q5.2 【CAR 重参考后直接跑满维 FastICA 的白化爆炸排障】
一位实习生处理 32 通道头皮脑电数据 `X`（形状 `(32, 50000)`）时，按网上的碎片代码先执行了全脑共同平均参考（CAR）：`X_car = X - np.mean(X, axis=0, keepdims=True)`，紧接着调用不降维的 `symmetric_fastica(X_car, n_components=32)`。结果分解出来的 32 个独立成分里全是奇怪的高频白噪声毛刺，甚至在单精度 `float32` 下直接报 `LinAlgError / NaN`！
1. 结合第 1 周 Day 5 的 CAR 秩亏性质（$\text{rank}(X_{\text{car}}) = 31$），解释在 FastICA 第一步 `V_whiten = D^(-1/2) @ E.T` 白化过程中第 32 个特征值 $\lambda_{32} \approx 10^{-16}$ 引发了什么灾难性后果？
2. 给出在 MNE-Python 或自研流水线中同时使用 CAR 与 ICA 的正确维度设定准则（如果采集时还插值修复了 $b = 2$ 个坏导联呢？有效最大主成分数 `n_components` 最高只能设为多少？）。

### Q5.3 【在线 RLS 自适应去眼电的遗忘因子 $\lambda$ 过小引发“脑电自毁”机理】
在部署单抽头（$M=1$）在线 RLS 自适应眼电抵消器 $e[n] = d[n] - w[n-1] r[n]$ 时，主通道信号为 $d[n] = s_{\text{EEG}}[n] + \beta r[n]$，前额眼电参考通道为 $r[n]$。
1. 推导指数加权窗口权重 $\lambda^k$（$k = 0, 1, 2, \dots$）的等效样本数 $N_{\text{eff}} = \sum_{k=0}^{\infty} \lambda^k = \frac{1}{1 - \lambda}$ 与等效时间窗 $T_{\text{eff}} = \frac{1}{(1 - \lambda)F_s}$。分别算出 $F_s = 250\text{ Hz}$ 下 $\lambda_1 = 0.998$ 与 $\lambda_2 = 0.850$ 对应的等效记忆时间窗 $T_{\text{eff}}$。
2. 为什么当把遗忘因子错设成极小的 $\lambda_2 = 0.850$ 时，即使在受试者**根本没有眨眼**的平静运动想象期间，主通道真实的 $10\text{ Hz}$ $\mu$ 波也会被 RLS 滤波器严重削弱扭曲（即自适应滤波著名的 **Signal Leakage / Cancellation** 现象）？工程上还有什么门控技巧可以进一步保护无眨眼期的纯净脑电？

---

## Day 6 习题组：MNE-Python 架构精算、防泄露审查与个体化 ERD 协议

### Q6.1 【Gramfort (2013) 线性逆算子与时频变换顺序交换的算力与内存大账本】
复盘 [Paper01_Gramfort_2013_MNE_Python_Full_CN.md](../papers/Paper01_Gramfort_2013_MNE_Python_Full_CN.md) 第 3.4 节的核心系统优化：设同步 M/EEG 传感器通道数 $C = 366$，双侧皮层 `ico-5` 源空间偶极子总数 $V = 20,484$，单次实验包含 $E = 100$ 个试次，每试次采样点数 $T = 1024$，需在 $F = 30$ 个复 Morlet 小波频率上计算源空间单试次复时频表征 $W_{\text{src}} \in \mathbb{C}^{E \times V \times F \times T}$，已知线性 dSPM 逆矩阵为 $K \in \mathbb{R}^{V \times C}$。
1. **内存爆炸算账**：若不使用 Python `generator` 流式逐试次按需生成，而是试图一次性把完整的四维复双精度数组（`complex128`，每元素占 $16\text{ Bytes}$）$W_{\text{src}}$ 全部实例化在 RAM 中，需要多少 **GB** 物理内存？（按 $1\text{ GB} = 10^9\text{ Bytes}$ 计）若改用逐试次生成器每次仅驻留 1 个试次且仅针对单频段平均，峰值内存降至多少 **MB**？
2. **FFT 次数压缩比**：对比“方案甲：先算 $S = K X$ 得到 20,484 个源时程，再对每个源做小波 FFT/IFFT”与“方案乙：先对 366 个传感器做小波 FFT/IFFT，再左乘线性核 $K$”，需要执行的 1D FFT/IFFT 总次数减少了多少倍？
3. **代数边界辨析**：如果我们不想要复系数，而是想求源空间各顶点的单试次功率 $|W_{\text{src}}|^2$，请问能否**先对传感器复小波系数求模平方 $|W_{\text{sens}}|^2$，然后再左乘元素平方矩阵 $(K \odot K)$** 来偷懒？写出代数反例证明为什么绝对不行！

### Q6.2 【MVPA 解码流水线中的三重隐蔽数据泄露（Data Leakage）代码审计】
审阅下面这段看似规整的传感器空间解码伪代码，找出其中隐藏的 **全部 3 处数据泄露或方法学缺陷**，并说明如何在 `scikit-learn` `Pipeline` 中彻底修复：
```python
# [问题代码审计]
raw = mne.io.read_raw_fif("sub01_raw.fif", preload=True)
raw.filter(0.1, 40.0)
epochs = mne.Epochs(raw, events, tmin=-0.2, tmax=1.0, preload=True)

# 步骤 A：在全部 epochs 上拟合 ICA 去眼电
ica = mne.preprocessing.ICA(n_components=20, random_state=0).fit(epochs)
ica.exclude = [0, 1]
epochs_clean = ica.apply(epochs)

# 步骤 B：从连续脑电中每隔 50 ms（95% 重叠！）切出 1.0 s 滑窗样本矩阵 X (2000, 64, 250)
X, y = extract_95pct_overlapping_windows(epochs_clean)

# 步骤 C：全局 Z-score 标准化后做随机打乱 5 折交叉验证
X_norm = (X - X.mean(axis=0, keepdims=True)) / X.std(axis=0, keepdims=True)
scores = cross_val_score(SVC(kernel="linear"), X_norm.reshape(len(X), -1), y, cv=ShuffleSplit(5, test_size=0.2))
```

### Q6.3 【基于 Pfurtscheller (1999) 的 90 秒新用户个体化频带校准与“BCI 盲”筛查协议设计】
阅读 [Paper02_Pfurtscheller_1999_ERD_ERS_CN.md](../papers/Paper02_Pfurtscheller_1999_ERD_ERS_CN.md) 可知：不同健康成年人的个体 Alpha/Mu 峰值频率（IAF）可在 $8.0\text{–}13.0\text{ Hz}$ 间大幅偏移（老年人或脑卒中患者常慢化至 $6.5\text{–}8.5\text{ Hz}$！），若死板硬编码 `[8, 12] Hz` 带通滤波器，很可能把慢化患者的峰值切在通带外；同时约 $20\%$ 受试者存在静息态 $\mu$ 峰缺失的“地板效应”。  
请为一款商用脑卒中手部运动想象康复头环设计一套 **上机前 90 秒全自动个体化 DSP 校准协议**（明确写出时间分段指令、使用的谱估计算法、如何拟合扣除 $1/f^\chi$ 非周期背景斜率以自动定位真实 $\mu$ 谐振峰中心 $f_\mu^*$ 及高于噪声底的突出度 SNR，以及当检测到用户属于 $\mu$ 峰平坦型时系统应自动切换到什么备选特征策略）。

---

## Day 7 习题组：生产级纯 NumPy 神经 DSP 编程实战

### Q7.1 【手写零外部依赖 Slepian DPSS 多锥度功率谱估计器 `multitaper_psd`】
不调用 `scipy`，仅用 `numpy` 编写函数 `multitaper_psd(x, fs_hz, nw=3.0, k_max=None)`：
1. 利用 Slepian 对称三对角矩阵特征分解构造前 $K = \lfloor 2NW \rfloor - 1$ 个标准正交 DPSS 锥窗；
2. 返回单边频率轴 `freqs` 与满足帕塞瓦尔能量守恒定理（即 $\sum_k \text{PSD}[k] \cdot \Delta f \approx \text{Var}(x)$）的单边功率谱密度 `psd`（单位：$\mu\text{V}^2/\text{Hz}$），并编写自校验断言验证能量守恒相对误差 $< 2\%$。

### Q7.2 【手写带 COI 安全掩码的批处理复 Morlet 时频与无偏 PPC 分析器】
仅用 `numpy` 编写函数 `morlet_erd_and_ppc(epochs, t_sec, fs_hz, freqs_hz, n_cycles, baseline_window)`：
1. 输入 `epochs` 形状为 `(K, T)`，采用 $O(N\log N)$ 频域单位峰值归一化复 Morlet 小波一次性算出所有试次的复系数；
2. 计算分贝归一化总功率 `erd_db`（形状 `(F, T)`）、剥离平均 ERP 后的纯诱导分贝功率 `pure_induced_db`（形状 `(F, T)`），以及无样本量偏差的成对相位一致性 `ppc`（形状 `(F, T)`）；
3. 输出布尔掩码矩阵 `coi_valid_mask`（形状 `(F, T)`），标记出距离时间轴首尾两端均大于 $3\sigma_t(f)$ 的安全无边缘伪迹区域。

### Q7.3 【手写带眼电门控保护（Blink-Gated）的在线多通道递归最小二乘（RLS）自适应去噪类】
编写面向实时流分块调用的面向对象组件 `OnlineBlinkGatedRLS(n_eeg_channels, forgetting_factor=0.96, gate_threshold_uv=60.0)`：
1. 支持流式接口 `process_chunk(eeg_chunk, eog_ref_chunk)`（其中 `eeg_chunk` 形状 `(C, L)`，`eog_ref_chunk` 形状 `(L,)`），确保跨任意切块大小输出逐样本完全一致；
2. 实现 Q5.3 中讨论的工程保护机制：对每一时刻**始终使用当前固化的权重 $\mathbf{w}$ 实时净化脑电**，但**仅当参考眼电幅值 $|r[n]| > \text{gate\_threshold\_uv}$（真正发生眨眼高信噪比时刻）时才触发 RLS 增益与权重矩阵更新**，在平静无眼电期间冻结权重以 $100\%$ 杜绝低频脑电自相残杀泄露！编写单元测试验证其在耦合系数突变与平静期下的双重优越性。
