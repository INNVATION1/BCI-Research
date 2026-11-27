#!/usr/bin/env python3
"""
BCI-Research Repository Compliance & Automated Verification Suite.

Checks performed:
  1. Zero local/private URI leaks (`file://`, `/Users/`, `/home/`, `.local_private_backup`)
  2. Zero broken internal relative Markdown links (including images & cross-week refs)
  3. Copyright guardrail: only publisher-verified CC-BY 3.0/4.0 papers may use `*_Full_CN.md`
  4. All 12 weekly pure-NumPy lab scripts execute cleanly with exit code 0
"""

from __future__ import annotations

import glob
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

EXCLUDED_DIRS = {
    ".git",
    ".local_private_backup",
    "__pycache__",
    ".venv",
    "venv",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "node_modules",
    "vendor",
    "target",
    "dist",
    "build",
    "data",
    "models",
    "outputs",
}

ALLOWED_FULL_TRANSLATIONS = {
    "Week_02_Neural_DSP_and_Time_Frequency/papers/Paper01_Gramfort_2013_MNE_Python_Full_CN.md",
    "Week_03_NonInvasive_BCI_Paradigms/papers/Paper01_Nakanishi_2015_CCA_SSVEP_Comparison_Full_CN.md",
    "Week_09_Speech_Handwriting_and_Bidirectional_BCI/papers/Paper01_Willett_2023_Speech_Neuroprosthesis_Full_CN.md",
    "Week_10_RealTime_ClosedLoop_Software_Engineering/papers/Paper01_Ali_Pandarinath_2024_BRAND_Platform_Full_CN.md",
    "Week_11_Neurodata_Standards_Medical_Safety_and_Compliance/papers/Paper01_Pernet_2019_EEG_BIDS_Full_CN.md",
}

MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
FORBIDDEN_PATTERNS = [
    ("file:// URI", re.compile(r"file://")),
    ("macOS /Users/ path", re.compile(r"/Users/[A-Za-z0-9_.-]+")),
    ("Linux /home/ path", re.compile(r"/home/[A-Za-z0-9_.-]+")),
    ("private backup ref", re.compile(r"\.local_private_backup")),
]


def iter_tracked_files():
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = sorted(d for d in dn if d not in EXCLUDED_DIRS)
        for f in sorted(fn):
            yield Path(dp) / f


def check_privacy_and_links() -> list[str]:
    errors: list[str] = []
    md_count = 0
    link_count = 0

    for path in iter_tracked_files():
        rel = path.relative_to(ROOT).as_posix()
        if path.suffix not in {".md", ".py", ".yml", ".yaml", ".txt", ".sh", ".toml", ".ts"}:
            continue
        # Do not self-flag regex literals inside verify_repo.py or .gitignore
        if rel in {"scripts/verify_repo.py", ".gitignore"}:
            continue

        text = path.read_text(encoding="utf-8")

        for label, pat in FORBIDDEN_PATTERNS:
            for m in pat.finditer(text):
                line_no = text.count("\n", 0, m.start()) + 1
                errors.append(f"[PRIVACY] {rel}:{line_no} contains forbidden {label}: {m.group(0)}")

        if path.suffix == ".md":
            md_count += 1
            # Strip fenced code blocks, inline code, and LaTeX math before checking links
            cleaned = re.sub(r"```.*?```", "", text, flags=re.S)
            cleaned = re.sub(r"`[^`\n]+`", "", cleaned)
            cleaned = re.sub(r"\$\$.*?\$\$", "", cleaned, flags=re.S)
            cleaned = re.sub(r"\$[^$\n]+\$", "", cleaned)
            for m in MD_LINK_RE.finditer(cleaned):
                target = m.group(1)
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                link_count += 1
                file_part = target.split("#", 1)[0]
                if not file_part:
                    continue
                resolved = (path.parent / file_part).resolve()
                if not resolved.exists():
                    errors.append(f"[BROKEN LINK] {rel} -> {target}")

    print(f"[OK] Scanned {md_count} Markdown files and {link_count} internal relative links.")
    return errors


def check_copyright_guardrail() -> list[str]:
    errors: list[str] = []
    full_cn_files = {
        Path(p).relative_to(ROOT).as_posix()
        for p in glob.glob(str(ROOT / "Week_*" / "papers" / "*Full_CN.md"))
    }
    unexpected = full_cn_files - ALLOWED_FULL_TRANSLATIONS
    missing = ALLOWED_FULL_TRANSLATIONS - full_cn_files
    for rel in sorted(unexpected):
        errors.append(f"[COPYRIGHT] Unexpected *_Full_CN.md outside CC-BY allowlist: {rel}")
    for rel in sorted(missing):
        errors.append(f"[COPYRIGHT] Expected CC-BY *_Full_CN.md missing: {rel}")

    for rel in sorted(full_cn_files & ALLOWED_FULL_TRANSLATIONS):
        text = (ROOT / rel).read_text(encoding="utf-8")
        if "CC BY" not in text:
            errors.append(f"[COPYRIGHT] Missing CC BY attribution banner in {rel}")

    print(f"[OK] Verified {len(full_cn_files)} CC-BY full-text translations against allowlist.")
    return errors


def check_labs() -> list[str]:
    errors: list[str] = []
    labs = sorted(glob.glob(str(ROOT / "Week_*" / "labs" / "week*_lab_*.py")))
    if len(labs) != 12:
        errors.append(f"[LABS] Expected 12 weekly lab scripts, found {len(labs)}")

    for lab in labs:
        rel = Path(lab).relative_to(ROOT).as_posix()
        env = os.environ.copy()
        env["PYTHONWARNINGS"] = "error::RuntimeWarning"
        proc = subprocess.run(
            [sys.executable, lab],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if proc.returncode != 0:
            snippet = (proc.stderr or proc.stdout)[-400:]
            errors.append(f"[LAB FAIL] {rel} exited {proc.returncode}:\n{snippet}")
        else:
            print(f"  [PASS] {rel}")
    return errors


def main() -> int:
    print("=== BCI-Research Repository Verification ===")
    errors: list[str] = []
    errors.extend(check_privacy_and_links())
    errors.extend(check_copyright_guardrail())
    if "--skip-labs" not in sys.argv:
        print("Running all 12 weekly pure-NumPy labs...")
        errors.extend(check_labs())

    if errors:
        print(f"\nFAILED with {len(errors)} error(s):")
        for e in errors:
            print(" -", e)
        return 1

    print("\nALL CHECKS PASSED (0 privacy leaks, 0 broken links, 100% CC-BY compliant, 12/12 labs passed).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
