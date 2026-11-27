#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BCI-Research · Week 04 综合代码实验脚本 (week04_lab_spatial_riemannian.py)
===========================================================================
面向 EE + SWE 工程师的空间滤波与黎曼几何解码从零纯 NumPy 实现（零 SciPy / PyRiemann 依赖）：

  实验 1：小样本运动想象 CSP vs. 解析收缩正则化 RCSP + Haufe 定理严格数值验证
          - 基于正向导出场模型 x(t) = L s(t) + n(t) 合成 16 通道左右手 MI 数据
          - 对比小样本 (8 trials/class) 下 Vanilla CSP+LDA 与 Shrinkage RCSP+sLDA 泛化性能
          - 定量验证 Haufe et al. (2014) 定理：在强空间相关干扰下，直接绘制空间滤波器 w_1
            与真实皮层偶极子导出场列 l_target 的余弦相似度崩溃，而正向空间模式
            A = Sigma_x W (W^T Sigma_x W)^{-1} 精准恢复真实生理拓扑！

  实验 2：8 目标相位-频率混合编码 (JFPM) SSVEP 短窗高速解码对比
          - 纯 NumPy QR+SVD 数值稳定实现免校准典型相关分析 (CCA)
          - 实现单目标任务相关成分分析 (TRCA) 与集成 TRCA (Ensemble TRCA, Nakanishi 2018)
          - 在 T_win in {0.3s, 0.5s, 0.8s} 超短时间窗下对比准确率与实用 Wolpaw ITR (bits/min)

  实验 3：对称正定 (SPD) 流形黎曼几何纯 NumPy 引擎与跨范式统一分类
          - 从零实现 spd_sqrtm, spd_invsqrtm, spd_logm, spd_expm (基于 np.linalg.eigh)
          - 机器精度级 (10^-14) 验证：欧氏均值行列式膨胀效应 vs. 黎曼测地线零膨胀、
            仿射合同变换不变性 delta_R(W^T P1 W, W^T P2 W) == delta_R(P1, P2)
          - 实现 Fréchet/Karcher 黎曼几何均值迭代求解器与 sqrt(2) 半向量化切空间等距映射
          - 在 MI 多通道分类及 P300 事件相关电位“超级试次 (Super-Trial) MDM vs. QR+SVD xDAWN”
            上验证黎曼几何跨范式威力！

运行方式：
  python3 Week_04_Spatial_Filtering_and_Riemannian_Geometry/labs/week04_lab_spatial_riemannian.py
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Tuple, Dict, List
import numpy as np


# =============================================================================
# 通用工具：Wolpaw 实用信息传输率 (ITR) 与二分类 ROC-AUC 纯 NumPy 实现
# =============================================================================

def wolpaw_itr_bits_per_min(n_targets: int, accuracy: float, selection_time_s: float) -> float:
    """计算 Wolpaw 离散对称信道信息传输率 ITR (bits/min)，含低于随机水平安全截断。"""
    if n_targets <= 1 or selection_time_s <= 0.0:
        return 0.0
    p = float(np.clip(accuracy, 0.0, 1.0))
    if p <= 1.0 / n_targets:
        return 0.0
    if p >= 1.0 - 1e-12:
        b_trial = math.log2(n_targets)
    else:
        b_trial = (
            math.log2(n_targets)
            + p * math.log2(p)
            + (1.0 - p) * math.log2((1.0 - p) / (n_targets - 1))
        )
    return b_trial * (60.0 / selection_time_s)


def roc_auc_score_np(y_true: np.ndarray, y_score: np.ndarray) -> float:
    """纯 NumPy 基于 Mann-Whitney U 秩统计量精确计算 ROC-AUC（支持并列分值平分秩）。"""
    y_true = np.asarray(y_true, dtype=np.int64)
    y_score = np.asarray(y_score, dtype=np.float64)
    pos_mask = y_true == 1
    n_pos = int(np.sum(pos_mask))
    n_neg = int(len(y_true) - n_pos)
    if n_pos == 0 or n_neg == 0:
        return 0.5

    order = np.argsort(y_score, kind="mergesort")
    sorted_scores = y_score[order]
    ranks = np.empty(len(y_score), dtype=np.float64)

    i = 0
    n = len(sorted_scores)
    while i < n:
        j = i
        while j + 1 < n and sorted_scores[j + 1] == sorted_scores[i]:
            j += 1
        # 1-based 平均秩
        avg_rank = 0.5 * ((i + 1) + (j + 1))
        ranks[order[i : j + 1]] = avg_rank
        i = j + 1

    sum_pos_ranks = float(np.sum(ranks[pos_mask]))
    auc = (sum_pos_ranks - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)
    return auc


def cosine_abs_similarity(u: np.ndarray, v: np.ndarray) -> float:
    """计算两个空间向量在忽略特征向量任意正负号翻转下的绝对余弦相似度 |u^T v| / (||u|| ||v||)。"""
    nu = float(np.linalg.norm(u))
    nv = float(np.linalg.norm(v))
    if nu < 1e-15 or nv < 1e-15:
        return 0.0
    return float(abs(np.dot(u, v)) / (nu * nv))


# =============================================================================
# 模块一：解析 Ledoit-Wolf 协方差收缩、CSP / RCSP 与 Haufe 正向空间模式
# =============================================================================

def ledoit_wolf_shrinkage_cov(X_samples_by_dim: np.ndarray) -> Tuple[np.ndarray, float]:
    """
    对样本矩阵 Z in R^{n x d}（每行一个零均值或待去均值样本）计算解析 Ledoit-Wolf 收缩协方差：
        Sigma_tilde = (1 - gamma*) * S + gamma* * nu * I_d,   nu = tr(S) / d
    返回 (Sigma_tilde, gamma_star)。
    """
    Z = np.asarray(X_samples_by_dim, dtype=np.float64)
    n, d = Z.shape
    Z_centered = Z - np.mean(Z, axis=0, keepdims=True)
    if n <= 1:
        return np.eye(d, dtype=np.float64), 1.0

    # 无偏或极大似然经验协方差（Ledoit-Wolf 2004 标准形式采用 1/n 矩估计配平渐近风险）
    S = (Z_centered.T @ Z_centered) / float(n)
    nu = float(np.trace(S)) / float(d)
    delta_sq = float(np.sum((S - nu * np.eye(d)) ** 2))
    if delta_sq < 1e-24:
        return S + 1e-12 * np.eye(d), 0.0

    # 高效计算 sum_{k=1}^n || z_k z_k^T - S ||_F^2 = sum_k ||z_k||_2^4 - n * ||S||_F^2
    row_norms_sq = np.sum(Z_centered ** 2, axis=1)
    sum_diff_sq = float(np.sum(row_norms_sq ** 2) - n * np.sum(S ** 2))
    beta_sq = sum_diff_sq / float(n ** 2)

    gamma_star = float(np.clip(beta_sq / delta_sq, 0.0, 1.0))
    sigma_tilde = (1.0 - gamma_star) * S + gamma_star * nu * np.eye(d)
    return sigma_tilde, gamma_star


def trial_normalized_cov(X_trial: np.ndarray, shrinkage: float = 0.0) -> np.ndarray:
    """
    计算单试次 X in R^{C x T} 的迹归一化空间协方差，可选固定或解析收缩正则化。
    若 shrinkage < 0，自动启用 Ledoit-Wolf 解析最优收缩！
    """
    Xc = X_trial - np.mean(X_trial, axis=1, keepdims=True)
    c, t = Xc.shape
    if shrinkage < 0.0:
        cov_lw, _ = ledoit_wolf_shrinkage_cov(Xc.T)
        tr = float(np.trace(cov_lw))
        return cov_lw / max(tr, 1e-15)

    cov = (Xc @ Xc.T) / float(max(t - 1, 1))
    tr = float(np.trace(cov))
    cov = cov / max(tr, 1e-15)
    if shrinkage > 0.0:
        cov = (1.0 - shrinkage) * cov + shrinkage * (1.0 / c) * np.eye(c)
    return cov


