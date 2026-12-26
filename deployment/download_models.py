"""Download the exact verified release assets and refuse invalid weights."""
import hashlib
import json
import os
import tempfile
import urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent
manifest=json.loads((ROOT/"deployment/onnx_manifest.json").read_text())
folder=ROOT/"research/artifacts"
folder.mkdir(parents=True,exist_ok=True)
base=f"https://github.com/Varshithathi2006/Flood-Sense/releases/download/{manifest['release']}/"
def valid(path,spec):
    if not path.is_file() or path.stat().st_size!=spec["size"]:
        return False
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()==spec["sha256"]

for name,spec in manifest["files"].items():
    path=folder/name
    if not valid(path,spec):
        with tempfile.NamedTemporaryFile(dir=folder,delete=False) as f:
            tmp=Path(f.name)
            try:
                with urllib.request.urlopen(base+name,timeout=120) as response:
                    while chunk:=response.read(1024*1024): f.write(chunk)
                f.close()
                if not valid(tmp,spec): raise RuntimeError("ONNX weight checksum mismatch for "+name)
                os.replace(tmp,path)
            finally:
                tmp.unlink(missing_ok=True)
    print("Verified",name,spec["sha256"],flush=True)
