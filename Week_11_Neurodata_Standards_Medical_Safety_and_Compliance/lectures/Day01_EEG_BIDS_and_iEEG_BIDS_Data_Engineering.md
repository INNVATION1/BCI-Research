# 第 11 周 · Day 1 讲义：临床神经数据工程基石 —— EEG-BIDS 与 iEEG-BIDS 标准规范

> **预计学习时间**：2.0–2.5 小时  
> **前置基础**：第 1 周 Day 2（国际 10-20 导联与皮层解剖坐标）、第 1 周 Day 5（采集放大器通道、物理参考电极、硬件滤波与接触阻抗）、JSON / TSV 结构化数据建模与软件工程元数据治理  
> **核心学术参考**：Pernet, C. R., Appelhoff, S., Gorgolewski, K. J., et al. (2019), *EEG-BIDS, an extension to the brain imaging data structure for electroencephalography*, *Scientific Data*, 6, 103 (`DOI: 10.1038/s41597-019-0104-8`); Holdgraf, C., Appelhoff, S., Bickel, S., et al. (2019), *iEEG-BIDS, extending the Brain Imaging Data Structure specification to human intracranial electrophysiology*, *Scientific Data*, 6, 102 (`DOI: 10.1038/s41597-019-0105-7`); Wilkinson, M. D., et al. (2016), *The FAIR Guiding Principles for scientific data management and stewardship*, *Scientific Data*, 3, 160018.

---

## 一、为什么“裸奔”的 `.mat` 与 `.npy` 文件会摧毁一家临床 BCI 初创公司？

在高校实验室写论文时，许多研究生习惯在实验结束后随手执行一行代码：
```python
np.save("subj3_run2_good_filtered.npy", data)
# 或者 scipy.io.savemat("patient_ecog_v2_final_FINAL.mat", {"X": X, "y": y})
```
在单人单课题的短期冲刺中，这看似高效；但当你进入一家正在推进多中心临床试验（Multi-Center Clinical Trial）的脑机接口企业，这种无模式（Schema-less）、自创命名的“野生数据转储（Ad-hoc Data Dump）”会在半年内演变成灾难性的工程技术债：

1. **物理量纲与采样基准彻底失踪**：矩阵 `X` 的形状是 `(64, 300000)`，它的单位究竟是微伏（$\mu\text{V}$）、伏特（$\text{V}$），还是 Intan RHD2164 尚未乘上 $0.195\,\mu\text{V/LSB}$ 的原始整型 ADC 码值？采样率是 $1000\text{ Hz}$ 还是 $1024\text{ Hz}$（BioSemi 常用 $2^n$ 采样率）？
2. **预处理状态黑盒化引发致命信号畸变**：数据在落盘前是否已经开了硬件 $0.1\text{–}250\text{ Hz}$ 抗混叠滤波器或 $50\text{ Hz}$ 工频陷波器？采集时的物理参考电极是头顶 `FCz`、单侧乳突 `M1`，还是颅内某颗位于白质（White Matter）的深部电极触点？如果下游算法工程师不知情，对已经做过局部双极参考的通道盲目再做一次全脑共同平均参考（CAR），空间拓扑将被彻底扭曲。
3. **硬件厂商私有格式的“巴别塔困境”**：正如 Pernet et al. (2019) 所指出的，全球神经科学领域有超过 10 家主流脑电设备制造商（Brain Products、BioSemi、Compumedics Neuroscan、EGI/Philips、g.tec、ANT Neuro、Nihon Kohden、博睿康 Neuracle 等），每家都维护着互不兼容的私有二进制格式，缺乏商业动力互通。
4. **临床注册审评的“数据完整性（Data Integrity）”一票否决**：无论是向美国 FDA 提交 IDE / PMA 临床试验数据，还是向中国国家药监局（NMPA）递交第三类医疗器械临床核查资料，监管机构严格要求遵循 **ALCOA+ 原则**（可归属 Attributable、清晰可读 Legible、同步记录 Contemporaneous、原始 Original、准确 Accurate）与 **FAIR 原则**（可发现 Findable、可访问 Accessible、可互操作 Interoperable、可重用 Reusable）。没有机器可读的标准元数据，临床试验数据甚至无法通过自动化入库核验！

