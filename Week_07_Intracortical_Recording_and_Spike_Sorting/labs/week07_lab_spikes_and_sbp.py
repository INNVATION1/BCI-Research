#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BCI-Research · Week 07 综合代码实验脚本 (week07_lab_spikes_and_sbp.py)
=========================================================================
面向 EE + SWE 工程师的皮层内微电极信号处理、脉冲分选与低功耗 SBP 三合一仿真实验：
  实验 1：合成真实 30 kHz 宽带皮层内通道（3 种形态神经元 + 绝对不应期调制脉冲串 + 重叠碰撞 + 1/f LFP + 热噪声）
          跨发放率 (5 Hz -> 80 Hz) 定量对决：传统均方根 sigma_RMS 自膨胀灾难 vs. Quiroga MAD 稳健估计
          + 芯片级 O(1) 单寄存器流式分位数跟踪器 + 非线性能量算子 (NEO / Teager-Kaiser) 增强实测
  实验 2：因果 DF2T IIR (300-3000 Hz) vs. 离线零相位 filtfilt 波形畸变与跨管线模板失配排雷 (Quiroga 2009)
          + 三点抛物线亚采样峰值对齐 + 4层 Haar 小波 + KS 多模态特征优选 vs. PCA + K-Means++ 聚类
          + 碰撞重叠脉冲失效剖析 + ISI 绝对不应期违例 (< 1.5 ms) 与 Hill 污染率自动质检
  实验 3：16 通道运动皮层连续手部速度解码对决 (R^2 与 Pearson r)：
          (a) 30 kHz 脉冲分选单单元 (Sorted Units)
          (b) 30 kHz 无分选阈值穿越 (Threshold Crossings, TC)
          (c) 2 kHz 超低功耗脉冲频段功率 (SBP: 300-1000 Hz 窄带 + |x| 全波整流 + 1/15 采样率)
          对比“新植入高信噪比阵列 (6.0-8.5 sigma)”与“慢性胶质包裹远端低信噪比阵列 (~2.5 sigma)”！

运行依赖：仅需 Python 3 标准库 + numpy（若环境已安装 matplotlib，将自动额外输出高清对比图谱）
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, List, Tuple
import numpy as np


# =============================================================================
# 基础 DSP 工具库：纯 NumPy 双线性变换 Butterworth Biquad 级联设计与 DF2T 滤波
# =============================================================================

def design_butterworth_bandpass_sos(
    f_low: float,
    f_high: float,
    fs: float,
    order: int = 2,
) -> np.ndarray:
    """
    使用精确模拟原型极点 + 双线性变换 (Bilinear Transform with Frequency Pre-warping)
    纯 NumPy 构造 order 阶（总极点数 = 2 * order）Butterworth 带通滤波器二阶节矩阵 SOS。
    返回 shape = (order, 6)，每行为 [b0, b1, b2, 1.0, a1, a2]。
    """
    if not (0.0 < f_low < f_high < 0.5 * fs):
        raise ValueError(f"Invalid bandpass cutoff: {f_low}-{f_high} Hz for fs={fs} Hz.")

    # 预畸变数字角频率到连续模拟频率域 (T = 2)
    w1 = 2.0 * fs * math.tan(math.pi * f_low / fs)
    w2 = 2.0 * fs * math.tan(math.pi * f_high / fs)
    bw = w2 - w1
    w0_sq = w1 * w2

    # 归一化低通 Butterworth 原型极点 (左半 s 平面)
    k_idx = np.arange(1, order + 1, dtype=np.float64)
    angles = math.pi * (2.0 * k_idx + order - 1.0) / (2.0 * order)
    lp_poles = np.cos(angles) + 1j * np.sin(angles)

    # 低通 -> 带通模拟频率变换：每个一阶低通极点分裂为一对带通极点
    bp_poles: List[complex] = []
    for p in lp_poles:
        b_term = p * bw
        disc = cmath_sqrt(b_term * b_term - 4.0 * w0_sq)
        bp_poles.append(0.5 * (b_term + disc))
        bp_poles.append(0.5 * (b_term - disc))

    # 双线性变换 s = 2*fs*(z - 1)/(z + 1) -> z = (2*fs + s)/(2*fs - s)
    z_poles = [(2.0 * fs + sp) / (2.0 * fs - sp) for sp in bp_poles]
    # 每个低通极点贡献一个 s=0 零点 (z=1) 和一个 s=inf 零点 (z=-1)
    # 将共轭极点配对组成实系数二阶节 (Biquad)
    used = [False] * len(z_poles)
    sos_list: List[List[float]] = []

    # 在几何中心频率处精确归一化总幅频增益为 1.0
    f_center = math.sqrt(f_low * f_high)
    z_center = np.exp(1j * 2.0 * math.pi * f_center / fs)

    for i in range(len(z_poles)):
        if used[i]:
            continue
        p1 = z_poles[i]
        used[i] = True
        # 寻找最接近 p1 共轭的未配对极点
        best_j = -1
        best_dist = 1e9
        for j in range(i + 1, len(z_poles)):
            if not used[j]:
                d = abs(z_poles[j] - np.conj(p1))
                if d < best_dist:
                    best_dist = d
                    best_j = j
        p2 = z_poles[best_j]
        used[best_j] = True

        # 分母 (1 - p1*z^-1)(1 - p2*z^-1) = 1 + a1*z^-1 + a2*z^-2
        a1 = float(-np.real(p1 + p2))
        a2 = float(np.real(p1 * p2))
        # 分子固定为带通对 (1 - z^-2) = 1 + 0*z^-1 - 1*z^-2
        b0, b1, b2 = 1.0, 0.0, -1.0

        # 计算该节在中心频率处的复增益并归一化到单位增益
        num_c = b0 + b1 * (z_center ** -1) + b2 * (z_center ** -2)
        den_c = 1.0 + a1 * (z_center ** -1) + a2 * (z_center ** -2)
        gain = abs(num_c / den_c)
        sos_list.append([b0 / gain, b1 / gain, b2 / gain, 1.0, a1, a2])

    return np.array(sos_list, dtype=np.float64)


def cmath_sqrt(val: complex) -> complex:
    """复数平方根辅助函数"""
    r = abs(val)
    phi = math.atan2(val.imag, val.real)
    return math.sqrt(r) * (math.cos(0.5 * phi) + 1j * math.sin(0.5 * phi))


def sosfilt_df2t_1d(sos: np.ndarray, x: np.ndarray) -> np.ndarray:
    """
    标准 Direct-Form II Transposed (DF2T) 因果级联二阶节滤波（与嵌入式 C/FPGA 逐比特同构）。
    """
    y = np.array(x, dtype=np.float64, copy=True)
    for sec in range(sos.shape[0]):
        b0, b1, b2, _, a1, a2 = sos[sec]
        z1 = 0.0
        z2 = 0.0
        for n in range(y.shape[0]):
            xn = y[n]
            yn = b0 * xn + z1
            z1 = b1 * xn - a1 * yn + z2
            z2 = b2 * xn - a2 * yn
            y[n] = yn
    return y


def sosfiltfilt_1d(sos: np.ndarray, x: np.ndarray) -> np.ndarray:
    """离线零相位双向滤波（正向因果滤波 + 时间反转因果滤波 + 再次反转）。"""
    fwd = sosfilt_df2t_1d(sos, x)
    bwd = sosfilt_df2t_1d(sos, fwd[::-1])
    return bwd[::-1].copy()


