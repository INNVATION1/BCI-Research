# 第 9 周 · Day 4 讲义：读写同传（Full-Duplex Bidirectional BCI）的刺激伪迹物理冲击与 ERAASR 低秩子空间减除

> **预计学习时间**：2.0 小时  
> **前置基础**：第 1 周 Day 5（Intan RHD / Neuralink 模拟前端放大器饱和恢复与共模抑制）、第 2 周（因果高通滤波器阶跃瞬态振铃）、第 9 周 Day 3（ICMS 刺激脉冲与电极访问阻抗）  
> **核心学术参考**：O'Shea, D. J., & Shenoy, K. V. (2018). ERAASR: an algorithm for removing electrical stimulation artifacts from multielectrode array recordings. *Journal of Neural Engineering*, 15(2), 026020 (`PMC5899081`); Wagenaar, D. A., & Potter, S. M. (2002). Real-time multi-channel stimulus artifact suppression by local curve fitting. *Journal of Neuroscience Methods*, 120(2), 113–120; Zhou, A., Santacruz, S. R., Johnson, B. C., et al., & Muller, R. (2019). A wireless and artifact-free 128-channel neuromodulation device for closed-loop stimulation and recording in non-human primates. *Nature Biomedical Engineering*, 3(1), 15–26 (WAND 系统).

---

## 一、全双工脑机接口的物理噩梦：$94\text{ dB}$ 干扰信噪比悬殊！

在无线通信工程中，最难啃的硬骨头之一是**同频同时全双工（In-Band Full-Duplex）**：你自己的发射天线以 $+30\text{ dBm}$（$1\text{ W}$）功率向外发射电磁波，而几厘米外的接收天线却要同时解调远端传来的 $-90\text{ dBm}$ 微弱信号——如果不把高达 $120\text{ dB}$ 的自干扰（Self-Interference）在模拟前端与数字基带逐级抵消，接收机低噪声放大器（LNA）和 ADC 会瞬间被自己的发射波彻底打死饱和！

**双向闭环脑机接口（如一边在初级体感皮层 S1 注入 $100\text{–}200\text{ Hz}$ 连续 ICMS 触觉脉冲串，一边在相距仅几毫米乃至同一阵列的初级运动皮层 M1 实时读取单神经元动作电位）面临着完全同构的极端物理困境！**

让我们算一笔触目惊心的模拟电路电压账：
1. **刺激源端瞬态电压**：向阻抗 $Z_{\text{elec}} = 50\text{ k}\Omega$ 的 S1 微电极注入 $I_{\text{stim}} = 50\,\mu\text{A}$ 电流脉冲，刺激电极处的瞬态电势高达：
   $$V_{\text{stim}} = I_{\text{stim}} \cdot Z_{\text{elec}} = 50\,\mu\text{A} \times 50\text{ k}\Omega = \mathbf{2.5\text{ V}} = 2,500,000\,\mu\text{V}$$
2. **邻近记录电极拾取的容积传导与线间串扰伪迹**：即使记录阵列距离刺激位点有数毫米到一两厘米，通过脑脊液/灰质容积导体（$\Phi \propto \frac{I}{4\pi\sigma r}$）以及柔性排线寄生电容耦合，记录电极输入端感受到的直接刺激跳变依然高达 **$5\text{–}100\text{ mV}$（$5,000\text{–}100,000\,\mu\text{V}$）**；而在同一阵列相邻微针（间距 $400\,\mu\text{m}$）上甚至高达数百毫伏！
3. **待测目标单神经元胞外 Spike 幅值**：仅仅只有 **$50\,\mu\text{V}$**！

$$\text{干扰信号比 (ISR)} = 20 \log_{10}\!\left(\frac{2.5\text{ V}}{50\,\mu\text{V}}\right) = 20 \log_{10}(50,000) \approx \mathbf{94.0\text{ dB}}$$
即便在距离数毫米外的跨脑区记录电极上（设伪迹幅值 $25\text{ mV}$），干扰也比真实神经脉冲大 **$500\text{ 倍}$（$+54\text{ dB}$）**！如果不做协同软硬件伪迹抑制，究竟会发生什么灾难？

---

## 二、刺激伪迹毁掉神经记录的三重级联灾难（硬件饱和 $\to$ 极化慢拖尾 $\to$ 滤波振铃）