为了终结这一混乱，神经影像界自 2016 年起建立了 **BIDS（Brain Imaging Data Structure，脑成像数据结构，Gorgolewski et al., 2016）**，并于 2019 年在 *Scientific Data* 同期背靠背发布了头皮脑电扩展 **EEG-BIDS（Pernet et al., 2019）** 与人类颅内电生理扩展 **iEEG-BIDS（Holdgraf et al., 2019）**。今天，从 OpenNeuro 公共数据库到 MNE-Python、EEGLAB、FieldTrip 全套工具链，BIDS 已成为非侵入式与半侵入/侵入式人类临床脑机接口事实上的**工业数据工程标准**。

---

## 二、EEG-BIDS 与 iEEG-BIDS 全景目录架构与“继承原则”

BIDS 的核心软件工程哲学可以用一句话概括：**“用高度约定的确定性文件系统目录树承载实体关系，用人类与机器双可读的 `.tsv`（制表符分隔表）与 `.json`（键值字典伴随文件 Sidecar）解耦原始二进制波形与丰富元数据。”**

### 1. 标准目录层级结构（融合多模态 MRI + EEG / iEEG 示例）

下面是一个同时包含受试者结构像 MRI（用于电极三维配准与逆问题源定位）、头皮脑电（或颅内皮层脑电 `ieeg`）的临床 BCI 标准 BIDS 仓库结构：

```text
bci_motor_imagery_clinical_study/              # 数据集根目录（Dataset Root）
├── dataset_description.json                   # 【强制】数据集名称、BIDS版本、许可证、资助号与作者
├── README                                     # 【推荐】自由文本说明实验背景、预处理注意事项与已知异常
├── CHANGES                                    # 【可选】语义化版本变更日志（遵循 CPAN Changelog 规范）
├── participants.tsv                           # 【推荐】受试者人口统计学与临床基线表（年龄、性别、利手、ALSFRS-R评分）
├── participants.json                          # 【推荐】participants.tsv 各列字段的数据字典、单位与枚举值释义
├── task-motorimagery_eeg.json                 # 【顶层伴随文件】被所有受试者自动继承的公共采集与任务参数！
├── task-motorimagery_events.json              # 【顶层伴随文件】定义事件表各列及 HED（分层事件描述符）语义映射
├── code/                                      # 数据转换脚本、采集范式源码与质检流水线（保障完全可复现）
├── stimuli/                                   # 实验呈现的视觉/听觉刺激素材文件（由 events.tsv 中 stim_file 列引用）
├── sourcedata/                                # 硬件导出的未经转换的原始私有文件归档（如原始 .cnt / .mff）
├── derivatives/                               # 派生处理产物（遵循 BEP021，存放滤波后数据、ICA权重、解码特征）
└── sub-01/                                    # 受试者 01 目录（命名正则：sub-<label>）
    ├── ses-preop/                             # 会话 1：术前评估（单次实验可省略 ses-<label> 层级）
    │   └── anat/
    │       ├── sub-01_ses-preop_T1w.nii.gz    # 个体高分辨率 T1 加权结构 MRI（用于生成头模型或配准颅内电极）
    │       └── sub-01_ses-preop_T1w.json
    └── ses-implant01/                         # 会话 2：植入后第 1 次采集（若为头皮脑电则子目录名为 eeg/）
        └── ieeg/                              # 模态目录：头皮脑电为 eeg/，颅内 ECoG / SEEG / 微电极为 ieeg/
            ├── sub-01_ses-implant01_task-motorimagery_run-01_ieeg.vhdr       # BrainVision 文本头文件
            ├── sub-01_ses-implant01_task-motorimagery_run-01_ieeg.vmrk       # BrainVision 硬件标记文件
            ├── sub-01_ses-implant01_task-motorimagery_run-01_ieeg.eeg        # BrainVision 原始浮点/整型二进制流
            ├── sub-01_ses-implant01_task-motorimagery_run-01_ieeg.json       # 【底层伴随文件】覆盖或补充该 run 特有参数
            ├── sub-01_ses-implant01_task-motorimagery_run-01_channels.tsv    # 【强制】每通道放大/滤波/好坏状态清单
            ├── sub-01_ses-implant01_task-motorimagery_run-01_events.tsv      # 【推荐/临床必需】毫秒级对齐试次事件流
            ├── sub-01_ses-implant01_space-ACPC_electrodes.tsv                # 【物理电极表】三维坐标、触点面积、材质
            └── sub-01_ses-implant01_space-ACPC_coordsystem.json              # 【坐标系定义】声明空间基准与配准算法
```

