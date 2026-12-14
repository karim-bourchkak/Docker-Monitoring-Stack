# Reale Verifikationsausgabe

Erfasst am 13. und 14.12.2026 auf dem Entwicklungsrechner (Windows 11, Docker
Desktop). Alle Ausgaben wurden direkt aus der laufenden Umgebung übernommen und
nicht nachträglich verändert. Die Ausgaben zu TLS, Alerting und Image-Scan
stammen aus dem Lauf nach dem Umbau auf neun Container und der Image-Härtung.

## Umgebung

```text
Client: 29.9.1 / Server: 29.9.1
Docker Compose version v5.6.0
```

## Containerdienste

```text
NAME               IMAGE                          STATUS                   PORTS
ml-alert-sink      monitoring-lab-alert-sink      Up (healthy)             8080/tcp
ml-alertmanager    prom/alertmanager:v0.35.1      Up                       9093/tcp
ml-app             monitoring-lab-app             Up (healthy)             5000/tcp
ml-grafana         grafana/grafana:12.4.17        Up                       3000/tcp
ml-mysql           mysql:8.0.46                   Up (healthy)             3306/tcp, 33060/tcp
ml-nginx           monitoring-lab-nginx           Up (healthy)             0.0.0.0:3000->3000/tcp, 0.0.0.0:8080->80/tcp,
                                                                           0.0.0.0:8443->443/tcp, 0.0.0.0:9090->9090/tcp,
                                                                           0.0.0.0:9093->9093/tcp
ml-node-exporter   prom/node-exporter:v1.13.1     Up                       9100/tcp
ml-ping-exporter   monitoring-lab-ping-exporter   Up                       9101/tcp
ml-prometheus      prom/prometheus:v3.17.0        Up                       9090/tcp
```

Nur nginx veröffentlicht Ports. Prometheus, Alertmanager und Grafana sind
ausschließlich über den Proxy erreichbar. Jedes Fremdimage ist in der
Compose-Datei zusätzlich mit `@sha256` gepinnt; die vollständigen Referenzen
stehen in `docker-compose.yml`.

## Versionen aus den laufenden Containern

```text
prometheus, version 3.17.0 (branch: HEAD, revision: 09044a3c117f4690a75518ae0ef591a9c7181939)
alertmanager, version 0.35.1 (branch: HEAD, revision: cc2a702d3833dcdb115465827b2820cdef8a0a38)
grafana version 12.4.17
mysql  Ver 8.0.46 for Linux on x86_64 (MySQL Community Server - GPL)
```

## Testlauf Webanwendung (pytest, 5 Tests)

Ausgeführt im Testimage `monitoring-app-test:verify` (`docker build --target test`):

```text
.....                                                                    [100%]
5 passed in 1.03s
Exit-Code: 0
```

## Testlauf Ping-Exporter (pytest, 7 Tests)

Ausgeführt im Testimage `monitoring-ping-exporter-test:verify`:

```text
.......                                                                  [100%]
7 passed in 0.26s
Exit-Code: 0
```

## Erreichbarkeit, TLS und Authentifizierung

```text
http://localhost:8080/                     -> HTTP 200
https://localhost:8443/                    -> HTTP 200
http://localhost:8080/healthz              -> HTTP 200
https://localhost:9090/-/healthy ohne Login -> HTTP 401
https://localhost:9090/-/healthy mit Login  -> HTTP 200
https://localhost:9093/-/healthy ohne Login -> HTTP 401
https://localhost:9093/-/healthy mit Login  -> HTTP 200
https://localhost:3000/api/health          -> HTTP 200
https://localhost:3000/api/user mit Login  -> HTTP 200
https://localhost:3000/dashboard ohne Login -> HTTP 302 (Weiterleitung zum Login)
```

Hinweis: Der Aufruf von `/` über nginx erhöht den Besuchszähler in MySQL und
damit `app_visits_total`.

## Selbstsigniertes Zertifikat

