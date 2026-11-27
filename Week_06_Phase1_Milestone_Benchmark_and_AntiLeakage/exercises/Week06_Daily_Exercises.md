# 第 6 周（第一阶段毕业里程碑）课后习题集（Day 1 – Day 7 每日同步考核）

> **做题须知**：  
> 1. 本题集为**第一阶段（Phase 1：Weeks 01–06）收官综合考核卷**，共设 **21 道硬核真题**，覆盖**恶意代码漏洞取证（Code Review Bug-Hunting）、统计显著性严格证明、边缘端量化信噪比核算、无锁流式数据结构编码、流形几何极分解定理以及顶刊同行评审批判**。  
> 2. 请务必在不翻看解析的情况下独立完成作答与编码，随后对照独立答案分册 [Week06_Reference_Solutions.md](Week06_Reference_Solutions.md) 逐题严格批改。

---

## Day 1 习题组：五大信息泄露死罪取证与 Haufe 物理防伪

### Q1.1 【实战 Code Review 找茬题：揪出 98% 准确率背后的 4 处致命漏洞】
某候选人在面试时向你展示了如下一段“跨子带欧氏对齐 + CSP 运动想象解码评估脚本”，声称在自采的 60 试次（每试次 $4\text{ s}, f_s = 250\text{ Hz}, 16\text{ 通道}$）数据上取得了 **$98.4\%$** 的惊人准确率。请逐行审查下列代码，**精准指出其中潜伏的 4 处不同机制的信息泄露 / 因果违例 Bug**，并说明每一处 Bug 分别对应 Day 1 的哪一条死罪，最后给出正确的修复架构要点：

```python
import numpy as np
from scipy.signal import butter, filtfilt
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.feature_selection import SelectKBest, mutual_info_classif
from sklearn.model_selection import KFold

def evaluate_mi_decoder(raw_continuous_eeg, trial_start_indices, trial_labels, fs=250.0):
    # raw_continuous_eeg: shape (16, 150000), 10分钟连续记录
    b, a = butter(4, [8.0 / (0.5 * fs), 30.0 / (0.5 * fs)], btype="band")
    eeg_filt = filtfilt(b, a, raw_continuous_eeg, axis=-1)                  # [Line A]

    # 从每个 4.0s 试次中以 2.0s 窗长、0.1s 步长切取滑动窗口
    X_wins, y_wins = [], []
    for idx, start in enumerate(trial_start_indices):
        trial_seg = eeg_filt[:, start : start + int(4.0 * fs)]
        for offset in range(0, int(2.0 * fs) + 1, int(0.1 * fs)):
            X_wins.append(trial_seg[:, offset : offset + int(2.0 * fs)])
            y_wins.append(trial_labels[idx])
    X_wins = np.array(X_wins)   # shape: (1260, 16, 500)
    y_wins = np.array(y_wins)   # shape: (1260,)

    # 执行欧氏对齐 (EA) 白化
    covs = np.array([x @ x.T / x.shape[1] for x in X_wins])
    R_inv_sqrt = spd_inv_sqrt(np.mean(covs, axis=0))                        # [Line B]
    X_ea = np.einsum("ij,njt->nit", R_inv_sqrt, X_wins)

    # 提取切空间特征并筛选互信息最高的 20 个特征
    feats = extract_tangent_features(X_ea)                                  # [Line C]
    selector = SelectKBest(mutual_info_classif, k=20)
    feats_top20 = selector.fit_transform(feats, y_wins)                     # [Line D]

    # 5折交叉验证评估准确率
    kf = KFold(n_splits=5, shuffle=True, random_state=42)                   # [Line E]
    accs = []
    for tr_idx, te_idx in kf.split(feats_top20):
        clf = LinearDiscriminantAnalysis().fit(feats_top20[tr_idx], y_wins[tr_idx])
        accs.append(clf.score(feats_top20[te_idx], y_wins[te_idx]))
    return np.mean(accs)
```

### Q1.2 【重叠滑窗孪生跨折命中概率严格推导】
设每个独立试次被切分为 $M$ 个等步长高度重叠的连续滑动子窗口（设 $M \ge 3$，例如 $4\text{ s}$ 试次按 $2\text{ s}$ 窗长、$0.2\text{ s}$ 步长切出 $M = 11$ 个子窗）。现将所有试次的全部子窗混在一起执行随机均匀的 $K$ 折打乱交叉验证（`KFold(n_splits=K, shuffle=True)`，大样本近似下每个子窗独立以概率 $1/K$ 落入当前测试折，以概率 $(K-1)/K$ 落入当前训练折）。
1. 对于任意一个处于试次内部（非首尾端点，即 $2 \le m \le M-1$）的测试子窗 $w_m$，求它的左紧邻孪生窗 $w_{m-1}$ 与右紧邻孪生窗 $w_{m+1}$（与 $w_m$ 各共享 $90\%$ 完全相同的采样点！）中**至少有一个落入训练折**的概率 $P_{\text{twin}}(K)$。当 $K = 5$ 和 $K = 10$ 时，该概率分别是多少？
2. 对试次内的全部 $M$ 个窗口（含首尾 2 个仅有单侧紧邻的边界窗）求期望，写出整个测试集中“紧邻孪生已潜伏在训练集内”的测试样本总占比公式 $\bar{P}_{\text{leak}}(M, K)$，并计算 $M = 11, K = 5$ 时的精确百分比。

