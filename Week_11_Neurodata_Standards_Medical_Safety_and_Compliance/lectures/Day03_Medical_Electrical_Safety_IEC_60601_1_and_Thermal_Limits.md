# 第 11 周 · Day 3 讲义：医用电气安全（IEC 60601-1 漏电流与隔离屏障）及有源植入体组织热安全极限（ISO 14708-3）

> **预计学习时间**：2.0–2.5 小时  
> **前置基础**：第 1 周 Day 5（TI ADS1299 / Intan 前端、右腿驱动 DRL、寄生电容容抗 $Z_C = \frac{1}{j2\pi f C}$）、模拟与电源电子学（开关电源 Y 电容 EMI 滤波、隔离变压器、光耦/容耦数字隔离）、传热学基础（傅里叶导热定律）  
> **核心法规与学术参考**：IEC 60601-1:2005+AMD1:2012+AMD2:2020（中国等同采用强制国标 **GB 9706.1-2020**《医用电气设备 第 1 部分：基本安全和基本性能的通用要求》）；ISO 14708-3:2017 *Implants for surgery — Active implantable medical devices — Part 3: Implantable neurostimulators*；Wolf, P. D. (2008), *Thermal considerations for the design of an implanted cortical brain–machine interface (BMI)*, NCBI Bookshelf; Pennes, H. H. (1948), *J. Appl. Physiol.*

---

## 一、血的教训：为什么实验室 DIY 采集板直插插着充电器的笔记本电脑是严重临床事故隐患？

许多刚从纯软件或消费电子转入脑机接口的工程师，在搭建第一套原型机时常做出如下“看似完全正常”的连线操作：
1. 买一块开源或自研的 TI ADS1299 / Intan RHD 评估板，未设计电源与数字隔离电路；
2. 将评估板直接通过普通金属屏蔽 USB 线插在一台笔记本电脑上；
3. **笔记本电脑同时插着原装两孔（无大地插脚 Class II）220 V 市电开关电源适配器充电**；
4. 把连接到评估板输入端与参考/偏置端的湿电极贴在受试者去角质后的头皮上——甚至在动物房或神经外科术中直接连到暴露的硬脑膜 ECoG 电极上！

作为未来的医疗级 BCI 工程师，请把下面这笔**交流等效电路账**刻进骨子里——**上述连线在医疗器械安规检测中属于一票否决的重大触电隐患**：

### 开关电源 Y 电容（EMI Filter Y-Capacitor）漏电流定量推导
翻开任何一款两孔无接地笔记本充电器的原理图：为了抑制高频开关管产生的共模电磁干扰（EMI）使其通过 FCC/CE 辐射认证，电源工程师都会在**初级高压侧（$220\text{ V}_{\text{rms}}, 50\text{ Hz}$ 市电）与次级低压侧（USB `GND`）之间跨接一颗安规 Y 电容 $C_Y$**（典型容值 $1.0\text{ nF} \sim 2.2\text{ nF}$）。

```text
220 V AC 市电火线 (L) ──[ 整流桥/高频变压器 ]──┬──[ C_Y ≈ 2.2 nF 跨接安规电容 ]──► 笔记本 USB GND ──► 无隔离采集板 GND
                                              │                                                           │
220 V AC 市电零线 (N) ────────────────────────┘                                                   [ 电极低阻接触 ]
         ▲                                                                                                ▼
         └────────────────────────── 大地回路 (地板分布电容 / 手术床接地金属护栏) ◄─────────────── 受试者头皮 / 大脑组织
```

当受试者手扶接地的金属病床护栏或赤脚踩地形成回路时，即使充电器**完好无损（正常状态 Normal Condition, NC）**，在 $f = 50\text{ Hz}$ 下，Y 电容对工频交流电呈现容抗：
$$|Z_Y| = \frac{1}{2\pi f C_Y} = \frac{1}{2\pi \times 50\text{ Hz} \times 2.2 \times 10^{-9}\text{ F}} \approx \mathbf{1.447\text{ M}\Omega}$$
根据初级分压拓扑（对称桥式约承受一半市电电压 $110\text{ V}_{\text{rms}}$，单端跨接或零火反接最坏承受全压 $220\text{ V}_{\text{rms}}$），直接流经受试者脑电极与身体的稳态工频漏电流为：
$$I_{\text{leak, NC}} = \frac{V_{\text{AC}}}{|Z_Y|} \approx \frac{110\text{ V} \sim 220\text{ V}}{1.447\text{ M}\Omega} \approx \mathbf{76\,\mu\text{A} \sim 152\,\mu\text{A}}!!$$

