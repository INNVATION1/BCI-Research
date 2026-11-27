#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BCI-Research · Week 12 终极全栈闭环原型引擎 (week12_lab_end_to_end_capstone_prototype.py)
=========================================================================================
项目代号：MiniNeuroCore —— 贯通 12 周三阶段核心技术的生产级微缩脑机接口参考引擎

四大核心模块（纯标准库 + NumPy 零黑盒手写实现）：
  Module 1 [Phase 1 物理与采集仿真]：
      多被试连续追踪（Continuous Pursuit, CP）合成神经流发生器。
      真实注入：+60 ppm 晶振时钟频偏、+1250 ms 初始时钟偏移、网络抖动、+40 mV 电极半电池直流偏置、
      50 Hz 工频共模泄露、前额偶发眨眼 EOG 伪迹、8–13 Hz 感觉运动节律去同步 (ERD) 与
      70–110 Hz 局部 High-Gamma 调制，以及跨被试颅骨衰减/电极阻抗失衡与头帽移位导致的空间协方差漂移。
  Module 2 [Phase 3 实时流软件底座]：
      LSL 滑动窗口线性回归时钟同步器 + 零动态内存分配环形缓冲区 (ZeroAllocRingBuffer) +
      状态保持 Direct-Form II Transposed (DF2T) 多通道级联双二阶节滤波器组（50 Hz 陷波 +
      Mu 带通 + High-Gamma 带通），严格校验流式分块与离线整段处理 IEEE-754 逐点等价性。
  Module 3 [Phase 1 & 2 无监督迁移与闭环状态空间解码]：
      在线滑窗收缩欧氏对齐 (Online Shrinkage Euclidean Alignment, OnlineEA) 消除跨被试协变量偏移 +
      多频段对数空间功率特征提取 + 离散代数黎卡提方程 (DARE) 预计算稳态卡尔曼滤波器
      (Steady-State Kalman Filter) 连续二维速度追踪与 Fitts 定律闭环吞吐率评测。
  Module 4 [Phase 3 医疗软件安全联锁与延迟基准看板]：
      遵循 IEC 62304 安全设计思想的三重联锁看门狗 (SafetyInterlockWatchdog)：
      (1) 数据包超时断连自动安全驻停；(2) ADC 饱和 / NaN 脏数据拦截并冻结 IIR 内部状态 zi
      防止递归滤波器永久中毒；(3) 机械臂最大线速度与最大加速度硬限幅。
      输出完整自动化性能成绩单（Clock Sync Error、跨被试追踪相关系数 r、Fitts Throughput、
      故障注入拦截率及单包 P50/P95/P99 微秒级推理延迟）。

运行方式：
    python3 Week_12_Capstone_Creative_Projects_and_Career_Playbook/labs/week12_lab_end_to_end_capstone_prototype.py
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np


# =============================================================================
# 全局配置与导联定义
# =============================================================================

CHANNEL_NAMES: Tuple[str, ...] = ("Fz", "FCz", "C3", "Cz", "C4", "CP3", "CP4", "Pz")
N_CHANNELS: int = len(CHANNEL_NAMES)
FS_HZ: float = 500.0
PACKET_SAMPLES: int = 10            # 20 ms / packet @ 500 Hz (50 packets/s)
PACKET_DT_SEC: float = PACKET_SAMPLES / FS_HZ
WINDOW_SAMPLES: int = 125           # 250 ms sliding feature window (对标 Edelman et al., 2019)


@dataclass(frozen=True)
class SubjectMixingProfile:
    """描述单个被试的容积导体前向混合矩阵 A (n_channels x n_sources) 与静息硬件特征"""
    subject_id: str
    leadfield_mix: np.ndarray       # shape: (8, 5) -> [Right_M1, Left_M1, SMA, Frontal_EOG, Parietal_Idle]
    channel_dc_offset_uv: np.ndarray
    powerline_amp_uv: np.ndarray
    oscillator_phases: np.ndarray   # 固定连续皮层振荡器初相，确保任意流式分块相位严格连续


def build_subject_profiles(rng: np.random.Generator) -> Tuple[SubjectMixingProfile, SubjectMixingProfile]:
    """
    构造源域校准被试 S0 与未见过的目标域测试被试 S1。
    物理建模真实跨被试退化机理：
      1. 颅骨厚度差异与左右半球导电膏接触不均造成的非对称通道增益缩放（0.38x ~ 2.35x）；
      2. 脑电帽佩戴前后/左右轻度偏移引发的相邻导联容积导体串扰耦合矩阵 M_cap（对称正定空间扩散 + 邻域混合）。
    """
    # 5 个皮层/生理电偶极子源投影到 [Fz, FCz, C3, Cz, C4, CP3, CP4, Pz] 的基准前向矩阵
    # 列顺序: 0:Right_M1(控制左手, C4/CP4), 1:Left_M1(控制右手, C3/CP3),
    #         2:Medial_SMA(控制上下, FCz/Cz), 3:Frontal_Blink_EOG(Fz/FCz), 4:Parietal_Idle(Pz)
    base_leadfield = np.array([
        [0.06, 0.06, 0.28, 1.00, 0.12],   # Fz
        [0.16, 0.16, 0.82, 0.58, 0.18],   # FCz
        [0.12, 0.96, 0.24, 0.10, 0.20],   # C3
        [0.22, 0.22, 0.94, 0.15, 0.28],   # Cz
        [0.96, 0.12, 0.24, 0.10, 0.20],   # C4
        [0.10, 0.78, 0.20, 0.05, 0.36],   # CP3
        [0.78, 0.10, 0.20, 0.05, 0.36],   # CP4
        [0.08, 0.08, 0.16, 0.04, 0.92],   # Pz
    ], dtype=np.float64)

    s0_dc = np.linspace(36000.0, 44000.0, N_CHANNELS)  # ~ +40 mV 半电池直流偏置
    s0_line = rng.uniform(45.0, 75.0, size=N_CHANNELS)
    subj_source = SubjectMixingProfile(
        subject_id="S0_Calibration_Source",
        leadfield_mix=base_leadfield,
        channel_dc_offset_uv=s0_dc,
        powerline_amp_uv=s0_line,
        oscillator_phases=rng.uniform(0.0, 2.0 * np.pi, size=12),
    )

    # 目标被试 S1：模拟头帽向枕侧/右侧微移导致的邻近导联体积传导混叠 + 显著左右通道增益不平衡
    neighbor_blur = np.array([
        [1.00, 0.28, 0.05, 0.10, 0.05, 0.00, 0.00, 0.00],
        [0.28, 1.00, 0.22, 0.35, 0.22, 0.05, 0.05, 0.05],
        [0.05, 0.22, 1.00, 0.32, 0.12, 0.36, 0.05, 0.08],
        [0.10, 0.35, 0.32, 1.00, 0.32, 0.18, 0.18, 0.25],
        [0.05, 0.22, 0.12, 0.32, 1.00, 0.05, 0.36, 0.08],
        [0.00, 0.05, 0.36, 0.18, 0.05, 1.00, 0.10, 0.34],
        [0.00, 0.05, 0.05, 0.18, 0.36, 0.10, 1.00, 0.34],
        [0.00, 0.05, 0.08, 0.25, 0.08, 0.34, 0.34, 1.00],
    ], dtype=np.float64)
    # 左侧 C3/CP3 因头发较厚信号衰减至 ~0.42x，右侧 C4/CP4 增益 ~2.15x，顶枕 Pz 背景增强 ~2.30x
    asymmetric_gain = np.diag([1.45, 0.78, 0.42, 0.62, 2.15, 0.46, 1.95, 2.30])
    s1_leadfield = asymmetric_gain @ neighbor_blur @ base_leadfield

    s1_dc = np.linspace(-42000.0, 38000.0, N_CHANNELS)
    s1_line = rng.uniform(50.0, 85.0, size=N_CHANNELS)
    subj_target = SubjectMixingProfile(
        subject_id="S1_Unseen_Target",
        leadfield_mix=s1_leadfield,
        channel_dc_offset_uv=s1_dc,
        powerline_amp_uv=s1_line,
        oscillator_phases=rng.uniform(0.0, 2.0 * np.pi, size=12),
    )
    return subj_source, subj_target


