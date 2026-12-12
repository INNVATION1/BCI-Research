#!/usr/bin/env python3
"""Colab CPU / Google Drive -> Hugging Face Hub Publisher for `v5 × Clinical iEEG`.

Designed specifically for a lightweight **Google Colab CPU runtime** with Google Drive mounted at
`/content/drive`:
  1. Auto-mounts `/content/drive` when executed inside Google Colab and installs `onnx`,
     `onnxruntime`, and `Project_NeuroFlow_Voice` (`-e`, pure MIT runtime — zero `universal-brain`
     or GPU required);
  2. Stages all 4 `best_causal_distilled_student.pt` checkpoints (`angrick_50words`,
     `angrick_NGSLSWordReading`, `bouchard_EC2`, `bouchard_GP31`) from
     `BCI_Research_Assets/reproduction_runs/neuroflow_v5_ubm_ieeg/checkpoints/`;
  3. Extracts exact 3D MNI `stu_coords` (`geometry.npz`) from the archived `.tar.gz` suites on
     Google Drive, embeds `student_coords_n4` into each `.pt` bundle, and exports + verifies all 4
     single-core CPU `onnx/<suite>/causal_distilled_student.onnx` Runtime graphs;
  4. Stages all 5 JSON telemetry reports and representative `24 kHz` `.wav` audio samples
     (prioritizing `stageB_ubm_distilled_causal` & `stageB_from_scratch`);
  5. Authenticates via `HF_TOKEN` (environment variable, Colab `userdata`, or interactive login)
     and atomically uploads the entire folder to `TYTYZhu/NeuroFlow-Voice-v5-Clinical-iEEG`.

One-cell Colab CPU usage:
    !git clone --depth 1 https://github.com/INNVATION1/BCI-Research.git /content/BCI-Research
    !python3 -u /content/BCI-Research/scripts/colab_push_v5_ubm_hf.py
"""

from __future__ import annotations

import argparse
import importlib
import io
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
NF_DIR = REPO_ROOT / "Project_NeuroFlow_Voice"
DEFAULT_HF_REPO_ID = "TYTYZhu/NeuroFlow-Voice-v5-Clinical-iEEG"
DEFAULT_DRIVE_ASSETS = Path("/content/drive/MyDrive/BCI_Research_Assets")

SUITE_SPECS: tuple[tuple[str, str, str, int], ...] = (
    (
        "angrick_50words",
        "raw_datasets/angrick2025_corticom_ecog/preprocessed/ubm_angrick_50words.tar.gz",
        "ubm_angrick_50words/geometry.npz",
        378,
    ),
    (
        "angrick_NGSLSWordReading",
        "raw_datasets/angrick2025_corticom_ecog/preprocessed/ubm_angrick_ngsls.tar.gz",
        "ubm_angrick_ngsls/geometry.npz",
        378,
    ),
    (
        "bouchard_EC2",
        "raw_datasets/bouchard2013_ecog/preprocessed/ubm_bouchard2013.tar.gz",
        "ubm_bouchard2013/EC2/geometry.npz",
        765,
    ),
    (
        "bouchard_GP31",
        "raw_datasets/bouchard2013_ecog/preprocessed/ubm_bouchard2013.tar.gz",
        "ubm_bouchard2013/GP31/geometry.npz",
        765,
    ),
)


def _ensure_colab_drive_and_deps(drive_assets: Path) -> None:
    if not drive_assets.exists():
        try:
            colab_drive: Any = importlib.import_module("google.colab.drive")
            print("[DRIVE] Mounting Google Drive at /content/drive ...", flush=True)
            colab_drive.mount("/content/drive")
        except ModuleNotFoundError:
            pass

    if not drive_assets.exists():
        raise FileNotFoundError(
            f"Google Drive assets directory not found at {drive_assets}. "
            "Ensure Google Drive is mounted at /content/drive or pass --drive-assets."
        )

    missing_pkgs: list[str] = []
    for mod_name, pip_spec in (
        ("onnx", "onnx>=1.16"),
        ("onnxscript", "onnxscript>=0.1"),
        ("onnxruntime", "onnxruntime>=1.18"),
        ("huggingface_hub", "huggingface_hub>=0.26"),
        ("scipy", "scipy>=1.13"),
        ("vocos", "vocos>=0.1.0"),
        ("cmudict", "cmudict>=1.0.32"),
        ("pynwb", "pynwb>=2.8.0"),
        ("piper", "piper-tts>=1.2.0"),
        ("pylsl", "pylsl>=1.16.0"),
    ):
        try:
            importlib.import_module(mod_name)
        except ModuleNotFoundError:
            missing_pkgs.append(pip_spec)

    if missing_pkgs:
        print(f"[PIP] Installing lightweight CPU packages: {missing_pkgs}", flush=True)
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "-q", *missing_pkgs],
            check=True,
        )

    src_dir = str(NF_DIR / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)


