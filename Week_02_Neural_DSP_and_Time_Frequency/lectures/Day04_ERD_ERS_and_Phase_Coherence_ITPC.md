# 第 2 周 · Day 4 讲义：事件相关去同步/同步（ERD/ERS）定量管线与试次间相位一致性（ITPC）

> **预计学习时间**：2.0 小时（讲义精读 90 分钟 + 当日课后题 30 分钟）  
> **前置基础**：Day 3 复 Morlet 小波与 Hilbert 解析信号、概率论对数正态分布/伽马分布偏度、复数单位相量矢量和  
> **核心学术参考**：Pfurtscheller & Lopes da Silva (1999), *Clinical Neurophysiology* (ERD/ERS 奠基圣经，本周精读 Paper 02); Tallon-Baudry et al. (1996); Makeig et al. (2004) (ERSP & ITC); Grandchamp & Delorme (2011), *Frontiers in Psychology* (Single-trial baseline bias).

---

## 一、大脑面对同一事件的“双声部响应”：锁相诱发（Evoked）vs. 非锁相诱导（Induced）

当屏幕在 $t = 0$ 时刻亮起一个向右箭头，提示受试者想象右手抓握时，大脑皮层实际上同时发生了**两类物理机制截然不同的电生理响应**（Pfurtscheller & Lopes da Silva, 1999）：

1. **锁时且锁相（Time-Locked AND Phase-Locked）—— 诱发响应（Evoked Activity / ERP & ERF）**：  
   外周视网膜—外侧膝状体—初级视觉皮层传导束收到光刺激阶跃输入后，按相对固定的解剖传导延迟（如 $100\text{ ms}$ P1 波、$170\text{ ms}$ N170 波、$300\text{ ms}$ P300 波）直接触发突触后电位，或者对正在运行的皮层节律实施硬性的**相位重置（Phase Resetting）**。因此，在第 $1$ 个试次到第 $K$ 个试次的同一时刻 $t_0$，波形极性高度一致（全为波峰或全为波谷）。
2. **锁时但非锁相（Time-Locked BUT Non-Phase-Locked）—— 诱导振荡（Induced Activity / ERD & ERS）**：  
   在指令出现前，感觉运动皮层（`C3/C4`）与丘脑网状核回路正处于静息态“空转待机（Idling State）”，维持着约 $10\text{ Hz}$ 的宏观同步 $\mu$ 节律振荡。由于提示音可能在用户自身背景 $\mu$ 波的任意相位时刻到来，**第 $k$ 个试次在 $t=0$ 时刻的初始相位 $\phi_k \sim \mathcal{U}[0, 2\pi)$ 完全随机**！当受试者在 $t \in [0.5, 2.5]\text{ s}$ 投入运动想象时，大量皮层神经元集群从大锅饭式的宏观同步待机中解耦出来，分头并行编码具体的肌肉运动参数——导致头皮宏观相干叠加电压骤降，表现为 **事件相关去同步（Event-Related Desynchronization, ERD，功率下降）**；而在运动停止后的 $0.5\text{–}1.0\text{ s}$ 内，网络重新进入抑制性复位，爆发 $18\text{–}25\text{ Hz}$ 的 **事件相关同步（Event-Related Synchronization, ERS，又称 Beta Rebound 功率反跳）**。

### 致命新手灾难：“先跨试次平均，后求功率”为什么会毁灭 98% 的运动想象信号？

设第 $k$ 个试次（$k = 1, \dots, K$）在目标频带内的窄带信号为：

$$x_k(t) = s_{\text{evoked}}(t) + A_{\text{induced}}(t) \cos\big(2\pi f_0 t + \phi_k\big), \quad \phi_k \stackrel{\text{i.i.d.}}{\sim} \mathcal{U}[0, 2\pi)$$

