# FloodSense · five-step final report

**Required security action — revoke or rotate the potentially exposed Groq key.** An earlier local history contained an embedded credential fallback. It was removed from the working tree, and the unpublished local history was consolidated after the user's explicit authorization. I did not decode, print or use the credential. The sanitized integration branch contains no credential, and the target repository's `main` history was not rewritten. The integration branch has been published for review; no pull request has been merged. Rotation has not been performed. The live app and web report paths run locally. The standalone provider requires explicit environment opt-in and was tested with a mock only.

**Research limits — these results do not validate flood response.** The RGB detector sees repeated views of one dry parking site. Its two labels omit visible buses and other vehicle categories. The segmentation pilot contains no flooded-road or flooded-building ground truth on the scoring grid. Contact, severity, physical water depth and operational guidance have no independent field validation.

[README and presentation tables](README.md) · [Original audit](evidence/RUN.md) · [Exact offline verification](evidence/recheck.sh) · [Package and licence audit](evidence/PACKAGES.md)

## 1. Segmentation

After excluding the single truncated training JPEG 8924, 28 training, 12 validation and 24 test pairs passed [SHA-256 and full decoding](evidence/verified.json). This is an ordered subset of [FloodNet](https://github.com/BinaLab/FloodNet-Supervised_v1.0), not the full archive. The full transfer timed out. The two original repository pipelines ran directly on the same test inputs without model substitution. SegFormer used the PIL preprocessor. The new networks used cross-entropy plus soft Dice, random horizontal flips and brightness changes. Validation selected epochs 9 and 10 respectively.

| Pipeline | mIoU | Common-class mIoU | Pixel accuracy | Water IoU |
|---|---:|---:|---:|---:|
| Existing classical | 0.1108 | 0.1424 | 0.4605 | 0.3424 |
| Existing SegFormer B0 ADE20K | 0.0992 | 0.1417 | 0.2355 | 0.0313 |
| New shallow FCN | 0.1231 | 0.1231 | 0.4670 | 0.0011 |
| New skip decoder | 0.1971 | 0.1971 | 0.5271 | 0.0840 |

All 614,400 test pixels were scored at 160 × 160. Original pipelines ran at 512 × 512 with nearest-resized output labels. mIoU excludes empty unions. The common-class column uses the same seven ground-truth-present classes for all four methods. The skip decoder improved aggregate metrics but classical CV had the strongest water IoU. Background was also absent. No conclusion about flooded structures or roads is supported.

**Integrated** — The mobile API can load the trained skip checkpoint through FIELD_SEGMENT. The dashboard reports the actual backend and fallback reason, and returns 503 when no method succeeds. Historical fixed dashboard model values are demo material. [Per-class table](README.md#segmentation-pilot), [matrices and IDs](evidence/comparison.json), [score recalculation](evidence/verification/segmentation.txt), [training commands](evidence/RUN.md).

## 2. Detection and water-mask contact

The [KIOS RGB pilot](evidence/UAV.md) has 76 training, 30 validation and 61 test images. All 11 videos were assigned whole to splits. Repeated people, parked vehicles, scenery and adjacent frames make these samples highly correlated. The test split covers sequences 04, 05, 09 and 10. Its 4,109 annotations count repeated instances, not unique objects. COCO indices 0 and 2 map to KIOS Human 0 and Car 1. The [independent mapping and settings check](evidence/detection/audit.txt) used the original label ZIP, COCO class list and both checkpoints.

YOLO11n trained for 30 epochs on MPS. [Epoch 20](evidence/detection/results.csv) won on validation mAP50–95 of 0.38474. The training configuration had no test path. Both models were evaluated on identical files and settings. MPS warned about a nondeterministic operation. Exact training reproduction is not guaranteed.

| Checkpoint | Class | Ground truth | Precision | Recall | AP50 | AP50–95 |
|---|---|---:|---:|---:|---:|---:|
| Pretrained | Person | 903 | 0.1429 | 0.0011 | 0.0313 | 0.0095 |
| Pretrained | Car | 3,206 | 0.8450 | 0.5745 | 0.7381 | 0.4287 |
| **Pretrained** | **Macro** | **4,109** | **0.4939** | **0.2878** | **0.3847** | **0.2191** |
| Selected | Person | 903 | 0.2699 | 0.3223 | 0.1473 | 0.0285 |
| Selected | Car | 3,206 | 0.6532 | 0.9414 | 0.9079 | 0.5517 |
| **Selected** | **Macro** | **4,109** | **0.4616** | **0.6318** | **0.5276** | **0.2901** |

**Fixed-threshold precision and recall** use confidence ≥0.25 and matching IoU ≥0.50. **AP** ranks detections down to a 0.001 confidence floor. AP50 uses IoU 0.50. AP50–95 averages ten thresholds from 0.50 to 0.95 in steps of 0.05. Macro results average the two classes equally, so aggregate AP is mAP. Both used CPU, 640-square letterboxing, class-aware NMS at IoU 0.70, no test augmentation and at most 300 detections per frame. That cap was reached on 47 pretrained and 61 selected frames and may limit recall. No test tuning. [Raw AP and counts](evidence/detection/comparison.json).

**Tradeoff** — Macro recall rose 34.40 percentage points while precision fell 3.23 points. The selected checkpoint missed 612 of 903 annotated people and produced 787 false-positive person detections at the fixed threshold. It stays opt-in. The generic seven-class detector remains separate. Trucks, buses, motorcycles, bicycles and boats have no pilot metrics.

**Heuristic integration** — A separate rule flags possible contact if detector score ≥0.40 and ≥25% of the lower third overlaps predicted water or flooded road. The flags are unvalidated. Missing or insufficient inputs abstain. Boats are inapplicable. A negative flag does not mean safety. The API, draft report and client distinguish unavailable evidence from a below-threshold result. [Tests](tests/test_detect.py) cover real local inference and synthetic boundary cases.

## 3. Relative scene depth

Depth Anything V2 Small ran on a real training photo. It provides per-image relative scene proximity, including a median over predicted wet pixels. The output has no physical units or calibrated probability. **No validated reference detector exists here**, so the reference-based severity and confidence outputs abstained. The confidence and severity branches were tested with synthetic fixtures. Legacy area estimates are suppressed in live web results and the historical index is labelled unvalidated. [Implementation](field/depth.py) · [Boundary tests](tests/test_depth.py) · [Real-weight integration](tests/test_local.py).

## 4. Retrieval and SITREP

The live paths use visual evidence to retrieve from nine section-bounded paraphrases of public Maharashtra SDMA and NIDM guidance. Each displayed action must match a retrieved passage and its citation. The legacy summaries and Chroma data remain outside the active path. This corpus is not an independently verified operational SOP library.

| Set | Recall@1 | Recall@3 | Exact clause support |
|---|---:|---:|---:|
| 9 development queries | 0.8333 | 1.0000 | 15/15 |
| 12 locked answerable questions | 0.6250 | 0.7917 | 15/15 |

Two additional negative controls abstained. Only 12 of 15 emitted test actions matched a gold passage. Retrieval was frozen before the same assistant wrote and committed separate test questions. Exact support is enforced by construction. It does not establish broad faithfulness, relevance or operational safety. No independent human review. Both [development](evidence/guidance.json) and [locked outputs](evidence/heldout-results.json) reproduced byte-for-byte. [Questions, gold IDs and provenance](evidence/RAG.md).

## 5. Expo, authentication and offline uploads

**Integrated** — The Python API handles authentication, expiry and logout, location and image uploads, per-owner history, stored reports and idempotent retries. The Expo app includes login, photo selection, location confirmation, results, SITREP, history and a persistent foreground retry queue. [API and setup](mobile/README.md).

**Verified locally** — The original package proposal at 38f5303 predated the [npm v3 lockfile](mobile/package-lock.json) added in d55b950. The [712-entry inventory](evidence/mobile-packages.csv) includes seven direct dependencies. All 702 installed versions and cached tarball SHA-512 values matched. Ten optional platform variants were absent. 700 installed licence declarations matched directly. Two used legacy licenses fields and local notices. [Licence details and unresolved review](evidence/PACKAGES.md).

**Outstanding** — The offline Expo CLI warned its compatibility check was unreliable. The [iOS and Android exports](evidence/verification/recheck-build.txt) succeeded. The rebuilt [bundle digests](evidence/verification/rebuilt.sha256) differ from [the original export](evidence/detection/sha256.txt). Different temporary paths are embedded in the Hermes files. Bit-for-bit reproducibility is unproven. No native build, simulator, GPS, permission prompts, device persistence, real reconnect or deployment test. Queue tests use a filesystem adapter and simulated transport errors. Authentication tests used ephemeral test users and temporary storage only. Production still needs private HTTPS, secret management, rate limiting, storage protection, retention and review of deprecated dependencies. The legacy dashboard remains unauthenticated.

## Verification and reproducibility

[27 Python tests](evidence/verification/recheck-python.txt) and [2 Node queue tests](evidence/verification/recheck-node.txt) passed. pip check, npm ls --all --offline, dashboard JavaScript syntax, model hashes, strict data checks and saved metric audits passed. The final checks used the existing model results and did not retrain or retune on test data. The [exact command script](evidence/recheck.sh) expects the locally cached data, wheels, model and Expo artifacts. Run from the checkout root.

```sh
bash evidence/recheck.sh
```

For a new experiment in a separate prepared checkout, the original training and comparison commands were as follows. These commands replace local segmentation results. YOLO refuses to overwrite an existing experiment.

```sh
export PATH="$HOME/Flood-Sense/.venv/bin:$PATH"
export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1
python -m field.verify
python -m field.segment
python -m field.existing
.local/yolo-env/bin/python -B -m field.uav --verify
.local/yolo-env/bin/python -Bu -m field.pilot train > .local/pilot-train.log 2>&1
.local/yolo-env/bin/python -B -m field.compare_yolo > .local/compare-yolo.log 2>&1
.local/yolo-env/bin/python -B -m field.audit_yolo
```

[Installation and Expo commands](evidence/detection/REPORT.md#exact-execution-record) · [Initial audit and segmentation reproduction](evidence/RUN.md) · [Package checks](evidence/verification/dependencies.txt).

| Local checkpoint | SHA-256 |
|---|---|
| YOLO11n pretrained | `0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1` |
| YOLO11n selected | `405124933d29f996b2e78447048863c1fe1cf80b8d8955cc8b0bb0016833b52c` |
| SegFormer B0 | `6ae39addd01de6b1b8bde2cf677d43a5cd733424b8d186de3f95d1c51fee23f9` |
| Shallow FCN | `60b727970fcd8671ca8f642e8853ce13c5d3230de107deb69e952f2844364e07` |
| Skip decoder | `2bb651a0d244949b90dc8b3ee62fb45c120c042ea5d6c4506dad39b9162153cf` |
| Depth Anything V2 Small | `3152477ce0d8d6978d76b995120de97cb5b928701fd0f817769f59e249a16b70` |

[Weight paths](evidence/weights.sha256) · [Selected checkpoint, manifest and lock digests](evidence/detection/sha256.txt). The data and weights stay local and are excluded from the evidence package.
