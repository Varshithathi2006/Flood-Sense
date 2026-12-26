"""Download a pinned compact mirror and verify checksum before extracting."""
import argparse,hashlib,urllib.request,zipfile
from pathlib import Path
from research.data import DATASET_REVISION,DATASET_SHA256,pairs
def main():
    p=argparse.ArgumentParser();p.add_argument("--out",default="FloodNet/compact");a=p.parse_args()
    root=Path(a.out);root.mkdir(parents=True,exist_ok=True)
    archive=root/"floodnet.zip";url=f"https://huggingface.co/datasets/doantrongthai/floodnet/resolve/{DATASET_REVISION}/floodnet.zip"
    if not archive.exists():
        with urllib.request.urlopen(url,timeout=120) as response,archive.open("wb") as f:
            while chunk:=response.read(1024*1024):f.write(chunk)
    with archive.open("rb") as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
    if digest!=DATASET_SHA256: raise ValueError("Archive integrity check failed; delete the corrupted archive and retry.")
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if not (root/name).resolve().is_relative_to(root.resolve()): raise ValueError("Unsafe archive path")
        z.extractall(root)
    split_ids=[]
    for split,expected in [("train",1445),("val",450),("test",448)]:
        items=pairs(root,split)
        if len(items)!=expected:raise ValueError(f"Unexpected {split} pair count")
        split_ids.append({i.stem for i,_ in items})
        print(split,len(items))
    if any(split_ids[i]&split_ids[j] for i,j in [(0,1),(0,2),(1,2)]):raise ValueError("Overlapping image IDs")
    print("Verified archive SHA-256 and split pair counts.")
if __name__=="__main__":main()
