"""Kleiner Webhook-Empfaenger fuer Alertmanager-Benachrichtigungen.

Der Dienst haengt bewusst an keiner externen Schnittstelle: Er protokolliert
jede eingehende Benachrichtigung mit Status und Labels, damit der Versand
Ende-zu-Ende nachweisbar ist, ohne echte Zugangsdaten zu benoetigen.
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class AlertHandler(BaseHTTPRequestHandler):
    server_version = "alert-sink/1.0"

    def _antwort(self, status: int, text: str) -> None:
        daten = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(daten)))
        self.end_headers()
        self.wfile.write(daten)

    def do_GET(self) -> None:  # noqa: N802 - von BaseHTTPRequestHandler vorgegeben
        if self.path == "/healthz":
            self._antwort(200, "ok")
        else:
            self._antwort(404, "not found")

    def do_POST(self) -> None:  # noqa: N802 - von BaseHTTPRequestHandler vorgegeben
        if self.path != "/webhook":
            self._antwort(404, "not found")
            return

        laenge = int(self.headers.get("Content-Length", "0"))
        rohdaten = self.rfile.read(laenge)
        try:
            nutzlast = json.loads(rohdaten)
        except json.JSONDecodeError:
            self._antwort(400, "invalid json")
            return

        for alarm in nutzlast.get("alerts", []):
            labels = alarm.get("labels", {})
            print(
                "ALERT"
                f" status={alarm.get('status')}"
                f" name={labels.get('alertname')}"
                f" job={labels.get('job')}"
                f" instance={labels.get('instance')}",
                flush=True,
            )
        self._antwort(200, "ok")

    def log_message(self, format: str, *args: object) -> None:  # noqa: A003
        # Standardzugriffe nicht mitprotokollieren; wichtig sind die ALERT-Zeilen.
        return


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), AlertHandler).serve_forever()
