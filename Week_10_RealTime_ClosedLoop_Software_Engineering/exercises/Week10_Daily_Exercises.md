# 第 10 周课后习题集（Day 1 – Day 7 实时闭环系统工程同步实战）

> **做题须知**：  
> 1. 本习题集按每日讲义严格配套设计，共 **21 道硬核题目**，涵盖**流式节拍状态机推演、IEEE-754 浮点误差界证明、LSL 四时间戳与晶振频偏核算、工业级闭环框架架构设计、无锁并发内存序纠错、硬件回环光电延迟预算及生产级 Python 编码**，直接对标一线脑机接口公司（Neuralink、Blackrock、强脑、脑虎、阶梯、博睿康等）实时系统研发岗终面深度。  
> 2. **强烈建议先闭卷独立推导与编写代码**，全部作答完毕后再对照独立解析册 [Week10_Reference_Solutions.md](Week10_Reference_Solutions.md) 逐题检阅。

---

## Day 1 习题组：流式三时间尺度解耦、环形缓冲区与在线数值稳定统计

### Q1.1 【变长网络数据包下的零相位抖动节拍器推演】
设脑电流采样率 $f_s = 1000\text{ Hz}$，特征滑动窗长 $N_{\text{win}} = 500$（$500\text{ ms}$），解码步长严格固定为 $N_{\text{hop}} = 20$（$20\text{ ms}$，$50\text{ Hz}$ 控制输出）。假设环形缓冲区在 $t = 0$ 时已完成初始 $500$ 个样本预热（当前总写入计数 `total_samples = 500`，未消费累加器 `pending_samples = 0`）。接下来因无线局域网突发拼包，依次到达了 5 个长度不规则的数据块，样本数分别为：
$$m_1 = 7, \quad m_2 = 7, \quad m_3 = 7, \quad m_4 = 50, \quad m_5 = 9$$
请回答：
1. 逐包列出每次 `push_chunk` 后 `total_samples`、`pending_samples` 的变化，指出每个包触发了几次解码器推理（注意 `m_4 = 50` 时的 `while` 追赶行为！）。
2. **关键边界陷阱**：在第 3 包（$m_3 = 7$）到达后，`total_samples` 变为 $521$，而理论第 1 次步进时刻应精确落在第 $520$ 个样本处！如果初级工程师在每次触发时无脑调用 `ring.get_latest_view(500)`（截取 `[521 - 500 : 521]`），会引入什么系统缺陷？请写出精确回溯读取 `[trigger_end - N_win : trigger_end]` 的通用索引表达式，证明其输出与硬件分包大小 100% 无关（Chunk-Size Invariant）。

### Q1.2 【IEEE-754 `float32` vs. `float64` 毫伏直流偏置崩溃阈值定量核算】
某直流耦合侵入/非侵入采集前端输出的信号为 $x_i = \mu + s_i$，其中半电池直流偏置为 $\mu > 0$，零均值有效神经信号标准差为 $\sigma = 15\,\mu\text{V}$（即真实方差 $\sigma^2 = 225\,\mu\text{V}^2$）。
1. 当 $\mu = +100\text{ mV} = 10^5\,\mu\text{V}$ 时，求 $\mu^2 = 10^{10}\,\mu\text{V}^2$ 所处的二进制指数区间 $[2^E, 2^{E+1})$，并据此精确计算在 IEEE-754 单精度 `float32`（23 位显式尾数）与双精度 `float64`（52 位显式尾数）下，$\mu^2$ 附近的最小可分辨绝对数字台阶 $\text{ULP}(\mu^2)$ 分别是多少 $\mu\text{V}^2$？
2. 若定义“当单样本平方项的最小量化台阶 $\text{ULP}(\mu^2) \ge \sigma^2 = 225\,\mu\text{V}^2$ 时，朴素公式 $\mathbb{E}[X^2] - (\mathbb{E}[X])^2$ 的有效信息被彻底抹杀”，求在 `float32` 下触发该崩溃的临界直流偏置电压 $\mu_{\text{crit, fp32}}$（单位：$\text{mV}$）。
3. **进阶追问**：是不是只要把朴素累加器 `sum_x2 += x * x` 改成 `float64`，在 $7 \times 24$ 小时全天候连续运行的脑机产品里就绝对安全了？请核算在 $f_s = 30\text{ kHz}$、$\mu = 100\text{ mV}$ 下连续运行 10 天（$N \approx 2.592 \times 10^{10}$ 个样本）时 `sum_x2` 的量级与对应的 $\text{ULP}(\text{sum\_x2})$，说明为何 Welford / EWMVar 才是唯一治本之道！