让我们严格对比两种计算顺序的数学期望：
- **错误顺序（先对波形求试次平均得到 ERP $\bar{x}(t) = \frac{1}{K}\sum_{k=1}^K x_k(t)$，再对 $\bar{x}(t)$ 求功率）**：  
  由于 $\mathbb{E}[\cos(2\pi f_0 t + \phi_k)] = \frac{1}{2\pi}\int_0^{2\pi}\cos(2\pi f_0 t + \phi)d\phi = \mathbf{0}$，非锁相诱导分量的均值为零，其残余振幅按随机游走以 $O(1/\sqrt{K})$ 坍缩，残余功率按 **$1/K$** 归零！  
  $$\text{Power}\Big(\frac{1}{K}\sum_{k=1}^K x_k(t)\Big) \xrightarrow{K \to \infty} |s_{\text{evoked}}(t)|^2 + \mathbf{0} \quad \text{（仅剩 Evoked Power，Induced ERD/ERS 彻底清零！）}$$
  在 Day 7 实验 3B（$K = 40$ 个试次）中，真实单试次 $10\text{ Hz}$ 基线功率高达 **$25.15\,\mu\text{V}^2$**，运动想象期降至 **$4.52\,\mu\text{V}^2$**；而如果误用“先平均后算谱”，基线功率直接被相位抵消砍到只剩噪声底 **$1.52\,\mu\text{V}^2$**，运动后的 $20\text{ Hz}$ Beta ERS（真实功率 $23.89\,\mu\text{V}^2$）更是被压扁到 **$0.26\,\mu\text{V}^2$**，信号全军覆没！
- **正确顺序（先对每个单试次求平方/小波模平方，再跨试次求平均 —— Total Power）**：
  $$\bar{P}_{\text{total}}(t, f) = \frac{1}{K} \sum_{k=1}^{K} |W_k(t, f)|^2 = P_{\text{evoked}}(t, f) + P_{\text{induced}}(t, f)$$
  如果研究者希望提取**纯粹的非锁相诱导功率（Pure Induced Power）**，剔除刺激瞬间视觉/听觉 ERP 宽带频谱飞溅（Broadband Splash）对低频 ERD 的混杂，标准两步法是：**先算出跨试次平均波形 $\text{ERP}(t) = \frac{1}{K}\sum_{k=1}^K x_k(t)$，从每个单试次中减去该锁相均值 $x_k^{\text{ind}}(t) = x_k(t) - \text{ERP}(t)$，然后再对每个残差试次求时频功率并平均**！

```mermaid
flowchart TD
    EP["K 个单试次脑电张量 X (K x T)"] -->|"路线 A: 先跨试次求时域均值"| ERP["平均波形 ERP(t) = (1/K) sum X_k"]
    ERP -->|"求小波模平方 |W|^2"| EVK["纯锁相诱发功率 P_evoked(t, f)\n(非锁相 ERD/ERS 抵消消失!)"]
    EP -->|"路线 B (标准 ERD/ERS): 先逐试次求小波复系数 W_k"| WK["单试次复时频张量 W_k(t, f) = M_k exp(j phi_k)"]
    WK -->|"取模平方 |W_k|^2 后跨试次求均值"| TOT["总时频功率 P_total(t, f)\n= P_evoked + P_induced"]
    WK -->|"抹去幅值仅留单位相量 exp(j phi_k) 求模"| ITPC["试次间相位一致性 ITPC(t, f) in [0, 1]\n(精准诊断锁相重置 vs 纯功率调制!)"]
```

---

## 二、ERD / ERS 标准计算管线与基线归一化的统计偏度陷阱

### 1. Pfurtscheller (1999) 经典四步法 vs. 现代时频 ERSP
在 Pfurtscheller & Lopes da Silva (1999) 的奠基论文中，经典时域频带 ERD/ERS 计算共分四步：
1. 对所有试次做目标窄带带通滤波（如 $\mu$ 频带 $8\text{–}12\text{ Hz}$）；
2. 逐采样点对振幅求平方 $x_k^2[n]$（将双极性振荡转为非负瞬时功率）；
3. 跨全部 $K$ 个试次对应采样点求算术平均 $P[n] = \frac{1}{K}\sum_{k=1}^K x_k^2[n]$（并可选时间相邻样本移动平均平滑）；
4. 选定刺激前平静参考期（Reference / Baseline Interval $[t_{b1}, t_{b2}]$，如 $[-1.0, -0.2]\text{ s}$，注意**基线右端点要与 $t=0$ 留出 $100\text{–}200\text{ ms}$ 安全距离**，防止小波/零相位滤波将刺激后的强响应反向泄露进基线窗污染分母 $B$！），计算平均基线功率 $B = \frac{1}{N_b}\sum_{n \in \text{Baseline}} P[n]$ 并执行相对归一化。