def _extract_stu_coords_from_tar(
    tar_path: Path,
    member_name: str,
    fallback_n_ch: int,
) -> np.ndarray[Any, np.dtype[np.float32]]:
    if tar_path.exists():
        print(f"[COORDS] Reading {member_name} from {tar_path.name} ...", flush=True)
        with tarfile.open(tar_path, "r:gz") as tf:
            try:
                member = tf.getmember(member_name)
                f_obj = tf.extractfile(member)
                if f_obj is not None:
                    raw_bytes = f_obj.read()
                    z = np.load(io.BytesIO(raw_bytes), allow_pickle=False)
                    coords = np.asarray(z["stu_coords"], dtype=np.float32)
                    print(f"  -> Loaded exact 3D MNI stu_coords {coords.shape}", flush=True)
                    return coords
            except KeyError:
                pass
    print(f"[WARN] Falling back to canonical grid coords ({fallback_n_ch}, 4)", flush=True)
    fallback = np.zeros((fallback_n_ch, 4), dtype=np.float32)
    fallback[:, 0] = np.linspace(-0.8, 0.8, fallback_n_ch, dtype=np.float32)
    fallback[:, 3] = np.arange(fallback_n_ch, dtype=np.float32) % 3
    return fallback


def _resolve_hf_token(explicit_token: str | None) -> str | None:
    if explicit_token:
        return explicit_token.strip()
    env_tok = os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN")
    if env_tok:
        return env_tok.strip()
    try:
        colab_userdata: Any = importlib.import_module("google.colab.userdata")
        sec_tok = colab_userdata.get("HF_TOKEN")
        if isinstance(sec_tok, str) and sec_tok.strip():
            print("[AUTH] Using HF_TOKEN from Google Colab Secrets.", flush=True)
            return sec_tok.strip()
    except (ModuleNotFoundError, KeyError, RuntimeError, ValueError):
        return None
    return None


