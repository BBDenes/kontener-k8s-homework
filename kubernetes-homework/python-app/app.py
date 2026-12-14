import os
import math
import time
import socket
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from flask import Flask, jsonify, request
APP_MODE = os.getenv("APP_MODE", "server").strip().lower()
APP_VERSION = os.getenv("APP_VERSION", "2.0")
app = Flask(__name__)

def compute_primes_for(duration_sec: float) -> tuple[int, float]:

    start = time.perf_counter()
    count = 0
    num = 2
    while (time.perf_counter() - start) < duration_sec:
        is_prime = True
        limit = math.isqrt(num)
        for d in range(2, limit + 1):
            if num % d == 0:
                is_prime = False
                break
        if is_prime:
            count += 1
        num += 1
    elapsed = time.perf_counter() - start
    return count, elapsed

@app.route("/api/message", methods=["GET"])
def get_message():
    return jsonify({
        "message": "Helló az új verzióból!",
        "application": "Kubernetes homework"
    }), 200

@app.route("/api/info", methods=["GET"])
def get_info():
    return jsonify({
        "hostname": socket.gethostname(),
        "version": APP_VERSION
    }), 200



@app.route("/api/compute", methods=["GET"])
def get_compute():
    raw_seconds = request.args.get("seconds", default="5")
    try:
        seconds = float(raw_seconds)
    except ValueError:
        seconds = 5.0
    seconds = max(0.1, min(seconds, 15.0))
    result_count, elapsed = compute_primes_for(seconds)
    return jsonify({
        "hostname": socket.gethostname(),
        "execution_time": round(elapsed, 2),
        "calculation": "prime numbers",
        "result": result_count
    }), 200


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "healthy"}), 200


def send_single_request(backend_url: str, duration: int) -> str:
    url = f"{backend_url.rstrip('/')}/api/compute"
    try:
        resp = requests.get(url, params={"seconds": duration}, timeout=duration + 15)
        if resp.status_code == 200:
            data = resp.json()
            return f"OK 200 | host={data.get('hostname')} | time={data.get('execution_time')}s"
        return f"HTTP {resp.status_code} | body={resp.text[:120]}"
    except requests.RequestException as exc:
        return f"ERROR: {exc}"


def run_load_generator() -> None:
    backend_url = os.getenv("BACKEND_URL", "http://python-backend:8080")
    request_interval = float(os.getenv("REQUEST_INTERVAL", "1"))
    compute_duration = int(float(os.getenv("COMPUTE_DURATION", "5")))
    concurrent_requests = int(os.getenv("CONCURRENT_REQUESTS", "3"))
    print(
        f"[LOAD-GEN] Indítás: BACKEND_URL={backend_url}, "
        f"REQUEST_INTERVAL={request_interval}s, "
        f"COMPUTE_DURATION={compute_duration}s, "
        f"CONCURRENT_REQUESTS={concurrent_requests}",
        flush=True
    )
    batch_num = 0
    while True:
        batch_num += 1
        print(f"[LOAD-GEN] Batch #{batch_num} indítása ({concurrent_requests} párhuzamos kérés)", flush=True)
        with ThreadPoolExecutor(max_workers=max(1, concurrent_requests)) as executor:
            futures = [
                executor.submit(send_single_request, backend_url, compute_duration)
                for _ in range(concurrent_requests)
            ]
            for i, fut in enumerate(as_completed(futures), start=1):
                print(f"[LOAD-GEN] Batch #{batch_num} [{i}/{concurrent_requests}]: {fut.result()}", flush=True)
        time.sleep(max(0.0, request_interval))

if __name__ == "__main__":
    if APP_MODE == "load-generator":
        run_load_generator()
    elif APP_MODE == "server":
        app.run(host="0.0.0.0", port=5000, threaded=True)
    else:
        raise ValueError(f"Ismeretlen APP_MODE: {APP_MODE}. 'server' vagy 'load-generator'")
