# Colab GPU + Google Drive 全量百 GB 数据集一键还原与并行复现指南

本指南用于在 **Google Colab GPU（L4 / A100）** 实例中，零重复下载地将已沉淀在 Google Drive（`/content/drive/MyDrive/BCI_Research_Assets/`，原始资产 **`101.34 GB` · `254` 个文件**）的全部公开神经/语音数据集与预训练声码器秒级还原至 Colab 本地高速 NVMe（`/content/`），并**并行运行** `Project_NeuroVocal_Stream` 与 `Project_NeuroFlow_Voice` 的全量复现（含 `T15` 全量 45 Session 扩容与所有中间预处理缓存按数据集分类回写至 Google Drive）。

可以直接在 Google Colab 中打开仓库内置的开箱即用 Notebook：[notebooks/Colab_GPU_Full_Reproduction.ipynb](../notebooks/Colab_GPU_Full_Reproduction.ipynb)，或按下方脚本说明一键执行。

---

## 一、Google Drive 云端统一资产与预处理分类布局（`BCI_Research_Assets`）

每个公开数据集的**中间预处理产物**均严格归档至各自数据集目录下的 `preprocessed/` 子目录中，与原始数据一一对应、零混杂；模型权重与评测报告统一归档至 `reproduction_runs/`：

| Drive 目录 | 原始资产 / 归档内容 | 对应 `preprocessed/` 中间产物与用途 |
| :--- | :--- | :--- |
| `pretrained_models/` | `piper`、`sparc`、`vocos_mel_24khz`、`kyutai_mimi`、`torchaudio_hub` 与源码快照 | 含可选预编译 Linux `vendor/chimera-linux-x86_64` 原生 CLI 二进制缓存 |
| `raw_datasets/libritts_r/` | `libritts_r_25h_sappi_subset.tar`（`25.002 h` · `225` 说话人）+ 完整归档 | `preprocessed/libritts_r_sappi_d64/`（20 ms MAP 音素对齐 `.npy` memmap + Mimi `64D` SVD 白化基底） |
| `raw_datasets/b2t25_all45/` | `Brain-to-Text '25`（`T15` 256 导）全量 **45 个纵向 Session**（`2023.08–2025.04`） | `preprocessed/b2t25_longitudinal_40plus5/`（`float16` 40+5 分片）、`preprocessed/b2t25_dual_space_v3_s6_d64/`、`preprocessed/neurovocal_6sess/{b2t25_vsmc_8d_cache,lexicon}/`、`preprocessed/neurovocal_45sess/lexicon/` |
| `raw_datasets/dutch_ibids_all10/` | `SingleWordProductionDutch-iBIDS` 全量 **10 位 `3D-sEEG` 受试者**（`sub-01..sub-10`） | `preprocessed/dutch_sparc_cache/`、`preprocessed/sparc_chimera_calibrator/`、`preprocessed/phase3_cross_subject_10seeg/`、`preprocessed/dutch_sub-03_dual_space_d64.npz` |
| `raw_datasets/karaone/` | `karaone_m3_MM15_MM16_extracted.tar` + 全部 14 位受试者 `.tar.bz2` | `preprocessed/karaone_m3_cache/`（M3 `MM15/MM16` 50 Hz SPARC 对齐缓存） |
| `raw_datasets/t15_brain_to_voice_2025/` | *Nature 2025* 瞬时语音合成数据集（`t15_neural_data.zip` + `control_experiment.zip`） | 供可选扩展复现使用（按需通过 `--unpack-b2v25` 解压） |
| `reproduction_runs/` | 双子仓 Colab GPU 实测 checkpoints 与评测报告 | `{neuroflow, neurovocal_m0_m4, neurovocal_t15_45sess}/{checkpoints, outputs}/` |

> **为什么使用 [stage_colab_drive_assets.py](../scripts/stage_colab_drive_assets.py) 而不是直接指向 Drive 路径计算？**
> 1. **规避 Drive FUSE 小文件卡死**：`LibriTTS-R` 与 `KaraOne` 在 Drive 上以连续 `.tar` 单文件存储，脚本会自动解包至 `/content/` NVMe。
> 2. **断点续跑零重算**：[stage_colab_drive_assets.py](../scripts/stage_colab_drive_assets.py) 启动时默认从各数据集 `preprocessed/` 目录还原已完成特征库，阶段结束后再增量同步回 Drive（`--sync-back-to-drive`）。
> 3. **6-Session 基线与 45-Session 扩容严格隔离**：为 `NeuroVocal` 同时配置 `/content/neurovocal_storage`（`m1_6sess`）与 `/content/neurovocal_storage_45sess`（`full_45sess`），确保 M0–M4 矩阵基准与 45-Session 扩容实验互不污染。

---

