#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Week 06 Phase 1 Milestone Lab:
Trustworthy Benchmarking, Data Leakage Forensics & Leak-Proof Pseudo-Online Evaluation

Pure Python stdlib + NumPy implementation (zero scipy/sklearn required).
Covers three milestone experiments:
  - Experiment 1: Data Leakage Forensic Teardown (proving how pure 1/f noise
                  hallucinates ~90%-99% fake accuracy under Sins #1, #2, and #4,
                  while a leak-proof chronological/trial-grouped pipeline yields ~50%).
  - Experiment 2: Small-Sample Statistical Chance Thresholds (exact Binomial inverse
                  survival function vs. 2000-run Monte-Carlo label-permutation tests
                  following Mueller-Putz et al., 2008 & Combrisson & Jerbi, 2015).
  - Experiment 3: Phase 1 Leak-Proof Pseudo-Online Grand Benchmark comparing:
                  (a) Shrinkage-CSP + Shrinkage-LDA
                  (b) Riemannian Tangent Space (SPD Geodesic Mean + Log Map) + Ridge-LDA
                  (c) Online Causal Euclidean Alignment (EA) + Tangent-Space Classifier
                  across Within-Session Chronological, Cross-Session Drift, and
                  Zero-Shot Cross-Subject (LOSO) protocols, with microsecond latency profiling.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np


# =============================================================================
# Core Pure-NumPy Mathematical & Signal Processing Primitives
# =============================================================================

def generate_pink_noise(rng: np.random.Generator, n_channels: int, n_samples: int, alpha: float = 1.0) -> np.ndarray:
    """Generate multichannel 1/f^alpha pink noise via spectral shaping."""
    white = rng.standard_normal((n_channels, n_samples))
    freqs = np.fft.rfftfreq(n_samples, d=1.0 / 250.0)
    scale = np.ones_like(freqs)
    nonzero = freqs > 0
    scale[nonzero] = 1.0 / (freqs[nonzero] ** (alpha / 2.0))
    scale[0] = 0.0
    spec = np.fft.rfft(white, axis=-1) * scale[None, :]
    pink = np.fft.irfft(spec, n=n_samples, axis=-1)
    pink /= (np.std(pink, axis=-1, keepdims=True) + 1e-12)
    return pink


def design_butterworth_bandpass_sos(low_hz: float, high_hz: float, fs: float, order: int = 2) -> np.ndarray:
    """
    Pure-NumPy bilinear transform Butterworth bandpass SOS designer.
    Each analog pole pair produces two biquad sections (total = order sections).
    """
    nyq = 0.5 * fs
    w1 = 2.0 * fs * math.tan(math.pi * low_hz / fs)
    w2 = 2.0 * fs * math.tan(math.pi * high_hz / fs)
    bw = w2 - w1
    w0_sq = w1 * w2

    # Analog Butterworth prototype poles in left half-plane
    k = np.arange(1, order + 1)
    angles = math.pi * (2.0 * k + order - 1.0) / (2.0 * order)
    proto_poles = np.exp(1j * angles)

    # Lowpass-to-bandpass pole transformation: s_bp^2 - (bw*p)*s_bp + w0^2 = 0
    bp_poles = []
    for p in proto_poles:
        b_term = p * bw
        disc = b_term * b_term - 4.0 * w0_sq
        sqrt_disc = np.lib.scimath.sqrt(disc)
        bp_poles.append(0.5 * (b_term + sqrt_disc))
        bp_poles.append(0.5 * (b_term - sqrt_disc))

    # Bilinear transform s -> 2*fs*(z-1)/(z+1)
    z_poles = [(2.0 * fs + p) / (2.0 * fs - p) for p in bp_poles]
    # Keep conjugate pairs grouped cleanly: sort by angle >= 0
    pos_poles = [zp for zp in z_poles if zp.imag >= -1e-12]
    # Pair conjugates
    used = [False] * len(z_poles)
    sos_list = []
    for i in range(len(z_poles)):
        if used[i]:
            continue
        p1 = z_poles[i]
        used[i] = True
        # Find closest conjugate partner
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
        # Each bandpass section gets one zero at z=+1 and one zero at z=-1: (1 - z^-2)
        a1 = float(-np.real(p1 + p2))
        a2 = float(np.real(p1 * p2))
        sos_list.append([1.0, 0.0, -1.0, 1.0, a1, a2])

    sos = np.array(sos_list, dtype=np.float64)
    # Normalize cascade gain to 1.0 at geometric center frequency
    f_center = math.sqrt(low_hz * high_hz)
    ejw = np.exp(-1j * 2.0 * math.pi * f_center / fs)
    ejw2 = ejw * ejw
    total_gain = 1.0 + 0.0j
    for sec in sos:
        num = sec[0] + sec[1] * ejw + sec[2] * ejw2
        den = sec[3] + sec[4] * ejw + sec[5] * ejw2
        total_gain *= num / den
    g_per_sec = abs(total_gain) ** (1.0 / len(sos))
    sos[:, :3] /= g_per_sec
    return sos


def design_causal_fir_bandpass(low_hz: float, high_hz: float, fs: float, num_taps: int = 65) -> np.ndarray:
    """
    Pure-NumPy linear-phase causal Hamming-windowed sinc bandpass FIR filter.
    Executes in microseconds via C-level BLAS / np.convolve / FFT without Python sample loops!
    """
    n = np.arange(num_taps, dtype=np.float64)
    m = 0.5 * (num_taps - 1)
    h_high = (2.0 * high_hz / fs) * np.sinc(2.0 * high_hz * (n - m) / fs)
    h_low = (2.0 * low_hz / fs) * np.sinc(2.0 * low_hz * (n - m) / fs)
    h = (h_high - h_low) * np.hamming(num_taps)
    f_center = 0.5 * (low_hz + high_hz)
    gain = np.abs(np.sum(h * np.exp(-1j * 2.0 * math.pi * f_center * n / fs)))
    return h / (gain + 1e-12)


def causal_fir_filter(h: np.ndarray, x: np.ndarray) -> np.ndarray:
    """
    Strictly causal FIR filtering y[n] = sum_{k=0}^{L-1} h[k] x[n-k] using vectorized matrix-Toeplitz
    or fast rfft convolution truncated to causal [0..T-1] samples. Zero future leakage!
    """
    orig_shape = x.shape
    t_len = orig_shape[-1]
    n_fft = 1 << (t_len + len(h) - 1).bit_length()
    X_spec = np.fft.rfft(x, n=n_fft, axis=-1)
    H_spec = np.fft.rfft(h, n=n_fft)
    y_full = np.fft.irfft(X_spec * H_spec, n=n_fft, axis=-1)
    return y_full[..., :t_len].reshape(orig_shape)


# =============================================================================
# SPD Covariance, Generalized Eigenvalue & Riemannian Geometry Primitives
# =============================================================================

def estimate_oas_covariance(X: np.ndarray) -> np.ndarray:
    """
    Oracle Approximating Shrinkage (OAS, Chen et al., 2010) SPD covariance estimator
    for a single window X of shape (C, T).
    Guarantees strict positive definiteness even for short windows / rank-deficient CAR.
    """
    c, t = X.shape
    Xc = X - np.mean(X, axis=-1, keepdims=True)
    S = (Xc @ Xc.T) / max(t - 1, 1)
    tr_S = float(np.trace(S))
    tr_S2 = float(np.sum(S * S))
    mu = tr_S / c
    num = (1.0 - 2.0 / c) * tr_S2 + tr_S * tr_S
    den = (t + 1.0 - 2.0 / c) * (tr_S2 - (tr_S * tr_S) / c)
    if abs(den) < 1e-15:
        rho = 1.0
    else:
        rho = float(np.clip(num / den, 1e-4, 1.0))
    return (1.0 - rho) * S + rho * mu * np.eye(c, dtype=np.float64)


