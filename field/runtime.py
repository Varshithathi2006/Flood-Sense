"""Common pilot model and registered analysis grid for web and native."""
import os
from functools import lru_cache
import numpy as np
from PIL import Image


@lru_cache(maxsize=1)
def load_skip(path):
    import torch
    from field.segment import Segmenter
    model = Segmenter(True)
    model.load_state_dict(torch.load(path, map_location="cpu", weights_only=True))
    return model.eval()


def skip_mask(image):
    import torch
    from field.segment import pixels
    with torch.inference_mode():
        logits = load_skip(os.environ["FIELD_SEGMENT"])(pixels(image)[None])
        if not torch.isfinite(logits).all():
            raise ValueError("nonfinite segmentation")
        mask = logits.argmax(1)[0].numpy().astype("uint8")
    return np.asarray(Image.fromarray(mask).resize((512, 512), Image.Resampling.NEAREST))