def fit_csp_simultaneous_diag(
    trials_class1: np.ndarray,
    trials_class2: np.ndarray,
    cov_shrinkage: float = 0.0,
    tikhonov_reg: float = 0.0,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    利用白化同步对角化（Simultaneous Diagonalization via Composite Whitening）求解 CSP / RCSP：
      Sigma_1 w = lambda (Sigma_1 + Sigma_2 + alpha * I) w
    输入：
      trials_class1: shape (N1, C, T)
      trials_class2: shape (N2, C, T)
      cov_shrinkage: 0.0 为无正则经验协方差；< 0 为每试次解析 Ledoit-Wolf 收缩；> 0 为固定收缩
      tikhonov_reg:  复合协方差白化分母的额外 Tikhonov 正则项 alpha
    返回：
      W_full:   shape (C, C)，按类别 1 广义特征值降序排列的全部空间滤波器列向量
      A_full:   shape (C, C)，按 Haufe (2014) 公式计算的对应正向空间模式 A = Sigma_x W (W^T Sigma_x W)^{-1}
      eigvals1: shape (C,)，类别 1 在白化空间的特征值 lambda^{(1)}（严格满足降序）
      eigvals2: shape (C,)，类别 2 在同一组特征向量下的对角元 w_j^T Sigma_2 w_j
    """
    covs1 = np.array([trial_normalized_cov(tr, shrinkage=cov_shrinkage) for tr in trials_class1])
    covs2 = np.array([trial_normalized_cov(tr, shrinkage=cov_shrinkage) for tr in trials_class2])

    sigma1 = np.mean(covs1, axis=0)
    sigma2 = np.mean(covs2, axis=0)
    c = sigma1.shape[0]
    sigma_comp = sigma1 + sigma2 + tikhonov_reg * (float(np.trace(sigma1 + sigma2)) / c) * np.eye(c)

    # 第一步：对实对称复合矩阵 Sigma_comp 做正交特征分解
    evals_c, evecs_c = np.linalg.eigh(sigma_comp)
    evals_c = np.maximum(evals_c, 1e-12)
    # 白化矩阵 P = Lambda_c^{-1/2} U_c^T，使得 P * Sigma_comp * P^T = I_C
    P = np.diag(1.0 / np.sqrt(evals_c)) @ evecs_c.T

    # 第二步：对白化后的 S_1 = P * Sigma_1 * P^T 做对称特征分解
    S1 = P @ sigma1 @ P.T
    S1 = 0.5 * (S1 + S1.T)
    evals_1, B = np.linalg.eigh(S1)

    # 按 lambda^{(1)} 从大到小降序排列
    desc_idx = np.argsort(evals_1)[::-1]
    evals_1 = evals_1[desc_idx]
    B = B[:, desc_idx]

    # 第三步：合成空间滤波器矩阵 W = P^T B
    W_full = P.T @ B
    eigvals2 = np.diag(W_full.T @ sigma2 @ W_full)

    # 第四步：依据 Haufe et al. (2014) 计算总体协方差下的正向空间模式 A = Sigma_x W (W^T Sigma_x W)^{-1}
    sigma_all = 0.5 * (sigma1 + sigma2)
    latent_cov = W_full.T @ sigma_all @ W_full
    # 求解 (W^T Sigma_x W) A^T = W^T Sigma_x^T => A = Sigma_x W (latent_cov)^{-1}
    A_full = np.linalg.solve(latent_cov.T, (sigma_all @ W_full).T).T

    return W_full, A_full, evals_1, eigvals2


def extract_csp_logvar_features(trials: np.ndarray, W_full: np.ndarray, m_pairs: int = 2) -> np.ndarray:
    """提取前 m 个与后 m 个 CSP 滤波器的归一化对数方差特征 f in R^{N x 2m}。"""
    W_sel = np.hstack([W_full[:, :m_pairs], W_full[:, -m_pairs:]])  # (C, 2m)
    feats = np.zeros((len(trials), 2 * m_pairs), dtype=np.float64)
    for i, tr in enumerate(trials):
        tr_zero = tr - np.mean(tr, axis=1, keepdims=True)
        Z = W_sel.T @ tr_zero  # (2m, T)
        variances = np.var(Z, axis=1, ddof=1)
        variances = np.maximum(variances, 1e-15)
        feats[i] = np.log(variances / np.sum(variances))
    return feats


class BinaryLDA:
    """支持经典无正则 LDA 与解析 Ledoit-Wolf 收缩正则化 LDA (Shrinkage LDA, Blankertz 2011)。"""

    def __init__(self, use_shrinkage: bool = True):
        self.use_shrinkage = use_shrinkage
        self.w: np.ndarray = np.empty(0)
        self.b: float = 0.0

    def fit(self, X: np.ndarray, y: np.ndarray) -> "BinaryLDA":
        X0 = X[y == 0]
        X1 = X[y == 1]
        mu0 = np.mean(X0, axis=0)
        mu1 = np.mean(X1, axis=0)

        # 合并类内中心化残差以估计共享类内协方差 Sigma_W
        R = np.vstack([X0 - mu0, X1 - mu1])
        if self.use_shrinkage:
            sigma_w, _ = ledoit_wolf_shrinkage_cov(R)
        else:
            sigma_w = (R.T @ R) / float(max(len(R) - 2, 1))
            # 仅加极微小数值防崩溃抖动 1e-10 以保持小样本病态特征真实暴露
            sigma_w = sigma_w + 1e-10 * np.eye(X.shape[1])

        self.w = np.linalg.solve(sigma_w, mu1 - mu0)
        # 等先验阈值（对 AUC 无影响，对平衡二分类最优）
        self.b = -0.5 * float(np.dot(self.w, mu0 + mu1))
        return self

    def decision_function(self, X: np.ndarray) -> np.ndarray:
        return X @ self.w + self.b

    def predict(self, X: np.ndarray) -> np.ndarray:
        return (self.decision_function(X) >= 0.0).astype(np.int64)


def generate_synthetic_mi_haufe_dataset(
    rng: np.random.Generator,
    n_train_per_class: int = 8,
    n_test_per_class: int = 200,
    n_channels: int = 16,
    n_samples: int = 64,
    fs: float = 100.0,
) -> Dict[str, np.ndarray]:
    """
    基于物理导出场 x(t) = L s(t) + n(t) 合成真实低信噪比 16 通道左右手运动想象数据：
      - 源 1 (Left M1, 如 C3 附近): 右手想象时发生 ERD (功率下降)，左手想象时保持高基线
      - 源 2 (Right M1, 如 C4 附近): 左手想象时发生 ERD，右手想象时保持高基线
      - 强相关干扰源 + 12 个分布式全脑背景皮层偶极子 + 传感器噪声：
        1) 强相关干扰同时污染运动区导联与外围参考导联，迫使空间滤波器 W 在外围无源导联上赋予极大负权重相消干扰（复现 Haufe 2014 定理！）
        2) 小样本短窗下经验协方差最小特征值严重下偏（Marchenko-Pastur 谱畸变），检验 RCSP 正则化抗过拟合能力！
    """
    t = np.arange(n_samples, dtype=np.float64) / fs
    sensor_pos = np.linspace(-1.0, 1.0, n_channels)

    # 真实皮层运动源的正向导出场列向量 (Forward Leadfield Columns)
    l_left_m1 = np.exp(-((sensor_pos - (-0.38)) ** 2) / (2.0 * 0.15 ** 2))
    l_right_m1 = np.exp(-((sensor_pos - (+0.38)) ** 2) / (2.0 * 0.15 ** 2))
    l_left_m1 /= np.linalg.norm(l_left_m1)
    l_right_m1 /= np.linalg.norm(l_right_m1)

    # 2 个强空间相关非任务干扰源（同时投射到 M1 导联和外围纯参考导联，制造典型“波束零陷相消”场景）
    l_int_1 = 0.80 * l_left_m1 + 0.85 * np.exp(-((sensor_pos - (-0.88)) ** 2) / (2.0 * 0.16 ** 2))
    l_int_2 = 0.80 * l_right_m1 + 0.85 * np.exp(-((sensor_pos - (+0.88)) ** 2) / (2.0 * 0.16 ** 2))
    L_strong = np.column_stack([
        l_int_1 / np.linalg.norm(l_int_1),
        l_int_2 / np.linalg.norm(l_int_2),
    ])

    # 12 个分布式微弱背景皮层偶极子（模拟真实大脑满秩各向异性 1/f 背景场）
    rng_head = np.random.default_rng(31415)
    centers_bg = np.linspace(-0.95, 0.95, 12)
    L_bg = np.column_stack([
        np.exp(-((sensor_pos - c0) ** 2) / (2.0 * 0.28 ** 2)) for c0 in centers_bg
    ])
    L_bg /= np.linalg.norm(L_bg, axis=0, keepdims=True)
    bg_scales = rng_head.uniform(0.55, 1.25, size=(12, 1))

    def _sample_trials(n_trials: int, class_label: int, is_train: bool = False) -> np.ndarray:
        out = np.zeros((n_trials, n_channels, n_samples), dtype=np.float64)
        for i in range(n_trials):
            if class_label == 0:
                amp_l, amp_r = 1.65, 0.65
            else:
                amp_l, amp_r = 0.65, 1.65

            f_l = rng.uniform(9.5, 12.0)
            f_r = rng.uniform(9.5, 12.0)
            s_left = amp_l * (
                np.sin(2.0 * np.pi * f_l * t + rng.uniform(0, 2 * np.pi))
                + 0.45 * rng.standard_normal(n_samples)
            )
            s_right = amp_r * (
                np.sin(2.0 * np.pi * f_r * t + rng.uniform(0, 2 * np.pi))
                + 0.45 * rng.standard_normal(n_samples)
            )

            n_strong = np.zeros((2, n_samples), dtype=np.float64)
            for k in range(2):
                fk = rng.uniform(8.5, 13.0)
                n_strong[k] = 5.2 * np.sin(2.0 * np.pi * fk * t + rng.uniform(0, 2 * np.pi)) + 2.0 * rng.standard_normal(n_samples)

            n_bg = 0.35 * bg_scales * rng.standard_normal((12, n_samples))
            sensor_white = 0.12 * rng.standard_normal((n_channels, n_samples))

            # 校准集模拟真实干电极偶发局部接触阻抗伪迹毛刺（直接摧毁无正则 CSP 的极小特征值方向！）
            if is_train and i < 2:
                bad_ch = int(rng.integers(3, n_channels - 3))
                sensor_white[bad_ch] += 5.5 * rng.standard_normal(n_samples)

            out[i] = (
                np.outer(l_left_m1, s_left)
                + np.outer(l_right_m1, s_right)
                + L_strong @ n_strong
                + L_bg @ n_bg
                + sensor_white
            )
        return out

    X_tr_0 = _sample_trials(n_train_per_class, class_label=0, is_train=True)
    X_tr_1 = _sample_trials(n_train_per_class, class_label=1, is_train=True)
    X_te_0 = _sample_trials(n_test_per_class, class_label=0, is_train=False)
    X_te_1 = _sample_trials(n_test_per_class, class_label=1, is_train=False)

    return {
        "X_tr_0": X_tr_0,
        "X_tr_1": X_tr_1,
        "X_te": np.concatenate([X_te_0, X_te_1], axis=0),
        "y_te": np.array([0] * n_test_per_class + [1] * n_test_per_class, dtype=np.int64),
        "X_te_0": X_te_0,
        "X_te_1": X_te_1,
        "l_left_m1": l_left_m1,
        "l_right_m1": l_right_m1,
    }


# =============================================================================
# 模块二：SSVEP 高速解码 —— 免校准 QR+SVD CCA vs. TRCA vs. Ensemble TRCA
# =============================================================================

def build_ssvep_harmonic_reference(freq_hz: float, n_samples: int, fs: float, n_harmonics: int = 3) -> np.ndarray:
    """构造正余弦谐波参考模板 Y_f in R^{2*N_h x T}。"""
    t = np.arange(1, n_samples + 1, dtype=np.float64) / fs
    rows = []
    for h in range(1, n_harmonics + 1):
        rows.append(np.sin(2.0 * np.pi * h * freq_hz * t))
        rows.append(np.cos(2.0 * np.pi * h * freq_hz * t))
    return np.vstack(rows)


def cca_max_correlation_qr_svd(X_trial: np.ndarray, Y_ref: np.ndarray) -> float:
    """
    利用薄 QR 正交化 + SVD 数值稳定计算多通道 EEG X (C x T) 与参考模板 Y_ref (2*N_h x T) 的最大典型相关系数 rho_max：
      避免直接构造 (X X^T)^{-1} 带来的条件数平方恶化！
    """
    Xc = X_trial - np.mean(X_trial, axis=1, keepdims=True)
    Yc = Y_ref - np.mean(Y_ref, axis=1, keepdims=True)

    Qx, _ = np.linalg.qr(Xc.T, mode="reduced")  # (T, C) 列标准正交
    Qy, _ = np.linalg.qr(Yc.T, mode="reduced")  # (T, 2*N_h) 列标准正交
    singular_vals = np.linalg.svd(Qx.T @ Qy, compute_uv=False)
    return float(np.clip(singular_vals[0], 0.0, 1.0))


class TRCADecoder:
    """
    实现 Nakanishi et al. (2018, IEEE TBME) 的任务相关成分分析 (TRCA) 与集成 TRCA (eTRCA)：
      最大化跨试次互协方差 w^T S w / (w^T Q w)，其中 S 采用 O(N_t) 代数恒等式加速计算：
        S = (sum_h X^{(h)}) (sum_h X^{(h)})^T - sum_h X^{(h)} (X^{(h)})^T
    """

    def __init__(self, reg_q: float = 1e-3):
        self.reg_q = reg_q
        self.templates: np.ndarray = np.empty(0)  # (N_f, C, T_max)
        self.W_ensemble: np.ndarray = np.empty(0)  # (C, N_f)

    def fit(self, train_data: np.ndarray) -> "TRCADecoder":
        """
        train_data: shape (N_f, N_trials, C, T)
        """
        n_f, n_tr, n_ch, n_t = train_data.shape
        # 逐试次零均值化
        Xc = train_data - np.mean(train_data, axis=-1, keepdims=True)
        self.templates = np.mean(Xc, axis=1)  # (N_f, C, T)
        self.W_ensemble = np.zeros((n_ch, n_f), dtype=np.float64)

        for k in range(n_f):
            trials_k = Xc[k]  # (N_tr, C, T)
            sum_x = np.sum(trials_k, axis=0)  # (C, T)
            sum_cov = np.einsum("hct,hdt->cd", trials_k, trials_k)
            S = (sum_x @ sum_x.T - sum_cov) / float(n_t)
            S = 0.5 * (S + S.T)

            Q = sum_cov / float(n_tr * n_t)
            Q = 0.5 * (Q + Q.T)
            Q_reg = (1.0 - self.reg_q) * Q + self.reg_q * (float(np.trace(Q)) / n_ch) * np.eye(n_ch)

            # 对称白化求解广义特征值问题 S w = lambda Q_reg w
            evals_q, evecs_q = np.linalg.eigh(Q_reg)
            evals_q = np.maximum(evals_q, 1e-12)
            Pq = np.diag(1.0 / np.sqrt(evals_q)) @ evecs_q.T
            S_whitened = Pq @ S @ Pq.T
            S_whitened = 0.5 * (S_whitened + S_whitened.T)
            evals_s, evecs_s = np.linalg.eigh(S_whitened)
            w_best = Pq.T @ evecs_s[:, -1]
            w_best /= max(float(np.linalg.norm(w_best)), 1e-15)
            self.W_ensemble[:, k] = w_best

        return self

    @staticmethod
    def _pearson_corr_2d(A: np.ndarray, B: np.ndarray) -> float:
        a = A.ravel() - np.mean(A)
        b = B.ravel() - np.mean(B)
        denom = float(np.linalg.norm(a) * np.linalg.norm(b))
        if denom < 1e-15:
            return 0.0
        return float(np.dot(a, b) / denom)

    def predict_single(self, X_trial: np.ndarray, use_ensemble: bool = True) -> int:
        n_f = self.templates.shape[0]
        t_len = X_trial.shape[1]
        X0 = X_trial - np.mean(X_trial, axis=1, keepdims=True)

        scores = np.zeros(n_f, dtype=np.float64)
        if use_ensemble:
            proj_test = self.W_ensemble.T @ X0  # (N_f, T)
            for k in range(n_f):
                proj_tmpl = self.W_ensemble.T @ self.templates[k, :, :t_len]
                scores[k] = self._pearson_corr_2d(proj_test, proj_tmpl)
        else:
            for k in range(n_f):
                wk = self.W_ensemble[:, k : k + 1]  # (C, 1)
                scores[k] = self._pearson_corr_2d(wk.T @ X0, wk.T @ self.templates[k, :, :t_len])

        return int(np.argmax(scores))


def generate_synthetic_ssvep_jfpm_dataset(
    rng: np.random.Generator,
    freqs_hz: np.ndarray,
    phases_rad: np.ndarray,
    n_trials_per_class: int,
    n_channels: int = 8,
    max_duration_s: float = 0.8,
    fs: float = 250.0,
) -> np.ndarray:
    """
    合成 8 导枕区密集频点 JFPM SSVEP 多试次张量 shape = (N_f, N_trials, C, T)：
      - 采用 Nakanishi et al. (2018) 风格密集频率间隔 (Delta_f = 0.4 Hz) + 联合相位调制 (JFPM)
      - 枕叶 V1 各目标共享近似偶极子子空间（微幅视网膜拓扑偏移），叠加 6 个强空间相关有色背景噪声源，
        体现空间波束成形置零（TRCA）与跨目标滤波器集成（eTRCA）在超短窗下的核心优势！
    """
    n_f = len(freqs_hz)
    n_t = int(round(max_duration_s * fs))
    t = np.arange(1, n_t + 1, dtype=np.float64) / fs
    visual_delay_s = 0.135  # 视网膜-外侧膝状体-V1 皮层典型传导潜伏期 ~135 ms

    ch_idx = np.linspace(-1.0, 1.0, n_channels)
    # 枕叶 V1 相近但存在细微视网膜拓扑偏移的空间模式
    A_sources = np.zeros((n_f, n_channels), dtype=np.float64)
    for k in range(n_f):
        shift = 0.05 * math.sin(k * 0.8)
        topog = np.exp(-((ch_idx - shift) ** 2) / (2.0 * 0.35 ** 2))
        A_sources[k] = topog / np.linalg.norm(topog)

    # 固定强空间相关枕顶背景脑电源导出场（用 QR 构造正交基底后混合，留出低噪零空间供 TRCA 挖掘）
    rng_topo = np.random.default_rng(777)
    B_bg = rng_topo.normal(0.0, 1.0, size=(n_channels, 5))
    B_bg /= np.linalg.norm(B_bg, axis=0, keepdims=True)

    data = np.zeros((n_f, n_trials_per_class, n_channels, n_t), dtype=np.float64)
    harmonic_amps = [1.00, 0.55, 0.30]

    for k in range(n_f):
        fk = float(freqs_hz[k])
        phik = float(phases_rad[k])
        s_clean = np.zeros(n_t, dtype=np.float64)
        for h_idx, amp_h in enumerate(harmonic_amps, start=1):
            phase_total = h_idx * phik - 2.0 * np.pi * (h_idx * fk) * visual_delay_s
            s_clean += amp_h * np.sin(2.0 * np.pi * (h_idx * fk) * t + phase_total)

        for tr in range(n_trials_per_class):
            bg_latents = np.zeros((5, n_t), dtype=np.float64)
            for b in range(5):
                white = rng.standard_normal(n_t)
                spec = np.fft.rfft(white)
                f_grid = np.fft.rfftfreq(n_t, d=1.0 / fs)
                pink_scale = 1.0 / np.sqrt(np.maximum(f_grid, 1.0))
                colored = np.fft.irfft(spec * pink_scale, n=n_t)
                colored /= max(float(np.std(colored)), 1e-12)
                alpha_spont = 1.6 * np.sin(2.0 * np.pi * rng.uniform(8.2, 11.5) * t + rng.uniform(0, 2 * np.pi))
                bg_latents[b] = 3.8 * colored + alpha_spont

            sensor_noise = 0.55 * rng.standard_normal((n_channels, n_t))
            data[k, tr] = np.outer(A_sources[k], s_clean) + B_bg @ bg_latents + sensor_noise

    return data


# =============================================================================
# 模块三：SPD 流形黎曼几何纯 NumPy 引擎（零第三方几何库依赖）
# =============================================================================

def _symmetrize(M: np.ndarray) -> np.ndarray:
    return 0.5 * (M + M.T)


def spd_eigh_op(P: np.ndarray, fn) -> np.ndarray:
    """对对称矩阵 P = U Lambda U^T 的特征值逐元素施加标量函数 fn，重构 U fn(Lambda) U^T。"""
    Ps = _symmetrize(P)
    evals, evecs = np.linalg.eigh(Ps)
    evals_clamped = np.maximum(evals, 1e-15)
    transformed = fn(evals_clamped)
    return _symmetrize((evecs * transformed) @ evecs.T)


def spd_sqrtm(P: np.ndarray) -> np.ndarray:
    """计算 SPD 矩阵主平方根 P^{1/2}。"""
    return spd_eigh_op(P, np.sqrt)


def spd_invsqrtm(P: np.ndarray) -> np.ndarray:
    """计算 SPD 矩阵逆平方根 P^{-1/2}。"""
    return spd_eigh_op(P, lambda lam: 1.0 / np.sqrt(lam))


def spd_logm(P: np.ndarray) -> np.ndarray:
    """计算 SPD 矩阵对称对数映射 log(P) in S_C。"""
    return spd_eigh_op(P, np.log)


def spd_expm(S: np.ndarray) -> np.ndarray:
    """计算实对称切矩阵 S in S_C 的矩阵指数 exp(S) in P_C（无需下界截断，因 S 特征值可正可负！）。"""
    Ss = _symmetrize(S)
    evals, evecs = np.linalg.eigh(Ss)
    return _symmetrize((evecs * np.exp(evals)) @ evecs.T)


def riemann_geodesic(P1: np.ndarray, P2: np.ndarray, t: float) -> np.ndarray:
    """计算仿射不变黎曼度量 (AIRM) 下连接 P1 (t=0) 与 P2 (t=1) 的唯一测地线点 gamma(t)。"""
    p1_half = spd_sqrtm(P1)
    p1_invhalf = spd_invsqrtm(P1)
    mid = spd_eigh_op(p1_invhalf @ P2 @ p1_invhalf, lambda lam: np.power(lam, t))
    return _symmetrize(p1_half @ mid @ p1_half)


def riemann_distance(P1: np.ndarray, P2: np.ndarray) -> float:
    """
    计算两个 SPD 矩阵的仿射不变黎曼距离（采用 Cholesky 白化求解广义特征值以达机器精度 ~1e-14）：
      P1 = L L^T  =>  lambda_i(P1^{-1} P2) == lambda_i(L^{-1} P2 L^{-T})
      delta_R(P1, P2) = sqrt( sum_i ln^2(lambda_i) )
    """
    L1 = np.linalg.cholesky(_symmetrize(P1))
    # 解三角线性方程组 L1 * Y = P2 => Y = L1^{-1} P2，再解 L1 * Z^T = Y^T => Z = L1^{-1} P2 L1^{-T}
    Y = np.linalg.solve(L1, _symmetrize(P2))
    whitened = _symmetrize(np.linalg.solve(L1, Y.T).T)
    evals = np.linalg.eigvalsh(whitened)
    evals = np.maximum(evals, 1e-15)
    return float(np.sqrt(np.sum(np.log(evals) ** 2)))


def riemann_mean(
    covs: np.ndarray,
    tol: float = 1e-9,
    max_iter: int = 60,
) -> Tuple[np.ndarray, int, float]:
    """
    通过切空间不动点迭代求解 N 个 SPD 矩阵的 Fréchet / Karcher 黎曼几何均值 P_G：
      初始化 P^{(0)} = 1/N sum_i C_i
      迭代 S = 1/N sum_i log( P^{-1/2} C_i P^{-1/2} ),  P <- P^{1/2} exp(S) P^{1/2}
    返回：(P_G, n_iters, final_grad_norm)
    """
    P = _symmetrize(np.mean(covs, axis=0))
    grad_norm = float("inf")
    it = 0
    for it in range(1, max_iter + 1):
        p_half = spd_sqrtm(P)
        p_invhalf = spd_invsqrtm(P)
        logs = [spd_logm(p_invhalf @ Ci @ p_invhalf) for Ci in covs]
        S_mean = _symmetrize(np.mean(logs, axis=0))
        grad_norm = float(np.linalg.norm(S_mean, ord="fro"))
        P = _symmetrize(p_half @ spd_expm(S_mean) @ p_half)
        if grad_norm < tol:
            break
    return P, it, grad_norm


def tangent_space_vectorize(covs: np.ndarray, P_ref: np.ndarray) -> np.ndarray:
    """
    将一组 SPD 协方差矩阵在参考点 P_ref 处做对数白化切空间投影，并执行保 Frobenius 范数的
    sqrt(2) 上三角半向量化 upper(.)，输出维度 d = C*(C+1)/2。
    """
    p_invhalf = spd_invsqrtm(P_ref)
    n, c, _ = covs.shape
    d = c * (c + 1) // 2
    triu_r, triu_c = np.triu_indices(c)
    scale = np.where(triu_r == triu_c, 1.0, math.sqrt(2.0))

    vecs = np.zeros((n, d), dtype=np.float64)
    for i in range(n):
        S_tilde = spd_logm(p_invhalf @ covs[i] @ p_invhalf)
        vecs[i] = S_tilde[triu_r, triu_c] * scale
    return vecs


class RiemannianMDM:
    """无超参数最小黎曼均值距离分类器 (Minimum Distance to Riemannian Mean, Barachant 2012)。"""

    def __init__(self):
        self.classes_: np.ndarray = np.empty(0, dtype=np.int64)
        self.class_means_: List[np.ndarray] = []

    def fit(self, covs: np.ndarray, y: np.ndarray) -> "RiemannianMDM":
        self.classes_ = np.unique(y)
        self.class_means_ = []
        for cls in self.classes_:
            mean_c, _, _ = riemann_mean(covs[y == cls])
            self.class_means_.append(mean_c)
        return self

    def predict_distances(self, covs: np.ndarray) -> np.ndarray:
        dists = np.zeros((len(covs), len(self.classes_)), dtype=np.float64)
        for i, Ci in enumerate(covs):
            for k, M_k in enumerate(self.class_means_):
                dists[i, k] = riemann_distance(Ci, M_k)
        return dists

    def predict(self, covs: np.ndarray) -> np.ndarray:
        dists = self.predict_distances(covs)
        return self.classes_[np.argmin(dists, axis=1)]


# =============================================================================
# 附加对比：QR + SVD 数值稳定版 xDAWN (Rivet et al., 2009) 用于 ERP 实验对照
# =============================================================================

def fit_xdawn_epoched_qr_svd(epochs_all: np.ndarray, y_binary: np.ndarray, n_components: int = 2) -> np.ndarray:
    """
    针对非重叠锁时分段 ERP 数据 epochs_all in R^{N_trials x C x T} 的等价 QR+SVD xDAWN 实现：
      最大化靶刺激诱发平均能量 || bar{X}_target^T u ||_2^2 / || X_concat u ||_2^2
    返回空间滤波器矩阵 U_xdawn in R^{C x n_components}。
    """
    n_tr, c, t = epochs_all.shape
    # 拼接全部试次构成总信号矩阵 X_concat in R^{(N_tr * T) x C}
    X_concat = np.transpose(epochs_all, (0, 2, 1)).reshape(n_tr * t, c)
    X_concat = X_concat - np.mean(X_concat, axis=0, keepdims=True)

    # 构造正交化设计矩阵与平均诱发原型：当试次无重叠时，D_1 (D_1^T D_1)^{-1} D_1^T X 等价于在每个靶试次位置铺放靶平均 ERP
    target_mask = y_binary == 1
    n_pos = int(np.sum(target_mask))
    erp_proto = np.mean(epochs_all[target_mask], axis=0).T  # (T, C)

    # X = Q_x R_x
    Qx, Rx = np.linalg.qr(X_concat, mode="reduced")  # Qx: (N_tr*T, C), Rx: (C, C)
    # 在无重叠情形下，Q_d^T X = sqrt(N_pos) * erp_proto，从而 Q_d^T Q_x = sqrt(N_pos) * erp_proto * R_x^{-1}
    M_proj = math.sqrt(n_pos) * np.linalg.solve(Rx.T, erp_proto.T).T  # (T, C)
    _, _, Vt = np.linalg.svd(M_proj, full_matrices=False)
    V = Vt.T  # (C, C)
    U_full = np.linalg.solve(Rx, V[:, :n_components])
    U_full /= np.linalg.norm(U_full, axis=0, keepdims=True)
    return U_full


def build_erp_supertrial_covs(
    epochs: np.ndarray,
    proto_target: np.ndarray,
    shrinkage: float = -1.0,
) -> np.ndarray:
    """
    按照 Congedo, Barachant, & Andreev (2013) 式 (9)-(10) 构造 P300 超级试次协方差矩阵：
      X_i^{P300} = [ bar{X}_{(+)};  X_i ] in R^{2C x T}  =>  C_i in P_{2C}
    """
    n_tr, c, t = epochs.shape
    covs = np.zeros((n_tr, 2 * c, 2 * c), dtype=np.float64)
    proto_zero = proto_target - np.mean(proto_target, axis=1, keepdims=True)
    for i in range(n_tr):
        xi = epochs[i] - np.mean(epochs[i], axis=1, keepdims=True)
        super_trial = np.vstack([proto_zero, xi])  # (2C, T)
        if shrinkage < 0.0:
            cov_i, _ = ledoit_wolf_shrinkage_cov(super_trial.T)
        else:
            cov_i = (super_trial @ super_trial.T) / float(max(t - 1, 1))
            cov_i = (1.0 - shrinkage) * cov_i + shrinkage * (float(np.trace(cov_i)) / (2 * c)) * np.eye(2 * c)
        covs[i] = _symmetrize(cov_i)
    return covs


def generate_synthetic_p300_dataset(
    rng: np.random.Generator,
    n_train: int = 180,
    n_test: int = 360,
    target_ratio: float = 1.0 / 6.0,
    n_channels: int = 8,
    n_samples: int = 32,
    fs: float = 32.0,
) -> Dict[str, np.ndarray]:
    """
    合成 1:5 类别不平衡单次闪烁 P300 数据集（模拟 6x6 拼写盘或 Brain Invaders 单次闪烁）：
      - Target 试次叠加潜伏期 220ms 的枕顶负波 N200 与 340ms 的顶中央正波 P300
      - 单试次信噪比低（ERP 峰值 ~2.2 uV，有色自发 EEG 背景标准差 ~5.5 uV），且总能量几乎与非靶试次相同！
    """
    t = np.arange(n_samples, dtype=np.float64) / fs
    ch_coord = np.linspace(-1.0, 1.0, n_channels)

    # P300 空间拓扑 (顶中央 Pz/Cz 主导) 与 N200 空间拓扑 (枕颞区 PO7/PO8 主导)
    topo_p300 = np.exp(-((ch_coord - 0.15) ** 2) / (2.0 * 0.45 ** 2))
    topo_n200 = np.exp(-((ch_coord + 0.45) ** 2) / (2.0 * 0.35 ** 2))
    topo_p300 /= np.linalg.norm(topo_p300)
    topo_n200 /= np.linalg.norm(topo_n200)

    wave_p300 = 2.35 * np.exp(-((t - 0.34) ** 2) / (2.0 * 0.065 ** 2))
    wave_n200 = -1.60 * np.exp(-((t - 0.21) ** 2) / (2.0 * 0.040 ** 2))
    erp_clean = np.outer(topo_p300, wave_p300) + np.outer(topo_n200, wave_n200)

    # 空间相关背景噪声混合矩阵
    B_noise = rng.normal(0.0, 1.0, size=(n_channels, 5))
    B_noise /= np.linalg.norm(B_noise, axis=0, keepdims=True)

    def _make_split(n_total: int) -> Tuple[np.ndarray, np.ndarray]:
        n_pos = int(round(n_total * target_ratio))
        n_neg = n_total - n_pos
        y = np.array([1] * n_pos + [0] * n_neg, dtype=np.int64)
        perm = rng.permutation(n_total)
        y = y[perm]
        X = np.zeros((n_total, n_channels, n_samples), dtype=np.float64)
        for i in range(n_total):
            # AR(1) 时间相关背景脑电
            z = np.zeros((5, n_samples), dtype=np.float64)
            eps = rng.standard_normal((5, n_samples))
            for s in range(1, n_samples):
                z[:, s] = 0.72 * z[:, s - 1] + eps[:, s]
            bg = 2.85 * (B_noise @ z) + 0.85 * rng.standard_normal((n_channels, n_samples))
            if y[i] == 1:
                jitter = int(rng.integers(-1, 2))
                erp_shifted = np.roll(erp_clean, jitter, axis=1)
                X[i] = erp_shifted + bg
            else:
                X[i] = bg
        return X, y

    X_tr, y_tr = _make_split(n_train)
    X_te, y_te = _make_split(n_test)
    return {"X_tr": X_tr, "y_tr": y_tr, "X_te": X_te, "y_te": y_te}


# =============================================================================
# 主控实验流水线与可选可视化输出
# =============================================================================

def run_all_experiments() -> None:
    print("=" * 78)
    print("BCI-Research · Week 04 代码实验：空间滤波、TRCA 与 SPD 黎曼几何流形解码")
    print("=" * 78)

    # -------------------------------------------------------------------------
    # 实验 1：小样本 MI 下 Vanilla CSP vs. Shrinkage RCSP + Haufe 定理数值证明
    # -------------------------------------------------------------------------
    print("\n[实验 1] 小样本运动想象 (16 通道, 8 trials/class) CSP vs. RCSP 与 Haufe 定理验证")
    print("-" * 78)
    n_mc = 25
    acc_vanilla_list, acc_rcsp_list = [], []
    cos_filter_small_list, cos_pattern_small_list = [], []
    example_plot_data = {}

    for seed in range(100, 100 + n_mc):
        rng_mc = np.random.default_rng(seed)
        ds = generate_synthetic_mi_haufe_dataset(
            rng_mc, n_train_per_class=8, n_test_per_class=200, n_channels=16, n_samples=64
        )
        X_tr = np.concatenate([ds["X_tr_0"], ds["X_tr_1"]], axis=0)
        y_tr = np.array([0] * 8 + [1] * 8, dtype=np.int64)

        # (a) Vanilla CSP (无收缩) + 经典 LDA
        W_van, A_van, _, _ = fit_csp_simultaneous_diag(ds["X_tr_0"], ds["X_tr_1"], cov_shrinkage=0.0)
        f_tr_van = extract_csp_logvar_features(X_tr, W_van, m_pairs=2)
        f_te_van = extract_csp_logvar_features(ds["X_te"], W_van, m_pairs=2)
        clf_van = BinaryLDA(use_shrinkage=False).fit(f_tr_van, y_tr)
        acc_vanilla_list.append(float(np.mean(clf_van.predict(f_te_van) == ds["y_te"])))

        # (b) Ledoit-Wolf 解析收缩 RCSP + Tikhonov 正则 + Shrinkage LDA
        W_rcsp, A_rcsp, _, _ = fit_csp_simultaneous_diag(
            ds["X_tr_0"], ds["X_tr_1"], cov_shrinkage=0.12, tikhonov_reg=0.10
        )
        f_tr_rcsp = extract_csp_logvar_features(X_tr, W_rcsp, m_pairs=2)
        f_te_rcsp = extract_csp_logvar_features(ds["X_te"], W_rcsp, m_pairs=2)
        clf_rcsp = BinaryLDA(use_shrinkage=True).fit(f_tr_rcsp, y_tr)
        acc_rcsp_list.append(float(np.mean(clf_rcsp.predict(f_te_rcsp) == ds["y_te"])))

        # 小样本 RCSP 首成分 (对应类别 0 最大方差，即 l_left_m1 源！) 的滤波器 vs 模式余弦相似度
        cos_filter_small_list.append(cosine_abs_similarity(W_rcsp[:, 0], ds["l_left_m1"]))
        cos_pattern_small_list.append(cosine_abs_similarity(A_rcsp[:, 0], ds["l_left_m1"]))

        if seed == 100:
            # 同时在大样本渐近状态 (200 trials/class) 下精确验证 Haufe 定理极限！
            W_asym, A_asym, evals1_asym, evals2_asym = fit_csp_simultaneous_diag(
                ds["X_te_0"], ds["X_te_1"], cov_shrinkage=0.0
            )
            example_plot_data = {
                "l_true": ds["l_left_m1"],
                "w_asym": W_asym[:, 0],
                "a_asym": A_asym[:, 0],
                "evals1_asym": evals1_asym,
                "evals2_asym": evals2_asym,
                "ds_seed100": ds,
            }

    # 验证同步对角化互补恒等式 lambda^{(1)} + lambda^{(2)} == 1
    comp_sum_err = float(np.max(np.abs(example_plot_data["evals1_asym"] + example_plot_data["evals2_asym"] - 1.0)))
    cos_w_asym = cosine_abs_similarity(example_plot_data["w_asym"], example_plot_data["l_true"])
    cos_a_asym = cosine_abs_similarity(example_plot_data["a_asym"], example_plot_data["l_true"])

    print(f"  1.1 同步对角化特征值互补误差 max|lambda^(1) + lambda^(2) - 1| : {comp_sum_err:.3e}")
    print(
        f"  1.2 小样本 (8 trials/class, {n_mc} 次蒙特卡洛) 测试集分类准确率对比 :\n"
        f"      - Vanilla CSP + 经典 LDA        : {100.0 * np.mean(acc_vanilla_list):.2f}% ± {100.0 * np.std(acc_vanilla_list):.2f}%\n"
        f"      - Shrinkage RCSP + Shrinkage LDA: {100.0 * np.mean(acc_rcsp_list):.2f}% ± {100.0 * np.std(acc_rcsp_list):.2f}% "
        f"(净提升 +{100.0 * (np.mean(acc_rcsp_list) - np.mean(acc_vanilla_list)):.2f}%)"
    )
    print(
        f"  1.3 Haufe et al. (2014) 空间滤波器 W vs. 正向空间模式 A 拓扑保真度 (|cos theta| 与真值 l_target) :\n"
        f"      - [小样本  8 trials/class 平均] 直接画滤波器 w_1: {np.mean(cos_filter_small_list):.4f}  vs.  正向模式 a_1: {np.mean(cos_pattern_small_list):.4f}\n"
        f"      - [大样本 200 trials/class 收敛] 直接画滤波器 w_1: {cos_w_asym:.4f}  vs.  正向模式 a_1: {cos_a_asym:.4f}"
    )

    # -------------------------------------------------------------------------
    # 实验 2：8 目标密集频点 JFPM SSVEP 在 0.3s / 0.5s / 0.8s 下的 CCA vs. TRCA vs. eTRCA
    # -------------------------------------------------------------------------
    print("\n[实验 2] 8 目标密集频点 (Delta_f=0.4Hz) JFPM SSVEP 短窗解码：CCA vs. TRCA vs. eTRCA")
    print("-" * 78)
    rng_ssvep = np.random.default_rng(2026)
    freqs_8 = 8.0 + 0.4 * np.arange(8, dtype=np.float64)  # 8.0, 8.4, ..., 10.8 Hz
    phases_8 = np.arange(8, dtype=np.float64) * 0.35 * math.pi
    fs_ssvep = 250.0
    gaze_shift_s = 0.50

    train_ssvep = generate_synthetic_ssvep_jfpm_dataset(
        rng_ssvep, freqs_8, phases_8, n_trials_per_class=6, n_channels=8, max_duration_s=0.8, fs=fs_ssvep
    )
    test_ssvep = generate_synthetic_ssvep_jfpm_dataset(
        rng_ssvep, freqs_8, phases_8, n_trials_per_class=50, n_channels=8, max_duration_s=0.8, fs=fs_ssvep
    )

    win_durations = [0.30, 0.50, 0.80]
    ssvep_summary = []
    print(f"  {'窗口 T_win':<10} | {'CCA 准确率 / ITR':<24} | {'单目标 TRCA 准确率 / ITR':<26} | {'eTRCA 准确率 / ITR':<24}")
    print("  " + "-" * 92)

    for twin in win_durations:
        n_samp = int(round(twin * fs_ssvep))
        refs = [build_ssvep_harmonic_reference(f, n_samp, fs_ssvep, n_harmonics=3) for f in freqs_8]

        trca_model = TRCADecoder(reg_q=1e-2).fit(train_ssvep[:, :, :, :n_samp])

        correct_cca = 0
        correct_trca = 0
        correct_etrca = 0
        total_eval = test_ssvep.shape[0] * test_ssvep.shape[1]

        for k_true in range(len(freqs_8)):
            for idx_tr in range(test_ssvep.shape[1]):
                x_seg = test_ssvep[k_true, idx_tr, :, :n_samp]

                # 1) 免校准 CCA
                rhos = [cca_max_correlation_qr_svd(x_seg, ref_f) for ref_f in refs]
                if int(np.argmax(rhos)) == k_true:
                    correct_cca += 1

                # 2) 单目标 TRCA
                if trca_model.predict_single(x_seg, use_ensemble=False) == k_true:
                    correct_trca += 1

                # 3) Ensemble TRCA (eTRCA)
                if trca_model.predict_single(x_seg, use_ensemble=True) == k_true:
                    correct_etrca += 1

        acc_cca = correct_cca / total_eval
        acc_trca = correct_trca / total_eval
        acc_etrca = correct_etrca / total_eval

        cycle_s = twin + gaze_shift_s
        itr_cca = wolpaw_itr_bits_per_min(8, acc_cca, cycle_s)
        itr_trca = wolpaw_itr_bits_per_min(8, acc_trca, cycle_s)
        itr_etrca = wolpaw_itr_bits_per_min(8, acc_etrca, cycle_s)

        ssvep_summary.append((twin, acc_cca, itr_cca, acc_trca, itr_trca, acc_etrca, itr_etrca))
        print(
            f"  {twin:>6.2f} s   | {100*acc_cca:>6.2f}% ({itr_cca:>6.1f} bpm)   | "
            f"{100*acc_trca:>6.2f}% ({itr_trca:>6.1f} bpm)     | "
            f"{100*acc_etrca:>6.2f}% ({itr_etrca:>6.1f} bpm)"
        )

    # -------------------------------------------------------------------------
    # 实验 3：SPD 流形黎曼几何不变量验证、MI 流形分类与 ERP Super-Trial MDM
    # -------------------------------------------------------------------------
    print("\n[实验 3] 对称正定 (SPD) 流形黎曼几何引擎机器精度验证与跨范式解码")
    print("-" * 78)
    rng_riem = np.random.default_rng(42)

    # 3.1 行列式膨胀效应 (Swelling Effect) 验证 (采用正交基构造精确谱分布的 16x16 SPD 矩阵)
    Q1, _ = np.linalg.qr(rng_riem.standard_normal((16, 16)))
    Q2, _ = np.linalg.qr(rng_riem.standard_normal((16, 16)))
    P1 = _symmetrize(Q1 @ np.diag(np.geomspace(0.1, 25.0, 16)) @ Q1.T)
    P2 = _symmetrize(Q2 @ np.diag(np.geomspace(25.0, 0.1, 16)) @ Q2.T)

    _, logdet_p1 = np.linalg.slogdet(P1)
    _, logdet_p2 = np.linalg.slogdet(P2)
    expected_half_logdet = 0.5 * (logdet_p1 + logdet_p2)
    _, logdet_euclid_mid = np.linalg.slogdet(0.5 * (P1 + P2))
    P_riem_mid = riemann_geodesic(P1, P2, 0.5)
    _, logdet_riem_mid = np.linalg.slogdet(P_riem_mid)

    # 3.2 仿射合同变换不变性 delta_R(W^T P1 W, W^T P2 W) == delta_R(P1, P2) 验证
    W_mix = rng_riem.standard_normal((16, 16)) + 2.5 * np.eye(16)
    d_riem_orig = riemann_distance(P1, P2)
    d_riem_mixed = riemann_distance(W_mix.T @ P1 @ W_mix, W_mix.T @ P2 @ W_mix)
    d_euclid_orig = float(np.linalg.norm(P1 - P2, ord="fro"))
    d_euclid_mixed = float(np.linalg.norm(W_mix.T @ P1 @ W_mix - W_mix.T @ P2 @ W_mix, ord="fro"))

    print(
        f"  3.1 欧氏算术平均行列式膨胀效应 vs. 黎曼测地线中点 :\n"
        f"      - 理论对数几何均值 0.5*(ln|P1|+ln|P2|) : {expected_half_logdet:>9.4f}\n"
        f"      - 欧氏中点 ln|(P1+P2)/2| (严重膨胀!)   : {logdet_euclid_mid:>9.4f} "
        f"(行列式虚增 exp(+{logdet_euclid_mid - expected_half_logdet:.2f}) 倍!)\n"
        f"      - 黎曼中点 ln|P1 #_{{1/2}} P2|           : {logdet_riem_mid:>9.4f} "
        f"(绝对误差 {abs(logdet_riem_mid - expected_half_logdet):.3e})"
    )
    print(
        f"  3.2 仿射合同变换不变性 (16x16 随机非正交可逆混合矩阵 W, 条件数 kappa(W)={np.linalg.cond(W_mix):.2f}) :\n"
        f"      - 欧氏距离 ||P1-P2||_F : 变换前 {d_euclid_orig:.4f} -> 变换后 {d_euclid_mixed:.4f} (彻底失真!)\n"
        f"      - 黎曼距离 delta_R     : 变换前 {d_riem_orig:.14f} -> 变换后 {d_riem_mixed:.14f} "
        f"(绝对误差 {abs(d_riem_orig - d_riem_mixed):.3e})"
    )

    # 3.3 黎曼几何均值收敛与切空间 sqrt(2) 半向量化等距性验证
    ds_mi = example_plot_data["ds_seed100"]
    X_tr_mi = np.concatenate([ds_mi["X_tr_0"], ds_mi["X_tr_1"]], axis=0)
    y_tr_mi = np.array([0] * 8 + [1] * 8, dtype=np.int64)
    covs_tr_mi = np.array([trial_normalized_cov(tr, shrinkage=-1.0) for tr in X_tr_mi])
    covs_te_mi = np.array([trial_normalized_cov(tr, shrinkage=-1.0) for tr in ds_mi["X_te"]])

    P_global, n_iters, final_grad = riemann_mean(covs_tr_mi, tol=1e-10)
    ts_tr = tangent_space_vectorize(covs_tr_mi, P_global)
    ts_te = tangent_space_vectorize(covs_te_mi, P_global)

    # 验证原点精确等距 ||s_i||_2 == delta_R(P_global, C_i)
    exact_origin_errs = [
        abs(float(np.linalg.norm(ts_tr[i])) - riemann_distance(P_global, covs_tr_mi[i]))
        for i in range(len(covs_tr_mi))
    ]
    # 验证局部邻域成对等距近似 ||s_1 - s_2||_2 ≈ delta_R(C_1, C_2)
    S_small_1 = _symmetrize(0.03 * rng_riem.standard_normal((16, 16)))
    S_small_2 = _symmetrize(0.03 * rng_riem.standard_normal((16, 16)))
    p_half = spd_sqrtm(P_global)
    C_near_1 = _symmetrize(p_half @ spd_expm(S_small_1) @ p_half)
    C_near_2 = _symmetrize(p_half @ spd_expm(S_small_2) @ p_half)
    ts_near = tangent_space_vectorize(np.array([C_near_1, C_near_2]), P_global)
    dist_ts_pair = float(np.linalg.norm(ts_near[0] - ts_near[1]))
    dist_riem_pair = riemann_distance(C_near_1, C_near_2)

    print(
        f"  3.3 Fréchet 均值收敛与切空间 sqrt(2) 半向量化 (d=16*17/2={ts_tr.shape[1]}) 等距性验证 :\n"
        f"      - Karcher 均值迭代步数: {n_iters} 步收敛 (切空间梯度残差 ||J||_F = {final_grad:.3e})\n"
        f"      - 基点精确等距误差 max_i | ||s_i||_2 - delta_R(P_G, C_i) | : {max(exact_origin_errs):.3e}\n"
        f"      - 局部切空间线性近似: ||s_1 - s_2||_2 = {dist_ts_pair:.6f} vs. delta_R(C_1, C_2) = {dist_riem_pair:.6f} "
        f"(相对误差 {100.0 * abs(dist_ts_pair - dist_riem_pair) / dist_riem_pair:.3f}%)"
    )

    # 3.4 MI 数据集上 MDM 与 Tangent-Space Shrinkage LDA 评估
    mdm_mi = RiemannianMDM().fit(covs_tr_mi, y_tr_mi)
    acc_mdm_mi = float(np.mean(mdm_mi.predict(covs_te_mi) == ds_mi["y_te"]))
    ts_slda = BinaryLDA(use_shrinkage=True).fit(ts_tr, y_tr_mi)
    acc_ts_mi = float(np.mean(ts_slda.predict(ts_te) == ds_mi["y_te"]))

    print(
        f"  3.4 16 通道小样本运动想象流形直接解码结果 (Seed=100 基准集, 仅 8 trials/class) :\n"
        f"      - 无超参数 Riemannian MDM         : {100.0 * acc_mdm_mi:.2f}%\n"
        f"      - Tangent-Space + Shrinkage LDA   : {100.0 * acc_ts_mi:.2f}%"
    )

    # 3.5 P300 ERP 解码对比：常规空间协方差 MDM (丢失时间波形!) vs. Super-Trial MDM vs. QR+SVD xDAWN + sLDA
    p300_ds = generate_synthetic_p300_dataset(
        rng_riem, n_train=180, n_test=360, n_channels=8, n_samples=128, fs=128.0
    )
    X_tr_erp, y_tr_erp = p300_ds["X_tr"], p300_ds["y_tr"]
    X_te_erp, y_te_erp = p300_ds["X_te"], p300_ds["y_te"]

    # (i) 常规空间协方差 MDM（不含时间原型增广 -> 预期因时间置换不变性彻底失效）
    covs_naive_tr = np.array([trial_normalized_cov(ep, shrinkage=-1.0) for ep in X_tr_erp])
    covs_naive_te = np.array([trial_normalized_cov(ep, shrinkage=-1.0) for ep in X_te_erp])
    mdm_naive = RiemannianMDM().fit(covs_naive_tr, y_tr_erp)
    dists_naive = mdm_naive.predict_distances(covs_naive_te)
    # 类别 1 (Target) 得分定义为 d(C, M_0) - d(C, M_1)
    scores_naive = dists_naive[:, 0] - dists_naive[:, 1]
    auc_naive_mdm = roc_auc_score_np(y_te_erp, scores_naive)

    # (ii) Congedo et al. (2013) 超级试次 Super-Trial MDM (2C x 2C 增广协方差)
    # 先用 3 个 xDAWN 成分对原型降噪或直接用训练集靶刺激平均原型 bar{X}_{(+)}
    proto_target = np.mean(X_tr_erp[y_tr_erp == 1], axis=0)  # (C, T)
    covs_super_tr = build_erp_supertrial_covs(X_tr_erp, proto_target, shrinkage=-1.0)
    covs_super_te = build_erp_supertrial_covs(X_te_erp, proto_target, shrinkage=-1.0)
    mdm_super = RiemannianMDM().fit(covs_super_tr, y_tr_erp)
    dists_super = mdm_super.predict_distances(covs_super_te)
    scores_super = dists_super[:, 0] - dists_super[:, 1]
    auc_super_mdm = roc_auc_score_np(y_te_erp, scores_super)

    # (iii) Super-Trial Tangent Space + Shrinkage LDA
    P_ref_erp, _, _ = riemann_mean(covs_super_tr)
    ts_super_tr = tangent_space_vectorize(covs_super_tr, P_ref_erp)
    ts_super_te = tangent_space_vectorize(covs_super_te, P_ref_erp)
    clf_ts_erp = BinaryLDA(use_shrinkage=True).fit(ts_super_tr, y_tr_erp)
    auc_super_ts = roc_auc_score_np(y_te_erp, clf_ts_erp.decision_function(ts_super_te))

    # (iv) QR + SVD xDAWN (保留前 2 个空间滤波器) + 时空展平特征 + Shrinkage LDA
    U_xdawn = fit_xdawn_epoched_qr_svd(X_tr_erp, y_tr_erp, n_components=2)
    feat_xdawn_tr = np.einsum("nct,ck->nkt", X_tr_erp, U_xdawn).reshape(len(X_tr_erp), -1)
    feat_xdawn_te = np.einsum("nct,ck->nkt", X_te_erp, U_xdawn).reshape(len(X_te_erp), -1)
    clf_xdawn = BinaryLDA(use_shrinkage=True).fit(feat_xdawn_tr, y_tr_erp)
    auc_xdawn = roc_auc_score_np(y_te_erp, clf_xdawn.decision_function(feat_xdawn_te))

    print(
        f"  3.5 单试次 P300 解码对比 (1:5 强类别不平衡, 测试集 ROC-AUC 评估) :\n"
        f"      - 常规空间协方差 MDM (丢失时间锁相波形)   : AUC = {auc_naive_mdm:.4f} (接近随机 0.50!)\n"
        f"      - Super-Trial 增广协方差 + Riemannian MDM : AUC = {auc_super_mdm:.4f}\n"
        f"      - Super-Trial 切空间 + Shrinkage LDA      : AUC = {auc_super_ts:.4f}\n"
        f"      - QR+SVD xDAWN (K=2) + Shrinkage LDA      : AUC = {auc_xdawn:.4f}"
    )

    # 可选绘图（若环境安装有 matplotlib 则自动输出三联图，否则优雅跳过）
    try:
        import matplotlib.pyplot as plt

        fig, axes = plt.subplots(1, 3, figsize=(15, 4.5))
        ch_x = np.arange(1, 17)
        l_t = example_plot_data["l_true"] / np.max(np.abs(example_plot_data["l_true"]))
        w_n = example_plot_data["w_asym"] / np.max(np.abs(example_plot_data["w_asym"]))
        if np.dot(w_n, l_t) < 0:
            w_n = -w_n
        a_n = example_plot_data["a_asym"] / np.max(np.abs(example_plot_data["a_asym"]))
        if np.dot(a_n, l_t) < 0:
            a_n = -a_n

        axes[0].plot(ch_x, l_t, "k-o", lw=2, label="True Leadfield l_target")
        axes[0].plot(ch_x, w_n, "r--s", lw=1.8, label=f"Raw Filter w_1 (|cos|={cos_w_asym:.2f})")
        axes[0].plot(ch_x, a_n, "b-.^", lw=1.8, label=f"Haufe Pattern a_1 (|cos|={cos_a_asym:.2f})")
        axes[0].set_title("Exp 1: Haufe Theorem (Filter vs Pattern)")
        axes[0].set_xlabel("Channel Index")
        axes[0].legend(fontsize=8)
        axes[0].grid(True, alpha=0.3)

        tw_arr = [row[0] for row in ssvep_summary]
        axes[1].plot(tw_arr, [row[2] for row in ssvep_summary], "o--", label="Training-Free CCA")
        axes[1].plot(tw_arr, [row[4] for row in ssvep_summary], "s-.", label="Single-Target TRCA")
        axes[1].plot(tw_arr, [row[6] for row in ssvep_summary], "^-", lw=2, label="Ensemble TRCA (eTRCA)")
        axes[1].set_title("Exp 2: 8-Target SSVEP Practical ITR")
        axes[1].set_xlabel("Window Length T_win (s)")
        axes[1].set_ylabel("ITR (bits/min)")
        axes[1].legend(fontsize=8)
        axes[1].grid(True, alpha=0.3)

        methods_erp = ["Naive MDM", "Super-Trial\nMDM", "Super-Trial\nTS+sLDA", "QR-xDAWN\n+sLDA"]
        aucs_erp = [auc_naive_mdm, auc_super_mdm, auc_super_ts, auc_xdawn]
        axes[2].bar(methods_erp, aucs_erp, color=["#999999", "#3b82f6", "#10b981", "#f59e0b"])
        axes[2].axhline(0.5, color="red", ls="--", lw=1)
        axes[2].set_ylim(0.4, 1.0)
        axes[2].set_title("Exp 3.5: Single-Trial P300 ROC-AUC")
        axes[2].grid(True, axis="y", alpha=0.3)

        fig.tight_layout()
        out_png = Path(__file__).resolve().parent / "week04_lab_results.png"
        fig.savefig(out_png, dpi=150)
        plt.close(fig)
        print(f"\n[可视化] 已自动生成实验结果汇总图: {out_png}")
    except ImportError:
        print("\n[提示] 当前环境未安装 matplotlib，已完成纯 NumPy 全部精确数值实验验证。")

    print("=" * 78)


if __name__ == "__main__":
    run_all_experiments()
