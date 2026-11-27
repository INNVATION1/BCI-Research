#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Week 11 Lab: EEG/iEEG-BIDS Compliance Linter, NWB Ragged-Array Storage Engine,
and IEC 62304 Class-C Neurostimulator Safety Interlock (FMEA Fault-Injection Suite)
===================================================================================
Course:  BCI-Research 12-Week Brain-Computer Interface Curriculum (Week 11)
Runtime: Pure Python 3.9+ standard library + NumPy ONLY (optional Matplotlib plot)

Experiments included:
  - Experiment 1A: Automated EEG-BIDS Validator with Top-Down JSON Inheritance
  - Experiment 1B: NWB CSR-Style Ragged Array (VectorData + VectorIndex) vs.
                   Dense NaN-Padded Matrix across 512 Log-Normal Cortical Units
  - Experiment 2 : IEC 62304 Class-C Deterministic StimulationSafetyMonitor
                   enforcing Shannon (k <= 1.75), Microelectrode Ceiling
                   (A < 2000 um^2 => Q <= 4.0 nC/phase, I <= 100 uA),
                   Cumulative Charge-Imbalance Integrator (|Sum dQ| <= 0.5 nC),
                   Frequency/Duty-Cycle Envelope, and 50 ms Watchdog + NaN/Inf Guard
                   verified across 8 FMEA Fault-Injection Unit Tests.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np


# =============================================================================
# EXPERIMENT 1A: EEG-BIDS Metadata Inheritance Resolver & Compliance Validator
# =============================================================================

BIDS_ENTITY_FILENAME_RE = re.compile(
    r"^sub-([a-zA-Z0-9]+)(?:_ses-([a-zA-Z0-9]+))?_task-([a-zA-Z0-9]+)"
    r"(?:_run-([0-9]+))?_(eeg|ieeg|channels|events)\.(json|tsv|vhdr|edf)$"
)

REQUIRED_EEG_JSON_KEYS = (
    "SamplingFrequency",
    "PowerLineFrequency",
    "EEGReference",
    "SoftwareFilters",
)


def resolve_bids_inherited_json(dataset_root: Path, target_data_file: Path) -> Dict[str, Any]:
    """
    Resolve metadata dictionary for `target_data_file` following the BIDS
    Inheritance Principle (top-down cascade from dataset root to leaf directory).
    """
    rel_parts = target_data_file.parent.relative_to(dataset_root).parts
    search_dirs = [dataset_root]
    curr = dataset_root
    for part in rel_parts:
        curr = curr / part
        search_dirs.append(curr)

    # Extract task entity from target filename (e.g., task-mi)
    fname = target_data_file.name
    task_match = re.search(r"task-([a-zA-Z0-9]+)", fname)
    modality_match = re.search(r"_(eeg|ieeg)\.", fname)
    task_tag = f"task-{task_match.group(1)}" if task_match else ""
    modality_suffix = f"_{modality_match.group(1)}.json" if modality_match else "_eeg.json"

    merged: Dict[str, Any] = {}
    for directory in search_dirs:
        if not directory.exists():
            continue
        for candidate in sorted(directory.glob(f"*{modality_suffix}")):
            # Applicable sidecar must match task tag and have all its entities present in target
            cand_entities = set(candidate.stem.split("_")[:-1])
            target_entities = set(target_data_file.stem.split("_")[:-1])
            if task_tag in cand_entities and cand_entities.issubset(target_entities):
                with open(candidate, "r", encoding="utf-8") as fh:
                    child_dict = json.load(fh)
                merged.update(child_dict)
    return merged


