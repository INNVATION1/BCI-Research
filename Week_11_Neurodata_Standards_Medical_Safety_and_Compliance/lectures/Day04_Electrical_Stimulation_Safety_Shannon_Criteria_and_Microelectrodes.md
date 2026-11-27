# 第 11 周 · Day 4 讲义：神经电刺激安全准则 —— 电极水窗电化学、Shannon (1992) 方程与微电极失效边界

> **预计学习时间**：2.5 小时  
> **前置基础**：第 1 周 Day 5（电极-电解质双电层 Randles 等效电路、PEDOT:PSS 与氧化铱 $\text{IrO}_x$ 改性）、第 8/10 周（双向闭环脑机接口 Bidirectional BCI：初级躯体感觉皮层 S1 人工触觉微电流刺激 ICMS、自适应脑深部电刺激 aDBS、视觉皮层 V1 假体）  
> **核心学术参考**：Shannon, R. V. (1992), *A model of safe levels for electrical stimulation*, *IEEE Transactions on Biomedical Engineering*, 39(4), 424–426 (`DOI: 10.1109/10.126616`, `PMID: 1592409`); Cogan, S. F. (2008), *Neural stimulation and recording electrodes*, *Annu. Rev. Biomed. Eng.*, 10, 275–309; Cogan, S. F., Ludwig, K. A., Welle, C. G., & Takmakov, P. (2016), *Tissue damage thresholds during therapeutic electrical stimulation*, *Journal of Neural Engineering*, 13(2), 021001; McCreery, D. B., Agnew, W. F., Yuen, T. G., & Bullara, L. (1990, 2010); Merrill, D. R., Bikson, M., & Jefferys, J. G. (2005).

---

## 一、从“只读”走向“读写双向”：神经电刺激如何既激活神经元又不毒死脑组织？

前几周我们主要讨论如何从大脑“读出（Read）”微伏级电信号；但在现代前沿脑机接口中，“写入（Write）”同样是半壁江山：
- **运动-感觉闭环假肢（Bidirectional Sensorimotor Prosthesis）**：当瘫痪患者操控机械手捏起一颗草莓时，指尖压力传感器实时编码为微电流脉冲阵列，经植入初级躯体感觉皮层（S1, BA1/3b）的微电极执行**皮层内微刺激（Intracortical Microstimulation, ICMS）**，让患者脑中真实产生“指尖触碰到物体”的人工触觉，将抓取速度提升一倍以上（Flesher et al., 2016, 2021 *Science*）！
- **闭环神经调控（Closed-Loop Neuromodulation）**：面向帕金森病的自适应脑深部电刺激（aDBS）、面向难治性癫痫的反应性神经刺激系统（NeuroPace RNS）以及难治性抑郁症的闭环调控。
- **皮层功能区术中电刺激测绘（Cortical Stimulation Mapping）**与**人工视觉皮层假体（V1 Phosphene Prosthesis）**。

然而，“向大脑通电”是一把极其锋利的双刃剑！回顾我们在 **第 1 周 Day 5** 学过的电极-组织界面物理模型：当恒流源（Current Source）强行把电流 $I$ 推过微小的金属电极进入脑组织液时，界面上究竟发生了什么？

### 1. 三种电荷注入机制与“电化学水窗（Water Window）”红线
在电极-组织 Randles 等效电路（串联组织电阻 $R_s$ + 并联双电层电容 $C_{\text{dl}}$ 与法拉第电荷转移支路 $Z_F$）中，电荷跨界传输只有三条路径：

1. **纯电容性充放电（Capacitive / Non-Faradaic Charging）—— 最理想无损**：
   仅靠界面双电层两侧电子与生理盐水正负离子（$\text{Na}^+, \text{Cl}^-$）的静电吸引与排斥重新排列，没有任何化学键断裂或新物质生成！例如氮化钛（TiN）多孔电极，但由于双电层单位面积电容有限（光滑铂约 $20\,\mu\text{F/cm}^2$），在大电荷需求下电极极化电位会迅速飙升。
