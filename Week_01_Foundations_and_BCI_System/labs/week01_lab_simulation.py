#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BCI-Research · Week 01 综合代码实验脚本 (week01_lab_simulation.py)
===================================================================
面向 EE + SWE 工程师的三大核心物理与实时信号处理仿真实验：
  实验 1：Hodgkin-Huxley (1952) 四维非线性微分方程组 RK4 求解器
          （单次动作电位离子电导剖析、双脉冲绝对不应期验证、阶跃电流 f-I 发放率分岔曲线）
  实验 2：真实直流偏置 + 眼电/工频伪迹下的头皮 EEG 流式处理对比
          （无状态分块灾难 vs. Direct-Form II Transposed 状态继承实时滤波 vs. 离线零相位双向滤波延迟与前瞻泄露分析）
  实验 3：Wolpaw 信息传输率（ITR）边界安全实现与在线时间窗长度帕累托寻优

运行依赖：仅需标准库 + numpy（若环境已安装 matplotlib，将自动额外生成高清可视化图谱）
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Tuple, List, Dict
import numpy as np


# =============================================================================
# 模块一：Hodgkin-Huxley (1952) 神经元生物物理模型（现代绝对电位约定 V_rest = -65 mV）
# =============================================================================

C_M = 1.0        # 膜比电容 (uF/cm^2)
G_NA = 120.0     # 最大钠电导 (mS/cm^2)
G_K = 36.0       # 最大钾电导 (mS/cm^2)
G_L = 0.3        # 漏电导 (mS/cm^2)
E_NA = 50.0      # 钠反转电位 (mV)
E_K = -77.0      # 钾反转电位 (mV)
E_L = -54.387    # 漏电流反转电位 (mV)，精确配平 V_rest = -65.0 mV


def _vtrap(x: np.ndarray | float, y: float) -> np.ndarray | float:
    """
    安全计算 x / (1 - exp(-x / y))，利用二阶泰勒展开消除 x -> 0 时的 0/0 数值奇点。
    当 u = x/y -> 0 时：x / (1 - exp(-u)) = y * u / (u - u^2/2 + u^3/6) ≈ y * (1 + u/2 + u^2/12)
    """
    u = np.asarray(x, dtype=np.float64) / y
    small = np.abs(u) < 1e-6
    # 避免在 np.where 未选中分支上触发除零警告
    u_safe = np.where(small, 1.0, u)
    exact = (u_safe * y) / (1.0 - np.exp(-u_safe))
    approx = y * (1.0 + 0.5 * u + (u * u) / 12.0)
    res = np.where(small, approx, exact)
    return float(res) if np.ndim(x) == 0 else res


def hh_rate_functions(v_mv: float) -> Tuple[float, float, float, float, float, float]:
    """返回标准 Hodgkin-Huxley 门控速率常数 (alpha_n, beta_n, alpha_m, beta_m, alpha_h, beta_h) [1/ms]"""
    alpha_n = 0.01 * _vtrap(v_mv + 55.0, 10.0)
    beta_n = 0.125 * math.exp(-(v_mv + 65.0) / 80.0)

    alpha_m = 0.1 * _vtrap(v_mv + 40.0, 10.0)
    beta_m = 4.0 * math.exp(-(v_mv + 65.0) / 18.0)

    alpha_h = 0.07 * math.exp(-(v_mv + 65.0) / 20.0)
    beta_h = 1.0 / (1.0 + math.exp(-0.1 * (v_mv + 35.0)))
    return alpha_n, beta_n, alpha_m, beta_m, alpha_h, beta_h


def hh_steady_state(v_mv: float = -65.0) -> np.ndarray:
    """求给定膜电位下的静息稳态初值向量 y0 = [V, n_inf, m_inf, h_inf]"""
    an, bn, am, bm, ah, bh = hh_rate_functions(v_mv)
    return np.array([
        v_mv,
        an / (an + bn),
        am / (am + bm),
        ah / (ah + bh),
    ], dtype=np.float64)


