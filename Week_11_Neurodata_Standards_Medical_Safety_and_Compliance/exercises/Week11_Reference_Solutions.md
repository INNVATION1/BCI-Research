# 第 11 周课后习题完整参考答案与逐题深度解析（Q1.1 – Q7.3）

> **使用说明**：本分册为 [Week11_Daily_Exercises.md](Week11_Daily_Exercises.md) 全部 21 道习题提供详尽的数学推导、定量工程算账、法规判据与经过实测验证的参考代码实现。

---

## Day 1 参考答案：EEG-BIDS 与 iEEG-BIDS 临床神经数据工程

### Q1.1 解析：BIDS 继承原则冲突消解与命名排错
1. **违规命名硬伤定位与修正**：
   - 错误位置：`ses-postop_1`（出现在目录名 `/sub-04/ses-postop_1/` 与文件名 `sub-04_ses-postop_1_task-grasp_run-01_ieeg.json` 中）。
   - **违规原因**：在 BIDS 文件名语法中，下划线 `_` 是专用于分隔不同 `key-value` 实体对的保留分隔符，连字符 `-` 是专用于分隔 `key` 与 `value` 的保留分隔符，因此实体标签值 `<label>` 内部**只允许使用纯字母与数字（`[a-zA-Z0-9]+`），严禁包含下划线 `_` 或连字符 `-`**！否则解析器会把 `_1_` 误解析为一个残缺的无键名实体！
   - **合法修正名**：改为驼峰或紧凑数字编号 `/sub-04/ses-postop01/ieeg/sub-04_ses-postop01_task-grasp_run-01_ieeg.json`。
2. **最终生效的完整合并 JSON 字典（自顶向下逐层覆盖）**：
   - 第 1 层（根 `/task-grasp_ieeg.json`）注入基准键值；
   - 第 2 层（受试者 `/sub-04/sub-04_task-grasp_ieeg.json`）将 `PowerLineFrequency` 从 `50` 覆盖为 `60`，将 `iEEGReference` 从 `"G1"` 覆盖为 `"bipolar"`；
   - 第 3 层（底层 `run-01`）将 `SamplingFrequency` 从 `1000` 覆盖为 `2000`，并新增 `"ElectricalStimulation": false`。
   - **最终解析结果**：
     ```json
     {
       "TaskName": "HandGrasp",
       "PowerLineFrequency": 60,
       "iEEGReference": "bipolar",
       "SamplingFrequency": 2000,
       "SoftwareFilters": "n/a",
       "ElectricalStimulation": false
     }
     ```
3. **同层级多伴随文件冲突判定**：
   - **不合法（`bids-validator` 会直接报错）**！
   - **理由**：BIDS 继承原则明确规定：**在同一目录层级下，针对同一个目标数据文件，最多只能有唯一一个伴随元数据文件与之匹配**！因为 `task-grasp_ieeg.json`（实体集合 `{task-grasp}`）与 `sub-04_ieeg.json`（实体集合 `{sub-04}`）处于同一目录深度，而目标文件 `sub-04_task-grasp_ieeg.vhdr` 同时包含这两个实体，如果两个 JSON 都定义了 `"EEGReference"`，同深度之间不存在先后优先级，会产生不可消解的多重继承歧义！

---

### Q1.2 解析：24-bit 直流耦合脑电直转 16-bit EDF 的量化灾难核算
1. **最小量化步长 $\Delta V_{\text{EDF}}$ 与量化噪声 $\sigma_q$ 计算**：
   - 总物理跨度 $V_{\text{span}} = +187,500 - (-187,500) = 375,000\,\mu\text{V}$；
   - 16-bit 有符号整型总台阶数 $= 32767 - (-32768) = 65,535$ 个间隔（或 $2^{16} = 65,536$ 个码值）：
     $$\Delta V_{\text{EDF}} = \frac{375,000\,\mu\text{V}}{65,535} \approx \mathbf{5.722\,\mu\text{V / LSB}}$$
   - 均匀量化白噪声均方根幅度：
     $$\sigma_q = \frac{\Delta V_{\text{EDF}}}{\sqrt{12}} = \frac{5.722\,\mu\text{V}}{3.4641} \approx \mathbf{1.652\,\mu\text{V}_{\text{rms}}}$$
   （对比 ADS1299 原始模拟前端仅 $0.15\,\mu\text{V}_{\text{rms}}$ 的本底热噪声与 $0.022\,\mu\text{V}$ 的 24-bit LSB，**不当的格式转换凭空制造了比芯片硬件噪声大 11 倍的量化噪声**！）
2. **高频 Gamma 信号量化信噪比与无损工程整改**：
   - 对 $V_{\text{sig}} = 5.0\,\mu\text{V}_{\text{rms}}$ 的微弱脑电，信号量化信噪比仅剩：
     $$\text{SQNR} = 20 \log_{10}\left(\frac{5.0\,\mu\text{V}}{1.652\,\mu\text{V}}\right) = 20 \log_{10}(3.027) \approx \mathbf{9.62\text{ dB}}$$
     波形在时域上只剩下不到 $\pm 2\text{–}3$ 个整数台阶，精细相位与微弱高频能量彻底损毁！
   - **为什么首推 BrainVision（32-bit Float）**：IEEE-754 `float32` 拥有 24 位有效尾数精度（约 $144\text{ dB}$ 动态范围）与指数浮点缩放，无需去直流即可原汁原味无损保存 24-bit ADC 原始直流耦合电压。
   - **强制转存 16-bit EDF+ 前的救命预处理**：必须先通过**高通滤波（如 $0.1\text{ Hz}$ 高通滤除 $\pm 150\text{ mV}$ 半电池直流偏置）**，并在伴随文件 `*_eeg.json` 的 `"SoftwareFilters"` 字段中如实登记该高通滤波器参数，然后将 EDF 物理量程收窄至例如 `[-3276.8 uV, +3276.7 uV]`（此时 $\Delta V_{\text{EDF}} = \mathbf{0.10\,\mu\text{V / LSB}}$，量化噪声降至 $0.029\,\mu\text{V}_{\text{rms}}$，远低于硬件本底噪声）！

---

### Q1.3 解析：颅内 SEEG `electrodes.tsv` vs `channels.tsv` 行数映射与脑移位校正
1. **精确行数核算**：
   - **`*_electrodes.tsv` 共包含 $12 + 10 + 1 = \mathbf{23}$ 行**（或若接地电极在头皮未纳入颅内三维坐标表则为 **22 行**颅内触点 + 可选记录 `GND`；标准推荐记录所有接触受试者的物理电极共 **23 行**：`LA1`–`LA12` 共 12 行、`LST1`–`LST10` 共 10 行、头皮 `GND` 1 行）。注意：`AUDIO` 与 `TRIG` 不是贴在人体上的生物电极，**绝不进入 `electrodes.tsv`**！
   - **`*_channels.tsv` 共包含 $(12 - 1) + (10 - 1) + 1 + 1 = 11 + 9 + 2 = \mathbf{22}$ 行**！
     - 探针 `LA` 相邻双极导联：`LA1-LA2` 至 `LA11-LA12`，共 **11 个 `SEEG` 通道**；
     - 探针 `LST` 相邻双极导联：`LST1-LST2` 至 `LST9-LST10`，共 **9 个 `SEEG` 通道**；
     - 非脑电同步辅助通道：`AUDIO`（类型为 `MISC` 或 `AUDIO`）**1 行** + `TRIG`（类型为 `TRIG`）**1 行**；
     - 头皮 `GND` 不产生独立放大数据列，故**不进入 `channels.tsv`**。