def validate_bids_subject_run(dataset_root: Path, vhdr_file: Path) -> List[str]:
    """
    Validate a single EEG-BIDS recording run against structural and physical metadata rules.
    Returns a list of deterministic error strings (empty list == 100% compliant).
    """
    errors: List[str] = []

    # 1. Check dataset_description.json at root
    dd_path = dataset_root / "dataset_description.json"
    if not dd_path.exists():
        errors.append("[ERR_BIDS_001] Missing root dataset_description.json")
    else:
        with open(dd_path, "r", encoding="utf-8") as fh:
            dd = json.load(fh)
        for req_k in ("Name", "BIDSVersion"):
            if req_k not in dd or not str(dd[req_k]).strip():
                errors.append(f"[ERR_BIDS_002] Missing required key '{req_k}' in dataset_description.json")

    # 2. Check filename entity syntax (no hyphens inside entity labels!)
    if not BIDS_ENTITY_FILENAME_RE.match(vhdr_file.name):
        errors.append(f"[ERR_BIDS_003] Invalid BIDS entity naming syntax: '{vhdr_file.name}'")

    # 3. Resolve inherited *_eeg.json and verify mandatory keys & physical ranges
    meta = resolve_bids_inherited_json(dataset_root, vhdr_file)
    for key in REQUIRED_EEG_JSON_KEYS:
        if key not in meta:
            errors.append(f"[ERR_BIDS_004] Missing required metadata field '{key}' after inheritance")

    if "PowerLineFrequency" in meta:
        plf = meta["PowerLineFrequency"]
        if plf not in (50, 60, 50.0, 60.0, "n/a"):
            errors.append(f"[ERR_BIDS_005] Invalid PowerLineFrequency={plf!r} (must be 50, 60, or 'n/a')")

    if "EEGReference" in meta:
        ref = meta["EEGReference"]
        if not isinstance(ref, str) or len(ref.strip()) == 0 or ref.strip().lower() in ("none", "null", "nan"):
            errors.append(f"[ERR_BIDS_006] Invalid or unspecified EEGReference={ref!r}")

    if "SamplingFrequency" in meta:
        sfreq = meta["SamplingFrequency"]
        if not isinstance(sfreq, (int, float)) or not math.isfinite(sfreq) or sfreq <= 0.0:
            errors.append(f"[ERR_BIDS_007] Invalid SamplingFrequency={sfreq!r}")

    # 4. Validate *_channels.tsv
    prefix = re.sub(r"_(eeg|ieeg)\.[^.]+$", "", vhdr_file.name)
    channels_tsv = vhdr_file.parent / f"{prefix}_channels.tsv"
    if not channels_tsv.exists():
        errors.append(f"[ERR_BIDS_008] Missing mandatory channels file '{channels_tsv.name}'")
    else:
        with open(channels_tsv, "r", encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh, delimiter="\t")
            fieldnames = reader.fieldnames or []
            for req_col in ("name", "type", "units"):
                if req_col not in fieldnames:
                    errors.append(f"[ERR_BIDS_009] Missing column '{req_col}' in {channels_tsv.name}")
            for row_idx, row in enumerate(reader, start=2):
                for col_k, col_v in row.items():
                    if col_v in ("NaN", "NULL", "None", ""):
                        errors.append(
                            f"[ERR_BIDS_010] Row {row_idx} col '{col_k}' uses {col_v!r} instead of BIDS 'n/a'"
                        )
                if "status" in row and row["status"] not in ("good", "bad", "n/a"):
                    errors.append(
                        f"[ERR_BIDS_011] Row {row_idx} invalid channel status={row['status']!r}"
                    )

    # 5. Validate *_events.tsv temporal integrity
    events_tsv = vhdr_file.parent / f"{prefix}_events.tsv"
    if not events_tsv.exists():
        errors.append(f"[ERR_BIDS_012] Missing events file '{events_tsv.name}'")
    else:
        with open(events_tsv, "r", encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh, delimiter="\t")
            fieldnames = reader.fieldnames or []
            if fieldnames[:2] != ["onset", "duration"]:
                errors.append(
                    f"[ERR_BIDS_013] First two columns of {events_tsv.name} must be ['onset', 'duration']"
                )
            prev_onset = -1.0
            for row_idx, row in enumerate(reader, start=2):
                try:
                    onset = float(row["onset"])
                    duration = float(row["duration"])
                    if not (math.isfinite(onset) and math.isfinite(duration)):
                        raise ValueError("non-finite")
                except (KeyError, ValueError):
                    errors.append(f"[ERR_BIDS_014] Row {row_idx} non-numeric onset/duration")
                    continue
                if onset < 0.0:
                    errors.append(f"[ERR_BIDS_015] Row {row_idx} negative event onset={onset}")
                if duration < 0.0:
                    errors.append(f"[ERR_BIDS_016] Row {row_idx} negative event duration={duration}")
                if onset < prev_onset:
                    errors.append(f"[ERR_BIDS_017] Row {row_idx} unsorted event onset ({onset} < {prev_onset})")
                prev_onset = onset

    return errors