def hh_derivatives(state: np.ndarray, i_ext: float) -> np.ndarray:
    """HH 四维状态向量 state = [V, n, m, h] 的时间导数 d(state)/dt"""
    v, n, m, h = state
    an, bn, am, bm, ah, bh = hh_rate_functions(v)

    i_na = G_NA * (m ** 3) * h * (v - E_NA)
    i_k = G_K * (n ** 4) * (v - E_K)
    i_l = G_L * (v - E_L)

    dv_dt = (i_ext - i_na - i_k - i_l) / C_M
    dn_dt = an * (1.0 - n) - bn * n
    dm_dt = am * (1.0 - m) - bm * m
    dh_dt = ah * (1.0 - h) - bh * h
    return np.array([dv_dt, dn_dt, dm_dt, dh_dt], dtype=np.float64)


def simulate_hh_rk4(t_ms: np.ndarray, i_ext_trace: np.ndarray, v_init: float = -65.0) -> Dict[str, np.ndarray]:
    """使用经典四阶龙格-库塔法 (RK4) 积分 Hodgkin-Huxley 方程组"""
    n_steps = len(t_ms)
    dt = float(t_ms[1] - t_ms[0])
    states = np.zeros((n_steps, 4), dtype=np.float64)
    states[0] = hh_steady_state(v_init)

    for k in range(n_steps - 1):
        y = states[k]
        i_cur = float(i_ext_trace[k])
        i_nxt = float(i_ext_trace[k + 1])
        i_mid = 0.5 * (i_cur + i_nxt)

        k1 = hh_derivatives(y, i_cur)
        k2 = hh_derivatives(y + 0.5 * dt * k1, i_mid)
        k3 = hh_derivatives(y + 0.5 * dt * k2, i_mid)
        k4 = hh_derivatives(y + dt * k3, i_nxt)
        states[k + 1] = y + (dt / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)

    v = states[:, 0]
    n, m, h = states[:, 1], states[:, 2], states[:, 3]
    g_na = G_NA * (m ** 3) * h
    g_k = G_K * (n ** 4)
    return {"t_ms": t_ms, "V_mV": v, "n": n, "m": m, "h": h, "g_Na": g_na, "g_K": g_k, "I_ext": i_ext_trace}


def count_action_potentials(v_mv: np.ndarray, threshold_mv: float = 0.0) -> List[int]:
    """检测向上穿越 0 mV 后的局部动作电位峰值索引"""
    crossings = np.where((v_mv[:-1] < threshold_mv) & (v_mv[1:] >= threshold_mv))[0]
    peaks: List[int] = []
    for idx in crossings:
        win_end = min(len(v_mv), idx + 200)
        peaks.append(idx + int(np.argmax(v_mv[idx:win_end])))
    return peaks


# =============================================================================
# 模块二：工业级双二阶节（Biquad SOS）Direct-Form II Transposed 实时状态滤波器
# =============================================================================

def design_notch_biquad(f0_hz: float, fs_hz: float, q: float = 30.0) -> np.ndarray:
    """设计标准二阶数字陷波器系数 [b0, b1, b2, 1.0, a1, a2]（双线性变换精确零点）"""
    w0 = 2.0 * math.pi * f0_hz / fs_hz
    alpha = math.sin(w0) / (2.0 * q)
    cos_w0 = math.cos(w0)
    a0 = 1.0 + alpha
    return np.array([
        1.0 / a0,
        (-2.0 * cos_w0) / a0,
        1.0 / a0,
        1.0,
        (-2.0 * cos_w0) / a0,
        (1.0 - alpha) / a0,
    ], dtype=np.float64)


def design_bandpass_biquad_cascade(f_low_hz: float, f_high_hz: float, fs_hz: float, n_sections: int = 2) -> np.ndarray:
    """设计级联二阶带通滤波器组 (SOS 矩阵形状: [n_sections, 6])，中心频率增益严格为 0 dB"""
    f0 = math.sqrt(f_low_hz * f_high_hz)
    bw = f_high_hz - f_low_hz
    q = f0 / bw
    w0 = 2.0 * math.pi * f0 / fs_hz
    alpha = math.sin(w0) / (2.0 * q)
    cos_w0 = math.cos(w0)
    a0 = 1.0 + alpha
    single_sec = np.array([
        alpha / a0,
        0.0,
        -alpha / a0,
        1.0,
        (-2.0 * cos_w0) / a0,
        (1.0 - alpha) / a0,
    ], dtype=np.float64)
    return np.tile(single_sec, (n_sections, 1))


