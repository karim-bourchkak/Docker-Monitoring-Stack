# Dockerisiertes Monitoring-Labor

[![CI](https://github.com/karim-bourchkak/Docker-Monitoring-Stack/actions/workflows/ci.yml/badge.svg)](https://github.com/karim-bourchkak/Docker-Monitoring-Stack/actions/workflows/ci.yml)

Eine kleine, aber vollständige Webanwendung mit Datenbank, Reverse Proxy und
einem kompletten Monitoring-Stack – alles mit Docker Compose betrieben und
nachvollziehbar dokumentiert.

Die Anwendung ist eine Flask-Webseite, die jeden Besuch in MySQL speichert.
nginx liefert die Seite aus, Prometheus sammelt Metriken von der Anwendung,
vom Host, von einem selbst geschriebenen Ping-Exporter und von sich selbst.
Grafana stellt die Daten in einem automatisch provisionierten Dashboard dar.
Vier Alert-Regeln überwachen Ausfälle und Last.

| | |
|---|---|
| **Bezug** | Fachinformatiker für Systemintegration |
| **Umgebung** | Windows 11, Docker Desktop (WSL2), Docker 29.9.1, Compose v5.6.0 |
| **Bearbeitungsstand** | Dezember 2026 |
| **Status** | lauffähig, 12 automatisierte Tests bestanden, 4/4 Scrape-Ziele erreichbar |
| **CI** | GitHub Actions: Teststufen beider Images, Compose-Validierung und Image-Build |
| **Öffentliche Ports** | `8080` (Webseite), `9090` (Prometheus), `3000` (Grafana) |
| **Dokumentation** | [Projektdokumentation](docs/Projektdokumentation.md), [Verifikationsausgabe](docs/Verifikation.md) |

## Inhaltsverzeichnis

- [1. Projektüberblick](#1-projektüberblick)
- [2. Lernziele](#2-lernziele)
- [3. Architektur und Komponenten](#3-architektur-und-komponenten)
- [4. Technischer Hintergrund](#4-technischer-hintergrund)
- [5. Umsetzung](#5-umsetzung)
- [6. Verifikation und Testprotokoll](#6-verifikation-und-testprotokoll)
- [7. Screenshots](#7-screenshots)
- [8. Sicherheitsbetrachtung und Grenzen](#8-sicherheitsbetrachtung-und-grenzen)
- [9. Typische Fehler und Hinweise](#9-typische-fehler-und-hinweise)
- [10. Erweiterungsmöglichkeiten](#10-erweiterungsmöglichkeiten)
- [11. Fazit und Reflexion](#11-fazit-und-reflexion)
- [12. Dateien und Quellen](#12-dateien-und-quellen)

## 1. Projektüberblick

Vier getrennte Übungsprojekte aus der Lernphase – eine Flask-Demo, ein
Prometheus/Grafana-Aufbau, ein Ping-Skript und ein nginx/MySQL-Beispiel –
wurden zu **einem** zusammenhängenden Projekt zusammengeführt. Statt vier
dünner Einzeldateien gibt es jetzt einen Stack, der sich mit einem Befehl
starten lässt und alle Schichten abdeckt:

- Webanwendung mit echter Datenbankanbindung statt statischer Beispielseite
- Reverse Proxy als einziger Zugang zur Anwendung
- Metriken aus drei Perspektiven: Anwendung, Host und Netzwerk
- Dashboard und Alarmregeln als versionierte Konfiguration
- automatisierte Tests und ein wiederholbares Prüfskript

Der Schwerpunkt liegt auf **Systemintegration**: Container sauber vernetzen,
Dienste voneinander abhängig starten, Zustände prüfen, Metriken einsammeln und
Störungen sichtbar machen. Die Anwendung selbst ist bewusst klein und dient als
realistischer Testkandidat.

## 2. Lernziele

- Docker Compose mit mehreren Diensten, benannten Volumes und getrennten Netzen
- Mehrstufige Docker-Builds mit Test- und Laufzeitstufe
- Flask-Anwendung mit MySQL, Healthcheck und Prometheus-Metriken
- nginx als Reverse Proxy inklusive Security-Headern und Timeouts
- Pull-basiertes Monitoring mit Prometheus verstehen und einrichten
- Einen eigenen Exporter in Python schreiben und als Metrik-Endpunkt bereitstellen
- Grafana-Datenquelle und Dashboard per Provisioning reproduzierbar machen
- PromQL-Abfragen und Alert-Regeln mit Wartezeit (`for`) formulieren
- Fehlerbilder systematisch eingrenzen: Portkonflikte, Netzwerke, DNS, Healthchecks

## 3. Architektur und Komponenten

```mermaid
flowchart LR
    Browser([Browser]) -->|":8080"| Nginx[nginx]
    Nginx -->|"app:5000"| App[Flask-App / Gunicorn]
    App -->|"mysql:3306"| MySQL[(MySQL 8.0)]

    Prometheus[Prometheus] -->|"scrape"| App
    Prometheus -->|"scrape"| NodeExporter[node_exporter]
    Prometheus -->|"scrape"| PingExporter[ping_exporter]
    Prometheus -->|"scrape"| Prometheus

    Grafana[Grafana] -->|"PromQL"| Prometheus
    Browser -->|":9090"| Prometheus
    Browser -->|":3000"| Grafana
```

### Netze

| Netz | Teilnehmer | Zweck |
|---|---|---|
| `frontend` | nginx, app | Nur nginx spricht mit der Anwendung. |
| `backend` (`internal: true`) | app, mysql | Datenbankverkehr, kein Zugang nach außen. |
| `monitoring` | app, prometheus, node-exporter, ping-exporter, grafana | Metriken und Darstellung. |

MySQL hat **kein** Port-Mapping zum Host. Die Anwendung ist ausschließlich über
nginx auf Port `8080` erreichbar. Prometheus und Grafana sind für die Demo direkt
auf `9090` bzw. `3000` veröffentlicht.

### Dienste

| Dienst | Image / Basis | Aufgabe |
|---|---|---|
| `mysql` | `mysql:8.0.40` | Speichert die Besuche; Daten in Volume `mysql-data`. |
| `app` | `python:3.11.9-slim`, Flask, Gunicorn | Webseite, `/healthz`, `/metrics`; läuft als Benutzer `app`. |
| `nginx` | `nginx:1.27-alpine` | Reverse Proxy, Security-Header, einziger Webzugang. |
| `prometheus` | `prom/prometheus:v2.54.1` | Scraping, TSDB (15 Tage Retention), Alert-Regeln. |
| `node-exporter` | `prom/node-exporter:v1.8.2` | Host-Metriken (CPU, RAM, Dateisystem) aus dem Linux-Kontext. |
| `ping-exporter` | `python:3.11.9-alpine` | Eigener Exporter: ICMP-Erreichbarkeit und Latenz. |
| `grafana` | `grafana/grafana:11.2.2` | Dashboard, Datenquelle und Ordner per Provisioning. |

## 4. Technischer Hintergrund

**Pull-Monitoring.** Prometheus fragt die Zielsysteme selbst in einem festen
Intervall ab (`scrape_interval: 15s`). Die Dienste müssen also nur einen
Metrik-Endpunkt bereitstellen, keine Verbindung zu Prometheus aufbauen. Das
vereinfacht Firewall-Regeln und macht den Zustand eines Ziels direkt sichtbar:
Die Metrik `up` ist `1`, wenn der letzte Scrape erfolgreich war, sonst `0`.

**Exporter.** `node_exporter` liest Betriebssystemwerte aus `/proc` und `/sys`.
Der eigene `ping-exporter` führt alle 15 Sekunden einen ICMP-Ping aus und stellt
`ping_up`, `ping_rtt_seconds` und `ping_check_duration_seconds` bereit. Damit
wird das frühere Ping-Skript, das nur Text in eine Konsole schrieb, zu einer
maschinenlesbaren Metrik.

**Anwendungsmetriken.** Die Flask-App nutzt `prometheus-client` und liefert:
`app_http_requests_total` (Counter mit Methode, Pfad, Status),
`app_db_up` (Gauge, Datenbank erreichbar) und `app_visits_total` (Gauge,
gespeicherte Besuche). Die Besuchsmetrik wird beim ersten Request aus MySQL
geladen und bei jedem Aufruf der Startseite aktualisiert, der Anfrage-Counter
bei jeder Anfrage.

**Provisioning statt Klicken.** Datenquelle und Dashboard liegen als YAML bzw.
JSON im Repository. Grafana lädt sie beim Start; Änderungen an den Dateien
werden im laufenden Betrieb alle 30 Sekunden übernommen. Ein neuer Rechner
braucht dadurch keine manuelle Einrichtung.

**Alert-Regeln.** Prometheus wertet die Regeln alle 15 Sekunden aus. Die
Wartezeit `for: 1m` verhindert, dass ein einzelner fehlgeschlagener Scrape
sofort einen Alarm auslöst. Insgesamt gibt es vier Regeln:

| Alarm | Bedingung | Wartezeit | Schweregrad |
|---|---|---|---|
| `InstanceDown` | `up == 0` | 1 m | critical |
| `DatenbankNichtErreichbar` | `app_db_up == 0` | 1 m | critical |
| `PingZielAusgefallen` | `ping_up == 0` | 1 m | warning |
| `HoheCPUAuslastung` | CPU-Auslastung > 85 % | 5 m | warning |

**Mehrstufige Images.** Die Dockerfiles besitzen eine `test`- und eine
`runtime`-Stufe. Die Teststufe installiert `pytest`, kopiert die Tests und führt
sie aus. Schlägt ein Test fehl, bricht der Build ab. Die Laufzeitstufe enthält
keine Testabhängigkeiten und startet als nicht privilegierter Benutzer.

## 5. Umsetzung

### Aufbau

1. **Datenbank** – MySQL mit benanntem Volume, eigenem Benutzer und
   `mysqladmin ping` als Healthcheck.
2. **Anwendung** – Flask-App mit Verbindungs-Timeouts, idempotentem Anlegen der
   Tabelle `visits`, Fehlerbehandlung und drei Metriken. Start erst, wenn MySQL
   `healthy` ist.
3. **Reverse Proxy** – nginx wartet auf die `healthy`-Anwendung, setzt
   `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` und
   `server_tokens off`.
4. **Metriken** – Prometheus scraped app, node-exporter, ping-exporter und sich
   selbst. Die Regeldatei wird eingebunden.
5. **Ping-Exporter** – Python-Container mit `iputils`, `setcap cap_net_raw+ep`
   und der Capability `NET_RAW`; läuft als Benutzer `exporter`.
6. **Grafana** – Datenquelle `Prometheus` und Dashboard `Monitoring-Labor`
   werden aus Dateien geladen. Anonymer Lesezugriff ist für die Demo aktiviert.
7. **Tests und Prüfskript** – pytest in beiden Images, dazu
   `scripts/verify.ps1` für Endpunkte, Scrape-Ziele und Containerstatus.
   Dieselben Teststufen, die Compose-Validierung und der Image-Build laufen in
   GitHub Actions (`.github/workflows/ci.yml`).

### Wichtige Dateien

| Datei | Inhalt |
|---|---|
| `docker-compose.yml` | sieben Dienste, drei Netze, drei Volumes, Healthchecks |
| `app/app.py` | Flask-Routen `/`, `/healthz`, `/metrics`, DB-Logik |
| `app/templates/index.html` | deutschsprachige Oberfläche, Besuchstabelle |
| `app/Dockerfile` | Test- und Laufzeitstufe, non-root, Healthcheck |
| `nginx/nginx.conf` | Proxy-Regeln, Timeouts, Security-Header |
| `prometheus/prometheus.yml` | Scrape-Konfiguration für vier Jobs |
| `prometheus/alerts.yml` | vier Alert-Regeln inklusive Annotationen |
| `ping-exporter/exporter.py` | ICMP-Prüfung, Parsing, Metrik-Endpunkt |
| `grafana/provisioning/...` | Datenquelle und Dashboard-Provider |
| `grafana/dashboards/monitoring-lab.json` | zehn Panels (Status, CPU, RAM, HTTP, Ping) |
| `scripts/verify.ps1` | automatisierte Abnahme auf Windows |

### Start

Voraussetzungen: Docker Desktop mit laufendem Daemon, freie Ports `3000` und
`8080`, Internetzugang für die öffentlichen Ping-Ziele.

```powershell
Copy-Item .env.example .env
notepad .env                      # Passwörter ersetzen
docker compose up -d --build
powershell -ExecutionPolicy Bypass -File .\scripts\verify.ps1
```

Danach:

- Webseite: <http://localhost:8080>
- Prometheus: <http://localhost:9090>
- Grafana: <http://localhost:3000> (anonymer Lesezugriff; Admin-Zugang über `.env`)

### Tests

```powershell
docker build --target test -t ml-app-test ./app
docker build --target test -t ml-ping-test ./ping-exporter
docker run --rm ml-app-test python -m pytest -v
docker run --rm ml-ping-test python -m pytest -v
```

Der Build der Teststufe führt die Tests bereits aus. Ein fehlgeschlagener Test
verhindert das Image und damit den Start.

### Stoppen

```powershell
docker compose down          # Container und Netze entfernen, Daten bleiben
docker compose down -v       # zusätzlich alle Volumes und damit die Daten löschen
```

### Geheimnisse

Alle Passwörter stehen in `.env`, das per `.gitignore` ausgeschlossen ist.
Eingecheckt ist nur `.env.example` mit Platzhaltern. Die Compose-Datei liest die
Werte über Umgebungsvariablen; im Repository befinden sich keine Klartext-
Passwörter.

## 6. Verifikation und Testprotokoll

Die vollständigen, unveränderten Ausgaben stehen in
[`docs/Verifikation.md`](docs/Verifikation.md). Die Screenshots in Abschnitt 7
stammen aus demselben Lauf.

| Nr. | Prüfung | Erwartung | Ergebnis |
|---|---|---|---|
| T1 | `docker compose config --quiet` | Konfiguration gültig | bestanden |
| T2 | `docker compose up -d --build` | sieben Container starten | bestanden |
| T3 | `docker compose ps` | app, mysql, nginx `healthy`; übrige `Up` | bestanden |
| T4 | `GET http://localhost:8080/` | HTTP 200, Seite zeigt Besuche und MySQL `online` | bestanden |
| T5 | `GET /healthz` | HTTP 200, `database: reachable` | bestanden |
| T6 | `GET /metrics` | `app_http_requests_total`, `app_db_up`, `app_visits_total` vorhanden | bestanden |
| T7 | Prometheus `/api/v1/targets` | 4 von 4 Zielen `up` | bestanden |
| T8 | Grafana `/api/health` und Dashboard-Suche | HTTP 200, Dashboard provisioniert | bestanden |
| T9 | pytest Anwendung | 5 Tests bestanden | bestanden |
| T10 | pytest Ping-Exporter | 7 Tests bestanden | bestanden |
| T11 | `docker stop ml-app`, ca. 85 s warten | `InstanceDown` wechselt auf `firing` | bestanden (Screenshot) |
| T12 | `docker start ml-app` | Container wieder `healthy`, Regel wieder `inactive` | bestanden |
| T13 | GitHub Actions CI | Teststufen, Compose-Validierung und Image-Build | bestanden (Lauf 49111711269) |

Zusätzlich prüft `scripts/verify.ps1` die vier HTTP-Endpunkte, alle aktiven
Scrape-Ziele und den Containerstatus. Der Lauf endete mit
„Alle Prüfungen bestanden“.

**Zum Alarmtest:** Der Status wurde nicht nur behauptet, sondern über die
Prometheus-API abgefragt. Während der Störung meldete `/api/v1/alerts`:

```text
InstanceDown / firing / activeAt 2026-12-13T12:02:40Z
PingZielAusgefallen / pending / activeAt 2026-12-13T12:02:55Z
```

Der Screenshot zeigt den Status `FIRING` mit Schweregrad `critical` und dem
Wert `0`. Nach dem Neustart der Anwendung war die Regel wieder `inactive`.

**Abgrenzung des Alarmtests:** Aktiv ausgelöst wurde nur `InstanceDown`.
`PingZielAusgefallen` erreichte während der Störung den Status `pending`, weil
die gestoppte App auch als Ping-Ziel dient. `DatenbankNichtErreichbar` und
`HoheCPUAuslastung` wurden nicht separat provoziert; für alle vier Regeln
bestätigte die Prometheus-API jedoch `health=ok`, also eine gültige Auswertung.
Damit ist die Funktionskette des Alertings belegt, nicht jeder einzelne
Auslöser.

## 7. Screenshots

Alle Aufnahmen stammen aus dem realen Stack; es sind keine Mockups oder
nachträglich bearbeiteten Ansichten.

### Webseite über nginx

![Webseite über nginx](images/app-ueber-nginx.png)

Die Seite zeigt die Anzahl der in MySQL gespeicherten Besuche, den
Datenbankstatus und die letzten Zeitstempel. Aufruf über Port `8080`, also
durch den Reverse Proxy.

### Prometheus-Scrape-Ziele

![Prometheus-Scrape-Ziele](images/prometheus-targets.png)

Alle vier Jobs (`app`, `node`, `ping`, `prometheus`) sind `UP`.

### Grafana-Dashboard

![Grafana-Dashboard](images/grafana-dashboard.png)

Provisioniertes Dashboard mit Statuskacheln, CPU- und RAM-Verlauf,
HTTP-Anfrage-Rate und Ping-Latenz. Die Werte sind Live-Metriken aus dem Labor.

### Alarmfall

![Alarm InstanceDown im Status FIRING](images/prometheus-alert-firing.png)

Die Anwendung wurde gestoppt; nach Ablauf der Wartezeit zeigt Prometheus den
Alarm `InstanceDown` als `FIRING`.

## 8. Sicherheitsbetrachtung und Grenzen

### Umgesetzt

- Keine Passwörter im Repository; `.env` ist ausgeschlossen, `.env.example`
  enthält nur Platzhalter.
- MySQL ist nicht vom Host erreichbar; das Backend-Netz ist `internal`.
- Die Anwendung ist nur über nginx erreichbar, nicht direkt vom Host.
- App und Ping-Exporter laufen als nicht privilegierte Benutzer.
- Der Ping-Exporter erhält nur die Capability `NET_RAW` statt `privileged`.
- nginx sendet keine Versionsnummer und setzt grundlegende Security-Header.
- Healthchecks und `depends_on` verhindern einen Start ins Leere.
- Images sind auf feste Versionen gepinnt, nicht auf `latest`.

### Grenzen

Dies ist ein **Labor- und Portfolioprojekt**, kein Produktivbetrieb:

- Prometheus und Grafana sind unverschlüsselt und ohne vorgeschaltete
  Authentifizierung erreichbar; Grafana erlaubt anonymes Lesen für die Demo.
- Es gibt keinen Alertmanager. Alarme sind nur in der Prometheus-Oberfläche
  sichtbar, es werden keine E-Mails oder Chat-Nachrichten versendet.
- Prometheus kann seinen eigenen Ausfall nicht melden, weil dann auch die
  Auswertung der Regeln steht.
- Die Images sind über Tags, nicht über Digests gepinnt; ein Vulnerability-
  Scan und automatische Updates fehlen.
- Es gibt keine Ressourcenlimits, keine Backup-Strategie und keine
  Hochverfügbarkeit. Die Retention beträgt 15 Tage.
- nginx selbst liefert keine Metriken; dafür wäre ein zusätzlicher Exporter
  nötig.
- `app_visits_total` wird beim ersten Request aus MySQL geladen; bei einem
  Datenbankausfall bleibt der zuletzt bekannte Wert stehen.
- Die CI prüft Teststufen, Compose-Konfiguration und Image-Build. Der
  vollständige Integrationslauf mit Healthchecks und Alarmauslösung bleibt ein
  manueller Abnahmetest, weil GitHub Actions keine dauerhafte Laborumgebung
  ersetzt.

## 9. Typische Fehler und Hinweise

**Ports 3000 oder 8080 belegt.** Beim ersten Start liefen noch Container aus
früheren Übungen (`grafana`, `nginx_web`). Docker konnte die eigenen Container
nicht binden. Lösung: alte Container stoppen, danach `docker compose down` und
`docker compose up -d`. Vor dem Start prüfen:

```powershell
docker ps --format "{{.Names}} {{.Ports}}"
```

**Fehlende `.env`.** Ohne `.env` bleiben die Passwortvariablen leer; MySQL
startet mit ungültiger Konfiguration und die App kann sich nicht verbinden.
Immer `.env.example` kopieren und Werte setzen.

**Teststufe findet das Modul nicht.** Beim ersten Testlauf fehlte der
Modulpfad, weil pytest die Datei `app.py` nicht als importierbares Modul fand.
Lösung: `PYTHONPATH=/app` bzw. `/exporter` im Image setzen.

**Warnung beim nginx-Start.** Das Entrypoint-Skript meldet, dass es
`default.conf` nicht ändern kann. Das ist erwartet, weil die Datei schreibgeschützt
eingebunden ist; die eigene Konfiguration wird trotzdem geladen.

**Alarm erscheint nicht sofort.** Zwischen dem Stoppen eines Dienstes und dem
Status `firing` vergehen Scrape-Intervall und Wartezeit. Im Test waren es rund
80 Sekunden. Das ist gewollt und verhindert Alarmrauschen bei kurzen Aussetzern.

**Ping-Ziel `app`.** Der Ping-Exporter läuft im Monitoring-Netz und erreicht
`app` über den Containernamen. Wird die App gestoppt, schlägt auch dieser Ping
fehl; deshalb kann zusätzlich `PingZielAusgefallen` anlaufen.

## 10. Erweiterungsmöglichkeiten

- **Alertmanager** für E-Mail-, Matrix- oder Slack-Benachrichtigungen und
  Gruppierung von Alarmen.
- **TLS und Authentifizierung** für Prometheus und Grafana, z. B. über einen
  vorgeschalteten Reverse Proxy mit Basic Auth oder OAuth.
- **nginx-Metriken** über `nginx-prometheus-exporter`; damit wäre auch der
  Proxy selbst überwacht.
- **MySQL-Exporter** für Verbindungen, Abfragen und Latenzen der Datenbank.
- **Loki und Promtail** für zentrale Logs statt `docker logs`.
- **Integrationstests in der CI**, die den kompletten Stack starten und den
  Alarmfall automatisiert prüfen; bisher laufen dort nur Teststufen,
  Compose-Validierung und Image-Build.
- **Digest-Pinning und Scanning** (z. B. Trivy) für reproduzierbare, geprüfte
  Images.
- **Ressourcenlimits** und Backup-Konzept für einen länger laufenden Betrieb.
- **Synthetische Prüfungen** über mehrere Standorte statt nur aus dem
  Container-Netz.

## 11. Fazit und Reflexion

Aus vier kleinen Übungen ist ein Stack geworden, der die wichtigsten Aufgaben
der Systemintegration in einem Ablauf zeigt: Dienste containerisieren,
Netzwerke trennen, Abhängigkeiten über Healthchecks regeln, Metriken erheben,
darstellen und auf Störungen reagieren. Besonders lehrreich waren die Stellen,
an denen scheinbar alles lief, aber ein Port belegt war, ein Container das
falsche Netz hatte oder ein Test das Modul nicht importieren konnte.

Die Grenzen sind bewusst dokumentiert. Das Projekt ist kein Produktivsystem und
soll keines sein; es zeigt den Aufbau, die Tests und die ehrliche Bewertung der
verbleibenden Lücken. Die CI ist inzwischen eingerichtet; der nächste sinnvolle
Schritt wäre ein Alertmanager, danach TLS und Authentifizierung für die
Oberflächen.

## 12. Dateien und Quellen

```text
Docker-Monitoring-Stack/
├── app/
│   ├── app.py
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── templates/index.html
│   └── tests/test_app.py
├── nginx/nginx.conf
├── ping-exporter/
│   ├── exporter.py
│   ├── Dockerfile
│   ├── requirements.txt
│   └── tests/test_exporter.py
├── prometheus/
│   ├── prometheus.yml
│   └── alerts.yml
├── grafana/
│   ├── dashboards/monitoring-lab.json
│   └── provisioning/
│       ├── dashboards/dashboards.yml
│       └── datasources/datasource.yml
├── docs/
│   ├── Projektdokumentation.md
│   └── Verifikation.md
├── images/
│   ├── app-ueber-nginx.png
│   ├── grafana-dashboard.png
│   ├── prometheus-alert-firing.png
│   └── prometheus-targets.png
├── scripts/verify.ps1
├── docker-compose.yml
├── .env.example
├── .gitignore
├── LICENSE
└── README.md
```

### Quellen

- Docker Compose: <https://docs.docker.com/compose/>
- Dockerfile-Referenz: <https://docs.docker.com/reference/dockerfile/>
- Prometheus – Konfiguration: <https://prometheus.io/docs/prometheus/latest/configuration/configuration/>
- Prometheus – Alerting-Regeln: <https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/>
- Prometheus – Exporters: <https://prometheus.io/docs/instrumenting/exporters/>
- node_exporter: <https://github.com/prometheus/node_exporter>
- Grafana – Provisioning: <https://grafana.com/docs/grafana/latest/administration/provisioning/>
- Flask: <https://flask.palletsprojects.com/>
- PyMySQL: <https://pymysql.readthedocs.io/>
- prometheus-client (Python): <https://github.com/prometheus/client_python>
- MySQL-Image: <https://hub.docker.com/_/mysql>

## Lizenz

MIT – siehe [LICENSE](LICENSE).
