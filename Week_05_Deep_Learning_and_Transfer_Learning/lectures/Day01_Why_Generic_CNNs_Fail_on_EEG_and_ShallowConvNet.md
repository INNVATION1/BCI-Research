# 第 5 周 · Day 1 讲义：为什么通用视觉 CNN 在脑电上溃败？从物理先验到 ShallowConvNet 与 FBCSP 数学同构证明

> **预计学习时间**：2.0 小时（讲义精读 90 分钟 + 当日课后题 30 分钟）  
> **前置基础**：第 1 周容积导体混叠方程 $\mathbf{x}(t) = A\mathbf{s}(t)$、第 2 周 FIR 带通滤波与功率谱、第 3 周共空间模式（CSP / FBCSP）  
> **核心学术参考**：Schirrmeister et al. (2017), *Deep learning with convolutional neural networks for EEG decoding and visualization*, **Human Brain Mapping**, 38(11), 5391–5420; Ang et al. (2012), *Frontiers in Neuroscience*.

---

## 一、从 CV 转战 BCI 的第一盆冷水：为什么直接套用 ResNet / ViT 会灾难性过拟合？

许多具有软件工程与深度学习背景的开发者第一次接触脑电（EEG）分类任务时，看到单试次数据张量的形状是 `(C, T)`——例如 BCI Competition IV Dataset 2a 的 `22 × 500`（22 个导联，250 Hz 采样下 2 秒共 500 个采样点）——往往会下意识地把它 reshape 成单通道灰度图像 `(1, 22, 500)`，直接喂进 `torchvision.models.resnet18` 或标准 Vision Transformer（ViT）。

结果几乎毫无例外：**训练集准确率在 15 个 Epoch 内冲上 $99.8\%$，而独立跨天测试集准确率惨烈停留在 $35\%\text{–}45\%$（四分类随机盲猜为 $25\%$），甚至远不如几十行代码的经典 CSP + LDA（$\sim 75\%$）！**

作为具备 EE 信号链路思维的工程师，我们绝不能停留在“数据不够多所以过拟合”的表面解释，而必须穿透到**头皮电生理物理定律与图像张量归纳偏置（Inductive Bias）之间的四大根本冲突**：

### 1. 冲突一：极端恶劣的单试次信噪比（$\text{SNR} \ll 0\text{ dB}$）与“捷径过拟合（Shortcut Learning）”
- **自然图像（ImageNet）**：前景目标（一只猫）的像素幅值确定性极高，信噪比通常 $> +20\text{ dB}$。高容量网络拥有的数千万参数用于刻画毛发纹理、边缘与多尺度几何组合。
- **头皮脑电（Scalp EEG）**：回顾第 1 周容积导体衰减，皮层微弱的感觉运动节律调制（$\sim 5\text{–}15\,\mu\text{V}$）隔着低电导率颅骨传到头皮时，常被幅度大数倍的背景 $1/f$ 自发脑活动、枕叶强 $\alpha$ 波、前额微眨眼（EOG）和颞肌微张力（EMG）淹没，单试次有效任务信噪比普遍处于 **$-5\text{ dB} \sim -15\text{ dB}$**！
- **高容量网络的灾难后果**：通用 ResNet 拥有 $\sim 1.1 \times 10^7$ 个自由参数。在低信噪比背景下，大容量网络极易通过高维非线性映射死记硬背每个训练试次中碰巧出现的**瞬态肌电尖峰、相位噪声或眨眼尾波**（统计学习理论中的噪声记忆 Noise Memorization），而不是去拟合微弱但具有生理普适性的皮层节律功率变化。

### 2. 冲突二：样本量级相差四个数量级（$N \sim 200$ vs. $N \sim 10^6$）
- 为什么不能像采集千万张图片那样让一位瘫痪患者录十万次运动想象？让我们算一笔残酷的**人体生理疲劳账**：
  - 每次运动想象试次包含：准备提示 $2\text{ s}$ + 持续想象 $3\text{–}4\text{ s}$ + 试次间休息 $2\text{ s} \approx 8\text{ s}$/试次。
  - 即使连续高度集中精神 40 分钟（人类运动想象注意力极限），最多只能采集约 **$N = 200 \sim 300$ 个试次**！