### Q1.3 【Chan et al. (1979) 分块向量化合并方差公式严格代数证明】
设历史已处理样本集 $A$ 含 $n_A$ 个样本，均值为 $\mu_A = \frac{1}{n_A}\sum_{i \in A} x_i$，中心化离差平方和为 $M_{2,A} = \sum_{i \in A}(x_i - \mu_A)^2$；新到达的采样块 $B$ 含 $n_B$ 个样本，块内均值为 $\mu_B$，块内离差平方和为 $M_{2,B} = \sum_{j \in B}(x_j - \mu_B)^2$。记合并样本集 $AB = A \cup B$ 的总点数为 $n_{AB} = n_A + n_B$，块间均值差为 $\Delta = \mu_B - \mu_A$。
请纯用初等代数恒等变形严格证明：
1. $\mu_{AB} = \mu_A + \Delta \cdot \frac{n_B}{n_{AB}}$；
2. $M_{2,AB} \triangleq \sum_{k \in AB}(x_k - \mu_{AB})^2 = M_{2,A} + M_{2,B} + \Delta^2 \cdot \frac{n_A n_B}{n_{AB}}$；
3. 验证当 $n_B = 1$（单样本流式退化）时，上式严格退化为经典 Welford 递推式 $M_{2,n} = M_{2,n-1} + (x_n - \mu_{n-1})(x_n - \mu_n)$。

---

## Day 2 习题组：Lab Streaming Layer (LSL) 时钟同步协议与晶振物理

### Q2.1 【石英晶振频偏对多谐波 SSVEP 模板匹配的退化时间计算】
在一套无硬件触发线、也未开启 LSL 在线时钟同步的双机 SSVEP 脑机接口中，视觉刺激器以精确的 $f_1 = 15.0\text{ Hz}$ 驱动屏幕靶标闪烁，而无线脑电放大器的片上石英晶振相对刺激主机存在 $\varepsilon = -60\text{ ppm}$（偏慢百万分之六十）的频率偏差。设系统在 $t = 0$ 时刚做过一次开局对齐校准，解码器使用包含基频 $f_1 = 15\text{ Hz}$、二次谐波 $2f_1 = 30\text{ Hz}$ 与三次谐波 $3f_1 = 45\text{ Hz}$ 的锁相正弦模板进行有符号相关性匹配。
1. 分别计算实验开始后经过多少秒（及多少分钟），**三次谐波（$45\text{ Hz}$）** 与 **基频（$15\text{ Hz}$）** 的真实诱发脑电相对初始校准模板发生 **$90^\circ$（$\frac{\pi}{2}\text{ rad}$，内积相关性跌至 $0$）** 相位漂移？
2. 经过多少分钟，基频（$15\text{ Hz}$）信号发生 **$180^\circ$（$\pi\text{ rad}$，波形完全反相）** 漂移？

