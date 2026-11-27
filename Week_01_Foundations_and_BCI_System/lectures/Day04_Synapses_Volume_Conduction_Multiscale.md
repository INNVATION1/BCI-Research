# 第 1 周 · Day 4 讲义：突触传递、容积导体准静态物理与多尺度神经信号同源性

> **预计学习时间**：2.0 小时  
> **前置基础**：电磁场基础（静电场电势、电流连续性方程、偶极子）、线性代数矩阵乘法  
> **核心学术参考**：Nunez & Srinivasan (2006), *Electric Fields of the Brain* (2nd ed.); Buzsáki, G., Anastassiou, C. A., & Koch, C. (2012), "The origin of extracellular fields and currents — EEG, ECoG, LFP and spikes", *Nature Reviews Neuroscience*, 13(6), 407–420; Plonsey & Heppner (1967), *Bulletin of Mathematical Biophysics*.

---

## 一、突触传递动力学：神经元之间如何进行“数模转换”？

Day 3 我们看到，动作电位在轴突上是高度标准化的数字脉冲（Spike）；但当轴突末梢连接到下一个神经元的树突或胞体时，绝大多数哺乳动物皮层连接采用**化学突触（Chemical Synapse）**完成“数字脉冲 $\rightarrow$ 化学递质浓度 $\rightarrow$ 模拟分级跨膜电流”的转换：

1. **突触前释放**：动作电位抵达轴突终扣（Bouton）$\rightarrow$ 电压门控 $\text{Ca}^{2+}$ 通道开启，$\text{Ca}^{2+}$ 内流触发突触囊泡向宽约 $20\text{–}40\text{ nm}$ 的突触间隙胞吐释放神经递质（约耗时 $0.5\text{–}1.0\text{ ms}$ 突触延搁）。
2. **突触后电位（Postsynaptic Potentials, PSPs）的两大阵营**：
   - **兴奋性突触后电位（EPSP）**：主要由**谷氨酸（Glutamate）**激活突触后膜上的 **AMPA 受体**（快动力学，持续约 $5\text{–}15\text{ ms}$）与 **NMDA 受体**（慢动力学，受电压依赖性 $\text{Mg}^{2+}$ 阻断调控，持续约 $50\text{–}150\text{ ms}$，是突触可塑性 LTP 的核心分子开关）。开启后允许 $\text{Na}^+$（及少量 $\text{Ca}^{2+}$）内流，反转电位 $E_{\text{exc}} \approx 0\text{ mV}$，使胞内去极化。
   - **抑制性突触后电位（IPSP）**：主要由 **$\gamma$-氨基丁酸（GABA）**激活 **$\text{GABA}_\text{A}$ 受体**（离子型 $\text{Cl}^-$ 通道，$E_{\text{Cl}} \approx -70 \sim -80\text{ mV}$，快抑制）或 **$\text{GABA}_\text{B}$ 受体**（代谢型偶联 $\text{K}^+$ 通道，$E_{\text{K}} \approx -90\text{ mV}$，慢超极化）。

---

## 二、BCI 面试第一物理必考题：为什么头皮 EEG 主要反映突触后电位，而不是动作电位？

初学脑机接口的同学常有一个直觉误区：“动作电位跨膜电压变化高达 $100\text{ mV}$，而单个 EPSP 只有 $0.2\text{–}1\text{ mV}$，那头皮上测到的脑电肯定主要是动作电位的叠加吧？”

**恰恰相反！头皮 EEG 几乎 100% 来自大脑皮层成千上万个平行排列锥体神经元的同步突触后电位（EPSP/IPSP），几乎完全看不到单个神经元的动作电位！** 其严格物理原因有三点：

### 1. 时间叠加窗口相差一个数量级（Temporal Summation Window）
- **动作电位**持续仅 **$1\text{–}2\text{ ms}$** 且呈正负双相快速翻转。如果两个神经元放电时刻仅相差 $0.8\text{ ms}$，甲的正相恰好撞上乙的负相，在远场直接**相消干涉归零**！除非上万个神经元在亚毫秒（$< 0.5\text{ ms}$）精度上严格齐射，否则无法有效叠加。
- **突触后电位（PSP）**是单相慢波，持续长达 **$10\text{–}100\text{ ms}$**。即使一万个锥体神经元的突触输入存在 $5\text{–}15\text{ ms}$ 的时间抖动，它们的电势依然同号线性叠加！

