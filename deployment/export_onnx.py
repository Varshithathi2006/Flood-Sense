"""Reproduce the FP32 hosted artifacts from the original checkpoints.
Run from the repository root with python -m deployment.export_onnx.
Requires requirements-research.txt, onnx==1.17.0 and onnxruntime==1.20.1.
"""
import torch
import onnx
from research.inference import _get_model
from research.onnx_runtime import model_path, MODEL_CONFIG

class Logits(torch.nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model=model
    def forward(self,x):
        result=self.model(x)
        return result.logits if hasattr(result,"logits") else result

for kind in MODEL_CONFIG:
    model,(w,h),_,_ = _get_model(kind)
    path = model_path(kind)
    with torch.inference_mode():
        torch.onnx.export(Logits(model), torch.zeros(1,3,h,w), str(path),
                          input_names=["pixel_values"], output_names=["logits"],
                          opset_version=17, do_constant_folding=True)
    onnx.checker.check_model(str(path))
    print(path,path.stat().st_size)
