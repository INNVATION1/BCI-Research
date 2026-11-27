# 第 1 周 · Day 3 讲义：细胞膜等效电路、热力学平衡电位与 Hodgkin-Huxley 非线性动力学模型

> **预计学习时间**：2.0 小时  
> **前置基础**：电路原理（基尔霍夫电流定律 KCL、并联 $RC$ 一阶暂态电路）、常微分方程基础  
> **核心学术参考**：Hodgkin, A. L., & Huxley, A. F. (1952), *The Journal of Physiology*, 117(4), 500–544; Dayan & Abbott (2001), *Theoretical Neuroscience*, Ch. 5; Kandel et al. (2021), *Principles of Neural Science*, Ch. 6–7.

---

## 一、用电子工程（EE）第一性原理看神经元细胞膜

如果你打开任何一本生理学教材感到满眼分子名词无从下手，请切换回你最熟悉的 **模拟电路视角**：**一个神经元本质上就是由绝缘磷脂双分子层电容、受电压/配体调控的非线性可变电导（离子通道）以及直流恒流源（离子泵）组成的有源非线性分布参数电路！**

### 1. 为什么全宇宙几乎所有生物细胞膜的比电容都是 $C_m \approx 1.0\,\mu\text{F/cm}^2$？
细胞膜的骨架是**磷脂双分子层（Lipid Bilayer）**：两层亲水磷酸头部夹着一层厚约 $d \approx 2.7\text{–}3.0\text{ nm}$ 的疏水烃链绝缘内核（相对介电常数 $\varepsilon_r \approx 2.5\text{–}3.0$），内外两侧分别是高导电性的细胞内液（胞质）与细胞外液（盐溶液）。

这在物理上就是一个标准的**平行板电容器**！直接代入电磁学平行板单位面积电容公式（真空介电常数 $\varepsilon_0 = 8.854 \times 10^{-12}\text{ F/m}$）：

$$C_m = \frac{C}{A} = \frac{\varepsilon_0 \varepsilon_r}{d} \approx \frac{8.854 \times 10^{-12}\text{ F/m} \times 3.0}{2.7 \times 10^{-9}\text{ m}} \approx 0.98 \times 10^{-2}\text{ F/m}^2 = \mathbf{0.98\,\mu\text{F/cm}^2 \approx 1.0\,\mu\text{F/cm}^2}$$

> **EE 物理直觉**：因为纳米级绝缘层 $d$ 极薄，生物膜具备惊人的高比电容！这也是细胞膜天然成为一个**生理低通滤波器**的物理根源。

### 2. 膜电位符号约定与离子浓度梯度
电生理学统一规定细胞外参考电位 $\Phi_{\text{out}} = 0$，**跨膜电位（Membrane Potential）**定义为细胞内减去细胞外：

$$V_m = \Phi_{\text{in}} - \Phi_{\text{out}}$$

在哺乳动物神经元静息状态下，$V_{\text{rest}} \approx -65\text{ mV} \sim -75\text{ mV}$（胞内相对胞外为负）。相关术语必须精准掌握：
- **去极化（Depolarization）**：$V_m$ 向正方向上升（极化程度减小，如从 $-70\text{ mV}$ 升至 $-50\text{ mV}$ 或 $+30\text{ mV}$），趋向兴奋触发。
- **超极化（Hyperpolarization）**：$V_m$ 比静息电位更负（如从 $-70\text{ mV}$ 降至 $-85\text{ mV}$），抑制神经元放电。
- **复极化（Repolarization）**：动作电位达到峰值后回落至静息电位的过程。

是什么维持了膜两侧悬殊的离子浓度差？是嵌在膜上的 **钠钾泵（$\text{Na}^+/\text{K}^+$-ATPase）**：每消耗 1 分子 ATP，逆浓度梯度向胞外泵出 **3 个 $\text{Na}^+$**，同时向胞内泵入 **2 个 $\text{K}^+$**（相当于电路中持续给电池充电的生电性直流源）。哺乳动物神经元典型浓度梯度如下表所示：

