# 第 8 周 · Day 7 讲义：第 8 周编程实验手册（非均匀 PD 纠偏、稳态卡尔曼极速收敛与闭环 ReFIT-KF 沙盘）及全周复盘

> **预计学习时间**：4.0 小时（代码精读与交互调参实验 2.0 小时 + 全周 21 道习题闭卷自测与订正 2.0 小时）  
> **配套可运行纯 NumPy 源码**：[week08_lab_kalman_refit_closed_loop.py](../labs/week08_lab_kalman_refit_closed_loop.py)

---

## 一、实验一键运行方式与零外部重库设计

在工作区根目录下直接执行以下命令即可运行本周全套三合一数值与闭环控制实验（仅依赖 Python 标准库与 `numpy`，固定随机种子 `202608` 保证每次运行微秒级确定性复现；若本地环境装有 `matplotlib`，脚本还将自动导出三联对比图 `week08_lab_results.png`）：

```bash
python3 Week_08_Motor_Population_Coding_Kalman_and_Manifolds/labs/week08_lab_kalman_refit_closed_loop.py
```

---

## 二、三大实验核心机制拆解与实测控制台输出深度解读

### 实验 1：非均匀偏好方向（70.3% 聚集于第一/二象限）下 PVA 系统性偏航 vs. OLE 精确纠偏

打开 [week08_lab_kalman_refit_closed_loop.py](../labs/week08_lab_kalman_refit_closed_loop.py) 第 36–182 行，我们模拟了一块覆盖局部皮层柱的 64 通道微电极阵列，其中 **45 个神经元（$70.3\%$）的真实偏好方向聚集在上半平面的 $[35^\circ, 145^\circ]$ 扇区内**，其余 19 个神经元散布在其余角度，分箱宽度 $\Delta t = 50\text{ ms}$，严格按非齐次泊松过程采样脉冲。

请对照以下**真实运行控制台输出**逐行印证 Day 1 数学定理：

```text
[Experiment 1] Non-Uniform Preferred Direction Bias (64 M1 Poisson Neurons)
  Clustered PDs in Quadrants I/II : 70.3% (45 / 64 neurons in [35, 145] deg)
  Empirical PD Gram (1/N) U^T U   : [[0.3327, +0.0603], [+0.0603, 0.6673]]  (Ideal uniform = 0.5000 * I)
  Per-Direction Trial-Averaged Angular Error (MAE | Signed Bias):
    Target   0.0 deg -> Naive PVA: MAE= 10.86 deg (bias= +9.30 deg) | OLE: MAE= 3.19 deg (bias=+1.03 deg)
    Target  45.0 deg -> Naive PVA: MAE= 17.00 deg (bias=+17.00 deg) | OLE: MAE= 4.11 deg (bias=+1.98 deg)
    Target  90.0 deg -> Naive PVA: MAE=  4.57 deg (bias= -4.57 deg) | OLE: MAE= 3.73 deg (bias=+0.06 deg)
    Target 135.0 deg -> Naive PVA: MAE= 20.60 deg (bias=-20.60 deg) | OLE: MAE= 3.32 deg (bias=-1.72 deg)
    Target 180.0 deg -> Naive PVA: MAE= 11.03 deg (bias=+10.48 deg) | OLE: MAE= 3.27 deg (bias=+1.47 deg)
    Target 225.0 deg -> Naive PVA: MAE= 16.93 deg (bias=+16.93 deg) | OLE: MAE= 3.28 deg (bias=+2.25 deg)
    Target 270.0 deg -> Naive PVA: MAE=  4.81 deg (bias= -4.81 deg) | OLE: MAE= 3.75 deg (bias=-0.48 deg)
    Target 315.0 deg -> Naive PVA: MAE= 21.90 deg (bias=-21.90 deg) | OLE: MAE= 3.18 deg (bias=-2.97 deg)
  Overall Mean Angular Error (MAE): Naive PVA = 13.46 deg (max 21.90 deg) vs. OLE = 3.48 deg (max 4.11 deg)
  Single-Bin (50 ms) Velocity R^2 : Naive PVA = 0.7555 vs. OLE = 0.8951
```