初学者常天真地认为：*“一发双相刺激脉冲总宽度只有 $200 + 100 + 200 = 500\,\mu\text{s} = 0.5\text{ ms}$！哪怕这 $0.5\text{ ms}$ 数据废掉不要，后面 $9.5\text{ ms}$ 难道还不干净吗？”*  
在真实电生理硬件上，若无保护措施，**仅仅 $0.5\text{ ms}$ 的脉冲会让记录通道彻底瘫痪 $10\text{–}50\text{ ms}$**（在 $100\text{ Hz}$ 连续刺激下相当于 **100% 全时段致盲**！）：

```text
真实物理伪迹三阶段演化剖面：
V_in(t)
  ▲
+V_rail ══════╗  【灾难 1：前端放大器轨对轨饱和与模拟高通大电容漫长泄放 (10~50 ms 死区!)】
              ║
   +3 mV      ╚═══╲  【灾难 2：组织-参考电极界面分布电容多时间常数慢指数衰减拖尾 (2~10 ms)】
                   ╲_
                     ╲___    ▼ 埋在慢斜坡上的 -68 μV 真实单神经元 Spike (t = 2.0 ms)
   0 μV ─────────────────╲───v───────► t
                         │
              硬件消隐松开瞬间 (t_unblank = 1.0 ms):
              【灾难 3：从 0 突跳到 +3000 μV 的阶跃输入打进数字 300 Hz 高通滤波器，激起数百微伏假脉冲振铃！】
```

1. **第一重灾难：模拟前端（AFE）放大器轨对轨饱和（Amplifier Saturation）**  
   回顾第 1 周 Day 5 的 Intan RHD2164 交流耦合生物电放大器：第一级低噪声电容反馈放大器增益通常为 $G_1 = 100\text{–}200\text{ V/V}$（$40\text{–}46\text{ dB}$），供电电压仅 $3.3\text{ V}$（输入线性动态范围约 $\pm 5\text{ mV}$），且下截止频率设为 $f_L = 0.1\text{–}1\text{ Hz}$（对应反馈伪电阻与电容构成高达 $\tau_L = \frac{1}{2\pi f_L} \approx 160\text{–}1600\text{ ms}$ 的超长模拟时间常数！）。一旦 $50\text{ mV}$ 刺激脉冲灌入输入端，运放输出瞬间撞死在电源轨（Rail）上，反馈电容被充入巨量电荷，脉冲结束后需要几十毫秒才能缓慢滑回线性工作区！
2. **第二重灾难：多路径分布电容的慢指数拖尾（Slow Exponential Artifact Tail）**  
   即便放大器没有饱和（如采用高动态范围直流耦合前端 WAND 架构，Zhou et al., 2019），刺激脉冲在刺激电极、参比电极（Reference）及非均匀脑组织界面处激起的极化电荷通过多条并联路径缓慢重分布，会在记录端留下持续 **$2\text{–}10\text{ ms}$**、幅值达数百至数千微伏的多指数衰减慢尾巴 $a(t) \approx A_1 e^{-t/\tau_1} + A_2 e^{-t/\tau_2}$。
3. **第三重灾难：数字因果高通滤波器的阶跃振铃伪迹（Filter Step Ringing）**  
   为了提取 $300\text{–}5000\text{ Hz}$ 的胞外脉冲，数字后端必须过带通滤波器。如果硬件在刺激期间（$0\text{–}1.0\text{ ms}$）将输出锁死在 $0\,\mu\text{V}$，在 $t = 1.0\text{ ms}$ 松开开关瞬间，输入从 $0\,\mu\text{V}$ 瞬间阶跃跳变到残余慢尾巴的 $+2,500\,\mu\text{V}$！这个 $2.5\text{ mV}$ 阶跃的冲激导数含极强高频分量，打进 $300\text{ Hz}$ IIR 高通滤波器后会激起高达 **$300\text{–}800\,\mu\text{V}$ 的剧烈振荡伪波**，被阈值检测器百分之百误判为神经元狂飙放电（见我们本周实验 3.2 实测：直接过 $300\text{ Hz}$ 高通导致残余伪迹 RMSE 高达 `333.19 uV`，波形相关系数跌至 `-0.257`）！

