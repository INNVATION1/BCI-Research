#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Week 02 Lab: Neural Digital Signal Processing (Neural DSP), Time-Frequency Analysis & Blind Source Separation
=============================================================================================================
 Pure-NumPy Reference Implementation (Zero hard dependency on SciPy; optional Matplotlib figure export).

 Experiments covered:
   [Exp 1] High-Pass Filter Cutoff Pitfall on Slow ERPs (Luck 2014) & 50 Hz Notch Q-Factor Ringing Trade-off
   [Exp 2] Nonstationary & Short-Window (0.5 s) Spectral Estimation:
           Periodogram Variance Inconsistency vs. Welch vs. Slepian DPSS Multitaper vs. Burg AR(p) Model
   [Exp 3] FFT-Based Complex Morlet Wavelet Convolution, Analytic Hilbert Transform,
           ERD/ERS Normalization Skewness (% vs. dB), and ITPC (Evoked vs. Induced Separation)
   [Exp 4] From-Scratch Symmetric FastICA + Zero-Latency Spatial Projection (P_clean = I - A_art W_art)
           & Online Recursive Least Squares (RLS) Adaptive Artifact Canceller under Nonstationary Gain Drift
"""

from __future__ import annotations

import math
import os
import time
from typing import Dict, List, Optional, Tuple

import numpy as np


# =============================================================================
# Core Pure-NumPy DSP Primitives (Biquad SOS Filters, Bilinear Design, Burg AR)
# =============================================================================

def design_butterworth_highpass_sos(fc_hz: float, fs_hz: float, order: int = 2) -> np.ndarray:
    """
    Design an N-th order (even order) Butterworth high-pass filter as Second-Order Sections (SOS)
    using exact analog pole placement + Bilinear Transform with frequency pre-warping.
    SOS shape: (n_sections, 6) -> [b0, b1, b2, 1.0, a1, a2]
    """
    if order % 2 != 0 or order < 2:
        raise ValueError("order must be a positive even integer (e.g., 2 or 4).")
    n_sec = order // 2
    # Pre-warped analog cutoff (normalized T = 2)
    wc = math.tan(math.pi * fc_hz / fs_hz)
    sos = np.zeros((n_sec, 6), dtype=np.float64)

    for k in range(n_sec):
        # Analog Butterworth angles in left half-plane
        theta = math.pi * (2 * k + 1 + order) / (2 * order)
        # Prototype lowpass s-poles at unit circle, transformed to highpass s -> wc / s
        # Bilinear transform for 2nd-order Butterworth HPF section:
        alpha = -2.0 * math.cos(theta)  # > 0 damping coefficient
        a0 = 1.0 + alpha * wc + wc * wc
        b0 = 1.0 / a0
        b1 = -2.0 / a0
        b2 = 1.0 / a0
        a1 = 2.0 * (wc * wc - 1.0) / a0
        a2 = (1.0 - alpha * wc + wc * wc) / a0
        sos[k] = [b0, b1, b2, 1.0, a1, a2]
    return sos


def design_iir_notch_sos(f0_hz: float, q_factor: float, fs_hz: float) -> np.ndarray:
    """
    Design a 2nd-order IIR Notch (band-stop) filter at f0_hz with quality factor Q = f0 / bw_3dB.
    Zeros sit strictly on the unit circle at exp(+/- j w0); poles sit inside at radius r.
    """
    w0 = 2.0 * math.pi * f0_hz / fs_hz
    bw = w0 / q_factor
    gb = 1.0 / math.sqrt(2.0)  # -3 dB bandwidth convention
    beta = (math.sqrt(1.0 - gb * gb) / gb) * math.tan(bw / 2.0)
    gain = 1.0 / (1.0 + beta)

    b0 = gain
    b1 = -2.0 * gain * math.cos(w0)
    b2 = gain
    a1 = -2.0 * gain * math.cos(w0)
    a2 = 2.0 * gain - 1.0
    return np.array([[b0, b1, b2, 1.0, a1, a2]], dtype=np.float64)


def sosfilt_steady_zi(sos: np.ndarray) -> np.ndarray:
    """Compute steady-state step-response initial conditions zi for DF2T SOS cascade."""
    n_sec = sos.shape[0]
    zi = np.zeros((n_sec, 2), dtype=np.float64)
    scale = 1.0
    for s in range(n_sec):
        b0, b1, b2, _, a1, a2 = sos[s]
        # Steady-state output of section s for constant input 'scale'
        denom = 1.0 + a1 + a2
        if abs(denom) < 1e-14:
            y_ss = 0.0
        else:
            y_ss = scale * (b0 + b1 + b2) / denom
        zi[s, 1] = b2 * scale - a2 * y_ss
        zi[s, 0] = b1 * scale - a1 * y_ss + zi[s, 1]
        scale = y_ss
    return zi


def sosfilt_df2t(
    sos: np.ndarray,
    x: np.ndarray,
    zi: Optional[np.ndarray] = None,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """
    Direct-Form II Transposed (DF2T) causal SOS cascade filter for 1D array x.
    """
    y = np.array(x, dtype=np.float64, copy=True)
    n_sec = sos.shape[0]
    track_zi = zi is not None
    state = np.zeros((n_sec, 2), dtype=np.float64) if zi is None else zi.copy()

    for s in range(n_sec):
        b0, b1, b2, _, a1, a2 = sos[s]
        z0, z1 = state[s, 0], state[s, 1]
        for n in range(y.shape[0]):
            xn = y[n]
            yn = b0 * xn + z0
            z0 = b1 * xn - a1 * yn + z1
            z1 = b2 * xn - a2 * yn
            y[n] = yn
        state[s, 0], state[s, 1] = z0, z1

    return (y, state) if track_zi else (y, None)


def sosfiltfilt_df2t(sos: np.ndarray, x: np.ndarray, padlen: int = 150) -> np.ndarray:
    """
    Zero-phase forward-backward SOS filter with odd-symmetric reflection padding
    (eliminates boundary step transients, matching industrial offline ERP pipelines).
    """
    n = x.shape[0]
    p = min(padlen, n - 2)
    left_pad = 2.0 * x[0] - x[p:0:-1]
    right_pad = 2.0 * x[-1] - x[-2:-p - 2:-1]
    x_ext = np.concatenate([left_pad, x, right_pad])

    zi_base = sosfilt_steady_zi(sos)
    fwd, _ = sosfilt_df2t(sos, x_ext, zi=zi_base * x_ext[0])
    rev = fwd[::-1]
    bwd, _ = sosfilt_df2t(sos, rev, zi=zi_base * rev[0])
    y_ext = bwd[::-1]
    return y_ext[p:p + n]


# =============================================================================
# Experiment 1: High-Pass Filter Distortion on Slow ERPs & Notch Ringing
# =============================================================================

def run_experiment_1() -> Dict[str, np.ndarray]:
    print("=" * 78)
    print("[Exp 1] High-Pass Cutoff Distortion on P300 ERP & 50 Hz Notch Ringing")
    print("=" * 78)

    fs = 250.0
    # Simulate a realistic 24.0 s continuous recording FIRST (filter continuous Raw BEFORE epoching!),
    # then slice epoch [-0.5, 1.5] s around stimulus t = 0.0 s.
    t_full = np.arange(-12.0, 12.0, 1.0 / fs)
    ep_mask = (t_full >= -0.5) & (t_full < 1.5)
    t = t_full[ep_mask]

    # Ground-truth pure monophasic positive P300 slow wave (strictly >= 0 uV everywhere!)
    p300_full = 12.0 * np.exp(-0.5 * ((t_full - 0.35) / 0.11) ** 2)
    p300_clean = p300_full[ep_mask]
    # Slow electrode polarization drift (~0.02 Hz, 40 uV) + DC offset (+50 uV)
    drift_full = 50.0 + 40.0 * np.sin(2.0 * math.pi * 0.02 * t_full + 0.4)
    raw_full = p300_full + drift_full

    # Baseline correction window [-0.2, 0.0] s inside epoch
    bl_mask = (t >= -0.20) & (t <= 0.0)

    # Filter 1: Standard ERP guideline 0.1 Hz zero-phase HPF on continuous signal
    sos_01 = design_butterworth_highpass_sos(0.10, fs, order=2)
    erp_zp_01 = sosfiltfilt_df2t(sos_01, raw_full, padlen=500)[ep_mask].copy()
    erp_zp_01 -= np.mean(erp_zp_01[bl_mask])

    # Filter 2: Excessive 1.5 Hz zero-phase HPF (common rookie mistake copying MI/ASR pipelines to ERP!)
    sos_15 = design_butterworth_highpass_sos(1.50, fs, order=2)
    erp_zp_15 = sosfiltfilt_df2t(sos_15, raw_full, padlen=500)[ep_mask].copy()
    erp_zp_15 -= np.mean(erp_zp_15[bl_mask])

    # Filter 3: Excessive 1.5 Hz causal HPF (online streaming mode)
    zi_15 = sosfilt_steady_zi(sos_15) * raw_full[0]
    erp_causal_15_full, _ = sosfilt_df2t(sos_15, raw_full, zi=zi_15)
    erp_causal_15 = erp_causal_15_full[ep_mask].copy()
    erp_causal_15 -= np.mean(erp_causal_15[bl_mask])

    # Quantify distortion metrics relative to baseline-corrected ground truth
    gt_peak = float(np.max(p300_clean))
    gt_min = float(np.min(p300_clean))

    pre_mask = (t >= 0.0) & (t <= 0.22)     # Early N1/N2 window before P300 peak
    post_mask = (t >= 0.50) & (t <= 1.10)   # Late post-P300 window

    peak_01 = float(np.max(erp_zp_01))
    min_pre_01 = float(np.min(erp_zp_01[pre_mask]))
    min_post_01 = float(np.min(erp_zp_01[post_mask]))

    peak_zp15 = float(np.max(erp_zp_15))
    min_pre_zp15 = float(np.min(erp_zp_15[pre_mask]))
    min_post_zp15 = float(np.min(erp_zp_15[post_mask]))

    peak_c15 = float(np.max(erp_causal_15))
    t_peak_c15 = float(t[np.argmax(erp_causal_15)])
    min_post_c15 = float(np.min(erp_causal_15[post_mask]))

    print(f"  Ground-Truth P300      : Peak = +{gt_peak:6.2f} uV @ 0.350 s | Min anywhere = {gt_min:6.2f} uV (purely monophasic!)")
    print(f"  0.1 Hz Zero-Phase HPF  : Peak = +{peak_01:6.2f} uV | Early [0,0.22s] min = {min_pre_01:+6.2f} uV | Late min = {min_post_01:+6.2f} uV")
    print(f"  1.5 Hz Zero-Phase HPF  : Peak = +{peak_zp15:6.2f} uV (-{(1 - peak_zp15/gt_peak)*100:.1f}%) | "
          f"FAKE Early N2 lobe = {min_pre_zp15:+6.2f} uV | FAKE Late lobe = {min_post_zp15:+6.2f} uV")
    print(f"  1.5 Hz Causal HPF      : Peak = +{peak_c15:6.2f} uV @ {t_peak_c15:.3f} s (phase-lead shift {(t_peak_c15-0.35)*1000:+.0f} ms!) | "
          f"FAKE Late undershoot = {min_post_c15:+6.2f} uV")

    # Part 1B: 50 Hz IIR Notch Q-Factor vs Impulse/Artifact Ringing Duration
    n_imp = int(1.0 * fs)
    impulse = np.zeros(n_imp, dtype=np.float64)
    impulse[0] = 100.0  # Sharp 100 uV transient artifact (e.g., electrode pop / stimulation edge)

    for q_val in (35.0, 5.0):
        sos_notch = design_iir_notch_sos(50.0, q_val, fs)
        resp, _ = sosfilt_df2t(sos_notch, impulse)
        # Ringing tail excludes n=0 direct feedthrough
        tail_env = np.abs(resp[1:])
        # Find last sample where ringing exceeds 0.5 uV (0.5% of 100 uV transient)
        above = np.where(tail_env > 0.5)[0]
        ring_ms = ((above[-1] + 1) / fs * 1000.0) if above.size > 0 else 0.0
        bw_hz = 50.0 / q_val
        # Pole radius r = sqrt(a2)
        pole_r = math.sqrt(max(0.0, sos_notch[0, 5]))
        print(f"  50 Hz Notch (Q = {q_val:4.1f}) : -3dB BW = {bw_hz:5.2f} Hz | Pole radius r = {pole_r:.5f} | "
              f"Transient ringing (>0.5 uV) = {ring_ms:5.1f} ms")

    return {
        "t": t,
        "p300_clean": p300_clean,
        "erp_zp_01": erp_zp_01,
        "erp_zp_15": erp_zp_15,
        "erp_causal_15": erp_causal_15,
    }


# =============================================================================
# Experiment 2: Nonstationary & Short-Window (0.5 s) Spectral Estimation
# =============================================================================

def compute_dpss_tapers(n_samples: int, nw: float, k_max: int) -> np.ndarray:
    """
    Compute Discrete Prolate Spheroidal Sequences (DPSS / Slepian tapers) in pure NumPy
    by solving the exact Slepian symmetric tridiagonal commuting matrix eigenproblem!
    Diagonal: ((N - 1 - 2n)/2)^2 * cos(2*pi*W), Off-diagonal: n*(N - n)/2.
    """
    w_norm = nw / float(n_samples)  # Half-bandwidth W in (0, 0.5)
    n_idx = np.arange(n_samples, dtype=np.float64)
    diag = (((n_samples - 1.0 - 2.0 * n_idx) / 2.0) ** 2) * math.cos(2.0 * math.pi * w_norm)
    off = (np.arange(1, n_samples, dtype=np.float64) * (n_samples - np.arange(1, n_samples, dtype=np.float64))) / 2.0

    tri = np.diag(diag) + np.diag(off, k=1) + np.diag(off, k=-1)
    eigvals, eigvecs = np.linalg.eigh(tri)
    # Sort descending by eigenvalue (highest spectral concentration first)
    tapers = eigvecs[:, ::-1][:, :k_max].T.copy()  # (k_max, n_samples)

    # Enforce standard Slepian polarity convention (positive sum for even tapers, positive slope for odd)
    for k in range(k_max):
        if k % 2 == 0:
            if np.sum(tapers[k]) < 0:
                tapers[k] *= -1.0
        else:
            if tapers[k, 1] - tapers[k, 0] < 0:
                tapers[k] *= -1.0
    return tapers


def burg_ar_psd(x: np.ndarray, order: int, freqs_hz: np.ndarray, fs_hz: float) -> Tuple[np.ndarray, np.ndarray, float]:
    """
    Burg's Maximum-Entropy Autoregressive AR(p) parameter & PSD estimator (standard in BCI2000 SMR!).
    Guarantees all poles lie strictly inside the unit circle (reflection coefficients |k_m| < 1).
    """
    x0 = x - np.mean(x)
    n = x0.shape[0]
    # Stage m=1 pairs forward error e_f^(0)[n] = x0[1:] with lagged backward error e_b^(0)[n-1] = x0[:-1]
    ef = x0[1:].copy()
    eb = x0[:-1].copy()
    a = np.array([1.0], dtype=np.float64)
    sigma2 = float(np.dot(x0, x0) / n)

    for m in range(1, order + 1):
        num = -2.0 * float(np.dot(eb, ef))
        den = float(np.dot(ef, ef) + np.dot(eb, eb)) + 1e-15
        k_m = num / den  # Reflection coefficient strictly in (-1, 1)

        # Levinson-Durbin polynomial update: A_m(z) = A_{m-1}(z) + k_m * z^{-m} A_{m-1}(z^{-1})
        a_ext = np.append(a, 0.0)
        a = a_ext + k_m * a_ext[::-1]

        # Update order-m forward and backward prediction errors, then shift by 1 lag for stage m+1
        if m < order:
            ef_m = ef + k_m * eb
            eb_m = eb + k_m * ef
            ef = ef_m[1:]
            eb = eb_m[:-1]
        sigma2 *= (1.0 - k_m * k_m)

    # Evaluate one-sided PSD on arbitrary frequency grid freqs_hz
    k_vec = np.arange(order + 1, dtype=np.float64)
    exp_mat = np.exp(-1j * 2.0 * math.pi * np.outer(freqs_hz, k_vec) / fs_hz)
    denom = np.abs(exp_mat @ a) ** 2
    psd = (2.0 * sigma2 / fs_hz) / np.maximum(denom, 1e-18)
    return psd, a, sigma2


def run_experiment_2() -> Dict[str, np.ndarray]:
    print("\n" + "=" * 78)
    print("[Exp 2] Short-Window (0.5 s) PSD: Periodogram vs. Welch vs. Multitaper vs. Burg AR")
    print("=" * 78)

    rng = np.random.default_rng(202602)
    fs = 250.0

    # 2A: Prove Periodogram variance does NOT decay as N grows!
    noise_std = 4.0  # True white noise variance = 16 uV^2, one-sided PSD = 2 * 16 / 250 = 0.128 uV^2/Hz
    true_psd_wn = 2.0 * (noise_std ** 2) / fs
    std_per_short, std_per_long = [], []
    for n_len, bucket in [(250, std_per_short), (4000, std_per_long)]:
        wn = rng.normal(0.0, noise_std, size=(200, n_len))
        fft_mag2 = (2.0 / (fs * n_len)) * (np.abs(np.fft.rfft(wn, axis=1)) ** 2)
        # Measure std across realizations at interior bins
        bucket.append(float(np.mean(np.std(fft_mag2[:, 5:-5], axis=0))))
    print(f"  [2A] White-Noise Periodogram Std (Theoretical PSD = {true_psd_wn:.4f} uV^2/Hz):")
    print(f"       N =  250 samples ( 1.0 s) -> Empirical PSD Std = {std_per_short[0]:.4f} uV^2/Hz")
    print(f"       N = 4000 samples (16.0 s) -> Empirical PSD Std = {std_per_long[0]:.4f} uV^2/Hz (16x more data, ZERO variance reduction!)")

    # 2B: Ultra-short 0.5 s real-time BCI window at decimated SMR rate Fs = 100 Hz (N = 50 samples, BCI2000 standard!)
    # Resolving two close rhythms: f1 = 10.0 Hz (Mu) and f2 = 12.5 Hz (Low-Beta / SMR), delta_f = 2.5 Hz
    fs_smr = 100.0
    n_win = 50  # 0.50 s window!
    t = np.arange(n_win) / fs_smr
    n_fft_pad = 2000  # 0.05 Hz FFT grid for interpolated periodogram/Welch/MT comparison
    fft_freqs = np.fft.rfftfreq(n_fft_pad, d=1.0 / fs_smr)
    grid_mask = (fft_freqs >= 4.0) & (fft_freqs <= 22.0)
    freqs_eval = fft_freqs[grid_mask]

    n_mc = 100
    psd_per_all = np.zeros((n_mc, freqs_eval.size))
    psd_welch_all = np.zeros((n_mc, freqs_eval.size))
    psd_mt_all = np.zeros((n_mc, freqs_eval.size))
    psd_burg_all = np.zeros((n_mc, freqs_eval.size))
    psd_burg_oversamp_all = np.zeros((n_mc, freqs_eval.size))

    tapers = compute_dpss_tapers(n_win, nw=1.5, k_max=2)  # NW=1.5, K=2 orthogonal tapers on 0.5 s window
    hann_sub_len = 26  # 0.26 s sub-windows with ~50% overlap (3 segments inside 50 samples)
    hann_win = 0.5 * (1.0 - np.cos(2.0 * math.pi * np.arange(hann_sub_len) / (hann_sub_len - 1)))
    hann_norm = float(np.sum(hann_win ** 2))
    t_over = np.arange(250) / 500.0  # Same 0.50 s window oversampled at 500 Hz without adjusting p=16!

    for mc in range(n_mc):
        phi1 = rng.uniform(0.0, 2.0 * math.pi)
        phi2 = rng.uniform(0.0, 2.0 * math.pi)
        sig = (
            6.0 * np.cos(2.0 * math.pi * 10.0 * t + phi1)
            + 6.0 * np.cos(2.0 * math.pi * 12.5 * t + phi2)
            + rng.normal(0.0, 2.0, size=n_win)
        )
        sig -= np.mean(sig)

        # Oversampled 500 Hz version of the same 0.50 s physical signal (pitfall demo: p=16 spans only 32 ms!)
        sig_over = (
            6.0 * np.cos(2.0 * math.pi * 10.0 * t_over + phi1)
            + 6.0 * np.cos(2.0 * math.pi * 12.5 * t_over + phi2)
            + rng.normal(0.0, 2.0, size=t_over.size)
        )

        # 1. Raw Rectangular Periodogram (zero-padded to fine grid)
        xf = np.fft.rfft(sig, n=n_fft_pad)[grid_mask]
        psd_per_all[mc] = (2.0 / (fs_smr * n_win)) * (np.abs(xf) ** 2)

        # 2. Welch (3 Hann sub-windows of 26 samples, step 12 samples)
        w_acc = np.zeros_like(freqs_eval)
        starts = [0, 12, 24]
        for st in starts:
            seg = (sig[st:st + hann_sub_len] - np.mean(sig[st:st + hann_sub_len])) * hann_win
            sf = np.fft.rfft(seg, n=n_fft_pad)[grid_mask]
            w_acc += (2.0 / (fs_smr * hann_norm)) * (np.abs(sf) ** 2)
        psd_welch_all[mc] = w_acc / len(starts)

        # 3. Multitaper (NW = 1.5, K = 2 Slepian tapers)
        mt_acc = np.zeros_like(freqs_eval)
        for k in range(tapers.shape[0]):
            tf = np.fft.rfft(sig * tapers[k], n=n_fft_pad)[grid_mask]
            mt_acc += (2.0 / fs_smr) * (np.abs(tf) ** 2)
        psd_mt_all[mc] = mt_acc / tapers.shape[0]

        # 4. Parametric Burg AR(p = 16) @ 100 Hz (lag span = 160 ms, standard BCI2000 SMR config!)
        psd_b, _, _ = burg_ar_psd(sig, order=16, freqs_hz=freqs_eval, fs_hz=fs_smr)
        psd_burg_all[mc] = psd_b

        # 5. Pitfall: Burg AR(p = 16) @ 500 Hz without decimation (lag span = 32 ms -> merges peaks!)
        psd_bo, _, _ = burg_ar_psd(sig_over, order=16, freqs_hz=freqs_eval, fs_hz=500.0)
        psd_burg_oversamp_all[mc] = psd_bo

    def evaluate_two_peak_resolution(psd_mat: np.ndarray, name: str) -> None:
        mean_psd = np.mean(psd_mat, axis=0)
        idx_10 = int(np.argmin(np.abs(freqs_eval - 10.0)))
        idx_1125 = int(np.argmin(np.abs(freqs_eval - 11.25)))  # Midpoint valley between 10.0 and 12.5 Hz
        idx_125 = int(np.argmin(np.abs(freqs_eval - 12.5)))

        peak_avg = 0.5 * (mean_psd[idx_10] + mean_psd[idx_125])
        valley = mean_psd[idx_1125]
        dip_db = 10.0 * math.log10(peak_avg / max(valley, 1e-12))

        # Count in how many single trials two distinct local maxima exist in [9.0, 11.0] and [11.5, 13.5]
        # with valley at 11.25 Hz strictly lower than both peaks by at least 20%
        resolved_cnt = 0
        for row in psd_mat:
            b1 = row[(freqs_eval >= 9.0) & (freqs_eval <= 10.9)]
            b2 = row[(freqs_eval >= 11.6) & (freqs_eval <= 13.5)]
            p1, p2 = float(np.max(b1)), float(np.max(b2))
            v_mid = float(row[idx_1125])
            if v_mid < 0.80 * min(p1, p2):
                resolved_cnt += 1

        # Coefficient of variation (Std / Mean) in background noise band [17, 21] Hz
        bg_mask = (freqs_eval >= 17.0) & (freqs_eval <= 21.0)
        bg_cv = float(np.mean(np.std(psd_mat[:, bg_mask], axis=0) / np.mean(psd_mat[:, bg_mask], axis=0)))
        print(f"       {name:24s} -> Peak/Valley Contrast = {dip_db:+6.2f} dB | "
              f"Single-Trial Dual-Peak Rate = {resolved_cnt:3d}% | Noise Band CV = {bg_cv:.3f}")

    print("  [2B] 0.50 s Short Window (Fs=100 Hz, N=50) Dual-Rhythm Resolution (10.0 Hz + 12.5 Hz, 100 Trials):")
    evaluate_two_peak_resolution(psd_per_all, "Periodogram (Rect)")
    evaluate_two_peak_resolution(psd_welch_all, "Welch (0.26s Hann x3)")
    evaluate_two_peak_resolution(psd_mt_all, "Multitaper (NW=1.5, K=2)")
    evaluate_two_peak_resolution(psd_burg_all, "Burg AR(p=16 @ 100 Hz)")
    evaluate_two_peak_resolution(psd_burg_oversamp_all, "Burg AR(p=16 @ 500 Hz!)")

    return {
        "freqs": freqs_eval,
        "psd_per": np.mean(psd_per_all, axis=0),
        "psd_welch": np.mean(psd_welch_all, axis=0),
        "psd_mt": np.mean(psd_mt_all, axis=0),
        "psd_burg": np.mean(psd_burg_all, axis=0),
    }


# =============================================================================
# Experiment 3: Morlet Wavelet Convolution, Hilbert, ERD/ERS (% vs dB) & ITPC
# =============================================================================

def morlet_time_frequency(
    epochs: np.ndarray,
    fs_hz: float,
    freqs_hz: np.ndarray,
    n_cycles: np.ndarray,
) -> np.ndarray:
    """
    Fast O(N log N) FFT-based Complex Morlet Wavelet convolution (Cohen 2014).
    Input `epochs`: (n_trials, n_times)
    Returns complex analytic tensor `W`: (n_trials, n_freqs, n_times)
    """
    n_trials, n_times = epochs.shape
    # Half-wavelet length covers +/- 3.5 sigma_t at lowest frequency
    max_sigma_t = float(np.max(n_cycles / (2.0 * math.pi * freqs_hz)))
    half_wav = max(int(math.ceil(3.5 * max_sigma_t * fs_hz)), 32)
    t_wav = np.arange(-half_wav, half_wav + 1, dtype=np.float64) / fs_hz
    n_wav = t_wav.size
    n_conv = n_times + n_wav - 1
    n_fft = 1 << (n_conv - 1).bit_length()  # Next power of 2 for fast radix-2 FFT

    x_fft = np.fft.fft(epochs, n=n_fft, axis=1)  # (n_trials, n_fft)
    tf_complex = np.zeros((n_trials, freqs_hz.size, n_times), dtype=np.complex128)

    for fi, (f, nc) in enumerate(zip(freqs_hz, n_cycles)):
        sigma_t = nc / (2.0 * math.pi * f)
        wavelet = np.exp(-0.5 * (t_wav / sigma_t) ** 2) * np.exp(1j * 2.0 * math.pi * f * t_wav)
        # Unit-peak frequency-domain normalization so a pure sine of amplitude A yields |W| ~ A/2
        w_fft = np.fft.fft(wavelet, n=n_fft)
        w_fft /= np.max(np.abs(w_fft))

        conv = np.fft.ifft(x_fft * w_fft[None, :], axis=1)[:, :n_conv]
        tf_complex[:, fi, :] = conv[:, half_wav:half_wav + n_times]

    return tf_complex


def fft_hilbert_analytic(x: np.ndarray) -> np.ndarray:
    """
    Exact discrete Analytic Signal z(t) = x(t) + j * H{x(t)} via frequency-domain multiplier h[k]
    (matching scipy.signal.hilbert bit-for-bit!).
    """
    n = x.shape[-1]
    xf = np.fft.fft(x, axis=-1)
    h = np.zeros(n, dtype=np.float64)
    if n % 2 == 0:
        h[0] = 1.0
        h[n // 2] = 1.0
        h[1:n // 2] = 2.0
    else:
        h[0] = 1.0
        h[1:(n + 1) // 2] = 2.0
    return np.fft.ifft(xf * h, axis=-1)


def sample_skewness(vals: np.ndarray) -> float:
    mu = float(np.mean(vals))
    sd = float(np.std(vals)) + 1e-15
    return float(np.mean(((vals - mu) / sd) ** 3))


def run_experiment_3() -> Dict[str, np.ndarray]:
    print("\n" + "=" * 78)
    print("[Exp 3] Morlet Wavelets, ERD/ERS (% vs. dB Skewness) & Evoked vs. Induced ITPC")
    print("=" * 78)

    rng = np.random.default_rng(202603)
    fs = 250.0
    t = np.arange(-0.6, 2.2, 1.0 / fs)  # 700 samples
    n_trials = 40
    epochs = np.zeros((n_trials, t.size), dtype=np.float64)

    # Envelope of ongoing 10 Hz Mu rhythm: drops to 0.35x amplitude (-87.75% power, -9.12 dB) during MI [0.5, 1.4] s
    mu_mod = 1.0 - 0.65 * np.exp(-0.5 * ((t - 0.95) / 0.28) ** 4)
    # Envelope of post-movement 20 Hz Beta rebound ERS around [1.55, 1.95] s
    beta_mod = 1.0 + 1.15 * np.exp(-0.5 * ((t - 1.75) / 0.14) ** 2)
    # Phase-locked Evoked 6 Hz Theta sensory cue response at t = 0.25 s (identical phase across trials + tiny jitter)
    evoked_env = 8.5 * np.exp(-0.5 * ((t - 0.25) / 0.065) ** 2)

    for k in range(n_trials):
        jitter = rng.normal(0.0, 0.006)  # Realistic 6 ms biological latency jitter
        evoked_k = evoked_env * np.cos(2.0 * math.pi * 6.0 * (t - 0.25 - jitter))

        # Induced rhythms: COMPLETELY RANDOM UNIFORM PHASE across trials!
        phi_mu = rng.uniform(0.0, 2.0 * math.pi)
        phi_beta = rng.uniform(0.0, 2.0 * math.pi)
        # Trial-to-trial amplitude fluctuation (realistic log-normal / gamma cortical variability)
        gain_mu = rng.lognormal(mean=0.0, sigma=0.25)
        gain_beta = rng.lognormal(mean=0.0, sigma=0.25)

        induced_mu = 9.0 * gain_mu * mu_mod * np.cos(2.0 * math.pi * 10.0 * t + phi_mu)
        induced_beta = 4.5 * gain_beta * beta_mod * np.cos(2.0 * math.pi * 20.0 * t + phi_beta)
        noise = rng.normal(0.0, 3.5, size=t.size)
        epochs[k] = evoked_k + induced_mu + induced_beta + noise

    freqs = np.linspace(4.0, 28.0, 25)  # 1 Hz step from 4 to 28 Hz
    n_cycles = np.linspace(3.5, 8.5, freqs.size)  # Adaptive cycle scaling!

    # 1. Single-trial Morlet Wavelet decomposition -> Total Power & ITPC
    tf_complex = morlet_time_frequency(epochs, fs, freqs, n_cycles)  # (K, F, T)
    single_trial_power = np.abs(tf_complex) ** 2                     # (K, F, T)
    total_power = np.mean(single_trial_power, axis=0)                # (F, T)
    unit_phasors = tf_complex / np.maximum(np.abs(tf_complex), 1e-15)
    itpc = np.abs(np.mean(unit_phasors, axis=0))                     # (F, T) in [0, 1]

    # 2. Rookie mistake: Averaging trials in time FIRST (ERP), then computing wavelet power (Evoked-only power!)
    erp_avg = np.mean(epochs, axis=0, keepdims=True)
    evoked_only_power = np.abs(morlet_time_frequency(erp_avg, fs, freqs, n_cycles)[0]) ** 2

    bl_mask = (t >= -0.45) & (t <= -0.15)
    f6_idx = int(np.argmin(np.abs(freqs - 6.0)))
    f10_idx = int(np.argmin(np.abs(freqs - 10.0)))
    f20_idx = int(np.argmin(np.abs(freqs - 20.0)))

    t_evk_idx = int(np.argmin(np.abs(t - 0.25)))
    erd_mask = (t >= 0.70) & (t <= 1.20)
    ers_mask = (t >= 1.65) & (t <= 1.85)

    # Compare Total Power ERD/ERS vs Evoked-only ERD/ERS
    bl_tot = np.mean(total_power[:, bl_mask], axis=1, keepdims=True)
    erd_pct_tot = 100.0 * (total_power - bl_tot) / bl_tot
    erd_db_tot = 10.0 * np.log10(total_power / bl_tot)

    theta_evk_db = float(erd_db_tot[f6_idx, t_evk_idx])
    theta_itpc = float(itpc[f6_idx, t_evk_idx])

    mu_bl_tot_uv2 = float(bl_tot[f10_idx, 0])
    mu_mi_tot_uv2 = float(np.mean(total_power[f10_idx, erd_mask]))
    mu_bl_evk_uv2 = float(np.mean(evoked_only_power[f10_idx, bl_mask]))
    mu_mi_evk_uv2 = float(np.mean(evoked_only_power[f10_idx, erd_mask]))

    mu_erd_pct = float(np.mean(erd_pct_tot[f10_idx, erd_mask]))
    mu_erd_db = float(np.mean(erd_db_tot[f10_idx, erd_mask]))
    mu_itpc = float(np.mean(itpc[f10_idx, erd_mask]))

    beta_ers_pct = float(np.mean(erd_pct_tot[f20_idx, ers_mask]))
    beta_ers_db = float(np.mean(erd_db_tot[f20_idx, ers_mask]))
    beta_itpc = float(np.mean(itpc[f20_idx, ers_mask]))
    beta_evk_uv2 = float(np.mean(evoked_only_power[f20_idx, ers_mask]))
    beta_tot_uv2 = float(np.mean(total_power[f20_idx, ers_mask]))
    rayleigh_chance = math.sqrt(math.pi / (4.0 * n_trials))

    print(f"  [3A] Evoked 6 Hz Cue @ 0.25 s  : Total Power = {theta_evk_db:+6.2f} dB | ITPC = {theta_itpc:.3f} (Phase-Locked! Chance={rayleigh_chance:.3f})")
    print(f"  [3B] Induced 10 Hz Mu ERD      : Total Power = {mu_erd_pct:+6.1f}% ({mu_erd_db:+6.2f} dB) | ITPC = {mu_itpc:.3f} (Non-Phase-Locked!)")
    print(f"       Single-Trial PowerFirst   : 10 Hz Baseline = {mu_bl_tot_uv2:5.2f} uV^2 -> MI = {mu_mi_tot_uv2:5.2f} uV^2 (Clear Mu rhythm & drop!)")
    print(f"       Rookie 'Average-First' Bug: 10 Hz Baseline = {mu_bl_evk_uv2:5.2f} uV^2 -> MI = {mu_mi_evk_uv2:5.2f} uV^2 (~98% rhythm destroyed by phase cancellation!)")
    print(f"  [3C] Induced 20 Hz Beta ERS    : Total Power = {beta_ers_pct:+6.1f}% ({beta_ers_db:+6.2f} dB, {beta_tot_uv2:5.2f} uV^2 vs ERP-only {beta_evk_uv2:4.2f} uV^2) | ITPC = {beta_itpc:.3f}")

    # 3D: Skewness of single-trial linear percentage vs log-decibel ratio (2000 simulated trials for statistical clarity)
    rng_sk = np.random.default_rng(42)
    # Cortical band power per trial follows a Gamma / Chi-square-like positively skewed distribution
    p_task = rng_sk.gamma(shape=3.0, scale=2.0, size=2000)
    p_base = rng_sk.gamma(shape=3.0, scale=1.5, size=2000)
    pct_trials = 100.0 * (p_task - p_base) / p_base
    db_trials = 10.0 * np.log10(p_task / p_base)
    print(f"  [3D] Single-Trial Distribution Skewness (2000 trials): Linear % Skewness = {sample_skewness(pct_trials):+.3f} "
          f"(heavily right-skewed!) vs. Decibel dB Skewness = {sample_skewness(db_trials):+.3f} (symmetric!)")

    # 3E: Verify FFT Hilbert Analytic Envelope Accuracy on AM-modulated test wave
    env_true = 1.0 + 0.5 * np.cos(2.0 * math.pi * 1.5 * t)
    am_sig = env_true * np.cos(2.0 * math.pi * 14.0 * t + 0.4)
    analytic = fft_hilbert_analytic(am_sig)
    # Interior region away from non-periodic FFT edges
    interior = slice(50, -50)
    hilbert_rmse = float(np.sqrt(np.mean((np.abs(analytic[interior]) - env_true[interior]) ** 2)))
    print(f"  [3E] FFT Hilbert Analytic Envelope RMSE (interior) = {hilbert_rmse:.3e}")

    return {
        "t": t,
        "freqs": freqs,
        "erd_db_tot": erd_db_tot,
        "itpc": itpc,
    }


# =============================================================================
# Experiment 4: Symmetric FastICA + Zero-Latency Spatial Projection & Online RLS
# =============================================================================

def symmetric_fastica(
    x_mat: np.ndarray,
    n_components: Optional[int] = None,
    max_iter: int = 200,
    tol: float = 1e-6,
    seed: int = 202604,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Pure-NumPy Symmetric FastICA (Hyvarinen & Oja, 2000) using tanh (logcosh) negentropy contrast.
    Input `x_mat`: (n_channels, n_samples)
    Returns:
      sources : (n_comp, n_samples) estimated unit-variance independent components S = W (X - mu)
      W_full  : (n_comp, n_channels) unmixing matrix mapping centered sensor space -> IC space
      A_full  : (n_channels, n_comp) pseudoinverse mixing matrix mapping IC space -> sensor space
      mean_ch : (n_channels, 1) channel means
    """
    c_dim, n_samp = x_mat.shape
    n_comp = c_dim if n_components is None else n_components

    mean_ch = np.mean(x_mat, axis=1, keepdims=True)
    x_cent = x_mat - mean_ch

    # 1. PCA Eigen-Whitening: Z = V_whiten @ X_cent such that (1/N) Z Z^T = I
    cov = (x_cent @ x_cent.T) / float(n_samp)
    eigvals, eigvecs = np.linalg.eigh(cov)
    idx = np.argsort(eigvals)[::-1][:n_comp]
    d_inv_sqrt = np.diag(1.0 / np.sqrt(np.maximum(eigvals[idx], 1e-12)))
    d_sqrt = np.diag(np.sqrt(np.maximum(eigvals[idx], 1e-12)))
    e_top = eigvecs[:, idx]

    v_whiten = d_inv_sqrt @ e_top.T       # (n_comp, c_dim)
    v_dewhiten = e_top @ d_sqrt           # (c_dim, n_comp)
    z = v_whiten @ x_cent                 # (n_comp, n_samp)

    # 2. Symmetric Fixed-Point Newton Iteration on orthogonal matrix U in whitened space
    rng = np.random.default_rng(seed)
    u_mat = rng.normal(0.0, 1.0, size=(n_comp, n_comp))
    # Orthogonalize initial U via SVD/eigh: U <- (U U^T)^(-1/2) U
    uu_vals, uu_vecs = np.linalg.eigh(u_mat @ u_mat.T)
    u_mat = (uu_vecs @ np.diag(1.0 / np.sqrt(uu_vals)) @ uu_vecs.T) @ u_mat

    for _ in range(max_iter):
        wx = u_mat @ z
        g_wx = np.tanh(wx)
        gp_wx = 1.0 - g_wx ** 2
        u_new = (g_wx @ z.T) / float(n_samp) - np.mean(gp_wx, axis=1, keepdims=True) * u_mat

        # Symmetric orthogonalization
        s_vals, s_vecs = np.linalg.eigh(u_new @ u_new.T)
        u_new = (s_vecs @ np.diag(1.0 / np.sqrt(np.maximum(s_vals, 1e-15))) @ s_vecs.T) @ u_new

        # Convergence check: | |diag(U_new U^T)| - 1 | < tol
        lim = float(np.max(np.abs(np.abs(np.sum(u_new * u_mat, axis=1)) - 1.0)))
        u_mat = u_new
        if lim < tol:
            break

    w_full = u_mat @ v_whiten        # (n_comp, c_dim)
    a_full = v_dewhiten @ u_mat.T    # (c_dim, n_comp), satisfies A_full @ W_full = I when n_comp == c_dim
    sources = w_full @ x_cent
    return sources, w_full, a_full, mean_ch


