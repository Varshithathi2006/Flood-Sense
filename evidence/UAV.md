# RGB aerial person and car pilot

**Single-site pipeline pilot only. See the subsequent [paired YOLO experiment](detection/REPORT.md).** The footage covers a dry parking area at one site. A held-out video may contain the same people, parked vehicles, roads, shadows and backgrounds as training. Counts below are repeated frame annotations, not distinct individuals or vehicles. They provide no evidence about flood response, independent locations, or thermal imagery.

## Provenance and sampling

Alexandros Vasileiadis, Antonis Savva and Christos Kyrkou, KIOS Research and Innovation Center of Excellence, [Aerial Dataset for Car and Person Detection, v1](https://doi.org/10.5281/zenodo.21216709), July 2026. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Public data-only access, no account, payment or explicit acceptance step. Credit the authors and identify changes when reusing. DJI Mavic 3M RGB, nominal flights at 40 m and 60 m. No thermal or street-level substitute.

Original YOLO.zip is retained unchanged in .local/rgb. Its MD5 c96e37d0b7ecfa191551778d4cf8c780 matched the publisher. All annotation ZIP entries passed CRC checks. The [frozen manifest](uav.json) contains SHA-256 hashes for the label archive, each prefix, JPEG bytes, decoded RGB pixels, original TXT and prepared TXT, with pair-level counts and split IDs.

Each downloaded video sample consists of the first 12 MiB starting at the local ZIP header of that video's nested ZIP. Only complete JPEG members within these prefixes were retained. Sampling starts at frame 000000 and stops before the incomplete next member. It is neither a random sample nor the full dataset. Larger transfers encountered HTTP 429 and were stopped. No extension data is used. No timed retry or bypass. The full outer archives and nested ZIPs were not obtained, so their complete checksums could not be verified.

Video IDs below use the numeric suffix in DJI_YYYYMMDDhhmmss_NNNN_D. Local grouping used apparent waypoint revisits and a first-frame SIFT feature comparison across flights before training. Sequences 1 and 6 stay together, as do 2 and 7, 3 and 8, 4 and 9, 5 and 10. Sequence 11 shows a crowd and part of the bus area seen in 7. Assignments are local, not official benchmark splits. No sequence crosses a split. Identical JPEG and decoded-pixel hashes are rejected. Neighbouring frames within a sequence are highly correlated. The first frames and annotation counts were inspected for integrity and grouping. No checkpoint selection or tuning took place.

| Split | Sequence IDs | Images | Person boxes | Car boxes | Adjusted rows |
|---|---|---:|---:|---:|---:|
| Train | 02, 03, 07, 08, 11 | 76 | 1,329 | 5,679 | 119 |
| Validation | 01, 06 | 30 | 450 | 1,305 | 47 |
| Test | 04, 05, 09, 10 | 61 | 903 | 3,206 | 78 |
| Total | 11 videos | 167 | 2,682 | 10,190 | 244 |

## Pairing and box audit

The source obj.names maps ID 0 Human to person and ID 1 Car to car. IDs remain unchanged. Each JPEG path must match its video ID and consecutive frame index. For example, sequence 02 frame 000000 pairs only to YOLO/02D/frame_000000.txt. ZIP deflate end-of-stream, descriptor signature, CRC32 and both size fields must match. JPEG end markers, strict Pillow decode, RGB mode and 1920 × 1080 size were checked for every retained pair. All 167 pairs passed. The original annotations remain in YOLO.zip. No classes were inferred from image content.

Adjusted means a source box extended outside a frame by at most 0.000001 in normalized edge units. Inputs use normalized center x, center y, width and height. Compute edge overflow exactly using rational arithmetic. Reject larger overflow, malformed rows, invalid classes, non-finite or nonpositive dimensions, duplicate rows, empty labels and degenerate results. Valid in-bounds box coordinates stay unchanged. For a slight overshoot keep class and center, limit width to min(w, 2x, 2(1−x)) and height to min(h, 2y, 2(1−y)). Subtract 0.000000001 from both limited dimensions for an inward margin and serialize with nine decimal places. No rows were dropped.

Across 126 images, 241 car rows and 3 person rows changed. 103 widths and 141 heights decreased by 0.000001001. The other dimension decreased by 0.000000001 for those rows. Maximum size change was 0.00192192 horizontal pixels or 0.00108108 vertical pixels. The file writer normalizes line endings. The audit compares every coordinate and confirms class and center preservation.

### Regression evidence

The first fixture used x = 0.990807 and width = 0.018385. Its right edge was inside, so the assertion expecting one adjustment failed with 0 != 1. The attempted correction increased width by 0.000002 to cross the boundary by moving the edge half that distance. The original case is also tested. An independent Decimal oracle exposed asymmetric floating-point rejection at the exact tolerance on left and top. The implementation now uses fractions. No tolerance was widened. Rechecking all original labels reproduced the frozen prepared hashes.

| Width | Right edge | Required and observed |
|---:|---:|---|
| 0.018385 | 0.9999995 | Unchanged |
| 0.018386 | 1.0000000 | Unchanged |
| 0.018387 | 1.0000005 | Adjusted |
| 0.018388 | 1.0000010 | Adjusted |
| 0.018389 | 1.0000015 | Rejected |

The seven UAV tests passed, including 20 mirrored edge subcases, invalid input handling and every real image/label pair. See [rerun output](uav-tests.txt).

### Visual checks

The assistant viewed frame 000000 from all 11 sequences, with pink person boxes and cyan car boxes. People and car boxes generally aligned, including small subjects, groups and partially visible vehicles. Some car regions are obscured by trees, especially in 05. Buses visible in 06, 07 and 11 lack corresponding bus labels. This is a visual sanity check with no independent reviewer or measured ground-truth completeness. No edits to label semantics or split membership followed the check.

## Reproduce offline

The existing interpreter is ~/Flood-Sense/.venv/bin/python. Run from the repo root. The prepared directory is .local/kios-rgb, separate from .local/detection and the original pretrained weights.

```sh
export PATH="$HOME/Flood-Sense/.venv/bin:$PATH"
export PYTHONDONTWRITEBYTECODE=1
python -m field.uav --verify
RUN_KIOS=1 python -m unittest discover -s tests -p test_uav.py -v
python -m field.inspect_uav
```

To rebuild in a clean checkout with the same cached .local/rgb/YOLO.zip and 0001.part through 0011.part files, run `python -m field.uav`. This refuses to overwrite an existing directory. No network code is used. The original files are on the [official record](https://zenodo.org/records/21216709). If later reacquiring data, respect host limits and Retry-After. Each inclusive range ends at start + 12,582,911. Verify the prefix hashes against the frozen manifest.

| Archive base name | Sequence and decimal byte start |
|---|---|
| 60m-random-walking.zip | 01 at 739391784, 02 at 1529604390, 03 at 3030380880, 04 at 2266030372, 05 at 81 |
| 40m-random-walking.zip | 06 at 81, 07 at 3312335918, 08 at 1685574965, 09 at 901343884, 10 at 2459913046 |
| 60m-crowd-moving-forward.zip | 11 at 87 |

The isolated two-class training alias is `python -m field.detect --kios-rgb`. It checks the frozen files and configures only person and car. The separate generic command `python -m field.detect` still requires its own seven-class dataset. No checkpoint is automatically activated. Do not set this pilot as a validated field detector. Trucks, buses, motorcycles, bicycles, boats, true flood scenes, reference reliability and validation at independent sites remain future work. See [installed packages](PACKAGES.md).