#### 【实测物理洞察】
1. **Gram 矩阵各向异性铁证**：理想均匀分布要求 $\frac{1}{N}U^\top U = \operatorname{diag}(0.5000, 0.5000)$，而实测矩阵为 $\begin{bmatrix} 0.3327 & +0.0603 \\ +0.0603 & 0.6673 \end{bmatrix}$，$y$ 轴能量是 $x$ 轴的 **$2.01$ 倍**！
2. **对角线吸引子效应**：看各方向带符号偏差（Signed Bias）的符号规律——当目标在 $45^\circ$ 时，PVA 偏差为 **$+17.00^\circ$**（被强行拉向 $+90^\circ$！）；当目标在 $135^\circ$ 时，PVA 偏差为 **$-20.60^\circ$**（同样被强行拉向 $+90^\circ$！）；当目标在 $315^\circ$ 时，偏差高达 **$-21.90^\circ$**（被拉向 $-90^\circ / 270^\circ$ 纵轴）！而在主轴 $90^\circ$ 与 $270^\circ$ 附近误差最小（仅约 $4.6^\circ$，源于非对角项 $+0.0603$）。这与我们在 Day 1 用特征分解推导的 $\arctan\left(\frac{\sigma_1 - \sigma_2}{2\sqrt{\sigma_1\sigma_2}}\right) \approx 19.5^\circ$ 理论预言严丝合缝！
3. **OLE 一举抹平系统偏差**：$L_2$-OLE 将全方向平均绝对角度误差从 **$13.46^\circ$（最大 $21.90^\circ$）** 压降至纯泊松有限样本涨落水平 **$3.48^\circ$（最大仅 $4.11^\circ$）**，单帧 $50\text{ ms}$ 速度重建 $R^2$ 从 **$0.7555$** 跃升至 **$0.8951$**！

---

### 实验 2：96 通道稳态卡尔曼增益（DARE）毫秒级收敛与 $57.7\times$ 实时流加速基准

打开源码第 189–366 行，我们构建了标准 96 通道、$50\text{ Hz}$（$\Delta t = 20\text{ ms}$）5 维增广状态空间解码器 $\mathbf{x}_t = [p_x, p_y, v_x, v_y, 1]^\top$，包含跨通道共享因子噪声相关性 $Q$。实测输出如下：

```text
[Experiment 2] Steady-State Kalman Gain (DARE) Convergence & Latency Benchmark
  Configuration                   : N = 96 channels, d = 5 state, dt = 20 ms (50 Hz)
  DARE Machine-Precision Iters    : 83 iterations (tol = 1e-13)
  Closed-Loop Filter Spectral Rad : rho((I - K_inf C)A) = 0.845174 (< 1.0 asymptotically stable)
  Data-Independence Verification  : max_t ||K_t^(seq1) - K_t^(seq2)||_F = 0.000e+00
  Relative Gain Error ||K_t - K_inf||_F / ||K_inf||_F:
    Step  1 ( 20 ms) : 1.4811e+00
    Step 10 (200 ms) : 2.1932e-02
    Step 25 (500 ms) : 1.2077e-04
  Convergence < 1e-3 Threshold    : 19 steps (380 ms < 500 ms!)
  Convergence < 1e-6 Threshold    : 40 steps (800 ms)
  Post-Transient State Discrepancy: 1.751e-08
  Real-Time Compute Latency (8,000 streaming bins):
    Online Dynamic KF (96x96 inv) : 77.43 us / step
    Steady-State KF (MatVec only) : 1.34 us / step  --> 57.7x Speedup!
```

#### 【SWE 生产工程核验结论】
1. **观测无关性比特级验证**：喂入两组发放率相差 4 倍的独立泊松序列 `y_seq_1` 与 `y_seq_2`，100 步内增益矩阵差值的最大 Frobenius 范数严格为 **`0.000e+00`**。
2. **亚半秒级指数收敛**：哪怕从相当宽泛的初始不确定度 $P_0 = \operatorname{diag}(4, 4, 25, 25, 0)$ 起步，仅用 **19 步（$380\text{ ms}$）** 增益相对误差即跌破 $0.1\%$（$10^{-3}$），第 25 步（$500\text{ ms}$）已达 **$1.21 \times 10^{-4}$**，过渡期后稳态滤波器与完整时变卡尔曼滤波器的状态轨迹差异仅 **$1.75 \times 10^{-8}$**！
3. **微秒级确定性推理**：将在线每步 `96x96` 矩阵求逆替换为预计算定常状态传播算子 $\hat{\mathbf{x}}_t = M_{\text{state}}\hat{\mathbf{x}}_{t-1} + K_\infty \mathbf{y}_t$ 后，单步耗时从 **$77.43\,\mu\text{s}$** 骤降至 **$1.34\,\mu\text{s}$（提速约 $55\text{–}60$ 倍，注：单步绝对耗时随机器瞬时负载在 $1.30\text{–}1.39\,\mu\text{s}$ 微幅浮动）**，在 $20,000\,\mu\text{s}$ 的帧周期预算中仅占 **不到万分之一** CPU 时间！