---

## 三、硬件与基础信号处理防线：快速恢复钳位、消隐（Blanking）与局部曲线拟合

要打赢这场 $94\text{ dB}$ 自干扰歼灭战，必须采用**“模拟前端防饱和 + 数字后端精剥离”**的协同架构：

### 1. 硬件模拟层：快速恢复开关（Fast-Settle / Fast-Recovery Switch）与采样保持消隐
现代具备刺激兼容能力的电生理采集芯片（如 **Intan RHS2116** 读写一体芯片）内置两条关键硬件防线：
- **模拟输入断开 / 采样保持消隐（Hardware Artifact Blanking）**：在刺激控制器发出脉冲前几微秒，同步拉高 `Blank / Stim-Sync` 数字触发线，断开记录放大器输入或将其保持在刺激前一刻的基线电平，待双相脉冲及紧随其后的快速电荷泄放结束（通常 $0.8\text{–}1.5\text{ ms}$）后再重新接通。
- **放大器快速复位开关（Fast-Recovery / Fast-Settle Switch）**：在刺激期间短接模拟带通滤波器的巨大反馈伪电阻（将下截止频率临时从 $0.1\text{ Hz}$ 瞬间推高至 $1000\text{ Hz}$ 以上！），使运放内部节点在微秒级内排空过载电荷，一旦松开复位立即恢复 $0.1\text{ Hz}$ 低噪放大状态！

> **消隐窗口长度 $T_{\text{blank}}$ 的核心闭环控制折衷（SWE 延迟与丢包账本！）**：  
> 既然硬件消隐这么好用，为什么不干脆把消隐死区拉长到 $T_{\text{blank}} = 4.0\text{ ms}$ 等慢尾巴彻底死光再恢复记录？  
> **算一笔占空比账**：在双向机械臂触觉反馈中，为产生连续平滑的压力感（而非闪烁敲击感），S1 ICMS 刺激频率常高达 $f_{\text{stim}} = 100\text{–}200\text{ Hz}$（脉冲周期仅 $5\text{–}10\text{ ms}$）！如果每发脉冲盲掉 $4.0\text{ ms}$，在 $200\text{ Hz}$ 刺激下记录通道将**丢失 $4.0 / 5.0 = 80\%$ 的全部神经元脉冲数据**，M1 运动解码器的有效发放率信噪比直接坍塌至原来的 $1/5$！此外，在皮层环路电生理研究中，单突触与双突触直接诱发脉冲恰恰发生在刺激后 **$1.5\text{–}4.0\text{ ms}$** 黄金窗口内！因此，工程目标必须将硬件消隐死区压缩至 **$T_{\text{blank}} \le 0.8\text{–}1.0\text{ ms}$**，把 $1.0\text{ ms}$ 之后高达毫伏级的残余慢尾巴交给后端信号处理算法无损剥离！

### 2. 单通道算法层及其固有缺陷：脉冲模板平均减除与 SALPA 局部多项式拟合
在切入多通道子空间算法前，先审视两种经典单通道方法为何在真实多电极阵列中不够用：
1. **跨脉冲移动平均模板减除（Moving-Average Template Subtraction）**：  
   对过去 $M$ 发脉冲后的波形求算术平均 $\bar{\mathbf{a}}_c = \frac{1}{M}\sum_{p=1}^M \mathbf{x}_{c,p}$ 作为伪迹模板减掉。**致命弱点**：电源微纹波、呼吸脑搏动引起的微米级阻抗波动会使每发脉冲的伪迹幅度产生 $\pm 5\%$ 的试次间抖动！对于 $2,500\,\mu\text{V}$ 的伪迹，$5\%$ 的幅度失配残差依然高达 **$125\,\mu\text{V}$**，照样淹没 $50\,\mu\text{V}$ 的真脉冲！
2. **局部立方多项式拟合（SALPA, Wagenaar & Potter, 2002）**：  
   在每个采样点两侧宽约 $1\text{–}2\text{ ms}$ 的局部滑窗内用三次多项式拟合慢漂移基线并减去。它在伪迹曲率平缓的后半段（$>3\text{ ms}$）效果良好，但在消隐刚松开的 $1.0\text{–}2.0\text{ ms}$ 陡峭双指数拐弯处，伪迹曲率周期与 $1\text{ ms}$ 宽的真实动作电位时间尺度部分重叠，极易要么欠拟合留残差、要么过拟合把真实双相 Spike 的正后电位削平扭曲！
