# 第 6 周 · Day 4 讲义：防泄露模块化脑电解码 SDK 软件架构设计与准在线流回放引擎

> **预计学习时间**：2.0 小时（讲义精读 90 分钟 + 架构接口设计习题 30 分钟）  
> **前置基础**：面向对象与接口契约设计（SOLID 原则、状态机模式）、环形缓冲区（Ring Buffer）、Day 1–3 防泄露与因果滤波原理  
> **核心工程参考**：Schalk et al. (2004), *IEEE TBME (BCI2000 Architecture)*; Kothe et al. (2025), *Imaging Neuroscience (Lab Streaming Layer, LSL)*; Pedregosa et al. (2011), *JMLR (scikit-learn API design)*.

---

## 一、核心软件工程哲学：用类型与 API 契约让“信息泄露”在编译/调用期彻底不可能发生！

在 Day 1 中，我们剖析了脑电研究中的五大信息泄露死罪。一个初级团队解决信息泄露的方式是贴满“禁止事项备忘录”，靠人工 Code Review 盯防实习生有没有写错切片下标；而**一个成熟的工业级 BCI 算法平台团队（如 BCI2000、BrainFlow / NeuroPype 或头部脑机企业的内部 Decoder SDK），则是通过软件架构与 API 签名设计，从物理结构上剥夺算法接触未来数据的可能性（Leak-Proof by Construction）！**

### 为什么 `scikit-learn` 的 `fit(X, y)` / `predict(X_test)` 接口对在线 BCI 仍不够安全？
在离线表格数据中，`clf.predict(X_test)` 一次性接收完整测试集矩阵 `X_test`（形状为 `(N_test, C, T)`）。只要这个三维大数组整体传入了某自定义 `Transformer.transform(X_test)` 方法内部，开发者随时可能在里面写出：
```python
# ⚠️ 潜伏在自定义 sklearn Transformer.transform(X) 内部的转导式超前偷看 Bug！
def transform(self, X):  # X 形状为 (200, 16, 500)，包含了测试集全部 200 个未来试次！
    R_mean = np.mean([x @ x.T for x in X], axis=0)   # 瞬间偷看了未来 30 分钟的所有测试试次！
    ...
```
更严重的是，离线三维试次张量完全掩盖了真实在线系统中的**连续时间边界、数据包碎片到达（Chunking）、试次间长达数秒至数分钟的空闲静息期（Inter-Trial Idle State），以及每次误触发后的系统不应期（Cooldown / Refractory State）**！

---

## 二、工业级防泄露解码 SDK 的“三平面分离（Three-Plane Separation）”架构

一套可直接同时服务于“离线严谨基准评测”与“实机在线闭环产品”的现代 BCI 解码 SDK，应当严格划分为三个职责正交的架构平面：

```mermaid
classDiagram
    class CalibrationDataset {
        +ndarray raw_continuous_c_by_t
        +float sfreq_hz
        +list~str~ channel_names
        +list~EventMarker~ events
    }

    class FrozenModelArtifact {
        <<Immutable Dataclass>>
        +str schema_version
        +tuple~str~ expected_channels
        +float expected_sfreq_hz
        +ndarray filter_sos_or_fir
        +ndarray spatial_weights_or_ref
        +ndarray classifier_w_and_b
        +str sha256_checksum
    }

    class OfflineTrainer {
        +fit(dataset: CalibrationDataset) FrozenModelArtifact
    }

    class StatefulStreamDecoder {
        -RingBuffer _ring_buf
        -FilterState _zi_state
        -CausalCovarianceTracker _ea_tracker
        -DebounceStateMachine _fsm
        +reset_session_state() void
        +process_stream_chunk(chunk_c_by_k: ndarray, ts_ns: int) Optional~DecodeOutput~
    }

    class PseudoOnlineReplayEngine {
        +run_replay(raw_stream, ground_truth_events, decoder: StatefulStreamDecoder, chunk_ms: float) ReplayReport
    }

    CalibrationDataset --> OfflineTrainer : 1. 仅历史校准集可见
    OfflineTrainer --> FrozenModelArtifact : 2. 导出只读冻结权重包
    FrozenModelArtifact --> StatefulStreamDecoder : 3. 构造纯因果流实例
    PseudoOnlineReplayEngine --> StatefulStreamDecoder : 4. 按 20ms 碎片逐包喂入 (未来数据物理不可见!)
```

