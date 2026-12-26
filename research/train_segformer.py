"""Fine-tune an ADE20K-initialized SegFormer-B0 on the compact FloodNet data."""
import argparse,json,time,random
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from torch.utils.data import DataLoader
from transformers import SegformerForSemanticSegmentation
from research.train import FloodData
from research.data import CLASSES, DATASET_REVISION, read_mask, confusion, scores

def logits(model,x):
    # FloodData outputs [-1,1]; convert to ImageNet normalization.
    mean=x.new_tensor([.485,.456,.406])[None,:,None,None]
    std=x.new_tensor([.229,.224,.225])[None,:,None,None]
    x=((x*.5+.5)-mean)/std
    return F.interpolate(model(x).logits,size=x.shape[-2:],mode="bilinear",align_corners=False)

def evaluate(model,loader,device):
    model.eval(); cm=np.zeros((10,10),dtype=np.int64)
    with torch.inference_mode():
        for x,y in loader:cm+=confusion(logits(model,x.to(device)).argmax(1).cpu().numpy(),y.numpy())
    return scores(cm)

def main():
    p=argparse.ArgumentParser(); p.add_argument("--data",required=True);p.add_argument("--pretrained",required=True);p.add_argument("--epochs",type=int,default=15);p.add_argument("--threads",type=int,default=6);p.add_argument("--batch",type=int,default=12);p.add_argument("--width",type=int,default=256);p.add_argument("--height",type=int,default=192);p.add_argument("--out",default="research/artifacts");a=p.parse_args()
    torch.set_num_threads(a.threads);torch.manual_seed(42);random.seed(42);np.random.seed(42)
    device="cuda" if torch.cuda.is_available() else "cpu"
    model=SegformerForSemanticSegmentation.from_pretrained(a.pretrained,local_files_only=True,use_safetensors=True,num_labels=10,id2label={i:n for i,n in enumerate(CLASSES)},label2id={n:i for i,n in enumerate(CLASSES)},ignore_mismatched_sizes=True).to(device)
    train,val,test=[FloodData(a.data,s,(a.width,a.height),s=="train") for s in ["train","val","test"]]
    ids=[{p.stem for p,_ in d.items} for d in [train,val,test]]
    if any(ids[i]&ids[j] for i,j in [(0,1),(0,2),(1,2)]):raise ValueError("Split IDs overlap")
    data=[DataLoader(d,batch_size=a.batch,shuffle=i==0,drop_last=i==0) for i,d in enumerate([train,val,test])]
    counts=np.zeros(10)
    for _,m in train.items:
        mask=read_mask(m);counts+=np.bincount(mask[mask<10],minlength=10)
    weights=torch.tensor(np.clip((counts.mean()/np.maximum(counts,1))**.25,.5,4),dtype=torch.float32,device=device)
    opt=torch.optim.AdamW([{"params":model.segformer.parameters(),"lr":0.00012},{"params":model.decode_head.parameters(),"lr":0.0005}],weight_decay=.01)
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True); ckpt=out/"segformer_b0.pt"; metrics=out/"segformer_b0_metrics.json"
    best=-1;history=[];start=time.time()
    for epoch in range(1,a.epochs+1):
        model.train(); running=0
        for step,(x,y) in enumerate(data[0]):
            x,y=x.to(device),y.to(device);opt.zero_grad();pred=logits(model,x)
            ce=F.cross_entropy(pred,y,weight=weights,ignore_index=255)
            valid=y!=255; targets=F.one_hot(y.masked_fill(~valid,0),10).permute(0,3,1,2)*valid[:,None]
            prob=pred.softmax(1)*valid[:,None];inter=(prob*targets).sum((0,2,3));sum_p=prob.sum((0,2,3));sum_g=targets.sum((0,2,3))
            present=sum_g>0;dice=1-((2*inter+1)/(sum_p+sum_g+1))[present].mean()
            loss=ce+.5*dice;loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step();running+=loss.item()
            if step%40==0:print(f"epoch {epoch} step {step}/{len(data[0])} loss {loss.item():.3f}",flush=True)
        v=evaluate(model,data[1],device);history.append({"epoch":epoch,"loss":running/len(data[0]),"validation":v})
        print(f"epoch {epoch}: val mIoU {v['miou']:.4f}, elapsed {time.time()-start:.1f}s",flush=True)
        if v["miou"]>best:
            best=v["miou"];torch.save({"state_dict":model.state_dict(),"config":model.config.to_dict(),"width":a.width,"height":a.height,"epoch":epoch},ckpt)
        metrics.write_text(json.dumps({"architecture":"SegFormer-B0 transfer learning","dataset_revision":DATASET_REVISION,"status":"Training; validation only","history":history,"input_size":[a.width,a.height]},indent=2))
    checkpoint=torch.load(ckpt,map_location=device,weights_only=True);model.load_state_dict(checkpoint["state_dict"])
    test_scores=evaluate(model,data[2],device)
    result={"architecture":"SegFormer-B0 transfer learning","pretrained":"nvidia/segformer-b0-finetuned-ade-512-512 @ 489d5cd81a0b59fab9b7ea758d3548ebe99677da","dataset_revision":DATASET_REVISION,"split_counts":{"train":len(train),"val":len(val),"test":len(test)},"input_size":[a.width,a.height],"best_epoch":checkpoint["epoch"],"status":"Completed; validation-selected; publisher-provided splits, event independence unverified.","history":history,"test":test_scores,"training_seconds":time.time()-start}
    metrics.write_text(json.dumps(result,indent=2));print("TEST",test_scores["miou"],test_scores["pixel_accuracy"],flush=True)
if __name__=="__main__":main()