3. **为什么全阵列共同平均参考（CAR）也救不了场？**  
   许多从头皮 EEG 转过来的同学第一反应是做 CAR（$\tilde{x}_c(t) = x_c(t) - \frac{1}{C}\sum_{j=1}^C x_j(t)$）。然而微电极阵列各通道距离刺激电极的几何距离 $r_c$ 不同，伪迹幅度遵循 $\propto 1/r_c$ 从近端 $3,000\,\mu\text{V}$ 衰减到远端 $800\,\mu\text{V}$——**CAR 假设所有通道共享单位增益 $1.0$ 的同幅共模干扰**，用均值 $1,900\,\mu\text{V}$ 去减，近端通道还剩 $+1,100\,\mu\text{V}$，远端通道更被反向倒灌了 $-1,100\,\mu\text{V}$ 假伪迹！

---

## 四、工业与学术界黄金标杆：ERAASR（跨通道-跨脉冲-跨试次顺序主成分回归，O'Shea & Shenoy, 2018）

既然所有通道看到的伪迹幅度不同、甚至快慢指数分量比例也略有差异（导致 CAR 失效），它们之间到底共享什么物理不变量？  
斯坦福大学 Dan O'Shea 与 Krishna Shenoy 在 2018 年一针见血地指出：**虽然 $C$ 个记录通道（如 $C = 96$）的伪迹波形各异，但它们全部是由同一个（或少数几个）刺激电极注入的电流经线性准静态容积导体加少数几个界面极化电容模态线性组合而成的——因此，刺激伪迹在 $C$ 维通道空间中张成的是一个极低秩（Low-Rank，$K_C \ll C$，通常 $K_C = 2\text{–}4$）的共享子空间；而每个通道紧邻的局部单神经元 Spike 仅局限于该单一通道（在 $C$ 维空间中是稀疏局部独立事件）！**

ERAASR（*Estimation and Removal of Array Artifacts via Sequential Principal Components Regression*）把整个刺激实验采集到的四维数据张量记为 $\mathcal{X} \in \mathbb{R}^{C \times T \times P \times R}$（$C$ 个通道 $\times$ 每发脉冲后 $T$ 个采样点 $\times$ 每串刺激含 $P$ 发脉冲 $\times$ 共 $R$ 个试次），在**高通滤波之前（宽带原始信号域！避免先触发滤波器阶跃振铃！）**依次沿**通道维（Channels）$\to$ 脉冲维（Pulses）$\to$ 试次维（Trials）**执行三级顺序低秩主成分回归剥离：

```mermaid
flowchart LR
    X["宽带未滤波张量 X\n(C 通道 × T 采样 × P 脉冲 × R 试次)"] --> S1["第 1 级：跨通道低秩剥离 (Over Channels)\n提取秩 K_C=4 阵列共享伪迹基\n【严格留一法剔除当前通道 c 自身!】"]
    S1 --> S2["第 2 级：跨脉冲低秩剥离 (Over Pulses)\n在同一试次 P 发脉冲间提取秩 K_P=2 基\n【剔除当前脉冲 p 及紧邻脉冲，防误伤真 Spike!】"]
    S2 --> S3["第 3 级：跨试次低秩剥离 (Over Trials)\n在相同位置脉冲跨 R 个试次提取秩 K_R 基\n【剔除当前试次 r 自身】"]
    S3 --> HP["干净宽带信号 → 拼接平滑过渡\n→ 300–5000 Hz 带通滤波 + 脉冲检测"]
```

### 核心数学推导与“留一通道排除铁律（Leave-One-Out / Zero-Diagonal Constraint）”
我们重点推导最核心的**第 1 级（跨通道清理 Over Channels）**——这也是我们在 [week09_lab_ctc_speech_and_icms.py](../labs/week09_lab_ctc_speech_and_icms.py) 实验 3.2 中实现从 `F1 = 0.667` 跃升至 **`F1 = 1.000`（波形相关 `r = +0.997`，残余伪迹降至 `2.10 uV`）** 的决胜公式！