这个数字有多可怕？
1. 在日常调试中，这就是为什么你“一拔掉笔记本充电器只用电池供电，脑电波形里的 50 Hz 干扰瞬间消失大半；一插上充电器就满屏工频饱和”的物理真凶！
2. **更致命的是生理电击风险**：正常完整干燥皮肤有高阻角质层保护，人体对 $50\text{ Hz}$ 电流的感觉阈值约为 $500\text{–}1000\,\mu\text{A}$（宏电击 Macroshock）。**但在开颅手术、颅内 SEEG/ECoG 或经血管介入（如 Synchron Stentrode 颈静脉入路至上矢状窦）场景下，导线完全绕过了高阻皮肤，直接接触低阻脑脊液、脑实质或途经心房/大血管！** 医学实验早已证明，直接作用于心肌或中枢神经要害部位的 $50\text{ Hz}$ 交流电只需 **$50\text{–}100\,\mu\text{A}$** 即可诱发致命的**心室颤动（Ventricular Fibrillation，称为微电击 Microshock）**或局部皮层电化学电解灼伤！如果此时发生**单一故障（Single-Fault Condition，如潮湿击穿或次品充电器绝缘失效）**，后果不堪设想。

---

## 二、IEC 60601-1（GB 9706.1）医用电气安全核心体系拆解

所有进入医院临床试验或上市销售的有源脑机接口设备，都必须通过 **IEC 60601-1**（国内对应强制标准 **GB 9706.1-2020**）型式检验。作为系统与硬件/嵌入式工程师，你必须熟练掌握三大核心支柱：

### 1. 应用部分（Applied Part）的三级防电击分类：Type B、Type BF 与 Type CF
IEC 60601-1 将医用电气设备中在正常使用时必然与患者发生物理接触以执行功能的部分定义为**应用部分（Applied Part，对于 BCI 即电极、导联线与前置放大头盒）**，并按接触部位危险度严格划分为三级：

| 应用部分级别 | 标准图形符号特征 | 电气隔离要求 | 脑机接口典型适用场景 |
| :--- | :--- | :--- | :--- |
| **Type B**<br>*(Body)* | 站立人形符号（无外框） | 可接地或不浮地，仅提供基本防电击保护 | 不与患者建立低阻导电连接的外围辅助部件（如外骨骼外壳、非接触式眼动仪支架、康复屏幕） |
| **Type BF**<br>*(Body Floating)* | 站立人形置于矩形框内（**F 型浮地隔离**） | 应用部分必须与大地及市电电网实行 **F 型电气悬浮隔离（Floating）** | **非侵入式头皮脑电（Scalp EEG）放大器**、经皮肌电（sEMG）采集仪、头戴式近红外（fNIRS）系统 |
| **Type CF**<br>*(Cardiac / Direct Neural Floating)* | 心脏符号置于矩形框内（**最高等级 F 型浮地隔离**） | 最高级别加强绝缘与极低分布电容悬浮隔离；即便外部市电 $240\text{ V}$ 直接误触应用部分亦须限流保护 | **所有侵入式 / 半侵入式神经接口（皮层 ECoG、深部 SEEG、皮层内微电极、血管内支架电极）**及术中神经电生理监护仪！ |

> **法规工程必考考点**：为什么不直接接触心脏的**颅内 ECoG / SEEG 脑机接口**也必须强制按 **Type CF** 设计？  
> 因为颅内电极刺破了皮肤角质层与颅骨天然绝缘屏障，直接浸没在高导电率的脑脊液（$\sigma \approx 1.79\text{ S/m}$）与大脑皮层中！一方面脑干呼吸心跳中枢与皮层神经元对微安级直流/工频电解极其脆弱；另一方面在重症监护室（ICU）或手术室多设备共存环境下，患者体内可能同时留置中心静脉导管直通右心房，颅内电极一旦成为漏电流入地通道就会直接构成穿心微电击回路！

