#!/usr/bin/env python3
"""One-command Colab / GCE GPU runner for `NeuroFlow-Voice v4` (`Brain2Voice 2.0 + MeanFlow`).

Stages `/content/drive/MyDrive/BCI_Research_Assets/` (including `t15_brain_to_voice_2025` `26.87 GB`
unpacked onto `/content/t15_brain_to_voice_2025` local NVMe), restores existing `reproduction_runs`
Phase 1/v3 checkpoints from Google Drive onto `/content/neuroflow_storage/models/checkpoints/` when
running on a fresh VM, runs `Project_NeuroFlow_Voice/scripts/run_v4_b2voice25_meanflow.py`, and
incrementally archives all preprocessed shards + checkpoints + ONNX + audio/reports to Google Drive
after every single stage (supporting both FUSE DriveFS and direct multi-stream `rclone copy`).
"""

from __future__ import annotations

import argparse
import os
import shlex
import shutil
import subprocess
from pathlib import Path

from colab_reproduce_all import _create_venv_layered, _ensure_liblsl, _gpu_info
from stage_colab_drive_assets import (
    DEFAULT_DEST_ROOT,
    DEFAULT_DRIVE_ROOT,
    PREPROCESSED_SPECS,
    _copy_tree_incremental,
    stage_and_activate_colab_env,
    sync_preprocessed_and_runs_to_drive,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
NF_DIR = REPO_ROOT / "Project_NeuroFlow_Voice"
V4_DATASETS: tuple[str, ...] = ("t15_brain_to_voice_2025", "libritts_r", "b2t25_all45")

NF_LIGHT_DEPS: tuple[str, ...] = (
    "vocos",
    "piper-tts",
    "onnx",
    "onnxruntime",
    "cmudict",
    "pylsl",
    "h5py",
    "safetensors",
)


def _restore_prior_checkpoints_from_drive(drive_root: Path, nf_storage: Path) -> None:
    """Restore Phase 1 `audio_prior_libritts` & v3 `prosody_predictor` from Drive on fresh VMs."""
    src_ckpt_root = drive_root / "reproduction_runs" / "neuroflow" / "checkpoints"
    dst_ckpt_root = nf_storage / "models" / "checkpoints"
    if not src_ckpt_root.exists():
        return
    for sub in ("audio_prior_libritts", "route1_prosody_predictor", "v4_b2voice25"):
        s_dir = src_ckpt_root / sub
        d_dir = dst_ckpt_root / sub
        if s_dir.exists() and not (d_dir.exists() and any(d_dir.iterdir())):
            copied, nbytes = _copy_tree_incremental(s_dir, d_dir)
            if copied > 0:
                print(
                    f"[RESTORE] {sub} -> {d_dir} ({copied} files, {nbytes / 1e6:.1f} MB)",
                    flush=True,
                )


def _sync_artifacts_now(
    drive_root: Path,
    dest_root: Path,
    rclone_remote: str | None,
) -> None:
    """Upload preprocessed shards, checkpoints, ONNX exports, and outputs to Google Drive."""
    nf_root = dest_root / "neuroflow_storage"
    rclone_bin = shutil.which("rclone")
    if rclone_remote and rclone_bin and nf_root.exists():
        rem = rclone_remote.rstrip("/")
        # 1. Direct multi-threaded rclone upload of preprocessed dataset caches
        for spec in PREPROCESSED_SPECS:
            if spec.dataset not in V4_DATASETS or spec.storage_key != "neuroflow":
                continue
            src_p = nf_root / spec.local_rel
            if not src_p.exists() or (src_p.is_dir() and not any(src_p.iterdir())):
                continue
            dst_url = f"{rem}/raw_datasets/{spec.drive_rel}"
            print(f"[RCLONE SYNC] {src_p} -> {dst_url}", flush=True)
            subprocess.run(
                [
                    rclone_bin,
                    "copy",
                    "--update",
                    "--drive-chunk-size=128M",
                    "--tpslimit=4",
                    "--transfers=4",
                    "--checkers=4",
                    "--retries=8",
                    str(src_p),
                    dst_url,
                ],
                check=True,
            )

        # 2. Direct multi-threaded rclone upload of checkpoints, ONNX, and outputs
        for src_sub, dst_sub in (
            ("models/checkpoints", "checkpoints"),
            ("models/onnx_v4", "onnx_v4"),
            ("models/onnx", "onnx"),
            ("outputs", "outputs"),
        ):
            src_d = nf_root / src_sub
            if not src_d.exists() or not any(src_d.iterdir()):
                continue
            dst_url = f"{rem}/reproduction_runs/neuroflow/{dst_sub}"
            print(f"[RCLONE SYNC] {src_d} -> {dst_url}", flush=True)
            subprocess.run(
                [
                    rclone_bin,
                    "copy",
                    "--update",
                    "--drive-chunk-size=128M",
                    "--tpslimit=4",
                    "--transfers=4",
                    "--checkers=4",
                    "--retries=8",
                    str(src_d),
                    dst_url,
                ],
                check=True,
            )
        return

    sync_preprocessed_and_runs_to_drive(
        drive_root=drive_root,
        dest_root=dest_root,
        datasets=V4_DATASETS,
        sync_runs=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run NeuroFlow-Voice v4 on Colab / GCE GPU using Google Drive assets."
    )
    parser.add_argument("--drive-root", type=Path, default=DEFAULT_DRIVE_ROOT)
    parser.add_argument("--dest-root", type=Path, default=DEFAULT_DEST_ROOT)
    parser.add_argument(
        "--rclone-remote",
        type=str,
        default=None,
        help="Optional rclone target (e.g. `gdrive:BCI_Research_Assets`) for parallel uploads.",
    )
    parser.add_argument("--sync-only", action="store_true")
    parser.add_argument("--use-b2t25-warmup", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--force-retrain", action="store_true")
    parser.add_argument("--stage1-steps", type=int, default=None)
    parser.add_argument("--cfm-steps", type=int, default=None)
    parser.add_argument("--mf-steps", type=int, default=None)
    args = parser.parse_args()

    if args.sync_only:
        _sync_artifacts_now(args.drive_root, args.dest_root, args.rclone_remote)
        return

    gpu = _gpu_info()
    print(f"[GPU] {gpu}", flush=True)

    env_vars = stage_and_activate_colab_env(
        drive_root=args.drive_root,
        dest_root=args.dest_root,
        project="neuroflow",
        unpack_b2v25=True,
        restore_preprocessed=True,
    )
    _ensure_liblsl(env_vars)

    nf_storage = Path(env_vars["NEUROFLOW_STORAGE_ROOT"])
    _restore_prior_checkpoints_from_drive(args.drive_root, nf_storage)

    py_bin = _create_venv_layered(NF_DIR, NF_LIGHT_DEPS)
    run_env = os.environ.copy()
    run_env.update(env_vars)

    # Build sync hook command invoked automatically after every stage
    hook_parts = [
        str(py_bin),
        str(Path(__file__).resolve()),
        "--sync-only",
        "--drive-root",
        str(args.drive_root),
        "--dest-root",
        str(args.dest_root),
    ]
    if args.rclone_remote:
        hook_parts.extend(["--rclone-remote", args.rclone_remote])
    sync_hook_cmd = " ".join(shlex.quote(p) for p in hook_parts)

    # Ensure Phase 1 `audio_prior_bundle.pt` exists (builds & uploads immediately if not on Drive)
    prior_ckpt = (
        nf_storage / "models" / "checkpoints" / "audio_prior_libritts" / "audio_prior_bundle.pt"
    )
    if not prior_ckpt.exists():
        print("[PHASE 1] Building LibriTTS-R 40-speaker 1-Step MeanFlow prior first...", flush=True)
        p1_cmd = [str(py_bin), str(NF_DIR / "scripts" / "run_phase1_audio_prior.py")]
        if args.smoke:
            p1_cmd.extend(
                [
                    "--l1-steps-a",
                    "120",
                    "--cfm-steps-a",
                    "150",
                    "--mf-steps-a",
                    "120",
                    "--l1-steps-b",
                    "80",
                    "--cfm-steps-b",
                    "80",
                    "--mf-steps-b",
                    "80",
                    "--eval-utts",
                    "6",
                ]
            )
        subprocess.run(p1_cmd, cwd=str(NF_DIR), env=run_env, check=True)
        print("[SYNC] Uploading Phase 1 preprocessed shards & prior checkpoints...", flush=True)
        _sync_artifacts_now(args.drive_root, args.dest_root, args.rclone_remote)

    cmd = [
        str(py_bin),
        str(NF_DIR / "scripts" / "run_v4_b2voice25_meanflow.py"),
        "--b2v25-root",
        str(args.dest_root / "t15_brain_to_voice_2025"),
        "--sync-hook-cmd",
        sync_hook_cmd,
    ]
    if args.use_b2t25_warmup:
        cmd.append("--use-b2t25-warmup")
    if args.smoke:
        cmd.append("--smoke")
    if args.force_retrain:
        cmd.append("--force-retrain")
    if args.stage1_steps is not None:
        cmd.extend(["--stage1-steps", str(args.stage1_steps)])
    if args.cfm_steps is not None:
        cmd.extend(["--cfm-steps", str(args.cfm_steps)])
    if args.mf_steps is not None:
        cmd.extend(["--mf-steps", str(args.mf_steps)])

    print(f"[RUN v4] {' '.join(cmd)}", flush=True)
    subprocess.run(cmd, cwd=str(NF_DIR), env=run_env, check=True)

    print(
        "[SYNC] Finalizing all v4 preprocessed shards, checkpoints, ONNX, and outputs to Drive...",
        flush=True,
    )
    _sync_artifacts_now(args.drive_root, args.dest_root, args.rclone_remote)
    # Also refresh PREPROCESSED_INDEX.json via mounted Drive path if present
    if args.drive_root.exists():
        sync_preprocessed_and_runs_to_drive(
            drive_root=args.drive_root,
            dest_root=args.dest_root,
            datasets=() if args.rclone_remote else V4_DATASETS,
            sync_runs=not bool(args.rclone_remote),
        )
    print("[COMPLETE] NeuroFlow-Voice v4 finished and synced to Google Drive.", flush=True)


if __name__ == "__main__":
    main()
