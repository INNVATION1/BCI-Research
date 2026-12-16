#!/usr/bin/env python3
"""Google Colab L4 GPU Orchestrator for `NeuroFlow-Voice v5.1 × Universal Brain` Ablation Sprint.

Designed specifically for a live **Google Colab NVIDIA L4 (24 GB VRAM)** runtime paired with the
`101+ GB` `BCI_Research_Assets` cache on Google Drive
(`/content/drive/MyDrive/BCI_Research_Assets`):

  1. **Hardware & Drive Gate**:
     - Verifies CUDA GPU availability (`NVIDIA L4` `sm_89` `BF16` or Ampere+ GPU) and `/content`
       NVMe free disk capacity (failing fast if accidentally attached to a CPU runtime unless
       `--allow-cpu` or `--smoke` is explicitly set).
     - Auto-mounts `/content/drive` inside Colab when not yet mounted and verifies
       `BCI_Research_Assets`.

  2. **Two-Environment License-Isolated Bootstrap**:
     - **MIT Runtime (`Project_NeuroFlow_Voice/.venv` or Colab system CUDA Python)**: Installs
       `liblsl` + lightweight `NeuroFlow-Voice` dependencies (`vocos`, `cmudict`, `pynwb`, `h5py`,
       `onnx`, `onnxscript`, `onnxruntime`, `piper-tts`, `pylsl`, `huggingface_hub`, `transformers`,
       `jiwer`, `safetensors`, `scikit-learn`, `scipy`) layered directly over Colab's preinstalled
       CUDA PyTorch (`< 30 s`, zero redundant 2.5 GB PyTorch wheel download).
     - **Isolated `CC BY-NC 4.0` Teacher Worker (`<dest_root>/.venv_ubm`)**: Provisions an isolated
       Python 3.12 `uv` virtual environment with `universal-brain`
       (`https://github.com/facebookresearch/universal-brain.git`), verifies CUDA `BF16` &
       `VarlenMetadata`, and pre-caches `facebook/universal-brain-ieeg` (`tiny`, `small`, `base`)
       weights onto local NVMe (`HF_HOME`).

  3. **Zero-FUSE-Bottleneck NVMe Staging**:
     - Extracts all cached `.tar.gz` preprocessed clinical iEEG suites (`ubm_angrick_50words`,
       `ubm_angrick_ngsls`, `ubm_angrick_syllables` if cached, `ubm_dutch10_v5`, `ubm_bouchard2013`)
       from Google Drive directly onto `/content/neuroflow_storage/data/processed/`.
     - Pulls 100% frozen `TYTYZhu/NeuroFlow-Voice-v5` (`LibriTTS-R 100h` `2-Step MeanFlow` +
       `MelPhonemeIntelligibilityHead` + `CausalSAPPIProsodyPredictor`) weights and baseline `v1`
       clinical iEEG reports from `TYTYZhu/NeuroFlow-Voice-v5-Clinical-iEEG` (`reports/`).

  4. **Controlled Cumulative Ablation Execution & Drive Archival (`M1 -> M2 -> M3`)**:
     - Invokes `Project_NeuroFlow_Voice/scripts/run_v51_sprint.py --stage <stage> --ubm-python ...`
       with live unbuffered telemetry.
     - Packs newly created/expanded preprocessed suites (`ubm_angrick_syllables.tar.gz`, 4-subject
       `ubm_bouchard2013.tar.gz`, and `ubm_teacher_caches.tar.gz`) as single `.tar.gz` archives and
       syncs all `v5.1` JSON audit reports, checkpoints, FP32/INT8-Q8 ONNX graphs, and audio demos
       back to Google Drive (`reproduction_runs/neuroflow_v51_ubm_sprint/`).

Colab L4 usage:
    # Phase 1: Stage NVMe assets + warm .venv_ubm while code verification completes
    !python3 -u /content/BCI-Research/scripts/colab_run_v51_sprint.py --bootstrap-only

    # Phase 2: Execute M1 -> M2 -> M3 controlled cumulative ablation & archive to Google Drive
    !python3 -u /content/BCI-Research/scripts/colab_run_v51_sprint.py --stage all
"""

from __future__ import annotations

import argparse
import ctypes.util
import importlib
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DRIVE_ASSETS = Path("/content/drive/MyDrive/BCI_Research_Assets")
DEFAULT_DEST_ROOT = Path("/content")
REPO_GIT_URL = "https://github.com/INNVATION1/BCI-Research.git"
CLINICAL_V1_HF_REPO = "TYTYZhu/NeuroFlow-Voice-v5-Clinical-iEEG"
UBM_GIT_URL = "git+https://github.com/facebookresearch/universal-brain.git"

LIBLSL_DEB_URLS: tuple[str, ...] = (
    "https://github.com/sccn/liblsl/releases/download/v1.16.2/liblsl-1.16.2-jammy_amd64.deb",
    "https://github.com/sccn/liblsl/releases/download/v1.16.2/liblsl-1.16.2-focal_amd64.deb",
)

