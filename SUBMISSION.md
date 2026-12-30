# FloodSense — final-year project handover (30 December 2026)

## Demo
- Main application: https://floodsense-research.vercel.app
- Image analysis: https://floodsense-research.vercel.app/studio
- Case log: https://floodsense-research.vercel.app/studio?tab=cases
- Evaluation: https://floodsense-research.vercel.app/studio?tab=evaluation
- Standalone / advanced tools: https://floodsense-research-api.onrender.com/research

The free backend may sleep. Open the workspace ahead of the presentation and wait for the AI ready indicator; the application waits for the backend and reports errors rather than inventing predictions. If connectivity is unavailable, run the local standalone studio as described in README.md.

## Demo sequence
1. Open the homepage. The illustrated original and overlay use the same FloodNet training example.
2. Open Image analysis, choose example 7434, select the trained B2 model and run segmentation.
3. Inspect the original, opacity-adjustable overlay, ten class IDs, confidence map and label error map. Low-confidence scores are a review aid, not calibrated probability of correctness.
4. Upload a **recent aerial flood photograph** with permission. Inspect output; it has no ground truth, so do not claim its accuracy. For ground-level photographs or unfamiliar Indian scenes, predictions are out-of-domain.
5. Export JSON and the color/ID masks. Print a research assessment. Record a local observation, optionally attaching rounded location with consent. Review the record via Case log.
6. Show Model evaluation and explain the validation-selected aspect-preserving inference, before/after results, and remaining generalization gap. Do not present the dataset example as a live local incident.

## Measured segmentation improvement
Fixed SegFormer-B2 checkpoint, 256×192 compact FloodNet mirror, 1,445/450/448 publisher split. Compare aggregate ten-class confusion matrices at the same original annotation grid, no excluded pixels; 22,020,096 held-out pixels. The previous chat path distorted 4:3 images into square grids before inference. Default now preserves their geometry, avoids unnecessarily enlarging small inputs, and uses one prediction pass.

| Test protocol | Mean IoU | Macro F1 | Pixel accuracy | Flooded-road IoU | Flooded-building IoU |
|---|---:|---:|---:|---:|---:|
| Legacy square grid | 65.71% | 78.25% | 89.73% | 60.93% | 62.77% |
| Native aspect preserving (default) | 67.96% | 79.96% | 90.67% | 61.82% | 66.24% |
| Optional horizontal flip averaging | 68.96% | 80.76% | 91.16% | 62.11% | 66.59% |

Validation mIoU: 66.41%, 69.72%, 69.96% respectively. The validation-selected default balances performance and single-pass cost; horizontal flip averaging was slower and slightly reduced validation flooded-road/flooded-building IoU relative to native. This is an inference/preprocessing improvement, **not new training or a new dataset**. Full metrics including per-class precision and recall are in `research/artifacts/serving_comparison.json`. Reproduce using the pinned compact mirror, verified B2 checkpoint and FP32 exported ONNX artifact:

```bash
python -m research.compare_serving /path/to/FloodNet --split val --workers 2
python -m research.compare_serving /path/to/FloodNet --split test --workers 2
```

Boundary F1 68.89% is from the original native checkpoint evaluation, not measured anew for flip averaging. Near-duplicate or event-wise independence has not been established. A full-resolution training project and a held-out India-specific, event-separated evaluation remain necessary. For future training consider the original high-resolution FloodNet and carefully licensed, locally collected/annotated photos across monsoons, river flooding, urban inundation and camera viewpoints. Evaluate by region/event and flood class, including false negatives and boundary F1; do not pool incomparable satellite or street-image labels indiscriminately.

## Pilot architecture and privacy
- Public mode is research only. Local case logs reside in the browser, not a government system. Do not record personal names, contact numbers, precise addresses or sensitive imagery. Local records can be exported.
- Optional shared pilot endpoint uses separate intake/reviewer bearer keys, case tracking tokens stored only as hashes, and transactional SQLite review history. It is disabled until an administrator provisions durable storage and sets distinct random keys:
  - `FLOODSENSE_PILOT_DB` (absolute path under a private, persistent directory)
  - `FLOODSENSE_PILOT_INTAKE_KEY`, `FLOODSENSE_PILOT_REVIEW_KEY` (each at least 32 characters; keep outside git and never share in chat)
- The free public deployment has no durable pilot database configured. A real authorized public-sector deployment additionally requires managed identities and individually attributed audit records, privacy/security review, retention and deletion procedures, durable encrypted storage, monitoring, load testing, verified incident intake and independently reviewed model acceptance criteria.
- Segmentation detects **visual classes**, not surveyed inundation, physical water depth, number of affected people/buildings, passable roads, safe structures or rescue priority. There is no official government affiliation, alert dispatch, live drone feed or rescue service. All predictions require human review; emergency contact should be through existing official channels.
- English interface; Tamil/Hindi translations are limited to capture controls and guidance, not full accessibility localization.

## Credits
Original application: Siri Sanjana and contributors, https://github.com/siri-sanjana/FloodSense. Dataset: Rahnemoonfar et al., FloodNet: A High Resolution Aerial Imagery Dataset for Post Flood Scene Understanding; compact mirror `doantrongthai/floodnet`, revision 720ad46c990d6823018916f81b307504399b9cee. Model weights, training logs and exact evaluation are documented in FINAL_RESULTS.md and RESEARCH_STUDIO.md. The included examples are from FloodNet; the small demonstration overlay is a prediction generated from its image.