2. **术后脑移位（Brain Shift）物理机理与 BIDS 登记规范**：
   - **机理**：术前 MRI 是在颅腔密闭完整状态下拍摄的；而开颅置入 $8\times 8$ ECoG 硅胶网格时，脑脊液（CSF）流失、颅内压释放、甘露醇脱水及硬膜下积气加上电极片自身机械压迫，会使柔软的皮层表面向颅腔内部塌陷移位 **$3\text{–}12\text{ mm}$**！因此术后 CT 上的真实电极坐标刚性叠加回术前未变形的 MRI 皮层曲面上时，必然显得“陷进脑沟内部”或偏离脑回表面。
   - **iEEG-BIDS 规范记录法**：需使用专门的皮层包络投影算法（如 Hermes et al., 2010 沿局部法向量投影至平滑硬脑膜包络面），并在 `*_coordsystem.json` 的 `"iEEGCoordinateProcessingDescription"` 与 `"iEEGCoordinateProcessingReference"` 字段中明确声明所使用的脑移位补偿算法与文献引用！

---

## Day 2 参考答案：NWB 数据语言与云原生流式存储

### Q2.1 解析：NWB 二级嵌套锯齿数组（Ragged-of-Ragged Array）$O(1)$ 索引数学推导
1. **三级数组精确长度表达式**：
   - 顶层单元偏移表 `index2`（每个神经元 1 个结束下标）：
     $$\text{len}(\text{index2}) = U$$
   - 中间层试次偏移表 `index1`（所有神经元的全部试次总数）：
     $$\text{len}(\text{index1}) = \sum_{u=0}^{U-1} M_u$$
   - 底层扁平脉冲时间戳数组 `data`（所有神经元所有试次的全部脉冲总数）：
     $$\text{len}(\text{data}) = \sum_{u=0}^{U-1} \sum_{k=0}^{M_u - 1} L_{u,k}$$
2. **严格 $O(1)$ 随机读取第 $u$ 号神经元第 $k$ 次试次（$0 \le u < U,\; 0 \le k < M_u$）的切片公式**：
   - **第一步**：利用 `index2` 定位第 $u$ 号神经元的试次块在 `index1` 中的起止范围 $[\tau_{\text{start}}, \tau_{\text{end}})$：
     $$\tau_{\text{start}}(u) = \begin{cases} 0, & \text{if } u = 0 \\ \text{index2}[u - 1], & \text{if } u > 0 \end{cases}, \qquad \tau_{\text{end}}(u) = \text{index2}[u]$$
     （合法性校验：该神经元拥有的总试次数为 $M_u = \tau_{\text{end}}(u) - \tau_{\text{start}}(u)$，须满足 $0 \le k < M_u$。）
   - **第二步**：计算目标试次在 `index1` 中的绝对行号 $p = \tau_{\text{start}}(u) + k$，再利用 `index1` 定位该试次在 `data` 中的脉冲起止下标 $[s_{\text{start}}, s_{\text{end}})$：
     $$s_{\text{start}}(p) = \begin{cases} 0, & \text{if } p = 0 \\ \text{index1}[p - 1], & \text{if } p > 0 \end{cases}, \qquad s_{\text{end}}(p) = \text{index1}[p]$$
   - **第三步**：直接返回连续内存视图 `data[s_start : s_end]`！全程仅执行 2 次数组下标访存与常数次加减比较，时间复杂度严格为 **$O(1)$**！

---

### Q2.2 解析：DANDI 云端 S3 分块（Chunking）读放大倍数计算
先算两种查询下用户**真正需要的有效净载荷字节数**：
- **查询一（全通道 $5.0\text{ s}$ 片段，$150,000 \times 384$ 个 `int16`）**：
  $$B_{\text{useful, Q1}} = 150,000 \times 384 \times 2\text{ B} = 115,200,000\text{ B} = \mathbf{115.20\text{ MB}} \quad (\text{按十进制 } 10^6\text{ B 计})$$
- **查询二（单通道 `#19` 全程 $600\text{ s}$，$18,000,000 \times 1$ 个 `int16`）**：
  $$B_{\text{useful, Q2}} = 18,000,000 \times 1 \times 2\text{ B} = 36,000,000\text{ B} = \mathbf{36.00\text{ MB}}$$

接下来逐一核算三种分块策略的实际下载量与读放大倍数（Read Amplification, $\text{RA} = B_{\text{downloaded}} / B_{\text{useful}}$）：

| 分块策略 | 单块尺寸 (10⁶ B) | **查询一：全通道 $5\text{ s}$**<br>命中块数 / 下载量 / **读放大 RA** | **查询二：单通道 $600\text{ s}$**<br>命中块数 / 下载量 / **读放大 RA** | 综合工程评判 |
| :--- | :---: | :---: | :---: | :--- |
| **策略 A `[3000, 384]`**<br>*(纯时间条带)* | $2.304\text{ MB}$ | 命中 $50$ 块 / **$115.20\text{ MB}$** / **$\text{RA} = 1.0\times$** | 被迫拉取全部 $6000$ 块！<br>**$13,824.0\text{ MB}$ ($13.8\text{ GB}$)** / **$\text{RA} = 384.0\times$（灾难！）** | 查单通道等于把整场实验全库下载了一遍！ |
| **策略 B `[18000000, 1]`**<br>*(纯单通道长条)* | $36.00\text{ MB}$ | 被迫拉取全部 $384$ 个通道整段！<br>**$13,824.0\text{ MB}$ ($13.8\text{ GB}$)** / **$\text{RA} = 120.0\times$（灾难！）** | 命中 $1$ 块 / **$36.00\text{ MB}$** / **$\text{RA} = 1.0\times$** | 想看前 5 秒波形却被迫下载全部 10 分钟 13.8 GB！ |
| **策略 C `[30000, 32]`**<br>*(二维均衡瓦片)* | $1.92\text{ MB}$ | 时间跨 $5$ 块 $\times$ 通道跨 $12$ 块 $= 60$ 块<br>**$115.20\text{ MB}$** / **$\text{RA} = 1.0\times$** | 时间跨 $600$ 块 $\times$ 通道仅命中第 $0$ 组 $1$ 块 $= 600$ 块<br>**$1,152.0\text{ MB}$** / **$\text{RA} = 32.0\times$（带 3x 无损压缩后仅 ~380 MB）** | **帕累托最优折衷**！按时间窗流式回放零浪费，单通道质检流量比策略 A 暴降 $12$ 倍！ |

---