2. **可逆法拉第氧化还原反应（Reversible Faradaic Reaction）—— 高容量主力**：
   发生电子转移化学反应，但反应产物牢牢附着在电极表面或紧邻界面，只要紧接着施加反相脉冲就能 100% 逆向复原！
   - **铂/铂铱合金（Pt / PtIr）**：表面单原子层氢吸附/脱附反应 $\text{Pt} + \text{H}_2\text{O} + e^- \rightleftharpoons \text{Pt-H} + \text{OH}^-$；
   - **活化氧化铱薄膜（AIROF / SIROF, $\text{IrO}_x$）**：铱离子在 $\text{Ir}^{3+}$ 与 $\text{Ir}^{4+}$ 价态间可逆跃迁并伴随质子进出固态氧化物晶格，使其**可逆电荷注入容量（Charge Injection Capacity, $\text{CIC}$）**从光滑铂的 **$50\text{–}150\,\mu\text{C/cm}^2$** 暴涨十倍以上，达到 **$1,000\text{–}4,000\,\mu\text{C/cm}^2$**（Cogan, 2008）！
3. **不可逆法拉第反应（Irreversible Faradaic Reaction）—— 绝对禁止的组织毒药！**：
   一旦单相注入电荷过多，把电极相对于参考电极的界面极化电位推过了**水电解窗口（Water Window，对于铂与氧化铱电极，相对于 $\text{Ag/AgCl}$ 参比电极约为 $[-0.6\text{ V}, +0.8\text{ V}]$）**：
   - **阴极过负（$E < -0.6\text{ V}$）还原电解水**：$2\text{H}_2\text{O} + 2e^- \rightarrow \text{H}_2\uparrow + 2\text{OH}^-$ —— 产生微气泡撕裂周围神经元，同时局部 $\text{OH}^-$ 暴增引发剧烈**碱性化学灼伤（pH 飙升）**！
   - **阳极过正（$E > +0.8\text{ V}$）氧化电解水与金属腐蚀**：$2\text{H}_2\text{O} \rightarrow \text{O}_2\uparrow + 4\text{H}^+ + 4e^-$ 及 $\text{Pt} + 6\text{Cl}^- \rightarrow [\text{PtCl}_6]^{2-} + 4e^-$ —— 局部**强酸化**，且电极金属自身溶解生成具有强烈细胞毒性的六氯铂酸根离子毒死周围神经元，同时导致微电极在几个月内被彻底腐蚀烂断！

---

## 二、刺激脉冲基本电学参数与双相电荷平衡（Charge-Balanced Biphasic Pulses）

为了同时激活轴突钠通道并严防不可逆电化学反应，现代临床神经刺激器**一律采用恒流源驱动的电荷平衡双相脉冲（Current-Controlled Charge-Balanced Biphasic Pulse）**（为什么用恒流源不用恒压源？因为组织包裹导致串联电阻 $R_s$ 随时间升高时，恒压源会导致流入组织的真实电流与激发体积严重衰减，而恒流源 $I$ 在依从电压范围内恒定不变！）：

```text
电流 I(t)
  ▲              阳极恢复相 (Anodic Recharge Phase)
  │              面积 Q_a = I_a * T_a = Q_c (严格净电荷归零!)
  │                     ┌───────────────────┐ +I_a
  │       脉冲间死区     │                   │
0 ┼───┐   ◄─ T_ip ─►    │                   └──────────┬───► 时间 t
  │   │                 │                              ▲
  │   │  阴极刺激相     │                        脉冲后电极主动短接放电开关
  │   │ (Cathodic)      │                        (Passive/Active Bleed Switch)
  │   └─────────────────┘ -I_c
  │   ◄──── T_pw ────►
  │   面积 Q_c = I_c * T_pw
```

### 三大核心定量公式（单位换算务必做到零失误！）：
设恒流刺激相（通常先阴极后阳极 Cathodic-First，因为胞外负电流直接使轴突膜外电位下降，去极化激活阈值最低！）电流幅值为 $I$、单相脉宽为 $T_{\text{pw}}$、电极几何表面积（Geometric Surface Area, GSA）为 $A$：

1. **每相注入电荷量（Charge per Phase, $Q$）**：
   $$Q = \int_0^{T_{\text{pw}}} |I(t)|\,dt = I \cdot T_{\text{pw}}$$
   - *常用单位速算*：$1\,\text{mA} \times 100\,\mu\text{s} = 0.1\,\mu\text{C} = 100\,\text{nC}$；$20\,\mu\text{A} \times 200\,\mu\text{s} = 4,000\,\text{pC} = \mathbf{4.0\,\text{nC}} = 0.004\,\mu\text{C}$。
