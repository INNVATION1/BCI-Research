# 第 6 周 · Day 2 讲义：可信脑机接口评测协议层级、不平衡指标与小样本统计显著性定律

> **预计学习时间**：2.0 小时（讲义精读 90 分钟 + 统计推导习题 30 分钟）  
> **前置基础**：概率论基础（二项分布、假设检验 $p$ 值）、混淆矩阵与线性分类器  
> **核心学术参考**：Müller-Putz et al. (2008), *Journal of Neural Engineering*; Combrisson & Jerbi (2015), *Journal of Neuroscience Methods*; Jayaram & Barachant (2018), *Journal of Neural Engineering (MOABB)*; Saito & Rehmsmeier (2015), *PLOS ONE* (PR-AUC vs ROC-AUC).

---

## 一、告别“温室交叉验证”：工业级脑机接口三级评测金字塔

在学术界入门教程中，最常见的评估方式是把单次实验录制的试次做随机 5 折或 10 折交叉验证（Random Within-Session K-Fold CV）。然而从工程产品落地的视角来看，这种评估处在**现实性最低的温室底层**：它允许模型同时用实验第 5 分钟和第 55 分钟的数据去内插预测第 30 分钟的数据，彻底抹平了真实世界里不可逆的时间流向与跨天佩戴变异！

在正规脑机接口研发企业中，任何新解码算法上线前必须依次通关以下**三级可信评测金字塔（Three-Tier Evaluation Hierarchy）**：

```mermaid
flowchart BT
    T1["第一级：单会话时序因果切分 (Chronological Within-Session)\n前 70% 历史试次校准 ──[隔离带]──▶ 后 30% 未来试次纯因果流测试\n考核目标：抵抗单次佩戴 30–60 分钟内的疲劳、出汗与阻抗慢漂移"]
    T2["第二级：跨会话 / 跨天评测 (Cross-Session / Day-to-Day)\nDay 1 全会话训练 ──[摘帽重戴 + 隔天生理波动]──▶ Day 2~K 零标签或极少样本测试\n考核目标：检验重戴帽 5–10 mm 电极位移与接触阻抗重构下的免校准鲁棒性"]
    T3["第三级：跨被试零样本留一法 (Causal Leave-One-Subject-Out, LOSO)\nN-1 名历史用户数据训练 ──[全新解剖头型与皮层折叠]──▶ 第 N 名新用户即戴即用流式测试\n考核目标：消费级/临床快速筛查硬件追求的终极 Plug-and-Play 泛化能力"]
    T1 --> T2 --> T3
```

### 三级协议的严格工程执行细则（差之毫厘，谬以千里！）

| 评测协议层级 | 训练集可见范围 | 测试集允许使用的无标签信息（严格区分离线 vs. 在线！） | 典型对应产品形态 |
| :--- | :--- | :--- | :--- |
| **Tier 1：会话内严格时序切分**<br>*Chronological Within-Session* | 仅 $t \in [0, T_{\text{cal}}]$ 内的历史校准试次 $(X_{\text{tr}}, y_{\text{tr}})$ | 测试流 $t > T_{\text{cal}} + \Delta t_{\text{guard}}$ 逐窗到达；可因果递推更新无监督协方差/自适应阈值，**严禁偷看 $t$ 之后的窗口** | 康复科住院患者每日治疗前先花 3 分钟做快速校准，随后进行 40 分钟康复训练 |
| **Tier 2：跨会话/跨天迁移**<br>*Cross-Session ($S_1 \to S_2$)* | 第 1 天（或前 $M$ 天）完整会话 $(X^{(1)}, y^{(1)})$ | **零校准模式（Zero-Calibration）**：第 2 天开机起仅凭截至当前时刻 $t$ 的无标签数据流自适应对齐；<br>**微校准模式（Few-Shot）**：仅允许用第 2 天前 $k \in \{2, 5, 10\}$ 个带标签试次微调 | 家用运动康复外骨骼、侵入式患者居家日常免技术员开机自启动 |
| **Tier 3：因果跨被试留一验证**<br>*Causal Zero-Shot LOSO* | 其余 $N_{\text{subj}} - 1$ 名源域被试的全部历史数据 | 对第 $N_{\text{subj}}$ 名全新被试：**严禁一上来把新被试整场 200 个试次打包求平均协方差 $\bar{R}_{\text{target, all}}$**（那是离线转导作弊！）；必须从第 1 个到达窗口起因果递推对齐！ | 消费级脑电专注力/睡眠头环、展会现场观众即戴即玩交互系统 |