在现代 `MNE-Python` 与 `EEGLAB` 中，第 1–2 步通常升级为 Day 3 的复 Morlet 小波模平方 $|W_k(t, f)|^2$，从而一次性生成全频段二维**事件相关谱扰动图（Event-Related Spectral Perturbation, ERSP）**。

### 2. 为什么要把百分比 ERD% 换成对数分贝（dB）？（机器学习特征工程必考！）

文献中最常见的两种基线归一化公式如下：

1. **经典百分比变化率（Percentage Change, Pfurtscheller 1999）**：
   $$\text{ERD/ERS}_{\%}(t, f) = \frac{P(t, f) - B(f)}{B(f)} \times 100\%$$
   （约定：以 Pfurtscheller 现代通用符号，负值如 $-65\%$ 代表功率下降即 ERD，正值如 $+180\%$ 代表功率上升即 ERS；注：早期部分 1970–1990 年代奥地利学派老论文曾定义 $(B - P)/B$ 把 ERD 画在上方正轴，读老图时务必看清纵轴正负号标注！）
2. **分贝对数比（Decibel Normalization，现代统计检验与线性分类器首选！）**：
   $$\text{ERD/ERS}_{\text{dB}}(t, f) = 10 \log_{10} \left( \frac{P(t, f)}{B(f)} \right) = 10\log_{10} P(t, f) - 10\log_{10} B(f)$$

**深刻数学追问：为什么把单试次频带能量送进线性判别分析（LDA）、SVM、t 检验或方差分析（ANOVA）之前，必须使用对数/分贝（$\log P$ 或 $\text{dB}$），而绝不能直接用线性比值 $\frac{P - B}{B}$？**

1. **定义域严重非对称引发极端正偏态（Positive Skewness）**：
   - 功率恒非负（$P > 0, B > 0$）。在百分比尺度上，功率哪怕完全消失归零，**下界也被死死封锁在 $-100\%$**（功率跌为 $1/4$ 是 $-75\%$，跌为 $1/10$ 是 $-90\%$）；但当功率上升时，**上界却是正无穷 $+\infty\%$**（功率涨 $4$ 倍是 $+300\%$，涨 $10$ 倍是 $+900\%$）！
   - 更糟的是，单试次窄带脑电能量服从卡方/伽马分布族，当某一个试次基线 $B_k$ 恰好处于波动低谷（接近 0 的小数分母）时，$P_k / B_k$ 会瞬间爆炸出巨大的正离群值（Outlier），把跨试次算术均值强行拉向正值（正向统计偏差，Grandchamp & Delorme, 2011）！
2. **对数变换的完美对称化与高斯化**：
   - 在分贝尺度上，功率涨 $4$ 倍是 **$+6.02\text{ dB}$**，跌为 $1/4$ 则是严格镜像对称的 **$-6.02\text{ dB}$**！定义域恢复为 $(-\infty, +\infty)$。
   - 乘性尺度波动经 $\log$ 映射转为加性噪声，伽马/卡方随机变量的对数近似服从对称的正态分布！在我们的 Day 7 实验 3D（2000 个伽马分布试次实测）中，线性百分比分布的样本偏度高达恐怖的 **`+8.543`（极端右偏长尾）**，而分贝转换后的偏度瞬间归零至 **`-0.048`（完美对称高斯态）**！这也是第 4 周共空间模式（CSP）特征提取的最后一步永远要取 `np.log(np.var(...))` 的根本统计学原因！

---

## 三、试次间相位一致性（ITPC / ITC / PLF）数学机制与样本量偏差修正

既然总功率 $\bar{P}_{\text{total}}(t, f)$ 在 $t = 0.25\text{ s}$ 的 $6\text{ Hz}$ 处激增了 $+15\text{ dB}$，我们如何用数学指标定量证明这究竟是一次“相位锁定的诱发响应”，还是一次“相位随机的诱导爆发”？

