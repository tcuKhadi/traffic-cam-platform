FROM python:3.11-slim

WORKDIR /app

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --upgrade pip \
    && pip install --index-url https://download.pytorch.org/whl/cpu torch torchvision \
    && pip install pillow ultralytics --no-deps \
    && pip install matplotlib opencv-python-headless pandas psutil pyyaml requests scipy tqdm

COPY src ./src

ENV YOLO_HOME=/app/weights
RUN mkdir -p /app/weights && python3 -c "from ultralytics import YOLO; YOLO('yolo26n.pt')"
RUN python3 -m compileall -q /app/src

CMD ["python3", "/app/src/main.py"]
