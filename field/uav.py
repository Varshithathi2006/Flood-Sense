"""Offline KIOS RGB pilot. Process only complete files from verified archive prefixes."""
from collections import Counter
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import re
import struct
from zipfile import ZipFile
import zlib

from PIL import Image, ImageFile

SOURCE = Path(".local/rgb")
ROOT = Path(".local/kios-rgb")
NAMES = ["person", "car"]
PREFIX = 12 * 1024**2
LABEL_MD5 = "c96e37d0b7ecfa191551778d4cf8c780"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def header(data, pos):
    magic, _, flags, method, _, _, crc, size, length, n, extra = struct.unpack_from(
        "<4s5H3I2H", data, pos)
    if magic != b"PK\x03\x04" or flags & 1:
        raise ValueError("invalid local header")
    name = data[pos+30:pos+30+n].decode("ascii")
    return name, pos+30+n+extra, method, flags, crc, size, length


def members(prefix, seq):
    if len(prefix) != PREFIX:
        raise ValueError("unexpected range length")
    outer, offset, method, *_ = header(prefix, 0)
    archive, video = outer.split("/")
    video = video.removesuffix(".zip")
    if method != 8 or not re.fullmatch(rf"DJI_\d{{14}}_{seq:04d}_D", video):
        raise ValueError("wrong video")
    data = zlib.decompressobj(-15).decompress(prefix[offset:], 2*PREFIX)
    directory, pos, method, *_ = header(data, 0)
    if directory != video + "/" or method != 0:
        raise ValueError("wrong video folder")
    index = 0
    while pos + 30 <= len(data):
        path, start, method, flags, *_ = header(data, pos)
        if path != f"{video}/frame_{index:06d}.jpg" or method != 8 or not flags & 8:
            raise ValueError("unexpected inner archive format")
        decoder = zlib.decompressobj(-15)
        raw = decoder.decompress(data[start:], 8*1024**2)
        if decoder.unconsumed_tail:
            raise ValueError("oversize member")
        if not decoder.eof:
            break
        end = len(data)-len(decoder.unused_data)
        if end+16 > len(data):
            break
        descriptor = struct.unpack_from("<4sIII", data, end)
        if descriptor != (b"PK\x07\x08", zlib.crc32(raw), end-start, len(raw)):
            raise ValueError(f"CRC or size mismatch {path}")
        yield path, raw
        pos = end+16
        index += 1


def decode(raw):
    ImageFile.LOAD_TRUNCATED_IMAGES = False
    if not raw.endswith(b"\xff\xd9"):
        raise ValueError("truncated JPEG")
    with Image.open(io.BytesIO(raw), formats=["JPEG"]) as im:
        if im.mode != "RGB" or im.width*im.height > 20000000:
            raise ValueError("unexpected image mode or size")
        im.load()
        return im.copy()


def labels(raw):
    lines, adjusted = [], 0
    for row in raw.decode("ascii").splitlines():
        if len(row.split()) != 5:
            raise ValueError("expected five annotation fields")
        category, *values = row.split()
        if any(not re.fullmatch(r"(?:[01](?:[.]\d{1,9})?|[.]\d{1,9})", v) for v in values):
            raise ValueError("invalid normalized decimal")
        x, y, w, h = map(Fraction, values)
        if category not in ("0", "1") or not (0 < w <= 1 and 0 < h <= 1 and
                0 < x < 1 and 0 < y < 1):
            raise ValueError("invalid box")
        # Six-decimal source rounding can put an edge half a millionth outside.
        if max(w/2-x, x+w/2-1, h/2-y, y+h/2-1) > Fraction(1, 1_000_000):
            raise ValueError("out of bounds")
        width, height = min(w, 2*x, 2*(1-x)), min(h, 2*y, 2*(1-y))
        if width < w or height < h:
            adjusted += 1
            if min(width, height) <= Fraction(1, 10**9):
                raise ValueError("degenerate box after rounding correction")
            # Input is on a decimal grid. Retain centers and round inward by one nanounit.
            dims = [f"0.{int(side * 10**9)-1:09d}" for side in (width, height)]
            row = " ".join([category, *values[:2], *dims])
        lines.append(row)
    if not lines or len(set(lines)) != len(lines):
        raise ValueError("empty or duplicate annotation")
    return ("\n".join(lines)+"\n").encode(), adjusted