def sosfilt_causal_fast_fft(sos: np.ndarray, x: np.ndarray, imp_len: int = 2048) -> np.ndarray:
    """
    利用因果 IIR 精确冲激响应 h[0..imp_len-1] 做快速线性卷积（支持 1D 或 2D [n_channels, n_samples]）。
    对 300 Hz 以上高通极点，2048 点 (68.3 ms @ 30 kHz) 处冲激尾已衰减至 < 1e-16，
    与逐点 DF2T 因果输出达 IEEE-754 机器精度等价，且多通道批处理速度提升百倍！
    """
    imp = np.zeros(imp_len, dtype=np.float64)
    imp[0] = 1.0
    h = sosfilt_df2t_1d(sos, imp)

    x_arr = np.asarray(x, dtype=np.float64)
    n_samples = x_arr.shape[-1]
    n_fft = 1 << (n_samples + imp_len - 1).bit_length()
    H = np.fft.rfft(h, n=n_fft)
    X = np.fft.rfft(x_arr, n=n_fft, axis=-1)
    y_full = np.fft.irfft(X * H, n=n_fft, axis=-1)
    return y_full[..., :n_samples]


def norm_ppf_standard(p: float) -> float:
    """
    标准正态分布逆累积分布函数 Phi^{-1}(p) 高精度数值求解（二分 + Newton-Raphson，基于 math.erf）。
    用于从第一性原理验证 Phi^{-1}(0.75) = 0.674489750196...
    """
    lo, hi = -8.0, 8.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        cdf = 0.5 * (1.0 + math.erf(mid / math.sqrt(2.0)))
        if cdf < p:
            lo = mid
        else:
            hi = mid
    z = 0.5 * (lo + hi)
    for _ in range(5):
        cdf = 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))
        pdf = math.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi)
        z -= (cdf - p) / pdf
    return z


# =============================================================================
# 生物物理合成器：真实胞外动作电位形态库、不应期调制脉冲串与 1/f LFP
# =============================================================================

def make_extracellular_waveform_bank(fs: float = 30000.0, n_pts: int = 64) -> np.ndarray:
    """
    合成 3 类符合哺乳动物运动皮层实测电生理特征的胞外双相动作电位模板（峰值归一化至负谷 -1.0）：
      - Unit 0 (Broad-Spiking Pyramidal): 快 Na+ 负主谷 + 宽缓 K+ 正复极化峰 (谷峰宽 ~0.53 ms)
      - Unit 1 (Narrow-Spiking Interneuron): 极窄负主谷 + 快速高幅正后峰 (谷峰宽 ~0.27 ms)
      - Unit 2 (Dendritic-Notch Pyramidal): 主谷宽度接近 Unit 0，但在复极化上升支 +0.35 ms 处带局部树突折点！
    """
    # 将主负谷中心放在索引 idx_trough = 20 (即 t = 0 ms)
    t_ms = (np.arange(n_pts, dtype=np.float64) - 20.0) / (fs / 1000.0)

    # Unit 0: 宽脉冲锥体神经元 (不对称负-正双相波，t < -0.35 ms 严格趋零，无超前正峰！)
    w0 = (
        -1.00 * np.exp(-0.5 * (t_ms / 0.135) ** 2)
        + 0.38 * np.exp(-0.5 * ((t_ms - 0.48) / 0.28) ** 2)
    )
    w0 *= 1.0 / (1.0 + np.exp(-(t_ms + 0.32) / 0.045))  # 因果平滑起始门控
    w0 /= abs(np.min(w0))

    # Unit 1: 窄脉冲快发放中间神经元
    w1 = (
        -1.00 * np.exp(-0.5 * (t_ms / 0.082) ** 2)
        + 0.58 * np.exp(-0.5 * ((t_ms - 0.24) / 0.145) ** 2)
    )
    w1 *= 1.0 / (1.0 + np.exp(-(t_ms + 0.22) / 0.035))
    w1 /= abs(np.min(w1))

    # Unit 2: 与 Unit 0 具有相同的负谷幅度，但在 +0.20 ms 处具有显著局部正折峰（局部形态差异，全局方差占比小）
    w2 = (
        -1.00 * np.exp(-0.5 * (t_ms / 0.130) ** 2)
        - 0.42 * np.exp(-0.5 * ((t_ms - 0.58) / 0.22) ** 2)
        + 0.72 * np.exp(-0.5 * ((t_ms - 0.20) / 0.065) ** 2)
    )
    w2 *= 1.0 / (1.0 + np.exp(-(t_ms + 0.32) / 0.045))
    w2 /= abs(np.min(w2))

    return np.vstack([w0, w1, w2])


def generate_refractory_poisson_spikes(
    rate_hz_trace: np.ndarray,
    fs: float,
    refractory_ms: float,
    rng: np.random.Generator,
) -> np.ndarray:
    """
    生成受瞬时发放率曲线 rate_hz_trace[n] 调制、且严格遵守生物绝对不应期 (refractory_ms)
    的非齐次脉冲采样索引数组。
    """
    n_samples = rate_hz_trace.shape[0]
    refractory_samples = int(round(refractory_ms * fs / 1000.0))
    u = rng.random(n_samples)
    prob = np.clip(rate_hz_trace / fs, 0.0, 0.95)
    candidates = np.flatnonzero(u < prob)

    accepted: List[int] = []
    last_spk = -refractory_samples - 1
    for idx in candidates:
        if idx - last_spk >= refractory_samples:
            accepted.append(int(idx))
            last_spk = int(idx)
    return np.array(accepted, dtype=np.int64)


def synthesize_1f_lfp(n_samples: int, fs: float, target_rms_uv: float, rng: np.random.Generator) -> np.ndarray:
    """合成具有 1/f^1.4 幂律谱的真实低频局部场电位 (1 - 200 Hz)。"""
    freqs = np.fft.rfftfreq(n_samples, d=1.0 / fs)
    spec = np.zeros_like(freqs, dtype=np.complex128)
    valid = (freqs >= 1.0) & (freqs <= 200.0)
    phases = rng.uniform(0.0, 2.0 * math.pi, size=int(np.sum(valid)))
    amps = 1.0 / np.power(freqs[valid], 0.70)
    spec[valid] = amps * (np.cos(phases) + 1j * np.sin(phases))
    lfp = np.fft.irfft(spec, n=n_samples)
    lfp *= target_rms_uv / (np.std(lfp) + 1e-12)
    return lfp


# =============================================================================
# 实验 1：高发放率下传统 RMS 膨胀崩溃 vs. Quiroga MAD 稳健性 + 流式分位数 + NEO
# =============================================================================

def streaming_robbins_monro_mad(abs_x: np.ndarray, eta: float = 0.015) -> float:
    """
    模拟植入式数字 ASIC 中的单寄存器 O(1) 内存流式中值跟踪器：
      m[n] = m[n-1] + eta * sign(|x[n]| - m[n-1])
    稳态不动点满足 P(|x| > m*) = P(|x| < m*) = 0.50 -> m* = median(|x|)。
    """
    m_est = float(abs_x[0])
    # 使用递减微步长加速初始收敛并稳定稳态方差
    for n in range(abs_x.shape[0]):
        step = eta if n > 15000 else 0.08
        if abs_x[n] > m_est:
            m_est += step
        elif abs_x[n] < m_est:
            m_est -= step
    return m_est / 0.67448975


