"""Self-contained FloodNet GPU experiment. Run in Colab or Kaggle with CUDA.
Pinned compact mirror, no test-set tuning; native-resolution evaluation.
Research only: official full-resolution imagery is a separate experiment.
"""
import argparse, hashlib, json, math, random, time, urllib.request, zipfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageEnhance
import torch
from torch.nn import functional as F
from torch.utils.data import Dataset, DataLoader, WeightedRandomSampler
from transformers import SegformerForSemanticSegmentation

CLASSES = ["background", "building-flooded", "building-non-flooded", "road-flooded", "road-non-flooded", "water", "tree", "vehicle", "pool", "grass"]
COLORS = [(0,0,0),(255,0,0),(180,120,120),(160,150,20),(140,140,140),(61,230,250),(0,82,255),(255,0,245),(255,235,0),(4,250,7)]
REV = "720ad46c990d6823018916f81b307504399b9cee"
SHA = "fb5b7b70b03b6358830fb6a707c840bd845b75ce1948ba031cd5eba4f912db4e"
PRETRAINED = "nvidia/segformer-b2-finetuned-ade-512-512"
PRETRAINED_REV = "de01bae28967510f9ddd496c60a969357195400c"
WIDTH, HEIGHT = 256, 192
MEAN = np.array([.485,.456,.406], np.float32)
STD = np.array([.229,.224,.225], np.float32)
EXPECTED = dict(train=1445, val=450, test=448)

def download(root):
    root.mkdir(parents=True,exist_ok=True)
    archive=root/"floodnet.zip"
    if not archive.exists():
        url=f"https://huggingface.co/datasets/doantrongthai/floodnet/resolve/{REV}/floodnet.zip"
        print("Downloading pinned FloodNet archive",flush=True)
        with urllib.request.urlopen(url,timeout=120) as response, archive.with_suffix(".part").open("wb") as f:
            while chunk:=response.read(1024*1024): f.write(chunk)
        archive.with_suffix(".part").replace(archive)
    with archive.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=SHA: raise ValueError("Dataset checksum mismatch")
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if not (root/name).resolve().is_relative_to(root.resolve()): raise ValueError("Unsafe archive path")
        z.extractall(root)
    datasets={}
    for split,n in EXPECTED.items():
        base=root/split
        images=sorted((base/f"{split}-org-img").glob("*.jpg"))
        masks={p.stem.removesuffix("_lab"):p for p in (base/f"{split}-label-img").glob("*.png")}
        if len(images)!=n or set(p.stem for p in images)!=set(masks): raise ValueError(f"Unexpected pairs: {split}")
        datasets[split]=[(p,masks[p.stem]) for p in images]
    ids=[{p.stem for p,_ in v} for v in datasets.values()]
    if any(ids[i]&ids[j] for i,j in [(0,1),(0,2),(1,2)]): raise ValueError("Overlapping split IDs")
    print("Verified SHA-256 and disjoint image IDs:",EXPECTED,flush=True)
    return datasets

def mask_read(path):
    with Image.open(path) as im:
        if im.mode in ("L","I","I;16","P"):
            a=np.asarray(im); return np.where((a>=0)&(a<10),a,255).astype(np.uint8)
        a=np.asarray(im.convert("RGB")); mask=np.full(a.shape[:2],255,np.uint8)
        for i,rgb in enumerate(COLORS): mask[np.all(a==rgb,axis=-1)]=i
        return mask

class FloodData(Dataset):
    def __init__(self, pairs, train=False):
        self.items=pairs;self.train=train
    def __len__(self): return len(self.items)
    def __getitem__(self,i):
        p,m=self.items[i]
        with Image.open(p) as im: image=im.convert("RGB")
        mask=Image.fromarray(mask_read(m))
        if image.size!=(WIDTH,HEIGHT) or mask.size!=(WIDTH,HEIGHT):
            image=image.resize((WIDTH,HEIGHT),Image.Resampling.BILINEAR);mask=mask.resize((WIDTH,HEIGHT),Image.Resampling.NEAREST)
        if self.train:
            if random.random()<.5: image=image.transpose(Image.Transpose.FLIP_LEFT_RIGHT);mask=mask.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            if random.random()<.25: image=image.transpose(Image.Transpose.FLIP_TOP_BOTTOM);mask=mask.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            if random.random()<.40:
                scale=random.uniform(.75,1); w,h=round(WIDTH*scale),round(HEIGHT*scale); x,y=random.randint(0,WIDTH-w),random.randint(0,HEIGHT-h)
                image=image.crop((x,y,x+w,y+h)).resize((WIDTH,HEIGHT),Image.Resampling.BILINEAR)
                mask=mask.crop((x,y,x+w,y+h)).resize((WIDTH,HEIGHT),Image.Resampling.NEAREST)
            if random.random()<.7:
                image=ImageEnhance.Brightness(image).enhance(random.uniform(.8,1.2))
                image=ImageEnhance.Contrast(image).enhance(random.uniform(.8,1.2))
                image=ImageEnhance.Color(image).enhance(random.uniform(.85,1.15))
        x=(np.asarray(image,dtype=np.float32)/255-MEAN)/STD
        return torch.from_numpy(x.transpose(2,0,1).copy()),torch.from_numpy(np.array(mask,dtype=np.int64))