def sosfilt_steady_zi(sos: np.ndarray) -> np.ndarray:
    """
    计算二阶节级联滤波器在单位阶跃输入 x = 1 下的稳态内部状态 zi (形状: [n_sections, 2])，
    等价于 scipy.signal.sosfilt_zi(sos)。用于在流启动瞬间立即吸收毫伏级电极半电池直流偏置！
    """
    n_sec = sos.shape[0]
    zi = np.zeros((n_sec, 2), dtype=np.float64)
    x_ss = 1.0
    for s in range(n_sec):
        b0, b1, b2, _, a1, a2 = sos[s]
        # 稳态传递函数直流增益 H(z=1) = (b0 + b1 + b2) / (1 + a1 + a2)
        y_ss = x_ss * (b0 + b1 + b2) / (1.0 + a1 + a2)
        z2 = b2 * x_ss - a2 * y_ss
        z1 = b1 * x_ss - a1 * y_ss + z2
        zi[s, 0] = z1
        zi[s, 1] = z2
        x_ss = y_ss
    return zi


def sosfilt_df2t(sos: np.ndarray, x: np.ndarray, zi: np.ndarray | None = None) -> Tuple[np.ndarray, np.ndarray]:
    """
    Direct-Form II Transposed (DF2T) 因果级联二阶节滤波（与 scipy.signal.sosfilt 及嵌入式 CMSIS-DSP 数学完全等价）。
    支持传入并返回内部寄存器状态 zi，实现跨数据块（Chunk-by-Chunk）零瞬态无缝衔接！
    """
    y = np.array(x, dtype=np.float64, copy=True)
    n_sec = sos.shape[0]
    state = np.zeros((n_sec, 2), dtype=np.float64) if zi is None else np.array(zi, dtype=np.float64, copy=True)

    for s in range(n_sec):
        b0, b1, b2, _, a1, a2 = sos[s]
        z1, z2 = float(state[s, 0]), float(state[s, 1])
        for n in range(len(y)):
            xn = float(y[n])
            yn = b0 * xn + z1
            z1 = b1 * xn - a1 * yn + z2
            z2 = b2 * xn - a2 * yn
            y[n] = yn
        state[s, 0], state[s, 1] = z1, z2

    return y, state


def sosfiltfilt_zero_phase(sos: np.ndarray, x: np.ndarray) -> np.ndarray:
    """
    离线双向零相位滤波（正向因果滤波 + 时间反转反向滤波）：
    彻底抵消相位延迟，但因反向遍历利用了“未来时刻样本”，在实时闭环 BCI 中物理不可实现！
    """
    zi_base = sosfilt_steady_zi(sos)
    y_fwd, _ = sosfilt_df2t(sos, x, zi=zi_base * x[0])
    y_rev = y_fwd[::-1]
    y_bwd, _ = sosfilt_df2t(sos, y_rev, zi=zi_base * y_rev[0])
    return y_bwd[::-1]


# =============================================================================
# 模块三：工业级边界安全 Wolpaw 信息传输率（ITR）计算引擎
# =============================================================================

def compute_wolpaw_itr(n_classes: int, accuracy: float, trial_duration_sec: float) -> Tuple[float, float]:
    """
    计算 Wolpaw 离散对称信道单次比特量 B [bits/trial] 与信息传输率 ITR [bits/min]。

    严格处理的工程边界：
      1. n_classes < 2 或 trial_duration_sec <= 0 -> 抛出 ValueError
      2. accuracy <= 1 / n_classes（随机瞎猜或低于随机水平） -> 截断返回 (0.0, 0.0)，规避凸函数假正值陷阱！
      3. accuracy >= 1.0 -> 显式极限返回 B = log2(N)，规避 0 * log2(0) = NaN 奇点！
    """
    if n_classes < 2:
        raise ValueError(f"目标类别数 n_classes 必须 >= 2，收到: {n_classes}")
    if trial_duration_sec <= 0.0:
        raise ValueError(f"单次选择总周期 trial_duration_sec 必须 > 0，收到: {trial_duration_sec}")
    if not (0.0 <= accuracy <= 1.0):
        raise ValueError(f"分类准确率 accuracy 必须在 [0, 1] 内，收到: {accuracy}")

    chance_level = 1.0 / n_classes
    if accuracy <= chance_level:
        return 0.0, 0.0

    if accuracy >= 1.0 - 1e-15:
        bits_per_trial = math.log2(n_classes)
    else:
        p = accuracy
        q = (1.0 - p) / (n_classes - 1)
        bits_per_trial = math.log2(n_classes) + p * math.log2(p) + (1.0 - p) * math.log2(q)

    itr_bpm = bits_per_trial * (60.0 / trial_duration_sec)
    return bits_per_trial, itr_bpm