### Q2.3 解析：跨晶振多模态同步写入 NWB 的时钟漂移补偿
1. **晶振相对频偏（ppm）与 1 小时累积错位计算**：
   - 相机自认为经过了 $T_{\text{cam}} = \frac{360,000\text{ frames}}{100.0\text{ Hz}} = 3600.0000\text{ s}$；
   - 在神经采集器主时钟基准下，真实流逝时间为 $\Delta t_{\text{neuro}} = 3600.1800 - 0.0000 = 3600.1800\text{ s}$（即相机晶振偏慢，每帧真实间隔为 $10.0005\text{ ms}$ 而非 $10.0000\text{ ms}$）。
   - 相对频偏：
     $$\epsilon = \frac{3600.0000 - 3600.1800}{3600.1800} \approx -5.0 \times 10^{-5} = \mathbf{-50.0\text{ ppm}} \quad (\text{普通消费级石英晶振典型频偏正是 } \pm 30\text{–}50\text{ ppm}!)$$
   - **第 1 小时末尾累积错位高达**：
     $$\Delta T_{\text{drift}} = 3600.1800 - 3600.0000 = \mathbf{0.1800\text{ s} = 180.0\text{ ms}}!!$$
   - **对运动解码器的毁灭性后果**：初级运动皮层（M1）神经元放电领先于真实手部运动学速度的生理传导延迟（Cortico-Kinematic Lag）总共才 **$80\text{–}120\text{ ms}$**！$180\text{ ms}$ 的虚假时钟漂移甚至会让实验后半段的“手部运动变化”在时间轴上**倒果为因地跑到“运动皮层放电”之前**，使卡尔曼滤波观测矩阵 $H$ 或循环神经网络回归权重在跨时段训练时彻底抵消崩溃！
2. **写入 NWB `SpatialSeries.timestamps` 的精确线性对齐公式**：
   不能使用固定标称 `rate = 100.0`，而应显式写入对齐到神经主时钟的 `timestamps` 数组（或写入精确校准后的 `rate = 360000 / 3600.1800 = 99.99500025 Hz`）：
   $$t_{\text{aligned}}[k] = t_{\text{neuro, start}} + k \cdot \frac{t_{\text{neuro, end}} - t_{\text{neuro, start}}}{N_{\text{frames}}} = 0.0 + k \cdot \frac{3600.1800}{360,000} = \mathbf{0.0100005 \cdot k}\;\;(\text{秒}), \quad k = 0, 1, \dots, 360000$$

---

## Day 3 参考答案：IEC 60601-1 医用电气安全与植入体热极限

### Q3.1 解析：IEC 60601-1 Type CF 隔离屏障寄生电容预算设计
1. **医疗级方案总电容与单一故障漏电流计算**：
   - 并联跨接电容直接相加：
     $$C_{\text{total}} = 4 \times C_{\text{pwr}} + 2 \times C_{\text{spi}} + C_{\text{pcb}} = 4 \times 12 + 2 \times 6 + 8 = 48 + 12 + 8 = \mathbf{68\text{ pF}}$$
   - 在 $V_{\text{test}} = 264\text{ V}_{\text{rms}}, f = 60\text{ Hz}$ 应用部分加市电单一故障测试下，交流漏电流为：
     $$I_{\text{SFC}} = 2\pi f C_{\text{total}} V_{\text{test}} = 2\pi \times 60\text{ Hz} \times (68 \times 10^{-12}\text{ F}) \times 264\text{ V} \approx \mathbf{6.768 \times 10^{-6}\text{ A} = 6.77\,\mu\text{A}}$$
   - **合规判定**：远低于 IEC 60601-1 Type CF 单一故障上限 **$50.0\,\mu\text{A}$**！安全裕量高达 $\frac{50.0 - 6.77}{50.0} = \mathbf{86.46\%}$，完全合格！
2. **违规替换为廉价工业级 DC-DC 后的灾难后果**：
   - 新总跨接电容暴涨为：
     $$C_{\text{bad}} = 4 \times 470\text{ pF} + 12\text{ pF} + 8\text{ pF} = \mathbf{1,900\text{ pF} = 1.90\text{ nF}}$$
   - 新漏电流飙升至：
     $$I_{\text{SFC, bad}} = 2\pi \times 60 \times (1.90 \times 10^{-9}) \times 264 \approx \mathbf{189.1\,\mu\text{A}} \gg 50\,\mu\text{A}!!$$
   - **结果**：超出 Type CF 法定红线近 **4 倍**，在国家级医疗器械检验所安规摸底测试中**当场一票否决不合格**，且在手术室电刀或除颤共存环境下极易危及开颅患者生命！

---

### Q3.2 解析：右腿驱动（DRL）单一故障直流限流保护与带宽权衡
1. **最小串联保护电阻 $R_{\text{prot}}$ 计算**：
   - 单一故障最大直流压差 $\Delta V_{\max} = 5.0\text{ V} - 0.0\text{ V} = 5.0\text{ V}$；
   - 按预留 $20\%$ 安全裕量的设计目标 $I_{\text{DC, max}} \le 40\,\mu\text{A}$ 计算：
     $$R_{\text{prot}} \ge \frac{5.0\text{ V}}{40 \times 10^{-6}\text{ A}} = \mathbf{125\text{ k}\Omega}$$
     （工程选型可选用标准 E24/E96 高可靠精密电阻 **$130\text{ k}\Omega$ 或 $150\text{ k}\Omega$**，此时即使无接触阻抗最坏短路直流电流仅为 $33.3\text{–}38.5\,\mu\text{A} < 50\,\mu\text{A}$。）
2. **误选 $R_{\text{prot}} = 10\text{ M}\Omega$ 引发的环路失效机理**：
   - 与屏蔽线寄生电容 $C_{\text{cable}} = 150\text{ pF}$ 形成的一阶 RC 低通极点频率为：
     $$f_p = \frac{1}{2\pi R_{\text{prot}} C_{\text{cable}}} = \frac{1}{2\pi \times 10\times 10^6\,\Omega \times 150\times 10^{-12}\text{ F}} \approx \mathbf{106.1\text{ Hz}}$$
   - **危害解析**：在 $f = 50\text{ Hz}$（甚至二次谐波 $100\text{ Hz}$、三次谐波 $150\text{ Hz}$）处，该 RC 环节不仅大幅衰减输出幅度，更致命的是引入了高达 $-\arctan(50 / 106.1) \approx -25.2^\circ$（在 $150\text{ Hz}$ 处达 $-54.7^\circ$）的**额外滞后相移（Phase Lag）**！叠加在原本就是反相积分器（自带 $-90^\circ$ 相移）的 DRL 负反馈环路中，会严重侵蚀环路**相位裕度（Phase Margin）**，使 $50/150\text{ Hz}$ 共模抑制能力大幅退化，甚至在高频处满足巴克豪森判据引发整机毫伏级自激振荡！

---

### Q3.3 解析：全植入无线 BCI 热流密度与无线充电温控预算（ISO 14708-3）
1. **圆柱几何外表面积与日常工作最大功耗**：
   - 半径 $r = \frac{D}{2} = 1.20\text{ cm}$，高度 $h = 0.70\text{ cm}$；
   - 总表面积（上下两底圆面 $+$ 侧面圆柱面）：
     $$A_{\text{total}} = 2\pi r^2 + 2\pi r h = 2\pi (1.20)^2 + 2\pi (1.20)(0.70) \approx 9.0478 + 5.2779 = \mathbf{14.33\text{ cm}^2}$$
   - 在日常工作热流密度红线 $\Phi_{\max} = 20\text{ mW/cm}^2$ 下，整机持续工作功耗上限为：
     $$P_{\text{work, max}} = \Phi_{\max} \cdot A_{\text{total}} = 20\text{ mW/cm}^2 \times 14.33\text{ cm}^2 \approx \mathbf{286.5\text{ mW}}$$
