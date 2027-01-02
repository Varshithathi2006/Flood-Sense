"""One offline, loopback-only entry point. Keep native auth separate from public web routes."""
import os
from pathlib import Path
from werkzeug.serving import run_simple
from werkzeug.wrappers import Response


def configure_models():
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
                      YOLO_OFFLINE="true", YOLO_AUTOINSTALL="false")
    for name, path in dict(DATA="FloodNet", ADE="ade", SEGMENT="skip.pt", DEPTH="depth",
                           YOLO="yolo11n.pt").items():
        asset = Path(".local") / path
        if asset.exists():
            os.environ.setdefault("FIELD_" + name, str(asset.resolve()))


def create_local():
    configure_models()
    from dashboard.server import app
    from field.api import create_app
    mobile = create_app()
    app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024

    def local(env, start):
        host = env.get("HTTP_HOST", "")
        origin = env.get("HTTP_ORIGIN")
        port = env["SERVER_PORT"]
        if (host not in ("127.0.0.1:" + port, "localhost:" + port)
                or (origin and origin != "http://" + host)
                or env.get("HTTP_SEC_FETCH_SITE") == "cross-site"):
            return Response("Local requests only", 403)(env, start)
        path = env["PATH_INFO"]
        if path == "/":
            env["PATH_INFO"] = "/workspace.html"
        if path.endswith(".py"):
            return Response("Missing", 404)(env, start)

        def secure(status, headers, exc_info=None):
            headers = [(k, v) for k, v in headers if not k.lower().startswith(("access-control-", "cache-control"))]
            headers.extend([("Cache-Control", "no-store"), ("Referrer-Policy", "no-referrer"),
                            ("Content-Security-Policy", "default-src 'self'; img-src 'self' data: blob:; "
                             "style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; "
                             "frame-ancestors 'none'; form-action 'self'; object-src 'none'")])
            return start(status, headers, exc_info)
        return (mobile if path.startswith("/v1/") else app)(env, secure)
    return local


if __name__ == "__main__":
    run_simple("127.0.0.1", int(os.getenv("FIELD_PORT", "5051")), create_local(),
               use_reloader=False, use_debugger=False, threaded=False)
