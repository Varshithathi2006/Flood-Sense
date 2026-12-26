"""Train a lightweight U-Net on the compact FloodNet mirror. No test-based selection."""
import argparse, json, random, time
from pathlib import Path
import numpy as np
from PIL import Image
import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset
from research.data import pairs, read_mask, confusion, scores, DATASET_REVISION

class Block(nn.Sequential):
    def __init__(self,a,b):
        super().__init__(nn.Conv2d(a,b,3,padding=1,bias=False),nn.BatchNorm2d(b),nn.ReLU(inplace=True),
                         nn.Conv2d(b,b,3,padding=1,bias=False),nn.BatchNorm2d(b),nn.ReLU(inplace=True))

class CompactUNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.a=Block(3,12); self.b=Block(12,24); self.c=Block(24,48); self.d=Block(48,64)
        self.pool=nn.MaxPool2d(2)
        self.u3=nn.ConvTranspose2d(64,48,2,2); self.r3=Block(96,48)
        self.u2=nn.ConvTranspose2d(48,24,2,2); self.r2=Block(48,24)
        self.u1=nn.ConvTranspose2d(24,12,2,2); self.r1=Block(24,12)
        self.out=nn.Conv2d(12,10,1)
    def forward(self,x):
        a=self.a(x); b=self.b(self.pool(a)); c=self.c(self.pool(b)); d=self.d(self.pool(c))
        d=self.r3(torch.cat([self.u3(d),c],1)); d=self.r2(torch.cat([self.u2(d),b],1))
        return self.out(self.r1(torch.cat([self.u1(d),a],1)))

class FloodData(Dataset):
    def __init__(self, root, split, size=(256,192), aug=False):
        self.items=pairs(root,split); self.size=size; self.aug=aug
    def __len__(self): return len(self.items)
    def __getitem__(self,i):
        image,mask=self.items[i]
        with Image.open(image) as im: x=np.array(im.convert("RGB").resize(self.size,Image.Resampling.BILINEAR))
        y=np.array(Image.fromarray(read_mask(mask)).resize(self.size,Image.Resampling.NEAREST))
        if self.aug:
            if random.random()<.5: x=x[:,::-1]; y=y[:,::-1]
            if random.random()<.5: x=x[::-1]; y=y[::-1]
            x=np.clip(x.astype(np.float32)*random.uniform(.87,1.13)+random.uniform(-8,8),0,255)
        x=torch.from_numpy(np.ascontiguousarray(x)).float().permute(2,0,1)/255
        return (x-.5)/.5, torch.from_numpy(np.ascontiguousarray(y)).long()

def evaluate(model,loader,device):
    model.eval(); cm=np.zeros((10,10),dtype=np.int64)
    with torch.inference_mode():
        for x,y in loader:
            p=model(x.to(device)).argmax(1).cpu().numpy()
            cm+=confusion(p,y.numpy())
    return scores(cm)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--data",required=True); ap.add_argument("--epochs",type=int,default=20)
    ap.add_argument("--width",type=int,default=256); ap.add_argument("--height",type=int,default=192)
    ap.add_argument("--batch",type=int,default=12); ap.add_argument("--threads",type=int,default=6)
    ap.add_argument("--out",default="research/artifacts"); a=ap.parse_args()
    if a.width%8 or a.height%8: ap.error("dimensions must be divisible by 8")
    random.seed(42); np.random.seed(42); torch.manual_seed(42); torch.set_num_threads(a.threads)
    device="cuda" if torch.cuda.is_available() else "cpu"
    train=FloodData(a.data,"train",(a.width,a.height),True)
    val=FloodData(a.data,"val",(a.width,a.height))
    test=FloodData(a.data,"test",(a.width,a.height))
    ids=[{p.stem for p,_ in d.items} for d in [train,val,test]]
    if any(ids[i]&ids[j] for i,j in [(0,1),(0,2),(1,2)]): raise ValueError("Split IDs overlap")
    train_loader=DataLoader(train,batch_size=a.batch,shuffle=True)
    val_loader=DataLoader(val,batch_size=a.batch); test_loader=DataLoader(test,batch_size=a.batch)
    counts=np.zeros(10)
    for _,p in train.items:
        m=read_mask(p); counts+=np.bincount(m[m<10],minlength=10)
    weights=np.clip((counts.mean()/np.maximum(counts,1))**.35,.4,4.)
    lossfn=nn.CrossEntropyLoss(weight=torch.tensor(weights,dtype=torch.float32,device=device),ignore_index=255)
    model=CompactUNet().to(device); optim=torch.optim.AdamW(model.parameters(),lr=.002)
    out=Path(a.out); out.mkdir(parents=True,exist_ok=True)
    ckpt=out/"compact_unet.pt"; record=out/"compact_unet_metrics.json"
    history=[]; best=-1; start=time.time()
    for epoch in range(1,a.epochs+1):
        model.train(); total=0
        for step,(x,y) in enumerate(train_loader):
            x,y=x.to(device),y.to(device); optim.zero_grad(); logits=model(x); loss=lossfn(logits,y); loss.backward(); optim.step(); total+=loss.item()
            if step%40==0: print(f"epoch {epoch} batch {step}/{len(train_loader)} loss {loss.item():.3f}",flush=True)
        v=evaluate(model,val_loader,device)
        history.append({"epoch":epoch,"loss":total/len(train_loader),"validation":v})
        print(f"epoch {epoch}: validation mIoU={v['miou']:.4f}; elapsed {time.time()-start:.1f}s",flush=True)
        if v["miou"]>best:
            best=v["miou"]; torch.save({"state_dict":model.state_dict(),"width":a.width,"height":a.height,"epoch":epoch},ckpt)
        record.write_text(json.dumps({"dataset_revision":DATASET_REVISION,"split_counts":[len(train),len(val),len(test)],"history":history,"status":"validation only; training incomplete","input_size":[a.width,a.height]},indent=2))
    model.load_state_dict(torch.load(ckpt,weights_only=True,map_location=device)["state_dict"])
    t=evaluate(model,test_loader,device)
    report={"architecture":"Compact U-Net","dataset_revision":DATASET_REVISION,"split_counts":{"train":len(train),"val":len(val),"test":len(test)},"input_size":[a.width,a.height],"best_epoch":int(torch.load(ckpt,weights_only=True,map_location="cpu")["epoch"]),"history":history,"test":t,"training_seconds":time.time()-start,"status":"completed; publisher-provided split, event leakage not verified"}
    record.write_text(json.dumps(report,indent=2)); print("TEST", t["miou"],t["pixel_accuracy"],flush=True)
if __name__=="__main__": main()
