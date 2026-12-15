import io
import os
from typing import Any

from PIL import Image


def decode_jpeg(jpg_bytes: bytes) -> Image.Image:
    """Decode raw JPEG bytes into an RGB PIL image."""
    with Image.open(io.BytesIO(jpg_bytes)) as img:
        return img.convert("RGB")


def detect_vehicles(image: Image.Image) -> list[dict[str, Any]]:
    """Run vehicle detection on an RGB frame and return bounding boxes/counts."""
    # Swap in YOLO / ONNX / OpenCV inference here once model weights are wired
    _ = image
    return []


if __name__ == "__main__":
    from stream import sample_mjpeg_frames

    url = os.getenv("RTSP_URL", "rtsp://127.0.0.1:8554/cam-1")
    sample_fps = float(os.getenv("SAMPLE_FPS", "1.0"))
    rotation = int(os.getenv("ROTATION_DEG", "0"))

    for idx, jpg in enumerate(sample_mjpeg_frames(url, fps=sample_fps, rotation_deg=rotation)):
        frame = decode_jpeg(jpg)
        detections = detect_vehicles(frame)
        print(f"frame={idx} size={frame.size} detections={len(detections)}", flush=True)