### Q1.3 【Haufe 正向激活模式二通道解析反例证明】
考虑一个极简二通道脑电物理模型：
- **通道 1（运动区 `C3`）**：同时包含真实皮层运动信号 $s(t)$ 与全脑共模背景干扰 $n(t)$，即 $x_1(t) = s(t) + n(t)$；
- **通道 2（远端纯参考噪点）**：**完全不含任何皮层运动信号**，仅包含同一个背景干扰 $n(t)$，即 $x_2(t) = n(t)$。
假设 $s(t)$ 与 $n(t)$ 均是零均值随机过程且统计独立（$\mathbb{E}[s(t)n(t)] = 0$），方差分别为 $\mathbb{E}[s^2(t)] = \sigma_s^2 = 1$，$\mathbb{E}[n^2(t)] = \sigma_n^2 = 10$（信噪比低至 $-10\text{ dB}$！）。
1. 写出能够**100% 完美无噪恢复出皮层源 $\hat{s}(t) = \mathbf{w}^\top \mathbf{x}(t) \equiv s(t)$** 的唯一线性空间滤波器权重向量 $\mathbf{w} = [w_1, w_2]^\top$。观察 $w_2$ 的数值：如果某篇论文直接把滤波器绝对权重 $|w_1|, |w_2|$ 画成头皮重要性热力图，会得出什么荒谬的神经科学结论？
2. 计算传感器协方差矩阵 $\Sigma_X = \mathbb{E}[\mathbf{x}(t)\mathbf{x}(t)^\top]$ 与估计源方差 $\Sigma_{\hat{s}} = \mathbb{E}[\hat{s}^2(t)]$，并严格代入 **Haufe et al. (2014) 正向空间激活模式公式** $\mathbf{a} = \Sigma_X \mathbf{w} \Sigma_{\hat{s}}^{-1}$ 求出 $\mathbf{a} = [a_1, a_2]^\top$。验证 $\mathbf{a}$ 是否完美还原了“信号 $100\%$ 仅存在于通道 1、通道 2 贡献严格为 $0$”的物理真相！

---

## Day 2 习题组：小样本显著性门槛、异步虚警率与元分析统计

### Q2.1 【临床床旁小样本显著性手算核验】
你在医院神经外科病房为一名术后苏醒期的受试者做快速二分类运动意图床旁筛查，受限于患者体力，仅独立测试了 **$n = 20$ 个平衡试次**，解码器答对了 $14$ 个试次（实测准确率 $\hat{P} = 70.0\%$）。
1. 利用二项分布精确概率公式 $\mathbb{P}(K = k) = \binom{20}{k} (0.5)^{20}$（提示：$2^{20} = 1,048,576$），逐项累加求出单侧上尾精确 $p$ 值 $\mathbb{P}(K \ge 14 \mid H_0: p = 0.5)$ 和 $\mathbb{P}(K \ge 15 \mid H_0: p = 0.5)$（保留四位小数）。据此证明为何在 $\alpha = 0.05$ 标准下，$70.0\%$ 仍不能拒绝随机盲猜假设，而必须达到 $75.0\%$（$15/20$）！
2. 代入无连续性修正的高斯正态近似公式 $\text{Acc}_{\text{approx}} = p_0 + z_{0.95}\sqrt{\frac{p_0(1-p_0)}{n}}$（其中 $z_{0.95} = 1.6449$），分别计算（i）二分类 $N=2, n=20$ 与（ii）四分类 $N=4, n=20$ 的近似阈值，并与实验 2 的精确二项阈值（$75.00\%$ 与 $45.00\%$）对比，说明正态近似在小样本下为何危险（偏松还是偏严）？