# =============================================================================
# 主实验运行入口
# =============================================================================

def main() -> None:
    print("=" * 78)
    print("BCI-Research · Week 01 综合仿真实验报告")
    print("=" * 78)

    # -------------------------------------------------------------------------
    # 实验 1：Hodgkin-Huxley 动作电位、绝对不应期与发放率分岔验证
    # -------------------------------------------------------------------------
    print("\n[实验 1] Hodgkin-Huxley (1952) 生物物理模型数值积分验证")
    dt_ms = 0.01
    t_single = np.arange(0.0, 25.0 + dt_ms, dt_ms)
    i_single = np.where((t_single >= 5.0) & (t_single <= 6.0), 10.0, 0.0)
    res_single = simulate_hh_rk4(t_single, i_single)

    v_rest = res_single["V_mV"][0]
    v_peak = float(np.max(res_single["V_mV"]))
    t_peak = float(t_single[int(np.argmax(res_single["V_mV"]))])
    v_min = float(np.min(res_single["V_mV"]))
    gna_max = float(np.max(res_single["g_Na"]))
    gk_max = float(np.max(res_single["g_K"]))

    print(f"  1.1 单次动作电位 (I_ext = 10 uA/cm^2, 5~6 ms):")
    print(f"      • 静息膜电位 V_rest      = {v_rest:+.3f} mV")
    print(f"      • 动作电位峰值 V_peak    = {v_peak:+.3f} mV (@ t = {t_peak:.2f} ms)")
    print(f"      • 后超极化谷值 V_min     = {v_min:+.3f} mV (逼近钾反转电位 E_K = {E_K:.1f} mV)")
    print(f"      • 峰值电导 g_Na_max      = {gna_max:.2f} mS/cm^2 | g_K_max = {gk_max:.2f} mS/cm^2")

    # 双脉冲不应期实验：对比脉冲间隔 2.5 ms vs 12.0 ms
    t_pair = np.arange(0.0, 35.0 + dt_ms, dt_ms)
    for delta_ms in (2.5, 12.0):
        i_pair = np.where(
            ((t_pair >= 5.0) & (t_pair <= 6.0))
            | ((t_pair >= 5.0 + delta_ms) & (t_pair <= 6.0 + delta_ms)),
            15.0,
            0.0,
        )
        res_pair = simulate_hh_rk4(t_pair, i_pair)
        peaks = count_action_potentials(res_pair["V_mV"])
        print(f"  1.2 双脉冲不应期测试 (双脉冲间隔 Δt = {delta_ms:4.1f} ms): 触发脉冲数 = {len(peaks)} 个")

    # 阶跃恒流注入 f-I 曲线
    t_step = np.arange(0.0, 200.0 + dt_ms, dt_ms)
    print("  1.3 恒定阶跃电流注入 (200 ms) 神经元发放率曲线:")
    for i_amp in (2.0, 5.0, 7.0, 10.0, 20.0, 40.0):
        i_trace = np.where(t_step >= 10.0, i_amp, 0.0)
        res_step = simulate_hh_rk4(t_step, i_trace)
        peaks = count_action_potentials(res_step["V_mV"])
        rate_hz = len(peaks) / 0.190  # 有效刺激窗 190 ms
        print(f"      • I_ext = {i_amp:4.1f} uA/cm^2 -> 脉冲数 = {len(peaks):2d} | 等效发放率 ≈ {rate_hz:5.1f} Hz")

    # -------------------------------------------------------------------------
    # 实验 2：含 50 mV 直流偏置与眼电/工频干扰的 EEG 流式实时滤波 vs 离线零相位滤波
    # -------------------------------------------------------------------------
    print("\n[实验 2] 实时流式因果滤波 (Stateful vs Stateless) 与离线零相位滤波对比")
    fs = 500.0
    t_sec = np.arange(0.0, 3.0, 1.0 / fs)  # 3.0 秒，1500 个采样点
    rng = np.random.default_rng(42)

    # 真实目标信号：在 t ∈ [1.0, 2.0] 秒突发出现的 10 Hz 枕叶/感觉运动 Alpha 节律 (幅值 25 uV)
    alpha_envelope = np.where((t_sec >= 1.0) & (t_sec <= 2.0), 25.0, 0.0)
    clean_alpha = alpha_envelope * np.sin(2.0 * np.pi * 10.0 * t_sec)

    # 叠加真实世界三大干扰：
    # (1) TI ADS1299 直流耦合常见的 +50,000 uV (+50 mV) 电极半电池直流偏置
    dc_offset_uv = 50_000.0
    # (2) t = 0.5 s 处一次幅值 +250 uV 的前额眨眼慢波伪迹 (高斯钟形慢脉冲，频段 < 4 Hz)
    eog_blink_uv = 250.0 * np.exp(-0.5 * ((t_sec - 0.50) / 0.09) ** 2)
    # (3) 幅值 80 uV 的 50 Hz 市电工频干扰 + 3 uV 高斯本底噪声
    line_50hz_uv = 80.0 * np.sin(2.0 * np.pi * 50.0 * t_sec)
    noise_uv = rng.normal(0.0, 3.0, size=len(t_sec))

    raw_eeg_uv = dc_offset_uv + clean_alpha + eog_blink_uv + line_50hz_uv + noise_uv

    # 级联滤波器组：50 Hz 陷波器 + 四阶 8–13 Hz Alpha 带通滤波器
    sos_notch = design_notch_biquad(50.0, fs, q=30.0)[np.newaxis, :]
    sos_bp = design_bandpass_biquad_cascade(8.0, 13.0, fs, n_sections=2)
    sos_chain = np.vstack([sos_notch, sos_bp])

    # 基准 A：整段单次因果滤波（用首个采样点预热稳态 zi）
    zi_init = sosfilt_steady_zi(sos_chain) * raw_eeg_uv[0]
    y_causal_full, _ = sosfilt_df2t(sos_chain, raw_eeg_uv, zi=zi_init)

    # 方式 B（正确在线流式工程实践）：每 20 ms（10 个样本）到达一个数据包，严格传递内部状态 zi
    chunk_len = 10  # 20 ms @ 500 Hz
    y_stream_stateful = np.zeros_like(raw_eeg_uv)
    zi_running = sosfilt_steady_zi(sos_chain) * raw_eeg_uv[0]
    for start in range(0, len(raw_eeg_uv), chunk_len):
        end = start + chunk_len
        y_chunk, zi_running = sosfilt_df2t(sos_chain, raw_eeg_uv[start:end], zi=zi_running)
        y_stream_stateful[start:end] = y_chunk

    # 方式 C（新手最常犯的致命 Bug）：每收到一个 20 ms 数据包都直接调用默认滤波（zi 归零重置！）
    y_stream_stateless_bug = np.zeros_like(raw_eeg_uv)
    for start in range(0, len(raw_eeg_uv), chunk_len):
        end = start + chunk_len
        y_chunk, _ = sosfilt_df2t(sos_chain, raw_eeg_uv[start:end], zi=None)
        y_stream_stateless_bug[start:end] = y_chunk

    # 方式 D（离线论文常用但在线不可实现）：双向零相位滤波 (filtfilt)
    y_acausal_filtfilt = sosfiltfilt_zero_phase(sos_chain, raw_eeg_uv)

    err_stateful = float(np.max(np.abs(y_stream_stateful - y_causal_full)))
    err_stateless = float(np.max(np.abs(y_stream_stateless_bug - y_causal_full)))

    # 对比 t = 1.000 s Alpha 节律突发前后的因果延迟与非因果超前泄露
    pre_onset_mask = (t_sec >= 0.90) & (t_sec < 1.00)
    pre_leak_causal = float(np.max(np.abs(y_stream_stateful[pre_onset_mask])))
    pre_leak_filtfilt = float(np.max(np.abs(y_acausal_filtfilt[pre_onset_mask])))

    # 测量因果滤波在稳定段 [1.3, 1.9] s 相对于真实 clean_alpha 的互相关峰值滞后（群延迟/相位延迟）
    steady_mask = (t_sec >= 1.30) & (t_sec <= 1.90)
    lags = np.arange(-50, 51)
    corr_causal = [
        float(np.sum(clean_alpha[steady_mask] * np.roll(y_stream_stateful, -lag)[steady_mask]))
        for lag in lags
    ]
    best_lag_causal_ms = lags[int(np.argmax(corr_causal))] * (1000.0 / fs)

    # 测量包络能量上升达到 50% 稳态峰值所需的群延迟 (Envelope 50% Rise Latency)
    env_causal = np.sqrt(np.convolve(y_stream_stateful ** 2, np.ones(25) / 25.0, mode="same"))
    env_filtfilt = np.sqrt(np.convolve(y_acausal_filtfilt ** 2, np.ones(25) / 25.0, mode="same"))
    half_target = 0.5 * (25.0 / math.sqrt(2.0))
    t_50_causal = float(t_sec[np.where((t_sec >= 0.95) & (env_causal >= half_target))[0][0]])
    t_50_filtfilt = float(t_sec[np.where((t_sec >= 0.85) & (env_filtfilt >= half_target))[0][0]])

    print(f"  2.1 流式分块 (20 ms/包) 状态继承一致性检验 (存在 +50 mV 直流电极偏置):")
    print(f"      • 正确传递状态 zi 最大逐点绝对误差 : {err_stateful:.3e} uV (严格等价整段连续滤波！)")
    print(f"      • 未传递状态 zi (Stateless Bug) 误差: {err_stateless:,.1f} uV (每 20 ms 爆发毫伏级阶跃瞬态，彻底摧毁信号！)")
    print(f"  2.2 眼电慢波 (t=0.5s, +250 uV) 与 50 Hz 工频 (80 uV) 抑制后基线残余:")
    blink_mask = (t_sec >= 0.40) & (t_sec <= 0.65)
    print(f"      • 眨眼区间 [0.40, 0.65] s 滤波后 RMS : {float(np.sqrt(np.mean(y_stream_stateful[blink_mask]**2))):.2f} uV (250 uV 慢波与 80 uV 工频均被干净滤除)")
    print(f"  2.3 实时因果滤波 vs 离线零相位双向滤波 (Alpha 真实开启时刻 t_onset = 1.000 s):")
    print(f"      • 事件发生前 [0.90, 1.00) s 最大幅值 : 因果滤波 = {pre_leak_causal:.2f} uV | 离线 filtfilt = {pre_leak_filtfilt:.2f} uV (非因果前瞻泄露到事件发生前！)")
    print(f"      • 包络上升达半峰值时刻 t_50          : 因果滤波 = {t_50_causal:.3f} s (群延迟 +{(t_50_causal - 1.0)*1000:.1f} ms) | 离线 filtfilt = {t_50_filtfilt:.3f} s")
    print(f"      • 10 Hz 载波稳态互相关峰值时延       : {best_lag_causal_ms:+.1f} ms")

    # -------------------------------------------------------------------------
    # 实验 3：Wolpaw ITR 边界校验与 40 目标 SSVEP 最优数据窗长度搜索
    # -------------------------------------------------------------------------
    print("\n[实验 3] Wolpaw 信息传输率 (ITR) 边界安全检验与在线窗口长度寻优")
    _, itr_sys_a = compute_wolpaw_itr(n_classes=2, accuracy=0.95, trial_duration_sec=8.0)
    _, itr_sys_b = compute_wolpaw_itr(n_classes=40, accuracy=0.85, trial_duration_sec=1.0)
    _, itr_below_chance = compute_wolpaw_itr(n_classes=2, accuracy=0.10, trial_duration_sec=1.0)
    _, itr_perfect = compute_wolpaw_itr(n_classes=40, accuracy=1.00, trial_duration_sec=1.0)

    print(f"  3.1 Day 1 讲义算例核验:")
    print(f"      • 系统甲 (N=2,  P=0.95, T=8.0s) -> ITR = {itr_sys_a:6.2f} bits/min")
    print(f"      • 系统乙 (N=40, P=0.85, T=1.0s) -> ITR = {itr_sys_b:6.2f} bits/min")
    print(f"      • 边界守卫检验: 低于随机水平 (N=2, P=0.10) -> ITR = {itr_below_chance:.2f} bits/min | 满分奇点 (N=40, P=1.0) -> ITR = {itr_perfect:.2f} bits/min")

    # 模拟 40 分类 SSVEP 准确率随数据窗长 T_win 增长的饱和曲线（固定视线转移开销 T_shift = 0.50 s）
    t_shift = 0.50
    win_grid = np.linspace(0.20, 2.50, 24)
    best_win, best_itr, best_acc = 0.0, -1.0, 0.0
    print("  3.2 40 目标 SSVEP 在线窗口长度帕累托寻优 (固定视线转移开销 T_shift = 0.50 s):")
    for w in win_grid:
        # 典型证据累积饱和模型：P(w) = 1/40 + (0.99 - 1/40) * (1 - exp(-(w - 0.12)/0.35))
        acc_w = max(1.0 / 40.0, 1.0 / 40.0 + (0.99 - 1.0 / 40.0) * (1.0 - math.exp(-max(0.0, w - 0.12) / 0.35)))
        _, itr_w = compute_wolpaw_itr(40, acc_w, w + t_shift)
        if itr_w > best_itr:
            best_win, best_itr, best_acc = float(w), itr_w, acc_w
    print(f"      • 最优在线数据窗长 T_win* = {best_win:.2f} s (总周期 T = {best_win + t_shift:.2f} s)")
    print(f"      • 对应平衡点单次准确率 P* = {best_acc * 100:.1f}% -> 最大化实用 ITR* = {best_itr:.2f} bits/min")
    _, itr_long = compute_wolpaw_itr(40, 0.988, 2.50 + t_shift)
    print(f"      • 对比盲目追求 98.8% 高准确率拉长至 T_win = 2.50 s -> ITR 反而暴跌至 {itr_long:.2f} bits/min！")

    # 可选绘图输出（若用户虚拟环境中安装了 matplotlib）
    try:
        import matplotlib.pyplot as plt
        fig, axes = plt.subplots(3, 1, figsize=(10, 9), constrained_layout=True)
        axes[0].plot(t_single, res_single["V_mV"], label="V_m (mV)", color="#1f77b4", lw=1.8)
        axes[0].set_title("Exp 1: Hodgkin-Huxley Action Potential Waveform")
        axes[0].set_xlabel("Time (ms)")
        axes[0].set_ylabel("Membrane Potential (mV)")
        axes[0].grid(True, alpha=0.3)

        zoom = (t_sec >= 0.80) & (t_sec <= 2.20)
        axes[1].plot(t_sec[zoom], clean_alpha[zoom], label="Ground-Truth Clean 10Hz Alpha", color="black", alpha=0.45)
        axes[1].plot(t_sec[zoom], y_stream_stateful[zoom], label="Online Causal Stateful SOS", color="#d62728", lw=1.5)
        axes[1].plot(t_sec[zoom], y_acausal_filtfilt[zoom], label="Offline Zero-Phase filtfilt", color="#2ca02c", ls="--")
        axes[1].axvline(1.0, color="gray", ls=":", label="True Alpha Onset (1.0s)")
        axes[1].set_title("Exp 2: Online Causal Stateful Filtering vs Offline Zero-Phase Filtering")
        axes[1].set_xlabel("Time (s)")
        axes[1].set_ylabel("Amplitude (uV)")
        axes[1].legend(loc="upper right")
        axes[1].grid(True, alpha=0.3)

        itr_curve = [
            compute_wolpaw_itr(
                40,
                max(1.0 / 40.0, 1.0 / 40.0 + (0.99 - 1.0 / 40.0) * (1.0 - math.exp(-max(0.0, w - 0.12) / 0.35))),
                w + t_shift,
            )[1]
            for w in win_grid
        ]
        axes[2].plot(win_grid, itr_curve, marker="o", color="#9467bd")
        axes[2].axvline(best_win, color="#d62728", ls="--", label=f"Optimal T_win = {best_win:.2f}s ({best_itr:.1f} bpm)")
        axes[2].set_title("Exp 3: 40-Target SSVEP Window Length vs Online ITR Trade-off")
        axes[2].set_xlabel("Data Window Length T_win (s)")
        axes[2].set_ylabel("ITR (bits/min)")
        axes[2].legend()
        axes[2].grid(True, alpha=0.3)

        out_png = Path(__file__).resolve().parent / "week01_lab_results.png"
        fig.savefig(out_png, dpi=160)
        plt.close(fig)
        print(f"\n[图表已生成] 仿真结果可视化图谱已保存至: {out_png}")
    except ImportError:
        print("\n[提示] 当前默认 Python 未安装 matplotlib；已在控制台输出全部精确数值基准（配置 .venv 安装 matplotlib 后重跑即可自动出图）。")


if __name__ == "__main__":
    main()
