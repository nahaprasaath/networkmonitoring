import os
import csv
import time
import socket
import subprocess
import requests
from datetime import datetime, time as dtime

# Configuration
LOG_FOLDER = r"C:\IT\NetLogs"
INTERVAL_SECONDS = 60
PING_TARGETS = ["1.1.1.1", "8.8.8.8"]
DNS_NAME = "microsoft.com"
HTTP_URL = "http://www.gstatic.com/generate_204"
START_WINDOW = dtime(6, 0)
END_WINDOW = dtime(16, 30)

# Ensure log folder exists
os.makedirs(LOG_FOLDER, exist_ok=True)
log_file = os.path.join(LOG_FOLDER, f"Connectivity_{datetime.now().strftime('%Y-%m-%d')}.csv")

# Initialize CSV header if new
if not os.path.exists(log_file):
    with open(log_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "Timestamp", "InWindow", "PingTargets", "PingLossPct", "AvgLatencyMs",
            "DnsResolved", "HttpStatus", "HttpMs", "OverallStatus", "Error"
        ])

def test_ping_group(targets, count=3, timeout=1):
    sent, received = 0, 0
    latencies = []
    for t in targets:
        try:
            # Windows ping: -n count, -w timeout(ms)
            result = subprocess.run(["ping", t, "-n", str(count), "-w", str(timeout * 1000)],
                                    capture_output=True, text=True)
            sent += count
            # Parse output
            lines = result.stdout.splitlines()
            for line in lines:
                if "time=" in line:
                    received += 1
                    ms = int(line.split("time=")[1].split("ms")[0])
                    latencies.append(ms)
        except Exception:
            sent += count
    loss_pct = round(((sent - received) / sent) * 100, 0) if sent else 100
    avg_latency = round(sum(latencies) / len(latencies), 0) if latencies else None
    return loss_pct, avg_latency

def test_dns_quick(name, timeout=1.5):
    try:
        socket.setdefaulttimeout(timeout)
        socket.gethostbyname(name)
        return True
    except socket.error:
        return False

def test_http_quick(url, timeout=5):
    try:
        start = time.time()
        resp = requests.head(url, timeout=timeout)
        elapsed_ms = round((time.time() - start) * 1000, 0)
        return resp.status_code, elapsed_ms
    except Exception:
        return None, None

while True:
    now = datetime.now()
    in_window = START_WINDOW <= now.time() <= END_WINDOW

    if in_window:
        err_text = ""
        ping_loss, avg_latency = test_ping_group(PING_TARGETS)
        dns_ok = test_dns_quick(DNS_NAME)
        http_status, http_ms = test_http_quick(HTTP_URL)

        # Overall status logic
        overall = "OK"
        if ping_loss >= 100:
            overall = "Offline"
        elif not dns_ok:
            overall = "DNSProblem"
        elif http_status not in (200, 204):
            overall = "CaptiveOrProxyOrBlock"
        elif ping_loss >= 50 or (avg_latency and avg_latency >= 300):
            overall = "Degraded"

        # Write CSV row
        with open(log_file, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                now.isoformat(), in_window, " ".join(PING_TARGETS), ping_loss,
                avg_latency if avg_latency is not None else "",
                dns_ok, http_status if http_status else "",
                http_ms if http_ms else "", overall, err_text
            ])

    time.sleep(INTERVAL_SECONDS)