### Q2.2 【异步脑控开关的 ROC-AUC 幻觉与 $M$-of-$N$ 驻留消抖计算】
一套异步脑电智能家居开关以 $\Delta t = 0.25\text{ s}$（每秒 $4$ 帧，每小时 $14,400$ 帧）的固定节拍输出二分类触发判决。在某单帧概率阈值下，分类器在真实意图期内的单帧检出率为 $p_{\text{tp}} = 0.85$，在空闲静息期（Idle）内的单帧假阳性率为 $p_{\text{fp}} = 0.01$（对应单帧 `ROC-AUC = 0.95`）。设用户平均每小时仅主动发出 $10$ 次开关意图（其余约 $3580\text{ s} \approx 14,320$ 帧均为空闲态）。
1. 若不加任何后处理平滑（单帧命中即触发），计算系统在空闲期内平均每小时发生的误触发次数（$\text{FP/h}$）以及事件级查准率（Precision）。这套系统能交付给真实残障用户使用吗？
2. 现引入**独立帧近似下的“连续 $N = 5$ 帧（时长 $1.25\text{ s}$）中至少 $M = 4$ 帧越过阈值才触发”**的滑动多数表决门控（假设相邻决策帧经去相关处理后近似条件独立）：
   - 计算启用门控后，任意一个 5 帧窗口在空闲期发生误触发的新概率 $P_{\text{fp, gated}}$，以及当用户在 $1.25\text{ s}$ 内持续保持意图时的真实触发成功率 $P_{\text{tp, gated}}$；
   - 估算此时空闲期每小时误触发次数（若辅以每次触发后 $1.5\text{ s}$ 冷却锁定期，对比改善幅度）！

### Q2.3 【跨数据集 Stouffer-Lipták 加权元分析与多重校正计算】
你在三个公开运动想象数据集上对比新算法 `Algo-X` 优于基线 `CSP` 的单侧配对 Wilcoxon 检验结果如下：
- **数据集 1（小样本熟练被试）**：被试数 $N_1 = 9$，单侧 $p_1 = 0.00135$（对应标准正态分位数 $Z_1 = \Phi^{-1}(1 - p_1) = +3.00$）；
- **数据集 2（中规模被试）**：被试数 $N_2 = 36$，单侧 $p_2 = 0.02275$（对应 $Z_2 = +2.00$）；
- **数据集 3（大规模新手被试）**：被试数 $N_3 = 100$，单侧 $p_3 = 0.30854$（对应 $Z_3 = +0.50$）。
1. 分别计算**不加权 Stouffer 统计量** $Z_{\text{unweighted}} = \frac{Z_1 + Z_2 + Z_3}{\sqrt{3}}$ 与 **MOABB 标准 Lipták 样本量平方根加权统计量** $Z_{\text{weighted}} = \frac{\sum_{d=1}^3 \sqrt{N_d} Z_d}{\sqrt{\sum_{d=1}^3 N_d}}$（保留三位小数）。解释为什么两者的数值差异恰恰体现了加权元分析防止小样本研究绑架结论的科学性？
2. 若本次实验一共对 $6$ 条流水线进行了全排列两两单侧检验（或成对比较 $K = 15$ 组假设），给定标准正态尾概率参考值 $\Phi(-2.397) \approx 0.00826, \Phi(-3.175) \approx 0.00075$，求 $Z_{\text{weighted}}$ 对应的原始元分析 $p_{\text{meta}}$ 以及经 **Bonferroni 校正**后的 $p_{\text{bonf}}$，判断在家族显著性水平 $\alpha_{\text{FWER}} = 0.05$ 下能否宣称 `Algo-X` 跨数据集显著优于 `CSP`？

---

## Day 3 习题组：端侧定点量化、算子融合与双速并发优化

### Q3.1 【微伏脑电 INT8 定点量化信噪比（SQNR）崩塌与 EA 救场核算】
某 16 通道干电极脑电信号中包含均方根幅度为 $\sigma_{\text{brain}} = 3.0\,\mu\text{V}_{\text{RMS}}$ 的有效感觉运动皮层节律，但因偶发眨眼与运动伪迹，校准集上的通道最大绝对幅值达到 $x_{\max} = 508\,\mu\text{V}$。现将该激活张量采用对称 `INT8`（整数范围 $[-127, +127]$）进行线性量化：
1. **未白化直接量化**：计算量化步长 $\Delta_{\text{raw}}$（$\mu\text{V}/\text{LSB}$）。假设微弱信号跨越量化阶梯时均匀量化噪声功率近似为 $\sigma_{q,\text{raw}}^2 = \frac{\Delta_{\text{raw}}^2}{12}$，求有效皮层脑电相对于量化噪声的信噪比 $\text{SQNR}_{\text{raw}} = 10 \log_{10}\!\left(\frac{\sigma_{\text{brain}}^2}{\sigma_{q,\text{raw}}^2}\right)$（单位：$\text{dB}$），以及峰值仅 $1.8\,\mu\text{V}$ 的精细谐波分量在量化后的整数输出值是多少？
2. **前置 FP32 伪迹限幅 + 在线因果 EA 白化后量化**：信号经白化后变为无量纲单位总方差信号（设有效皮层分量占总标准差的 $\sigma_{\text{brain, ea}} = 0.50$，满量程裁剪门限设为 $\tilde{x}_{\max} = 3.81$）。重新计算此时的量化步长 $\Delta_{\text{ea}}$、量化噪声功率 $\sigma_{q,\text{ea}}^2$ 以及新的 $\text{SQNR}_{\text{ea}}$（$\text{dB}$），算出信噪比净提升了多少个 $\text{dB}$（相当于凭空多挽回了多少个有效比特位 ENOB）！