### 2. BIDS 核心文件名语法（Key-Value Entities）
注意观察文件名：`sub-01_ses-implant01_task-motorimagery_run-01_ieeg.vhdr`。
它绝非随意拼接，而是由下划线 `_` 连接的严格有序 **`key-value` 实体链** + 末尾**模态/文件类型后缀（`_eeg` / `_ieeg` / `_channels` / `_events`）**构成：
- 连字符 `-` 仅用于分隔键与值（因此 `<label>` 内部严禁再出现下划线 `_` 或连字符 `-`，只允许字母与数字 `[a-zA-Z0-9]+`！这是新手写转换脚本最常触发 `bids-validator` 报错的第一大坑）。
- 这种扁平自包含命名有一个极强的 SWE 防呆属性：**即便有人不小心把某个深层文件单独拷贝到桌面上，仅凭文件名本身依然能无歧义反推出它属于哪个受试者、哪次会话、哪个任务与哪一轮运行！**

### 3. 元数据继承原则（The Inheritance Principle）—— 面向树结构的 CSS 级联覆盖
在多受试者（如 50 人）、多会话（每人 10 天）的 BCI 实验中，95% 的硬件配置（如工频 `PowerLineFrequency: 50`、设备厂商 `Manufacturer: "Brain Products"`）是完全相同的；但个别受试者某次实验可能因环境改变调整了采样率或参考方式。

BIDS 引入了极其优雅的**继承原则（Inheritance Principle）**：
- 任何层级目录中的元数据字典文件（如根目录的 `task-motorimagery_eeg.json`），其键值对会自动向下传播并适用于所有下属子目录中匹配相同实体键值的数据文件；
- 若下层目录（如 `sub-01/ses-02/eeg/sub-01_ses-02_task-motorimagery_eeg.json`）中定义了同名键（Key），则**距离数据文件目录层级最近（更具体）的底层键值覆盖上层键值**（完全类似于面向对象继承中的方法重写或前端 CSS 层叠样式表解析规则）：

```mermaid
flowchart TD
    RootJSON["根目录: /task-mi_eeg.json\n{ PowerLineFrequency: 50,\n  EEGReference: 'FCz',\n  SamplingFrequency: 1000 }"] --> Sub01["sub-01/eeg/sub-01_task-mi_eeg.json\n(无底层同名键覆盖)\n最终生效: 50 Hz, 参考 FCz, 1000 Hz"]
    RootJSON --> Sub02JSON["sub-02/eeg/sub-02_task-mi_eeg.json\n{ EEGReference: 'CMS/DRL',\n  SamplingFrequency: 2048 }"]
    Sub02JSON --> Sub02Resolved["sub-02 最终合并字典 (Merged Dict):\n{ PowerLineFrequency: 50 (继承自根),\n  EEGReference: 'CMS/DRL' (底层覆盖),\n  SamplingFrequency: 2048 (底层覆盖) }"]
```