---

### 实验 3：带 $100\text{ ms}$ 视觉延迟与姿态位置混杂的闭环 8 目标中心向外 + $500\text{ ms}$ 悬停对决（Velocity-KF vs. 消融版 vs. Full ReFIT-KF）

打开源码第 373–892 行，这是全周最核心的闭环系统仿真器，精确复刻了 Gilja et al. (2012 *Nature Neuroscience*) 的任务几何（靶距 $D = 8.0\text{ cm}$，窗口直径 $W = 4.0\text{ cm}$ 即半径 $R = 2.0\text{ cm}$，强制框内连续悬停 $T_{\text{hold}} = 500\text{ ms}$，超时上限 $5.0\text{ s}$，对应 $\text{ID}_{\text{Gilja}} = 1.32\text{ bits}$）以及虚拟大脑的三大真实生理机制：
- **$100\text{ ms}$（5 帧）视觉反馈纯延迟**：虚拟用户在第 $t$ 帧只能看到 `pos_history[-1 - 5]`；
- **开环观察到闭环脑控的调谐偏移**（约 $18^\circ$ 偏好方向旋转与增益缩放）；
- **皮层姿态/位置混杂编码 $B_p \mathbf{p}_t$**：在外周 $8\text{ cm}$ 目标处产生约 $4.5\text{ cm/s}$ 未建模漂移推力。

同时，我们专门增加了一列极其珍贵的**消融实验（Ablation Study：仅启用创新一 Intention-Rotation + Hold-Zero，但不启用创新二位置条件化前馈抵消）**，实测 160 次闭环测试对比如下：

```text
[Experiment 3] Closed-Loop 8-Target Center-Out + 500 ms Hold (100 ms Visual Delay)
  Task Geometry (Gilja 2012)      : Target Dist D = 8.0 cm, Window W = 4.0 cm (R = 2.0 cm), Hold = 500 ms
  Fitts Index of Difficulty (ID)  : ID_Gilja = 1.32 bits | ID_Shannon = 1.58 bits
  Learned Velocity Persistence    : alpha_v Velocity-KF = 0.9348 vs. ReFIT-KF = 0.9368
  ReFIT Position Gain Check       : max |K_refit[0:2, :]| = 0.000e+00 (exact zero position jitter)
  Closed-Loop Head-to-Head Comparison (160 trials per decoder):
  ----------------------------------------------------------------------------------------------------
  Metric                             | Stage-1 Velocity-KF |  Intention-Rot Only |       Full ReFIT-KF
  ----------------------------------------------------------------------------------------------------
  Success Rate (%)                   |               93.8% |               98.8% |              100.0%
  Mean First-Touch Time (s)          |               0.635 |               1.055 |               0.590
  Mean Dial-In / Settle Time (s)     |               1.202 |               0.706 |               0.060
  Mean Acquire Time excl. Hold (s)   |               1.837 |               1.761 |               0.651
  Acquire Time Std Dev (s)           |               0.917 |               0.838 |               0.220
  Path Length Ratio (L / D_edge)     |               3.172 |               2.411 |               1.733
  Max Orthogonal Deviation (cm)      |               2.067 |               2.299 |               1.717
  Fitts Throughput Gilja (bits/s)    |                0.61 |                0.72 |                2.03
  Fitts Throughput Shannon (bits/s)  |                0.73 |                0.87 |                2.44
  ----------------------------------------------------------------------------------------------------
```

