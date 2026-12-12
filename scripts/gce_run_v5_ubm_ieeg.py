#!/usr/bin/env python3
"""End-to-end Google Compute Engine (GCE) L4 GPU orchestrator for `NeuroFlow-Voice v5 x UBM iEEG`.

Designed for an Ubuntu Deep Learning VM (`g2-standard-12`, `1 x NVIDIA L4 24GB`):
  1. Bootstraps system tools (`rclone`, `ffmpeg`, `liblsl`, `uv`) and **two strictly isolated
     Python 3.12 virtual environments** (preserving license & dependency isolation):
       - `Project_NeuroFlow_Voice/.venv` (`MIT` core: CUDA PyTorch, `vocos`, `onnxruntime`,
         `transformers` `Whisper-small.en`, `Wav2Vec2-CTC`, `cmudict`, `h5py`);
       - `<dest_root>/.venv_ubm` (`CC BY-NC 4.0` research teacher worker: `universal-brain>=0.1.1`,
         PyTorch >= 2.10 CUDA `BF16` `varlen_attn`, `torchtitan`);
  2. Stages `Dutch-iBIDS` 10-subject `3D-sEEG` (`dutch_ibids_all10`), any cached `ubm_*.tar.gz`
     preprocessed suites from Google Drive (`gdrive:BCI_Research_Assets`), and 100% frozen
     `NeuroFlow-Voice v5` `LibriTTS-R 100h` `2-Step MeanFlow` weights (`TYTYZhu/NeuroFlow-Voice-v5`);
  3. Runs `--phase {smoke, phase1, phase2, all}` via `Project_NeuroFlow_Voice/scripts/run_v5_ubm_ieeg.py`:
       - `phase1`: `Angrick 2025` chronic `128-ch` ALS ECoG (`50words` + `+17m` drift + `NGSLS`
         ~700-word open-vocabulary) + `Dutch-iBIDS` 10-subject cross-brain transfer + strict
         `val`-only distillation hyperparameter tuning;
       - `phase2`: `Bouchard 2013` `256-ch` vSMC high-density ECoG English CV syllables (`EC2`,
         `GP31`) streamed from DANDI `000019` with immediate raw `.nwb` cleanup;
  4. Packs multi-trial preprocessed suites as single `.tar.gz` archives (avoiding Google Drive
     small-file API throttling), backs up checkpoints/reports/audio samples to Google Drive, and
     stages a compact `gce_v5_ubm_results_bundle/` for fast `gcloud compute scp` retrieval.
"""

from __future__ import annotations

import argparse
import ctypes.util
import json
import os
import platform
import shutil
import subprocess
import tarfile
import time
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
NF_DIR = REPO_ROOT / "Project_NeuroFlow_Voice"
DEFAULT_DEST_ROOT = Path.home() / "gce_nvme"
DEFAULT_RCLONE_REMOTE = "gdrive:BCI_Research_Assets"

LIBLSL_DEB_URLS: tuple[str, ...] = (
    "https://github.com/sccn/liblsl/releases/download/v1.16.2/liblsl-1.16.2-jammy_amd64.deb",
    "https://github.com/sccn/liblsl/releases/download/v1.16.2/liblsl-1.16.2-focal_amd64.deb",
)

NF_EXTRA_PIP_PKGS: tuple[str, ...] = (
    "transformers",
    "vocos",
    "onnx",
    "onnxscript",
    "onnxruntime",
    "cmudict",
    "pylsl",
    "h5py",
    "safetensors",
    "huggingface_hub",
    "scikit-learn",
    "scipy",
)

PREPROCESSED_TAR_SPECS: tuple[tuple[str, str], ...] = (
    (
        "ubm_angrick_50words",
        "raw_datasets/angrick2025_corticom_ecog/preprocessed",
    ),
    (
        "ubm_angrick_ngsls",
        "raw_datasets/angrick2025_corticom_ecog/preprocessed",
    ),
    (
        "ubm_dutch10_v5",
        "raw_datasets/dutch_ibids_all10/preprocessed",
    ),
    (
        "ubm_bouchard2013",
        "raw_datasets/bouchard2013_ecog/preprocessed",
    ),
)


def _sudo_prefix() -> list[str]:
    if platform.system() == "Linux" and hasattr(os, "geteuid") and os.geteuid() != 0:
        return ["sudo", "-n"]
    return []


