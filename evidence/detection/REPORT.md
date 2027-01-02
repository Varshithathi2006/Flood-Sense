# FloodSense RGB detection and Expo run

**One dry parking site, two annotated classes.** These are repeated views, not independent flood scenes. Videos are disjoint, but test backgrounds, people and parked cars can recur across splits. Buses visible in the footage lack bus labels. Trucks, buses, motorcycles, bicycles and boats have no separate evaluation here. Neither water contact nor flood risk has ground truth.

YOLO11n, 30 epochs, 76 training images. Epoch 20 selected solely on 30 validation images (mAP50–95 0.38474). Both checkpoints scored on the same 61 frozen images in sequences 04, 05, 09 and 10. Counts are annotated instances, not unique objects.

| Checkpoint | Class | GT | TP | FP | FN | Precision | Recall | AP50 | AP50–95 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| COCO pretrained | Person | 903 | 1 | 6 | 902 | 0.1429 | 0.0011 | 0.0313 | 0.0095 |
| COCO pretrained | Car | 3,206 | 1,842 | 338 | 1,364 | 0.8450 | 0.5745 | 0.7381 | 0.4287 |
| **Pretrained** | **Macro** | **4,109** | 1,843 | 344 | 2,266 | **0.4939** | **0.2878** | **0.3847** | **0.2191** |
| Selected | Person | 903 | 291 | 787 | 612 | 0.2699 | 0.3223 | 0.1473 | 0.0285 |
| Selected | Car | 3,206 | 3,018 | 1,602 | 188 | 0.6532 | 0.9414 | 0.9079 | 0.5517 |
| **Selected** | **Macro** | **4,109** | 3,309 | 2,389 | 800 | **0.4616** | **0.6318** | **0.5276** | **0.2901** |

Macro rows sum counts and average each metric equally across classes. AP means on these rows are mAP. Precision and recall use confidence ≥0.25 and IoU ≥0.50. AP uses ranked predictions from a 0.001 confidence floor across IoU 0.50 to 0.95 in 0.05 steps. Both used 640-square letterboxing, class-aware NMS IoU 0.70 and a 300-box cap. The cap was reached on 47 pretrained and all 61 selected frames at the ranking floor, which may limit recall. No test-driven threshold adjustments.

Fine-tuning increased recall but reduced macro precision. Selected person recall was only 32.2%. The pilot remains opt-in and unvalidated for field use.

## Data, selection and scoring

