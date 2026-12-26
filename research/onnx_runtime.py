"""Lossless FP32 ONNX inference for memory-constrained hosted Python deployments."""
import gc
import os
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

ARTIFACTS = Path(__file__).parent / "artifacts"
MODEL_CONFIG = {
    "b2": ("segformer_b2.onnx", (256, 192), [.485,.456,.406], [.229,.224,.225]),
    "b0": ("segformer_b0.onnx", (128, 96), [.485,.456,.406], [.229,.224,.225]),
    "compact": ("compact_unet.onnx", (128, 96), [.5]*3, [.5]*3),
}
_SESSION = None
_KIND = None

def enabled():
    return os.environ.get("FLOODSENSE_ONNX", "0") == "1"

def model_path(kind):
    return ARTIFACTS / MODEL_CONFIG[kind][0]

def ready(kind):
    return kind in MODEL_CONFIG and model_path(kind).is_file() and model_path(kind).stat().st_size > 10_000

def session(kind):
    global _SESSION, _KIND
    if _SESSION is not None and _KIND == kind:
        return _SESSION
    # Retain just one model in memory on the free CPU tier.
    _SESSION = None
    _KIND = None
    gc.collect()
    if not ready(kind):
        raise RuntimeError("Verified ONNX model asset is missing. No fallback was used.")
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.intra_op_num_threads = int(os.environ.get("FLOODSENSE_CPU_THREADS","1"))
    options.inter_op_num_threads = 1
    options.enable_cpu_mem_arena = False
    options.enable_mem_pattern = False
    options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
    _SESSION = ort.InferenceSession(str(model_path(kind)), sess_options=options, providers=["CPUExecutionProvider"])
    _KIND = kind
    return _SESSION

def resize_channels(a, size):
    # OpenCV linear interpolation uses the same half-pixel coordinate convention
    # as torch interpolate(..., align_corners=False).
    if (a.shape[2], a.shape[1]) == size:
        return a
    return np.stack([cv2.resize(ch,size,interpolation=cv2.INTER_LINEAR) for ch in a])

def predict(image, kind, size=None, tta=False):
    _, native, mean, std = MODEL_CONFIG[kind]
    target = size or native
    if tuple(target) != native:
        raise ValueError("The hosted ONNX export supports its native input grid only.")
    if size is None:
        ratio=min(target[0]/image.width,target[1]/image.height)
        sw,sh=max(1,round(image.width*ratio)),max(1,round(image.height*ratio))
        left,top=(target[0]-sw)//2,(target[1]-sh)//2
        fitted=Image.new("RGB",target,tuple(round(x*255) for x in mean))
        fitted.paste(image.resize((sw,sh),Image.Resampling.BILINEAR),(left,top))
    else:
        fitted=image.resize(target,Image.Resampling.BILINEAR)
        left=top=0;sw,sh=target
    x=((np.asarray(fitted,dtype=np.float32)/255.-np.asarray(mean,dtype=np.float32))/np.asarray(std,dtype=np.float32)).transpose(2,0,1)[None]
    runner=session(kind)
    def one(array):
        logits=runner.run(["logits"],{"pixel_values":np.ascontiguousarray(array)})[0][0]
        logits=resize_channels(logits,target)
        logits-=logits.max(axis=0,keepdims=True)
        np.exp(logits,out=logits)
        logits/=logits.sum(axis=0,keepdims=True)
        return logits
    probs=one(x)
    if tta:
        probs+=one(x[:,:,:,::-1])[:,:,::-1]
        probs*=.5
    return resize_channels(probs[:,top:top+sh,left:left+sw],image.size)