def _ensure_system_packages_and_liblsl(extra_env: dict[str, str]) -> None:
    """Install `rclone`, `ffmpeg`, `unzip`, build tools, and `liblsl` on Linux GCE VMs."""
    if platform.system() != "Linux":
        return
    sudo = _sudo_prefix()
    needed_bins = [
        b for b in ("rclone", "ffmpeg", "unzip", "git", "gcc") if shutil.which(b) is None
    ]
    if needed_bins:
        print(f"[BOOTSTRAP] Installing missing system tools: {needed_bins}", flush=True)
        subprocess.run([*sudo, "apt-get", "update", "-qq"], check=False)
        subprocess.run(
            [
                *sudo,
                "apt-get",
                "install",
                "-y",
                "-qq",
                "python3-venv",
                "python3-pip",
                "rclone",
                "ffmpeg",
                "unzip",
                "git",
                "build-essential",
                "curl",
                "libpugixml1v5",
            ],
            check=False,
        )
        if shutil.which("rclone") is None:
            subprocess.run(
                ["bash", "-lc", "curl -fsSL https://rclone.org/install.sh | sudo -n bash"],
                check=False,
            )

    def _probe_lsl() -> str | None:
        cands = [
            ctypes.util.find_library("lsl") or "",
            "/usr/lib/x86_64-linux-gnu/liblsl.so",
            "/usr/lib/x86_64-linux-gnu/liblsl.so.2",
            "/usr/lib/liblsl.so",
            "/usr/local/lib/liblsl.so",
        ]
        for c in cands:
            if not c:
                continue
            try:
                ctypes.CDLL(c)
                return c
            except OSError:
                continue
        return None

    lsl_path = _probe_lsl()
    if lsl_path is None:
        subprocess.run([*sudo, "apt-get", "update", "-qq"], check=False)
        subprocess.run(
            [*sudo, "apt-get", "install", "-y", "-qq", "libpugixml1v5", "liblsl-dev"],
            check=False,
        )
        lsl_path = _probe_lsl()
    if lsl_path is None:
        deb_dst = Path("/tmp/liblsl_amd64.deb")
        for url in LIBLSL_DEB_URLS:
            try:
                urllib.request.urlretrieve(url, deb_dst)
                subprocess.run([*sudo, "dpkg", "-i", str(deb_dst)], check=False)
                subprocess.run([*sudo, "apt-get", "install", "-y", "-f", "-qq"], check=False)
                lsl_path = _probe_lsl()
                if lsl_path is not None:
                    break
            except OSError:
                continue
    if lsl_path is not None:
        extra_env["PYLSL_LIB"] = lsl_path


def _ensure_uv_bin() -> Path:
    """Ensure Astral `uv` is installed for deterministic Python 3.12 virtual environments."""
    candidates = [
        shutil.which("uv"),
        str(Path.home() / ".local" / "bin" / "uv"),
        str(Path.home() / ".cargo" / "bin" / "uv"),
    ]
    for c in candidates:
        if c and Path(c).exists():
            return Path(c)
    print("[BOOTSTRAP] Installing Astral `uv` package manager...", flush=True)
    subprocess.run(
        ["bash", "-lc", "curl -LsSf https://astral.sh/uv/install.sh | sh"],
        check=True,
    )
    uv_p = Path.home() / ".local" / "bin" / "uv"
    if not uv_p.exists():
        raise FileNotFoundError(f"`uv` not found at {uv_p} after installation.")
    return uv_p


def _uv_env() -> dict[str, str]:
    env = os.environ.copy()
    env.setdefault("UV_HTTP_TIMEOUT", "300")
    env.setdefault("UV_CONCURRENT_DOWNLOADS", "4")
    return env


def _detect_gpu_major_cap() -> int:
    """Return major CUDA compute capability (e.g. `7` on V100/T4, `8` on L4/A100)."""
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=compute_cap", "--format=csv,noheader"],
            text=True,
        ).strip()
        first = out.splitlines()[0].strip()
        return int(first.split(".")[0])
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return 8


