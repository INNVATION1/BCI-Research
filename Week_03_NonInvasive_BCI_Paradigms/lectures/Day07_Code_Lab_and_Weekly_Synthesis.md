# 第 3 周 · Day 7 讲义：第 3 周编程实验手册（JFPM/c-VEP 刺激编码、P300 棋盘格动态早停与 ErrP 马尔可夫效用）及全周复盘

> **预计学习时间**：4.0 小时（代码研读与实验运行 2 小时 + 课后题总检阅与全周知识体系复盘 2 小时）  
> **配套可运行源码**：[week03_lab_paradigms.py](../labs/week03_lab_paradigms.py)

---

## 一、实验运行方式与实测控制台完整输出

本实验脚本完全采用 **Python 3.9 标准库 + `numpy`** 从零构建（无需安装任何外部重型依赖即可 100% 复现全部解析理论与蒙特卡洛仿真结果；若本地虚拟环境装有 `matplotlib`，脚本还会自动生成三联可视化结果图 `week03_lab_results.png`）：

```bash
python3 Week_03_NonInvasive_BCI_Paradigms/labs/week03_lab_paradigms.py
```

运行后实测标准输出如下（退出码 `0`）：

```text
================================================================================
EXP 1: SSVEP 40-Target JFPM Display Coding & c-VEP 31-Bit m-Sequence Verification
================================================================================
[1A] 60 Hz Display Coding across N = 40 Targets (8.0 - 15.8 Hz, df = 0.2 Hz):
  - Naive Integer-Period Square Wave : Collapses 40 targets -> ONLY 5 unique freqs [7.5, 8.5714, 10.0, 12.0, 15.0] Hz
    Mean |df_err| = 0.549 Hz | Max |df_err| = 1.600 Hz
  - Sampled Sinusoidal JFPM          : Unique targets = 40/40 | Max |df_err| = 1.7764e-15 Hz
    Max Phase Encoding Error         : 3.3751e-14 rad
  - Aliasing Audit @ f = 11.4 Hz     : Sampled Sinusoid SFDR = 288.0 dB
    Variable-Duty Square Wave SFDR   : 9.53 dB (3rd harmonic 34.2 Hz aliases to |60 - 34.2| = 25.8 Hz!)

[1B] c-VEP 31-Bit LFSR m-Sequence (g(x) = x^5 + x^2 + 1, L = 31):
  - Sequence Balance Sum             : sum(c[n]) = +1 (+1s: 16, -1s: 15)
  - Zero-Lag Autocorrelation R[0]    : 1.000000
  - Off-Peak Autocorrelation R[tau!=0]: -0.032258 (Exact -1/31 = -0.032258, max err = 0.00e+00)
  - 15-Target Circular-Shift Bank    : Pairwise cross-correlation = -0.032258 everywhere!

================================================================================
EXP 2: 6x6 P300 Speller — RC vs. Checkerboard & Bayesian Dynamic Stopping
================================================================================
[2A] Stimulus Schedule Biophysical Bug Audit (3,000 sequences x 10 rounds, SOA = 125 ms):
  - Classic Row-Column (RC) : Back-to-back Double Flash (lag=1) = 10.03% | Refractory (lag<=2, <=250ms) = 20.36% | Orthogonal Neighbor Co-Flash = 100.00%
  - Checkerboard (CBP)      : Back-to-back Double Flash (lag=1) =  0.00% | Refractory (lag<=2, <=250ms) =  0.00% | Orthogonal Neighbor Co-Flash =   0.00% (Min lag = 4 flashes)

[2B] Online Decoding & Bayesian Dynamic Stopping (2,500 Monte-Carlo Trials, P_stop = 0.95):
  Configuration                       | Accuracy | Avg Rounds | Avg Time (s) | Wolpaw ITR (bits/min)
  ------------------------------------+----------+------------+--------------+----------------------
  1. RC Fixed (10 rounds)             |  88.88%  |   10.00    |    16.00     |      15.36
  2. Checkerboard Fixed (10 rounds)   |  98.80%  |   10.00    |    16.00     |      18.80
  3. Checkerboard + Dynamic Stopping  |  97.08%  |    5.14    |     8.71     |      33.28
  -> Summary: Dynamic Stopping cuts flash rounds by 48.6% and boosts online ITR by +116.6% over Fixed RC!

================================================================================
EXP 3: Passive ErrP Closed-Loop Auto-Correction — Markov Theory & Monte-Carlo
================================================================================
[3A] Primary BCI Accuracy P = 75.0%, N = 36 (35 chars + <BS>), T_sel = 2.50 s
     Symmetric ErrP Detector: Sensitivity (TPR) = 85.0%, Specificity (TNR) = 85.0%
     (Note: Uncorrected Wolpaw ITR claims 73.83 bits/min, ignoring 25% uncorrected typos!)
  System Mode                             | Steps/Char (Theory / MC) | Net Chars/min | Effective Utility (bits/min)
  ----------------------------------------+--------------------------+---------------+-----------------------------
  1. Manual <Backspace> Only              |   2.000  /  1.982        |     12.11     |         62.12 (Theory 61.55)
  2. Passive ErrP Auto-Undo (85%/85%)     |   1.667  /  1.655        |     14.50     |         74.40 (+19.8%)
  3. Bayesian ErrP + Top-2 Gated Sub      |     N/A  /  1.427        |     16.82     |         86.27 (+38.9%)

[3B] Regime Sweep & Break-Even Theorem Verification: Delta_drift = (1-P)*TPR - P*FPR (TPR=85%, FPR=15%):
  Primary Acc P | Manual <BS> Steps/Char | Manual Utility | ErrP Auto-Undo Steps/Char | ErrP Utility | Relative Gain
  --------------+------------------------+----------------+---------------------------+--------------+--------------
      45.0%     |        INF (Dead)      |     0.00 bpm   |           3.333           |   36.93 bpm  | RESCUED (0 -> +)
      55.0%     |         10.000         |    12.31 bpm   |           2.500           |   49.24 bpm  |   +300.0%
      65.0%     |          3.333         |    36.93 bpm   |           2.000           |   61.55 bpm  |    +66.7%
      75.0%     |          2.000         |    61.55 bpm   |           1.667           |   73.86 bpm  |    +20.0%
      85.0%     |          1.429         |    86.17 bpm   |           1.429           |   86.17 bpm  |     +0.0%
      90.0%     |          1.250         |    98.48 bpm   |           1.333           |   92.33 bpm  |     -6.2%
```

