# 第 3 周 · Day 5 讲义：国际权威公开基准数据集全景指南、硬件同步触发工程与 MOABB 评测架构

> **预计学习时间**：2.0 小时（讲义精读 85 分钟 + 当日课后题 35 分钟）  
> **前置基础**：采样定理、常见脑电文件格式与矩阵维度规范、交叉验证防数据泄漏原则  
> **核心学术参考**：Tangermann et al. (2012), *Front. Neurosci.* (BCI Competition IV); Wang et al. (2017), *IEEE TNSRE* (Tsinghua 35-Subject SSVEP Benchmark); Jayaram & Barachant (2018), *J. Neural Eng.* (`MOABB`: Mother of all BCI Benchmarks); Kothe et al. (2025), *Imaging Neuroscience* (`DOI: 10.1162/IMAG.a.136`, Lab Streaming Layer).

---

## 一、为什么算法工程师必须精通“黄金公开基准数据集”？

在脑机接口企业研发与学术发表中，如果你在自采的 3 个人私有数据上汇报“准确率达到 $98\%$”，任何资深面试官或审稿人都会打一个巨大的问号：*是不是前额肌电泄漏？是不是会话内随机打乱（Random K-Fold）导致相邻重叠窗口高度自相关作弊？*  
反之，如果你能脱口而出算法在 **BCI Competition IV Dataset 2a** 的跨天（Cross-Session）准确率和在 **清华 35 人 40 目标 SSVEP Benchmark** 在 $0.5\text{ s}$ 窗口下的 ITR，你就站在了全球统一的度量衡之上！

下面为你整理非侵入式四大范式最核心的 **工业与学术四大黄金基准数据集参数速查手册**：

| 数据集标准名称 | 所属范式与任务类别 | 受试者与会话结构 | 通道配置与采样率 | 单试次时序与关键工程特征 |
| :--- | :--- | :--- | :--- | :--- |
| **BCI Competition IV Dataset 2a**<br>(Graz / Brunner et al., 2008) | **四分类运动想象（MI）**<br>左手 (1)、右手 (2)、双足 (3)、舌头 (4) | **9 名受试者 $\times$ 2 天独立会话**（Session T 训练日 + Session E 评估日），每会话 6 runs $\times$ 48 = **288 试次**（每类 72 试次） | **22 导头皮 EEG**（覆盖感觉运动区）+ **3 导单极 EOG**；采样率 **$250\text{ Hz}$**（硬件 $0.5\text{–}100\text{ Hz}$ 带通 + $50\text{ Hz}$ 陷波） | $t=0$ 提示音+十字；$t=2.0\text{ s}$ 箭头出现持续 $1.25\text{ s}$；想象至 $t=6.0\text{ s}$。**黄金切窗：`[2.5, 6.0] s` 或 Cue 后 `[0.5, 3.5] s`**；含实验前睁闭眼/眼球运动校准段用于 EOG 回归去噪。 |
| **BCI Competition IV Dataset 2b**<br>(Graz / Leeb et al., 2008) | **二分类运动想象（MI）**<br>左手 vs. 右手（含无反馈与有笑脸在线视觉反馈 runs） | **9 名受试者 $\times$ 5 次会话**（前 2 次无反馈，后 3 次带实时连续反馈），共约 720 试次/人 | **极简 3 导双极 EEG（`C3`, `Cz`, `C4`）** + **3 导 EOG**；采样率 **$250\text{ Hz}$** | 专为检验**少通道便携式头环算法鲁棒性**与跨会话反馈域偏移设计的试金石数据集！ |
| **Tsinghua SSVEP Benchmark**<br>(Wang et al., 2017 *IEEE TNSRE*) | **40 目标高速 SSVEP 拼写器**<br>采样正弦 **JFPM**（$8.0\text{–}15.8\text{ Hz}, \Delta f = 0.2\text{ Hz}, \Delta\phi = 0.35\pi$） | **35 名受试者**（8 名有经验 + 27 名纯新手），每人 6 blocks $\times$ 40 目标 = **240 试次** | Synamps2 **64 导全脑 EEG**（标准算法常取枕区 **9 导：`Pz, PO5, PO3, POz, PO4, PO6, O1, Oz, O2`**）；降采样至 **$250\text{ Hz}$** | $0.5\text{ s}$ 视觉导引 + **$5.0\text{ s}$ 刺激闪烁** + $0.5\text{ s}$ 休息。评估 $d\text{ s}$ 短窗时标准切窗为刺激起点后 **`[0.14 s, 0.14 + d s]`**（补偿 $140\text{ ms}$ 视觉延迟！）；另有配套 **BETA 数据集（70 人实景采集）** 检验大规模泛化。 |
| **BNCI Horizon 2020 ERP & ErrP 系列**<br>(如 `BNCI2014-009` P300 / `BNCI2015-013` ErrP) | **P300 矩阵拼写器**（ALS 患者与健康人）及 **交互式光标控制 ErrP**（正确动作 vs. 错误动作监测） | P300：10–16 名受试者多会话；ErrP（Chavarriaga & Millán）：6 名受试者 $\times$ 2 天，每会话约 10 blocks（设定约 $20\%$ 错误率） | 16–64 导 EEG（BioSemi / g.USBamp），采样率 $256\text{ Hz}$ 或 $512\text{ Hz}$ | 直接用于验证 xDAWN 空间滤波、黎曼几何 ERP 协方差分类（Barachant & Congedo, 2014）以及跨天 ErrP 解码器稳定性。 |

