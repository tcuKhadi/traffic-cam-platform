# Traffic Cam Platform

A device-agnostic, containerised platform for turning ordinary camera feeds into real-time road traffic metrics. Any phone or camera can be registered as a sensor node, stream video to a central ingest service, and have vehicle activity analysed by horizontally scalable inference workers. Only aggregate metrics are persisted. No video frames are stored.

## Purpose

Navigation apps report aggregate speed data. They do not report what is physically happening at a specific road segment: vehicle mix, queue behaviour, flow changes during power outages, or incidents at the moment they occur. This platform provides ground-level traffic measurement from low-cost, commodity cameras and exposes the results through a standard time-series and dashboarding stack.

The project is also a reference implementation of a production-style cloud workflow: infrastructure as code, containerised services, CI/CD, observability, and a clear separation between control plane and compute plane.

## Architecture

```
Camera device (browser / stream app)
WebRTC / RTSP / RTMP
MediaMTX (stream ingest)
RTSP
Inference workers (Python, stateless, horizontally scalable)
HTTPS + JSON (counts only)
Control plane API (Go)
TimescaleDB  -->  Grafana
Prometheus scrapes all services
```

`client`  HTML/JS  Browser page that turns a phone into a camera node 
`MediaMTX`  n/a  Accepts and re-serves video streams 
`worker`  Python  Frame sampling, vehicle detection, tracking, line-crossing counts 
`api`  Go  Device registration, authentication, metric ingest, query endpoints, Prometheus metrics 
| TimescaleDB  n/a  Time-series storage with retention policies 
| Grafana  n/a  Dashboards and alerting 
| Prometheus  n/a  Service and pipeline health metrics 
| `infra`  Terraform  Cloud provisioning 

## Design principles

- **Stateless workers.** Workers hold no durable state and can be added or removed freely. Scaling compute is a deployment concern, not a code change.
- **Control plane separation.** The Go API owns device identity, authorisation, and storage. Workers only process and report.
- **Privacy by architecture.** Frames are held in memory for inference and discarded. Only counts, classes, and timestamps leave the worker. Camera placement should avoid resolvable faces and licence plates.
- **Reproducible everywhere.** The full stack starts locally with one command and deploys to the cloud through Terraform and CI.
- **Resilient reporting.** Workers buffer metrics to disk and retry when the API is unreachable.

## Metrics collected

**Traffic metrics (per device, per minute)**
- Vehicle count by class: car, truck, bus, motorcycle
- Pedestrian count
- Flow rate and trend over time

**Pipeline and service health**
- Frames processed per second, per device
- Inference latency (p50, p95)
- Dropped frames and stream reconnects
- Device status: online, offline, last seen
- Worker count and utilisation
- API request rate, latency, and error rate
- Database write latency
- Metric buffer depth on workers

**Alerting examples**
- Device offline longer than a set threshold
- Inference latency above target
- Sustained API error rate
- Anomalous drop in vehicle flow

## Addons

The platform exposes extension points so that additional analysis, including AI models, can be plugged in without modifying core services.

| Addon type | Location | Purpose | Example |
|---|---|---|---|
| Detectors | `addons/detectors` | Replace or supplement the default detection model | Alternative vehicle model, taxi classifier, flooding detection |
| Analyzers | `addons/analyzers` | Consume the metric stream and derive insight | Anomaly detection, congestion forecasting, LLM-generated daily summaries |
| Notifiers | `addons/notifiers` | Deliver events to external systems | Slack, email, webhooks |

**Addon contract**
- Detectors implement a small Python interface: accept a frame, return a list of labelled detections. Workers load detectors by name from configuration.
- Analyzers and notifiers subscribe to metric events from the API over HTTP webhooks or by reading from the database, and run as independent containers.
- Each addon ships its own `Dockerfile` and `addon.yaml` manifest describing its type, inputs, and configuration.

## Repository layout

```
traffic-cam-platform/
├── api/            Go control plane
├── worker/         Python inference worker
├── client/         Browser camera page
├── addons/         Detectors, analyzers, notifiers
├── deploy/         Docker Compose, MediaMTX, Prometheus, Grafana provisioning
├── k8s/            Kubernetes manifests
├── infra/          Terraform
├── docs/           Architecture notes and decisions
├── .github/        CI/CD workflows
├── Makefile
└── .env.example
```

## Getting started

**Prerequisites:** Docker with Compose, Go 1.22+, Python 3.10+, Make.

```bash
cp .env.example .env
make up          # start the full stack locally
make test        # run Go and Python tests
make down        # stop and remove containers
```

Local endpoints once running:

| Service | URL |
|---|---|
| API | http://localhost:8080 |
| Grafana | http://localhost:3000 |
| Prometheus | http://localhost:9090 |
| Camera page | http://localhost:8080/client |

To connect a camera: open the camera page on a phone on the same network, register the device, and start streaming.

## Deployment

Cloud infrastructure is defined in `infra/` and applied with Terraform. The API, database, and dashboards run on a single cloud host. Inference workers run wherever compute is available and report over HTTPS using a per-device or per-worker API key.

```bash
cd infra
terraform init
terraform apply
terraform destroy   # tear down to avoid ongoing cost
```

## CI/CD

GitHub Actions runs on every push:

1. Lint and test (Go and Python)
2. Build container images
3. Publish images to GitHub Container Registry on merge to `main`
4. Optional deploy step to the provisioned host

## Security and privacy

- Devices authenticate with issued tokens. Secrets are supplied through environment variables or a secrets manager and are never committed.
- No frames are written to disk or transmitted beyond the inference worker.
- Camera placement should avoid capturing identifiable persons or vehicle plates. Where applicable, deployment must comply with local data protection law such as POPIA.

## Roadmap

- [ ] Single-device end-to-end pipeline
- [ ] Device registration and token auth
- [ ] Grafana dashboards and alert rules
- [ ] Terraform deployment and CI pipeline
- [ ] Addon loader for detectors
- [ ] Multi-device support and worker autoscaling
- [ ] Signal state detection addon
- [ ] Kubernetes deployment option

## License

MIT