### 2. 空间多极子远场衰减率差异（偶极子 $1/r^2$ vs. 四极子 $1/r^3$）
为了构成闭合电流回路（基尔霍夫电流连续性定律），跨膜电流从一处流入胞内，必然同时从同一神经元的另一处流回胞外：
- **锥体神经元顶树突兴奋性突触输入 $\rightarrow$ 宏观电流偶极子（Current Dipole）**：
  当浅层（L1/L2）顶树突发生兴奋性突触内流时，大量正离子从胞外涌入树突内，使树突周围胞外局部缺正电荷，形成**电流汇（Current Sink，胞外负电势）**；由于细胞膜电容与胞质导通，被动回路电流从深层（L5）胞体流回胞外，形成**电流源（Current Source，胞外正电势）**。源与汇相距 $d \approx 0.5\text{–}1.5\text{ mm}$，构成一个轴向垂直于皮层表面的**电偶极子 $\mathbf{p} = I \mathbf{d}$**。在均匀导电介质远场（$r \gg d$），偶极子电势按距离平方反比衰减：
  $$\Phi_{\text{dipole}}(\mathbf{r}) = \frac{\mathbf{p} \cdot \hat{\mathbf{r}}}{4\pi \sigma r^2} \propto \frac{1}{r^2}$$
- **沿轴突传播的动作电位 $\rightarrow$ 电流四极子（Current Quadrupole）**：
  动作电位在轴突某点去极化内流（中间为汇 Sink），其前后两侧轴突段同时向外流出回路电流（两侧均为源 Source：$\text{Source} \leftarrow \text{Sink} \rightarrow \text{Source}$），等价于**两个方向完全相反、背靠背紧贴的电偶极子**！在毫米之外的远场，两个反向偶极子一阶项互相抵消，剩余四极子项按距离立方甚至更高阶快速衰减：
  $$\Phi_{\text{quadrupole}}(\mathbf{r}) \propto \frac{1}{r^3}$$
  因此，单个神经元胞体动作电位的有效探测半径通常只有 **$50\text{–}150\,\mu\text{m}$**！这就是为什么只有把微电极尖端直接插进皮层灰质贴近第 V 层胞体，才能录到清晰的 Single-Unit Spike！

### 3. 树突电缆电容与胞外局部微环境的低通效应
高频千赫兹脉冲电流更容易通过细胞膜电容局部旁路闭合，偶极矩有效臂长极短；而低频慢变的突触电流可以沿顶树突传播更长距离，形成大臂长宏观偶极矩。据 Nunez & Srinivasan (2006) 估算，要在头皮产生可被稳定检测的几十微伏 EEG 节律，需要一块面积约 **$6\text{ cm}^2$**（包含约 $10^7 \sim 10^8$ 个神经元，其中至少 $1\%\text{–}10\%$ 同步活动）的皮层斑块协同振荡！

> **深层洞见：头皮 EEG 的正负号并不直接代表兴奋还是抑制！**  
> 请用源-汇偶极子思考以下两种情况，它们在头皮电极产生**完全相同的表面负电位**：
> - 情况 A：**浅层（L1/L2）顶树突发生兴奋性输入（EPSP）** $\rightarrow$ 浅层为汇（负），深层胞体为源（正）$\rightarrow$ 头皮侧靠近负端，测得负波。
> - 情况 B：**深层（L5）胞体周围发生抑制性输入（IPSP）** $\rightarrow$ 深层胞体为源（正），浅层顶树突被动回流为汇（负）$\rightarrow$ 偶极子极性与情况 A 完全一致，头皮同样测得负波！
> 所以，切忌望文生义地认为“EEG 正波 = 兴奋，负波 = 抑制”！极性取决于**突触所在的皮层深度 × 兴奋/抑制类型 × 皮层沟回折叠朝向**三者的共同乘积。

---

## 三、容积导体理论（Volume Conduction）与导出场矩阵 $L$：连接物理与所有解码算法的桥梁！

对于具备 EE 背景的你，下面这个推导将一次性打通整个脑机接口信号处理的任督二脉！

