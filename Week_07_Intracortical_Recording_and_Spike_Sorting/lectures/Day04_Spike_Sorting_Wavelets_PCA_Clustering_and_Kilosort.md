# 第 7 周 · Day 4 讲义：脉冲分选（Spike Sorting）全栈解析——亚采样对齐、Haar 小波多模态优选、超顺磁聚类与 Kilosort 时空反卷积

> **预计学习时间**：2.5 小时  
> **前置基础**：线性代数（SVD/PCA 特征分解、马氏距离）、第 1 周 Day 3（绝对不应期）、离散小波变换基础  
> **核心学术参考**：Quian Quiroga, Nadasdy, & Ben-Shaul (2004, `wave_clus`), *Neural Computation*, 16(8), 1661–1687;Lewicki (1998), *Network: Comput. Neural Syst.*, 9(4), R53–R78; Hill, Mehta, & Kleinfeld (2011), *J. Neurosci.*, 31(24), 8699–8705; Pachitariu et al. (2016, Kilosort), *NeurIPS*, 29, 4455–4463; Pachitariu et al. (2024, Kilosort4), *Nature Methods*, 21, 914–921.

---

## 一、为什么需要脉冲分选？经典四阶段流水线全景

回顾 Day 1：一根微电极尖端周围半径 $140\,\mu\text{m}$ 的球体积（约 $0.0115\text{ mm}^3$）内聚集着 **$300\text{–}450$ 颗皮层神经元**。其中位于 $r < 50\text{–}70\,\mu\text{m}$ 内的 $2\text{–}6$ 颗活跃神经元，各自因距离远近、胞体树突几何形态（宽脉冲锥体细胞 vs. 窄脉冲中间神经元）以及相对于触点的空间方位角不同，在电极上投射出**各自独特且在短时间内高度刻板（Stereotyped）的胞外动作电位波形**。

**脉冲分选（Spike Sorting）**的核心任务，就是像鸡尾酒会盲源分离一样，将混合在同一通道（或多通道探针）里的无标签脉冲片段按神经元身份归类，还原出每颗独立单神经元（Single Unit）的精确放电时间戳序列 $\{t_i^{(k)}\}$。经典单通道/微丝束脉冲分选遵循严格的**四阶段流水线**：

```mermaid
flowchart LR
    S1["阶段 1：阈值检测与死区截取\n提取 L=64 点波形窗 (~2.1 ms)\n施加 ~0.6 ms 死区防重复触发"] --> S2["阶段 2：亚采样峰值精细对齐\n样条升采样或 3 点抛物线插值\n消除 33.3 μs 采样相位抖动假簇！"]
    S2 --> S3["阶段 3：低维判别特征提取\nPCA (最大方差投影)\nvs. Haar 小波 + KS 多模态检验"]
    S3 --> S4["阶段 4：无监督聚类与质检\nGMM / 超顺磁聚类 (SPC)\nISI 不应期违例 (<1.5 ms) 审计"]
```

---

## 二、阶段 1 & 2：为什么不做“亚采样峰值对齐”，一颗神经元会分裂成两个假聚类？

在跨过阈值 $-4\hat{\sigma}_n$ 后，我们在局部极小值前后截取固定长度 $L = 64$ 个采样点（在 $30\text{ kHz}$ 下对应 $2.13\text{ ms}$，通常取峰值前 $20$ 点、峰值后 $44$ 点），并设置约 $\tau_{\text{dead}} = 0.6\text{ ms}$（$18$ 个点）的硬件/软件**死区锁闭期（Dead-Time / Censored Period）**，防止同一个波形的复极化振荡再次触发阈值。

紧接着是一个极易被外行忽略、却决定分选成败的关键步骤——**亚采样峰值对齐（Sub-Sample Peak Alignment）**！

### 1. $30\text{ kHz}$ 离散采样抖动（Sampling Jitter）伪造双聚类的定量证明

