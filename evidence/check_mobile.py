"""Offline lockfile / installed metadata / cached tarball audit. Run from repo root."""
import base64
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path("mobile")
LOCK = ROOT / "package-lock.json"
CACHE = Path(".local/npm-cache/_cacache/content-v2/sha512")
OUT = Path("evidence/mobile-packages.csv")


def require(condition, label):
    if not condition:
        raise ValueError(label)


def main():
    lock = json.loads(LOCK.read_bytes())
    rows = lock["packages"]
    direct = json.loads((ROOT / "package.json").read_bytes())["dependencies"]
    require(lock["lockfileVersion"] == 3 and rows[""]["dependencies"] == direct, "root mismatch")
    inventory = []
    for path, record in sorted(rows.items()):
        if not path:
            continue
        require(path.startswith("node_modules/") and ".." not in Path(path).parts, path)
        folder = ROOT / path
        url = record["resolved"]
        integrity = record["integrity"]
        require(url.startswith("https://registry.npmjs.org/") and integrity.startswith("sha512-"), path)
        digest = base64.b64decode(integrity[7:], validate=True).hex()
        require(len(digest) == 128, path)
        name = path.split("node_modules/")[-1]
        is_direct = path == "node_modules/" + name and name in direct
        license_id = record.get("license")
        source = "lock only"
        if folder.exists():
            pkg = json.loads((folder / "package.json").read_bytes())
            require(record["version"] == pkg["version"], path)
            if is_direct:
                require(direct[name] == pkg["version"] and pkg["name"] == name, name)
            tar = CACHE / digest[:2] / digest[2:4] / digest[4:]
            require(hashlib.sha512(tar.read_bytes()).hexdigest() == digest, path)
            require(pkg.get("license") == license_id, path)
            source = "lock and installed manifest"
            if not license_id:
                legacy = pkg.get("licenses")
                notice = (folder / "LICENSE").read_text()
                if name == "qrcode-terminal":
                    require(legacy[0]["type"] == "Apache 2.0" and "Apache License" in notice, name)
                    license_id = "Apache-2.0"
                elif name == "requireg":
                    require(legacy == "MIT" and "Permission is hereby granted" in notice, name)
                    license_id = "MIT"
                else:
                    raise ValueError("review undeclared license: " + path)
                source = "legacy licenses and LICENSE"
            name = pkg["name"]
        else:
            require(record.get("optional") and not is_direct, path)
        inventory.append([path, name, record["version"], "direct" if is_direct else "transitive",
                          "verified" if folder.exists() else "optional absent",
                          license_id, source, url, integrity])
    require(sum(row[3] == "direct" for row in inventory) == len(direct), "missing dependency")
    with OUT.open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["path", "name", "version", "dependency", "cached_tarball",
                         "declared_license", "evidence", "resolved", "integrity"])
        writer.writerows(inventory)
    print("Lock SHA-256", hashlib.sha256(LOCK.read_bytes()).hexdigest())
    print(len(direct), "direct,", len(inventory), "locked paths")
    print(Counter(r[4] for r in inventory))
    print(Counter(r[6] for r in inventory))
    print(Counter(r[5] for r in inventory if r[4] == "verified"))


if __name__ == "__main__":
    main()
