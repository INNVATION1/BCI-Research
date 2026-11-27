# 第 12 周：终极封顶项目蓝图、趣味求职作品集宝库、脑机企业技术栈全景与面试决胜指南

欢迎来到 `BCI-Research` 12 周系统课程的**收官决胜周（Grand Finale）**！经过前 11 周的高强度锤炼，你已经走完了绝大多数转行者需要摸索两年的弯路：从 Hodgkin-Huxley 离子通道电路与 ADS1299/Intan 模拟前端，到黎曼几何切空间、欧氏迁移对齐与因果 EEGNet，再到皮层内脉冲频带功率（SBP）、ReFIT 闭环卡尔曼滤波、*Nature* 脑语 CTC+LLM 解码，最后筑牢了 LSL 时钟同步、无锁环形缓冲、NWB/BIDS 数据规范与 IEC 62304 医疗软件安全防线。

本周只有两个核心使命：
1. **点燃创造力，选定并架构你的“求职破局代表作”**：为你呈献 **6 个兼具极客趣味与硬核工程深度的创意 BCI 项目方案**，以及无创实时流（`RT-NeuroStream`）与侵入式群体解码（`IntraDecode-NWB`）两套生产级架构蓝图；
2. **精准对标国内外头部 BCI 企业，打赢简历关、代码关与系统设计关**：将你独特的 **“EE 硬件信号直觉 + SWE 工业软件实力”** 转化为面试官无法拒绝的核心竞争力。

---

## 一、本周每日学习与冲刺计划表（共计约 17.5–19 小时）

| 天数 | 建议时长 | 核心讲义 / 资料 | 学习重点与产出目标 |
| :--- | :--- | :--- | :--- |
| **Day 1** | 2.0 h | [Day01_Creative_Portfolio_Menu_Six_Showstopper_Projects.md](lectures/Day01_Creative_Portfolio_Menu_Six_Showstopper_Projects.md) | 深度拆解 **6 大趣味硬核求职作品集蓝图**（零校准黎曼街机、300ms 潜意识 ErrP 纠错 AI 副驾、脑语脉冲流打字机、神经漂移自愈光标竞技场、微秒级共享内存神经总线、在线皮层溯源三维机械臂） |
| **Day 2** | 2.0 h | [Day02_Capstone_Track_A_NonInvasive_RealTime_Engine_Blueprint.md](lectures/Day02_Capstone_Track_A_NonInvasive_RealTime_Engine_Blueprint.md) | 掌握 **Track A（`RT-NeuroStream` 无创实时闭环引擎）** 生产级工程蓝图：目录分层、YAML 配置、LSL 采集线程、零分配环形缓冲、因果 DF2T 滤波组、在线收缩 EA、ONNX/NumPy 双后端与比特级等价 CI 测试 |
| **Day 3** | 2.0 h | [Day03_Capstone_Track_B_Invasive_NWB_Population_Decoder_Blueprint.md](lectures/Day03_Capstone_Track_B_Invasive_NWB_Population_Decoder_Blueprint.md) | 掌握 **Track B（`IntraDecode-NWB` 侵入式群体解码基准）** 工程蓝图：DANDI 真实灵长类/人类 NWB 云端流式读取、2 kHz SBP 与阈值穿越提取、ReFIT-KF 闭环仿真、因果 GRU-CTC 解码与跨日流形对齐评测 |
| **Day 4** | 2.0 h | [Day04_Global_and_China_BCI_Company_TechStack_Deep_Map.md](lectures/Day04_Global_and_China_BCI_Company_TechStack_Deep_Map.md) | 全景梳理国内外四大 BCI 赛道代表企业（Neuralink / Synchron / Blackrock / 脑虎 / 阶梯 / 智冉 / 博睿康 / 强脑等）的真实硬件参数、算法栈与 JD 关键词到第 1–11 周技能的精准映射 |
| **Day 5** | 2.0 h | [Day05_Resume_Positioning_and_System_Design_Interview_Playbook.md](lectures/Day05_Resume_Positioning_and_System_Design_Interview_Playbook.md) | 掌握 **EE+SWE 转行简历重构术（附 Before/After 实战改写）**、GitHub 90 秒动图展示策略，以及 **3 道端到端 BCI 系统设计面试大题**（含带宽/热功耗/延迟信封计算与故障降级矩阵） |
| **Day 6** | 4.0 h | [Day06_Paper_Reading_Guide.md](lectures/Day06_Paper_Reading_Guide.md)<br>[Paper01_Edelman_He_2019_Continuous_Robotic_Arm_BCI_Notes_CN.md](papers/Paper01_Edelman_He_2019_Continuous_Robotic_Arm_BCI_Notes_CN.md)<br>[Paper02_Twelve_Week_Landmark_Atlas_and_Evolution_CN.md](papers/Paper02_Twelve_Week_Landmark_Atlas_and_Evolution_CN.md) | 精读 *Science Robotics* 无创连续源成像机械臂里程碑合规精读笔记本（Edelman et al., 2019），并纵览横跨 70 余年（1952–2025）的 **12 周全课程必读论文演化总图谱** |
| **Day 7** | 4.0 h | [Day07_Code_Lab_and_Weekly_Synthesis.md](lectures/Day07_Code_Lab_and_Weekly_Synthesis.md)<br>[week12_lab_end_to_end_capstone_prototype.py](labs/week12_lab_end_to_end_capstone_prototype.py)<br>[Week12_Daily_Exercises.md](exercises/Week12_Daily_Exercises.md) | 运行并剖析贯通三阶段的微缩全栈引擎 `MiniNeuroCore`（实测单包 P99 延迟 $< 300\,\mu\text{s}$），闭卷挑战 **20 道全栈技术模拟面试真题** 并对照 [Strong-Hire 参考解析](exercises/Week12_Reference_Solutions.md) 查漏补缺 |