2. **每相表面平均电荷密度（Charge Density per Phase, $D$）**：
   $$D = \frac{Q}{A} = \frac{I \cdot T_{\text{pw}}}{A} \quad \left(\text{标准单位：}\mu\text{C/cm}^2\text{/phase}\right)$$
   - *面积换算防错红线*：**$1\text{ cm}^2 = 100\text{ mm}^2 = 10^8\,\mu\text{m}^2$**！因此一颗面积 $A = 400\,\mu\text{m}^2$ 的微电极，换算成平方厘米是 $A = 400 \times 10^{-8}\text{ cm}^2 = \mathbf{4.0 \times 10^{-6}\text{ cm}^2}$！（少乘或多乘 $10^2$ 是面试手算最高频失分点！）
3. **双相电荷平衡硬约束与硬件双重兜底**：
   理想状态下阴极相与阳极相电荷必须严格相等：$Q_c = I_c T_c = I_a T_a = Q_a \implies \Delta Q_{\text{net}} = 0$。
   但在真实 CMOS 刺激芯片中，由于阴阳极电流镜晶体管存在 $0.5\% \sim 2\%$ 的工艺失配（Mismatch），哪怕每发脉冲残留 $0.1\text{ nC}$ 净电荷，在 $200\text{ Hz}$ 连续刺激 $10$ 秒（$2000$ 发脉冲）后就会累积 $200\text{ nC}$ 单向电荷，慢慢把电极基准电位推向水窗之外（称为 **电极电位棘轮漂移 Ratcheting**）！为此硬件必须加装两把物理安全锁：
   - **脉冲间隙泄放开关（Exhaust / Shorting Switch）**：每发双相脉冲结束后，在空闲期将工作电极与对电极短暂通过低阻 MOS 管短接，排空双电层残余极化电荷；
   - **串联隔直电容（DC-Blocking Capacitor, $C_{\text{block}} \approx 100\text{ nF}\text{–}10\,\mu\text{F}$）**：在物理走线上串联无极性陶瓷电容，即便刺激芯片彻底烧毁锁死在直流电源轨上，隔直电容充满后直流电流也必然严格归零（符合 IEC 60601-1 单一故障零直流铁律）！

---

## 三、宏观与介观电极黄金法则：Shannon (1992) 安全刺激方程深度推导

即便你完美做到了“双相净电荷为零 + 极化电位未越过水窗”，**过强的电刺激依然会直接杀死脑组织**！为什么？因为除了电化学毒性外，第二大杀手是**神经生理过度兴奋毒性（Mass Action / Excitotoxicity：成千上万神经元被同步强迫高频放电，导致谷氨酸风暴、胞内 $\text{Ca}^{2+}$ 超载与代谢耗竭坏死）**！

1990 年，猎人山医学研究所的 **McCreery, Agnew, Yuen, & Bullara (1990)** 在猫大脑皮层表面做了大量不同面积电极的慢性连续电刺激组织学切片实验，惊讶地发现：
- **单看电荷密度 $D$ 不行**：一颗大圆盘电极在 $D = 50\,\mu\text{C/cm}^2$ 时已经造成了严重的皮层组织坏死，而一颗小得多的电极在 $D = 200\,\mu\text{C/cm}^2$ 时脑组织却毫发无损！
- **单看总电荷量 $Q$ 也不行**：同样的总电荷 $Q = 2\,\mu\text{C}$，用大电极打进去完全安全，浓缩到小电极上立刻烧出坏死灶！

### 1. 圆盘电极边缘电流集中效应（Wiley & Webster, 1982 解析解）
1992 年，听觉脑干植入先驱 **Robert V. Shannon** 在 *IEEE TBME* 发表了一篇仅 3 页却被引用数千次的传奇短文（本周精读论文 02），从静电学边值问题一针见血地揭示了上述悖论的物理根源！

考虑一个半径为 $r$（面积 $A = \pi r^2$）、镶嵌在绝缘基板平面上与半无限均匀脑组织（电导率 $\sigma$）齐平接触的理想良导体圆盘电极。当注入总电流 $I$ 时，电流密度 $J(\rho)$ 在圆盘表面（距圆心径向距离 $\rho < r$）**绝不是均匀分布的**！拉普拉斯方程 $\nabla^2 \Phi = 0$ 的经典解析解（Wiley & Webster, 1982）给出法向电流密度分布为：

$$J(\rho) = \frac{I}{2\pi r \sqrt{r^2 - \rho^2}} = \frac{J_{\text{avg}}}{2 \sqrt{1 - (\rho/r)^2}}, \qquad (0 \le \rho < r)$$