答案是 **试次间相位一致性（Inter-Trial Phase Coherence, ITPC；在 EEGLAB 中称 Inter-Trial Coherence, ITC；在 MEG 文献中也称 Phase-Locking Factor, PLF，Tallon-Baudry et al., 1996）**。

### 1. 单位圆相量矢量平均公式
从第 $k$ 个试次的复小波系数 $W_k(t, f) = |W_k(t, f)| e^{j\phi_k(t, f)}$ 中**彻底剥离幅值大小影响**，将其投影到复平面单位圆上成为模长为 $1$ 的纯相位指针 $e^{j\phi_k(t, f)} = \frac{W_k(t, f)}{|W_k(t, f)|}$，然后求 $K$ 个单位指针矢量和的平均模长：

$$\text{ITPC}(t, f) = \left| \frac{1}{K} \sum_{k=1}^{K} e^{j \phi_k(t, f)} \right| = \sqrt{ \left(\frac{1}{K}\sum_{k=1}^K \cos\phi_k\right)^2 + \left(\frac{1}{K}\sum_{k=1}^K \sin\phi_k\right)^2 } \;\in\; [0, 1]$$

- **极端情况 1（完全锁相，$\phi_1 = \phi_2 = \dots = \phi_K$）**：$K$ 根单位箭头指向完全相同的方向，首尾相连总长度为 $K$，除以 $K$ 后 $\text{ITPC} = \mathbf{1.0}$。
- **极端情况 2（完全随机非锁相，$\phi_k \sim \mathcal{U}[0, 2\pi)$）**：$K$ 根单位箭头在单位圆上四面八方乱指，矢量和围绕原点随机抵消，当 $K \to \infty$ 时 $\text{ITPC} \to \mathbf{0.0}$。

### 2. 审稿人必抓的统计陷阱：小样本下 ITPC 的正向随机底噪偏差（Sample-Size Bias）！

> **面试与科研高危大坑**：假设实验条件 A（罕见靶刺激 Oddball）只有 **$K_A = 15$ 个试次**，而条件 B（常见标准刺激 Standard）有 **$K_B = 150$ 个试次**。即便两个条件的大脑相位都**完全均匀随机（真实总体锁相度全为 0）**，你直接代入上式算出的经验 $\text{ITPC}_A$ 也会显著大于 $\text{ITPC}_B$！

**严格瑞利分布（Rayleigh Distribution）推导**：  
当 $\phi_k \stackrel{\text{i.i.d.}}{\sim} \mathcal{U}[0, 2\pi)$ 时，$\mathbb{E}[\cos\phi_k] = 0$，$\text{Var}(\cos\phi_k) = \frac{1}{2}$。由中心极限定理，平均实部 $\bar{C} = \frac{1}{K}\sum\cos\phi_k \approx \mathcal{N}\left(0, \frac{1}{2K}\right)$，平均虚部 $\bar{S} \approx \mathcal{N}\left(0, \frac{1}{2K}\right)$。模长 $R = \text{ITPC} = \sqrt{\bar{C}^2 + \bar{S}^2}$ 服从尺度参数为 $\sigma = \frac{1}{\sqrt{2K}}$ 的**瑞利分布**！
- **纯随机零假设下的期望均值（Chance Level）**：
  $$\mathbb{E}\big[\text{ITPC}_{\text{random}}\big] = \sigma\sqrt{\frac{\pi}{2}} = \sqrt{\frac{\pi}{4K}} \approx \frac{0.886}{\sqrt{K}}$$
  看！当 $K_A = 15$ 时，哪怕纯白噪声也能算出 $\mathbb{E}[\text{ITPC}] \approx \mathbf{0.229}$；而当 $K_B = 150$ 时，随机底噪只有 $\mathbf{0.072}$！直接拿未经校正的 ITPC 在试次数不等的两组间做 t 检验，百分百会产生假阳性乌龙！