---

## 二、类别严重不平衡与异步空闲态下的评估指标陷阱

在标准二分类平衡实验（50 个左手试次 vs. 50 个右手试次）中，分类准确率（Accuracy）直观清晰。但在**三大真实工业场景**下，原始准确率会彻底沦为毫无意义的误导数字：
1. **P300 视觉/听觉拼写器（典型不平衡比 $1:5$ 至 $1:35$）**：$6 \times 6$ 字符矩阵每轮闪烁 12 次（6 行 + 6 列），其中仅 2 次包含目标字符（Target, 占 $16.7\%$），其余 10 次均为非目标闪烁（Non-Target, 占 $83.3\%$）。一个永远无脑输出 `0（非目标）` 的损坏分类器，原始准确率直接高达 **$83.3\%$**！
2. **异步自发控制脑机接口（Asynchronous BCI，典型不平衡比 $1:50$ 至 $1:500$）**：用户戴着脑机眼镜在 1 小时内只在想点击确认时触发了 12 次运动意图（共约 $24\text{ s}$ 正样本），其余 $3576\text{ s}$ 全是日常阅读与发呆（空闲态 Idle 负样本，占 $99.33\%$）。全猜 Idle 的死机模型准确率高达 **$99.33\%$**！
3. **跨数据集异构试次评估（如 MOABB 多数据集基准）**：部分数据集由于伪迹剔除导致两类剩余试次数呈 $65:35$ 偏斜。

### 1. 平衡准确率（Balanced Accuracy）与 Cohen's $\kappa$ 系数严格推导

- **平衡准确率（Balanced Accuracy）**：定义为各类别召回率（Recall / Sensitivity）的算术平均：
  $$\text{BalAcc} = \frac{1}{N} \sum_{c=1}^{N} \frac{C_{cc}}{\sum_{j=1}^{N} C_{cj}}$$
  其中 $C_{cj}$ 为混淆矩阵第 $c$ 类真实样本被预测为第 $j$ 类的频数。无论类别比例如何悬殊，全猜单一类别的死机模型 $\text{BalAcc}$ 恒等于理论随机值 $\frac{1}{N}$！

- **科恩卡帕系数（Cohen's Kappa, $\kappa$）——BCI Competition 多分类官方金标准指标**：
  为消除不同类别数 $N$（如二分类随机 $50\%$ vs. 四分类随机 $25\%$）和分类器边际偏置带来的不可比性，Jacob Cohen (1960) 定义了剔除随机巧合一致率后的归一化净一致度：
  $$\kappa = \frac{p_o - p_e}{1 - p_e}$$
  设测试总样本数为 $n = \sum_{i=1}^N \sum_{j=1}^N C_{ij}$，第 $i$ 类真实样本总数为 $R_i = \sum_{j=1}^N C_{ij}$，第 $j$ 类预测输出总数为 $Q_j = \sum_{i=1}^N C_{ij}$：
  - **观测一致率（Observed Agreement）**：$p_o = \frac{1}{n} \sum_{i=1}^{N} C_{ii}$（即总体准确率）；
  - **随机期望一致率（Expected Chance Agreement）**：假设预测器与真实标签相互独立，按各自边际频率随机碰撞的一致概率为：
    $$p_e = \sum_{i=1}^{N} \left(\frac{R_i}{n}\right)\left(\frac{Q_i}{n}\right) = \frac{1}{n^2} \sum_{i=1}^{N} R_i Q_i$$
  - **物理意义与区间标尺**：
    - $\kappa = 1.0$：100% 完美无误分类；
    - $\kappa = 0.0$：**完全等同于随机猜测**（无论原本是 2 分类、4 分类还是 $90:10$ 极度不平衡，只要模型瞎猜或全猜多数类，$p_o = p_e \implies \kappa = 0.000$！）；
    - $\kappa < 0$：表现比随机瞎猜还要差（判反标签）；
    - **对称平衡 $N$ 分类快速换算公式**：当真实类别均匀且分类器输出边际均匀（$R_i = Q_i = n/N \implies p_e = 1/N$）时，$\kappa = \frac{P - 1/N}{1 - 1/N}$。例如四分类准确率 $P = 70\%$ 对应 $\kappa = \frac{0.70 - 0.25}{0.75} = \mathbf{0.60}$。

