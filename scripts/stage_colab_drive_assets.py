#!/usr/bin/env python3
"""Stage pre-downloaded BCI-Research assets & preprocessed caches between Google Drive and NVMe.

Avoids Google Drive FUSE small-file bottlenecks and POSIX symlink restrictions by keeping
canonical archives + consolidated preprocessed caches on Google Drive (`--drive-root`) and
staging symlinks + unpacked `.tar` datasets inside Colab's local NVMe (`--dest-root`, default
`/content`).
"""

from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import tarfile
import tempfile
import time
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

DEFAULT_DRIVE_ROOT = Path("/content/drive/MyDrive/BCI_Research_Assets")
DEFAULT_DEST_ROOT = Path("/content")

M1_6_SESSIONS: tuple[str, ...] = (
    "t15.2023.08.13",
    "t15.2023.08.18",
    "t15.2023.08.20",
    "t15.2023.08.25",
    "t15.2023.08.27",
    "t15.2023.09.01",
)

ALL_KARAONE_SUBJECTS: tuple[str, ...] = (
    "MM05",
    "MM08",
    "MM09",
    "MM10",
    "MM11",
    "MM12",
    "MM14",
    "MM15",
    "MM16",
    "MM18",
    "MM19",
    "MM20",
    "MM21",
    "P02",
)


@dataclass(frozen=True)
class PreprocessedSpec:
    """Mapping between a Drive `raw_datasets/<dataset>/preprocessed/...` path and local NVMe."""

    dataset: str
    drive_rel: str
    storage_key: str
    local_rel: str
    kind: str  # "dir" | "file" | "glob_files"
    patterns: tuple[str, ...] = ()


PREPROCESSED_SPECS: tuple[PreprocessedSpec, ...] = (
    PreprocessedSpec(
        dataset="libritts_r",
        drive_rel="libritts_r/preprocessed/libritts_r_sappi_d64",
        storage_key="neuroflow",
        local_rel="data/processed/libritts_r_sappi_d64",
        kind="dir",
    ),
    PreprocessedSpec(
        dataset="libritts_r",
        drive_rel="libritts_r/preprocessed/libritts_r_100h_sappi_d64",
        storage_key="neuroflow",
        local_rel="data/processed/libritts_r_100h_sappi_d64",
        kind="dir",
    ),
    PreprocessedSpec(
        dataset="b2t25_all45",
        drive_rel="b2t25_all45/preprocessed/b2t25_longitudinal_40plus5",
        storage_key="neuroflow",
        local_rel="data/processed/b2t25_longitudinal_40plus5",
        kind="dir",
    ),
    PreprocessedSpec(
        dataset="b2t25_all45",
        drive_rel="b2t25_all45/preprocessed/b2t25_dual_space_v3_s6_d64",
        storage_key="neuroflow",
        local_rel="data/processed/b2t25_dual_space_v3_s6_d64",
        kind="dir",
    ),
    PreprocessedSpec(
        dataset="b2t25_all45",
        drive_rel="b2t25_all45/preprocessed/neurovocal_6sess/b2t25_vsmc_8d_cache",
        storage_key="neurovocal_6sess",
        local_rel="data/interim/b2t25_vsmc_8d_cache",
        kind="dir",
    ),
    PreprocessedSpec(
        dataset="b2t25_all45",
        drive_rel="b2t25_all45/preprocessed/neurovocal_6sess/lexicon",
        storage_key="neurovocal_6sess",
        local_rel="models/lexicon",
        kind="dir",
    ),
    PreprocessedSpec(
        dataset="b2t25_all45",
        drive_rel="b2t25_all45/preprocessed/neurovocal_45sess/lexicon",
        storage_key="neurovocal_45sess",
        local_rel="models/lexicon",
        kind="dir",
    ),
    PreprocessedSpec(
        dataset="dutch_ibids_all10",
        drive_rel="dutch_ibids_all10/preprocessed/dutch_sparc_cache",
        storage_key="neurovocal",
        local_rel="data/interim/dutch_sparc_cache",
        kind="dir",
    ),
    PreprocessedSpec(
        dataset="dutch_ibids_all10",
        drive_rel="dutch_ibids_all10/preprocessed/sparc_chimera_calibrator",
        storage_key="neurovocal",
        local_rel="models/sparc",
        kind="glob_files",
        patterns=(
            "sparc_to_chimera_8d_calibrator.pt",
            "sparc_chimera_synth_pairs.npz",
        ),
    ),
    PreprocessedSpec(
        dataset="dutch_ibids_all10",
        drive_rel="dutch_ibids_all10/preprocessed/phase3_cross_subject_10seeg",
        storage_key="neuroflow",
        local_rel="data/processed/phase3_cross_subject_10seeg",
        kind="dir",
    ),
    PreprocessedSpec(
        dataset="dutch_ibids_all10",
        drive_rel="dutch_ibids_all10/preprocessed/dutch_sub-03_dual_space_d64.npz",
        storage_key="neuroflow",
        local_rel="data/processed/dutch_sub-03_dual_space_d64.npz",
        kind="file",
    ),
    PreprocessedSpec(
        dataset="karaone",
        drive_rel="karaone/preprocessed/karaone_m3_cache",
        storage_key="neurovocal",
        local_rel="data/interim/karaone_m3_cache",
        kind="dir",
    ),
    PreprocessedSpec(
        dataset="t15_brain_to_voice_2025",
        drive_rel="t15_brain_to_voice_2025/preprocessed/b2v25_trimodal_10ms_all_mel",
        storage_key="neuroflow",
        local_rel="data/processed/b2v25_trimodal_10ms_all_mel",
        kind="dir",
    ),
)