The [CC BY 4.0 KIOS dataset](https://doi.org/10.5281/zenodo.21216709) and sequence groups are detailed in [the data audit](../UAV.md). Only locally verified pairs were used. Training had 1,329 person and 5,679 car boxes. Validation had 450 person and 1,305 car boxes. [Frozen manifest](../uav.json). Integrity checks read all files. Training YAML omitted test entirely. No test model comparison was made until the checkpoint, validation log and evaluator were committed at 1b9b12d.

- [YOLO11n pretrained](https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt) SHA-256 `0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1`.
- Validation-selected `.local/rgb-experiment/weights/best.pt` SHA-256 `405124933d29f996b2e78447048863c1fe1cf80b8d8955cc8b0bb0016833b52c`. Both weights are ignored by Git and remain local.
- Ultralytics 8.4.271 on Apple M5 MPS, batch 8, seed 42, workers 0, AMP disabled. Auto optimizer chose AdamW, initial LR 0.001667. The trainer reported class-name remapping of both classification rows and 499/499 transferred items. [Arguments](args.yaml) with local root removed, [all epochs](results.csv), [selection](selection.json). MPS index_put_with_accumulate warned of nondeterministic execution. Identical reruns are not guaranteed.
- Mapping checked against the original YOLO.zip obj.names, installed Ultralytics cfg/datasets/coco.yaml and both loaded checkpoint dictionaries. COCO contiguous indices 0 person, 1 bicycle and 2 car. Only 0 and 2 map to KIOS 0 Human and 1 Car. Selected model outputs 0 person and 1 car. Original test label counts were independently recounted from the ZIP. [Checks](audit.txt).
- Same sorted paths and preprocessing on CPU, batch one, FP32, no augmentation. Predictions filtered to the two relevant classes. Per image and class, greedily match predictions in descending score order to the best eligible unused ground truth at each IoU. Ultralytics ap_per_class provides 101-point interpolated AP. Precision and recall computed directly at the stated fixed operating point, without selecting a test F1 maximum. [Raw results and image IDs](comparison.json). This paired scoring implementation differs from training-time validation, so compare the two test rows to one another. The metadata check first queried an obsolete half attribute, then used the installed quantize field on a training image. No test rerun or retraining was needed.

## Local inference

FIELD_YOLO defaults to unset. No checkpoint was promoted. For explicit local experiments, point FIELD_YOLO at .local/yolo11n.pt for generic classes or .local/rgb-experiment/weights/best.pt for person and car only. The API uses a local stdin pipe to the isolated interpreter. No external image service. No FIELD_VALIDATED_YOLO_SHA256 was provisioned. Do not treat the RGB pilot as a validated reference detector.

The API's contact heuristic is separate from detection evaluation. The predicted box's lower third must have ≥25% class 3 (flooded road) or 5 (water) pixels and score ≥0.40. Pools and flooded building pixels do not count. Boat contact is not applicable. Missing or misaligned masks, unknown contact labels, low scores, insufficient pixels, invalid boxes or lower edges outside the image abstain. A negative flag is not a safety finding. One older test expected an affirmative flag for a box extending below the frame. That case now requires abstention, alongside a separate valid clipped-side case. Real-model integration ran on a training image with a classical mask. No contact accuracy, depth or calibrated severity is claimed. Seven-class training stays separate.

## Exact execution record

Commands from repo root. Existing Python runtime for API tests. Installation used the approved hashes and cached official PyPI metadata. The archived [download helper](get_wheels.py) is the local script used, requiring the original .local/meta records. In a fresh environment pip download with the same hash pins, binary wheels only and the PyPI index can populate the wheel directory. The training command refuses to overwrite an existing experiment. Run training in a separate clean copy to preserve this run.

```sh
python3 -m venv .local/yolo-env
mkdir -p .local/wheels
python3 .local/get_wheels.py > .local/wheels.log
.local/yolo-env/bin/python -m pip --isolated install --no-index --no-cache-dir --only-binary=:all: --find-links=.local/wheels --require-hashes -r evidence/yolo-macos-arm64.txt > .local/pip.log
.local/yolo-env/bin/python -m pip check
.local/yolo-env/bin/python -B -m field.uav --verify
.local/yolo-env/bin/python -Bu -m field.pilot train > .local/pilot-train.log 2>&1
.local/yolo-env/bin/python -B -m field.compare_yolo > .local/compare-yolo.log 2>&1
.local/yolo-env/bin/python -B -m field.audit_yolo
RUN_KIOS=1 RUN_LOCAL_MODELS=1 RUN_LOCAL_YOLO=1 HF_HUB_OFFLINE=1 ~/Flood-Sense/.venv/bin/python -B -m unittest discover -s tests -v
node --check dashboard/app.js
```

27 Python tests passed with all optional local integrations enabled. [Installed versions](python-versions.txt), [package and licence details](../PACKAGES.md), [hashes](sha256.txt). PyPI files were restricted to files.pythonhosted.org, checked against SHA-256 pins, then installed from local wheels without an index. pip check passed.

## Expo

Node 24.21.0 and npm 11.19.0. The initial lockfile-only command was used once. Use npm ci against the committed lock for subsequent installs.

```sh
cd mobile
npm install --package-lock-only --registry=https://registry.npmjs.org/ --ignore-scripts --no-audit --no-fund --fetch-retries=1 --fetch-timeout=20000 --cache=../.local/npm-cache --userconfig=/dev/null --update-notifier=false
npm ci --registry=https://registry.npmjs.org/ --ignore-scripts --no-audit --no-fund --fetch-retries=1 --fetch-timeout=20000 --cache=../.local/npm-cache --userconfig=/dev/null --update-notifier=false
npm ls --depth=0
npm ls --all --offline
export EXPO_NO_TELEMETRY=1 EXPO_OFFLINE=1 EXPO_NO_DOTENV=1 CI=1 EXPO_PUBLIC_FIELD_URL=http://127.0.0.1:5051
node --test queue.test.cjs
node_modules/.bin/expo config --type public
node_modules/.bin/expo export --platform ios --platform android --max-workers 2 --output-dir ../.local/exports
node_modules/.bin/expo install --check
```

All 712 non-root lock entries used registry.npmjs.org and SHA-512 integrity metadata. Seven direct pins matched the prior npm records. 702 installed entries matched cached tarball SHA-512 values. Ten platform-specific lightningcss variants were absent as expected. Lifecycle scripts disabled. npm warned about transitive fontfaceobserver, glob, inflight and rimraf versions. No dependency upgrades or online audit. The offline CLI check reported dependencies up to date with an explicit reliability warning. Both Hermes bundles exported locally (589 iOS and 590 Android modules). Two Node queue tests passed with filesystem and network substitutes, covering restart, account separation, concurrent replay, receipt mismatch, 401, 409, 429 and 503. Only Xcode Command Line Tools were found. No full Xcode simulator or Android adb was available. Native execution, permission prompts, GPS, device storage durability and end-to-end device uploads remain unverified. No real credentials, accounts, remote builds or uploads.
