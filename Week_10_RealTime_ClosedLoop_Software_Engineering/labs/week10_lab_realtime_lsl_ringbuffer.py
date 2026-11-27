#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BCI-Research · Week 10 综合系统工程基准实验脚本 (week10_lab_realtime_lsl_ringbuffer.py)
=======================================================================================
面向 EE + SWE 工程师的三大毫秒/微秒级实时闭环软件工程核心基准验证：
  实验 1：毫伏级直流偏置下 float32 朴素在线方差的灾难性相消（负方差 / NaN 崩溃）
          vs. Chan-Welford 分块递推归一化 + 双倍镜像零拷贝环形缓冲区 (MB/s 吞吐压测)
  实验 2：1 小时（3600 s）多模态 LSL 四时间戳时钟同步全链路仿真器
          （+75 ppm 晶振频偏累积 270 ms 漂移 + 最高 25 ms 局域网非对称排队尖峰
           -> NTP 四时间戳探测 + Min-RTT 分位数滤波 + 中心化在线线性回归实现 < 0.15 ms RMS 精度）
  实验 3：BRAND 风格四节点实时流式解码管线 5000 帧 (10 ms 步长) 微秒级延迟剖析
          （Source 镜像环写入 -> 多通道状态保持 DF2T SOS 滤波 -> 零拷贝窗频带能量与 Welford 标准化
           -> 稳态循环速度解码器，输出精确 P50 / P95 / P99 / Max 尾延迟账本）