2. **无线充电期间最大允许净充电功率 $P_{\text{bat, charge}}$**：
   - 充电期间植入体允许的总热耗散天花板为：
     $$P_{\text{heat, limit}} = 35\text{ mW/cm}^2 \times 14.33\text{ cm}^2 \approx \mathbf{501.5\text{ mW}}$$
   - 扣除同时运行的神经采集解码系统发热 $P_{\text{work}} = 120\text{ mW}$，留给无线接收线圈与充电管理芯片的**最大允许转换损耗废热**为：
     $$P_{\text{wpt, loss}} \le 501.5 - 120.0 = \mathbf{381.5\text{ mW}}$$
   - 已知接收与充电综合效率 $\eta = \frac{P_{\text{bat, charge}}}{P_{\text{rx, in}}} = 0.75$，故废热与净充入电池功率的关系为：
     $$P_{\text{wpt, loss}} = P_{\text{rx, in}} - P_{\text{bat, charge}} = P_{\text{bat, charge}}\left(\frac{1 - \eta}{\eta}\right) = \frac{0.25}{0.75} P_{\text{bat, charge}} = \frac{1}{3} P_{\text{bat, charge}}$$
   - 解得锂电池端最大允许净充电功率：
     $$P_{\text{bat, charge}} \le 3 \times 381.5\text{ mW} \approx \mathbf{1,144.5\text{ mW}} \approx \mathbf{1.14\text{ W}}$$
     （在实际工程中，考虑到接收线圈局部涡流热点分布不均匀，固件热敏电阻闭环通常将无线净充电功率限制在 $300\text{–}500\text{ mW}$ 以确保局部峰值温度绝不触碰 $39.0^\circ\text{C}$！）

---

## Day 4 参考答案：Shannon 电刺激安全准则、微电极边界与依从电压设计

### Q4.1 解析：Shannon 方程周长线电荷密度等价证明与临床 ECoG 刺激校核
1. **数学等价性严格证明**：
   由 $\log_{10}(D) + \log_{10}(Q) \le k$，合并对数并取指数得：
   $$D \cdot Q \le 10^k$$
   将圆盘面积 $A = \pi r^2$ 及 $D = \frac{Q}{\pi r^2}$ 代入：
   $$\frac{Q^2}{\pi r^2} \le 10^k \iff \frac{Q}{\sqrt{\pi}\, r} \le 10^{k/2}$$
   利用圆盘周长 $C_{\text{perim}} = 2\pi r \implies r = \frac{C_{\text{perim}}}{2\pi}$，代入上式整理即得**边缘线电荷密度（Linear Perimeter Charge Density）上限**：
   $$\frac{Q}{C_{\text{perim}}} = \frac{Q}{2\pi r} \le \frac{10^{k/2}}{2\sqrt{\pi}} \quad \left(\text{单位：}\mu\text{C/cm}\right)$$
   证毕！这从代数上完美揭示了 Shannon 斜率 $-1$ 定律的物理内核：**限制 $D \cdot Q \le 10^k$ 本质上就是限制圆盘电极外周绝缘交界线上单位周长的电荷集中度！**
2. **临床 $d = 2.3\text{ mm}$ ECoG 电极安全校核**：
   - 半径 $r = 1.15\text{ mm} = 0.115\text{ cm}$，几何面积 $A = \pi (0.115\text{ cm})^2 \approx \mathbf{0.04155\text{ cm}^2}$；
   - 每相注入电荷 $Q = I \cdot T_{\text{pw}} = 8.0\text{ mA} \times 300\,\mu\text{s} = \mathbf{2.40\,\mu\text{C/phase}}$；
   - 平均电荷密度 $D = \frac{2.40\,\mu\text{C}}{0.04155\text{ cm}^2} \approx \mathbf{57.76\,\mu\text{C/cm}^2\text{/phase}}$；
   - 计算 Shannon 指数 $k$：
     $$k = \log_{10}(D \cdot Q) = \log_{10}(57.76 \times 2.40) = \log_{10}(138.62) \approx \mathbf{2.142}$$
   - **安全结论：严重超限危险！** $k = 2.142$ 不仅远超临床保守安全红线（$k_{\text{safe}} = 1.75$），甚至已经越过了 McCreery 实测组织病理损伤线（$k_{\text{damage}} = 1.85$）！在 $d=2.3\text{ mm}$ 电极上若保持 $T_{\text{pw}} = 300\,\mu\text{s}$，欲守住 $k \le 1.75$（即 $Q \le \sqrt{10^{1.75} \times 0.04155} \approx 1.529\,\mu\text{C}$），刺激电流必须下调至 **$I \le 5.09\text{ mA}$**！

---

### Q4.2 解析：皮层内微电极（ICMS）外推陷阱定量剖析
1. **盲套宏电极 Shannon 准则（$k = 1.75$）的错误算账**：
   - 微电极面积换算：$A = 500\,\mu\text{m}^2 = 500 \times 10^{-8}\text{ cm}^2 = \mathbf{5.0 \times 10^{-6}\text{ cm}^2}$；
   - 盲目代入 $Q_{\text{wrong}} = \sqrt{10^{1.75} \cdot A} = \sqrt{56.234 \times 5.0 \times 10^{-6}} \approx 0.01677\,\mu\text{C} = \mathbf{16.77\text{ nC/phase}}$；
   - 对应的表面电荷密度高达：
     $$D_{\text{wrong}} = \frac{0.01677\,\mu\text{C}}{5.0 \times 10^{-6}\text{ cm}^2} \approx \mathbf{3,354\,\mu\text{C/cm}^2\text{/phase}}!!$$
   - **电化学后果**：是未改性光滑铂水窗极限（$100\,\mu\text{C/cm}^2$）的 **$33.5$ 倍**，甚至超出了高性能溅射氧化铱薄膜（$\text{CIC}_{\text{SIROF}} = 2,000\,\mu\text{C/cm}^2$）的 **$1.68$ 倍**，必然引发剧烈水电解产气与氧化铱涂层剥落崩解！
2. **执行现代微电极安全上限（$Q \le 4.0\text{ nC/phase}$）时的电荷密度核验**：
   - 当限制在 $Q_{\text{safe}} = 4.0\text{ nC} = 0.004\,\mu\text{C}$ 时：
     $$D_{\text{safe}} = \frac{0.004\,\mu\text{C}}{5.0 \times 10^{-6}\text{ cm}^2} = \mathbf{800\,\mu\text{C/cm}^2\text{/phase}}$$
   - **重大材料学启示**：
     - $800\,\mu\text{C/cm}^2 > \text{CIC}_{\text{Pt}}\;(100\,\mu\text{C/cm}^2)$ —— 说明**裸露光滑铂/金微电极根本无法安全胜任 $500\,\mu\text{m}^2$ 尺度的皮层内微刺激**！
     - $800\,\mu\text{C/cm}^2 < \text{CIC}_{\text{SIROF}}\;(2,000\,\mu\text{C/cm}^2)$ —— 稳稳落在活化氧化铱（$\text{IrO}_x$）或高比表面积 PEDOT:PSS 的可逆水窗安全裕量之内！这从定量计算上把第 1 周的材料改性与第 11 周的微刺激安全完美串联在了一起。

---