def scores(cm):
    tp=cm.diagonal();gt=cm.sum(1);pred=cm.sum(0);union=gt+pred-tp
    div=lambda a,b:float(a/b) if b else None
    ious=[div(a,b) for a,b in zip(tp,union)];f1=[div(2*a,b) for a,b in zip(tp,gt+pred)]
    return dict(miou=float(np.mean([v for v in ious if v is not None])),macro_f1=float(np.mean([v for v in f1 if v is not None])),pixel_accuracy=float(tp.sum()/cm.sum()),valid_pixels=int(cm.sum()),per_class=[dict(id=i,name=n,iou=ious[i],f1=f1[i],support=int(gt[i]),precision=div(tp[i],pred[i]),recall=div(tp[i],gt[i])) for i,n in enumerate(CLASSES)],confusion_matrix=cm.tolist())

def logits(model,x):
    return F.interpolate(model(pixel_values=x).logits,size=x.shape[-2:],mode="bilinear",align_corners=False)

@torch.inference_mode()
def evaluate(model,loader):
    model.eval();cm=torch.zeros((10,10),dtype=torch.int64,device="cuda")
    for x,y in loader:
        x,y=x.cuda(non_blocking=True),y.cuda(non_blocking=True)
        with torch.autocast("cuda",dtype=torch.float16): p=logits(model,x).argmax(1)
        valid=y<10
        cm+=torch.bincount(y[valid]*10+p[valid],minlength=100).reshape(10,10)
    return scores(cm.cpu().numpy())