### 1. 第一平面：离线校准训练器（`OfflineTrainer`）与不可变模型工件（`FrozenModelArtifact`）
- `OfflineTrainer.fit(...)` 仅接收切分点 $T_{\text{cal}}$ 之前的历史校准数据，完成带通滤波、OAS 收缩协方差估计、CSP / 黎曼参考点 $C_{\text{ref}}^{-1/2}$ 求解与分类超平面训练。
- 训练一旦结束，所有学到的参数被序列化封装进**完全只读、不可变（`@dataclass(frozen=True)`）的 `FrozenModelArtifact` 值对象**中，并强制绑定**硬件契约元数据（通道名称顺序列表 `expected_channels`、采样率 `expected_sfreq_hz`、输入物理量纲 `unit="uV"`）**！
  > **工程救命细节**：在医院或跨团队协作中，最常见的低级线上故障是训练时通道顺序为 `["C3", "Cz", "C4"]`，而上线采集端改成了 `["C4", "Cz", "C3"]`——空间滤波器瞬间把左右手完全判反！在 SDK 初始化握手时强制校验通道名元组哈希，能在开机第 $0.001\text{ s}$ 当场抛出明确异常阻止医疗事故！

### 2. 第二平面：纯因果流式解码内核（`StatefulStreamDecoder.process_stream_chunk`）
注意它的唯一核心在线入口签名：
```python
def process_stream_chunk(
    self,
    chunk_c_by_k: np.ndarray,   # 形状严格固定为 (n_channels, k_samples)，例如 250Hz 下 20ms 包仅为 (16, 5)！
    packet_end_ts_ns: int,      # 当前微数据包最后一个采样点的硬件单调时间戳（纳秒）
) -> Optional[DecodePacket]:
```
请细品这个接口设计的精妙之处：
- **从根源断绝未来泄露**：无论你的算法内部写了多复杂的预处理、滤波、特征归一化还是在线域适应，在時刻 $t$ 被调用时，**内存里根本不存在 $t + 20\text{ ms}$ 之后的任何采样点，也根本不存在任何测试标签 `y_test` 参数**！任何试图调用 `filtfilt` 或偷看全测试集均值的代码连写都写不出来！
- **内置四大状态机组件**：
  1. **状态保持因果滤波器（Stateful Causal Filter）**：对刚到达的 `(C, 5)` 微块立即执行 `sosfilt(sos, chunk, zi=self._zi)` 更新 `_zi`，输出滤波后微块并写入环形缓冲区；
  2. **定长覆盖环形缓冲区（Pre-allocated Circular RingBuffer）**：维护最近 $T_{\text{win}}$（如 $2.0\text{ s} = 500$ 点）的滑动历史视图。每累计满一个推理步长 `stride_samples`（例如每 $100\text{ ms} = 25$ 点触发一次推理），零拷贝（或轻量双缓冲拼接）提取最新 `(C, 500)` 因果窗；
  3. **带伪迹门控的因果无监督对齐器（Artifact-Gated Causal Adapter）**：
     > **[!IMPORTANT] 工业在线自适应的核心保命机制——伪迹门控冻结（Artifact Gatekeeper）！**  
     > 在离线干净试次上，递推更新 $\bar{R}_t = (1-\alpha)\bar{R}_{t-1} + \alpha C_t$ 顺风顺水。但在真实在线流中，受试者突然打了个喷嚏或伸手挠头，单窗峰值飙到 $800\,\mu\text{V}$，协方差矩阵 $C_t$ 范数瞬间暴涨 **10,000 倍**！如果无脑把它融合进运行平均 $\bar{R}_t$，白化矩阵 $\bar{R}_t^{-1/2}$ 会当场坍缩畸变，并在随后几十秒内把正常脑电全部压扁废掉！  
     > **标准工程实现**：在更新 $\bar{R}_t$ 之前必须设立双门限守卫——若单窗峰峰值 $\text{PTP}(X_t) > V_{\text{max}}$（如 $150\,\mu\text{V}$）或与当前几何中心的黎曼距离 $\delta_R(\bar{R}_{t-1}, C_t) > z_{\text{th}}$（如 $3.5\sigma$，即黎曼土豆检测器 **Riemannian Potato**, Barachant et al., 2013！），**立即标记该窗口为 `ARTIFACT_REJECTED`：既不输出控制动作，也严禁污染更新 $\bar{R}_t$ 状态池！**
  4. **后处理平滑与不应期有限状态机（Post-Processing Debounce & Cooldown FSM）**：负责将高频含噪帧级概率转化为平稳可靠的离散控制事件或连续平滑速度。