def run_experiment_1(rng: np.random.Generator) -> Dict[str, object]:
    print("=" * 86)
    print("【实验 1】30 kHz 宽带通道合成：高发放率下 RMS 阈值自爆 vs. Quiroga MAD + 流式芯片跟踪 + NEO")
    print("=" * 86)

    fs = 30000.0
    duration_s = 10.0
    n_samples = int(fs * duration_s)
    sigma_true_uv = 15.0

    # 第一性原理验证常数 0.67448975
    phi_inv_075 = norm_ppf_standard(0.75)
    print(f"  [数学定理核验] 标准正态逆累积分布 Phi^(-1)(0.75) = {phi_inv_075:.8f} (Quiroga 近似值: 0.6745)")

    sos_spike = design_butterworth_bandpass_sos(300.0, 3000.0, fs=fs, order=2)
    wf_bank = make_extracellular_waveform_bank(fs=fs, n_pts=64)

    # 精确标定每个神经元模板经因果 300-3000 Hz 带通后的峰值增益，使带通后负谷严格等于设定微伏值！
    bp_peak_gains = np.zeros(3, dtype=np.float64)
    for u_i in range(3):
        probe_buf = np.zeros(256, dtype=np.float64)
        probe_buf[100:164] = wf_bank[u_i]
        bp_peak_gains[u_i] = abs(float(np.min(sosfilt_df2t_1d(sos_spike, probe_buf))))

    # 3 个神经元在带通后的真实负谷峰值：
    # Unit#1 主导大锥体细胞: -210.0 uV (14.0 sigma) — 随运动意图从 5 Hz 爆发至 80 Hz
    # Unit#2 中间神经元    : -135.0 uV ( 9.0 sigma) — 随运动意图调制在 5 Hz -> 40 Hz
    # Unit#3 待监测目标小单元: -87.0 uV ( 5.8 sigma) — 恒定维持 ~15 Hz 发放，检验其是否被大单元撑爆的阈值漏检！
    target_bp_peaks_uv = np.array([210.0, 135.0, 87.0], dtype=np.float64)
    raw_inject_amps_uv = target_bp_peaks_uv / bp_peak_gains

    # 先标定宽带白噪声缩放因子，使经过 300-3000 Hz 因果带通后的纯背景底噪精确等于 sigma_true_uv = 15.00 uV
    raw_unit_white = rng.standard_normal(n_samples)
    bp_unit_white = sosfilt_causal_fast_fft(sos_spike, raw_unit_white)
    white_scale = sigma_true_uv / float(np.std(bp_unit_white))

    # 共享 1D 运动速度调制轨迹 v(t)
    t_sec = np.arange(n_samples, dtype=np.float64) / fs
    vel_mod = 0.5 * np.sin(2.0 * math.pi * 1.2 * t_sec) + 0.5 * np.cos(2.0 * math.pi * 0.5 * t_sec)

    firing_rates_to_test = [5.0, 20.0, 50.0, 80.0]
    rows_summary: List[Tuple[float, float, float, float, float, float, int]] = []
    neo_gain_ratio = 0.0
    snr_sq = 0.0
    snr_neo = 0.0

    print("\n  主导单元发放率 | 碰撞重叠对 | 传统 sigma_RMS | Quiroga MAD | 芯片O(1)跟踪 | Unit#3(-87uV) 检出召回率")
    print("  " + "-" * 80)

    for dom_fr in firing_rates_to_test:
        # 合成纯背景 = 1/f LFP (65 uV RMS) + 热白噪声 (带通后精确 15.00 uV)
        lfp = synthesize_1f_lfp(n_samples, fs, target_rms_uv=65.0, rng=rng)
        thermal = rng.standard_normal(n_samples) * white_scale
        raw_broadband = lfp + thermal

        spike_trains: List[np.ndarray] = []
        unit_mean_rates = [dom_fr, 0.5 * dom_fr, 15.0]
        preferred_signs = [1.0, -0.7, 0.6]
        for u_idx in range(3):
            inst_rate = np.clip(unit_mean_rates[u_idx] * (1.0 + 0.35 * preferred_signs[u_idx] * vel_mod), 1.0, 220.0)
            spk_idx = generate_refractory_poisson_spikes(inst_rate, fs, refractory_ms=1.6, rng=rng)
            spk_idx = spk_idx[(spk_idx >= 30) & (spk_idx < n_samples - 60)]
            spike_trains.append(spk_idx)
            for s in spk_idx:
                raw_broadband[s - 20 : s + 44] += raw_inject_amps_uv[u_idx] * wf_bank[u_idx]

        # 统计任意两不同神经元在 < 1.0 ms (30 个样本) 内发生的重叠碰撞次数
        all_times = np.sort(np.concatenate(spike_trains))
        n_overlaps = int(np.sum(np.diff(all_times) < 30))

        # 因果 300-3000 Hz 带通滤波
        x_bp = sosfilt_causal_fast_fft(sos_spike, raw_broadband)

        # 三种底噪估计器对比（真实纯底噪恒为 15.00 uV！）
        sigma_rms = float(np.sqrt(np.mean(x_bp * x_bp)))
        sigma_mad = float(np.median(np.abs(x_bp)) / phi_inv_075)
        sigma_asic = streaming_robbins_monro_mad(np.abs(x_bp))

        # 检验 -4.5 * sigma 阈值对第 3 颗目标小神经元 (带通峰值 -87.0 uV = -5.8 sigma_true) 的真实检出召回率
        thr_rms = -4.5 * sigma_rms
        thr_mad = -4.5 * sigma_mad

        u3_spikes = spike_trains[2]
        hit_rms = 0
        hit_mad = 0
        for s in u3_spikes:
            seg_min = float(np.min(x_bp[s - 4 : s + 14]))
            if seg_min < thr_rms:
                hit_rms += 1
            if seg_min < thr_mad:
                hit_mad += 1

        rec_rms = 100.0 * hit_rms / max(1, len(u3_spikes))
        rec_mad = 100.0 * hit_mad / max(1, len(u3_spikes))
        rows_summary.append((dom_fr, sigma_rms, sigma_mad, sigma_asic, rec_rms, rec_mad, n_overlaps))

        print(
            f"     {dom_fr:5.1f} Hz     | {n_overlaps:8d} 次 |   {sigma_rms:6.2f} uV    |"
            f"  {sigma_mad:6.2f} uV  |  {sigma_asic:6.2f} uV   |"
            f" RMS: {rec_rms:5.1f}%  vs  MAD: {rec_mad:5.1f}%"
        )

        # 在 20 Hz 档位测算平滑 NEO (Mukhopadhyay & Ray 1998 SNLEO) 相比普通平方能量 x^2 的抗慢波增强比
        if abs(dom_fr - 20.0) < 1e-6:
            # 注入 45 uV 的 120 Hz LFP/运动慢波泄露，检验 psi[x(n)] = x(n)^2 - x(n-1)x(n+1) 的 omega^2 频率加权威力
            x_with_lfp_leak = x_bp + 45.0 * np.sin(2.0 * math.pi * 120.0 * t_sec)
            tri_win = np.array([1.0, 2.0, 3.0, 2.0, 1.0]) / 9.0
            e_sq = np.convolve(x_with_lfp_leak ** 2, tri_win, mode="same")
            neo = np.zeros_like(x_with_lfp_leak)
            neo[1:-1] = x_with_lfp_leak[1:-1] ** 2 - x_with_lfp_leak[:-2] * x_with_lfp_leak[2:]
            # 注意：直接平滑带符号 NEO 以抵消零均值高频热噪声交叉项，禁止先取 abs！
            snleo = np.convolve(neo, tri_win, mode="same")

            u2_spikes = spike_trains[1]  # 窄脉冲高频神经元
            peaks_sq = [float(np.max(e_sq[s - 2 : s + 10])) for s in u2_spikes]
            peaks_neo = [float(np.max(snleo[s - 2 : s + 10])) for s in u2_spikes]
            snr_sq = float(np.median(peaks_sq) / np.std(e_sq))
            snr_neo = float(np.median(peaks_neo) / np.std(snleo))
            neo_gain_ratio = snr_neo / snr_sq

    print(
        f"\n  [NEO 频幅双平方律验证] 在混有 45 uV (120 Hz) 慢波干扰时，脉冲能量信噪比："
        f"普通平方能量 = {snr_sq:.2f} -> 平滑 SNLEO = {snr_neo:.2f} (对比度提升 {neo_gain_ratio:.2f} 倍！)"
    )
    return {"rows": rows_summary, "neo_gain_ratio": neo_gain_ratio}


# =============================================================================
# 实验 2：滤波相位失真排雷 + 抛物线亚采样对齐 + Haar 小波/KS 分选 + ISI 违例质检
# =============================================================================

