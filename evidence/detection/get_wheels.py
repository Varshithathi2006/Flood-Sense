from pathlib import Path
import hashlib,subprocess,json,urllib.parse,concurrent.futures
def download(row):
 pin,digest=row.split(" --hash=sha256:")
 n,v=pin.split("==")
 data=json.loads(Path(".local/meta/"+(n if n!="mpmath" else "mpmath-1.3.0")+".json").read_text())
 item,=[f for f in data["urls"] if f["digests"]["sha256"]==digest]
 url=item["url"]
 assert data["info"]["version"]==v and url.startswith("https://files.pythonhosted.org/") and url.endswith(".whl") and not item["yanked"]
 path=Path(".local/wheels")/url.split("/")[-1]
 if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
  subprocess.run(["curl","--connect-timeout","8","--max-time","150","--retry","1","-fsS",url,"-o",str(path)],check=True)
 assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
 print(n,"verified",flush=True)
with concurrent.futures.ThreadPoolExecutor(4) as pool:
 list(pool.map(download,Path("evidence/yolo-macos-arm64.txt").read_text().splitlines()[1:]))