### 2. 正常状态（NC）与单一故障状态（SFC）下的漏电流硬红线
IEC 60601-1 的核心安全哲学是**“任何设备在正常状态（Normal Condition, NC）以及发生任意一种单一故障状态（Single-Fault Condition, SFC）时，都必须是绝对安全的！”**
常见的标准强制测试**单一故障状态（SFC）**包括：
- 保护接地线（PE，三孔插头地线）突然断开；
- 双重防护措施（2 × MOPP）中的其中一层绝缘短路失效；
- **应用部分加市电故障（Mains Voltage on Applied Part）**：模拟患者或医护人员误触带 $240\text{ V}$ 市电的裸露电线，测试有多少电流会倒灌进悬浮的脑电极应用部分再流向大地！

请牢记 **IEC 60601-1 第 8.7 条患者漏电流与患者辅助电流允许上限表**（流经单个或全部电极流入患者的电流）：

| 电流指标类别 | **Type B 应用部分**<br>NC / SFC 上限 | **Type BF（头皮 EEG）**<br>NC / SFC 上限 | **Type CF（颅内 iEEG / 植入体）**<br>NC / SFC 上限 | 关键工程解读 |
| :--- | :---: | :---: | :---: | :--- |
| **患者漏电流（交流 AC，$0.1\text{ Hz}\text{–}1\text{ kHz}$）** | $100\,\mu\text{A}$ / $500\,\mu\text{A}$ | $100\,\mu\text{A}$ / $500\,\mu\text{A}$ | **$10\,\mu\text{A}$ / $50\,\mu\text{A}$** | Type CF 正常态仅允许 **$10\,\mu\text{A}$**！刚才笔记本充电器 Y 电容漏电（$\sim 100\,\mu\text{A}$）直接超标 **10 倍**！ |
| **患者漏电流（直流 DC）** | $10\,\mu\text{A}$ / $50\,\mu\text{A}$ | **$10\,\mu\text{A}$ / $50\,\mu\text{A}$** | **$10\,\mu\text{A}$ / $50\,\mu\text{A}$** | **为什么连普通头皮 BF 级都把直流死死卡在 $10\,\mu\text{A}$？** 因为持续直流会发生不可逆法拉第电解反应，产酸产碱造成皮肤化学烧伤或脑组织坏死！ |
| **应用部分加市电漏电流（F 型隔离，SFC）** | 不适用 | $5000\,\mu\text{A}$ ($5\text{ mA}$) | **$50\,\mu\text{A}$** | 即便 $240\text{ V} \times 110\% = 264\text{ V}_{\text{AC}}$ 直接怼在颅内电极导线上，穿过采集仪隔离屏障流向大地的电流也绝不允许超过 **$50\,\mu\text{A}$**！ |
| **患者辅助电流（如阻抗检测激励源 AC）** | $100\,\mu\text{A}$ / $500\,\mu\text{A}$ | $100\,\mu\text{A}$ / $500\,\mu\text{A}$ | **$10\,\mu\text{A}$ / $50\,\mu\text{A}$** | 回顾第 1 周 ADS1299 导联脱落检测（常配 $6\text{ nA}$ 或 $24\text{ nA}$）与 Intan 片上阻抗激励（常配 $3.8\text{ nA}$ @ $1\text{ kHz}$），全都留出了百倍以上安全裕量！ |

---

## 三、医疗级 BCI 采集前端的“铜墙铁壁”：2 × MOPP 双重患者防护硬件架构

怎样从电路底层彻底解决上述隐患，把患者交流漏电流压到 $< 2\,\mu\text{A}$（远优于 Type CF $10\,\mu\text{A}$ 限值）？工业级医疗脑电/颅内电生理系统采用经典的**“前级全悬浮隔离岛（Floating Patient-Connected Island）+ 双重患者防护措施（2 × MOPP, Means of Patient Protection）”**架构：

```mermaid
flowchart LR
    subgraph PatientSide["患者悬浮隔离侧 (Type BF / CF Floating Island)"]
        Elec["头皮 / 颅内电极阵列"] --> LimitR["每通道串联保护限流电阻 R_prot\n(如 10 kΩ ~ 47 kΩ + 低漏电钳位管)"]
        LimitR --> AFE["模拟前端芯片\n(ADS1299 / Intan RHD)\n参考患者悬浮地 GND_ISO"]
    end

    subgraph Barrier["2 × MOPP 加强医疗隔离屏障\n(耐压 ≥ 4000 V_AC, 爬电距离 ≥ 8 mm,\n总跨接寄生电容 C_iso < 5~10 pF!)"]
        DCDC["医疗级超低容隔 DC-DC 变压器\n(如 C_barrier ≈ 3 pF)"]
        DIGISO["加强绝缘数字容耦/磁耦/光纤\n(SPI / UART / 光纤收发器)"]
    end

    subgraph HostSide["非隔离上位机与市电侧 (Earth / Mains Side)"]
        PWR["USB 5V / 医疗电源"] --> DCDC
        DIGISO --> MCU["主控 FPGA / USB 接口 / PC"]
    end

    DCDC --> AFE
    AFE <--> DIGISO
```

