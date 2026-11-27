#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Week 05 Lab: Compact Deep Architectures (EEGNet Causal/Acausal) & Zero-Shot Euclidean Alignment (EA)
====================================================================================================
Pure-NumPy educational & production-grade verification suite (zero PyTorch/SciPy dependency):
  - Experiment 1: Exact scalar parameter & MACs/FLOPs audit across Naive 2D CNN, DeepConvNet,
                  ShallowConvNet (Schirrmeister et al., 2017), and EEGNet-8,2 (Lawhern et al., 2018).
  - Experiment 2: Pure-NumPy analytical forward/backward training engine for a compact EEGNet-style
                  spatio-temporal CNN (Acausal 'same' padding vs. Causal left-padding + streaming
                  ring-buffer equivalence + temporal kernel FFT & spatial filter interpretability).
  - Experiment 3: Leave-One-Subject-Out (LOSO) Zero-Shot Cross-Subject Transfer Learning across 6
                  simulated subjects with distinct Leadfield distortions: Unaligned vs. Offline EA
                  vs. Online Causal Sliding-Buffer Unlabeled EA + CAR Rank-Deficiency Safeguard.
"""

import math
import time
import os
import numpy as np


# =============================================================================
# Experiment 1: Exact Parameter & Computational Complexity (MACs) Calculator
# =============================================================================

def audit_naive_2d_cnn(C: int = 22, T: int = 500, n_classes: int = 4) -> dict:
    """
    Naive Computer-Vision-style 2D CNN treating (1, C, T) as a grayscale image:
      Conv2D(1->32, 3x3, same, bias=False) + BN(32) + Pool(1, 2)
      Conv2D(32->64, 3x3, same, bias=False) + BN(64) + Pool(1, 2)
      Conv2D(64->128, 3x3, same, bias=False) + BN(128) + Pool(1, 2)
      Flatten -> Dense(n_classes, bias=True)
    """
    c1 = 1 * 32 * 3 * 3
    bn1 = 2 * 32
    mac1 = c1 * C * T
    t1 = T // 2

    c2 = 32 * 64 * 3 * 3
    bn2 = 2 * 64
    mac2 = c2 * C * t1
    t2 = t1 // 2

    c3 = 64 * 128 * 3 * 3
    bn3 = 2 * 128
    mac3 = c3 * C * t2
    t3 = t2 // 2

    flat_dim = 128 * C * t3
    dense = flat_dim * n_classes + n_classes
    mac_dense = flat_dim * n_classes

    total_params = c1 + bn1 + c2 + bn2 + c3 + bn3 + dense
    total_macs = mac1 + mac2 + mac3 + mac_dense
    return {
        "name": "Naive 2D CV-CNN (3x3)",
        "conv_params": c1 + c2 + c3,
        "bn_params": bn1 + bn2 + bn3,
        "dense_params": dense,
        "total_params": total_params,
        "total_macs": total_macs,
    }


def audit_deepconvnet_250hz(C: int = 22, T: int = 500, n_classes: int = 4) -> dict:
    """
    Schirrmeister et al. (2017) DeepConvNet at Fs = 250 Hz (valid convolutions, pool (1,3)):
      Block 1: Temporal Conv(1->25, 1x10, bias=False) -> Spatial Conv(25->25, Cx1, bias=False)
               -> BN(25) -> ELU -> MaxPool(1, 3, stride=3)
      Block 2: Conv(25->50, 1x10, bias=False) -> BN(50) -> ELU -> MaxPool(1, 3, stride=3)
      Block 3: Conv(50->100, 1x10, bias=False) -> BN(100) -> ELU -> MaxPool(1, 3, stride=3)
      Block 4: Conv(100->200, 1x10, bias=False) -> BN(200) -> ELU -> MaxPool(1, 3, stride=3)
      Classifier: Flatten -> Dense(n_classes, bias=True)
    """
    # Block 1
    p_t1 = 1 * 25 * 10
    t_after_t1 = T - 10 + 1  # 491
    mac_t1 = p_t1 * C * t_after_t1

    p_s1 = 25 * 25 * C
    mac_s1 = p_s1 * 1 * t_after_t1
    bn1 = 2 * 25
    t_b1 = (t_after_t1 - 3) // 3 + 1  # 163

    # Block 2
    p_c2 = 25 * 50 * 10
    t_after_c2 = t_b1 - 10 + 1  # 154
    mac_c2 = p_c2 * t_after_c2
    bn2 = 2 * 50
    t_b2 = (t_after_c2 - 3) // 3 + 1  # 51

    # Block 3
    p_c3 = 50 * 100 * 10
    t_after_c3 = t_b2 - 10 + 1  # 42
    mac_c3 = p_c3 * t_after_c3
    bn3 = 2 * 100
    t_b3 = (t_after_c3 - 3) // 3 + 1  # 14

    # Block 4
    p_c4 = 100 * 200 * 10
    t_after_c4 = t_b3 - 10 + 1  # 5
    mac_c4 = p_c4 * t_after_c4
    bn4 = 2 * 200
    t_b4 = (t_after_c4 - 3) // 3 + 1  # 1

    flat_dim = 200 * t_b4
    p_dense = flat_dim * n_classes + n_classes
    mac_dense = flat_dim * n_classes

    conv_params = p_t1 + p_s1 + p_c2 + p_c3 + p_c4
    bn_params = bn1 + bn2 + bn3 + bn4
    return {
        "name": "DeepConvNet (250 Hz)",
        "conv_params": conv_params,
        "bn_params": bn_params,
        "dense_params": p_dense,
        "total_params": conv_params + bn_params + p_dense,
        "total_macs": mac_t1 + mac_s1 + mac_c2 + mac_c3 + mac_c4 + mac_dense,
    }


def audit_shallowconvnet_250hz(
    C: int = 22, T: int = 500, n_classes: int = 4, temporal_bias: bool = True
) -> dict:
    """
    Schirrmeister et al. (2017) ShallowConvNet at Fs = 250 Hz:
      Temporal Conv(1->40, 1x25, valid) -> Spatial Conv(40->40, Cx1, valid, bias=False)
      -> BN(40) -> Square -> MeanPool(1, 75, stride=15) -> Log -> Dense(n_classes, bias=True)
    """
    p_t = 40 * 25 + (40 if temporal_bias else 0)
    t_after_t = T - 25 + 1  # 476
    mac_t = (40 * 25) * C * t_after_t

    p_s = 40 * 40 * C  # Full cross-filter spatial mixing (NOT depthwise!)
    mac_s = p_s * t_after_t
    bn = 2 * 40

    t_pool = (t_after_t - 75) // 15 + 1  # 27
    flat_dim = 40 * t_pool  # 1080
    p_dense = flat_dim * n_classes + n_classes
    mac_dense = flat_dim * n_classes

    conv_params = p_t + p_s
    return {
        "name": "ShallowConvNet (250 Hz)",
        "conv_params": conv_params,
        "bn_params": bn,
        "dense_params": p_dense,
        "total_params": conv_params + bn + p_dense,
        "total_macs": mac_t + mac_s + mac_dense,
    }


def audit_eegnet(
    C: int = 22,
    T: int = 500,
    n_classes: int = 4,
    F1: int = 8,
    D: int = 2,
    F2: int = 16,
    K1: int = 125,
    K2: int = 16,
    P1: int = 4,
    P2: int = 8,
    label: str = "EEGNet-8,2 (250 Hz)",
) -> dict:
    """
    Lawhern et al. (2018) EEGNet-F1,D exact specification (all convs bias=False, Dense bias=True):
      Block 1: Conv2D(1->F1, 1xK1, same) -> BN(F1) -> DepthwiseConv2D(F1->D*F1, Cx1, valid)
               -> BN(D*F1) -> ELU -> AvgPool(1, P1) -> Dropout
      Block 2: SeparableConv2D[Depthwise(D*F1, 1xK2, same) + Pointwise(D*F1->F2, 1x1)]
               -> BN(F2) -> ELU -> AvgPool(1, P2) -> Dropout
      Classifier: Flatten -> Dense(n_classes, bias=True)
    """
    # Block 1
    p_conv1 = F1 * K1
    mac_conv1 = p_conv1 * C * T
    bn1 = 2 * F1

    p_dw1 = C * D * F1
    mac_dw1 = p_dw1 * 1 * T
    bn2 = 2 * D * F1
    t_p1 = T // P1

    # Block 2: SeparableConv2D = Depthwise (1, K2) + Pointwise (1, 1)
    p_sep_dw = (D * F1) * K2
    mac_sep_dw = p_sep_dw * t_p1
    p_sep_pw = (D * F1) * F2
    mac_sep_pw = p_sep_pw * t_p1
    bn3 = 2 * F2
    t_p2 = t_p1 // P2

    flat_dim = F2 * t_p2
    p_dense = flat_dim * n_classes + n_classes
    mac_dense = flat_dim * n_classes

    conv_params = p_conv1 + p_dw1 + p_sep_dw + p_sep_pw
    bn_params = bn1 + bn2 + bn3
    return {
        "name": label,
        "conv_params": conv_params,
        "bn_params": bn_params,
        "dense_params": p_dense,
        "total_params": conv_params + bn_params + p_dense,
        "total_macs": mac_conv1 + mac_dw1 + mac_sep_dw + mac_sep_pw + mac_dense,
    }


def run_experiment_1() -> None:
    print("=" * 86)
    print("EXPERIMENT 1: Exact Parameter & MACs Audit (C=22, T=500 @ 250 Hz, N_classes=4)")
    print("=" * 86)
    models = [
        audit_naive_2d_cnn(C=22, T=500, n_classes=4),
        audit_deepconvnet_250hz(C=22, T=500, n_classes=4),
        audit_shallowconvnet_250hz(C=22, T=500, n_classes=4, temporal_bias=True),
        audit_eegnet(
            C=22, T=500, n_classes=4, F1=8, D=2, F2=16, K1=125, K2=16, P1=4, P2=8,
            label="EEGNet-8,2 (K1=125)"
        ),
        audit_eegnet(
            C=22, T=256, n_classes=4, F1=8, D=2, F2=16, K1=32, K2=16, P1=4, P2=8,
            label="EEGNet-8,2 (Lawhern SMR)"
        ),
    ]

    header = (
        f"{'Architecture':<26} | {'Conv Params':>11} | {'BN Params':>9} | "
        f"{'Dense Params':>12} | {'Total Params':>12} | {'MACs (M)':>9}"
    )
    print(header)
    print("-" * len(header))
    for m in models:
        print(
            f"{m['name']:<26} | {m['conv_params']:>11,d} | {m['bn_params']:>9,d} | "
            f"{m['dense_params']:>12,d} | {m['total_params']:>12,d} | {m['total_macs']/1e6:>9.3f}"
        )

    # Verify exact match with Lawhern et al. (2018) Table 2 SMR benchmark (1,716 parameters)
    assert models[-1]["total_params"] == 1716, "Mismatch against Lawhern (2018) Table 2!"
    ratio_naive = models[0]["total_params"] / models[3]["total_params"]
    ratio_deep = models[1]["total_params"] / models[3]["total_params"]
    ratio_shallow = models[2]["total_params"] / models[3]["total_params"]
    print(
        f"\n[Verified] Lawhern (2018) Table 2 SMR benchmark exact match: 1,716 scalar parameters."
    )
    print(
        f"[Compression] At C=22, T=500: EEGNet-8,2 (2,908 params) is {ratio_naive:.1f}x smaller than "
        f"Naive 2D CNN, {ratio_deep:.1f}x smaller than DeepConvNet, and {ratio_shallow:.1f}x smaller "
        f"than ShallowConvNet!"
    )
    print()


# =============================================================================
# Experiment 2: Pure-NumPy Causal vs. Acausal Compact EEGNet-Style Engine
# =============================================================================

class CompactEEGNetNumPy:
    """
    Interpretable Compact Spatio-Temporal CNN in Pure NumPy with Exact Analytical Gradients:
      1. Temporal Conv1D (shared across C channels): F1 filters of length Kt
         - causal=False ('acausal_same'): symmetric zero-padding (Kt//2 left, Kt - 1 - Kt//2 right)
         - causal=True  ('causal_left'):  strict left-only zero-padding (Kt - 1 left, 0 right)
      2. Depthwise Spatial Conv: D spatial filters of shape (C,) per temporal filter (groups=F1)
         with max-norm regularization ||w_{f,d}||_2 <= max_norm_spatial.
      3. Band-Power Nonlinearity + Multi-Segment Log-Variance Pooling:
         Splits time T into P_seg non-overlapping windows, computes log(mean(u^2) + eps) -> (B, F1*D*P_seg)
      4. Linear Classifier + Softmax Cross-Entropy (with L2 weight decay & max-norm constraint).
    """

    def __init__(
        self,
        C: int,
        T: int,
        n_classes: int,
        F1: int = 4,
        D: int = 2,
        Kt: int = 33,
        n_segments: int = 3,
        causal: bool = True,
        max_norm_spatial: float = 1.0,
        seed: int = 42,
    ):
        assert T % n_segments == 0, "T must be divisible by n_segments."
        self.C = C
        self.T = T
        self.n_classes = n_classes
        self.F1 = F1
        self.D = D
        self.Kt = Kt
        self.n_segments = n_segments
        self.seg_len = T // n_segments
        self.causal = causal
        self.max_norm_spatial = max_norm_spatial
        self.eps = 1e-6

        rng = np.random.default_rng(seed)
        # Xavier/He scaled initialization
        self.W_temp = rng.normal(0.0, np.sqrt(1.0 / Kt), size=(F1, Kt))
        self.W_spat = rng.normal(0.0, np.sqrt(1.0 / C), size=(F1, D, C))
        self._apply_spatial_max_norm()

        feat_dim = F1 * D * n_segments
        self.W_cls = rng.normal(0.0, np.sqrt(1.0 / feat_dim), size=(feat_dim, n_classes))
        self.b_cls = np.zeros(n_classes, dtype=np.float64)

        # Adam states
        self._adam_step = 0
        self._m = {k: np.zeros_like(v) for k, v in self.params().items()}
        self._v = {k: np.zeros_like(v) for k, v in self.params().items()}

    def params(self) -> dict:
        return {
            "W_temp": self.W_temp,
            "W_spat": self.W_spat,
            "W_cls": self.W_cls,
            "b_cls": self.b_cls,
        }

    def _apply_spatial_max_norm(self) -> None:
        if self.max_norm_spatial is not None and self.max_norm_spatial > 0:
            norms = np.linalg.norm(self.W_spat, axis=-1, keepdims=True)
            scale = np.minimum(1.0, self.max_norm_spatial / (norms + 1e-12))
            self.W_spat *= scale

    def _pad_input(self, X: np.ndarray) -> tuple:
        if self.causal:
            pad_left = self.Kt - 1
            pad_right = 0
        else:
            pad_left = (self.Kt - 1) // 2
            pad_right = (self.Kt - 1) - pad_left
        X_pad = np.pad(X, ((0, 0), (0, 0), (pad_left, pad_right)), mode="constant")
        return X_pad, pad_left, pad_right

    def forward(self, X: np.ndarray) -> tuple:
        """
        X: (B, C, T)
        Returns logits (B, n_classes) and cache dict for exact analytical backward.
        """
        B, C, T = X.shape
        X_pad, pad_left, pad_right = self._pad_input(X)

        # Build sliding windows of shape (B, C, T, Kt) using stride tricks / indexing
        # Output y[b, f, c, t] = sum_{tau=0}^{Kt-1} W_temp[f, tau] * X_pad[b, c, t + Kt - 1 - tau]
        # (True causal FIR convolution convention: tau=0 multiplies current sample, tau>0 past samples!)
        idx = np.arange(T)[:, None] + (self.Kt - 1 - np.arange(self.Kt)[None, :])
        X_win = X_pad[:, :, idx]  # (B, C, T, Kt)

        # Temporal Conv: (B, C, T, Kt) x (F1, Kt) -> (B, F1, C, T)
        H_temp = np.einsum("bctk,fk->bfct", X_win, self.W_temp, optimize=True)

        # Depthwise Spatial Conv: (B, F1, C, T) x (F1, D, C) -> (B, F1, D, T)
        U_spat = np.einsum("bfct,fdc->bfdt", H_temp, self.W_spat, optimize=True)

        # Segment-wise Log-Band-Power Pooling:
        # Reshape T -> (n_segments, seg_len), compute mean square + log
        U_seg = U_spat.reshape(B, self.F1, self.D, self.n_segments, self.seg_len)
        pow_seg = np.mean(U_seg ** 2, axis=-1) + self.eps  # (B, F1, D, n_segments)
        log_pow = np.log(pow_seg)
        Z_flat = log_pow.reshape(B, -1)  # (B, F1 * D * n_segments)

        logits = Z_flat @ self.W_cls + self.b_cls  # (B, n_classes)
        cache = {
            "X_win": X_win,
            "H_temp": H_temp,
            "U_seg": U_seg,
            "pow_seg": pow_seg,
            "Z_flat": Z_flat,
            "pad_left": pad_left,
            "pad_right": pad_right,
        }
        return logits, cache

    def loss_and_grads(self, X: np.ndarray, y: np.ndarray, weight_decay: float = 1e-4) -> tuple:
        B = X.shape[0]
        logits, cache = self.forward(X)

        # Numerically stable softmax cross-entropy
        shifted = logits - np.max(logits, axis=1, keepdims=True)
        exp_scores = np.exp(shifted)
        probs = exp_scores / np.sum(exp_scores, axis=1, keepdims=True)

        ce_loss = -np.mean(np.log(probs[np.arange(B), y] + 1e-15))
        l2_loss = 0.5 * weight_decay * (
            np.sum(self.W_temp ** 2) + np.sum(self.W_cls ** 2)
        )
        total_loss = ce_loss + l2_loss

        # Backward through Softmax + Cross-Entropy
        dlogits = probs.copy()
        dlogits[np.arange(B), y] -= 1.0
        dlogits /= B  # (B, n_classes)

        dW_cls = cache["Z_flat"].T @ dlogits + weight_decay * self.W_cls
        db_cls = np.sum(dlogits, axis=0)

        # Backward through Flatten + Log + Mean Square
        dZ_flat = dlogits @ self.W_cls.T  # (B, F1 * D * n_segments)
        dlog_pow = dZ_flat.reshape(B, self.F1, self.D, self.n_segments)
        dpow_seg = dlog_pow / cache["pow_seg"]  # d/dx log(x) = 1/x
        dU_seg = dpow_seg[..., None] * (2.0 * cache["U_seg"] / self.seg_len)
        dU_spat = dU_seg.reshape(B, self.F1, self.D, self.T)

        # Backward through Depthwise Spatial Conv
        dW_spat = np.einsum("bfct,bfdt->fdc", cache["H_temp"], dU_spat, optimize=True)
        dH_temp = np.einsum("bfdt,fdc->bfct", dU_spat, self.W_spat, optimize=True)

        # Backward through Temporal Conv
        dW_temp = (
            np.einsum("bctk,bfct->fk", cache["X_win"], dH_temp, optimize=True)
            + weight_decay * self.W_temp
        )

        grads = {
            "W_temp": dW_temp,
            "W_spat": dW_spat,
            "W_cls": dW_cls,
            "b_cls": db_cls,
        }
        preds = np.argmax(probs, axis=1)
        acc = float(np.mean(preds == y))
        return total_loss, acc, grads

    def adam_step(
        self, grads: dict, lr: float = 5e-3, beta1: float = 0.9, beta2: float = 0.999
    ) -> None:
        self._adam_step += 1
        p_dict = self.params()
        for k, p in p_dict.items():
            g = grads[k]
            self._m[k] = beta1 * self._m[k] + (1.0 - beta1) * g
            self._v[k] = beta2 * self._v[k] + (1.0 - beta2) * (g ** 2)
            m_hat = self._m[k] / (1.0 - beta1 ** self._adam_step)
            v_hat = self._v[k] / (1.0 - beta2 ** self._adam_step)
            p -= lr * m_hat / (np.sqrt(v_hat) + 1e-8)
        self._apply_spatial_max_norm()

    def streaming_step_feature_map(self, x_ring_buffer: np.ndarray) -> np.ndarray:
        """
        Real-time sample-by-sample causal inference from a ring buffer of shape (C, Kt),
        where x_ring_buffer[:, -1] is the newest sample x[t] and x_ring_buffer[:, -1-tau] is x[t-tau].
        Returns current spatio-temporal output u[t] of shape (F1, D).
        """
        assert self.causal, "Streaming ring-buffer step is only valid for causal models!"
        # Flip buffer so index tau corresponds to x[t - tau]
        x_rev = x_ring_buffer[:, ::-1]  # (C, Kt)
        h_t = self.W_temp @ x_rev.T  # (F1, C)
        u_t = np.einsum("fc,fdc->fd", h_t, self.W_spat)  # (F1, D)
        return u_t


def verify_analytical_gradients() -> float:
    rng = np.random.default_rng(123)
    net = CompactEEGNetNumPy(
        C=4, T=24, n_classes=3, F1=2, D=2, Kt=7, n_segments=2,
        causal=True, max_norm_spatial=None, seed=123
    )
    X_small = rng.normal(0.0, 1.0, size=(5, 4, 24))
    y_small = np.array([0, 1, 2, 1, 0])
    _, _, grads = net.loss_and_grads(X_small, y_small, weight_decay=1e-3)

    eps_fd = 1e-6
    max_rel_err = 0.0
    for name, param in net.params().items():
        it = np.nditer(param, flags=["multi_index"], op_flags=["readwrite"])
        while not it.finished:
            idx = it.multi_index
            orig = float(param[idx])
            param[idx] = orig + eps_fd
            loss_plus, _, _ = net.loss_and_grads(X_small, y_small, weight_decay=1e-3)
            param[idx] = orig - eps_fd
            loss_minus, _, _ = net.loss_and_grads(X_small, y_small, weight_decay=1e-3)
            param[idx] = orig

            num_g = (loss_plus - loss_minus) / (2.0 * eps_fd)
            ana_g = float(grads[name][idx])
            rel_err = abs(ana_g - num_g) / max(1e-8, abs(ana_g) + abs(num_g))
            if rel_err > max_rel_err:
                max_rel_err = rel_err
            it.iternext()
    return max_rel_err


def generate_oscillatory_bci_dataset(
    n_trials_per_class: int = 80,
    C: int = 8,
    T: int = 192,
    fs: float = 128.0,
    seed: int = 2026,
) -> tuple:
    """
    4-class synthetic oscillatory BCI (Fs=128 Hz, T=192 samples = 1.5 s, C=8 channels):
      - Class 0: Strong 10 Hz mu-band burst at Left-Central dipole pattern a_0
      - Class 1: Strong 10 Hz mu-band burst at Right-Central dipole pattern a_1
      - Class 2: Strong 22 Hz beta-band burst at Midline-Foot dipole pattern a_2
      - Class 3: Strong 22 Hz beta-band burst at Parietal dipole pattern a_3
    Plus 6 background pink/broadband noise dipole sources + sensor thermal noise.
    """
    rng = np.random.default_rng(seed)
    t = np.arange(T) / fs

    # 4 orthogonalized spatial patterns (Leadfield columns) in R^C
    raw_A = np.array([
        [ 0.85,  0.60, -0.20, -0.15,  0.10, -0.05,  0.05,  0.00],  # Left sensorimotor
        [-0.20, -0.15,  0.85,  0.60, -0.05,  0.10,  0.00,  0.05],  # Right sensorimotor
        [ 0.15, -0.10,  0.15, -0.10,  0.90,  0.45, -0.15, -0.10],  # Vertex Cz/FCz
        [-0.10,  0.10, -0.10,  0.10, -0.20,  0.15,  0.85,  0.65],  # Parietal P3/P4
    ], dtype=np.float64).T  # (C, 4)
    A_task, _ = np.linalg.qr(raw_A)  # Orthonormal columns (C, 4)

    A_bg = rng.normal(0.0, 0.5, size=(C, 6))
    freqs = [10.0, 10.0, 22.0, 22.0]

    X_list, y_list = [], []
    for cls in range(4):
        for _ in range(n_trials_per_class):
            # All 4 cortical oscillators exist at baseline amplitude; target class bursts 2.6x
            S_task = np.zeros((4, T), dtype=np.float64)
            for j in range(4):
                f_jitter = freqs[j] + rng.uniform(-0.9, 0.9)
                phase = rng.uniform(0.0, 2.0 * np.pi)
                env = 1.65 if j == cls else 0.95
                # Smooth raised-cosine temporal modulation peaking in [0.25s, 1.35s]
                gate = 0.4 + 0.6 * np.sin(np.pi * np.clip((t - 0.1) / 1.3, 0.0, 1.0)) ** 2
                S_task[j] = env * gate * np.sin(2.0 * np.pi * f_jitter * t + phase)

            # Background colored 1/f-like interference + white sensor noise (realistic <0 dB single-trial SNR)
            white_bg = rng.normal(0.0, 1.45, size=(6, T))
            # Simple 1st-order AR lowpass for realistic 1/f EEG background
            S_bg = np.zeros_like(white_bg)
            for n in range(T):
                S_bg[:, n] = (0.82 * S_bg[:, n - 1] if n > 0 else 0.0) + 0.75 * white_bg[:, n]

            sensor_noise = rng.normal(0.0, 1.25, size=(C, T))
            X_trial = A_task @ S_task + A_bg @ S_bg + sensor_noise
            X_list.append(X_trial)
            y_list.append(cls)

    X = np.stack(X_list, axis=0)
    y = np.array(y_list, dtype=np.int64)

    perm = rng.permutation(len(y))
    return X[perm], y[perm], A_task, freqs


def run_experiment_2() -> dict:
    print("=" * 86)
    print("EXPERIMENT 2: Pure-NumPy Causal vs. Acausal EEGNet Engine & Real-Time Streaming Audit")
    print("=" * 86)

    max_grad_err = verify_analytical_gradients()
    print(f"[GradCheck] Max relative error (Analytical vs. Finite-Difference): {max_grad_err:.3e}")
    assert max_grad_err < 1e-6, "Analytical gradient check failed!"

    fs = 128.0
    C, T = 8, 192
    X, y, A_true, _ = generate_oscillatory_bci_dataset(
        n_trials_per_class=90, C=C, T=T, fs=fs, seed=2026
    )
    n_train = 240  # 240 train, 120 test
    X_train, y_train = X[:n_train], y[:n_train]
    X_test, y_test = X[n_train:], y[n_train:]

    results = {}
    trained_models = {}
    for mode_name, is_causal in [("Acausal (same pad)", False), ("Causal (left pad)", True)]:
        net = CompactEEGNetNumPy(
            C=C, T=T, n_classes=4, F1=4, D=2, Kt=33, n_segments=3,
            causal=is_causal, max_norm_spatial=1.0, seed=77
        )
        batch_size = 40
        rng_tr = np.random.default_rng(101)
        t0 = time.perf_counter()
        for epoch in range(1, 56):
            idx = rng_tr.permutation(n_train)
            for start in range(0, n_train, batch_size):
                b_idx = idx[start : start + batch_size]
                _, _, grads = net.loss_and_grads(X_train[b_idx], y_train[b_idx], weight_decay=2e-4)
                net.adam_step(grads, lr=6e-3)
        elapsed = time.perf_counter() - t0

        tr_loss, tr_acc, _ = net.loss_and_grads(X_train, y_train)
        te_loss, te_acc, _ = net.loss_and_grads(X_test, y_test)
        results[mode_name] = {
            "train_acc": tr_acc * 100.0,
            "test_acc": te_acc * 100.0,
            "test_loss": te_loss,
            "time_s": elapsed,
        }
        trained_models[mode_name] = net
        print(
            f"  {mode_name:<20} -> Train Acc: {tr_acc*100:6.2f}% | "
            f"Test Acc: {te_acc*100:6.2f}% | Test CE Loss: {te_loss:.4f} ({elapsed:.2f}s)"
        )

    # Causal Leakage Audit: zero signal before sample n_onset=96 (0.750 s), burst at n >= 96
    n_onset = 96
    X_step = np.zeros((1, C, T), dtype=np.float64)
    t_post = np.arange(T - n_onset) / fs
    X_step[0, :, n_onset:] = A_true[:, 0:1] * (3.0 * np.sin(2.0 * np.pi * 10.0 * t_post))[None, :]

    _, cache_acausal = trained_models["Acausal (same pad)"].forward(X_step)
    _, cache_causal = trained_models["Causal (left pad)"].forward(X_step)

    # Reconstruct full spatio-temporal output U_spat (1, F1, D, T)
    u_acausal = cache_acausal["U_seg"].reshape(1, 4, 2, T)
    u_causal = cache_causal["U_seg"].reshape(1, 4, 2, T)

    leak_acausal = float(np.max(np.abs(u_acausal[:, :, :, :n_onset])))
    leak_causal = float(np.max(np.abs(u_causal[:, :, :, :n_onset])))

    # Verify sample-by-sample ring-buffer streaming matches batch causal forward bit-for-bit
    causal_net = trained_models["Causal (left pad)"]
    ring = np.zeros((C, causal_net.Kt), dtype=np.float64)
    u_stream = np.zeros((4, 2, T), dtype=np.float64)
    trial_0 = X_test[0]
    for n in range(T):
        ring[:, :-1] = ring[:, 1:]
        ring[:, -1] = trial_0[:, n]
        u_stream[:, :, n] = causal_net.streaming_step_feature_map(ring)
    _, cache_b0 = causal_net.forward(trial_0[None, :, :])
    u_batch0 = cache_b0["U_seg"].reshape(4, 2, T)
    stream_max_diff = float(np.max(np.abs(u_stream - u_batch0)))

    # Inspect learned temporal filter peak frequencies via zero-padded FFT
    n_fft = 512
    freqs_fft = np.fft.rfftfreq(n_fft, d=1.0 / fs)
    mag_spec = np.abs(np.fft.rfft(causal_net.W_temp, n=n_fft, axis=-1))
    peak_freqs = [float(freqs_fft[np.argmax(mag_spec[f])]) for f in range(causal_net.F1)]

    # Spatial filter max L2 norm verification
    spat_norms = np.linalg.norm(causal_net.W_spat, axis=-1)

    print(f"\n[Causality Audit @ Onset sample n={n_onset} (t=0.750 s)]:")
    print(f"  Acausal 'same' pre-onset max future leakage (t < 0.750 s): {leak_acausal:.4e} (LEAKS 16 future samples = 125.0 ms!)")
    print(f"  Causal  'left' pre-onset max future leakage (t < 0.750 s): {leak_causal:.4e} (STRICTLY ZERO)")
    print(f"  Causal Ring-Buffer Streaming vs. Batch Forward max diff   : {stream_max_diff:.3e}")
    print(f"[Interpretability] Learned Causal Temporal Filter Peak Freqs (Hz): {np.round(peak_freqs, 2).tolist()}")
    print(f"[Constraint Audit] Max Spatial Filter L2 Norm (bound <= 1.0)     : {np.max(spat_norms):.6f}")
    print()

    assert leak_causal == 0.0 and leak_acausal > 1e-2
    assert stream_max_diff < 1e-13
    return {
        "grad_err": max_grad_err,
        "acausal_test_acc": results["Acausal (same pad)"]["test_acc"],
        "causal_test_acc": results["Causal (left pad)"]["test_acc"],
        "leak_acausal": leak_acausal,
        "leak_causal": leak_causal,
        "stream_diff": stream_max_diff,
        "peak_freqs": peak_freqs,
    }


# =============================================================================
# Experiment 3: Cross-Subject Zero-Shot Transfer via Euclidean Alignment (EA)
# =============================================================================

def matrix_inv_sqrt_spd(R: np.ndarray, reg_eps: float = 0.0) -> np.ndarray:
    """
    Symmetric Positive Definite inverse square root R^{-1/2} = U diag(lam^{-1/2}) U^T.
    Optional Tikhonov/shrinkage regularization reg_eps * trace(R)/C * I_C for rank-deficient data.
    """
    C = R.shape[0]
    R_sym = 0.5 * (R + R.T)
    if reg_eps > 0.0:
        mu = np.trace(R_sym) / C
        R_sym = (1.0 - reg_eps) * R_sym + reg_eps * mu * np.eye(C)
    eigvals, eigvecs = np.linalg.eigh(R_sym)
    eigvals_safe = np.maximum(eigvals, 1e-15)
    inv_sqrt_vals = 1.0 / np.sqrt(eigvals_safe)
    return (eigvecs * inv_sqrt_vals[None, :]) @ eigvecs.T


def euclidean_align_offline(X_trials: np.ndarray, reg_eps: float = 0.0) -> tuple:
    """
    He & Wu (2020) Offline Unsupervised Euclidean Alignment:
      R_bar = (1/n) sum_{i=1}^n X_i X_i^T
      X_tilde_i = R_bar^{-1/2} X_i
    """
    # Note: Using exact paper convention Sigma_i = X_i X_i^T
    covs = np.einsum("nct,ndt->ncd", X_trials, X_trials, optimize=True)
    R_bar = np.mean(covs, axis=0)
    R_inv_sqrt = matrix_inv_sqrt_spd(R_bar, reg_eps=reg_eps)
    X_aligned = np.einsum("cd,ndt->nct", R_inv_sqrt, X_trials, optimize=True)
    return X_aligned, R_bar


def euclidean_align_online_causal(
    X_trials: np.ndarray, reg_eps: float = 1e-3, buffer_size: int = 60
) -> np.ndarray:
    """
    Causal Online Unlabeled EA: at incoming trial i, estimate R_bar ONLY from unlabeled trials
    seen up to trial i (using a sliding buffer of at most `buffer_size` recent trials + shrinkage).
    """
    n_trials, C, T = X_trials.shape
    X_online = np.zeros_like(X_trials)
    cov_buffer = []
    for i in range(n_trials):
        cov_i = X_trials[i] @ X_trials[i].T
        cov_buffer.append(cov_i)
        if len(cov_buffer) > buffer_size:
            cov_buffer.pop(0)
        R_curr = np.mean(cov_buffer, axis=0)
        # Stronger shrinkage on first few trials to prevent cold-start ill-conditioning
        adaptive_shrink = max(reg_eps, 0.15 / len(cov_buffer))
        W_ea = matrix_inv_sqrt_spd(R_curr, reg_eps=adaptive_shrink)
        X_online[i] = W_ea @ X_trials[i]
    return X_online


def fit_csp_lda_binary(X_train: np.ndarray, y_train: np.ndarray, n_components: int = 4) -> dict:
    """
    Classic Binary CSP + Fisher Regularized LDA in Pure NumPy.
    """
    C = X_train.shape[1]
    covs = np.einsum("nct,ndt->ncd", X_train, X_train, optimize=True)
    # Trace-normalize per trial for scale robustness in CSP
    covs_norm = covs / (np.trace(covs, axis1=1, axis2=2)[:, None, None] + 1e-12)

    C0 = np.mean(covs_norm[y_train == 0], axis=0) + 1e-6 * np.eye(C)
    C1 = np.mean(covs_norm[y_train == 1], axis=0) + 1e-6 * np.eye(C)
    C_sum = C0 + C1

    # Generalized eigenvalue problem C0 w = lam (C0 + C1) w via whitening of C_sum
    W_white = matrix_inv_sqrt_spd(C_sum)
    S0 = W_white @ C0 @ W_white.T
    S0 = 0.5 * (S0 + S0.T)
    eigvals, U = np.linalg.eigh(S0)  # sorted ascending: smallest -> class 1, largest -> class 0

    half = n_components // 2
    sel_idx = np.concatenate([np.arange(half), np.arange(C - half, C)])
    W_csp = (W_white.T @ U[:, sel_idx]).T  # (n_components, C)

    # Extract log-variance features
    Z = np.einsum("kc,nct->nkt", W_csp, X_train, optimize=True)
    var_k = np.var(Z, axis=-1) + 1e-10
    feats = np.log(var_k / np.sum(var_k, axis=-1, keepdims=True))  # (N, n_components)

    # Fit shrinkage LDA
    mu0 = np.mean(feats[y_train == 0], axis=0)
    mu1 = np.mean(feats[y_train == 1], axis=0)
    X0_c = feats[y_train == 0] - mu0
    X1_c = feats[y_train == 1] - mu1
    Sw = (X0_c.T @ X0_c + X1_c.T @ X1_c) / (len(y_train) - 2)
    Sw += 0.05 * (np.trace(Sw) / n_components) * np.eye(n_components)

    w_lda = np.linalg.solve(Sw, mu1 - mu0)
    b_lda = -0.5 * float(w_lda @ (mu0 + mu1))
    return {"W_csp": W_csp, "w_lda": w_lda, "b_lda": b_lda}


def predict_csp_lda_binary(model: dict, X_test: np.ndarray) -> np.ndarray:
    Z = np.einsum("kc,nct->nkt", model["W_csp"], X_test, optimize=True)
    var_k = np.var(Z, axis=-1) + 1e-10
    feats = np.log(var_k / np.sum(var_k, axis=-1, keepdims=True))
    scores = feats @ model["w_lda"] + model["b_lda"]
    return (scores >= 0.0).astype(np.int64)


def generate_multisubject_mi_dataset(
    n_subjects: int = 6,
    n_trials_per_subj: int = 160,
    C: int = 12,
    T: int = 256,
    fs: float = 128.0,
    seed: int = 505,
) -> tuple:
    """
    Simulate K=6 subjects performing Left- vs. Right-Hand MI (C=12, T=256).
    Latent cortical physiology S^(k) shares anatomical topology across subjects, while each subject k
    undergoes an individual invertible Leadfield distortion M_k = P_k @ Q_cap_k @ A_base modeling:
      - Subject-specific SPD volume-conduction mixing & skull/impedance scaling P_k (eigenvalues spanning
        0.25x to 4.5x with strong off-diagonal cross-channel conduction mixing!)
      - Small realistic cap-placement / sulcus-tilt orthogonal perturbation Q_cap_k (~8-12 degrees)
    """
    rng = np.random.default_rng(seed)
    t = np.arange(T) / fs

    # Base canonical Leadfield mapping C latent cortical sources -> C scalp channels
    G_base = rng.normal(0.0, 1.0, size=(C, C))
    A_base, _ = np.linalg.qr(G_base)

    subjects_X = []
    subjects_y = []
    for k in range(n_subjects):
        # 1) Realistic cap-placement / cortical sulcus tilt orthogonal perturbation (~10-14 deg)
        skew = rng.normal(0.0, 0.055, size=(C, C))
        skew = 0.5 * (skew - skew.T)
        Q_cap_k = np.linalg.solve(np.eye(C) + skew, np.eye(C) - skew)

        # 2) Strong subject-specific SPD skull-conductivity, reference & hemisphere impedance asymmetry P_k:
        U_rand, _ = np.linalg.qr(rng.normal(0.0, 1.0, size=(C, C)))
        eig_scales = np.exp(rng.uniform(-1.5, 1.6, size=C))
        P_k = 0.25 * np.eye(C) + (U_rand * eig_scales[None, :]) @ U_rand.T

        M_k = P_k @ Q_cap_k @ A_base  # Subject-specific Leadfield

        X_k = np.zeros((n_trials_per_subj, C, T), dtype=np.float64)
        y_k = np.zeros(n_trials_per_subj, dtype=np.int64)
        labels = np.array([0] * (n_trials_per_subj // 2) + [1] * (n_trials_per_subj // 2))
        rng.shuffle(labels)

        # Realistic non-stationary background source stds (occipital alpha, frontal drift, parietal rhythm)
        bg_stds = np.linspace(2.6, 1.1, C - 4)

        for i, lbl in enumerate(labels):
            S = np.zeros((C, T), dtype=np.float64)
            # Trial-by-trial natural ERD modulation variability (realistic ~88-92% single-subject ceiling)
            erd_low = max(0.35, 0.90 + rng.normal(0.0, 0.28))
            ers_high = max(0.55, 1.65 + rng.normal(0.0, 0.28))
            amp_rh = erd_low if lbl == 0 else ers_high
            amp_lh = ers_high if lbl == 0 else erd_low

            S[0] = amp_rh * np.sin(2.0 * np.pi * (10.5 + rng.uniform(-0.8, 0.8)) * t + rng.uniform(0, 2*np.pi))
            S[1] = 0.75 * amp_rh * np.sin(2.0 * np.pi * (21.0 + rng.uniform(-1.0, 1.0)) * t + rng.uniform(0, 2*np.pi))
            S[2] = amp_lh * np.sin(2.0 * np.pi * (10.5 + rng.uniform(-0.8, 0.8)) * t + rng.uniform(0, 2*np.pi))
            S[3] = 0.75 * amp_lh * np.sin(2.0 * np.pi * (21.0 + rng.uniform(-1.0, 1.0)) * t + rng.uniform(0, 2*np.pi))

            # Remaining C-4 sources: strong trial-varying non-task cortical rhythms
            for idx_b, s_idx in enumerate(range(4, C)):
                trial_bg_scale = bg_stds[idx_b] * np.exp(rng.normal(0.0, 0.25))
                S[s_idx] = rng.normal(0.0, trial_bg_scale, size=T)

            X_k[i] = M_k @ S + rng.normal(0.0, 0.85, size=(C, T))
            y_k[i] = lbl

        subjects_X.append(X_k)
        subjects_y.append(y_k)

    return subjects_X, subjects_y


def run_experiment_3() -> dict:
    print("=" * 86)
    print("EXPERIMENT 3: Zero-Shot Cross-Subject Transfer Learning (LOSO, K=6 Subjects)")
    print("=" * 86)

    K = 6
    C = 12
    subj_X, subj_y = generate_multisubject_mi_dataset(
        n_subjects=K, n_trials_per_subj=160, C=C, T=256, fs=128.0, seed=505
    )

    # Precompute Offline EA and Online Causal EA for each subject independently (ZERO labels used!)
    subj_X_ea_off = []
    subj_X_ea_on = []
    whitening_residuals = []
    for k in range(K):
        X_off, _ = euclidean_align_offline(subj_X[k], reg_eps=0.0)
        cov_after = np.mean(np.einsum("nct,ndt->ncd", X_off, X_off, optimize=True), axis=0)
        frob_err = float(np.linalg.norm(cov_after - np.eye(C), ord="fro"))
        whitening_residuals.append(frob_err)
        subj_X_ea_off.append(X_off)
        subj_X_ea_on.append(euclidean_align_online_causal(subj_X[k], reg_eps=1e-3, buffer_size=60))

    max_frob_err = max(whitening_residuals)
    print(f"[Theorem Proof] Max || (1/n) sum X_tilde_i X_tilde_i^T - I_C ||_F across 6 subjects: {max_frob_err:.3e}")
    assert max_frob_err < 1e-13, "EA identity covariance property violated!"

    accs_unaligned = []
    accs_online_ea = []
    accs_offline_ea = []
    accs_online_warmup_first20 = []
    accs_online_steady_last100 = []

    print(
        f"\n{'Target Subj':<13} | {'Unaligned CSP-LDA':>18} | "
        f"{'Online Causal EA':>18} | {'Offline EA-CSP-LDA':>19}"
    )
    print("-" * 77)
    for target in range(K):
        src_indices = [s for s in range(K) if s != target]

        # 1. Unaligned Cross-Subject
        X_src_raw = np.concatenate([subj_X[s] for s in src_indices], axis=0)
        y_src = np.concatenate([subj_y[s] for s in src_indices], axis=0)
        clf_raw = fit_csp_lda_binary(X_src_raw, y_src, n_components=4)
        pred_raw = predict_csp_lda_binary(clf_raw, subj_X[target])
        acc_raw = float(np.mean(pred_raw == subj_y[target])) * 100.0

        # 2. Source Offline EA -> Target Online Causal Streaming EA vs Target Offline EA
        X_src_ea = np.concatenate([subj_X_ea_off[s] for s in src_indices], axis=0)
        clf_ea = fit_csp_lda_binary(X_src_ea, y_src, n_components=4)

        pred_on = predict_csp_lda_binary(clf_ea, subj_X_ea_on[target])
        acc_on = float(np.mean(pred_on == subj_y[target])) * 100.0
        acc_on_first20 = float(np.mean(pred_on[:20] == subj_y[target][:20])) * 100.0
        acc_on_last100 = float(np.mean(pred_on[60:] == subj_y[target][60:])) * 100.0

        pred_off = predict_csp_lda_binary(clf_ea, subj_X_ea_off[target])
        acc_off = float(np.mean(pred_off == subj_y[target])) * 100.0

        accs_unaligned.append(acc_raw)
        accs_online_ea.append(acc_on)
        accs_offline_ea.append(acc_off)
        accs_online_warmup_first20.append(acc_on_first20)
        accs_online_steady_last100.append(acc_on_last100)

        print(
            f"Subject S{target+1:<4d} | {acc_raw:>17.2f}% | "
            f"{acc_on:>17.2f}% | {acc_off:>18.2f}%"
        )

    print("-" * 77)
    mean_raw = float(np.mean(accs_unaligned))
    mean_on = float(np.mean(accs_online_ea))
    mean_off = float(np.mean(accs_offline_ea))
    print(
        f"{'LOSO Mean':<13} | {mean_raw:>17.2f}% | "
        f"{mean_on:>17.2f}% | {mean_off:>18.2f}%"
    )
    print(
        f"[Cold-Start Curve] Online Causal EA accuracy: First 20 unlabeled trials = "
        f"{np.mean(accs_online_warmup_first20):.2f}% -> Trials 61..160 steady state = "
        f"{np.mean(accs_online_steady_last100):.2f}%"
    )

    # CAR Rank-Deficiency Pitfall & Shrinkage Rescue Verification
    H_car = np.eye(C) - np.ones((C, C)) / C
    X_car = np.einsum("cd,ndt->nct", H_car, subj_X[0])
    cov_car = np.mean(np.einsum("nct,ndt->ncd", X_car, X_car), axis=0)
    eigvals_car = np.linalg.eigvalsh(0.5 * (cov_car + cov_car.T))
    cond_unreg = float(eigvals_car[-1] / max(abs(eigvals_car[0]), 1e-30))

    W_naive_car = matrix_inv_sqrt_spd(cov_car, reg_eps=0.0)
    W_shrunk_car = matrix_inv_sqrt_spd(cov_car, reg_eps=1e-2)
    norm_naive = float(np.linalg.norm(W_naive_car, ord=2))
    norm_shrunk = float(np.linalg.norm(W_shrunk_car, ord=2))

    print(f"\n[CAR Rank-Deficiency Safeguard Audit (C={C}, rank={C-1})]:")
    print(f"  Smallest eigenvalue after CAR : {eigvals_car[0]:.3e} (Condition Number = {cond_unreg:.2e})")
    print(f"  Unregularized ||R_bar^(-1/2)||_2 : {norm_naive:.3e} (EXPLODES along 1_C nullspace!)")
    print(f"  Shrinkage (eps=0.01) ||R_shrunk^(-1/2)||_2 : {norm_shrunk:.4f} (Numerically stable!)")
    print()

    return {
        "max_frob_err": max_frob_err,
        "mean_raw": mean_raw,
        "mean_online": mean_on,
        "mean_offline": mean_off,
        "warmup_20": float(np.mean(accs_online_warmup_first20)),
        "steady_100": float(np.mean(accs_online_steady_last100)),
        "car_min_eig": float(eigvals_car[0]),
        "car_norm_naive": norm_naive,
        "car_norm_shrunk": norm_shrunk,
        "accs_unaligned": accs_unaligned,
        "accs_online_ea": accs_online_ea,
        "accs_offline_ea": accs_offline_ea,
    }


def maybe_plot_summary(exp2_res: dict, exp3_res: dict) -> None:
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("[Plot] matplotlib not installed in default sandbox Python; skipping optional PNG export.")
        return

    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "week05_lab_results.png")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    subjects = [f"S{i+1}" for i in range(len(exp3_res["accs_unaligned"]))]
    x = np.arange(len(subjects))
    w = 0.26
    axes[0].bar(x - w, exp3_res["accs_unaligned"], width=w, label="Unaligned")
    axes[0].bar(x, exp3_res["accs_online_ea"], width=w, label="Online Causal EA")
    axes[0].bar(x + w, exp3_res["accs_offline_ea"], width=w, label="Offline EA")
    axes[0].axhline(50.0, linestyle="--", color="gray", linewidth=1.0)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(subjects)
    axes[0].set_ylabel("Zero-Shot Accuracy (%)")
    axes[0].set_title("Exp 3: Cross-Subject Zero-Shot Transfer (LOSO)")
    axes[0].legend()

    axes[1].bar(
        ["Acausal EEGNet", "Causal EEGNet"],
        [exp2_res["acausal_test_acc"], exp2_res["causal_test_acc"]],
        color=["#4C72B0", "#55A868"],
    )
    axes[1].axhline(25.0, linestyle="--", color="gray", linewidth=1.0, label="4-Class Chance (25%)")
    axes[1].set_ylabel("Test Accuracy (%)")
    axes[1].set_title("Exp 2: Causal vs. Acausal Compact EEGNet")
    axes[1].legend()

    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"[Plot] Saved summary figure to {out_path}")


if __name__ == "__main__":
    run_experiment_1()
    res2 = run_experiment_2()
    res3 = run_experiment_3()
    maybe_plot_summary(res2, res3)
    print("ALL WEEK 05 LAB VERIFICATIONS PASSED SUCCESSFULLY (EXIT CODE 0).")