### Q3.2 【EEGNet 深度可分离卷积 + BatchNorm 推理期无损折叠推导】
在 `Causal EEGNet` 中，设空间深度卷积层（Depthwise Spatial Conv，将 $C = 16$ 通道压成 $1$ 维空间特征，深度倍增因子 $D = 2$，前置时域滤波器数 $F_1 = 8$，输出通道数 $F_2 = F_1 \cdot D = 16$）对第 $m \in \{1,\dots,16\}$ 个输出通道的运算为（通常无偏置 $b_m = 0$）：
$$u_m[t] = \sum_{c=1}^{C} w_{m,c} \, z_{\lfloor (m-1)/D \rfloor, c}[t]$$
紧随其后的推理态 BatchNorm 层参数为均值 $\mu_m$、方差 $\sigma_m^2$、缩放 $\gamma_m$、偏移 $\beta_m$ 及稳定常数 $\epsilon > 0$：
$$y_m[t] = \gamma_m \frac{u_m[t] - \mu_m}{\sqrt{\sigma_m^2 + \epsilon}} + \beta_m$$
1. 推导折叠后的等效单层空间滤波器权重 $\tilde{w}_{m,c}$ 与等效偏置 $\tilde{b}_m$，使得 $y_m[t] \equiv \sum_{c=1}^C \tilde{w}_{m,c} z_{\lfloor (m-1)/D \rfloor, c}[t] + \tilde{b}_m$ 恒成立。
2. 在单窗长度 $T = 500$、数据类型 `float32`（4 字节）的嵌入式 MCU 上，如果**不折叠**该 BatchNorm 层而将其作为独立算子执行（需先将中间张量 $u \in \mathbb{R}^{16 \times 500}$ 写回 SRAM，再由 BN 算子读出 $u$ 并写回 $y \in \mathbb{R}^{16 \times 500}$），对比折叠后直接在寄存器内完成乘加输出 $y$，每次推理可减少多少字节的 SRAM 内存读写流量？

### Q3.3 【高密度 64 通道脑电的双速无锁在线 EA 架构设计】
1. 已知对称矩阵特征值分解（`eigh`）的浮点运算复杂度为 $O(C^3)$，而预计算好白化矩阵 $W_{\text{EA}} \in \mathbb{R}^{C \times C}$ 后对到达微数据包 $X_{\text{chunk}} \in \mathbb{R}^{C \times K}$（设 $K = 5$ 样本，每 $20\text{ ms}$ 到达一次）执行空间白化乘法的复杂度为 $O(C^2 K)$。当头皮或 ECoG 电极通道数从 $C = 16$ 扩展到 $C = 64$ 时：
   - 单次求解 $\bar{R}_t^{-1/2}$ 的 $O(C^3)$ 算力开销膨胀了多少倍？若 $C=16$ 时单次 `eigh` 耗时 $80\,\mu\text{s}$，估算 $C=64$ 时单次 `eigh` 的耗时（$\text{ms}$）。
2. 为保证硬实时主线程（每 $20\text{ ms}$ 处理一包）的 P99 延迟严格控制在 **$< 0.5\text{ ms}$** 且绝不被后台矩阵求逆阻塞，请给出基于**双缓冲区与原子指针交换（Lock-Free Double Buffering / Atomic Reference Swap）**的快慢双线程协同设计伪代码。

---

## Day 4 习题组：防泄露解码 SDK 数据结构与实时状态机

