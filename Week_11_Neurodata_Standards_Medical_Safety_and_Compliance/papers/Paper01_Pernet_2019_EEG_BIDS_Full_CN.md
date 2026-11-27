# 精读论文 01（CC-BY 4.0 开源全文逐段完整中译 + 深度概要）：脑成像数据结构脑电图扩展标准 EEG-BIDS（Pernet et al., 2019）

> **版权与译本合规声明（CC BY 4.0 Attribution Notice）**：本文件第三节为依据原作开源许可制作的非官方中文学习译本，未获原作者背书。
> - **原作**：Pernet, C. R., Appelhoff, S., Gorgolewski, K. J., et al. (2019). *EEG-BIDS, an extension to the brain imaging data structure for electroencephalography*. *Scientific Data*, 6:103. [DOI: 10.1038/s41597-019-0104-8](https://doi.org/10.1038/s41597-019-0104-8) ｜ [PMC6592877](https://pmc.ncbi.nlm.nih.gov/articles/PMC6592877/)
> - **原著许可**：[Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/)（允许署名条件下的翻译与再分发；本译文沿用 CC BY 4.0 许可）。

---

## 一、严格核验文献元数据（Verified Bibliographic Metadata）

- **英文原标题**：*EEG-BIDS, an extension to the brain imaging data structure for electroencephalography*
- **中文译题**：《EEG-BIDS：面向脑电图的脑成像数据结构扩展规范》
- **署名作者**：Cyril R. Pernet*（爱丁堡大学临床脑科学中心，共同第一及通讯作者）, Stefan Appelhoff*（柏林马克斯·普朗克人类发展研究所，共同第一及通讯作者）, Krzysztof J. Gorgolewski（斯坦福大学）, Guillaume Flandin（伦敦大学学院 Wellcome 人类神经影像中心，SPM 核心开发者）, Christophe Phillips（列日大学）, Arnaud Delorme（加州大学圣地亚哥分校 SCCN，EEGLAB 核心创始人）, Robert Oostenveld（奈梅亨拉德堡德大学 Donders 研究所，FieldTrip 核心创始人，通讯作者）
- **发表期刊**：*Scientific Data* (Nature Portfolio), 2019 年 6 月 25 日, 第 6 卷, 文章编号 103
- **唯一标识符**：
  - **DOI**：`10.1038/s41597-019-0104-8`
  - **PMID**：`31239435`
  - **PMCID**：`PMC6592877`（CC-BY 4.0 国际开放获取许可；本文中文译本严格依据 EuropePMC 官方 JATS XML 全文逐段完整精译，绝无删减或臆造）

---

## 二、论文核心概要（解决什么问题 · 用什么方法 · 边界在哪里）

### 1. 解决什么核心问题（What Problem Does It Solve?）
脑电图（EEG）自 Hans Berger (1929) 首次应用于人类以来已有近百年历史，凭借毫秒级时间分辨率、轻便低成本及无创多场景适应性，在脑机接口（BCI）、临床神经病学与认知神经科学中迎来高速增长。然而，**商业市场的高度繁荣反而酿成了严重的“私有数据格式碎片化灾难”**：
1. **厂商林立且缺乏互通动力**：神经科学领域存在超过 10 家主流商用脑电设备制造商，各自绑定私有采集软件与封闭二进制存储格式，缺乏商业动机去统一接口。
2. **关键物理与实验元数据缺失**：原始波形文件往往不包含机器可无歧义解析的参考电极拓扑、工频频率、通道好坏状态、硬件/软件滤波历史以及触发数字码（Trigger Codes）背后的真实认知事件语义，严重阻碍了跨实验室数据复用、超大规模脑电数据库（如脑电大模型预训练语料）构建以及全自动可复现分析流水线的工程落地。

### 2. 采用什么核心方法（What Methods Are Used?）
由全球四大主流开源脑电工具箱（EEGLAB、FieldTrip、SPM、MNE-Python）与 BIDS 核心团队联合立宪，将源于 MRI 的 **BIDS（Brain Imaging Data Structure）** 与 **FAIR 数据管理原则**拓展至头皮脑电领域（并与颅内脑电 `iEEG-BIDS` 同步协同发布）：
1. **标准化目录层级与元数据继承原则（Inheritance Principle）**：按 `sub-<label>/[ses-<label>/]eeg/` 组织原始数据，配合 `.json` 键值字典（`dataset_description.json`、`*_eeg.json`、`*_coordsystem.json`）与 `.tsv` 表格（`participants.tsv`、`*_channels.tsv`、`*_electrodes.tsv`、`*_events.tsv`），支持高层级公共 JSON 自动向底层传播并允许底层局部重写。
2. **集成 HED（分层事件描述符）解决触发码黑盒问题**：在 `events.tsv` 显式记录事件起始时间（`onset`）与持续时长（`duration`）的基础上，引入结构化受控词汇树（HED），精准标注复杂动态实验中的多重并发事件。
3. **确立务实的底层二进制格式准入三原则**：依据“社区普及度、双语言开源读写实现与公开文档、高数值精度”，钦定 **European Data Format（EDF，16-bit）** 与 **BrainVision Core Data Format（`.vhdr/.vmrk/.eeg`，高达 32-bit）** 为两大官方推荐格式，同时务实兼容 **EEGLAB（`.set/.fdt`）** 与 **BioSemi（`.bdf`）**。
4. **严格厘清两组易混淆物理概念**：在规范层面明确界定 **电极（Electrode，贴附皮肤的物理接触点）vs. 通道（Channel，差分放大器+ADC 输出的电位差序列）**，以及 **基准标记物（Fiducials，如维生素 E 胶囊或红外反光球等人造配准物）vs. 解剖标志点（Anatomical Landmarks，如鼻根 Nasion 等颅骨固有解剖位置）**。
5. **全栈开源验证与转换工具链配套**：同步推出无需上传数据的本地/浏览器端静态校验器 `bids-validator`、入门套件 `bids-starter-kit`，并在 MNE-BIDS、EEGLAB、FieldTrip、SPM12 中原生打通读写转换接口。

### 3. 方法与结论的边界在哪里（Where Are the Boundaries & Limitations?）
以医疗级脑机接口数据架构师的严谨眼光审视，本文发布的 EEG-BIDS 初版规范具有以下明确边界：
1. **仅覆盖“原始采集数据（Raw Data）”，尚未标准化预处理与特征派生产物（Derivatives）**：正如作者在文末坦承，依据 OHBM COBIDAS 指南，哪怕最简单的 EEG 分析流水线也包含至少 8 个高度灵活的处理步骤（坏道插值、重参考、滤波、ICA 去伪迹、分段、时频变换等），远比结构 MRI 自动化复杂。本文仅规范了原始数据归档，处理后派生数据的标准化留待后续扩展提案（BEP021）演进。
2. **静态离线文件归档范式 vs. 实时流式多模态同步边界**：EEG-BIDS 面向实验采集完成后的静态文件落盘组织，本身不处理采集过程中的毫秒级跨设备硬件时钟漂移同步（这需要前端配合第 10 周学习的 Lab Streaming Layer `[LSL XDF]` 或硬件 TTL 同步，并在事后转换入库），而在单文件内嵌超大规模分选脉冲簇与钙成像 ROI 等细胞级多模态紧耦合场景下，则需与明天精读的 **NWB 标准**互补。
3. **BIDS 本身不直接解决 FAIR 中的“可访问性（Accessibility）”与隐私合规**：文件结构标准不等于存储基础设施或伦理脱敏方案；公开访问需依赖 OpenNeuro 等外部托管仓库，而在临床患者数据共享中仍需额外叠加受试者面部结构像去识别化（Defacing）与医疗隐私合规审查。

---

## 三、英文原文对应完整中文逐段精译（100% 忠实全文译本）

---

### 摘要 / 导语（Abstract）

脑成像数据结构（Brain Imaging Data Structure, BIDS）项目是人类脑成像研究社区中一项快速演进的协作倡议，旨在制定通用标准，使研究人员能够在实验室内部及不同实验室之间便捷地组织与共享研究数据。在本文中，我们正式提出面向脑电图（EEG）数据的 BIDS 扩展规范——**EEG-BIDS**，并同步介绍配套软件工具以及一系列采用该新标准组织发布的公开 EEG 数据集。

---

### 正文引言（Introduction）

脑电图（EEG）首次应用于人类至今已近一个世纪 [1]。它记录头皮表面的电势波动，这些波动主要源自大脑皮层锥体细胞顶树突（apical dendrites of pyramidal cells）局部同步的突触后电位活动。EEG 广泛应用于临床与非临床场景，并在认知神经科学中扮演着日益重要的角色；科学文献统计表明，自 21 世纪初以来，学界对 EEG 的研究热度增速显著加快。这一趋势可归因于**脑机接口（brain–computer interfaces）**的兴起、更精密的神经动力学度量方法的发展，以及用于源重建（reconstructing sources）的生物物理模型精度的提升。与其他脑成像模态相比，EEG 具备更强的通用性与灵活性，原因在于：（i）设备轻便且成本相对低廉；（ii）可在多种多样的自然或实验环境中使用（例如坐在实验室座椅上、驾驶、行走、玩电子游戏、睡眠、在社交情境中与他人互动等）；（iii）既可单独使用，也可与其他成像模态联合同步采集；（iv）其实验任务设计所受的物理约束远少于代谢成像（PET）或血流动力学成像（fMRI）方法；（v）它以**毫秒级精度**捕捉神经活动，使在感知、思维与动作发生的真实时间尺度上记录皮层动力学成为可能。正是由于这种高度的多功能性，EEG 的应用领域极为广阔。相应地，EEG 系统的商业市场规模也远大于其他脑成像技术（如 PET、MRI、MEG），从而催生了众多设备制造商（在神经科学领域就有超过 10 家主要制造商）；它们各自生产不同的硬件系统，且通常配备自有的专用软件与**私有数据格式（proprietary data formats）**。设备制造商几乎没有经济动力去开展合作并提供彼此兼容的格式。由此导致的数据格式多样性，严重阻碍了现有数据的复用以及大规模 EEG 数据库的构建。

最初针对磁共振成像（MRI）数据提出的**脑成像数据结构（BIDS）**，是一项人类脑科学研究社区标准，旨在规范实验室内部与实验室之间多种（最终目标是涵盖全部）脑成像模态研究数据的组织与共享 [2]。BIDS 主要通过遵循 **FAIR 原则**[3]——即**可发现性（Findability）、可访问性（Accessibility）、可互操作性（Interoperability）和可重用性（Reusability）**——来解决数据组织异构性的难题。具体而言，BIDS 通过在专用伴随文件（sidecar files）中提供丰富的元数据来实现*可发现性*与*可重用性*，并通过采用现有的标准数据格式来实现*可互操作性*。至于*可访问性*，BIDS 本身并不直接解决，而是由建立在 BIDS 标准之上的数据存储库（例如 OpenNeuro, https://openneuro.org）予以保障。通过严格规定如何使用命名约定以及使用专用元数据文件来存储键值字典（`.json`）与表格数据（`.tsv`）以组织数据结构，BIDS 极大地促进了已采集数据集的互操作性与二次复用。此外，由于 BIDS 数据具有高度结构化的确定性特征，它使得构建全自动数据分析工作流成为可能，从而有力推动了科学研究的可复现性（reproducibility）。

在本文中，我们报告将 BIDS 扩展至 EEG 数据的成果。**EEG-BIDS** 建立在此前磁脑图扩展规范 **MEG-BIDS**[4] 的基础之上，并与涵盖人类颅内电生理学的 **iEEG-BIDS** 扩展规范 [5] 同期协同发布。在本文中，我们仅重点阐述 EEG-BIDS 的主要特性；关于 EEG-BIDS 扩展规范的完整技术文档，可通过通用 BIDS 官方网站（https://bids.neuroimaging.io/）上的规范链接查阅。

---

### EEG-BIDS 规范概览（EEG-BIDS Summary）

BIDS 向 EEG 数据的扩展紧密遵循通用 BIDS 规范的总体架构（参见图 1）。每位受试者的数据对应一个原始数据目录，其下包含按每次采集会话（session）与每种数据模态（modality）划分的子目录。数据集根目录配有一个包含数据集通用总体信息的 `dataset_description.json` 文件；而在 EEG 模态下，则配有以 `eeg.json` 为后缀的元数据伴随文件。`eeg.json` 文件详尽规定了实验任务细节、EEG 记录系统硬件参数以及其他关键元数据。可选目录包括 `sourcedata` 目录，可用于存放未经格式转换的原始私有格式采集数据。此外，如最初的 BIDS 规范 [2] 所述，还可以包含 `stimuli`（刺激素材）目录和 `code`（代码）目录，以便数据格式转换和预处理过程能够被完整复现。在每位受试者的目录下，`eeg` 子目录存放实际的脑电波形与模态元数据。举例而言，在一项单会话研究中，受试者目录 `sub-XX` 下将包含 `eeg` 子目录，其中存放遵循命名模式 `sub-XX_task-YY_eeg.<extension>` 的脑电采集文件。除此之外，研究人员**必须（must）**提供 `sub-XX_task-YY_channels.tsv` 文件以描述数据采集通道的各项参数；如果电极的三维空间位置已知（详见下文），则**应当（should）**额外提供 `sub-XX_task-YY_electrodes.tsv` 和 `sub-XX_task-YY_coordsystem.json` 两个文件。

> **图 1 图注精译（Fig. 1 | 典型 EEG-BIDS 数据集目录结构及脑电文件内容预览）**：  
> 图左侧展示了一棵标准的 BIDS 目录树：根目录包含总体描述该数据集的文件（`README`、`dataset_description.json`）、描述受试者信息的文件（`participants.tsv`），以及若干个 JSON 文件（`participants.json`、`task-TASKNAME_events.json`），这些 JSON 文件包含了理解对应 TSV 表格内容所必需的字段说明。**请注意：位于高层级目录的 JSON 文件属性会被低层级目录自动继承，除非在低层级被显式覆盖——即“继承原则（the Inheritance Principle）”**。在根目录文件旁，还设有 `stimuli` 和 `sourcedata` 目录，分别用于保存实验刺激素材与原始源数据。最核心的是以每位研究受试者命名的 `sub-<sub-label>` 目录。嵌套在受试者目录内部的是按成像模态拆分存储的所有记录数据（例如 `eeg` 和 `anat` 分别对应脑电数据与结构 MRI 数据）。图右侧展示了 `eeg` 模态子目录的具体内容，包括：（1）原始脑电波形数据文件；（2）与之关联的 `eeg.json` 元数据文件；（3）`events.tsv` 文件，记录了该会话期间发生的所有实验事件，并可通过 `stim_file` 列引用数据集根目录 `stimuli` 文件夹中的刺激文件；（4）`channels.tsv` 文件，提供关于原始脑电数据的进一步通道级信息，可包含原始二进制脑电数据文件本身未存储的关键信息，例如滤波器设置以及通道质量状态（`good` / `bad`）；最后，（5）`electrodes.tsv` 文件与配套的（6）`coordsystem.json` 文件共同提供电极空间位置坐标，并指明应当采用哪一套坐标参考框架来解读这些电极位置（例如相对于个体 T1 加权 MRI 扫描图像）。

与 BIDS 的 MRI 规范一致，数据集中应当包含 `sub-XX_task-YY_events.tsv` 文件，用于编码实验设计的全部参数（事件起始时刻 onset、试次类型 trial type、持续时长 duration、行为反应 responses 等）。尽管此类事件触发信息通常作为一个或多个二进制“触发（trigger）”通道存在于原始 EEG 记录中，但事件的具体含义在原始数据中极少是显式自明的（例如，原始记录往往仅用一个数字编码来表示在特定实验条件下呈现了某张特定图片的起始时刻），因此这些 `events.tsv` 文件不可或缺。自 2016 年发布首版 MRI BIDS 规范以来，用于对实验事件进行精确语义标注的**分层事件描述符（Hierarchical Event Descriptor, HED）**系统已被正式整合进 BIDS；这对于脑电生理数据而言尤为实用，因为在电生理实验中，大脑活动的快速动力学变化往往与密集的多重实验事件紧密交织关联 [6]。

---

### EEG-BIDS 的特定技术考量（Specific EEG-BIDS Considerations）

在为 EEG-BIDS 遴选并收敛出一组适用底层数据格式的过程中，我们遵循了三项核心准入要求：一种合格的数据格式应当（i）满足全球脑电研究社区很大一部分用户的实际需求；（ii）符合 FAIR 原则 [3] 的互操作性要求；以及（iii）满足神经科学工作流的技术要求，例如能够以高数值精度保存科学数据。

作为应对这一挑战的解决方案，EEG-BIDS 规范仅纳入了两种推荐的**“官方（official）”**数据格式：其一是始于 1992 年、旨在为电生理记录提供通用交换格式的国际持续协作成果——**欧洲数据格式（European Data Format, EDF）**[7]；其二是由德国 Brain Products GmbH 公司开发的 **BrainVision 核心数据格式（BrainVision Core Data Format）**。尽管 BrainVision 核心数据格式最初是 Brain Products GmbH 为其自有脑电采集硬件与分析软件设计的，但它的头文件基于通用的 Microsoft Windows `INI` 纯文本格式，且拥有简明清晰的公开技术文档。这两种格式完全满足上述 EEG-BIDS 适用数据格式的三项要求：（i）近期一项社区调查表明它们在学界被广泛使用（https://bids.berkeley.edu/news/bids-megeegieeg-data-format-survey）；（ii）它们均具备完全开放获取的格式说明文档，并且在至少两种该领域广泛使用的主流编程语言（此处指 Python 与 MATLAB 等）中拥有支持完整读写的开源代码实现；以及（iii）它们具备高数值精度（EDF 为 **16 bits**，BrainVision 核心数据格式高达 **32 bits**）。为了照顾更广泛的科学受众并降低迁移采纳门槛，EEG-BIDS 标准还允许两种**“非官方（unofficial）”**但极为常用的兼容数据格式：MATLAB 工具箱 EEGLAB [8] 使用的格式（`.set` 和 `.fdt` 文件），以及 BioSemi 硬件系统的格式（`.bdf`）。尽管规范并不主动鼓励新数据优先采用这两种格式，但鉴于它们的极高普及率以及在各大主流分析软件包之间的良好互操作性，标准将其纳入允许范围。未来的 BIDS 版本可能会根据上述三条格式准入标准的满足情况，进一步扩充“官方”支持的数据格式列表。但无论底层原始波形采用何种格式存储，关于记录过程的关键元数据都始终统一存放在 BIDS 的 `.tsv` 和 `.json` 文件中。

为了对 EEG 数据提供毫无歧义的文档化描述，我们在此专门澄清两组在日常文献中经常被混为一谈的术语：**电极（Electrodes）与通道（Channels）**，以及**基准标记物（Fiducials）与解剖标志点（Anatomical Landmarks）**。

我们采用如下严格定义来区分**电极**与**通道**：（i）**脑电电极（EEG electrode）**是贴附于皮肤表面的物理接触点；（ii）**通道（channel）**则是模拟差分放大器与模数转换器（ADC）的组合链路，其结果是在 EEG 数据集中存储下一路电势差（电压）序列。**“参考（reference）”电极与“接地（ground）”电极在一般情况下不应被称为通道，而只应被称为电极**。部分采集系统（例如 BioSemi）采用有源悬浮参考架构（CMS/DRL），而对于绝大多数其他系统而言，参考电极与接地电极本身的绝对电势既不被单独放大也不被记录成通道。在 EEG-BIDS 中，研究人员必须提供一份 `channels.tsv` 文件，此外还可以根据需要提供一份 `electrodes.tsv` 文件及配套的 `coordsystem.json` 文件。

更进一步，我们采用如下定义来区分**基准标记物**与**解剖标志点**：（i）**基准标记物（Fiducials）**是具有明确定义空间位置的外部人造物体，用于辅助电极定位以及与其他几何测量数据——例如受试者本人的 T1 加权磁共振头部图像、标准模板 T1 加权头部图像或球面头模型——进行空间配准（co-registration）。常用的基准标记物包括在解剖磁共振图像中清晰显影的**维生素 E 胶囊（vitamin E pills）**，或者利用红外光学追踪系统进行空间定位的**反光球（reflective spheres）**。（ii）相反，**解剖标志点（Anatomical landmarks）**定义的是研究受试者身体固有的解剖位置，例如**鼻根（nasion）**，即人类颅骨上额骨与两块鼻骨的交界点。在实际操作中，基准标记物通常与解剖标志点配合使用（例如将维生素 E 胶囊贴在鼻根解剖点上扫描）。

---

### 公开 EEG-BIDS 示范数据集（Public EEG-BIDS Datasets）

在 `BIDS-examples` GitHub 代码仓库（https://github.com/bids-standard/bids-examples）中，我们提供了若干个研究结构示例（包含零字节占位的轻量数据文件，便于快速测试目录结构）。与此同时，我们还公开发布了三个完整遵循 EEG-BIDS 标准格式化的真实脑电数据集：
- **Matching Pennies（猜硬币博弈）数据集**[9]：展示了每位受试者单次记录会话的组织范例。该数据集采集自一项学生科研项目，旨在复现一项解码人类运动意图的**脑机接口（BCI）**研究。
- **Rishikesh（瑞诗凯诗冥想）数据集**[10]：展示了每位受试者包含多次记录会话（multi-session）的组织范例。实验中要求受试者持续进行冥想，并在整个实验期间以随机时间间隔呈现经验抽样探针问题。
- **同步静息态 EEG-fMRI 数据集**[11]：提供了包含 EEG 与 fMRI 双模态同步采集的静息态数据，同时配套包含个体结构 T1 加权图像以及磁共振扩散成像数据（NODDI 序列）。

---

### 社区工具与软件生态支持（Community Tools and Software Support）

作为 BIDS 项目整体基础设施的一部分，遵循 EEG-BIDS 标准格式化的数据集可以直接使用 **`bids-validator`** 进行自动化合规校验；这是一个 JavaScript 应用程序，既可通过 Node.js 在本地作为命令行工具离线运行，也可直接在互联网浏览器中零安装运行（https://bids-standard.github.io/bids-validator/）。借助这一校验工具，研究人员可以快速检查自己新转换生成的数据集，充分发挥标准化数据结构的优势——例如自动排查缺失的数据文件或未充分声明的必填元数据。

**BIDS 入门套件（BIDS starter kit**, https://github.com/bids-standard/bids-starter-kit）是一个由社区驱动维护的指南、教程、辅助脚本与 Wiki 知识库合集，旨在帮助研究人员快速上手 BIDS。目前该资源覆盖了神经科学最流行的两种编程语言（Python 与 MATLAB），并将随时间持续扩展以纳入更多实用指南。

我们正与使用最广泛的各大 EEG 数据分析工具开发团队紧密协作，协助脑电从业者将其现有存量数据顺畅转换为 EDF 或 BrainVision 核心数据格式。目前，支持将众多厂商原始脑电格式转换为 EDF 与 BrainVision 格式的数据转换工具，在 MATLAB 环境中已由 **FieldTrip**[12] 与 **EEGLAB**[8] 工具箱提供，在 Python 环境中则由 **MNE-Python**[13] 软件包提供。尽管具体的软件代码实现超出了数据格式规范本身的界定范畴，但我们仍希望读者了解开源社区围绕 BIDS 数据集交互所开展的蓬勃工作：例如，EEGLAB [8] 的“study”工程现已支持直接导出为 BIDS（`std_tobids.m`），FieldTrip [12] 同样支持一键导出（`data2bids.m`），而 **SPM12**[14]（`spm_bids.m`）与 **MNE-Python**[13]（通过 **MNE-BIDS** 专项工程 https://github.com/mne-tools/mne-bids）已能够读取任意合规的 BIDS 数据集。我们的终极目标是使 EEG-BIDS 数据集的读写像今天的 MRI 数据一样实现完全自动化。

---

### 数据分析流水线与超越原始数据共享的未来演进（Data Analysis Pipelines and Beyond Sharing Raw Data）

EEG 悠久的历史、高度的多功能性以及广泛的应用场景，使其成为一门数据类型与分析方法都极其丰富的技术。近期，国际人类脑图谱学会（OHBM）数据分析与共享最佳实践委员会（COBIDAS）发布了关于 EEG 研究规范与可复现性的指导准则 [15]。根据该准则，哪怕是最简单的脑电处理流水线也已经包含了**八个相互独立的步骤**；这清楚地表明，尽管 EEG-BIDS 极大地助力了数据共享，但要想为神经电生理数据开发出像目前 MRI 领域那样高度标准化的全自动处理流水线（BIDS Apps）[16]，依然是一项极具挑战性的非平凡任务。就其自身定位而言，EEG-BIDS 是通过标准化数据集完整文档记录、迈向经过验证且可复现的数据分析所必需的**第一步基石**。

本文阐述了面向 EEG 的全新 BIDS 扩展规范，并将当前范围聚焦于利用既有成熟社区标准实现**原始采集数据（raw data）**的共享。针对 EEG 特有的一些技术挑战（例如对更多底层数据格式的支持）目前仍在社区积极讨论中；一旦相关技术壁垒得到妥善解决且达到 FAIR 标准要求，未来有望纳入更多支持格式。与此同时，面向 **EEG 预处理与分析派生产物（EEG derivatives）**的 BIDS 扩展规范也已启动制定（即 **BIDS 扩展提案第 21 号，BEP021**）：这将进一步使经过处理的数据共享成为可能，从而免除后继研究者重复繁琐数据准备工作的负担，有力促进重分析（re-analyses）、元分析（meta-analyses）以及全新分析范式的探索。

---

### 致谢与作者贡献说明（Acknowledgements & Author Contributions）

- **致谢**：感谢 BIDS 社区成员在早期 EEG 扩展草案上提供的深刻见解、富有启发性的讨论与宝贵修改意见。特别感谢 **Dora Hermes** 与 **Chris Holdgraf** 分享其同期发表的 `iEEG-BIDS` 规范手稿草案，以及 **Scott Makeig** 在数据格式与元数据交换方面的深入讨论。感谢 Deborah Ain 的细致审校意见。本研究受欧盟 H2020 玛丽·居里“ChildBrain”创新培训网络资助（项目号 641652，授予 Robert Oostenveld）及美国国立卫生研究院 NIH 资助（R24-MH114705-01，授予 Krzysztof J. Gorgolewski）。
- **作者核心分工备考记录**：C.R.P. 与 R.O. 共同构思设计规范总体框架；S.A. 主导开发了 `bids-validator` 的 EEG 扩展与 `MNE-BIDS` 工具链；K.J.G. 主导核心 BIDS 规范合并与校验器架构；G.F. 编写 SPM/MATLAB BIDS 接口；A.D. 编写 EEGLAB BIDS 导出工具并构建示范数据集；R.O. 编写 FieldTrip BIDS 接口。
