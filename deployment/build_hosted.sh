#!/usr/bin/env bash
set -euo pipefail
python -m pip install -r requirements-hosted.txt

# Prefer the exact pre-exported checksummed release. If release publication
# is not yet available, export in an isolated build-only environment from the
# already-published checksum-verified training checkpoints.
if python deployment/download_models.py; then
  exit 0
fi
echo "Release assets not available; exporting from verified source weights."
model=research/artifacts/segformer_b2.pt
if ! echo "40098c5748dfd711ae3ee572fef80b018486ab5d1334c6c91d360fa49688a8df  $model" | sha256sum -c --status; then
  curl -fL --retry 2 --max-time 180 -o "$model.tmp" 'https://media.githubusercontent.com/media/Varshithathi2006/Flood-Sense/995d67331fce5b7e574c6551fcfa529cc2b53cd6/research/artifacts/segformer_b2.pt'
  mv "$model.tmp" "$model"
fi
echo "40098c5748dfd711ae3ee572fef80b018486ab5d1334c6c91d360fa49688a8df  $model" | sha256sum -c -
echo "aa429b1a9e23e28f66f7f66bad3ac24fdf2ce762e2ebddf24a8cc72763c97adb  research/artifacts/segformer_b0.pt" | sha256sum -c -
echo "1c229df93421001687f5e7a0db249c6ed7ee5700d1b4bfdecea50826ce14484b  research/artifacts/compact_unet.pt" | sha256sum -c -
exporter=$(mktemp -d)
trap 'rm -rf "$exporter"' EXIT
python -m venv "$exporter"
"$exporter/bin/python" -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.5.1
"$exporter/bin/python" -m pip install --no-cache-dir numpy==2.1.3 Pillow==11.0.0 scipy==1.14.1 opencv-python-headless==4.10.0.84 onnx==1.17.0 transformers==4.46.3 "huggingface-hub>=0.26,<1" matplotlib==3.9.2
FLOODSENSE_ONNX=0 FLOODSENSE_CPU_THREADS=2 USE_TF=0 "$exporter/bin/python" -m deployment.export_onnx
# Check the exported models are readable by the lean runtime.
FLOODSENSE_ONNX=1 FLOODSENSE_CPU_THREADS=1 python - <<'PY'
from research import onnx_runtime
from PIL import Image
im=Image.open("research/samples/10169.jpg").convert("RGB")
for kind in onnx_runtime.MODEL_CONFIG:
    result=onnx_runtime.predict(im,kind)
    assert result.shape==(10,im.height,im.width)
    print("Hosted model checked:",kind,flush=True)
PY