### 工业级脑电存储格式快速扫盲（SWE 必知 IO 细节）
在工程处理中你会遇到四类主流底层二进制格式，读取时务必核对物理量纲（**MNE-Python 内部统一强制转换为国际单位制伏特 `Volts [V]`**，即 $10\,\mu\text{V}$ 在数组中存为 `1.0e-5`，切勿误当成微伏导致正则化超参数差出 $10^{12}$ 倍！）：
1. **`.gdf`（General Data Format for Biosignals）**：BCI Competition IV 2a/2b 官方格式，支持单文件多采样率通道与标准十进制/十六进制事件表（如 `0x0301 = 769` 代表左手 Cue、`0x0302 = 770` 右手、`0x0303 = 771` 双足、`0x0304 = 772` 舌头、`0x03FF = 1023` 伪迹坏试次标记）。
2. **`.edf / .bdf`（European Data Format / BioSemi 24-bit Format）**：医院多导睡眠图与 BioSemi ActiveTwo 标配，其中 `.bdf` 采用紧凑 24-bit 有符号整数存储直流耦合高精度信号，并在最后一个状态通道（Status / `STI 014`）按比特位编码硬件触发脚电平。
3. **BrainVision 三件套（`.vhdr` 文本头文件 + `.vmrk` 事件标记文件 + `.eeg` 纯二进制矩阵）**：科研级 Brain Products 放大器与 BIDS（Brain Imaging Data Structure）国际神经影像标准官方推荐格式。
4. **`.xdf`（Extensible Data Format）**：现代多模态实时流框架 **Lab Streaming Layer (LSL)** 的原生录制格式，单文件内同步封装多路异构时间流（如 $500\text{ Hz}$ EEG 流 + $120\text{ Hz}$ 眼动仪流 + 不规则键盘/游戏事件流）及其双端时钟漂移校正回归参数。

---

## 二、决定锁相范式生死的系统工程细节：硬件 TTL 触发 vs. 软件时间戳抖动（Jitter）

> **[!CAUTION] 这是无数软件工程师入职 BCI 公司第一个月踩过的最大工程天坑！**  
> 如果你在写一套 SSVEP、c-VEP、P300 或 ErrP 采集上位机时，用 Python 主线程在调完 `canvas.draw()` 后顺手发一个 UDP 包或蓝牙串口字节给脑电接收程序打上“当前系统时间 `time.time()`”作为刺激起点 $t = 0$，**你的锁相解码准确率可能会从 $95\%$ 直接暴跌到 $30\%$！**

让我们用信号与系统数学严格算清楚为什么！