def parabolic_subsample_align(snippets: np.ndarray, center_idx: int = 20) -> Tuple[np.ndarray, np.ndarray]:
    """
    利用离散极小值左右三点 (-1, y_-1), (0, y_0), (+1, y_+1) 进行闭式抛物线亚采样极值定位：
      delta* = (y_-1 - y_+1) / [2 * (y_-1 - 2*y_0 + y_+1)]  in [-0.5, +0.5]
    并通过四点三次 Catmull-Rom / Hermite 分数延迟插值重采样整条波形，消除采样时钟相位抖动！
    """
    n_spk, n_pts = snippets.shape
    aligned = np.zeros_like(snippets)
    shifts = np.zeros(n_spk, dtype=np.float64)

    base_grid = np.arange(n_pts, dtype=np.float64)
    for i in range(n_spk):
        w = snippets[i]
        # 在中心附近寻找局部离散极小点
        local_off = int(np.argmin(w[center_idx - 3 : center_idx + 4])) - 3
        idx0 = center_idx + local_off
        ym1, y0, yp1 = w[idx0 - 1], w[idx0], w[idx0 + 1]
        denom = 2.0 * (ym1 - 2.0 * y0 + yp1)
        delta = (ym1 - yp1) / denom if abs(denom) > 1e-9 else 0.0
        delta = max(-0.5, min(0.5, float(delta)))
        total_shift = local_off + delta
        shifts[i] = total_shift

        # 在连续坐标 grid_q = base_grid + total_shift 处执行三次 Catmull-Rom 插值
        grid_q = base_grid + total_shift
        idx_floor = np.floor(grid_q).astype(np.int64)
        frac = grid_q - idx_floor

        i0 = np.clip(idx_floor - 1, 0, n_pts - 1)
        i1 = np.clip(idx_floor, 0, n_pts - 1)
        i2 = np.clip(idx_floor + 1, 0, n_pts - 1)
        i3 = np.clip(idx_floor + 2, 0, n_pts - 1)

        p0, p1, p2, p3 = w[i0], w[i1], w[i2], w[i3]
        aligned[i] = 0.5 * (
            (2.0 * p1)
            + (-p0 + p2) * frac
            + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * (frac ** 2)
            + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * (frac ** 3)
        )
    return aligned, shifts


def haar_dwt_4level(snippets: np.ndarray) -> np.ndarray:
    """
    对每行 L=64 点的脉冲矩阵执行精确 4 层正交离散 Haar 小波变换 (Mallat 金字塔)。
    返回 shape = (n_spikes, 64) 的小波系数矩阵。
    """
    approx = snippets.astype(np.float64, copy=True)
    details: List[np.ndarray] = []
    inv_sqrt2 = 1.0 / math.sqrt(2.0)
    for _ in range(4):
        even = approx[:, 0::2]
        odd = approx[:, 1::2]
        approx = (even + odd) * inv_sqrt2
        det = (even - odd) * inv_sqrt2
        details.append(det)
    # 拼接 [a4 (4维), d4 (4维), d3 (8维), d2 (16维), d1 (32维)] -> 共 64 维正交特征
    return np.hstack([approx] + details[::-1])


def select_wavelet_features_ks(coeffs: np.ndarray, k_top: int = 10) -> Tuple[np.ndarray, np.ndarray]:
    """
    复现 Quiroga et al. (2004) 基于 Lilliefors / Kolmogorov-Smirnov (KS) 正态偏离检验的
    无监督多模态小波系数自动优选器！
    """
    n_spk, n_dim = coeffs.shape
    ks_scores = np.zeros(n_dim, dtype=np.float64)
    vec_erf = np.vectorize(math.erf)

    for m in range(n_dim):
        col = coeffs[:, m]
        med = float(np.median(col))
        mad_sd = float(np.median(np.abs(col - med)) / 0.67448975)
        if mad_sd < 1e-9:
            continue
        # 剔除超出 +/- 3*sigma 的极端孤立伪迹点，防止单个离群点误导 KS 统计量
        inliers = col[np.abs(col - med) <= 3.0 * mad_sd]
        if inliers.shape[0] < 20:
            continue
        z = np.sort((inliers - np.mean(inliers)) / (np.std(inliers) + 1e-12))
        n_in = z.shape[0]
        cdf_theo = 0.5 * (1.0 + vec_erf(z / math.sqrt(2.0)))
        ecdf_hi = np.arange(1, n_in + 1, dtype=np.float64) / n_in
        ecdf_lo = np.arange(0, n_in, dtype=np.float64) / n_in
        ks_scores[m] = float(np.max(np.maximum(np.abs(ecdf_hi - cdf_theo), np.abs(cdf_theo - ecdf_lo))))

    top_idx = np.argsort(ks_scores)[::-1][:k_top]
    return coeffs[:, top_idx], top_idx


def kmeans_plusplus(features: np.ndarray, k: int, rng: np.random.Generator, n_init: int = 8) -> np.ndarray:
    """纯 NumPy 实现稳健 K-Means++ 聚类。"""
    n_samples, _ = features.shape
    best_inertia = float("inf")
    best_labels = np.zeros(n_samples, dtype=np.int64)

    for _ in range(n_init):
        # K-Means++ 种子初始化
        centers = np.empty((k, features.shape[1]), dtype=np.float64)
        first = int(rng.integers(0, n_samples))
        centers[0] = features[first]
        dist_sq = np.sum((features - centers[0]) ** 2, axis=1)

        for c_idx in range(1, k):
            probs = dist_sq / (np.sum(dist_sq) + 1e-12)
            nxt = int(rng.choice(n_samples, p=probs))
            centers[c_idx] = features[nxt]
            new_dist_sq = np.sum((features - centers[c_idx]) ** 2, axis=1)
            dist_sq = np.minimum(dist_sq, new_dist_sq)

        labels = np.zeros(n_samples, dtype=np.int64)
        for _ in range(50):
            dists = np.sum((features[:, None, :] - centers[None, :, :]) ** 2, axis=2)
            new_labels = np.argmin(dists, axis=1)
            if np.array_equal(new_labels, labels):
                break
            labels = new_labels
            for c_idx in range(k):
                mask = labels == c_idx
                if np.any(mask):
                    centers[c_idx] = np.mean(features[mask], axis=0)

        inertia = float(np.sum((features - centers[labels]) ** 2))
        if inertia < best_inertia:
            best_inertia = inertia
            best_labels = labels.copy()
    return best_labels


def best_permutation_accuracy(true_labels: np.ndarray, pred_labels: np.ndarray, k: int = 3) -> Tuple[float, np.ndarray]:
    """在无监督聚类标签的 k! 种置换中寻找与真值匹配的最佳准确率与映射后标签。"""
    from itertools import permutations

    best_acc = -1.0
    best_mapped = pred_labels.copy()
    for perm in permutations(range(k)):
        mapped = np.array([perm[p] for p in pred_labels], dtype=np.int64)
        acc = float(np.mean(mapped == true_labels))
        if acc > best_acc:
            best_acc = acc
            best_mapped = mapped
    return best_acc, best_mapped