许多软件工程师疑惑：“$30\text{ kHz}$ 采样率已经很高了，直接把离散数组里的最小点 `argmin(snippet)` 对齐到第 $20$ 号下标不就行了吗？”
**绝对不行！** 因为大脑神经元点火的连续物理时刻 $t_0 \in \mathbb{R}$ 与采集卡晶振时钟（采样间隔 $T_s = \frac{1}{30\text{ kHz}} = \mathbf{33.33\,\mu\text{s}}$）完全异步！这意味着真实波谷时刻 $t_0$ 相对于最近的整数采样点 $n_0 T_s$ 存在服从均匀分布的**亚采样相位偏移 $\Delta t \sim \mathcal{U}\left[-16.67\,\mu\text{s}, +16.67\,\mu\text{s}\right]$**：

1. **波谷幅值截断误差**：设一颗尖锐中间神经元的负谷附近曲率近似为 $s(t) \approx -V_0 + \frac{1}{2}\alpha (t - t_0)^2$（例如 $V_0 = 200\,\mu\text{V}$，曲率使 $\pm 50\,\mu\text{s}$ 处回升 $80\,\mu\text{V}$，即 $\alpha = 64,000\,\mu\text{V/ms}^2$）。当真实峰值恰好落在两个采样点正中间（$|\Delta t| = 16.67\,\mu\text{s}$）时，采到的最小离散点只剩 $-200 + 0.5 \times 64000 \times 0.01667^2 \approx \mathbf{-191.1\,\mu\text{V}}$（凭空丢掉近 $9\,\mu\text{V}$ 峰值！）。
2. **陡峭上升/下降支的巨大电压抖动与 PCA 马蹄形分裂**：在脉冲最陡峭的上升/下降腰部，电压变化斜率 $|ds/dt|$ 高达 **$800 \sim 1,200\,\mu\text{V/ms}$**！区区 $\pm 16.67\,\mu\text{s}$ 的采样时钟错位，就会在同一列特征维度上制造出：
   $$\Delta V_{\text{jitter}} = \left|\frac{ds}{dt}\right| \cdot \Delta t \approx 1000\,\mu\text{V/ms} \times (\pm 0.0167\text{ ms}) = \mathbf{\pm 16.7\,\mu\text{V}\text{（全幅摆动达 } 33.4\,\mu\text{V}\text{！）}}$$
   这比底噪标准差还要大两倍！更致命的是，当你在第 $n_0$ 点与第 $n_0+1$ 点之间切换整数最小值下标 `argmin` 时，相位偏移在边界 $\pm T_s/2$ 处发生非连续折叠，导致**同一颗真实神经元在第一、第二主成分（PC1–PC2）平面上被拉扯成一条弯曲的新月弧甚至两端密集的哑铃状双峰分布**，聚类算法当场把它误判成两颗不同的神经元！

### 2. 工业界两种标准亚采样对齐算法
- **离线高精度方案（Quiroga `wave_clus` 标准做法）**：利用三次样条插值（Cubic Spline）将 $64$ 点脉冲片段**升采样 $4\times \sim 8\times$（等效 $120\text{–}240\text{ kHz}$，步长缩至 $4.2\,\mu\text{s}$）**，在高分辨率网格上找到精确极小值位置居中后，再抽取回 $64$ 点。
- **在线实时 $O(1)$ 闭式方案（三点抛物线插值 + 分数延迟重采样）**：设离散极小值下标为 $0$，其左右紧邻采样值为 $y_{-1}, y_0, y_{+1}$（满足 $y_0 \le y_{-1}$ 且 $y_0 \le y_{+1}$）。令二次曲线 $p(\delta) = c_2 \delta^2 + c_1 \delta + c_0$ 精确穿过 $(-1, y_{-1}), (0, y_0), (+1, y_{+1})$，求导令 $p'(\delta^*) = 0$ 立得亚采样真实极值偏移量 $\delta^* \in [-0.5, +0.5]$（单位：采样间隔 $T_s$）：
  $$\delta^* = \frac{y_{-1} - y_{+1}}{2\left(y_{-1} - 2y_0 + y_{+1}\right)}, \qquad y_{\min}^* = y_0 - \frac{\left(y_{-1} - y_{+1}\right)^2}{8\left(y_{-1} - 2y_0 + y_{+1}\right)}$$
  随后使用三次 Hermite 或 Lagrange 分数延迟滤波器将整条 $64$ 点波形精确平移 $-\delta^*$ 个样本，抖动方差立降一个数量级以上！

