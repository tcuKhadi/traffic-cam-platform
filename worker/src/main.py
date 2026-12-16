from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
import threading
import time
import urllib.error
import urllib.request
from typing import Any

from analytics import Analytics
from detect import decode_jpeg, detect_vehicles, render_detections
from stream import sample_mjpeg_frames

_latest_jpeg: bytes | None = None
_latest_lock = threading.Lock()


def _env(primary: str, fallback: str, default: str) -> str:
    val = os.getenv(primary)
    if val is not None and val != "":
        return val
    alt = os.getenv(fallback)
    if alt is not None and alt != "":
        return alt
    return default


def build_observation(
    camera_id: str,
    frame_idx: int,
    width: int,
    height: int,
    detections: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "camera_id": camera_id,
        "frame_index": frame_idx,
        "timestamp": time.time(),
        "width": width,
        "height": height,
        "vehicle_count": sum(1 for d in detections if d.get("label") != "person"),
        "detections": detections,
    }


def register_device(api_url: str, camera_id: str, label: str) -> str | None:
    body = json.dumps({"camera_id": camera_id, "label": label}).encode("utf-8")
    req = urllib.request.Request(
        f"{api_url.rstrip('/')}/devices/register",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=float(os.getenv("API_TIMEOUT", "3"))) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("token")
    except urllib.error.URLError as exc:
        print(f"warn: failed to register device {camera_id}: {exc}", flush=True)
        return None


def post_observation(api_url: str, payload: dict[str, Any], token: str | None = None) -> None:
    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(
        f"{api_url.rstrip('/')}/observations",
        data=body,
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=float(os.getenv("API_TIMEOUT", "3"))) as resp:
            resp.read()
    except urllib.error.URLError as exc:
        print(f"warn: failed to post observation: {exc}", flush=True)


def _update_latest_frame(rendered_jpg: bytes, snapshot_path: str | None) -> None:
    global _latest_jpeg
    with _latest_lock:
        _latest_jpeg = rendered_jpg
    if snapshot_path:
        try:
            tmp_path = f"{snapshot_path}.tmp"
            with open(tmp_path, "wb") as f:
                f.write(rendered_jpg)
            os.replace(tmp_path, snapshot_path)
        except OSError as exc:
            print(f"warn: failed to write snapshot {snapshot_path}: {exc}", flush=True)


def _start_preview_server(port: int) -> None:
    class PreviewHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def do_GET(self) -> None:
            if self.path == "/snapshot.jpg":
                with _latest_lock:
                    frame = _latest_jpeg
                if not frame:
                    self.send_response(503)
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(frame)))
                self.end_headers()
                self.wfile.write(frame)
                return

            if self.path == "/mjpeg":
                self.send_response(200)
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                last_sent: bytes | None = None
                try:
                    while True:
                        with _latest_lock:
                            frame = _latest_jpeg
                        if frame and frame is not last_sent:
                            last_sent = frame
                            part_header = (
                                "--frame\r\n"
                                "Content-Type: image/jpeg\r\n"
                                f"Content-Length: {len(frame)}\r\n\r\n"
                            ).encode("utf-8")
                            self.wfile.write(part_header + frame + b"\r\n")
                            self.wfile.flush()
                        time.sleep(0.1)
                except (BrokenPipeError, ConnectionResetError):
                    return

            html = (
                "<!doctype html><html><body style='margin:0;background:#111;display:flex;"
                "justify-content:center;align-items:center;height:100vh;'>"
                "<img src='/mjpeg' style='max-width:100%;max-height:100%;' />"
                "</body></html>"
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)

    server = ThreadingHTTPServer(("0.0.0.0", port), PreviewHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print(f"live detection preview listening on :{port} (/mjpeg, /snapshot.jpg)", flush=True)


def run_worker() -> None:
    camera_id = _env("CAMERA_ID", "WORKER_DEVICE_ID", "cam-1")
    camera_label = os.getenv("CAMERA_LABEL", camera_id)
    rtsp_url = _env("RTSP_URL", "WORKER_STREAM_URL", f"rtsp://127.0.0.1:8554/{camera_id}")
    api_url = _env("API_URL", "API_BASE_URL", "http://127.0.0.1:8080")
    sample_fps = float(_env("SAMPLE_FPS", "WORKER_SAMPLE_FPS", "1.0"))
    rotation_deg = int(os.getenv("ROTATION_DEG", "0"))
    preview_port = int(os.getenv("PREVIEW_PORT", "8081"))
    snapshot_path = os.getenv("SNAPSHOT_PATH", "/tmp/latest-labeled.jpg") or None
    token = os.getenv("DEVICE_TOKEN") or register_device(api_url, camera_id, camera_label)

    if preview_port > 0:
        _start_preview_server(preview_port)

    seen_ids: set[int] = set()
    seen_people: set[int] = set()
    analytics = Analytics()
    for idx, jpg in enumerate(sample_mjpeg_frames(rtsp_url, fps=sample_fps, rotation_deg=rotation_deg)):
        image = decode_jpeg(jpg)
        detections = detect_vehicles(image)
        for d in detections:
            if d.get("track_id") is not None:
                (seen_people if d.get("label") == "person" else seen_ids).add(d["track_id"])
        rendered = render_detections(image, detections)
        analytics.update(detections, rendered.size)
        analytics.draw(rendered)

        buf = io.BytesIO()
        rendered.save(buf, format="JPEG", quality=int(os.getenv("JPEG_QUALITY", "95")))
        _update_latest_frame(buf.getvalue(), snapshot_path)

        obs = build_observation(camera_id, idx, image.width, image.height, detections)
        obs["unique_total"] = len(seen_ids)
        post_observation(api_url, obs, token=token)
        print(
            f"camera={obs['camera_id']} frame={obs['frame_index']} "
            f"size={obs['width']}x{obs['height']} vehicles={obs['vehicle_count']} unique={len(seen_ids)} people={len(seen_people)} {analytics.summary()}",
            flush=True,
        )


if __name__ == "__main__":
    run_worker()
