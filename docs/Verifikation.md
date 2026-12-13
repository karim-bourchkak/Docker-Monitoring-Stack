# Reale Verifikationsausgabe

Erfasst am 13.12.2026 auf dem Entwicklungsrechner (Windows 11, Docker Desktop).
Alle Ausgaben wurden direkt aus der laufenden Umgebung übernommen und nicht nachträglich verändert.

## Umgebung

```text
Client: 29.9.1 / Server: 29.9.1
Docker Compose version v5.6.0
```

## Containerdienste

```text
NAME               IMAGE                          STATUS                   PORTS
ml-app             monitoring-lab-app             Up 3 minutes (healthy)   5000/tcp
ml-grafana         grafana/grafana:11.2.2         Up 23 hours              0.0.0.0:3000->3000/tcp, [::]:3000->3000/tcp
ml-mysql           mysql:8.0.40                   Up 23 hours (healthy)    3306/tcp, 33060/tcp
ml-nginx           nginx:1.27-alpine              Up 23 hours (healthy)    0.0.0.0:8080->80/tcp, [::]:8080->80/tcp
ml-node-exporter   prom/node-exporter:v1.8.2      Up 23 hours              9100/tcp
ml-ping-exporter   monitoring-lab-ping-exporter   Up 23 hours              9101/tcp
ml-prometheus      prom/prometheus:v2.54.1        Up 23 hours              0.0.0.0:9090->9090/tcp, [::]:9090->9090/tcp
```

## Testlauf Webanwendung (pytest, 5 Tests)

```text
============================= test session starts ==============================
platform linux -- Python 3.11.9, pytest-8.3.3, pluggy-1.7.0 -- /usr/local/bin/python
cachedir: .pytest_cache
rootdir: /app
collecting ... collected 5 items

tests/test_app.py::test_index_zeigt_besuchszaehler PASSED                [ 20%]
tests/test_app.py::test_healthz_meldet_ok PASSED                         [ 40%]
tests/test_app.py::test_healthz_meldet_datenbankfehler PASSED            [ 60%]
tests/test_app.py::test_metrics_enthaelt_anwendungsmetriken PASSED       [ 80%]
tests/test_app.py::test_besuchsmetrik_wird_aus_datenbank_initialisiert PASSED [100%]

============================== 5 passed in 0.57s ===============================
Exit-Code: 0
```

## Testlauf Ping-Exporter (pytest, 7 Tests)

```text
============================= test session starts ==============================
platform linux -- Python 3.11.9, pytest-8.3.3, pluggy-1.7.0 -- /usr/local/bin/python
cachedir: .pytest_cache
rootdir: /exporter
collecting ... collected 7 items

tests/test_exporter.py::test_parse_rtt[64 bytes from 1.1.1.1: icmp_seq=1 ttl=57 time=12.4 ms-0.0124] PASSED [ 14%]
tests/test_exporter.py::test_parse_rtt[64 bytes from 192.168.1.1: icmp_seq=1 ttl=64 time<1 ms-0.001] PASSED [ 28%]
tests/test_exporter.py::test_parse_rtt[Destination Host Unreachable-None] PASSED [ 42%]
tests/test_exporter.py::test_parse_rtt[-None] PASSED                     [ 57%]
tests/test_exporter.py::test_ping_command_linux PASSED                   [ 71%]
tests/test_exporter.py::test_check_target_erfolg PASSED                  [ 85%]
tests/test_exporter.py::test_check_target_timeout PASSED                 [100%]

============================== 7 passed in 0.26s ===============================
Exit-Code: 0
```

## Erreichbarkeit der Dienste

```text
http://localhost:8080/ -> HTTP 200
http://localhost:8080/healthz -> HTTP 200
http://localhost:8080/metrics -> HTTP 200
http://localhost:9090/-/healthy -> HTTP 200
http://localhost:3000/api/health -> HTTP 200
```

Hinweis: Der Aufruf von `/` über nginx erhöht den Besuchszähler in MySQL und damit `app_visits_total`.

## Besuchsmetrik nach Neustart der Anwendung

Nach `docker compose up -d --build app` wurde die Startseite nicht aufgerufen.
Der Datenbankzähler und die Prometheus-Metrik stimmten dennoch überein:

```text
DB-Besuche: 15
app_visits_total 15.0
```

Damit ist belegt, dass die Metrik beim ersten Request aus MySQL geladen wird
und nicht mehr bis zum ersten Seitenaufruf bei `0` steht.

## CI-Lauf in GitHub Actions

Der Workflow `.github/workflows/ci.yml` lief für Commit `c9c8564` erfolgreich:

```text
Job "Tests, Compose-Validierung und Image-Build": success
Dauer: 24 s
https://github.com/karim-bourchkak/Docker-Monitoring-Stack/actions/runs/49111711269
```

## Prometheus-Scrape-Ziele

```text
app | http://app:5000/metrics | up
node | http://node-exporter:9100/metrics | up
ping | http://ping-exporter:9101/metrics | up
prometheus | http://localhost:9090/metrics | up
```

## Ausgewählte Metriken (Prometheus-Abfrage)

```text
up => {"__name__":"up","instance":"app:5000","job":"app"} = 1
up => {"__name__":"up","instance":"ping-exporter:9101","job":"ping"} = 1
up => {"__name__":"up","instance":"node-exporter:9100","job":"node"} = 1
up => {"__name__":"up","instance":"localhost:9090","job":"prometheus"} = 1
app_db_up => {"__name__":"app_db_up","instance":"app:5000","job":"app"} = 1
app_visits_total => {"__name__":"app_visits_total","instance":"app:5000","job":"app"} = 13
ping_up => {"__name__":"ping_up","instance":"ping-exporter:9101","job":"ping","target":"app"} = 1
ping_up => {"__name__":"ping_up","instance":"ping-exporter:9101","job":"ping","target":"1.1.1.1"} = 1
ping_up => {"__name__":"ping_up","instance":"ping-exporter:9101","job":"ping","target":"8.8.8.8"} = 1
sum(rate(app_http_requests_total[5m])) => {} = 0.1379542451696255
```

## Alert-Regeln im Normalzustand

```text
InstanceDown | inactive | health=ok
DatenbankNichtErreichbar | inactive | health=ok
PingZielAusgefallen | inactive | health=ok
HoheCPUAuslastung | inactive | health=ok
```

## Alarmfall: ml-app gestoppt

Der Container `ml-app` wurde gestoppt. Nach Ablauf der Wartezeit `for: 1m` wechselte die Regel `InstanceDown` in den Status `firing`. Die folgende Ausgabe stammt aus `/api/v1/alerts` während der Störung:

```text
InstanceDown / firing / activeAt 2026-12-13T12:02:40.218429975Z
PingZielAusgefallen / pending / activeAt 2026-12-13T12:02:55.218429975Z
```

Screenshot: `images/prometheus-alert-firing.png` (Status FIRING, Schweregrad critical, Wert 0).

Nach dem Test wurde `ml-app` wieder gestartet; der Container erreichte erneut den Zustand `healthy`.

## Grafana-Dashboard

```text
dash-folder | Monitoring-Labor | /dashboards/f/bg71zf5vlxfy8e/monitoring-labor
dash-db | Monitoring-Labor | /d/monitoring-lab/monitoring-labor
```

Das Dashboard wird per Provisioning aus `grafana/dashboards/monitoring-lab.json` geladen und ist ohne manuelle Einrichtung verfügbar.
