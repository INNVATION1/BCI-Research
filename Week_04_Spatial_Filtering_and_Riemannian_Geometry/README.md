# 第 4 周：多通道脑电空间滤波体系与对称正定（SPD）流形黎曼几何解码

欢迎进入第 4 周学习！如果说第 1 周我们从准静态麦克斯韦方程建立了容积导体正向方程 $\mathbf{x}(t) = L\mathbf{s}(t) + \mathbf{n}(t)$，第 2–3 周打通了单通道数字信号处理与统计机器学习基础，那么本周我们将直击**现代非侵入与颅内多通道脑机接口（BCI）算法工程师最核心的看家本领**——**监督空间波束成形（CSP / FBCSP / CCA / TRCA / xDAWN）**与**非欧几里得对称正定矩阵流形上的黎曼几何（Riemannian Geometry）统一解码框架**。

对于拥有 **EE（阵列信号处理、波束成形、信噪比广义瑞利商）** 与 **SWE（数值线性代数稳定性、QR/SVD/Cholesky 分解、矩阵条件数与小样本正则化、低延迟流式推理）** 双重背景的你，本周将是数学美感与工业威力交汇最密集的一周：你将亲手证明 BCI 算法岗面试出镜率第一的 **Haufe 空间滤波器 vs. 正向空间模式定理**，复现把无创脑电拼写推向 $>320\text{ bits/min}$ 极限的 **Ensemble TRCA**，并从零写出不依赖任何第三方几何库的纯 `numpy` **黎曼流形分类器**！

---

## 一、本周每日学习计划表（共计约 18.0–20.0 小时）

