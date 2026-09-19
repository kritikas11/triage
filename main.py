import time
import random
from fastapi import FastAPI, Response
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

app = FastAPI(title="payment-service")


fault_state = {"mode": "none"}

REQUEST_COUNT = Counter(
    "payment_service_requests_total",
    "Total number of requests to /checkout",
    ["status"]
)

REQUEST_LATENCY = Histogram(
    "payment_service_request_latency_seconds",
    "Latency of /checkout requests in seconds"
)

@app.get("/health")
def health():
    """Basic liveness check — is the service up at all."""
    return {"status": "ok", "fault_mode": fault_state["mode"]}

@app.post("/admin/inject-fault")
def inject_fault(mode:str):
    """
    Toggle the service's fault mode. This is what lets you manufacture incidents
    on demand for testing your future agent, instead of waiting for something to 
    break naturally.
    """
    valid_modes = {"none", "high_latency", "error_spike"}
    if mode not in valid_modes:
        return Response(
            content = f"Invalid mode, Choose form {valid_modes}",
            status_codes = 400
        )
    fault_state["mode"] = mode
    return {"fault_mode": fault_state["mode"]}

@app.post("/checkout")
def checkout():
    """
    Simulate processing a checkout request. Behaviour changes based on the
    currently injected fault, so this is the endpoint your 'incident' actually happens on.
    """
    start_time = time.time()

    if fault_state["mode"] == "high_latency":
        # Simulate a slow downstream dependency (e.g. a hanging DB call)
        time.sleep(random.uniform(2, 4))

    if fault_state["mode"] == "error_spike":
        # Simulate a failure roughly 60% of the time under this fault
        if random.random() < 0.6:
            REQUEST_COUNT.labels(status="error").inc()
            REQUEST_LATENCY.observe(time.time() - start_time)
            return Response(content="Internal Server Error", status_code=500)

    # Normal / successful path
    REQUEST_COUNT.labels(status="success").inc()
    REQUEST_LATENCY.observe(time.time() - start_time)
    return {"status": "checkout complete"}


@app.get("/metrics")
def metrics():
    """
    This is the endpoint Prometheus will scrape on a schedule. generate_latest()
    formats all registered metrics (REQUEST_COUNT, REQUEST_LATENCY) into the
    plain-text format Prometheus expects — you don't write this format by hand.
    """
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)  