---

## 二、12 周全栈脑机接口毕业能力总验收清单（Graduation Checklist）

在正式投出第一份 BCI 研发岗位简历前，请逐项勾选核验你的三阶段核心内功：

### 第一阶段验收：电生理物理底座、DSP 与非侵入式解码（Weeks 01–06）
- [ ] **物理与模拟前端直觉**：能清晰解释为何头皮 EEG 主要反映第 V 层锥体神经元同步突触后电位（$\propto N$ 相干叠加）而非单个动作电位，并能定量核算电极接触阻抗失配 $\Delta Z_e$ 如何将 $50\text{ Hz}$ 共模干扰转化为差模伪迹及右腿驱动（DRL）的抑制机理。
- [ ] **因果与非因果 DSP 铁律**：能盲写出 Direct-Form II Transposed（DF2T）级联双二阶节差分方程，明确说出在线分块流处理中丢失状态寄存器 `zi` 的灾难后果，以及离线 `filtfilt` 造成刺激前时间泄露的物理原因。
- [ ] **空间滤波与黎曼几何**：能在白板上推导共空间模式（CSP）广义特征值问题，严格区分空间滤波器 $W$ 与前向生理空间模式 $A$；理解 SPD 协方差矩阵欧氏均值“膨胀效应（Swelling Effect）”与黎曼切空间映射原理。
- [ ] **深度先验与无校准迁移**：能逐层解释 EEGNet 卷积核尺寸与物理频带的对应关系，掌握无监督欧氏对齐（EA：$\tilde{X} = \bar{R}^{-1/2} X$）消除跨被试协变量偏移的代数条件，并在评测中严防“先全局滤波/归一化/重叠滑窗再随机切分”的数据泄露。

### 第二阶段验收：侵入式微电极、闭环控制与现代神经序列解码（Weeks 07–09）
- [ ] **微电极脉冲与低功耗特征**：熟练运用共中位数参考（CMR）、Quiroga 中位数绝对偏差噪声估计（$\sigma_n = \text{median}(|x|)/0.6745$），并能从信噪比与植入体功耗预算定量论证为何 **$300\text{–}1000\text{ Hz}$ 脉冲频带功率（SBP @ 2 kHz）** 成为现代无线植入式运动 BCI 的黄金特征。
- [ ] **离线指标悖论与闭环卡尔曼控制**：深刻理解为何“离线速度皮尔逊相关系数 $r$ 高 $\neq$ 在线闭环光标可控”，完整掌握 **ReFIT-KF** 的意图向量重指向校准与已知光标位置协方差归零两步核心设计。
- [ ] **高速脑语序列解码与双向安全刺激**：掌握 **Day-Specific Linear Adapter + 因果 GRU + CTC 前缀束搜索 + 语言模型重打分** 端到端链路，以及双向皮层微刺激（ICMS）的**阴极先导电荷平衡双相脉冲**电化学铁律。