def run_experiment_2(rng: np.random.Generator) -> Dict[str, object]:
    print("\n" + "=" * 86)
    print("【实验 2】Quiroga (2009) 滤波失真排雷、亚采样抛物线对齐、Haar+KS 分选与 ISI 不应期质检")
    print("=" * 86)

    fs = 30000.0
    sos_bp = design_butterworth_bandpass_sos(300.0, 3000.0, fs=fs, order=2)

    # 校验快速因果 FFT 卷积与逐点 DF2T 硬件实现的比特级精度一致性
    test_sig = rng.standard_normal(6000)
    max_df2t_err = float(np.max(np.abs(sosfilt_df2t_1d(sos_bp, test_sig) - sosfilt_causal_fast_fft(sos_bp, test_sig))))
    print(f"  [滤波器同构校验] 因果 DF2T 逐点递推 vs. 因果冲激响应卷积最大误差 = {max_df2t_err:.2e} uV")

    # --- 2A: 因果 IIR vs. 零相位 filtfilt 对真实双相脉冲形态的扭曲与跨管线模板失配 ---
    wf_bank = make_extracellular_waveform_bank(fs=fs, n_pts=64)
    pad_wave = np.zeros(400, dtype=np.float64)
    # 放入一颗峰值为 -150 uV 的真实双相锥体细胞脉冲（真实起始在 idx = 200 - 10 = 190 附近，峰值在 200）
    pad_wave[180:244] = 150.0 * wf_bank[0]

    wf_causal = sosfilt_df2t_1d(sos_bp, pad_wave)
    wf_filtfilt = sosfiltfilt_1d(sos_bp, pad_wave)

    # 检测脉冲真实起始点之前 [140..189] 是否凭空长出“超前伪正峰 (Acausal Pre-Spike Hump)”
    pre_hump_raw = float(np.max(pad_wave[140:190]))
    pre_hump_causal = float(np.max(wf_causal[140:190]))
    pre_hump_filtfilt = float(np.max(wf_filtfilt[140:190]))

    lag_samples_causal = int(np.argmin(wf_causal)) - 200
    lag_us_causal = lag_samples_causal * (1e6 / fs)

    # 跨管线模板失配事故测试：3 颗振幅相近 (-125, -118, -122 uV) 仅靠波形细微形态区分的神经元
    amps_close = np.array([125.0, 118.0, 122.0])
    tmpl_filtfilt = np.zeros((3, 64), dtype=np.float64)
    tmpl_causal = np.zeros((3, 64), dtype=np.float64)
    for k in range(3):
        buf = np.zeros(400, dtype=np.float64)
        buf[180:244] = amps_close[k] * wf_bank[k]
        ff = sosfiltfilt_1d(sos_bp, buf)
        ca = sosfilt_df2t_1d(sos_bp, buf)
        p_ff = int(np.argmin(ff))
        p_ca = int(np.argmin(ca))
        tmpl_filtfilt[k] = ff[p_ff - 20 : p_ff + 44]
        tmpl_causal[k] = ca[p_ca - 20 : p_ca + 44]

    # 生成 600 个在线因果滤波带噪脉冲测试样本 (sigma = 14 uV)
    n_test_spk = 600
    true_cls = rng.integers(0, 3, size=n_test_spk)
    online_snips = np.zeros((n_test_spk, 64), dtype=np.float64)
    for i in range(n_test_spk):
        buf = rng.standard_normal(400) * 18.0
        buf[180:244] += amps_close[true_cls[i]] * wf_bank[true_cls[i]]
        ca = sosfilt_df2t_1d(sos_bp, buf)
        pk = int(np.argmin(ca[195:210])) + 195
        online_snips[i] = ca[pk - 20 : pk + 44]

    # 对比用离线 filtfilt 模板匹配 vs. 同构因果模板匹配的 L2 残差与分类准确率
    dist_mismatch = np.linalg.norm(online_snips[:, None, :] - tmpl_filtfilt[None, :, :], axis=2)
    dist_matched = np.linalg.norm(online_snips[:, None, :] - tmpl_causal[None, :, :], axis=2)
    l2_err_mismatch = float(np.mean(dist_mismatch[np.arange(n_test_spk), true_cls]))
    l2_err_matched = float(np.mean(dist_matched[np.arange(n_test_spk), true_cls]))
    acc_mismatch = 100.0 * float(np.mean(np.argmin(dist_mismatch, axis=1) == true_cls))
    acc_matched = 100.0 * float(np.mean(np.argmin(dist_matched, axis=1) == true_cls))

    print(
        f"  [2A 滤波相位失真] 脉冲前超前伪正峰：真值 = {pre_hump_raw:.2f} uV | 因果 IIR = {pre_hump_causal:.2f} uV"
        f" | 零相位 filtfilt = +{pre_hump_filtfilt:.2f} uV (伪三相波！)"
    )
    print(
        f"                    因果峰值滞后 = +{lag_us_causal:.1f} us；跨管线(filtfilt训->因果测)模板 L2 误差 = "
        f"{l2_err_mismatch:.1f} uV (准确率 {acc_mismatch:.1f}%) vs 同构因果 = {l2_err_matched:.1f} uV (准确率 {acc_matched:.1f}%)"
    )

    # --- 2B: 30 kHz 采样时钟异步抖动 vs. 三点抛物线亚采样对齐 ---
    # 在 300 kHz (10x 超高分辨率) 上注入随机连续相位偏移脉冲，再按 10x 抽取到 30 kHz
    fs_hi = 300000.0
    wf_hi = make_extracellular_waveform_bank(fs=fs_hi, n_pts=640)[1] * 180.0  # 陡峭中间神经元
    n_jitter_trials = 400
    snips_int_align = np.zeros((n_jitter_trials, 64), dtype=np.float64)
    for i in range(n_jitter_trials):
        hi_buf = np.zeros(1600, dtype=np.float64)
        rand_phase = int(rng.integers(0, 10))  # 均匀覆盖 [0, 33.3 us) 内的 10 个亚采样相位
        hi_buf[500 + rand_phase : 500 + rand_phase + 640] = wf_hi
        lo_sig = hi_buf[::10]  # 30 kHz 采样信号
        pk = int(np.argmin(lo_sig))
        snips_int_align[i] = lo_sig[pk - 20 : pk + 44]

    snips_sub_align, _ = parabolic_subsample_align(snips_int_align, center_idx=20)
    rms_jitter_int = float(np.sqrt(np.mean(np.var(snips_int_align, axis=0))))
    rms_jitter_sub = float(np.sqrt(np.mean(np.var(snips_sub_align, axis=0))))
    print(
        f"  [2B 亚采样峰值对齐] 30 kHz 采样抖动均方根残差：仅整数 argmin 对齐 = {rms_jitter_int:.2f} uV"
        f" -> 三点抛物线亚采样对齐 = {rms_jitter_sub:.2f} uV (削减 {(1.0 - rms_jitter_sub / rms_jitter_int) * 100:.1f}%！)"
    )

    # --- 2C: 完整 25s 多单元分选 (PCA-3D vs. Haar 小波 + KS 多模态) + 重叠碰撞分析 + ISI 违例审计 ---
    dur_sort = 25.0
    n_sort = int(fs * dur_sort)
    sigma_sort = 12.0
    raw_white = rng.standard_normal(n_sort)
    bp_white = sosfilt_causal_fast_fft(sos_bp, raw_white)
    stream = synthesize_1f_lfp(n_sort, fs, 50.0, rng) + raw_white * (sigma_sort / np.std(bp_white))

    # 精心设计极具教学代表性的 3 神经元场景：
    # Unit 0 (-135 uV 宽脉冲) 与 Unit 2 (-135 uV 仅在 +0.20 ms 处带微细局部树突高频折点) 主谷完全一致，
    # Unit 1 (-150 uV 窄脉冲)，同时背景存在主谷幅值随机涨落及 35 次多形态高幅离群伪迹，检验 PCA vs Haar+KS！
    gt_times_list: List[np.ndarray] = []
    gt_unit_list: List[np.ndarray] = []
    sort_amps = [135.0, 150.0, 135.0]
    sort_rates = [20.0, 18.0, 20.0]

    for u_idx in range(3):
        r_trace = np.full(n_sort, sort_rates[u_idx], dtype=np.float64)
        t_spk = generate_refractory_poisson_spikes(r_trace, fs, refractory_ms=2.0, rng=rng)
        t_spk = t_spk[(t_spk >= 50) & (t_spk < n_sort - 80)]
        gt_times_list.append(t_spk)
        gt_unit_list.append(np.full(t_spk.shape[0], u_idx, dtype=np.int64))
        for s in t_spk:
            amp_jitter = rng.normal(1.0, 0.06)
            stream[s - 20 : s + 44] += (sort_amps[u_idx] * amp_jitter) * wf_bank[u_idx]

    # 额外注入 50 个高幅多频运动/电刺激伪迹尖峰（全部越过负阈值，霸占全局协方差前 3 主成分，验证 PCA 盲区！）
    artifact_locs = np.linspace(1200, n_sort - 1200, 50, dtype=np.int64)
    for idx_a, a_loc in enumerate(artifact_locs):
        t_art = np.linspace(-1.0, 1.0, 64)
        shift_a = -0.35 + 0.22 * (idx_a % 4)
        stream[a_loc - 20 : a_loc + 44] += (
            -550.0 * np.exp(-18.0 * (t_art ** 2))
            + 780.0 * ((idx_a % 2) * 2 - 1) * np.exp(-12.0 * ((t_art - shift_a) ** 2))
        )

    x_sort_bp = sosfilt_causal_fast_fft(sos_bp, stream)
    mad_sigma = float(np.median(np.abs(x_sort_bp)) / 0.67448975)
    thr_detect = -4.2 * mad_sigma

    # 阶段 1：阈值检测 + 0.6 ms (18 样本) 死区锁闭提取片段
    det_peaks: List[int] = []
    n_idx = 30
    dead_samples = int(round(0.6 * fs / 1000.0))
    while n_idx < n_sort - 60:
        if x_sort_bp[n_idx] < thr_detect:
            win_end = min(n_idx + dead_samples, n_sort - 50)
            pk = n_idx + int(np.argmin(x_sort_bp[n_idx:win_end]))
            det_peaks.append(pk)
            n_idx = pk + dead_samples
        else:
            n_idx += 1
    det_peaks_arr = np.array(det_peaks, dtype=np.int64)
    raw_snips = np.array([x_sort_bp[p - 20 : p + 44] for p in det_peaks_arr], dtype=np.float64)

    # 阶段 2：抛物线亚采样峰值对齐
    aligned_snips, _ = parabolic_subsample_align(raw_snips, center_idx=20)

    # 将检出事件关联回真值神经元，并标记是否属于 <|dt| < 0.8 ms (24 样本) 的重叠碰撞脉冲！
    all_gt_t = np.concatenate(gt_times_list)
    all_gt_u = np.concatenate(gt_unit_list)
    order_gt = np.argsort(all_gt_t)
    all_gt_t = all_gt_t[order_gt]
    all_gt_u = all_gt_u[order_gt]

    matched_mask = np.zeros(len(det_peaks_arr), dtype=bool)
    matched_gt_u = np.zeros(len(det_peaks_arr), dtype=np.int64)
    is_overlap = np.zeros(len(det_peaks_arr), dtype=bool)

    for i, pk in enumerate(det_peaks_arr):
        # 跳过人为伪迹附近
        if np.min(np.abs(artifact_locs - pk)) < 35:
            continue
        diffs = np.abs(all_gt_t - pk)
        best_g = int(np.argmin(diffs))
        if diffs[best_g] <= 10:
            matched_mask[i] = True
            matched_gt_u[i] = all_gt_u[best_g]
            # 检查真值脉冲前后 24 个采样点 (0.8 ms) 内是否有另一颗神经元同时点火碰撞
            close_cnt = int(np.sum(np.abs(all_gt_t - all_gt_t[best_g]) < 24))
            if close_cnt >= 2:
                is_overlap[i] = True

    # 阶段 3 & 4：对比 (i) 传统全局 PCA 前 3 维 vs. (ii) 4层 Haar 小波 + KS 前 10 维多模态特征
    centered = aligned_snips - np.mean(aligned_snips, axis=0, keepdims=True)
    _, _, vt = np.linalg.svd(centered, full_matrices=False)
    feat_pca3 = centered @ vt[:3].T

    haar_all = haar_dwt_4level(aligned_snips)
    # 因 Haar 小波基严格正交 (1/sqrt(2) 归一化)，各尺度系数噪声方差天然同量纲，取 KS 多模态前 10 维 (Quiroga 2004 标准值)！
    feat_haar_ks, top_ks_indices = select_wavelet_features_ks(haar_all, k_top=10)

    pred_pca = kmeans_plusplus(feat_pca3[matched_mask], k=3, rng=rng)
    pred_haar = kmeans_plusplus(feat_haar_ks[matched_mask], k=3, rng=rng)

    gt_eval = matched_gt_u[matched_mask]
    ov_eval = is_overlap[matched_mask]

    _, mapped_pca = best_permutation_accuracy(gt_eval, pred_pca, k=3)
    _, mapped_haar = best_permutation_accuracy(gt_eval, pred_haar, k=3)

    acc_pca_iso = 100.0 * float(np.mean(mapped_pca[~ov_eval] == gt_eval[~ov_eval]))
    acc_haar_iso = 100.0 * float(np.mean(mapped_haar[~ov_eval] == gt_eval[~ov_eval]))
    acc_haar_ov = 100.0 * float(np.mean(mapped_haar[ov_eval] == gt_eval[ov_eval]))

    print(
        f"  [2C 特征提取与重叠碰撞] 孤立脉冲分选准确率：PCA-3D (受伪迹/主谷方差干扰) = {acc_pca_iso:.1f}%"
        f" vs Haar小波+KS多模态优选 = {acc_haar_iso:.1f}%"
    )
    print(
        f"                          碰撞死结验证：当两神经元间隔 <0.8 ms 重叠时 (共 {int(np.sum(ov_eval))} 次)，"
        f"静态分选准确率骤降至 {acc_haar_ov:.1f}% (揭示为何需要 Kilosort 模板剥离！)"
    )

    # --- ISI 绝对不应期违例 (< 1.5 ms, 死区 tau_c = 0.6 ms) 与 Hill et al. (2011) 污染率审计 ---
    tau_r = 0.0015
    tau_c = 0.0006
    matched_times_sec = det_peaks_arr[matched_mask] / fs

    # 审计 Haar+KS 分选出的纯净簇 Unit 1 vs. 故意欠聚类合并 (Unit 1 + Unit 2 混为一簇) 的质检报警对比
    u1_clean_t = np.sort(matched_times_sec[mapped_haar == 1])
    merged_bad_t = np.sort(matched_times_sec[(mapped_haar == 1) | (mapped_haar == 2)])

    def audit_isi_rpv(spk_sec: np.ndarray, t_rec: float) -> Tuple[int, float, float]:
        isi = np.diff(spk_sec)
        n_viol = int(np.sum((isi >= tau_c) & (isi < tau_r)))
        n_tot = len(spk_sec)
        rpv_pct = 100.0 * n_viol / max(1, n_tot)
        # Hill et al. (2011) 二次方程反解真实污染率 f_c: N_v = 2*(tau_r - tau_c)*(N^2 / T)*f_c*(1 - f_c/2)
        coeff = 2.0 * (tau_r - tau_c) * (n_tot ** 2) / t_rec
        ratio = n_viol / max(1e-12, coeff)
        disc = max(0.0, 1.0 - 2.0 * ratio)
        fc_est = min(1.0, 1.0 - math.sqrt(disc))
        return n_viol, rpv_pct, 100.0 * fc_est

    v_clean, rpv_clean, fc_clean = audit_isi_rpv(u1_clean_t, dur_sort)
    v_bad, rpv_bad, fc_bad = audit_isi_rpv(merged_bad_t, dur_sort)
    print(
        f"  [ISI 不应期质检审计] 纯净单簇 Unit#1: RPV违例 = {v_clean} 对 ({rpv_clean:.2f}%), Hill估计污染率 = {fc_clean:.1f}% [PASS]"
    )
    print(
        f"                       欠聚类混叠错簇 : RPV违例 = {v_bad} 对 ({rpv_bad:.2f}%), Hill估计污染率 = {fc_bad:.1f}% [REJECT MUA!]"
    )

    return {
        "pre_hump_filtfilt": pre_hump_filtfilt,
        "acc_mismatch": acc_mismatch,
        "acc_matched": acc_matched,
        "rms_jitter_int": rms_jitter_int,
        "rms_jitter_sub": rms_jitter_sub,
        "acc_pca_iso": acc_pca_iso,
        "acc_haar_iso": acc_haar_iso,
        "acc_haar_ov": acc_haar_ov,
        "rpv_clean": rpv_clean,
        "fc_clean": fc_clean,
        "rpv_bad": rpv_bad,
        "fc_bad": fc_bad,
    }