---

## 二、三大实验源码核心设计与实测现象深度解读

### 实验 1：从混叠灾难到 IEEE-754 机器精度正交编码（第 52–168 行）

1. **朴素整数周期方波的坍塌**：  
   在 $60\text{ Hz}$ 刷新率下，试图为 $8.0\text{–}15.8\text{ Hz}$ 的 40 个目标取最近整数帧周期 `round(60 / f_k)`，结果整整 40 个按键坍缩成了区区 **5 个离散频率 `[7.5, 8.5714, 10.0, 12.0, 15.0] Hz`**（最大频率误差高达 **`1.600 Hz`**，即本该是 $13.6\text{ Hz}$ 的按键实际却在闪 $12.0\text{ Hz}$ 或 $15.0\text{ Hz}$！）。
2. **可变占空比方波的奈奎斯特折叠混叠（SFDR 仅 `9.53 dB`）vs. 采样正弦 JFPM（SFDR `288.0 dB`）**：  
   观察 `[1A]` 对非整除频率 $f = 11.4\text{ Hz}$ 的频谱审计：
   - 当采用二值硬阈值方波 `np.where(np.sin(...) >= 0, 0.5, -0.5)` 时，方波固有的三次奇次谐波 $3 \times 11.4 = 34.2\text{ Hz}$ 越过了 $60\text{ Hz}$ 显示器的奈奎斯特边界（$30\text{ Hz}$），直接折叠混叠回带内的 **`|60 - 34.2| = 25.8 Hz`** 处，造成高达主峰能量 $1/9$（无杂散动态范围仅 **`9.53 dB`**）的巨型伪谱峰！如果另一个按键的二次谐波正好落在 $25.6\text{–}26.0\text{ Hz}$ 附近，两者就会发生严重的物理级谱碰撞！
   - 反观采样正弦刺激 `0.5 * (1 + np.sin(...))`：40 个目标全部精确分离，频率峰值误差仅为 **`1.7764e-15 Hz`**，解调恢复出的初相 $\phi_k = (0.35\pi k) \bmod 2\pi$ 最大误差仅为 **`3.3751e-14 rad`**，带内无杂散动态范围高达 **`288.0 dB`**（纯双精度浮点舍入极限）！
