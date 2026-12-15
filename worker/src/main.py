import json
import os
import time
import urllib.error
import urllib.request
from typing import Any

from detect import decode_jpeg, detect_vehicles
from stream import sample_mjpeg_frames


def build_observation(
    camera_id: str,
    frame_idx: int,
    width: int,
    height: int,
    detections: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build a normalized traffic observation payload for storage/API dispatch."""
    return {
        "camera_id": camera_id,
        "frame_index": frame_idx,
        "timestamp": time.time(),
        "width": width,
        "height": height,
        "vehicle_count": len(detections),
        "detections": detections,
    }


def register_device(api_url: str, camera_id: str, label: str) -> str | None:
    """Register the camera node with the Go API and return its bearer token."""
    body = json.dumps({"camera_id": camera_id, "label": label}).encode("utf-8")
    req = urllib.request.Request(
        f"{api_url.rstrip('/')}/devices/register",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("token")
    except urllib.error.URLError as exc:
        print(f"warn: failed to register device {camera_id}: {exc}", flush=True)
        return None


def post_observation(api_url: str, payload: dict[str, Any], token: str | None = None) -> None:
    """Send observation JSON to the Go API endpoint."""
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
        with urllib.request.urlopen(req, timeout=3) as resp:
            resp.read()
    except urllib.error.URLError as exc:
        print(f"warn: failed to post observation: {exc}", flush=True)


def run_worker() -> None:
    camera_id = os.getenv("CAMERA_ID", "cam-1")
    camera_label = os.getenv("CAMERA_LABEL", camera_id)
    rtsp_url = os.getenv("RTSP_URL", f"rtsp://127.0.0.1:8554/{camera_id}")
    api_url = os.getenv("API_URL", "http://127.0.0.1:8080")
    sample_fps = float(os.getenv("SAMPLE_FPS", "1.0"))
    rotation_deg = int(os.getenv("ROTATION_DEG", "0"))
    token = os.getenv("DEVICE_TOKEN") or register_device(api_url, camera_id, camera_label)

    for idx, jpg in enumerate(sample_mjpeg_frames(rtsp_url, fps=sample_fps, rotation_deg=rotation_deg)):
        image = decode_jpeg(jpg)
        detections = detect_vehicles(image)
        obs = build_observation(camera_id, idx, image.width, image.height, detections)
        post_observation(api_url, obs, token=token)
        print(
            f"camera={obs['camera_id']} frame={obs['frame_index']} "
            f"size={obs['width']}x{obs['height']} vehicles={obs['vehicle_count']}",
            flush=True,
        )


if __name__ == "__main__":
    run_worker()