# (module_import_name, pip_requirement_spec)
NF_COLAB_RUNTIME_DEPS: tuple[tuple[str, str], ...] = (
    ("vocos", "vocos>=0.1.0"),
    ("cmudict", "cmudict>=1.0.32"),
    ("pynwb", "pynwb>=2.8.0"),
    ("h5py", "h5py>=3.10.0"),
    ("onnx", "onnx>=1.16.0"),
    ("onnxscript", "onnxscript>=0.1.0"),
    ("onnxruntime", "onnxruntime>=1.18.0"),
    ("piper", "piper-tts>=1.2.0"),
    ("pylsl", "pylsl>=1.16.0"),
    ("huggingface_hub", "huggingface_hub>=0.26.0"),
    ("transformers", "transformers>=4.44.0"),
    ("jiwer", "jiwer>=3.0.0"),
    ("safetensors", "safetensors>=0.4.3"),
    ("sklearn", "scikit-learn>=1.4.0"),
    ("scipy", "scipy>=1.13.0"),
)

# (extracted_dir_name_under_processed, relative_parent_under_drive_assets, required_in_phase1)
PREPROCESSED_TAR_SPECS: tuple[tuple[str, str, bool], ...] = (
    (
        "ubm_angrick_50words",
        "raw_datasets/angrick2025_corticom_ecog/preprocessed",
        True,
    ),
    (
        "ubm_angrick_ngsls",
        "raw_datasets/angrick2025_corticom_ecog/preprocessed",
        True,
    ),
    (
        "ubm_angrick_syllables",
        "raw_datasets/angrick2025_corticom_ecog/preprocessed",
        False,
    ),
    (
        "ubm_dutch10_v5",
        "raw_datasets/dutch_ibids_all10/preprocessed",
        True,
    ),
    (
        "ubm_bouchard2013",
        "raw_datasets/bouchard2013_ecog/preprocessed",
        True,
    ),
)

CLINICAL_V1_REPORT_RELPATHS: tuple[tuple[str, str], ...] = (
    (
        "reports/v5_ubm_clinical_ieeg_master_report.json",
        "v5_ubm_clinical_ieeg_master_report.json",
    ),
    ("reports/phase1_report.json", "phase1_report.json"),
    ("reports/phase2_report.json", "phase2_report.json"),
    ("reports/phase1_tuned_distill_weights.json", "phase1_tuned_distill_weights.json"),
    (
        "reports/dutch10_cross_subject_v5_report.json",
        "dutch10_cross_subject_v5/dutch10_cross_subject_v5_report.json",
    ),
)


def _sudo_prefix() -> list[str]:
    if platform.system() == "Linux" and hasattr(os, "geteuid") and os.geteuid() != 0:
        return ["sudo", "-n"]
    return []


def _disk_free_gb(target: Path) -> float:
    probe = target if target.exists() else target.parent
    usage = shutil.disk_usage(probe)
    return round(float(usage.free) / (1024.0**3), 2)


def _probe_gpu_hardware(*, require_gpu: bool) -> dict[str, Any]:
    """Inspect PyTorch CUDA device, compute capability, VRAM, and `/content` NVMe free space."""
    info: dict[str, Any] = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "cuda_available": False,
        "device_name": "cpu",
        "vram_gb": 0.0,
        "compute_capability": [0, 0],
        "bf16_supported": False,
        "torch_version": "uninstalled",
    }
    try:
        torch_mod: Any = importlib.import_module("torch")
        info["torch_version"] = str(torch_mod.__version__)
        cuda_ok = bool(torch_mod.cuda.is_available())
        info["cuda_available"] = cuda_ok
        if cuda_ok:
            props = torch_mod.cuda.get_device_properties(0)
            cap = list(torch_mod.cuda.get_device_capability(0))
            info["device_name"] = str(props.name)
            info["vram_gb"] = round(float(props.total_memory) / (1024.0**3), 2)
            info["compute_capability"] = cap
            info["bf16_supported"] = bool(cap[0] >= 8)
    except ModuleNotFoundError:
        pass

    if shutil.which("nvidia-smi") is not None:
        smi = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,driver_version",
                "--format=csv,noheader",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if smi.returncode == 0 and smi.stdout.strip():
            info["nvidia_smi"] = smi.stdout.strip().splitlines()[0].strip()

    if require_gpu and not info["cuda_available"]:
        raise RuntimeError(
            "CUDA GPU required for Colab v5.1 L4 sprint, but active runtime reported CPU! "
            "Switch Colab Runtime -> Change runtime type -> L4 GPU (or pass --allow-cpu / --smoke)."
        )
    return info


def _ensure_drive_mounted(drive_assets: Path, *, allow_missing_drive: bool = False) -> bool:
    """Mount `/content/drive` when running inside Google Colab and verify `BCI_Research_Assets`."""
    if not drive_assets.exists():
        try:
            colab_drive: Any = importlib.import_module("google.colab.drive")
            print("[DRIVE] Mounting Google Drive at /content/drive ...", flush=True)
            colab_drive.mount("/content/drive")
        except ModuleNotFoundError:
            pass

    if drive_assets.exists():
        return True
    if allow_missing_drive:
        print(f"[DRIVE] Warning: {drive_assets} not found (continuing without Drive).", flush=True)
        return False
    raise FileNotFoundError(
        f"Google Drive asset pool not found at {drive_assets}. "
        "Ensure Google Drive is mounted at /content/drive and contains BCI_Research_Assets."
    )