---

## 三、阶段 3：特征提取——为什么“最大方差（PCA）”不等于“最佳可分性”？Haar 小波 + KS 多模态优选

对齐后的每个脉冲是一个 $L = 64$ 维向量 $\mathbf{s}_i \in \mathbb{R}^{64}$。直接在 64 维空间做聚类会遭遇“维度灾难（Curse of Dimensionality）”，因为其中超过 45 个维度主要承载各向同性背景噪声。我们必须将其压缩到 $D \approx 3 \sim 10$ 维核心特征子空间。

### 1. 传统主成分分析（PCA）的致命盲区：最大方差 $\neq$ 最强类别可分性！

PCA 求解样本协方差矩阵 $\mathbf{\Sigma} = \frac{1}{M}\sum_{i=1}^M (\mathbf{s}_i - \bar{\mathbf{s}})(\mathbf{s}_i - \bar{\mathbf{s}})^\top$ 的前 $3$ 个最大特征值对应的正交特征向量 $\mathbf{u}_1, \mathbf{u}_2, \mathbf{u}_3$。为什么在多神经元分选中 PCA 经常翻车？

> **反例构造（面试满分回答）**：  
> 假设电极同时录到了数量占 $95\%$ 的大神经元 Cluster 1（伴随由于爆发放电引起的自身幅值涨落，方差为 $400\,\mu\text{V}^2$）和两颗波形主谷几乎一模一样、**仅在复极化上升支第 $0.4\text{ ms}$ 处相差一个微小的树突折点（局部能量差异仅 $25\,\mu\text{V}^2$）**的神经元 Cluster 2 与 Cluster 3（或者混入了 $1\%$ 的高幅运动伪迹，方差 $5000\,\mu\text{V}^2$）。  
> - **无监督 PCA 只认总方差大小，完全看不见分布有几个峰！** PC1–PC3 会被伪迹方向和主谷整体幅值涨落（单峰高斯噪声！）完全霸占，而真正能够把 Cluster 2 与 Cluster 3 干净劈开的那个局部 $0.4\text{ ms}$ 树突折点特征，因为总方差排在第 8 名，被直接截断丢进了垃圾桶！

### 2. Quiroga (2004) 的神来之笔：多尺度 Haar 小波变换 + Kolmogorov-Smirnov（Lilliefors）多模态优选

为了同时捕获波形在**不同时间局部位置（Time Localization）**和**不同快慢频率尺度（Scale Localization）**上的精细结构差异，`wave_clus` 对每条 $L=64$ 点脉冲执行 $4\text{–}5$ 层**离散 Haar 小波变换（Haar DWT）**：
- 第 1 层低通平滑（Scaling）与高通细节（Wavelet）系数：
  $$a_1[k] = \frac{s[2k] + s[2k+1]}{\sqrt{2}}, \qquad d_1[k] = \frac{s[2k] - s[2k+1]}{\sqrt{2}} \qquad (k = 0, \dots, 31)$$
- 对 $a_1$ 递归分解 4 层后，原本 64 个时域采样点被正交无损地变换为 **64 个小波系数** $\{c_1, c_2, \dots, c_{64}\}$！每一个小波系数 $c_m$ 都精准对应着“脉冲在某特定时间段、某特定快慢斜率尺度上的局部形态特征”（例如某个系数专管负谷宽度，另一个系数专管树突折点斜率），且纯加减移位即可完成，计算复杂度仅为严格的 **$O(L)$**！