### Q4.1 【零分配镜像环形缓冲区（Zero-Alloc Mirrored RingBuffer）手写实现】
在实时流解码器 `process_stream_chunk` 中，若每次取最新 $T_{\text{win}} = 500$ 点滑动窗都用 `np.roll` 搬移整块内存或用 `np.hstack([buf[:, ptr:], buf[:, :ptr]])` 动态分配新数组，会产生不必要的内存拷贝与 GC 抖动。
系统编程中有一项经典绝技——**双倍长度镜像环形缓冲区（Double-Length Mirrored Ring Buffer）**：预分配形状为 `(C, 2 * T_win)` 的连续数组 `_buf`；每当在下标 `w` 处写入新样本时，同步在镜像下标 `w + T_win` 处写入相同数据！这样一来，无论当前写指针停在何处，最新 `T_win` 个连续历史样本**永远可以在 `_buf[:, w : w + T_win]` 处通过一次 $O(1)$ 连续内存视图切片（Zero-Copy Contiguous View）直接拿到**！
请用纯 `numpy` 编写 `MirroredRingBuffer(n_channels, window_size)` 类，完整实现 `push_chunk(chunk)`（支持任意包长 $K \ge 1$，包括 $K > T_{\text{win}}$ 的极端情形）与 `get_latest_window_view()`，并验证其返回的视图满足 `view.flags['C_CONTIGUOUS']`（或在轴交换下的零拷贝视图性质）且无动态大数组重分配。

### Q4.2 【伪迹污染在线 EA 协方差池的灾难放大定量分析】
考虑 $C = 16$ 通道在线因果欧氏对齐器：在前 $t = 99$ 个干净脑电窗口（每窗 $T = 500$ 点）结束后，运行平均协方差稳定在各向同性稳态 $\bar{R}_{99} = 25.0 \, I_{16}\;(\mu\text{V}^2)$（对应各通道标准差均为 $5.0\,\mu\text{V}$）。
在第 $t = 100$ 个窗口，受试者用手拍了一下第 1 号电极，导致第 1 通道在该窗内产生均方根高达 $500\,\mu\text{V}_{\text{RMS}}$ 的巨幅接触伪迹（即单通道方差 $C_{100}[0,0] = 250,000\,\mu\text{V}^2$，其余 15 个通道仍为正常的 $25.0\,\mu\text{V}^2$，非对角元近似为 $0$）。
1. 若系统**没有配置伪迹门控**，直接按递推公式 $\bar{R}_{100} = \frac{99}{100}\bar{R}_{99} + \frac{1}{100} C_{100}$ 更新：求污染后的 $\bar{R}_{100}[0,0]$、矩阵谱条件数 $\kappa_2(\bar{R}_{100})$，以及随后第 101 个窗口正常脑电恢复（标准差重新回到 $5.0\,\mu\text{V}$）时，白化矩阵 $\bar{R}_{100}^{-1/2}$ 把第 1 通道正常信号错误压缩到了正常幅度的百分之多少？！
2. 计算该异常窗口 $C_{100}$ 与正常中心 $\bar{R}_{99}$ 之间的**仿射不变黎曼距离** $\delta_R(\bar{R}_{99}, C_{100}) = \|\log(\bar{R}_{99}^{-1/2} C_{100} \bar{R}_{99}^{-1/2})\|_F$，并与正常干净波动窗口（设特征值波动在 $[0.7, 1.4]$ 倍以内）的黎曼距离对比，说明为何“黎曼土豆（Riemannian Potato）”能极其敏锐地一招拦截该伪迹！

### Q4.3 【施密特迟滞驻留与冷却有限状态机（Schmitt-Dwell-Cooldown FSM）编码实现】
实现一个面向异步二分类开关的工业级后处理状态机类 `AsyncSwitchFSM`，参数为：
- 高触发门限 `tau_high = 0.75`，低释放门限 `tau_low = 0.45`；
- 驻留滑窗长度 `dwell_n = 5` 帧，最少越界帧数 `dwell_m = 4` 帧；
- 触发后强制冷却帧数 `cooldown_frames = 15` 帧；
- 动作重武装规则（Schmitt Re-arming）：`cooldown_frames` 倒计时归零后，还必须等到最新一帧非伪迹概率**回落至 `tau_low` 以下**才允许重新回到可触发监听态（防止用户一直咬住高概率不放导致冷却一结束就二次误触发！）。
请写出清晰无 Bug 的 Python 类实现，并用包含毛刺、持续意图、超长按住不放与伪迹静音的序列完成断言验证。

---

## Day 5 习题组：流形几何极分解边界、ERP 超协方差与架构评审

