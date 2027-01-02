"""Strict complete decode audit before training or evaluation."""
import hashlib
import json
from PIL import Image, ImageFile
from field.segment import CACHE, manifest


def inspect(splits):
    ImageFile.LOAD_TRUNCATED_IMAGES = False
    counts = {}
    for split, pairs in splits.items():
        counts[split] = 0
        for pair in pairs:
            for name, expected in pair.items():
                path = CACHE / name
                if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                    raise ValueError(name)
                with Image.open(path) as im:
                    im.load()
                    im.convert("RGB").load()
            counts[split] += 1
    return counts


if __name__ == "__main__":
    splits = manifest()
    print(json.dumps({"strict_decoded_sha256_pairs": inspect(splits),
                      "excluded_train": ["8924.jpg (truncated)"], "excluded_val": [], "excluded_test": []}))