#### 【闭环控制深度归因剖析（与 *Nature Neuroscience* 原文现象 100% 呼应！）】
1. **为什么 Stage-1 Velocity-KF 首次触靶仅需 `0.635 s`，总获取时间却高达 `1.837 s`？**  
   完全复现了 Gilja et al. (2012) 图 1e,f 的核心发现！Velocity-KF 飞抵目标边缘很快（`0.635 s`），但一进框就遭遇“$100\text{ ms}$ 延迟冲过头 + 外周位置编码 $B_p \mathbf{g}$ 持续把光标往框外推”的双重打击，导致光标在目标框内外反复拉锯，平均白白消耗 **`1.202 s` 的拨入稳定时间（Dial-in Time，占总获取时间的 $65\%$！）**，路径长度比高达 `3.172`，且有 `6.2%` 的试次在 5 秒内都没能停稳而超时失败（成功率 `93.8%`，对比原文报告的 `95%`！）。
2. **消融实验揭示为什么“两大创新缺一不可”**：  
   如果只做创新一（`Intention-Rot Only`，旋转速度意图 + 框内标零，但仍用不含位置项的 3 维 Velocity-KF），虽然校准修正了方向偏移使成功率升至 `98.8%`、拨入时间降至 `0.706 s`，但因为框内真实脉冲含非零位置偏置 $B_p \mathbf{g}$ 而标签强行标为 $\mathbf{0}$，回归被迫压低了速度增益（首次触靶变慢至 `1.055 s`），且外周漂移仍未根除！
3. **Full ReFIT-KF（创新一 + 创新二合璧）的质变飞跃**：  
   - 验证 `max |K_refit[0:2, :]| = 0.000e+00`，确保神经脉冲散粒噪声对屏幕位置的直接跳变增益严格为零；
   - 同时新息中的 $-C_p \mathbf{p}_{\text{screen}, t}$ 精准抵消了外周姿态干扰，使 **Dial-in Time 从 `1.202 s` 断崖式暴降至 `0.060 s`（缩减整整 $20$ 倍！几乎一触靶即稳稳锁死保持满 $500\text{ ms}$！）**；
   - **总获取时间从 `1.837 s` 缩短近三倍至 `0.651 s`**，获取时间标准差从 `0.917 s` 压缩至 `0.220 s`，成功率达 **`100.0%`**，**Fitts 有效吞吐率从 `0.61 bits/s` 飙升 3.3 倍至 `2.03 bits/s`（Shannon 口径达 `2.44 bits/s`）**！

---

## 三、今日动手拓展挑战任务（强烈建议修改源码亲手验证！）

1. **拓展挑战 A（验证视觉延迟崩溃阈值）**：在 `run_exp3_closed_loop_refit` 中，将 `delay_bins = 5`（$100\text{ ms}$）依次改为 `2`（$40\text{ ms}$）、`8`（$160\text{ ms}$）与 `12`（$240\text{ ms}$），观察当闭环总延迟突破 $200\text{ ms}$ 时，即便是 Full ReFIT-KF 的 `Dial-In Time` 和路径长度比是如何因人类视觉反馈环路相位裕度丧失而开始出现振荡超调的！
2. **拓展挑战 B（验证 Center-Out vs. Center-Out-and-Back 正交解耦效应）**：在 `stage1_calib = simulate_closed_loop_session(...)` 调用中，将 `center_out_and_back=True` 改为 `False`（同时把 `n_trials_per_target` 翻倍为 `20` 保持总试次数 160 不变），重新运行观察共线性对估计矩阵 $C_p, C_v$ 及最终 `Full ReFIT-KF` 获取时间的影响！

---

## 四、第 8 周收官总复盘与下周预告

恭喜你攻克了侵入式运动脑机接口最具含金量的核心解码与闭环控制模块！现在请打开独立题册 [Week08_Daily_Exercises.md](../exercises/Week08_Daily_Exercises.md) 完成全部 21 道梯度训练题，再对照 [Week08_Reference_Solutions.md](../exercises/Week08_Reference_Solutions.md) 逐一核验推导步骤与代码实现。

下周（**第 9 周**），我们将直面临床植入式与无创 BCI 走向全天候家庭使用的头号拦路虎——**慢性记录非平稳性与神经表征漂移（Neural Drift）**：深入学习微电极微动与胶质包裹引发的跨天调谐漂移规律、基于神经流形稳定性的无监督分布对齐（ADAN / CycleGAN / 最优传输 Optimal Transport / Procrustes 流形对齐），以及无需技术员介入的隐式在线自校准解码架构！