### 2. ROC-AUC vs. PR-AUC：为什么异步开关检测绝不能只看 ROC-AUC？（面试必杀题！）

在二分类中，设正样本（意图触发）数为 $P_{\text{pos}}$，负样本（空闲静息 Idle）数为 $N_{\text{neg}}$：
- **ROC 曲线**绘制的是真正例率 $\text{TPR} = \frac{\text{TP}}{\text{TP} + \text{FN}}$ 对假正例率 $\text{FPR} = \frac{\text{FP}}{\text{FP} + \text{TN}}$。
- **PR（Precision-Recall）曲线**绘制的是查准率 $\text{Precision} = \frac{\text{TP}}{\text{TP} + \text{FP}}$ 对查全率 $\text{Recall} = \text{TPR}$。

**请看一组令无数工程师翻车的真实算账**：
假设你的异步脑控轮椅每 $0.5\text{ s}$ 输出一次判决（每小时 $7200$ 次判决）。用户在 1 小时内真实发出了 $P_{\text{pos}} = 20$ 次刹车指令，其余 $N_{\text{neg}} = 7180$ 次均为正常行驶空闲态。
某个分类器在某工作点取得了 **$\text{TPR} = 90\%$（$\text{TP} = 18, \text{FN} = 2$）** 以及看似极低的 **$\text{FPR} = 2.0\%$（即 $\text{TN} = 7036, \text{FP} = 144$）**，对应的 **$\text{ROC-AUC}$ 高达 $0.96$**！写进论文里漂亮极了！
**但推到马路上会发生什么灾难？！**
- 这 $2.0\%$ 的假正例率乘以庞大的基数 $7180$，意味着**每小时会产生整整 $\text{FP} = 144$ 次虚假急刹车（平均每 $25$ 秒钟轮椅就莫名其妙急停一次！）**！
- 此时的查准率仅为：
  $$\text{Precision} = \frac{18}{18 + 144} = \mathbf{11.1\%}!$$
  （系统每喊 9 次“检测到用户脑指令”，有 8 次都是狼来了的误报！$\text{PR-AUC}$ 会如实暴跌至 $\sim 0.25$ 揭露这一崩溃！）

> **工业界异步 BCI 双核心金指标**：在异步脑控开关、神经假体触发与癫痫预警产品中，除汇报 **PR-AUC** 外，产品需求文档（PRD）一律直接规定物理量纲指标：**在固定灵敏度（如 $\text{TPR} \ge 80\%$）下的每小时虚警次数（False Positives per Hour, $\text{FP/h}$ 或 $\text{FAR/min}$）**（消费级/医疗级开关通常硬性要求 **$\text{FP/h} \le 1.0 \sim 2.0\text{ 次/小时}$**，通常需结合连续 $M$-of-$N$ 滑动多数投票或隐马尔可夫驻留门控实现！）。

---

## 三、小样本统计随机阈值定律（Müller-Putz et al., 2008; Combrisson & Jerbi, 2015）

### 1. 核心定理：理论随机水平 $1/N$ 不等于有限样本显著性门槛！
正如我们在 [Paper02_Statistical_Chance_and_CrossSession_Evaluation_CN.md](../papers/Paper02_Statistical_Chance_and_CrossSession_Evaluation_CN.md) 中严格推导的：当独立测试试次数为有限正整数 $n$ 时，纯随机瞎猜分类器（$H_0: p = p_0 = \frac{1}{N}$）答对的试次数 $K \sim \text{Binomial}(n, p_0)$ 具有标准差 $\sigma_K = \sqrt{n p_0 (1 - p_0)}$，折算到准确率百分比上的标准差为：
$$\sigma_{\text{Acc}}(n, N) = \sqrt{\frac{p_0(1 - p_0)}{n}} \propto \frac{1}{\sqrt{n}}$$

要以置信度 $1 - \alpha$（即控制假阳性率 $\mathbb{P}(\text{Type I Error}) \le \alpha$）拒绝“分类器只是在随机抛硬币”的原假设，实测答对试次数 $K_{\text{obs}}$ 必须满足精确上尾概率不等式：
$$p\text{-value} = \sum_{k = K_{\text{obs}}}^{n} \binom{n}{k} \left(\frac{1}{N}\right)^k \left(1 - \frac{1}{N}\right)^{n-k} \le \alpha$$

