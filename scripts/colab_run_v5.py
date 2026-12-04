#!/usr/bin/env python3
"""One-command Colab / GCE GPU runner for `NeuroFlow-Voice v5` (`Plan A`).

Stages `/content/drive/MyDrive/BCI_Research_Assets/` (unpacking the pre-cached `10.78 GB`
`LibriTTS-R 100h` archives directly from Drive to `/content/` NVMe with zero external
downloads + `t15_brain_to_voice_2025` + `b2t25_all45`), restores any prior `v5` checkpoints
and preprocessed shards, executes `Project_NeuroFlow_Voice/scripts/run_v5_plan_a.py`, and
incrementally archives all `v5` caches/checkpoints/ONNX/reports back to Google Drive.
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
V5_DATASETS: tuple[str, ...] = ("t15_brain_to_voice_2025", "libritts_r", "b2t25_all45")

NF_V5_DEPS: tuple[str, ...] = (
    "vocos",
    "piper-tts",
    "onnx",
    "onnxscript",
    "onnxruntime",
    "cmudict",
    "pylsl",
    "h5py",
    "safetensors",
)


def _ensure_transformers_min_version(py_bin: Path, min_ver: str = "4.46.0") -> None:
    """Install/upgrade `transformers` without touching Colab's preinstalled CUDA PyTorch."""
    check_cmd = [
        str(py_bin),
        "-c",
        (
            "import transformers; "
            f"from packaging.version import Version; "
            f"assert Version(transformers.__version__) >= Version({min_ver!r})"
        ),
    ]
    if subprocess.run(check_cmd, check=False, capture_output=True).returncode != 0:
        print(f"[BOOTSTRAP] Upgrading transformers>={min_ver} (--no-deps safe)...", flush=True)
        subprocess.run(
            [str(py_bin), "-m", "pip", "install", "-q", "--no-input", f"transformers>={min_ver}"],
            check=True,
        )


def _restore_v5_checkpoints_from_drive(drive_root: Path, nf_storage: Path) -> None:
    src_ckpt_root = drive_root / "reproduction_runs" / "neuroflow" / "checkpoints"
    dst_ckpt_root = nf_storage / "models" / "checkpoints"
    if not src_ckpt_root.exists():
        return
    for sub in ("v5_audio_prior_100h", "v5_b2voice25", "audio_prior_libritts"):
        s_dir = src_ckpt_root / sub
        d_dir = dst_ckpt_root / sub
        if s_dir.exists() and not (d_dir.exists() and any(d_dir.iterdir())):
            copied, nbytes = _copy_tree_incremental(s_dir, d_dir)
            if copied > 0:
                print(
                    f"[RESTORE] {sub} -> {d_dir} ({copied} files, {nbytes / 1e6:.1f} MB)",
                    flush=True,
                )