| 天数 | 建议时长 | 核心讲义 / 资料 | 学习重点与产出目标 |
| :--- | :--- | :--- | :--- |
| **Day 1** | 2.5 h | [Day01_CSP_Rayleigh_Quotient_Filters_vs_Patterns.md](lectures/Day01_CSP_Rayleigh_Quotient_Filters_vs_Patterns.md) | 从容积传导方程出发严格推导共空间模式（CSP）广义瑞利商与复合白化同步对角化（证明 $\lambda^{(2)} = 1 - \lambda^{(1)}$）；阐明对数方差高斯化机理；**严格证明 BCI 面试第一必考题 Haufe et al. (2014) 定理**：为何空间滤波器 $W$ 绝不能直接画头皮地形图，而必须转换回正向空间模式 $A = \Sigma_x W (W^\top \Sigma_x W)^{-1}$ |
| **Day 2** | 2.5 h | [Day02_Regularized_CSP_and_Filter_Bank_CSP_FBCSP.md](lectures/Day02_Regularized_CSP_and_Filter_Bank_CSP_FBCSP.md) | 理解小样本协方差谱畸变（Marchenko-Pastur 直觉）与异常导联过拟合；掌握 Lotte & Guan (2011) 正则化 CSP 双层谱系（Ledoit-Wolf 收缩 + Tikhonov/空间拉普拉斯惩罚）；精讲 BCI 竞赛冠军架构 **滤波器组 CSP（FBCSP, Ang et al., 2008）** 的 9 子带分解、互信息特征选择（MIBIF）及多分类 OVR/OVO/AJD 扩展 |
| **Day 3** | 2.5 h | [Day03_SSVEP_Decoding_CCA_FBCCA_and_TRCA.md](lectures/Day03_SSVEP_Decoding_CCA_FBCCA_and_TRCA.md) | 贯通稳态视觉诱发电位（SSVEP）三代空间滤波演进：① 免校准典型相关分析（CCA, Lin et al., 2006）的 QR+SVD 稳定解法与相位盲区；② 滤波器组 CCA（FBCCA, Chen et al., 2015）的 M3 嵌套子带与幂律权重 $w(n)=n^{-a}+b$；③ **任务相关成分分析（TRCA）与集成 eTRCA（Nakanishi et al., 2018）** 将 40 目标 ITR 推上 $325.33\text{ bits/min}$ 的数学机理与 $O(N_t)$ 快速矩阵实现 |
| **Day 4** | 2.5 h | [Day04_ERP_Spatial_Filtering_xDAWN_and_Shrinkage_LDA.md](lectures/Day04_ERP_Spatial_Filtering_xDAWN_and_Shrinkage_LDA.md) | 用时间置换不变性证明为何 CSP 在锁时锁相 ERP/P300 上彻底失效；推导 **xDAWN 算法（Rivet et al., 2009）** 的重叠刺激托普利茨最小二乘解卷积模型与避免条件数平方恶化的 **双薄 QR + SVD** 工业级解法；严格推导高维时空特征下的 **解析收缩线性判别分析（Shrinkage LDA, Blankertz et al., 2011）** |
| **Day 5** | 3.0 h | [Day05_SPD_Manifolds_and_Riemannian_Geometry_for_BCI.md](lectures/Day05_SPD_Manifolds_and_Riemannian_Geometry_for_BCI.md) | 建立对称正定矩阵锥流形 $\mathcal{P}_C$ 几何直觉，剖析欧氏算术平均的“行列式膨胀效应”；掌握仿射不变黎曼度量（AIRM）测地线与距离公式，**严格证明合同变换不变性** $\delta_R(W^\top P_1 W, W^\top P_2 W) = \delta_R(P_1, P_2)$；实现 Karcher 几何均值迭代、**MDM 分类器**、带 $\sqrt{2}$ 系数的切空间保范等距半向量化，以及统一 MI/ERP/SSVEP 的**超级试次（Super-Trial）增广协方差** |
| **Day 6** | 4.0 h | [Day06_Paper_Reading_Guide.md](lectures/Day06_Paper_Reading_Guide.md)<br>[Paper01_Congedo_Barachant_2013_Riemannian_BCI_Notes_CN.md](papers/Paper01_Congedo_Barachant_2013_Riemannian_BCI_Notes_CN.md)<br>[Paper02_Blankertz_2008_Barachant_2012_Nakanishi_2018_CN.md](papers/Paper02_Blankertz_2008_Barachant_2012_Nakanishi_2018_CN.md) | 结合 Congedo, Barachant, & Andreev (`arXiv:1310.8115`) 精读笔记拆解全模态超级试次、多用户协同脑机接口与 Brain Invaders 双盲在线自适应实验；横向拆解 Blankertz (2008)、Barachant (2012) 与 Nakanishi (2018) 三大里程碑的数学内核与适用边界 |
| **Day 7** | 4.0 h | [Day07_Code_Lab_and_Weekly_Synthesis.md](lectures/Day07_Code_Lab_and_Weekly_Synthesis.md)<br>[week04_lab_spatial_riemannian.py](labs/week04_lab_spatial_riemannian.py)<br>[Week04_Daily_Exercises.md](exercises/Week04_Daily_Exercises.md) | 运行并剖析纯 `numpy` 三合一综合实验脚本（小样本 CSP vs. RCSP + Haufe 定理验证、8 目标密集频点 SSVEP 的 CCA vs. TRCA vs. eTRCA、机器精度级黎曼流形引擎与 P300 Super-Trial 解码），闭卷完成全部 21 道硬核习题并对照 [Week04_Reference_Solutions.md](exercises/Week04_Reference_Solutions.md) 订正 |

---

## 二、本周通关能力自检清单（Checklist）

