"""Explicit optional download of hash-verified public LFS pairs. Never modify tracked pointers."""
import hashlib
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = "https://media.githubusercontent.com/media/Varshithathi2006/FloodSense/a5c2252082b20a11ba9ce72394557b8706b1b3da"


def fetch(path):
    out = Path(".local") / path
    digest = path.read_text().split("sha256:")[1].split()[0]
    if out.exists() and hashlib.sha256(out.read_bytes()).hexdigest() == digest:
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(["curl", "-fsSL", "--connect-timeout", "8", "-m", "35",
                             BASE + "/" + path.as_posix()], capture_output=True)
    if hashlib.sha256(result.stdout).hexdigest() != digest:
        print("failed", path, result.returncode, flush=True)
        return
    out.write_bytes(result.stdout)


if __name__ == "__main__":
    fetch(Path("FloodNet/ColorMasks-FloodNetv1/ColorPalette-Values.xlsx"))
    deadline = time.monotonic() + 300
    with ThreadPoolExecutor(6) as pool:
        for split, limit in zip(("train", "val", "test"), map(int, sys.argv[1:]), strict=True):
            paths = sorted(Path("FloodNet").glob(f"*/{split}/*-org-img/*.jpg"))[:limit]
            for start in range(0, len(paths), 6):
                if time.monotonic() > deadline:
                    sys.exit("time budget reached")
                batch = paths[start:start+6]
                masks = [Path(f"FloodNet/ColorMasks-FloodNetv1/ColorMasks-{split.title()}Set/{p.stem}_lab.png")
                         for p in batch]
                list(pool.map(fetch, batch + masks))
                print(split, start + len(batch), flush=True)