请牢记以下几组**面试脱口而出的黄金基准线（二分类 $N=2$，单侧 $\alpha = 0.05$）**：
- **$n = 20$ 试次**：至少答对 $15$ 次 $\implies$ **$\text{Acc}_{\text{crit}} = 75.00\%$**（跑出 $65\%$ 或 $70\%$ 均未达统计显著！）
- **$n = 40$ 试次**：至少答对 $26$ 次 $\implies$ **$\text{Acc}_{\text{crit}} = 65.00\%$**
- **$n = 80$ 试次**：至少答对 $48$ 次 $\implies$ **$\text{Acc}_{\text{crit}} = 60.00\%$**
- **$n = 160$ 试次**：至少答对 $91$ 次 $\implies$ **$\text{Acc}_{\text{crit}} = 56.88\%$**

### 2. 当二项分布假设失效时：蒙特卡洛试次级标签置换检验（Permutation Test）
精确二项检验有一个隐含前提：原假设下每次预测正确概率严格等于 $1/N$ 且相互独立。但在以下三种复杂实战情形中，二项公式不再精确：
1. 类别样本数不平衡（如正样本 25 个、负样本 55 个）且使用了复杂的自适应阈值分类器；
2. 评价指标不是简单准确率，而是 **ROC-AUC、PR-AUC、Cohen's $\kappa$ 或连续轨迹相关系数 $r$**；
3. 试次标签排列受伪随机区组约束（例如规定每 10 个试次内必须恰好有 5 个左、5 个右）。

此时的**通用黄金武器**是**蒙特卡洛标签置换检验（Monte-Carlo Label Permutation Test，$M = 1000 \sim 10000$ 次）**：
1. 保持特征矩阵 $X$ 和整套交叉验证训练/测试切分完全不动，计算真实标签 $y$ 下的实测指标 $S_{\text{obs}}$。
2. 循环 $m = 1, \dots, M$ 次：在**试次层级（Trial Level，若原实验有区组结构则在区组内）**随机打乱标签向量得到 $y^{(m)} = \pi_m(y)$，重新训练并测试整条流水线（或对固定预测打分重算指标），得到零分布样本 $S_{\text{null}}^{(m)}$。
3. 计算无偏经验 $p$ 值（注意分子分母同时 $+1$，出自 Phipson & Smyth, 2010 定理，防止出现数学上荒谬的 $p = 0$！）：
   $$p_{\text{perm}} = \frac{1 + \sum_{m=1}^{M} \mathbb{I}\!\left(S_{\text{null}}^{(m)} \ge S_{\text{obs}}\right)}{M + 1}$$

---

## 四、跨被试与跨数据集比较两个算法的严谨统计规程（MOABB 元分析法）

假设你研发了新算法 `Pipeline A`，想证明它在多个数据集（共 $D$ 个数据集，第 $d$ 个数据集含 $N_d$ 名被试）上显著优于基线 `Pipeline B`。为什么**绝对不能**把所有被试得分放在一起跑一次普通双样本或配对学生 $t$ 检验（Paired Student's t-test）？

### 1. 两大违背正态性的物理现实
1. **“BCI 盲”引发的双峰差值分布（Bimodality）**：如 Jayaram & Barachant (2018) 所揭示，约 $15\%\text{–}30\%$ 的无创受试者在运动想象中不产生可测头皮节律调制，任何算法在其身上得分均为 $0.50 \pm 0.03$，差值 $\Delta_i = S_{A,i} - S_{B,i} \approx 0$；而在其余可控受试者身上 $\Delta_i > 0$，导致差值分布严重偏斜或呈双峰，违反 $t$ 检验高斯假设。
2. **跨数据集异方差性（Heteroscedasticity across Datasets）**：3 通道低信噪比数据集与 64 通道预训练熟练被试数据集的信噪比方差截然不同，不能直接混池（Naive Pooling）。

### 2. 工业与顶刊标准两步元分析法（Wilcoxon + Weighted Stouffer + Holm-Bonferroni）