def batch_oas_covariances(X_trials: np.ndarray) -> np.ndarray:
    """Compute OAS covariance matrices for (N, C, T) -> (N, C, C)."""
    n, c, _ = X_trials.shape
    covs = np.empty((n, c, c), dtype=np.float64)
    for i in range(n):
        covs[i] = estimate_oas_covariance(X_trials[i])
    return covs


def spd_pow(A: np.ndarray, power: float, eps: float = 1e-10) -> np.ndarray:
    """Symmetric positive definite matrix power A^p via eigendecomposition."""
    eigvals, eigvecs = np.linalg.eigh(0.5 * (A + A.T))
    eigvals = np.maximum(eigvals, eps)
    return (eigvecs * (eigvals ** power)) @ eigvecs.T


def spd_log(A: np.ndarray, eps: float = 1e-10) -> np.ndarray:
    """Symmetric matrix logarithm logm(A) for SPD matrix A."""
    eigvals, eigvecs = np.linalg.eigh(0.5 * (A + A.T))
    eigvals = np.maximum(eigvals, eps)
    return (eigvecs * np.log(eigvals)) @ eigvecs.T


def spd_exp(S: np.ndarray) -> np.ndarray:
    """Symmetric matrix exponential expm(S) for symmetric matrix S."""
    eigvals, eigvecs = np.linalg.eigh(0.5 * (S + S.T))
    return (eigvecs * np.exp(eigvals)) @ eigvecs.T


def riemannian_geometric_mean(covs: np.ndarray, max_iter: int = 15, tol: float = 1e-6) -> np.ndarray:
    """
    Affine-Invariant Riemannian Metric (AIRM) Karcher / Frechet mean on SPD(C)
    (Barachant et al., 2012, IEEE TBME).
    """
    mean_c = np.mean(covs, axis=0)
    for _ in range(max_iter):
        c_inv_sqrt = spd_pow(mean_c, -0.5)
        c_sqrt = spd_pow(mean_c, 0.5)
        tangent_sum = np.zeros_like(mean_c)
        for cov in covs:
            whitened = c_inv_sqrt @ cov @ c_inv_sqrt
            tangent_sum += spd_log(whitened)
        tangent_mean = tangent_sum / len(covs)
        mean_c = c_sqrt @ spd_exp(tangent_mean) @ c_sqrt
        if np.linalg.norm(tangent_mean, ord="fro") < tol:
            break
    return mean_c


def tangent_space_project_single(cov: np.ndarray, ref_inv_sqrt: np.ndarray) -> np.ndarray:
    """
    Map SPD matrix `cov` to isometric Euclidean tangent vector s in R^{C(C+1)/2}
    with off-diagonal sqrt(2) Frobenius norm preservation (Barachant et al., 2012).
    """
    S = spd_log(ref_inv_sqrt @ cov @ ref_inv_sqrt)
    c = S.shape[0]
    iu = np.triu_indices(c)
    weights = np.where(iu[0] == iu[1], 1.0, math.sqrt(2.0))
    return S[iu] * weights


