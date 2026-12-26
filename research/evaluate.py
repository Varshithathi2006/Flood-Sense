"""Fixed-size dataset-level evaluation with auditable image IDs."""
import argparse,json,time
from pathlib import Path
import numpy as np
from PIL import Image
from research.data import pairs,read_mask,confusion,scores,DATASET_REVISION
from research.inference import predict_probabilities,segment

def main():
    p=argparse.ArgumentParser();p.add_argument("--data",required=True);p.add_argument("--model",choices=["b2","b0","compact","segformer","classical"],required=True);p.add_argument("--split",choices=["val","test"],default="test");p.add_argument("--limit",type=int,default=0);p.add_argument("--size",type=int,default=256);p.add_argument("--out",required=True);a=p.parse_args()
    items=pairs(a.data,a.split)
    if a.limit and a.limit<len(items):
        items=[items[i] for i in np.linspace(0,len(items)-1,a.limit,dtype=int)]
    matrix=np.zeros((10,10),np.int64); start=time.perf_counter(); examples=[]
    for idx,(image,mask) in enumerate(items):
        im=Image.open(image).convert("RGB"); gt=read_mask(mask)
        if a.model=="classical": pred,_,_=segment(im,a.model)
        else: pred=predict_probabilities(im,a.model,(a.size,a.size) if a.model=="segformer" else None).argmax(0)
        matrix+=confusion(pred,gt)
        examples.append(image.stem)
        if idx%10==0:print(f"{idx+1}/{len(items)}",flush=True)
    result={"model":a.model,"dataset_revision":DATASET_REVISION,"split":a.split,"samples":len(items),"image_ids":examples,"inference_input":a.size if a.model=="segformer" else "model native","provenance":("External model training provenance and preprocessing unknown." if a.model=="segformer" else "Publisher-provided split; event independence not verified."),"seconds":time.perf_counter()-start,**scores(matrix)}
    Path(a.out).write_text(json.dumps(result,indent=2)); print(result["miou"], result["pixel_accuracy"],flush=True)
if __name__=="__main__":main()
