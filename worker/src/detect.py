import io
import os
from typing import Any

from PIL import Image, ImageDraw
from ultralytics import YOLO

VEHICLE_CLASS_IDS = [int(c) for c in os.getenv("VEHICLE_CLASSES", "2,3,5,7").split(",") if c.strip()]

_model: YOLO | None = None


def _get_model() -> YOLO:
    global _model
    if _model is None:
        weights = os.getenv("YOLO_MODEL", "yolo26n.pt")
        _model = YOLO(weights)
    return _model


def decode_jpeg(data: bytes) -> Image.Image:
    """Decode raw JPEG bytes into an RGB PIL image."""
    return Image.open(io.BytesIO(data)).convert("RGB")


def crop_roi(image: Image.Image) -> Image.Image:
    """Crop top and bottom regions to remove buildings/window edges and save compute."""
    top_ratio = float(os.getenv("CROP_TOP", "0.15"))
    bottom_ratio = float(os.getenv("CROP_BOTTOM", "0.25"))
    w, h = image.size
    top_px = max(0, min(h - 1, int(h * top_ratio)))
    bottom_px = max(top_px + 1, min(h, int(h * (1.0 - bottom_ratio))))
    left_px = max(0, min(w - 1, int(w * float(os.getenv("CROP_LEFT", "0")))))
    right_px = max(left_px + 1, min(w, int(w * (1.0 - float(os.getenv("CROP_RIGHT", "0"))))))
    return image.crop((left_px, top_px, right_px, bottom_px))


def detect_vehicles(image: Image.Image) -> list[dict[str, Any]]:
    """Detect vehicles on the cropped road view using YOLO."""
    roi = crop_roi(image)
    conf_thresh = float(os.getenv("YOLO_CONF", "0.30"))
    imgsz = int(os.getenv("YOLO_IMGSZ", "416"))
    device = os.getenv("YOLO_DEVICE", "cpu")

    model = _get_model()
    results = model.track(
        source=roi,
        persist=True,
        tracker=os.getenv("YOLO_TRACKER", "bytetrack.yaml"),
        conf=conf_thresh,
        imgsz=imgsz,
        classes=VEHICLE_CLASS_IDS + ([0] if os.getenv("DETECT_PEOPLE", "1") == "1" else []),
        device=device,
        verbose=False,
    )

    detections: list[dict[str, Any]] = []
    if not results:
        return detections

    result = results[0]
    names = result.names or {}
    for box in result.boxes:
        cls_id = int(box.cls[0])
        conf = round(float(box.conf[0]), 2)
        x1, y1, x2, y2 = [int(round(v)) for v in box.xyxy[0].tolist()]
        label = str(names.get(cls_id, "vehicle"))
        detections.append(
            {
                "label": label,
                "confidence": conf,
                "bbox": [x1, y1, x2, y2],
                "track_id": int(box.id[0]) if box.id is not None else None,
            }
        )

    return detections


def render_detections(image: Image.Image, detections: list[dict[str, Any]]) -> Image.Image:
    """Draw bounding boxes and labels onto the cropped road frame."""
    canvas = crop_roi(image).copy()
    draw = ImageDraw.Draw(canvas)
    for det in detections:
        bbox = det.get("bbox")
        if not bbox or len(bbox) != 4:
            continue
        x1, y1, x2, y2 = [int(v) for v in bbox]
        label = f"{det.get('label', 'vehicle')} {det.get('confidence', 0):.2f}"
        draw.rectangle([x1, y1, x2, y2], outline=(0, 255, 0), width=2)
        text_y = max(0, y1 - 14)
        draw.text((x1 + 2, text_y), label, fill=(0, 255, 0))
    return canvas