def _symlink_force(src: Path, dst: Path) -> None:
    """Create or replace `dst` with a symlink pointing to `src`."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_symlink() or dst.exists():
        if dst.is_symlink() or not dst.is_dir():
            dst.unlink()
        else:
            shutil.rmtree(dst)
    dst.symlink_to(src, target_is_directory=src.is_dir())


def _clear_b2t_session_links(b2t_dir: Path) -> None:
    """Remove stale `t15.*` session links so switching 45-sess <-> 6-sess stays clean."""
    if not b2t_dir.exists():
        return
    for entry in b2t_dir.iterdir():
        if entry.name.startswith("t15."):
            if entry.is_symlink() or not entry.is_dir():
                entry.unlink()
            else:
                shutil.rmtree(entry)


def _extract_tar_if_missing(tar_path: Path, dst_dir: Path, sentinel_rel: str) -> None:
    """Untar `tar_path` into `dst_dir` when `dst_dir / sentinel_rel` is not yet present."""
    if not tar_path.exists() or (dst_dir / sentinel_rel).exists():
        return
    dst_dir.mkdir(parents=True, exist_ok=True)
    print(f"[STAGE] Extracting {tar_path.name} -> {dst_dir} ...", flush=True)
    with tarfile.open(tar_path, "r:*") as tf:
        tf.extractall(dst_dir, filter="data")


def _extract_karaone_extras(
    archives_dir: Path,
    kara_dst: Path,
    subjects: Sequence[str],
) -> None:
    """Extract requested additional KaraOne `.tar.bz2` archives into `kara_dst/<SUBJ>/`."""
    if not subjects or not archives_dir.exists():
        return
    wanted = ALL_KARAONE_SUBJECTS if "ALL" in subjects else tuple(subjects)
    for sub in wanted:
        sub_dir = kara_dst / sub
        if (sub_dir / "epoch_inds.mat").exists():
            continue
        arch = archives_dir / f"{sub}.tar.bz2"
        if not arch.exists():
            print(f"[WARN] Missing KaraOne archive for {sub}: {arch}", flush=True)
            continue
        print(f"[STAGE] Extracting KaraOne {arch.name} -> {sub_dir} ...", flush=True)
        with tempfile.TemporaryDirectory(dir=str(kara_dst)) as tmp_str:
            tmp_dir = Path(tmp_str)
            with tarfile.open(arch, "r:bz2") as tf:
                tf.extractall(tmp_dir, filter="data")
            matches = list(tmp_dir.rglob("epoch_inds.mat"))
            if not matches:
                raise RuntimeError(f"epoch_inds.mat not found inside {arch}")
            shutil.move(str(matches[0].parent), str(sub_dir))


def _unpack_b2v25_archives(b2v_src: Path, b2v_dst: Path) -> None:
    """Unpack `Brain-to-Voice 2025` archives onto fast local NVMe."""
    if not b2v_src.exists():
        return
    b2v_dst.mkdir(parents=True, exist_ok=True)
    readme_src = b2v_src / "README.md"
    if readme_src.exists() and not (b2v_dst / "README.md").exists():
        shutil.copy2(readme_src, b2v_dst / "README.md")
    for zname, sentinels in (
        ("t15_control_experiment.zip", ("t15_control_experiment",)),
        ("t15_neural_data.zip", ("Dryad_T15_all", "t15_neural_data")),
    ):
        zp = b2v_src / zname
        if not zp.exists() or any((b2v_dst / s).exists() for s in sentinels):
            continue
        print(f"[STAGE] Unzipping {zname} -> {b2v_dst} ...", flush=True)
        with zipfile.ZipFile(zp, "r") as zf:
            zf.extractall(b2v_dst)


def _stage_chimera_vendor_snapshot(vendor_tgz: Path, dst_vendor: Path) -> None:
    """Unpack pinned `chimera-vocal-synth` tarball into `dst_vendor` if absent."""
    if not vendor_tgz.exists() or (dst_vendor / "Cargo.toml").exists():
        return
    dst_vendor.parent.mkdir(parents=True, exist_ok=True)
    print(f"[STAGE] Unpacking CHIMERA vendor snapshot -> {dst_vendor} ...", flush=True)
    with tempfile.TemporaryDirectory(dir=str(dst_vendor.parent)) as tmp_str:
        tmp_dir = Path(tmp_str)
        with tarfile.open(vendor_tgz, "r:gz") as tf:
            tf.extractall(tmp_dir, filter="data")
        roots = [p for p in tmp_dir.iterdir() if p.is_dir()]
        if not roots:
            raise RuntimeError(f"Empty vendor archive: {vendor_tgz}")
        shutil.move(str(roots[0]), str(dst_vendor))


def _ensure_storage_layout(root: Path) -> None:
    for sub in (
        "data/raw",
        "data/interim",
        "data/processed",
        "models/checkpoints",
        "models/lexicon",
        "models/sparc",
        "outputs",
    ):
        (root / sub).mkdir(parents=True, exist_ok=True)


def _stage_dir_files_as_symlinks(src_dir: Path, dst_dir: Path) -> None:
    """Keep `dst_dir` a real NVMe directory and symlink each top-level file from `src_dir`."""
    if not src_dir.exists():
        return
    if dst_dir.is_symlink():
        dst_dir.unlink()
    dst_dir.mkdir(parents=True, exist_ok=True)
    for item in src_dir.iterdir():
        target = dst_dir / item.name
        if not target.exists() and not target.is_symlink():
            target.symlink_to(item, target_is_directory=item.is_dir())


def _copy_if_newer(src: Path, dst: Path) -> bool:
    """Copy a regular file to `dst` only when missing or modified (FUSE-friendly sync)."""
    if src.is_symlink() or not src.is_file():
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    st_src = src.stat()
    if dst.exists() and not dst.is_symlink() and dst.is_file():
        st_dst = dst.stat()
        if st_dst.st_size == st_src.st_size and abs(st_dst.st_mtime - st_src.st_mtime) <= 1.0:
            return False
    shutil.copy2(src, dst)
    return True


def _copy_tree_incremental(src_dir: Path, dst_dir: Path) -> tuple[int, int]:
    """Incrementally sync regular files inside `src_dir` into `dst_dir`."""
    copied = 0
    total_bytes = 0
    if not src_dir.exists():
        return 0, 0
    for root_str, _, files in os.walk(src_dir):
        root_p = Path(root_str)
        rel_dir = root_p.relative_to(src_dir)
        for fname in sorted(files):
            src_f = root_p / fname
            if src_f.is_symlink() or not src_f.is_file():
                continue
            dst_f = dst_dir / rel_dir / fname
            if _copy_if_newer(src_f, dst_f):
                copied += 1
            total_bytes += src_f.stat().st_size
    return copied, total_bytes


def _dir_inventory(root_dir: Path) -> dict[str, int]:
    files = 0
    total_bytes = 0
    if root_dir.exists():
        for root_str, _, fnames in os.walk(root_dir):
            root_p = Path(root_str)
            for fn in fnames:
                p = root_p / fn
                if p.is_file():
                    files += 1
                    total_bytes += p.stat().st_size
    return {"files": files, "bytes": total_bytes}


def _resolve_storage_roots(
    dest_root: Path,
    *,
    nv_mode: str,
) -> dict[str, Path]:
    nv_default = dest_root / "neurovocal_storage"
    roots: dict[str, Path] = {
        "neuroflow": dest_root / "neuroflow_storage",
        "neurovocal": nv_default,
        "neurovocal_6sess": (
            nv_default if nv_mode == "m1_6sess" else dest_root / "neurovocal_storage_6sess"
        ),
        "neurovocal_45sess": (
            nv_default if nv_mode == "full_45sess" else dest_root / "neurovocal_storage_45sess"
        ),
    }
    alt_45 = dest_root / "neurovocal_storage_45sess"
    if alt_45.exists():
        roots["neurovocal_45sess"] = alt_45
    return roots


def restore_preprocessed_from_drive(
    *,
    drive_root: Path = DEFAULT_DRIVE_ROOT,
    dest_root: Path = DEFAULT_DEST_ROOT,
    nv_mode: str = "full_45sess",
    specs: Sequence[PreprocessedSpec] = PREPROCESSED_SPECS,
) -> list[str]:
    """Restore existing per-dataset `preprocessed/` caches from Drive onto fast local NVMe."""
    raw_drive = drive_root / "raw_datasets"
    roots = _resolve_storage_roots(dest_root, nv_mode=nv_mode)
    restored: list[str] = []

    for spec in specs:
        src_p = raw_drive / spec.drive_rel
        if not src_p.exists():
            continue
        base_root = roots.get(spec.storage_key)
        if base_root is None or not base_root.exists():
            continue
        dst_p = base_root / spec.local_rel

        if spec.kind == "dir":
            if dst_p.exists() and any(dst_p.iterdir()):
                continue
            copied, nbytes = _copy_tree_incremental(src_p, dst_p)
            if copied > 0 or nbytes > 0:
                restored.append(f"{spec.drive_rel} -> {dst_p} ({nbytes / 1e6:.1f} MB)")
        elif spec.kind == "file":
            if _copy_if_newer(src_p, dst_p):
                restored.append(f"{spec.drive_rel} -> {dst_p}")
        elif spec.kind == "glob_files":
            for pat in spec.patterns:
                for mf in sorted(src_p.glob(pat)):
                    if _copy_if_newer(mf, dst_p / mf.name):
                        restored.append(f"{spec.drive_rel}/{mf.name} -> {dst_p / mf.name}")

    return restored


def sync_preprocessed_and_runs_to_drive(
    *,
    drive_root: Path = DEFAULT_DRIVE_ROOT,
    dest_root: Path = DEFAULT_DEST_ROOT,
    nv_mode: str = "full_45sess",
    datasets: Sequence[str] | None = None,
    sync_runs: bool = True,
) -> dict[str, object]:
    """Upload intermediate preprocessed artifacts to their corresponding Drive dataset folders."""
    if not drive_root.exists():
        raise FileNotFoundError(f"Drive root not found: {drive_root}")

    raw_drive = drive_root / "raw_datasets"
    roots = _resolve_storage_roots(dest_root, nv_mode=nv_mode)
    wanted_ds = set(datasets) if datasets else None

    synced_preprocessed: list[dict[str, object]] = []
    for spec in PREPROCESSED_SPECS:
        if wanted_ds is not None and spec.dataset not in wanted_ds:
            continue
        base_root = roots.get(spec.storage_key)
        if base_root is None or not base_root.exists():
            continue
        src_p = base_root / spec.local_rel
        dst_p = raw_drive / spec.drive_rel
        if not src_p.exists():
            continue

        if spec.kind == "dir":
            copied, nbytes = _copy_tree_incremental(src_p, dst_p)
            inv = _dir_inventory(src_p)
            if inv["files"] > 0:
                synced_preprocessed.append(
                    {
                        "dataset": spec.dataset,
                        "drive_rel": f"raw_datasets/{spec.drive_rel}",
                        "files": inv["files"],
                        "bytes": nbytes,
                        "newly_copied_files": copied,
                    }
                )
        elif spec.kind == "file":
            if src_p.is_file():
                copied_flag = _copy_if_newer(src_p, dst_p)
                synced_preprocessed.append(
                    {
                        "dataset": spec.dataset,
                        "drive_rel": f"raw_datasets/{spec.drive_rel}",
                        "files": 1,
                        "bytes": src_p.stat().st_size,
                        "newly_copied_files": 1 if copied_flag else 0,
                    }
                )
        elif spec.kind == "glob_files":
            matched_files = 0
            matched_bytes = 0
            copied_cnt = 0
            for pat in spec.patterns:
                for mf in sorted(src_p.glob(pat)):
                    if mf.is_symlink() or not mf.is_file():
                        continue
                    matched_files += 1
                    matched_bytes += mf.stat().st_size
                    if _copy_if_newer(mf, dst_p / mf.name):
                        copied_cnt += 1
            if matched_files > 0:
                synced_preprocessed.append(
                    {
                        "dataset": spec.dataset,
                        "drive_rel": f"raw_datasets/{spec.drive_rel}",
                        "files": matched_files,
                        "bytes": matched_bytes,
                        "newly_copied_files": copied_cnt,
                    }
                )

    synced_runs: list[dict[str, object]] = []
    if sync_runs:
        runs_drive = drive_root / "reproduction_runs"
        run_targets: list[tuple[str, Path]] = []
        if (dest_root / "neuroflow_storage").exists():
            run_targets.append(("neuroflow", dest_root / "neuroflow_storage"))
        nv_6 = dest_root / "neurovocal_storage"
        if nv_6.exists():
            tag = "neurovocal_m0_m4" if nv_mode == "m1_6sess" else "neurovocal_main"
            run_targets.append((tag, nv_6))
        nv_45 = dest_root / "neurovocal_storage_45sess"
        if nv_45.exists():
            run_targets.append(("neurovocal_t15_45sess", nv_45))

        for run_tag, r_root in run_targets:
            for src_sub, dst_sub in (
                ("models/checkpoints", "checkpoints"),
                ("models/onnx_v5", "onnx_v5"),
                ("models/onnx_v4", "onnx_v4"),
                ("models/onnx", "onnx"),
                ("outputs", "outputs"),
            ):
                src_d = r_root / src_sub
                if not src_d.exists():
                    continue
                dst_d = runs_drive / run_tag / dst_sub
                copied, nbytes = _copy_tree_incremental(src_d, dst_d)
                inv = _dir_inventory(src_d)
                if inv["files"] > 0:
                    synced_runs.append(
                        {
                            "run_tag": run_tag,
                            "drive_rel": f"reproduction_runs/{run_tag}/{dst_sub}",
                            "files": inv["files"],
                            "bytes": nbytes,
                            "newly_copied_files": copied,
                        }
                    )

    os.sync()
    idx_path = drive_root / "PREPROCESSED_INDEX.json"
    merged_pre: dict[str, dict[str, object]] = {}
    merged_runs: dict[str, dict[str, object]] = {}
    if idx_path.exists():
        try:
            old_idx = json.loads(idx_path.read_text(encoding="utf-8"))
            for item in old_idx.get("preprocessed", []):
                if isinstance(item, dict) and isinstance(item.get("drive_rel"), str):
                    merged_pre[str(item["drive_rel"])] = item
            for item in old_idx.get("reproduction_runs", []):
                if isinstance(item, dict) and isinstance(item.get("drive_rel"), str):
                    merged_runs[str(item["drive_rel"])] = item
        except (OSError, json.JSONDecodeError, KeyError, TypeError) as exc:
            print(f"[WARN] Could not merge existing PREPROCESSED_INDEX.json: {exc}", flush=True)
    for item in synced_preprocessed:
        merged_pre[str(item["drive_rel"])] = item
    for item in synced_runs:
        merged_runs[str(item["drive_rel"])] = item

    summary: dict[str, object] = {
        "updated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "preprocessed": list(merged_pre.values()),
        "reproduction_runs": list(merged_runs.values()),
    }
    idx_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    os.sync()
    return summary


def stage_and_activate_colab_env(
    *,
    drive_root: Path = DEFAULT_DRIVE_ROOT,
    dest_root: Path = DEFAULT_DEST_ROOT,
    project: str = "all",
    neurovocal_b2t_mode: str = "full_45sess",
    nv_dest_override: Path | None = None,
    karaone_extra_subjects: Sequence[str] = (),
    unpack_b2v25: bool = False,
    unpack_libritts_25h: bool = True,
    stage_chimera_vendor: Path | None = None,
    restore_preprocessed: bool = True,
    write_env_sh: Path | None = None,
) -> dict[str, str]:
    """Stage Google Drive assets onto `dest_root` NVMe and activate env vars in-process."""
    if not drive_root.exists():
        raise FileNotFoundError(
            f"Drive asset root not found: {drive_root}. Mount Google Drive first."
        )

    raw_drive = drive_root / "raw_datasets"
    pre_drive = drive_root / "pretrained_models"
    dest_root.mkdir(parents=True, exist_ok=True)

    nv_root = nv_dest_override if nv_dest_override is not None else dest_root / "neurovocal_storage"
    nf_root = dest_root / "neuroflow_storage"
    stage_nv = project in ("all", "neurovocal")
    stage_nf = project in ("all", "neuroflow")
    if stage_nv:
        _ensure_storage_layout(nv_root)
    if stage_nf:
        _ensure_storage_layout(nf_root)

    # 1. Brain-to-Text '25 (45 sessions for NeuroFlow; 45 or 6 M1 sessions for NeuroVocal)
    b2t_src = raw_drive / "b2t25_all45"
    if b2t_src.exists():
        if stage_nf:
            nf_b2t = nf_root / "data/raw/b2t25"
            nf_b2t.mkdir(parents=True, exist_ok=True)
            _clear_b2t_session_links(nf_b2t)
            for sess_dir in sorted(b2t_src.glob("t15.*")):
                if sess_dir.is_dir():
                    _symlink_force(sess_dir, nf_b2t / sess_dir.name)
            manifest = b2t_src / "longitudinal_manifest.json"
            if manifest.exists():
                _symlink_force(manifest, nf_b2t / "longitudinal_manifest.json")

        if stage_nv:
            nv_b2t = nv_root / "data/raw/b2t25"
            nv_b2t.mkdir(parents=True, exist_ok=True)
            _clear_b2t_session_links(nv_b2t)
            for sess_dir in sorted(b2t_src.glob("t15.*")):
                if sess_dir.is_dir() and (
                    neurovocal_b2t_mode == "full_45sess" or sess_dir.name in M1_6_SESSIONS
                ):
                    _symlink_force(sess_dir, nv_b2t / sess_dir.name)

    # 2. SingleWordProductionDutch-iBIDS (all 10 human 3D-sEEG subjects)
    dutch_src = raw_drive / "dutch_ibids_all10"
    if dutch_src.exists():
        if stage_nv:
            _symlink_force(dutch_src, nv_root / "data/raw/dutch_ibids")
        if stage_nf:
            _symlink_force(dutch_src, nf_root / "data/raw/dutch_ibids")
            _symlink_force(dutch_src, nf_root / "data/raw/dutch_ibids_10sub")

    # 3. LibriTTS-R 25h CMUdict subset -> NeuroFlow NVMe
    if stage_nf and unpack_libritts_25h:
        _extract_tar_if_missing(
            raw_drive / "libritts_r/libritts_r_25h_sappi_subset.tar",
            nf_root / "data/raw/libritts_r",
            "manifest.json",
        )

    # 4. KaraOne M3 (MM15 + MM16) + optional extra subjects -> NeuroVocal NVMe
    if stage_nv:
        kara_dst = nv_root / "data/raw/karaone"
        _extract_tar_if_missing(
            raw_drive / "karaone/karaone_m3_MM15_MM16_extracted.tar",
            kara_dst,
            "MM15/epoch_inds.mat",
        )
        _extract_karaone_extras(
            raw_drive / "karaone/archives",
            kara_dst,
            karaone_extra_subjects,
        )

    # 5. Pretrained models + PyTorch Hub (`TORCH_HOME/hub` & `torchaudio_hub`)
    if stage_nv:
        if (pre_drive / "piper").exists():
            _symlink_force(pre_drive / "piper", nv_root / "models" / "piper")
        if (pre_drive / "sparc").exists():
            # Keep `models/sparc/` a real NVMe directory so self-supervised calibrator writes fast
            _stage_dir_files_as_symlinks(pre_drive / "sparc", nv_root / "models" / "sparc")
        if stage_chimera_vendor is not None:
            _stage_chimera_vendor_snapshot(
                pre_drive / "vendor/chimera-vocal-synth-f1b2bb13.tar.gz",
                stage_chimera_vendor,
            )

    if stage_nf:
        for name in ("piper", "vocos_mel_24khz", "kyutai_mimi", "torchaudio_hub"):
            if (pre_drive / name).exists():
                _symlink_force(pre_drive / name, nf_root / "models" / name)

    torch_home = dest_root / "torch_home"
    ta_src = pre_drive / "torchaudio_hub"
    if ta_src.exists():
        torch_home.mkdir(parents=True, exist_ok=True)
        _symlink_force(ta_src, torch_home / "hub")

    # 6. Restore any pre-computed intermediate caches from Drive dataset folders -> NVMe
    if restore_preprocessed:
        restored = restore_preprocessed_from_drive(
            drive_root=drive_root,
            dest_root=dest_root,
            nv_mode=neurovocal_b2t_mode,
        )
        if restored:
            print(f"[STAGE] Restored {len(restored)} preprocessed caches from Drive.", flush=True)

    # 7. Optional T15 Brain-to-Voice 2025 (26.87 GB)
    b2v_dst = dest_root / "t15_brain_to_voice_2025"
    if unpack_b2v25:
        _unpack_b2v25_archives(raw_drive / "t15_brain_to_voice_2025", b2v_dst)

    env_vars: dict[str, str] = {}
    if stage_nv:
        env_vars["NEUROVOCAL_STORAGE_ROOT"] = str(nv_root)
    if stage_nf:
        env_vars["NEUROFLOW_STORAGE_ROOT"] = str(nf_root)
    if ta_src.exists():
        env_vars["TORCH_HOME"] = str(torch_home)
    if b2v_dst.exists():
        env_vars["B2V25_DATA_ROOT"] = str(b2v_dst)

    os.environ.update(env_vars)

    if write_env_sh is not None:
        write_env_sh.parent.mkdir(parents=True, exist_ok=True)
        lines = [f"export {k}={shlex.quote(v)}" for k, v in env_vars.items()]
        write_env_sh.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return env_vars


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Stage BCI-Research Google Drive assets & sync preprocessed caches."
    )
    parser.add_argument("--drive-root", type=Path, default=DEFAULT_DRIVE_ROOT)
    parser.add_argument("--dest-root", type=Path, default=DEFAULT_DEST_ROOT)
    parser.add_argument("--project", choices=("all", "neurovocal", "neuroflow"), default="all")
    parser.add_argument(
        "--neurovocal-b2t-mode",
        choices=("full_45sess", "m1_6sess"),
        default="full_45sess",
    )
    parser.add_argument("--nv-dest-override", type=Path, default=None)
    parser.add_argument(
        "--karaone-extra-subjects",
        nargs="*",
        default=[],
        help="Additional KaraOne subject IDs to extract (or `ALL` for all 14 subjects).",
    )
    parser.add_argument(
        "--unpack-b2v25",
        action="store_true",
        help="Unzip 26.87 GB T15 Brain-to-Voice 2025 archives onto `--dest-root`.",
    )
    parser.add_argument(
        "--stage-chimera-vendor",
        type=Path,
        default=None,
        help="Optional path to `Project_NeuroVocal_Stream/vendor/chimera-vocal-synth`.",
    )
    parser.add_argument(
        "--no-restore-preprocessed",
        action="store_true",
        help="Skip restoring existing Drive `preprocessed/` caches to `--dest-root`.",
    )
    parser.add_argument(
        "--sync-back-to-drive",
        action="store_true",
        help=(
            "Upload intermediate preprocessed caches to corresponding Drive dataset "
            "`preprocessed/` folders and sync checkpoints/outputs to `reproduction_runs/`."
        ),
    )
    parser.add_argument(
        "--write-env-sh",
        type=Path,
        default=None,
        help=(
            "Path to write `export ...` shell snippet "
            "(defaults to `<dest-root>/bci_colab_env.sh`)."
        ),
    )
    args = parser.parse_args()

    if args.sync_back_to_drive:
        summary = sync_preprocessed_and_runs_to_drive(
            drive_root=args.drive_root,
            dest_root=args.dest_root,
            nv_mode=args.neurovocal_b2t_mode,
        )
        print(json.dumps(summary, indent=2), flush=True)
        return

    env_sh_path = (
        args.write_env_sh if args.write_env_sh is not None else args.dest_root / "bci_colab_env.sh"
    )
    env_vars = stage_and_activate_colab_env(
        drive_root=args.drive_root,
        dest_root=args.dest_root,
        project=args.project,
        neurovocal_b2t_mode=args.neurovocal_b2t_mode,
        nv_dest_override=args.nv_dest_override,
        karaone_extra_subjects=args.karaone_extra_subjects,
        unpack_b2v25=bool(args.unpack_b2v25),
        stage_chimera_vendor=args.stage_chimera_vendor,
        restore_preprocessed=not bool(args.no_restore_preprocessed),
        write_env_sh=env_sh_path,
    )
    print(f"[DONE] Staged Colab NVMe assets. Wrote env script -> {env_sh_path}")
    for key, val in env_vars.items():
        print(f"  export {key}={val}")


if __name__ == "__main__":
    main()