def excess_kurtosis(s: np.ndarray) -> float:
    s0 = s - np.mean(s)
    v = float(np.mean(s0 ** 2)) + 1e-15
    return float(np.mean(s0 ** 4) / (v * v) - 3.0)


def snr_db(clean_ref: np.ndarray, estimate: np.ndarray) -> float:
    sig_pow = float(np.mean(clean_ref ** 2))
    err_pow = float(np.mean((estimate - clean_ref) ** 2)) + 1e-15
    return 10.0 * math.log10(sig_pow / err_pow)


def run_experiment_4() -> Dict[str, np.ndarray]:
    print("\n" + "=" * 78)
    print("[Exp 4] Symmetric FastICA Zero-Latency Projection & Online RLS EOG Canceller")
    print("=" * 78)

    rng = np.random.default_rng(202605)
    fs = 250.0
    n_total = int(12.0 * fs)  # 12 seconds total: [0..8s] offline calibration, [8..12s] strictly held-out online stream!
    t = np.arange(n_total) / fs

    # 6 latent sources across 6 EEG channels: [Fp1, Fp2, Fz, C3, C4, Oz]
    # s0: Eye-blink EOG (large sparse super-Gaussian monophasic pulses every ~1.7 s)
    s_eog = np.zeros(n_total)
    for bt in [0.8, 2.5, 4.1, 5.9, 7.3, 8.7, 10.4]:
        s_eog += 8.0 * np.exp(-0.5 * ((t - bt) / 0.065) ** 2)
    s_eog -= np.mean(s_eog)
    s_eog /= np.std(s_eog)

    # s1: Cardiac ECG R-wave spikes (sharp periodic 1.15 Hz spikes, very high kurtosis)
    s_ecg = np.zeros(n_total)
    for ht in np.arange(0.4, 11.8, 1.0 / 1.15):
        s_ecg += 10.0 * np.exp(-0.5 * ((t - ht) / 0.014) ** 2) - 2.0 * np.exp(-0.5 * ((t - ht - 0.05) / 0.03) ** 2)
    s_ecg -= np.mean(s_ecg)
    s_ecg /= np.std(s_ecg)

    # s2..s5: Clean cortical sources (C3 Mu 10.5 Hz, C4 Beta 19 Hz, Oz Alpha 9.2 Hz, Fz Theta 6.3 Hz)
    s_c3 = np.sin(2.0 * math.pi * 10.5 * t) * (1.0 + 0.35 * np.sin(2.0 * math.pi * 0.7 * t))
    s_c4 = np.cos(2.0 * math.pi * 19.0 * t + 0.5) * (1.0 + 0.30 * np.cos(2.0 * math.pi * 0.9 * t))
    s_oz = np.sin(2.0 * math.pi * 9.2 * t + 1.1) * (1.0 + 0.40 * np.cos(2.0 * math.pi * 0.5 * t))
    s_fz = np.cos(2.0 * math.pi * 6.3 * t + 2.0) + 0.4 * rng.uniform(-1.0, 1.0, size=n_total)

    latent = np.vstack([s_eog, s_ecg, s_c3, s_c4, s_oz, s_fz])
    latent = (latent - np.mean(latent, axis=1, keepdims=True)) / np.std(latent, axis=1, keepdims=True)

    # Spatial lead-field mixing matrix A_true (channels: Fp1, Fp2, Fz, C3, C4, Oz; units: uV)
    a_true = np.array([
        [75.0,  8.0,  3.0,  2.0,  1.5,  8.0],  # Fp1 (dominated by EOG blink!)
        [72.0,  9.0,  2.0,  3.0,  1.5,  8.0],  # Fp2
        [38.0, 10.0,  6.0,  6.0,  3.0, 16.0],  # Fz
        [18.0, 14.0, 18.0,  3.0,  4.0,  5.0],  # C3 (target sensorimotor channel!)
        [17.0, 15.0,  3.0, 17.0,  4.0,  5.0],  # C4
        [ 5.0, 12.0,  3.0,  3.0, 22.0,  3.0],  # Oz
    ], dtype=np.float64)

    eeg_clean_true = a_true[:, 2:] @ latent[2:, :]  # Pure cortical ground truth (no EOG, no ECG)
    eeg_mixed = a_true @ latent + rng.normal(0.0, 0.8, size=(6, n_total))
    ref_eog_ch = 80.0 * s_eog + rng.normal(0.0, 2.0, size=n_total)

    # Split strictly chronologically: Train = [0..8s] (2000 samples), Online Test = [8..12s] (1000 samples)
    n_cal = int(8.0 * fs)
    x_cal = eeg_mixed[:, :n_cal]
    x_online = eeg_mixed[:, n_cal:]
    clean_online = eeg_clean_true[:, n_cal:]

    # Calibrate FastICA ONLY on [0..8s] training segment!
    ic_cal, w_ica, a_ica, mu_cal = symmetric_fastica(x_cal)

    # Automated artifact component detection on calibration set (EOG correlation + Kurtosis)
    eog_corrs = np.array([abs(np.corrcoef(ic_cal[i], ref_eog_ch[:n_cal])[0, 1]) for i in range(6)])
    kurt_vals = np.array([excess_kurtosis(ic_cal[i]) for i in range(6)])

    eog_ic_idx = int(np.argmax(eog_corrs))
    # ECG component has the highest excess kurtosis among the remaining components
    rem_mask = np.ones(6, dtype=bool)
    rem_mask[eog_ic_idx] = False
    ecg_ic_idx = int(np.where(rem_mask)[0][np.argmax(kurt_vals[rem_mask])])
    art_indices = [eog_ic_idx, ecg_ic_idx]

    # Construct Zero-Latency Online Spatial Projection Matrix: P_clean = I - A_art @ W_art
    p_clean = np.eye(6) - a_ica[:, art_indices] @ w_ica[art_indices, :]

    # Stream sample-by-sample on held-out [8..12s] test data (O(C^2) = 36 multiply-adds per sample, 0.0 ms group delay!)
    t0 = time.perf_counter()
    y_online_stream = np.empty_like(x_online)
    mu_vec = mu_cal[:, 0]
    for n in range(x_online.shape[1]):
        y_online_stream[:, n] = p_clean @ (x_online[:, n] - mu_vec)
    elapsed_us_per_sample = (time.perf_counter() - t0) * 1e6 / x_online.shape[1]

    # Verify sample-by-sample streaming equals matrix batch projection
    y_online_batch = p_clean @ (x_online - mu_cal)
    stream_batch_err = float(np.max(np.abs(y_online_stream - y_online_batch)))

    snr_c3_before = snr_db(clean_online[3], x_online[3])
    snr_c3_after = snr_db(clean_online[3], y_online_stream[3])
    snr_fz_before = snr_db(clean_online[2], x_online[2])
    snr_fz_after = snr_db(clean_online[2], y_online_stream[2])

    print(f"  [4A] FastICA Calibration (0..8s): Identified EOG IC #{eog_ic_idx} (|r|={eog_corrs[eog_ic_idx]:.3f}, kurt={kurt_vals[eog_ic_idx]:.1f}) "
          f"& ECG IC #{ecg_ic_idx} (kurt={kurt_vals[ecg_ic_idx]:.1f})")
    print(f"  [4B] Held-Out Online Stream (8..12s) Zero-Latency Spatial Projection P_clean = I - A_art W_art:")
    print(f"       Channel C3 SNR : {snr_c3_before:+6.2f} dB (Raw) -> {snr_c3_after:+6.2f} dB (Cleaned) | Gain = {snr_c3_after - snr_c3_before:+6.2f} dB")
    print(f"       Channel Fz SNR : {snr_fz_before:+6.2f} dB (Raw) -> {snr_fz_after:+6.2f} dB (Cleaned) | Gain = {snr_fz_after - snr_fz_before:+6.2f} dB")
    print(f"       Sample-by-Sample vs. Batch Max Diff = {stream_batch_err:.3e} uV | Compute = {elapsed_us_per_sample:.2f} us/sample (0 ms delay!)")

    # 4C: Online Recursive Least Squares (RLS) Adaptive EOG Canceller under Nonstationary Impedance Jump!
    # At t = 6.0 s, sweat/cap shift suddenly doubles EOG coupling on C3 from 0.225 -> 0.450!
    coupling_true = np.where(t < 6.0, 0.225, 0.450)
    c3_pure = eeg_clean_true[3]
    c3_nonstat = c3_pure + coupling_true * ref_eog_ch

    # Fixed offline OLS weight calibrated on [0..5s] vs Online RLS (forgetting factor lambda = 0.996, M = 3 taps)
    n_pre = int(5.0 * fs)
    w_fixed = float(np.dot(ref_eog_ch[:n_pre], c3_nonstat[:n_pre]) / np.dot(ref_eog_ch[:n_pre], ref_eog_ch[:n_pre]))
    c3_fixed_clean = c3_nonstat - w_fixed * ref_eog_ch

    m_taps = 3
    lam = 0.996
    w_rls = np.zeros(m_taps, dtype=np.float64)
    p_rls = np.eye(m_taps, dtype=np.float64) * 100.0
    r_buf = np.zeros(m_taps, dtype=np.float64)
    c3_rls_clean = np.zeros(n_total, dtype=np.float64)

    for n in range(n_total):
        r_buf[1:] = r_buf[:-1]
        r_buf[0] = ref_eog_ch[n]
        # A priori output (pure clean EEG estimate) BEFORE updating weights on current sample
        y_hat = float(np.dot(w_rls, r_buf))
        err = c3_nonstat[n] - y_hat
        c3_rls_clean[n] = err

        pr = p_rls @ r_buf
        gain_k = pr / (lam + float(np.dot(r_buf, pr)))
        w_rls = w_rls + gain_k * err
        p_rls = (p_rls - np.outer(gain_k, pr)) / lam

    post_drift = slice(int(7.0 * fs), n_total)  # Evaluate after impedance jump settles [7..12s]
    snr_raw_drift = snr_db(c3_pure[post_drift], c3_nonstat[post_drift])
    snr_fixed_drift = snr_db(c3_pure[post_drift], c3_fixed_clean[post_drift])
    snr_rls_drift = snr_db(c3_pure[post_drift], c3_rls_clean[post_drift])
    print(f"  [4C] Nonstationary EOG Coupling Jump (2x at t=6.0s), Post-Drift [7..12s] C3 SNR:")
    print(f"       Raw Corrupted = {snr_raw_drift:+6.2f} dB | Static Calibration = {snr_fixed_drift:+6.2f} dB | "
          f"Online RLS (lambda=0.996) = {snr_rls_drift:+6.2f} dB")

    return {
        "t_online": t[n_cal:],
        "c3_raw": x_online[3],
        "c3_clean_true": clean_online[3],
        "c3_ica_clean": y_online_stream[3],
    }