| 离子种类 | 胞内浓度 $[X]_{\text{in}}$ (mM) | 胞外浓度 $[X]_{\text{out}}$ (mM) | 化合价 $z$ | 生理体温 $37^\circ\text{C}$ 下 Nernst 平衡电位 $E_X$ |
| :--- | :---: | :---: | :---: | :---: |
| **钾离子 $\text{K}^+$** | $\sim 140$ | $\sim 4\text{–}5$ | $+1$ | $\approx -89\text{ mV} \sim -95\text{ mV}$（枪乌贼轴突约 $-77\text{ mV}$） |
| **钠离子 $\text{Na}^+$** | $\sim 12\text{–}15$ | $\sim 145$ | $+1$ | $\approx +60\text{ mV} \sim +67\text{ mV}$（枪乌贼轴突约 $+50\text{ mV}$） |
| **氯离子 $\text{Cl}^-$** | $\sim 4\text{–}10$ | $\sim 110$ | $-1$ | $\approx -64\text{ mV} \sim -89\text{ mV}$ |
| **钙离子 $\text{Ca}^{2+}$** | $\sim 10^{-4}$（$100\text{ nM}$） | $\sim 1.5\text{–}2.0$ | $+2$ | $\approx +125\text{ mV} \sim +130\text{ mV}$ |

---

## 二、热力学平衡电位（Nernst 方程）与多离子稳态电位（GHK 方程）

### 1. 单一离子通道开启时的平衡态：Nernst 方程
假设细胞膜上**只对钾离子 $\text{K}^+$ 通透**。由于 $[\text{K}^+]_{\text{in}} \gg [\text{K}^+]_{\text{out}}$，化学扩散力驱动 $\text{K}^+$ 向胞外扩散；但随着带正电的 $\text{K}^+$ 离开胞内，胞内留下无法穿膜的有机负离子，形成**内负外正的跨膜电场**，反过来把 $\text{K}^+$ 往胞内拉。

当**化学浓度梯度驱动的扩散通量**与**电场力驱动的漂移通量**严格大小相等、方向相反（电化学势差 $\Delta \mu_X = RT \ln\frac{[X]_{\text{in}}}{[X]_{\text{out}}} + z F V_m = 0$，即能斯特-普朗克方程净电流为零）时，跨膜电压达到该离子的**平衡电位（反转电位 Reversal Potential）$E_X$**：

$$E_X = \frac{RT}{zF} \ln \left( \frac{[X]_{\text{out}}}{[X]_{\text{in}}} \right) = \frac{2.3026 \, RT}{zF} \log_{10} \left( \frac{[X]_{\text{out}}}{[X]_{\text{in}}} \right)$$

其中物理常数为：
- 理想气体常数 $R = 8.3145\text{ J}\cdot\text{mol}^{-1}\cdot\text{K}^{-1}$
- 法拉第常数 $F = 96485\text{ C}\cdot\text{mol}^{-1}$
- 人体核心绝对温度 $T = 37^\circ\text{C} = 310.15\text{ K}$ 时，热电压 $V_T = \frac{RT}{F} = 26.73\text{ mV}$，常用对数系数为 **$61.5\text{ mV} / z$**（室温 $20^\circ\text{C}$ 时约为 $58.2\text{ mV} / z$）。

> **为什么平衡电位又叫“反转电位（Reversal Potential）”？**  
> 在等效电路中，$E_X$ 就是串联在离子电导 $g_X$ 支路上的理想直流电压源（戴维南等效电动势），该离子通道的欧姆驱动电流密度为：
> $$I_X = g_X (V_m - E_X)$$
> （电生理标准符号约定：**正离子外流或负离子内流定义为正向外向电流 $I_X > 0$**，使膜超极化；**正离子内流定义为负向内向电流 $I_X < 0$**，使膜去极化）。当膜电位 $V_m$ 跨过 $E_X$ 时，驱动力 $(V_m - E_X)$ 变号，离子流方向发生反转！

### 2. 多离子共存时的静息膜电位：Goldman-Hodgkin-Katz（GHK）电压方程
真实细胞膜同时对 $\text{K}^+$、$\text{Na}^+$、$\text{Cl}^-$ 具有非零通透性（记渗透率分别为 $P_{\text{K}}, P_{\text{Na}}, P_{\text{Cl}}$）。在匀强跨膜电场假设下积分能斯特-普朗克漂移扩散方程，令总跨膜净电流 $I_{\text{K}} + I_{\text{Na}} + I_{\text{Cl}} = 0$，可得 **GHK 电压方程**（注意 $\text{Cl}^-$ 带 $-1$ 价负电，其胞内外浓度在分子分母中的位置与正离子相反！）：

$$V_m = \frac{RT}{F} \ln \left( \frac{P_{\text{K}}[\text{K}^+]_{\text{out}} + P_{\text{Na}}[\text{Na}^+]_{\text{out}} + P_{\text{Cl}}[\text{Cl}^-]_{\text{in}}}{P_{\text{K}}[\text{K}^+]_{\text{in}} + P_{\text{Na}}[\text{Na}^+]_{\text{in}} + P_{\text{Cl}}[\text{Cl}^-]_{\text{out}}} \right)$$