### 1. 固定延迟（Constant Offset $\mu_\tau$）vs. 随机抖动（Random Jitter $\sigma_\tau$）的天壤之别
设真实光子从屏幕发出时刻为 $t_{\text{true}} = 0$，但软件打进数据流的事件标记时刻偏离了随机变量 $\Delta t_k = \mu_\tau + \epsilon_k$，其中 $\mu_\tau$ 为恒定偏移，$\epsilon_k \sim \mathcal{N}(0, \sigma_\tau^2)$ 为每试次随机波动的**时间戳抖动（Timing Jitter）**：
- **恒定偏移 $\mu_\tau$（例如固定滞后 $25\text{ ms}$）完全无害（只要跨天一致）**：它仅仅把截取的模板整体平移了 $25\text{ ms}$，等效于在视觉通路延迟 $135\text{ ms}$ 上加了一个常数，个体模板 IT-CCA 或 SWLDA 照常精准匹配！
- **随机抖动 $\sigma_\tau$ 则是高频锁相信号的毁灭性杀手！**  
  考察频率为 $f$ 的锁相正弦分量 $s(t) = A\cos(2\pi f t)$。当每个试次切片窗口发生独立高斯时间抖动 $\epsilon_k \sim \mathcal{N}(0, \sigma_\tau^2)$ 时，跨试次期望模板变为原波形与高斯概率密度函数的卷积：
  $$\mathbb{E}_{\epsilon}\big[A\cos(2\pi f (t + \epsilon))\big] = A\cos(2\pi f t) \cdot \mathbb{E}_{\epsilon}[\cos(2\pi f \epsilon)] = A\cos(2\pi f t) \cdot \underbrace{\exp\left(-2\pi^2 f^2 \sigma_\tau^2\right)}_{\text{等效高斯低通衰减因子 } H(f)!}$$

请立刻代入真实工程数字感受这一指数衰减的恐怖杀伤力：
- 假设蓝牙/Wi-Fi 无线包重传 + OS 线程调度 + 未锁 VSync 屏幕刷新造成了看似微不足道的 **$\sigma_\tau = 15\text{ ms}$（$0.015\text{ s}$）标准差抖动**：
  - 对于 **运动想象 ERD 包络**（包络变化特征频率 $f_{\text{env}} \approx 0.5\text{ Hz}$）：$\exp(-2\pi^2 \times 0.25 \times 0.015^2) = \mathbf{0.9989}$（仅损失 $0.1\%$，几乎毫无影响！）。
  - 对于 **$15\text{ Hz}$ SSVEP 基频**：$\exp(-2\pi^2 \times 15^2 \times 0.015^2) = \exp(-1.00) = \mathbf{0.368}$（基频振幅直接腰斩跌剩 $36.8\%$，功率暴跌 $-8.7\text{ dB}$！）。
  - 对于 **$30\text{ Hz}$ SSVEP 二次谐波或 c-VEP 快速跳变沿**：$\exp(-2\pi^2 \times 30^2 \times 0.015^2) = \exp(-4.00) = \mathbf{0.018}$（**$98.2\%$ 的锁相信号被彻底抹平消失！**）。

### 2. 工业级三重同步标准方案（从金标准到无线补偿）

```mermaid
flowchart LR
    GPU["刺激主机显卡渲染\nVSync 帧翻转"] --> PD["屏幕边角贴附光电二极管\n(Photodiode 真实光子检测!)"]
    PD -->|"零软件延迟硬连线\nTTL 脉冲 (< 0.1 ms)"| AMP["脑电放大器专用数字触发口\n(Trigger In / STI 014 与 ADC 同源时钟采样!)"]
    GPU -.->|"次优方案: 并口/USB-TTL 硬件同步脚\n或 LSL 时钟漂移线性回归 + 固定设备吞吐延迟标定"| AMP
```