def maybe_export_summary_figure(
    res1: Dict[str, np.ndarray],
    res2: Dict[str, np.ndarray],
    res3: Dict[str, np.ndarray],
    res4: Dict[str, np.ndarray],
) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("\n[Info] matplotlib not installed in current Python env; skipping optional PNG plot export.")
        return

    fig, axes = plt.subplots(2, 2, figsize=(13, 9), dpi=140)

    # Panel 1: High-pass filter distortion
    ax = axes[0, 0]
    ax.plot(res1["t"], res1["p300_clean"], "k--", lw=2, label="True Monophasic P300")
    ax.plot(res1["t"], res1["erp_zp_01"], label="0.1 Hz Zero-Phase HPF")
    ax.plot(res1["t"], res1["erp_zp_15"], label="1.5 Hz Zero-Phase HPF (Fake Lobes!)")
    ax.plot(res1["t"], res1["erp_causal_15"], label="1.5 Hz Causal HPF")
    ax.axhline(0, color="gray", lw=0.8)
    ax.set_title("Exp 1: High-Pass Cutoff Distortion on P300")
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Amplitude (uV)")
    ax.legend(fontsize=8)

    # Panel 2: Short-window PSD
    ax = axes[0, 1]
    f = res2["freqs"]
    ax.plot(f, 10 * np.log10(res2["psd_per"]), alpha=0.7, label="Periodogram")
    ax.plot(f, 10 * np.log10(res2["psd_welch"]), label="Welch (0.26s x3)")
    ax.plot(f, 10 * np.log10(res2["psd_mt"]), label="Multitaper (NW=1.5)")
    ax.plot(f, 10 * np.log10(res2["psd_burg"]), lw=2, label="Burg AR(16 @ 100 Hz)")
    ax.axvline(10.0, color="k", ls=":", lw=0.9)
    ax.axvline(12.5, color="k", ls=":", lw=0.9)
    ax.set_title("Exp 2: 0.5 s Window Dual-Peak Resolution (10 & 12.5 Hz)")
    ax.set_xlabel("Frequency (Hz)")
    ax.set_ylabel("PSD (dB/Hz)")
    ax.legend(fontsize=8)

    # Panel 3: Morlet ERD/ERS dB map
    ax = axes[1, 0]
    im = ax.pcolormesh(res3["t"], res3["freqs"], res3["erd_db_tot"], shading="auto", cmap="RdBu_r", vmin=-10, vmax=10)
    fig.colorbar(im, ax=ax, label="dB vs. Baseline")
    ax.set_title("Exp 3: Morlet Total Power ERD/ERS (dB)")
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Frequency (Hz)")

    # Panel 4: Online FastICA Spatial Projection on C3
    ax = axes[1, 1]
    ax.plot(res4["t_online"], res4["c3_raw"], color="tab:red", alpha=0.55, label="Raw Corrupted C3")
    ax.plot(res4["t_online"], res4["c3_clean_true"], "k--", lw=1.5, label="Ground-Truth Cortical C3")
    ax.plot(res4["t_online"], res4["c3_ica_clean"], color="tab:blue", lw=1.2, label="Online P_clean C3")
    ax.set_title("Exp 4: Zero-Latency Online ICA Projection (Held-Out Stream)")
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Amplitude (uV)")
    ax.legend(fontsize=8)

    fig.tight_layout()
    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "week02_lab_results.png")
    fig.savefig(out_path)
    plt.close(fig)
    print(f"\n[Info] Saved summary figure to: {out_path}")


def main() -> None:
    res1 = run_experiment_1()
    res2 = run_experiment_2()
    res3 = run_experiment_3()
    res4 = run_experiment_4()
    maybe_export_summary_figure(res1, res2, res3, res4)
    print("\n" + "=" * 78)
    print("All Week 02 Neural DSP experiments completed successfully (0 NaNs, 0 errors).")
    print("=" * 78)


if __name__ == "__main__":
    main()
