# 第 11 周：神经数据工程标准（BIDS / NWB）、医疗电气与电刺激安全（IEC 60601-1 / Shannon 准则）及法规伦理合规（IEC 62304）

欢迎进入第 11 周学习！在经历了前 10 周从神经生物物理、信号处理、机器学习/深度学习解码到非平稳自适应与闭环系统工程的高强度训练后，本周我们将跨入决定**“实验室科研 Demo 能否真正拿到医疗器械注册证并安全植入人体”**的工业深水区——**临床神经数据标准、医疗电气与组织热安全、双向电刺激电荷损伤边界，以及医疗软件全生命周期法规（IEC 62304 / ISO 14971）与神经伦理**。

在真实的脑机接口企业（无论是 Neuralink、Synchron、Blackrock Neurotech，还是博睿康、脑虎科技、阶梯医疗、强脑科技）面试中，高级系统/软件工程师与初级算法调包侠的分水岭往往就在本周主题：**你写出的代码不仅要算得准、跑得快，更要保证数据遵循 FAIR 临床可追溯规范，且在硬件断连、模型吐出 `NaN` 或市电绝缘击穿的极端单一故障（Single-Fault Condition）下，绝不电伤或灼伤受试者哪怕一立方毫米的脑组织！**

---

## 一、本周每日学习计划表（共计约 17.5–19 小时）

| 天数 | 建议时长 | 核心讲义 / 资料 | 学习重点与产出目标 |
| :--- | :--- | :--- | :--- |
| **Day 1** | 2.0–2.5 h | [Day01_EEG_BIDS_and_iEEG_BIDS_Data_Engineering.md](lectures/Day01_EEG_BIDS_and_iEEG_BIDS_Data_Engineering.md) | 剖析私有无文档 `.mat`/`.npy` 为何摧毁临床多中心复现；吃透 **EEG-BIDS (Pernet et al., 2019)** 与 **iEEG-BIDS (Holdgraf et al., 2019)** 目录树、JSON 继承原则、`channels.tsv` vs `electrodes.tsv`、HED 事件分层描述符及 BrainVision / EDF+ 底层数值编码 |
| **Day 2** | 2.0–2.5 h | [Day02_Neurodata_Without_Borders_NWB_and_DANDI_Archive.md](lectures/Day02_Neurodata_Without_Borders_NWB_and_DANDI_Archive.md) | 掌握侵入式电生理与光学成像工业标准 **NWB (Rübel et al., 2022)** 四层解耦架构（HDMF、HDF5/Zarr）；重点攻克 SWE 核心数据结构——用 **`VectorData` + `VectorIndex` 类 CSR 交错数组**零浪费存储千通道不等长脉冲序列，并基于 HTTP Range Request 从 **DANDI Archive** 实现 $O(1)$ 远端懒加载切片 |
| **Day 3** | 2.0–2.5 h | [Day03_Medical_Electrical_Safety_IEC_60601_1_and_Thermal_Limits.md](lectures/Day03_Medical_Electrical_Safety_IEC_60601_1_and_Thermal_Limits.md) | 精通 **IEC 60601-1** 医用电气应用部分分级（Type B / BF / **CF 颅内与心脏直接浮地**）、正常态（NC $\le 10\,\mu\text{A}$）与单一故障态（SFC $\le 50\,\mu\text{A}$）患者漏电流红线、双重医疗隔离电源与数字光耦/容耦屏障设计，以及 **ISO 14708-3** 有源植入体脑组织温升（$< 1\text{–}2^\circ\text{C}$, 热流密度 $\lesssim 40\text{ mW/cm}^2$）功耗约束 |
| **Day 4** | 2.5 h | [Day04_Electrical_Stimulation_Safety_Shannon_Criteria_and_Microelectrodes.md](lectures/Day04_Electrical_Stimulation_Safety_Shannon_Criteria_and_Microelectrodes.md) | 建立双向脑机接口（ICMS / ECoG 刺激 / DBS）安全数学边界：推导电荷量 $Q$、电荷密度 $D$ 与圆盘电极边缘电流集中效应，吃透 **Shannon (1992) 安全方程** $\log_{10}(D) = k - \log_{10}(Q)$，并掌握皮层内微电极（$A < 2000\,\mu\text{m}^2$）下 Shannon 定律失效的物理原因与 **$Q \le 4\text{ nC/phase}$** 现代硬限值（Cogan et al., 2016） |
| **Day 5** | 2.5 h | [Day05_Medical_Software_Lifecycle_IEC_62304_ISO_14971_and_Neuroethics.md](lectures/Day05_Medical_Software_Lifecycle_IEC_62304_ISO_14971_and_Neuroethics.md) | 贯通 FDA（IDE / Breakthrough / PMA / De Novo）与国家药监局 NMPA 第三类创新医疗器械注册路径；掌握 **IEC 62304（Class A/B/C 软件安全分级与 SOUP 未知来源软件物理/进程隔离）**、**ISO 14971 FMEA 失效模式分析**（硬件看门狗、无线丢包 Dead-Man 安全态、`NaN/Inf` 拦截）及神经隐私侧信道攻击防御 |
| **Day 6** | 3.5–4.0 h | [Day06_Paper_Reading_Guide.md](lectures/Day06_Paper_Reading_Guide.md)<br>[Paper01_Pernet_2019_EEG_BIDS_Full_CN.md](papers/Paper01_Pernet_2019_EEG_BIDS_Full_CN.md)<br>[Paper02_Rubel_2022_NWB_and_Shannon_1992_Safety_CN.md](papers/Paper02_Rubel_2022_NWB_and_Shannon_1992_Safety_CN.md) | 逐段精读 **Pernet et al. (2019, *Scientific Data*)** EEG-BIDS 规范完整中文译本；深度研读 **Rübel et al. (2022, *eLife*)** NWB 数据语言生态架构（含同行评审争议复盘）与 **Shannon (1992, *IEEE TBME*)** 电刺激安全奠基模型的官方摘要与理论重构 |
| **Day 7** | 4.0 h | [Day07_Code_Lab_and_Weekly_Synthesis.md](lectures/Day07_Code_Lab_and_Weekly_Synthesis.md)<br>[week11_lab_bids_nwb_and_safety_interlock.py](labs/week11_lab_bids_nwb_and_safety_interlock.py)<br>[Week11_Daily_Exercises.md](exercises/Week11_Daily_Exercises.md) | 动手运行并剖析双引擎实战脚本（自动化 BIDS 合规校验器 + 512 神经元 NWB CSR 交错数组基准测试 + **IEC 62304 Class C 神经刺激安全联锁与 8 项 FMEA 故障注入测试套件**），闭卷完成 21 道课后习题并对照 [参考答案](exercises/Week11_Reference_Solutions.md) 核验 |