```text
subject=CN=localhost
issuer=CN=localhost
notBefore=Dec 13 13:19:56 2026 GMT
notAfter=Mar 17 13:19:56 2029 GMT
X509v3 Subject Alternative Name:
    DNS:localhost, IP Address:127.0.0.1
```

Die Dateien `tls.crt`, `tls.key` und `nginx.htpasswd` liegen unter `secrets/`,
das per `.gitignore` ausgeschlossen ist. Nach dem ersten Start meldete nginx:

```text
[secrets] Erzeuge selbstsigniertes TLS-Zertifikat fuer localhost
[secrets] TLS-Zertifikat und htpasswd sind bereit
```

Beim ersten Lauf antwortete nginx mit HTTP 500, weil die htpasswd-Datei für die
Worker nicht lesbar war. Nach Korrektur der Rechte (644) lieferten beide
Oberflächen die erwarteten Antworten.

## Besuchsmetrik nach Neustart der Anwendung

Nach `docker compose up -d --build app` wurde die Startseite nicht aufgerufen.
Der Datenbankzähler und die Prometheus-Metrik stimmten dennoch überein:

```text
DB-Besuche: 15
app_visits_total 15.0
```

Damit ist belegt, dass die Metrik beim ersten Request aus MySQL geladen wird
und nicht mehr bis zum ersten Seitenaufruf bei `0` steht.

## Prometheus-Scrape-Ziele

```text
app | http://app:5000/metrics | up
node | http://node-exporter:9100/metrics | up
ping | http://ping-exporter:9101/metrics | up
prometheus | http://localhost:9090/metrics | up
```

## Prometheus → Alertmanager

```text
{"status":"success","data":{"activeAlertmanagers":[{"url":"http://alertmanager:9093/api/v2/alerts"}],"droppedAlertmanagers":[]}}
```

## Alert-Regeln im Normalzustand

```text
InstanceDown | inactive | health=ok
DatenbankNichtErreichbar | inactive | health=ok
PingZielAusgefallen | inactive | health=ok
HoheCPUAuslastung | inactive | health=ok
```

## Alarmfall: ml-ping-exporter gestoppt

Der Container `ml-ping-exporter` wurde gestoppt. Die Prometheus-API zeigte den
Alarm zuerst als `pending` (Wartezeit läuft):

```json
{"labels":{"alertname":"InstanceDown","instance":"ping-exporter:9101","job":"ping","severity":"critical"},"annotations":{"description":"Der Scrape-Job ping liefert seit mehr als einer Minute keine Metriken.","summary":"Ziel ping-exporter:9101 ist nicht erreichbar"},"state":"pending","activeAt":"2026-12-13T14:17:55.218429975Z","value":"0e+00"}
```

Nach Ablauf der Wartezeit `for: 1m` wechselte `InstanceDown` auf `firing`:

```json
{"labels":{"alertname":"InstanceDown","instance":"ping-exporter:9101","job":"ping","severity":"critical"},"annotations":{"description":"Der Scrape-Job ping liefert seit mehr als einer Minute keine Metriken.","summary":"Ziel ping-exporter:9101 ist nicht erreichbar"},"state":"firing","activeAt":"2026-12-13T14:17:55.218429975Z","value":"0e+00"}
```

Der Alertmanager bestätigte den aktiven Alarm und den Empfänger `webhook-sink`:

```json
[{"annotations":{"description":"Der Scrape-Job ping liefert seit mehr als einer Minute keine Metriken.","summary":"Ziel ping-exporter:9101 ist nicht erreichbar"},"endsAt":"2026-12-13T14:22:55.218Z","fingerprint":"f4917c10e971fcc6","receivers":[{"name":"webhook-sink"}],"startsAt":"2026-12-13T14:18:55.218Z","status":{"inhibitedBy":[],"mutedBy":[],"silencedBy":[],"state":"active"},"updatedAt":"2026-12-13T14:19:10.162Z","generatorURL":"https://localhost:9090/graph?g0.expr=up+%3D%3D+0\u0026g0.tab=1","labels":{"alertname":"InstanceDown","instance":"ping-exporter:9101","job":"ping","severity":"critical"}}]
```

