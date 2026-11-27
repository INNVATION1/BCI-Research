#!/usr/bin/env python3
"""
Week 03 Lab: Non-Invasive BCI Paradigms — Stimulus Coding, Oddball Scheduling & ErrP Closed-Loop Utility
========================================================================================================
Pure Python 3.9 + NumPy implementation (zero mandatory external dependencies; optional matplotlib plot).

Experiments:
  Exp 1: SSVEP & c-VEP Visual Stimulus Engineering @ 60 Hz Display Refresh
         - 1A: 40-target Sampled Sinusoidal Joint Frequency-Phase Modulation (JFPM, Chen et al., 2015)
               vs. Naive Integer-Period Square-Wave & Variable-Duty Square-Wave Aliasing Audit
         - 1B: 31-bit Maximal-Length Sequence (m-sequence, LFSR x^5 + x^2 + 1) for c-VEP
               verifying exact two-valued circular autocorrelation (-1/31 off-peak)
  Exp 2: 6x6 P300 Oddball Speller — Row-Column (RC) vs. Checkerboard Paradigm (CBP) & Dynamic Stopping
         - 2A: Double-flash collision (lag == 1 and lag <= 2) and spatial adjacency co-flash audit
         - 2B: Closed-loop Monte-Carlo P300 decoding comparing Fixed-10-Round RC, Fixed-10-Round CBP,
               and Bayesian Dynamic Stopping CBP (posterior threshold P_stop = 0.95)
  Exp 3: Passive ErrP Closed-Loop Auto-Undo — Exact Birth-Death Markov Chain & Monte-Carlo Verification
         - Proving the exact Drift Gain Theorem: Delta_drift = (1 - P)*TPR - P*FPR
         - Comparing Manual <Backspace>, Fixed-Threshold Passive ErrP Auto-Undo (85% TPR / 85% TNR),
           and High-Specificity Bayesian ErrP + Top-2 Runner-Up Substitution across primary accuracy P
"""

from __future__ import annotations

import math
from typing import Dict, List, Tuple
import numpy as np


# =============================================================================
# Utility: Robust Wolpaw ITR Calculator (Week 01 Engineering Spec)
# =============================================================================
def compute_wolpaw_itr(n_classes: int, accuracy: float, selection_time_sec: float) -> Tuple[float, float]:
    """
    Compute single-trial mutual information B (bits/trial) and Wolpaw ITR (bits/min)
    with strict boundary guards for P <= 1/N and P == 1.0.
    """
    if n_classes < 2 or selection_time_sec <= 0.0:
        raise ValueError("n_classes must be >= 2 and selection_time_sec must be > 0.")
    p = float(np.clip(accuracy, 0.0, 1.0))
    if p <= 1.0 / n_classes:
        return 0.0, 0.0
    if p >= 1.0 - 1e-12:
        b = math.log2(n_classes)
    else:
        b = (
            math.log2(n_classes)
            + p * math.log2(p)
            + (1.0 - p) * math.log2((1.0 - p) / (n_classes - 1))
        )
    itr_bpm = b * (60.0 / selection_time_sec)
    return b, itr_bpm