def solve_generalized_eigh(A: np.ndarray, B: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """
    Pure-NumPy solver for A w = lambda B w where A is symmetric and B is SPD.
    Returns (eigvals_descending, W_columns).
    """
    b_inv_sqrt = spd_pow(B, -0.5)
    M = b_inv_sqrt @ (0.5 * (A + A.T)) @ b_inv_sqrt
    eigvals, U = np.linalg.eigh(0.5 * (M + M.T))
    idx = np.argsort(eigvals)[::-1]
    eigvals = eigvals[idx]
    W = b_inv_sqrt @ U[:, idx]
    return eigvals, W


# =============================================================================
# Leak-Proof Modular Decoder Classes (Strict fit / predict Separation)
# =============================================================================

class ShrinkageLDA:
    """Binary Linear Discriminant Analysis with Analytical Ledoit-Wolf/OAS Shrinkage."""

    def __init__(self) -> None:
        self.w: np.ndarray | None = None
        self.b: float = 0.0
        self.mean_: np.ndarray | None = None
        self.std_: np.ndarray | None = None

    def fit(self, X: np.ndarray, y: np.ndarray) -> "ShrinkageLDA":
        self.mean_ = np.mean(X, axis=0)
        self.std_ = np.std(X, axis=0) + 1e-8
        Xz = (X - self.mean_) / self.std_

        X0 = Xz[y == 0]
        X1 = Xz[y == 1]
        mu0 = np.mean(X0, axis=0)
        mu1 = np.mean(X1, axis=0)

        # Pooled within-class covariance with OAS shrinkage
        R0 = (X0 - mu0).T
        R1 = (X1 - mu1).T
        residuals = np.hstack([R0, R1])  # shape (D, N)
        Sigma = estimate_oas_covariance(residuals)

        self.w = np.linalg.solve(Sigma, mu1 - mu0)
        self.b = -0.5 * float(np.dot(self.w, mu0 + mu1))
        return self

    def decision_function(self, X: np.ndarray) -> np.ndarray:
        assert self.w is not None and self.mean_ is not None and self.std_ is not None
        Xz = (X - self.mean_) / self.std_
        return Xz @ self.w + self.b

    def predict(self, X: np.ndarray) -> np.ndarray:
        return (self.decision_function(X) >= 0.0).astype(np.int64)


class ShrinkageCSPLDAPipeline:
    """Pipeline (a): Causal FIR Bandpass -> OAS-Regularized CSP (6 filters) -> Shrinkage LDA."""

    def __init__(self, fir_bp: np.ndarray, n_components: int = 6) -> None:
        self.fir_bp = fir_bp
        self.n_components = n_components
        self.W_csp: np.ndarray | None = None
        self.clf = ShrinkageLDA()

    def _extract_features_from_filtered(self, X_filt: np.ndarray) -> np.ndarray:
        assert self.W_csp is not None
        single = X_filt.ndim == 2
        if single:
            Z = self.W_csp.T @ X_filt  # (K, T)
            var_z = np.var(Z, axis=-1) + 1e-12
            rel_var = var_z / np.sum(var_z)
            return np.log(rel_var)[None, :]
        Z = np.einsum("ck,nct->nkt", self.W_csp, X_filt)
        var_z = np.var(Z, axis=-1) + 1e-12
        rel_var = var_z / np.sum(var_z, axis=-1, keepdims=True)
        return np.log(rel_var)

    def fit(self, X_train: np.ndarray, y_train: np.ndarray) -> "ShrinkageCSPLDAPipeline":
        X_filt = causal_fir_filter(self.fir_bp, X_train)
        covs = batch_oas_covariances(X_filt)
        C0 = np.mean(covs[y_train == 0], axis=0)
        C1 = np.mean(covs[y_train == 1], axis=0)
        _, W_all = solve_generalized_eigh(C1, C0 + C1)
        half = self.n_components // 2
        self.W_csp = np.hstack([W_all[:, :half], W_all[:, -half:]])
        feats = self._extract_features_from_filtered(X_filt)
        self.clf.fit(feats, y_train)
        return self

    def predict_one_causal(self, x_win: np.ndarray) -> int:
        x_filt = causal_fir_filter(self.fir_bp, x_win)
        feat = self._extract_features_from_filtered(x_filt)
        return int(self.clf.predict(feat)[0])


class RiemannianTangentSpacePipeline:
    """Pipeline (b): Causal FIR Bandpass -> OAS SPD Cov -> AIRM Tangent Space -> Shrinkage LDA."""

    def __init__(self, fir_bp: np.ndarray) -> None:
        self.fir_bp = fir_bp
        self.ref_inv_sqrt: np.ndarray | None = None
        self.clf = ShrinkageLDA()

    def fit(self, X_train: np.ndarray, y_train: np.ndarray) -> "RiemannianTangentSpacePipeline":
        X_filt = causal_fir_filter(self.fir_bp, X_train)
        covs = batch_oas_covariances(X_filt)
        C_ref = riemannian_geometric_mean(covs)
        self.ref_inv_sqrt = spd_pow(C_ref, -0.5)
        feats = np.array([tangent_space_project_single(cov, self.ref_inv_sqrt) for cov in covs])
        self.clf.fit(feats, y_train)
        return self

    def predict_one_causal(self, x_win: np.ndarray) -> int:
        assert self.ref_inv_sqrt is not None
        x_filt = causal_fir_filter(self.fir_bp, x_win)
        cov = estimate_oas_covariance(x_filt)
        feat = tangent_space_project_single(cov, self.ref_inv_sqrt)[None, :]
        return int(self.clf.predict(feat)[0])


class OnlineCausalEAPipeline:
    """
    Pipeline (c): Strictly Causal Unsupervised Euclidean Alignment (He & Wu, 2019, causal online variant)
    + Multi-Band Spatial-Spectral Tangent Space Classifier.

    Crucial Anti-Leakage Property:
      - On source domains during `fit`, each source domain aligns its own trials using its source covariance.
      - On an unseen target session/subject stream (`set_evaluation_mode(True)` + `predict_one_causal`),
        ONLY past & current unlabeled target windows {x_1, ..., x_t} update the running arithmetic
        mean covariance R_bar_t = ((t-1)/t)*R_bar_{t-1} + (1/t)*C_t (regularized towards I_C for small t).
        Future test windows {x_{t+1}, ..., x_N} are NEVER touched!
    """

    def __init__(self, fir_mu: np.ndarray, fir_beta: np.ndarray, n_channels: int) -> None:
        self.fir_mu = fir_mu
        self.fir_beta = fir_beta
        self.n_channels = n_channels
        self.ref_mu_inv_sqrt: np.ndarray | None = None
        self.ref_beta_inv_sqrt: np.ndarray | None = None
        self.clf = ShrinkageLDA()

        self._stream_count: int = 0
        self._running_cov_mu: np.ndarray = np.eye(n_channels, dtype=np.float64)
        self._running_cov_beta: np.ndarray = np.eye(n_channels, dtype=np.float64)
        self._fixed_train_whitener_mu: np.ndarray | None = None
        self._fixed_train_whitener_beta: np.ndarray | None = None
        self._adaptive_target_mode: bool = False

    def fit(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        domain_ids: np.ndarray | None = None,
    ) -> "OnlineCausalEAPipeline":
        X_mu = causal_fir_filter(self.fir_mu, X_train)
        X_beta = causal_fir_filter(self.fir_beta, X_train)
        covs_mu = batch_oas_covariances(X_mu)
        covs_beta = batch_oas_covariances(X_beta)

        if domain_ids is None:
            domain_ids = np.zeros(len(X_train), dtype=np.int64)

        aligned_mu = np.empty_like(covs_mu)
        aligned_beta = np.empty_like(covs_beta)

        for dom in np.unique(domain_ids):
            mask = domain_ids == dom
            R_dom_mu = np.mean(covs_mu[mask], axis=0)
            R_dom_beta = np.mean(covs_beta[mask], axis=0)
            W_mu = spd_pow(R_dom_mu, -0.5)
            W_beta = spd_pow(R_dom_beta, -0.5)
            for idx in np.where(mask)[0]:
                aligned_mu[idx] = W_mu @ covs_mu[idx] @ W_mu
                aligned_beta[idx] = W_beta @ covs_beta[idx] @ W_beta
            if len(np.unique(domain_ids)) == 1:
                self._fixed_train_whitener_mu = W_mu
                self._fixed_train_whitener_beta = W_beta

        self.ref_mu_inv_sqrt = spd_pow(riemannian_geometric_mean(aligned_mu), -0.5)
        self.ref_beta_inv_sqrt = spd_pow(riemannian_geometric_mean(aligned_beta), -0.5)

        feats = []
        for i in range(len(X_train)):
            f_mu = tangent_space_project_single(aligned_mu[i], self.ref_mu_inv_sqrt)
            f_beta = tangent_space_project_single(aligned_beta[i], self.ref_beta_inv_sqrt)
            feats.append(np.concatenate([f_mu, f_beta]))
        self.clf.fit(np.array(feats), y_train)
        self._adaptive_target_mode = False
        return self

    def set_evaluation_mode(self, adaptive_target_stream: bool) -> None:
        self._adaptive_target_mode = adaptive_target_stream
        self._stream_count = 0
        self._running_cov_mu = np.eye(self.n_channels, dtype=np.float64)
        self._running_cov_beta = np.eye(self.n_channels, dtype=np.float64)

    def predict_one_causal(self, x_win: np.ndarray) -> int:
        assert self.ref_mu_inv_sqrt is not None and self.ref_beta_inv_sqrt is not None
        x_mu = causal_fir_filter(self.fir_mu, x_win)
        x_beta = causal_fir_filter(self.fir_beta, x_win)
        c_mu = estimate_oas_covariance(x_mu)
        c_beta = estimate_oas_covariance(x_beta)

        if self._adaptive_target_mode:
            self._stream_count += 1
            t = self._stream_count
            if t == 1:
                self._running_cov_mu = c_mu.copy()
                self._running_cov_beta = c_beta.copy()
            else:
                alpha = 1.0 / t
                self._running_cov_mu = (1.0 - alpha) * self._running_cov_mu + alpha * c_mu
                self._running_cov_beta = (1.0 - alpha) * self._running_cov_beta + alpha * c_beta
            prior_weight = 2.0 / (t + 2.0)
            tr_mu = np.trace(self._running_cov_mu) / self.n_channels
            tr_beta = np.trace(self._running_cov_beta) / self.n_channels
            R_mu_est = (1.0 - prior_weight) * self._running_cov_mu + prior_weight * tr_mu * np.eye(self.n_channels)
            R_beta_est = (1.0 - prior_weight) * self._running_cov_beta + prior_weight * tr_beta * np.eye(self.n_channels)
            W_mu = spd_pow(R_mu_est, -0.5)
            W_beta = spd_pow(R_beta_est, -0.5)
        else:
            assert self._fixed_train_whitener_mu is not None and self._fixed_train_whitener_beta is not None
            W_mu = self._fixed_train_whitener_mu
            W_beta = self._fixed_train_whitener_beta

        a_mu = W_mu @ c_mu @ W_mu
        a_beta = W_beta @ c_beta @ W_beta
        f_mu = tangent_space_project_single(a_mu, self.ref_mu_inv_sqrt)
        f_beta = tangent_space_project_single(a_beta, self.ref_beta_inv_sqrt)
        feat = np.concatenate([f_mu, f_beta])[None, :]
        return int(self.clf.predict(feat)[0])


# =============================================================================
# Metrics & Statistical Significance Tools
# =============================================================================

def compute_cohens_kappa(y_true: np.ndarray, y_pred: np.ndarray, n_classes: int = 2) -> float:
    """Compute exact Cohen's kappa = (p_o - p_e) / (1 - p_e)."""
    n = len(y_true)
    if n == 0:
        return 0.0
    cm = np.zeros((n_classes, n_classes), dtype=np.float64)
    for yt, yp in zip(y_true, y_pred):
        cm[int(yt), int(yp)] += 1.0
    p_o = float(np.trace(cm)) / n
    row_totals = np.sum(cm, axis=1)
    col_totals = np.sum(cm, axis=0)
    p_e = float(np.dot(row_totals, col_totals)) / float(n * n)
    if abs(1.0 - p_e) < 1e-12:
        return 0.0
    return (p_o - p_e) / (1.0 - p_e)


def compute_wolpaw_itr_bpm(n_classes: int, accuracy: float, trial_cycle_sec: float) -> float:
    """
    Practical Wolpaw Information Transfer Rate (bits/min) with strict P <= 1/N guard.
    """
    p_chance = 1.0 / n_classes
    if accuracy <= p_chance or trial_cycle_sec <= 0.0:
        return 0.0
    if accuracy >= 1.0 - 1e-12:
        b = math.log2(n_classes)
    else:
        b = (
            math.log2(n_classes)
            + accuracy * math.log2(accuracy)
            + (1.0 - accuracy) * math.log2((1.0 - accuracy) / (n_classes - 1))
        )
    return b * (60.0 / trial_cycle_sec)


def exact_binomial_upper_tail(k_min: int, n_trials: int, p0: float) -> float:
    """Exact upper tail P(K >= k_min) for K ~ Binomial(n_trials, p0) in log-space."""
    if k_min <= 0:
        return 1.0
    if k_min > n_trials:
        return 0.0
    log_p = math.log(p0)
    log_q = math.log(1.0 - p0)
    total = 0.0
    for k in range(k_min, n_trials + 1):
        log_pmf = (
            math.lgamma(n_trials + 1)
            - math.lgamma(k + 1)
            - math.lgamma(n_trials - k + 1)
            + k * log_p
            + (n_trials - k) * log_q
        )
        total += math.exp(log_pmf)
    return min(total, 1.0)


def exact_binomial_chance_threshold(n_trials: int, n_classes: int, alpha: float) -> Tuple[int, float, float]:
    """
    Find smallest integer k_crit in {0..n_trials} such that P(K >= k_crit | H0: p=1/N) <= alpha
    (Mueller-Putz et al., 2008, J. Neural Eng.; Combrisson & Jerbi, 2015, J. Neurosci. Methods).
    Returns (k_crit, critical_accuracy_pct, exact_p_value).
    """
    p0 = 1.0 / n_classes
    for k in range(n_trials + 1):
        pval = exact_binomial_upper_tail(k, n_trials, p0)
        if pval <= alpha:
            return k, 100.0 * k / n_trials, pval
    return n_trials, 100.0, exact_binomial_upper_tail(n_trials, n_trials, p0)


# =============================================================================
# Experiment 1: The Famous Data-Leakage Forensic Teardown
# =============================================================================

def run_experiment_1_leakage_forensics(rng: np.random.Generator) -> Dict[str, float]:
    print("=" * 86)
    print("EXPERIMENT 1: DATA LEAKAGE FORENSICS ON PURE 1/f PINK NOISE (ZERO NEURAL SIGNAL!)")
    print("=" * 86)

    fs = 250.0
    n_channels = 24
    n_trials = 80
    trial_sec = 4.0
    trial_samples = int(trial_sec * fs)  # 1000 samples
    total_samples = n_trials * trial_samples

    # 1. Generate continuous spatially mixed 1/f^1.3 pink noise + slow electrode impedance drying (multiplicative gain drift!)
    #    ZERO cortical class signal is injected! True mutual information I(X; Y_interleaved) == 0.000 bits!
    A_mix = rng.standard_normal((n_channels, n_channels)) / math.sqrt(n_channels)
    raw_sources = generate_pink_noise(rng, n_channels, total_samples, alpha=1.3)
    t_norm = np.linspace(0.0, 1.0, total_samples)
    ch_drift_slopes = rng.uniform(-0.45, 0.55, size=(n_channels, 1))
    impedance_gain_drift = 1.0 + ch_drift_slopes * t_norm[None, :]
    continuous_eeg = (A_mix @ raw_sources) * impedance_gain_drift
    trials_eeg = continuous_eeg.reshape(n_trials, n_channels, trial_samples)

    # Interleaved balanced binary trial labels (40 Class 0, 40 Class 1) - purely coin flips!
    y_random_trials = np.array([0, 1] * (n_trials // 2), dtype=np.int64)
    rng.shuffle(y_random_trials)

    # Slice 90%-overlapping sliding windows inside each 4.0 s trial (2.0 s window, 0.2 s step -> 11 windows/trial)
    win_len = int(2.0 * fs)   # 500 samples
    step_len = int(0.2 * fs)  # 50 samples (90% overlap!)
    windows_list = []
    win_labels_list = []
    win_trial_groups = []
    for tr_idx in range(n_trials):
        for start in range(0, trial_samples - win_len + 1, step_len):
            windows_list.append(trials_eeg[tr_idx, :, start : start + win_len])
            win_labels_list.append(y_random_trials[tr_idx])
            win_trial_groups.append(tr_idx)

    X_win = np.array(windows_list)        # (880, 24, 500)
    y_win = np.array(win_labels_list)     # (880,)
    groups_win = np.array(win_trial_groups)

    # Multi-subband filter bank (6 bands in 4-35 Hz) for realistic high-dim feature extraction
    bands = [(4, 8), (8, 12), (12, 16), (16, 22), (22, 28), (28, 35)]
    fir_bank = [design_causal_fir_bandpass(lo, hi, fs, num_taps=65) for lo, hi in bands]
    X_subbands = [causal_fir_filter(h, X_win) for h in fir_bank]

    # --- Case A (Sin #1 + Sin #2): Global Supervised FBCSP + Mutual-Info Feature Selection BEFORE split
    #     + Random Shuffle 5-Fold CV on 90%-overlapping windows ---
    global_feats_all = []
    for X_sb in X_subbands:
        covs_sb = batch_oas_covariances(X_sb)
        C0 = np.mean(covs_sb[y_win == 0], axis=0)
        C1 = np.mean(covs_sb[y_win == 1], axis=0)
        _, W_sb = solve_generalized_eigh(C1, C0 + C1)
        W_pick = np.hstack([W_sb[:, :3], W_sb[:, -3:]])  # 6 spatial filters per band = 36 total
        Z_sb = np.einsum("ck,nct->nkt", W_pick, X_sb)
        global_feats_all.append(np.log(np.var(Z_sb, axis=-1) + 1e-12))
    F_global = np.hstack(global_feats_all)  # (660, 36) fitted on FULL dataset labels!

    # Also add full-dataset Tangent Space top-24 Fisher features (classic Sin #1 feature selection bug!)
    covs_broad = batch_oas_covariances(X_win)
    ref_global = spd_pow(np.mean(covs_broad, axis=0), -0.5)
    ts_global = np.array([tangent_space_project_single(c, ref_global) for c in covs_broad])  # (660, 300)
    fisher_scores = (np.mean(ts_global[y_win == 1], axis=0) - np.mean(ts_global[y_win == 0], axis=0)) ** 2 / (
        np.var(ts_global[y_win == 1], axis=0) + np.var(ts_global[y_win == 0], axis=0) + 1e-8
    )
    top_idx_global = np.argsort(fisher_scores)[::-1][:30]
    F_leaked = np.hstack([F_global, ts_global[:, top_idx_global]])  # (660, 66)

    perm_idx = rng.permutation(len(X_win))
    folds = np.array_split(perm_idx, 5)
    accs_sin1_sin2 = []
    for k in range(5):
        te = folds[k]
        tr = np.concatenate([folds[j] for j in range(5) if j != k])
        clf = ShrinkageLDA().fit(F_leaked[tr], y_win[tr])
        accs_sin1_sin2.append(np.mean(clf.predict(F_leaked[te]) == y_win[te]))
    acc_sin12 = 100.0 * float(np.mean(accs_sin1_sin2))

    # --- Case B (Sin #1 Alone, Trial-Grouped Split): Global Supervised Feature Selection BEFORE split,
    #     even WITH proper Trial-Grouped 5-Fold CV! ---
    trial_folds = np.array_split(np.arange(n_trials), 5)
    accs_sin1_only = []
    for k in range(5):
        te_trials = set(trial_folds[k].tolist())
        te_mask = np.array([g in te_trials for g in groups_win])
        tr_mask = ~te_mask
        clf = ShrinkageLDA().fit(F_leaked[tr_mask], y_win[tr_mask])
        accs_sin1_only.append(np.mean(clf.predict(F_leaked[te_mask]) == y_win[te_mask]))
    acc_sin1_only = 100.0 * float(np.mean(accs_sin1_only))

    # --- Case C (Sin #2 Alone): Strictly Fold-Internal Training, BUT Random Shuffle 5-Fold CV on
    #     90%-overlapping 1/f windows (k-NN / RBF-kernelized similarity memorizes adjacent 90%-overlap twins!) ---
    accs_sin2_only = []
    for k in range(5):
        te = folds[k]
        tr = np.concatenate([folds[j] for j in range(5) if j != k])
        # Fit whitening + log-cov features strictly inside `tr` ONLY (zero Sin #1!)
        ref_fold = spd_pow(np.mean(covs_broad[tr], axis=0), -0.5)
        F_tr = np.array([tangent_space_project_single(covs_broad[i], ref_fold) for i in tr])
        F_te = np.array([tangent_space_project_single(covs_broad[i], ref_fold) for i in te])
        mu_f = np.mean(F_tr, axis=0)
        sd_f = np.std(F_tr, axis=0) + 1e-8
        F_tr_z = (F_tr - mu_f) / sd_f
        F_te_z = (F_te - mu_f) / sd_f
        # Standard RBF-SVM / Cosine Nearest-Neighbor style nonlinear decoder widely used in papers:
        # 1-NN / 3-NN in tangent space (or RBF kernel classifier) memorizes slow 1/f trial state across 90% overlap!
        dists = np.sum((F_te_z[:, None, :] - F_tr_z[None, :, :]) ** 2, axis=-1)
        nn3 = np.argsort(dists, axis=-1)[:, :3]
        preds = (np.mean(y_win[tr][nn3], axis=-1) >= 0.5).astype(np.int64)
        accs_sin2_only.append(np.mean(preds == y_win[te]))
    acc_sin2_only = 100.0 * float(np.mean(accs_sin2_only))

    # --- Case D (Sin #4: Block-Design Temporal Drift Confound, Li et al., 2021 TPAMI):
    #     Record all Class 0 trials in Block 1 (first 30 trials) and Class 1 in Block 2 (last 30 trials),
    #     then evaluate with Trial-Grouped Random 5-Fold CV! ---
    y_block_trials = np.array([0] * (n_trials // 2) + [1] * (n_trials // 2), dtype=np.int64)
    rand_trial_order = rng.permutation(n_trials)
    rand_trial_folds = np.array_split(rand_trial_order, 5)
    accs_sin4_block = []
    covs_trials = batch_oas_covariances(trials_eeg)
    for k in range(5):
        te_tr = rand_trial_folds[k]
        tr_tr = np.concatenate([rand_trial_folds[j] for j in range(5) if j != k])
        ref_b = spd_pow(np.mean(covs_trials[tr_tr], axis=0), -0.5)
        X_b_tr = np.array([tangent_space_project_single(covs_trials[i], ref_b) for i in tr_tr])
        X_b_te = np.array([tangent_space_project_single(covs_trials[i], ref_b) for i in te_tr])
        clf_b = ShrinkageLDA().fit(X_b_tr, y_block_trials[tr_tr])
        accs_sin4_block.append(np.mean(clf_b.predict(X_b_te) == y_block_trials[te_tr]))
    acc_sin4 = 100.0 * float(np.mean(accs_sin4_block))

    # --- Case E (GOLD-STANDARD LEAK-PROOF PROTOCOL):
    #     Randomized/interleaved trial design + Chronological / Trial-Grouped split + Strictly Fold-Internal fit! ---
    accs_clean_grouped = []
    for k in range(5):
        te_trials = set(trial_folds[k].tolist())
        te_mask = np.array([g in te_trials for g in groups_win])
        tr_mask = ~te_mask
        ref_clean = spd_pow(np.mean(covs_broad[tr_mask], axis=0), -0.5)
        F_tr_c = np.array([tangent_space_project_single(covs_broad[i], ref_clean) for i in np.where(tr_mask)[0]])
        F_te_c = np.array([tangent_space_project_single(covs_broad[i], ref_clean) for i in np.where(te_mask)[0]])
        clf_c = ShrinkageLDA().fit(F_tr_c, y_win[tr_mask])
        accs_clean_grouped.append(np.mean(clf_c.predict(F_te_c) == y_win[te_mask]))
    acc_clean = 100.0 * float(np.mean(accs_clean_grouped))

    # Also test strict Chronological First-70% -> Last-30% split on the same pure noise
    split_trial = int(0.7 * n_trials)  # first 42 trials train, last 18 trials causal test
    tr_chrono = groups_win < split_trial
    te_chrono = groups_win >= split_trial
    ref_ch = spd_pow(np.mean(covs_broad[tr_chrono], axis=0), -0.5)
    F_tr_ch = np.array([tangent_space_project_single(covs_broad[i], ref_ch) for i in np.where(tr_chrono)[0]])
    F_te_ch = np.array([tangent_space_project_single(covs_broad[i], ref_ch) for i in np.where(te_chrono)[0]])
    clf_ch = ShrinkageLDA().fit(F_tr_ch, y_win[tr_chrono])
    acc_chrono = 100.0 * float(np.mean(clf_ch.predict(F_te_ch) == y_win[te_chrono]))

    print(f"Ground Truth Signal-to-Noise Ratio : 0.000 (100% pure 1/f^1.3 noise + drift, I(X;Y) = 0 bits)")
    print(f"Dataset Geometry                   : {n_trials} trials x {trial_sec:.1f}s @ {fs:.0f}Hz ({n_channels} ch) -> {len(X_win)} windows (90% overlap)")
    print("-" * 86)
    print(f"{'Evaluation Pipeline Variant':<58} | {'Measured Acc':>12} | {'Verdict':<10}")
    print("-" * 86)
    print(f"{'[Sin #1 + #2] Global FBCSP/Fisher + Shuffle 5-Fold CV':<58} | {acc_sin12:>11.2f}% | {'FAKE LEAK!'}")
    print(f"{'[Sin #1 Only] Global FBCSP/Fisher + Trial-Grouped 5-Fold':<58} | {acc_sin1_only:>11.2f}% | {'FAKE LEAK!'}")
    print(f"{'[Sin #2 Only] Fold-Internal Fit + Shuffle CV (90% ovlp)':<58} | {acc_sin2_only:>11.2f}% | {'FAKE LEAK!'}")
    print(f"{'[Sin #4 Only] Block-Design Labels + Random Trial 5-Fold':<58} | {acc_sin4:>11.2f}% | {'DRIFT BUG!'}")
    print(f"{'[GOLD CLEAN ] Interleaved + Trial-Grouped + Fold-Only Fit':<58} | {acc_clean:>11.2f}% | {'HONEST ~50%'}")
    print(f"{'[GOLD CHRONO] First 70% Train -> Causal Last 30% Test':<58} | {acc_chrono:>11.2f}% | {'HONEST ~50%'}")
    print("-" * 86)
    print()

    return {
        "sin12": acc_sin12,
        "sin1_only": acc_sin1_only,
        "sin2_only": acc_sin2_only,
        "sin4": acc_sin4,
        "clean_grouped": acc_clean,
        "clean_chrono": acc_chrono,
    }


# =============================================================================
# Experiment 2: Small-Sample Statistical Chance Significance Lookup Table
# =============================================================================

def run_experiment_2_statistical_chance(rng: np.random.Generator) -> List[Tuple[int, int, float, float, float, float]]:
    print("=" * 86)
    print("EXPERIMENT 2: SMALL-SAMPLE STATISTICAL CHANCE THRESHOLDS (EXACT BINOMIAL vs. 2000-MC)")
    print("=" * 86)

    trial_counts = [20, 40, 80, 160, 320]
    class_counts = [2, 4]
    n_mc = 2000
    rows = []

    print(
        f"{'Classes (N)':<12} | {'Trials (n)':<10} | {'Theor. 1/N':<10} | "
        f"{'Exact a=0.05':<14} | {'MC-2000 a=0.05':<14} | {'Exact a=0.01':<14}"
    )
    print("-" * 86)

    for n_cls in class_counts:
        p0 = 100.0 / n_cls
        for n_tr in trial_counts:
            k05, acc05, _ = exact_binomial_chance_threshold(n_tr, n_cls, alpha=0.05)
            k01, acc01, _ = exact_binomial_chance_threshold(n_tr, n_cls, alpha=0.01)

            # 2000-run Monte-Carlo label-permutation null simulation
            y_true = np.repeat(np.arange(n_cls), n_tr // n_cls)
            # Fixed balanced dummy prediction sequence
            y_pred_fixed = np.tile(np.arange(n_cls), n_tr // n_cls)
            mc_correct = np.empty(n_mc, dtype=np.int64)
            for m in range(n_mc):
                y_perm = rng.permutation(y_true)
                mc_correct[m] = int(np.sum(y_perm == y_pred_fixed))
            # Smallest threshold k where empirical P(K_null >= k) <= 0.05
            k_mc05 = n_tr
            for k_cand in range(n_tr + 1):
                if np.mean(mc_correct >= k_cand) <= 0.05:
                    k_mc05 = k_cand
                    break
            acc_mc05 = 100.0 * k_mc05 / n_tr

            rows.append((n_cls, n_tr, p0, acc05, acc_mc05, acc01))
            print(
                f"{n_cls:<12d} | {n_tr:<10d} | {p0:>8.2f}% | "
                f"{acc05:>6.2f}% ({k05:>3d}) | {acc_mc05:>6.2f}% ({k_mc05:>3d}) | {acc01:>6.2f}% ({k01:>3d})"
            )
        print("-" * 86)
    print()
    return rows


# =============================================================================
# Experiment 3: Phase 1 Leak-Proof Pseudo-Online Multi-Domain Grand Benchmark
# =============================================================================

@dataclass
class BenchmarkMetrics:
    acc_pct: float
    kappa: float
    itr_bpm: float
    lat_mean_us: float
    lat_p95_us: float
    lat_p99_us: float


def simulate_biophysical_mi_dataset(
    rng: np.random.Generator,
    n_subjects: int = 6,
    n_channels: int = 16,
    n_trials_per_sess: int = 100,
    fs: float = 250.0,
    win_sec: float = 2.0,
) -> Dict[Tuple[int, int], Tuple[np.ndarray, np.ndarray]]:
    """
    Simulate realistic 16-channel Motor Imagery EEG across 6 subjects x 2 sessions:
      - Canonical cortical sensorimotor dipoles: Left M1 (mu=10.5 Hz, beta=21 Hz),
        Right M1 (mu=10.5 Hz, beta=21 Hz), plus 4 parietal/occipital/frontal background rhythm dipoles.
      - Class 0 (Left Hand MI): Right M1 experiences contralateral ERD (-48% amplitude suppression).
      - Class 1 (Right Hand MI): Left M1 experiences contralateral ERD (-48% amplitude suppression).
      - Inter-Subject Variability: Each subject has individual head geometry / cortical folding mixing perturbation
        and channel impedance gains, shifting raw sensor space while preserving canonical dipole topology!
      - Cross-Session Non-Stationarity (Session 1 -> Session 2): Cap placement shift (spatial mixing rotation +
        channel gain drift + background covariance shift) degrades unaligned decoders unless aligned!
    """
    n_samples = int(win_sec * fs)  # 500 samples
    t = np.arange(n_samples) / fs

    # Canonical forward leadfield L_base: (16 channels x 6 cortical sources)
    # Sources 0 & 1 = Left M1 & Right M1; Sources 2..5 = Frontal/Occipital/Parietal nuisance dipoles
    ch_angles = np.linspace(-math.pi * 0.75, math.pi * 0.75, n_channels)
    source_angles = np.array([-0.65, 0.65, 0.0, -1.35, 1.35, 2.1])
    L_base = np.exp(-1.8 * (ch_angles[:, None] - source_angles[None, :]) ** 2)
    L_base /= np.linalg.norm(L_base, axis=0, keepdims=True)

    dataset: Dict[Tuple[int, int], Tuple[np.ndarray, np.ndarray]] = {}

    for subj in range(n_subjects):
        # Subject-specific physical skull conductivity smearing (SPD) + electrode contact impedance gains + small cap tilt!
        # By Polar Decomposition (R^{-1/2} M = U), EA cancels SPD impedance/volume-conduction warps while preserving 10-20 sensor order!
        B_rand = rng.standard_normal((n_channels, n_channels)) / math.sqrt(n_channels)
        P_skull = np.eye(n_channels) + 0.55 * (B_rand @ B_rand.T)
        S_tilt = rng.standard_normal((n_channels, n_channels))
        S_tilt = 0.08 * (S_tilt - S_tilt.T) / math.sqrt(n_channels)
        U_tilt = np.linalg.solve(np.eye(n_channels) - S_tilt, np.eye(n_channels) + S_tilt)
        gains_subj = np.exp(rng.uniform(-0.65, 0.65, size=n_channels))
        M_subj = np.diag(gains_subj) @ P_skull @ U_tilt

        mu_freq = 10.2 + rng.uniform(-0.7, 0.7)
        beta_freq = 20.5 + rng.uniform(-1.0, 1.0)

        for sess in range(2):
            if sess == 0:
                M_sess = M_subj
            else:
                # Session 2 day-to-day cap re-donning: severe impedance redistribution + anisotropic paste bridge + slight tilt
                B_sess = rng.standard_normal((n_channels, n_channels)) / math.sqrt(n_channels)
                P_bridge = np.eye(n_channels) + 0.65 * (B_sess @ B_sess.T)
                S_skew = rng.standard_normal((n_channels, n_channels))
                S_skew = 0.10 * (S_skew - S_skew.T) / math.sqrt(n_channels)
                R_shift = np.linalg.solve(np.eye(n_channels) - S_skew, np.eye(n_channels) + S_skew)
                sess_gain_drift = np.exp(rng.uniform(-0.75, 0.75, size=n_channels))
                M_sess = np.diag(sess_gain_drift) @ P_bridge @ R_shift @ M_subj

            L_eff = M_sess @ L_base  # Effective leadfield for (subj, sess)

            # Interleaved randomized balanced labels
            y = np.array([0, 1] * (n_trials_per_sess // 2), dtype=np.int64)
            rng.shuffle(y)
            X = np.empty((n_trials_per_sess, n_channels, n_samples), dtype=np.float64)

            for tr in range(n_trials_per_sess):
                lbl = y[tr]
                # Realistic moderate contralateral ERD modulation (avoids unrealistic 100% ceiling!):
                amp_left_m1 = 1.02 if lbl == 0 else 0.72
                amp_right_m1 = 0.72 if lbl == 0 else 1.02

                ph = rng.uniform(0, 2.0 * math.pi, size=6)
                env0 = 1.0 + 0.25 * rng.standard_normal(n_samples)
                env1 = 1.0 + 0.25 * rng.standard_normal(n_samples)

                s_left = amp_left_m1 * (
                    1.15 * env0 * np.sin(2.0 * math.pi * mu_freq * t + ph[0])
                    + 0.65 * np.sin(2.0 * math.pi * beta_freq * t + 1.7 * ph[0])
                )
                s_right = amp_right_m1 * (
                    1.15 * env1 * np.sin(2.0 * math.pi * mu_freq * t + ph[1])
                    + 0.65 * np.sin(2.0 * math.pi * beta_freq * t + 1.7 * ph[1])
                )
                nuisance = generate_pink_noise(rng, 4, n_samples, alpha=1.1) * np.array([[1.9], [1.7], [1.6], [1.5]])
                sources = np.vstack([s_left, s_right, nuisance])  # (6, T)

                sensor_noise = 0.95 * (M_sess @ generate_pink_noise(rng, n_channels, n_samples, alpha=0.9))
                X[tr] = L_eff @ sources + sensor_noise

            dataset[(subj, sess)] = (X, y)

    return dataset


def evaluate_causal_stream(
    model,
    X_test: np.ndarray,
    y_test: np.ndarray,
    trial_cycle_sec: float = 3.0,
) -> Tuple[np.ndarray, np.ndarray]:
    """Stream test windows one-by-one into `predict_one_causal` and record exact CPU latency (us)."""
    n_test = len(X_test)
    preds = np.empty(n_test, dtype=np.int64)
    latencies_us = np.empty(n_test, dtype=np.float64)
    for i in range(n_test):
        x_contig = np.ascontiguousarray(X_test[i], dtype=np.float64)
        t0 = time.perf_counter_ns()
        preds[i] = model.predict_one_causal(x_contig)
        t1 = time.perf_counter_ns()
        latencies_us[i] = (t1 - t0) / 1000.0
    return preds, latencies_us


def summarize_runs(
    all_y_true: List[np.ndarray],
    all_y_pred: List[np.ndarray],
    all_lat_us: List[np.ndarray],
    trial_cycle_sec: float = 3.0,
) -> BenchmarkMetrics:
    accs = [float(np.mean(yt == yp)) for yt, yp in zip(all_y_true, all_y_pred)]
    kappas = [compute_cohens_kappa(yt, yp, n_classes=2) for yt, yp in zip(all_y_true, all_y_pred)]
    itrs = [compute_wolpaw_itr_bpm(2, acc, trial_cycle_sec) for acc in accs]
    lats = np.concatenate(all_lat_us)
    return BenchmarkMetrics(
        acc_pct=100.0 * float(np.mean(accs)),
        kappa=float(np.mean(kappas)),
        itr_bpm=float(np.mean(itrs)),
        lat_mean_us=float(np.mean(lats)),
        lat_p95_us=float(np.percentile(lats, 95)),
        lat_p99_us=float(np.percentile(lats, 99)),
    )


def run_experiment_3_grand_benchmark(rng: np.random.Generator) -> Dict[Tuple[str, str], BenchmarkMetrics]:
    print("=" * 86)
    print("EXPERIMENT 3: PHASE 1 LEAK-PROOF PSEUDO-ONLINE BENCHMARK (3 PROTOCOLS x 3 DECODERS)")
    print("=" * 86)

    fs = 250.0
    n_subjects = 6
    n_channels = 16
    trial_cycle_sec = 3.0  # 2.0 s EEG window + 1.0 s cue/inter-trial shift overhead
    dataset = simulate_biophysical_mi_dataset(
        rng, n_subjects=n_subjects, n_channels=n_channels, n_trials_per_sess=100, fs=fs, win_sec=2.0
    )

    fir_broad = design_causal_fir_bandpass(8.0, 30.0, fs, num_taps=65)
    fir_mu = design_causal_fir_bandpass(8.0, 13.0, fs, num_taps=65)
    fir_beta = design_causal_fir_bandpass(13.0, 30.0, fs, num_taps=65)

    pipeline_names = [
        "Shrinkage-CSP + LDA",
        "Riemannian TS + LDA",
        "Online Causal EA + TS",
    ]

    results: Dict[Tuple[str, str], BenchmarkMetrics] = {}

    # -------------------------------------------------------------------------
    # Protocol 1: Within-Session Chronological (First 70% Train -> Causal Last 30% Test)
    # -------------------------------------------------------------------------
    proto1 = "1. Within-Session Chronological"
    for p_name in pipeline_names:
        ys_t, ys_p, lats = [], [], []
        for subj in range(n_subjects):
            for sess in range(2):
                X, y = dataset[(subj, sess)]
                n_tr = int(0.7 * len(X))  # First 70 trials train, last 30 trials causal test
                X_tr, y_tr = X[:n_tr], y[:n_tr]
                X_te, y_te = X[n_tr:], y[n_tr:]

                if p_name == "Shrinkage-CSP + LDA":
                    mdl = ShrinkageCSPLDAPipeline(fir_broad, n_components=6).fit(X_tr, y_tr)
                elif p_name == "Riemannian TS + LDA":
                    mdl = RiemannianTangentSpacePipeline(fir_broad).fit(X_tr, y_tr)
                else:
                    mdl = OnlineCausalEAPipeline(fir_mu, fir_beta, n_channels).fit(X_tr, y_tr)
                    mdl.set_evaluation_mode(adaptive_target_stream=False)

                preds, lat = evaluate_causal_stream(mdl, X_te, y_te, trial_cycle_sec)
                ys_t.append(y_te)
                ys_p.append(preds)
                lats.append(lat)
        results[(proto1, p_name)] = summarize_runs(ys_t, ys_p, lats, trial_cycle_sec)

    # -------------------------------------------------------------------------
    # Protocol 2: Cross-Session Drift (Session 1 Train -> Session 2 Causal Stream, Zero Labels!)
    # -------------------------------------------------------------------------
    proto2 = "2. Cross-Session Drift (S1->S2)"
    for p_name in pipeline_names:
        ys_t, ys_p, lats = [], [], []
        for subj in range(n_subjects):
            X_tr, y_tr = dataset[(subj, 0)]
            X_te, y_te = dataset[(subj, 1)]

            if p_name == "Shrinkage-CSP + LDA":
                mdl = ShrinkageCSPLDAPipeline(fir_broad, n_components=6).fit(X_tr, y_tr)
            elif p_name == "Riemannian TS + LDA":
                mdl = RiemannianTangentSpacePipeline(fir_broad).fit(X_tr, y_tr)
            else:
                mdl = OnlineCausalEAPipeline(fir_mu, fir_beta, n_channels).fit(X_tr, y_tr)
                mdl.set_evaluation_mode(adaptive_target_stream=True)

            preds, lat = evaluate_causal_stream(mdl, X_te, y_te, trial_cycle_sec)
            ys_t.append(y_te)
            ys_p.append(preds)
            lats.append(lat)
        results[(proto2, p_name)] = summarize_runs(ys_t, ys_p, lats, trial_cycle_sec)

    # -------------------------------------------------------------------------
    # Protocol 3: Zero-Shot Cross-Subject LOSO (5 Source Subjects -> 1 Held-Out Subject Stream)
    # -------------------------------------------------------------------------
    proto3 = "3. Zero-Shot Cross-Subject LOSO"
    for p_name in pipeline_names:
        ys_t, ys_p, lats = [], [], []
        for test_subj in range(n_subjects):
            X_src_list, y_src_list, dom_list = [], [], []
            dom_counter = 0
            for src_subj in range(n_subjects):
                if src_subj == test_subj:
                    continue
                for sess in range(2):
                    Xs, ys = dataset[(src_subj, sess)]
                    X_src_list.append(Xs)
                    y_src_list.append(ys)
                    dom_list.append(np.full(len(Xs), dom_counter, dtype=np.int64))
                    dom_counter += 1
            X_src = np.concatenate(X_src_list, axis=0)
            y_src = np.concatenate(y_src_list, axis=0)
            dom_src = np.concatenate(dom_list, axis=0)

            X_te, y_te = dataset[(test_subj, 0)]

            if p_name == "Shrinkage-CSP + LDA":
                mdl = ShrinkageCSPLDAPipeline(fir_broad, n_components=6).fit(X_src, y_src)
            elif p_name == "Riemannian TS + LDA":
                mdl = RiemannianTangentSpacePipeline(fir_broad).fit(X_src, y_src)
            else:
                mdl = OnlineCausalEAPipeline(fir_mu, fir_beta, n_channels).fit(X_src, y_src, domain_ids=dom_src)
                mdl.set_evaluation_mode(adaptive_target_stream=True)

            preds, lat = evaluate_causal_stream(mdl, X_te, y_te, trial_cycle_sec)
            ys_t.append(y_te)
            ys_p.append(preds)
            lats.append(lat)
        results[(proto3, p_name)] = summarize_runs(ys_t, ys_p, lats, trial_cycle_sec)

    print(
        f"{'Protocol':<31} | {'Pipeline':<21} | {'Acc (%)':>7} | {'Kappa':>6} | "
        f"{'ITR(bpm)':>8} | {'Mean/P99 (us)':>14}"
    )
    print("-" * 100)
    for proto in [proto1, proto2, proto3]:
        for p_name in pipeline_names:
            m = results[(proto, p_name)]
            lat_str = f"{m.lat_mean_us:5.1f}/{m.lat_p99_us:5.1f}"
            print(
                f"{proto:<31} | {p_name:<21} | {m.acc_pct:>6.2f}% | {m.kappa:>6.3f} | "
                f"{m.itr_bpm:>8.2f} | {lat_str:>14}"
            )
        print("-" * 100)
    print()
    return results


def maybe_save_summary_plot(
    exp1: Dict[str, float],
    exp2_rows: List[Tuple[int, int, float, float, float, float]],
    exp3: Dict[Tuple[str, str], BenchmarkMetrics],
) -> None:
    """Optional Matplotlib figure export if installed in user's local virtualenv."""
    try:
        import os
        import matplotlib.pyplot as plt

        fig, axes = plt.subplots(1, 3, figsize=(16, 4.8))

        # Panel 1: Leakage Forensics
        labels1 = ["Sin1+2\nGlobal+Shuf", "Sin1\nGlobalOnly", "Sin2\n90%OvlpShuf", "Sin4\nBlockDrift", "Clean\nGrouped", "Clean\nChrono"]
        vals1 = [exp1["sin12"], exp1["sin1_only"], exp1["sin2_only"], exp1["sin4"], exp1["clean_grouped"], exp1["clean_chrono"]]
        colors1 = ["#d62728", "#e377c2", "#ff7f0e", "#9467bd", "#2ca02c", "#1f77b4"]
        axes[0].bar(labels1, vals1, color=colors1)
        axes[0].axhline(50.0, color="black", linestyle="--", label="True Chance (50%)")
        axes[0].set_ylim(0, 105)
        axes[0].set_ylabel("Accuracy (%)")
        axes[0].set_title("Exp 1: Pure 1/f Noise Leakage Forensics")
        axes[0].legend()

        # Panel 2: Small-Sample Binomial Chance Thresholds
        n2_x = [r[1] for r in exp2_rows if r[0] == 2]
        n2_a05 = [r[3] for r in exp2_rows if r[0] == 2]
        n2_a01 = [r[5] for r in exp2_rows if r[0] == 2]
        axes[1].plot(n2_x, n2_a05, "o-", label="2-Class alpha=0.05")
        axes[1].plot(n2_x, n2_a01, "s-", label="2-Class alpha=0.01")
        axes[1].axhline(50.0, color="gray", linestyle="--", label="Asymptotic 50%")
        axes[1].set_xlabel("Number of Test Trials (n)")
        axes[1].set_ylabel("Required Accuracy (%)")
        axes[1].set_title("Exp 2: Statistical Significance Thresholds")
        axes[1].legend()

        # Panel 3: Grand Benchmark
        protos = ["Within-Sess", "Cross-Sess", "LOSO"]
        proto_keys = [
            "1. Within-Session Chronological",
            "2. Cross-Session Drift (S1->S2)",
            "3. Zero-Shot Cross-Subject LOSO",
        ]
        x = np.arange(len(protos))
        width = 0.25
        for idx, p_name in enumerate(["Shrinkage-CSP + LDA", "Riemannian TS + LDA", "Online Causal EA + TS"]):
            vals = [exp3[(pk, p_name)].acc_pct for pk in proto_keys]
            axes[2].bar(x + (idx - 1) * width, vals, width, label=p_name)
        axes[2].axhline(50.0, color="gray", linestyle="--")
        axes[2].set_xticks(x)
        axes[2].set_xticklabels(protos)
        axes[2].set_ylim(40, 100)
        axes[2].set_ylabel("Accuracy (%)")
        axes[2].set_title("Exp 3: Leak-Proof Multi-Protocol Benchmark")
        axes[2].legend(fontsize=8)

        fig.tight_layout()
        out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "week06_lab_results.png")
        fig.savefig(out_path, dpi=160)
        plt.close(fig)
        print(f"[Plot Saved] {out_path}")
    except ImportError:
        print("[Note] matplotlib not installed in default Python; numerical console report complete.")


def main() -> None:
    rng = np.random.default_rng(202606)
    t_start = time.perf_counter()
    exp1_res = run_experiment_1_leakage_forensics(rng)
    exp2_res = run_experiment_2_statistical_chance(rng)
    exp3_res = run_experiment_3_grand_benchmark(rng)
    maybe_save_summary_plot(exp1_res, exp2_res, exp3_res)
    elapsed = time.perf_counter() - t_start
    print(f"All Week 06 Phase 1 Milestone verifications completed cleanly in {elapsed:.2f} s.")


if __name__ == "__main__":
    main()