请审视这个震撼的公式：
- 在圆盘正中心（$\rho = 0$），局部电流密度仅为表面平均值 $J_{\text{avg}} = \frac{I}{\pi r^2}$ 的**一半**（$0.5 J_{\text{avg}}$）；
- **当逼近圆盘金属与绝缘硅胶交界的外周边缘（$\rho \to r^-$）时，分母 $\sqrt{r^2 - \rho^2} \to 0$，初级边缘电流密度 $J(\rho)$ 趋向无穷大奇异集中（Edge Effect / Perimeter Concentration）！**（实际因法拉第阻抗限流不会无穷大，但边缘电流密度仍比中心高出数倍，所以外科病理切片经常看到环形坏死边缘！）
- 同时考察不同尺度下的电场分布：
  - **紧贴电极表面（Near-field，$d \ll r$）**：损伤由局部单位面积穿过界面的电荷密度 $D = \frac{Q}{\pi r^2} \propto r^{-2}$ 主导；
  - **远离电极的深层组织（Far-field，$d \gg r$）**：整个电极退化为一个点源，半径 $d$ 半球面上的电流密度与电极自身面积 $A$ 无关，完全由**总注入电荷 $Q$** 主导；
  - **过渡区（Edge / Mid-field，受限于周长 $2\pi r$）**：边缘线电荷密度正比于 $\frac{Q}{2\pi r} = \frac{Q}{2\sqrt{\pi A}} \propto \sqrt{Q \cdot D}$！

### 2. Shannon (1992) 方程标准数学形式与 $k$ 值工程判据
Shannon 将上述周长/过渡区联合尺度律在对数坐标系下统一，提出了统治神经调控工业界三十余年的 **Shannon 安全刺激方程**：

$$\log_{10}(D) = k - \log_{10}(Q) \iff \log_{10}(D \cdot Q) = k \iff D \cdot Q = 10^k \iff \frac{Q^2}{A} = 10^k$$

（*极易错量纲警示*：在代入 Shannon 公式计算无量纲常数 $k$ 时，**$Q$ 的单位必须严格用微库仑 $\mu\text{C/phase}$，$D$ 的单位必须严格用 $\mu\text{C/cm}^2\text{/phase}$，$A$ 必须用 $\text{cm}^2$**！一旦混用 $\text{nC}$ 或 $\text{mm}^2$ 而不换算，$k$ 会差出好几个数量级！）

- **经验常数 $k$ 的临床安全分级**：
  - 在 McCreery et al. (1990) 组织学损伤散点图上，**已观测到皮层损伤的最低实验点连线对应 $k \approx 1.85$**（即 $D \cdot Q \approx 70.8\,\mu\text{C}^2/\text{cm}^2$）；
  - **工业与 FDA 医疗器械保守安全红线**：为了留出充分的个体解剖差异与长期刺激安全裕量，商业脑深部电刺激器（DBS，如 Medtronic 常用经典的 **$D \le 30\,\mu\text{C/cm}^2$** 截断线，对应典型宏电极面积 $A \approx 0.06\text{ cm}^2$ 时 $Q = 1.8\,\mu\text{C} \implies k = \log_{10}(30 \times 1.8) \approx \mathbf{1.73}$）及临床皮层刺激系统普遍将软件/固件硬联锁上限设定在 **$k \in [1.5, 1.75]$**（绝不允许越过 $k = 1.85$）！

```text
log10(D) [μC/cm²/phase]
  ▲
4 │ \  <-- Shannon 宏电极外推线 (k = 1.75, 斜率 = -1)
  │  \     【警告：左侧微电极区外推失效! 虚高危险!】
3 │...\................... 水窗电化学极限 (SIROF IrOx CIC ceiling)
  │    \   │ (微电极截断墙: A < 2000 μm², Q ≤ 4 nC = 0.004 μC!)
2 │     \  │        \  k = 1.85 (McCreery 组织损伤实测边界)
  │      \ │         \
1 │       \│   安全    \  k = 1.75 (临床工程联锁安全线)
  │  安全  │   工作区   \
0 └────────┼─────────────\──────────► log10(Q) [μC/phase]
 -3       -2.4 (-2)      0          1
        (4 nC)
```

---

## 四、现代侵入式 BCI 必考核心边界：为什么微电极（$A < 2000\,\mu\text{m}^2$）上 Shannon 公式彻底失效？