Ausgabe des Empfängers `alert-sink`:

```text
ALERT status=firing name=InstanceDown job=ping instance=ping-exporter:9101
```

Nach `docker start ml-ping-exporter` kam auch die Entwarnung an:

```text
ALERT status=resolved name=InstanceDown job=ping instance=ping-exporter:9101
```

Damit ist die Kette Prometheus → Alertmanager → Webhook Ende-zu-Ende belegt.
Die übrigen drei Regeln wurden nicht separat ausgelöst; die Prometheus-API
bestätigt für alle Regeln `health=ok`.

## Grafana-Dashboard

```text
dash-folder | Monitoring-Labor | /dashboards/f/bg71zf5vlxfy8e/monitoring-labor
dash-db | Monitoring-Labor | /d/monitoring-lab/monitoring-labor
```

Das Dashboard wird per Provisioning aus `grafana/dashboards/monitoring-lab.json`
geladen und ist nur nach Anmeldung verfügbar.

## Image-Scan mit Trivy 0.58.0

Gescannt wurden die selbst gebauten Images mit `--severity HIGH,CRITICAL
--ignore-unfixed` (nur behebbare Treffer). Ergebnis der Distributionsebene:

```text
monitoring-lab-app             Total: 0 (HIGH: 0, CRITICAL: 0)
monitoring-lab-app (python)    Total: 0 (HIGH: 0, CRITICAL: 0)
monitoring-lab-ping-exporter   Total: 0 (HIGH: 0, CRITICAL: 0)
monitoring-lab-alert-sink      Total: 0 (HIGH: 0, CRITICAL: 0)
monitoring-lab-nginx           Total: 0 (HIGH: 0, CRITICAL: 0)
```

Die App meldete vor der Aktualisierung drei HIGH-Treffer im Python-Paket
`cryptography` 49.0.0 (u. a. CVE-2026-69247, behoben in 50.0.0). Nach dem
Update auf `cryptography==51.0.1` war die Liste leer.

Fremdimages im selben Scan (nur zur Information, nicht Teil des CI-Gates):

```text
mysql:8.0.46              OS: 8 HIGH, 1 CRITICAL (behebbar)
prom/prometheus:v3.17.0   OS: 1 HIGH
prom/alertmanager:v0.35.1 OS: 1 HIGH
prom/node-exporter:v1.13.1 keine Treffer
grafana/grafana:12.4.17   7 HIGH (behebbar)
```

Diese Treffer liegen in Distributionspaketen der Herstellerimages und lassen
sich nur durch ein neues Herstellerimage beheben. Deshalb prüft die CI nur die
vier Eigenbauten.

## CI-Lauf in GitHub Actions

Der Workflow `.github/workflows/ci.yml` enthält drei Jobs: Tests,
Compose-Validierung und Image-Build, einen Trivy-Scan der selbst gebauten
Images sowie einen Integrationstest, der den Stack startet, TLS und Basic Auth
prüft und den Alarmfall bis zum Webhook nachweist. Der Lauf mit allen drei
Jobs war erfolgreich:

```text
Lauf 49187554214 (Commit aaf8fe8)
Tests, Compose-Validierung und Image-Build: success (34 s)
Trivy-Scan der selbst gebauten Images: success (1 m 37 s)
Integrationstest (Stack, TLS, Alertmanager): success (2 m 50 s)
  - Stack starten: success
  - Auf die Webseite warten: success
  - TLS und Basic Auth prüfen: success
  - Alarmfall bis zum Webhook nachweisen: success
https://github.com/karim-bourchkak/Docker-Monitoring-Stack/actions/runs/49187554214
```

Der Integrationstest stoppte `ml-ping-exporter`, wartete auf `InstanceDown` und
fand den Alarm sowohl im Log von `alert-sink` als auch in den APIs von
Prometheus und Alertmanager, bevor der Stack mit `docker compose down -v`
entfernt wurde. Der dritte Job (`security-scan`) baut die vier Eigenbauten und
bricht bei einem behebbaren HIGH/CRITICAL-Treffer ab.
