"""Strict inference, probability stitching and provenance. No silent fallback."""
from pathlib import Path
import os
import json
import numpy as np
from PIL import Image
from research.data import CLASSES
from research import onnx_runtime

ROOT=Path(__file__).resolve().parent
COMPACT=ROOT/"artifacts"/"compact_unet.pt"
B0=ROOT/"artifacts"/"segformer_b0.pt"
B2=ROOT/"artifacts"/"segformer_b2.pt"
B2_REPORT=ROOT/"artifacts"/"segformer_b2_metrics.json"
MODEL_REVISION="c1071c73c4e47189eda1d925e8491465dacf43cc"
MODEL_SOURCE="https://huggingface.co/rbh227/floodnet-segformer"
_MODELS={}

def _torch():
    import torch
    torch.set_num_threads(int(os.environ.get("FLOODSENSE_CPU_THREADS","4")))
    return torch

def _checkpoint_ready(path):
    """An unhydrated Git LFS pointer is not a usable checkpoint."""
    try:
        if not path.is_file() or path.stat().st_size < 1024: return False
        with path.open("rb") as f:
            return not f.read(64).startswith(b"version https://git-lfs.github.com/spec/v1")
    except OSError: return False

def b2_ready():
    # Never imply a partially trained or unverified artifact is deployment ready.
    if not (onnx_runtime.ready("b2") if onnx_runtime.enabled() else _checkpoint_ready(B2)) or not B2_REPORT.is_file(): return False
    try:
        r=json.loads(B2_REPORT.read_text())
        return (r.get("status","").startswith("Completed") and
                r.get("split_counts")=={"train":1445,"val":450,"test":448} and
                r.get("evaluation_size")==[256,192] and
                r.get("architecture","").startswith("SegFormer-B2") and
                r.get("test",{}).get("miou") is not None)
    except (OSError,ValueError,TypeError): return False

def available_models():
    local=os.environ.get("FLOODSENSE_RESEARCH_SEGFORMER_DIR")
    own=os.environ.get("FLOODSENSE_SEGFORMER_CHECKPOINT")
    return [
        {"id":"b2","name":"SegFormer-B2 · GPU-trained FloodNet","ready":b2_ready(),"detail":"Native-resolution GPU experiment; available only after importing a completed, evaluated checkpoint."},
        {"id":"b0","name":"SegFormer-B0 · FloodNet","ready":onnx_runtime.ready("b0") if onnx_runtime.enabled() else _checkpoint_ready(B0),"detail":"Transfer-learned FloodNet model; see measured held-out metrics."},
        {"id":"compact","name":"Compact U-Net · FloodNet","ready":onnx_runtime.ready("compact") if onnx_runtime.enabled() else _checkpoint_ready(COMPACT),"detail":"Locally trained research baseline; see measured metrics."},
        {"id":"segformer","name":"SegFormer · FloodNet","ready":not onnx_runtime.enabled() and bool((local and Path(local,"model.safetensors").is_file()) or (own and Path(own).is_file())),"detail":"Configured ten-class checkpoint; no automatic substitution."},
        {"id":"classical","name":"Classical CV · baseline","ready":True,"detail":"Color/texture heuristic; not a trained semantic model."}]

def _get_model(kind):
    if kind in _MODELS: return _MODELS[kind]
    torch=_torch()
    if kind=="compact":
        from research.train import CompactUNet
        ckpt=torch.load(COMPACT,map_location="cpu",weights_only=True)
        model=CompactUNet();model.load_state_dict(ckpt["state_dict"])
        info=(model.eval(),(ckpt["width"],ckpt["height"]),[.5]*3,[.5]*3)
    elif kind in ("b0","b2"):
        from transformers import SegformerForSemanticSegmentation, SegformerConfig
        if kind=="b2" and not b2_ready(): raise RuntimeError("Completed B2 evaluation and checkpoint required.")
        ckpt=torch.load(B0 if kind=="b0" else B2,map_location="cpu",weights_only=True)
        labels=[str(ckpt["config"]["id2label"].get(i,ckpt["config"]["id2label"].get(str(i),""))) for i in range(10)]
        if labels!=CLASSES: raise ValueError("Model label order differs from FloodNet.")
        model=SegformerForSemanticSegmentation(SegformerConfig.from_dict(ckpt["config"]))
        from research.model_compat import load_exact_segformer_state
        load_exact_segformer_state(model,ckpt["state_dict"])
        info=(model.eval(),(ckpt["width"],ckpt["height"]),[.485,.456,.406],[.229,.224,.225])
    elif kind=="segformer":
        from transformers import SegformerForSemanticSegmentation,SegformerConfig
        directory=os.environ.get("FLOODSENSE_RESEARCH_SEGFORMER_DIR")
        own=os.environ.get("FLOODSENSE_SEGFORMER_CHECKPOINT")
        if directory:
            model=SegformerForSemanticSegmentation.from_pretrained(directory,local_files_only=True,use_safetensors=True)
        elif own and Path(own).is_file():
            # Existing project B3 checkpoint is a full state dict; no encoder download.
            cfg=SegformerConfig(hidden_sizes=[64,128,320,512],depths=[3,4,18,3],decoder_hidden_size=768,num_attention_heads=[1,2,5,8],num_labels=10,id2label={i:c for i,c in enumerate(CLASSES)})
            model=SegformerForSemanticSegmentation(cfg)
            model.load_state_dict(torch.load(own,map_location="cpu",weights_only=True),strict=True)
        else: raise RuntimeError("No FloodNet SegFormer checkpoint configured.")
        labels=[str(model.config.id2label[i]).lower().replace(" ","-") for i in range(10)]
        if labels!=CLASSES: raise ValueError("Model label order differs from FloodNet.")
        info=(model.eval(),(512,512),[.485,.456,.406],[.229,.224,.225])
    else: raise ValueError("Unknown learned model.")
    _MODELS[kind]=info
    return info