**接下来最精彩的一步：在完全没有类别标签（Unsupervised）的前提下，怎么从 64 个小波系数里自动挑出最能区分不同神经元的前 $10$ 个系数？**
Quiroga 抓住了本质统计规律：
- 如果某个小波系数 $c_m$ 在所有神经元上长相都一样，只受加性高斯热噪声扰动，那么该系数在全部 $M$ 个脉冲上的经验分布必然是一个**单峰正态分布（Unimodal Gaussian）**！
- 反之，如果神经元 A 在该局部尺度上系数均值是 $-30$，神经元 B 在该局部尺度上系数均值是 $+20$，那么混合在一起后，该系数的边缘分布必然呈现**双峰或多峰偏离正态分布（Multimodal / Non-Gaussian）**！

因此，只需对每个小波系数先做去极值标准化 $\tilde{c}_{i,m} = (c_{i,m} - \hat{\mu}_m) / \hat{\sigma}_m$（剔除 $>3\sigma$ 孤立离群点以防单发伪迹骗过检验），再计算其经验累积分布函数 $\hat{F}_m(z)$ 与标准正态分布 $\Phi(z)$ 之间的最大垂直偏差——即 **Lilliefors 修正 Kolmogorov-Smirnov（KS）检验统计量**：

$$D_{\text{KS}}(m) = \max_{z \in \mathbb{R}} \left| \hat{F}_m(z) - \Phi(z) \right|$$

按 $D_{\text{KS}}(m)$ **从大到小排序**，直接取前 $K = 10$ 个最“偏离单峰高斯（最具多模态分簇潜力）”的小波系数送入聚类器！不依赖总方差大小，哪怕两颗神经元只在 $0.2\text{ ms}$ 处有一个微弱折点差异，只要该处双峰清晰，对应的 Haar 小波系数就会被精准置顶选中！

---

## 四、阶段 4：无监督聚类（GMM vs. 超顺磁聚类 SPC）与聚类质量控制（QC）金标准

### 1. 为什么高斯混合模型（GMM）在真实电生理数据上常会失效？——超顺磁聚类（SPC）物理图景
传统的 K-Means 或高斯混合模型（GMM，配合 BIC 准则定簇数 $K$）隐含了一个强假设：**每个神经元在特征空间中都服从椭球形（Ellipsoidal）多元高斯分布**。然而在真实大脑中，许多皮层锥体细胞具有**簇状爆发放电（Complex Spike Bursting）**特性：在短短 $10\text{ ms}$ 内连发 4 个脉冲时，由于钠通道失活门 $h$ 来不及完全恢复，这 4 个脉冲的幅值会依次递减 $10\%\text{–}40\%$，在特征空间拖出一条**弯曲的非高斯彗星长尾**！GMM 会强行用两三个圆椭球把这一条彗星尾巴切碎成多个假神经元。

Blatt, Wiseman, & Domany (1996) 提出、Quiroga (2004) 引入脉冲分选的 **超顺磁聚类（Superparamagnetic Clustering, SPC）** 彻底抛弃了高斯椭球假设：
- 将特征空间中的每个脉冲点 $\mathbf{x}_i$ 视为统计物理 **Potts 铁磁自旋模型** 中的一个格点自旋 $s_i \in \{1, 2, \dots, q\}$（通常取 $q=20$）；
- 仅在 $K$ 近邻（如 $K=11$）点对之间建立随欧氏距离指数衰减的铁磁耦合强度 $J_{ij} = \frac{1}{\hat{K}}\exp\!\left(-\frac{\|\mathbf{x}_i - \mathbf{x}_j\|^2}{2a^2}\right)$；
- 用 Swendsen-Wang 蒙特卡洛算法在由低到高扫描虚拟**温度 $T$** 时测量近邻自旋协同翻转关联度 $G_{ij}(T) = \mathbb{P}(s_i = s_j)$：
  1. **低温铁磁相（$T \to 0$）**：所有点冻结成单一巨型簇；
  2. **高温顺磁相（$T \to \infty$）**：热运动打断一切连接，每个点各自孤立；
  3. **中温超顺磁相（Superparamagnetic Phase，$T_{\text{sp}1} < T < T_{\text{sp}2}$）**：高密度自然连通岛屿（哪怕是弯月形或彗星尾形！）内部的耦合键坚固锁定（$G_{ij} > 0.5$），而岛屿之间稀疏过渡区的弱键被热涨落精准熔断，边缘孤立伪迹点则自动散落为单点噪声被过滤！