def stage_and_push_clinical_ieeg(
    drive_assets: Path,
    stage_dir: Path,
    repo_id: str,
    hf_token: str | None = None,
    dry_run: bool = False,
) -> Path:
    _ensure_colab_drive_and_deps(drive_assets)
    import torch
    from huggingface_hub import HfApi, get_token, login

    from neuroflow.ubm_ieeg import (
        CausalDistilledIEEGStudent,
        CausalStudentConfig,
        StatefulONNXCausalIEEGStudent,
    )

    run_root = drive_assets / "reproduction_runs" / "neuroflow_v5_ubm_ieeg"
    ckpt_src_root = run_root / "checkpoints"
    out_src_root = run_root / "outputs"

    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    (stage_dir / "checkpoints").mkdir(parents=True, exist_ok=True)
    (stage_dir / "onnx").mkdir(parents=True, exist_ok=True)
    (stage_dir / "reports").mkdir(parents=True, exist_ok=True)
    (stage_dir / "audio_samples").mkdir(parents=True, exist_ok=True)

    # Cache extracted tar coords when suites share one `.tar.gz` (`ubm_bouchard2013.tar.gz`)
    bouchard_tar = (
        drive_assets / "raw_datasets/bouchard2013_ecog/preprocessed/ubm_bouchard2013.tar.gz"
    )
    cached_bouchard_coords: dict[str, np.ndarray[Any, np.dtype[np.float32]]] = {}
    if bouchard_tar.exists():
        print(f"[COORDS] Single-pass scan of {bouchard_tar.name} for EC2 & GP31 ...", flush=True)
        wanted = {
            "ubm_bouchard2013/EC2/geometry.npz",
            "ubm_bouchard2013/GP31/geometry.npz",
        }
        with tarfile.open(bouchard_tar, "r:gz") as tf:
            for ti in tf:
                if ti.name in wanted:
                    fo = tf.extractfile(ti)
                    if fo is not None:
                        zb = np.load(io.BytesIO(fo.read()), allow_pickle=False)
                        cached_bouchard_coords[ti.name] = np.asarray(
                            zb["stu_coords"], dtype=np.float32
                        )
                    if len(cached_bouchard_coords) == len(wanted):
                        break

    # 1. Stage PyTorch checkpoints + export & verify CPU ONNX Runtime graphs
    for suite_name, tar_rel, member_name, fallback_ch in SUITE_SPECS:
        src_pt = ckpt_src_root / suite_name / "best_causal_distilled_student.pt"
        if not src_pt.exists():
            raise FileNotFoundError(f"Missing checkpoint on Google Drive: {src_pt}")

        coords = (
            cached_bouchard_coords[member_name]
            if member_name in cached_bouchard_coords
            else _extract_stu_coords_from_tar(drive_assets / tar_rel, member_name, fallback_ch)
        )

        payload = torch.load(src_pt, map_location="cpu", weights_only=False)
        cfg = payload.get("cfg", CausalStudentConfig())
        student = CausalDistilledIEEGStudent(cfg).eval()
        student.load_state_dict(payload["state_dict"], strict=True)

        # Save enriched `.pt` checkpoint (including `student_coords_n4` for standalone use)
        dst_pt = stage_dir / "checkpoints" / suite_name / "best_causal_distilled_student.pt"
        dst_pt.parent.mkdir(parents=True, exist_ok=True)
        payload["student_coords_n4"] = coords
        torch.save(payload, dst_pt)

        # Export & smoke-verify single-core CPU ONNX Runtime graph
        tmp_onnx_dir = stage_dir / "_tmp_onnx" / suite_name
        runner = StatefulONNXCausalIEEGStudent(
            student,
            channel_coords_nc=coords,
            export_dir=tmp_onnx_dir,
            modality_id=1,
            ort_threads=1,
            force_reexport=True,
        )
        p50, pro50, cond50, _ = runner.step_20ms(np.zeros((coords.shape[0],), dtype=np.float32))
        assert p50.shape == (41,) and pro50.shape == (3,) and cond50.shape == (384,)

        dst_onnx = stage_dir / "onnx" / suite_name / "causal_distilled_student.onnx"
        dst_onnx.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(runner.onnx_path, dst_onnx)
        print(
            f"[OK] Staged {suite_name}: pt={dst_pt.stat().st_size / 1e6:.2f} MB, "
            f"onnx={dst_onnx.stat().st_size / 1e6:.2f} MB",
            flush=True,
        )

    shutil.rmtree(stage_dir / "_tmp_onnx", ignore_errors=True)

    # 2. Stage JSON evaluation reports
    report_candidates = [
        out_src_root / "v5_ubm_clinical_ieeg_master_report.json",
        out_src_root / "phase1_report.json",
        out_src_root / "phase2_report.json",
        out_src_root / "phase1_tuned_distill_weights.json",
        out_src_root / "dutch10_cross_subject_v5" / "dutch10_cross_subject_v5_report.json",
    ]
    for rp in report_candidates:
        if rp.exists():
            shutil.copy2(rp, stage_dir / "reports" / rp.name)

    # 3. Stage representative 24 kHz `.wav` audio samples (prioritizing distilled + scratch AB)
    if out_src_root.exists():
        for sub_d in sorted(out_src_root.iterdir()):
            if not sub_d.is_dir() or "smoke" in sub_d.name:
                continue
            distilled = sorted(sub_d.rglob("*distilled_causal*.wav"))[:12]
            scratch = sorted(sub_d.rglob("*scratch*.wav"))[:6]
            teacher = sorted(sub_d.rglob("*ubm_base_lora*.wav"))[:6]
            chosen: list[Path] = []
            seen: set[Path] = set()
            for cand in [*distilled, *scratch, *teacher]:
                if cand not in seen:
                    seen.add(cand)
                    chosen.append(cand)
            for wp in chosen:
                rel = wp.relative_to(out_src_root)
                dst_w = stage_dir / "audio_samples" / rel
                dst_w.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(wp, dst_w)

    total_files = sum(1 for _ in stage_dir.rglob("*") if _.is_file())
    total_mb = sum(f.stat().st_size for f in stage_dir.rglob("*") if f.is_file()) / 1e6
    print(f"[STAGED] {total_files} files ({total_mb:.2f} MB) ready at {stage_dir}", flush=True)

    if dry_run:
        return stage_dir

    tok = _resolve_hf_token(hf_token) or get_token()
    if not tok:
        print(
            "[AUTH] No HF_TOKEN found in env/Colab Secrets; launching interactive HF login...",
            flush=True,
        )
        login(add_to_git_credential=False)
        tok = get_token()

    api = HfApi(token=tok)
    api.create_repo(repo_id=repo_id, repo_type="model", exist_ok=True)
    print(f"[UPLOAD] Uploading {stage_dir} -> https://huggingface.co/{repo_id} ...", flush=True)
    commit_info = api.upload_folder(
        repo_id=repo_id,
        repo_type="model",
        folder_path=str(stage_dir),
        commit_message=(
            "feat(weights): upload v5 x Universal Brain clinical iEEG causal distilled "
            "PyTorch + CPU ONNX checkpoints, JSON reports, and 24kHz audio demos"
        ),
    )
    print(f"[PUBLISHED] Commit URL: {commit_info.commit_url}", flush=True)
    return stage_dir


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Stage clinical iEEG checkpoints from Google Drive and push to Hugging Face."
    )
    parser.add_argument("--drive-assets", type=Path, default=DEFAULT_DRIVE_ASSETS)
    parser.add_argument("--stage-dir", type=Path, default=Path("/tmp/hf_v5_clinical_ieeg_stage"))
    parser.add_argument("--repo-id", type=str, default=DEFAULT_HF_REPO_ID)
    parser.add_argument("--hf-token", type=str, default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    stage_and_push_clinical_ieeg(
        drive_assets=args.drive_assets,
        stage_dir=args.stage_dir,
        repo_id=args.repo_id,
        hf_token=args.hf_token,
        dry_run=bool(args.dry_run),
    )


if __name__ == "__main__":
    main()