> **SWE 解析器实现铁律**：在编写自定义 BIDS 加载器时，切忌只调用 `open(raw_path.replace('.vhdr', '.json'))`！标准解析算法必须从数据集根目录向目标文件所在目录**自顶向下（Top-Down）收集所有匹配的伴随 JSON 文件，按路径深度依次执行字典浅合并（`merged_dict.update(child_dict)`）**，且规定任何给定层级的指定实体组合最多只能匹配唯一一个 JSON 文件，消除多重继承歧义。

---

## 三、两个极易混淆的硬件物理概念辨析：Electrode vs. Channel，Fiducial vs. Landmark

在 Pernet et al. (2019) 原文中，作者专门用两个自然段澄清了脑电工程界长期混用、但在 BIDS 规范中被严格拆分为独立数据表的两组概念：

### 1. 电极（Electrode）vs. 通道（Channel）—— 连线拓扑与差分放大的解耦
回顾我们在 **第 1 周 Day 5** 建立的模拟前端（AFE）物理模型：电压永远是两点之间的电势差！
- **电极（Electrode，记录于 `*_electrodes.tsv`）**：指贴附在头皮表面、硬脑膜表面（ECoG）或刺入脑实质内（SEEG / 微丝）的**物理导电接触点（Physical Contact Point）**。它具有确定的三维空间坐标 $(x, y, z)$、几何接触面积（如 `size` 列，单位 $\text{mm}^2$，在 iEEG 电刺激安全核算中生死攸关！）、材质（如 `Ag/AgCl`, `PtIr`, `PEDOT:PSS`）与接触阻抗（`impedance`）。**特别注意**：物理参考电极（Reference）与接地/偏置电极（Ground / DRL）都是实实在在贴在人身上的物理触点，因此它们**应当作为条目出现在 `electrodes.tsv` 中，但通常不应作为独立信号通道出现在 `channels.tsv` 中**（除非系统专门放大记录了参考点电位）。
- **通道（Channel，记录于 `*_channels.tsv`）**：指**模拟差分放大器（Differential Amplifier）+ 模数转换器（ADC）**共同组成的采集链路，其输出是存储在数据矩阵某一行中的一条一维电压差时间序列 $x_k(t) = \Phi_{\text{anode}}(t) - \Phi_{\text{ref}}(t)$。
  - **为什么必须把两者拆开？**
    1. 数据文件里往往包含根本没有接脑电极的辅助通道——如眼电 `VEOG`、肌电 `EMG`、心电 `ECG`、光敏二极管闪烁同步信号（Photodiode `MISC`）以及并行口硬件打标通道（`TRIG`）；它们是 **Channel**，但不是脑 **Electrode**！
    2. 在临床颅内 SEEG（立体定向脑电图）中，医生常把一根深部电极棒上的 16 个物理触点（`A1`–`A16`）在放大器端配置为相邻双极导联记录（`A1-A2`, `A2-A3`, ..., `A15-A16`）：此时物理上有 **16 个 Electrodes**，但数据矩阵中只有 **15 个 Channels**（且在 `channels.tsv` 的 `reference` 列逐行精确指明每道对应的负端电极名）！

### 2. 基准标记物（Fiducials）vs. 解剖标志点（Anatomical Landmarks）
为了做高精度 EEG 源定位（ESI，见第 10 周）或将颅内 ECoG 电极网格投射到受试者皮层三维重建曲面上，必须统一几何坐标系（由 `*_coordsystem.json` 描述）：
- **解剖标志点（Anatomical Landmarks）**：受试者颅骨或头表固有的生理结构特征点，最经典的是我们在第 1 周学过的三点基准：**鼻根（Nasion, NAS，额骨与两块鼻骨交界凹陷处）**、**左耳前点（LPA）** 与 **右耳前点（RPA）**，以及颅内的**前连合（Anterior Commissure, AC）**与**后连合（Posterior Commissure, PC）**。
- **基准标记物（Fiducials）**：为了协助空间定位和跨模态几何配准，人为粘贴或固定在受试者头部的**物理人造信标物体**——例如在拍结构 MRI 时贴在鼻根和双耳前的**维生素 E 软胶囊（Vitamin E Pills，因富含脂质在 T1 加权像上呈极亮高信号圆点！）**，或者红外光学动作捕捉系统（如 Polhemus 电磁数字化仪、红外双目导航仪）使用的**反光小球（Reflective Spheres）**。