### 2. 分选结果的硬核电生理质检（Quality Metrics）：从 ISI 不应期违例反推真实污染率 $f_c$

任何聚类器都会给出漂亮的彩色散点图，但怎么向神经科学家或临床审稿人证明你分出来的“Unit #3”确实是一颗**纯净的单神经元（Single Unit）**，而不是把两颗相邻神经元混在了一起（Multi-Unit Activity, MUA）？

回顾第 1 周 Day 3 的 Hodgkin-Huxley 定律：**同一颗真实生物神经元在点火后的绝对不应期 $\tau_r \approx 1.5\text{–}2.0\text{ ms}$ 内，钠通道失活门 $h \approx 0$ 物理锁死，绝无可能发出第二个脉冲！** 因此，检查脉冲间隔直方图（Inter-Spike Interval, ISI）中落在 $[\tau_c, \tau_r)$（其中 $\tau_c \approx 0.5\text{ ms}$ 为检测器人为死区时间）内的**不应期违例对数 $N_{\text{viol}}$**，就是检验单神经元纯度的最高铁证！

但请注意一个高级面试考点（Hill, Mehta, & Kleinfeld, 2011）：**仅仅报告裸违例率 $\text{RPV}_{\text{raw}} = \frac{N_{\text{viol}}}{N_{\text{spikes}}} < 1\%$ 是不够严谨的！** 为什么？让我们做精确泊松点过程推导：
设在总记录时长 $T_{\text{rec}}$ 内，你分出的这个簇总共有 $N_{\text{spikes}}$ 个脉冲（表观总发放率 $r_{\text{tot}} = N_{\text{spikes}} / T_{\text{rec}}$），其中比例 $(1 - f_c)$ 来自真正的主神经元（自身严格零违例），而比例 $f_c \in [0, 1]$ 来自混入的独立背景/邻近污染神经元（污染发放率 $r_{\text{contam}} = f_c r_{\text{tot}}$）。主神经元与污染神经元独立异步，每一次主脉冲前后宽度为 $\pm(\tau_r - \tau_c)$ 的有效非死区时间窗内撞上污染脉冲的期望违例总次数为：

$$N_{\text{viol}} \approx 2(\tau_r - \tau_c)\, T_{\text{rec}} \, r_{\text{tot}}^2 \, f_c \left(1 - \frac{f_c}{2}\right) \stackrel{f_c \ll 1}{\approx} 2(\tau_r - \tau_c) \frac{N_{\text{spikes}}^2}{T_{\text{rec}}} f_c$$

由此反解出**真实假阳性污染比例估计值（Estimated Contamination Fraction $f_c$）**：

$$f_c \approx \frac{N_{\text{viol}} \cdot T_{\text{rec}}}{2(\tau_r - \tau_c)\, N_{\text{spikes}}^2} = \frac{\text{RPV}_{\text{raw}}}{2(\tau_r - \tau_c)\, r_{\text{tot}}}$$