### Q2.2 【NTP 四时间戳协议手算与非对称排队误差上界验证】
设某时刻主机单调时钟真实领先采集设备单调时钟 $\Delta_{\text{true}} = t^{(H)} - t^{(D)} = +200.0000\text{ s}$。设备端收到探测请求到发出响应的微控制器中断处理驻留时间恒为 $t_2 - t_1 = 0.10\text{ ms}$（$0.0001\text{ s}$），千兆有线局域网的最小物理单向传输底噪为 $0.20\text{ ms}$（即最小物理往返时延 $\text{RTT}_{\min} = 0.40\text{ ms}$）。
现主机在 $t_0 = 1000.0000\text{ s}$ 时刻发出探测包，试分别针对以下两次探测计算设备端打戳 $(t_1, t_2)$、主机收包戳 $t_3$、实测 $\text{RTT}$、对称偏置估计值 $\hat{\Delta}$ 以及真实估计误差 $\epsilon = \hat{\Delta} - \Delta_{\text{true}}$：
1. **探测包 #1（对称轻载畅通）**：去程耗时 $d_{\text{fwd}} = 0.20\text{ ms}$，回程耗时 $d_{\text{rev}} = 0.20\text{ ms}$。
2. **探测包 #2（回程遭遇 Wi-Fi 突发占道排队）**：去程耗时 $d_{\text{fwd}} = 0.20\text{ ms}$，回程因无线信道重传排队耗时 $d_{\text{rev}} = 20.20\text{ ms}$。验证此时误差是否触及理论最坏紧上界 $|\epsilon| \le \frac{\text{RTT} - \text{RTT}_{\min}}{2}$！

### Q2.3 【线上多模态对齐悬案排障：为什么 LSL 同步残差 $< 0.1\text{ ms}$，P300 却整体迟到且糊掉？】
某实习生用 PsychoPy（运行在台式机 A）开发了一套视觉 Oddball P300 脑电实验，通过蓝牙 BLE 接收一款便携式 8 通道脑电头环（TI ADS1299 @ $250\text{ Hz}$）的数据，在台式机 A 本地起了一个 Python 蓝牙接收脚本并将收到的包通过 `pylsl.StreamOutlet` 转发给 `LabRecorder` 保存为 `.xdf` 文件。离线用 `pyxdf`（开启 `synchronize_clocks=True`）叠加平均 200 个试次后，发现两个极其诡异的现象：
- **怪象一**：所有受试者在枕叶的视觉早期 N1/P1 成分和顶叶 P300 潜伏期都比文献标准值**系统性整体偏晚了约 $+55\text{ ms}$**；
- **怪象二**：原本应该陡峭尖锐的视觉早期 N1 波峰被严重抹平展宽，高频信噪比极差。
实习生委屈地说：“我查了 `LabRecorder` 日志，LSL 时钟同步残差明明只有 $0.03\text{ ms}$ 啊！”请用 Day 2 与 Day 5 知识一针见血指出导致怪象一和怪象二的全部底层工程根因，并给出逐条修复方案。

---

## Day 3 习题组：工业级实时闭环架构（BCI2000 vs. BRAND）

### Q3.1 【同步单环流水线 vs. 异步并行 DAG 的吞吐率与延迟数学建模】
设一条实时神经解码链路包含 $K = 4$ 个顺序依赖的处理阶段，各阶段单帧确定性计算耗时分别为：
$$t_1 = 0.8\text{ ms}\;(\text{采集滤波}), \quad t_2 = 1.2\text{ ms}\;(\text{特征提取}), \quad t_3 = 5.5\text{ ms}\;(\text{深度网络推理}), \quad t_4 = 1.5\text{ ms}\;(\text{状态机与渲染提交})$$
相邻阶段之间的单跳进程间通信开销恒为 $t_{\text{ipc}} = 0.4\text{ ms}$（共 $K-1 = 3$ 跳；同步环还需最后 1 跳状态回传 $0.4\text{ ms}$）。
1. **同步串行阻塞模式（类 BCI2000 锁步单环）**：求单帧端到端延迟 $L_{\text{sync}}$，以及系统在不发生缓冲区溢出前提下所能支持的**最高控制采样块帧率 $f_{\max,\text{sync}}$**（单位：$\text{Hz}$）与最小块周期 $T_{\text{block},\min}$。
2. **异步多进程流水线模式（类 BRAND 并行节点图，绑定 4 个独立物理 CPU 核）**：求单帧端到端延迟 $L_{\text{async}}$，以及在稳态流水线满载下系统所能支持的**最高吞吐帧率 $f_{\max,\text{async}}$**（受限于瓶颈级 Bottleneck Stage！）。
3. 若第 3 阶段（深度网络）每 100 帧有 1 帧因 GPU 调度抖动耗时突增至 $t_3' = 14.0\text{ ms}$，而硬件采集端要求严格每 $10.0\text{ ms}$（$100\text{ Hz}$）排空一次网卡缓冲否则丢包，分别说明两种架构在这一帧会发生什么！