# =============================================================================
# Experiment 1: SSVEP Sampled Sinusoidal JFPM & c-VEP m-Sequence Engineering
# =============================================================================
def generate_jfpm_40_targets(
    refresh_rate_hz: float = 60.0,
    duration_sec: float = 5.0,
    f0_hz: float = 8.0,
    df_hz: float = 0.2,
    dphi_rad: float = 0.35 * math.pi,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Generate the 40-target Tsinghua JFPM sampled sinusoidal luminance sequences (Chen et al., 2015):
        s_k[i] = 0.5 * { 1 + sin[ 2*pi*f_k*(i / F_refresh) + phi_k ] }
    """
    n_targets = 40
    n_frames = int(round(refresh_rate_hz * duration_sec))
    frame_idx = np.arange(n_frames, dtype=np.float64)
    t_sec = frame_idx / refresh_rate_hz

    freqs = np.array([f0_hz + df_hz * k for k in range(n_targets)], dtype=np.float64)
    phases = np.array([(dphi_rad * k) % (2.0 * math.pi) for k in range(n_targets)], dtype=np.float64)

    phase_grid = 2.0 * math.pi * freqs[:, None] * t_sec[None, :] + phases[:, None]
    stim_sin = 0.5 * (1.0 + np.sin(phase_grid))
    return stim_sin, freqs, phases


def generate_lfsr_m_sequence_31() -> np.ndarray:
    """
    Generate a 31-bit maximal-length sequence (m-sequence, degree m = 5, L = 2^5 - 1 = 31)
    using primitive polynomial g(x) = x^5 + x^2 + 1 over GF(2).
    Returns bipolar sequence in {-1.0, +1.0} of length 31.
    """
    reg = [1, 0, 0, 0, 0]
    bits: List[int] = []
    for _ in range(31):
        bits.append(reg[-1])
        feedback = reg[4] ^ reg[1]
        reg = [feedback] + reg[:-1]
    return np.array([1.0 if b == 1 else -1.0 for b in bits], dtype=np.float64)


def run_experiment_1() -> Dict[str, float]:
    print("=" * 80)
    print("EXP 1: SSVEP 40-Target JFPM Display Coding & c-VEP 31-Bit m-Sequence Verification")
    print("=" * 80)

    f_refresh = 60.0
    duration = 5.0  # 300 frames -> exact 0.20 Hz DFT bin resolution
    stim_sin, target_freqs, target_phases = generate_jfpm_40_targets(
        refresh_rate_hz=f_refresh, duration_sec=duration
    )
    n_targets, n_frames = stim_sin.shape
    fft_freqs = np.fft.rfftfreq(n_frames, d=1.0 / f_refresh)

    # 1. Compare Naive Integer-Frame Square Wave: period_frames = round(60.0 / f_k)
    naive_periods = np.round(f_refresh / target_freqs).astype(int)
    naive_realized_freqs = f_refresh / naive_periods
    unique_naive_freqs = [round(float(x), 4) for x in np.unique(naive_realized_freqs)]
    max_naive_freq_err = float(np.max(np.abs(naive_realized_freqs - target_freqs)))
    mean_naive_freq_err = float(np.mean(np.abs(naive_realized_freqs - target_freqs)))

    # 2. Verify Sampled Sinusoidal JFPM Spectral & Phase Precision across all 40 targets
    sin_freq_errors = []
    sin_phase_errors = []
    for k in range(n_targets):
        x_ac = stim_sin[k] - np.mean(stim_sin[k])
        spec = np.fft.rfft(x_ac)
        mag = np.abs(spec)
        peak_bin = int(np.argmax(mag))
        est_freq = fft_freqs[peak_bin]
        sin_freq_errors.append(abs(est_freq - target_freqs[k]))

        # sin(theta + phi) = cos(theta + phi - pi/2) -> add pi/2 to cosine-referenced FFT angle
        est_phase = (np.angle(spec[peak_bin]) + 0.5 * math.pi) % (2.0 * math.pi)
        phase_diff = abs((est_phase - target_phases[k] + math.pi) % (2.0 * math.pi) - math.pi)
        sin_phase_errors.append(phase_diff)

    max_sin_freq_err = float(np.max(sin_freq_errors))
    max_sin_phase_err = float(np.max(sin_phase_errors))

    # 3. Aliasing / SFDR comparison at non-integer-divisor target f = 11.4 Hz (k = 17)
    k_demo = 17  # f = 8.0 + 0.2 * 17 = 11.4 Hz
    t_sec = np.arange(n_frames) / f_refresh
    arg_demo = 2.0 * math.pi * target_freqs[k_demo] * t_sec + target_phases[k_demo]
    x_sin_ac = 0.5 * np.sin(arg_demo)
    x_sq_ac = np.where(np.sin(arg_demo) >= 0.0, 0.5, -0.5)

    pwr_sin = (np.abs(np.fft.rfft(x_sin_ac)) / n_frames) ** 2
    pwr_sq = (np.abs(np.fft.rfft(x_sq_ac)) / n_frames) ** 2
    fund_bin = int(round(target_freqs[k_demo] * duration))

    spurs_sin = np.delete(pwr_sin[1:-1], fund_bin - 1)
    spurs_sq = np.delete(pwr_sq[1:-1], fund_bin - 1)
    sfdr_sin_db = 10.0 * math.log10(pwr_sin[fund_bin] / max(float(np.max(spurs_sin)), 1e-30))
    sfdr_sq_db = 10.0 * math.log10(pwr_sq[fund_bin] / float(np.max(spurs_sq)))
    dominant_spur_bin = int(np.argmax(np.where(np.arange(len(pwr_sq)) == fund_bin, 0.0, pwr_sq)))
    dominant_spur_hz = float(fft_freqs[dominant_spur_bin])

    print(f"[1A] 60 Hz Display Coding across N = {n_targets} Targets (8.0 - 15.8 Hz, df = 0.2 Hz):")
    print(
        f"  - Naive Integer-Period Square Wave : Collapses 40 targets -> ONLY {len(unique_naive_freqs)} unique freqs {unique_naive_freqs} Hz"
    )
    print(f"    Mean |df_err| = {mean_naive_freq_err:.3f} Hz | Max |df_err| = {max_naive_freq_err:.3f} Hz")
    print(f"  - Sampled Sinusoidal JFPM          : Unique targets = 40/40 | Max |df_err| = {max_sin_freq_err:.4e} Hz")
    print(f"    Max Phase Encoding Error         : {max_sin_phase_err:.4e} rad")
    print(f"  - Aliasing Audit @ f = {target_freqs[k_demo]:.1f} Hz     : Sampled Sinusoid SFDR = {sfdr_sin_db:.1f} dB")
    print(
        f"    Variable-Duty Square Wave SFDR   : {sfdr_sq_db:.2f} dB (3rd harmonic 34.2 Hz aliases to |60 - 34.2| = {dominant_spur_hz:.1f} Hz!)"
    )

    # 4. c-VEP 31-bit m-sequence circular autocorrelation verification
    m_seq = generate_lfsr_m_sequence_31()
    L = len(m_seq)
    autocorr = np.array(
        [float(np.dot(m_seq, np.roll(m_seq, tau))) / L for tau in range(L)],
        dtype=np.float64,
    )
    peak_r0 = autocorr[0]
    off_peak = autocorr[1:]
    expected_off_peak = -1.0 / L
    max_autocorr_dev = float(np.max(np.abs(off_peak - expected_off_peak)))

    shift_bank = np.vstack([np.roll(m_seq, 2 * m) for m in range(15)])
    gram = (shift_bank @ shift_bank.T) / L
    off_diag_gram = gram[~np.eye(15, dtype=bool)]

    print(f"\n[1B] c-VEP 31-Bit LFSR m-Sequence (g(x) = x^5 + x^2 + 1, L = {L}):")
    print(
        f"  - Sequence Balance Sum             : sum(c[n]) = {np.sum(m_seq):+.0f} (+1s: {int(np.sum(m_seq > 0))}, -1s: {int(np.sum(m_seq < 0))})"
    )
    print(f"  - Zero-Lag Autocorrelation R[0]    : {peak_r0:.6f}")
    print(
        f"  - Off-Peak Autocorrelation R[tau!=0]: {float(np.mean(off_peak)):.6f} (Exact -1/31 = {expected_off_peak:.6f}, max err = {max_autocorr_dev:.2e})"
    )
    print(f"  - 15-Target Circular-Shift Bank    : Pairwise cross-correlation = {float(np.max(off_diag_gram)):.6f} everywhere!")

    return {
        "naive_unique_freqs": float(len(unique_naive_freqs)),
        "max_naive_freq_err": max_naive_freq_err,
        "sfdr_sq_db": sfdr_sq_db,
        "mseq_offpeak": float(np.mean(off_peak)),
    }


# =============================================================================
# Experiment 2: 6x6 P300 Speller — RC vs. Checkerboard + Bayesian Dynamic Stopping
# =============================================================================
def generate_rc_schedule(n_rounds: int, rng: np.random.Generator) -> List[np.ndarray]:
    """
    Classic 6x6 Row-Column Speller: 12 flashes per round (6 rows + 6 cols), randomly permuted per round.
    """
    grid = np.arange(36).reshape(6, 6)
    base_groups = [grid[r, :].copy() for r in range(6)] + [grid[:, c].copy() for c in range(6)]
    flashes: List[np.ndarray] = []
    for _ in range(n_rounds):
        perm = rng.permutation(12)
        for idx in perm:
            flashes.append(base_groups[int(idx)])
    return flashes


def generate_cbp_schedule_6x6(n_rounds: int, rng: np.random.Generator) -> List[np.ndarray]:
    """
    6x6 Checkerboard Constrained Schedule (12 flashes/round of 6 cells each, identical flash rate to RC):
      - Partition 36 cells into 18 White ((r+c)%2 == 0) and 18 Black ((r+c)%2 == 1) cells -> ZERO orthogonal neighbors!
      - Balanced ternary codewords over 3 half-rounds guarantee deterministic pair separation while enforcing
        [3 White groups, 3 Black groups, 3 White groups, 3 Black groups, ...].
      - Minimum target-to-target flash lag is strictly >= 4 flashes (500 ms @ 125 ms SOA -> ZERO double-flashes!).
    """
    white_cells = np.array([r * 6 + c for r in range(6) for c in range(6) if (r + c) % 2 == 0])
    black_cells = np.array([r * 6 + c for r in range(6) for c in range(6) if (r + c) % 2 == 1])

    def build_three_partitions(cells_18: np.ndarray) -> List[List[np.ndarray]]:
        shuffled = cells_18[rng.permutation(18)]
        w = np.arange(18)
        b = w // 9
        u = (w // 3) % 3
        v = w % 3
        codes = [v, u, (b + u + v) % 3]
        partitions: List[List[np.ndarray]] = []
        for code in codes:
            groups = [shuffled[code == g] for g in rng.permutation(3)]
            partitions.append(groups)
        return partitions

    n_half_rounds = 2 * n_rounds
    white_parts: List[List[np.ndarray]] = []
    black_parts: List[List[np.ndarray]] = []
    while len(white_parts) < n_half_rounds:
        white_parts.extend(build_three_partitions(white_cells))
        black_parts.extend(build_three_partitions(black_cells))

    flashes: List[np.ndarray] = []
    for hr in range(n_half_rounds):
        flashes.extend(white_parts[hr])
        flashes.extend(black_parts[hr])
    return flashes


def audit_p300_schedule(
    schedule_fn,
    n_sequences: int,
    n_rounds: int,
    rng: np.random.Generator,
) -> Dict[str, float]:
    """
    Audit double-flash rate (consecutive lag == 1 or refractory lag <= 2) and orthogonal neighbor co-flashes.
    """
    target_cell = 14  # Row 2, Col 2 (interior cell with 4 orthogonal neighbors)
    r0, c0 = divmod(target_cell, 6)
    orth_neighbors = {
        (r0 - 1) * 6 + c0,
        (r0 + 1) * 6 + c0,
        r0 * 6 + (c0 - 1),
        r0 * 6 + (c0 + 1),
    }

    total_intervals = 0
    lag1_count = 0
    lag_le2_count = 0
    min_lag_observed = 999
    target_flashes_with_orth_neighbor = 0
    total_target_flashes = 0

    for _ in range(n_sequences):
        flashes = schedule_fn(n_rounds, rng)
        hit_positions = []
        for t_idx, grp in enumerate(flashes):
            grp_set = set(int(x) for x in grp)
            if target_cell in grp_set:
                hit_positions.append(t_idx)
                total_target_flashes += 1
                if len(grp_set.intersection(orth_neighbors)) > 0:
                    target_flashes_with_orth_neighbor += 1
        diffs = np.diff(hit_positions)
        total_intervals += len(diffs)
        lag1_count += int(np.sum(diffs == 1))
        lag_le2_count += int(np.sum(diffs <= 2))
        min_lag_observed = min(min_lag_observed, int(np.min(diffs)))

    return {
        "lag1_pct": 100.0 * lag1_count / total_intervals,
        "lag_le2_pct": 100.0 * lag_le2_count / total_intervals,
        "min_lag": float(min_lag_observed),
        "orth_coflash_pct": 100.0 * target_flashes_with_orth_neighbor / total_target_flashes,
    }


def simulate_p300_speller_trials(
    mode: str,
    dynamic_stopping: bool,
    n_trials: int = 2500,
    max_rounds: int = 10,
    p_stop_threshold: float = 0.95,
    soa_sec: float = 0.125,
    inter_char_pause_sec: float = 1.0,
    rng: np.random.Generator = None,
) -> Dict[str, float]:
    """
    Simulate realistic P300 ERP scalar classifier scores y_t ~ N(mu_eff, sigma^2) with:
      1) Refractory Double-Flash Attenuation (Attentional Blink): 55% loss at lag=1, 30% loss at lag=2.
      2) Spatial Adjacency Distraction: +0.30 * mu_1 false partial P300 when orthogonal neighbor flashes.
      3) Exact log-domain Bayesian Posterior updating + Dynamic Stopping at P_stop = 0.95.
    """
    if rng is None:
        rng = np.random.default_rng(2026)

    mu_1 = 1.35
    sigma = 1.0

    orth_map: List[set] = []
    for cell in range(36):
        r, c = divmod(cell, 6)
        nbrs = set()
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r + dr, c + dc
            if 0 <= nr < 6 and 0 <= nc < 6:
                nbrs.add(nr * 6 + nc)
        orth_map.append(nbrs)

    correct_count = 0
    rounds_used_list: List[int] = []

    for _ in range(n_trials):
        target = int(rng.integers(0, 36))
        target_nbrs = orth_map[target]
        flashes = (
            generate_rc_schedule(max_rounds, rng)
            if mode == "RC"
            else generate_cbp_schedule_6x6(max_rounds, rng)
        )

        log_post = np.full(36, -math.log(36.0), dtype=np.float64)
        last_target_flash_idx = -999
        chosen_rounds = max_rounds

        for rnd in range(max_rounds):
            for step in range(12):
                t_idx = rnd * 12 + step
                grp = flashes[t_idx]
                grp_set = set(int(x) for x in grp)

                if target in grp_set:
                    lag = t_idx - last_target_flash_idx
                    if lag == 1:
                        mean_resp = 0.45 * mu_1
                    elif lag == 2:
                        mean_resp = 0.70 * mu_1
                    else:
                        mean_resp = mu_1
                    last_target_flash_idx = t_idx
                elif len(grp_set.intersection(target_nbrs)) > 0:
                    mean_resp = 0.30 * mu_1
                else:
                    mean_resp = 0.0

                y_t = float(rng.normal(mean_resp, sigma))
                llr = (mu_1 * y_t - 0.5 * (mu_1 ** 2)) / (sigma ** 2)
                log_post[grp] += llr

            m_max = float(np.max(log_post))
            post = np.exp(log_post - m_max)
            post /= np.sum(post)
            log_post = np.log(np.maximum(post, 1e-300))

            if dynamic_stopping and float(np.max(post)) >= p_stop_threshold:
                chosen_rounds = rnd + 1
                break

        if int(np.argmax(log_post)) == target:
            correct_count += 1
        rounds_used_list.append(chosen_rounds)

    acc = correct_count / n_trials
    mean_rounds = float(np.mean(rounds_used_list))
    mean_selection_sec = mean_rounds * 12.0 * soa_sec + inter_char_pause_sec
    b_bits, itr_bpm = compute_wolpaw_itr(36, acc, mean_selection_sec)
    return {
        "acc": acc,
        "mean_rounds": mean_rounds,
        "mean_time_sec": mean_selection_sec,
        "b_bits": b_bits,
        "itr_bpm": itr_bpm,
    }


def run_experiment_2() -> Dict[str, float]:
    print("\n" + "=" * 80)
    print("EXP 2: 6x6 P300 Speller — RC vs. Checkerboard & Bayesian Dynamic Stopping")
    print("=" * 80)

    rng = np.random.default_rng(2026)
    rc_audit = audit_p300_schedule(generate_rc_schedule, n_sequences=3000, n_rounds=10, rng=rng)
    cbp_audit = audit_p300_schedule(generate_cbp_schedule_6x6, n_sequences=3000, n_rounds=10, rng=rng)

    print("[2A] Stimulus Schedule Biophysical Bug Audit (3,000 sequences x 10 rounds, SOA = 125 ms):")
    print(
        f"  - Classic Row-Column (RC) : Back-to-back Double Flash (lag=1) = {rc_audit['lag1_pct']:5.2f}% | "
        f"Refractory (lag<=2, <=250ms) = {rc_audit['lag_le2_pct']:5.2f}% | "
        f"Orthogonal Neighbor Co-Flash = {rc_audit['orth_coflash_pct']:6.2f}%"
    )
    print(
        f"  - Checkerboard (CBP)      : Back-to-back Double Flash (lag=1) = {cbp_audit['lag1_pct']:5.2f}% | "
        f"Refractory (lag<=2, <=250ms) = {cbp_audit['lag_le2_pct']:5.2f}% | "
        f"Orthogonal Neighbor Co-Flash = {cbp_audit['orth_coflash_pct']:6.2f}% (Min lag = {int(cbp_audit['min_lag'])} flashes)"
    )

    rng_sim = np.random.default_rng(202603)
    res_rc_fixed = simulate_p300_speller_trials("RC", dynamic_stopping=False, n_trials=2500, rng=rng_sim)
    res_cbp_fixed = simulate_p300_speller_trials("CBP", dynamic_stopping=False, n_trials=2500, rng=rng_sim)
    res_cbp_dyn = simulate_p300_speller_trials("CBP", dynamic_stopping=True, n_trials=2500, rng=rng_sim)

    print("\n[2B] Online Decoding & Bayesian Dynamic Stopping (2,500 Monte-Carlo Trials, P_stop = 0.95):")
    print("  Configuration                       | Accuracy | Avg Rounds | Avg Time (s) | Wolpaw ITR (bits/min)")
    print("  ------------------------------------+----------+------------+--------------+----------------------")
    for label, res in [
        ("1. RC Fixed (10 rounds)            ", res_rc_fixed),
        ("2. Checkerboard Fixed (10 rounds)  ", res_cbp_fixed),
        ("3. Checkerboard + Dynamic Stopping ", res_cbp_dyn),
    ]:
        print(
            f"  {label} |  {100.0*res['acc']:5.2f}%  |   {res['mean_rounds']:5.2f}    |    {res['mean_time_sec']:5.2f}     |     {res['itr_bpm']:6.2f}"
        )

    round_saving_pct = 100.0 * (1.0 - res_cbp_dyn["mean_rounds"] / res_cbp_fixed["mean_rounds"])
    itr_gain_vs_rc_pct = 100.0 * (res_cbp_dyn["itr_bpm"] / res_rc_fixed["itr_bpm"] - 1.0)
    print(
        f"  -> Summary: Dynamic Stopping cuts flash rounds by {round_saving_pct:.1f}% "
        f"and boosts online ITR by +{itr_gain_vs_rc_pct:.1f}% over Fixed RC!"
    )

    return {
        "rc_lag_le2_pct": rc_audit["lag_le2_pct"],
        "rc_fixed_acc": res_rc_fixed["acc"],
        "rc_fixed_itr": res_rc_fixed["itr_bpm"],
        "cbp_fixed_acc": res_cbp_fixed["acc"],
        "cbp_fixed_itr": res_cbp_fixed["itr_bpm"],
        "cbp_dyn_acc": res_cbp_dyn["acc"],
        "cbp_dyn_rounds": res_cbp_dyn["mean_rounds"],
        "cbp_dyn_itr": res_cbp_dyn["itr_bpm"],
    }


# =============================================================================
# Experiment 3: Closed-Loop ErrP Auto-Correction Markov Chain & Utility Analysis
# =============================================================================
def analytical_speller_utility(
    p_primary: float,
    n_alphabet_with_bs: int = 36,
    selection_time_sec: float = 2.50,
    use_errp: bool = False,
    errp_tpr: float = 0.85,
    errp_tnr: float = 0.85,
    errp_extra_overhead_sec: float = 0.0,
) -> Tuple[float, float, float]:
    """
    Exact Birth-Death Markov Chain utility formula (Dal Seno et al., 2010):
      - Manual Backspace Only: drift = 2*P - 1
      - Passive ErrP Auto-Undo: drift = P*TNR - (1 - P)*(1 - TPR)
        Note exact algebraic identity:
          drift_ErrP - drift_Manual = (1 - P)*TPR - P*FPR   (where FPR = 1 - TNR)
    Returns: (expected_selections_per_char, net_chars_per_min, utility_bits_per_min)
    """
    n_payload = n_alphabet_with_bs - 1
    bits_per_clean_char = math.log2(n_payload)
    t_step = selection_time_sec + (errp_extra_overhead_sec if use_errp else 0.0)

    if not use_errp:
        p_good = p_primary
        q_bad = 1.0 - p_primary
    else:
        p_good = p_primary * errp_tnr
        q_bad = (1.0 - p_primary) * (1.0 - errp_tpr)

    drift = p_good - q_bad
    if drift <= 1e-9:
        return float("inf"), 0.0, 0.0

    expected_steps = 1.0 / drift
    chars_per_min = 60.0 / (expected_steps * t_step)
    utility_bpm = chars_per_min * bits_per_clean_char
    return expected_steps, chars_per_min, utility_bpm


def monte_carlo_errp_speller(
    p_primary: float,
    n_target_chars: int = 50000,
    n_alphabet_with_bs: int = 36,
    selection_time_sec: float = 2.50,
    mode: str = "manual_bs",
    errp_tpr: float = 0.85,
    errp_tnr: float = 0.85,
    runner_up_confident_prob: float = 0.50,
    runner_up_precision: float = 0.78,
    rng: np.random.Generator = None,
) -> Tuple[float, float, float]:
    """
    Monte-Carlo closed-loop speller simulation across 50,000 committed clean characters:
      - 'manual_bs'      : No ErrP; user selects <Backspace> whenever error stack d > 0.
      - 'errp_undo'      : Passive ErrP auto-vetoes detected errors (TPR=85%, TNR=85%).
      - 'errp_hybrid_map': High-specificity ErrP (TPR=85%, TNR=92% along ROC) + Confidence-Gated
                           Top-2 Bayesian Substitution (Cruz et al., 2018): when ErrP detects an error
                           at d == 0 AND the runner-up posterior margin is confident (occurs on 50% of
                           primary errors, with 78% runner-up hit precision; on false alarms runner-up
                           margin rarely passes confidence gate, only 15% of false alarms), substitute
                           runner-up immediately; otherwise perform clean zero-cost auto-undo!
    """
    if rng is None:
        rng = np.random.default_rng(2026)

    n_payload = n_alphabet_with_bs - 1
    bits_per_clean_char = math.log2(n_payload)

    completed = 0
    total_selections = 0
    error_depth = 0
    max_cap_steps = n_target_chars * 200

    while completed < n_target_chars and total_selections < max_cap_steps:
        total_selections += 1
        primary_ok = bool(rng.random() < p_primary)

        if mode == "manual_bs":
            if error_depth == 0:
                if primary_ok:
                    completed += 1
                else:
                    error_depth += 1
            else:
                if primary_ok:
                    error_depth -= 1
                else:
                    error_depth += 1

        elif mode == "errp_undo":
            if primary_ok:
                if rng.random() < errp_tnr:
                    if error_depth == 0:
                        completed += 1
                    else:
                        error_depth -= 1
            else:
                if rng.random() >= errp_tpr:
                    error_depth += 1

        elif mode == "errp_hybrid_map":
            tpr_map = 0.85
            tnr_map = 0.92
            if error_depth == 0:
                if primary_ok:
                    if rng.random() < tnr_map:
                        completed += 1
                    else:
                        # False alarm: primary had high posterior margin, so runner-up rarely passes gate (15%)
                        if rng.random() < 0.15:
                            error_depth += 1
                        # else: clean auto-undo (state stays 0)
                else:
                    if rng.random() >= tpr_map:
                        error_depth += 1
                    else:
                        # Caught true error: check if runner-up passes posterior confidence gate
                        if rng.random() < runner_up_confident_prob:
                            if rng.random() < runner_up_precision:
                                completed += 1
                            else:
                                error_depth += 1
                        # else: clean auto-undo (state stays 0)
            else:
                if primary_ok:
                    if rng.random() < tnr_map:
                        error_depth -= 1
                else:
                    if rng.random() >= tpr_map:
                        error_depth += 1

    if completed < n_target_chars:
        return float("inf"), 0.0, 0.0

    avg_steps = total_selections / completed
    chars_per_min = 60.0 / (avg_steps * selection_time_sec)
    utility_bpm = chars_per_min * bits_per_clean_char
    return avg_steps, chars_per_min, utility_bpm


def run_experiment_3() -> Dict[str, float]:
    print("\n" + "=" * 80)
    print("EXP 3: Passive ErrP Closed-Loop Auto-Correction — Markov Theory & Monte-Carlo")
    print("=" * 80)

    rng = np.random.default_rng(2026)
    p_base = 0.75
    errp_tpr = 0.85
    errp_tnr = 0.85
    t_sel = 2.50

    steps_no_th, _, util_no_th = analytical_speller_utility(
        p_base, selection_time_sec=t_sel, use_errp=False
    )
    steps_er_th, _, util_er_th = analytical_speller_utility(
        p_base, selection_time_sec=t_sel, use_errp=True, errp_tpr=errp_tpr, errp_tnr=errp_tnr
    )

    steps_no_mc, cpm_no_mc, util_no_mc = monte_carlo_errp_speller(
        p_base, mode="manual_bs", selection_time_sec=t_sel, rng=rng
    )
    steps_er_mc, cpm_er_mc, util_er_mc = monte_carlo_errp_speller(
        p_base, mode="errp_undo", errp_tpr=errp_tpr, errp_tnr=errp_tnr, selection_time_sec=t_sel, rng=rng
    )
    steps_ru_mc, cpm_ru_mc, util_ru_mc = monte_carlo_errp_speller(
        p_base, mode="errp_hybrid_map", selection_time_sec=t_sel, rng=rng
    )

    _, raw_wolpaw_itr = compute_wolpaw_itr(36, p_base, t_sel)

    print(f"[3A] Primary BCI Accuracy P = {p_base*100:.1f}%, N = 36 (35 chars + <BS>), T_sel = {t_sel:.2f} s")
    print(f"     Symmetric ErrP Detector: Sensitivity (TPR) = {errp_tpr*100:.1f}%, Specificity (TNR) = {errp_tnr*100:.1f}%")
    print(f"     (Note: Uncorrected Wolpaw ITR claims {raw_wolpaw_itr:.2f} bits/min, ignoring 25% uncorrected typos!)")
    print("  System Mode                             | Steps/Char (Theory / MC) | Net Chars/min | Effective Utility (bits/min)")
    print("  ----------------------------------------+--------------------------+---------------+-----------------------------")
    print(
        f"  1. Manual <Backspace> Only              |   {steps_no_th:5.3f}  /  {steps_no_mc:5.3f}        |     {cpm_no_mc:5.2f}     |        {util_no_mc:6.2f} (Theory {util_no_th:5.2f})"
    )
    print(
        f"  2. Passive ErrP Auto-Undo (85%/85%)     |   {steps_er_th:5.3f}  /  {steps_er_mc:5.3f}        |     {cpm_er_mc:5.2f}     |        {util_er_mc:6.2f} (+{100*(util_er_mc/util_no_mc - 1):.1f}%)"
    )
    print(
        f"  3. Bayesian ErrP + Top-2 Gated Sub      |     N/A  /  {steps_ru_mc:5.3f}        |     {cpm_ru_mc:5.2f}     |        {util_ru_mc:6.2f} (+{100*(util_ru_mc/util_no_mc - 1):.1f}%)"
    )

    print("\n[3B] Regime Sweep & Break-Even Theorem Verification: Delta_drift = (1-P)*TPR - P*FPR (TPR=85%, FPR=15%):")
    print("  Primary Acc P | Manual <BS> Steps/Char | Manual Utility | ErrP Auto-Undo Steps/Char | ErrP Utility | Relative Gain")
    print("  --------------+------------------------+----------------+---------------------------+--------------+--------------")
    for p_val in [0.45, 0.55, 0.65, 0.75, 0.85, 0.90]:
        s_m, _, u_m = analytical_speller_utility(p_val, selection_time_sec=t_sel, use_errp=False)
        s_e, _, u_e = analytical_speller_utility(
            p_val, selection_time_sec=t_sel, use_errp=True, errp_tpr=errp_tpr, errp_tnr=errp_tnr
        )
        s_m_str = "  INF (Dead)" if math.isinf(s_m) else f"   {s_m:6.3f}   "
        if u_m == 0.0 and u_e > 0.0:
            gain_str = "RESCUED (0 -> +)"
        else:
            rel = 100.0 * (u_e / u_m - 1.0)
            gain_str = f"  {rel:+6.1f}%"
        print(
            f"      {p_val*100:4.1f}%     |      {s_m_str}      |   {u_m:6.2f} bpm   |          {s_e:6.3f}           |  {u_e:6.2f} bpm  | {gain_str}"
        )

    return {
        "util_manual": util_no_mc,
        "util_errp_undo": util_er_mc,
        "util_errp_ru": util_ru_mc,
    }


def maybe_generate_plots() -> None:
    """Optional matplotlib figure generation if available in user's local venv."""
    try:
        import os
        import matplotlib.pyplot as plt

        stim_sin, freqs, _ = generate_jfpm_40_targets(60.0, 1.0)
        m_seq = generate_lfsr_m_sequence_31()
        L = len(m_seq)
        taus = np.arange(-15, 16)
        autocorr = [float(np.dot(m_seq, np.roll(m_seq, int(t)))) / L for t in taus]

        fig, axes = plt.subplots(1, 3, figsize=(15, 4.2))
        t_ms = np.arange(60) / 60.0 * 1000.0
        axes[0].plot(t_ms, stim_sin[12], "o-", label=f"f={freqs[12]:.1f} Hz (Sampled Sin)")
        axes[0].set_title("Exp 1A: 60 Hz Sampled Sinusoidal Stimulus")
        axes[0].set_xlabel("Time (ms)")
        axes[0].set_ylabel("Normalized Luminance")
        axes[0].legend()

        axes[1].stem(taus, autocorr)
        axes[1].axhline(-1.0 / 31.0, color="r", linestyle="--", label="-1/31")
        axes[1].set_title("Exp 1B: 31-Bit m-Sequence Autocorrelation")
        axes[1].set_xlabel("Lag tau (frames)")
        axes[1].legend()

        ps = np.linspace(0.40, 0.95, 56)
        u_man = [analytical_speller_utility(float(p), use_errp=False)[2] for p in ps]
        u_err = [analytical_speller_utility(float(p), use_errp=True)[2] for p in ps]
        axes[2].plot(ps * 100, u_man, label="Manual <Backspace>")
        axes[2].plot(ps * 100, u_err, label="Passive ErrP Auto-Undo (85%/85%)")
        axes[2].set_title("Exp 3: Effective Speller Utility vs. Primary Acc")
        axes[2].set_xlabel("Primary Classifier Accuracy (%)")
        axes[2].set_ylabel("Net Utility (bits/min)")
        axes[2].legend()

        fig.tight_layout()
        out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "week03_lab_results.png")
        fig.savefig(out_path, dpi=160)
        plt.close(fig)
        print(f"\n[Optional Plot] Saved figure to: {out_path}")
    except ImportError:
        pass


def main() -> None:
    run_experiment_1()
    run_experiment_2()
    run_experiment_3()
    maybe_generate_plots()
    print("\n" + "=" * 80)
    print("ALL WEEK 03 PARADIGM SIMULATIONS COMPLETED SUCCESSFULLY (EXIT CODE 0).")
    print("=" * 80)


if __name__ == "__main__":
    main()