### 三道缺一不可的硬件安全防线算账：
1. **隔离屏障总耦合电容 $C_{\text{iso}}$ 定量反推**：
   要在“应用部分误触 $264\text{ V}_{\text{AC}}$（$240\text{ V} + 10\%$ 电网容差，频率 $60\text{ Hz}$ 严苛工况）”单一故障下保证漏电流 $I_{\text{SFC}} \le 50\,\mu\text{A}$（工程设计通常留一半裕量要求 $< 25\,\mu\text{A}$），跨接在隔离带两侧的所有隔离电源变压器与数字隔离芯片的**总并联寄生电容 $C_{\text{iso}}$** 必须满足：
   $$I = 2\pi f C_{\text{iso}} V_{\max} \le 25\,\mu\text{A} \implies C_{\text{iso}} \le \frac{25 \times 10^{-6}}{2\pi \times 60 \times 264} \approx \mathbf{251\text{ pF}}$$
   实际高品质医疗级隔离 DC-DC 模块（如 TRACO Power / Murata 2×MOPP 系列）内部隔离电容仅 **$2\text{–}10\text{ pF}$**，配合二氧化硅加强数字隔离器（如 TI `ISO7841`，耐压 $5700\text{ V}_{\text{rms}}$，单通道耦合电容仅 $\sim 1\text{ pF}$）或**塑料/石英光纤传输（寄生电容严格为 $0\text{ pF}$！）**，可将正常态工频漏电流轻松压低至 **$< 0.5\,\mu\text{A}$**！
2. **PCB 物理爬电距离（Creepage）与电气间隙（Clearance）**：
   在工作电压 $250\text{ V}_{\text{rms}}$ 下，IEC 60601-1 规定 **2 × MOPP** 要求空气最短直线距离（电气间隙）**$\ge 5.0\text{ mm}$**、沿 PCB 绝缘表面的最短路径（爬电距离）**$\ge 8.0\text{ mm}$**！在隔离带正下方严禁铺设任何铜皮、内层地平面或过孔，且常在 PCB 上铣出 $2\text{ mm}$ 宽的空气隔离槽（Air Slot）防止潮湿积尘漏电。
3. **患者导联串联保护电阻 $R_{\text{prot}}$（特别针对 DRL 右腿驱动！）**：
   回顾第 1 周 Day 5 的右腿驱动（DRL）运放输出端：如果悬浮侧某颗运放内部晶体管发生电源轨对输出端击穿短路（假设悬浮供电为 $\pm 2.5\text{ V}$，轨间压差 $5\text{ V}$），为了防止毫安级直流灌入人体触发超过 $50\,\mu\text{A}$ DC 的单一故障红线，DRL 输出端必须串联一颗高可靠限流电阻：
   $$R_{\text{DRL}} \ge \frac{5.0\text{ V}}{50\,\mu\text{A}} = \mathbf{100\text{ k}\Omega} \quad (\text{工业常用 } 100\text{ k}\Omega \sim 330\text{ k}\Omega)$$
   同时各采集输入通道也串联 $4.7\text{ k}\Omega \sim 22\text{ k}\Omega$ 限流电阻（顺带与片内 ESD 管构成射频抗干扰 RC 低通滤波，防止医院电刀高频能量烧毁前端芯片！）。

---

## 四、无线全植入式 BCI 的另一条生死线：脑组织慢性热损伤极限（ISO 14708-3）

如果说外置有线设备怕漏电，那么像 Neuralink N1、脑虎科技或阶梯医疗这样的**无线全植入式高通量脑机接口（Active Implantable Medical Devices, AIMD）**，把电池、无线充电线圈、数百上千通道 ASIC 与蓝牙/超宽带射频发射机全都封进了颅骨或皮下的钛合金壳体里——此时没有一根铜线能把热量导到体外，芯片消耗的**每一毫瓦电能（除极微量射频辐射外）最终都 100% 转化为焦耳热释放进周围娇嫩的脑膜、颅骨与大脑皮层组织中！**