### 1. 生物组织中的准静态麦克斯韦近似（Quasi-Static Approximation）
在所有脑机接口关注的电生理频段（$0\text{ Hz} < f < 10\text{ kHz}$）内，脑组织的电磁波长高达数万公里，且电导电流远大于介电位移电流（$\sigma \gg 2\pi f \varepsilon$，Plonsey & Heppner, 1967）。因此：
1. 磁场感应项 $\frac{\partial \mathbf{B}}{\partial t} \approx 0 \implies \nabla \times \mathbf{E} = 0 \implies \mathbf{E}(\mathbf{r}, t) = -\nabla \Phi(\mathbf{r}, t)$（电场可严格表示为标量电势梯度，**电磁传播相位延迟完全为零**！）。
2. 将总电流密度分解为背景欧姆容积传导电流 $\sigma(\mathbf{r})\mathbf{E}$ 与神经元跨膜主动源电流密度 $\mathbf{J}_s(\mathbf{r}, t)$，由电荷守恒 $\nabla \cdot \mathbf{J}_{\text{total}} = 0$ 得**非均匀各向异性泊松方程**：

$$\nabla \cdot \big( \sigma(\mathbf{r}) \nabla \Phi(\mathbf{r}, t) \big) = \nabla \cdot \mathbf{J}_s(\mathbf{r}, t)$$

### 2. 导出场矩阵（Leadfield Matrix）与线性空间混叠方程
仔细观察上面的偏微分方程：**方程左边算子 $\nabla \cdot (\sigma(\mathbf{r})\nabla (\cdot))$ 是纯空间线性微分算子，完全不含时间导数 $\frac{\partial}{\partial t}$！**

这意味着：设脑内存在 $M$ 个等效神经电流偶极子源，其时刻 $t$ 的强度向量为 $\mathbf{s}(t) \in \mathbb{R}^M$；我们在头皮或皮层布置 $C$ 个电极测量电势向量 $\mathbf{x}(t) \in \mathbb{R}^C$（叠加传感器加性噪声 $\mathbf{n}(t)$）。根据线性偏微分方程叠加原理，任意时刻 $t$ 必有**无时延瞬时线性混合关系**：

$$\mathbf{x}(t) = L \, \mathbf{s}(t) + \mathbf{n}(t)$$

其中 $L \in \mathbb{R}^{C \times M}$ 称为**正向导出场矩阵（Forward Leadfield Matrix / Gain Matrix）**，仅由头模几何与各层电导率（脑、脑脊液、颅骨、头皮）决定！

> **算法顿悟时刻（请务必反复品味这一条！）**：  
> - **正向问题（Forward Problem）**：已知源 $\mathbf{s}(t)$ 和头模型（球模型或边界元 BEM / 有限元 FEM），求电极信号 $\mathbf{x}(t) = L\mathbf{s}(t)$ —— 唯一适定。
> - **逆向溯源问题（Inverse Source Localization）**：已知头皮 $C = 64$ 个电极信号 $\mathbf{x}(t)$，反推脑内 $M = 10,000$ 个皮层网格源 $\mathbf{s}(t)$ —— 极度欠定（Ill-Posed，$M \gg C$），需加最小范数（MNE / sLORETA）正则先验。
> - **BCI 空间滤波（Spatial Filtering —— 第 2、4、5 周所有核心算法的共同物理本质！）**：  
>   BCI 解码并不需要恢复全部 10,000 个脑源，只需要找到一组线性空间权重矩阵 $W \in \mathbb{R}^{C \times K}$（$K \ll C$）：
>   $$\hat{\mathbf{z}}(t) = W^\top \mathbf{x}(t) = (W^\top L)\mathbf{s}(t) + W^\top \mathbf{n}(t)$$
>   使得投影后的虚拟通道对**目标脑源（如左/右手 M1 源）增益最大**，同时对**背景脑噪声与眼电/肌电干扰源置零（空间波束成形 Spatial Beamforming / Null-Steering！）**！  
>   无论是第 2 周的 **ICA**、第 4 周的 **CSP / TRCA / xDAWN**，还是第 5 周 **EEGNet 的 Depthwise Spatial Conv 层**，在物理本质上全部都是在用不同统计准则学习这个空间解混矩阵 $W^\top$！

---

## 四、多尺度电生理信号定量全景对照表（硬核工程查阅表）

下表汇总了从单细胞内到头皮外的全谱系电生理信号定量参数（均经经典文献严格核对），是硬件放大器增益设计、ADC 位数选型与算法滤波频带设定的直接依据：