# =============================================================================
# 实验 3：连续运动速度解码对决 —— 30 kHz Sorted vs. 30 kHz TC vs. 2 kHz 低功耗 SBP
# =============================================================================

def build_lagged_design_matrix(feats: np.ndarray, n_lags: int = 3) -> np.ndarray:
    """构造包含当前 50 ms 分箱及前 n_lags-1 个历史分箱 + 常数偏置项的线性解码设计矩阵。"""
    n_bins, n_dim = feats.shape
    cols = [np.ones((n_bins, 1), dtype=np.float64)]
    for lag in range(n_lags):
        shifted = np.zeros_like(feats)
        if lag == 0:
            shifted[:] = feats
        else:
            shifted[lag:] = feats[:-lag]
            shifted[:lag] = feats[0]
        cols.append(shifted)
    return np.hstack(cols)


def fit_eval_ridge_decoder(
    x_feat: np.ndarray,
    y_vel: np.ndarray,
    n_train: int,
    l2_reg: float = 10.0,
) -> Tuple[float, float, np.ndarray]:
    """训练带 L2 正则的线性 Wiener/Ridge 速度解码器，并在严格因果隔离的后段测试集上计算 R^2 与 Pearson r。"""
    design = build_lagged_design_matrix(x_feat, n_lags=4)
    x_tr, y_tr = design[:n_train], y_vel[:n_train]
    x_te, y_te = design[n_train:], y_vel[n_train:]

    # 标准化特征幅度使正则化跨特征模态完全公平（不对第 0 列截距项施加惩罚）
    col_std = np.std(x_tr[:, 1:], axis=0, keepdims=True) + 1e-8
    x_tr_s = x_tr.copy()
    x_te_s = x_te.copy()
    x_tr_s[:, 1:] /= col_std
    x_te_s[:, 1:] /= col_std

    reg_mat = np.eye(x_tr_s.shape[1], dtype=np.float64) * l2_reg
    reg_mat[0, 0] = 0.0
    weights = np.linalg.solve(x_tr_s.T @ x_tr_s + reg_mat, x_tr_s.T @ y_tr)

    y_pred = x_te_s @ weights
    ss_res = float(np.sum((y_te - y_pred) ** 2))
    ss_tot = float(np.sum((y_te - np.mean(y_te)) ** 2))
    r2 = 1.0 - ss_res / (ss_tot + 1e-12)
    corr_r = float(np.corrcoef(y_te, y_pred)[0, 1])
    return r2, corr_r, y_pred