---

## 四、四大核心伴随文件（Sidecars）的医疗级字段工程详解

在一家合规 BCI 公司构建自动化数据入库流水线时，你的转换与质检代码必须严格生成并校验以下四个核心文件：

### 1. `*_eeg.json` / `*_ieeg.json`：还原模拟与数字链路的物理真相
| 关键字段名 | 约束级别 | 物理与算法工程意义（漏填或填错会导致什么后果？） |
| :--- | :--- | :--- |
| `"SamplingFrequency"` | **REQUIRED** | 精确浮点采样率（单位 $\text{Hz}$，如 `1000.0` 或 `2048.0`）。一切数字滤波器截止频率与时频窗计算的基准。 |
| `"PowerLineFrequency"` | **REQUIRED** | 当地市电工频（数值 `50` 或 `60`，若在屏蔽直流电池舱内无工频填 `"n/a"`）。全球跨国多中心数据集（中美欧联合试验）自动选择 $50\text{ Hz}$ 还是 $60\text{ Hz}$ 及其倍频陷波器的唯一机器判据！ |
| `"EEGReference"` / `"iEEGReference"` | **REQUIRED** | 描述参考方案（如 `"FCz"`, `"common"`, `"bipolar"`, `"CMS/DRL"`，或颅内某颗朝向硬脑膜外侧的条状电极触点 `"G12"`）。直接决定重参考投影矩阵与协方差矩阵的满秩性（回顾第 1 周 Day 5）！ |
| `"SoftwareFilters"` | **REQUIRED** | 字典对象（若未施加任何软件滤波必须显式填 `"n/a"`，严禁留空省略！）。防止把已经高通滤波到 $1\text{ Hz}$ 的数据误拿去做慢皮层电位（SCP）或 P300 低频波形分析。 |
| `"HardwareFilters"` | RECOMMENDED | 记录放大器片上抗混叠低通与模拟高通参数（如 Intan 片上模拟带通 `{"BandpassFilter": {"LowCutoffFrequency": 0.1, "HighCutoffFrequency": 7500}}`）。 |
| `"ElectricalStimulation"` | iEEG 关键 | 布尔值，标记该轮运行期间是否向颅内注入了电刺激脉冲（提示下游算法必须执行刺激伪迹空白抹除 Artifact Blanking！）。 |

### 2. `*_channels.tsv`：逐通道健康档案与算法坏道掩码
制表符（`\t`）分隔文本文件，第一行为表头，缺失值在 BIDS 中**统一严格表示为小写字符串 `n/a`**（严禁写 `NaN`, `NULL`, `-999` 或空字符串！）：
```tsv
name	type	units	low_cutoff	high_cutoff	reference	sampling_frequency	status	status_description
C3	EEG	uV	0.01	250.0	FCz	1000.0	good	n/a
C4	EEG	uV	0.01	250.0	FCz	1000.0	good	n/a
T7	EEG	uV	0.01	250.0	FCz	1000.0	bad	broken wire / persistent 50Hz saturation
VEOG	EOG	uV	0.01	250.0	bipolar	1000.0	good	n/a
STI014	TRIG	n/a	n/a	n/a	n/a	1000.0	good	TTL hardware trigger port
```
- **工程亮点**：当实验员在采集现场发现 `T7` 导线松动或电极液干涸时，直接将其 `status` 标为 `bad` 并在 `status_description` 写明原因。下游任何支持 BIDS 的训练管线（如 `mne_bids.read_raw_bids`）读入时会自动将 `T7` 挂入 `raw.info['bads']`，在执行球面样条插值或黎曼协方差降维前自动隔离该故障通道，**彻底消灭口口相传“记得删掉第 14 道”的手工脚本事故**！