def _ensure_liblsl_and_ffmpeg(extra_env: dict[str, str]) -> str | None:
    """Ensure `ffmpeg` and `liblsl` shared library are available on Linux Colab/GCE hosts."""
    if platform.system() != "Linux":
        return None
    sudo = _sudo_prefix()

    def _probe_lsl() -> str | None:
        cands = [
            ctypes.util.find_library("lsl") or "",
            "/usr/lib/x86_64-linux-gnu/liblsl.so",
            "/usr/lib/x86_64-linux-gnu/liblsl.so.2",
            "/usr/lib/liblsl.so",
            "/usr/local/lib/liblsl.so",
        ]
        for cand in cands:
            if not cand:
                continue
            try:
                ctypes.CDLL(cand)
                return cand
            except OSError:
                continue
        return None

    if shutil.which("ffmpeg") is None:
        subprocess.run([*sudo, "apt-get", "update", "-qq"], check=False)
        subprocess.run([*sudo, "apt-get", "install", "-y", "-qq", "ffmpeg"], check=False)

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
        os.environ["PYLSL_LIB"] = lsl_path
    return lsl_path


def _ensure_uv_bin() -> Path:
    """Locate or install Astral `uv` for isolated Python 3.12 `.venv_ubm` provisioning."""
    candidates = [
        shutil.which("uv"),
        str(Path.home() / ".local" / "bin" / "uv"),
        str(Path.home() / ".cargo" / "bin" / "uv"),
    ]
    for cand in candidates:
        if cand and Path(cand).exists():
            return Path(cand)
    print("[BOOTSTRAP] Installing Astral `uv` package manager...", flush=True)
    subprocess.run(
        ["bash", "-lc", "curl -LsSf https://astral.sh/uv/install.sh | sh"],
        check=True,
    )
    uv_bin = Path.home() / ".local" / "bin" / "uv"
    if not uv_bin.exists():
        raise FileNotFoundError(f"`uv` binary missing at {uv_bin} after install.")
    return uv_bin


def _uv_env(extra_env: dict[str, str] | None = None) -> dict[str, str]:
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    env.setdefault("UV_HTTP_TIMEOUT", "300")
    env.setdefault("UV_CONCURRENT_DOWNLOADS", "4")
    return env


def _resolve_or_clone_repo_root(
    dest_root: Path,
    drive_assets: Path | None,
    explicit_repo_root: Path | None = None,
) -> tuple[Path, Path]:
    """Resolve `BCI-Research` checkout (auto-cloning on Colab when run directly from Drive)."""
    if explicit_repo_root is not None:
        repo_root = explicit_repo_root.expanduser().resolve()
    elif (REPO_ROOT / "Project_NeuroFlow_Voice" / "pyproject.toml").exists():
        repo_root = REPO_ROOT
    else:
        repo_root = (dest_root / "BCI-Research").resolve()

    nf_dir = repo_root / "Project_NeuroFlow_Voice"
    if not (nf_dir / "pyproject.toml").exists():
        print(f"[BOOTSTRAP] Cloning {REPO_GIT_URL} -> {repo_root} ...", flush=True)
        repo_root.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["git", "clone", "--depth", "1", REPO_GIT_URL, str(repo_root)],
            check=True,
        )

    # Keep `<repo_root>/scripts/colab_run_v51_sprint.py` synchronized when invoked from Drive
    self_path = Path(__file__).resolve()
    dst_self = repo_root / "scripts" / "colab_run_v51_sprint.py"
    if self_path != dst_self.resolve() and self_path.exists():
        dst_self.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(self_path, dst_self)

    # Overlay optional verified `v511_local_patch.tar.gz` (or legacy `v51_local_patch.tar.gz`)
    if drive_assets is not None and drive_assets.exists():
        for patch_name in ("v511_local_patch.tar.gz", "v51_local_patch.tar.gz"):
            patch_tar = drive_assets / "v51_sprint" / patch_name
            if patch_tar.exists():
                print(
                    f"[PATCH] Applying verified overlay {patch_tar} -> {repo_root}",
                    flush=True,
                )
                with tarfile.open(patch_tar, "r:gz") as tf:
                    tf.extractall(repo_root)
                break

    return repo_root, nf_dir


