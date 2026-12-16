const startBtn = document.getElementById("startBtn");
const stopBtn = document.getElementById("stopBtn");
const streamNameInput = document.getElementById("streamName");
const whipUrlInput = document.getElementById("whipUrl");
whipUrlInput.value = buildWhipUrl(streamNameInput.value);
const statusEl = document.getElementById("status");
const previewEl = document.getElementById("preview");

let mediaStream = null;
let peerConnection = null;

function setStatus(message) {
  statusEl.textContent = `Status: ${message}`;
}

function buildWhipUrl(streamName) {
  const cleanName = streamName.trim() || "cam-1";
  const host = window.location.hostname || "localhost";
  if (window.location.protocol === "https:") {
    return `https://${host}:8443/${encodeURIComponent(cleanName)}/whip`;
  }
  return `http://${host}:8889/${encodeURIComponent(cleanName)}/whip`;
}




async function waitForIceGathering(pc) {
  if (pc.iceGatheringState === "complete") {
    return;
  }
  await new Promise((resolve) => {
    const onStateChange = () => {
      if (pc.iceGatheringState === "complete") {
        pc.removeEventListener("icegatheringstatechange", onStateChange);
        resolve();
      }
    };
    pc.addEventListener("icegatheringstatechange", onStateChange);
  });
}

async function openCamera() {
  return navigator.mediaDevices.getUserMedia({
    video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 720 }, frameRate: { ideal: 15 } },
    audio: false,
  });
}

async function publishWhip(stream, endpoint) {
  const pc = new RTCPeerConnection();
  for (const track of stream.getTracks()) {
    pc.addTrack(track, stream);
  }

  const offer = await pc.createOffer();
  await pc.setLocalDescription(offer);
  await waitForIceGathering(pc);

  const response = await fetch(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/sdp" },
    body: pc.localDescription.sdp,
  });

  if (!response.ok) {
    const errorText = await response.text();
    pc.close();
    throw new Error(`WHIP request failed (${response.status}): ${errorText}`);
  }

  const answerSdp = await response.text();
  await pc.setRemoteDescription({ type: "answer", sdp: answerSdp });
  return pc;
}

function cleanupStream({ keepErrorStatus = false } = {}) {
  if (peerConnection) {
    peerConnection.close();
    peerConnection = null;
  }
  if (mediaStream) {
    for (const track of mediaStream.getTracks()) {
      track.stop();
    }
    mediaStream = null;
  }
  previewEl.srcObject = null;
  startBtn.disabled = false;
  stopBtn.disabled = true;
  if (!keepErrorStatus) {
    setStatus("stopped");
  }
}

streamNameInput.addEventListener("input", () => {
  whipUrlInput.value = buildWhipUrl(streamNameInput.value);
});

startBtn.addEventListener("click", async () => {
  startBtn.disabled = true;
  let stage = "init";
  try {
    stage = "openCamera";
    setStatus("requesting camera permission...");
    mediaStream = await openCamera();
    previewEl.srcObject = mediaStream;

    stage = "publishWhip";
    const endpoint = whipUrlInput.value.trim();
    setStatus(`connecting to ${endpoint}...`);
    peerConnection = await publishWhip(mediaStream, endpoint);

    setStatus("streaming via WebRTC");
    stopBtn.disabled = false;
  } catch (err) {
    setStatus(`error (${stage}) — ${err.message}`);
    cleanupStream({ keepErrorStatus: true });
  }
});

stopBtn.addEventListener("click", () => {
  cleanupStream();
});