运行依赖：仅需 Python 3 标准库 + numpy（零 scipy/matplotlib 强依赖；若已装 matplotlib 自动出图）
"""

from __future__ import annotations

import gc
import math
import time
from pathlib import Path
from typing import Dict, Tuple
import numpy as np


# =============================================================================
# 模块一：双倍镜像零拷贝环形缓冲区 & Chan-Welford 在线数值稳定归一化器
# =============================================================================

class MirroredRingBuffer:
    """
    双倍容量镜像环形缓冲区 (Double-Mapped / Mirrored Circular Ring Buffer)
    关键内存布局洞察：采用列主序 Fortran-Order 预分配 (n_channels, 2 * capacity)
    （等价于 C-Order 的采样帧交织布局 (2 * capacity, n_channels)），使得每一时刻 t 的全部 C 个通道
    在物理 RAM 中紧密相邻！
      - 每次写入位置 p..p+m 时，仅需两次整块连续物理内存 memcpy（左半区与右镜像区）；
      - 任意时刻读取最近 win_len (<= capacity) 个样本，返回的二维切片在物理 RAM 中是**一整块完全
        无间隙的连续字节块** (F_CONTIGUOUS=True, 其转置 .T 为 C_CONTIGUOUS=True)，实现真正的 O(1) 零拷贝视图！
    """

    def __init__(self, n_channels: int, min_capacity: int, dtype: np.dtype = np.float32) -> None:
        # 向上取整为 2 的整数次幂，用单周期按位与 (& mask) 替代慢速整数取模 (%)
        pow2_cap = 1 << (min_capacity - 1).bit_length()
        self.n_channels = int(n_channels)
        self.capacity = int(pow2_cap)
        self.mask = self.capacity - 1
        self.dtype = np.dtype(dtype)
        self._buf = np.zeros((self.n_channels, 2 * self.capacity), dtype=self.dtype, order="F")
        self.total_written = 0

    def push_chunk(self, chunk: np.ndarray) -> None:
        """追加写入形状为 (n_channels, m) 的采样块，全程零堆内存分配"""
        m = chunk.shape[1]
        if m >= self.capacity:
            chunk = chunk[:, -self.capacity:]
            m = self.capacity

        head = self.total_written & self.mask
        end = head + m
        if end <= self.capacity:
            # 未跨越单区右边界：左半区与右镜像区各做一次连续区间赋值
            self._buf[:, head:end] = chunk
            self._buf[:, head + self.capacity:end + self.capacity] = chunk
        else:
            # 跨越右边界：拆分为两段连续写入并同步更新镜像区
            first = self.capacity - head
            second = m - first
            self._buf[:, head:self.capacity] = chunk[:, :first]
            self._buf[:, self.capacity:self.capacity + second] = chunk[:, first:]
            self._buf[:, head + self.capacity:2 * self.capacity] = chunk[:, :first]
            self._buf[:, 0:second] = chunk[:, first:]

        self.total_written += m

    def get_latest_view(self, win_len: int) -> np.ndarray:
        """O(1) 零拷贝返回最近 win_len 个样本的连续内存视图，形状 (n_channels, win_len)"""
        if win_len > self.capacity or win_len > self.total_written:
            raise ValueError("Requested window exceeds capacity or available samples.")
        head = self.total_written & self.mask
        stop = head + self.capacity
        start = stop - win_len
        return self._buf[:, start:stop]


class NaiveFloat32RunningStats:
    """反面教材：在 float32 精度下用 E[X^2] - (E[X])^2 维护累积均值与方差"""

    def __init__(self, n_channels: int) -> None:
        self.n = np.int64(0)
        self.sum_x = np.zeros(n_channels, dtype=np.float32)
        self.sum_x2 = np.zeros(n_channels, dtype=np.float32)

    def update(self, chunk_f32: np.ndarray) -> None:
        self.sum_x = (self.sum_x + np.sum(chunk_f32, axis=1, dtype=np.float32)).astype(np.float32)
        self.sum_x2 = (
            self.sum_x2 + np.sum(chunk_f32 * chunk_f32, axis=1, dtype=np.float32)
        ).astype(np.float32)
        self.n += chunk_f32.shape[1]

    def variance(self) -> np.ndarray:
        inv_n = np.float32(1.0 / float(self.n))
        mean = (self.sum_x * inv_n).astype(np.float32)
        mean_sq = (self.sum_x2 * inv_n).astype(np.float32)
        return (mean_sq - mean * mean).astype(np.float32)


class ChanWelfordRunningStats:
    """
    工业级数值稳定在线统计器：Chan et al. (1979) 向量化分块合并 Welford 算法
    即使输入为带 +100 mV (10^5 uV) 直流偏置的 float32 数据流，内部先中心化求残差并用 float64 维护
    (mean, M2)，彻底免疫灾难性浮点相消！
    """

    def __init__(self, n_channels: int, eps: float = 1e-8) -> None:
        self.n = 0
        self.mean = np.zeros(n_channels, dtype=np.float64)
        self.m2 = np.zeros(n_channels, dtype=np.float64)
        self.eps = float(eps)

    def update(self, chunk: np.ndarray) -> None:
        m = int(chunk.shape[1])
        if m == 0:
            return
        x64 = chunk.astype(np.float64, copy=False)
        chunk_mean = np.mean(x64, axis=1)
        centered = x64 - chunk_mean[:, None]
        chunk_m2 = np.sum(centered * centered, axis=1)

        if self.n == 0:
            self.mean[:] = chunk_mean
            self.m2[:] = chunk_m2
            self.n = m
        else:
            n_new = self.n + m
            delta = chunk_mean - self.mean
            self.mean += delta * (m / n_new)
            self.m2 += chunk_m2 + (delta * delta) * (self.n * m / n_new)
            self.n = n_new

    def variance(self, ddof: int = 0) -> np.ndarray:
        denom = max(1, self.n - ddof)
        return self.m2 / float(denom)

    def normalize_vec(self, feat: np.ndarray) -> np.ndarray:
        std = np.sqrt(self.variance(ddof=0) + self.eps)
        return (feat - self.mean) / std


class ArtifactGatedEWMStats:
    """面向 7x24 小时慢漂移追踪的带伪迹门控指数加权在线归一化器 (EWMA / EWMVar)"""

    def __init__(self, dim: int, alpha: float = 0.005, gate_z: float = 8.0, eps: float = 1e-8) -> None:
        self.alpha = float(alpha)
        self.gate_z = float(gate_z)
        self.eps = float(eps)
        self.initialized = False
        self.mean = np.zeros(dim, dtype=np.float64)
        self.var = np.ones(dim, dtype=np.float64)

    def normalize_and_update(self, x: np.ndarray, out: np.ndarray | None = None) -> np.ndarray:
        x64 = np.asarray(x, dtype=np.float64)
        if not self.initialized:
            self.mean[:] = x64
            self.var.fill(225.0)
            self.initialized = True
            if out is None:
                return np.zeros_like(x64)
            out.fill(0.0)
            return out

        inv_std = 1.0 / np.sqrt(self.var + self.eps)
        delta = x64 - self.mean
        if out is None:
            z = delta * inv_std
        else:
            np.multiply(delta, inv_std, out=out)
            z = out

        # 仅在未触发大幅度伪迹门控时更新统计量，防止电刺激或脱落伪迹撑爆方差
        valid = np.abs(z) < self.gate_z
        if np.all(valid):
            a = self.alpha
            self.mean += a * delta
            self.var = (1.0 - a) * (self.var + a * (delta * delta))
        else:
            a = self.alpha
            self.mean[valid] += a * delta[valid]
            self.var[valid] = (1.0 - a) * (self.var[valid] + a * (delta[valid] * delta[valid]))
        return z


def run_experiment_1() -> Dict[str, float]:
    """实验 1：验证毫伏直流偏置下 float32 朴素方差崩溃 vs Welford 精度 + 环形缓冲吞吐压测"""
    rng = np.random.default_rng(20261001)
    n_ch = 64
    fs_hz = 1000.0
    duration_sec = 10.0
    n_total = int(fs_hz * duration_sec)  # 10,000 samples
    chunk_len = 10                       # 10 ms per chunk
    dc_offset_uv = 100_000.0             # +100 mV = 10^5 uV 半电池直流偏置
    true_eeg_std_uv = 15.0               # 15 uV RMS 脑电信号 (真实方差 = 225.0 uV^2)

    # 构造 64 通道带微弱通道间差异 (+100 mV 附近) 的真实感 float32 原始流
    ch_offsets = dc_offset_uv + np.linspace(-500.0, 500.0, n_ch)
    t = np.arange(n_total, dtype=np.float64) / fs_hz
    alpha_wave = (15.0 * math.sqrt(2.0) * 0.6) * np.sin(2.0 * math.pi * 10.0 * t)[None, :]
    broadband = rng.normal(0.0, 12.0, size=(n_ch, n_total))
    # 缩放到精确目标样本标准差 15.0 uV
    ac_zero_mean = alpha_wave + broadband
    ac_zero_mean -= np.mean(ac_zero_mean, axis=1, keepdims=True)
    ac_zero_mean *= true_eeg_std_uv / np.std(ac_zero_mean, axis=1, keepdims=True)
    raw_f32 = (ch_offsets[:, None] + ac_zero_mean).astype(np.float32)

    # 以 float64 全量中心化方差作为黄金真值
    gt_var = np.var(raw_f32.astype(np.float64), axis=1)

    # 1A. 单窗口 (500 ms = 500 点) 内的 float32 朴素方差误差与负方差比例
    win_f32 = raw_f32[:, :500]
    gt_win_var = np.var(win_f32.astype(np.float64), axis=1)
    naive_win_mean = np.mean(win_f32, axis=1, dtype=np.float32)
    naive_win_ex2 = np.mean(win_f32 * win_f32, axis=1, dtype=np.float32)
    naive_win_var = (naive_win_ex2 - naive_win_mean * naive_win_mean).astype(np.float32)

    # 1B. 10 秒流式逐块更新 (1000 个 10ms 块)：朴素累积 vs Chan-Welford
    naive_stream = NaiveFloat32RunningStats(n_ch)
    welford_stream = ChanWelfordRunningStats(n_ch)
    for start in range(0, n_total, chunk_len):
        ck = raw_f32[:, start:start + chunk_len]
        naive_stream.update(ck)
        welford_stream.update(ck)

    naive_var_10s = naive_stream.variance()
    welford_var_10s = welford_stream.variance(ddof=0)

    neg_win_count = int(np.sum(naive_win_var <= 0.0))
    neg_10s_count = int(np.sum(naive_var_10s <= 0.0))
    naive_win_rel_err_pct = float(np.mean(np.abs(naive_win_var - gt_win_var) / gt_win_var) * 100.0)
    naive_10s_rel_err_pct = float(np.mean(np.abs(naive_var_10s - gt_var) / gt_var) * 100.0)
    welford_rel_err_pct = float(np.mean(np.abs(welford_var_10s - gt_var) / gt_var) * 100.0)

    # 1C. 零分配双倍镜像环形缓冲区 vs np.concatenate 滑动窗口吞吐率压测
    # 采用 64 通道、窗口 500 样本 (float32)，连续推入并读取 20,000 个 10ms 块
    n_iters = 20_000
    win_samples = 500
    bench_chunk = np.asfortranarray(raw_f32[:, :chunk_len])
    bytes_pushed_per_iter = n_ch * chunk_len * 4  # 新入站净数据字节
    bytes_window_per_iter = n_ch * win_samples * 4  # 每次读取的滑动窗口字节 (128 KB)

    ring = MirroredRingBuffer(n_channels=n_ch, min_capacity=win_samples, dtype=np.float32)
    # 预填充
    for _ in range(win_samples // chunk_len):
        ring.push_chunk(bench_chunk)

    t0 = time.perf_counter()
    for _ in range(n_iters):
        ring.push_chunk(bench_chunk)
        view = ring.get_latest_view(win_samples)
    t_ring = time.perf_counter() - t0
    assert view.flags["F_CONTIGUOUS"] and view.T.flags["C_CONTIGUOUS"], "View must be single-block contiguous in RAM!"
    assert np.shares_memory(view, ring._buf), "MirroredRingBuffer must return a zero-copy view!"

    # 对比 np.concatenate 写法
    concat_buf = np.zeros((n_ch, win_samples), dtype=np.float32)
    t0 = time.perf_counter()
    for _ in range(n_iters):
        concat_buf = np.concatenate([concat_buf[:, chunk_len:], bench_chunk], axis=1)
    t_concat = time.perf_counter() - t0

    # 有效窗口流吞吐率 (以每次迭代交付给下游算子的连续窗口字节数计, MB = 10^6 Bytes)
    ring_window_mbps = (n_iters * bytes_window_per_iter / 1e6) / t_ring
    ring_ingest_mbps = (n_iters * bytes_pushed_per_iter / 1e6) / t_ring
    concat_window_mbps = (n_iters * bytes_window_per_iter / 1e6) / t_concat
    speedup = t_concat / t_ring

    print("=" * 78)
    print("[实验 1] 毫伏直流偏置 float32 灾难性相消 vs. Chan-Welford & 零分配镜像环形缓冲")
    print("-" * 78)
    print(f"  输入信号规格           : {n_ch} 通道 @ {fs_hz:.0f} Hz, DC = +{dc_offset_uv/1e3:.1f} mV, 真值方差 = {np.mean(gt_var):.4f} uV^2")
    print(f"  [500ms 单窗朴素 float32]: 均值估计方差 = {np.mean(naive_win_var):10.2f} uV^2 | 相对误差 = {naive_win_rel_err_pct:8.2f}% | <=0 崩溃通道 = {neg_win_count}/{n_ch}")
    print(f"  [10s 累积朴素 float32]  : 均值估计方差 = {np.mean(naive_var_10s):10.2f} uV^2 | 相对误差 = {naive_10s_rel_err_pct:8.2f}% | <=0 崩溃通道 = {neg_10s_count}/{n_ch}")
    print(f"  [10s Chan-Welford 在线] : 均值估计方差 = {np.mean(welford_var_10s):10.4f} uV^2 | 相对误差 = {welford_rel_err_pct:8.6f}% | <=0 崩溃通道 = 0/{n_ch}")
    print(f"  [滑动窗吞吐压测 20k 帧] : np.concatenate 耗时 = {t_concat*1e3:6.2f} ms (有效窗口吞吐 {concat_window_mbps:8.1f} MB/s)")
    print(f"                           MirroredRingBuffer 耗时 = {t_ring*1e3:6.2f} ms (有效窗口吞吐 {ring_window_mbps:8.1f} MB/s, 入站写入 {ring_ingest_mbps:6.1f} MB/s)")
    print(f"                           零拷贝连续性核验 = PASS (F_CONTIGUOUS=True, shares_memory=True, 提速比 = {speedup:.2f}x)")

    return {
        "gt_var_mean": float(np.mean(gt_var)),
        "naive_win_rel_err_pct": naive_win_rel_err_pct,
        "neg_win_count": float(neg_win_count),
        "naive_10s_var_mean": float(np.mean(naive_var_10s)),
        "naive_10s_rel_err_pct": naive_10s_rel_err_pct,
        "neg_10s_count": float(neg_10s_count),
        "welford_var_mean": float(np.mean(welford_var_10s)),
        "welford_rel_err_pct": welford_rel_err_pct,
        "ring_time_ms": t_ring * 1e3,
        "concat_time_ms": t_concat * 1e3,
        "ring_window_mbps": ring_window_mbps,
        "ring_ingest_mbps": ring_ingest_mbps,
        "concat_window_mbps": concat_window_mbps,
        "speedup": speedup,
    }


# =============================================================================
# 模块二：Lab Streaming Layer (LSL) 四时间戳时钟同步与晶振漂移在线回归仿真器
# =============================================================================

class LSLClockSyncEstimator:
    """
    复刻 liblsl 核心时钟同步机制：
      1. 每轮突发发射 n_burst 个 NTP 四时间戳探测包 (t0, t1, t2, t3)，计算 RTT 与瞬时修正量 hat_delta；
      2. 最小 RTT 筛选 (Min-RTT Decile Filter)：仅保留该轮 RTT 最小的那颗探测点，滤除非对称排队尖峰；
      3. 在滑动历史窗口 (history_size 轮) 上执行时间中心化在线线性回归：
           t_host_est = t_device + a_hat + b_hat * (t_device - t_ref)
         同时精确消除数百秒初始表盘偏置与晶振百万分比 (ppm) 线性频偏斜率！
    """

    def __init__(self, history_size: int = 60) -> None:
        self.history_size = int(history_size)
        self.dev_times = np.zeros(self.history_size, dtype=np.float64)
        self.offsets = np.zeros(self.history_size, dtype=np.float64)
        self.count = 0
        self.write_pos = 0

        self.t_ref = 0.0
        self.a_hat = 0.0
        self.b_hat = 0.0

    def process_probe_burst(
        self, t0: np.ndarray, t1: np.ndarray, t2: np.ndarray, t3: np.ndarray
    ) -> Tuple[float, float]:
        """处理一轮突发探测包数组，返回被选中的最小 RTT (秒) 与对应偏置估计"""
        rtt = (t3 - t0) - (t2 - t1)
        delta_inst = 0.5 * ((t0 - t1) + (t3 - t2))

        # Min-RTT Filter: 选择最低 10% 分位（对于 10 个包即最小 RTT 包）
        best_idx = int(np.argmin(rtt))
        best_t_dev = 0.5 * (t1[best_idx] + t2[best_idx])
        best_delta = float(delta_inst[best_idx])
        best_rtt = float(rtt[best_idx])

        self.dev_times[self.write_pos] = best_t_dev
        self.offsets[self.write_pos] = best_delta
        self.write_pos = (self.write_pos + 1) % self.history_size
        self.count = min(self.count + 1, self.history_size)

        self._fit_centered_linear_model()
        return best_rtt, best_delta

    def _fit_centered_linear_model(self) -> None:
        x = self.dev_times[:self.count]
        y = self.offsets[:self.count]
        if self.count == 1:
            self.t_ref = float(x[0])
            self.a_hat = float(y[0])
            self.b_hat = 0.0
            return

        t_ref = float(np.mean(x))
        dx = x - t_ref
        dy = y - float(np.mean(y))
        denom = float(np.dot(dx, dx))
        if denom > 1e-12:
            self.b_hat = float(np.dot(dx, dy) / denom)
        else:
            self.b_hat = 0.0
        self.a_hat = float(np.mean(y))
        self.t_ref = t_ref

    def map_to_host_time(self, t_device: np.ndarray | float) -> np.ndarray | float:
        return t_device + (self.a_hat + self.b_hat * (t_device - self.t_ref))


def run_experiment_2() -> Dict[str, float]:
    """实验 2：1 小时 (3600 s) 多模态 LSL 四时间戳协议抗 +75 ppm 漂移与 +25 ms 网络尖峰仿真"""
    rng = np.random.default_rng(20261002)

    session_sec = 3600.0            # 1 小时完整录制
    init_host_epoch_offset = 412.5  # 主机比采集板早开机 412.5 s: t_host = t_phys + 412.5
    crystal_ppm = +75.0             # 脑电放大器晶振偏快 +75 ppm (每小时走快 +270.0 ms!)
    crystal_rate = 1.0 + crystal_ppm * 1e-6

    # 局域网物理传输底噪：去程 0.15 ms，回程 0.15 ms (最小物理对称 RTT = 0.30 ms)
    base_oneway_sec = 0.00015
    probe_interval_sec = 5.0        # 每 5 s 执行一轮 LSL 时间同步突发探测
    probes_per_burst = 12           # 每轮发射 12 个轻量级 UDP 探测包

    def sample_asymmetric_lan_delays(n: int) -> np.ndarray:
        """
        模拟真实局域网/Wi-Fi 混合单向排队延迟：
          - 65% 概率处于轻载畅通态 (微秒级调度抖动 Exp(0.04 ms))
          - 35% 概率遭遇交换机突发/OS 抢占/无线信道退避，排队尖峰最高封顶至 +25.0 ms！
        """
        burst_mask = rng.random(n) < 0.35
        quiet_jitter = rng.exponential(scale=0.00004, size=n)
        spike_jitter = np.minimum(rng.exponential(scale=0.0065, size=n), 0.025)
        return base_oneway_sec + np.where(burst_mask, spike_jitter, quiet_jitter)

    sync_estimator = LSLClockSyncEstimator(history_size=60)  # 5 分钟滑动回归窗 (60 * 5s)
    unfiltered_offsets = []

    # 模拟每秒发生 1 次视觉闪烁事件 (共 3600 个测试事件)，检验实时因果在线映射误差
    event_phys_times = np.arange(0.5, session_sec, 1.0, dtype=np.float64)
    err_only_init_ms = np.zeros_like(event_phys_times)
    err_arrival_clock_ms = np.zeros_like(event_phys_times)
    err_naive_ntp_ms = np.zeros_like(event_phys_times)
    err_lsl_full_ms = np.zeros_like(event_phys_times)

    probe_schedule = np.arange(0.0, session_sec + 0.1, probe_interval_sec)
    probe_ptr = 0
    max_observed_spike_ms = 0.0

    # 开局 t=0 时刻先做首轮握手初始化
    for idx, t_phys in enumerate(event_phys_times):
        while probe_ptr < len(probe_schedule) and probe_schedule[probe_ptr] <= t_phys:
            tp = probe_schedule[probe_ptr]
            # 12 个探测包间隔 0.5 ms 依次发出
            t_send_phys = tp + np.arange(probes_per_burst) * 0.0005
            t0 = t_send_phys + init_host_epoch_offset

            d_fwd = sample_asymmetric_lan_delays(probes_per_burst)
            d_rev = sample_asymmetric_lan_delays(probes_per_burst)
            max_observed_spike_ms = max(
                max_observed_spike_ms,
                float(np.max(d_fwd - base_oneway_sec) * 1e3),
                float(np.max(d_rev - base_oneway_sec) * 1e3),
            )

            t_recv_dev_phys = t_send_phys + d_fwd
            t1 = t_recv_dev_phys * crystal_rate
            # 设备端中断响应驻留 ~20 us
            t_reply_dev_phys = t_recv_dev_phys + 0.00002
            t2 = t_reply_dev_phys * crystal_rate
            t3 = (t_reply_dev_phys + d_rev) + init_host_epoch_offset

            sync_estimator.process_probe_burst(t0, t1, t2, t3)
            # 对比组：不做 Min-RTT 筛选、不拟合斜率，直接对单轮全部探测包求均值
            naive_delta = float(np.mean(0.5 * ((t0 - t1) + (t3 - t2))))
            unfiltered_offsets.append(naive_delta)
            probe_ptr += 1

        # 真实主机事件时刻
        gt_t_host = t_phys + init_host_epoch_offset
        # 放大器端晶振打上的时间戳 (暂不含内部 ADC 延迟)
        t_dev_stamp = t_phys * crystal_rate
        # 数据包经非对称网络到达主机瞬间主机自己打 time.perf_counter() 的时间戳
        d_data_pkt = float(sample_asymmetric_lan_delays(1)[0])
        t_host_arrival = gt_t_host + d_data_pkt

        # 方案 1：仅在 t=0 对齐初始表盘偏置 (+412.5 s)，完全忽略晶振 +75 ppm 漂移
        est_init_only = t_dev_stamp + init_host_epoch_offset
        # 方案 2：直接采用数据包到达主机时刻打戳
        est_arrival = t_host_arrival
        # 方案 3：朴素未滤波 NTP 均值（无 Min-RTT 筛选，无线性斜率外推）
        est_naive_ntp = t_dev_stamp + unfiltered_offsets[-1]
        # 方案 4：完整 LSL (NTP 四时间戳 + Min-RTT 筛选 + 在线线性回归斜率补偿)
        est_lsl = float(sync_estimator.map_to_host_time(t_dev_stamp))

        err_only_init_ms[idx] = (est_init_only - gt_t_host) * 1e3
        err_arrival_clock_ms[idx] = (est_arrival - gt_t_host) * 1e3
        err_naive_ntp_ms[idx] = (est_naive_ntp - gt_t_host) * 1e3
        err_lsl_full_ms[idx] = (est_lsl - gt_t_host) * 1e3

    # 跳过前 15 秒冷启动斜率收敛期（3 轮探测后线性回归即完全锁定斜率），评估稳态 1 小时表现
    steady = event_phys_times >= 15.0
    rms_init_only = float(np.sqrt(np.mean(err_only_init_ms ** 2)))
    max_init_only = float(np.max(np.abs(err_only_init_ms)))

    rms_arrival = float(np.sqrt(np.mean(err_arrival_clock_ms ** 2)))
    max_arrival = float(np.max(np.abs(err_arrival_clock_ms)))

    rms_naive_ntp = float(np.sqrt(np.mean(err_naive_ntp_ms[steady] ** 2)))
    max_naive_ntp = float(np.max(np.abs(err_naive_ntp_ms[steady])))

    rms_lsl = float(np.sqrt(np.mean(err_lsl_full_ms[steady] ** 2)))
    p99_lsl = float(np.percentile(np.abs(err_lsl_full_ms[steady]), 99.0))
    max_lsl = float(np.max(np.abs(err_lsl_full_ms[steady])))

    # 反推在线线性回归估计出的晶振频偏 (ppm)：
    # t_host = (1 / crystal_rate) * t_dev + offset => b_hat ≈ (1 / crystal_rate) - 1 ≈ -ppm * 1e-6
    estimated_ppm = float((1.0 / (1.0 + sync_estimator.b_hat) - 1.0) * 1e6)

    # 演示 Kothe et al. (2025) 头号陷阱：若放大器内部含 6 ms ADS1299 Sinc3 + 16 ms FTDI 缓冲 = 22.0 ms
    unmeasured_hw_delay_ms = 22.0
    err_with_uncalibrated_hw_rms = float(np.sqrt(np.mean((err_lsl_full_ms[steady] + unmeasured_hw_delay_ms) ** 2)))

    print("\n" + "=" * 78)
    print("[实验 2] 1 小时 (3600 s) 多模态 LSL 四时间戳时钟同步与晶振漂移回归校准仿真")
    print("-" * 78)
    print(f"  仿真物理参数           : 初始时钟偏置 = +{init_host_epoch_offset:.1f} s | 放大器晶振频偏 = +{crystal_ppm:.1f} ppm | 实测最大单向网络排队尖峰 = +{max_observed_spike_ms:.2f} ms")
    print(f"  1. 仅初值对齐(忽略频偏) : 1h 末累积漂移 = +{max_init_only:7.2f} ms | 全程 RMS 误差 = {rms_init_only:7.2f} ms (SSVEP/ERP 彻底报废!)")
    print(f"  2. 主机收包打戳(无LSL)  : 最大排队尖峰误差 = +{max_arrival:7.2f} ms | 全程 RMS 误差 = {rms_arrival:7.2f} ms")
    print(f"  3. 朴素NTP均值(无筛选)  : 最大非对称误差   =  {max_naive_ntp:7.2f} ms | 稳态 RMS 误差 = {rms_naive_ntp:7.2f} ms")
    print(f"  4. 完整 LSL 同步管线    : 稳态 RMS 误差    =  {rms_lsl:7.4f} ms (< 0.15 ms 达标!) | P99 = {p99_lsl:.4f} ms | Max = {max_lsl:.4f} ms")
    print(f"  在线线性回归晶振反演   : 真值频偏 = +{crystal_ppm:.3f} ppm vs. LSL 回归估计值 = +{estimated_ppm:.3f} ppm")
    print(f"  [Kothe 2025 陷阱警示]  : 若未用硬件回环扣除 22.0 ms 内部 ADC+FTDI 延迟，即使 LSL 同步完美，物理潜伏期 RMS 误差仍高达 {err_with_uncalibrated_hw_rms:.2f} ms！")

    return {
        "max_init_only_ms": max_init_only,
        "rms_init_only_ms": rms_init_only,
        "max_arrival_ms": max_arrival,
        "rms_arrival_ms": rms_arrival,
        "rms_naive_ntp_ms": rms_naive_ntp,
        "rms_lsl_ms": rms_lsl,
        "p99_lsl_ms": p99_lsl,
        "max_lsl_ms": max_lsl,
        "estimated_ppm": estimated_ppm,
        "uncalibrated_hw_rms_ms": err_with_uncalibrated_hw_rms,
    }


# =============================================================================
# 模块三：多节点 BRAND 风格流式闭环管线与微秒级 P50/P95/P99 尾延迟剖析器
# =============================================================================

def design_bandpass_sos(f_low_hz: float, f_high_hz: float, fs_hz: float, n_sections: int = 2) -> np.ndarray:
    """设计级联二阶带通滤波器系数矩阵 SOS [n_sections, 6]"""
    f0 = math.sqrt(f_low_hz * f_high_hz)
    q = f0 / (f_high_hz - f_low_hz)
    w0 = 2.0 * math.pi * f0 / fs_hz
    alpha = math.sin(w0) / (2.0 * q)
    cos_w0 = math.cos(w0)
    a0 = 1.0 + alpha
    sec = np.array(
        [alpha / a0, 0.0, -alpha / a0, 1.0, (-2.0 * cos_w0) / a0, (1.0 - alpha) / a0],
        dtype=np.float64,
    )
    return np.tile(sec, (n_sections, 1))


def sosfilt_steady_zi_multich(sos: np.ndarray, x0_col: np.ndarray) -> np.ndarray:
    """计算多通道 DF2T 二阶节滤波器稳态初值 zi，形状 [n_sections, 2, n_channels]"""
    n_sec = sos.shape[0]
    n_ch = x0_col.shape[0]
    zi = np.zeros((n_sec, 2, n_ch), dtype=np.float64)
    x_ss = x0_col.astype(np.float64).copy()
    for s in range(n_sec):
        b0, b1, b2, _, a1, a2 = sos[s]
        y_ss = x_ss * ((b0 + b1 + b2) / (1.0 + a1 + a2))
        z2 = b2 * x_ss - a2 * y_ss
        z1 = b1 * x_ss - a1 * y_ss + z2
        zi[s, 0, :] = z1
        zi[s, 1, :] = z2
        x_ss = y_ss
    return zi


def sosfilt_df2t_multich_inplace(
    sos: np.ndarray, x_chunk: np.ndarray, zi: np.ndarray, out_buf: np.ndarray
) -> None:
    """
    沿通道维度全向量化的 Direct-Form II Transposed 多通道状态保持滤波器 (零内存分配就地写入 out_buf)
    x_chunk, out_buf: shape (n_channels, chunk_len)
    zi: shape (n_sections, 2, n_channels)，原地更新状态寄存器！
    """
    np.copyto(out_buf, x_chunk)
    n_sec = sos.shape[0]
    chunk_len = out_buf.shape[1]

    for s in range(n_sec):
        b0, b1, b2, _, a1, a2 = sos[s]
        z1 = zi[s, 0]  # 视图 shape (n_channels,)
        z2 = zi[s, 1]  # 视图 shape (n_channels,)
        for t_idx in range(chunk_len):
            xn = out_buf[:, t_idx]
            yn = b0 * xn + z1
            z1[:] = b1 * xn - a1 * yn + z2
            z2[:] = b2 * xn - a2 * yn
            out_buf[:, t_idx] = yn


def summarize_latency_us(lat_ns: np.ndarray) -> Dict[str, float]:
    lat_us = lat_ns.astype(np.float64) / 1000.0
    return {
        "mean": float(np.mean(lat_us)),
        "p50": float(np.percentile(lat_us, 50.0)),
        "p95": float(np.percentile(lat_us, 95.0)),
        "p99": float(np.percentile(lat_us, 99.0)),
        "max": float(np.max(lat_us)),
    }


def run_experiment_3() -> Dict[str, Dict[str, float]]:
    """
    实验 3：BRAND 风格四节点实时闭环管线 5000 个 10ms 实时周期延迟与尾部抖动剖析
      Node 1 (SourceIngest)   : 接收 64ch x 10 samples 原始数据包 (float64 转换缓冲)
      Node 2 (StatefulSOS)    : 四阶带通 (13-30 Hz Beta) 多通道状态继承 DF2T 因果滤波 + 推入双倍镜像环形缓冲
      Node 3 (FeatureWelford) : 零拷贝读取最近 250 ms (250 点) 连续窗 -> 对数频带功率 -> 带伪迹门控 EWM 标准化
      Node 4 (SteadyDecoder)  : 64->128 门控循环隐状态更新 + 线性速度读出头 + EMA 平滑输出二维光标速度
    """
    rng = np.random.default_rng(20261003)
    n_ch = 64
    fs_hz = 1000.0
    chunk_len = 10      # 10 ms tick (100 Hz 闭环控制帧率，实时截止期限 Deadline = 10,000 us)
    win_len = 250       # 250 ms 滑动功率窗
    n_warmup = 200      # 预热帧数 (消除首次页表分配与缓存冷启动毛刺)
    n_ticks = 5000      # 正式压测 5000 帧 (= 50 秒连续实时闭环)

    # 预先生成测试输入帧池（避免随机数生成耗时混入管线节点计时）
    total_frames = n_warmup + n_ticks
    raw_packets = (
        50_000.0 + rng.normal(0.0, 18.0, size=(total_frames, n_ch, chunk_len))
    ).astype(np.float32)

    # 初始化各节点静态状态与预分配缓冲区 (严格遵循零运行时堆分配纪律！)
    sos = design_bandpass_sos(13.0, 30.0, fs_hz, n_sections=2)
    zi = sosfilt_steady_zi_multich(sos, raw_packets[0, :, 0])
    ingest_buf = np.zeros((n_ch, chunk_len), dtype=np.float64)
    filt_buf = np.zeros((n_ch, chunk_len), dtype=np.float64)
    ring = MirroredRingBuffer(n_channels=n_ch, min_capacity=win_len, dtype=np.float64)
    # 预先喂满窗口长度
    for k in range(win_len // chunk_len):
        np.copyto(ingest_buf, raw_packets[k])
        sosfilt_df2t_multich_inplace(sos, ingest_buf, zi, filt_buf)
        ring.push_chunk(filt_buf)

    feat_buf = np.zeros(n_ch, dtype=np.float64)
    z_buf = np.zeros(n_ch, dtype=np.float64)
    normalizer = ArtifactGatedEWMStats(dim=n_ch, alpha=0.01, gate_z=8.0)

    # 稳态循环解码器权重 (64 维输入 -> 128 维隐状态 -> 2 维光标速度 [vx, vy])
    w_in = rng.normal(0.0, 1.0 / math.sqrt(n_ch), size=(128, n_ch))
    w_rec = rng.normal(0.0, 0.5 / math.sqrt(128), size=(128, 128))
    w_out = rng.normal(0.0, 1.0 / math.sqrt(128), size=(2, 128))
    h_state = np.zeros(128, dtype=np.float64)
    h_pre = np.zeros(128, dtype=np.float64)
    vel_ema = np.zeros(2, dtype=np.float64)
    vel_raw = np.zeros(2, dtype=np.float64)

    lat_n1 = np.zeros(n_ticks, dtype=np.int64)
    lat_n2 = np.zeros(n_ticks, dtype=np.int64)
    lat_n3 = np.zeros(n_ticks, dtype=np.int64)
    lat_n4 = np.zeros(n_ticks, dtype=np.int64)
    lat_e2e = np.zeros(n_ticks, dtype=np.int64)

    # 遵循 Day 4 Python 实时保命法则：先清理一代垃圾，随后在闭环试次期间冻结循环 GC！
    gc.collect()
    gc_was_enabled = gc.isenabled()
    gc.disable()
    try:
        for frame_idx in range(total_frames):
            pkt = raw_packets[frame_idx]

            t_start = time.perf_counter_ns()
            # Node 1: Source Packet Unpack & Cast
            np.copyto(ingest_buf, pkt)
            t1 = time.perf_counter_ns()

            # Node 2: Stateful Multi-Channel DF2T SOS Filter + Mirrored RingBuffer Push
            sosfilt_df2t_multich_inplace(sos, ingest_buf, zi, filt_buf)
            ring.push_chunk(filt_buf)
            t2 = time.perf_counter_ns()

            # Node 3: Zero-Copy 250ms Window Slice -> Log-Bandpower -> Gated EWM Z-Score
            win_view = ring.get_latest_view(win_len)
            np.einsum("ct,ct->c", win_view, win_view, out=feat_buf)
            feat_buf *= 1.0 / float(win_len)
            np.log(feat_buf + 1e-6, out=feat_buf)
            normalizer.normalize_and_update(feat_buf, out=z_buf)
            t3 = time.perf_counter_ns()

            # Node 4: Steady-State Recurrent Decoder + EMA Velocity Output
            np.dot(w_in, z_buf, out=h_pre)
            h_pre += w_rec @ h_state
            np.tanh(h_pre, out=h_state)
            np.dot(w_out, h_state, out=vel_raw)
            vel_ema *= 0.85
            vel_ema += 0.15 * vel_raw
            t4 = time.perf_counter_ns()

            if frame_idx >= n_warmup:
                k = frame_idx - n_warmup
                lat_n1[k] = t1 - t_start
                lat_n2[k] = t2 - t1
                lat_n3[k] = t3 - t2
                lat_n4[k] = t4 - t3
                lat_e2e[k] = t4 - t_start
    finally:
        if gc_was_enabled:
            gc.enable()

    stats = {
        "Node1_Source": summarize_latency_us(lat_n1),
        "Node2_StatefulSOS_RingPush": summarize_latency_us(lat_n2),
        "Node3_ZeroCopyFeat_Norm": summarize_latency_us(lat_n3),
        "Node4_RecurrentDecoder": summarize_latency_us(lat_n4),
        "Pipeline_EndToEnd": summarize_latency_us(lat_e2e),
    }

    deadline_us = 10_000.0
    p99_budget_pct = (stats["Pipeline_EndToEnd"]["p99"] / deadline_us) * 100.0
    overrun_count = int(np.sum((lat_e2e / 1000.0) > deadline_us))

    print("\n" + "=" * 78)
    print("[实验 3] BRAND 风格四节点流式解码管线微秒级延迟剖析 (5000 帧 @ 10 ms 实时步长)")
    print("-" * 78)
    print(f"  {'节点 / 链路名称':<30} | {'P50 (us)':>9} | {'P95 (us)':>9} | {'P99 (us)':>9} | {'Max (us)':>9}")
    print("-" * 78)
    for name, s in stats.items():
        print(f"  {name:<30} | {s['p50']:9.2f} | {s['p95']:9.2f} | {s['p99']:9.2f} | {s['max']:9.2f}")
    print("-" * 78)
    print(f"  10 ms (10,000 us) 硬截止期限占用率 (按 P99 计) = {p99_budget_pct:.3f}% | 超时丢帧次数 = {overrun_count}/{n_ticks}")
    print("=" * 78)

    return stats


def _try_save_optional_plot(exp2_res: Dict[str, float], exp3_res: Dict[str, Dict[str, float]]) -> None:
    """若用户本地安装了 matplotlib，自动在同目录输出高清汇总图；否则静默跳过"""
    try:
        import matplotlib.pyplot as plt  # type: ignore
    except ImportError:
        return

    out_path = Path(__file__).resolve().parent / "week10_lab_results.png"
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), dpi=150)

    methods = ["Init-Only\n(No Skew)", "Host Arrival\n(No Sync)", "Naive NTP\n(Unfiltered)", "Full LSL\n(Min-RTT+LR)"]
    rms_vals = [
        exp2_res["rms_init_only_ms"],
        exp2_res["rms_arrival_ms"],
        exp2_res["rms_naive_ntp_ms"],
        exp2_res["rms_lsl_ms"],
    ]
    axes[0].bar(methods, rms_vals, color=["#d9534f", "#f0ad4e", "#5bc0de", "#2ca02c"])
    axes[0].set_yscale("log")
    axes[0].set_ylabel("Timestamp Alignment RMS Error (ms, log scale)")
    axes[0].set_title("Exp 2: 1-Hour Clock Sync Error (+75 ppm Drift)")
    axes[0].grid(True, axis="y", alpha=0.3)

    node_labels = ["N1:Source", "N2:SOS+Ring", "N3:Feat+Norm", "N4:Decoder", "Total E2E"]
    keys = ["Node1_Source", "Node2_StatefulSOS_RingPush", "Node3_ZeroCopyFeat_Norm", "Node4_RecurrentDecoder", "Pipeline_EndToEnd"]
    p50s = [exp3_res[k]["p50"] for k in keys]
    p99s = [exp3_res[k]["p99"] for k in keys]
    x = np.arange(len(node_labels))
    axes[1].bar(x - 0.18, p50s, width=0.35, label="P50 (Median)")
    axes[1].bar(x + 0.18, p99s, width=0.35, label="P99 (Tail)")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(node_labels, rotation=15)
    axes[1].set_ylabel("Latency (microseconds)")
    axes[1].set_title("Exp 3: Streaming Pipeline Latency Profile (5000 Ticks)")
    axes[1].legend()
    axes[1].grid(True, axis="y", alpha=0.3)

    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)
    print(f"[可选图像已生成] {out_path}")


def main() -> None:
    exp1 = run_experiment_1()
    exp2 = run_experiment_2()
    exp3 = run_experiment_3()

    # 核心科学工程断言自检（确保无 NaN、无精度退化、满足全部设计指标！）
    assert exp1["welford_rel_err_pct"] < 1e-3, "Welford variance tracking failed accuracy check!"
    assert exp2["rms_lsl_ms"] < 0.15, f"LSL RMS error {exp2['rms_lsl_ms']} ms exceeded 0.15 ms target!"
    assert exp3["Pipeline_EndToEnd"]["p99"] < 10_000.0, "Streaming pipeline P99 exceeded 10 ms real-time deadline!"
    _try_save_optional_plot(exp2, exp3)


if __name__ == "__main__":
    main()