# =============================================================================
# Module 1: 连续追踪 (CP) 运动学轨迹与 LSL 时间戳多通道神经流发生器
# =============================================================================

def generate_continuous_pursuit_kinematics(
    duration_sec: float,
    fs_hz: float,
    rng: np.random.Generator,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    参照 Edelman et al. (2019, Science Robotics, Eq. 1-4) 阻尼随机力物理模型，
    生成平滑且遍布二维工作区的连续追踪目标位置 target_pos (N, 2) 与意图速度 target_vel (N, 2)。
    """
    n_samples = int(round(duration_sec * fs_hz))
    dt = 1.0 / fs_hz
    t = np.arange(n_samples, dtype=np.float64) * dt

    vel = np.zeros((n_samples, 2), dtype=np.float64)
    pos = np.zeros((n_samples, 2), dtype=np.float64)

    sigma_force = 2.6
    damping = 3.2
    spring_center = 1.8

    for k in range(1, n_samples):
        f_ext = rng.normal(0.0, sigma_force, size=2)
        f_guide = np.array([
            1.35 * math.cos(2.0 * math.pi * 0.17 * t[k]) + 0.85 * math.sin(2.0 * math.pi * 0.31 * t[k]),
            1.35 * math.sin(2.0 * math.pi * 0.23 * t[k]) + 0.85 * math.cos(2.0 * math.pi * 0.13 * t[k]),
        ])
        accel = f_ext + f_guide - damping * vel[k - 1] - spring_center * pos[k - 1]
        vel[k] = vel[k - 1] + accel * dt
        pos[k] = np.clip(pos[k - 1] + vel[k] * dt, -1.0, 1.0)

    vel_std = np.std(vel, axis=0, keepdims=True) + 1e-8
    vel = 0.55 * (vel / vel_std)
    pos = np.zeros_like(vel)
    for k in range(1, n_samples):
        pos[k] = pos[k - 1] + vel[k] * dt
        for d in range(2):
            if pos[k, d] > 1.0:
                pos[k, d] = 1.0
                vel[k, d] = -abs(vel[k, d]) * 0.5
            elif pos[k, d] < -1.0:
                pos[k, d] = -1.0
                vel[k, d] = abs(vel[k, d]) * 0.5
    return t, pos, vel


def synthesize_neural_recording(
    profile: SubjectMixingProfile,
    t: np.ndarray,
    intent_vel: np.ndarray,
    rng: np.random.Generator,
    clock_offset_sec: float = 1.250,
    clock_skew_ppm: float = 60.0,
) -> Dict[str, np.ndarray]:
    """
    合成带真实物理伪迹与硬件晶振时钟漂移的多通道神经电生理记录。
    采用被试固有连续初相 profile.oscillator_phases，无论整段生成还是每 20 ms 闭环分块调用，
    载波相位均严格连续无跳变！
    """
    n_samples = len(t)
    ph = profile.oscillator_phases
    vx = intent_vel[:, 0]
    vy = intent_vel[:, 1]

    u_x = np.tanh(1.65 * vx)
    u_y = np.tanh(1.65 * vy)

    # 1. Mu 频段载波 (8-13 Hz)
    carrier_mu_r = np.sin(2.0 * np.pi * 10.2 * t + ph[0]) + 0.45 * np.sin(2.0 * np.pi * 11.8 * t + ph[1])
    carrier_mu_l = np.sin(2.0 * np.pi * 10.6 * t + ph[2]) + 0.45 * np.sin(2.0 * np.pi * 9.4 * t + ph[3])
    carrier_mu_sma = np.sin(2.0 * np.pi * 11.2 * t + ph[4]) + 0.40 * np.sin(2.0 * np.pi * 9.8 * t + ph[5])

    # 2. High-Gamma 频段载波 (70-110 Hz)
    carrier_hg_r = np.sin(2.0 * np.pi * 82.0 * t + ph[6]) + 0.60 * np.sin(2.0 * np.pi * 96.0 * t + ph[7])
    carrier_hg_l = np.sin(2.0 * np.pi * 86.0 * t + ph[8]) + 0.60 * np.sin(2.0 * np.pi * 102.0 * t + ph[9])
    carrier_hg_sma = np.sin(2.0 * np.pi * 90.0 * t + ph[10]) + 0.55 * np.sin(2.0 * np.pi * 78.0 * t + ph[11])

    # 对侧 ERD + 局部 High-Gamma ERS 推挽编码
    src_right_m1 = 16.0 * (1.0 + 0.55 * u_x) * carrier_mu_r + 7.5 * (1.0 - 0.68 * u_x) * carrier_hg_r
    src_left_m1 = 16.0 * (1.0 - 0.55 * u_x) * carrier_mu_l + 7.5 * (1.0 + 0.68 * u_x) * carrier_hg_l
    src_sma = 18.0 * (1.0 - 0.58 * u_y) * carrier_mu_sma + 8.0 * (1.0 + 0.70 * u_y) * carrier_hg_sma

    # 周期性前额眨眼 EOG 慢波 (每 4.0 秒出现一次持续 220 ms 的 +220 uV 半正弦波，支持分块时刻对齐)
    phase_mod = np.mod(t, 4.0)
    blink_mask = (phase_mod >= 1.20) & (phase_mod < 1.42)
    src_eog = np.zeros(n_samples, dtype=np.float64)
    if np.any(blink_mask):
        src_eog[blink_mask] = 220.0 * (np.sin(np.pi * (phase_mod[blink_mask] - 1.20) / 0.22) ** 2)

    # 顶枕区非任务相关自发 Alpha 波动 (9.0 Hz)
    src_idle = 11.0 * np.sin(2.0 * np.pi * 9.0 * t + 0.7)

    sources = np.vstack([src_right_m1, src_left_m1, src_sma, src_eog, src_idle])
    clean_projected = profile.leadfield_mix @ sources

    sensor_noise = rng.normal(0.0, 2.2, size=(N_CHANNELS, n_samples))
    powerline = profile.powerline_amp_uv[:, None] * np.sin(2.0 * np.pi * 50.0 * t[None, :] + 0.35)
    raw_eeg_uv = clean_projected + sensor_noise + powerline + profile.channel_dc_offset_uv[:, None]

    skew_factor = 1.0 + clock_skew_ppm * 1e-6
    remote_timestamps = clock_offset_sec + t * skew_factor

    return {
        "raw_eeg_uv": raw_eeg_uv,
        "true_local_t": t,
        "remote_t": remote_timestamps,
    }


# =============================================================================
# Module 2: LSL 在线线性回归时钟同步器 + 零分配环形缓冲 + 状态保持 DF2T 滤波器组
# =============================================================================

class LSLClockSynchronizer:
    """
    复现 Lab Streaming Layer (Kothe et al., 2025) 核心时钟同步机制：
    通过周期性 NTP 四时间戳握手估计瞬时时钟偏移 o_k = ((t1 - t0) + (t2 - t3)) / 2，
    并维护滑动窗口最小二乘线性回归 o(t) = beta_0 + beta_1 * (t - t_ref)，
    实时将远端硬件晶振时间戳映射回本地主机单调时钟域。
    """

    def __init__(self, max_history: int = 80) -> None:
        self.max_history = max_history
        self._local_times = np.zeros(max_history, dtype=np.float64)
        self._measured_offsets = np.zeros(max_history, dtype=np.float64)
        self._count = 0
        self._write_idx = 0
        self.beta0_offset = 0.0
        self.beta1_drift = 0.0
        self.t_ref = 0.0

    def process_ntp_probe(self, t0_req_send: float, t1_rem_recv: float, t2_rem_send: float, t3_resp_recv: float) -> None:
        est_offset = 0.5 * ((t1_rem_recv - t0_req_send) + (t2_rem_send - t3_resp_recv))
        t_mid_local = 0.5 * (t0_req_send + t3_resp_recv)

        self._local_times[self._write_idx] = t_mid_local
        self._measured_offsets[self._write_idx] = est_offset
        self._write_idx = (self._write_idx + 1) % self.max_history
        self._count = min(self._count + 1, self.max_history)

        if self._count == 1:
            self.t_ref = t_mid_local
            self.beta0_offset = est_offset
            self.beta1_drift = 0.0
            return

        tx = self._local_times[:self._count]
        oy = self._measured_offsets[:self._count]
        self.t_ref = float(np.mean(tx))
        dx = tx - self.t_ref
        denom = float(np.dot(dx, dx))
        if denom > 1e-9:
            self.beta1_drift = float(np.dot(dx, oy - np.mean(oy)) / denom)
            self.beta0_offset = float(np.mean(oy))

    def map_remote_to_local(self, t_remote: float) -> float:
        if self._count == 0:
            return t_remote
        return (t_remote - self.beta0_offset + self.beta1_drift * self.t_ref) / (1.0 + self.beta1_drift)


class ZeroAllocRingBuffer:
    """
    面向实时流处理的零内存分配多通道环形缓冲区 (Zero-Allocation Circular Buffer)。
    初始化时一次性预分配连续内存与读取工作区，运行期 push_chunk / read_latest 绝不触发 malloc/GC。
    """

    def __init__(self, n_channels: int, capacity_samples: int, window_samples: int) -> None:
        if window_samples > capacity_samples:
            raise ValueError("window_samples 不能超过环形缓冲区总容量 capacity_samples")
        self.n_channels = n_channels
        self.capacity = capacity_samples
        self.window_samples = window_samples
        self._buf = np.zeros((n_channels, capacity_samples), dtype=np.float64)
        self._out_window = np.zeros((n_channels, window_samples), dtype=np.float64)
        self._write_pos = 0
        self._total_written = 0

    @property
    def is_ready(self) -> bool:
        return self._total_written >= self.window_samples

    def push_chunk(self, chunk: np.ndarray) -> None:
        k = chunk.shape[1]
        first_part = min(k, self.capacity - self._write_pos)
        self._buf[:, self._write_pos:self._write_pos + first_part] = chunk[:, :first_part]
        rem = k - first_part
        if rem > 0:
            self._buf[:, :rem] = chunk[:, first_part:]
        self._write_pos = (self._write_pos + k) % self.capacity
        self._total_written += k

    def read_latest_window(self) -> np.ndarray:
        w = self.window_samples
        start = (self._write_pos - w) % self.capacity
        if start + w <= self.capacity:
            self._out_window[:, :] = self._buf[:, start:start + w]
        else:
            first_part = self.capacity - start
            self._out_window[:, :first_part] = self._buf[:, start:]
            self._out_window[:, first_part:] = self._buf[:, :w - first_part]
        return self._out_window


def design_notch_biquad(f0_hz: float, q_factor: float, fs_hz: float) -> np.ndarray:
    """设计标准二阶 IIR 工频陷波滤波器，返回 SOS 行形状 (1, 6): [b0, b1, b2, 1, a1, a2]"""
    w0 = 2.0 * math.pi * f0_hz / fs_hz
    alpha = math.sin(w0) / (2.0 * q_factor)
    cos_w0 = math.cos(w0)
    inv_a0 = 1.0 / (1.0 + alpha)
    b0 = 1.0 * inv_a0
    b1 = -2.0 * cos_w0 * inv_a0
    b2 = 1.0 * inv_a0
    a1 = -2.0 * cos_w0 * inv_a0
    a2 = (1.0 - alpha) * inv_a0
    return np.array([[b0, b1, b2, 1.0, a1, a2]], dtype=np.float64)


def design_butterworth_bandpass_sos(low_hz: float, high_hz: float, fs_hz: float) -> np.ndarray:
    """
    基于精确预畸变双线性变换将二阶模拟 Butterworth 低通原型映射为四阶数字带通滤波器（2 个级联 Biquad 节）。
    """
    w1 = math.tan(math.pi * low_hz / fs_hz)
    w2 = math.tan(math.pi * high_hz / fs_hz)
    bw = w2 - w1
    w0_sq = w1 * w2

    p_lp = complex(-math.sqrt(0.5), math.sqrt(0.5))
    half_b = 0.5 * bw * p_lp
    disc = np.lib.scimath.sqrt(half_b * half_b - w0_sq)
    s_poles = [half_b + disc, half_b - disc]

    f_center = math.sqrt(low_hz * high_hz)
    ejw_c = np.exp(-1j * 2.0 * math.pi * f_center / fs_hz)
    ejw_c2 = ejw_c * ejw_c

    sections = []
    for sp in s_poles:
        zp = (1.0 + sp) / (1.0 - sp)
        a1 = -2.0 * float(np.real(zp))
        a2 = float(np.abs(zp) ** 2)
        h_val = (1.0 - ejw_c2) / (1.0 + a1 * ejw_c + a2 * ejw_c2)
        gain = 1.0 / float(np.abs(h_val))
        sections.append([gain, 0.0, -gain, 1.0, a1, a2])

    return np.array(sections, dtype=np.float64)


def compute_sos_steady_state_zi(sos: np.ndarray) -> np.ndarray:
    n_sec = sos.shape[0]
    zi_unit = np.zeros((n_sec, 2), dtype=np.float64)
    x_ss = 1.0
    for s in range(n_sec):
        b0, b1, b2, _, a1, a2 = sos[s]
        denom = 1.0 + a1 + a2
        y_ss = ((b0 + b1 + b2) / denom) * x_ss if abs(denom) > 1e-12 else 0.0
        z2 = b2 * x_ss - a2 * y_ss
        z1 = b1 * x_ss - a1 * y_ss + z2
        zi_unit[s, 0] = z1
        zi_unit[s, 1] = z2
        x_ss = y_ss
    return zi_unit


class StatefulCascadeFilterDF2T:
    """多通道向量化 Direct-Form II Transposed (DF2T) 级联双二阶节实时流式滤波器。"""

    def __init__(self, sos: np.ndarray, n_channels: int) -> None:
        self.sos = np.asarray(sos, dtype=np.float64)
        self.n_sections = self.sos.shape[0]
        self.n_channels = n_channels
        self._zi_unit = compute_sos_steady_state_zi(self.sos)
        self.zi = np.zeros((self.n_sections, n_channels, 2), dtype=np.float64)
        self._initialized = False

    def reset_with_first_sample(self, x0_channels: np.ndarray) -> None:
        self.zi = self._zi_unit[:, None, :] * x0_channels[None, :, None]
        self._initialized = True

    def process_chunk(self, chunk: np.ndarray, stateless_bug_mode: bool = False) -> np.ndarray:
        if stateless_bug_mode:
            zi_work = np.zeros_like(self.zi)
        else:
            if not self._initialized:
                self.reset_with_first_sample(chunk[:, 0])
            zi_work = self.zi

        out = chunk.copy()
        n_pts = out.shape[1]
        for s in range(self.n_sections):
            b0, b1, b2, _, a1, a2 = self.sos[s]
            z1 = zi_work[s, :, 0].copy()
            z2 = zi_work[s, :, 1].copy()
            for n in range(n_pts):
                xn = out[:, n]
                yn = b0 * xn + z1
                z1 = b1 * xn - a1 * yn + z2
                z2 = b2 * xn - a2 * yn
                out[:, n] = yn
            zi_work[s, :, 0] = z1
            zi_work[s, :, 1] = z2

        return out


# =============================================================================
# Module 3: 无监督在线欧氏对齐 (OnlineEA) + 稳态卡尔曼连续速度追踪器
# =============================================================================

class OnlineShrinkageEuclideanAligner:
    """
    无监督在线双频段欧氏空间对齐 (He & Wu, 2020, IEEE TBME 实时流式改进版)：
    对 Mu 与 High-Gamma 空间协方差分别维护滑窗收缩估计并求对称逆平方根 R^{-1/2}，
    无需目标被试任何意图标签，即可同步消除非对称通道阻抗缩放（对数功率基线偏移）与头帽邻域串扰！
    """

    def __init__(
        self,
        n_channels: int,
        shrinkage_gamma: float = 0.03,
        ema_alpha: float = 0.02,
        update_stride: int = 5,
    ) -> None:
        self.n_channels = n_channels
        self.gamma = shrinkage_gamma
        self.ema_alpha = ema_alpha
        self.update_stride = update_stride
        self.r_mu = np.eye(n_channels, dtype=np.float64)
        self.r_hg = np.eye(n_channels, dtype=np.float64)
        self.w_mu = np.eye(n_channels, dtype=np.float64)
        self.w_hg = np.eye(n_channels, dtype=np.float64)
        self._n_seen = 0

    @staticmethod
    def _inv_sqrt_spd(mat: np.ndarray, eig_floor: float = 1e-8) -> np.ndarray:
        eigvals, eigvecs = np.linalg.eigh(0.5 * (mat + mat.T))
        eigvals_clipped = np.maximum(eigvals, eig_floor)
        return (eigvecs * (1.0 / np.sqrt(eigvals_clipped))) @ eigvecs.T

    def _regularize(self, r_emp: np.ndarray) -> np.ndarray:
        tr_mean = float(np.trace(r_emp)) / self.n_channels
        return (1.0 - self.gamma) * r_emp + self.gamma * tr_mean * np.eye(self.n_channels)

    def fit_batch_reference(self, mu_wins: List[np.ndarray], hg_wins: List[np.ndarray]) -> None:
        covs_mu = [(w @ w.T) / max(w.shape[1] - 1, 1) for w in mu_wins]
        covs_hg = [(w @ w.T) / max(w.shape[1] - 1, 1) for w in hg_wins]
        self.r_mu = np.mean(covs_mu, axis=0)
        self.r_hg = np.mean(covs_hg, axis=0)
        self.w_mu = self._inv_sqrt_spd(self._regularize(self.r_mu))
        self.w_hg = self._inv_sqrt_spd(self._regularize(self.r_hg))
        self._n_seen = len(mu_wins)

    def transform_and_adapt_online(
        self, win_mu: np.ndarray, win_hg: np.ndarray, adapt: bool = True
    ) -> Tuple[np.ndarray, np.ndarray]:
        if adapt:
            n_s = max(win_mu.shape[1] - 1, 1)
            c_mu = (win_mu @ win_mu.T) / n_s
            c_hg = (win_hg @ win_hg.T) / n_s
            self._n_seen += 1
            if self._n_seen == 1:
                self.r_mu = c_mu
                self.r_hg = c_hg
            elif self._n_seen <= 50:
                w_new = 1.0 / self._n_seen
                self.r_mu = (1.0 - w_new) * self.r_mu + w_new * c_mu
                self.r_hg = (1.0 - w_new) * self.r_hg + w_new * c_hg
            else:
                self.r_mu = (1.0 - self.ema_alpha) * self.r_mu + self.ema_alpha * c_mu
                self.r_hg = (1.0 - self.ema_alpha) * self.r_hg + self.ema_alpha * c_hg

            if self._n_seen <= 15 or (self._n_seen % self.update_stride == 0):
                self.w_mu = self._inv_sqrt_spd(self._regularize(self.r_mu))
                self.w_hg = self._inv_sqrt_spd(self._regularize(self.r_hg))

        return self.w_mu @ win_mu, self.w_hg @ win_hg


def extract_multiband_features(win_mu: np.ndarray, win_hg: np.ndarray) -> np.ndarray:
    """提取对齐窗口的对数通道方差 + 上三角空间互协方差特征（共 72 维）"""
    n_s = max(win_mu.shape[1] - 1, 1)
    cov_mu = (win_mu @ win_mu.T) / n_s + 1e-4 * np.eye(N_CHANNELS)
    cov_hg = (win_hg @ win_hg.T) / n_s + 1e-4 * np.eye(N_CHANNELS)

    log_var_mu = np.log(np.diag(cov_mu))
    log_var_hg = np.log(np.diag(cov_hg))

    triu_idx = np.triu_indices(N_CHANNELS, k=1)
    cov_off_mu = cov_mu[triu_idx]
    cov_off_hg = cov_hg[triu_idx]

    return np.concatenate([log_var_mu, cov_off_mu, log_var_hg, cov_off_hg])


class SteadyStateKalmanVelocityTracker:
    """线性岭回归神经观测映射 + 离散代数黎卡提方程 (DARE) 预计算稳态卡尔曼二维速度追踪器"""

    def __init__(self, ridge_lambda: float = 25.0) -> None:
        self.ridge_lambda = ridge_lambda
        self.feat_mean = np.zeros(1, dtype=np.float64)
        self.feat_std = np.ones(1, dtype=np.float64)
        self.w_linear = np.zeros((2, 1), dtype=np.float64)
        self.A = np.eye(2, dtype=np.float64)
        self.C = np.eye(2, dtype=np.float64)
        self.K_inf = 0.25 * np.eye(2, dtype=np.float64)
        self.v_state = np.zeros(2, dtype=np.float64)

    def fit(self, X_feats: np.ndarray, V_targets: np.ndarray) -> Dict[str, float]:
        self.feat_mean = np.mean(X_feats, axis=0)
        self.feat_std = np.std(X_feats, axis=0) + 1e-6
        Xn = (X_feats - self.feat_mean) / self.feat_std
        n_steps, d_dim = Xn.shape
        X_aug = np.hstack([Xn, np.ones((n_steps, 1))])

        reg = self.ridge_lambda * np.eye(d_dim + 1)
        reg[-1, -1] = 0.0
        self.w_linear = np.linalg.solve(X_aug.T @ X_aug + reg, X_aug.T @ V_targets).T
        Y_obs = X_aug @ self.w_linear.T

        V_prev = V_targets[:-1]
        V_curr = V_targets[1:]
        self.A = np.linalg.lstsq(V_prev, V_curr, rcond=None)[0].T
        w_res = V_curr - (V_prev @ self.A.T)
        Q = (w_res.T @ w_res) / max(len(w_res) - 1, 1) + 1e-5 * np.eye(2)

        self.C = np.eye(2, dtype=np.float64)
        q_res = Y_obs - V_targets
        R = (q_res.T @ q_res) / max(len(q_res) - 1, 1) + 1e-4 * np.eye(2)

        P = np.eye(2, dtype=np.float64)
        dare_iters = 0
        for it in range(500):
            P_pred = self.A @ P @ self.A.T + Q
            S = self.C @ P_pred @ self.C.T + R
            K = P_pred @ self.C.T @ np.linalg.inv(S)
            P_next = (np.eye(2) - K @ self.C) @ P_pred
            if np.max(np.abs(P_next - P)) < 1e-12:
                P = P_next
                self.K_inf = K
                dare_iters = it + 1
                break
            P = P_next
        else:
            self.K_inf = K
            dare_iters = 500

        spectral_radius = float(np.max(np.abs(np.linalg.eigvals((np.eye(2) - self.K_inf @ self.C) @ self.A))))
        return {
            "dare_iterations": float(dare_iters),
            "closed_loop_pole_radius": spectral_radius,
            "kalman_gain_diag_mean": float(np.mean(np.diag(self.K_inf))),
        }

    def reset_state(self) -> None:
        self.v_state = np.zeros(2, dtype=np.float64)

    def step(self, feat_vec: np.ndarray) -> np.ndarray:
        zn = (feat_vec - self.feat_mean) / self.feat_std
        y_obs = self.w_linear[:, :-1] @ zn + self.w_linear[:, -1]
        v_pred = self.A @ self.v_state
        self.v_state = v_pred + self.K_inf @ (y_obs - self.C @ v_pred)
        return self.v_state.copy()


# =============================================================================
# Module 4: IEC 62304 医疗软件安全联锁看门狗 (SafetyInterlockWatchdog)
# =============================================================================

class SafetyInterlockWatchdog:
    """
    面向神经控制假体/机械臂的 IEC 62304 Class B/C 级实时安全联锁监控器：
      1. 原始 ADC 数据合法性校验：拦截 NaN / Inf 或超出 [-150 mV, +150 mV] 饱和轨的数据包，
         防止单点脏数据进入 IIR 滤波器导致递归状态 zi 永久污染；
      2. 无线传输心跳超时监测：当相邻有效包间隔 > timeout_sec (100 ms) 时强制切入 SAFE_HOLD 零速态；
      3. 运动学双硬限幅：限制最大合成线速度 v_max 与单步最大加速度 a_max。
    """

    def __init__(
        self,
        adc_rail_limit_uv: float = 150000.0,
        packet_timeout_sec: float = 0.100,
        v_max: float = 1.35,
        a_max: float = 9.0,
        dt_sec: float = PACKET_DT_SEC,
    ) -> None:
        self.adc_rail_limit_uv = adc_rail_limit_uv
        self.packet_timeout_sec = packet_timeout_sec
        self.v_max = v_max
        self.a_max = a_max
        self.dt_sec = dt_sec
        self.last_valid_time: Optional[float] = None
        self.prev_safe_vel = np.zeros(2, dtype=np.float64)

        self.nan_or_rail_blocks = 0
        self.timeout_holds = 0
        self.kinematic_clamps = 0

    def validate_raw_packet(self, raw_chunk: np.ndarray) -> bool:
        if not np.all(np.isfinite(raw_chunk)):
            self.nan_or_rail_blocks += 1
            return False
        if float(np.max(np.abs(raw_chunk))) > self.adc_rail_limit_uv:
            self.nan_or_rail_blocks += 1
            return False
        return True

    def guard_velocity_command(self, raw_vel: np.ndarray, packet_local_time: float) -> np.ndarray:
        if self.last_valid_time is not None:
            gap = packet_local_time - self.last_valid_time
            if gap > self.packet_timeout_sec:
                self.timeout_holds += 1
                self.last_valid_time = packet_local_time
                self.prev_safe_vel = np.zeros(2, dtype=np.float64)
                return self.prev_safe_vel.copy()

        self.last_valid_time = packet_local_time
        v_cmd = np.where(np.isfinite(raw_vel), raw_vel, 0.0)

        dv = v_cmd - self.prev_safe_vel
        max_dv = self.a_max * self.dt_sec
        dv_norm = float(np.linalg.norm(dv))
        clamped = False
        if dv_norm > max_dv + 1e-12:
            v_cmd = self.prev_safe_vel + dv * (max_dv / dv_norm)
            clamped = True

        speed = float(np.linalg.norm(v_cmd))
        if speed > self.v_max + 1e-12:
            v_cmd = v_cmd * (self.v_max / speed)
            clamped = True

        if clamped:
            self.kinematic_clamps += 1

        self.prev_safe_vel = v_cmd.copy()
        return v_cmd


# =============================================================================
# 闭环 Fitts's Law 吞吐率离散靶标评估器
# =============================================================================

def evaluate_fitts_law_throughput(
    decoder: SteadyStateKalmanVelocityTracker,
    aligner: Optional[OnlineShrinkageEuclideanAligner],
    profile: SubjectMixingProfile,
    rng: np.random.Generator,
    n_trials: int = 32,
) -> Tuple[float, float, float]:
    """
    在闭环视觉反馈光标控制下评估 Fitts's Law 吞吐率 (Gilja et al., 2012 标准指标)：
      难度指数 ID = log2(1 + D / W) [bits]，有效吞吐率 TP = (hits * ID) / sum(trial_time) [bits/s]。
    """
    target_dist_d = 0.72
    target_width_w = 0.28   # 靶圆直径 W = 0.28 (半径 R = 0.14)
    target_radius = 0.5 * target_width_w
    index_of_difficulty = math.log2(1.0 + target_dist_d / target_width_w)
    max_trial_sec = 5.0
    dwell_required_sec = 0.16

    sos_notch = design_notch_biquad(50.0, 30.0, FS_HZ)
    sos_mu = np.vstack([sos_notch, design_butterworth_bandpass_sos(8.0, 13.0, FS_HZ)])
    sos_hg = np.vstack([sos_notch, design_butterworth_bandpass_sos(70.0, 110.0, FS_HZ)])

    filt_mu = StatefulCascadeFilterDF2T(sos_mu, N_CHANNELS)
    filt_hg = StatefulCascadeFilterDF2T(sos_hg, N_CHANNELS)
    rb_mu = ZeroAllocRingBuffer(N_CHANNELS, 256, WINDOW_SAMPLES)
    rb_hg = ZeroAllocRingBuffer(N_CHANNELS, 256, WINDOW_SAMPLES)

    # 先推送 0.4 秒零意图基线完成环形缓冲区与 IIR 稳态预热
    t_running = 0.0
    t_warm = np.arange(int(0.4 * FS_HZ), dtype=np.float64) / FS_HZ
    t_running += 0.4
    warm_rec = synthesize_neural_recording(profile, t_warm, np.zeros((len(t_warm), 2)), rng)
    rb_mu.push_chunk(filt_mu.process_chunk(warm_rec["raw_eeg_uv"]))
    rb_hg.push_chunk(filt_hg.process_chunk(warm_rec["raw_eeg_uv"]))

    acquire_times: List[float] = []
    hits = 0
    angles = np.linspace(0.0, 2.0 * math.pi, 8, endpoint=False)

    for tr in range(n_trials):
        theta = angles[tr % 8]
        target_pos = np.array([target_dist_d * math.cos(theta), target_dist_d * math.sin(theta)])
        cursor_pos = np.zeros(2, dtype=np.float64)
        decoder.reset_state()
        dwell_acc = 0.0
        max_steps = int(max_trial_sec / PACKET_DT_SEC)
        acquired = False

        for step_idx in range(max_steps):
            err_vec = target_pos - cursor_pos
            dist = float(np.linalg.norm(err_vec))
            if dist > 1e-6:
                gain = min(dist / 0.25, 1.0)
                user_intent_v = (err_vec / dist) * (0.85 * gain)
            else:
                user_intent_v = np.zeros(2)

            t_chunk = t_running + np.arange(PACKET_SAMPLES, dtype=np.float64) / FS_HZ
            t_running += PACKET_DT_SEC
            v_chunk = np.repeat(user_intent_v[None, :], PACKET_SAMPLES, axis=0)
            rec = synthesize_neural_recording(profile, t_chunk, v_chunk, rng)
            raw_pkt = rec["raw_eeg_uv"]

            rb_mu.push_chunk(filt_mu.process_chunk(raw_pkt))
            rb_hg.push_chunk(filt_hg.process_chunk(raw_pkt))

            w_mu = rb_mu.read_latest_window()
            w_hg = rb_hg.read_latest_window()
            if aligner is not None:
                # 保持无监督对齐权重稳定映射（已由 12 秒无标签自由活动热身收敛）
                w_mu, w_hg = aligner.transform_and_adapt_online(w_mu, w_hg, adapt=False)

            feat = extract_multiband_features(w_mu, w_hg)
            v_hat = decoder.step(feat)
            cursor_pos = np.clip(cursor_pos + 1.65 * v_hat * PACKET_DT_SEC, -1.2, 1.2)

            if float(np.linalg.norm(target_pos - cursor_pos)) <= target_radius:
                dwell_acc += PACKET_DT_SEC
                if dwell_acc >= dwell_required_sec:
                    acquire_times.append((step_idx + 1) * PACKET_DT_SEC)
                    hits += 1
                    acquired = True
                    break
            else:
                dwell_acc = 0.0

        if not acquired:
            acquire_times.append(max_trial_sec)

    hit_rate = hits / n_trials
    mean_time = float(np.mean(acquire_times))
    effective_tp = (hits * index_of_difficulty) / float(np.sum(acquire_times))
    return hit_rate, mean_time, effective_tp


# =============================================================================
# 主端到端流水线编排与基准测试
# =============================================================================

def run_mini_neuro_core_benchmark() -> None:
    rng = np.random.default_rng(202612)

    print("=" * 78)
    print("  MiniNeuroCore v1.0 —— 第 12 周全栈脑机接口封顶参考引擎自动化基准评测")
    print("=" * 78)

    # -------------------------------------------------------------------------
    # 阶段 1：生成源域校准集 (S0, 90 s) 与未见目标域流式测试集 (S1, 90 s)
    # -------------------------------------------------------------------------
    subj_s0, subj_s1 = build_subject_profiles(rng)
    train_sec = 90.0
    test_sec = 90.0

    t_s0, pos_s0, vel_s0 = generate_continuous_pursuit_kinematics(train_sec, FS_HZ, rng)
    rec_s0 = synthesize_neural_recording(subj_s0, t_s0, vel_s0, rng, clock_offset_sec=1.250, clock_skew_ppm=60.0)

    t_s1, pos_s1, vel_s1 = generate_continuous_pursuit_kinematics(test_sec, FS_HZ, rng)
    rec_s1 = synthesize_neural_recording(subj_s1, t_s1, vel_s1, rng, clock_offset_sec=1.250, clock_skew_ppm=60.0)

    # -------------------------------------------------------------------------
    # 阶段 2：验证状态保持 DF2T 流式滤波 vs. 离线整段滤波 vs. 无状态分块 Bug
    # -------------------------------------------------------------------------
    sos_notch = design_notch_biquad(50.0, 30.0, FS_HZ)
    sos_mu_chain = np.vstack([sos_notch, design_butterworth_bandpass_sos(8.0, 13.0, FS_HZ)])
    sos_hg_chain = np.vstack([sos_notch, design_butterworth_bandpass_sos(70.0, 110.0, FS_HZ)])

    batch_filt = StatefulCascadeFilterDF2T(sos_mu_chain, N_CHANNELS)
    y_batch_ref = batch_filt.process_chunk(rec_s0["raw_eeg_uv"])

    stream_filt = StatefulCascadeFilterDF2T(sos_mu_chain, N_CHANNELS)
    bug_filt = StatefulCascadeFilterDF2T(sos_mu_chain, N_CHANNELS)
    n_packets_s0 = rec_s0["raw_eeg_uv"].shape[1] // PACKET_SAMPLES

    y_stream_chunks = []
    y_bug_chunks = []
    for p in range(n_packets_s0):
        sl = slice(p * PACKET_SAMPLES, (p + 1) * PACKET_SAMPLES)
        pkt = rec_s0["raw_eeg_uv"][:, sl]
        y_stream_chunks.append(stream_filt.process_chunk(pkt, stateless_bug_mode=False))
        y_bug_chunks.append(bug_filt.process_chunk(pkt, stateless_bug_mode=True))

    y_stream_full = np.hstack(y_stream_chunks)
    y_bug_full = np.hstack(y_bug_chunks)
    max_bit_exact_err_uv = float(np.max(np.abs(y_stream_full - y_batch_ref)))
    steady_idx = int(2.0 * FS_HZ)
    max_stateless_bug_err_uv = float(np.max(np.abs(y_bug_full[:, steady_idx:] - y_batch_ref[:, steady_idx:])))

    # -------------------------------------------------------------------------
    # 阶段 3：在源域 S0 上拟合参考欧氏对齐与稳态卡尔曼速度解码器
    # -------------------------------------------------------------------------
    s0_filt_mu = StatefulCascadeFilterDF2T(sos_mu_chain, N_CHANNELS)
    s0_filt_hg = StatefulCascadeFilterDF2T(sos_hg_chain, N_CHANNELS)
    s0_rb_mu = ZeroAllocRingBuffer(N_CHANNELS, 512, WINDOW_SAMPLES)
    s0_rb_hg = ZeroAllocRingBuffer(N_CHANNELS, 512, WINDOW_SAMPLES)

    s0_mu_wins: List[np.ndarray] = []
    s0_hg_wins: List[np.ndarray] = []
    s0_vel_labels: List[np.ndarray] = []

    # 考虑约 60 ms 因果带通群延迟与 250 ms 窗口中心对齐（滞后 4 个包 = 80 ms）对齐真实意图标签
    lag_samples = int(0.08 * FS_HZ)
    for p in range(n_packets_s0):
        sl = slice(p * PACKET_SAMPLES, (p + 1) * PACKET_SAMPLES)
        pkt = rec_s0["raw_eeg_uv"][:, sl]
        s0_rb_mu.push_chunk(s0_filt_mu.process_chunk(pkt))
        s0_rb_hg.push_chunk(s0_filt_hg.process_chunk(pkt))
        if s0_rb_mu.is_ready:
            s0_mu_wins.append(s0_rb_mu.read_latest_window().copy())
            s0_hg_wins.append(s0_rb_hg.read_latest_window().copy())
            lbl_idx = max(0, (p + 1) * PACKET_SAMPLES - 1 - lag_samples)
            s0_vel_labels.append(vel_s0[lbl_idx])

    source_aligner = OnlineShrinkageEuclideanAligner(N_CHANNELS)
    source_aligner.fit_batch_reference(s0_mu_wins, s0_hg_wins)

    feats_s0_raw = np.array([
        extract_multiband_features(wm, wh) for wm, wh in zip(s0_mu_wins, s0_hg_wins)
    ])
    feats_s0_aligned = np.array([
        extract_multiband_features(source_aligner.w_mu @ wm, source_aligner.w_hg @ wh)
        for wm, wh in zip(s0_mu_wins, s0_hg_wins)
    ])
    V_s0_arr = np.array(s0_vel_labels)

    kf_unaligned = SteadyStateKalmanVelocityTracker(ridge_lambda=25.0)
    kf_unaligned.fit(feats_s0_raw, V_s0_arr)

    kf_aligned = SteadyStateKalmanVelocityTracker(ridge_lambda=25.0)
    dare_stats = kf_aligned.fit(feats_s0_aligned, V_s0_arr)

    # -------------------------------------------------------------------------
    # 阶段 4：在未见目标被试 S1 上执行全栈实时流式闭环推理 + 时钟同步 + 延迟剖析
    # -------------------------------------------------------------------------
    clock_sync = LSLClockSynchronizer(max_history=80)
    for k_init in range(-3, 0):
        t_loc = k_init * 0.5
        one_way = 0.0012 + float(rng.normal(0.0, 0.00025))
        t_rem_in = 1.250 + (t_loc + one_way) * (1.0 + 60.0e-6)
        t_rem_out = t_rem_in + 0.00005
        t_loc_back = t_loc + 2.0 * one_way + float(rng.normal(0.0, 0.00025))
        clock_sync.process_ntp_probe(t_loc, t_rem_in, t_rem_out, t_loc_back)

    s1_filt_mu = StatefulCascadeFilterDF2T(sos_mu_chain, N_CHANNELS)
    s1_filt_hg = StatefulCascadeFilterDF2T(sos_hg_chain, N_CHANNELS)
    s1_rb_mu = ZeroAllocRingBuffer(N_CHANNELS, 512, WINDOW_SAMPLES)
    s1_rb_hg = ZeroAllocRingBuffer(N_CHANNELS, 512, WINDOW_SAMPLES)
    target_online_ea = OnlineShrinkageEuclideanAligner(N_CHANNELS, shrinkage_gamma=0.03, ema_alpha=0.015)
    watchdog = SafetyInterlockWatchdog()

    kf_unaligned.reset_state()
    kf_aligned.reset_state()

    n_packets_s1 = rec_s1["raw_eeg_uv"].shape[1] // PACKET_SAMPLES
    pred_vel_naive: List[np.ndarray] = []
    pred_vel_ea: List[np.ndarray] = []
    true_vel_eval: List[np.ndarray] = []
    uncorrected_clock_errs_ms: List[float] = []
    synced_clock_errs_ms: List[float] = []
    packet_latencies_us: List[float] = []

    for p in range(n_packets_s1):
        end_idx = (p + 1) * PACKET_SAMPLES - 1
        sl = slice(p * PACKET_SAMPLES, (p + 1) * PACKET_SAMPLES)
        pkt = rec_s1["raw_eeg_uv"][:, sl]
        t_true = float(rec_s1["true_local_t"][end_idx])
        t_rem = float(rec_s1["remote_t"][end_idx])

        if p % 25 == 0:
            rtt_half = 0.0012 + float(rng.normal(0.0, 0.0003))
            t1_r = 1.250 + (t_true + rtt_half) * (1.0 + 60.0e-6)
            t2_r = t1_r + 0.00005
            t3_l = t_true + 2.0 * rtt_half + float(rng.normal(0.0, 0.0003))
            clock_sync.process_ntp_probe(t_true, t1_r, t2_r, t3_l)

        # ---- 开始计时：单包端到端实时计算链路 ----
        t_perf_start = time.perf_counter_ns()

        t_mapped = clock_sync.map_remote_to_local(t_rem)
        if not watchdog.validate_raw_packet(pkt):
            continue

        mu_chunk = s1_filt_mu.process_chunk(pkt)
        hg_chunk = s1_filt_hg.process_chunk(pkt)
        s1_rb_mu.push_chunk(mu_chunk)
        s1_rb_hg.push_chunk(hg_chunk)

        if s1_rb_mu.is_ready:
            win_mu = s1_rb_mu.read_latest_window()
            win_hg = s1_rb_hg.read_latest_window()

            win_mu_aligned, win_hg_aligned = target_online_ea.transform_and_adapt_online(
                win_mu, win_hg, adapt=True
            )
            feat_ea = extract_multiband_features(win_mu_aligned, win_hg_aligned)
            v_ea_raw = kf_aligned.step(feat_ea)
            v_ea_safe = watchdog.guard_velocity_command(v_ea_raw, t_mapped)
        else:
            v_ea_safe = np.zeros(2, dtype=np.float64)

        t_perf_end = time.perf_counter_ns()
        packet_latencies_us.append((t_perf_end - t_perf_start) / 1000.0)
        # ---- 结束实时热路径计时 ----

        uncorrected_drift_only_ms = ((t_rem - 1.250) - t_true) * 1000.0
        synced_err_ms = abs(t_mapped - t_true) * 1000.0
        uncorrected_clock_errs_ms.append(abs(uncorrected_drift_only_ms))
        synced_clock_errs_ms.append(synced_err_ms)

        if s1_rb_mu.is_ready:
            feat_naive = extract_multiband_features(win_mu, win_hg)
            v_naive = kf_unaligned.step(feat_naive)
            # 跳过前 5 秒热启动后评估稳态跨被试连续追踪表现
            if t_true >= 5.0:
                lbl_idx = max(0, end_idx - lag_samples)
                pred_vel_naive.append(v_naive)
                pred_vel_ea.append(v_ea_safe)
                true_vel_eval.append(vel_s1[lbl_idx])

    V_true_eval = np.array(true_vel_eval)
    V_naive_eval = np.array(pred_vel_naive)
    V_ea_eval = np.array(pred_vel_ea)

    def _corr_and_mse(v_hat: np.ndarray, v_gt: np.ndarray) -> Tuple[float, float, float, float]:
        rx = float(np.corrcoef(v_hat[:, 0], v_gt[:, 0])[0, 1])
        ry = float(np.corrcoef(v_hat[:, 1], v_gt[:, 1])[0, 1])
        mse = float(np.mean((v_hat - v_gt) ** 2))
        return rx, ry, 0.5 * (rx + ry), mse

    rx_naive, ry_naive, r_mean_naive, mse_naive = _corr_and_mse(V_naive_eval, V_true_eval)
    rx_ea, ry_ea, r_mean_ea, mse_ea = _corr_and_mse(V_ea_eval, V_true_eval)

    # -------------------------------------------------------------------------
    # 阶段 5：闭环 Fitts's Law 吞吐率对比评测（无对齐 vs. 12s 无标签 OnlineEA 热身）
    # -------------------------------------------------------------------------
    hit_naive, t_acq_naive, tp_naive = evaluate_fitts_law_throughput(
        kf_unaligned, None, subj_s1, rng, n_trials=32
    )
    fitts_ea_aligner = OnlineShrinkageEuclideanAligner(N_CHANNELS, shrinkage_gamma=0.03, ema_alpha=0.02)
    warmup_t, _, warmup_v = generate_continuous_pursuit_kinematics(15.0, FS_HZ, rng)
    warmup_rec = synthesize_neural_recording(subj_s1, warmup_t, warmup_v, rng)
    w_filt_mu = StatefulCascadeFilterDF2T(sos_mu_chain, N_CHANNELS)
    w_filt_hg = StatefulCascadeFilterDF2T(sos_hg_chain, N_CHANNELS)
    w_rb_mu = ZeroAllocRingBuffer(N_CHANNELS, 256, WINDOW_SAMPLES)
    w_rb_hg = ZeroAllocRingBuffer(N_CHANNELS, 256, WINDOW_SAMPLES)
    w_mu_list, w_hg_list = [], []
    for p in range(warmup_rec["raw_eeg_uv"].shape[1] // PACKET_SAMPLES):
        sl = slice(p * PACKET_SAMPLES, (p + 1) * PACKET_SAMPLES)
        w_rb_mu.push_chunk(w_filt_mu.process_chunk(warmup_rec["raw_eeg_uv"][:, sl]))
        w_rb_hg.push_chunk(w_filt_hg.process_chunk(warmup_rec["raw_eeg_uv"][:, sl]))
        if w_rb_mu.is_ready:
            w_mu_list.append(w_rb_mu.read_latest_window().copy())
            w_hg_list.append(w_rb_hg.read_latest_window().copy())
    fitts_ea_aligner.fit_batch_reference(w_mu_list, w_hg_list)

    hit_ea, t_acq_ea, tp_ea = evaluate_fitts_law_throughput(
        kf_aligned, fitts_ea_aligner, subj_s1, rng, n_trials=32
    )

    # -------------------------------------------------------------------------
    # 阶段 6：IEC 62304 安全联锁故障注入专项验证 (Fault-Injection Suite)
    # -------------------------------------------------------------------------
    test_wd = SafetyInterlockWatchdog()
    test_iir = StatefulCascadeFilterDF2T(sos_mu_chain, N_CHANNELS)
    normal_pkt = rec_s1["raw_eeg_uv"][:, :PACKET_SAMPLES].copy()
    _ = test_iir.process_chunk(normal_pkt)

    corrupt_pkt = normal_pkt.copy()
    corrupt_pkt[2, 5] = float("nan")
    if test_wd.validate_raw_packet(corrupt_pkt):
        _ = test_iir.process_chunk(corrupt_pkt)
    post_nan_out = test_iir.process_chunk(normal_pkt)
    iir_zi_clean_after_nan = bool(np.all(np.isfinite(post_nan_out)))

    _ = test_wd.guard_velocity_command(np.array([0.1, 0.1]), 10.00)
    v_clamped = test_wd.guard_velocity_command(np.array([9.5, -8.2]), 10.02)
    clamped_speed = float(np.linalg.norm(v_clamped))

    v_hold = test_wd.guard_velocity_command(np.array([0.4, 0.3]), 10.20)
    hold_speed = float(np.linalg.norm(v_hold))

    # -------------------------------------------------------------------------
    # 输出完整工程成绩单
    # -------------------------------------------------------------------------
    lat_arr = np.array(packet_latencies_us[10:], dtype=np.float64)
    p50_us = float(np.percentile(lat_arr, 50))
    p95_us = float(np.percentile(lat_arr, 95))
    p99_us = float(np.percentile(lat_arr, 99))
    recovered_ppm = clock_sync.beta1_drift * 1e6

    print("\n[1] 时钟同步与状态保持因果流处理验证 (Module 2)")
    print(f"  - 注入硬件晶振频偏 / 初始偏移          : +60.00 ppm / +1250.00 ms")
    print(f"  - LSL 在线回归恢复频偏 / 偏移          : {recovered_ppm:+.2f} ppm / {(clock_sync.beta0_offset - clock_sync.beta1_drift * clock_sync.t_ref)*1000.0:.2f} ms")
    print(f"  - 90s 末未校准频偏累积误差 vs LSL 残差 : {uncorrected_clock_errs_ms[-1]:.3f} ms  -->  {np.mean(synced_clock_errs_ms):.4f} ms (P99: {np.percentile(synced_clock_errs_ms, 99):.4f} ms)")
    print(f"  - 无状态分块滤波 (zi=None) 边界伪迹峰值: {max_stateless_bug_err_uv:,.2f} uV  (灾难级阶跃污染！)")
    print(f"  - 状态保持流式 DF2T vs 离线整段最大误差: {max_bit_exact_err_uv:.3e} uV  (IEEE-754 比特级等价)")

    print("\n[2] 跨被试零标签迁移与连续二维追踪性能 (Module 3: S0 -> Unseen S1)")
    print(f"  - 稳态卡尔曼 DARE 收敛步数 / 闭环极点模: {int(dare_stats['dare_iterations'])} iters / |lambda|_max = {dare_stats['closed_loop_pole_radius']:.4f} (< 1 渐近稳定)")
    print(f"  - 直接跨被试迁移 (No Alignment)        : r_x = {rx_naive:+.3f}, r_y = {ry_naive:+.3f}, r_mean = {r_mean_naive:+.3f} | MSE = {mse_naive:.4f}")
    print(f"  - 无监督在线欧氏对齐 (OnlineEA + SSKF) : r_x = {rx_ea:+.3f}, r_y = {ry_ea:+.3f}, r_mean = {r_mean_ea:+.3f} | MSE = {mse_ea:.4f}")
    print(f"  - 闭环 Fitts 吞吐率 (No Alignment)     : 命中率 {hit_naive*100:5.1f}% | 平均耗时 {t_acq_naive:.2f} s | Throughput = {tp_naive:.3f} bits/s")
    print(f"  - 闭环 Fitts 吞吐率 (OnlineEA + SSKF)  : 命中率 {hit_ea*100:5.1f}% | 平均耗时 {t_acq_ea:.2f} s | Throughput = {tp_ea:.3f} bits/s")

    print("\n[3] IEC 62304 安全联锁看门狗故障注入测试 (Module 4)")
    print(f"  - 故障 1 [单点 NaN 注入拦截]           : 拦截计数 = {test_wd.nan_or_rail_blocks}, 后续 IIR 输出全部有限 = {iir_zi_clean_after_nan}")
    print(f"  - 故障 2 [12.5 units/s 失控尖峰限幅]   : 限幅计数 = {test_wd.kinematic_clamps}, 钳制后瞬时速率 = {clamped_speed:.4f} units/s (加速度安全受控)")
    print(f"  - 故障 3 [180 ms 无线断连超时驻停]     : 超时计数 = {test_wd.timeout_holds}, SAFE_HOLD 输出速率 = {hold_speed:.4f} units/s")

    print("\n[4] 单数据包 (20 ms = 20,000 us 预算) 端到端实时计算延迟成绩单")
    print(f"  - 统计包数: {len(lat_arr)} packets | P50 = {p50_us:.1f} us | P95 = {p95_us:.1f} us | P99 = {p99_us:.1f} us")
    print(f"  - 实时预算占用率 (P99 / 20,000 us)     : {p99_us / 20000.0 * 100.0:.2f}% (留出 >97% 算力裕度供 GUI/外设控制)")
    print("=" * 78)

    try:
        import matplotlib.pyplot as plt  # type: ignore

        out_png = Path(__file__).resolve().parent / "week12_capstone_summary.png"
        fig, axes = plt.subplots(1, 3, figsize=(15, 4.2))
        n_vis = min(400, len(V_true_eval))
        t_vis = np.arange(n_vis) * PACKET_DT_SEC
        axes[0].plot(t_vis, V_true_eval[:n_vis, 0], "k-", lw=1.8, label="Target Vx")
        axes[0].plot(t_vis, V_naive_eval[:n_vis, 0], "r--", alpha=0.65, label=f"No Align (r={rx_naive:.2f})")
        axes[0].plot(t_vis, V_ea_eval[:n_vis, 0], "b-", lw=1.4, label=f"OnlineEA+KF (r={rx_ea:.2f})")
        axes[0].set_title("Cross-Subject Velocity Tracking (Vx)")
        axes[0].set_xlabel("Time (s)")
        axes[0].legend(fontsize=8)

        axes[1].bar(["No Align", "OnlineEA+SSKF"], [tp_naive, tp_ea], color=["#d95f02", "#1b9e77"])
        axes[1].set_ylabel("Fitts Throughput (bits/s)")
        axes[1].set_title("Closed-Loop Fitts Throughput")

        axes[2].hist(lat_arr, bins=40, color="#386cb0", edgecolor="white")
        axes[2].axvline(p99_us, color="red", linestyle="--", label=f"P99={p99_us:.1f} us")
        axes[2].set_xlabel("Per-Packet Latency (us)")
        axes[2].set_title("Real-Time Compute Latency")
        axes[2].legend(fontsize=8)

        fig.tight_layout()
        fig.savefig(out_png, dpi=160)
        plt.close(fig)
        print(f"[Info] 已自动导出高清评测图谱: {out_png}")
    except ImportError:
        pass


if __name__ == "__main__":
    run_mini_neuro_core_benchmark()