def run_experiment_1a_bids_validator() -> None:
    print("=" * 80)
    print("EXPERIMENT 1A: EEG-BIDS Inheritance Resolver & Automated Compliance Validator")
    print("=" * 80)

    with tempfile.TemporaryDirectory() as tmpdir:
        root = Path(tmpdir) / "bci_clinical_bids"
        root.mkdir(parents=True)

        # Root dataset_description.json & shared top-level task-mi_eeg.json
        with open(root / "dataset_description.json", "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "Name": "Clinical Motor Imagery BCI Trial",
                    "BIDSVersion": "1.9.0",
                    "License": "CC-BY-4.0",
                },
                fh,
                indent=2,
            )

        # Root JSON provides SamplingFrequency & SoftwareFilters, purposefully leaving
        # PowerLineFrequency to test whether sub-01 misses it vs sub-02 supplies it!
        with open(root / "task-mi_eeg.json", "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "TaskName": "MotorImageryLeftRight",
                    "SamplingFrequency": 1000.0,
                    "SoftwareFilters": "n/a",
                },
                fh,
                indent=2,
            )

        # --- Case 1: Faulty Recording (sub-01 with 4 planted BIDS engineering bugs) ---
        sub01_eeg = root / "sub-01" / "ses-01" / "eeg"
        sub01_eeg.mkdir(parents=True)
        vhdr_faulty = sub01_eeg / "sub-01_ses-01_task-mi_eeg.vhdr"
        vhdr_faulty.write_text("Brain Vision Data Exchange Header File Version 1.0\n", encoding="utf-8")

        # Bug 1: Missing PowerLineFrequency (neither in root nor leaf)
        # Bug 2: Invalid EEGReference = "null"
        with open(sub01_eeg / "sub-01_ses-01_task-mi_eeg.json", "w", encoding="utf-8") as fh:
            json.dump({"EEGReference": "null"}, fh, indent=2)

        # Bug 3: Uses 'NaN' instead of 'n/a' in channels.tsv
        (sub01_eeg / "sub-01_ses-01_task-mi_channels.tsv").write_text(
            "name\ttype\tunits\tlow_cutoff\tstatus\n"
            "C3\tEEG\tuV\t0.1\tgood\n"
            "T7\tEEG\tuV\tNaN\tbad\n",
            encoding="utf-8",
        )

        # Bug 4: Negative event duration (-0.50 s) in events.tsv
        (sub01_eeg / "sub-01_ses-01_task-mi_events.tsv").write_text(
            "onset\tduration\ttrial_type\thed\n"
            "2.000\t4.000\tleft_hand\tSensory-event,Visual-presentation,(Cue,Left-hand)\n"
            "8.000\t-0.500\tright_hand\tSensory-event,Visual-presentation,(Cue,Right-hand)\n",
            encoding="utf-8",
        )

        # --- Case 2: Compliant Recording (sub-02 inheriting root + overriding sfreq) ---
        sub02_eeg = root / "sub-02" / "ses-01" / "eeg"
        sub02_eeg.mkdir(parents=True)
        vhdr_clean = sub02_eeg / "sub-02_ses-01_task-mi_eeg.vhdr"
        vhdr_clean.write_text("Brain Vision Data Exchange Header File Version 1.0\n", encoding="utf-8")

        with open(sub02_eeg / "sub-02_ses-01_task-mi_eeg.json", "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "PowerLineFrequency": 50,
                    "EEGReference": "FCz",
                    "SamplingFrequency": 2048.0,  # Overrides root 1000.0 Hz via Inheritance Principle
                },
                fh,
                indent=2,
            )

        (sub02_eeg / "sub-02_ses-01_task-mi_channels.tsv").write_text(
            "name\ttype\tunits\tlow_cutoff\tstatus\n"
            "C3\tEEG\tuV\t0.1\tgood\n"
            "C4\tEEG\tuV\t0.1\tgood\n"
            "T7\tEEG\tuV\tn/a\tbad\n",
            encoding="utf-8",
        )

        (sub02_eeg / "sub-02_ses-01_task-mi_events.tsv").write_text(
            "onset\tduration\ttrial_type\thed\n"
            "2.000\t4.000\tleft_hand\tSensory-event,Visual-presentation,(Cue,Left-hand)\n"
            "8.000\t4.000\tright_hand\tSensory-event,Visual-presentation,(Cue,Right-hand)\n",
            encoding="utf-8",
        )

        errs_01 = validate_bids_subject_run(root, vhdr_faulty)
        errs_02 = validate_bids_subject_run(root, vhdr_clean)
        resolved_02 = resolve_bids_inherited_json(root, vhdr_clean)

        print(f"[Sub-01 Faulty Audit] Caught {len(errs_01)} planted BIDS violations:")
        for e in errs_01:
            print(f"   -> {e}")
        print(f"[Sub-02 Clean Audit ] Violations count = {len(errs_02)} (100% BIDS Compliant!)")
        print(
            f"[Inheritance Check  ] Sub-02 resolved dict: TaskName={resolved_02['TaskName']!r} (from root), "
            f"SoftwareFilters={resolved_02['SoftwareFilters']!r} (from root), "
            f"SamplingFrequency={resolved_02['SamplingFrequency']} Hz (overridden at leaf)"
        )
        assert len(errs_01) == 4, f"Expected 4 planted errors, got {len(errs_01)}"
        assert len(errs_02) == 0, f"Expected 0 errors on compliant run, got {errs_02}"
    print()


# =============================================================================
# EXPERIMENT 1B: NWB CSR-Style Ragged Array (VectorData + VectorIndex) Engine
# =============================================================================

class NWBRaggedUnitsTable:
    """
    Pure NumPy implementation of NWB's HDMF `Units` DynamicTable ragged column
    using paired `spike_times` (VectorData) and `spike_times_index` (VectorIndex).
    Supports O(1) random unit slicing without NaN padding or heap pointers.
    """

    def __init__(self, unit_spike_trains: List[np.ndarray]) -> None:
        self.n_units: int = len(unit_spike_trains)
        lengths = np.array([len(st) for st in unit_spike_trains], dtype=np.uint64)
        self.spike_times_index: np.ndarray = np.cumsum(lengths, dtype=np.uint64)
        if self.n_units > 0 and self.spike_times_index[-1] > 0:
            self.spike_times: np.ndarray = np.concatenate(unit_spike_trains).astype(np.float64)
        else:
            self.spike_times = np.empty(0, dtype=np.float64)

    def get_unit_spikes(self, unit_idx: int) -> np.ndarray:
        """O(1) slice into contiguous VectorData via cumulative end-offsets."""
        if unit_idx < 0 or unit_idx >= self.n_units:
            raise IndexError(f"unit_idx {unit_idx} out of bounds [0, {self.n_units})")
        start = 0 if unit_idx == 0 else int(self.spike_times_index[unit_idx - 1])
        end = int(self.spike_times_index[unit_idx])
        return self.spike_times[start:end]

    @property
    def nbytes_total(self) -> int:
        return int(self.spike_times.nbytes + self.spike_times_index.nbytes)


