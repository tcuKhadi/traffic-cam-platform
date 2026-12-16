import math
import os
from collections import defaultdict, deque

from PIL import ImageDraw, ImageFont


def _font():
    size = int(os.getenv("OVERLAY_FONT_SIZE", "20"))
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _arrow(draw, a, b, color, width=3):
    draw.line([a, b], fill=color, width=width)
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    for da in (math.radians(150), math.radians(-150)):
        tip = (b[0] + 12 * math.cos(ang + da), b[1] + 12 * math.sin(ang + da))
        draw.line([b, tip], fill=color, width=width)


class Analytics:
    def __init__(self):
        self.line = [float(v) for v in os.getenv("COUNT_LINE", "0.5,0.55,0.5,1.0").split(",")]
        self.trail_len = int(os.getenv("TRAIL_LEN", "12"))
        self.draw_trails = os.getenv("DRAW_TRAILS", "1") == "1"
        self.arrow_min = float(os.getenv("ARROW_MIN_PX", "6"))
        self.max_age = int(os.getenv("TRACK_MAX_AGE", "30"))
        self.tracks = {}
        self.counts = defaultdict(int)
        self.frame = 0
        self.size = (1, 1)
        self.font = _font()

    def _line_px(self):
        w, h = self.size
        x1, y1, x2, y2 = self.line
        return x1 * w, y1 * h, x2 * w, y2 * h

    @staticmethod
    def _side(l, p):
        x1, y1, x2, y2 = l
        return (x2 - x1) * (p[1] - y1) - (y2 - y1) * (p[0] - x1)

    @staticmethod
    def _within(l, a, b):
        x1, y1, x2, y2 = l

        def side(p, q, r):
            return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

        return side(a, b, (x1, y1)) * side(a, b, (x2, y2)) < 0

    def update(self, detections, size):
        self.size = size
        self.frame += 1
        l = self._line_px()
        for d in detections:
            tid = d.get("track_id")
            bbox = d.get("bbox")
            if tid is None or not bbox or d.get("label") == "person":
                continue
            cx, cy = (bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2
            t = self.tracks.get(tid)
            if t is None:
                t = {"pts": deque(maxlen=self.trail_len), "label": d.get("label", "vehicle"),
                     "seen": self.frame, "counted": False}
                self.tracks[tid] = t
            prev = t["pts"][-1] if t["pts"] else None
            t["pts"].append((cx, cy))
            t["seen"] = self.frame
            t["label"] = d.get("label", t["label"])
            if prev and not t["counted"]:
                s0, s1 = self._side(l, prev), self._side(l, (cx, cy))
                if s0 * s1 < 0 and self._within(l, prev, (cx, cy)):
                    self.counts[(t["label"], "A" if s1 > 0 else "B")] += 1
                    t["counted"] = True
        for k in [k for k, v in self.tracks.items() if self.frame - v["seen"] > self.max_age]:
            del self.tracks[k]

    def total(self, direction):
        return sum(n for (_, dr), n in self.counts.items() if dr == direction)

    def summary(self):
        return f"crossed A={self.total('A')} B={self.total('B')}"

    def draw(self, canvas):
        draw = ImageDraw.Draw(canvas)
        x1, y1, x2, y2 = self._line_px()
        draw.line([(x1, y1), (x2, y2)], fill=(255, 220, 0), width=3)
        dx, dy = x2 - x1, y2 - y1
        n = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / n, dx / n
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        _arrow(draw, (mx, my), (mx + nx * 40, my + ny * 40), (255, 220, 0))
        draw.text((mx + nx * 48, my + ny * 48), "A", fill=(255, 220, 0), font=self.font)

        if self.draw_trails:
            for t in self.tracks.values():
                pts = list(t["pts"])
                if self.frame - t["seen"] > 2 or len(pts) < 2:
                    continue
                draw.line(pts, fill=(0, 200, 255), width=3)
                ref = pts[0] if len(pts) < 4 else pts[-4]
                vx, vy = pts[-1][0] - ref[0], pts[-1][1] - ref[1]
                dist = math.hypot(vx, vy)
                if dist > self.arrow_min:
                    length = max(25.0, min(80.0, dist * 1.5))
                    head = pts[-1]
                    _arrow(draw, head, (head[0] + vx / dist * length, head[1] + vy / dist * length),
                           (255, 255, 0), width=4)

        lines = [f"Crossed  A: {self.total('A')}   B: {self.total('B')}"]
        for label in sorted({k[0] for k in self.counts}):
            lines.append(f"{label}: A {self.counts[(label, 'A')]}  B {self.counts[(label, 'B')]}")
        pad = 8
        boxes = [draw.textbbox((0, 0), s, font=self.font) for s in lines]
        w = max(b[2] for b in boxes) + 2 * pad
        row = max(b[3] for b in boxes) + 4
        draw.rectangle([0, 0, w, row * len(lines) + 2 * pad], fill=(0, 0, 0))
        for i, s in enumerate(lines):
            draw.text((pad, pad + i * row), s, fill=(255, 255, 255), font=self.font)
