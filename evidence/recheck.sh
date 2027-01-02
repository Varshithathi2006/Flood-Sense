#!/bin/bash
# Run from repo root using the installed local environments, caches and checkpoints.
set -e
export HF_HUB_OFFLINE=1
RUN_KIOS=1 RUN_LOCAL_MODELS=1 RUN_LOCAL_YOLO=1 ~/Flood-Sense/.venv/bin/python -B -m unittest discover -s tests -v > .local/recheck-python.log 2>&1
.local/yolo-env/bin/python -m pip check
.local/yolo-env/bin/python -B -m field.uav --verify
.local/yolo-env/bin/python -B -m field.audit_yolo > .local/recheck-yolo.txt
cmp .local/recheck-yolo.txt evidence/detection/audit.txt
~/Flood-Sense/.venv/bin/python -B -m field.verify > .local/recheck-seg.json
cmp .local/recheck-seg.json evidence/verified.json
python3 -B -m field.eval_guidance > .local/recheck-dev.json
cmp .local/recheck-dev.json evidence/guidance.json
python3 -B -m field.heldout > .local/recheck-heldout.json
cmp .local/recheck-heldout.json evidence/heldout-results.json
shasum -a 256 -c evidence/weights.sha256
shasum -a 256 -c evidence/detection/sha256.txt
node --check dashboard/app.js
cd mobile
export EXPO_NO_TELEMETRY=1 EXPO_OFFLINE=1 EXPO_NO_DOTENV=1 CI=1 EXPO_PUBLIC_FIELD_URL=http://127.0.0.1:5051
npm ls --all --offline > ../.local/recheck-npm.log
node --test queue.test.cjs > ../.local/recheck-node.log
node_modules/.bin/expo config --type public > ../.local/recheck-config.log
node_modules/.bin/expo install --check > ../.local/recheck-expo.log 2>&1
node_modules/.bin/expo export --platform ios --platform android --max-workers 2 --output-dir ../.local/recheck-export > ../.local/recheck-build.log 2>&1
shasum -a 256 ../.local/recheck-export/_expo/static/js/*/*.hbc
cd ..
python3 -B evidence/check_mobile.py
python3 -B evidence/check_scores.py
