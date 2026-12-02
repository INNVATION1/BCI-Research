#!/usr/bin/env python3
"""Open-source Google Colab GPU full reproduction orchestrator for BCI-Research.

Bootstraps Linux GPU dependencies (`liblsl`, native Rust `chimera-cli`, and lightweight packages
layered atop Colab's preinstalled CUDA PyTorch), stages Google Drive datasets onto fast local NVMe
via `stage_colab_drive_assets.py`, executes **Project_NeuroVocal_Stream** (M0–M4 6-session
matrix + full 45-session T15 scaling + Dutch sEEG + KaraOne scalp EEG) and
**Project_NeuroFlow_Voice** (Phase 1 `LibriTTS-R` 40-speaker `1-Step MeanFlow` -> Phase 2 45-session
longitudinal SSL -> Route 1 v3 prosody/LM/LoRA -> Phase 3 11-subject 3D Perceiver -> v1 baseline
+ interactive HTML showcase) concurrently when GPU VRAM allows, and incrementally archives all
preprocessed caches into their corresponding Drive dataset `preprocessed/` folders.
"""

from __future__ import annotations

import argparse
import ctypes.util
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from stage_colab_drive_assets import (
    DEFAULT_DEST_ROOT,
    DEFAULT_DRIVE_ROOT,
    stage_and_activate_colab_env,
    sync_preprocessed_and_runs_to_drive,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
NV_DIR = REPO_ROOT / "Project_NeuroVocal_Stream"
NF_DIR = REPO_ROOT / "Project_NeuroFlow_Voice"

LIBLSL_DEB_URLS: tuple[str, ...] = (
    "https://github.com/sccn/liblsl/releases/download/v1.16.2/liblsl-1.16.2-jammy_amd64.deb",
    "https://github.com/sccn/liblsl/releases/download/v1.16.2/liblsl-1.16.2-focal_amd64.deb",
)


@dataclass(frozen=True)
class StepSpec:
    """One reproducible subprocess stage in either subrepository."""

    name: str
    cwd: Path
    script_rel: str
    args: tuple[str, ...]
    env_overrides: dict[str, str]
    sync_datasets: tuple[str, ...] = ()


def _gpu_info() -> dict[str, Any]:
    ram_gb = 0.0
    try:
        ram_bytes = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
        ram_gb = round(float(ram_bytes) / (1024.0**3), 2)
    except (AttributeError, OSError, ValueError):
        ram_gb = 0.0
    info: dict[str, Any] = {
        "cuda_available": False,
        "device_count": 0,
        "name": "cpu",
        "vram_gb": 0.0,
        "ram_gb": ram_gb,
        "torch_version": "unknown",
        "cpu_count": os.cpu_count() or 1,
    }
    try:
        import torch

        info["torch_version"] = str(torch.__version__)
        info["cuda_available"] = bool(torch.cuda.is_available())
        if torch.cuda.is_available():
            props = torch.cuda.get_device_properties(0)
            info["device_count"] = int(torch.cuda.device_count())
            info["name"] = str(props.name)
            info["vram_gb"] = round(float(props.total_memory) / (1024.0**3), 2)
    except (ImportError, OSError, RuntimeError) as exc:
        info["error"] = str(exc)
    return info


def _run_checked(
    cmd: list[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    log_file: Path | None = None,
) -> float:
    t0 = time.perf_counter()
    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        with log_file.open("a", encoding="utf-8") as lf:
            lf.write(f"\n$ {' '.join(cmd)}\n")
            lf.flush()
            proc = subprocess.run(
                cmd,
                cwd=str(cwd) if cwd else None,
                env=env,
                stdout=lf,
                stderr=subprocess.STDOUT,
                text=True,
                check=False,
            )
    else:
        proc = subprocess.run(cmd, cwd=str(cwd) if cwd else None, env=env, text=True, check=False)
    elapsed = round(time.perf_counter() - t0, 2)
    if proc.returncode != 0:
        raise RuntimeError(
            f"Command exited with {proc.returncode} after {elapsed:.1f}s: {' '.join(cmd)}"
        )
    return elapsed


def _can_dlopen_lsl(lib_path: str) -> bool:
    try:
        ctypes.CDLL(lib_path)
        return True
    except OSError:
        return False


def _find_liblsl_path() -> str | None:
    candidates: list[str] = []
    found = ctypes.util.find_library("lsl")
    if found:
        candidates.append(found)
    candidates.extend(
        [
            "/usr/lib/x86_64-linux-gnu/liblsl.so",
            "/usr/lib/x86_64-linux-gnu/liblsl.so.2",
            "/usr/lib/liblsl.so",
            "/usr/local/lib/liblsl.so",
        ]
    )
    for candidate in candidates:
        p_ok = (
            Path(candidate).exists()
            or candidate.endswith(".so")
            or ".so." in candidate
        )
        if p_ok and _can_dlopen_lsl(candidate):
            return candidate
    return None


def _ensure_liblsl(extra_env: dict[str, str]) -> str | None:
    """Ensure `liblsl` and its runtime deps (`libpugixml`) are installed and loadable."""
    existing = _find_liblsl_path()
    if existing is None and platform.system() == "Linux":
        print("[BOOTSTRAP] Installing system liblsl shared library...", flush=True)
        subprocess.run(
            ["bash", "-lc", "apt-get update -qq && apt-get install -y -qq libpugixml1v5"],
            check=False,
            capture_output=True,
            text=True,
        )
        existing = _find_liblsl_path()
    if existing is None and platform.system() == "Linux":
        apt_proc = subprocess.run(
            ["bash", "-lc", "apt-get install -y -qq liblsl-dev"],
            check=False,
            capture_output=True,
            text=True,
        )
        if apt_proc.returncode != 0:
            for deb_url in LIBLSL_DEB_URLS:
                deb_path = Path("/tmp/liblsl_amd64.deb")
                try:
                    urllib.request.urlretrieve(deb_url, deb_path)
                    dpkg_proc = subprocess.run(
                        [
                            "bash",
                            "-lc",
                            f"dpkg -i {deb_path} || apt-get install -y -f -qq",
                        ],
                        check=False,
                        capture_output=True,
                        text=True,
                    )
                    if dpkg_proc.returncode == 0 and _find_liblsl_path() is not None:
                        break
                except (OSError, subprocess.SubprocessError) as exc:
                    print(f"[WARN] liblsl install attempt failed ({deb_url}): {exc}", flush=True)
        existing = _find_liblsl_path()
    if existing:
        extra_env["PYLSL_LIB"] = existing
        os.environ["PYLSL_LIB"] = existing
    return existing


def _create_venv_layered(subproject_dir: Path, extra_pip_pkgs: tuple[str, ...]) -> Path:
    """Create `--system-site-packages` venv (or layer on `sys.executable` if no `ensurepip`)."""
    venv_dir = subproject_dir / ".venv"
    if importlib.util.find_spec("ensurepip") is not None:
        py_bin = venv_dir / "bin" / "python"
        if not py_bin.exists():
            print(f"[BOOTSTRAP] Creating layered venv in {venv_dir} ...", flush=True)
            subprocess.run(
                [sys.executable, "-m", "venv", "--system-site-packages", str(venv_dir)],
                check=True,
            )
    else:
        if venv_dir.exists():
            shutil.rmtree(venv_dir, ignore_errors=True)
        py_bin = Path(sys.executable)
        print(
            f"[BOOTSTRAP] `ensurepip` unavailable; layering onto {py_bin} for "
            f"{subproject_dir.name} ...",
            flush=True,
        )

    # Check which dependencies are missing inside the active Python environment
    probe_code = (
        "import importlib.util, json; "
        "mods = {'vocos':'vocos','piper':'piper-tts','onnx':'onnx',"
        "'onnxscript':'onnxscript','onnxruntime':'onnxruntime',"
        "'cmudict':'cmudict','wordfreq':'wordfreq','pylsl':'pylsl',"
        "'h5py':'h5py','websockets':'websockets','safetensors':'safetensors',"
        "'pytest':'pytest','ruff':'ruff','mypy':'mypy'}; "
        "missing = [pkg for mod, pkg in mods.items() if importlib.util.find_spec(mod) is None]; "
        "print(json.dumps(missing))"
    )
    out = subprocess.check_output([str(py_bin), "-c", probe_code], text=True)
    missing_mods = set(json.loads(out))
    to_install = [pkg for pkg in extra_pip_pkgs if pkg in missing_mods]

    # Install only missing light deps without touching Colab's preinstalled CUDA PyTorch
    if to_install:
        print(f"[BOOTSTRAP] Installing {to_install} via {py_bin} ...", flush=True)
        subprocess.run(
            [str(py_bin), "-m", "pip", "install", "-q", "--no-input", *to_install],
            check=True,
        )

    # Install local package in editable `--no-deps` mode so CUDA torch stays untouched
    pkg_mod = "neurovocal" if subproject_dir.name == "Project_NeuroVocal_Stream" else "neuroflow"
    pkg_check = subprocess.run(
        [
            str(py_bin),
            "-c",
            (
                f"import {pkg_mod}; from pathlib import Path; "
                f"p = Path({pkg_mod}.__file__).resolve(); "
                f"assert p.is_relative_to(Path({str(subproject_dir)!r}))"
            ),
        ],
        check=False,
        capture_output=True,
    )
    if pkg_check.returncode != 0:
        subprocess.run(
            [str(py_bin), "-m", "pip", "install", "-q", "--no-deps", "-e", str(subproject_dir)],
            check=True,
        )
    return py_bin


def _ensure_chimera_cli(drive_root: Path) -> Path:
    """Ensure bridged native `chimera` release CLI exists (using Drive cache or Rust build)."""
    vendor_dir = NV_DIR / "vendor" / "chimera-vocal-synth"
    chimera_bin = vendor_dir / "target" / "release" / "chimera"
    cached_drive_bin = (
        drive_root
        / "pretrained_models"
        / "vendor"
        / f"chimera-{platform.system().lower()}-{platform.machine().lower()}"
    )
    if chimera_bin.exists():
        return chimera_bin

    if not (vendor_dir / "Cargo.toml").exists():
        raise FileNotFoundError(
            f"Missing {vendor_dir / 'Cargo.toml'}. Run stage_colab_drive_assets first."
        )

    if cached_drive_bin.exists() and cached_drive_bin.stat().st_size > 500_000:
        chimera_bin.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(cached_drive_bin, chimera_bin)
        chimera_bin.chmod(0o755)
        print(f"[BOOTSTRAP] Restored prebuilt CHIMERA CLI -> {chimera_bin}", flush=True)
        return chimera_bin

    print("[BOOTSTRAP] Applying CHIMERA dual-API bridge & building native CLI...", flush=True)
    bridge_script = NV_DIR / "scripts" / "apply_chimera_bridge.py"
    subprocess.run([sys.executable, str(bridge_script)], check=True)

    cargo_bin = Path.home() / ".cargo" / "bin" / "cargo"
    env_cargo = os.environ.copy()
    env_cargo["PATH"] = f"{cargo_bin.parent}:{env_cargo.get('PATH', '')}"
    if not cargo_bin.exists() and shutil.which("cargo") is None:
        print("[BOOTSTRAP] Installing minimal Rust toolchain via rustup...", flush=True)
        subprocess.run(
            [
                "bash",
                "-lc",
                (
                    "curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | "
                    "sh -s -- -y --profile minimal"
                ),
            ],
            check=True,
            env=env_cargo,
        )

    subprocess.run(
        [
            "cargo",
            "build",
            "--manifest-path",
            str(vendor_dir / "Cargo.toml"),
            "-p",
            "chimera-cli",
            "--release",
        ],
        check=True,
        env=env_cargo,
    )
    if not chimera_bin.exists():
        raise RuntimeError(f"CHIMERA build finished but {chimera_bin} is missing.")

    if drive_root.exists():
        cached_drive_bin.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(chimera_bin, cached_drive_bin)
    return chimera_bin


class StatusTracker:
    """Thread-safe JSON progress & artifact telemetry writer."""

    def __init__(self, status_path: Path, gpu_info: dict[str, Any]) -> None:
        self._path = status_path
        self._lock = threading.Lock()
        self._state: dict[str, Any] = {
            "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "updated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "overall_status": "initializing",
            "gpu": gpu_info,
            "tracks": {},
            "last_drive_sync": None,
        }
        self._flush()

    def _flush(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._state, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self._path)

    def update_track(self, track_name: str, payload: dict[str, Any]) -> None:
        with self._lock:
            self._state["tracks"][track_name] = payload
            self._state["updated_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            self._flush()

    def update_sync(self, sync_summary: dict[str, object]) -> None:
        with self._lock:
            self._state["last_drive_sync"] = sync_summary
            self._state["updated_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            self._flush()

    def finalize(self, status: str, error: str | None = None) -> None:
        with self._lock:
            self._state["overall_status"] = status
            if error is not None:
                self._state["error"] = error
            self._state["finished_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            self._state["updated_utc"] = self._state["finished_utc"]
            self._flush()


def _build_neurovocal_steps(
    nv_py: Path,
    *,
    nv_6sess_root: Path,
    nv_45sess_root: Path,
    smoke: bool,
    skip_45sess: bool,
    batch_size_45sess: int = 64,
) -> list[StepSpec]:
    env_6 = {"NEUROVOCAL_STORAGE_ROOT": str(nv_6sess_root)}
    steps: list[StepSpec] = [
        StepSpec(
            name="nv_m0_headless",
            cwd=NV_DIR,
            script_rel="scripts/m0_verify_and_demo.py",
            args=("--mode", "headless-verify"),
            env_overrides=env_6,
        ),
        StepSpec(
            name="nv_stream_a_6sess",
            cwd=NV_DIR,
            script_rel="scripts/train_stream_a_ctc.py",
            args=(
                "--steps",
                "160" if smoke else "1800",
                "--batch-size",
                "16" if smoke else "32",
                "--val-every",
                "80" if smoke else "200",
                "--device",
                "auto",
            ),
            env_overrides=env_6,
        ),
        StepSpec(
            name="nv_m1_real_b2v",
            cwd=NV_DIR,
            script_rel="scripts/m1_verify_real_brain_to_voice.py",
            args=("--num-trials", "2" if smoke else "5"),
            env_overrides=env_6,
        ),
        StepSpec(
            name="nv_m1_5_p2g",
            cwd=NV_DIR,
            script_rel="scripts/m1_5_verify_streaming_p2g.py",
            args=("--num-ab-trials", "2" if smoke else "8"),
            env_overrides=env_6,
            sync_datasets=("b2t25_all45",),
        ),
        StepSpec(
            name="nv_stream_b_dutch",
            cwd=NV_DIR,
            script_rel="scripts/train_stream_b_articulatory.py",
            args=(
                "--subjects",
                "sub-03" if smoke else "sub-01",
                *([] if smoke else ["sub-02", "sub-03"]),
                "--steps",
                "120" if smoke else "900",
            ),
            env_overrides=env_6,
            sync_datasets=("dutch_ibids_all10",),
        ),
        StepSpec(
            name="nv_m2_compare",
            cwd=NV_DIR,
            script_rel="scripts/m2_verify_stream_b_and_compare.py",
            args=(
                "--subjects",
                "sub-03" if smoke else "sub-01",
                *([] if smoke else ["sub-02", "sub-03"]),
            ),
            env_overrides=env_6,
        ),
        StepSpec(
            name="nv_m2_5_rescue",
            cwd=NV_DIR,
            script_rel="scripts/m2_5_rescue_train_and_verify.py",
            args=(
                "--dutch-subjects",
                "sub-03",
                *([] if smoke else ["sub-01"]),
                "--vsmc-steps",
                "120" if smoke else "1600",
                "--dutch-steps",
                "120" if smoke else "1100",
                "--fast-lsl",
            ),
            env_overrides=env_6,
            sync_datasets=("dutch_ibids_all10", "b2t25_all45"),
        ),
        StepSpec(
            name="nv_m3_scalp_eeg",
            cwd=NV_DIR,
            script_rel="scripts/m3_scalp_eeg_ablation_and_verify.py",
            args=(
                "--subjects",
                "MM15",
                "MM16",
                "--steps",
                "120" if smoke else "850",
                "--fast-lsl",
            ),
            env_overrides=env_6,
            sync_datasets=("karaone",),
        ),
        StepSpec(
            name="nv_m4_full_matrix",
            cwd=NV_DIR,
            script_rel="scripts/m4_verify_hybrid_and_full_matrix.py",
            args=("--fast-lsl",),
            env_overrides=env_6,
            sync_datasets=("b2t25_all45",),
        ),
    ]
    if not skip_45sess:
        env_45 = {"NEUROVOCAL_STORAGE_ROOT": str(nv_45sess_root)}
        steps.extend(
            [
                StepSpec(
                    name="nv_stream_a_45sess",
                    cwd=NV_DIR,
                    script_rel="scripts/train_stream_a_ctc.py",
                    args=(
                        "--steps",
                        "200" if smoke else "4500",
                        "--batch-size",
                        str(32 if smoke else batch_size_45sess),
                        "--val-every",
                        "100" if smoke else "500",
                        "--device",
                        "auto",
                    ),
                    env_overrides=env_45,
                ),
                StepSpec(
                    name="nv_m1_verify_45sess",
                    cwd=NV_DIR,
                    script_rel="scripts/m1_verify_real_brain_to_voice.py",
                    args=("--num-trials", "2" if smoke else "5"),
                    env_overrides=env_45,
                ),
                StepSpec(
                    name="nv_m1_5_p2g_45sess",
                    cwd=NV_DIR,
                    script_rel="scripts/m1_5_verify_streaming_p2g.py",
                    args=("--num-ab-trials", "2" if smoke else "8"),
                    env_overrides=env_45,
                    sync_datasets=("b2t25_all45",),
                ),
            ]
        )
    _ = nv_py
    return steps


def _build_neuroflow_steps(
    *,
    nf_root: Path,
    smoke: bool,
    skip_v1: bool,
) -> list[StepSpec]:
    env_nf = {"NEUROFLOW_STORAGE_ROOT": str(nf_root)}
    steps: list[StepSpec] = [
        StepSpec(
            name="nf_phase1_audio_prior",
            cwd=NF_DIR,
            script_rel="scripts/run_phase1_audio_prior.py",
            args=(
                (
                    "--l1-steps-a",
                    "120",
                    "--cfm-steps-a",
                    "180",
                    "--mf-steps-a",
                    "120",
                    "--l1-steps-b",
                    "120",
                    "--cfm-steps-b",
                    "180",
                    "--mf-steps-b",
                    "120",
                    "--eval-utts",
                    "8",
                )
                if smoke
                else ()
            ),
            env_overrides=env_nf,
            sync_datasets=("libritts_r",),
        ),
        StepSpec(
            name="nf_phase2_longitudinal",
            cwd=NF_DIR,
            script_rel="scripts/run_phase2_longitudinal_and_bridge.py",
            args=(
                (
                    "--ssl-steps",
                    "120",
                    "--sup-steps",
                    "240",
                    "--eval-trials",
                    "8",
                    "--skip-no-ssl-ablation",
                )
                if smoke
                else ()
            ),
            env_overrides=env_nf,
            sync_datasets=("b2t25_all45",),
        ),
        StepSpec(
            name="nf_route1_high_intelligibility",
            cwd=NF_DIR,
            script_rel="scripts/run_route1_high_intelligibility.py",
            args=(
                ("--prosody-steps", "150", "--lm-steps", "150", "--eval-trials", "8")
                if smoke
                else ()
            ),
            env_overrides=env_nf,
            sync_datasets=("b2t25_all45",),
        ),
        StepSpec(
            name="nf_phase3_cross_subject",
            cwd=NF_DIR,
            script_rel="scripts/run_phase3_cross_subject.py",
            args=("--ssl-steps", "100", "--sup-steps", "200") if smoke else (),
            env_overrides=env_nf,
            sync_datasets=("dutch_ibids_all10",),
        ),
    ]
    if not skip_v1:
        steps.append(
            StepSpec(
                name="nf_v1_baseline",
                cwd=NF_DIR,
                script_rel="scripts/run_neuroflow_experiments.py",
                args=(
                    (
                        "--fe-steps",
                        "120",
                        "--flow-steps",
                        "120",
                        "--mf-steps",
                        "100",
                        "--eval-count",
                        "8",
                    )
                    if smoke
                    else ("--max-sessions", "6")
                ),
                env_overrides=env_nf,
                sync_datasets=("dutch_ibids_all10", "b2t25_all45"),
            )
        )
    steps.append(
        StepSpec(
            name="nf_showcase_html",
            cwd=NF_DIR,
            script_rel="scripts/build_interactive_showcase_html.py",
            args=(),
            env_overrides=env_nf,
        )
    )
    return steps


def _run_track(
    *,
    track_name: str,
    py_bin: Path,
    steps: list[StepSpec],
    base_env: dict[str, str],
    log_path: Path,
    drive_root: Path,
    dest_root: Path,
    tracker: StatusTracker,
    sync_lock: threading.Lock,
) -> None:
    completed_steps: list[dict[str, Any]] = []
    for idx, step in enumerate(steps, start=1):
        tracker.update_track(
            track_name,
            {
                "status": "running",
                "current_step": step.name,
                "step_index": idx,
                "total_steps": len(steps),
                "completed_steps": completed_steps,
            },
        )
        step_env = dict(base_env)
        step_env.update(step.env_overrides)
        cmd = [str(py_bin), step.script_rel, *step.args]
        print(f"[{track_name}] ({idx}/{len(steps)}) START {step.name}: {' '.join(cmd)}", flush=True)
        elapsed_s = _run_checked(cmd, cwd=step.cwd, env=step_env, log_file=log_path)
        completed_steps.append({"name": step.name, "elapsed_s": elapsed_s})
        print(
            f"[{track_name}] ({idx}/{len(steps)}) DONE {step.name} in {elapsed_s:.1f}s",
            flush=True,
        )

        if step.sync_datasets and drive_root.exists():
            with sync_lock:
                sync_res = sync_preprocessed_and_runs_to_drive(
                    drive_root=drive_root,
                    dest_root=dest_root,
                    nv_mode="m1_6sess",
                    datasets=step.sync_datasets,
                    sync_runs=True,
                )
                tracker.update_sync(sync_res)

    tracker.update_track(
        track_name,
        {
            "status": "completed",
            "current_step": None,
            "step_index": len(steps),
            "total_steps": len(steps),
            "completed_steps": completed_steps,
        },
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Run end-to-end GPU reproduction & Drive preprocessed archival for BCI-Research."
        )
    )
    parser.add_argument("--drive-root", type=Path, default=DEFAULT_DRIVE_ROOT)
    parser.add_argument("--dest-root", type=Path, default=DEFAULT_DEST_ROOT)
    parser.add_argument("--project", choices=("all", "neurovocal", "neuroflow"), default="all")
    parser.add_argument("--parallel", choices=("auto", "1", "2"), default="auto")
    parser.add_argument("--only-bootstrap", action="store_true")
    parser.add_argument("--require-cuda", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--skip-45sess", action="store_true")
    parser.add_argument("--skip-v1", action="store_true")
    parser.add_argument(
        "--skip-steps",
        type=str,
        default="",
        help="Comma-separated step names to skip when resuming a prior run.",
    )
    args = parser.parse_args()

    gpu = _gpu_info()
    print(f"[ENV] Host GPU telemetry: {json.dumps(gpu)}", flush=True)
    if args.require_cuda and not gpu.get("cuda_available", False):
        raise SystemExit("CUDA GPU is required (`--require-cuda`), but no GPU device is available.")

    dest_root = args.dest_root.resolve()
    drive_root = args.drive_root.resolve()
    logs_dir = dest_root / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    tracker = StatusTracker(dest_root / "bci_repro_status.json", gpu)

    base_env = os.environ.copy()
    base_env["PYTHONUNBUFFERED"] = "1"
    base_env["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"
    base_env.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    _ensure_liblsl(base_env)

    # 1. Stage NeuroFlow + NeuroVocal (M1 6-session matrix) + NeuroVocal 45-session NVMe roots
    nv_6sess_root = dest_root / "neurovocal_storage"
    nv_45sess_root = dest_root / "neurovocal_storage_45sess"
    nf_root = dest_root / "neuroflow_storage"

    env_main = stage_and_activate_colab_env(
        drive_root=drive_root,
        dest_root=dest_root,
        project=args.project,
        neurovocal_b2t_mode="m1_6sess",
        nv_dest_override=nv_6sess_root,
        stage_chimera_vendor=NV_DIR / "vendor" / "chimera-vocal-synth",
        restore_preprocessed=True,
        write_env_sh=dest_root / "bci_colab_env.sh",
    )
    base_env.update(env_main)

    if args.project in ("all", "neurovocal") and not args.skip_45sess:
        stage_and_activate_colab_env(
            drive_root=drive_root,
            dest_root=dest_root,
            project="neurovocal",
            neurovocal_b2t_mode="full_45sess",
            nv_dest_override=nv_45sess_root,
            restore_preprocessed=True,
        )

    # 2. Layer light missing packages over Colab CUDA PyTorch & ensure CHIMERA CLI
    run_nv = args.project in ("all", "neurovocal")
    run_nf = args.project in ("all", "neuroflow")

    nv_py = sys.executable
    nf_py = sys.executable
    if run_nv:
        _ensure_chimera_cli(drive_root)
        nv_py = str(
            _create_venv_layered(
                NV_DIR,
                (
                    "onnx",
                    "onnxscript",
                    "onnxruntime",
                    "piper-tts",
                    "h5py",
                    "pylsl",
                    "cmudict",
                    "wordfreq",
                    "websockets",
                    "pytest",
                    "ruff",
                    "mypy",
                ),
            )
        )
    if run_nf:
        nf_py = str(
            _create_venv_layered(
                NF_DIR,
                (
                    "vocos",
                    "piper-tts",
                    "onnx",
                    "onnxruntime",
                    "h5py",
                    "pylsl",
                    "cmudict",
                    "safetensors",
                    "pytest",
                    "ruff",
                    "mypy",
                ),
            )
        )

    if args.only_bootstrap:
        tracker.finalize("bootstrapped")
        print("[BOOTSTRAP COMPLETE] NVMe staging & toolchains are ready.", flush=True)
        return

    sync_lock = threading.Lock()
    if args.parallel == "auto":
        has_parallel_hw = (
            float(gpu.get("vram_gb", 0.0)) >= 20.0 and float(gpu.get("ram_gb", 0.0)) >= 22.0
        )
        workers = 2 if (run_nv and run_nf and has_parallel_hw) else 1
    else:
        workers = int(args.parallel)

    print(
        f"[ORCHESTRATOR] Starting GPU reproduction: project={args.project}, "
        f"parallel_workers={workers}, smoke={args.smoke}",
        flush=True,
    )

    skip_steps = {s.strip() for s in args.skip_steps.split(",") if s.strip()}
    tasks: list[tuple[str, Path, list[StepSpec], Path]] = []
    if run_nf:
        nf_steps = [
            s
            for s in _build_neuroflow_steps(nf_root=nf_root, smoke=args.smoke, skip_v1=args.skip_v1)
            if s.name not in skip_steps
        ]
        if nf_steps:
            tasks.append(("neuroflow", Path(nf_py), nf_steps, logs_dir / "neuroflow.log"))
    if run_nv:
        vram_gb = float(gpu.get("vram_gb", 0.0))
        bs45 = 32 if (gpu.get("cuda_available", False) and vram_gb < 20.0) else 64
        nv_steps = [
            s
            for s in _build_neurovocal_steps(
                Path(nv_py),
                nv_6sess_root=nv_6sess_root,
                nv_45sess_root=nv_45sess_root,
                smoke=args.smoke,
                skip_45sess=args.skip_45sess,
                batch_size_45sess=bs45,
            )
            if s.name not in skip_steps
        ]
        if nv_steps:
            tasks.append(("neurovocal", Path(nv_py), nv_steps, logs_dir / "neurovocal.log"))

    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [
                pool.submit(
                    _run_track,
                    track_name=t_name,
                    py_bin=py_p,
                    steps=step_list,
                    base_env=base_env,
                    log_path=log_p,
                    drive_root=drive_root,
                    dest_root=dest_root,
                    tracker=tracker,
                    sync_lock=sync_lock,
                )
                for t_name, py_p, step_list, log_p in tasks
            ]
            for fut in futs:
                fut.result()

        if drive_root.exists():
            final_sync = sync_preprocessed_and_runs_to_drive(
                drive_root=drive_root,
                dest_root=dest_root,
                nv_mode="m1_6sess",
                sync_runs=True,
            )
            tracker.update_sync(final_sync)
        tracker.finalize("completed")
        print("[ALL DONE] Both subprojects reproduced & synced to Google Drive.", flush=True)
    except Exception as exc:
        tracker.finalize("failed", error=str(exc))
        raise


if __name__ == "__main__":
    main()