- **瑞利检验临界值（Rayleigh Z-test）与无偏指标 $\text{ITPC}^2$ 修正**：  
  在显著性水平 $\alpha$（如 $\alpha = 0.01$）下，由于 $2 K \cdot \text{ITPC}^2 \stackrel{H_0}{\sim} \chi^2(2) = \text{Exp}(1/2)$，精确满足 $P(\text{ITPC} > R_{\text{crit}}) = e^{-K R_{\text{crit}}^2} = \alpha$，从而单点显著性阈值为：
  $$R_{\text{crit}}(\alpha) = \sqrt{ -\frac{\ln \alpha}{K} }$$
  若需对比不同试次数条件，必须要么**随机子采样对齐试次数（Trial Subsampling）**，要么改用无偏成对相位一致性指标 **Pairwise Phase Consistency（PPC, Vinck et al., 2010）**：
  $$\text{PPC} = \frac{K \cdot \text{ITPC}^2 - 1}{K - 1} = \frac{2}{K(K-1)} \sum_{i=1}^{K-1}\sum_{j=i+1}^K \cos(\phi_i - \phi_j), \qquad \mathbb{E}[\text{PPC}_{\text{random}}] \equiv 0 \text{（与 } K \text{ 严格无关！）}$$

> 💡 **求职项目灵感火花（Portfolio Spark）**：在开发脑卒中神经康复评估上位机（对标博睿康 Neuracle 康复线、念通智能等医疗康复企业）时，做一个 **「Motor-Recovery ERD/ERS 双侧对称性动态雷达图（Contralateral Lateralization Tracker）」**——同步追踪患者患侧与健侧感觉运动皮层（`C3` vs. `C4`）在尝试抓握时的 $\mu/\beta$ 分贝去同步深度、运动结束后的 $\beta$ 反跳强度以及早期感觉提示区的 ITPC 警觉度，自动计算偏侧化指数 $\text{LI} = \frac{\text{ERD}_{C3} - \text{ERD}_{C4}}{|\text{ERD}_{C3}| + |\text{ERD}_{C4}|}$ 随康复周数的恢复轨迹，医生一眼就能看懂皮层重塑进度！

---

## 四、Day 4 核心小结与课后练习指引

- **今日核心公式与结论**：
  1. 锁相 **Evoked** 活动在“先平均后求功率”中保留，而非锁相 **Induced** 振荡（如 MI 的 $\mu$-ERD 与 $\beta$-ERS）必须“**先单试次求时频功率，再跨试次平均**”，否则因随机相位抵消损失近 $100\%$ 能量。
  2. 线性百分比 $\frac{P-B}{B}\times 100\%$ 下有界（$-100\%$）而上无界（$+\infty$），呈强烈右偏态分布；机器学习特征与参数检验应统一采用对数分贝 $10\log_{10}(P/B)$。
  3. $\text{ITPC} \in [0, 1]$ 度量跨试次相位锁定强度，随机水平均值按 $\sqrt{\frac{\pi}{4K}}$ 随试次数 $K$ 变化；试次数不均衡对比须用子采样或无偏统计量 $\text{PPC} = \frac{K\cdot\text{ITPC}^2 - 1}{K - 1}$。

- **今日课后任务**（请前往 [Week02_Daily_Exercises.md](../exercises/Week02_Daily_Exercises.md) 完成 **Day 4 习题组 Q4.1 – Q4.3**）：
  - **Q4.1**：基线窗口受前向涂抹污染定量推演——证明若小波半宽泄露进基线窗把基线 $B$ 抬高了 $50\%$，原本无变化的持续节律在刺激后会被误判出多深的虚假 ERD！
  - **Q4.2**：严格推导无偏估计量 $\text{PPC} = \frac{K \cdot \text{ITPC}^2 - 1}{K - 1}$ 的恒等展开式，并证明在独立随机相位下 $\mathbb{E}[\text{PPC}] = 0$。
  - **Q4.3**：剖析一个真实的审稿翻转案例——当刺激瞬间出现高幅值尖锐视觉 ERP 时，为何它在时频图 $4\text{–}15\text{ Hz}$ 会同时显示“强功率升高 + 高 ITPC”，该如何剥离它以观察背后真实的早期 $\alpha$ ERD？
