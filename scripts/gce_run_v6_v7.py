#!/usr/bin/env python3
"""End-to-end Google Compute Engine (GCE) GPU orchestrator for `NeuroFlow-Voice v6 + v7`.

Designed for an Ubuntu Deep Learning VM (`g2-standard-12` NVIDIA L4 24GB or A100/T4):
  1. Bootstraps system tools (`rclone`, `ffmpeg`, `liblsl`, optional C `xiph/LPCNet`), a layered
     CUDA PyTorch `.venv`, and an isolated CPU-only `.venv_keras_eval` (`tf-keras` +
     `tensorflow-cpu`) for zero-VRAM-contention *Nature 2025* `.h5` baseline evaluation;
  2. Stages cached preprocessed memmap shards (`b2v25_trimodal_10ms_all_mel`,
     `b2t25_longitudinal_40plus5`), `t15_control_experiment.zip`, `t15_day195` `.h5`/`.mat`, and
     `v5` foundation checkpoints from Google Drive (`gdrive:BCI_Research_Assets`) + HF Hub,
     plus the 4-patient (`T12, T15, T16, T17` LIS) Kunz et al. (*Cell* 2025) inner-speech corpus;
  3. Executes `run_v6_expressive_and_selfheal.py` (`V6-M1..M5`) and
     `run_v7_inner_speech_and_privacy.py` (`V7-M1..M4`) sequentially with per-milestone incremental
     `rclone copy` checkpoints/preprocessed/outputs backups to Google Drive;
  4. Pushes the unified `v6 + v7` checkpoint & report bundle to Hugging Face Hub when `HF_TOKEN`
     is configured, and assembles a compact `gce_results_bundle/` for fast `gcloud compute scp`
     retrieval before optional VM self-shutdown (`--poweroff-on-success`).
"""

from __future__ import annotations

import argparse
import ctypes.util
import json
import os
import platform
import shlex
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
NF_DIR = REPO_ROOT / "Project_NeuroFlow_Voice"
DEFAULT_DEST_ROOT = Path.home() / "gce_nvme"
DEFAULT_RCLONE_REMOTE = "gdrive:BCI_Research_Assets"
DEFAULT_HF_UPLOAD_REPO = "TYTYZhu/NeuroFlow-Voice-v6-v7"

LIBLSL_DEB_URLS: tuple[str, ...] = (
    "https://github.com/sccn/liblsl/releases/download/v1.16.2/liblsl-1.16.2-jammy_amd64.deb",
    "https://github.com/sccn/liblsl/releases/download/v1.16.2/liblsl-1.16.2-focal_amd64.deb",
)