---

## 二、本周通关能力自检清单（Checklist）

完成本周学习后，请确认你能够不翻阅资料回答以下医疗级 BCI 核心工程问题：
- [ ] 在 EEG-BIDS / iEEG-BIDS 中，“电极（Electrode）”与“通道（Channel）”的严格物理定义有何本质区别？为什么根目录与受试者子目录同时存在 `*_eeg.json` 时，继承原则（Inheritance Principle）能消除多会话元数据冗余？
- [ ] 假设同时记录了 1000 个皮层神经元长达 2 小时的放电时间戳（发放率跨度 $0.5\text{–}80\text{ Hz}$），若用二维 `NaN` 填充稠密矩阵存储会浪费多少内存？NWB 的 `VectorData` + `VectorIndex` 是如何在不引入指针序列化开销的前提下，支持对任意第 $i$ 号神经元的 $O(1)$ 云端 HTTP Range 懒加载切片的？
- [ ] 为什么把一块连着受试者皮层 ECoG 电极（甚至头皮湿电极）的无隔离采集开发板，直接插在正连着墙上两孔市电充电器的笔记本电脑 USB 口上，会构成严重的 **IEC 60601-1 Type CF 单一故障微电击（Microshock）** 医疗事故隐患？
- [ ] 为什么在圆盘电极电刺激中，仅限制表面平均电荷密度 $D = Q/A$ 或仅限制总电荷量 $Q$ 都不足以保证脑组织安全？为什么当皮层内微电极几何面积缩小到 $A < 2000\,\mu\text{m}^2$（如 Utah 阵列做 S1 人工触觉微刺激）时，经典的 Shannon (1992) 宏电极比例定律会失效？
- [ ] 在一套用 PyTorch Transformer 解码运动意图并驱动轮椅或闭环电刺激器的医疗软件中，为什么绝不能把整个 Python 深度学习进程直接申报为 **IEC 62304 Class C**？如何利用 **SOUP 架构隔离（Architectural Segregation）** 将不可预测的 GPU 推理沙箱化在确定性 C/FPGA Class C 安全联锁监控器背后？

---

## 三、💡 本周求职趣味项目灵感火花（Portfolio Spark #11）

> **灵感主题：「NeuroGuard-62304 & BIDS-Linter」—— 双向神经调控电荷平衡与 Shannon 安全联锁故障注入测试台 + 零配置 BIDS/NWB 数据集浏览器**  
> 绝大多数来面试脑机接口公司的软件/算法候选人，简历上清一色写着“在 BCI Competition IV 数据集上把分类准确率提升了 2.3%”，却对**临床数据工程规范与医疗级功能安全架构**一无所知。若你在作品集中展示下面这套**“数据合规 + 硬件/固件级刺激安全联锁双模工作台”**，足以让医疗器械研发总监、系统架构师与法规注册负责人眼前一亮：
> 1. **左半屏（零配置 BIDS / NWB 云端流式探针台）**：拖入任意本地 EEG/iEEG-BIDS 文件夹或输入一条 DANDI Archive 公开数据集 URL，自动可视化目录继承树、3D 电极坐标（MNI / ACPC）、实时运行 BIDS 合规 Linter 标红缺失的工频/参考电极/坏道元数据，并通过 HTTP Range Request 秒级懒加载预览几十 GB 云端 NWB 文件中任意神经元的脉冲光栅图（Raster Plot）。
> 2. **右半屏（IEC 62304 Class C 双向电刺激安全联锁数字孪生）**：动态绘制双对数坐标下的 **Shannon $(Q, D)$ 安全相图与微电极 $4\text{ nC}$ 截断红线**，实时显示双相脉冲的净残余电荷积分器轨迹与双电层极化电压；提供交互式 **FMEA 故障注入按钮**（一键注入“上游 PyTorch 解码器吐出 `NaN`”、“阴阳极脉宽不对称导致单向净直流累积”、“蓝牙无线心跳包丢失 $>50\text{ ms}$”、“微电极脱落开路依从电压饱和”），同屏展示确定性状态机如何在单脉冲周期内切断输出、闭合泄放开关并生成带哈希链签名的 FDA 21 CFR Part 11 不可篡改审计日志！