### 3. iEEG 专属：`*_electrodes.tsv` + `*_coordsystem.json`（术中 CT 与术前 MRI 配准）
对于皮层脑电（ECoG 硅胶网格）或立体定向深部脑电（SEEG 多触点探针）：
1. 外科手术前拍摄高分辨率 **T1w MRI**（看清脑沟回软组织，但此时还没有植入电极）；
2. 植入电极后拍摄高分辨率 **术后薄层 CT**（金属铂铱电极触点在 CT 上呈极亮伪影点，但 CT 看不清脑沟回，且开颅释放脑脊液会导致大脑发生数毫米向内塌陷变形，称为 **脑移位 Brain Shift**！）；
3. 神经影像工程师将术后 CT 刚性/非线性配准回术前 MRI，并进行脑移位曲面投影校正（如 Hermes et al., 2010 算法），最终将每颗触点的精确三维毫米坐标写入 `electrodes.tsv`（包含 `name`, `x`, `y`, `z`, `size`, `material`, `manufacturer`, `hemisphere`），同时在 `coordsystem.json` 中声明 `"iEEGCoordinateSystem": "ACPC"`（个体前-后连合空间）或 `"MNI152NLin2009bAsym"`（标准模板脑空间）及 `"iEEGCoordinateUnits": "mm"`。

### 4. `*_events.tsv` 与分层事件描述符（HED, Hierarchical Event Descriptors）
传统脑电仪通过并口（Parallel Port）或串口打入 8-bit 整数 Trigger 码（如 `1`, `2`, `16`, `255`）。一旦当年写实验脚本的学生毕业，没人知道数字 `16` 究竟代表“屏幕出现左手箭头”还是“受试者踩下脚踏板”。
- BIDS 要求 `events.tsv` 前两列必须固定为 **`onset`（事件相对于数据文件第 0 个采样点起始时刻的秒数，浮点型，单位 $\text{s}$）** 与 **`duration`（事件持续时长，单位 $\text{s}$，瞬时事件填 `0`）**。
- 更进一步，EEG-BIDS 集成了 **HED（Hierarchical Event Descriptors，Bigdely-Shamlo et al., 2016）** 受控本体词汇树标签，例如将枯燥的数字码映射为机器可跨实验检索的层次语义标签：
  `Sensory-event, Visual-presentation, (Cue, Left-hand, Motor-imagery)`。这使得训练跨数据集大规模脑电基础模型（EEG Foundation Models，如 LaBraM / BIOT，见第 6 周）时，模型能够自动对齐全球上百个异构范式数据集的事件语义！

---

## 五、官方推荐底层二进制格式剖析：为什么钦定 BrainVision 与 EDF+？

Pernet et al. (2019) 制定了极为务实的三条底层波形格式遴选铁律：① 社区广泛使用；② 拥有**完全公开无专利壁垒的格式规范文档**，且在至少两种主流科学语言（Python 与 MATLAB）中有开源读写实现；③ 满足神经科学高精度数值存储需求。最终标准确立了 **2 个官方推荐格式（Official）+ 2 个兼容允许格式（Allowed）**：