如果你去面试 Neuralink、Blackrock Neurotech、Paradromics 或国内做皮层内微刺激（ICMS）的公司，面试官几乎必出这道连环追问：**“既然你背熟了 Shannon 方程 $k = 1.75$，现在我们有一颗植入人类感觉皮层 S1 的 Utah 微电极针尖，暴露几何面积 $A = 500\,\mu\text{m}^2$，请用 Shannon 方程算一下最大允许打多少电荷？”**

让我们亲手算一遍，看看盲目套公式会酿成什么惨剧：
1. 将面积换算为平方厘米：$A = 500\,\mu\text{m}^2 = 500 \times 10^{-8}\text{ cm}^2 = 5.0 \times 10^{-6}\text{ cm}^2$；
2. 若强行代入 Shannon 方程 $\frac{Q^2}{A} = 10^{1.75} \approx 56.23$：
   $$Q_{\text{Shannon}} = \sqrt{56.23 \times 5.0 \times 10^{-6}} \approx 0.01677\,\mu\text{C} = \mathbf{16.8\text{ nC/phase}}$$
   此时对应的表面电荷密度高达：
   $$D_{\text{Shannon}} = \frac{0.01677\,\mu\text{C}}{5.0 \times 10^{-6}\text{ cm}^2} \approx \mathbf{3,354\,\mu\text{C/cm}^2\text{/phase}}!!$$

**停！警钟长鸣！** **Cogan et al. (2016)** 与 **McCreery et al. (2010)** 的活体皮层内微电极组织学研究严厉指出：**对于几何面积 $A < 2000\,\mu\text{m}^2$（即 $2 \times 10^{-5}\text{ cm}^2$）的皮层内微电极，Shannon (1992) 宏电极比例定律彻底失效（高估了安全阈值）！**

### 失效的两大物理与生理原因：
1. **点源几何退化（Point-Source Regime）**：Shannon 推导所依赖的“近场平面圆盘假设（神经元尺寸远小于电极直径 $2r$）”在宏电极（直径 $1\text{–}3\text{ mm}$）上成立；但微电极针尖特征尺寸仅 $15\text{–}25\,\mu\text{m}$，与单个锥体神经元胞体（$\sim 20\,\mu\text{m}$）处于同一空间尺度！相对于距离针尖 $30\text{–}100\,\mu\text{m}$ 的皮层神经元，微电极从一开始就表现为三维球对称**点电流源（$J(R) = \frac{I}{4\pi R^2}$）**，组织内的电场强度完全由绝对电流 $I$ 与绝对电荷 $Q$ 决定，再缩小电极面积并不会减小周围神经元的过度兴奋损伤半径！
2. **电化学容量饱和击穿水窗**：如上所算，$3,354\,\mu\text{C/cm}^2$ 早已将常规铂铱电极（$\text{CIC} \approx 100\,\mu\text{C/cm}^2$）甚至许多薄层氧化铱电极直接推入剧烈水电解与铂溶解区！

### 皮层内微电极（ICMS）的现代离散安全准则：
根据 McCreery et al. (2010) 猫运动皮层慢性微刺激组织学研究与 Cogan et al. (2016) 权威综述，以及人类 S1 人工触觉临床试验（Flesher et al., 2016; Hughes et al., 2021）的工程实践，当 $A < 2000\,\mu\text{m}^2$ 时，必须抛弃单一斜率 $-1$ 的 Shannon 外推线，改用**独立离散上界联锁（Discrete Microelectrode Ceilings）**：
- **慢性无组织学损伤严格电荷红线**：**$Q \le 4.0\text{ nC/phase}$（即 $0.004\,\mu\text{C/phase}$）**！
  - 例如在标准脉宽 $T_{\text{pw}} = 200\,\mu\text{s}$ 下，$I = \frac{4.0\text{ nC}}{200\,\mu\text{s}} = \mathbf{20\,\mu\text{A}}$（人类 S1 单通道触觉感知阈值通常仅需 $10\text{–}30\,\mu\text{A}$，恰好安全落在此区间内！）；若电流提高至 $I = 100\,\mu\text{A}$，欲严守 $4.0\text{ nC}$ 红线则单相脉宽须收窄至 $T_{\text{pw}} \le 40\,\mu\text{s}$（而在部分获批 FDA IDE 的短期/间歇人类 S1 试验中，单通道绝对硬件电流上限锁死在 **$I_{\max} \le 100\,\mu\text{A}$ @ $T_{\text{pw}} = 200\,\mu\text{s}$ [即绝对极限 $20\text{ nC}$]**，并严格限制脉冲串占空比与同时刺激的相邻通道数以防空间电场叠加）。