def _ensure_neuroflow_colab_python(nf_dir: Path) -> Path:
    """Layer `NeuroFlow-Voice` & lightweight deps over Colab's CUDA Python (or local `.venv`)."""
    local_venv_py = nf_dir / ".venv" / "bin" / "python"
    if local_venv_py.exists() and platform.system() != "Linux":
        return local_venv_py

    # On Colab Linux GPU, reuse `sys.executable` (with preinstalled CUDA PyTorch) via
    # `--system-site-packages` or direct layering so we never re-download a 2.5 GB CUDA torch wheel.
    py_bin = Path(sys.executable)
    if local_venv_py.exists():
        chk = subprocess.run(
            [str(local_venv_py), "-c", "import torch, neuroflow; assert torch.cuda.is_available()"],
            capture_output=True,
            check=False,
        )
        if chk.returncode == 0:
            py_bin = local_venv_py

    probe_map = {mod: spec for mod, spec in NF_COLAB_RUNTIME_DEPS}
    probe_script = (
        "import importlib.util, json; "
        f"m = {json.dumps(probe_map)}; "
        "missing = [spec for mod, spec in m.items() if importlib.util.find_spec(mod) is None]; "
        "print(json.dumps(missing))"
    )
    missing_specs: list[str] = json.loads(
        subprocess.check_output([str(py_bin), "-c", probe_script], text=True)
    )
    if missing_specs:
        print(f"[BOOTSTRAP] Installing NeuroFlow runtime deps: {missing_specs}", flush=True)
        subprocess.run(
            [str(py_bin), "-m", "pip", "install", "-q", "--no-input", *missing_specs],
            check=True,
        )

    editable_chk = subprocess.run(
        [
            str(py_bin),
            "-c",
            (
                "import neuroflow; from pathlib import Path; "
                f"p = Path(neuroflow.__file__).resolve(); "
                f"assert p.is_relative_to(Path({str(nf_dir)!r}))"
            ),
        ],
        capture_output=True,
        check=False,
    )
    if editable_chk.returncode != 0:
        print(
            f"[BOOTSTRAP] Installing editable Project_NeuroFlow_Voice into {py_bin} ...",
            flush=True,
        )
        subprocess.run(
            [str(py_bin), "-m", "pip", "install", "-q", "--no-deps", "-e", str(nf_dir)],
            check=True,
        )
    return py_bin


def _ensure_isolated_ubm_venv(
    dest_root: Path,
    run_env: dict[str, str],
    *,
    precache_sizes: tuple[str, ...] = ("tiny", "small", "base"),
) -> tuple[Path, dict[str, Any]]:
    """Provision isolated `.venv_ubm` (`CC BY-NC 4.0`) and warm `facebook/universal-brain-ieeg`."""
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
                    "import sys, torch, scipy, universal_brain; "
                    "from torchtitan.models.attention import VarlenMetadata; "
                    "ok = sys.version_info[:2] == (3, 12) and torch.cuda.is_available(); "
                    "raise SystemExit(0 if ok else 2)"
                ),
            ],
            capture_output=True,
            env=run_env,
            check=False,
        )
        healthy = chk.returncode == 0

    if not healthy:
        print(
            f"[BOOTSTRAP] Creating isolated Python 3.12 `.venv_ubm` at {venv_dir} ...",
            flush=True,
        )
        subprocess.run(
            [str(uv_bin), "venv", "--python", "3.12", "--clear", str(venv_dir)],
            env=_uv_env(run_env),
            check=True,
        )
        install_pypi = subprocess.run(
            [
                str(uv_bin),
                "pip",
                "install",
                "--python",
                str(py_bin),
                "universal-brain>=0.1.1",
                "scipy",
                "numpy",
                "huggingface_hub",
            ],
            env=_uv_env(run_env),
            check=False,
        )
        if install_pypi.returncode != 0:
            print(
                f"[BOOTSTRAP] Falling back to GitHub source {UBM_GIT_URL} for `.venv_ubm` ...",
                flush=True,
            )
            subprocess.run(
                [
                    str(uv_bin),
                    "pip",
                    "install",
                    "--python",
                    str(py_bin),
                    UBM_GIT_URL,
                    "scipy",
                    "numpy",
                    "huggingface_hub",
                ],
                env=_uv_env(run_env),
                check=True,
            )

    if precache_sizes:
        print(
            f"[UBM CACHE] Pre-warming facebook/universal-brain-ieeg {list(precache_sizes)} ...",
            flush=True,
        )
        precache_code = "\n".join(
            [
                "import json",
                "import torch",
                "from universal_brain import load_encoder",
                f"sizes = {json.dumps(list(precache_sizes))}",
                "loaded = {}",
                "for sz in sizes:",
                "    enc = load_encoder(sz, device='ieeg', progress=False)",
                "    loaded[sz] = int(sum(p.numel() for p in enc.parameters()))",
                "    del enc",
                "print(json.dumps({",
                "    'torch': torch.__version__,",
                "    'cuda': torch.cuda.is_available(),",
                "    'gpu': torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'cpu',",
                "    'cap': (",
                "        list(torch.cuda.get_device_capability(0))",
                "        if torch.cuda.is_available()",
                "        else [0, 0]",
                "    ),",
                "    'precached_params': loaded,",
                "}))",
            ]
        )
        ubm_info_raw = subprocess.check_output(
            [str(py_bin), "-c", precache_code],
            env=run_env,
            text=True,
        ).strip()
        ubm_meta: dict[str, Any] = json.loads(ubm_info_raw.splitlines()[-1])
    else:
        probe_raw = subprocess.check_output(
            [
                str(py_bin),
                "-c",
                (
                    "import json, torch, universal_brain; "
                    "g = torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'cpu'; "
                    "print(json.dumps({'torch': torch.__version__, "
                    "'cuda': torch.cuda.is_available(), 'gpu': g}))"
                ),
            ],
            env=run_env,
            text=True,
        ).strip()
        ubm_meta = json.loads(probe_raw.splitlines()[-1])

    return py_bin, ubm_meta


