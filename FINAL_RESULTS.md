# FloodSense — measured project results

## Dataset and evaluation

- Source: FloodNet compact 256×192 mirror, pinned revision 720ad46c990d6823018916f81b307504399b9cee. SHA-256 verified before use.
- 1,445 training, 450 validation, 448 test image/annotation pairs. Audit confirmed exact ID and exact image file hash overlap of zero between every split pair. Event-level dependence remains unknown.
- All learned models were selected by validation mIoU, not test performance. Test metrics below are calculated by a dataset-level confusion matrix over all 448 test images, using their native 256×192 compact annotation grid. B0 and U-Net input was 128×96; B2 input is native 256×192. This is not a high-resolution geographic boundary evaluation.
- The previously recorded repository SegFormer-B3 validation scores (e.g. 0.5510 mIoU) are not a like-for-like held-out comparison. The original B3 checkpoint was not available in the cloned repo.

| Model | Test images | Mean IoU | Macro F1 | Pixel accuracy |
|---|---:|---:|---:|---:|
| Classical color/threshold CV | 448 | 7.63% | 12.48% | 35.51% |
| Compact U-Net, 3 epochs | 448 | 25.68% | 36.30% | 63.02% |
| SegFormer-B0, 4 epochs | 448 | 51.16% | 63.89% | 83.78% |
| **SegFormer-B2, 12 epochs** | **448** | **67.96%** | **79.96%** | **90.67%** |

The selected B0 improves mean IoU by 25.48 percentage points over the U-Net baseline on this same test set.

## SegFormer-B0 class IoU (native labels)

| Class | IoU |
|---|---:|
| Background | 29.08% |
| Building flooded | 48.46% |
| Building non-flooded | 64.70% |
| Road flooded | 49.53% |
| Road non-flooded | 70.40% |
| Water | 71.23% |
| Tree | 67.24% |
| Vehicle | 1.58% |
| Pool | 29.49% |
| Grass | 79.89% |

Vehicle, pool and flooded infrastructure classes remain difficult. A high overall pixel accuracy is not a substitute for per-class IoU or robust boundary precision. The training inputs are downsampled; the high-resolution upload visualization is not proof of sub-meter accuracy. Validate on original-resolution, independently grouped data before claiming a field-ready flood mapper. Manual review is supported for correction, not counted as automatic model performance.

## Verification

- The original Next.js production build succeeded.
- 31 selected Python regression/unit tests passed (mask handling, segmentation metrics, model reporting and Studio endpoints).
- Real B0 inference completed on bundled labeled images, with no mocked model.
- Browser checks at desktop/mobile: model selector, sample analysis, ten class rows, annotation-error overlay, manual brush edits changing class distribution, JSON download, evaluation tab, no mobile horizontal overflow and no JavaScript exceptions in the checked flow.
- Legacy SegFormer API with FLOODSENSE_ENABLE_RESEARCH_B0=1 returned the actual B0 model identity and preserved grass.
- Not deployed. No credentials or original private checkpoints available. Supabase/LLM-specific end-to-end deployment was not verified.

The complete confusion matrices, image IDs, test support, class precision/recall and exact values are in research/artifacts; use the native_test_metrics.json records for the table. External B4 subset experiment is retained separately as exploratory and is not included in the comparison above.

## GPU experiment, completed 25 December 2026

- SegFormer-B2 was trained for 12 epochs on Google Colab's free Tesla T4 using the pinned NVIDIA ADE20K checkpoint and native 256×192 input. The selected checkpoint was epoch 12 (validation mIoU 69.72%). Training and fixed test evaluation took 288.0 seconds. GPU mixed-precision test metrics appear in the table above. The new model improves test mIoU by 16.80 percentage points over B0 on the same 448 compact labels.
- The entire original Colab export was recovered and SHA-256 matched: `97ac2a9c13b42e2b00404be9a1ee551f6772cc78070e37747902bbdb57c07210`. The weights are bundled, not reconstructed.
- Transformers 5 (Colab) changed SegFormer parameter names relative to Transformers 4 (application). A one-to-one key adapter covers every tensor with strict key/shape checks. No values are altered. GPU/CPU float32 reference comparison on three identical source images returned 100% predicted-class agreement on the 64×48 logits grid and a maximum absolute logit difference of 0.0000114; see `research/artifacts/b2_compatibility_audit.json`.
- The request to `/research/api/segment` using real B2 weights succeeded on all three bundled samples.
- Boundary F1 uses class-specific interior contour matching with a two-pixel Chebyshev tolerance, ignoring unknown-label neighborhoods; the macro result is 68.89% on all 448 test images. This does not establish real-world meter-level accuracy.

### GPU test class breakdown

| Class | Test IoU | Boundary F1 (2 px) |
|---|---:|---:|
| background | 47.40% | 40.11% |
| building-flooded | 66.24% | 79.81% |
| building-non-flooded | 75.95% | 72.69% |
| road-flooded | 61.82% | 70.23% |
| road-non-flooded | 79.48% | 79.10% |
| water | 79.11% | 58.11% |
| tree | 81.81% | 73.41% |
| vehicle | 42.61% | 72.99% |
| pool | 56.46% | 72.51% |
| grass | 88.73% | 69.94% |

## Next phase (not performed)

Train on official full-resolution FloodNet imagery with class-aware overlapping patch training, evaluate full-resolution boundaries on disjoint event groups, and validate in another region before claiming operational performance. Original full-resolution labels were not downloaded. The B2 experiment uses the compact mirror. Public deployment and repository write access remain unverified.

