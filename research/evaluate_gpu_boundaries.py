"""Boundary F1 at 2 native pixels on fixed held-out FloodNet labels.
Run once after checkpoint selection; never use it to tune hyperparameters.
"""
import argparse,json,zipfile
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from torch.utils.data import DataLoader
from transformers import SegformerConfig,SegformerForSemanticSegmentation
try:
    from floodsense_train_gpu import CLASSES, FloodData, download, logits
except ImportError:
    from research.train_gpu import CLASSES, FloodData, download, logits

def main():
    p=argparse.ArgumentParser();p.add_argument("--out",default="/content/floodsense_gpu_artifacts");p.add_argument("--data",default="/content/floodnet");p.add_argument("--batch",type=int,default=12);a=p.parse_args()
    out=Path(a.out);reportpath=out/"segformer_b2_metrics.json";ckpath=out/"segformer_b2.pt"
    r=json.loads(reportpath.read_text())
    if not r["status"].startswith("Completed"):raise ValueError("Training not completed")
    ck=torch.load(ckpath,map_location="cpu",weights_only=True)
    model=SegformerForSemanticSegmentation(SegformerConfig.from_dict(ck["config"])).cuda().eval()
    model.load_state_dict(ck["state_dict"],strict=True)
    root=Path(a.data);base=root/"test";images=sorted((base/"test-org-img").glob("*.jpg"));masks={p.stem.removesuffix("_lab"):p for p in (base/"test-label-img").glob("*.png")}
    if len(images)!=448 or {p.stem for p in images}!=set(masks):raise ValueError("Test split not intact")
    loader=DataLoader(FloodData([(p,masks[p.stem]) for p in images]),batch_size=a.batch,num_workers=2,pin_memory=True)
    sums=torch.zeros((4,10),dtype=torch.long,device="cuda")
    def pool(x,k):return F.max_pool2d(x.float(),k,stride=1,padding=k//2)>0
    def border(x):return x & pool(~x,3)
    with torch.inference_mode():
        for x,y in loader:
            x,y=x.cuda(non_blocking=True),y.cuda(non_blocking=True)
            with torch.autocast("cuda",dtype=torch.float16):pred=logits(model,x).argmax(1)
            valid=y<10; clear=~pool((~valid)[:,None],7)
            g=F.one_hot(y.masked_fill(~valid,0),10).permute(0,3,1,2).bool()
            z=F.one_hot(pred,10).permute(0,3,1,2).bool()
            gb=border(g)&clear;pb=border(z)&clear
            # Chebyshev distance <=2 pixels (5x5 neighborhood); class-specific.
            sums[0]+=pb.sum((0,2,3));sums[1]+=gb.sum((0,2,3))
            sums[2]+=(pb & pool(gb,5)).sum((0,2,3));sums[3]+=(gb & pool(pb,5)).sum((0,2,3))
    v=sums.cpu().numpy();classes=[]
    for i,name in enumerate(CLASSES):
        prec=float(v[2,i]/v[0,i]) if v[0,i] else (0. if v[1,i] else None);rec=float(v[3,i]/v[1,i]) if v[1,i] else (0. if v[0,i] else None)
        f1=None if prec is None or rec is None else 2*prec*rec/(prec+rec) if prec+rec else 0.
        classes.append(dict(id=i,name=name,boundary_f1=f1,precision=prec,recall=rec,predicted_boundary_pixels=int(v[0,i]),ground_truth_boundary_pixels=int(v[1,i])))
    r["boundary_evaluation"]=dict(tolerance_pixels=2,distance="Chebyshev",label_grid=[256,192],samples=448,macro_boundary_f1=float(np.mean([c["boundary_f1"] for c in classes if c["boundary_f1"] is not None])),per_class=classes,note="Class-specific interior boundary matching, ignoring pixels within 3 pixels of unknown labels. This tolerance is in compact native image pixels, not meters or full-resolution imagery.")
    reportpath.write_text(json.dumps(r,indent=2))
    with zipfile.ZipFile(out.parent/"FloodSense-GPU-results.zip","w",compression=zipfile.ZIP_STORED) as z:
        z.write(ckpath,ckpath.name);z.write(reportpath,reportpath.name)
    print("BOUNDARY:",json.dumps(r["boundary_evaluation"]),flush=True)
if __name__=="__main__":main()