### Q5.1 【极分解定理严格证明无监督 EA 的正交置换盲区】
设真实皮层源信号向量 $\mathbf{s}(t) \in \mathbb{R}^C$ 满足零均值及单位二阶矩 $\mathbb{E}[\mathbf{s}(t)\mathbf{s}(t)^\top] = I_C$，且在类别 $y \in \{0, 1\}$ 下的条件类协方差分别为 $\Sigma_{s \mid 0}$ 与 $\Sigma_{s \mid 1}$。
1. 对任意可逆线性混合矩阵 $M \in \text{GL}(C)$，观测信号为 $\mathbf{x}(t) = M \mathbf{s}(t)$，总体无条件协方差为 $R_x = \mathbb{E}[\mathbf{x}(t)\mathbf{x}(t)^\top] = M M^\top \succ 0$。严格证明：对齐后信号 $\tilde{\mathbf{x}}(t) = R_x^{-1/2} \mathbf{x}(t)$ 可表示为 $\tilde{\mathbf{x}}(t) = U \mathbf{s}(t)$，其中 $U = (M M^\top)^{-1/2} M$ 满足正交矩阵定义 $U^\top U = U U^\top = I_C$。
2. 设二通道（`C3`, `C4`）运动想象中，源域分类器在对齐空间学到了最优空间判别规则 $f(\tilde{C}) = \tilde{C}_{11} - \tilde{C}_{22} \gtrless 0$（比较左、右通道对齐能量差）。若某目标被试佩戴头环时将左右电极完全戴反，即目标混合矩阵满足 $M_{\text{target}} = \Pi M_{\text{source}}$，其中置换矩阵 $\Pi = \begin{bmatrix} 0 & 1 \\ 1 & 0 \end{bmatrix}$。利用第 1 问结论严格推导目标域经过无监督 EA 白化后的协方差 $\tilde{C}_{\text{target}}$，证明无监督 EA 为何无法纠正戴反的头环且会导致分类器把所有左手判成右手！

### Q5.2 【黎曼几何如何通吃锁时 ERP？—— Barachant & Congedo (2014) 超协方差矩阵证明】
初学者常误以为：“黎曼流形分类器只计算协方差矩阵 $C_i = \frac{1}{T} X_i X_i^\top$，而协方差把时间轴积分消掉了，怎么可能解码看重 $300\text{ ms}$ 波形极性与潜伏期的 P300 事件相关电位？！”
1. **先证朴素协方差的极性盲区**：设单试次 ERP 信号为 $X_i \in \mathbb{R}^{C \times T}$。若将整段波形正负极性完全颠倒为 $X_i' = -X_i$（例如把正波 P300 变成负波 N300），计算并比较两者的普通空间协方差矩阵 $C_i$ 与 $C_i'$。这说明普通空间协方差丢失了什么关键信息？
2. **再证增广超协方差矩阵（Augmented ERP Covariance Matrix）的神来之笔**：设我们在**训练集内部**仅用目标类（Target）试次的算术平均求出锁时原型模板 $P = \frac{1}{|I_{\text{target}}|} \sum_{k \in I_{\text{target}}} X_k \in \mathbb{R}^{C \times T}$（或经 xDAWN 降维后的 $K \times T$ 模板）。对于任意待测单试次 $X_i \in \mathbb{R}^{C \times T}$，将其与固定模板 $P$ 上下纵向拼接为 $2C \times T$ 增广信号：
   $$\tilde{X}_i = \begin{bmatrix} P \\ X_i \end{bmatrix} \in \mathbb{R}^{2C \times T}$$
   请写出分块协方差矩阵 $\tilde{\Sigma}_i = \frac{1}{T} \tilde{X}_i \tilde{X}_i^\top \in \mathbb{R}^{2C \times 2C}$ 的四个 $C \times C$ 子块表达式！观察右上/左下非对角交叉块 $\frac{1}{T} P X_i^\top$：当 $X_i$ 含有与模板同相锁时的 $+P300$ vs. 极性相反的 $-P300$ vs. 纯随机无锁相背景噪声时，该交叉块如何精确编码了时域波形内积相似度与极性符号？！

### Q5.3 【CTO 技术架构评审题：否决三份伪科学/错配商业方案并给出正解】
作为某脑机接口公司的技术负责人，请对以下三个产品提案给出清晰的**物理/工程否决理由**及**可行替代架构**：
1. **提案甲**：用一款仅在额头贴附 2 个干电极（`Fp1`, `Fp2`）的睡眠眼罩，宣称实时运行 4 分类（左手、右手、双足、舌头）运动想象 CSP 解码控制轮椅，目标准确率 $85\%$。
2. **提案乙**：为某儿童医院注意力缺陷多动障碍（ADHD）合并光敏性癫痫病史患儿开发一款基于 $10\text{–}15\text{ Hz}$ 高对比度黑白棋盘全屏闪烁 SSVEP 的专注力训练游戏。
3. **提案丙**：在仅含 25 名受试者、每人仅录制了 30 个试次的 64 通道新范式数据集上，直接从零随机初始化训练一个含 1200 万参数的 12 层 Vision Transformer（ViT），用 `KFold(shuffle=True)` 在 95% 重叠时频图上测得 $99.1\%$ 准确率后准备申请三类医疗器械临床试验。

---

## Day 6 习题组：MOABB 文献深潜与同行审稿实战