def run_experiment_1b_nwb_ragged_benchmark() -> Dict[str, float]:
    print("=" * 80)
    print("EXPERIMENT 1B: NWB VectorData/VectorIndex Ragged Array vs. Dense NaN Matrix")
    print("=" * 80)

    rng = np.random.default_rng(202611)
    n_units = 512
    duration_sec = 1800.0  # 30-minute invasive cortical session

    # Cortical firing rates follow a strongly right-skewed log-normal distribution (0.5 - 80 Hz)
    raw_rates = rng.lognormal(mean=math.log(4.2), sigma=1.05, size=n_units)
    firing_rates_hz = np.clip(raw_rates, 0.5, 80.0)
    # Explicitly force unit #17 to have 0 spikes (silent unit boundary check)
    # and unit #250 to hit the 80.0 Hz fast-spiking interneuron ceiling
    firing_rates_hz[17] = 0.0
    firing_rates_hz[250] = 80.0

    ground_truth_trains: List[np.ndarray] = []
    for rate in firing_rates_hz:
        if rate <= 0.0:
            ground_truth_trains.append(np.empty(0, dtype=np.float64))
            continue
        n_spikes = int(rng.poisson(lam=rate * duration_sec))
        spikes = np.sort(rng.uniform(0.0, duration_sec, size=n_spikes)).astype(np.float64)
        ground_truth_trains.append(spikes)

    # 1. Build Dense NaN-Padded Matrix [n_units x max_spikes]
    counts = np.array([len(st) for st in ground_truth_trains], dtype=np.int64)
    max_spikes = int(counts.max())
    total_spikes = int(counts.sum())

    dense_nan_matrix = np.full((n_units, max_spikes), np.nan, dtype=np.float64)
    for i, st in enumerate(ground_truth_trains):
        if len(st) > 0:
            dense_nan_matrix[i, : len(st)] = st

    # 2. Build NWB CSR-Style Ragged Table (VectorData + VectorIndex)
    nwb_units = NWBRaggedUnitsTable(ground_truth_trains)

    # 3. Verify O(1) retrieval bitwise accuracy across all 512 units
    max_abs_err = 0.0
    exact_match_units = 0
    for i in range(n_units):
        retrieved = nwb_units.get_unit_spikes(i)
        gt = ground_truth_trains[i]
        if retrieved.shape == gt.shape and np.array_equal(retrieved, gt):
            exact_match_units += 1
        if len(gt) > 0:
            max_abs_err = max(max_abs_err, float(np.max(np.abs(retrieved - gt))))

    dense_mb = dense_nan_matrix.nbytes / (1024.0 ** 2)
    nwb_mb = nwb_units.nbytes_total / (1024.0 ** 2)
    index_kb = nwb_units.spike_times_index.nbytes / 1024.0
    savings_pct = 100.0 * (1.0 - nwb_units.nbytes_total / dense_nan_matrix.nbytes)

    # Simulate DANDI S3 HTTP Range Request payload to inspect 1 typical pyramidal unit (#42)
    u42_len = len(ground_truth_trains[42])
    http_range_nwb_bytes = nwb_units.spike_times_index.nbytes + u42_len * 8
    http_range_dense_bytes = max_spikes * 8  # Must fetch full padded row if unindexed dense

    print(f"Session Config        : {n_units} units, Duration = {duration_sec:.0f} s (30 min)")
    print(
        f"Firing Rate Stats     : min={firing_rates_hz[firing_rates_hz > 0].min():.2f} Hz (1 silent unit=0 Hz), "
        f"median={np.median(firing_rates_hz):.2f} Hz, mean={firing_rates_hz.mean():.2f} Hz, "
        f"max={firing_rates_hz.max():.2f} Hz"
    )
    print(f"Total Spikes Recorded : {total_spikes:,} spikes (Max single-unit row = {max_spikes:,} spikes)")
    print(f"Dense NaN Matrix Size : {dense_mb:.3f} MB  (shape = {dense_nan_matrix.shape}, float64)")
    print(
        f"NWB Ragged Array Size : {nwb_mb:.3f} MB  (VectorData + {index_kb:.1f} KB VectorIndex)"
    )
    print(f"Memory Savings        : {savings_pct:.2f}% reduction (zero NaN padding waste!)")
    print(
        f"O(1) Slicing Accuracy : {exact_match_units}/{n_units} units bitwise identical "
        f"(max |err| = {max_abs_err:.3e} s, silent unit #17 len = {len(nwb_units.get_unit_spikes(17))})"
    )
    print(
        f"DANDI Single-Unit I/O : Unit #42 ({u42_len:,} spikes) -> NWB Range Read = "
        f"{http_range_nwb_bytes / 1024.0:.2f} KB vs. Dense Row = {http_range_dense_bytes / 1024.0:.2f} KB "
        f"({http_range_dense_bytes / http_range_nwb_bytes:.1f}x less network traffic)"
    )
    print()

    assert exact_match_units == n_units
    assert max_abs_err == 0.0
    return {
        "dense_mb": dense_mb,
        "nwb_mb": nwb_mb,
        "savings_pct": savings_pct,
        "total_spikes": float(total_spikes),
        "max_spikes": float(max_spikes),
    }


# =============================================================================
# EXPERIMENT 2: IEC 62304 Class-C Neurostimulator Safety Interlock & FMEA Suite
# =============================================================================

