"""Local-only diagnostic overlays, one fixed frame per sequence."""
from PIL import Image, ImageDraw
from field.uav import ROOT, SPLITS, decode


def overlay(seq, split):
    frame = next((ROOT/"images"/split).glob(f"*_{seq:04d}_D_frame_000000.jpg"))
    labels = ROOT/"labels"/split/(frame.stem+".txt")
    im = decode(frame.read_bytes())
    draw = ImageDraw.Draw(im)
    for row in labels.read_text().splitlines():
        cls, x, y, w, h = map(float, row.split())
        box = ((x-w/2)*im.width, (y-h/2)*im.height, (x+w/2)*im.width, (y+h/2)*im.height)
        draw.rectangle(box, outline="#ff2777" if cls == 0 else "#26ffdd", width=3)
    draw.rectangle((0, 0, 425, 39), fill="black")
    draw.text((5, 3), f"{seq:02d} {split}   pink person   cyan car", fill="white", font_size=24)
    return im


if __name__ == "__main__":
    for split, sequences in SPLITS.items():
        for n in sequences:
            overlay(n, split).resize((960, 540)).save(ROOT.parent/f"view-{n}.jpg", quality=92)