def _extract_drive_preprocessed_suites(
    drive_assets: Path,
    nf_storage: Path,
) -> dict[str, Any]:
    """Extract cached `.tar.gz` preprocessed clinical iEEG suites from Google Drive to NVMe."""
    proc_dir = nf_storage / "data" / "processed"
    proc_dir.mkdir(parents=True, exist_ok=True)
    summary: dict[str, Any] = {}

    for suite_dir_name, rel_parent, is_expected in PREPROCESSED_TAR_SPECS:
        target_dir = proc_dir / suite_dir_name
        tar_path = drive_assets / rel_parent / f"{suite_dir_name}.tar.gz"
        if target_dir.exists() and any(target_dir.iterdir()):
            n_files = sum(1 for p in target_dir.rglob("*") if p.is_file())
            summary[suite_dir_name] = {"status": "already_on_nvme", "files": n_files}
            continue
        if not tar_path.exists():
            status = "missing_expected_tar" if is_expected else "not_cached_yet_will_build_in_m2"
            summary[suite_dir_name] = {"status": status, "drive_tar": str(tar_path)}
            continue

        t0 = time.perf_counter()
        tar_mb = round(tar_path.stat().st_size / 1e6, 2)
        print(f"[STAGE] Extracting {tar_path.name} ({tar_mb} MB) -> {proc_dir} ...", flush=True)
        with tarfile.open(tar_path, "r:gz") as tf:
            tf.extractall(proc_dir)
        n_files = sum(1 for p in target_dir.rglob("*") if p.is_file())
        summary[suite_dir_name] = {
            "status": "extracted_to_nvme",
            "tar_mb": tar_mb,
            "files": n_files,
            "elapsed_sec": round(time.perf_counter() - t0, 2),
        }

    # Also restore any cached `ubm_teacher_caches.tar.gz` if present on Drive
    teacher_tar_candidates = (
        drive_assets
        / "reproduction_runs"
        / "neuroflow_v511_ubm_sprint"
        / "caches"
        / "ubm_teacher_caches.tar.gz",
        drive_assets
        / "reproduction_runs"
        / "neuroflow_v51_ubm_sprint"
        / "caches"
        / "ubm_teacher_caches.tar.gz",
        drive_assets
        / "reproduction_runs"
        / "neuroflow_v5_ubm_ieeg"
        / "caches"
        / "ubm_teacher_caches.tar.gz",
    )
    teacher_target = proc_dir / "ubm_teacher_caches"
    if not (teacher_target.exists() and any(teacher_target.iterdir())):
        for cand_tar in teacher_tar_candidates:
            if cand_tar.exists():
                print(f"[STAGE] Restoring cached teacher targets {cand_tar.name} ...", flush=True)
                with tarfile.open(cand_tar, "r:gz") as tf:
                    tf.extractall(proc_dir)
                summary["ubm_teacher_caches"] = {"status": "restored_from_drive"}
                break

    # If raw Angrick OSF folder exists on Drive, stage non-tar raw files so M2 SyllableRepetition
    # reuses any already-downloaded OSF files before fetching only missing tasks
    drive_angrick_raw = drive_assets / "raw_datasets" / "angrick2025_corticom_ecog"
    nvme_angrick_raw = nf_storage / "data" / "raw" / "angrick2025_s9juc"
    if drive_angrick_raw.exists() and not nvme_angrick_raw.exists():
        raw_subdirs = [
            p for p in drive_angrick_raw.iterdir() if p.is_dir() and p.name != "preprocessed"
        ]
        if raw_subdirs:
            nvme_angrick_raw.mkdir(parents=True, exist_ok=True)
            for sub_p in raw_subdirs:
                shutil.copytree(sub_p, nvme_angrick_raw / sub_p.name, dirs_exist_ok=True)
            summary["angrick_raw_staged_dirs"] = [p.name for p in raw_subdirs]

    return summary