> **看懂这个公式，你瞬间超越 90% 的候选人**：  
> 假设 $\tau_r = 1.5\text{ ms}, \tau_c = 0.5\text{ ms} \implies 2(\tau_r - \tau_c) = 0.002\text{ s}$。如果一颗低频神经元平均发放率只有 $r_{\text{tot}} = 2.0\text{ Hz}$，哪怕它的裸违例率看起来极低（$\text{RPV}_{\text{raw}} = 0.2\%$），代入上式算出的真实污染比例竟高达 $f_c \approx \frac{0.002}{0.002 \times 2.0} = \mathbf{50\%}$——说明这个簇里有一半脉冲都是外人混进来的！国际顶级电生理数据集（如 Allen Brain Observatory / IBL Neuropixels 标准）统一要求 **估计污染率 $f_c < 0.10$（且通常要求 $< 0.05$）、裸 $\text{RPV} < 0.5\%$、波形信噪比 $\text{SNR} > 4.0$ 以及基于马氏距离的 Isolation Distance $> 20$** 才能认证为高纯度 Single Unit！

---

## 五、经典分选的阿喀琉斯之踵：“重叠脉冲（Overlapping Spikes）”与现代 Kilosort GPU 时空模板匹配追踪

把上面经典的“先检测对齐 $\rightarrow$ 再提特征 $\rightarrow$ 最后聚类”四步法推向极限时，存在一个它在结构上**永远无法解开的死结——重叠脉冲碰撞（Overlapping Spikes Problem）**：

当电极旁边的神经元 A 和神经元 B 在时间差 $|\Delta t| < 1.0\text{ ms}$ 内几乎同时点火（这恰恰发生在外部视觉刺激闪现或运动皮层发出强烈伸手指令、局部群体同步爆发的**最关键信息时刻**！），线性容积导体把两者的胞外电场直接相加：

$$\mathbf{x}_{\text{collision}}(t) = \mathbf{w}_A(t) + \mathbf{w}_B(t - \Delta t) + \mathbf{n}(t)$$

根据 $\Delta t$ 从 $-0.8\text{ ms}$ 连续变到 $+0.8\text{ ms}$，叠加出的怪异复合波形既不像 A 也不像 B，在 PCA 或 Haar 小波空间里天女散花般飞入无人区——经典聚类器要么把它当成伪迹扔掉（**在神经元最兴奋的时刻发生系统性双双漏检，人为压平调谐曲线峰值并伪造出虚假的互相关抑制谷！**），要么错当成新出现的第 C 类怪异神经元！

### 现代工业标准解法：Kilosort（Pachitariu et al., 2016–2024）生成式时空匹配追踪反卷积

随着 **Neuropixels（384–5120 通道，触点间距仅 $15\text{–}20\,\mu\text{m}$）** 与高密度多丝探针的普及，同一颗神经元的电场会同时在相邻 $4\text{–}10$ 个通道上留下独特的“空间脚印 + 时间波形”二维指纹。Marius Pachitariu 等人开发的 **Kilosort（1 / 2.5 / 4）** 彻底颠覆了“先切片段再聚类”的旧范式，将整个高密度多通道电压矩阵 $\mathbf{V} \in \mathbb{R}^{C \times T}$ 建模为**低秩时空模板的稀疏卷积线性生成模型**：