### Q4.3 解析：恒流神经刺激器高压电源轨依从电压（Compliance Voltage）计算
1. **脉冲末尾峰值负载电压与最低电源轨核算**：
   - 在恒流矩形脉冲 $I_c = 60\,\mu\text{A}$、脉宽 $T_c = 65\,\mu\text{s}$ 注入串联 $R_s$–$C_{\text{dl}}$ 模型期间：
     - 组织接入电阻上的瞬时欧姆压降：
       $$V_{\text{ohmic}} = I_c \cdot R_s = (60 \times 10^{-6}\text{ A}) \times (45 \times 10^3\,\Omega) = \mathbf{2.70\text{ V}}$$
     - 双电层电容线性充电累积的界面极化压降：
       $$V_{\text{cap}}(T_c) = \frac{I_c \cdot T_c}{C_{\text{dl}}} = \frac{3.90\text{ nC}}{4.0\text{ nF}} = \mathbf{0.975\text{ V}}$$
   - 脉冲结束瞬间负载总峰值压降：
     $$|V_{\text{load}}(T_c)| = V_{\text{ohmic}} + V_{\text{cap}}(T_c) = 2.70 + 0.975 = \mathbf{3.675\text{ V}}$$
   - 加上恒流源输出管维持高阻饱和状态所需的最小裕量 $V_{\text{headroom}} = 0.80\text{ V}$，负向刺激电源轨幅值至少需要：
     $$|V_{\text{SS, stim}}| \ge 3.675\text{ V} + 0.80\text{ V} = \mathbf{4.475\text{ V}} \quad (\text{若考虑慢性植入胶质包裹后 } R_s \text{ 升至 } 120\text{ k}\Omega\text{，则需 } 7.2 + 0.975 + 0.8 \approx \mathbf{9.0\text{ V}}!)$$
2. **为什么刺激芯片必须采用高压 BCD / HV-CMOS 工艺**：
   采集前端记录的是微伏级信号（$10\text{–}500\,\mu\text{V}$），采用 $1.2\text{ V}$ 或 $1.8\text{ V}$ 先进低压 CMOS 工艺能极大降低数字逻辑与运放功耗；但电刺激时要把几十微安电流强行推过数十至上百千欧的高阻微电极（$I \cdot R_s$ 动辄 $5\text{–}12\text{ V}$），若刺激级只用 $1.8\text{ V}$ 电源，最大只能推出 $\frac{1.8\text{ V}}{100\text{ k}\Omega} = 18\,\mu\text{A}$ 就彻底饱和削顶，不仅无法达到感知阈值，更会因为阴极与阳极阻抗不对称削顶导致**严重的双相电荷失衡**！因此双向 BCI 芯片必须采用高耐压晶体管工艺驱动刺激输出级。

---

## Day 5 参考答案：IEC 62304 软件合规、FMEA 与神经隐私保护

### Q5.1 解析：IEC 62304 软件安全分级与 SOUP 双域架构设计
1. **未隔离耦合架构下的安全定级困境**：
   - **组件 ①（训练历史日历与奖章 UI）**：若独立进程且崩溃不影响刺激，定为 **Class A**；
   - **组件 ③（STM32 高压电刺激固件，最高 $60\text{ mA}$）**：失控过流或直流电解可致严重灼伤、肌腱撕裂或心律异常，属于 **Class C**；
   - **组件 ②（平板 Linux/Android PyTorch 解码器）与组件 ④（BLE 协议栈）**：**若组件 ③ 无独立硬件/固件安全包络拦截而盲目执行组件 ② 发来的指令**，则组件 ② 一旦因内存踩踏或算子 Bug 发出一串满量程错误指令就会直接触发严重伤害——根据 IEC 62304 级联传染规则，**组件 ②（连同底层 PyTorch / Android NPU 驱动）将被迫连带判定为 Class C**！由于没人能为 Android + PyTorch 数千万行 SOUP 代码提供 Class C 单元级全分支覆盖验证，**该产品在法规审评阶段将陷入死胡同无法获批**！
2. **IEC 62304 架构隔离重设计方案**：
   - **物理与协议解耦边界**：将平板电脑（运行组件 ①、②、④）明确划定为非可信推理建议域（组件 ② 合法降级为 **Class B**），仅通过带 `CRC-16`、递增帧序号与时间戳的窄带 BLE 数据包向袖带独立微控制器发送无量纲归一化意图建议值 $\hat{u} \in [0.0, 1.0]$。
   - **组件 ③（独立 STM32 Class C 安全核）必须独立固化的 4 项以上确定性风险控制措施**：
     1. **物理电流与脉宽硬上限锁死**：医生通过受控密码配对校准每位患者的舒适最大电流 $I_{\text{patient\_max}}$（存入带 ECC 校验的片内 Flash），运行期无论收到何值均硬钳位在 $[0, I_{\text{patient\_max}}]$ 且绝对不超过安全包络；
     2. **最大斜率缓启动限制（Slew-Rate Limiter）**：限制相邻控制周期间电流增幅 $\left|\frac{dI}{dt}\right| \le \Delta I_{\max}$，防止解码器跳变引发肌肉猛烈抽搐拉伤；
     3. **BLE 丢包 Dead-Man 超时缓停**：若连续 $> 100\text{ ms}$ 未收到合法递增序号的 CRC 校验通过帧，立即按安全斜坡将刺激电流平滑归零；
     4. **双相电荷平衡监测 + 串联隔直电容 + 独立硬件窗口看门狗（WWDT）**。

---

### Q5.2 解析：IEC 62304 Class C 代码漏洞审计实战（3 大致命 Exploit 与防御性重写）

#### 【审计出的 4 处致命安全漏洞（写出任意 3 处即满分）】
1. **漏洞 1：IEEE-754 `NaN` 绕过全部大于号检查（最隐蔽杀手！）**
   - *攻击输入*：`amp_uA = float('nan'), pw_us = 200, last_pkt_ms = 10.0, now_ms = 20.0`
   - *崩溃/逃逸机理*：`nan > 100.0` 求值为 `False`！虽在 Python 中下一行 `int(float('nan'))` 会抛出未捕获的 `ValueError` 导致控制进程直接崩溃（未受控停机），而在 C 语言固件 `(int)amp_uA` 中将 `NaN` 强转为整型更是**未定义行为（Undefined Behavior，x86/ARM 常见转为负数 `-2147483648`！）**，负数 `< 4000` 直接返回 `True` 放行！
2. **漏洞 2：负数电流或负脉宽逃逸（缺少下界非负校验！）**
   - *攻击输入*：`amp_uA = -5000.0, pw_us = 200, last_pkt_ms = 10.0, now_ms = 20.0`
   - *逃逸机理*：`-5000.0 > 100.0` 为 `False`；`charge_pC = -1000000 > 4000` 也为 `False`！函数竟然返回 `True`，若下层驱动取绝对值写 DAC 或符号翻转，瞬间向大脑轰入 $5\text{ mA}$ 巨量电流！同理，若时钟回绕导致 `now_ms < last_pkt_ms`（负时间差），心跳检查同样失效！
3. **漏洞 3：强制截断 `int(amp_uA)` 丢失小数精度导致超限逃逸**
   - *攻击输入*：`amp_uA = 20.99, pw_us = 200, last_pkt_ms = 10.0, now_ms = 20.0`
   - *逃逸机理*：真实注入电荷为 $20.99 \times 200 = \mathbf{4,198\text{ pC} > 4,000\text{ pC}}$（超标近 $5\%$）！但代码愚蠢地先算了 `int(20.99) == 20`，得出 `20 * 200 = 4000`，误判通过！（若在 16-bit 嵌入式 C 中 `int16_t charge_pC = (int16_t)amp * pw` 还会发生**有符号 16 位整数上溢回绕变负数**逃逸！）