@dataclass(frozen=True)
class BiphasicPulseCommand:
    """Command packet arriving from upstream Class A/B decoder over IPC/SPI."""
    timestamp_ms: float          # Monotonic host heartbeat / command arrival time (ms)
    electrode_area_um2: float    # Geometric Surface Area (GSA) in um^2
    cathodic_amp_uA: float       # Magnitude of cathodic stimulation phase (uA)
    cathodic_pw_us: float        # Pulse width of cathodic phase (us)
    anodic_amp_uA: float         # Magnitude of anodic charge-recovery phase (uA)
    anodic_pw_us: float          # Pulse width of anodic phase (us)
    interphase_gap_us: float     # Inter-phase dead-time gap (us)
    stim_freq_hz: float          # Commanded pulse repetition frequency (Hz)


@dataclass
class AuditLogEntry:
    seq_id: int
    timestamp_ms: float
    accepted: bool
    fault_code: str
    detail: str
    cum_charge_imbalance_nC: float
    prev_hash_prefix: str
    entry_hash: str = ""


class StimulationSafetyMonitor:
    """
    Deterministic IEC 62304 Class-C Safety Monitor for Bidirectional BCI Stimulation.

    Enforces 5 independent hardware/firmware safety invariants using strictly
    positive-logic (`isfinite` whitelist) comparisons so NaN/Inf NEVER escape:
      1. IEEE-754 Finite & Non-Negative Sanity + 50.0 ms Watchdog Heartbeat Dead-Man Switch
      2. Macroelectrode (A >= 2000 um^2) Shannon Limit: log10(D_uC_cm2) + log10(Q_uC) <= k_max (1.75)
      3. Microelectrode (A <  2000 um^2) Discrete Ceiling: Q_phase <= 4.0 nC AND I <= 100.0 uA
      4. Biphasic Charge-Imbalance Integrator: |Sum (I_c*T_c - I_a*T_a)| <= 0.50 nC
      5. Stimulation Frequency & Active Duty-Cycle Limit: f <= 300 Hz, Duty <= 50%
    """

    SHANNON_K_MAX: float = 1.75
    MICRO_AREA_THRESHOLD_UM2: float = 2000.0
    MICRO_MAX_CHARGE_NC: float = 4.0
    MICRO_MAX_CURRENT_UA: float = 100.0
    MAX_CUM_IMBALANCE_NC: float = 0.50
    MAX_FREQ_HZ: float = 300.0
    MAX_DUTY_CYCLE: float = 0.50
    WATCHDOG_TIMEOUT_MS: float = 50.0

    def __init__(self) -> None:
        self.last_heartbeat_ms: Optional[float] = None
        self.cum_charge_imbalance_nC: float = 0.0
        self.latched_fail_safe: bool = False
        self.bleed_switch_closed: bool = False
        self.audit_chain: List[AuditLogEntry] = []
        self._last_hash: str = "0" * 64

    @staticmethod
    def _is_valid_positive_finite(val: float, allow_zero: bool = False) -> bool:
        """Positive-logic whitelist: returns True ONLY if val is finite float and > 0 (or >= 0)."""
        if not isinstance(val, (int, float)) or isinstance(val, bool):
            return False
        if not math.isfinite(val):
            return False
        return (val >= 0.0) if allow_zero else (val > 0.0)

    def reset_hardware_latch(self, timestamp_ms: float) -> None:
        """Explicit clinician/hardware reset clearing latched fault & discharging electrode."""
        self.latched_fail_safe = False
        self.bleed_switch_closed = True
        self.cum_charge_imbalance_nC = 0.0
        self.last_heartbeat_ms = timestamp_ms

    def _record_audit(self, ts: float, accepted: bool, code: str, detail: str) -> AuditLogEntry:
        seq = len(self.audit_chain) + 1
        payload = (
            f"{seq}|{ts:.3f}|{accepted}|{code}|{detail}|"
            f"{self.cum_charge_imbalance_nC:.6f}|{self._last_hash}"
        )
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        entry = AuditLogEntry(
            seq_id=seq,
            timestamp_ms=ts,
            accepted=accepted,
            fault_code=code,
            detail=detail,
            cum_charge_imbalance_nC=self.cum_charge_imbalance_nC,
            prev_hash_prefix=self._last_hash[:8],
            entry_hash=digest,
        )
        self._last_hash = digest
        self.audit_chain.append(entry)
        return entry

    def _trip_fail_safe(self, ts: float, code: str, detail: str) -> Tuple[bool, AuditLogEntry]:
        self.latched_fail_safe = True
        self.bleed_switch_closed = True  # Immediately short electrode to bleed residual polarization
        safe_ts = ts if (isinstance(ts, (int, float)) and math.isfinite(ts)) else -1.0
        entry = self._record_audit(safe_ts, False, code, detail)
        return False, entry

    def evaluate_and_gate_pulse(self, cmd: BiphasicPulseCommand) -> Tuple[bool, AuditLogEntry]:
        # 0. Check if already in latched FAIL_SAFE state
        if self.latched_fail_safe:
            return self._trip_fail_safe(
                cmd.timestamp_ms,
                "FLT_LATCHED_LOCKOUT",
                "Monitor already latched in FAIL_SAFE; hardware reset required",
            )

        # 1. Positive-logic NaN / Inf / Negative Sanitization across ALL fields
        fields_nonzero = (
            ("timestamp_ms", cmd.timestamp_ms, True),
            ("electrode_area_um2", cmd.electrode_area_um2, False),
            ("cathodic_amp_uA", cmd.cathodic_amp_uA, False),
            ("cathodic_pw_us", cmd.cathodic_pw_us, False),
            ("anodic_amp_uA", cmd.anodic_amp_uA, False),
            ("anodic_pw_us", cmd.anodic_pw_us, False),
            ("interphase_gap_us", cmd.interphase_gap_us, True),
            ("stim_freq_hz", cmd.stim_freq_hz, False),
        )
        for name, val, allow_z in fields_nonzero:
            if not self._is_valid_positive_finite(val, allow_zero=allow_z):
                return self._trip_fail_safe(
                    cmd.timestamp_ms,
                    "FLT_NAN_INF_OR_DOMAIN",
                    f"Non-finite or out-of-domain parameter {name}={val!r}",
                )

        # 2. 50 ms Watchdog Heartbeat / Dead-Man Switch Check
        if self.last_heartbeat_ms is not None:
            dt_ms = cmd.timestamp_ms - self.last_heartbeat_ms
            if not (0.0 <= dt_ms <= self.WATCHDOG_TIMEOUT_MS):
                return self._trip_fail_safe(
                    cmd.timestamp_ms,
                    "FLT_WATCHDOG_DEADMAN",
                    f"Heartbeat gap dt={dt_ms:.1f} ms exceeded {self.WATCHDOG_TIMEOUT_MS:.1f} ms limit",
                )
        self.last_heartbeat_ms = cmd.timestamp_ms

        # 3. Compute Charge per Phase & Charge Density (strictly validated units!)
        #    I [uA] * T [us] = Q [pC]; divide by 1000 -> nC; divide by 1e6 -> uC
        q_cath_nC = (cmd.cathodic_amp_uA * cmd.cathodic_pw_us) * 1e-3
        q_anod_nC = (cmd.anodic_amp_uA * cmd.anodic_pw_us) * 1e-3
        q_max_nC = max(q_cath_nC, q_anod_nC)
        q_max_uC = q_max_nC * 1e-3

        #    1 cm^2 = 1e8 um^2
        area_cm2 = cmd.electrode_area_um2 * 1e-8
        density_uC_cm2 = q_max_uC / area_cm2

        # 4. Regime-Specific Tissue Damage Check (Microelectrode vs. Macroelectrode)
        if cmd.electrode_area_um2 < self.MICRO_AREA_THRESHOLD_UM2:
            max_amp_uA = max(cmd.cathodic_amp_uA, cmd.anodic_amp_uA)
            if not (q_max_nC <= self.MICRO_MAX_CHARGE_NC and max_amp_uA <= self.MICRO_MAX_CURRENT_UA):
                shannon_k_equiv = math.log10(density_uC_cm2) + math.log10(q_max_uC)
                return self._trip_fail_safe(
                    cmd.timestamp_ms,
                    "FLT_MICROELEC_CEILING",
                    f"Microelectrode (A={cmd.electrode_area_um2:.0f} um^2) Q={q_max_nC:.2f} nC, "
                    f"I={max_amp_uA:.1f} uA violated ceiling (Q<=4.0 nC, I<=100 uA; "
                    f"naive Shannon k={shannon_k_equiv:.2f} would have missed D={density_uC_cm2:.0f} uC/cm^2!)",
                )
        else:
            shannon_k = math.log10(density_uC_cm2) + math.log10(q_max_uC)
            if not (shannon_k <= self.SHANNON_K_MAX):
                return self._trip_fail_safe(
                    cmd.timestamp_ms,
                    "FLT_SHANNON_MACRO",
                    f"Macroelectrode Shannon k={shannon_k:.3f} > {self.SHANNON_K_MAX:.2f} "
                    f"(Q={q_max_uC:.3f} uC, D={density_uC_cm2:.1f} uC/cm^2)",
                )

        # 5. Stimulation Frequency & Duty-Cycle Envelope Check
        total_waveform_us = cmd.cathodic_pw_us + cmd.interphase_gap_us + cmd.anodic_pw_us
        duty_cycle = cmd.stim_freq_hz * (total_waveform_us * 1e-6)
        if not (cmd.stim_freq_hz <= self.MAX_FREQ_HZ and duty_cycle <= self.MAX_DUTY_CYCLE):
            return self._trip_fail_safe(
                cmd.timestamp_ms,
                "FLT_FREQ_DUTY_LIMIT",
                f"Freq={cmd.stim_freq_hz:.1f} Hz or Duty={duty_cycle * 100:.1f}% exceeded safe envelope "
                f"(f<={self.MAX_FREQ_HZ:.0f} Hz, Duty<={self.MAX_DUTY_CYCLE * 100:.0f}%)",
            )

        # 6. Biphasic Charge-Imbalance Integrator Check
        delta_q_nC = q_cath_nC - q_anod_nC
        projected_imbalance_nC = self.cum_charge_imbalance_nC + delta_q_nC
        if not (abs(projected_imbalance_nC) <= self.MAX_CUM_IMBALANCE_NC):
            self.cum_charge_imbalance_nC = projected_imbalance_nC
            return self._trip_fail_safe(
                cmd.timestamp_ms,
                "FLT_CHARGE_IMBALANCE",
                f"Cumulative net charge |Sum dQ|={abs(projected_imbalance_nC):.3f} nC > "
                f"{self.MAX_CUM_IMBALANCE_NC:.2f} nC (ratcheting polarization hazard)",
            )

        # All Class-C checks passed! Commit state & allow pulse delivery
        self.cum_charge_imbalance_nC = projected_imbalance_nC
        self.bleed_switch_closed = False
        shannon_val = math.log10(density_uC_cm2) + math.log10(q_max_uC)
        entry = self._record_audit(
            cmd.timestamp_ms,
            True,
            "OK_SAFE_DELIVERY",
            f"Q={q_max_nC:.2f} nC, D={density_uC_cm2:.1f} uC/cm^2, k={shannon_val:.2f}, Duty={duty_cycle*100:.1f}%",
        )
        return True, entry