### 1. Pennes 生物传热方程（Bioheat Transfer Equation）
大脑并非死物，它拥有极其丰富的软脑膜与皮层毛细血管网（血液灌注对流带走热量）以及活跃的基础代谢产热。1948 年 Pennes 建立了统治生物医学热工程的偏微分控制方程：

$$\rho c \frac{\partial T(\mathbf{r}, t)}{\partial t} = \nabla \cdot \big(k_{\text{th}} \nabla T(\mathbf{r}, t)\big) - \underbrace{\omega_b \rho_b c_b \big(T(\mathbf{r}, t) - T_{\text{art}}\big)}_{\text{毛细血管血液灌注散热汇 (Blood Perfusion Sink)}} + q_{\text{met}} + q_{\text{implant}}(\mathbf{r}, t)$$

- $k_{\text{th}}$：脑灰质热导率，约为 **$0.50\text{–}0.53\text{ W/(m}\cdot\text{K)}$**（仅相当于纯铜热导率 $400\text{ W/(m}\cdot\text{K)}$ 的 **$1/750$**！脑组织是相当糟糕的热导体！）；
- $\omega_b \rho_b c_b (T - T_{\text{art}})$：动脉血（恒温 $T_{\text{art}} \approx 37.0^\circ\text{C}$）流经局部毛细血管床带来的天然“液冷散热器”效应；
- $q_{\text{implant}}$：植入体电子器件耗散功率、无线经皮电感耦合（WPT）涡流发热或微电极焦耳热。

### 2. 法规硬红线：**温升 $\Delta T < 1\text{–}2^\circ\text{C}$** 与表面热流密度 **$\lesssim 40\text{ mW/cm}^2$**
蛋白质构象、突触囊泡释放动力学与离子通道门控速率（回顾第 1 周 HH 模型的温度系数 $Q_{10} \approx 3.0$！）对局部温度极其敏感：
- 脑实质局部温度长期高于 **$40^\circ\text{C}$（即温升 $\Delta T > 3^\circ\text{C}$）** 会引发血脑屏障通透性破坏、热休克蛋白激活、小胶质细胞炎症聚集乃至不可逆神经元凋亡；
- **国际标准 ISO 14708-3（有源植入式神经刺激器专用安全标准，第 17.1 条）强制规定**：在正常状态及单一故障状态下，植入体**任何外表面温度相对于人体正常体温 $37^\circ\text{C}$ 的温升严禁超过 $2.0^\circ\text{C}$（即外表面绝对温度 $\le 39.0^\circ\text{C}$）**！而在直接贴附软脑膜/大脑皮层的神经工程临床实践中（Wolf, 2008; Kim et al., 2007），工程师通常执行更严苛的企业内控红线：**皮层实质慢性稳态温升 $\Delta T \le 1.0^\circ\text{C}$**！
- **工程师最实用的面积热流密度经验法则（Heat Flux Rule of Thumb）**：
  大量活体测量与有限元（FEM）生物传热仿真证实，为保证组织温升不超过 $1\text{–}2^\circ\text{C}$，植入体与软组织接触外表面的平均**热流密度（Surface Heat Flux Density, $\Phi_{\text{th}} = P_{\text{diss}} / A_{\text{surface}}$）必须控制在**：
  $$\Phi_{\text{th}} = \frac{P_{\text{total}}}{A_{\text{surface}}} \lesssim \mathbf{40\text{ mW/cm}^2} \quad (\text{对于紧贴少血管覆盖区甚至严控在 } 15\text{–}25\text{ mW/cm}^2)$$