# Group apparent revisits across altitudes. These are local pilot assignments.
SPLITS = {"train": (2, 3, 7, 8, 11), "val": (1, 6), "test": (4, 5, 9, 10)}


def prepare():
    import tempfile
    from field.detect import dataset
    if ROOT.exists():
        raise FileExistsError("Refusing to overwrite an existing prepared dataset")
    label_path = SOURCE / "YOLO.zip"
    if hashlib.md5(label_path.read_bytes()).hexdigest() != LABEL_MD5:
        raise ValueError("annotation archive checksum mismatch")
    seen, pixels = set(), set()
    report = {"source": "https://doi.org/10.5281/zenodo.21216709", "classes": NAMES,
              "label_sha256": sha(label_path.read_bytes()), "sequences": {}, "splits": {}, "pairs": []}
    with ZipFile(label_path) as z, tempfile.TemporaryDirectory(dir=ROOT.parent) as tmp:
        if z.testzip() or len(set(z.namelist())) != len(z.namelist()):
            raise ValueError("invalid or ambiguous annotation archive")
        if z.read("YOLO/obj.names").decode().splitlines() != ["Human", "Car"]:
            raise ValueError("unexpected class order")
        for split, numbers in SPLITS.items():
            imgs, txts = [Path(tmp)/kind/split for kind in ("images", "labels")]
            imgs.mkdir(parents=True)
            txts.mkdir(parents=True)
            totals = Counter()
            for n in numbers:
                data = (SOURCE / f"{n:04}.part").read_bytes()
                seq = Counter()
                for path, raw in members(data, n):
                    im = decode(raw)
                    if im.size != (1920, 1080):
                        raise ValueError(path)
                    digest, decoded = sha(raw), sha(im.tobytes())
                    if digest in seen or decoded in pixels:
                        raise ValueError("repeated frame")
                    seen.add(digest)
                    pixels.add(decoded)
                    video, name = path.split("/")
                    label = f"YOLO/{n:02}D/{Path(name).stem}.txt"
                    original = z.read(label)
                    normalized, adjusted = labels(original)
                    counts = Counter(int(line.split()[0]) for line in normalized.splitlines())
                    seq.update(images=1, person=counts[0], car=counts[1], adjusted=adjusted)
                    stem = video+"_"+Path(name).stem
                    (imgs / (stem+".jpg")).write_bytes(raw)
                    (txts / (stem+".txt")).write_bytes(normalized)
                    report["pairs"].append(dict(split=split, image=path, label=label,
                        image_sha256=digest, rgb_sha256=decoded, source_label_sha256=sha(original),
                        label_sha256=sha(normalized), person=counts[0], car=counts[1], adjusted=adjusted))
                if not seq["images"]:
                    raise ValueError(f"no complete frames for {n}")
                report["sequences"][n] = dict(seq, split=split, prefix_sha256=sha(data))
                totals.update(seq)
            report["splits"][split] = dict(totals)
        dataset(Path(tmp), NAMES)
        (Path(tmp)/"manifest.json").write_text(json.dumps(report, indent=2)+"\n")
        Path(tmp).rename(ROOT)
    print(report["splits"])


def verify(root=ROOT):
    from field.detect import dataset
    frozen = Path(__file__).resolve().parents[1]/"evidence/uav.json"
    report = json.loads(frozen.read_text())
    if report != json.loads((root/"manifest.json").read_text()):
        raise ValueError("manifest changed")
    expected = set()
    for pair in report["pairs"]:
        split = pair["split"]
        video, filename = pair["image"].split("/")
        if int(video.split("_")[2]) not in SPLITS[split]:
            raise ValueError("wrong sequence assignment")
        stem = video+"_"+Path(filename).stem
        for folder, suffix, key in (("images", ".jpg", "image_sha256"), ("labels", ".txt", "label_sha256")):
            path = root/folder/split/(stem+suffix)
            expected.add(path)
            if sha(path.read_bytes()) != pair[key]:
                raise ValueError(f"unexpected content {path}")
    actual = {p for folder in ["images", "labels"] for p in (root/folder).rglob("*")
              if p.is_file() and p.suffix != ".cache"}
    if expected != actual:
        raise ValueError("missing or extra files")
    dataset(root, NAMES)
    return report["splits"]


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true")
    if not parser.parse_args().verify:
        prepare()
    print(verify())