NF_EXTRA_PIP_PKGS: tuple[str, ...] = (
    "transformers",
    "vocos",
    "piper-tts",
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


def _sudo_prefix() -> list[str]:
    if platform.system() == "Linux" and hasattr(os, "geteuid") and os.geteuid() != 0:
        return ["sudo", "-n"]
    return []


def _find_cuda_base_python() -> str:
    """Locate the preinstalled CUDA PyTorch Python interpreter on GCE Deep Learning VMs."""
    candidates = [
        sys.executable,
        "/opt/conda/bin/python3",
        "/opt/conda/bin/python",
        "/usr/bin/python3",
    ]
    for cand in candidates:
        if not Path(cand).exists():
            continue
        probe = subprocess.run(
            [
                cand,
                "-c",
                "import torch; raise SystemExit(0 if torch.cuda.is_available() else 2)",
            ],
            capture_output=True,
            check=False,
        )
        if probe.returncode == 0:
            return cand
    for cand in candidates:
        if not Path(cand).exists():
            continue
        probe2 = subprocess.run(
            [cand, "-c", "import torch"],
            capture_output=True,
            check=False,
        )
        if probe2.returncode == 0:
            return cand
    return sys.executable


def _ensure_system_packages_and_liblsl(extra_env: dict[str, str]) -> None:
    """Install `rclone`, `ffmpeg`, `unzip`, build tools, and `liblsl` on Linux GCE VMs."""
    if platform.system() != "Linux":
        return
    sudo = _sudo_prefix()
    needed_bins = [
        b
        for b in ("rclone", "ffmpeg", "unzip", "git", "gcc")
        if shutil.which(b) is None
    ]
    need_venv = (
        subprocess.run(
            [sys.executable, "-c", "import ensurepip"], capture_output=True, check=False
        ).returncode
        != 0
    )
    if needed_bins or need_venv:
        print(
            f"[BOOTSTRAP] Installing missing system tools: {needed_bins} (venv={need_venv})",
            flush=True,
        )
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
                "autoconf",
                "automake",
                "libtool",
                "curl",
                "libpugixml1v5",
            ],
            check=False,
        )
        if shutil.which("rclone") is None:
            subprocess.run(
                [
                    "bash",
                    "-lc",
                    "curl -fsSL https://rclone.org/install.sh | sudo -n bash",
                ],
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
        print("[BOOTSTRAP] Installing liblsl shared library...", flush=True)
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
                subprocess.run(
                    [*sudo, "apt-get", "install", "-y", "-f", "-qq"], check=False
                )
                lsl_path = _probe_lsl()
                if lsl_path is not None:
                    break
            except OSError:
                continue
    if lsl_path is not None:
        extra_env["PYLSL_LIB"] = lsl_path


def _ensure_uv_bin() -> Path:
    """Ensure Astral `uv` is installed for deterministic, isolated Python 3.12 environments."""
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


def _ensure_neuroflow_venv(_base_py: str) -> Path:
    """Create isolated Python 3.12 `.venv` via `uv` with matched CUDA PyTorch + NeuroFlow deps."""
    uv_bin = _ensure_uv_bin()
    venv_dir = NF_DIR / ".venv"
    py_bin = venv_dir / "bin" / "python"

    # Rebuild `.venv` if absent or if not already Python 3.12 with healthy CUDA torch + torchaudio
    healthy = False
    if py_bin.exists():
        chk = subprocess.run(
            [
                str(py_bin),
                "-c",
                (
                    "import sys, torch, torchaudio, transformers, vocos, neuroflow; "
                    "raise SystemExit(0 if (sys.version_info[:2] == (3, 12) "
                    "and torch.cuda.is_available()) else 2)"
                ),
            ],
            capture_output=True,
            check=False,
        )
        healthy = chk.returncode == 0

    if not healthy:
        print(
            f"[BOOTSTRAP] Provisioning isolated Python 3.12 CUDA venv at {venv_dir} ...",
            flush=True,
        )
        subprocess.run(
            [str(uv_bin), "venv", "--python", "3.12", "--clear", str(venv_dir)],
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
                "huggingface_hub",
                "onnxscript",
                "tensorflow-cpu",
                "tf-keras",
            ],
            check=True,
        )
    return py_bin


def _ensure_isolated_keras_venv(_base_py: str, _dest_root: Path) -> Path | None:
    """Return `.venv/bin/python` (uses `tensorflow-cpu` + `CUDA_VISIBLE_DEVICES=''` in child)."""
    py_bin = NF_DIR / ".venv" / "bin" / "python"
    return py_bin if py_bin.exists() else None


def _ensure_optional_lpcnet_demo(dest_root: Path) -> Path | None:
    """Attempt one-time C compilation of `xiph/LPCNet` (`lpcnet_demo`) for `.h5` synthesis."""
    bin_dst = dest_root / "bin" / "lpcnet_demo"
    sentinel = dest_root / "vendor_src" / ".lpcnet_cfg_v2"
    if bin_dst.exists() and sentinel.exists():
        return bin_dst
    if platform.system() != "Linux" or sentinel.exists():
        return None
    sentinel.parent.mkdir(parents=True, exist_ok=True)
    sentinel.write_text("1\n", encoding="utf-8")
    src_dir = dest_root / "vendor_src" / "LPCNet"
    try:
        if not src_dir.exists():
            subprocess.run(
                [
                    "git",
                    "clone",
                    "--depth",
                    "1",
                    "https://github.com/xiph/LPCNet.git",
                    str(src_dir),
                ],
                check=True,
                timeout=120,
            )
        if not (src_dir / "Makefile").exists():
            subprocess.run(["./autogen.sh"], cwd=str(src_dir), check=True, timeout=180)
            subprocess.run(
                ["./configure", "CFLAGS=-O3 -mavx2"],
                cwd=str(src_dir),
                check=True,
                timeout=180,
            )
        subprocess.run(
            ["make", "-j4", "liblpcnet.la"], cwd=str(src_dir), check=True, timeout=180
        )
        subprocess.run(
            [
                "gcc",
                "-DHAVE_CONFIG_H",
                "-O3",
                "-mavx2",
                "-I.",
                "-Iinclude",
                "-Isrc",
                "src/lpcnet_demo.c",
                "src/freq.c",
                "src/kiss_fft.c",
                "src/pitch.c",
                "src/burg.c",
                "src/ceps_codebooks.c",
                "src/lpcnet_tables.c",
                ".libs/liblpcnet.a",
                "-lm",
                "-o",
                "lpcnet_demo",
            ],
            cwd=str(src_dir),
            check=True,
            timeout=60,
        )
        built = src_dir / "lpcnet_demo"
        if built.exists():
            bin_dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(built, bin_dst)
            bin_dst.chmod(0o755)
            print(
                f"[BOOTSTRAP] Built native xiph/LPCNet synthesizer -> {bin_dst}",
                flush=True,
            )
            return bin_dst
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"[WARN] Optional C lpcnet_demo build skipped ({exc}).", flush=True)
    return None