1. **医疗/科研最高金标准：屏幕光电二极管（Photodiode）直连放大器硬件 Trigger 口（`STI 014`）**  
   在显示器左上角专门留出一块 $2 \times 2\text{ cm}$ 的同步黑白块，刺激亮起的第一帧该块同步变白；紧贴屏幕表面的光电二极管瞬间导通，输出 $3.3\text{ V}/5\text{ V}$ TTL 上升沿直接送入脑电放大器芯片的同步数字 GPIO 通道，与全部脑电通道由**同一颗晶振时钟同拍锁存**！此时包括显卡渲染管线、HDMI 传输和液晶响应在内的全部软件/显示抖动被 **100% 物理旁路归零**（抖动 $< 1 / f_s \le 1\text{ ms}$）！
2. **便携无线设备方案：Lab Streaming Layer (LSL, Kothe et al., 2025 `DOI: 10.1162/IMAG.a.136`)**  
   当使用无硬件 Trigger 线缆的便携蓝牙/Wi-Fi 脑电设备时，LSL 通过局域网周期性双向时间戳握手（类似 NTP 协议）实时估计采集端与刺激端单调时钟的线性偏置与时钟频率漂移（Clock Drift），达到亚毫秒级**软件时钟对齐**。但正如 Kothe et al. (2025) 在官方论文摘要中特别警示的那样：**LSL 本身无法自动获知蓝牙协议栈打包缓冲或硬件内部 FIFO 造成的设备端吞吐延迟与抖动，上线前必须用光电二极管或方波发生器做一次端到端物理回路测试标定（Loopback Latency Test）！**

---

## 三、切片（Epoching）基线校正铁律与 `MOABB` 零数据泄漏评测架构

### 1. 不同范式的分段基线校正（Baseline Correction）生死法则
从连续数据流切出形状为 `(N_channels, N_times)` 的试次矩阵后，是否需要减去事件前静息窗口均值？
- **ERP / P300 / ErrP（时域幅值特征）$\implies$ 必须执行逐通道减均值基线校正！**  
  通常取刺激呈现前 **`[-200, 0] ms`（或 `[-100, 0] ms`）** 计算每通道直流均值 $\mu_{c, \text{pre}}$ 并从整个 `[0, 600] ms` 窗中减去，消除 $0.1\text{ Hz}$ 高通滤波器残余的慢皮层电位漂移偏置。**切忌拿刺激后的区间当基线！**
- **MI（频带功率相对变化）$\implies$ 频域除法/分贝基线归一化（对离线时频图），在线 CSP 空间滤波直接依赖带通（如 `8–30 Hz`）零均值化后计算协方差矩阵**，无需时域减 `[-200, 0] ms` 电压均值。
- **SSVEP（窄带锁相相关）$\implies$ 带通滤波（如 `6–90 Hz`）本身已彻底滤除直流与慢漂**，直接截取 `[0.14, 0.14 + d] s` 计算皮尔逊相关或 CCA 即可（相关系数内部自动去均值）。

### 2. `MOABB`（Mother of all BCI Benchmarks）软件工程设计哲学
Vinay Jayaram 与 Alexandre Barachant（2018）发起的开源框架 **`MOABB`** 是当今国际 BCI 算法评测的事实工业标准（底层无缝对接 `MNE-Python` 与 `scikit-learn` `Pipeline`）。理解其三层解耦抽象，能帮你在编写公司内部模型训练平台时彻底杜绝**三大常见数据泄漏（Data Leakage）灾难**：

1. **三层正交解耦设计**：
   - **`Dataset` 层**：只负责声明元数据、自动下载校验原始文件并吐出未污染的连续 `mne.io.Raw` 会话字典 `{subject_id: {session_id: {run_id: Raw}}}`。
   - **`Paradigm` 层**（如 `MotorImagery(fmin=8, fmax=32)`, `SSVEP()`, `P300()`）：统一规定所有对比算法必须使用**完全相同的带通滤波参数、完全相同的切片时间窗与完全相同的通道子集**——彻底终结以往论文“A 算法偷偷用了 22 导 + `4–40 Hz`，却跟只用 3 导 + `8–12 Hz` 的 B 算法比准确率”的不公平乱象！
   - **`Evaluation` 层**：严格定义三大难度递增的工业真实场景：
     1. **`WithinSessionEvaluation`（会话内交叉验证）**：在同一天的不同独立采集块（Runs/Blocks）之间做分组交叉验证（`GroupKFold` by `run`——**严禁把同一连续块内重叠滑窗样本随机拆进训练集和测试集！**）。
     2. **`CrossSessionEvaluation`（跨天评估）**：用第 1 天会话（Session T）全部数据训练，直接锁定参数在数天后佩戴的 Session E 上盲测（检验电极重戴位置偏移与跨天脑状态漂移！）。
     3. **`CrossSubjectEvaluation`（跨受试者零校准评估 Leave-One-Subject-Out, LOSO）**：在其余 $S-1$ 名受试者数据上训练，在从未见过的新用户身上**零样本即戴即用（Zero-Shot Plug-and-Play）**盲测！