### 第三阶段验收：毫秒级实时软件工程、数据标准与医疗合规（Weeks 10–12）
- [ ] **跨设备时间同步与亚毫秒流处理**：能推导 LSL 基于四时间戳往返探测与在线线性回归同时消除固定时钟偏移与晶振频偏（ppm）的机制，能够设计零动态内存分配环形缓冲区与共享内存零拷贝 IPC（确保单包计算延迟抖动可控）。
- [ ] **工业数据生态与医疗法规红线**：熟练读写 `EEG-BIDS` 与 `NWB`（含 `Units` 锯齿脉冲数组）标准文件，掌握 **IEC 60601-1 CF 型防微电击隔离**、**Shannon 刺激电荷密度判据（$k \approx 1.5\text{–}1.85$）** 以及 **IEC 62304** 软件故障联锁看门狗（`NaN` 隔离、断连驻停、速度/电荷硬限幅）架构。

---

## 三、💡 终极求职趣味项目选型决策罗盘（Portfolio Compass #12）

> **致即将开启求职实战的你**：  
> 学完 12 周课程后，不要急着海投简历——花 **2–3 个周末** 从 [Day 1 六大创意项目菜单](lectures/Day01_Creative_Portfolio_Menu_Six_Showstopper_Projects.md) 中挑选 **1 个最具个人特色的主打项目**，用工业级代码标准写好单元测试、P99 延迟成绩单与一张 **90 秒一镜到底高清演示 GIF** 放在 GitHub `README.md` 置顶位置。请使用下方决策罗盘锁定你的最佳拍档：

| 你的首要目标岗位画像 | 首选王牌主项目（主攻视觉冲击与岗位精准咬合） | 推荐底层架构底座 | 面试官打开你 GitHub 前 30 秒看到的杀手锏亮点 |
| :--- | :--- | :--- | :--- |
| **侵入式神经解码算法岗**<br>*(脑虎 / 阶梯 / 智冉 / Neuralink / Blackrock)* | **Project 3: MindScribe-LLM**（脑语实时打字机）<br>*或* **Project 4: CursorArena**（神经漂移自愈光标沙盘） | Track B (`IntraDecode-NWB`) | 真实人类/灵长类 DANDI NWB 微电极脉冲瀑布流 $\to$ 跨日线性适配 + 因果束搜索 / ReFIT 抗 40% 漂移实时对比面板！ |
| **实时闭环系统 / 平台基础设施岗**<br>*(所有侵入式、半侵入式及高端采集设备企业最急缺岗！)* | **Project 5: NeuroBus-ZeroCopy**（微秒级共享内存神经流框架） | Track A + POSIX `shared_memory` | 单机承载 $1024\text{ ch} \times 30\text{ kHz}$（$61.4\text{ MB/s}$）合成宽带脉冲流，SeqLock 零拷贝 IPC P99 抖动 $< 500\,\mu\text{s}$ + IEC 62304 故障注入全绿报告！ |
| **无创医疗康复 / 脑控机器人算法岗**<br>*(博睿康 / 念通 / 臻泰 / g.tec)* | **Project 6: Continuous-NeuroArm-3D**（在线皮层溯源三维机械臂） | Track A (`RT-NeuroStream`) | 复现 *Science Robotics* 在线加权最小范数源成像（WMNE）左/右手结热力点亮 + 卡尔曼连续驱动三维七自由度机械臂追球！ |
| **智能穿戴 / 新型人机交互与 AI 融合岗**<br>*(强脑科技 / 柔灵 / Emotiv / 前沿 HCI 实验室)* | **Project 1: MindArcade**（10 秒零校准黎曼街机）<br>*或* **Project 2: AI-ErrP Co-Pilot**（潜意识纠错副驾） | Track A (`RT-NeuroStream`) | 切陌生被试 10 秒无标签 `OnlineEA` 热身直接开玩，或凝视 AI 走错一步后 $300\text{ ms}$ 内脑电 `FCz` 自动撤回并在线训练 RL 策略！ |

现在，请翻开 [Day 1 讲义](lectures/Day01_Creative_Portfolio_Menu_Six_Showstopper_Projects.md)，开启你的终极封顶之旅！