def _stage_frozen_v5_and_v1_clinical_reports(
    nf_dir: Path,
    nf_py: Path,
    nf_storage: Path,
    drive_assets: Path | None,
    run_env: dict[str, str],
) -> list[str]:
    """Download frozen `TYTYZhu/NeuroFlow-Voice-v5` prior + `v1` clinical baseline JSON reports."""
    print(
        "[STAGE] Pulling frozen TYTYZhu/NeuroFlow-Voice-v5 100h studio voice stack...",
        flush=True,
    )
    subprocess.run(
        [
            str(nf_py),
            str(nf_dir / "scripts" / "download_v5_pretrained_weights.py"),
            "--anchor",
            "prior_only",
            "--include-reports",
        ],
        cwd=str(nf_dir),
        env=run_env,
        check=True,
    )
    subprocess.run(
        [str(nf_py), str(nf_dir / "scripts" / "download_pretrained_codecs.py")],
        cwd=str(nf_dir),
        env=run_env,
        check=False,
    )

    v1_out_dir = nf_storage / "outputs" / "v5_ubm_ieeg"
    v1_out_dir.mkdir(parents=True, exist_ok=True)
    drive_v1_out = (
        drive_assets / "reproduction_runs" / "neuroflow_v5_ubm_ieeg" / "outputs"
        if drive_assets is not None and drive_assets.exists()
        else None
    )

    staged_reports: list[str] = []
    hf_cache = nf_storage / "models" / "hf_cache"
    hf_cache.mkdir(parents=True, exist_ok=True)

    for hf_rel, local_rel in CLINICAL_V1_REPORT_RELPATHS:
        dst = v1_out_dir / local_rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists() and dst.stat().st_size > 0:
            staged_reports.append(local_rel)
            continue
        if drive_v1_out is not None and (drive_v1_out / local_rel).exists():
            shutil.copy2(drive_v1_out / local_rel, dst)
            staged_reports.append(local_rel)
            continue

        dl_code = (
            "import shutil; from pathlib import Path; "
            "from huggingface_hub import hf_hub_download; "
            f"p = hf_hub_download(repo_id={CLINICAL_V1_HF_REPO!r}, filename={hf_rel!r}, "
            f"repo_type='model', cache_dir={str(hf_cache)!r}); "
            f"shutil.copy2(p, {str(dst)!r})"
        )
        proc = subprocess.run([str(nf_py), "-c", dl_code], env=run_env, check=False)
        if proc.returncode == 0 and dst.exists():
            staged_reports.append(local_rel)

    print(f"[STAGE] Staged v1 clinical baseline reports: {staged_reports}", flush=True)
    return staged_reports


