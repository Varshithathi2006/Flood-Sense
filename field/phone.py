"""Temporary, source-restricted Expo Go test. Never serve the dashboard or a dev bundler."""
import argparse
import getpass
import ipaddress
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
from flask import Response, request, send_file
from werkzeug.security import generate_password_hash
from werkzeug.serving import make_server, WSGIRequestHandler
from threading import BoundedSemaphore, Lock
from field.api import create_app
from field.local import configure_models

PRIVATE = tuple(map(ipaddress.ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))
PORT = 8081


def check_pair(mac, mask, phone):
    interface = ipaddress.IPv4Interface(f"{mac}/{mask}")
    peer = ipaddress.IPv4Address(phone)
    network = interface.network
    if (not any(network.subnet_of(block) for block in PRIVATE)
            or peer not in network or peer in (interface.ip, network.network_address, network.broadcast_address)):
        raise ValueError("Use the phone's own IPv4 on the same private Wi-Fi subnet as this Mac.")
    return str(peer)


def wifi():
    def read(*cmd):
        return subprocess.check_output(cmd, text=True, timeout=5).strip()
    lines = read("/usr/sbin/networksetup", "-listallhardwareports").splitlines()
    device = lines[lines.index("Hardware Port: Wi-Fi")+1].split()[-1]
    mac = read("/usr/sbin/ipconfig", "getifaddr", device)
    mask = read("/usr/sbin/ipconfig", "getoption", device, "subnet_mask")
    return mac, mask


def javascript_bundle(path):
    """Reject bytecode even if the response would be labelled application/javascript."""
    data = path.read_bytes()
    if path.suffix != ".js" or not data.strip() or b"\0" in data:
        raise ValueError("Expo Go requires plain JavaScript")
    data.decode("utf-8")
    subprocess.run(["node", "--check", "--input-type=commonjs", "-"], input=data,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, check=True)
    return data


def build(directory, host, *, expo_account=False, platform="ios"):
    if platform not in ("ios", "android"):
        raise ValueError("Choose ios or android")
    # Pass only the public test host to Expo. Never inherit login or provider secrets.
    env = {k:os.environ[k] for k in ("HOME", "PATH", "TMPDIR", "LANG") if k in os.environ}
    # Metro can reuse inlined public variables across exports. Keep each cache private.
    env.update(EXPO_PUBLIC_PREVIEW_PORT=str(PORT), TMPDIR=str(directory), EXPO_HOME=str(directory/"expo"), EXPO_PUBLIC_PREVIEW_HOST=host, EXPO_NO_TELEMETRY="1", EXPO_OFFLINE="1",
               EXPO_NO_DOTENV="1", CI="1", NODE_ENV="production")
    out = directory / platform
    subprocess.run(["node_modules/.bin/expo", "export", "--no-bytecode", "--platform", platform, "--max-workers", "2",
                    "--output-dir", str(out)], cwd="mobile", env=env, timeout=150, check=True)
    info = json.loads((out/"metadata.json").read_text())["fileMetadata"][platform]
    if info["assets"]:
        raise ValueError("New assets need preview routing")
    bundle = javascript_bundle(out / info["bundle"])
    print("Expo Go · verified plain JavaScript ·", len(bundle), "bytes")
    if host.encode() not in bundle:
        raise ValueError("Preview host missing from bundle")
    path = directory / "manifest.json"
    if expo_account:
        # Let the installed CLI verify its existing login only on explicit opt-in.
        # Keep the export offline, and do not pass account credentials to the bundle.
        env.pop("EXPO_OFFLINE")
        env.pop("EXPO_HOME")
        env["FLOODSENSE_REQUIRE_EXPO_ACCOUNT"] = "1"
    subprocess.run(["node","preview-manifest.cjs",f"{host}:{PORT}",str(path),platform],
                   cwd="mobile", env=env, timeout=30, check=True)
    return path.read_bytes(), bundle