def _sync_v5_artifacts(
    drive_root: Path,
    dest_root: Path,
    rclone_remote: str | None,
) -> None:
    nf_root = dest_root / "neuroflow_storage"
    rclone_bin = shutil.which("rclone")
    if rclone_remote and rclone_bin and nf_root.exists():
        rem = rclone_remote.rstrip("/")
        for spec in PREPROCESSED_SPECS:
            if spec.dataset not in V5_DATASETS or spec.storage_key != "neuroflow":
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

        for src_sub, dst_sub in (
            ("models/checkpoints/v5_audio_prior_100h", "checkpoints/v5_audio_prior_100h"),
            ("models/checkpoints/v5_b2voice25", "checkpoints/v5_b2voice25"),
            ("models/onnx_v5", "onnx_v5"),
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
        datasets=V5_DATASETS,
        sync_runs=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run NeuroFlow-Voice v5 (Plan A) on Colab / GCE GPU using Google Drive assets."
    )
    parser.add_argument("--drive-root", type=Path, default=DEFAULT_DRIVE_ROOT)
    parser.add_argument("--dest-root", type=Path, default=DEFAULT_DEST_ROOT)
    parser.add_argument("--rclone-remote", type=str, default=None)
    parser.add_argument("--sync-only", action="store_true")
    parser.add_argument(
        "--anchor",
        choices=("prospective_day195", "prospective_2025_drift"),
        default="prospective_day195",
    )
    parser.add_argument("--enable-whisper-tiny-loss", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument(
        "--preprocess-only",
        action="store_true",
        help="Extract & preprocess LibriTTS-R 100h SAPPI cache and upload to Drive only.",
    )
    parser.add_argument(
        "--stage",
        choices=("all", "prior_only", "neural_and_eval"),
        default="all",
    )
    parser.add_argument("--force-retrain", action="store_true")
    args = parser.parse_args()

    if args.sync_only:
        _sync_v5_artifacts(args.drive_root, args.dest_root, args.rclone_remote)
        return

    print(f"[GPU] {_gpu_info()}", flush=True)
    b2v_cache_drive = (
        args.drive_root
        / "raw_datasets"
        / "t15_brain_to_voice_2025"
        / "preprocessed"
        / "b2v25_trimodal_10ms_all_mel"
        / "meta.json"
    )
    need_unpack_b2v = not bool(args.preprocess_only) and not b2v_cache_drive.exists()
    env_vars = stage_and_activate_colab_env(
        drive_root=args.drive_root,
        dest_root=args.dest_root,
        project="neuroflow",
        unpack_b2v25=need_unpack_b2v,
        unpack_libritts_25h=False,
        restore_preprocessed=not bool(args.preprocess_only),
    )
    _ensure_liblsl(env_vars)

    nf_storage = Path(env_vars["NEUROFLOW_STORAGE_ROOT"])
    if not args.preprocess_only:
        _restore_v5_checkpoints_from_drive(args.drive_root, nf_storage)

    py_bin = _create_venv_layered(NF_DIR, NF_V5_DEPS)
    _ensure_transformers_min_version(py_bin)
    run_env = os.environ.copy()
    run_env.update(env_vars)

    # Unpack local Drive `LibriTTS-R 100h` archives onto NVMe ONLY if processed cache is absent
    archives_dir = args.drive_root / "raw_datasets" / "libritts_r" / "archives"
    lt100_out = nf_storage / "data" / "raw" / "libritts_r_100h"
    lt100_cache_done = (
        nf_storage / "data" / "processed" / "libritts_r_100h_sappi_d64" / "ctc_map_aligned_v5.done"
    )
    if (
        archives_dir.exists()
        and not lt100_cache_done.exists()
        and not (lt100_out / "manifest.json").exists()
    ):
        print(f"[STAGE 100h] Extracting Drive LibriTTS-R archives -> {lt100_out}...", flush=True)
        subprocess.run(
            [
                str(py_bin),
                str(NF_DIR / "scripts" / "download_libritts_r_subset.py"),
                "--from-archives-dir",
                str(archives_dir),
                "--out-dir",
                str(lt100_out),
                "--full-100h",
            ],
            cwd=str(NF_DIR),
            env=run_env,
            check=True,
        )
        manifest_src = lt100_out / "manifest.json"
        manifest_drive = (
            args.drive_root / "raw_datasets" / "libritts_r" / "libritts_r_100h_manifest.json"
        )
        if manifest_src.exists() and manifest_drive.parent.exists():
            shutil.copy2(manifest_src, manifest_drive)
            print(f"[SYNC] Copied 100h manifest -> {manifest_drive}", flush=True)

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

    cmd = [
        str(py_bin),
        str(NF_DIR / "scripts" / "run_v5_plan_a.py"),
        "--b2v25-root",
        str(args.dest_root / "t15_brain_to_voice_2025"),
        "--anchor",
        args.anchor,
        "--sync-hook-cmd",
        sync_hook_cmd,
    ]
    if args.enable_whisper_tiny_loss:
        cmd.append("--enable-whisper-tiny-loss")
    if args.smoke:
        cmd.append("--smoke")
    if args.preprocess_only:
        cmd.append("--preprocess-only")
    if args.stage != "all":
        cmd.extend(["--stage", args.stage])
    if args.force_retrain:
        cmd.append("--force-retrain")

    print(f"[RUN v5] {' '.join(cmd)}", flush=True)
    subprocess.run(cmd, cwd=str(NF_DIR), env=run_env, check=True)
    _sync_v5_artifacts(args.drive_root, args.dest_root, args.rclone_remote)
    print("[COMPLETE] NeuroFlow-Voice v5 finished and synced to Google Drive.", flush=True)


if __name__ == "__main__":
    main()