将所有脉冲与试次的时间采样点纵向拼接为总帧数 $N_{\text{tot}} = T \cdot P \cdot R$，得到矩阵 $\mathbf{X} \in \mathbb{R}^{N_{\text{tot}} \times C}$。
1. **提取阵列共享伪迹主成分**：计算通道样本协方差矩阵 $\mathbf{\Sigma}_C = \frac{1}{N_{\text{tot}}} \mathbf{X}^\top \mathbf{X} \in \mathbb{R}^{C \times C}$，取其前 $K_C$ 个最大特征值对应的特征向量组成截断空间载荷矩阵 $\mathbf{V} \in \mathbb{R}^{C \times K_C}$。
2. **【生死避坑考点】为什么绝不能直接用 $\mathbf{A}_{\text{naive}} = \mathbf{X} \mathbf{V} \mathbf{V}^\top$ 来估计伪迹？！**  
   假设在估计第 $c$ 通道的伪迹时，你偷懒直接把第 $c$ 通道自身的数据 $\mathbf{x}_c$ 投影到了含第 $c$ 行的 $\mathbf{V}$ 上：如果第 $c$ 通道上有一个幅值很大的真实大神经元 Spike（或者通道数较少如 $C=16$），那么 $\mathbf{V}$ 的第 $c$ 行自身权重 $V_{c,k}$ 会把第 $c$ 通道自己的真实局部 Spike 部分投影进去再减回来——造成**“真实脉冲自减除失真（Spike Self-Subtraction / Attenuation）”**！
3. **留一通道清零重构与最小二乘回归（O'Shea & Shenoy 标准方程）**：  
   在为目标通道 $c \in \{1, \dots, C\}$ 重建共享伪迹时间基函数时，**必须强制将载荷矩阵的第 $c$ 行置零**（令 $\mathbf{V}^{(-c)} \in \mathbb{R}^{C \times K_C}$ 满足第 $c$ 行全为 $0$，其余行等于 $\mathbf{V}$；或者等价地直接仅对除通道 $c$ 外的其余 $C-1$ 个通道矩阵 $\mathbf{X}_{-c} \in \mathbb{R}^{N_{\text{tot}} \times (C-1)}$ 取前 $K_C$ 个左奇异向量）：
   $$\mathbf{W}_{\text{art}}^{(-c)} = \mathbf{X} \mathbf{V}^{(-c)} \in \mathbb{R}^{N_{\text{tot}} \times K_C}$$
   此时矩阵 $\mathbf{W}_{\text{art}}^{(-c)}$ 仅由**其他通道**上的电信号线性组合而成！只要目标通道 $c$ 上的单神经元动作电位没有同时等波形出现在远处所有其他电极上（对间距 $400\,\mu\text{m}$ 的 Utah 阵列完全成立；若是间距仅 $20\text{–}50\,\mu\text{m}$ 的高密度 Neuropixels / Neuralink 电极丝，则需将同一根丝上相邻 $\pm 2$ 个电极一并列入留出集 Leave-Group-Out！），$\mathbf{W}_{\text{art}}^{(-c)}$ 中就**绝对不包含目标神经元的局部脉冲**！
   随后用普通最小二乘回归求解第 $c$ 通道对该共享伪迹基的专属耦合权重向量 $\boldsymbol{\beta}_c \in \mathbb{R}^{K_C}$ 并减除：
   $$\boldsymbol{\beta}_c = \left( {\mathbf{W}_{\text{art}}^{(-c)}}^\top \mathbf{W}_{\text{art}}^{(-c)} \right)^{-1} {\mathbf{W}_{\text{art}}^{(-c)}}^\top \mathbf{x}_c, \qquad \mathbf{x}_c^{\text{(clean,1)}} = \mathbf{x}_c - \mathbf{W}_{\text{art}}^{(-c)} \boldsymbol{\beta}_c$$
4. **第 2 级（跨脉冲）与第 3 级（跨试次）残差精修**：  
   如果个别通道具有独特的非线性局部极化变形，跨通道共享基未能 100% 吸收，ERAASR 接着把单通道残差重排为 $(T \times P)$ 矩阵，利用同一试次内 $P$ 发连续脉冲伪迹形态的高度相似性提取前 $K_P = 2$ 个脉冲主成分（同样严格排除当前脉冲 $p$ 与紧邻脉冲 $p \pm 1$，防止高频簇状神经元脉冲在相邻脉冲间自相残杀！），最后再跨试次 $R$ 做一次同类残差清扫。实测表明，ERAASR 能在刺激脉冲结束后仅 **$1.0\text{–}1.5\text{ ms}$** 即完整找回高保真单神经元动作电位波形！