## 二、Colab GPU（L4 / A100）全自动并行复现（推荐入口）

在已选择 **GPU 运行时**（**Runtime → Change runtime type → L4 / A100 GPU**）的 Colab 中，直接执行开源一键编排脚本 [colab_reproduce_all.py](../scripts/colab_reproduce_all.py)：

### Step 1：挂载 Google Drive 并验证 GPU

```python
from google.colab import drive
import torch

drive.mount("/content/drive")
assert torch.cuda.is_available(), "请先在 Runtime -> Change runtime type 中切换至 L4 / A100 GPU。"
print(torch.cuda.get_device_name(0), f"{torch.cuda.get_device_properties(0).total_memory / 1e9:.1f} GB")
```

### Step 2：克隆代码并一键引导依赖 + NVMe 还原

```bash
%%bash
set -euo pipefail

if [[ ! -d /content/BCI-Research ]]; then
  git clone https://github.com/INNVATION1/BCI-Research.git /content/BCI-Research
fi

python3 /content/BCI-Research/scripts/colab_reproduce_all.py \
  --drive-root /content/drive/MyDrive/BCI_Research_Assets \
  --dest-root /content \
  --project all \
  --require-cuda \
  --only-bootstrap
```

脚本会自动完成：
1. 安装系统级 `liblsl` 动态库（供 `pylsl` 闭环遥测使用）；
2. 从 Drive 还原 `CHIMERA` 引擎源码并编译原生 `chimera` CLI（若 Drive 已有缓存二进制则秒级复用）；
3. 使用 `--system-site-packages` 轻量虚拟环境直接复用 Colab 原生 CUDA `torch` / `torchaudio`，仅增量补齐 `vocos`、`piper-tts`、`onnxscript`、`cmudict`、`wordfreq`、`pylsl` 等轻依赖；
4. 自动还原数据集与已有的 `preprocessed/` 中间缓存到 `/content/` 本地 NVMe。

### Step 3：双工程 GPU 并行全量复现与 Drive 增量归档

当 GPU 显存 `>= 14 GiB`（如 L4 24 GB / A100 40 GB / A100 80 GB）时，`--parallel auto` 会**并行拉起两条流水线**：
- **Track 1 (`Project_NeuroVocal_Stream`)**：`M0` $\to$ `Stream A (6-sess)` $\to$ `M1` $\to$ `M1.5 P2G` $\to$ `Stream B (Dutch)` $\to$ `M2` $\to$ `M2.5 Rescue (Dutch sub-03/01 + T15 vSMC)` $\to$ `M3 KaraOne 消融` $\to$ `M4 4-Mode 矩阵` $\to$ **`T15 全量 45-Session Stream A + P2G 扩容`**；
- **Track 2 (`Project_NeuroFlow_Voice`)**：`Phase 1 (LibriTTS-R 40 说话人 MeanFlow)` $\to$ `Phase 2 (45-Session 纵向 SSL + 漂移校准 + S1/S2)` $\to$ `Route 1 (v3 韵律/词束 LM/LoRA TTA)` $\to$ `Phase 3 (11 被试 3D Perceiver)` $\to$ `v1 基线` $\to$ `showcase_index.html`。

```bash
python3 /content/BCI-Research/scripts/colab_reproduce_all.py \
  --drive-root /content/drive/MyDrive/BCI_Research_Assets \
  --dest-root /content \
  --project all \
  --parallel auto \
  --require-cuda
```

> 💡 **快速冒烟验证**：若只想快速端到端验证整条 GPU + Drive 流水线，附加 `--smoke` 参数即可用小步数极速跑通全部里程碑与缓存上传；如需跳过已跑过的步骤或单独手动同步缓存到 Drive，可运行：
> ```bash
> python3 /content/BCI-Research/scripts/stage_colab_drive_assets.py \
>   --drive-root /content/drive/MyDrive/BCI_Research_Assets \
>   --dest-root /content \
>   --neurovocal-b2t-mode m1_6sess \
>   --sync-back-to-drive
> ```

---

## 三、关联文档与源码入口

* [Colab GPU 开箱即用复现 Notebook](../notebooks/Colab_GPU_Full_Reproduction.ipynb)
* [Colab GPU 并行复现总控脚本源码](../scripts/colab_reproduce_all.py)
* [Colab GPU `NeuroFlow-Voice v4` (`Brain-to-Voice 2025`) 专用一键训练与归档脚本](../scripts/colab_run_v4.py)
* [Drive <-> NVMe 资产与预处理缓存同步脚本源码](../scripts/stage_colab_drive_assets.py)
* [Project_NeuroVocal_Stream 使用说明](../Project_NeuroVocal_Stream/README.md)
* [Project_NeuroFlow_Voice 使用说明](../Project_NeuroFlow_Voice/README.md)