- **静息态**：静息钾漏通道大量开放，$P_{\text{K}} : P_{\text{Na}} : P_{\text{Cl}} \approx 1.0 : 0.04 : 0.45$，$P_{\text{K}}$ 占绝对主导，但由于少量 $\text{Na}^+$ 内漏（$P_{\text{Na}} = 0.04$），将静息电位从纯 $E_{\text{K}} \approx -90\text{ mV}$ 略微拉高至 **$V_{\text{rest}} \approx -70\text{ mV}$**。
- **动作电位峰值态**：电压门控钠通道雪崩式打开，瞬时渗透率突变为 $P_{\text{K}} : P_{\text{Na}} : P_{\text{Cl}} \approx 1.0 : 20 : 0.45$，$V_m$ 迅速冲向接近 $E_{\text{Na}}$ 的 **$+30 \sim +40\text{ mV}$**！

---

## 三、被动膜电路特性：时间常数 $\tau_m$ 与空间常数 $\lambda$

在未达到动作电位触发阈值的微弱输入下，局部细胞膜就是一阶并联 $RC$ 电路。设单位面积膜电容为 $C_m$（$\mu\text{F/cm}^2$），单位面积静息膜电阻为 $R_m = 1/g_{\text{rest}}$（$\Omega\cdot\text{cm}^2$），注入阶跃外电流密度 $I_{\text{ext}}$：

$$C_m \frac{dV_m}{dt} + \frac{V_m - V_{\text{rest}}}{R_m} = I_{\text{ext}} \implies V_m(t) = V_{\text{rest}} + R_m I_{\text{ext}} \left(1 - e^{-t / \tau_m}\right)$$

1. **膜时间常数（Membrane Time Constant）$\tau_m = R_m C_m$**：
   皮层神经元典型值 $\tau_m \approx 10\text{–}30\text{ ms}$。这意味着神经元对突触输入天然具备**时间积分（Temporal Integration）**能力：若两个兴奋性输入间隔小于 $\tau_m$（例如间隔 $5\text{ ms}$），前一次去极化尚未衰减完，后一次输入就能叠加冲过放电阈值！
2. **被动电缆空间常数（Cable Length Constant）$\lambda = \sqrt{\frac{r_m}{r_i}}$**：
   其中 $r_m$ 为单位长度跨膜漏电阻，$r_i$ 为单位长度胞质轴向内阻。若树突或轴突纯粹是无源电缆（类似海底长距离损耗同轴线），电压沿轴向呈指数衰减 $V(x) = V_0 e^{-x/\lambda}$，而无髓鞘细纤维的 $\lambda$ 仅有 **$0.1\text{–}1\text{ mm}$**！要将大脑运动皮层的指令无衰减地传到 1 米外的脊髓腰段控制脚趾，大自然演化出了数字中继再生机制——**动作电位（Action Potential / Spike）**与包裹髓鞘的跳跃式传导（Saltatory Conduction，传导速度高达 $50\text{–}120\text{ m/s}$）。

---

## 四、Hodgkin-Huxley（1952）四维非线性微分方程组完全拆解

1952 年，Alan Hodgkin 与 Andrew Huxley 利用电压钳（Voltage Clamp）技术测量枪乌贼巨轴突离子电流，写下了计算神经科学史上最伟大的模型（获 1963 年诺贝尔生理学或医学奖）。

### 1. 等效电路拓扑与 KCL 主方程

```text
                细胞外液 (Extracellular, Φ_out = 0)
       ┌──────────────┬───────────────┬───────────────┬──────────────┐
       │              │               │               │              ▲
      ───            ╱               ╱                │              │
   C_m │           g_Na(V,t)       g_K(V,t)          g_L          I_ext(t)
      ───          ╱               ╱                  │           外部注入电流
       │              │               │               │              │
       │            ──┴── E_Na      ──┴── E_K       ──┴── E_L        │
       │             ─── (+50mV)     ─── (-77mV)     ─── (-54.387mV) │
       └──────────────┴───────────────┴───────────────┴──────────────┘
                细胞内液 (Intracellular, Φ_in = V_m)
```

根据基尔霍夫电流定律（KCL），注入电流密度等于电容位移电流加上三条离子支路传导电流之和：