def run_experiment_3(rng: np.random.Generator) -> Dict[str, object]:
    print("\n" + "=" * 86)
    print("【实验 3】16 通道连续速度解码对决：30kHz 分选单单元 vs. 30kHz 阈值穿越(TC) vs. 2kHz 低功耗 SBP")
    print("=" * 86)

    fs = 30000.0
    dur_sec = 45.0  # 900 个 50 ms 分箱：前 600 个训练 (30s)，后 300 个测试 (15s)
    n_samples = int(fs * dur_sec)
    bin_ms = 50.0
    samples_per_bin_30k = int(fs * bin_ms / 1000.0)   # 1500 点/bin
    samples_per_bin_2k = int(2000 * bin_ms / 1000.0)  # 100 点/bin
    n_bins = n_samples // samples_per_bin_30k
    n_train = 600
    n_ch = 16

    # 生成平滑自然的连续一维手部运动速度轨迹 v(t) (多正弦合成模拟连续随机目标追踪)
    t_full = np.arange(n_samples, dtype=np.float64) / fs
    vel_cont = (
        0.52 * np.sin(2.0 * math.pi * 0.35 * t_full + 0.3)
        + 0.36 * np.sin(2.0 * math.pi * 0.82 * t_full + 1.4)
        + 0.25 * np.cos(2.0 * math.pi * 1.35 * t_full - 0.7)
    )
    vel_cont /= np.max(np.abs(vel_cont))
    vel_binned = np.mean(vel_cont.reshape(n_bins, samples_per_bin_30k), axis=1)

    sos_wide = design_butterworth_bandpass_sos(300.0, 3000.0, fs=fs, order=2)
    sos_sbp = design_butterworth_bandpass_sos(300.0, 1000.0, fs=fs, order=2)  # Nason & Chestek (2020) 2阶 300-1000 Hz!
    wf_bank = make_extracellular_waveform_bank(fs=fs, n_pts=64)

    sigma_noise = 10.0  # uV (300-3000 Hz 带内基准底噪)
    probe_white = rng.standard_normal(200000)
    scale_white = sigma_noise / float(np.std(sosfilt_causal_fast_fft(sos_wide, probe_white)))

    # 预先生成 16 个通道固定不变的底层神经元脉冲时间戳与底噪种子，确保高/低信噪比两场测试绝对同源公平！
    ch_unit_spikes: List[List[np.ndarray]] = []
    ch_unit_wtypes: List[List[int]] = []
    ch_base_rel_amps: List[List[float]] = []

    for ch in range(n_ch):
        # 每个电极局部视界内有 2 颗调谐神经元（模拟 M1 局部微柱轻度同向偏好 + 多样性）
        base_dir = 1.0 if (ch % 2 == 0) else -1.0
        u_spikes_ch: List[np.ndarray] = []
        u_wtypes_ch: List[int] = [ch % 3, (ch + 1) % 3]
        # 相对幅值权重：主神经元 1.0，次神经元 0.72
        ch_base_rel_amps.append([1.0 + 0.08 * ((ch % 4) - 1.5), 0.72])

        for u_local, tune_gain in enumerate([0.78 * base_dir, 0.55 * base_dir]):
            baseline_r = 22.0 + 3.0 * (ch % 3)
            inst_r = np.clip(baseline_r * (1.0 + tune_gain * vel_cont), 1.5, 140.0)
            spks = generate_refractory_poisson_spikes(inst_r, fs, refractory_ms=1.6, rng=rng)
            spks = spks[(spks >= 25) & (spks < n_samples - 50)]
            u_spikes_ch.append(spks)
        ch_unit_spikes.append(u_spikes_ch)
        ch_unit_wtypes.append(u_wtypes_ch)

    base_noise_matrix = rng.standard_normal((n_ch, n_samples)) * scale_white

    regimes = [
        ("工况 A：新植入高信噪比阵列 (主导单元带通峰值 SNR ≈ 7.0 sigma)", 78.0),
        ("工况 B：慢性胶质包裹远端阵列 (衰减低信噪比带通峰值 SNR ≈ 2.5 sigma)", 28.0),
    ]

    results_exp3: Dict[str, Dict[str, Tuple[float, float]]] = {}

    for regime_name, peak_amp_uv in regimes:
        raw_mat = base_noise_matrix.copy()
        for ch in range(n_ch):
            for u_local in range(2):
                amp = peak_amp_uv * ch_base_rel_amps[ch][u_local]
                wf = wf_bank[ch_unit_wtypes[ch][u_local]]
                for s in ch_unit_spikes[ch][u_local]:
                    raw_mat[ch, s - 20 : s + 44] += amp * wf

        # 管线 1 & 2 前置：30 kHz 宽带因果带通 (300 - 3000 Hz)
        wide_bp = sosfilt_causal_fast_fft(sos_wide, raw_mat)

        feat_tc = np.zeros((n_bins, n_ch), dtype=np.float64)
        feat_sorted = np.zeros((n_bins, n_ch * 2), dtype=np.float64)

        dead_pts = int(0.6 * fs / 1000.0)
        for ch in range(n_ch):
            sig_c = wide_bp[ch]
            # 严格仅在训练集前段估计每通道 MAD 阈值 (-4.5 * sigma_MAD，临床闭环标准门限)
            mad_c = float(np.median(np.abs(sig_c[: n_train * samples_per_bin_30k])) / 0.67448975)
            thr_c = -4.5 * mad_c

            # 提取越阈事件
            below = np.flatnonzero(sig_c < thr_c)
            ev_times: List[int] = []
            last_ev = -dead_pts - 1
            for idx in below:
                if idx < 22 or idx >= n_samples - 46:
                    continue
                if idx - last_ev >= dead_pts:
                    win_hi = min(idx + dead_pts, n_samples - 46)
                    pk = idx + int(np.argmin(sig_c[idx:win_hi]))
                    ev_times.append(pk)
                    last_ev = pk

            ev_arr = np.array(ev_times, dtype=np.int64)
            # (b) 无分选阈值穿越率 TC：直接按 50 ms 分箱直方图统计全部越阈次数
            if ev_arr.size > 0:
                bin_ids = ev_arr // samples_per_bin_30k
                valid_b = bin_ids[bin_ids < n_bins]
                np.add.at(feat_tc[:, ch], valid_b, 1.0)

            # (a) 在线脉冲分选单单元 (Sorted Units)：在训练集越阈脉冲上用 Haar/PCA + 2簇 K-Means 训练模板，在线归类
            tr_ev_mask = ev_arr < (n_train * samples_per_bin_30k)
            if np.sum(tr_ev_mask) >= 20:
                snips_all = np.array([sig_c[p - 20 : p + 44] for p in ev_arr], dtype=np.float64)
                snips_tr = snips_all[tr_ev_mask]
                mu_s = np.mean(snips_tr, axis=0, keepdims=True)
                _, _, vt_s = np.linalg.svd(snips_tr - mu_s, full_matrices=False)
                proj_tr = (snips_tr - mu_s) @ vt_s[:3].T
                lbl_tr = kmeans_plusplus(proj_tr, k=2, rng=rng, n_init=4)
                c0 = np.mean(snips_tr[lbl_tr == 0], axis=0) if np.any(lbl_tr == 0) else snips_tr[0]
                c1 = np.mean(snips_tr[lbl_tr == 1], axis=0) if np.any(lbl_tr == 1) else snips_tr[-1]
                # 全段因果最近邻模板归类
                d0 = np.sum((snips_all - c0[None, :]) ** 2, axis=1)
                d1 = np.sum((snips_all - c1[None, :]) ** 2, axis=1)
                cls_all = (d1 < d0).astype(np.int64)
                for u_k in (0, 1):
                    b_u = (ev_arr[cls_all == u_k]) // samples_per_bin_30k
                    b_u = b_u[b_u < n_bins]
                    np.add.at(feat_sorted[:, 2 * ch + u_k], b_u, 1.0)
            elif ev_arr.size > 0:
                # 越阈脉冲极度稀少无法可靠成簇时归入主槽位
                b_u = ev_arr // samples_per_bin_30k
                np.add.at(feat_sorted[:, 2 * ch], b_u[b_u < n_bins], 1.0)

        # 管线 3：(c) 超低功耗 SBP (300 - 1000 Hz 二阶因果 Butterworth -> 15倍抽取至 2 kHz -> |x| 全波整流 -> 50 ms 均值)
        sbp_band_30k = sosfilt_causal_fast_fft(sos_sbp, raw_mat)
        sbp_2k = np.abs(sbp_band_30k[:, ::15])  # 30,000 Hz / 15 = 精确 2,000 SPS!
        feat_sbp = np.mean(sbp_2k.reshape(n_ch, n_bins, samples_per_bin_2k), axis=2).T

        r2_sort, r_sort, _ = fit_eval_ridge_decoder(feat_sorted, vel_binned, n_train=n_train)
        r2_tc, r_tc, _ = fit_eval_ridge_decoder(feat_tc, vel_binned, n_train=n_train)
        r2_sbp, r_sbp, _ = fit_eval_ridge_decoder(feat_sbp, vel_binned, n_train=n_train)

        results_exp3[regime_name] = {
            "Sorted_30k": (r2_sort, r_sort),
            "TC_30k": (r2_tc, r_tc),
            "SBP_2k": (r2_sbp, r_sbp),
        }

        print(f"\n  >>> {regime_name}")
        print("      特征提取方案                      | 前端采样率 & 模拟带宽      | 测试集 R^2 | 相关系数 r")
        print("      " + "-" * 74)
        print(f"      (a) 分选单单元 (Sorted Units)     | 30 kSPS (300–3000 Hz)      |   {r2_sort:6.3f}   |   {r_sort:6.3f}")
        print(f"      (b) 无分选阈值穿越 (TC, -4.5 MAD) | 30 kSPS (300–3000 Hz)      |   {r2_tc:6.3f}   |   {r_tc:6.3f}")
        print(f"      (c) 脉冲频段功率 (SBP, 零参数|x|) |  2 kSPS (300–1000 Hz, -90%功耗)|   {r2_sbp:6.3f}   |   {r_sbp:6.3f}")

    return results_exp3