---

## 三、第三平面：`PseudoOnlineReplayEngine`（准在线流回放评测竞技场）设计蓝图

为什么很多离线指标很高的算法一上真机就疯狂误触发？因为离线评测只把标好起止点的 `[t_cue + 0.5s, t_cue + 2.5s]` 纯净任务片段喂给分类器，却从来没测试过分类器在**提示音之间的空闲休息期、受试者眨眼期以及任务切换过渡边缘**会干出什么蠢事！

在任何算法获批进入昂贵的真人在线戴帽测试之前，必须先通过 **`PseudoOnlineReplayEngine`（准在线流回放评测引擎）** 的地狱级回放考核：

```mermaid
sequenceDiagram
    participant REC as 连续多小时原始脑电文件 (EDF/BDF/XDF)
    participant ENG as PseudoOnlineReplayEngine (仿真硬件时钟源)
    participant SDK as StatefulStreamDecoder (黑盒待测算法)
    participant AUD as ForensicAuditor (因果事件计分裁判)

    loop 每 Δt = 20 ms 步进 (严格隐藏全部事件标签!)
        REC->>ENG: 读取切片 raw[:, ptr : ptr+5] 与时间戳 ts_ns
        ENG->>SDK: process_stream_chunk(chunk, ts_ns) [计时开始]
        SDK-->>ENG: 返回 DecodePacket(prob, state, action) [计时结束: 记录 latency_us]
        ENG->>AUD: 提交 (ts_ns, action, latency_us)
    end
    REC->>AUD: 回放结束后单独揭晓真实时间轴标签 GroundTruthEvents
    AUD-->>ENG: 汇总输出：任务窗命中率 · 空闲期 FP/min · 触发响应延迟 · P99 计算耗时
```

### 准在线回放竞技场输出的四大实战硬指标（远超单一 Accuracy！）
1. **事件级有效命中率（Event-Level True Positive Rate / Hit Accuracy）**：在真实任务提示开启后的有效响应时间窗 $[t_{\text{onset}}, t_{\text{onset}} + T_{\text{deadline}}]$ 内，状态机是否成功锁定并触发了正确的目标动作？
2. **空闲期每分钟虚警率（Idle False Positives per Minute, $\text{FP/min}$）**：在所有非任务空闲区间（Inter-Trial Intervals + 专门录制的睁闭眼、咀嚼、转头、看视频基线段）内，系统平均每分钟发生了多少次误触发？
3. **行为检测潜伏期（Behavioral Detection Latency, $\text{ms}$）**：从真实事件起点 $t_{\text{onset}}$ 到解码器首次稳定发出正确控制指令的时间差 $\Delta t_{\text{detect}} = t_{\text{trigger}} - t_{\text{onset}}$（直接决定用户感觉系统“跟手”还是“粘滞”！）。
4. **丢包与时钟抖动鲁棒性（Packet-Drop & Jitter Resilience）**：回放引擎可主动注入 $0.5\%$ 的蓝牙丢包（用零阶保持或线性插值补包）或 $\pm 5\text{ ms}$ 时间戳抖动，检验 SDK 内部环形缓冲区与滤波器状态是否会发生崩溃或相位错位。

---

## 四、干净简洁的生产级接口参考骨架（Python 3 类型注解规范）

下面给出你在实际工程项目中可以直接复用的核心 SDK 接口契约模板：