3. **31 位 LFSR $m$ 序列的代数完美性**：  
   仅用 6 行异或移位代码实现的本原多项式 $g(x) = x^5 + x^2 + 1$，输出的 31 位双极性序列含 `16` 个 `+1` 与 `15` 个 `-1`（平衡和 `+1`），零延迟自相关严格为 **`1.000000`**，其余全部 30 个非零循环移位点自相关一字不差恒等于 **`-0.032258`（精确等于 $-1/31$，偏差 `0.00e+00`）**！由此构造的 15 路两帧移位刺激库任意两目标间互相关恒定为 `-0.032258`，完美验证了扩频 c-VEP 的单序列多址解码底座。

---

### 实验 2：不改一颗放大器芯片，仅靠调度算法与贝叶斯早停将 P300 ITR 提升 `+116.6%`！（第 174–340 行）

实验 2 极其生动地向我们展示了**实验协议设计（Paradigm Engineering）**的威力：
1. **生物物理缺陷审计（`[2A]`）**：
   - 在经典 $6\times 6$ 行列拼写器（RC）的 3,000 条 10 轮随机序列中，目标字符背靠背连闪（`lag = 1`, 间隔仅 $125\text{ ms}$）的比例高达 **`10.03%`**，落在 $\le 250\text{ ms}$ 注意瞬脱不应期（`lag <= 2`）内的靶闪烁高达 **`20.36%`**（每 5 次有效靶闪烁就有 1 次被注意瞬脱削弱！），且 **`100.00%`** 的靶闪烁都伴随着上下左右紧邻格的同步亮起！
   - 切换为我们基于黑白棋盘奇偶拆分 + 平衡三进制分块码构造的 $6\times 6$ **Checkerboard 调度器**后（同样每轮 12 次闪烁、每次点亮 6 格），`lag = 1` 双闪率、$\le 250\text{ ms}$ 不应期碰撞率以及四连通正交邻居共闪率**全部归零为 `0.00%`**（实测最小靶间隔严格锁定为 **`4 flashes = 500 ms`**）！
2. **闭环解码三级跳（`[2B]`）**：
   - **第一跳（RC Fixed $\rightarrow$ CBP Fixed）**：同样固定闪满 10 轮（耗时 `16.00 s`），仅消除双闪衰减与邻近虚警泄漏，2,500 次蒙特卡洛试次的字符准确率就从 **`88.88%`** 跃升至 **`98.80%`**，ITR 从 `15.36` 升至 `18.80 bits/min`。
   - **第二跳（CBP Fixed $\rightarrow$ CBP + Bayesian Dynamic Stopping）**：在对数域实时递推更新 36 格后验概率（使用 `m_max = np.max(log_post)` 的 `log-sum-exp` 技巧彻底杜绝浮点下溢），一旦最高后验概率突破 $P_{\text{stop}} = 0.95$ 立即停闪输出——平均所需闪烁轮数从 `10.00` 轮骤降至 **`5.14` 轮**（砍掉 **`48.6%`** 的无效等待时间，单字符平均耗时从 `16.00 s` 压缩至 **`8.71 s`**），在保持 **`97.08%`** 高准确率的同时，在线 Wolpaw ITR 暴涨至 **`33.28 bits/min`**（相比传统固定轮数 RC 整整提升 **`+116.6%`**）！

---

### 实验 3：生灭马尔可夫链精确命中 50,000 字蒙特卡洛仿真与“盈亏平衡转折点”（第 346–515 行）

实验 3 是你未来面试系统/算法架构岗时谈论“离线指标 vs. 真实用户体验差距”的绝佳素材：
1. **揭穿未修正 Wolpaw ITR 的假象**：  
   在 $P = 75.0\%, N = 36, T_{\text{sel}} = 2.50\text{ s}$ 时，如果不考虑错字修改，套用原始 Wolpaw 公式算出的“纸面 ITR”高达 **`73.83 bits/min`**；但现实中每打 4 个字就有 1 个错别字，用户用 `<Backspace>` 手动退格把错字删干净后（平均每字消耗理论 `2.000` 步 / 蒙特卡洛实测 `1.982` 步），真正的无错净实用信息率（Utility）只有 **`62.12 bits/min`**（净产出 `12.11` 字/分）！