def predict_probabilities(image, kind, size=None, tta=False):
    if onnx_runtime.enabled(): return onnx_runtime.predict(image,kind,size,tta)
    torch=_torch()
    model,native,mean,std=_get_model(kind)
    target=size or native
    # Preserve arbitrary aspect ratios for interactive inference; an explicit
    # size retains the external benchmark's original square preprocessing.
    if size is None:
        scaled=image.copy();scaled.thumbnail(target,Image.Resampling.BILINEAR)
        # Enlarge small images to their best fit, too.
        ratio=min(target[0]/image.width,target[1]/image.height)
        sw,sh=max(1,round(image.width*ratio)),max(1,round(image.height*ratio))
        scaled=image.resize((sw,sh),Image.Resampling.BILINEAR)
        left,top=(target[0]-sw)//2,(target[1]-sh)//2
        fitted=Image.new("RGB",target,tuple(round(x*255) for x in mean))
        fitted.paste(scaled,(left,top))
    else:
        fitted=image.resize(target,Image.Resampling.BILINEAR);left=top=0;sw,sh=target
    im=np.asarray(fitted,dtype=np.float32)/255.
    x=torch.from_numpy((im-np.array(mean,dtype=np.float32))/np.array(std,dtype=np.float32)).permute(2,0,1)[None]
    def predict(x):
        r=model(x); logits=r.logits if hasattr(r,"logits") else r
        return torch.nn.functional.interpolate(logits,size=(target[1],target[0]),mode="bilinear",align_corners=False).softmax(1)
    with torch.inference_mode():
        probs=predict(x)
        if tta: probs=(probs+predict(x.flip(-1)).flip(-1))/2
        probs=probs[:,:,top:top+sh,left:left+sw]
        probs=torch.nn.functional.interpolate(probs,size=(image.height,image.width),mode="bilinear",align_corners=False)
    return probs[0].numpy()

def starts(length,tile,stride):
    if length<=tile:return [0]
    return list(range(0,length-tile+1,stride))+([length-tile] if (length-tile)%stride else [])

def segment(image,model,detail=False,tta=False):
    # Preserve aspect, cap memory and number of tiles. Output mask and counts use same grid.
    limit=640 if onnx_runtime.enabled() else (1536 if detail else 768)
    image=image.copy(); image.thumbnail((limit,limit),Image.Resampling.LANCZOS)
    if model=="classical":
        import importlib, sys
        benchmark_dir=str(ROOT.parent/"models_benchmark")
        if benchmark_dir not in sys.path: sys.path.insert(0,benchmark_dir)
        method=importlib.import_module("models_benchmark.01_classical_thresholding").segment_classical_multiclass
        _,mask=method(np.asarray(image))
        return np.asarray(mask,dtype=np.uint8),None,{"width":image.width,"height":image.height,"mode":"heuristic"}
    if not detail:
        probs=predict_probabilities(image,model,tta=tta)
    else:
        # Whole-scene context + overlapped local predictions with smooth edge weighting.
        tw,th=512,384; sx,sy=384,288; w,h=image.size
        acc=np.zeros((10,h,w),np.float32); weights=np.zeros((h,w),np.float32)
        for y in starts(h,th,sy):
            for x in starts(w,tw,sx):
                crop=image.crop((x,y,min(w,x+tw),min(h,y+th)))
                p=predict_probabilities(crop,model,tta=tta)
                weight=np.maximum(np.outer(np.hanning(crop.height),np.hanning(crop.width)),.05).astype(np.float32)
                acc[:,y:y+crop.height,x:x+crop.width]+=p*weight
                weights[y:y+crop.height,x:x+crop.width]+=weight
        acc/=weights; acc*=.75
        acc+=.25*predict_probabilities(image,model,tta=tta)
        probs=acc
    return probs.argmax(0).astype(np.uint8),probs.max(0),{"width":image.width,"height":image.height,"mode":"overlap tiles + global context" if detail else "whole scene","tta":tta}