- 在 $N = 288$、输入维度 $D_{\text{in}} = 22 \times 500 = 11,000$ 的典型设置下，若模型参数量达到 $80\text{ 万}$（哪怕只是一个简单的 3 层标准 `3×3` 2D CNN，见本周实验 1 实测：`791,268` 参数），参数与训练样本之比高达 **$2700 : 1$**，缺乏物理结构约束时必将陷入严重病态过参数化。

### 3. 冲突三：导联维度的非欧拓扑与“行置换非不变性”（致命几何错误！）
这是面试官最喜欢追问的底层架构题：**图像二维卷积 `Conv2D(kernel_size=(3, 3))` 的核心归纳偏置是什么？它在 `(C, T)` 脑电矩阵上为什么彻底失效？**

二维图像空间 $(y, x)$ 是平坦欧氏网格，具有两大先验：
1. **局部性（Spatial Locality）**：第 $r$ 行像素与第 $r-1, r+1$ 行像素在物理空间严格相邻；
2. **平移不变性（Translation Invariance / Weight Sharing）**：同一个 `3×3` 边缘检测核滑过左上角（眼睛）和右下角（爪子）具有相同的几何意义。

现在看脑电矩阵 $X \in \mathbb{R}^{C \times T}$：
- 横轴 $t \in \{1,\dots,T\}$ 是均匀采样的时间轴，确实满足一维局部性与时移不变性（即线性时不变 LTI 滤波器先验！）；
- **但纵轴 $c \in \{1,\dots,C\}$ 是将三维球面头皮上的离散电极人为拉直成的一维任意列表**！
  - 在采集设备的通道存储顺序中，第 5 行可能是左运动区 `C3`，第 6 行可能跳到了右颞叶 `T8`，第 7 行跳到了枕叶 `Oz`。
  - 更荒谬的是：**即使相邻行碰巧物理相邻，沿纵轴滑动共享权重的 $3\times 3$ 核假设 `w_1 * Fz + w_2 * C3 + w_3 * C4` 与往下滑一行后的 `w_1 * C3 + w_2 * C4 + w_3 * Pz` 共享同一组空间投影系数！**
  - **置换思想实验（Permutation Test）**：令 $P \in \{0,1\}^{C \times C}$ 为任意行置换矩阵（仅仅把 CSV/EDF 文件里通道列的排列顺序换一下，物理脑电信息一比特都没变！）。对于全脑空间滤波器 $\mathbf{w}^\top X$，只需令 $\tilde{\mathbf{w}} = P\mathbf{w}$ 即可完全等价恢复 $(\tilde{\mathbf{w}})^\top (PX) = \mathbf{w}^\top X$（**置换等变性 Permutation Equivariance**）；但对于核高为 $3$ 的标准二维卷积 `Conv2D(3×3)`，不存在任何核重排能使其在任意 $P X$ 上保持等价——**改变文件里通道的排列顺序，标准 2D CNN 学出的模型性能就会剧烈震荡！**
  - 此外，回想第 1 周容积导体瞬时线性混叠方程 $\mathbf{x}(t) = A\mathbf{s}(t)$：单个深部皮层偶极子会瞬间同时投射到全头皮所有 $C$ 个电极上（长程全局空间相关性），`3×1` 的局部小感受野根本无法在一层内完成全脑盲源解混（如 `C3` 减去远端参考或对侧 `C4`）！

### 4. 冲突四：时域卷积核长度 $K_t$ 与硬件采样率 $F_s$ 的强物理耦合
在图像中，`3×3` 卷积核在 $224\times 224$ 或 $512\times 512$ 图片上都能提取局部梯度。但在数字信号处理（DSP）中，长度为 $K_t$ 个采样点的时域一维卷积核本质上是一个 **$K_t$ 抽头有限冲激响应（FIR）滤波器**，其物理时间跨度 $T_{\text{kernel}}$ 与瑞利频率分辨率 $\Delta f$ 严格取决于采样率 $F_s$：

$$T_{\text{kernel}} = \frac{K_t}{F_s} \quad [\text{s}], \qquad \Delta f = \frac{F_s}{K_t} \quad [\text{Hz}]$$