2. **被动式 ErrP 三种境界的定量验证**：
   - 接入对称工作点（$\text{TPR}=85\%, \text{TNR}=85\%$）的被动式 ErrP 自动撤回后，每字步数降至 `1.655` 步（理论精确值 $1/0.60 = 1.667$），净实用率回升至 **`74.40 bits/min`（`+19.8%`）**。
   - 进一步升级为高特异度工作点（$\text{TPR}=85\%, \text{TNR}=92\%$）配合**置信度门控亚军候选字直接替补（Bayesian ErrP + Top-2 Gated Substitution）**后，许多原本需要重打的试次被当场纠偏命中，每字步数进一步压低至 **`1.427` 步**，净实用率跃升至 **`86.27 bits/min`（较手动退格暴涨 `+38.9%`）**！
3. **铁证如山的盈亏平衡扫描（`[3B]`）**：  
   请紧盯 `[3B]` 表格最后三行与第一行，完美印证了我们在 Day 4 推导的漂移差恒等式 $\Delta\mu = (1-P)\,\text{TPR} - P\,\text{FPR}$：
   - 当 $P = 45.0\% < 50\%$ 时，手动退格陷入死循环（`INF (Dead)`, `0.00 bpm`），而被动式 ErrP 力挽狂澜将其救活至 **`36.93 bpm`**！
   - 当 $P = 85.0\%$ 时，$\frac{P}{1-P} = \frac{85}{15} = \frac{\text{TPR}}{\text{FPR}}$，手动退格与 ErrP 自动撤回严格打平在 **`86.17 bpm`（`+0.0%`）**！
   - 当 $P = 90.0\%$ 时，未调阈值的 $15\%$ 虚警率开始反噬系统，净效用从 `98.48 bpm` 倒退至 **`92.33 bpm`（`-6.2%`）**！

---

## 三、动手拓展改造任务（建议今日实验课亲手编码验证）

1. **拓展挑战 A（$120\text{ Hz}$ 高刷电竞屏对可变占空比方波的救赎）**：在 `run_experiment_1()` 中把显示器刷新率 `f_refresh` 从 `60.0` 改为 `120.0` 乃至 `240.0` Hz，重新运行观察 $f = 11.4\text{ Hz}$ 处可变占空比方波的 SFDR 从 `9.53 dB` 提升到了多少分贝？为什么高刷新率能减轻方波混叠？
2. **拓展挑战 B（注入语言模型 N-Gram 非均匀先验加速动态早停）**：在 `simulate_p300_speller_trials()` 中，将均匀先验 `log_post = np.full(36, -math.log(36.0))` 替换为模拟英文双字母上下文预测先验（例如真实目标字符以 $50\%$ 概率拥有先验 $P_0(c^*) = 0.25$，其余字符均分剩余概率），观察 `Checkerboard + Dynamic Stopping` 的平均闪烁轮数从 `5.14` 轮进一步下降到了多少轮！

---

## 四、第 3 周收官总结与下周预告

恭喜你圆满拿下第 3 周！至此，你不仅彻底吃透了 **MI、SSVEP/c-VEP、P300、Hybrid/ErrP** 四大主流非侵入式范式的神经解剖源、显示帧级刺激数学编码、触发同步物理约束与公开基准评测规范，更建立起了“用信息论、编码论与马尔可夫随机过程统一量化人机交互系统”的硬核工程思维。

现在，请打开独立题册 [Week03_Daily_Exercises.md](../exercises/Week03_Daily_Exercises.md) 完成全周综合测验，随后对照 [Week03_Reference_Solutions.md](../exercises/Week03_Reference_Solutions.md) 逐题核对。

**下周（第 4 周）预告**：我们将全面攻入 **经典脑机接口空间滤波与统计机器学习算法核心腹地**——手推瑞利商与广义特征值分解求解 **CSP / FBCSP**、针对 ERP/ErrP 最大化诱发信噪比的 **xDAWN** 空间滤波器、小样本高维协方差 **Ledoit-Wolf 收缩正则化 LDA（Shrinkage rLDA）**，以及统治现代 EEG 解码竞赛的 **对称正定矩阵黎曼几何（Riemannian Geometry MDM & Tangent Space）**！