def atomic_json(path,result):
    tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(result,indent=2));tmp.replace(path)

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--epochs",type=int,default=18);parser.add_argument("--batch",type=int,default=12);parser.add_argument("--workers",type=int,default=2);parser.add_argument("--data",default="/content/floodnet");parser.add_argument("--out",default="/content/floodsense_gpu_artifacts");parser.add_argument("--patience",type=int,default=6);args=parser.parse_args()
    if not torch.cuda.is_available(): raise RuntimeError("GPU required. Select a free GPU runtime in Colab/Kaggle.")
    random.seed(42);np.random.seed(42);torch.manual_seed(42);torch.cuda.manual_seed_all(42);torch.set_num_threads(2)
    print("GPU:",torch.cuda.get_device_name(0),"PyTorch:",torch.__version__,flush=True)
    datasets=download(Path(args.data));out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    ck=out/"segformer_b2.pt";report=out/"segformer_b2_metrics.json"
    count=np.zeros(10);presence=[]
    for _,m in datasets["train"]:
        a=mask_read(m);c=np.bincount(a[a<10],minlength=10);count+=c;presence.append(c>max(5,.0005*a.size))
    presence=np.array(presence); rarity=np.sqrt(len(presence)/np.maximum(presence.sum(0),1))
    weights=np.clip(np.max(presence*rarity,axis=1),1,3)
    sampler=WeightedRandomSampler(torch.as_tensor(weights,dtype=torch.double),len(weights),replacement=True,generator=torch.Generator().manual_seed(42))
    kwargs=dict(batch_size=args.batch,num_workers=args.workers,pin_memory=True,persistent_workers=args.workers>0)
    tr=DataLoader(FloodData(datasets["train"],True),sampler=sampler,drop_last=True,**kwargs)
    va=DataLoader(FloodData(datasets["val"]),shuffle=False,**kwargs)
    te=DataLoader(FloodData(datasets["test"]),shuffle=False,**kwargs)
    model=SegformerForSemanticSegmentation.from_pretrained(PRETRAINED,revision=PRETRAINED_REV,num_labels=10,id2label=dict(enumerate(CLASSES)),label2id={n:i for i,n in enumerate(CLASSES)},ignore_mismatched_sizes=True).cuda()
    class_w=torch.tensor(np.clip((count.mean()/np.maximum(count,1))**.25,.5,4.),dtype=torch.float32,device="cuda")
    opt=torch.optim.AdamW([dict(params=model.segformer.parameters(),lr=8e-5),dict(params=model.decode_head.parameters(),lr=4e-4)],weight_decay=.01)
    total=args.epochs*len(tr);warm=max(1,len(tr)//2)
    schedule=torch.optim.lr_scheduler.LambdaLR(opt,lambda step:min(1,(step+1)/warm)*(.15+.85*(1+math.cos(math.pi*max(0,step-warm)/max(1,total-warm)))/2))
    scaler=torch.amp.GradScaler("cuda")
    best=-1;best_epoch=0;history=[];start=time.time()
    base=dict(architecture="SegFormer-B2 transfer learning",pretrained=PRETRAINED+" @ "+PRETRAINED_REV,dataset_revision=REV,dataset_sha256=SHA,split_counts=EXPECTED,input_size=[WIDTH,HEIGHT],evaluation_size=[WIDTH,HEIGHT],seed=42,device=torch.cuda.get_device_name(0),class_sampling="image-presence inverse-square-root (capped); weighted CE + Dice",notes="Compact mirror, native 256 × 192 labels; event independence unverified. Test evaluated once after validation selection.")
    for epoch in range(1,args.epochs+1):
        model.train();running=0
        for step,(x,y) in enumerate(tr,1):
            x,y=x.cuda(non_blocking=True),y.cuda(non_blocking=True)
            opt.zero_grad(set_to_none=True)
            with torch.autocast("cuda",dtype=torch.float16):
                pred=logits(model,x)
                valid=y!=255;target=F.one_hot(y.masked_fill(~valid,0),10).permute(0,3,1,2)*valid[:,None]
                prob=pred.float().softmax(1)*valid[:,None];inter=(prob*target).sum((0,2,3));ps=prob.sum((0,2,3));ts=target.sum((0,2,3));present=ts>0
                loss=F.cross_entropy(pred.float(),y,weight=class_w,ignore_index=255)+.65*(1-((2*inter+1)/(ps+ts+1))[present].mean())
            scaler.scale(loss).backward();scaler.unscale_(opt);torch.nn.utils.clip_grad_norm_(model.parameters(),1.0);scaler.step(opt);scaler.update();schedule.step();running+=float(loss.detach())
            if step%40==0: print(f"epoch {epoch}/{args.epochs} step {step}/{len(tr)} loss={running/step:.3f}",flush=True)
        v=evaluate(model,va);history.append(dict(epoch=epoch,loss=running/len(tr),validation=v))
        if v["miou"]>best:
            best=v["miou"];best_epoch=epoch
            tmp=ck.with_suffix(".tmp");torch.save(dict(state_dict={k:t.detach().cpu() for k,t in model.state_dict().items()},config=model.config.to_dict(),width=WIDTH,height=HEIGHT,epoch=epoch),tmp);tmp.replace(ck)
        atomic_json(report,{**base,"status":"Training; validation only","best_epoch":best_epoch,"history":history})
        print(f"epoch {epoch} validation mIoU={v['miou']:.4f} best={best:.4f} elapsed={time.time()-start:.0f}s",flush=True)
        if epoch-best_epoch>=args.patience: print("Early stopping based only on validation",flush=True);break
    model.load_state_dict(torch.load(ck,map_location="cpu",weights_only=True)["state_dict"],strict=True)
    test=evaluate(model,te)
    result={**base,"status":"Completed; validation-selected; test evaluated on fixed native grid","best_epoch":best_epoch,"history":history,"test":test,"training_seconds":time.time()-start}
    atomic_json(report,result)
    print("TEST:",json.dumps({k:test[k] for k in ("miou","macro_f1","pixel_accuracy")}),flush=True)
    with zipfile.ZipFile(out.parent/"FloodSense-GPU-results.zip","w",compression=zipfile.ZIP_STORED) as z:
        z.write(ck,ck.name);z.write(report,report.name)
    print("Export:",out.parent/"FloodSense-GPU-results.zip",flush=True)

if __name__=="__main__": main()
