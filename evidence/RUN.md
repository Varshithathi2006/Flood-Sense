# Audit and run record

## Starting point

Cloned Varshithathi2006/FloodSense at a5c2252 without LFS smudging. A separate modified Flood-Sense checkout had another origin and was left unchanged. Inventory covered 3,344 tracked entries including 19 Python sources, dashboard JS/HTML/CSS, deployment config, research outputs and data pointers. The review used static parsing and source inspection. Binary models, database contents and historical presentations were not executed as code.

| State at audit | Source evidence |
|---|---|
| Implemented in source | dashboard/server.py upload, samples and overlays, damage_extraction/damage_extractor.py region counting, report_generation/export_utils.py PDF and DOCX, five models_benchmark inference scripts |
| Partial or demo | Benchmark loaders use validation. Fixed /api/models values, dashboard static cards, classical fallback labelled as a learned model, fixed protocol fallback, unverified four text summaries, any-hit recall in rag_pipeline/evaluate_rag.py. Legacy area estimates assume a scale. Historical artefacts are not rerun measurements |
| Absent | No train/test comparison, YOLO boxes or fine-tuning, scene depth, authenticated API, native app or test suite |

Plan executed in order: compare segmentation, add detector and contact logic, estimate relative scene proximity, restrict reporting to source passages, build the field API and client. Old Chroma and embedding modules remain available for research. Current endpoints bypass their unverified text. The static dashboard's historical model table is not live inference. Web export now requires a report instead of silently returning a sample.

## Data and licences