def _rclone_copy(
    src: str, dst: str, *, transfers: int = 2, max_attempts: int = 10
) -> bool:
    """Run resilient `rclone copy` with automatic backoff against shared client_id quota spikes."""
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
                src,
                dst,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0:
            return True
        err_tail = (proc.stderr or "")[-400:]
        if "directory not found" in err_tail.lower():
            return False
        wait_s = min(65, 8 * attempt)
        print(
            f"[RCLONE RETRY] exit={proc.returncode}, sleeping {wait_s}s...", flush=True
        )
        time.sleep(wait_s)
    return False


def _stage_drive_and_hf_inputs(
    py_bin: Path,
    dest_root: Path,
    nf_storage: Path,
    rclone_remote: str,
    smoke: bool,
    run_env: dict[str, str],
) -> Path:
    """Stage Drive preprocessed stores, `t15_control_experiment`, `v5` weights, & `v7` `.mat`s."""
    rem = rclone_remote.rstrip("/")
    proc_dir = nf_storage / "data" / "processed"
    ckpt_dir = nf_storage / "models" / "checkpoints"
    arch_dir = dest_root / "archives"
    b2v_root = dest_root / "t15_brain_to_voice_2025"
    proc_dir.mkdir(parents=True, exist_ok=True)
    ckpt_dir.mkdir(parents=True, exist_ok=True)
    arch_dir.mkdir(parents=True, exist_ok=True)
    b2v_root.mkdir(parents=True, exist_ok=True)

    # 1. Stage pre-built `B2V25` & `B2T25 40+5` zero-pickle memmap caches from Google Drive
    b2v_cache = proc_dir / "b2v25_trimodal_10ms_all_mel"
    has_b2v_cache = (b2v_cache / "meta.json").exists() or (
        b2v_cache / "b2v25_manifest.json"
    ).exists()
    if not has_b2v_cache:
        _rclone_copy(
            f"{rem}/raw_datasets/t15_brain_to_voice_2025/preprocessed/b2v25_trimodal_10ms_all_mel",
            str(b2v_cache),
        )
        has_b2v_cache = (b2v_cache / "meta.json").exists() or (
            b2v_cache / "b2v25_manifest.json"
        ).exists()

    b2t_cache = proc_dir / "b2t25_longitudinal_40plus5"
    if not (b2t_cache / "meta.json").exists():
        _rclone_copy(
            f"{rem}/raw_datasets/b2t25_all45/preprocessed/b2t25_longitudinal_40plus5",
            str(b2t_cache),
        )

    # 2. Stage `t15_control_experiment.zip` (710 MB) & extract
    v7_cache = proc_dir / "v7_inner_lis_multipatient"
    if not any(b2v_root.glob("*control*")):
        ctrl_zip = arch_dir / "t15_control_experiment.zip"
        if not ctrl_zip.exists():
            _rclone_copy(
                f"{rem}/raw_datasets/t15_brain_to_voice_2025/t15_control_experiment.zip",
                str(arch_dir),
                transfers=4,
            )
        if ctrl_zip.exists():
            print(f"[STAGE] Extracting {ctrl_zip.name} -> {b2v_root} ...", flush=True)
            with zipfile.ZipFile(ctrl_zip, "r") as zf:
                zf.extractall(b2v_root)

    # 3. Stage `t15_day195` from `t15_neural_data.zip` for official `.h5` head-to-head benchmark
    has_day195 = any(p.is_dir() for p in b2v_root.rglob("t15_day195"))
    need_full_b2v = not has_b2v_cache
    if not has_day195 or need_full_b2v:
        neu_zip = arch_dir / "t15_neural_data.zip"
        if not neu_zip.exists():
            _rclone_copy(
                f"{rem}/raw_datasets/t15_brain_to_voice_2025/t15_neural_data.zip",
                str(arch_dir),
                transfers=4,
            )
        if neu_zip.exists():
            with zipfile.ZipFile(neu_zip, "r") as zf:
                if need_full_b2v:
                    print("[STAGE] Extracting full t15_neural_data.zip ...", flush=True)
                    zf.extractall(b2v_root)
                else:
                    members = [m for m in zf.namelist() if "t15_day195" in m]
                    print(
                        f"[STAGE] Selective extract of {len(members)} t15_day195 entries ...",
                        flush=True,
                    )
                    zf.extractall(b2v_root, members=members)
            # Reclaim 26 GB zip archive disk space immediately after extraction
            if not need_full_b2v and any(
                p.is_dir() for p in b2v_root.rglob("t15_day195")
            ):
                neu_zip.unlink(missing_ok=True)

    # 4. Pull `v5` checkpoints (`TYTYZhu/NeuroFlow-Voice-v5`) & codecs
    subprocess.run(
        [
            str(py_bin),
            str(NF_DIR / "scripts" / "download_v5_pretrained_weights.py"),
            "--anchor",
            "both",
            "--include-reports",
        ],
        cwd=str(NF_DIR),
        env=run_env,
        check=True,
    )
    subprocess.run(
        [str(py_bin), str(NF_DIR / "scripts" / "download_pretrained_codecs.py")],
        cwd=str(NF_DIR),
        env=run_env,
        check=False,
    )

    # 5. Stage `v7` Kunz et al. (*Cell* 2025) multi-participant Inner Speech & LIS `.mat` corpus
    if not (v7_cache / "v7_store_manifest.json").exists():
        dl_v7_cmd = [
            str(py_bin),
            str(NF_DIR / "scripts" / "download_v7_inner_datasets.py"),
        ]
        if smoke:
            dl_v7_cmd.append("--smoke-subset")
        subprocess.run(dl_v7_cmd, cwd=str(NF_DIR), env=run_env, check=True)

    return b2v_root