$$C_m \frac{dV_m}{dt} = I_{\text{ext}}(t) - \underbrace{\bar{g}_{\text{Na}} m^3 h (V_m - E_{\text{Na}})}_{I_{\text{Na}}\text{（快钠内流）}} - \underbrace{\bar{g}_{\text{K}} n^4 (V_m - E_{\text{K}})}_{I_{\text{K}}\text{（延迟整流钾外流）}} - \underbrace{\bar{g}_{\text{L}} (V_m - E_{\text{L}})}_{I_{\text{L}}\text{（背景漏电流）}}$$

### 2. 门控变量（Gating Variables $m, h, n \in [0, 1]$）的物理意义与动力学
HH 模型引入三个无量纲门控概率变量，刻画离子通道蛋白构象开关的一阶马尔可夫转移：
- **钾通道激活门 $n$**：1 个钾通道包含 4 个独立的激活亚基，必须 4 个同时打开通道才导通，故电导正比于 **$n^4$**。
- **钠通道快激活门 $m$ 与慢失活门 $h$**：1 个钠通道包含 3 个快激活门（概率 $m^3$）和 1 个慢失活球门（未堵塞概率 $h$），必须同时开启才导通，故电导正比于 **$m^3 h$**。

每个门控变量 $x \in \{n, m, h\}$ 均满足相同形式的一阶常微分方程：

$$\frac{dx}{dt} = \alpha_x(V_m)(1 - x) - \beta_x(V_m)x = \frac{x_\infty(V_m) - x}{\tau_x(V_m)}$$

其中稳态开度 $x_\infty(V_m) = \frac{\alpha_x(V_m)}{\alpha_x(V_m) + \beta_x(V_m)}$，门控特征时间常数 $\tau_x(V_m) = \frac{1}{\alpha_x(V_m) + \beta_x(V_m)}$。

### 3. 严格核验的标准参数与速率函数（现代绝对膜电位约定：$V_{\text{rest}} = -65.0\text{ mV}$）

> **学术符号严谨提示**：Hodgkin & Huxley (1952) 原始论文以静息态相对偏移为 $0\text{ mV}$ 且曾将内向电流记正；现代计算神经科学教材（如 Dayan & Abbott, 2001）统一平移至绝对膜电位 $V_m$（以 $\text{mV}$ 为单位，时间以 $\text{ms}$ 为单位）：
> - $C_m = 1.0\,\mu\text{F/cm}^2$
> - $\bar{g}_{\text{Na}} = 120.0\text{ mS/cm}^2, \quad E_{\text{Na}} = +50.0\text{ mV}$
> - $\bar{g}_{\text{K}} = 36.0\text{ mS/cm}^2, \quad E_{\text{K}} = -77.0\text{ mV}$
> - $\bar{g}_{\text{L}} = 0.3\text{ mS/cm}^2, \quad E_{\text{L}} = -54.387\text{ mV}$（精确配平使 $V_m = -65.0\text{ mV}$ 时净离子电流严格为 $0$）

速率函数 $\alpha_x(V_m), \beta_x(V_m)$（单位：$\text{ms}^{-1}$）精确表达式为：

$$\alpha_n(V_m) = \frac{0.01(V_m + 55)}{1 - \exp[-0.1(V_m + 55)]}, \qquad \beta_n(V_m) = 0.125 \exp\left[-\frac{V_m + 65}{80}\right]$$

$$\alpha_m(V_m) = \frac{0.1(V_m + 40)}{1 - \exp[-0.1(V_m + 40)]}, \qquad \beta_m(V_m) = 4.0 \exp\left[-\frac{V_m + 65}{18}\right]$$

$$\alpha_h(V_m) = 0.07 \exp\left[-\frac{V_m + 65}{20}\right], \qquad \beta_h(V_m) = \frac{1}{1 + \exp[-0.1(V_m + 35)]}$$

*(编程数值稳定性提示：当 $V_m = -55\text{ mV}$ 或 $V_m = -40\text{ mV}$ 时，$\alpha_n$ 与 $\alpha_m$ 出现 $\frac{0}{0}$ 可去奇点，由洛必达法则可知极限分别为 $\alpha_n(-55) = 0.1\text{ ms}^{-1}$ 与 $\alpha_m(-40) = 1.0\text{ ms}^{-1}$，这将在 Day 7 代码实验中用安全泰勒展开函数优雅处理！)*

### 4. 用反馈控制理论理解动作电位的“全或无（All-or-None）”脉冲生成与不应期

为什么持续约 $1\text{–}2\text{ ms}$ 的动作电位形状如此标准？关键在于**三个门控时间常数的数量级分离**（$\tau_m \ll \tau_h, \tau_n$）：