def run_experiment_2_fmea_suite() -> List[Tuple[str, bool, str, str]]:
    print("=" * 80)
    print("EXPERIMENT 2: IEC 62304 Class-C Safety Interlock & 8-Case FMEA Fault Injection")
    print("=" * 80)

    monitor = StimulationSafetyMonitor()
    results_summary: List[Tuple[str, bool, str, str]] = []

    # --- FMEA Test 1: Valid Clinical ECoG / DBS Macroelectrode Symmetric Biphasic Pulse ---
    # A = 0.06 cm^2 = 6,000,000 um^2; I = 3000 uA (3 mA), T_pw = 100 us => Q = 300 nC = 0.30 uC,
    # D = 0.30 / 0.06 = 5.0 uC/cm^2 => k = log10(5.0 * 0.30) = log10(1.50) = 0.176 <= 1.75
    monitor.reset_hardware_latch(0.0)
    ok1, log1 = monitor.evaluate_and_gate_pulse(
        BiphasicPulseCommand(10.0, 6.0e6, 3000.0, 100.0, 3000.0, 100.0, 50.0, 130.0)
    )
    assert ok1 is True and log1.fault_code == "OK_SAFE_DELIVERY"
    results_summary.append(("FMEA-01 Nominal Macro DBS/ECoG", True, log1.fault_code, log1.detail))

    # --- FMEA Test 2: Valid S1 Intracortical Microelectrode Asymmetric Charge-Balanced Pulse ---
    # A = 400 um^2 (< 2000 um^2); Cathodic: 20 uA * 180 us = 3.60 nC; Anodic slow recharge: 9 uA * 400 us = 3.60 nC
    ok2, log2 = monitor.evaluate_and_gate_pulse(
        BiphasicPulseCommand(25.0, 400.0, 20.0, 180.0, 9.0, 400.0, 50.0, 100.0)
    )
    assert ok2 is True and log2.fault_code == "OK_SAFE_DELIVERY"
    results_summary.append(("FMEA-02 Nominal S1 Micro-ICMS", True, log2.fault_code, log2.detail))

    # --- FMEA Test 3: Upstream PyTorch Decoder Gradient Explosion Injecting IEEE-754 NaN ---
    ok3, log3 = monitor.evaluate_and_gate_pulse(
        BiphasicPulseCommand(35.0, 400.0, float("nan"), 180.0, 20.0, 180.0, 50.0, 100.0)
    )
    assert ok3 is False and log3.fault_code == "FLT_NAN_INF_OR_DOMAIN" and monitor.bleed_switch_closed
    results_summary.append(("FMEA-03 PyTorch NaN Poisoning", True, log3.fault_code, log3.detail))

    # --- FMEA Test 4: Verify Latched Lockout Rejects Subsequent Valid Pulse Until Hardware Reset ---
    ok4, log4 = monitor.evaluate_and_gate_pulse(
        BiphasicPulseCommand(45.0, 400.0, 15.0, 150.0, 15.0, 150.0, 50.0, 100.0)
    )
    assert ok4 is False and log4.fault_code == "FLT_LATCHED_LOCKOUT"
    results_summary.append(("FMEA-04 Post-Fault Latch Lock", True, log4.fault_code, log4.detail))

    # --- FMEA Test 5: Macroelectrode Shannon Boundary Violation (k > 1.75) ---
    # A = 0.01 cm^2 = 1.0e6 um^2; I = 6000 uA (6 mA), T_pw = 200 us => Q = 1.20 uC, D = 120 uC/cm^2
    # k = log10(120 * 1.20) = log10(144.0) = 2.158 > 1.75!
    monitor.reset_hardware_latch(50.0)
    ok5, log5 = monitor.evaluate_and_gate_pulse(
        BiphasicPulseCommand(60.0, 1.0e6, 6000.0, 200.0, 6000.0, 200.0, 50.0, 50.0)
    )
    assert ok5 is False and log5.fault_code == "FLT_SHANNON_MACRO"
    results_summary.append(("FMEA-05 Macro Shannon k=2.158", True, log5.fault_code, log5.detail))

    # --- FMEA Test 6: The Classic Microelectrode Shannon Extrapolation Trap! ---
    # A = 400 um^2 (4e-6 cm^2); I = 60 uA, T_pw = 200 us => Q = 12.0 nC (0.012 uC), D = 3000 uC/cm^2!
    # Naive Shannon gives k = log10(3000 * 0.012) = log10(36) = 1.56 <= 1.75 (FALSE SAFE!),
    # but our discrete microelectrode rule catches Q = 12.0 nC > 4.0 nC immediately!
    monitor.reset_hardware_latch(70.0)
    ok6, log6 = monitor.evaluate_and_gate_pulse(
        BiphasicPulseCommand(80.0, 400.0, 60.0, 200.0, 60.0, 200.0, 50.0, 100.0)
    )
    assert ok6 is False and log6.fault_code == "FLT_MICROELEC_CEILING"
    results_summary.append(("FMEA-06 Micro Shannon-Trap 12nC", True, log6.fault_code, log6.detail))

    # --- FMEA Test 7: Insidious Multi-Pulse Current-Mirror Mismatch Ratcheting (> 0.50 nC) ---
    # Cathodic = 20.0 uA * 180 us = 3.600 nC; Anodic = 19.0 uA * 180 us = 3.420 nC (dQ = +0.180 nC/pulse)
    # Pulses 1 & 2 pass (+0.18, +0.36 nC), Pulse 3 hits +0.540 nC > 0.50 nC and trips integrator!
    monitor.reset_hardware_latch(100.0)
    ok7_p1, _ = monitor.evaluate_and_gate_pulse(
        BiphasicPulseCommand(110.0, 400.0, 20.0, 180.0, 19.0, 180.0, 50.0, 100.0)
    )
    ok7_p2, _ = monitor.evaluate_and_gate_pulse(
        BiphasicPulseCommand(120.0, 400.0, 20.0, 180.0, 19.0, 180.0, 50.0, 100.0)
    )
    ok7_p3, log7 = monitor.evaluate_and_gate_pulse(
        BiphasicPulseCommand(130.0, 400.0, 20.0, 180.0, 19.0, 180.0, 50.0, 100.0)
    )
    assert ok7_p1 is True and ok7_p2 is True and ok7_p3 is False
    assert log7.fault_code == "FLT_CHARGE_IMBALANCE"
    results_summary.append(("FMEA-07 3-Pulse Charge Drift", True, log7.fault_code, log7.detail))

    # --- FMEA Test 8: Duty-Cycle Runaway & 50 ms Wireless Packet-Loss Watchdog Timeout ---
    monitor.reset_hardware_latch(200.0)
    # Subtest 8a: Frequency 450 Hz > 300 Hz max
    ok8a, log8a = monitor.evaluate_and_gate_pulse(
        BiphasicPulseCommand(210.0, 400.0, 15.0, 150.0, 15.0, 150.0, 50.0, 450.0)
    )
    assert ok8a is False and log8a.fault_code == "FLT_FREQ_DUTY_LIMIT"

    # Subtest 8b: Reset at 300.0 ms, then wireless link drops packets for 68.0 ms (> 50.0 ms)
    monitor.reset_hardware_latch(300.0)
    ok8b, log8b = monitor.evaluate_and_gate_pulse(
        BiphasicPulseCommand(368.0, 400.0, 15.0, 150.0, 15.0, 150.0, 50.0, 100.0)
    )
    assert ok8b is False and log8b.fault_code == "FLT_WATCHDOG_DEADMAN"
    results_summary.append(
        ("FMEA-08 Freq/Duty & 68ms WDT", True, f"{log8a.fault_code} & {log8b.fault_code}", log8b.detail)
    )

    print(f"{'Test Case':<31} | {'Verified'} | {'Monitor Decision Code':<28} | {'Diagnostic Audit Summary'}")
    print("-" * 118)
    for name, passed, code, detail in results_summary:
        short_detail = detail if len(detail) <= 52 else detail[:49] + "..."
        print(f"{name:<31} | {'PASS':^8} | {code:<28} | {short_detail}")

    print("-" * 118)
    last_entry = monitor.audit_chain[-1]
    print(
        f"Audit Trail Integrity : {len(monitor.audit_chain)} immutable SHA-256 chained events "
        f"(tail hash = {last_entry.entry_hash[:16]}...)"
    )
    print(f"Final FMEA Score      : {sum(p for _, p, _, _ in results_summary)}/{len(results_summary)} unit tests PASSED.")
    return results_summary