class PreviewHandler(WSGIRequestHandler):
    # Safari preconnects and native WebSockets must never block subsequent HTTP.
    timeout = 15
    slots = BoundedSemaphore(4)

    def run_wsgi(self):
        if self.path.split("?", 1)[0] != "/message" or not hasattr(self.server,"phone_peer"):
            return super().run_wsgi()
        if (self.client_address[0] != self.server.phone_peer
                or self.headers.get("Host") != self.server.phone_host
                or self.headers.get("Origin") not in (None, "http://"+self.server.phone_host,
                                                       "ws://"+self.server.phone_host)
                or self.headers.get("Sec-Fetch-Site") == "cross-site"):
            return self.send_error(403)
        if self.command != "GET" or self.headers.get("Upgrade", "").lower() != "websocket":
            return self.send_error(426)
        if not self.slots.acquire(blocking=False):
            return self.send_error(503)
        try:
            fd = self.connection.fileno()
            headers = {k:self.headers.get(k,"") for k in
                       ("upgrade","sec-websocket-key","sec-websocket-version")}
            self.close_connection = True
            subprocess.run(["node","preview-socket.cjs",str(fd),json.dumps(headers)],
                           cwd="mobile",pass_fds=(fd,),env={"PATH":os.environ["PATH"]},check=True)
        finally:
            self.slots.release()


def threaded_server(host, port, app, peer=None):
    server = make_server(host, port, app, threaded=True, request_handler=PreviewHandler)
    if peer:
        server.phone_peer = peer
        server.phone_host = f"{host}:{server.server_port}"
    return server


def preview_app(directory, host, peer, password_hash, manifest, bundle):
    from urllib.parse import parse_qs, urlsplit
    launch = json.loads(manifest).get("launchAsset", {}).get("url", "")
    platform = parse_qs(urlsplit(launch).query).get("platform", ["ios"])[0]
    if platform not in ("ios", "android"):
        raise ValueError("Unsupported preview platform")
    configure_models()
    os.environ.update(FIELD_USERS=json.dumps({"preview":password_hash}), FIELD_DB=str(directory/"test.sqlite"))
    app = create_app()
    sample = Path(".local/FloodNet/FloodNet-Supervised_v1.0/val/val-org-img/10169.jpg").resolve()

    # Serialize expensive inference only. Keep the login and health routes responsive.
    upload = app.view_functions["upload"]
    inference_lock = Lock()

    def serialized_upload():
        with inference_lock:
            return upload()

    app.view_functions["upload"] = serialized_upload

    @app.get("/v1/preview-ready")
    def preview_ready():
        return "", 204

    @app.before_request
    def limit():
        if (request.remote_addr != peer or request.host != f"{host}:{PORT}"
                or request.headers.get("Origin") not in (None, f"http://{host}:{PORT}")
                or request.headers.get("Sec-Fetch-Site") == "cross-site"):
            return "Private phone test only", 403
        if request.endpoint in ("entry", "code"):
            targets = request.args.getlist("platform") + request.headers.getlist("Expo-Platform")
            if any(target.lower() != platform for target in targets):
                return f"This preview is for {platform}. Launch a preview for your phone platform.", 400

    @app.get("/")
    @app.get("/manifest")
    @app.get("/index.exp")
    def entry():
        headers = {"expo-protocol-version":"0","expo-sfv-version":"0"}
        if "multipart/mixed" in request.headers.get("Accept",""):
            boundary = secrets.token_hex(16)
            body = (f'--{boundary}\r\nContent-Disposition: form-data; name="manifest"\r\n'
                    'Content-Type: application/json\r\n\r\n').encode()+manifest+f"\r\n--{boundary}--\r\n".encode()
            return Response(body, headers=headers, content_type="multipart/mixed; boundary="+boundary)
        return Response(manifest, headers=headers, content_type="application/expo+json")

    @app.get("/phone.bundle")
    def code():
        return Response(bundle, content_type="application/javascript")

    @app.get("/sample.jpg")
    def example():
        return send_file(sample, mimetype="image/jpeg") if sample.is_file() else ("Missing sample",404)

    # A fixed public validation example only. Never run anonymous user input.
    from functools import lru_cache

    @lru_cache(maxsize=1)
    def example_mask():
        from PIL import Image, ImageOps
        import io
        import numpy as np
        from field.runtime import skip_mask
        from dashboard.server import generate_color_overlay
        with Image.open(sample) as source:
            photo = ImageOps.exif_transpose(source).convert("RGB")
            mask = skip_mask(photo)
            colors = generate_color_overlay(np.asarray(photo.resize((512, 512))), mask)
        output = io.BytesIO()
        Image.fromarray(colors).save(output, format="PNG")
        return output.getvalue()

    @app.get("/sample-mask.png")
    def sample_prediction():
        if not sample.is_file() or not os.getenv("FIELD_SEGMENT"):
            return "Example unavailable", 404
        with inference_lock:
            return Response(example_mask(), mimetype="image/png")

    @app.get("/theme.css")
    def theme():
        return send_file(Path("dashboard/theme.css").resolve(), mimetype="text/css")

    @app.get("/try")
    def browser():
        response = send_file(Path("mobile/try.html").resolve())
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'unsafe-inline'; script-src 'self'; img-src 'self' data: blob:; "
            "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        return response

    @app.get("/try.js")
    def browser_js():
        return send_file(Path("mobile/try.js").resolve(), mimetype="application/javascript")

    @app.get("/check")
    def check():
        return ('<meta name="viewport" content="width=device-width,initial-scale=1">'
                '<link rel="stylesheet" href="/theme.css"><main class="panel" style="margin:24px auto;max-width:500px">'
                '<div class="wordmark"><span class="mark">≋</span><span>FloodSense<b>.</b></span></div>'
                f'<h2>Private {platform} preview</h2><p>Connected to your Mac. Choose where to open the workspace.</p>'
                f'<a class="action" href="exp://{host}:{PORT}">Open in Expo Go (SDK 58)</a>'
                '<p><a class="action secondary" href="/try">Test in browser</a></p></main>')

    return app