**灾难算例**：如果你把 CV 里的 `kernel_size = 3` 直接照搬到 $F_s = 1000\text{ Hz}$ 的脑电信号上：
- $T_{\text{kernel}} = \frac{3}{1000} = 3\text{ ms}$，频率分辨率 $\Delta f \approx 333\text{ Hz}$！
- 而一个完整的 $10\text{ Hz}$ $\alpha/\mu$ 波周期长达 **$100\text{ ms}$（$100$ 个采样点）**！用 $3\text{ ms}$ 的窗口看 $100\text{ ms}$ 的正弦波，就像透过一根针孔看大象，几乎只能看到一阶局部差分（高频肌电噪声放大器！），根本无法形成窄带选频响应！
- 反之，若某预训练模型是在 $F_s = 128\text{ Hz}$ 下用 $K_t = 64$（对应 $0.5\text{ s}, \Delta f = 2\text{ Hz}$）训练的，上线时硬件工程师把采集卡改成了 $F_s = 500\text{ Hz}$ 却忘了重采样或按比例缩放 $K_t$，所有学到的带通中心频率都会瞬间向高频偏移 $\frac{500}{128} \approx 3.91$ 倍（原本滤 $10\text{ Hz}$ $\mu$ 波的核变成了滤 $39.1\text{ Hz}$ 肌电噪声）！

---

## 二、破局之道：用时空解耦（Spatio-Temporal Factorization）把物理先验铸入网络骨架

既然标准 `3×3` 二维卷积违背脑电物理规律，正确的张量拆解方式是什么？答案早在第 2–3 周的经典信号处理流水线中就已经写好了：
1. **第一步（沿时间轴 $1 \times K_t$ 卷积，跨通道共享或独立选频）**：只沿时间轴滑动长核 $(1, K_t)$，充当可学习的 **FIR 滤波器组（Filter Bank）**，不混合不同通道；
2. **第二步（沿全部通道轴 $C \times 1$ 有效卷积，`padding='valid'`）**：核高度直接取满全部导联数 $C$、时间宽度为 $1$，一次性将 $(C, T')$ 空间维度坍缩为 $(1, T')$！这彻底消除了对电极行排列顺序的依赖（对任意通道置换完全等变），在物理上精确等价于**线性空间滤波器（Spatial Beamformer / CSP 投影向量 $\mathbf{w}^\top \mathbf{x}(t)$）**！

2017 年，德国弗赖堡大学 Tonio Ball 团队的 Robin Tibor Schirrmeister 等人在 *Human Brain Mapping* 发表了里程碑论文（开源框架 `Braindecode` 的奠基之作），提出了两个极具代表性的基准架构：**ShallowConvNet** 与 **DeepConvNet**。

---

## 三、ShallowConvNet 严格数学推导：为什么它是端到端可微的 FBCSP？

在深入代码之前，让我们在纸上完成本周最重要的一次数学贯通：**严格证明 Schirrmeister et al. (2017) 的 ShallowConvNet 与第 3 周学过的竞赛霸主算法 FBCSP（Filter-Bank Common Spatial Pattern + Log-Variance + LDA）在函数空间上严格同构！**

```mermaid
flowchart LR
    subgraph Classic_FBCSP["经典分步优化流水线: FBCSP + LDA"]
        direction TB
        F1["1. 固定手工 FIR 带通滤波器组\n(如 4-8, 8-12, ..., 36-40 Hz)"] --> F2["2. 逐频带广义特征值求解 CSP\n空间投影 u_m(t) = w_m^T y_b(t)"]
        F2 --> F3["3. 窗口内求样本方差 (信号平均功率)\nVar(u_m) = (1/L) sum u_m^2(t)"]
        F3 --> F4["4. 对数正态化压缩\nz_m = log(Var(u_m))"]
        F4 --> F5["5. 特征选择 + 线性判别分析\nLDA / Softmax 分类"]
    end

    subgraph Shallow_CNN["端到端联合优化网络: ShallowConvNet"]
        direction TB
        S1["1. 时域卷积层 Conv2D(1, K_t)\n40 个可学习 FIR 时域核"] --> S2["2. 全通道空间卷积 Conv2D(C, 1)\n40 个可学习空间混频投影 + BN"]
        S2 --> S3["3. 平方激活 f(u)=u^2 + 滑动均值池化\nAvgPool(1, L_pool, stride=S_pool)"]
        S3 --> S4["4. 对数非线性激活\nf(v) = log(max(v, eps))"]
        S4 --> S5["5. 全连接层 Dense + Softmax\n交叉熵损失反向传播联合寻优"]
    end

    Classic_FBCSP <-->|"算子一一严格映射\n从分步启发式升级为全局联合梯度优化"| Shallow_CNN
```

### 逐层严格代数映射证明