### Q3.2 【BRAND 内存 Redis Streams 容量核算与 $7 \times 24$ 小时双层流截断架构设计】
在 Ali et al. (2024) 的通信基准测试中，发布者节点以 $1000\text{ Hz}$ 帧率将 **1024 通道 @ $30\text{ kHz}$** 的 `int16` 原始神经流写入 Redis Stream（同时下游还有 $1\text{ kHz}$ 的 1024 通道脉冲计数 + SBP 特征流，每通道每毫秒 4 字节）。设 Redis Radix-Tree 节点头部与键名元数据在每个 $1\text{ ms}$ Stream 条目上附加约 $128\text{ Bytes}$ 固定开销，实验主机配备 $128\text{ GB}$ 物理内存（扣除系统与 PyTorch 显存镜像后留给 Redis 的安全内存上限为 $96\text{ GB}$）。
1. 计算不开启流截断（Append-Only 无损保留全部历史）时，Redis 内存的每秒增长速率（$\text{MB/s}$）与每分钟增长速率（$\text{GB/min}$），并算出最多连续运行多少分钟就会耗尽 $96\text{ GB}$ 内存触发 Linux `OOM Killer` 杀进程？
2. 请利用 Redis 原生命令设计一套支持**患者全天 12 小时连续居家闭环使用且零丢数落盘**的 **“热环近似截断（`XADD ... MAXLEN ~ N`）+ 消费者组异步冷落盘（`XREADGROUP` Disk Flusher）”** 改进架构。

### Q3.3 【实时语音合成脑机接口（Speech Synthesis iBCI）的 BRAND 节点图与绑核设计】
你要基于 BRAND 为一名肌萎缩侧索硬化症（ALS）失语患者搭建一套实时闭环语音合成系统（患者说话意图 $\rightarrow$ 耳机实时听见合成语音反馈），硬件是一台 8 物理大核（Core 0–7，已关闭超线程，已打 `PREEMPT_RT` 补丁）+ 单张 RTX 4090 GPU 的 Linux 工作站，采集前端为 256 通道 @ $30\text{ kHz}$ 以太网 UDP 神经信号处理器。
请设计包含“UDP 采集与 $1\text{ ms}$ 高通脉冲/SBP 提取”、“$20\text{ ms}$ 滑动声学特征拼接与在线 Welford 归一化”、“PyTorch 流式 Conformer/RNN 声学解码器（输出梅尔谱）”、“低延迟 HiFi-GAN 神经声码器与 ALSA 声卡播放”、“后台每 10 分钟在线自适应微调器（Online Adapter）”共 5 个核心节点的 **BRAND 架构分配表**（明确每个节点的编程语言、运行速率、输入/输出 Redis Stream 名称、分配的物理 CPU 核编号、`SCHED_FIFO` 优先级数值以及为何这样分配！）。

---

## Day 4 习题组：千通道高吞吐 IPC、无锁 SPSC 内存序与伪共享消除

### Q4.1 【3072 通道全带宽系统在不同 IPC 下的内存总线流量算账】
考虑 Neuralink (2019) System B 规模的 **3072 通道 @ $30\text{ kHz}$** 宽带数据流（滤波后以单精度 `float32` 表示，每 $1\text{ ms}$ 产生一帧 `(3072, 30)` 矩阵），需要依次流经一条 3 进程流水线：`Proc 1 (采集与带通)` $\rightarrow$ `Proc 2 (空间白化与阈值检测)` $\rightarrow$ `Proc 3 (实时可视化与录制)`。
1. 计算该 `float32` 宽带流的原始净荷数据率 $B_{\text{raw}}$（单位：$\text{MB/s}$，按 $10^6\text{ Bytes/MB}$ 计）。
2. 分别估算在 **（A）经中介守护进程转发的 Unix Domain Socket（每跳含“发端用户态 $\to$ 内核缓冲 $\to$ 中介进程用户态 $\to$ 内核缓冲 $\to$ 收端用户态”共 4 次内存读写搬移）** 与 **（B）POSIX 共享内存双进程零拷贝 SPSC 环形缓冲（生产者在滤波输出时直接原地写入共享内存槽，消费者直接原地读取，0 次额外 IPC 拷贝）** 两种方案下，跨越这 2 跳 IPC 纯通信环节每秒钟在 DDR 内存总线上额外消耗的字节搬移总量分别是多少 $\text{GB/s}$？