- **刺激脉冲频率（Frequency）与占空比（Duty Cycle）隐形维度**：Shannon 原始公式中完全没有出现脉冲重复频率 $f_{\text{stim}}$！但 McCreery 团队证明，在完全相同的单发 $(Q, D)$ 下，$50\text{ Hz}$ 连续刺激安全无损的参数若飙升到 $300\text{–}500\text{ Hz}$ 长时间无间歇轰击，同样会诱发重度兴奋毒性损伤！因此工业级安全监控器还必须同时限制最大刺激频率（如 ICMS 常限 $f_{\text{stim}} \le 300\text{ Hz}$）与最大连续脉冲串占空比（如每刺激 $1\text{ s}$ 强制间歇或滑动时间窗平均电荷率封顶）。

> 💡 **求职项目灵感火花（Portfolio Spark）**：  
> 做一个可视化的 **「Bi-BCI Stimulation Waveform & Compliance Studio」**：输入任意电极材质（光滑 Pt、多孔 TiN、SIROF $\text{IrO}_x$、PEDOT:PSS）、面积 $A$ 与双相非对称波形（例如阴极强短脉冲 $-60\,\mu\text{A} \times 100\,\mu\text{s}$ 激活神经元 + 阳极弱长脉冲 $+15\,\mu\text{A} \times 400\,\mu\text{s}$ 慢速温和回收电荷），实时数值积分 Randles 电路画出**界面双电层真实极化电位 $V_{\text{elec}}(t)$ 是否撞上 $[-0.6\text{ V}, +0.8\text{ V}]$ 水窗**、刺激器输出端所需的**最小电源轨依从电压（Compliance Voltage $V_{\text{comp}} = I(R_s + T_{\text{pw}}/C_{\text{dl}})$）**，并在 $(Q, D)$ 双对数相图上实时点亮当前工作点！对于做神经调控芯片固件与闭环刺激算法的岗位，这就是满分实战名片。

---

## 五、Day 4 核心小结与课后练习指引

- **今日核心收获**：
  1. 贯通了电刺激界面的三大电荷传递机制（双电层电容充放电、$\text{IrO}_x$ 可逆氧化还原、越过 $[-0.6\text{ V}, +0.8\text{ V}]$ 水窗后的不可逆电解产气与重金属离子溶出毒性）。
  2. 从圆盘电极边缘电流密度奇异集中公式 $J(\rho) = \frac{I}{2\pi r\sqrt{r^2 - \rho^2}}$ 理解了为何单控 $Q$ 或单控 $D$ 均会失效，熟练掌握了 **Shannon (1992) 方程** $\log_{10}(D) = k - \log_{10}(Q)$（$k \approx 1.5\text{–}1.85$）及其严苛的 $\mu\text{C}$ 与 $\text{cm}^2$ 单位制。
  3. 深刻掌握了 **Cogan et al. (2016) 微电极边界定律**：在 $A < 2000\,\mu\text{m}^2$ 的皮层内微电极点源区，Shannon 外推失效，必须执行 $Q \le 4.0\text{ nC/phase}$、$I \le 100\,\mu\text{A}$、净电荷积分清零及占空比/频率多重独立硬联锁。

- **今日课后任务**（详见 [Week11_Daily_Exercises.md](../exercises/Week11_Daily_Exercises.md) **Day 4 习题组 Q4.1 – Q4.3**）：
  - **Q4.1**：临床 DBS 圆柱环形宏电极 vs. ECoG 圆盘电极的 Shannon $k$ 值与 Medtronic $30\,\mu\text{C/cm}^2$ 红线定量核算。
  - **Q4.2**：微电极失效定量对比——证明对于 $A = 400\,\mu\text{m}^2$ 的 S1 微电极，盲套 $k=1.75$ 算出的电荷密度超出光滑铂水窗极限多少倍，并重算符合 $4\text{ nC/phase}$ 与 SIROF 容量的安全脉宽区间。
  - **Q4.3**：恒流刺激器高压供电轨依从电压（Compliance Voltage）电路设计——给定电极串联电阻 $R_s = 50\text{ k}\Omega$ 与双电层电容 $C_{\text{dl}} = 5\text{ nF}$，计算输出 $80\,\mu\text{A}, 200\,\mu\text{s}$ 脉冲所需的最低正负模拟电源轨电压。