```python
from dataclasses import dataclass
from enum import Enum, auto
from typing import Optional, Protocol, Tuple
import numpy as np


class DecoderState(Enum):
    IDLE = auto()              # 空闲监听态
    ACCUMULATING = auto()      # 概率越过初级门限，驻留确认中 (Dwell-time debouncing)
    TRIGGERED = auto()         # 确认触发控制指令！
    COOLDOWN = auto()          # 触发后锁定不应期 (防止同一动作连发多次)
    ARTIFACT_MUTED = auto()    # 检测到眨眼/运动大伪迹，临时静音保护


@dataclass(frozen=True)
class DecodePacket:
    timestamp_ns: int
    state: DecoderState
    predicted_class: Optional[int]   # 仅在 TRIGGERED 或同步输出时非空
    class_probabilities: Tuple[float, ...]
    is_artifact: bool


class CausalStreamDecoderProtocol(Protocol):
    """所有算法研究员交付上线模型必须实现的唯一强制流接口。"""

    @property
    def expected_channels(self) -> Tuple[str, ...]: ...

    @property
    def expected_sfreq_hz(self) -> float: ...

    def reset_stream_state(self) -> None:
        """清空滤波器寄存器 zi、环形缓冲区与在线自适应协方差池（切换新受试者或重连时调用）。"""
        ...

    def process_stream_chunk(
        self, chunk_c_by_k: np.ndarray, packet_end_ts_ns: int
    ) -> Optional[DecodePacket]:
        """接收 (C, K) 实时微数据包，严禁任何跨未来包访问，在微秒预算内返回因果解码包。"""
        ...
```

### 驻留消抖与冷却状态机（$M$-of-$N$ Dwell + Cooldown）的核心工程价值
假设分类器每 $100\text{ ms}$（$10\text{ Hz}$）滑动输出一次预测概率 $p_t \in [0, 1]$：
- 若单帧直接按 $p_t > 0.7$ 触发：哪怕空闲期单帧假阳性率只有 $1\%$，每秒输出 10 帧也意味着平均每 $10\text{ 秒}$ 就会误触发一次（高达 $6\text{ FP/min} = 360\text{ FP/h}$！），且一次真实的 $2\text{ s}$ 运动想象会连珠炮似地重复触发 15 次动作！
- 引入**双门限驻留 + 冷却状态机**：
  1. 只有最近连续 $N = 5$ 个滑动帧（横跨 $0.5\text{ s}$）中有至少 $M = 4$ 帧满足 $p_t \ge \tau_{\text{high}}$（如 $0.75$）且未被伪迹静音时，状态才跃迁至 `TRIGGERED` 发出**唯一一次**脉冲指令；
  2. 一旦触发，立即进入时长 $\tau_{\text{cooldown}} = 1.5\text{ s}$ 的 `COOLDOWN` 锁定态，期间只更新底层滤波器与无监督协方差状态，屏蔽重复触发，直至期满且概率回落至 $\tau_{\text{low}}$（迟滞比较器施密特触发器原理 Schmitt Trigger！）以下才恢复 `IDLE`！

> 💡 **求职项目灵感火花（Portfolio Spark）**：  
> **打造全栈旗舰项目「BCI-Arena（脑机准在线流回放评测竞技场）」！**  
> 构建一个基于 FastAPI + WebSocket（或纯本地 CLI 仪表盘）的“准在线流式脑电评测靶场”：服务端加载任意公开连续脑电文件（如 BCI Competition IV-2a 原始连续 `.gdf` 流），严格按真实物理速率（或 $10\times$ 加速仿真模式）以 $20\text{ ms}$ 微数据包向参赛解码容器推送字节流，完全隐匿标签；参赛算法只能实现上述 `process_stream_chunk` 接口实时回传指令；竞技场后台实时绘制动态排行榜（综合对比命中率、空闲期 $\text{FP/h}$、检测潜伏期与 P99 微秒耗时）！在面试 BCI 软件平台架构岗或算法工程岗时，展示这套系统级架构思维会直接让你脱颖而出！

---

## 五、Day 4 课后练习指引

请前往 [Week06_Daily_Exercises.md](../exercises/Week06_Daily_Exercises.md) 完成 **Day 4 习题组（Q4.1 – Q4.3）**：
- **Q4.1【零拷贝环形缓冲区（Circular RingBuffer）边界索引推演与编码】**：手写无内存泄漏的定长双倍镜像/模运算环形缓冲区，并证明其在任意碎片大小 $K$ 到达时的时间复杂度。
- **Q4.2【伪迹污染在线 EA 协方差的灾难放大定量证明】**：推演单个 $600\,\mu\text{V}$ 眨眼窗口混入在线均值协方差 $\bar{R}_t$ 后对特征值谱条件数与白化增益的破坏幅度，并设定黎曼距离门控阈值。
- **Q4.3【施密特迟滞驻留状态机（Schmitt-Dwell FSM）单元测试设计】**：编写覆盖“瞬态单帧毛刺”、“真实持续意图”、“连发防抖冷却”与“伪迹打断”四种边界时序波形的完整状态转移测试。
