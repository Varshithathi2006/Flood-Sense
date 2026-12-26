# FloodSense — Research Studio (final-year integration)

The existing Next.js frontend, Flask backend, RAG/SITREP pipeline and prior benchmarking scripts are retained. A new account-free **Research Studio** operates independently of Supabase and an external LLM, and is also registered at `/research` on the original backend. It has the trained-model selector, uploaded image inference, exact 10-class PNGs, independent class-wise coverage, alpha overlay, optional overlapping tiles and flip augmentation, confidence map, demo-label comparison/error maps, JSON/CSV export and printable report. The Refine mask tool lets reviewers brush any FloodNet class, undo edits, cancel or apply a manually corrected mask. Edited measurements are explicitly marked manual; original prediction statistics remain in the JSON export, and confidence/annotation metrics are not presented as model evidence after edits. Corrected ID PNGs encode the ID in each RGB channel (alpha 255).

## Quick start (Mac / Linux)

Unzip the complete project archive, or clone the new GitHub repository and run `git lfs install` and `git lfs pull` (see README.md for model import instructions). Open Terminal in the project directory, then:

```bash
python3 --version   # Python 3.10–3.12 recommended
chmod +x run_research.sh
./run_research.sh
```

Open **http://localhost:5050/research**. The first run installs Python dependencies; the supplied trained model checkpoints are local, so inference needs no API key or model download. For Windows, make a virtual environment, activate it and run `python -m pip install -r requirements-research.txt`, followed by `python -m research.server`.

The original Next.js application remains in `frontend`. To connect its Research Studio link, configure `NEXT_PUBLIC_API_BASE_URL=http://localhost:5050/api` (or your deployed Flask URL) in `frontend/.env.local`, run `npm ci`, then `npm run dev`. Supabase authentication and original chat persistence remain dependent on the original project's environment credentials. The standalone research workspace does not need them.

## Dataset

FloodNet (Rahnemoonfar et al., IEEE Access 2021): high-resolution post-flood UAV imagery with 10 pixel-level classes. Original dataset: https://github.com/BinaLab/FloodNet-Supervised_v1.0.

For a reproducible CPU experiment, we use the 256×192 compact third-party mirror at https://huggingface.co/datasets/doantrongthai/floodnet (revision `720ad46c990d6823018916f81b307504399b9cee`). The archive's expected SHA-256 is verified by the downloader. The mirror has 1,445 labeled training, 450 validation and 448 test pairs. See `research/artifacts/dataset_audit.json` for exact overlap and class count checks. This is not a claim that the original high-resolution archive or event-level independence has been audited. See attribution/license files.

```bash
python -m research.download_dataset --out FloodNet/compact
```

The archive is not bundled and is not required to use inference.

## Model and training protocol

- Compact U-Net: CPU baseline trained from scratch; class-weighted cross entropy, paired flips and brightness augmentation.
- SegFormer-B0: transfer learning from NVIDIA's ADE20K SegFormer-B0, replaced 10-class classification head, weighted cross entropy + soft Dice, paired image/mask flips and mild image-only augmentation. Model selected only on validation mIoU.
- Model weights and complete metrics are in `research/artifacts`. The separate original project SegFormer-B3 checkpoints were not in the public clone, and old B3 validation results are not equivalent to fresh held-out metrics.
- Optional existing SegFormer B3: set `FLOODSENSE_SEGFORMER_CHECKPOINT` to your original .pt checkpoint path; if using a HF-formatted 10-class model, set `FLOODSENSE_RESEARCH_SEGFORMER_DIR` to a folder containing config.json and model.safetensors. The model's ID order is strictly checked. No automatic heuristic fallback.
- Model accuracy shown in Evaluation is computed from real masks, not hypothetical claims. Max softmax is not calibration. Tiled inference and TTA are experimental (their quality benefits have not been separately established).

### Reproduce the training

```bash
python -m research.train --data FloodNet/compact --epochs 3 --width 128 --height 96 --batch 16 --threads 4
```

Download NVIDIA's **research-only** pretrained checkpoint (read its license) from https://huggingface.co/nvidia/segformer-b0-finetuned-ade-512-512/tree/489d5cd81a0b59fab9b7ea758d3548ebe99677da into a local folder containing config.json and model.safetensors. Then:

```bash
python -m research.train_segformer --data FloodNet/compact --pretrained /path/to/nvidia-b0 --epochs 4 --width 128 --height 96 --batch 12 --threads 6
```

For a more substantial research run, use a separate output directory (`--out research/experiments/full_b0`), train on the 256×192 mirror with 20–40 epochs on a CUDA GPU, and select by validation mIoU. For publication-quality boundary fidelity, use full-resolution official FloodNet pairs, overlapping patch training, and a fixed independent held-out test. Do not select a checkpoint using test scores. Fine-tuning the repository's original B3 using its existing config is also possible with the original checkpoint and dataset. Do not claim improved accuracy until the same held-out benchmark confirms it.

```bash
python -m research.evaluate --data FloodNet/compact --model b0 --split test --out research/artifacts/b0_native_test_metrics.json
```

## Deployment

- Standalone CPU container: `docker build -f research/Dockerfile -t floodsense-research .` then `docker run --rm -p 5050:5050 floodsense-research`.
- Original backend: install requirements as documented in README.md; new blueprint is registered at /research. Set frontend Vercel environment to the backend's base URL and redeploy. The supplied Docker/Render config opts into the bundled B0 for the legacy SegFormer slot with FLOODSENSE_ENABLE_RESEARCH_B0=1. A configured, explicitly enabled original B3 checkpoint takes precedence. Without the flag, legacy fallback behavior remains unchanged; the new Studio always identifies the selected actual model.
- Keep the SegFormer derivative checkpoint restricted to non-commercial research or evaluation use; include its license with all redistributed copies.
- The repository includes deployable Docker/Render configuration. Production deployment needs the existing Vercel/Flask hosting credentials; this source release does not alter the existing online app.

## Scientific limitations and operational guardrails

Semantic labels do not establish flood depth, safety, vehicle passability, exact building counts, real-world inundation area or location. Surface water includes permanent water; the research proxy includes classes 1,3,5 and excludes pools/grass. The historical API's binary water-related grouping includes pool class (1,3,5,8), and is documented rather than equated with actual flooding. The report is a research image assessment, not an emergency-response recommendation. The bundled demo annotation comparison is not an independent benchmark. Small-object classes (vehicles, pools, flooded buildings/roads) require particular attention.

## Colab / Kaggle GPU pathway

Open `research/FloodSense-GPU-Training.ipynb` in Google Colab, select a T4 GPU, and run the cells in order. The notebook embeds the trainer and downloads the checksum-pinned compact 256×192 mirror. It performs NVIDIA SegFormer-B2 transfer learning, class-presence aware image sampling, weighted cross entropy + soft Dice, paired augmentation, mixed precision, validation-only checkpoint selection and one fixed native-grid test evaluation. The standalone `research/train_gpu.py` can also run on Kaggle (enable Internet and GPU; set `--data /kaggle/working/floodnet --out /kaggle/working/floodsense_gpu_artifacts`). No Kaggle key is required for the public mirror.

When training completes, download `FloodSense-GPU-results.zip` and, in the project directory, run:

```bash
python -m research.import_gpu /path/to/FloodSense-GPU-results.zip
```

The importer checks provenance and the report's confusion matrix, validation selection, model class ordering, B2 metadata, exact state dict, and real-image CPU inference before installing the checkpoint. A strictly one-to-one parameter-key adapter permits the Colab Transformers 5 model to run with the project's Transformers 4 runtime; no weights are altered. Three identical source images produced 100% argmax agreement and maximum absolute logit difference below 0.000012 in verification. The Research Studio shows B2 only when both the completed report and checkpoint are present. To use the imported B2 in the main site's legacy SegFormer slot, set `FLOODSENSE_ENABLE_RESEARCH_B0=1` and `FLOODSENSE_RESEARCH_MODEL=b2` before starting Flask; set the latter to `b0` to retain B0; by default `auto` selects the completed B2 when present, otherwise B0. Checkpoint files above GitHub's regular file-size limit must be uploaded via Git LFS or imported from the verified GPU archive. Never deploy an unmeasured or incomplete checkpoint.

The compact model's pixel grid is not a substitute for original-resolution ground truth, and benchmark results do not establish geographic flood extent or field performance. Full-resolution, event-independent validation is still needed.