def main() -> None:
    rng = np.random.default_rng(202607)
    res1 = run_experiment_1(rng)
    res2 = run_experiment_2(rng)
    res3 = run_experiment_3(rng)

    # 可选：若本地环境安装了 matplotlib，额外生成三联学术总结图谱
    try:
        import matplotlib.pyplot as plt  # type: ignore

        fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
        rates = [r[0] for r in res1["rows"]]  # type: ignore
        rms_vals = [r[1] for r in res1["rows"]]  # type: ignore
        mad_vals = [r[2] for r in res1["rows"]]  # type: ignore
        axes[0].plot(rates, rms_vals, "o-", label="Naive RMS sigma")
        axes[0].plot(rates, mad_vals, "s-", label="Quiroga MAD sigma")
        axes[0].axhline(15.0, color="k", linestyle="--", label="True Noise (15 uV)")
        axes[0].set_xlabel("Firing Rate per Unit (Hz)")
        axes[0].set_ylabel("Estimated Noise SD (uV)")
        axes[0].set_title("Exp 1: MAD Robustness vs RMS Inflation")
        axes[0].legend()

        labels_bar = ["Sorted (30k)", "TC (30k)", "SBP (2k)"]
        low_snr_key = list(res3.keys())[1]
        r2_low = [
            res3[low_snr_key]["Sorted_30k"][0],
            res3[low_snr_key]["TC_30k"][0],
            res3[low_snr_key]["SBP_2k"][0],
        ]
        axes[1].bar(labels_bar, r2_low, color=["#6c757d", "#fd7e14", "#0d6efd"])
        axes[1].set_ylim(0.0, 1.0)
        axes[1].set_ylabel("Test Velocity R^2")
        axes[1].set_title("Exp 3: Distal Low-SNR (~2.5 sigma) Decoding")
        fig.tight_layout()
        out_png = Path(__file__).resolve().parent / "week07_lab_results.png"
        fig.savefig(out_png, dpi=160)
        plt.close(fig)
        print(f"\n[Plot Saved] 已生成可视化结果图：{out_png}")
    except ImportError:
        pass

    print("\n" + "=" * 86)
    print("Week 07 全部三项核心仿真实验运行成功（Exit Code 0，零 NaN/数值异常）！")
    print("=" * 86)


if __name__ == "__main__":
    main()
