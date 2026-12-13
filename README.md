# triage: AI incident-investigation agent

An agent that investigates production incidents (error spikes, latency, failures) by querying metrics, logs and deploy history through tools exposed by a custom MCP server, then writes a root-cause hypothesis report.

**Status: work in progress.** The fault-injectable service and the MCP server run today. The MCP tools still return hardcoded data, and the agent is not built yet.

| Component | Status |
|---|---|
| FastAPI `payment-service` with fault injection | Working |
| Prometheus metrics endpoint | Working |
| MCP server with tool interfaces (FastMCP) | Working, returns mock data |
| Tools connected to real metrics, logs and deploys | Planned |
| LangGraph ReAct agent | Planned |
| Eval harness with ground-truth incidents | Planned |
| Docker and AWS EC2 deployment | Planned |

## Architecture

Target design:

```
payment-service (FastAPI) --> Prometheus, JSON logs, deploy history
                                          |
                              MCP server (FastMCP tools)
                                          |
                              LangGraph ReAct agent
                                          |
                              Root-cause hypothesis report
```

Today, Prometheus scrapes `payment-service`, while the MCP server runs separately and does not read from it yet.

## MCP tools

Defined in `server.py`. All responses are currently mock data.

| Tool | Parameters | Returns |
|---|---|---|
| `get_service_health` | `service_name` | Status, uptime, error rate |
| `query_metrics` | `service_name`, `metric_name`, `time_range_minutes=15` | Current value, baseline, anomaly flag |
| `search_logs` | `service_name`, `keyword`, `limit=10` | Matching log entries, newest first |
| `get_deploy_history` | `service_name`, `limit=5` | Versions, timestamps, deployer |
| `get_dummy_status` | `service_name` | Placeholder tool used to test the MCP setup |

## Getting started

### Prerequisites

- Python 3.10 or newer
- [Prometheus](https://prometheus.io/download/) (native binary)
- Node.js, only for MCP Inspector

### Install

```bash
git clone https://github.com/kritikas11/triage.git
cd triage
python -m venv .venv
source .venv/bin/activate      # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

`requirements.txt` currently pins `pywin32`, which installs only on Windows. On Linux or macOS, remove that line first.

### Run the service

```bash
uvicorn main:app --port 8000
```

Interactive API docs are at `http://localhost:8000/docs`.

### Run Prometheus

Save this as `prometheus.yml`:

```yaml
global:
  scrape_interval: 5s

scrape_configs:
  - job_name: payment-service
    static_configs:
      - targets: ["localhost:8000"]
```

Then start Prometheus and open `http://localhost:9090`:

```bash
prometheus --config.file=prometheus.yml
```

### Test the MCP server

```bash
npx @modelcontextprotocol/inspector python server.py
```

## Simulating incidents

| Mode | Effect on `/checkout` |
|---|---|
| `none` | Normal behaviour |
| `high_latency` | Adds a 2 to 4 second delay to each request |
| `error_spike` | About 60% of requests return HTTP 500 |

Inject a fault, then send traffic (on Windows PowerShell, type `curl.exe` instead of `curl`):

```bash
curl -X POST "http://localhost:8000/admin/inject-fault?mode=error_spike"
curl -X POST http://localhost:8000/checkout
```

Repeat the second command several times, then query the error rate in Prometheus:

```promql
sum(rate(payment_service_requests_total{status="error"}[1m]))
  / sum(rate(payment_service_requests_total[1m]))
```

Reset with `mode=none`.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness check and current fault mode |
| POST | `/checkout` | Simulated checkout request |
| POST | `/admin/inject-fault?mode=...` | Set the fault mode |
| GET | `/metrics` | Prometheus metrics |

The `/admin` endpoint has no authentication. It is meant for local testing and should not be exposed publicly.

## Metrics

| Metric | Type | Description |
|---|---|---|
| `payment_service_requests_total` | Counter | `/checkout` requests, labelled by `status` |
| `payment_service_request_latency_seconds` | Histogram | `/checkout` latency |

## Project structure

```
main.py            FastAPI payment-service with fault injection
server.py          FastMCP server and tool definitions
requirements.txt   Pinned dependencies
```

## Roadmap

1. LangGraph ReAct agent that consumes the MCP tools
2. Replace mock tool responses with real Prometheus queries, log search and deploy history
3. Eval harness that scores the agent against incidents with known root causes
4. Dockerize and deploy on AWS EC2