### Q6.1 【模拟顶刊审稿人（Peer Reviewer）：撰写专业拒稿意见】
你收到《Journal of Neural Engineering》编辑部发来的一篇审稿邀请，论文手稿核心实验描述如下：
> *"We recorded 8 healthy subjects watching 10 categories of emotional videos (each category played consecutively for 3 minutes in a fixed order from Category 1 to Category 10). The 32-channel EEG was filtered between 1–80 Hz using zero-phase `filtfilt`, normalized to zero mean and unit variance across the entire 30-minute session, segmented into 2-second windows with a 0.1-second stride (18,000 windows per subject), and evaluated using 10-fold stratified random cross-validation. Our proposed 8-layer CNN achieved 97.6% 10-class accuracy (chance level = 10%), proving that scalp EEG directly decodes fine-grained human video semantics."*

请以严谨专业的审稿人口吻，列出 **至少 4 条独立且致命的方法学缺陷**，并给出能够真正检验该模型是否学到跨时间泛化情绪特征的**重做实验方案（Re-evaluation Protocol）**。

### Q6.2 【MOABB 深度复盘：样本维度比与 `FBCSP` vs. `CSP` 性能反转机理】
在 [Paper01_Jayaram_Barachant_2018_MOABB_Notes_CN.md](../papers/Paper01_Jayaram_Barachant_2018_MOABB_Notes_CN.md) 中，`FBCSP + optSVM` 在 `BNCI 2014-001`（22 通道，144 试次/会话）上显著优于普通 `CSP + LDA`，但在 `Physionet`（64 通道，仅 40–60 试次/人）上却败给了简单 `CSP + LDA`，而 `TS + optSVM` 在全局元分析中稳居第一。
1. 计算 `Physionet` 在 5 折交叉验证下，每个训练折内**单个类别**平均仅有多少个训练试次？在 64 通道上求解 6 个子带的 $64 \times 64$ 广义特征分解（共需估计多少个协方差自由参数？）并在折内做互信息 Top-10 特征筛选和 SVM 网格搜索，为何必然引发高方差过拟合？
2. 解释为什么同样面对 64 通道、40–60 试次，`TS + optSVM`（OAS 收缩协方差 + 无监督黎曼几何均值切点 + $L_2$ 正则化线性 SVM）能够优雅免疫这一灾难？

### Q6.3 【极端偏置分类器上的 Accuracy、Balanced Accuracy 与 Cohen's $\kappa$ 对决】
在一个类别比例为 $80:20$ 的不平衡二分类测试集（真实负类 $80$ 个，真实正类 $20$ 个，总计 $n=100$）上，对比以下两个极端分类器的混淆矩阵表现：
- **惰性死机分类器 A**：对全部 100 个样本无脑输出 `0（负类）`（即 $\text{TN}=80, \text{FP}=0, \text{FN}=20, \text{TP}=0$）；
- **有偏有效分类器 B**：$\text{TN}=72, \text{FP}=8, \text{FN}=6, \text{TP}=14$。
分别计算分类器 A 与分类器 B 的 **原始准确率（Accuracy）**、**平衡准确率（Balanced Accuracy）** 与 **Cohen's $\kappa$**（保留三位小数），说明为何单看原始准确率会选错模型，而 $\text{BalAcc}$ 与 $\kappa$ 能给出公正判决！

---

## Day 7 习题组：跨被试转导泄露排雷、系统总账与自动防泄露探针实现

### Q7.1 【二段式高阶 Code Review：揪出跨被试 LOSO 中的“转导式未来偷看（Transductive Leak）”】
一位高级工程师已经吸取了 Day 1 的教训，使用了严格的按被试留一法 `LeaveOneGroupOut` 来评测“零样本即戴即用跨被试欧氏对齐解码器”，代码如下。请问这段代码是否真正模拟了**新用户戴上头环第 1 秒钟起即可在线实时预测**的因果零样本场景？指出潜伏其中的**转导式超前偷看（Transductive Lookahead）漏洞**所在行，并写出因果在线修复代码！

```python
from sklearn.model_selection import LeaveOneGroupOut

def evaluate_zeroshot_loso(X_all, y_all, subject_ids):
    # X_all: (N_total_trials, C, T), 按时间顺序排列
    logo = LeaveOneGroupOut()
    scores = []
    for train_idx, test_idx in logo.split(X_all, y_all, groups=subject_ids):
        # 1. 对每个源被试分别做 EA 白化并训练分类器 (严格仅用 train_idx!)
        X_tr_aligned = align_per_subject(X_all[train_idx], subject_ids[train_idx])
        clf = train_riemannian_classifier(X_tr_aligned, y_all[train_idx])

        # 2. 对留出的全新测试被试做无监督 EA 白化 (完全没碰 y_all[test_idx]!)
        X_te = X_all[test_idx]                                                  # 含新被试全天 120 个试次
        covs_te = np.array([estimate_oas_cov(x) for x in X_te])
        R_te_inv_sqrt = spd_pow(np.mean(covs_te, axis=0), -0.5)                 # [重点审查此行!]
        X_te_aligned = np.einsum("ij,njt->nit", R_te_inv_sqrt, X_te)

        preds = clf.predict(X_te_aligned)
        scores.append(np.mean(preds == y_all[test_idx]))
    return np.mean(scores)
```

