import io
import os
from typing import Any

from PIL import Image, ImageChops, ImageFilter

_prev_gray: Image.Image | None = None


def decode_jpeg(data: bytes) -> Image.Image:
    """Decode raw JPEG bytes into an RGB PIL image."""
    return Image.open(io.BytesIO(data)).convert("RGB")


def detect_vehicles(image: Image.Image) -> list[dict[str, Any]]:
    """Detect moving vehicle candidates via consecutive grayscale frame differencing."""
    global _prev_gray

    min_area = int(os.getenv("MIN_DETECTION_AREA", "900"))
    gray = image.convert("L").resize((640, 360)).filter(ImageFilter.GaussianBlur(radius=2))

    if _prev_gray is None or _prev_gray.size != gray.size:
        _prev_gray = gray
        return []

    diff = ImageChops.difference(_prev_gray, gray)
    _prev_gray = gray

    mask = diff.point(lambda px: 255 if px > 28 else 0)
    scale_x = image.width / gray.width
    scale_y = image.height / gray.height

    detections: list[dict[str, Any]] = []
    visited = bytearray(gray.width * gray.height)
    px_data = mask.tobytes()
    w, h = gray.width, gray.height

    for y in range(0, h, 4):
        for x in range(0, w, 4):
            idx = y * w + x
            if visited[idx] or px_data[idx] == 0:
                continue

            stack = [(x, y)]
            visited[idx] = 1
            min_x = max_x = x
            min_y = max_y = y
            pixels = 0

            while stack:
                cx, cy = stack.pop()
                pixels += 1
                if cx < min_x:
                    min_x = cx
                if cx > max_x:
                    max_x = cx
                if cy < min_y:
                    min_y = cy
                if cy > max_y:
                    max_y = cy

                for nx, ny in ((cx + 4, cy), (cx - 4, cy), (cx, cy + 4), (cx, cy - 4)):
                    if 0 <= nx < w and 0 <= ny < h:
                        nidx = ny * w + nx
                        if not visited[nidx] and px_data[nidx] != 0:
                            visited[nidx] = 1
                            stack.append((nx, ny))

            area = (max_x - min_x + 4) * (max_y - min_y + 4)
            if area >= min_area and pixels >= 12:
                conf = round(min(0.95, 0.45 + pixels / 400.0), 2)
                detections.append(
                    {
                        "label": "vehicle",
                        "confidence": conf,
                        "bbox": [
                            int(min_x * scale_x),
                            int(min_y * scale_y),
                            int((max_x + 4) * scale_x),
                            int((max_y + 4) * scale_y),
                        ],
                    }
                )

    return detections