def _pin_cu126_torch_if_pre_ampere(uv_bin: Path, py_bin: Path, *, with_titan: bool) -> None:
    """Install `cu126` PyTorch 2.10 wheels when running on Volta/Turing (`sm_70` / `sm_75`)."""
    if _detect_gpu_major_cap() >= 8:
        return
    print(f"[CUDA COMPAT] Pinning torch==2.10.0+cu126 (sm_70/sm_75) in {py_bin} ...", flush=True)
    subprocess.run(
        [
            str(uv_bin),
            "pip",
            "install",
            "--python",
            str(py_bin),
            "--extra-index-url",
            "https://download.pytorch.org/whl/cu126",
            "--index-strategy",
            "unsafe-best-match",
            "torch==2.10.0+cu126",
            "torchaudio==2.10.0+cu126",
            "torchvision==0.25.0+cu126",
        ],
        env=_uv_env(),
        check=True,
    )
    if with_titan:
        subprocess.run(
            [
                str(uv_bin),
                "pip",
                "install",
                "--python",
                str(py_bin),
                "--no-deps",
                "torchtitan==0.2.2",
            ],
            env=_uv_env(),
            check=True,
        )


def _ensure_neuroflow_venv() -> Path:
    """Create/verify `Project_NeuroFlow_Voice/.venv` (Python 3.12 + CUDA PyTorch + v5 voice deps)."""
    uv_bin = _ensure_uv_bin()
    venv_dir = NF_DIR / ".venv"
    py_bin = venv_dir / "bin" / "python"

    healthy = False
    if py_bin.exists():
        chk = subprocess.run(
            [
                str(py_bin),
                "-c",
                (
                    "import sys, torch; "
                    "ok = (sys.version_info[:2] == (3, 12) and torch.cuda.is_available()); "
                    "x = torch.ones((4, 4), device='cuda'); _ = float((x @ x).sum()); "
                    "import torchaudio, transformers, vocos, onnxruntime, h5py, "
                    "cmudict, neuroflow; "
                    "raise SystemExit(0 if ok else 2)"
                ),
            ],
            capture_output=True,
            check=False,
        )
        healthy = chk.returncode == 0

    if not healthy:
        print(f"[BOOTSTRAP] Provisioning NeuroFlow v5 CUDA venv at {venv_dir} ...", flush=True)
        subprocess.run(
            [str(uv_bin), "venv", "--python", "3.12", "--clear", str(venv_dir)],
            env=_uv_env(),
            check=True,
        )
        subprocess.run(
            [
                str(uv_bin),
                "pip",
                "install",
                "--python",
                str(py_bin),
                "-e",
                str(NF_DIR),
                *NF_EXTRA_PIP_PKGS,
            ],
            env=_uv_env(),
            check=True,
        )
        _pin_cu126_torch_if_pre_ampere(uv_bin, py_bin, with_titan=False)
    return py_bin


def _ensure_isolated_ubm_venv(dest_root: Path) -> Path:
    """Create/verify isolated `.venv_ubm` (Python 3.12 + `universal-brain>=0.1.1` + CUDA >=2.10)."""
    uv_bin = _ensure_uv_bin()
    venv_dir = dest_root / ".venv_ubm"
    py_bin = venv_dir / "bin" / "python"

    healthy = False
    if py_bin.exists():
        chk = subprocess.run(
            [
                str(py_bin),
                "-c",
                (
                    "import sys, torch; "
                    "ok = (sys.version_info[:2] == (3, 12) and torch.cuda.is_available()); "
                    "x = torch.ones((4, 4), device='cuda'); _ = float((x @ x).sum()); "
                    "import scipy, universal_brain; "
                    "from torchtitan.models.attention import VarlenMetadata; "
                    "raise SystemExit(0 if ok else 2)"
                ),
            ],
            capture_output=True,
            check=False,
        )
        healthy = chk.returncode == 0

    if not healthy:
        print(
            f"[BOOTSTRAP] Provisioning isolated Universal Brain venv at {venv_dir} ...",
            flush=True,
        )
        subprocess.run(
            [str(uv_bin), "venv", "--python", "3.12", "--clear", str(venv_dir)],
            env=_uv_env(),
            check=True,
        )
        subprocess.run(
            [
                str(uv_bin),
                "pip",
                "install",
                "--python",
                str(py_bin),
                "universal-brain>=0.1.1",
                "scipy",
                "numpy",
            ],
            env=_uv_env(),
            check=True,
        )
        _pin_cu126_torch_if_pre_ampere(uv_bin, py_bin, with_titan=True)

    probe = subprocess.check_output(
        [
            str(py_bin),
            "-c",
            (
                "import json, torch; "
                "assert torch.cuda.is_available(), 'CUDA unavailable in .venv_ubm!'; "
                "x = torch.ones((4, 4), device='cuda'); _ = float((x @ x).sum()); "
                "import universal_brain; "
                "print(json.dumps({'torch': torch.__version__, "
                "'gpu': torch.cuda.get_device_name(0), "
                "'cap': list(torch.cuda.get_device_capability(0))}))"
            ),
        ],
        text=True,
    ).strip()
    print(f"[UBM VENV READY] {probe}", flush=True)
    return py_bin