### Q7.2 【第一阶段毕业系统架构总账题：脑卒中闭环外骨骼端到端延迟与吞吐率核算】
你正在主导设计一套用于医院康复科的 **16 通道无线脑电驱动手部气动外骨骼系统**，全链路参数如下：
1. **无线采集端**：$f_s = 250\text{ Hz}$，每打包 $K = 5$ 个样本通过低功耗蓝牙（BLE）发送一帧，无线协议栈与空中传输延迟为 $\tau_{\text{BLE}} = 12.0\text{ ms}$；
2. **边缘计算盒 DSP 与解码端**：
   - 采用 $N_{\text{taps}} = 65$ 阶线性相位因果 FIR 带通滤波器（$8\text{–}30\text{ Hz}$）；
   - 解码器采用 `Online Causal EA + Riemannian TS + shLDA`（单次推理 P99 耗时 $\tau_{\text{compute}} = 0.65\text{ ms}$）；
   - 滑动推理步长为每收到 2 个 BLE 包（即每 $40\text{ ms}$）推理一次，并配置 **“连续 $N=4$ 次推理中至少 $M=4$ 次连续命中（即 $100\%$ 连续 4 帧驻留确认）”** 后发出机械触发指令；
3. **外骨骼气动电磁阀机械响应延迟**：$\tau_{\text{mech}} = 35.0\text{ ms}$。

请定量核算：
1. **端到端闭环物理总延迟预算**：
   - 计算 $65$ 阶对称线性相位因果 FIR 滤波器的精确群延迟 $\tau_{\text{FIR}} = \frac{N_{\text{taps}} - 1}{2 f_s}$（单位：$\text{ms}$）；
   - 计算从受试者皮层运动区 ERD 信号真正达到稳定可判别状态的那一瞬间起，经历“首包攒点耗时 + BLE 传输 + FIR 群延迟 + 连续 4 帧驻留跨度（注意首帧到第 4 帧需再等 3 个步长！）+ 计算 P99 + 电磁阀动作”，直到患者手指感受到外骨骼包裹驱动的总闭环延迟 $\tau_{\text{total}}$ 是多少毫秒？是否满足 Hebbian 神经可塑性康复要求的 $< 300\text{ ms}$ 窗口？如何进一步将滤波延迟削减 $80\text{ ms}$ 以上？
2. **同步康复模式下的实用 ITR 与统计质检**：若每次康复训练包含 $n = 40$ 个独立试次（每试次总周期 $T = 4.0\text{ s}$），某患者当日实测二分类准确率为 $80.0\%$，验证其是否通过 $\alpha = 0.01$ 精确二项显著性检验，并计算其实用 Wolpaw $\text{ITR}$（$\text{bits/min}$）。

### Q7.3 【纯 NumPy 手写自动化防泄露探针 `audit_pipeline_with_null_noise`】
作为本周求职项目火花 `BCI-Leakage-Linter` 的核心内核，请用纯 Python 标准库 + `numpy` 编写一个通用黑盒防泄露审计函数：
```python
def audit_pipeline_with_null_noise(
    user_eval_fn, n_trials: int = 80, n_channels: int = 16, n_samples: int = 500, alpha: float = 0.01
) -> dict:
```
功能要求：
1. 在函数内部固定随机种子，生成形状为 `(n_trials, n_channels, n_samples)` 的多通道空间混叠 $1/f$ 粉红噪声叠加慢增益漂移，以及严格随机平衡且与信号完全独立的二分类标签 `y_null`（互信息为 $0$）；
2. 调用待审计的黑盒评估函数 `measured_acc = user_eval_fn(X_null, y_null)`（返回 $[0, 1]$ 之间的准确率）；
3. 调用精确二项上尾公式计算 `n_trials` 独立试次在显著性水平 `alpha`（如 `0.01`）下的临界准确率 `crit_acc` 及实测对应的精确 `p_value`；
4. 若 `measured_acc >= crit_acc`，判定 `"LEAK_DETECTED"`，否则判定 `"PASS"`。同时编写一个故意带有全局特征筛选 Bug 的 `flawed_eval_fn` 与一个干净的 `clean_eval_fn`，运行验证你的探针能否 100% 一击抓获作弊函数并放行干净函数！