#### 【符合 IEC 62304 Class C 规范的白名单防御性重写代码】
```python
import math

def safe_check_stim_class_c(
    amp_uA: float, pw_us: float, last_pkt_ms: float, now_ms: float
) -> bool:
    """正逻辑白名单实现：任何类型异常、NaN/Inf、负数、时钟倒流或超限一律返回 False。"""
    # 1. 类型与 IEEE-754 有限实数严格校验
    for v in (amp_uA, pw_us, last_pkt_ms, now_ms):
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
            return False

    # 2. 双侧物理上下界闭区间白名单检查 (严禁单侧 > 判断!)
    if not (0.0 < amp_uA <= 100.0):
        return False
    if not (0.0 < pw_us <= 1000.0):
        return False

    # 3. 浮点全精度计算电荷并留零截断误差检查 (4000.0 pC == 4.0 nC)
    charge_pC = float(amp_uA) * float(pw_us)
    if not (0.0 < charge_pC <= 4000.0):
        return False

    # 4. 单调非负心跳窗口检查 (同时拦截超时 >50ms 与时间戳倒流 <0ms!)
    dt_ms = float(now_ms) - float(last_pkt_ms)
    if not (0.0 <= dt_ms <= 50.0):
        return False

    return True
```

---

### Q5.3 解析：神经隐私侧信道攻击熵减计算与端侧防御架构
1. **攻击前后信息熵与 ATM 三次破译概率对比**：
   - **攻击前（$10^4 = 10,000$ 个等概密码）**：
     $$H_{\text{prior}} = \log_2(10,000) = 4 \log_2(10) \approx \mathbf{13.29\text{ bits}}, \qquad P_{\text{1-try}} = \frac{1}{10,000} = 0.01\%$$
     ATM 连续 3 次不同尝试命中概率仅为 $P_{\text{3-tries, prior}} = \frac{3}{10,000} = \mathbf{0.03\%}$。
   - **遭受脑电 P300 侧信道攻击后（每位仅剩 2 个等概候选，总搜索空间骤降至 $2^4 = 16$ 个密码！）**：
     $$H_{\text{post}} = \log_2(2^4) = \mathbf{4.00\text{ bits}} \quad (\text{泄露了整整 } 9.29\text{ bits / } 69.9\% \text{ 的私密熵!})$$
     此时攻击者在 ATM 机前仅凭 **3 次尝试机会直接试开银行卡的成功概率暴涨至**：
     $$P_{\text{3-tries, post}} = \frac{3}{16} = \mathbf{18.75\%} \quad (\text{风险飙升了 } \mathbf{625\text{ 倍}}!!)$$
2. **三层端侧神经隐私防火墙设计**：
   - **① 硬件导联物理最小化**：仅保留后枕部初级视觉皮层上方的 `O1, Oz, O2` 局部双极导联，物理移除产生认知识别 P300 最强的顶叶中线 `Pz, CPz` 与前额导联；
   - **② 端侧窄带锁相特征提取并即刻销毁时域波形**：在头环 MCU 内部直接做 $12.0\text{ Hz}$ 与 $15.0\text{ Hz}$（及其谐波）的窄带正交锁相相关（CCA / Goertzel 单频点 DFT），彻底滤除承载 P300 潜伏期波形的 **$0.5\text{–}8\text{ Hz}$ 时域相位锁定低频宽带流**，且原始 ADC 采样缓冲在芯片 RAM 内用完即覆写清零；
   - **③ 操作系统级神经 API 权限沙箱**：第三方电子书 App 无法申请 `RAW_EEG_STREAM` 权限，系统蓝牙服务仅向应用层暴露离散事件枚举 `PageTurnIntent.NEXT` / `PageTurnIntent.PREV`，从根源上切断恶意软件关联屏幕闪烁时间戳与脑电波幅的侧信道链路！

---

## Day 6 参考答案：经典文献深度批判与跨标准协同

### Q6.1 解析：为什么 EEG 预处理管线无法像结构 MRI 那样一刀切自动化？
对比 **ERP（P300 拼写器）** 与 **运动想象 ERD/ERS（CSP / 黎曼几何）** 在三大核心步骤上的尖锐参数冲突：
1. **高通滤波器截止频率**：
   - *ERP 管线*：P300 是持续数百毫秒的慢单相正偏转慢波，主能量集中在 $0.5\text{–}4\text{ Hz}$。必须使用极低截止频率（**$\le 0.1\text{ Hz}$**）；一旦错误套用 $1.0\text{ Hz}$ 高通滤波，滤波器微分效应会把单峰 P300 扭曲成虚假的“负-正-负”多相伪峰并严重削弱波幅！
   - *运动想象 CSP/黎曼管线*：只关心 $\mu$（$8\text{–}13\text{ Hz}$）与 $\beta$（$13\text{–}30\text{ Hz}$）频段功率协方差，必须使用 **`1.0 Hz` 甚至 `8.0 Hz` 带通滤波**彻底干净地斩断呼吸出汗慢漂移与眼电低频泄漏！
2. **空间重参考策略**：
   - *ERP 管线*：P300 在顶枕中线分布极为宽泛，常采用**双侧乳突/耳垂平均参考（Linked Mastoids）**以最大化头顶正波绝对幅值；若对稀疏电极帽盲目做局部拉普拉斯变换反而可能抵消宽泛偶极子信号。
   - *运动想象管线*：聚焦局部中央沟手区/足区源，强烈偏好 **CAR（高密度时）或表面拉普拉斯 CSD** 以剥离全脑背景节律提升空间信噪比。
3. **试次分段基线校正（Pre-stimulus Baseline Subtraction）**：
   - *ERP 管线*：必须逐试次减去刺激前 $[-200, 0]\text{ ms}$ 的时域电压均值以消除直流偏移；
   - *黎曼协方差/频谱管线*：带通后时域均值已天然为零，关心的是相对静息基线段的频带方差对数比值（$\log(\text{Var}_{\text{task}} / \text{Var}_{\text{rest}})$），完全是乘法/对数域归一化而非时域减法！
- **战略启示**：如果原作者只共享“按自己课题特定参数重度滤波裁剪后的派生数据”，另一流派的研究者拿到手时关键频段早已被不可逆销毁！因此 Pernet et al. (2019) 优先确立**未损毁原始采集数据（Raw Data）+ 详尽硬件伴随元数据**的标准，保住了科学数据二次重用的最大信息熵。

---

### Q6.2 解析：人类双向侵入式临床试验的 BIDS + NWB 混合仓库架构
结合临床神经影像标准（MRI/CT 最适配 NIfTI + BIDS）与千通道微电极+微刺激高速流（最适配 NWB + DANDI），最佳混合目录规范（Dandiset-BIDS Hybrid）如下：
```text
clinical_bidirectional_bci_trial/
├── dataset_description.json              # BIDS 顶层描述与伦理批件号
├── participants.tsv                      # 5 名受试者临床脊髓损伤分级 (ASIA) 基线
└── sub-01/
    ├── ses-preop/
    │   ├── anat/
    │   │   └── sub-01_ses-preop_T1w.nii.gz            # 术前高分辨结构 MRI (NIfTI)
    │   └── func/
    │       └── sub-01_ses-preop_task-hand_bold.nii.gz # 术前手区/感觉区定位 fMRI
    ├── ses-postopct/
    │   └── ct/
    │       ├── sub-01_ses-postopct_ct.nii.gz          # 术后微电极阵列定位 CT
    │       ├── sub-01_ses-postopct_space-T1w_electrodes.tsv   # 配准后的 1024 触点 3D 坐标
    │       └── sub-01_ses-postopct_space-T1w_coordsystem.json
    └── ses-week24run01/
        └── ecephys/
            ├── sub-01_ses-week24run01_task-graspfeedback_ecephys.nwb  # 【内层核心 NWB 容器!】
            └── sub-01_ses-week24run01_task-graspfeedback_ecephys.json # 轻量外层索引摘要供快速检索
```
- **跨模态精确关联方式**：外层保持 BIDS 的 `sub-XX/ses-YY/` 清晰层级供医院影像科与药监核查员直接浏览术前 MRI 与术后 CT；而在每次电生理闭环实验子目录中，单个 `.nwb` 文件内聚存储 `electrodes` 表（精确导入自 `space-T1w_electrodes.tsv` 的毫米坐标与面积）、$30\text{ kHz}$ `ElectricalSeries`、`units`（`VectorData+VectorIndex` 在线脉冲流）、`stimulus/S1_ICMS`（每次双相微刺激的电流、脉宽与电荷平衡审计值）以及对齐到同一主时钟的语音 `AudioSeries`，兼顾宏观临床标准与微观极速随机访问！