$$\mathbf{V}(c, t) = \sum_{k=1}^{N_{\text{units}}} \sum_{t' \in \mathcal{T}_k} a_{k, t'} \, \mathbf{W}_k(c, t - t') + \mathbf{E}(c, t)$$

其三大算法工程创举堪称教科书典范：
1. **空间白化（Spatial Whitening）+ 低秩奇异值分解压缩**：先用通道间噪声协方差逆平方根 $\mathbf{\Sigma}_{\text{noise}}^{-1/2}$ 将各通道空间噪声白化为独立单位方差；再将每颗神经元庞大的时空模板 $\mathbf{W}_k \in \mathbb{R}^{C \times L}$ 分解为秩 $R = 3$ 的空间足迹矩阵与时间基函数乘积 $\mathbf{W}_k = \mathbf{U}_k \mathbf{B}_k^\top$，参数量与卷积计算量骤降十余倍！
2. **GPU 并行匹配追踪与残差剥离（Matching Pursuit / Template Peeling）解决重叠碰撞**：
   不再做一次性死区切割！在 GPU 上并行计算全通道流与所有模板的内积得分，一旦在时刻 $t_1$ 匹配到最显著的神经元 A，**立刻从原始多通道电压流 $\mathbf{V}$ 中精确减去 $\hat{a}_{A,t_1}\mathbf{W}_A(c, t - t_1)$**！减去 A 之后，原本被 A 掩盖、仅相隔 $0.25\text{ ms}$ 的神经元 B 的完整波形瞬间在残差流中水落石出，在下一轮迭代中被干净利落地检出！
3. **连续刚性/非刚性空间漂移配准（Drift Registration，Kilosort 2.5 / 4）**：针对脑搏动或探针微沉降导致的 $10\text{–}50\,\mu\text{m}$ 纵向漂移，利用相邻 $20\,\mu\text{m}$ 触点间的空间过采样指纹估算每一秒的组织位移曲线 $d(t)$，通过克里金插值（Kriging Interpolation）在软件中实时将整张电压图“反向平移归位”，让跨数小时记录的神经元模板不再随漂移断链！

> 💡 **求职项目灵感火花（Portfolio Spark）**：  
> **「CollisionPeeler-GPU」—— 可视化脉冲碰撞匹配追踪（Matching Pursuit）交互拆解器**  
> 在面试神经科学工具链或高密度探针算法岗（如脑虎科技高通量电生理平台团队）时，你可以用 PyTorch/WebGPU 写一个 200 行的可视化小应用：左图让用户拖动滑块让两颗四通道神经元脉冲的间隔 $\Delta t$ 从 $2.0\text{ ms}$ 慢慢逼近到 $0.1\text{ ms}$ 直至完全重叠，直观展示传统 PCA+KMeans 在 $|\Delta t| < 0.8\text{ ms}$ 时彻底失明，而右图一步步动画播放 **第 1 轮内积锁定主模板 $\rightarrow$ 时空波形相减剥离（Peeling）$\rightarrow$ 残差浮现次模板 $\rightarrow$ 双脉冲 $100\%$ 还原** 的震撼全过程！

---

## 六、Day 4 核心小结与课后练习指引

- **今日核心收获**：
  1. 完整打通了脉冲分选四阶段管线，定量证明了 $30\text{ kHz}$（$33.3\,\mu\text{s}$）异步采样抖动如何制造数十微伏腰部摆动并分裂假簇，掌握了三点抛物线亚采样峰值对齐公式。
  2. 明晰了无监督 PCA“唯方差论”丢弃微弱局部判别特征的缺陷，吃透了 `wave_clus` 利用 Haar 小波时频局部化与 KS 正态偏离统计量优选多模态特征的精髓，以及 SPC 超顺磁相变聚类的非高斯优势。
  3. 掌握了利用绝对不应期违例对数换算真实污染比例 $f_c$ 的严苛质检公式，理解了重叠脉冲死结与现代 Kilosort GPU 低秩时空模板剥离反卷积原理。

- **今日课后任务**（详见 [Week07_Daily_Exercises.md](../exercises/Week07_Daily_Exercises.md) **Day 4 习题组 Q4.1 – Q4.3**）：
  - **Q4.1**：对抛物线插值公式求导严格证明 $\delta^* = \frac{y_{-1}-y_{+1}}{2(y_{-1}-2y_0+y_{+1})}$ 及峰值修正项。
  - **Q4.2**：对两条手工给定的 8 点离散脉冲向量手动算出一层与二层 Haar 小波系数，找出最显著区分两者的局部尺度系数。
  - **Q4.3**：应用 Hill et al. (2011) 公式对高发放率（$50\text{ Hz}$）与低发放率（$2.5\text{ Hz}$）两个分选簇在相同 $0.4\%$ 裸 RPV 下进行真实污染率审计判决。