- **第一步：单数据集内非参数配对检验**  
  在第 $d$ 个数据集内部，对 $N_d$ 名被试的配对差值 $\{\Delta_{d,1}, \dots, \Delta_{d,N_d}\}$（剔除绝对零差值后按绝对值 $|\Delta_{d,i}|$ 从小到大排秩 $R_{d,i} \in \{1, \dots, N_d'\}$）：
  - 若 $N_d \ge 20$，计算 **Wilcoxon 符号秩统计量（Wilcoxon Signed-Rank Statistic）**：
    $$W_d^+ = \sum_{i: \Delta_{d,i} > 0} R_{d,i}$$
    在大样本下 $W_d^+$ 的零分布均值为 $\mu_W = \frac{N_d'(N_d'+1)}{4}$，方差为 $\sigma_W^2 = \frac{N_d'(N_d'+1)(2N_d'+1)}{24}$，求得单侧 $p$ 值 $p_d$。
  - 若 $N_d < 20$，执行精确符号翻转置换检验（共 $2^{N_d}$ 种正负号组合或随机抽样 $10^4$ 次）求得精确单侧 $p_d$。

- **第二步：Lipták 样本量加权 Stouffer Z 值跨数据集融合（Stouffer-Lipták Method）**  
  将每个数据集的单侧 $p_d$ 通过标准正态逆累积分布函数 $\Phi^{-1}$ 转化为标准正态分位数 $Z_d = \Phi^{-1}(1 - p_d)$，以受试者人数的平方根 $w_d = \sqrt{N_d}$ 为权重合并：
  $$Z_{\text{meta}} = \frac{\sum_{d=1}^{D} \sqrt{N_d} \, Z_d}{\sqrt{\sum_{d=1}^{D} N_d}}, \qquad p_{\text{meta}} = 1 - \Phi(Z_{\text{meta}})$$
  *为什么用 Stouffer 法而非 Fisher 卡方合并法（$-2\sum \ln p_d$）？* 因为 Fisher 法对单个极小异常 $p$ 值极度敏感（哪怕只有一个小数据集偶然出现 $p=10^{-8}$，其余 10 个数据集都没效果，Fisher 法也会报显著！），而加权 Stouffer 法天然按被试规模赋予大样本数据集更高话语权，对孤立数据集过拟合具有强免疫力！

- **第三步：多重比较家族错误率控制（FWER Control）**  
  当同时成对比较 $M$ 个算法（共 $K = \binom{M}{2}$ 次假设检验）时，必须施加 **Bonferroni 校正**（$p_{\text{adj}} = \min(1, K \cdot p_{\text{meta}})$）或统计效力更高的 **Holm-Bonferroni 逐步递减校正**，同时必须并列报告**标准化均值差效应量（Standardized Mean Difference, Cohen's $d_z = \bar{\Delta} / s_\Delta$）**——防止在大样本下把仅有 $+0.1\%$ 毫无实用价值的微弱差异吹嘘成 `*** p < 0.001` 的重大突破！

> 💡 **求职项目灵感火花（Portfolio Spark）**：  
> **开发「NeuroStat-Card」—— BCI 模型自动统计体检报告生成器（类似 HuggingFace Model Card 的神经解码版）！**  
> 输入任意一组实验预测结果 JSON/CSV，一键生成包含“精确二项显著性红绿灯（自动标注哪些被试真正越过了 $\alpha=0.01$ 随机阈值，算出真实的 BCI 有效响应率 Responder Rate）”、“ROC vs. PR-AUC 与每小时虚警率操作点滑块”、“跨数据集森林图（Forest Plot）与 Stouffer 元效应卡片”的交互式 HTML 评测页。把这份严谨度拉满的评测卡片附在你的 GitHub 项目主页上，立刻将你与只会贴一张准确率柱状图的普通调包侠拉开代际差距！

---

## 五、Day 2 课后练习指引

请前往 [Week06_Daily_Exercises.md](../exercises/Week06_Daily_Exercises.md) 完成 **Day 2 习题组（Q2.1 – Q2.3）**：
- **Q2.1【临床床旁快速测试显著性判案】**：手算核验二分类 20 试次与四分类 40 试次下的精确显著性门槛与正态近似误差。
- **Q2.2【异步脑控开关的 ROC-AUC 幻觉与 $M$-of-$N$ 消抖设计】**：定量计算连续滑动判决下的每小时误触发率（FP/h），并设计连续帧驻留确认逻辑将误报压缩百倍。
- **Q2.3【跨数据集 Stouffer-Lipták 元分析实战计算】**：给定 3 个规模悬殊的公开数据集 $p$ 值，亲手算出加权综合 $Z_{\text{meta}}$ 与 Bonferroni 校正后结论。