---

### Q6.3 解析：多通道同相并发微刺激的空间电场叠加危险与时分交错调度
1. **准静态容积导体线性叠加危险机理**：
   脑组织在千赫兹电刺激频段完全满足线性准静态麦克斯韦方程 $\nabla \cdot (\sigma \nabla \Phi) = -\sum_{m=1}^M I_m \delta(\mathbf{r} - \mathbf{r}_m)$。当间距仅 $d_{\text{pitch}} = 100\,\mu\text{m}$ 的 $3 \times 3 = 9$ 颗微电极在**同一微秒同相注入 $-3.5\text{ nC}$**（设脉宽 $200\,\mu\text{s}$，每路 $-17.5\,\mu\text{A}$）时：
   - 对于阵列中心及距离阵列 $150\text{–}300\,\mu\text{m}$ 的皮层神经元，9 个点电流源产生的电势场与电流密度矢量同相线性叠加，等效总注入电荷高达 **$9 \times 3.5\text{ nC} = \mathbf{31.5\text{ nC/phase}}$**（总瞬时电流 $-157.5\,\mu\text{A}$）！
   - 不仅空间合成电场强度暴增数倍引发大范围神经元同步强直去极化与兴奋毒性坏死，而且中心电极周围电位被邻近同极性电极显著抬高（互阻耦合 Mutual Transimpedance $Z_{ij}$），极易迫使刺激器输出级撞上依从电压天花板引发双相电荷失衡！
2. **微秒级时分复用交错调度（Time-Division Interleaving）解法**：
   - 一发双相微刺激脉冲（如 $150\,\mu\text{s}$ 阴极 $+ 50\,\mu\text{s}$ 间隙 $+ 150\,\mu\text{s}$ 阳极）总历时仅 **$T_{\text{wave}} = 350\,\mu\text{s} = 0.35\text{ ms}$**；
   - 若刺激重复频率为 $100\text{ Hz}$，相邻脉冲周期长达 **$T_{\text{period}} = 10.0\text{ ms} = 10,000\,\mu\text{s}$**！
   - 固件刺激调度器只需将这 9 个通道编排进同一 $10\text{ ms}$ 周期内互不重叠的连续时隙（Slot $0$: `[0, 350) us`, Slot $1$: `[400, 750) us`, ..., Slot $8$: `[3200, 3550) us`）：在**任意物理瞬时时刻最多只有 1 颗微电极导通**，瞬时空间电场严格等同于安全的单通道 $3.5\text{ nC}$ 点源；而在人类躯体感觉皮层的宏观时间整合窗（$\sim 10\text{–}20\text{ ms}$）看来，这 9 颗电极依然产生了连贯自然的多点融合触觉！

---

## Day 7 参考答案：生产级代码实现与全系统安全综合实战

### Q7.1 解析：`NWBTrialAlignedSpikes` 二级锯齿数组完整测试代码
以下纯 Python + `numpy` 实现严格遵循 Q2.1 公式，可直接拷贝进 Python 3.9+ 环境零报错运行：

```python
from typing import List
import numpy as np

class NWBTrialAlignedSpikes:
    """NWB/HDMF 二级锯齿数组 (data + index1 + index2) 压缩存储与 O(1) 随机切片器"""

    def __init__(self, nested_spikes: List[List[np.ndarray]]) -> None:
        self.n_units: int = len(nested_spikes)
        trial_counts = np.array([len(u_trials) for u_trials in nested_spikes], dtype=np.uint64)
        self.index2: np.ndarray = np.cumsum(trial_counts, dtype=np.uint64)

        flat_trials: List[np.ndarray] = [
            np.asarray(arr, dtype=np.float64)
            for u_trials in nested_spikes
            for arr in u_trials
        ]
        spike_counts = np.array([len(arr) for arr in flat_trials], dtype=np.uint64)
        self.index1: np.ndarray = np.cumsum(spike_counts, dtype=np.uint64)

        if len(flat_trials) > 0 and self.index1[-1] > 0:
            self.data: np.ndarray = np.concatenate(flat_trials).astype(np.float64)
        else:
            self.data = np.empty(0, dtype=np.float64)

    def get_trial_spikes(self, u: int, k: int) -> np.ndarray:
        if not (0 <= u < self.n_units):
            raise IndexError(f"Unit index {u} out of bounds [0, {self.n_units})")
        t_start = 0 if u == 0 else int(self.index2[u - 1])
        t_end = int(self.index2[u])
        n_trials_u = t_end - t_start
        if not (0 <= k < n_trials_u):
            raise IndexError(f"Trial index {k} out of bounds [0, {n_trials_u}) for unit {u}")

        p = t_start + k  # Global row index inside index1
        s_start = 0 if p == 0 else int(self.index1[p - 1])
        s_end = int(self.index1[p])
        return self.data[s_start:s_end]

# 自测验证（涵盖正常试次、空脉冲试次、零试次神经元边界！）
if __name__ == "__main__":
    sample = [
        [np.array([0.11, 0.25]), np.array([], dtype=np.float64), np.array([0.88])],  # Unit 0: 3 trials (middle empty)
        [],                                                                          # Unit 1: 0 trials!
        [np.array([0.05, 0.19, 0.42, 0.91])],                                        # Unit 2: 1 trial
    ]
    store = NWBTrialAlignedSpikes(sample)
    assert np.array_equal(store.get_trial_spikes(0, 0), np.array([0.11, 0.25]))
    assert len(store.get_trial_spikes(0, 1)) == 0
    assert np.array_equal(store.get_trial_spikes(0, 2), np.array([0.88]))
    assert np.array_equal(store.get_trial_spikes(2, 0), np.array([0.05, 0.19, 0.42, 0.91]))
    print("NWBTrialAlignedSpikes 2-level ragged array verification: 100% PASS!")
```

---