### Q4.2 【并发 C++ 代码找茬：揪出隐藏的撕裂读（Torn Read）与伪共享（False Sharing）双重大坑】
下面是一段某候选人在系统岗面试白板上写出的跨核 SPSC 无锁环形队列核心代码（运行在 64 核 ARM64 服务器上，Core 1 跑 `push`，Core 2 跑 `pop`）：

```cpp
struct SpscQueue {
    static constexpr size_t CAP = 1024; // 2^10
    std::atomic<uint64_t> head{0};      // 生产者写游标
    std::atomic<uint64_t> tail{0};      // 消费者读游标
    EegFrame slots[CAP];                // 每帧 64 KB 脑电数据

    bool push(const EegFrame& item) {
        uint64_t h = head.load(std::memory_order_relaxed);
        uint64_t t = tail.load(std::memory_order_relaxed);
        if (h - t == CAP) return false; // 队列满
        slots[h & (CAP - 1)] = item;
        head.store(h + 1, std::memory_order_relaxed);
        return true;
    }

    bool pop(EegFrame& out) {
        uint64_t t = tail.load(std::memory_order_relaxed);
        uint64_t h = head.load(std::memory_order_relaxed);
        if (h == t) return false;       // 队列空
        out = slots[t & (CAP - 1)];
        tail.store(t + 1, std::memory_order_relaxed);
        return true;
    }
};
```
请回答：
1. **正确性致命缺陷**：为什么这段代码在 x86 上偶尔看似能跑，一放到 ARM64（如 Apple M 系列或嵌入式 Cortex-A）高负载下就会读出损坏的脑电波形？逐行指出哪几处 `memory_order_relaxed` 是严重并发 Bug，并解释硬件乱序机理。
2. **性能严重缺陷**：指出结构体内存布局中的 **伪共享（False Sharing）** 问题。
3. 给出修复了内存序、缓存行隔离填充（`alignas(128)`）以及本地影子游标缓存（Shadow Index Caching）的**工业级满分 C++20 实现**。

### Q4.3 【生产级 Python 实战：基于 `multiprocessing.shared_memory` 的零拷贝跨进程神经流环形缓冲】
使用 Python 标准库 `multiprocessing.shared_memory` 与 `numpy`，手写一个完整的跨进程共享内存环形缓冲类 `SharedMemorySpscRing`：
- 头部前 `256` 字节按 `128` 字节对齐存放元数据与单调递增的 `write_idx`（偏移 `128`）、`read_idx`（偏移 `192`，暂在单机顺序/多进程演示中用 `np.uint64` 视图访问）；
- 数据区存放 `(capacity, n_channels, chunk_samples)` 的 `float32` 连续三维数组；
- 提供安全的 `close()`（订阅方调用）与 `destroy()`（创建方退出时调用 `unlink()`）分离接口，并用自包含单测验证写入与零拷贝读取数值完全一致。

---

## Day 5 习题组：光电二极管硬件回环与全链路物理延迟/抖动核算