| 测量模态 | 电极位置与典型尺寸 | 典型峰峰值幅度 | 核心分析频带 | 最低推荐采样率 | 空间整合尺度 | 核心生理起源 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **膜片钳 / 胞内记录**<br>(Intracellular) | 玻璃微电极刺入单个细胞膜内（尖端 $< 1\,\mu\text{m}$） | $70\text{–}110\text{ mV}$（AP）<br>$0.5\text{–}20\text{ mV}$（PSP） | DC – $10\text{ kHz}$ | $20\text{–}50\text{ kHz}$ | 单个神经元（$1$ cell） | 跨膜真实电位 $V_m$（主要限实验室离体/动物急性研究） |
| **皮层内单神经元脉冲**<br>(Single-Unit Spike, SUA) | 穿透微电极贴近胞体（接触点直径 $10\text{–}30\,\mu\text{m}$） | **$50\text{–}500\,\mu\text{V}$**<br>（极近大锥体细胞可达 $\sim 1\text{ mV}$） | **$300\text{–}6000\text{ Hz}$** | **$20\text{–}30\text{ kHz}$** | 电极尖端周围 **$50\text{–}140\,\mu\text{m}$** 球域内 $1\text{–}$数个神经元 | 胞体与近端树突动作电位跨膜电流的一阶时间导数近似（胞外负峰对应快钠内流峰值！） |
| **脉冲频带功率**<br>(Spiking-Band Power, SBP) | 同皮层内微电极 | $10\text{–}200\,\mu\text{V}$ | **$300\text{–}1000\text{ Hz}$** | **$2\text{ kHz}$** 即可 | 局部单/多神经元脉冲低频包络主导 | 动作电位主能量频段（Nason et al., 2020 证明可省去 $90\%$ 采样传输功耗） |
| **局部场电位**<br>(Local Field Potential, LFP) | 同皮层内微电极或深部 SEEG 触点 | **$0.2\text{–}2\text{ mV}$**（$200\text{–}2000\,\mu\text{V}$） | **$0.5\text{–}300\text{ Hz}$** | $1\text{–}2\text{ kHz}$ | 电极周围 **$0.25\text{–}3\text{ mm}$** 内数千至数万突触 | 局部神经元群体同步突触电流（EPSP/IPSP）与慢钙波、后超极化之和 |
| **皮层脑电图**<br>(ECoG / $\mu$ECoG) | 硬膜下或硬膜外贴片电极（直径 $0.1\text{–}4\text{ mm}$） | **$50\text{–}1000\,\mu\text{V}$**（$0.05\text{–}1\text{ mV}$） | **$0.5\text{–}200+\text{ Hz}$**（重点关注 **70–150 Hz High-$\gamma$**） | $1\text{–}4\text{ kHz}$ | $\mu$ECoG $\sim 0.5\text{–}1\text{ mm}$；常规 ECoG $\sim 3\text{–}5\text{ mm}$ | 皮层表层柱状群体突触电位及高频局部异步脉冲群体宽带辐射（High-$\gamma$ 与局部发放率高度正相关！） |
| **头皮脑电图**<br>(Scalp EEG) | 头皮表面银/氯化银湿电极或干电极（直径 $4\text{–}10\text{ mm}$） | **$10\text{–}100\,\mu\text{V}$**<br>（诱发 ERP 仅 **$1\text{–}10\,\mu\text{V}$**！） | **$0.5\text{–}45\text{ Hz}$**<br>（$>50\text{ Hz}$ 信噪比极低且受头皮 EMG 主导） | $250\text{–}1000\text{ Hz}$ | **$2\text{–}5\text{ cm}$** 宏观皮层片区（$\sim 10^7$ 神经元） | 经低电导率颅骨空间低通滤波后的径向平行锥体细胞大面积同步 PSP |

### 头皮 EEG 与 LFP 的五大经典生理节律频段（国际临床与工程通用约定）