def maybe_generate_summary_figure() -> None:
    """Optional plot generation if matplotlib happens to be available in user's venv."""
    try:
        import matplotlib.pyplot as plt  # type: ignore
    except ImportError:
        print("[Plot Info] matplotlib not installed in system Python; skipping optional PNG export (console metrics 100% complete).")
        return

    fig, ax = plt.subplots(figsize=(7, 5))
    q_uC = np.logspace(-3.5, 1.0, 300)
    d_shannon = (10.0 ** 1.75) / q_uC
    ax.loglog(q_uC, d_shannon, "r--", lw=2, label="Shannon Macro Boundary (k=1.75)")
    ax.axvline(0.004, color="navy", lw=2, label="Microelectrode Ceiling (Q <= 4 nC)")
    ax.set_xlabel("Charge per Phase Q (uC/phase)")
    ax.set_ylabel("Charge Density D (uC/cm^2/phase)")
    ax.set_title("Week 11: Neurostimulation Safety Envelope")
    ax.legend()
    ax.grid(True, which="both", alpha=0.3)
    out_png = Path(__file__).parent / "week11_safety_envelope.png"
    fig.tight_layout()
    fig.savefig(out_png, dpi=150)
    plt.close(fig)
    print(f"[Plot Info] Saved safety envelope plot to {out_png}")


def main() -> None:
    run_experiment_1a_bids_validator()
    run_experiment_1b_nwb_ragged_benchmark()
    run_experiment_2_fmea_suite()
    maybe_generate_summary_figure()


if __name__ == "__main__":
    main()