def _sync_to_drive(
    nf_storage: Path,
    rclone_remote: str,
    include_preprocessed: bool = True,
) -> None:
    """Incrementally push `v6` & `v7` preprocessed caches, checkpoints, and outputs to Drive."""
    rem = rclone_remote.rstrip("/")
    pairs: list[tuple[Path, str]] = []
    if include_preprocessed:
        pairs.extend(
            [
                (
                    nf_storage / "data" / "processed" / "b2v25_control_paralinguistic_v6",
                    f"{rem}/raw_datasets/t15_brain_to_voice_2025/preprocessed/b2v25_control_paralinguistic_v6",
                ),
                (
                    nf_storage / "data" / "processed" / "v7_inner_lis_multipatient",
                    f"{rem}/raw_datasets/kunz_2025_inner_speech/preprocessed/v7_inner_lis_multipatient",
                ),
            ]
        )
    pairs.extend(
        [
            (
                nf_storage / "models" / "checkpoints" / "v6_expressive_selfheal",
                f"{rem}/reproduction_runs/neuroflow/checkpoints/v6_expressive_selfheal",
            ),
            (
                nf_storage / "models" / "checkpoints" / "v7_inner_privacy",
                f"{rem}/reproduction_runs/neuroflow/checkpoints/v7_inner_privacy",
            ),
            (
                nf_storage / "outputs" / "v6_expressive_selfheal",
                f"{rem}/reproduction_runs/neuroflow/outputs/v6_expressive_selfheal",
            ),
            (
                nf_storage / "outputs" / "v7_inner_privacy",
                f"{rem}/reproduction_runs/neuroflow/outputs/v7_inner_privacy",
            ),
        ]
    )
    for src_d, dst_u in pairs:
        if src_d.exists() and any(src_d.iterdir()):
            _rclone_copy(str(src_d), dst_u, transfers=2)


