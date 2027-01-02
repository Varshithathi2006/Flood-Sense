"""Verify switching preview Wi-Fi networks cannot contaminate normal iOS exports."""
import json
from pathlib import Path
import subprocess
import tempfile
import os
from field.phone import build

addresses = ("192.168.23.42","10.0.4.19")
for i, address in enumerate(addresses):
    with tempfile.TemporaryDirectory() as tmp:
        manifest, bundle = build(Path(tmp),address)
        assert address.encode() in bundle and addresses[1-i].encode() not in bundle
        assert json.loads(manifest)["extra"]["expoClient"]["hostUri"] == address+":8081"
        print("PASS isolated test network",i+1,flush=True)
env = {k:os.environ[k] for k in ("HOME", "PATH", "TMPDIR", "LANG") if k in os.environ}
env.update(EXPO_PUBLIC_FIELD_URL="http://127.0.0.1:5051", EXPO_NO_TELEMETRY="1",
           EXPO_OFFLINE="1", EXPO_NO_DOTENV="1", CI="1")
out = Path(".local/regular-check").resolve()
subprocess.run(["node_modules/.bin/expo","export","--platform","ios","--platform","android",
                "--max-workers","2","--output-dir",str(out)],cwd="mobile",env=env,check=True,timeout=150)
for platform in ("ios","android"):
    info = json.loads((out/"metadata.json").read_text())["fileMetadata"][platform]
    bundle = (out/info["bundle"]).read_bytes()
    assert b"http://127.0.0.1:5051" in bundle and not any(ip.encode() in bundle for ip in addresses)
    print("PASS normal loopback export",platform)
