"""Small CPU pilot. Frozen membership follows repository LFS pointer order."""
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
import torch
from torch import nn
from torch.nn import functional as F
from models_benchmark.utils.dataset_loader import COLOR_PALETTE

SIZE = 160
COUNTS = dict(train=29, val=12, test=24)
CACHE = Path(".local")


def manifest():
    seen = set()
    rows = {}
    for split, count in COUNTS.items():
        pairs = []
        for p in sorted(Path("FloodNet").glob(f"*/{split}/*-org-img/*.jpg"))[:count]:
            m = Path(f"FloodNet/ColorMasks-FloodNetv1/ColorMasks-{split.title()}Set/{p.stem}_lab.png")
            pair = {str(f): f.read_text().split("sha256:")[1].split()[0] for f in (p, m)}
            if seen.intersection([p.stem, pair[str(p)]]):
                raise ValueError("duplicate image or split leakage")
            seen.update([p.stem, pair[str(p)]])
            pairs.append(pair)
        if len(pairs) != count:
            raise ValueError(split)
        if split == "train":
            # Published LFS object 8924.jpg passes SHA256 but fails strict JPEG decode.
            pairs = [pair for pair in pairs if Path(next(iter(pair))).stem != "8924"]
        rows[split] = pairs
    return rows


def encode(rgb):
    y = np.full(rgb.shape[:2], 255, np.int64)
    for i, (_, color) in COLOR_PALETTE.items():
        y[(rgb == color).all(-1)] = i
    if (y == 255).all():
        raise ValueError("no recognized labels")
    return torch.from_numpy(y)


def pixels(image):
    return torch.tensor(np.asarray(image.resize((SIZE, SIZE), Image.Resampling.BILINEAR)),
                        dtype=torch.float32).permute(2, 0, 1) / 255


def data(pairs):
    xs, ys = [], []
    for pair in pairs:
        for name, digest in pair.items():
            if hashlib.sha256((CACHE / name).read_bytes()).hexdigest() != digest:
                raise ValueError(f"hash mismatch: {name}")
        photo, mask = pair
        with Image.open(CACHE / photo) as im:
            xs.append(pixels(im.convert("RGB")))
        with Image.open(CACHE / mask) as im:
            ys.append(encode(np.asarray(im.convert("RGB").resize((SIZE, SIZE), Image.Resampling.NEAREST))))
    return torch.stack(xs), torch.stack(ys)


def block(a, b):
    return nn.Sequential(nn.Conv2d(a, b, 3, padding=1), nn.BatchNorm2d(b), nn.ReLU(),
                         nn.Conv2d(b, b, 3, padding=1), nn.BatchNorm2d(b), nn.ReLU())


class Segmenter(nn.Module):
    def __init__(self, improved):
        super().__init__()
        self.stem = block(3, 12)
        self.context = nn.Sequential(nn.MaxPool2d(2), block(12, 24))
        self.deep = nn.Sequential(nn.MaxPool2d(2), block(24, 48)) if improved else None
        self.head = nn.Sequential(block(84 if improved else 24, 16), nn.Conv2d(16, 10, 1))

    def forward(self, x):
        low = self.stem(x)
        mid = self.context(low)
        if self.deep is None:
            return F.interpolate(self.head(mid), size=x.shape[-2:], mode="bilinear")
        return self.head(torch.cat([low, F.interpolate(mid, scale_factor=2),
                                    F.interpolate(self.deep(mid), scale_factor=4)], 1))


def objective(z, y):
    valid = y != 255
    truth = F.one_hot(y.masked_fill(~valid, 0), 10).movedim(-1, 1) * valid[:, None]
    prob = z.softmax(1) * valid[:, None]
    axes = (0, 2, 3)
    dice = (2 * (prob * truth).sum(axes) + 1) / ((prob + truth).sum(axes) + 1)
    return F.cross_entropy(z, y, ignore_index=255) + 1 - dice.mean()


def metrics(pred, y):
    valid = y != 255
    matrix = torch.bincount(10*y[valid]+pred[valid], minlength=100).reshape(10, 10)
    hit = matrix.diag()
    union = matrix.sum(0) + matrix.sum(1) - hit
    iou = {COLOR_PALETTE[i][0]: int(hit[i])/int(n) if n else None for i, n in enumerate(union)}
    return dict(iou=iou, miou=float(np.mean([v for v in iou.values() if v is not None])),
                accuracy=int(hit.sum())/int(matrix.sum()), ignored=int((~valid).sum()),
                confusion=matrix.tolist())


@torch.no_grad()
def score(model, split):
    x, y = split
    return metrics(torch.cat([model.eval()(b).argmax(1) for b in x.split(4)]), y)


def train(improved, train_set, val, epochs=10):
    torch.manual_seed(42)
    model = Segmenter(improved)
    opt = torch.optim.AdamW(model.parameters(), lr=.003)
    x, y = train_set
    best = -1
    path = CACHE / ("skip.pt" if improved else "baseline.pt")
    for epoch in range(epochs):
        model.train()
        for ids in torch.randperm(len(x)).split(4):
            a, b = x[ids], y[ids]
            if torch.rand(()) < .5:
                a, b = a.flip(-1), b.flip(-1)
            a = (a * (.85 + .3 * torch.rand(len(a), 1, 1, 1))).clamp(0, 1)
            opt.zero_grad()
            objective(model(a), b).backward()
            opt.step()
        value = score(model, val)["miou"]
        print(path, epoch+1, value, flush=True)
        if value > best:
            best, selected = value, epoch+1
            torch.save(model.state_dict(), path)
    model.load_state_dict(torch.load(path, weights_only=True))
    return model.eval(), dict(epoch=selected, validation_miou=best)


if __name__ == "__main__":
    torch.set_num_threads(4)
    splits = manifest()
    from field.verify import inspect
    print("Verified pairs", inspect(splits), "Excluded train 8924.jpg")
    train_data, val = data(splits["train"]), data(splits["val"])
    models = {name: train(name == "skip", train_data, val) for name in ("baseline", "skip")}
    test = data(splits["test"])
    report = {name: {**info, "test": score(net, test)} for name, (net, info) in models.items()}
    (CACHE / "pilot.json").write_text(json.dumps(dict(splits=splits, results=report), indent=2))