def _assemble_results_bundle_and_optional_hf_push(
    py_bin: Path,
    dest_root: Path,
    nf_storage: Path,
    hf_repo_id: str,
    run_env: dict[str, str],
) -> Path:
    """Collect compact `gce_results_bundle/` and optionally push `v6+v7` to Hugging Face Hub."""
    bundle = dest_root / "gce_results_bundle"
    if bundle.exists():
        shutil.rmtree(bundle)
    (bundle / "reports").mkdir(parents=True, exist_ok=True)
    (bundle / "checkpoints").mkdir(parents=True, exist_ok=True)
    (bundle / "audio_samples").mkdir(parents=True, exist_ok=True)

    for rep_rel in (
        "outputs/v6_expressive_selfheal/neuroflow_v6_complete_report.json",
        "outputs/v7_inner_privacy/neuroflow_v7_complete_report.json",
    ):
        rp = nf_storage / rep_rel
        if rp.exists():
            shutil.copy2(rp, bundle / "reports" / rp.name)

    for wav_sub, tag in (
        ("outputs/v6_expressive_selfheal/audio_samples", "v6"),
        ("outputs/v7_inner_privacy/audio_samples", "v7"),
    ):
        wd = nf_storage / wav_sub
        if wd.exists():
            shutil.copytree(wd, bundle / "audio_samples" / tag, dirs_exist_ok=True)

    for ck_sub in ("v6_expressive_selfheal", "v7_inner_privacy"):
        cd = nf_storage / "models" / "checkpoints" / ck_sub
        if cd.exists():
            shutil.copytree(cd, bundle / "checkpoints" / ck_sub, dirs_exist_ok=True)

    hf_token = run_env.get("HF_TOKEN", "").strip()
    if hf_token and hf_repo_id:
        print(
            f"[HF PUSH] Uploading v6+v7 bundle to https://huggingface.co/{hf_repo_id} ...",
            flush=True,
        )
        push_code = (
            "import os, pathlib\n"
            "from huggingface_hub import HfApi\n"
            "api = HfApi(token=os.environ['HF_TOKEN'])\n"
            "repo_id = os.environ['NF_HF_UPLOAD_REPO']\n"
            "folder = pathlib.Path(os.environ['NF_BUNDLE_DIR'])\n"
            "api.create_repo(repo_id=repo_id, repo_type='model', exist_ok=True)\n"
            "api.upload_folder(repo_id=repo_id, repo_type='model', folder_path=str(folder),\n"
            "                  commit_message='Upload NeuroFlow-Voice v6 + v7 weights & reports')\n"
        )
        push_env = run_env.copy()
        push_env["NF_HF_UPLOAD_REPO"] = hf_repo_id
        push_env["NF_BUNDLE_DIR"] = str(bundle)
        subprocess.run([str(py_bin), "-c", push_code], env=push_env, check=True)
        print(f"[HF PUSH] Completed -> {hf_repo_id}", flush=True)
    else:
        print(
            "[HF PUSH] `HF_TOKEN` not set in VM env; bundle staged in `gce_results_bundle/` for "
            "authenticated Hub upload.",
            flush=True,
        )
    return bundle