> **一账算醒梦中人（印证第 1 周 Neuralink 2019 论文边界！）**：  
> 假设你要设计一颗镶嵌在颅骨圆孔内的硬币大小无线植入体，圆柱直径 $d = 23\text{ mm}$、高度 $h = 8\text{ mm}$，总有效散热外表面积约为：
> $$A_{\text{surface}} = 2 \times \frac{\pi d^2}{4} + \pi d h \approx 2 \times 4.15 + 5.78 \approx \mathbf{14.1\text{ cm}^2}$$
> 但是注意：上表面朝向缺乏大血管灌注的头皮，侧面紧贴热导率更低的颅骨（$k_{\text{bone}} \approx 0.32\text{ W/(m}\cdot\text{K)}$），真正有效导热预算非常吃紧！如果按严苛平均热流上限 $15\text{–}25\text{ mW/cm}^2$ 反推，整机（含 1024 通道模拟放大 + ADC + 片上脉冲提取 DSP + 蓝牙无线发射 + 电源转换损耗）的**全系统持续总功耗天花板仅为 $200\text{ mW} \sim 350\text{ mW}$**（而在紧贴皮层表面的硅基微阵列芯片如无线 Utah 前端上，接触面积仅 $0.4 \times 0.4\text{ cm}^2 \approx 0.16\text{ cm}^2$，总允许功耗更是暴跌至 **$< 6\text{–}10\text{ mW}$**）！
> **这彻底从热力学第一性原理回答了为什么无线临床植入体绝不能像科研有线版（$750\text{ mW}$）那样把原始宽带波形暴力外发，而必须在靠近头皮侧分离射频发热模块、并在片上将每通道功耗极致压榨到微瓦（$\mu\text{W}$）量级！**（注意：无线电感充电期间线圈涡流发热最高，因此固件必须内置高精度 **NTC / 片上数字温度传感器闭环温控锁**，一旦壳体温度逼近 $38.5^\circ\text{C}$ 立即通过反向散射通信命令体外充电器降功率或停充！）

> 💡 **求职项目灵感火花（Portfolio Spark）**：  
> 编写一个交互式 **「Implant-Thermal & Safety Budget Calculator（脑机植入体功耗-热流-安规交互规划器）」**：左侧让用户配置植入位置（皮下胸前脉冲发生器 IPG vs. 颅骨镶嵌式 vs. 硬膜下皮层贴片）、外壳几何尺寸、通道数、ADC 采样率与无线速率，右侧用二维有限差分法（FDM）实时求解 **Pennes 生物传热方程稳态温度场热力图**，一旦某像素突破 $39.0^\circ\text{C}$（ISO 14708-3 红线）或隔离电容漏电突破 $10\,\mu\text{A}$（IEC 60601-1 Type CF 红线），自动高亮报警并给出降采样/片上压缩整改建议！系统架构师面试官看到这个工具会立刻认定你具备极罕见的全局硬件-软件-法规协同视野。

---

## 五、Day 3 核心小结与课后练习指引

- **今日核心收获**：
  1. 从开关电源 Y 电容容抗定量算出了非隔离开发板直连笔记本充电器产生 $\sim 100\,\mu\text{A}$ 工频漏电的电路机理，理解了微电击（Microshock）对颅内与介入式 BCI 的致命威胁。
  2. 牢记了 **IEC 60601-1（GB 9706.1）** 应用部分三级分类（Type B / 头皮 BF / **颅内 CF**）及正常态（NC）与单一故障态（SFC）漏电流铁律（特别是 **Type CF 交流/直流 NC $\le 10\,\mu\text{A}$、SFC $\le 50\,\mu\text{A}$**）。
  3. 掌握了 **2 × MOPP** 医疗隔离设计（超低寄生电容 $<10\text{ pF}$ 隔离电源、数字容耦/光纤、$\ge 8\text{ mm}$ 爬电距离与导联限流电阻）及 **ISO 14708-3** 有源植入体热安全准则（Pennes 生物传热方程、外表面温升 $\Delta T \le 2^\circ\text{C}$ / 皮层 $< 1^\circ\text{C}$、表面热流密度 $\lesssim 40\text{ mW/cm}^2$）。

- **今日课后任务**（详见 [Week11_Daily_Exercises.md](../exercises/Week11_Daily_Exercises.md) **Day 3 习题组 Q3.1 – Q3.3**）：
  - **Q3.1**：多通道脑电仪隔离屏障总电容分配核算——给定 4 颗并联隔离 DC-DC 与 2 颗 SPI 数字隔离器，检验在 $264\text{ V}_{\text{AC}} / 60\text{ Hz}$ 应用部分加市电故障下是否满足 Type CF 要求。
  - **Q3.2**：右腿驱动（DRL）运放单轨短路故障分析——计算在 $\pm 3.3\text{ V}$ 悬浮电源下为满足直流 SFC $\le 50\,\mu\text{A}$ 所需的最小保护电阻，并评估该电阻对 DRL 环路带宽的影响。
  - **Q3.3**：1024 通道无线植入体热功耗账本拆解——结合 Pennes 热流密度上限与片上无线充电效率，设计充电期间的闭环温度保护双阈值状态机。
