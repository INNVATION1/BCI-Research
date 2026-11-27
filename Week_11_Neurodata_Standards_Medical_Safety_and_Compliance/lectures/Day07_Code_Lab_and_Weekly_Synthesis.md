# 第 11 周 · Day 7 讲义：第 11 周编程实验手册（BIDS 校验引擎、NWB 锯齿数组压测与 IEC 62304 Class C 刺激安全联锁）及全周复盘

> **预计学习时间**：4.0 小时（代码深度研读与拓展改造 2 小时 + 21 道全周课后习题闭卷自测与订正 2 小时）  
> **配套可运行源码**：[week11_lab_bids_nwb_and_safety_interlock.py](../labs/week11_lab_bids_nwb_and_safety_interlock.py)

---

## 一、实验运行方式

在工作区根目录直接运行（仅依赖 Python 标准库与 `numpy`，零额外重型外部依赖即可完整复现全部确定性指标；若你的虚拟环境中安装了 `matplotlib`，脚本还将自动导出双对数安全相图 `week11_safety_envelope.png`）：

```bash
python3 Week_11_Neurodata_Standards_Medical_Safety_and_Compliance/labs/week11_lab_bids_nwb_and_safety_interlock.py
```

---

## 二、三大实验代码核心机制与实测控制台数值深度解读

### 实验 1A：自顶向下 BIDS 继承解析器与自动化合规校验器（第 39–297 行）

打开 [week11_lab_bids_nwb_and_safety_interlock.py](../labs/week11_lab_bids_nwb_and_safety_interlock.py)，观察 `resolve_bids_inherited_json` 函数如何用不到 30 行代码精确还原 Day 1 所学的 **BIDS 继承原则（Inheritance Principle）**：
- 算法构造从数据集根目录 `dataset_root` 到目标波形文件所在目录 `sub-02/ses-01/eeg/` 的有序祖先目录链 `search_dirs`；
- 按路径从浅到深扫描所有实体子集匹配的 `*_eeg.json`，依次调用 `merged.update(child_dict)`。

观察实测控制台输出：
1. **故障注入组（`sub-01`）精准捕获全部 4 类高频工程违规**：
   - `[ERR_BIDS_004]`：根目录与叶节点均漏填 `PowerLineFrequency`（跨国多中心数据无法自动配置 $50/60\text{ Hz}$ 陷波器）；
   - `[ERR_BIDS_006]`：`EEGReference` 被敷衍填入字符串 `'null'`（重参考拓扑不明）；
   - `[ERR_BIDS_010]`：`channels.tsv` 第 3 行将缺失值写成了 Python/MATLAB 风格的 `'NaN'` 而非 BIDS 强制规定的 `'n/a'`；
   - `[ERR_BIDS_016]`：`events.tsv` 第 3 行出现物理上荒谬的负事件持续时间 `duration = -0.5` 秒（常见于打标时间戳回绕或减法顺序写反 Bug）。
2. **合规组（`sub-02`）零错误通过并验证级联重写**：
   自动从根目录继承了 `TaskName='MotorImageryLeftRight'` 与 `SoftwareFilters='n/a'`，同时在叶节点成功将 `SamplingFrequency` 从根默认的 `1000.0 Hz` 局部重写为 **`2048.0 Hz`**！

---

### 实验 1B：512 神经元 NWB `VectorData + VectorIndex` 锯齿数组内存与云端流式压测（第 300–423 行）

实验 1B 严格模拟了一段时长 $T = 1800\text{ s}$（30 分钟）、包含 $U = 512$ 个皮层神经元的侵入式运动皮层记录。为了贴近真实大脑皮层生理统计（Buzsáki & Mizuseki, 2014），神经元发放率服从高度右偏的对数正态分布（中位数仅 **`4.22 Hz`**，均值 **`7.07 Hz`**，但第 250 号快发放中间神经元高达 **`80.00 Hz`**，同时特意将第 17 号单元设为 **`0.00 Hz` 静默单元**以检验边界鲁棒性）。

请重点研读控制台跑出的这组极具冲击力的实测对比数据：