> **SWE 在线流式部署优化（从离线 SVD 到亚毫秒矩阵乘法）**：  
> 在离线分析中，ERAASR 对整批试次做 SVD；在实时闭环双向 BCI 中，我们无法等攒够 100 个试次再做 SVD！生产环境的做法是：在校准期前几秒的测试刺激串上算出空间伪迹投影算子矩阵 $\mathbf{P}_{\text{clean}} \in \mathbb{R}^{C \times C}$（离线合并回归系数后，对每一采样时刻的 $C$ 维向量仅仅是一次复杂度为 $O(C^2)$ 的矩阵-向量乘法 $\mathbf{x}_t^{\text{clean}} = \mathbf{P}_{\text{clean}} \mathbf{x}_t$！对于 $C=128$，单采样点仅需 $16,384$ 次乘加，在现代 ARM/FPGA 或单核 CPU 上耗时不足 **$2\,\mu\text{s}$**，完全跟得上 $30\text{ kHz}$ 即 $33.3\,\mu\text{s}$ 的实时采样节拍），并以后台慢线程用指数遗忘协方差递推更新 $\mathbf{P}_{\text{clean}}$！

> 💡 **求职项目灵感火花（Portfolio Spark）**：  
> 对高密度探针（Neuropixels / Neuralink 丝间距 $50\,\mu\text{m}$）感兴趣的同学，可以把我们本周实验 3.2 升级为一个可视化对比仓库 **「FullDuplex-SpikeRescue」**：对比 Utah 阵列（间距 $400\,\mu\text{m}$，留一通道 Leave-One-Channel-Out 即可）与柔性高密度电极丝（间距 $25\,\mu\text{m}$，同一个神经元 Spike 横跨相邻 4 个触点！此时普通留一法会把相邻触点上的同一个真 Spike 当作共享伪迹减掉，必须改为**空间邻域掩码留群法 Spatial-Neighborhood Masked ERAASR**）——这个极其细腻的微电极物理洞察绝对会让脑虎科技、阶梯医疗或 Neuralink 的面试官拍案叫绝！

---

## 五、Day 4 核心小结与课后练习指引

- **今日核心收获**：
  1. 定量建立了双向读写同传 $94\text{ dB}$ 干扰信噪比账本，剖析了前端运放饱和、界面极化慢指数拖尾与数字高通滤波阶跃振铃的三重级联破坏机制。
  2. 掌握了硬件快速恢复开关与消隐死区占空比折衷（为何 $100\text{–}200\text{ Hz}$ 连续触觉刺激下必须把硬件消隐压进 $\le 1\text{ ms}$），并理解了为何移动平均模板与共同平均参考（CAR）面对增益异质与试次微抖动会双双失效。
  3. 推导并掌握了 ERAASR 三级顺序低秩主成分回归方程及最关键的“留一通道/留邻域排除原则”，打通了在线 $O(C^2)$ 矩阵算子实时化落地路径。

- **今日课后任务**（详见 [Week09_Daily_Exercises.md](../exercises/Week09_Daily_Exercises.md) **Day 4 习题组 Q4.1 – Q4.3**）：
  - **Q4.1**：定量计算在 $f_{\text{stim}} = 150\text{ Hz}$ 连续 ICMS 下不同消隐时长 $T_{\text{blank}}$ 对 M1 卡尔曼解码器有效脉冲计数方差与信噪比的折损率。
  - **Q4.2**：用线性代数严格证明：在无留一排除的普通秩-1 PCA 去伪迹中，单通道局部脉冲能量会按载荷平方 $v_c^2$ 比例被错误自减除，并推导高密度多触点探针的空间掩码排除半径准则。
  - **Q4.3**：设计一套连接硬件解消隐点（Unblanking Sample）与数字因果带通滤波器之间的“边缘直流无缝拼接/状态预置（State Pre-charging）”微算法，彻底消灭解消隐阶跃振铃。