def _rclone_copy(
    src: str,
    dst: str,
    *,
    transfers: int = 2,
    max_attempts: int = 8,
    extra_args: tuple[str, ...] = (),
) -> bool:
    """Run resilient `rclone copy` with backoff against shared `client_id` Drive quota spikes."""
    rclone_bin = shutil.which("rclone")
    if rclone_bin is None:
        print("[WARN] rclone binary not found!", flush=True)
        return False
    eff_tx = max(1, min(transfers, 3))
    for attempt in range(1, max_attempts + 1):
        print(f"[RCLONE {attempt}/{max_attempts}] {src} -> {dst}", flush=True)
        proc = subprocess.run(
            [
                rclone_bin,
                "copy",
                "--update",
                "--drive-chunk-size=128M",
                "--tpslimit=2",
                f"--transfers={eff_tx}",
                f"--checkers={eff_tx}",
                "--retries=6",
                "--low-level-retries=15",
                *extra_args,
                src,
                dst,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0:
            return True
        err_tail = (proc.stderr or "")[-400:].lower()
        if "directory not found" in err_tail or "object not found" in err_tail:
            return False
        wait_s = min(60, 8 * attempt)
        print(f"[RCLONE RETRY] exit={proc.returncode}, sleeping {wait_s}s...", flush=True)
        time.sleep(wait_s)
    return False


def _stage_inputs(
    nf_py: Path,
    dest_root: Path,
    nf_storage: Path,
    rclone_remote: str,
    phase: str,
    run_env: dict[str, str],
) -> None:
    """Stage cached `.tar.gz` suites, `Dutch-iBIDS` 10-subject NWBs, & frozen `v5` 100h weights."""
    rem = rclone_remote.rstrip("/")
    raw_dir = nf_storage / "data" / "raw"
    proc_dir = nf_storage / "data" / "processed"
    tar_stage = dest_root / "tar_staging"
    raw_dir.mkdir(parents=True, exist_ok=True)
    proc_dir.mkdir(parents=True, exist_ok=True)
    tar_stage.mkdir(parents=True, exist_ok=True)

    # 1. Pull any pre-built production `.tar.gz` suite caches from Google Drive
    if phase != "smoke":
        for suite_dir_name, drive_rel_parent in PREPROCESSED_TAR_SPECS:
            if phase == "phase1" and "bouchard" in suite_dir_name:
                continue
            if phase == "phase2" and "bouchard" not in suite_dir_name:
                continue
            target_dir = proc_dir / suite_dir_name
            if target_dir.exists() and any(target_dir.iterdir()):
                continue
            tar_name = f"{suite_dir_name}.tar.gz"
            local_tar = tar_stage / tar_name
            if _rclone_copy(f"{rem}/{drive_rel_parent}/{tar_name}", str(tar_stage), transfers=1) and (
                local_tar.exists()
            ):
                print(f"[STAGE] Extracting cached {tar_name} -> {proc_dir} ...", flush=True)
                with tarfile.open(local_tar, "r:gz") as tf:
                    tf.extractall(proc_dir)
                local_tar.unlink(missing_ok=True)

    # 2. Stage `Dutch-iBIDS` 10-subject raw NWB+TSV files (`~4.2 GB`, 40 files) when needed
    if phase in ("smoke", "phase1", "all"):
        dutch_cache_ok = (proc_dir / "ubm_dutch10_v5" / "sub-08" / "suite_manifest.json").exists()
        dutch_raw = raw_dir / "dutch_ibids_10sub"
        subjects_needed = (
            ("sub-01", "sub-02", "sub-03", "sub-08")
            if phase == "smoke"
            else tuple(f"sub-{i:02d}" for i in range(1, 11))
        )
        missing_subs = [
            s
            for s in subjects_needed
            if not (dutch_raw / s / "ieeg" / f"{s}_task-wordProduction_ieeg.nwb").exists()
        ]
        if (phase == "smoke" or not dutch_cache_ok) and missing_subs:
            print(f"[STAGE] Pulling Dutch-iBIDS subjects {missing_subs} from Drive...", flush=True)
            for sid in missing_subs:
                _rclone_copy(
                    f"{rem}/raw_datasets/dutch_ibids_all10/{sid}",
                    str(dutch_raw / sid),
                    transfers=2,
                )

    # 3. Download 100% frozen `NeuroFlow-Voice v5` 100h studio voice weights + Vocos codec + Whisper
    print("[STAGE] Downloading frozen NeuroFlow-Voice v5 100h studio prior weights...", flush=True)
    subprocess.run(
        [
            str(nf_py),
            str(NF_DIR / "scripts" / "download_v5_pretrained_weights.py"),
            "--anchor",
            "prior_only",
            "--include-reports",
        ],
        cwd=str(NF_DIR),
        env=run_env,
        check=True,
    )
    subprocess.run(
        [str(nf_py), str(NF_DIR / "scripts" / "download_pretrained_codecs.py")],
        cwd=str(NF_DIR),
        env=run_env,
        check=False,
    )


def _sync_to_drive(
    dest_root: Path,
    nf_storage: Path,
    rclone_remote: str,
    *,
    include_preprocessed: bool = True,
) -> None:
    """Pack preprocessed suites as single `.tar.gz` files and sync outputs/checkpoints to Drive."""
    rem = rclone_remote.rstrip("/")
    proc_dir = nf_storage / "data" / "processed"
    tar_out = dest_root / "tar_uploads"
    tar_out.mkdir(parents=True, exist_ok=True)

    if include_preprocessed:
        for suite_dir_name, drive_rel_parent in PREPROCESSED_TAR_SPECS:
            src_suite = proc_dir / suite_dir_name
            if not src_suite.exists() or not any(src_suite.iterdir()):
                continue
            tar_p = tar_out / f"{suite_dir_name}.tar.gz"
            sentinel_p = tar_out / f".{suite_dir_name}.synced"
            if not sentinel_p.exists():
                print(f"[ARCHIVE] Packing {suite_dir_name} -> {tar_p.name} ...", flush=True)
                with tarfile.open(tar_p, "w:gz") as tf:
                    tf.add(src_suite, arcname=suite_dir_name)
                if _rclone_copy(str(tar_p), f"{rem}/{drive_rel_parent}", transfers=1):
                    sentinel_p.write_text("ok\n", encoding="utf-8")
                tar_p.unlink(missing_ok=True)

    # Sync production outputs & checkpoints (excluding `*smoke*` temporary artifacts)
    out_src = nf_storage / "outputs" / "v5_ubm_ieeg"
    if out_src.exists() and any(out_src.iterdir()):
        _rclone_copy(
            str(out_src),
            f"{rem}/reproduction_runs/neuroflow_v5_ubm_ieeg/outputs",
            transfers=2,
            extra_args=("--exclude", "*smoke*"),
        )

    ckpt_src = nf_storage / "models" / "checkpoints" / "v5_ubm_ieeg"
    if ckpt_src.exists() and any(ckpt_src.iterdir()):
        _rclone_copy(
            str(ckpt_src),
            f"{rem}/reproduction_runs/neuroflow_v5_ubm_ieeg/checkpoints",
            transfers=2,
            extra_args=("--exclude", "*smoke*"),
        )

    onnx_src = nf_storage / "models" / "onnx_v5_ubm_ieeg"
    if onnx_src.exists() and any(onnx_src.iterdir()):
        _rclone_copy(
            str(onnx_src),
            f"{rem}/reproduction_runs/neuroflow_v5_ubm_ieeg/onnx",
            transfers=2,
            extra_args=("--exclude", "*smoke*"),
        )


def _assemble_results_bundle(dest_root: Path, nf_storage: Path) -> Path:
    """Assemble compact `gce_v5_ubm_results_bundle/` (JSON reports + representative `.wav`s)."""
    bundle = dest_root / "gce_v5_ubm_results_bundle"
    if bundle.exists():
        shutil.rmtree(bundle)
    (bundle / "reports").mkdir(parents=True, exist_ok=True)
    (bundle / "audio_samples").mkdir(parents=True, exist_ok=True)

    out_src = nf_storage / "outputs" / "v5_ubm_ieeg"
    if out_src.exists():
        for jp in sorted(out_src.glob("*.json")):
            shutil.copy2(jp, bundle / "reports" / jp.name)
        for sub_d in sorted(out_src.iterdir()):
            if not sub_d.is_dir() or "smoke" in sub_d.name:
                continue
            distilled_wavs = sorted(sub_d.rglob("*distilled_causal*.wav"))[:12]
            other_wavs = [
                w for w in sorted(sub_d.rglob("*.wav")) if w not in set(distilled_wavs)
            ][:12]
            for wp in [*distilled_wavs, *other_wavs]:
                rel = wp.relative_to(out_src)
                dst_w = bundle / "audio_samples" / rel
                dst_w.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(wp, dst_w)
    return bundle


def main() -> None:
    parser = argparse.ArgumentParser(
        description="End-to-end GCE L4 GPU orchestrator for NeuroFlow-Voice v5 x Universal Brain."
    )
    parser.add_argument(
        "--phase",
        choices=("smoke", "phase1", "phase2", "all"),
        default="all",
        help="Execution stage: fast smoke check, Phase 1 (with val tuning), Phase 2, or all.",
    )
    parser.add_argument("--dest-root", type=Path, default=DEFAULT_DEST_ROOT)
    parser.add_argument("--rclone-remote", type=str, default=DEFAULT_RCLONE_REMOTE)
    parser.add_argument("--sync-only", action="store_true")
    parser.add_argument("--poweroff-on-success", action="store_true")
    args = parser.parse_args()

    dest_root = args.dest_root.expanduser().resolve()
    nf_storage = dest_root / "neuroflow_storage"
    nf_storage.mkdir(parents=True, exist_ok=True)

    if args.sync_only:
        _sync_to_drive(dest_root, nf_storage, args.rclone_remote, include_preprocessed=True)
        return

    t0 = time.perf_counter()
    extra_env: dict[str, str] = {
        "NEUROFLOW_STORAGE_ROOT": str(nf_storage),
        "HF_HOME": str(nf_storage / "models" / "hf_cache"),
        "TORCH_HOME": str(nf_storage / "models" / "torchaudio_hub"),
        "TOKENIZERS_PARALLELISM": "false",
    }
    _ensure_system_packages_and_liblsl(extra_env)
    nf_py = _ensure_neuroflow_venv()
    ubm_py = _ensure_isolated_ubm_venv(dest_root)

    run_env = os.environ.copy()
    run_env.update(extra_env)

    hw_summary: dict[str, Any] = json.loads(
        subprocess.check_output(
            [
                str(nf_py),
                "-c",
                (
                    "import json, torch; "
                    "print(json.dumps({"
                    "'nf_torch': torch.__version__, "
                    "'cuda': torch.cuda.is_available(), "
                    "'device': torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'cpu'"
                    "}))"
                ),
            ],
            env=run_env,
            text=True,
        )
    )
    print(f"[GCE HARDWARE] {json.dumps(hw_summary)}", flush=True)

    _stage_inputs(
        nf_py=nf_py,
        dest_root=dest_root,
        nf_storage=nf_storage,
        rclone_remote=args.rclone_remote,
        phase=args.phase,
        run_env=run_env,
    )

    is_smoke = args.phase == "smoke"
    cli_phase = "all" if is_smoke else args.phase
    cmd = [
        str(nf_py),
        "-u",
        str(NF_DIR / "scripts" / "run_v5_ubm_ieeg.py"),
        "--phase",
        cli_phase,
        "--ubm-python",
        str(ubm_py),
    ]
    if is_smoke:
        cmd.append("--smoke")

    print(f"[RUN PIPELINE] {' '.join(cmd)}", flush=True)
    subprocess.run(cmd, cwd=str(NF_DIR), env=run_env, check=True)

    if not is_smoke:
        _sync_to_drive(dest_root, nf_storage, args.rclone_remote, include_preprocessed=True)
        bundle = _assemble_results_bundle(dest_root, nf_storage)
        print(f"[BUNDLE READY] {bundle}", flush=True)

    elapsed_min = (time.perf_counter() - t0) / 60.0
    print(
        f"[COMPLETED] Phase '{args.phase}' finished cleanly in {elapsed_min:.1f} min.",
        flush=True,
    )

    if args.poweroff_on_success and not is_smoke and platform.system() == "Linux":
        print("[POWEROFF] Shutting down GCE VM after verified Google Drive sync...", flush=True)
        subprocess.run([*_sudo_prefix(), "poweroff"], check=False)


if __name__ == "__main__":
    main()