完成本周学习后，请确认你能够在白板上不翻阅资料推导并回答以下核心面试题：
- [ ] **【BCI 算法岗 #1 必考题】** 为什么训练好的 CSP 空间滤波器列向量 $\mathbf{w}_1$ **绝对不能**直接绘制成头皮地形图来解释“哪块脑区被激活”？请写出从空间滤波器矩阵 $W$ 还原真实生理正向导出场空间模式 $A$ 的精确公式（Haufe et al., 2014），并给出一个两通道显式反例。
- [ ] 在二分类 CSP 的复合协方差白化同步对角化中，为什么第一类的广义特征值 $\lambda_j^{(1)}$ 与第二类的广义特征值 $\lambda_j^{(2)}$ 严格满足 $\lambda_j^{(1)} + \lambda_j^{(2)} = 1$？如果输入脑电事先做过全脑共同平均参考（CAR）且未降维或正则化，白化步骤会发生什么致命数值故障？
- [ ] 标准 CCA 无需任何个人校准试次即可解码 SSVEP，为什么它在采用**联合相频调制（JFPM）**且频率间隔仅 $\Delta f = 0.2\text{ Hz}$ 的 40 目标高速拼写盘上性能远逊于 **Ensemble TRCA**？为什么把全部 40 个类别的空间滤波器拼成共享投影矩阵 $W = [\mathbf{w}_1, \dots, \mathbf{w}_{40}]$ 能显著提升 $0.3\text{ s}$ 超短窗准确率？
- [ ] 为什么把单试次脑电时间样本随机打乱重排（$X \mapsto X\Pi$）完全不改变标准空间协方差矩阵 $XX^\top$？**xDAWN** 与 **Congedo (2013) 的 ERP 超级试次（Super-Trial）协方差** 分别采用什么截然不同的数学构造把“锁时锁相波形信息”重新注入解码器？
- [ ] 为什么在切空间映射 $\tilde{S}_i = \log(P_{\mathcal{G}}^{-1/2} C_i P_{\mathcal{G}}^{-1/2})$ 后提取上三角元素展平为欧氏特征向量时，**严格非对角线元素必须乘以 $\sqrt{2}$**，而对角线元素乘以 $1$？若漏掉 $\sqrt{2}$，下游带 $L_2$ 正则的线性分类器会发生什么几何偏置？

---

## 三、💡 本周求职趣味项目灵感火花（Portfolio Spark #04）

> **灵感主题：「Brain Invaders: Riemannian Dual-Player Edition」—— 免校准自适应黎曼几何单人及双脑协同射击游戏（复刻并升级 GIPSA-lab 经典开源神作！）**  
> 本周精读论文 `Paper01`（Congedo, Barachant, & Andreev, 2013）中展示的 *Brain Invaders* 是脑机接口发展史上最具传奇色彩的交互作品之一：外星人方阵按伪随机编组闪烁，玩家只需在心中默默盯住想摧毁的红眼外星人（诱发 P300），无需任何漫长枯燥的课前校准，系统靠跨被试先验智能初始化并在前 1 分钟游戏闯关中实时完成黎曼几何自适应收敛！作为兼具 EE 与 SWE 能力的求职者，你可以用 WebGL / Pygame + Python WebSocket 打造一个令人拍案叫绝的现代增强版作品集项目：
> 1. **零校准冷启动 + 在线测地线流式自适应引擎**：内置跨被试平均 P300 时间原型 $\bar{X}_{(+)}$ 与初始黎曼类均值 $(M_{\text{generic}}^{(+)}, M_{\text{generic}}^{(-)})$；每完成一轮外星人闪烁（已知本关靶目标位置，天然具备无感监督信号！），后台在 $5\text{ ms}$ 内沿 SPD 测地线增量更新个人黎曼均值 $M_{\text{indiv}}^{(k+1)} = M_{\text{indiv}}^{(k)} \#_{\frac{1}{k+1}} C_{k+1}$，并按混合系数 $\alpha = \min(1, N_{\text{rep}}/40)$ 动态融合通用与个人距离分数，配合**贝叶斯动态早停（Dynamic Stopping）**——信噪比高时闪 1 轮即秒杀外星人！
> 2. **「双脑合体（Hyperscanning Cooperative Mode）」高光模式**：直接落地 `Paper01` 公式 (14)–(15) 的多用户超级试次 $X^{\text{MU}} = [\bar{X}_{(+)}^\top, X_{1}^\top, X_{2}^\top]^\top \in \mathbb{R}^{3C \times T}$！支持两台头环（或一台真实头环 + 一路高保真物理仿真同伴流）通过局域网 LSL 时间戳毫秒级同步接入，在界面右侧实时渲染 $3C \times 3C$ 分块协方差热力图——面试官可以肉眼看到左下角非对角块 $X_2 X_1^\top$ 在两名玩家同时注视同一外星人瞬间亮起金色的**跨脑锁相协方差火花**，将单次闪烁命中率推近 $100\%$！
> 3. **为什么面试官会眼前一亮**：它同时展示了你对**非欧流形矩阵运算（SPD 测地线在线更新）**、**多设备 LSL 亚毫秒级网络时钟对齐**、**无校准用户体验（Zero-Calibration UX）工程产品思维**以及**实时全栈交互架构**的统治级掌控力！
