import os
import subprocess
import time
from typing import Iterator


def _transpose_filter(rotation_deg: int) -> str | None:
    return {
        0: None,
        90: "transpose=1",
        180: "transpose=1,transpose=1",
        270: "transpose=2",
    }.get(rotation_deg)


def sample_mjpeg_frames(
    rtsp_url: str,
    fps: float = 1.0,
    rotation_deg: int = 0,
    transport: str = os.getenv("RTSP_TRANSPORT", "tcp"),
    reconnect_delay: float = float(os.getenv("RECONNECT_DELAY", "2")),
) -> Iterator[bytes]:
    """Yield JPEG byte payloads sampled from an RTSP stream via ffmpeg."""
    filters = [f"fps={fps}"]
    rot = _transpose_filter(rotation_deg)
    if rot:
        filters.append(rot)

    while True:
        cmd = [
            "ffmpeg",
            "-loglevel",
            "error",
            *(["-rtsp_transport", transport] if rtsp_url.startswith("rtsp") else []),
            "-i",
            rtsp_url,
            "-vf",
            ",".join(filters),
            "-f",
            "image2pipe",
            "-vcodec",
            "mjpeg",
            "-q:v",
            os.getenv("FFMPEG_QUALITY", "4"),
            "-",
        ]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
        buf = bytearray()
        soi = b"\xff\xd8"
        eoi = b"\xff\xd9"

        try:
            assert proc.stdout is not None
            while True:
                chunk = proc.stdout.read(4096)
                if not chunk:
                    break
                buf.extend(chunk)
                while True:
                    start = buf.find(soi)
                    if start == -1:
                        break
                    end = buf.find(eoi, start + 2)
                    if end == -1:
                        break
                    frame = bytes(buf[start : end + 2])
                    del buf[: end + 2]
                    yield frame
        finally:
            proc.terminate()
            proc.wait(timeout=5)

        time.sleep(reconnect_delay)


if __name__ == "__main__":
    url = os.getenv("RTSP_URL", "rtsp://127.0.0.1:8554/cam-1")
    sample_fps = float(os.getenv("SAMPLE_FPS", "1.0"))
    rotation = int(os.getenv("ROTATION_DEG", "0"))
    for idx, jpg in enumerate(sample_mjpeg_frames(url, fps=sample_fps, rotation_deg=rotation)):
        print(f"frame={idx} bytes={len(jpg)}", flush=True)
