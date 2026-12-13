"""Prometheus-Exporter fuer ICMP-Ping.

Ersetzt das urspruengliche server-monitor-Skript: statt Textlogs werden
Metriken bereitgestellt, die Prometheus scrapen und Grafana darstellen kann.
"""

import os
import re
import subprocess
import time

from prometheus_client import Gauge, start_http_server

PING_TARGETS = [
    target.strip()
    for target in os.getenv("PING_TARGETS", "1.1.1.1,8.8.8.8").split(",")
    if target.strip()
]
PING_INTERVAL = float(os.getenv("PING_INTERVAL", "15"))
PING_TIMEOUT = float(os.getenv("PING_TIMEOUT", "2"))

PING_UP = Gauge("ping_up", "Ziel per ICMP erreichbar (1 = ja, 0 = nein)", ["target"])
PING_RTT = Gauge("ping_rtt_seconds", "Round-Trip-Zeit in Sekunden", ["target"])
CHECK_DURATION = Gauge(
    "ping_check_duration_seconds", "Dauer der Pruefung in Sekunden", ["target"]
)

_RTT_PATTERN = re.compile(r"time[=<]\s*([0-9.]+)\s*ms")


def parse_rtt(output):
    """Liest die Round-Trip-Zeit aus der Ping-Ausgabe; None ohne Treffer."""
    match = _RTT_PATTERN.search(output)
    if not match:
        return None
    return float(match.group(1)) / 1000.0


def ping_command(target, timeout=None):
    """Baut den Ping-Befehl fuer den Linux-Container."""
    seconds = max(1, int(round(timeout if timeout is not None else PING_TIMEOUT)))
    return ["ping", "-c", "1", "-W", str(seconds), target]


def check_target(target):
    """Fuehrt eine Ping-Pruefung aus und aktualisiert die Metriken."""
    started = time.monotonic()
    reachable = False
    rtt = None
    try:
        result = subprocess.run(
            ping_command(target),
            capture_output=True,
            text=True,
            timeout=PING_TIMEOUT + 2,
            check=False,
        )
        reachable = result.returncode == 0
        if reachable:
            rtt = parse_rtt(result.stdout)
    except (subprocess.TimeoutExpired, OSError):
        reachable = False

    PING_UP.labels(target).set(1 if reachable else 0)
    if rtt is not None:
        PING_RTT.labels(target).set(rtt)
    CHECK_DURATION.labels(target).set(time.monotonic() - started)
    return reachable


def main():
    start_http_server(9101)
    while True:
        for target in PING_TARGETS:
            check_target(target)
        time.sleep(PING_INTERVAL)


if __name__ == "__main__":
    main()