| 评估指标 | 二维 `NaN` 填充稠密矩阵 (`float64`) | NWB `VectorData + VectorIndex` 引擎 | 工程收益与物理洞察 |
| :--- | :---: | :---: | :--- |
| **总脉冲数 / 最长单行** | 总计 `6,519,068` 个脉冲，但被迫按单个最快神经元长度对齐至 `512 × 144,391` | 紧凑一维连续拼接长度严格等于 `6,519,068` + 索引表长度 `512` | 稠密矩阵尺寸被单个 $80\text{ Hz}$ 快发放神经元绑架拉爆！ |
| **内存 / 磁盘精确占用** | **`564.027 MB`** | **`49.740 MB`**（其中索引表仅占 **`4.0 KB`**！） | **净节省高达 `91.18%` 的内存/存储空间！** |
| **$O(1)$ 随机读取精度** | 需扫描过滤整行 `~np.isnan()` | **`512/512` 神经元 IEEE-754 比特级完全一致（最大误差 `0.000e+00 s`）** | 静默神经元 `#17` 的 `index[16] == index[17]`，优雅切片出空数组 `len = 0`，零分支崩溃！ |
| **DANDI S3 云端单单元查询流量（以 `#42` 单元 `2,602` 个脉冲为例）** | 需拉取整行 **`1128.05 KB`** | 仅需拉取 `4.0 KB` 索引 + `20.33 KB` 有效切片 = **`24.33 KB`** | **网络 I/O 流量骤降 `46.4 倍`**！解释了为何 DANDI 能在浏览器秒级预览百 GB 数据！ |

---

### 实验 2：IEC 62304 Class C 神经刺激安全联锁与 8 项 FMEA 故障注入审计（第 427–747 行）

实验 2 是全周工程含金量最高的实战模块——我们完整手写了一个无外部依赖、确定性状态机的 **Class C 神经刺激安全监控核 `StimulationSafetyMonitor`**，并对其执行了 **8 项残酷的 FMEA 故障注入单元测试（`8/8 unit tests PASSED`）**。请务必掌握代码中四个教科书级的防御性编程细节：

1. **防 `NaN / Inf` 逃逸的“白名单正逻辑（Positive-Logic Whitelist）”**：
   查看第 486–492 行 `_is_valid_positive_finite` 与后续全部判断语句（如 `if not (shannon_k <= self.SHANNON_K_MAX):`）：
   - 在 **FMEA-03** 中，模拟上游 PyTorch 解码器发生梯度爆炸，向阴极幅值注入了 `float("nan")`。因为我们显式执行了 `math.isfinite()` 检查且所有不等式均写成 `if not (condition): trip_fail_safe()`，任何 `NaN` 比较返回 `False` 后取反必然为 `True`，100% 落入故障拦截分支 `FLT_NAN_INF_OR_DOMAIN`，绝无一丝漏网可能！
2. **故障硬件闭锁（Latched Fail-Safe）与电极主动泄放（Bleed Switch）**：
   查看 **FMEA-04**：一旦 FMEA-03 触发故障，监控器立即将 `latched_fail_safe = True` 并闭合电极短接泄放开关 `bleed_switch_closed = True` 排空界面残余极化电荷。紧接着哪怕上游又发来一发完全合法的脉冲，监控器依然果断拒收并报 `FLT_LATCHED_LOCKOUT`，直至收到显式硬件复位信号 `reset_hardware_latch()`！
3. **精准狙击“微电极 Shannon 外推陷阱”（FMEA-05 vs. FMEA-06）**：
   - 在 **FMEA-05** 中，宏电极（$A = 0.01\text{ cm}^2 = 10^6\,\mu\text{m}^2$）打入 $6\text{ mA} \times 200\,\mu\text{s}$（$Q = 1.20\,\mu\text{C}, D = 120\,\mu\text{C/cm}^2$），算出 $k = 2.158 > 1.75$，被 `FLT_SHANNON_MACRO` 拦截；
   - **最精彩的是 FMEA-06**：对于一颗面积 $A = 400\,\mu\text{m}^2$ 的皮层内 S1 微电极，注入 $60\,\mu\text{A} \times 200\,\mu\text{s} = \mathbf{12.00\text{ nC}}$。请看审计日志打出的诊断铁证：此时表面电荷密度已高达恐怖的 **$D = 3000\,\mu\text{C/cm}^2$**，但如果傻瓜式套用 Shannon 公式，算出的等效指数竟然只有 $k = \log_{10}(3000 \times 0.012) = \mathbf{1.56 \le 1.75}$（**假阴性误判为安全！**）。得益于我们在 $A < 2000\,\mu\text{m}^2$ 分支实施的离散微电极天花板（$Q \le 4.0\text{ nC}$），监控器瞬间以 `FLT_MICROELEC_CEILING` 将其死死拦下！