1. **快正反馈点火（Rising Phase，$\tau_m \approx 0.1\text{–}0.5\text{ ms}$）**：  
   当刺激使 $V_m$ 越过阈值（约 $-55\text{ mV}$）$\rightarrow$ 快门 $m$ 极速打开 $\rightarrow$ $g_{\text{Na}} \propto m^3$ 暴增 $\rightarrow$ 大量 $\text{Na}^+$ 涌入胞内 $\rightarrow$ $V_m$ 进一步去极化 $\rightarrow$ 更多 $m$ 门打开！这是一个**再生性正反馈环（类似施密特触发器翻转）**，在 $< 0.5\text{ ms}$ 内将膜电位推上 $+35 \sim +40\text{ mV}$ 峰值。
2. **双路慢负反馈灭火（Falling Phase & Undershoot，$\tau_h, \tau_n \approx 1\text{–}5\text{ ms}$）**：  
   高电压下，慢失活门 $h \to 0$ 将钠通道从内侧堵死（切断正反馈源），同时慢钾门 $n$ 终于打开使 $\text{K}^+$ 大量外流，把膜电位迅速拉回并短暂低于静息电位（后超极化 Undershoot，逼近 $E_{\text{K}} = -77\text{ mV}$）。
3. **不应期（Refractory Period）——决定 BCI 脉冲计数的物理带宽天花板！**：
   - **绝对不应期（Absolute Refractory Period，约 $1\text{–}2\text{ ms}$）**：此时钠通道失活门 $h \approx 0$ 处于锁死状态，无论再施加多大的外部电流，绝对无法触发第二个 Spike！这从物理定律上锁定了单个生物神经元的瞬时最高发放率上限不超过 **$500\text{–}800\text{ Hz}$**（皮层锥体细胞日常工作发放率通常仅为 $1\text{–}100\text{ Hz}$）！
   - **相对不应期（Relative Refractory Period，随后约 $2\text{–}5\text{ ms}$）**：$h$ 部分恢复但钾电导 $g_{\text{K}}$ 仍偏高，需要远大于平时的刺激电流才能再次激发。
   - **对第 7 周脉冲分选（Spike Sorting）的直接工程应用**：检验你从微电极分选出的某簇波形是不是来自**同一个真实单神经元（Single Unit）**，最硬核的质检指标就是画脉冲间隔直方图（Inter-Spike Interval, ISI Histogram）：**如果在 $\text{ISI} < 1.5\text{ ms}$（不应期违例 Refractory Period Violation）内出现大量脉冲对，说明你把附近两个不同神经元的脉冲混分到了同一类（Multi-Unit 污染）！**

---

## 五、Day 3 核心小结与课后练习指引

- **今日核心收获**：
  1. 从纳米平行板电容直接算出了生物膜普适常数 $C_m \approx 1.0\,\mu\text{F/cm}^2$，理解了膜时间常数 $\tau_m = R_m C_m$ 的低通积分物理本质。
  2. 掌握了 Nernst 平衡电位与 GHK 多离子稳态电压方程，明确了静息态由 $\text{K}^+$ 通透主导、动作电位上升支由 $\text{Na}^+$ 雪崩内流主导。
  3. 彻底吃透了 Hodgkin-Huxley 四维非线性常微分方程组及其快正反馈（$m$）+ 慢负反馈（$h, n$）机制，以及绝对不应期在后续侵入式 Spike Sorting 质量控制中的核心作用。

- **今日课后任务**（详见 [Week01_Daily_Exercises.md](../exercises/Week01_Daily_Exercises.md) **Day 3 习题组 Q3.1 – Q3.3**）：
  - **Q3.1**：临床高钾血症电生理推演——当细胞外钾离子浓度从正常 $4.5\text{ mM}$ 升高至 $9.0\text{ mM}$ 时，用 Nernst 与 GHK 方程定量计算静息电位变化，并结合 $h_\infty(V_m)$ 解释为何持续去极化反而会导致钠通道失活阻滞！
  - **Q3.2**：洛必达法则求解析极限与稳态不动点验证——严格证明 $\alpha_n(-55) = 0.1$、$\alpha_m(-40) = 1.0$，并验算 $V_m = -65\text{ mV}$ 时的各支路稳态电流平衡。
  - **Q3.3**：Spike Sorting 质检应用题——给定一段微电极分选出的脉冲时间戳序列，如何利用绝对不应期定量计算污染率（RPV Rate）？