- [FloodNet](https://github.com/BinaLab/FloodNet-Supervised_v1.0), Rahnemoonfar et al., IEEE Access 2021, [DOI](https://doi.org/10.1109/ACCESS.2021.3090981), [CDLA-Permissive 1.0](https://cdla.dev/permissive-1-0/). Public Hurricane Harvey UAV data. Use under the published licence was authorized without a separate click-through. No prior acceptance assumed. Retain licence and attribution if sharing data. No images committed. [Official Dropbox](https://www.dropbox.com/scl/fo/k33qdif15ns2qv2jdxvhx/ANGaa8iPRhvlrvcKXjnmNRc?dl=0&rlkey=ao2493wzl1cltonowjdbrnp7f) transfer stopped at the 300-second cap with curl 28 after 2,388,946,271 of 13,057,835,433 bytes. The incomplete archive was never used for training.
- No git-lfs executable. Repository contains 29/450/448 image and 1445/450/448 mask pointers. A bounded media.githubusercontent.com fetch at the exact commit verified each pilot object against its tracked pointer. First 29/12/24 lexicographically sorted filenames per official split, before scoring. Reject repeated IDs or image digests. This is a small ordered convenience sample, not random or geographically independent. The published palette workbook matched all ten repository RGB triples and names. Unknown colours are ignored. Exact class labels use nearest-neighbour resizing.
- [NVIDIA SegFormer B0 ADE20K](https://huggingface.co/nvidia/segformer-b0-finetuned-ade-512-512) under the [NVIDIA noncommercial research/evaluation licence](https://github.com/NVlabs/SegFormer/blob/master/LICENSE). Used only locally for evaluation. [Depth Anything V2 Small](https://huggingface.co/depth-anything/Depth-Anything-V2-Small-hf) is Apache-2.0. [YOLO11n](https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt) downloaded only, subject to [Ultralytics licensing](https://www.ultralytics.com/license), AGPL-3.0 or commercial licence. Check project compatibility before use. No purchase. [Local weight digests](weights.sha256) record downloaded files and trained checkpoints, not publisher signatures.
- [VisDrone DET](https://github.com/VisDrone/VisDrone-Dataset) was investigated for people and vehicles. Its official train link redirected to HTML instead of a ZIP and a sufficiently clear licence was not established. No acquisition or use. FloodNet has vehicle pixels but no supervised person boxes. No invented boxes or metrics.
- Later [approved isolated installs and measured detection results](detection/REPORT.md) supersede the initial dependency blockers. The original interpreter remains separate.

## Reproduction

Run at repo root. The local run used an already installed interpreter at ~/Flood-Sense/.venv/bin/python with bytecode writes disabled. Python 3.14.6, Torch 2.16.0 CPU, Transformers 5.27.1, Pillow 13.0.0, NumPy 2.6.0, OpenCV headless 5.1.0.95, SciPy 1.18.1, Flask 3.1.3, ReportLab 5.2.0, python-docx 1.2.0 and Node 24.21.0. Original requirements.txt pins other versions, untested here. No environment changes required on this machine.

```sh
export PATH="$HOME/Flood-Sense/.venv/bin:$PATH"
export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1
# Optional network acquisition on a fresh checkout, data and weights only.
python field/fetch.py 29 12 24
mkdir -p .local/ade .local/depth
for f in config.json model.safetensors preprocessor_config.json
do
  curl -fsSL --connect-timeout 10 -m 90 "https://huggingface.co/nvidia/segformer-b0-finetuned-ade-512-512/resolve/main/$f" -o ".local/ade/$f"
  curl -fsSL --connect-timeout 10 -m 90 "https://huggingface.co/depth-anything/Depth-Anything-V2-Small-hf/resolve/main/$f" -o ".local/depth/$f"
done
curl -fsSL --connect-timeout 10 -m 60 https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt -o .local/yolo11n.pt
# Offline reproduction. Training replaces only the local experimental checkpoints.
python -m field.verify
python -m field.segment
python -m field.existing
python -m field.eval_guidance
python -m field.heldout
RUN_LOCAL_MODELS=1 python -m unittest discover -s tests
node --test mobile/queue.test.cjs
node --check dashboard/app.js
# Local web development only. Keep the unauthenticated dashboard on loopback.
FIELD_DATA=.local/FloodNet FIELD_DEPTH=.local/depth FIELD_ADE=.local/ade python -m flask --app dashboard.server run --host 127.0.0.1 --port 5050
```

[Validation trajectory](validation.txt) shows seed 42, ten epochs per model, batch size four, AdamW 0.003, random paired horizontal flips and brightness scaling, cross-entropy plus mean soft Dice loss. Only validation mIoU selected epochs 9 (FCN) and 10 (skip). No test tuning. The same manifest was reused by field.existing for models_benchmark/01_classical_thresholding.py segment_classical_multiclass and 05_segformer.py SegFormerSegmenter.segment_image. Both ran at 512 square with unchanged heuristics, then nearest-resized labels to the same 160 square grid used by the trained nets. No replacement inference model. Transformers selected its PIL processor because torchvision was absent. FloodNet palette validation does not prove correctness of the legacy ADE20K-to-FloodNet heuristic. The JSON name baseline denotes the new shallow control only. Results are in .local/comparison.json and [the saved copy](comparison.json).

## Detection and depth limits

A later [RGB UAV preparation](UAV.md) adds a separate two-class path. See [installed versions and licence evidence](PACKAGES.md). The original seven-class workflow below remains independent.

After package and data approval only, place trusted JPGs in .local/detection/images/{train,val,test} and paired normalized YOLO TXT labels in corresponding labels directories. Class order person, car, truck, bus, motorcycle, bicycle, boat. Run `python -m field.detect` in an isolated offline environment. It validates labels and image digests, fits 30 epochs, then evaluates the best checkpoint on test. Unexecuted. A lower-third overlap of at least 25% with classes 3 or 5 and detector score at least 0.4 triggers possible contact. Pools excluded, boat flag null. These are screening heuristics, not evidence of actual danger.

Depth Anything produces relative scene depth. A per-frame percentile stretch maps relative proximity to 0–1, not a probability, water height or physical length. The median is over predicted wet pixels. Only set FIELD_VALIDATED_YOLO_SHA256 after independently validating that exact trusted detector for the target domain. A matching digest is an operator assertion, not proof. Eligible boxes require score at least 0.8, minimum side 8 pixels, at least eight wet and eight other pixels, and within-box median proximity gap no greater than 0.15. Scene needs at least 16 pixels of each type. Supported scenes use 30% wet pixels as an unvalidated high/elevated cutoff. Otherwise severity and confidence abstain. No validated detector exists here. The original web index remains under legacy_unvalidated_index. Uncalibrated web metric areas are null.

Real local smoke checks used train 6431 for the mobile model path with fixture coordinates and validation 10169 for the dashboard. Direct SegFormer and depth succeeded with HTTP 200, PDF and DOCX returned 200. A separate disabled-heavy-model run used classical CV. The client tests simulate a filesystem and disconnected transport. No device, network deployment or live provider test.

At the earlier segmentation and app milestone, offline verification passed 15 Python tests including the real-weight integration, one Node queue test, JavaScript syntax and JSX parsing. All nine weight/config digests matched. Per-class IoU and accuracy were recomputed from the saved confusion matrices. Both retrieval evaluations reproduced byte-for-byte. The incomplete ZIP transfer was discarded.

[Current integrated results and outstanding work](../FINAL_REPORT.md) supersede the earlier test counts. [Latest verification commands](recheck.sh).