### Q5.1 【TI ADS1299 三阶梳状数字抽取滤波器（`Sinc3`）群延迟严格推导】
24-bit $\Delta\Sigma$ 脑电采集芯片 TI ADS1299 内部调制器以恒定高频 $f_{\text{mod}} = 1.024\text{ MHz}$ 运行，随后通过传递函数为：
$$H_{\text{Sinc3}}(z) = \left( \frac{1}{M} \frac{1 - z^{-M}}{1 - z^{-1}} \right)^3 = \left( \frac{1}{M} \sum_{k=0}^{M-1} z^{-k} \right)^3$$
的三阶移动平均级联抽取滤波器将采样率抽取 $M$ 倍至输出速率 $f_s = \frac{f_{\text{mod}}}{M}$。
1. 求一阶矩形滑动平均滤波器 $H_1(e^{j\omega}) = \frac{1}{M}\sum_{k=0}^{M-1} e^{-j\omega k}$ 的频率响应幅相表达式，利用群延迟定义 $\tau_g(\omega) = -\frac{d\phi(\omega)}{d\omega}$ 严格证明三阶 `Sinc3` 滤波器的物理群延迟恒为：
   $$\tau_{g,\text{Sinc3}} = \frac{3(M - 1)}{2 f_{\text{mod}}}$$
2. 分别计算当寄存器配置为 $f_s = 250\text{ Hz}$、$500\text{ Hz}$、$1000\text{ Hz}$ 与 $2000\text{ Hz}$ 时，ADS1299 片上固有的抽取群延迟各为多少毫秒（保留三位小数）？

### Q5.2 【显示器从上到下光栅扫描（Raster Scanout）引发的 SSVEP 空间相位偏置】
你在实验中使用一台分辨率为 $1920 \times 1080$、刷新率 $f_{\text{ref}} = 60.0\text{ Hz}$（帧周期 $T_{\text{frame}} = 16.667\text{ ms}$，符合 CEA-861 标准总垂直扫描行数 `VTotal = 1125` 行，其中有效显示 `1080` 行，每行扫描耗时 $T_{\text{line}} = \frac{16.667\text{ ms}}{1125} \approx 14.815\,\mu\text{s}$）的液晶显示器呈现 40 目标 SSVEP 虚拟键盘。为了不遮挡屏幕视野，实验员把光电二极管贴在了屏幕最上方第 $54$ 行处用来给每次翻转打“物理发光时间戳”，而位于键盘最底排的某个 $15.0\text{ Hz}$ 靶标中心位于第 $1026$ 行处。
1. 求最底排靶标像素实际发光时刻比左上角光电二极管触发时刻固定滞后了多少毫秒（$\Delta \tau_{\text{scan}}$）？
2. 这个未做空间行号修正的光栅扫描滞后，会给该底排靶标的 **$15.0\text{ Hz}$ 基频** 和 **$45.0\text{ Hz}$ 三次谐波** 分别引入多少度（$^\circ$）的系统性相位滞后？在基于先验相位的全校准/跨位置迁移 SSVEP 算法中该如何用一行公式精确补偿任意靶标纵坐标 $y \in [0, 1080)$ 的扫描时延？

### Q5.3 【高斯时间抖动的等效低通衰减定律证明与闭环相位锁定刺激预算】
设大脑每次对刺激产生的真实锁时锁相诱发电位波形为 $s(t)$（其傅里叶变换为 $S(\omega)$）。由于无线传输与非实时操作系统线程唤醒波动，第 $k$ 个试次的软件截取时间窗存在独立同分布的高斯零均值时间抖动 $\delta t_k \sim \mathcal{N}(0, \sigma_L^2)$，即实际截取信号为 $x_k(t) = s(t - \delta t_k)$。
1. 当试次数 $K \to \infty$ 时，利用高斯随机变量特征函数 $\mathbb{E}[e^{-j\omega \delta t}] = \exp\big(-\frac{1}{2}\omega^2 \sigma_L^2\big)$，证明跨试次叠加平均波形 $\bar{x}(t) = \mathbb{E}[s(t - \delta t)]$ 的频谱等价于对真值信号施加了一个零相位高斯低通滤波器！
2. 当实测蓝牙链路抖动标准差为 $\sigma_L = 8.0\text{ ms}$ 时，计算 $40\text{ Hz}$ 听觉稳态响应（ASSR）或 Gamma 振荡的幅值还剩原来的百分之几？折合衰减了多少分贝（$\text{dB}$）？
3. 在帕金森病自适应闭环电刺激中，若要锁定 $20\text{ Hz}$ $\beta$ 振荡波峰发射脉冲且要求相位误差绝对值 $|\Delta \phi| \le 30^\circ$，允许的未补偿延迟抖动上界是多少毫秒？