4. **跨脉冲棘轮电荷漂移捕获（FMEA-07）与 FDA 21 CFR Part 11 哈希链审计日志**：
   - 在 **FMEA-07** 中，模拟芯片阳极电流镜存在 $-5\%$ 工艺失配（阴极 $20\,\mu\text{A}$ vs 阳极 $19\,\mu\text{A}$，脉宽 $180\,\mu\text{s}$，每发脉冲悄悄净残留 $+0.180\text{ nC}$ 阴极电荷）。第 1、2 发脉冲累积净电荷为 $+0.18\text{ nC}$ 与 $+0.36\text{ nC}$（尚未超限放行），**到第 3 发脉冲预计累积达 $+0.540\text{ nC} > 0.50\text{ nC}$ 的瞬间，积分联锁器精准触发 `FLT_CHARGE_IMBALANCE` 切断电源**，彻底阻止电极电位棘轮漂移进水电解区！
   - 同时，全部 11 条安全决策事件均将前一条记录的 SHA-256 哈希串入当前载荷生成不可篡改区块链式审计尾哈希（`tail hash = a513fd9de453e5e8...`），直接满足医疗器械临床事故追溯与 **FDA 21 CFR Part 11 电子记录防篡改合规要求**！

---

## 三、动手拓展改造任务（建议在今日实验时段亲手修改代码验证）

1. **拓展挑战 A（实现哈希链防篡改校验器 `verify_audit_chain`）**：在 `StimulationSafetyMonitor` 类中新增一个方法 `verify_audit_chain(self) -> bool`。尝试在测试结束后恶意篡改第 3 条审计记录 `monitor.audit_chain[2].accepted = True`，验证你的校验器能否立即定位第 3 条及后续整条哈希链断裂报警！
2. **拓展挑战 B（模拟脉冲间歇主动泄放衰减系数）**：在真实硬件中，若两发双相脉冲之间短暂闭合了泄放电阻开关（时间常数 $\tau_{\text{bleed}} = R_{\text{bleed}} C_{\text{dl}} = 25\text{ ms}$），残余净电荷会按指数衰减：$Q_{\text{cum}} \leftarrow Q_{\text{cum}} \cdot \exp(-\Delta t / \tau_{\text{bleed}}) + \Delta Q_n$。请修改第 614 行引入这一物理泄放模型，重新运行 **FMEA-07**（脉冲间隔 $10\text{ ms}$ vs. $50\text{ ms}$），观察刺激频率如何影响稳态残余极化电荷平衡点！

---

## 四、第 11 周收官复盘与第 12 周毕业冲刺预告

恭喜你顺利拿下了整套课程中最具“医疗器械工业壁垒”的第 11 周！回顾这 7 天，你已经将自己的技能树从单纯的“算法与信号工程师”全面升级为懂 **FAIR 神经数据治理（EEG/iEEG-BIDS、NWB、DANDI）**、懂 **医用电气隔离与植入体热力学（IEC 60601-1 Type CF、ISO 14708-3）**、懂 **双向电刺激电化学与组织安全边界（Shannon 方程与微电极 $4\text{ nC}$ 截断）**，并能亲手设计 **IEC 62304 Class C 非对称双域安全架构** 的准医疗级脑机接口工程师。

现在，请打开 [Week11_Daily_Exercises.md](../exercises/Week11_Daily_Exercises.md) 闭卷完成全部 21 道实战题，再对照 [Week11_Reference_Solutions.md](../exercises/Week11_Reference_Solutions.md) 逐一核验。

下周（**第 12 周 · 全课程总收官周**），我们将迎来激动人心的 **端到端全栈闭环脑机接口系统毕业综合实战与头部 BCI 企业技术面试通关演练**——把 12 周所学全部融会贯通，向心仪的脑机接口 Offer 发起总攻！