2. **铁律：一切有监督/无监督空间变换必须封装在 `sklearn.pipeline.Pipeline` 内部！**  
   无论是 ICA 伪迹矩阵拟合、标准化 `StandardScaler`、CSP 空间滤波器求解、xDAWN 投影还是黎曼切空间参考均值点计算，**绝不允许在切分 Train/Test 之前对着全集 `X_all` 调用 `.fit()`**！哪怕是无标签的协方差白化（Euclidean Alignment / Whitening），若提前在测试集整批未来样本上算全局平均协方差，也会构成严重的**非因果前瞻泄漏（Look-Ahead Transductive Leakage）**！

> 💡 **求职项目灵感火花（Portfolio Spark）**：  
> 你可以编写一套轻量级 **「BCI 数据集质检与同步抖动取证命令行工具（EEG-Forensics CLI）」**：输入任意 `.gdf / .edf / .xdf` 原始文件，自动输出：① 触发器间隔抖动异常检测报告、② 前额 `Fp1/Fp2` 眼电与任务标签的互信息作弊审计（排查模型是否靠偷学眨眼分类！）、③ 通道接触阻抗劣化/平顶饱和故障定位热力图，以及 ④ 严格符合 `MOABB` 零泄漏规范的一键基线跑分卡。在面试注重工程规范的医疗器械级 BCI 团队时，这种“数据质量守门人”工具比多调 $1\%$ 准确率的炼丹脚本更能赢得技术总监的信任！

---

## 四、Day 5 核心小结与课后练习指引

- **今日核心公式与结论**：
  1. BCI Competition IV 2a/2b（MI）、Tsinghua 35-Subject Benchmark（40 目标 SSVEP）与 BNCI Horizon 2020（P300/ErrP）构成了衡量非侵入式算法的三大国际基准标尺。
  2. 触发器随机时间抖动 $\sigma_\tau$ 以高斯低通因子 $\exp(-2\pi^2 f^2 \sigma_\tau^2)$ 指数级扼杀高频锁相信号（SSVEP 谐波与 c-VEP），必须使用光电二极管硬件 TTL 打标或经物理回路标定的 LSL 时钟同步。
  3. 科学评测必须严格区分会话内（按独立 Run 分组）、跨天（Cross-Session）与跨被试（LOSO）三类边界，杜绝任何预处理跨集泄漏。

- **今日课后任务**（请前往 [Week03_Daily_Exercises.md](../exercises/Week03_Daily_Exercises.md) 完成 **Day 5 习题组 Q5.1 – Q5.3**）：
  - **Q5.1**：利用傅里叶特征函数推导高斯触发抖动等效传递函数 $H(f) = \exp(-2\pi^2 f^2 \sigma_\tau^2)$，并反推若要求 $40\text{ Hz}$ SSVEP 谐波幅度损失不超过 $10\%$，硬件/软件总触发抖动标准差 $\sigma_\tau$ 必须控制在多少毫秒以内！
  - **Q5.2**：计算 BCI Competition IV Dataset 2a 单会话原始内存占用并审查一段存在 **3 处隐蔽数据泄漏 Bug** 的新人评测代码。
  - **Q5.3**：分析为什么 P300 切片若误用 `[0, +200] ms` 代替 `[-200, 0] ms` 做基线扣除会人为制造虚假反向极性伪峰。