---

## Day 6 习题组：三大里程碑文献审稿级批判与综合辨析

### Q6.1 【BRAND 论文（Ali et al., 2024）两处关键信号处理与延迟统计细节深挖】
重读本周精读文献 [Paper01_Ali_Pandarinath_2024_BRAND_Platform_Full_CN.md](../papers/Paper01_Ali_Pandarinath_2024_BRAND_Platform_Full_CN.md)：
1. 在 *Methods -> iBCI control* 中，作者对入站 $30\text{ kHz}$ 数据的 **$4\text{ ms}$ 滑动缓冲区（120 个采样点）施加前向与反向（`filtfilt`）$250\text{ Hz}$ 高通滤波器**，以提取最新 $1\text{ ms}$（30 个点）内的 $-3.5\,\text{RMS}$ 阈值交叉事件。从数字信号处理与计算复杂度两个角度，对比这种“$4\text{ ms}$ 截断窗双向滤波”与我们在 Day 1 实现的“逐 $1\text{ ms}$ 块状态保持因果 DF2T `sosfilt`”各自的优劣与隐患。
2. 在 *Discussion -> Comparison to existing systems* 中，作者指出 Simulink Real-Time 文献报道的光标控制端到端延迟为 $13\text{–}20\text{ ms}$，而本文无 LFADS 的 BRAND 光标控制图测得 $7\text{–}9\text{ ms}$。请完整复述这两种测量口径的物理起点和终点差异；若补齐全部外部物理环节（Blackrock NSP + $120\text{ Hz}$ 游戏显示器），估算受试者 T11 体验到的真实物理脑-光子总闭环延迟范围。

### Q6.2 【架构哲学交锋：BCI2000 `State Vector` vs. LSL `.xdf` 多流时间戳同步】
请针对以下两个截然不同的企业研发立项需求，明确选择更契合的数据-事件同步范式（**BCI2000 式紧耦合采样块内嵌状态向量** vs. **LSL 式松耦合独立流网络时钟回归**），并阐述不可替代的架构理由：
1. **场景甲**：智能座舱多模态驾驶员疲劳监测采集台架——需同时接入车载 CAN 总线方向盘转角（$100\text{ Hz}$）、挡风玻璃红外眼动仪（$250\text{ Hz}$）、无线干电极脑电头环（$500\text{ Hz}$）以及智能手表心率变异性流，且各硬件由不同供应商闭源 SDK 驱动在两台笔记本电脑上运行。
2. **场景乙**：三类植入式闭环癫痫响应式神经刺激器（RNS）嵌入式固件——单颗片上系统（SoC）同时通过 SPI 读取 16 通道皮层电图（ECoG）并直接驱动片上恒流刺激源，医疗法规要求离线导出的每一帧电生理波形必须以 **零采样点误差（0-Sample Uncertainty）** 精确标记刺激脉冲开启、电荷平衡相与放大器硬件消隐（Blanking）开关的起止时刻。

### Q6.3 【Kothe et al. (2025) 进阶陷阱：无线静默丢包遇上 LSL `proc_dejitter` 的时间扭曲灾难】
某无线脑电头环标称采样率为 $f_s = 1000\text{ Hz}$，硬件数据包头里其实带有一个 16 位递增包计数器 `pkt_seq`，但编写 LSL 桥接驱动的程序员偷懒忽略了 `pkt_seq`，每收到一个蓝牙包就直接调用 `outlet.push_chunk(samples)`。在实验第 10 分钟时，受试者转头遮挡天线导致空中连续丢失了 3 个数据包（共丢失 $30$ 个采样点，即真实物理时间空缺了 $30\text{ ms}$）。
1. 分析订阅端在开启了 `proc_clocksync | proc_dejitter` 后，这 $30\text{ ms}$ 的样本缺失会对丢包点前后的时间戳序列造成怎样的平滑涂抹假象？
2. 写出符合 LSL 工业最佳实践的 Outlet 端丢包检测与处理逻辑（如何在不欺骗下游线性滤波器与 `dejitter` 回归器的前提下诚实上报或插补丢包？）。