def main() -> None:
    parser = argparse.ArgumentParser(
        description="End-to-end GCE GPU orchestrator for NeuroFlow-Voice v6 + v7."
    )
    parser.add_argument("--dest-root", type=Path, default=DEFAULT_DEST_ROOT)
    parser.add_argument("--rclone-remote", type=str, default=DEFAULT_RCLONE_REMOTE)
    parser.add_argument("--hf-repo-id", type=str, default=DEFAULT_HF_UPLOAD_REPO)
    parser.add_argument("--sync-only", action="store_true")
    parser.add_argument("--skip-v6", action="store_true")
    parser.add_argument("--skip-v7", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--force-retrain", action="store_true")
    parser.add_argument("--poweroff-on-success", action="store_true")
    args = parser.parse_args()

    dest_root = args.dest_root.expanduser().resolve()
    nf_storage = dest_root / "neuroflow_storage"
    nf_storage.mkdir(parents=True, exist_ok=True)

    if args.sync_only:
        _sync_to_drive(nf_storage, args.rclone_remote, include_preprocessed=False)
        return

    t_start = time.perf_counter()
    extra_env: dict[str, str] = {
        "NEUROFLOW_STORAGE_ROOT": str(nf_storage),
        "HF_HOME": str(nf_storage / "models" / "hf_cache"),
        "TORCH_HOME": str(nf_storage / "models" / "torchaudio_hub"),
        "TOKENIZERS_PARALLELISM": "false",
    }
    _ensure_system_packages_and_liblsl(extra_env)
    base_py = _find_cuda_base_python()
    py_bin = _ensure_neuroflow_venv(base_py)
    keras_py = _ensure_isolated_keras_venv(base_py, dest_root)
    lpcnet_bin = _ensure_optional_lpcnet_demo(dest_root)

    run_env = os.environ.copy()
    run_env.update(extra_env)

    # Log hardware precision profile
    hw_info: dict[str, Any] = json.loads(
        subprocess.check_output(
            [
                str(py_bin),
                "-c",
                (
                    "import dataclasses, json, torch; "
                    "from neuroflow.v6_expressive_selfheal import detect_hardware_precision; "
                    "d = torch.device('cuda' if torch.cuda.is_available() else 'cpu'); "
                    "print(json.dumps(dataclasses.asdict(detect_hardware_precision(d))))"
                ),
            ],
            env=run_env,
            text=True,
        )
    )
    print(f"[GCE HARDWARE] {json.dumps(hw_info)}", flush=True)

    b2v_root = _stage_drive_and_hf_inputs(
        py_bin=py_bin,
        dest_root=dest_root,
        nf_storage=nf_storage,
        rclone_remote=args.rclone_remote,
        smoke=bool(args.smoke),
        run_env=run_env,
    )

    hook_cmd = " ".join(
        shlex.quote(x)
        for x in [
            str(py_bin),
            str(Path(__file__).resolve()),
            "--sync-only",
            "--dest-root",
            str(dest_root),
            "--rclone-remote",
            args.rclone_remote,
        ]
    )

    if not args.skip_v6:
        v6_cmd = [
            str(py_bin),
            "-u",
            str(NF_DIR / "scripts" / "run_v6_expressive_and_selfheal.py"),
            "--b2v25-root",
            str(b2v_root),
            "--sync-hook-cmd",
            hook_cmd,
        ]
        if keras_py is not None:
            v6_cmd.extend(["--keras-python-bin", str(keras_py)])
        if lpcnet_bin is not None:
            v6_cmd.extend(["--lpcnet-demo-bin", str(lpcnet_bin)])
        if args.smoke:
            v6_cmd.append("--smoke")
        if args.force_retrain:
            v6_cmd.append("--force-retrain")
        print(f"[RUN v6] {' '.join(v6_cmd)}", flush=True)
        subprocess.run(v6_cmd, cwd=str(NF_DIR), env=run_env, check=True)
        _sync_to_drive(nf_storage, args.rclone_remote, include_preprocessed=False)

    if not args.skip_v7:
        v7_cmd = [
            str(py_bin),
            "-u",
            str(NF_DIR / "scripts" / "run_v7_inner_speech_and_privacy.py"),
            "--sync-hook-cmd",
            hook_cmd,
        ]
        if args.smoke:
            v7_cmd.append("--smoke")
        if args.force_retrain:
            v7_cmd.append("--force-retrain")
        print(f"[RUN v7] {' '.join(v7_cmd)}", flush=True)
        subprocess.run(v7_cmd, cwd=str(NF_DIR), env=run_env, check=True)

    bundle = _assemble_results_bundle_and_optional_hf_push(
        py_bin=py_bin,
        dest_root=dest_root,
        nf_storage=nf_storage,
        hf_repo_id=args.hf_repo_id,
        run_env=run_env,
    )
    _sync_to_drive(nf_storage, args.rclone_remote, include_preprocessed=True)
    elapsed_min = (time.perf_counter() - t_start) / 60.0
    print(
        f"[ALL DONE] NeuroFlow-Voice v6 + v7 finished in {elapsed_min:.1f} min! "
        f"Bundle ready at {bundle}",
        flush=True,
    )

    if args.poweroff_on_success and platform.system() == "Linux":
        print("[POWEROFF] Shutting down VM cleanly after verified sync...", flush=True)
        subprocess.run([*_sudo_prefix(), "poweroff"], check=False)


if __name__ == "__main__":
    main()