def _atomic_copy_file(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if (
        dst.exists()
        and dst.stat().st_size == src.stat().st_size
        and int(dst.stat().st_mtime) >= int(src.stat().st_mtime)
    ):
        return
    shutil.copy2(src, dst)


def _copy_tree_excluding_smoke(src_dir: Path, dst_dir: Path) -> int:
    if not src_dir.exists():
        return 0
    copied = 0
    for item in sorted(src_dir.rglob("*")):
        if not item.is_file():
            continue
        rel = item.relative_to(src_dir)
        if any("smoke" in part for part in rel.parts):
            continue
        _atomic_copy_file(item, dst_dir / rel)
        copied += 1
    return copied


def sync_v51_artifacts_to_drive(
    dest_root: Path,
    nf_storage: Path,
    drive_assets: Path,
    *,
    repack_preprocessed: bool = True,
    drive_run_name: str = "neuroflow_v511_ubm_sprint",
) -> dict[str, Any]:
    """Archive expanded `.tar.gz` suites + `v5.1.1` reports/checkpoints/ONNX/audio back to Drive."""
    if not drive_assets.exists():
        return {"synced": False, "reason": "drive_assets_not_mounted"}

    proc_dir = nf_storage / "data" / "processed"
    tar_tmp = dest_root / "_v51_tar_staging"
    tar_tmp.mkdir(parents=True, exist_ok=True)
    archived_tars: list[str] = []
    drive_run_root = drive_assets / "reproduction_runs" / drive_run_name

    if repack_preprocessed:
        for suite_dir_name, rel_parent, _ in PREPROCESSED_TAR_SPECS:
            src_suite = proc_dir / suite_dir_name
            if not src_suite.exists() or not any(src_suite.iterdir()):
                continue
            dst_tar = drive_assets / rel_parent / f"{suite_dir_name}.tar.gz"
            should_pack = not dst_tar.exists()
            if suite_dir_name in (
                "ubm_angrick_50words",
                "ubm_angrick_ngsls",
                "ubm_angrick_syllables",
                "ubm_bouchard2013",
                "ubm_dutch10_v5",
            ):
                dst_tar = drive_run_root / "caches" / f"{suite_dir_name}_v511.tar.gz"
                should_pack = not dst_tar.exists()
            if should_pack:
                local_tar = tar_tmp / dst_tar.name
                print(f"[DRIVE SYNC] Packing {suite_dir_name} -> {dst_tar} ...", flush=True)
                with tarfile.open(local_tar, "w:gz") as tf:
                    tf.add(src_suite, arcname=suite_dir_name)
                dst_tar.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(local_tar, dst_tar)
                local_tar.unlink(missing_ok=True)
                archived_tars.append(dst_tar.name)

        teacher_dir = proc_dir / "ubm_teacher_caches"
        if teacher_dir.exists() and any(teacher_dir.iterdir()):
            local_t_tar = tar_tmp / "ubm_teacher_caches.tar.gz"
            dst_t_tar = drive_run_root / "caches" / "ubm_teacher_caches.tar.gz"
            print(f"[DRIVE SYNC] Packing ubm_teacher_caches -> {dst_t_tar} ...", flush=True)
            with tarfile.open(local_t_tar, "w:gz") as tf:
                tf.add(teacher_dir, arcname="ubm_teacher_caches")
            dst_t_tar.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(local_t_tar, dst_t_tar)
            local_t_tar.unlink(missing_ok=True)
            archived_tars.append(dst_t_tar.name)

    copied_counts: dict[str, int] = {}
    for label, src_sub, dst_sub in (
        ("outputs_v51", nf_storage / "outputs" / "v51_ubm_sprint", drive_run_root / "outputs"),
        (
            "checkpoints_v51",
            nf_storage / "models" / "checkpoints" / "v51_ubm_sprint",
            drive_run_root / "checkpoints",
        ),
        (
            "onnx_v51",
            nf_storage / "models" / "onnx_v51_ubm_sprint",
            drive_run_root / "onnx",
        ),
        (
            "onnx_web_v51",
            nf_storage / "outputs" / "v51_ubm_sprint" / "onnx_web",
            drive_run_root / "onnx_web",
        ),
    ):
        copied_counts[label] = _copy_tree_excluding_smoke(src_sub, dst_sub)

    bundle = assemble_v51_results_bundle(dest_root, nf_storage)
    bundle_tar = drive_run_root / "v51_colab_results_bundle.tar.gz"
    bundle_tar.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(bundle_tar, "w:gz") as tf:
        tf.add(bundle, arcname=bundle.name)

    shutil.rmtree(tar_tmp, ignore_errors=True)
    return {
        "synced": True,
        "drive_run_root": str(drive_run_root),
        "archived_tars": archived_tars,
        "copied_file_counts": copied_counts,
        "bundle_tar": str(bundle_tar),
    }


def assemble_v51_results_bundle(dest_root: Path, nf_storage: Path) -> Path:
    """Assemble compact `v51_colab_results_bundle/` (JSON audit trail + Q8 ONNX + `.wav` demos)."""
    bundle = dest_root / "v51_colab_results_bundle"
    if bundle.exists():
        shutil.rmtree(bundle)
    (bundle / "reports").mkdir(parents=True, exist_ok=True)
    (bundle / "audio_samples").mkdir(parents=True, exist_ok=True)

    out_v51 = nf_storage / "outputs" / "v51_ubm_sprint"
    if out_v51.exists():
        for jp in sorted(out_v51.rglob("*.json")):
            if "smoke" in jp.parts:
                continue
            rel = jp.relative_to(out_v51)
            dst_j = bundle / "reports" / rel
            dst_j.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(jp, dst_j)

        wavs = [w for w in sorted(out_v51.rglob("*.wav")) if "smoke" not in w.parts][:48]
        for wp in wavs:
            rel_w = wp.relative_to(out_v51)
            dst_w = bundle / "audio_samples" / rel_w
            dst_w.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(wp, dst_w)

    return bundle


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Google Colab L4 GPU orchestrator for NeuroFlow-Voice v5.1 x Universal Brain."
    )
    parser.add_argument(
        "--stage",
        choices=("all", "m1", "m2_multicohort", "m2_spatial", "m3_q8"),
        default="all",
        help="v5.1 ablation stage to run after NVMe bootstrap.",
    )
    parser.add_argument("--drive-assets", type=Path, default=DEFAULT_DRIVE_ASSETS)
    parser.add_argument("--dest-root", type=Path, default=DEFAULT_DEST_ROOT)
    parser.add_argument("--repo-root", type=Path, default=None)
    parser.add_argument(
        "--bootstrap-only",
        action="store_true",
        help="Stage all Drive assets onto NVMe + warm `.venv_ubm`, then exit cleanly.",
    )
    parser.add_argument(
        "--sync-only",
        action="store_true",
        help="Archive current NVMe v5.1 outputs/checkpoints/suites back to Google Drive.",
    )
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Run fast smoke verification subset.",
    )
    parser.add_argument(
        "--allow-cpu",
        action="store_true",
        help="Permit running without a CUDA GPU (for local CI/smoke checks).",
    )
    parser.add_argument(
        "--skip-ubm-precache",
        action="store_true",
        help="Skip pre-downloading Universal Brain HF encoder weights during bootstrap.",
    )
    parser.add_argument(
        "--seeds",
        type=int,
        nargs="+",
        default=None,
        help="Optional explicit seeds forwarded to run_v51_sprint.py (e.g. 42 2026 7 1337 99).",
    )
    parser.add_argument(
        "--drive-run-name",
        type=str,
        default="neuroflow_v511_ubm_sprint",
        help="Target folder name under `BCI_Research_Assets/reproduction_runs/`.",
    )
    parser.add_argument(
        "--no-resume",
        action="store_true",
        help="Forward --no-resume to run_v51_sprint.py.",
    )
    args = parser.parse_args()

    t0 = time.perf_counter()
    dest_root = args.dest_root.expanduser().resolve()
    drive_assets = args.drive_assets.expanduser().resolve()
    nf_storage = dest_root / "neuroflow_storage"
    nf_storage.mkdir(parents=True, exist_ok=True)

    if args.sync_only:
        _ensure_drive_mounted(drive_assets, allow_missing_drive=False)
        res = sync_v51_artifacts_to_drive(
            dest_root, nf_storage, drive_assets, drive_run_name=args.drive_run_name
        )
        print(f"[SYNC COMPLETE] {json.dumps(res, indent=2)}", flush=True)
        return

    require_gpu = not (args.allow_cpu or args.smoke)
    gpu_hw = _probe_gpu_hardware(require_gpu=require_gpu)
    gpu_hw["nvme_free_gb_before"] = _disk_free_gb(dest_root)
    print(f"[COLAB HARDWARE] {json.dumps(gpu_hw)}", flush=True)

    drive_mounted = _ensure_drive_mounted(
        drive_assets,
        allow_missing_drive=bool(args.smoke or args.allow_cpu),
    )

    repo_root, nf_dir = _resolve_or_clone_repo_root(
        dest_root=dest_root,
        drive_assets=drive_assets if drive_mounted else None,
        explicit_repo_root=args.repo_root,
    )

    # Override Colab IPython's `module://matplotlib_inline.backend_inline` so isolated
    # subprocesses (such as `/content/.venv_ubm`) never fail on `import matplotlib`.
    os.environ["MPLBACKEND"] = "Agg"
    extra_env: dict[str, str] = {
        "NEUROFLOW_STORAGE_ROOT": str(nf_storage),
        "HF_HOME": str(nf_storage / "models" / "hf_cache"),
        "TORCH_HOME": str(nf_storage / "models" / "torchaudio_hub"),
        "TOKENIZERS_PARALLELISM": "false",
        "PYTHONUNBUFFERED": "1",
        "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
        "MPLBACKEND": "Agg",
    }
    _ensure_liblsl_and_ffmpeg(extra_env)

    run_env = os.environ.copy()
    run_env.update(extra_env)

    nf_py = _ensure_neuroflow_colab_python(nf_dir)
    precache_sizes: tuple[str, ...] = (
        () if (args.skip_ubm_precache or args.smoke) else ("tiny", "small", "base")
    )
    ubm_py, ubm_meta = _ensure_isolated_ubm_venv(
        dest_root,
        run_env,
        precache_sizes=precache_sizes,
    )

    extracted_suites: dict[str, Any] = {}
    if drive_mounted:
        extracted_suites = _extract_drive_preprocessed_suites(drive_assets, nf_storage)

    staged_v1_reports = _stage_frozen_v5_and_v1_clinical_reports(
        nf_dir=nf_dir,
        nf_py=nf_py,
        nf_storage=nf_storage,
        drive_assets=drive_assets if drive_mounted else None,
        run_env=run_env,
    )

    readiness = {
        "repo_root": str(repo_root),
        "gpu": gpu_hw,
        "nvme_free_gb_after_staging": _disk_free_gb(dest_root),
        "neuroflow_python": str(nf_py),
        "ubm_python": str(ubm_py),
        "ubm_venv_status": ubm_meta,
        "extracted_suites": extracted_suites,
        "staged_v1_reports": staged_v1_reports,
        "bootstrap_elapsed_sec": round(time.perf_counter() - t0, 2),
    }
    status_json = dest_root / "colab_v51_bootstrap_status.json"
    status_json.write_text(json.dumps(readiness, indent=2) + "\n", encoding="utf-8")
    print(f"[BOOTSTRAP READY] {json.dumps(readiness, indent=2)}", flush=True)

    if args.bootstrap_only:
        return

    sprint_cli = nf_dir / "scripts" / "run_v51_sprint.py"
    if not sprint_cli.exists():
        raise FileNotFoundError(
            f"Missing {sprint_cli}. Inject verified v5.1 local modules onto Colab before running."
        )

    stages_to_run = (
        ("m1", "m2_multicohort", "m2_spatial", "m3_q8")
        if args.stage == "all"
        else (args.stage,)
    )
    for st_name in stages_to_run:
        cmd = [
            str(nf_py),
            "-u",
            str(sprint_cli),
            "--stage",
            st_name,
            "--ubm-python",
            str(ubm_py),
        ]
        if args.seeds:
            cmd.extend(["--seeds", *(str(int(s)) for s in args.seeds)])
        if args.smoke:
            cmd.append("--smoke")
        if args.no_resume:
            cmd.append("--no-resume")

        print(f"[RUN V5.1.1 SPRINT | {st_name}] {' '.join(cmd)}", flush=True)
        subprocess.run(cmd, cwd=str(nf_dir), env=run_env, check=True)

        if drive_mounted and not args.smoke:
            sync_summary = sync_v51_artifacts_to_drive(
                dest_root,
                nf_storage,
                drive_assets,
                repack_preprocessed=(st_name == stages_to_run[-1] and args.stage == "all"),
                drive_run_name=args.drive_run_name,
            )
            print(
                f"[DRIVE ARCHIVED | {st_name}] {json.dumps(sync_summary, indent=2)}",
                flush=True,
            )

    total_min = (time.perf_counter() - t0) / 60.0
    print(
        f"[COMPLETED] Colab v5.1 stage '{args.stage}' finished in {total_min:.2f} min.",
        flush=True,
    )


if __name__ == "__main__":
    main()