---

## Day 7 习题组：生产级流引擎编码与系统架构师压轴设计

### Q7.1 【编程实战：手写块大小完全解耦的精确流式窗口调度器 `ChunkInvariantWindowScheduler`】
用纯 Python + `numpy` 编写一个生产级调度类 `ChunkInvariantWindowScheduler(n_channels, win_len, hop_len)`：
- 内部组合双倍镜像环形缓冲，支持每次调用 `feed(chunk, chunk_end_timestamp, fs_hz)` 喂入**任意可变长度 $m \ge 1$** 的多通道采样块；
- 每当累计新样本跨过一个或多个 `hop_len` 边界时，精确回溯切出当时刻对应的 `win_len` 连续窗口及其**精确的窗口末尾物理时间戳**（当一次大包涌入 $m = 3 \times \text{hop\_len}$ 时，必须按时间顺序精确产出 3 个不同时刻的窗口和对应的精确回算时间戳！）；
- 编写自测代码：将同一段 2 秒随机多通道脑电分别按固定块 `m = 10` 和随机碎块 `m in [1..47]` 喂入两个实例，断言两者产出的全部特征窗口序列与时间戳序列在机器精度（$< 10^{-12}$）下 **100% 完全一致**！

### Q7.2 【编程实战：基于迭代重加权最小二乘（Huber IRLS）的抗极端风暴在线时钟回归器】
在实验 2 的基础上考虑更恶劣的工业现场：假设每 20 轮探测中偶发出现 1 轮“全双工交换机广播风暴”，使得该轮**全部 12 个探测包**的单向回程延迟同时被垫高了 $+35\text{ ms}$（此时仅靠本轮内的 `Min-RTT` 筛选仍会漏入一个偏高 $+17.5\text{ ms}$ 的坏点！）。
请用纯 `numpy` 实现一个带 **Huber 鲁棒损失函数（阈值 $\delta_H = 0.2\text{ ms}$）的 5 步迭代重加权最小二乘（IRLS）在线线性时钟回归函数 `fit_huber_clock_line(t_dev, offsets)`**，并在存在 $5\%$ 极端坏点污染的 1 小时晶振漂移数据上对比普通最小二乘（OLS）与 Huber IRLS 的 RMS 误差！

### Q7.3 【系统架构终面压轴大题：1024 通道实时闭环语音合成神经假体 $25\text{ ms}$ 预算全栈设计】
人类自然说话时，口腔发声经空气与骨传导传回耳蜗的生理听觉反馈延迟约为 $1\text{–}15\text{ ms}$；心理声学经典实验（Delayed Auditory Feedback, DAF，Lee 1950）证明，一旦自己说话的听觉反馈延迟超过 **$50\text{–}100\text{ ms}$**，哪怕是健康人也会立刻出现严重的口吃、语速停滞与元音拖长（Speech Jamming Effect）！
现请你作为首席实时系统架构师，为一套 **1024 通道 @ $30\text{ kHz}$ 皮层内腹侧前中央回（vPrCG）实时闭环语音合成脑机接口** 设计全链路系统方案，硬性指标要求：**从皮层动作电位发放变化到患者床旁扬声器发出声波的端到端物理总延迟满足 $P_{99} \le 25.0\text{ ms}$！**
请给出：
1. 精确到毫秒的 **全链路 7 段延迟预算分配表（Latency Budget Breakdown，总和 $\le 25.0\text{ ms}$）**；
2. 为什么此时绝不能再用常规 $50\text{ ms}$ 帧步长的非流式双向 Transformer 或普通操作系统 PulseAudio/蓝牙耳机输出音频？（给出具体的流式因果模型步长与 Linux ALSA / JACK 声卡硬件周期配置参数）；
3. 如何改造 Day 5 的光电二极管测试台，搭建一套针对**“电生理输入 $\rightarrow$ 扬声器声波输出”**的纯物理声电硬件回环验收台架？