def main():
    global PORT
    parser = argparse.ArgumentParser()
    parser.add_argument("--platform", choices=["ios","android"], default="ios")
    parser.add_argument("--port",type=int,choices=[8081,8082,8083],default=8081)
    parser.add_argument("--expo-account",action="store_true",
                        help="Use an existing Expo CLI login for physical Expo Go. Requires Expo network access.")
    args = parser.parse_args()
    PORT = args.port
    mac, mask = wifi()
    print("Use only your trusted private Wi-Fi. HTTP is unencrypted. No GPS. Use public images only.")
    print("Mac Wi-Fi address", mac)
    peer = check_pair(mac, mask, input("Phone Wi-Fi IPv4 address: ").strip())
    password = getpass.getpass("Choose a temporary test password (12+ characters, never reuse): ")
    if not 12 <= len(password) <= 128:
        raise ValueError("Use 12 to 128 characters.")
    hashed = generate_password_hash(password)
    del password
    with tempfile.TemporaryDirectory(prefix="floodsense-") as temp:
        directory = Path(temp)
        manifest, bundle = build(directory, mac, expo_account=args.expo_account, platform=args.platform)
        app = preview_app(directory, mac, peer, hashed, manifest, bundle)
        with threaded_server(mac, PORT, app, peer) as server:
            address = f"{mac}:{PORT}"
            print("Phone browser connection check: http://"+address+"/check")
            if not args.expo_account:
                print("Offline mode. This QR opens the browser. Use --expo-account for the Expo Go QR.")
            print("Username: preview. Stop with Control-C.")
            subprocess.run(["node", "-e", "require('./node_modules/expo/node_modules/@expo/cli/build/src/utils/qr').printQRCode(process.argv[1]).print()",
                            "exp://"+address if args.expo_account else "http://"+address+"/try"], cwd="mobile", check=True, timeout=10)
            server.serve_forever()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        raise SystemExit("Preview stopped. Check Wi-Fi, IPv4 addresses and preview port. "+str(exc))
