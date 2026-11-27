#!/usr/bin/env bash
# ==============================================================================
# Local-Only Git Subtree Mirror Builder for BCI-Research
#
# Keeps the monorepo (`BCI-Research`) 100% intact as Single Source of Truth while
# splitting the two speech-BCI projects into standalone root-level local branches:
#   1. Project_NeuroVocal_Stream -> branch `subtree/neurovocal-stream`
#   2. Project_NeuroFlow_Voice   -> branch `subtree/neuroflow-voice`
#
# SAFETY GUARANTEE: By default this script performs ZERO network/remote operations
# and NEVER pushes to any remote repository.
# ==============================================================================
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"

echo "=== [1/3] Running Monorepo & Standalone Hygiene Verifiers ==="
python3 scripts/verify_repo.py --skip-labs
python3 Project_NeuroVocal_Stream/scripts/verify_project.py
python3 Project_NeuroFlow_Voice/scripts/verify_project.py

if [[ -n "$(git status --porcelain)" ]]; then
    echo ""
    echo "[WARN] Working tree has uncommitted changes; git subtree split operates on committed HEAD."
    echo "       Commit changes on 'main' first so the split branches include your latest files."
fi

echo ""
echo "=== [2/3] Splitting Standalone Local Subtree Branches (Zero Remote Push) ==="

if git show-ref --verify --quiet refs/heads/subtree/neurovocal-stream; then
    git branch -D subtree/neurovocal-stream >/dev/null
fi
NV_SHA="$(git subtree split --prefix=Project_NeuroVocal_Stream -b subtree/neurovocal-stream)"
echo "[OK] subtree/neurovocal-stream -> ${NV_SHA}"

if git ls-tree -d HEAD Project_NeuroFlow_Voice | grep -q "Project_NeuroFlow_Voice"; then
    if git show-ref --verify --quiet refs/heads/subtree/neuroflow-voice; then
        git branch -D subtree/neuroflow-voice >/dev/null
    fi
    NF_SHA="$(git subtree split --prefix=Project_NeuroFlow_Voice -b subtree/neuroflow-voice)"
    echo "[OK] subtree/neuroflow-voice   -> ${NF_SHA}"
else
    echo "[SKIP] Project_NeuroFlow_Voice is not yet committed in HEAD; commit on main first."
fi

echo ""
echo "=== [3/3] Standalone Branch Root Layouts ==="
for br in subtree/neurovocal-stream subtree/neuroflow-voice; do
    if git show-ref --verify --quiet "refs/heads/${br}"; then
        echo "--- ${br} ---"
        git ls-tree --name-only "${br}" | sed 's/^/  /'
    fi
done

echo ""
echo "[READY] Local subtree branches updated (no remote push executed)."
echo "When you later wish to push manually to standalone GitHub mirror repos:"
echo "  git remote add neurovocal https://github.com/INNVATION1/NeuroChimera-Stream.git"
echo "  git remote add neuroflow  https://github.com/INNVATION1/NeuroFlow-Voice.git"
echo "  git push neurovocal subtree/neurovocal-stream:main"
echo "  git push neuroflow  subtree/neuroflow-voice:main"