1. **Delta（$\delta$，$0.5\text{–}4\text{ Hz}$）**：深睡眠（慢波睡眠 N3 期）主导；清醒成人若局部持续高幅 $\delta$ 波常提示皮层病灶，**同时在 BCI 中极易与眨眼、眼球运动、出汗及运动引起的亚赫兹低频漂移混叠**（注意：连续三维手臂运动皮层低频局部运动电位 LMP 也位于 $0.5\text{–}4\text{ Hz}$！）。
2. **Theta（$\theta$，$4\text{–}8\text{ Hz}$）**：额中线 $\theta$（`Fz`）与工作记忆负荷、认知专注及错误监控高度相关；海马体 $\theta$ 节律是空间导航与记忆编码的核心时钟。
3. **Alpha（$\alpha$）与感觉运动 Mu（$\mu$）节律（$8\text{–}13\text{ Hz}$）**：
   - **枕叶视觉 Alpha（`O1/Oz/O2`）**：人类头皮最显著的节律！安静闭眼（Eyes Closed）时幅值暴涨（可达 $30\text{–}80\,\mu\text{V}$，即 **Berger 效应**——1924 年人类首次记录到 EEG 时的发现！），一睁眼接收视觉输入立即被抑制（Alpha Blocking）。**硬件调试妙用**：刚焊好一块脑电采集板，怎么最快验证它测到的是真脑电而不是电路白噪声？让同事贴上 `Oz` 导联“睁眼 10 秒—闭眼 10 秒”，看功率谱 $10\text{ Hz}$ 是否立刻蹿起一座尖峰！
   - **中央区感觉运动 Mu 节律（`C3/C4`）**：频段同样在 $8\text{–}13\text{ Hz}$（因早期波形呈拱门梳状类似希腊字母 $\mu$ 得名），肢体静止放松时幅值高，一旦**实际运动或想象对侧手运动**，对应半球 $\mu$ 节律立即发生**事件相关去同步（ERD，幅值衰减）**！
4. **Beta（$\beta$，$13\text{–}30\text{ Hz}$）**：与运动皮层主动姿势维持及感觉运动抑制控制紧密耦合；运动期间出现 $\beta$-ERD，而在**运动停止后的 $0.5\text{–}1.5\text{ s}$ 内会出现强烈的 $\beta$ 能量反跳升高（Post-Movement Beta Rebound, $\beta$-ERS）**——这是异步运动 BCI 检测“动作结束指令”的极佳特征！
5. **Gamma（$\gamma$，$> 30\text{ Hz}$；常细分为 Low-$\gamma$ $30\text{–}70\text{ Hz}$ 与 High-$\gamma$ $70\text{–}200\text{ Hz}$）**：局部神经回路高时间精度计算与跨区绑定标志。在颅内 **ECoG / SEEG** 中，$70\text{–}150\text{ Hz}$ High-Gamma 是空间定位最锐利、与局部脉冲发放率相关性最强的黄金频段；但在**头皮 EEG** 中，除视觉稳态闪烁高频谐波外，头皮 $> 30\text{ Hz}$ 频段被额肌/颞肌/颈肌微弱紧张产生的宽带肌电（EMG）严重污染，离线分析绝不可轻信头皮高频信号为纯皮层源！

---

## 五、Day 4 核心小结与课后练习指引

- **今日核心收获**：
  1. 从时间窗口（$10\text{–}100\text{ ms}$ vs. $1\text{ ms}$）与空间多极展开（偶极子 $1/r^2$ vs. 四极子 $1/r^3$）彻底证清楚了为何头皮 EEG 主导源是平行锥体细胞群的同步突触后电位。
  2. 从准静态泊松方程推导出瞬时线性混合方程 $\mathbf{x}(t) = L\mathbf{s}(t) + \mathbf{n}(t)$，建立了“空间滤波 = 阵列波束成形反演”的统一理论高度。
  3. 熟记了 SUA、SBP、LFP、ECoG、EEG 的幅值、频带与采样率工程参数，以及“闭眼枕叶 10 Hz Alpha 暴涨”这一硬件真伪核验金招。

- **今日课后任务**（详见 [Week01_Daily_Exercises.md](../exercises/Week01_Daily_Exercises.md) **Day 4 习题组 Q4.1 – Q4.3**）：
  - **Q4.1**：信噪比叠加定律证明——证明当 $N$ 个神经元信号完全相干同步同相叠加时幅值正比于 $N$，而异步独立随机叠加时均方根幅值仅正比于 $\sqrt{N}$，定量算清 $1\%$ 同步神经元如何主导 $99\%$ 异步背景！
  - **Q4.2**：硬件真伪验收实战题——你入职一家 BCI 初创公司，硬件组交给你一块新打样的 8 导干电极采集板，要求你在不借助昂贵脑电模拟信号发生器的情况下，在 30 分钟内设计三步真人实测验证链路真的采到了生理脑电。
  - **Q4.3**：为什么高密度 ECoG 的 High-Gamma（$70\text{–}150\text{ Hz}$）比低频 $\mu/\beta$（$8\text{–}30\text{ Hz}$）能实现手指级别（五指独立区分）的高空间特异性？