### Q7.2 解析：串联隔直电容（DC-Blocking Capacitor）被动防线的稳态偏置推导
1. **一阶微分方程与稳态偏置电压 $V_{\text{block}}(\infty)$ 推导**：
   - 每秒发射 $f_{\text{stim}} = 200$ 发脉冲，每发脉冲向串联回路净推入 $\Delta Q = +0.20\text{ nC}$ 电荷，等效于一个平均注入直流电流源：
     $$I_{\text{mismatch}} = f_{\text{stim}} \cdot \Delta Q = 200\text{ Hz} \times 0.20 \times 10^{-9}\text{ C} = \mathbf{40.0\text{ nA}}$$
   - 当隔直电容 $C_{\text{block}} = 100\text{ nF}$ 上逐渐积累起反向偏置电压 $V_{\text{block}}(t)$ 时，在漫长的脉冲间歇期（占空比 $>92\%$），该电容通过电极-组织法拉第并联电阻 $R_{\text{faradaic}} = 10\text{ M}\Omega$ 缓慢反向放电（电流 $I_{\text{leak}}(t) = \frac{V_{\text{block}}(t)}{R_{\text{faradaic}}}$）。根据电荷守恒得周期平均微分方程：
     $$C_{\text{block}} \frac{dV_{\text{block}}(t)}{dt} = I_{\text{mismatch}} - \frac{V_{\text{block}}(t)}{R_{\text{faradaic}}}$$
   - 令稳态导数 $\frac{dV_{\text{block}}}{dt} = 0$，解得稳态偏置电压（时间常数 $\tau = R_{\text{faradaic}} C_{\text{block}} = 10^7 \times 10^{-7} = \mathbf{1.0\text{ s}}$）：
     $$V_{\text{block}}(\infty) = I_{\text{mismatch}} \cdot R_{\text{faradaic}} = (40.0 \times 10^{-9}\text{ A}) \times (10 \times 10^6\,\Omega) = \mathbf{+0.40\text{ V}} \quad (400\text{ mV}!)$$
2. **被动隔直的物理自平衡机理与为何仍需主动泄放开关**：
   - **被动自平衡优点**：进入稳态后，每发脉冲多打进去的 $+0.20\text{ nC}$ 恰好等于两次脉冲之间 $5\text{ ms}$ 内由隔直电容反向推回来的漏电流积分（$40\text{ nA} \times 5\text{ ms} = 0.20\text{ nC}$），严格保证了**一个完整周期内的净直流为零（$\langle I(t) \rangle_T \equiv 0$）**！
   - **致命隐患（为什么不能省略主动短接泄放开关与电荷积分联锁！）**：为了在 $10\text{ M}\Omega$ 高阻界面上挤出这 $40\text{ nA}$ 反向恢复电流（如果高耐腐蚀电极静息 $R_{\text{faradaic}} = 50\text{ M}\Omega$，稳态偏移更是高达 **$+2.0\text{ V}$**！），**电极表面的静息起始工作电位（Pre-pulse Baseline Potential）被迫整体向阳极方向平移了 $+0.40\text{ V} \sim +2.0\text{ V}$**！当下一发阳极恢复脉冲叠加在这个已经被垫高了 $+0.40\text{ V}$ 甚至更高的基座上时，瞬时峰值电位极易一头撞穿 $+0.8\text{ V}$ 氧化水窗，引发氧气析出与金属铂腐蚀溶解！因此，**串联隔直电容（硬件单一故障终极兜底）+ 脉冲间主动低阻短接泄放开关（强制将基座电位拉回 $0\text{ V}$）+ 软件净电荷积分联锁（监测电流镜硬件劣化）**三者缺一不可！

---

### Q7.3 解析：脑控电动轮椅（IEC 62304 Class C + IEC 60601-1）端到端失效安全状态机设计

#### 1. 顶层架构与安全隔离定界
- **头环采集端**：干电极前端符合 **IEC 60601-1 Type BF** 内部电池供电设备要求（充电口设计物理机械/电子互斥联锁：**插入 USB 充电线时硬件强制切断干电极导联与蓝牙发射使能**，从物理上 100% 杜绝用户边插市电充电边戴头环开轮椅的触电隐患！）。
- **双域软件隔离（IEC 62304）**：平板电脑（BLE 接收 + 深度学习运动想象/眨眼混合解码器）定为 **Class B 意图提议域**；轮椅底盘独立双核微控制器（连接电机驱动器、编码器、一圈超声波/ToF 避障雷达与物理急停蘑菇头按钮）定为 **Class C 确定性安全控制核**。

#### 2. ISO 14971 核心危险源与防护映射表
| 危险场景编号 | 失效触发源（Hazard / Cause） | 潜在严重伤害（Harm） | Class C 底盘控制器独立执行的确定性防护动作 |
| :--- | :--- | :--- | :--- |
| **HZ-01 无线断连** | 蓝牙受干扰丢包或平板死机黑屏 | 轮椅维持原速冲下楼梯或撞车 | **50 ms 窗口心跳 Dead-Man Switch**：超时未收合法新帧立即切入受控斜坡电磁减速驻车 |
| **HZ-02 电极脱落/咬牙伪迹** | 头环滑落或剧烈颠簸诱发毫伏级伪迹，解码器误输出满速前进 | 非预期加速撞击 | **信号质量门控（SQI Gate）+ 最大加速度钳位**：头环端硬件 Lead-Off 位或高频肌电能量超标时置位无效标志；底盘限制最高室内线速度 $\le 0.8\text{ m/s}$、角速度 $\le 30^\circ\text{/s}$ |
| **HZ-03 视觉盲区碰撞** | 患者解码延迟来不及刹车撞向墙角/行人/楼梯下沿 | 翻车跌落重伤 | **独立底层 ToF / 超声波电子防撞气囊 + 悬崖红外传感器**：与脑电指令求逻辑与（Veto），距障碍物 $< 0.8\text{ m}$ 强制线性限速，$< 0.35\text{ m}$ 或探测到台阶悬空立即锁死抱闸！ |
| **HZ-04 意图锁死无法停止** | 运动想象分类器假阳性粘连 | 患者想停却停不下来 | **多模态高置信度急停通道 + 硬件冗余 E-Stop**：轻咬牙/连续重眨眼双脉冲零延迟软急停 + 护工遥控器/头枕微动机械急停开关直接硬件切断电机 H 桥栅极驱动电源 |

#### 3. 底盘 Class C 有限状态机（FSM）核心状态转移图
```mermaid
stateDiagram-v2
    [*] --> SAFE_PARKED: 上电自检通过 (电磁抱闸闭合锁死)
    SAFE_PARKED --> READY_STANDBY: 头环阻抗/SQI合格 + 蓝牙心跳稳定 + 无障碍物 + 显式解锁指令
    READY_STANDBY --> SAFE_PARKED: 锁定指令 / 头环摘下
    READY_STANDBY --> ACTIVE_CRUISE: 收到合法有界运动指令 (isfinite & CRC通过)
    ACTIVE_CRUISE --> READY_STANDBY: 零速指令且车速归零
    ACTIVE_CRUISE --> CONTROLLED_BRAKE: 蓝牙丢包 >50ms / 电极脱落SQI告警 / 近距障碍物 <0.35m
    CONTROLLED_BRAKE --> SAFE_PARKED: 斜坡平稳减速至 v=0 后吸合电磁抱闸 (须人工显式确认方可重解锁!)
    ACTIVE_CRUISE --> HARD_ESTOP_LATCH: 机械急停开关触发 / 悬崖跌落告警 / 电机过流或看门狗故障
    READY_STANDBY --> HARD_ESTOP_LATCH: 硬件自检故障 / 机械急停触发
    HARD_ESTOP_LATCH --> SAFE_PARKED: 故障彻底排除且执行硬件物理复位
```
（*面试得分点睛*：特别注意从 `CONTROLLED_BRAKE` 停稳进入 `SAFE_PARKED` 后，**绝不允许在蓝牙信号一恢复的瞬间自动跳回 `ACTIVE_CRUISE` 继续往前冲**！必须要求用户重新发出显式平稳解锁确认序列，防止网络闪断恢复造成二次惊吓窜车！）