| 格式类别 | 扩展名 | 底层二进制布局与数值位宽 | EE / SWE 工程优劣势深度对比 |
| :--- | :--- | :--- | :--- |
| **BrainVision Core Data Format**<br>*(官方首推 Official)* | `.vhdr` + `.vmrk` + `.eeg` | INI 纯文本头 + 标记文件 + 纯无头交错二进制数组；支持 **`IEEE Float32`（32-bit 浮点）** 或 `Int16` | **现代 BCI 最佳格式**！无数据块长度截断限制，32-bit 浮点可直接无损保存 TI ADS1299 的 24-bit 全动态范围数据，且内存映射（`np.memmap`）零拷贝随机切片极快；唯一缺点是一分为三的伴随文件若改名不同步会断链 |
| **European Data Format (EDF / EDF+)**<br>*(官方推荐 Official)* | `.edf` | 单文件定长 ASCII 头部 + 按固定时长记录块（Data Record）分通道连续存放的 **`Int16`（16-bit 有符号整数）** | 1992 年起医院临床多导睡眠图与脑电科室通用标准；**硬伤是仅 16-bit 整型**！必须通过头文件里的 `[PhysicalMin, PhysicalMax]` 与 `[-32768, 32767]` 做线性仿射变换还原物理值：若满量程设为 $\pm 187.5\text{ mV}$（直流耦合），则 $\text{LSB} = \frac{375,000\,\mu\text{V}}{65536} \approx \mathbf{5.72\,\mu\text{V}}$，直接把微弱脑电量化成了粗糙的阶梯方波！（存 EDF 前必须先扣除直流偏置或限幅！） |
| **BioSemi Format**<br>*(兼容允许 Allowed)* | `.bdf` | EDF 的 **24-bit 有符号整数（每样本 3 字节小端序）** 变体 | 完整保留了 24-bit $\Delta\Sigma$ ADC 的原始直流耦合精度（如 BioSemi ActiveTwo），因每样本 3 字节非 CPU 原生对齐（需位运算解包为 `int32`），仅作为过渡兼容格式 |
| **EEGLAB Format**<br>*(兼容允许 Allowed)* | `.set` + `.fdt` | MATLAB `.mat` 结构体元数据 + 32-bit 浮点二进制流 | 心理学与认知神经科学存量巨大，但因强绑定 MATLAB 语言内部结构体序列化细节，BIDS 不鼓励新采集系统直接以此作为归档首选 |

> 💡 **求职项目灵感火花（Portfolio Spark）**：  
> 你可以用纯 Python（或 Rust + WebAssembly 编译到浏览器前端）写一个超轻量级命令行与网页双栖工具 **`BIDS-Doctor`**——不仅检查文件名正则与 JSON 必填项，还能**深入扫描信号物理层与元数据的逻辑自洽性**（这是官方 JavaScript `bids-validator` 做不到的“信号级校验”！）：例如自动对每通道做快速 FFT 检测真实工频尖峰在 $50\text{ Hz}$ 还是 $60\text{ Hz}$，一旦发现 `eeg.json` 里写着 `"PowerLineFrequency": 60` 而实测频谱在 $50.0\text{ Hz}$ 耸立着 $+25\text{ dB}$ 尖峰，立即抛出 `CRITICAL SIGNAL-METADATA MISMATCH` 告警！在面试数据平台或算法基建岗时，这个小而美的痛点杀器会让面试官拍案叫绝。

---

## 六、Day 1 核心小结与课后练习指引

- **今日核心收获**：
  1. 理解了 FAIR 原则在医疗级 BCI 企业多中心临床试验与药监审评中的核心地位，彻底告别无模式 `.npy`/`.mat` 野生存储。
  2. 掌握了 EEG-BIDS / iEEG-BIDS 的目录结构、`key-value` 文件名语法，以及自顶向下级联覆盖的**元数据继承原则（Inheritance Principle）**。
  3. 厘清了物理触点（`electrodes.tsv`）与差分采集链路（`channels.tsv`）、人造配准信标（Fiducials）与颅骨解剖标志（Landmarks）的严格物理边界，吃透了 BrainVision（Float32）相较于传统 EDF（Int16 量化动态范围瓶颈）的底层数值优势。

- **今日课后任务**（详见 [Week11_Daily_Exercises.md](../exercises/Week11_Daily_Exercises.md) **Day 1 习题组 Q1.1 – Q1.3**）：
  - **Q1.1**：BIDS 继承原则冲突消解与算法实现推演——给定三层嵌套 JSON 伴随文件，手算最终合并字典并诊断违规命名错误。
  - **Q1.2**：直流耦合 24-bit 脑电强行转存 16-bit EDF 的灾难性量化噪声核算——定量计算信噪比损失并设计无损转存预处理方案。
  - **Q1.3**：临床 SEEG 双极重参考下的 `electrodes.tsv` vs `channels.tsv` 行数映射与术后脑移位（Brain Shift）配准分析。
