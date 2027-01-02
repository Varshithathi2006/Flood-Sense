"""Offline KIOS experiment. Training never receives a test path."""
from pathlib import Path
import argparse
import json
import os
import sys
from field.uav import ROOT, NAMES, sha, verify

WEIGHTS = Path(".local/yolo11n.pt")
BASE_SHA = "0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1"
RUN = Path(".local/rgb-experiment")
BEST = RUN / "weights/best.pt"


def offline():
    os.environ.update(YOLO_OFFLINE="true", YOLO_AUTOINSTALL="false",
                      YOLO_CONFIG_DIR=str(Path(".local/ultralytics").resolve()),
                      MPLCONFIGDIR=str(Path(".local/mpl").resolve()))
    def guard(event, args):
        if event in ("socket.connect", "socket.getaddrinfo", "socket.sendto"):
            raise OSError("offline experiment")
    sys.addaudithook(guard)
    import torch
    torch.set_num_threads(4)
    from ultralytics import settings
    settings.update({"sync": False})


def train(device):
    from field.detect import yolo
    if RUN.exists():
        raise FileExistsError("Use a clean experiment directory")
    cfg = dict(path=str(ROOT.resolve()), names=NAMES, train="images/train", val="images/val")
    config = Path(".local/kios-training.yaml")
    config.write_text(json.dumps(cfg))
    model = yolo(WEIGHTS)
    model.train(data=str(config.resolve()), device=device, epochs=30, batch=8, imgsz=640,
                seed=42, workers=0, project=str(RUN.parent.resolve()), name=RUN.name,
                amp=False, plots=False, save=True, val=True, split="val", verbose=False)
    if Path(model.trainer.best).resolve() != BEST.resolve():
        raise ValueError("unexpected checkpoint location")
    (RUN/"selection.json").write_text(json.dumps({
        "criterion": "Ultralytics validation mAP50-95", "sha256": sha(BEST.read_bytes()),
        "data_manifest": sha(Path("evidence/uav.json").read_bytes()),
        "device": device, "best_fitness": float(model.trainer.best_fitness)
    }, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["train"])
    parser.add_argument("--device", default="mps")
    args = parser.parse_args()
    if sha(WEIGHTS.read_bytes()) != BASE_SHA:
        raise ValueError("base checkpoint changed")
    print(verify())
    offline()
    train(args.device)
