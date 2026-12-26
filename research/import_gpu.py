"""Validate and import a completed Colab artifact; no implicit model substitution."""
import argparse, json, math, shutil, tempfile, zipfile
from pathlib import Path
import numpy as np
from PIL import Image
import torch
from transformers import SegformerConfig, SegformerForSemanticSegmentation
from research.data import CLASSES, DATASET_REVISION, DATASET_SHA256, scores

NAMES={"segformer_b2.pt","segformer_b2_metrics.json"}
EXPECTED={"train":1445,"val":450,"test":448}
PRETRAINED="nvidia/segformer-b2-finetuned-ade-512-512 @ de01bae28967510f9ddd496c60a969357195400c"

def check_report(r):
    if not (r.get("status","").startswith("Completed") and r.get("dataset_revision")==DATASET_REVISION and r.get("dataset_sha256")==DATASET_SHA256 and r.get("split_counts")==EXPECTED and r.get("input_size")==[256,192] and r.get("evaluation_size")==[256,192] and r.get("pretrained")==PRETRAINED):
        raise ValueError("Report is incomplete or data/model provenance differs")
    hist=r["history"]; best=max(hist,key=lambda e:e["validation"]["miou"])
    if best["epoch"]!=r["best_epoch"]: raise ValueError("Checkpoint not selected by validation mIoU")
    cm=np.asarray(r["test"]["confusion_matrix"])
    if cm.shape!=(10,10) or not np.issubdtype(cm.dtype,np.integer) or np.any(cm<0) or cm.sum()<=0 or cm.sum()>EXPECTED["test"]*256*192:
        raise ValueError("Invalid confusion matrix")
    measured=scores(cm)
    for k in ("miou","macro_f1","pixel_accuracy"):
        if not math.isclose(r["test"][k],measured[k],abs_tol=1e-9): raise ValueError(f"Report mismatch: {k}")
    return measured

def main():
    p=argparse.ArgumentParser();p.add_argument("archive");p.add_argument("--out",default=str(Path(__file__).parent/"artifacts"));a=p.parse_args()
    torch.set_num_threads(4)
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as d:
        tmp=Path(d)
        with zipfile.ZipFile(a.archive) as z:
            if set(z.namelist())!=NAMES or len(z.namelist())!=2: raise ValueError("Archive must contain exactly the two expected artifacts")
            for name in NAMES:
                if z.getinfo(name).file_size>250_000_000: raise ValueError("Unexpected artifact size")
                with z.open(name) as src,(tmp/name).open("wb") as dst: shutil.copyfileobj(src,dst)
        report=json.loads((tmp/"segformer_b2_metrics.json").read_text());measured=check_report(report)
        ck=torch.load(tmp/"segformer_b2.pt",weights_only=True,map_location="cpu")
        cfg=SegformerConfig.from_dict(ck["config"])
        if ([cfg.id2label[i] for i in range(10)]!=CLASSES or cfg.num_labels!=10 or cfg.depths!=[3,4,6,3] or cfg.hidden_sizes!=[64,128,320,512] or (ck["width"],ck["height"],ck["epoch"])!=(256,192,report["best_epoch"])):
            raise ValueError("Model metadata mismatch")
        model=SegformerForSemanticSegmentation(cfg).eval()
        from research.model_compat import load_exact_segformer_state
        load_exact_segformer_state(model,ck["state_dict"])
        with torch.inference_mode():
            im=np.asarray(Image.open(Path(__file__).parent/"samples"/"10169.jpg").convert("RGB").resize((256,192)),dtype=np.float32)/255
            x=torch.from_numpy((im-np.array([.485,.456,.406],np.float32))/np.array([.229,.224,.225],np.float32)).permute(2,0,1)[None]
            y=model(pixel_values=x).logits
            if y.shape[1]!=10 or not torch.isfinite(y).all():raise ValueError("Checkpoint failed real-image inference")
        for n in NAMES: (tmp/n).replace(out/n)
    print("Imported and real-image inference verified:", {k:measured[k] for k in ("miou","macro_f1","pixel_accuracy")})
if __name__=="__main__":main()