设单试次零均值多通道脑电输入为 $X \in \mathbb{R}^{C \times T}$（重塑为四维张量 $\mathcal{X} \in \mathbb{R}^{1 \times C \times T}$）。以 $F_s = 250\text{ Hz}$ 原版 ShallowConvNet 参数为例：

1. **第 1 层：时域选频卷积（Temporal Convolution, $F_t = 40$ 个核，尺寸 $1 \times K_t = 1 \times 25$，即 $100\text{ ms}$）**  
   第 $j \in \{1,\dots,40\}$ 个时域卷积核 $\mathbf{h}^{(j)} \in \mathbb{R}^{K_t}$ 独立且同等地作用于每一个脑电通道 $c \in \{1,\dots,C\}$（无非线性激活！）：
   $$Y^{(j)}_{c, t} = \left(\mathbf{h}^{(j)} * X_c\right)[t] = \sum_{\tau=0}^{K_t - 1} h^{(j)}_\tau X_{c, t + \tau}, \quad Y^{(j)} \in \mathbb{R}^{C \times T'}$$
   **物理映射**：这精确等价于用 $F_t$ 个并行的 FIR 带通滤波器将宽带脑电分解为窄带子信号 $Y^{(j)}$。与 FBCSP 死板划分 `4–8 Hz, 8–12 Hz...` 不同，$\mathbf{h}^{(j)}$ 的通带中心频率与带宽将直接由分类损失函数自动微调（例如自动对准该受试者个体化的 $11.3\text{ Hz}$ 峰值 $\mu$ 节律）！

2. **第 2 层：全通道空间卷积（Spatial Filtering Convolution, $F_s = 40$ 个核，尺寸 $F_t \times C \times 1$）**  
   注意第 1 层与第 2 层之间**故意不加任何非线性激活函数**！第 $m \in \{1,\dots,40\}$ 个输出特征图对所有 $F_t$ 个频带与所有 $C$ 个电极做线性加权求和：
   $$U_{m, t} = \sum_{j=1}^{F_t} \sum_{c=1}^{C} W^{(m)}_{j, c} Y^{(j)}_{c, t} = \sum_{j=1}^{F_t} \left(\mathbf{w}^{(m,j)}\right)^\top \mathbf{y}^{(j)}(t)$$
   **物理映射**：当权重集中在某一特定频带 $j^*$ 时，$U_{m,t} = (\mathbf{w}^{(m)})^\top \mathbf{y}^{(j^*)}(t)$ 就是经典 FBCSP 中的**频带专属空间滤波信号**！更进一步，由于两个连续线性算子的复合跨越了时频与空间，每个通道 $m$ 等价于一个秩为 $F_t$ 的广义时空滤波器（Spatio-Temporal Filter）。随后接批归一化（BatchNorm）稳定尺度。
   > *架构伏笔*：请注意这里参数量为 $40 \times 40 \times C$（在 $C=22$ 时单这一层就占了 `35,200` 个参数，占全网总参数 `40,644` 的 **$86.6\%$**！）。明天（Day 2）我们将看到 **EEGNet** 如何用 `DepthwiseConv2D(groups=F_1)` 一刀砍掉这 $86.6\%$ 的跨频带全连接冗余！

3. **第 3 层 + 第 4 层：平方非线性 $f(u) = u^2$ $\rightarrow$ 时间均值池化 $\text{AvgPool}(1, L_p, \text{stride}=S_p)$**  
   对经过带通+空间滤波后的零均值窄带振荡信号 $U_{m,t}$（即 $\mathbb{E}[U_{m,t}] \approx 0$），在长度为 $L_p = 75$ 个采样点（$300\text{ ms}$）、步长为 $S_p = 15$（$60\text{ ms}$）的第 $k$ 个时间子窗 $\mathcal{W}_k$ 上先逐点平方再求算术平均：
   $$P_{m, k} = \frac{1}{L_p} \sum_{t \in \mathcal{W}_k} U_{m, t}^2 \approx \widehat{\text{Var}}_{\mathcal{W}_k}(U_m) = \frac{1}{L_p} (\mathbf{w}^{(m)})^\top \left( Y_{\mathcal{W}_k} Y_{\mathcal{W}_k}^\top \right) \mathbf{w}^{(m)}$$
   **物理映射**：看看最右边那个二次型——**$(\mathbf{w}^{(m)})^\top \Sigma_{\mathcal{W}_k} \mathbf{w}^{(m)}$ 不正是 CSP 目标函数分子/分母中的空间滤波后频带信号方差（Band Power / ERD-ERS 包络能量）吗？！** 而且相比整段试次只算一个总方差的静态 CSP，滑动均值池化把 $2\text{ s}$ 试次切成了 $K_{\text{win}} = 27$ 个时间片，天然保留了 ERD 在提示出现后何时开始下降、何时回弹（Beta Rebound）的时程演化包络！

4. **第 5 层：安全截断对数激活 $f(p) = \log(\max(p, \epsilon))$（通常取 $\epsilon = 10^{-6}$ 或 $10^{-7}$）**  
   $$Z_{m, k} = \log\big(\max(P_{m, k}, \epsilon)\big)$$
   **为什么这一层 `log` 绝对不能省？（高频面试考点）**  
   从数理统计看，高斯窄带随机过程平方和（样本方差 $P_{m,k}$）服从自由度为 $\nu$ 的缩放 **卡方分布（Scaled $\chi^2_\nu$ Distribution）**，具有强烈的**右偏重尾特性（Right-Skewed）**且方差随均值平方增长（异方差性 Heteroscedasticity）。取对数变换 `log` 后（Box-Cox 变换的极限情形），特征 $Z_{m,k}$ 近似转化为**对称近似高斯分布且各类协方差趋于同方差（Homoscedastic）**——而“各类同方差高斯分布”恰恰是最后一层线性分类器（LDA / Logistic Softmax `Dense` 层）达到贝叶斯最优线性决策边界的**充要统计前提**！

---

## 四、ShallowConvNet vs. DeepConvNet 定量对比与范式适用边界

Schirrmeister et al. (2017) 同时设计了包含 4 个“卷积-池化块”（通道数依次从 $25 \to 50 \to 100 \to 200$ 递增，使用 `ELU` 激活与 `MaxPool`）的通用深层架构 **DeepConvNet**。将两者与第 4 周/Day 2 的架构放在一起对比（以 `C=22, T=500 @ 250 Hz, 4 分类` 实测审计为准，详见 Day 7 实验 1）：

| 对比维度 | Naive 2D CNN (`3×3`) | DeepConvNet (Schirrmeister 2017) | ShallowConvNet (Schirrmeister 2017) |
| :--- | :---: | :---: | :---: |
| **核心归纳偏置** | 局部欧氏网格图像纹理（**违背脑电拓扑**） | 第 1 块时空解耦 + 后续 3 层通用分层时序抽象（`ELU + MaxPool`） | 严格物理复刻可微 **FBCSP 对数频带能量包络**（`Square + AvgPool + Log`） |
| **可训练参数总数** | **$791,268$** | **$278,054$** | **$40,644$** |
| **单次前向乘加数 (MACs)** | $307.99\text{ M}$ | $14.48\text{ M}$ | $27.23\text{ M}$ |
| **振荡型任务（MI / SMR）表现** | 严重过拟合，泛化极差 | 小样本被试内显著弱于 ShallowConvNet（需强数据增强或大跨被试集才追平） | **极强**（与精心调优的 FBCSP 持平甚至略优） |
| **锁相波形任务（P300 / ERN / MRCP）表现** | 易过拟合伪迹 | **强**（保留信号正负极性与精确潜伏期波形） | **显著退化！**（见下方致命边界解析） |

### ⚠️ 审稿级洞察：为什么 ShallowConvNet 在 P300 / ERP 任务上会遭遇滑铁卢？
请仔细审视第 3 层的平方算子 $f(u) = u^2$ 与长窗均值池化（$300\text{ ms}$）：
1. **极性抹除（Polarity Blindness）**：在事件相关电位（如 $+6\,\mu\text{V}$ 的 P300 正波 vs. $-6\,\mu\text{V}$ 的 N200 负波或伪迹负偏转）中，**电压的正负号（相位极性）就是最核心的判别特征**！一旦执行 $u^2$，$(+6)^2 = (-6)^2 = 36$，正负波形被彻底混为一谈！
2. **相位结构抹平**：长达 $300\text{ ms}$ 的时间池化把 ERP 精细的 `N100 -> P200 -> P300` 毫秒级波形起伏平均成了一团模糊的低频能量块。
这也直接引出了明天（Day 2）的核心命题：**我们能否设计出一个既能像 ShallowConvNet 一样提取频带专属空间滤波，又不硬编码 `x^2` 极性破坏、且参数量再压缩一个数量级（降至 $\sim 2,000$ 参数）的跨范式大一统架构？** 那就是大名鼎鼎的 **EEGNet**！

> 💡 **求职项目灵感火花（Portfolio Spark）**：  
> **「FBCSP-to-CNN Live Weight Transplanter（经典算法向神经网络的零训练权重热移植演示器）」**——既然我们在数学上证明了 ShallowConvNet 与 FBCSP 同构，你可以在一个小 Demo 中先用第 2 周的 `firwin` 带通核和第 3 周广义特征值解出的 CSP 矩阵，**直接硬编码赋值初始化进 ShallowConvNet 的第 1、2 层卷积权重**（零梯度训练即刻获得 $\sim 75\%$ 准确率！），随后开启 20 个 Epoch 的端到端微调，制作动图展示时域滤波器频率响应如何从死板的均匀矩形窗“活过来”自动聚拢到受试者真实的个体 $\mu/\beta$ 峰值频点上。面试官看到这一幕，立刻明白你对经典 DSP 与深度学习的底层贯通远超普通调包侠！

---

## 五、SWE / EE 实战避坑指南（Production Pitfalls）

1. **数值爆炸死穴：`log(0)` 与反向传播梯度奇点 $\frac{1}{0}$**  
   在手写或用 PyTorch 实现 ShallowConvNet 的 `Log` 层时，绝不可直接写 `torch.log(x)`！当某通道短暂断联全零或 ReLU/池化输出极小值 $x \to 0^+$ 时：
   - 前向传播 `log(0) = -inf`；
   - **更隐蔽的是反向传播**：$\frac{\partial \log(x)}{\partial x} = \frac{1}{x}$，当 $x = 10^{-30}$ 时梯度高达 $10^{30}$，一步更新直接把全网权重炸成 `NaN`！
   - **工业规范**：必须使用带安全下界截断的 `torch.log(torch.clamp(x, min=1e-6))`（正如 Lawhern 2018 附录表 6 明确注明的 $\epsilon$ 裁剪保护）。
2. **重采样时漏改 `K_t` 与 `Pool` 长度**：  
   开源代码库（如原始 `Braindecode`）默认针对 $250\text{ Hz}$ 设定 `K_t=25, Pool=75, Stride=15`。如果你的临床设备采样率是 $128\text{ Hz}$（半速）或 $500\text{ Hz}$（倍速），**必须严格按比例同步缩放** `K_t = round(0.10 * Fs)`、`Pool = round(0.30 * Fs)`、`Stride = round(0.06 * Fs)`，保持物理时间窗分别为 $100\text{ ms}$、$300\text{ ms}$、$60\text{ ms}$ 不变！

---

## 六、Day 1 核心小结与课后练习指引

- **今日核心结论**：
  1. 通用视觉 `3×3` CNN 在脑电上失效源于**极低单试次信噪比、百量级小样本、导联维度的非欧置换非不变性，以及时域核与采样率脱钩**。
  2. 将二维卷积解耦为 **`(1, K_t)` 时域选频卷积 + `(C, 1)` 全导联空间投影卷积**，是几乎所有现代脑电专用神经网络的第一性原理。
  3. **ShallowConvNet** 通过 `Square -> AvgPool -> Log` 精确实现了端到端可微的 **FBCSP**，擅长振荡功率解码但因平方抹除极性而不擅长 ERP；**DeepConvNet** 保留极性但参数量大近 7 倍，小样本下极易过拟合。

- **今日课后任务**（请前往 [Week05_Daily_Exercises.md](../exercises/Week05_Daily_Exercises.md) 完成 **Day 1 习题组 Q1.1 – Q1.3**）：
  - **Q1.1**：用置换矩阵 $P$ 严格证明 `(C, 1)` 空间卷积的通道置换等变性，并构造一个 4 通道反例证明 `3×3` 卷积在重排导联顺序后输出彻底改变。
  - **Q1.2**：当硬件采样率从 $250\text{ Hz}$ 切换至 $1000\text{ Hz}$ 时，推导并重算 ShallowConvNet 全部超参数与输出维度。
  - **Q1.3**：推导卡方分布对数变换的一阶泰勒方差稳定化性质，并分析 `clamp(min=eps)` 在前向与反向传播中的分段导数行为。
