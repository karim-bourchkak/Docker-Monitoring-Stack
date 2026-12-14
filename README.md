# Dockerisiertes Monitoring-Labor

[![CI](https://github.com/karim-bourchkak/Docker-Monitoring-Stack/actions/workflows/ci.yml/badge.svg)](https://github.com/karim-bourchkak/Docker-Monitoring-Stack/actions/workflows/ci.yml)

Eine kleine, aber vollständige Webanwendung mit Datenbank, Reverse Proxy und
einem kompletten Monitoring-Stack – alles mit Docker Compose betrieben und
nachvollziehbar dokumentiert.

Die Anwendung ist eine Flask-Webseite, die jeden Besuch in MySQL speichert.
nginx liefert die Seite aus, Prometheus sammelt Metriken von der Anwendung,
vom Host, von einem selbst geschriebenen Ping-Exporter und von sich selbst.
Grafana stellt die Daten in einem automatisch provisionierten Dashboard dar.
Vier Alert-Regeln überwachen Ausfälle und Last. Der Alertmanager nimmt die
Alarme entgegen und liefert sie an einen eigenen Webhook-Empfänger, sodass der
Versand Ende-zu-Ende nachweisbar ist. nginx veröffentlicht die Oberflächen über
HTTPS; Prometheus und Alertmanager sind zusätzlich mit Basic Auth geschützt.

| | |
|---|---|
| **Bezug** | Fachinformatiker für Systemintegration |
| **Umgebung** | Windows 11, Docker Desktop (WSL2), Docker 29.9.1, Compose v5.6.0 |
| **Bearbeitungsstand** | Dezember 2026 |
| **Status** | lauffähig, 9 Container, 12 automatisierte Tests bestanden, 4/4 Scrape-Ziele erreichbar |
| **Sicherheit** | HTTPS (selbstsigniert), Basic Auth für Prometheus/Alertmanager, Grafana ohne anonymen Zugriff, Images per Digest gepinnt |
| **Image-Scan** | Trivy: selbst gebaute Images ohne bekannte behebbare HIGH/CRITICAL-Schwachstellen |
| **CI** | GitHub Actions: Teststufen, Compose-Validierung, Image-Build, Trivy-Scan und Integrationstest inklusive Alarmfall |
| **Öffentliche Ports** | `8080`/`8443` (Webseite), `9090` (Prometheus), `9093` (Alertmanager), `3000` (Grafana) |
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
    Browser([Browser]) -->|"8080/8443"| Nginx[nginx: TLS, Basic Auth]
    Nginx -->|"app:5000"| App[Flask-App / Gunicorn]
    Nginx -->|"grafana:3000"| Grafana[Grafana]
    Nginx -->|"prometheus:9090"| Prometheus[Prometheus]
    Nginx -->|"alertmanager:9093"| Alertmanager[Alertmanager]
    App -->|"mysql:3306"| MySQL[(MySQL 8.0)]

    Prometheus -->|"scrape"| App
    Prometheus -->|"scrape"| NodeExporter[node_exporter]
    Prometheus -->|"scrape"| PingExporter[ping_exporter]
    Prometheus -->|"scrape"| Prometheus
    Prometheus -->|"Alarme"| Alertmanager
    Alertmanager -->|"Webhook"| AlertSink[alert-sink]

    Grafana -->|"PromQL"| Prometheus
```

### Netze

| Netz | Teilnehmer | Zweck |
|---|---|---|
| `frontend` | nginx, app | Nur nginx spricht mit der Anwendung. |
| `backend` (`internal: true`) | app, mysql | Datenbankverkehr, kein Zugang nach außen. |
| `monitoring` | app, prometheus, node-exporter, ping-exporter, grafana, alertmanager, alert-sink, nginx | Metriken, Alarme und Darstellung. |

MySQL hat **kein** Port-Mapping zum Host. Die Anwendung ist ausschließlich über
nginx erreichbar. Auch Prometheus, Alertmanager und Grafana sind nur über nginx
veröffentlicht; die Container selbst haben keine Host-Ports. nginx beendet TLS
und schützt Prometheus/Alertmanager mit Basic Auth.

### Dienste

| Dienst | Image / Basis | Aufgabe |
|---|---|---|
| `mysql` | `mysql:8.0.46` (Digest) | Speichert die Besuche; Daten in Volume `mysql-data`. |
| `app` | `python:3.11-slim` (Digest), Flask, Gunicorn | Webseite, `/healthz`, `/metrics`; läuft als Benutzer `app`. |
| `nginx` | `nginx:1.27-alpine` (Digest) + OpenSSL | TLS-Terminierung, Basic Auth, Security-Header, einziger Webzugang. |
| `prometheus` | `prom/prometheus:v3.17.0` (Digest) | Scraping, TSDB (15 Tage Retention), Alert-Regeln, Versand an Alertmanager. |
| `alertmanager` | `prom/alertmanager:v0.35.1` (Digest) | Gruppierung der Alarme und Zustellung an den Webhook-Empfänger. |
| `alert-sink` | `python:3.11-slim` (Digest) | Kleiner Webhook-Empfänger, protokolliert Alarme mit Status und Labels. |
| `node-exporter` | `prom/node-exporter:v1.13.1` (Digest) | Host-Metriken (CPU, RAM, Dateisystem) aus dem Linux-Kontext. |
| `ping-exporter` | `python:3.11-alpine` (Digest) | Eigener Exporter: ICMP-Erreichbarkeit und Latenz. |
| `grafana` | `grafana/grafana:12.4.17` (Digest) | Dashboard, Datenquelle und Ordner per Provisioning; Login erforderlich. |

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

**Vom Alarm zur Benachrichtigung.** Prometheus sendet jeden Alarm an den
Alertmanager (`alertmanager:9093`). Dieser gruppiert nach `alertname` und `job`,
wartet zehn Sekunden und stellt den Alarm per Webhook an `alert-sink` zu. Der
Empfänger ist ein kleiner Python-Dienst ohne externe Abhängigkeiten; er
protokolliert Status und Labels und bestätigt mit HTTP 200. Dadurch lässt sich
der Versand real prüfen, ohne E-Mail- oder Chat-Zugangsdaten zu hinterlegen.
`send_resolved: true` sorgt dafür, dass auch die Entwarnung ankommt.

**TLS und Zugriffsschutz.** nginx erzeugt beim ersten Start ein selbstsigniertes
Zertifikat für `localhost` (SAN: `localhost`, `127.0.0.1`) und eine
htpasswd-Datei aus `MONITORING_ADMIN_USER`/`MONITORING_ADMIN_PASSWORD`. Die
Zertifikate liegen in `secrets/`, das per `.gitignore` ausgeschlossen ist.
Prometheus und Alertmanager sind nur mit Basic Auth erreichbar; ohne
Zugangsdaten antworten sie mit HTTP 401. Grafana ist ebenfalls nur über HTTPS
erreichbar, der anonyme Zugriff ist deaktiviert und die Anmeldung erfolgt mit
dem Admin-Konto aus `.env`.

**Mehrstufige Images.** Die Dockerfiles besitzen eine `test`- und eine
`runtime`-Stufe. Die Teststufe installiert `pytest`, kopiert die Tests und führt
sie aus. Schlägt ein Test fehl, bricht der Build ab. Die Laufzeitstufe enthält
keine Testabhängigkeiten und startet als nicht privilegierter Benutzer.

**Reproduzierbare und geprüfte Images.** Jedes Image ist im Compose-File sowohl
mit Version als auch mit `sha256`-Digest angegeben. Ein neuer Build zieht damit
exakt dieselben Bytes, auch wenn ein Tag im Registry später verschoben wird.
Die selbst gebauten Images spielen beim Build die Sicherheitsupdates der
Basis-Distribution ein (`apt-get upgrade` bzw. `apk upgrade`) und entfernen
`pip`, `setuptools` und `wheel` aus der Laufzeitstufe, weil sie dort nicht
gebraucht werden. Ein Trivy-Scan auf `HIGH` und `CRITICAL` zeigt für alle vier
selbst gebauten Images keine bekannten behebbaren Schwachstellen; die CI
wiederholt diesen Scan bei jedem Push und bricht bei einem Treffer ab.

## 5. Umsetzung

### Aufbau

1. **Datenbank** – MySQL mit benanntem Volume, eigenem Benutzer und
   `mysqladmin ping` als Healthcheck.
2. **Anwendung** – Flask-App mit Verbindungs-Timeouts, idempotentem Anlegen der
   Tabelle `visits`, Fehlerbehandlung und drei Metriken. Start erst, wenn MySQL
   `healthy` ist.
3. **Reverse Proxy** – nginx wartet auf die `healthy`-Anwendung, erzeugt beim
   Start Zertifikat und htpasswd, beendet TLS und setzt
   `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` und
   `server_tokens off`. Alle Oberflächen werden über nginx veröffentlicht.
4. **Metriken** – Prometheus scraped app, node-exporter, ping-exporter und sich
   selbst. Die Regeldatei wird eingebunden, Alarme gehen an den Alertmanager.
5. **Ping-Exporter** – Python-Container mit `iputils`, `setcap cap_net_raw+ep`
   und der Capability `NET_RAW`; läuft als Benutzer `exporter`.
6. **Grafana** – Datenquelle `Prometheus` und Dashboard `Monitoring-Labor`
   werden aus Dateien geladen. Anonymer Zugriff ist deaktiviert; die Anmeldung
   erfolgt über das Admin-Konto aus `.env`.
7. **Alerting** – Alertmanager mit Gruppierung und Webhook-Zustellung an
   `alert-sink`; der Empfänger protokolliert ausgelöste und aufgelöste Alarme.
8. **Tests und Prüfskript** – pytest in beiden Images, dazu
   `scripts/verify.ps1` für Endpunkte, TLS, Login, Scrape-Ziele und
   Containerstatus. Teststufen, Compose-Validierung, Image-Build und ein
   Integrationstest mit Alarmfall laufen in GitHub Actions
   (`.github/workflows/ci.yml`).

### Wichtige Dateien

| Datei | Inhalt |
|---|---|
| `docker-compose.yml` | neun Dienste, drei Netze, vier Volumes, Healthchecks |
| `app/app.py` | Flask-Routen `/`, `/healthz`, `/metrics`, DB-Logik |
| `app/templates/index.html` | deutschsprachige Oberfläche, Besuchstabelle |
| `app/Dockerfile` | Test- und Laufzeitstufe, non-root, Healthcheck |
| `nginx/nginx.conf` | TLS, Basic Auth, Proxy-Regeln, Timeouts, Security-Header |
| `nginx/Dockerfile` | nginx mit OpenSSL für die Zertifikatserzeugung |
| `nginx/lab-secrets.sh` | erzeugt Zertifikat und htpasswd beim ersten Start |
| `prometheus/prometheus.yml` | Scrape-Konfiguration und Alertmanager-Ziel |
| `prometheus/alerts.yml` | vier Alert-Regeln inklusive Annotationen |
| `alertmanager/alertmanager.yml` | Gruppierung und Webhook-Zustellung |
| `alert-sink/app.py` | Webhook-Empfänger, protokolliert Alarme |
| `ping-exporter/exporter.py` | ICMP-Prüfung, Parsing, Metrik-Endpunkt |
| `grafana/provisioning/...` | Datenquelle und Dashboard-Provider |
| `grafana/dashboards/monitoring-lab.json` | zehn Panels (Status, CPU, RAM, HTTP, Ping) |
| `scripts/verify.ps1` | automatisierte Abnahme auf Windows |

### Start

Voraussetzungen: Docker Desktop mit laufendem Daemon, freie Ports `3000`,
`8080`, `8443`, `9090` und `9093`, Internetzugang für die öffentlichen
Ping-Ziele.

```powershell
Copy-Item .env.example .env
notepad .env                      # Passwörter ersetzen
docker compose up -d --build
powershell -ExecutionPolicy Bypass -File .\scripts\verify.ps1
```

Danach:

- Webseite: <https://localhost:8443> (HTTP weiterhin auf <http://localhost:8080>)
- Prometheus: <https://localhost:9090> (Login: `MONITORING_ADMIN_USER`/`MONITORING_ADMIN_PASSWORD`)
- Alertmanager: <https://localhost:9093> (gleicher Login)
- Grafana: <https://localhost:3000> (Login: `GF_SECURITY_ADMIN_USER`/`GF_SECURITY_ADMIN_PASSWORD`)

Das Zertifikat ist selbstsigniert. Der Browser zeigt deshalb beim ersten Aufruf
eine Warnung; für das Labor kann sie akzeptiert werden. Die Dateien liegen unter
`secrets/` und werden beim ersten Start automatisch erzeugt.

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

TLS-Zertifikat und htpasswd werden beim ersten Start von `nginx` erzeugt und
unter `secrets/` abgelegt. Auch dieser Ordner ist per `.gitignore`
ausgeschlossen. Wird `MONITORING_ADMIN_PASSWORD` geändert, schreibt der
Container die htpasswd-Datei beim nächsten Start neu; das Zertifikat bleibt
erhalten. Zum vollständigen Neuerzeugen genügt es, `secrets/` zu löschen.

## 6. Verifikation und Testprotokoll

Die vollständigen, unveränderten Ausgaben stehen in
[`docs/Verifikation.md`](docs/Verifikation.md). Die Screenshots in Abschnitt 7
stammen aus demselben Lauf.

| Nr. | Prüfung | Erwartung | Ergebnis |
|---|---|---|---|
| T1 | `docker compose config --quiet` | Konfiguration gültig | bestanden |
| T2 | `docker compose up -d --build` | neun Container starten | bestanden |
| T3 | `docker compose ps` | app, mysql, nginx, alert-sink `healthy`; übrige `Up` | bestanden |
| T4 | `GET http://localhost:8080/` | HTTP 200, Seite zeigt Besuche und MySQL `online` | bestanden |
| T5 | `GET /healthz` | HTTP 200, `database: reachable` | bestanden |
| T6 | `GET /metrics` | `app_http_requests_total`, `app_db_up`, `app_visits_total` vorhanden | bestanden |
| T7 | Prometheus `/api/v1/targets` | 4 von 4 Zielen `up` | bestanden |
| T8 | Grafana Health und Login | HTTP 200, Dashboard provisioniert, anonym → Login | bestanden |
| T9 | pytest Anwendung | 5 Tests bestanden | bestanden |
| T10 | pytest Ping-Exporter | 7 Tests bestanden | bestanden |
| T11 | `docker stop ml-ping-exporter`, ca. 85 s warten | `InstanceDown` wechselt auf `firing`, Webhook kommt an | bestanden |
| T12 | `docker start ml-ping-exporter` | Webhook mit `status=resolved` kommt an | bestanden |
| T13 | HTTPS und Basic Auth | ohne Login 401, mit Login 200, HTTP auf 9090 abgelehnt | bestanden |
| T14 | `scripts/verify.ps1` | alle Endpunkt-, TLS- und Zielprüfungen bestanden | bestanden |
| T15 | GitHub Actions CI | Teststufen, Compose, Build, Trivy-Scan und Integrationstest mit Alarmfall | bestanden (Lauf 49187554214, drei Jobs, Integrationstest 2m50s) |
| T16 | Trivy-Scan der selbst gebauten Images | keine bekannten behebbaren HIGH/CRITICAL | bestanden (`app`, `ping-exporter`, `alert-sink`, `nginx`: je 0/0) |
| T17 | Images per Digest gepinnt | alle Fremdimages mit `@sha256` | bestanden |

Zusätzlich prüft `scripts/verify.ps1` die Endpunkte über HTTP und HTTPS, die
Basic-Auth-Antworten, den Grafana-Login, alle aktiven Scrape-Ziele und den
Containerstatus. Der Lauf endete mit „Alle Prüfungen bestanden“.

**Zum Alarmtest:** Der Status wurde nicht nur behauptet, sondern über die
Prometheus-API und die Logs des Webhook-Empfängers geprüft. Gestoppt wurde der
`ping-exporter`. Nach rund 85 Sekunden meldete die Prometheus-API:

```text
InstanceDown / firing / instance ping-exporter:9101 / job ping
```

`alert-sink` protokollierte die Zustellung:

```text
ALERT status=firing name=InstanceDown job=ping instance=ping-exporter:9101
```

Nach `docker start ml-ping-exporter` kam auch die Entwarnung an:

```text
ALERT status=resolved name=InstanceDown job=ping instance=ping-exporter:9101
```

Damit ist die Kette Prometheus → Alertmanager → Webhook Ende-zu-Ende belegt.
`DatenbankNichtErreichbar`, `PingZielAusgefallen` und `HoheCPUAuslastung` wurden
nicht separat ausgelöst; die Prometheus-API bestätigt für alle Regeln eine
gültige Auswertung (`health=ok`). Belegt ist damit die Zustellkette, nicht jeder
einzelne Auslöser.

**Zum Image-Scan:** Gescannt wurden die vier Images, die dieses Projekt selbst
baut (`monitoring-lab-app`, `-ping-exporter`, `-alert-sink`, `-nginx`) mit
Trivy 0.58.0 und den Schweregraden `HIGH,CRITICAL` (nur behebbare Treffer). Für
alle vier lautet das Ergebnis `0 HIGH / 0 CRITICAL` in der Distributionsebene;
die App meldet zusätzlich `0` für Python-Pakete, nachdem `cryptography` auf
51.0.1 aktualisiert wurde. Die Fremdimages (MySQL, Prometheus, Alertmanager,
node-exporter, Grafana) werden zusätzlich geprüft, sind aber nicht Teil des
CI-Gates: Dort verbleiben einzelne behebbare Treffer, die nur der jeweilige
Hersteller durch ein neues Image beheben kann. Diese Grenze ist in Abschnitt 8
dokumentiert.

## 7. Screenshots

Alle Aufnahmen stammen aus dem realen Stack; es sind keine Mockups oder
nachträglich bearbeiteten Ansichten. Sie wurden nach der Aktivierung von TLS
und Login erneut aufgenommen und zeigen deshalb die tatsächlichen Oberflächen
über `https://localhost` – inklusive Zertifikatswarnung des Browsers, die bei
einem selbstsignierten Zertifikat erwartet wird.

### Webseite über nginx

![Webseite über nginx](images/app-ueber-nginx.png)

Die Seite zeigt die Anzahl der in MySQL gespeicherten Besuche, den
Datenbankstatus und die letzten Zeitstempel. Aufruf über `https://localhost:8443`,
also durch den TLS-terminierenden Reverse Proxy.

### Prometheus-Scrape-Ziele

![Prometheus-Scrape-Ziele](images/prometheus-targets.png)

Alle vier Jobs (`app`, `node`, `ping`, `prometheus`) sind `UP`. Der Aufruf
erfolgt über HTTPS und nach Basic Auth.

### Grafana-Anmeldung

![Grafana-Anmeldung](images/grafana-login.png)

Grafana ist ohne Anmeldung nicht erreichbar; die Login-Seite erscheint unter
`https://localhost:3000/login`.

### Grafana-Dashboard

![Grafana-Dashboard](images/grafana-dashboard.png)

Provisioniertes Dashboard mit Statuskacheln, CPU- und RAM-Verlauf,
HTTP-Anfrage-Rate und Ping-Latenz. Die Werte sind Live-Metriken aus dem Labor.

### Alarmfall

![Alarm InstanceDown im Status FIRING](images/prometheus-alert-firing.png)

Der Ping-Exporter wurde gestoppt; nach Ablauf der Wartezeit zeigt Prometheus den
Alarm `InstanceDown` als `FIRING`.

### Alertmanager

![Alertmanager mit aktivem Alarm](images/alertmanager-alarm.png)

Derselbe Alarm in der Alertmanager-Oberfläche, erreichbar über HTTPS und Basic
Auth. Die Statusseite zeigt Zustellweg und Konfiguration:

![Alertmanager-Status](images/alertmanager-status.png)

## 8. Sicherheitsbetrachtung und Grenzen

### Umgesetzt

- Keine Passwörter im Repository; `.env` und `secrets/` sind ausgeschlossen,
  `.env.example` enthält nur Platzhalter.
- Alle Oberflächen laufen über HTTPS; die Webseite ist zusätzlich über
  `https://localhost:8443` erreichbar.
- Prometheus und Alertmanager sind mit HTTP Basic Auth geschützt und antworten
  ohne Zugangsdaten mit HTTP 401.
- Grafana erlaubt keinen anonymen Zugriff, setzt `Secure`-Cookies und verlangt
  die Anmeldung mit dem Admin-Konto aus `.env`.
- MySQL ist nicht vom Host erreichbar; das Backend-Netz ist `internal`.
- Die Anwendung ist nur über nginx erreichbar, nicht direkt vom Host.
- App und Ping-Exporter laufen als nicht privilegierte Benutzer.
- Der Ping-Exporter erhält nur die Capability `NET_RAW` statt `privileged`.
- nginx sendet keine Versionsnummer und setzt grundlegende Security-Header.
- Healthchecks und `depends_on` verhindern einen Start ins Leere.
- Alle Images sind über Version **und** `sha256`-Digest gepinnt, nicht über
  `latest`.
- Die selbst gebauten Images erhalten beim Build die Sicherheitsupdates der
  Basis-Distribution; `pip`, `setuptools` und `wheel` werden aus der
  Laufzeitstufe entfernt.
- Trivy prüft die selbst gebauten Images bei jedem Push auf behebbare
  `HIGH`/`CRITICAL`-Schwachstellen und bricht die CI bei einem Treffer ab.

### Grenzen

Dies ist ein **Labor- und Portfolioprojekt**, kein Produktivbetrieb:

- Das TLS-Zertifikat ist selbstsigniert und wird beim ersten Start lokal
  erzeugt. Browser zeigen eine Warnung; es gibt keine automatische Erneuerung
  und keine Ausstellung durch eine vertrauenswürdige CA.
- Basic Auth nutzt ein einziges gemeinsames Konto ohne Rollen oder
  Einzelbenutzer; die htpasswd-Datei verwendet APR1-Hashes.
- Der Alertmanager stellt Benachrichtigungen nur an den internen
  Webhook-Empfänger zu. E-Mail, Chat oder Paging nach außen fehlen; der
  Empfänger dient dem Nachweis der Zustellkette, nicht dem Betrieb.
- Prometheus kann seinen eigenen Ausfall nicht melden, weil dann auch die
  Auswertung der Regeln steht.
- Die Fremdimages von Drittanbietern (MySQL, Prometheus, Alertmanager,
  node-exporter, Grafana) enthalten trotz Digest-Pinning einzelne behebbare
  `HIGH`-Treffer, das MySQL-Image zusätzlich einen `CRITICAL`-Treffer in
  Distributionspaketen. Diese lassen sich nur durch ein neues Hersteller-Image
  beheben und sind deshalb nicht Teil des CI-Gates; ein automatischer
  Update-Prozess (Renovate/Dependabot) fehlt.
- Es gibt keine Ressourcenlimits, keine Backup-Strategie und keine
  Hochverfügbarkeit. Die Retention beträgt 15 Tage.
- nginx selbst liefert keine Metriken; dafür wäre ein zusätzlicher Exporter
  nötig.
- `app_visits_total` wird beim ersten Request aus MySQL geladen; bei einem
  Datenbankausfall bleibt der zuletzt bekannte Wert stehen.
- Der Integrationstest in der CI prüft einen Alarmpfad auf einem
  GitHub-Runner. Er ersetzt keine dauerhafte Laborumgebung und keine
  Langzeitbeobachtung.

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

- **Echte Benachrichtigungskanäle** im Alertmanager, etwa E-Mail, Matrix oder
  Slack, statt des internen Webhook-Empfängers.
- **Zertifikatsverwaltung** mit einer vertrauenswürdigen CA (z. B. Let's Encrypt
  oder step-ca) und automatischer Erneuerung; HSTS erst danach sinnvoll.
- **OIDC/OAuth und Einzelkonten** statt eines gemeinsamen Basic-Auth-Kontos,
  etwa über `oauth2-proxy` vor Prometheus und Alertmanager.
- **nginx-Metriken** über `nginx-prometheus-exporter`; damit wäre auch der
  Proxy selbst überwacht.
- **MySQL-Exporter** für Verbindungen, Abfragen und Latenzen der Datenbank.
- **Loki und Promtail** für zentrale Logs statt `docker logs`.
- **Weitere Integrationstests** für die übrigen Alarmregeln und für
  Neustarts einzelner Dienste.
- **Automatische Image-Aktualisierung** (Renovate oder Dependabot) inklusive
  erneutem Trivy-Scan, damit Digest-Pins nicht veralten.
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
verbleibenden Lücken. Inzwischen sind Alertmanager, TLS, Authentifizierung und
ein Integrationstest in der CI hinzugekommen. Der nächste sinnvolle Schritt
wäre ein echter Benachrichtigungskanal und eine verwaltete Zertifikatskette.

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
├── nginx/
│   ├── Dockerfile
│   ├── lab-secrets.sh
│   └── nginx.conf
├── alertmanager/alertmanager.yml
├── alert-sink/
│   ├── app.py
│   └── Dockerfile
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
│   ├── alertmanager-alarm.png
│   ├── alertmanager-status.png
│   ├── app-ueber-nginx.png
│   ├── grafana-dashboard.png
│   ├── grafana-login.png
│   ├── prometheus-alert-firing.png
│   └── prometheus-targets.png
├── scripts/verify.ps1
├── secrets/              (generiert, per .gitignore ausgeschlossen)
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
- Prometheus – Alertmanager: <https://prometheus.io/docs/alerting/latest/alertmanager/>
- Prometheus – Exporters: <https://prometheus.io/docs/instrumenting/exporters/>
- nginx – HTTPS-Server: <https://nginx.org/en/docs/http/configuring_https_servers.html>
- nginx – Basic Auth: <https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html>
- node_exporter: <https://github.com/prometheus/node_exporter>
- Grafana – Provisioning: <https://grafana.com/docs/grafana/latest/administration/provisioning/>
- Flask: <https://flask.palletsprojects.com/>
- PyMySQL: <https://pymysql.readthedocs.io/>
- prometheus-client (Python): <https://github.com/prometheus/client_python>
- MySQL-Image: <https://hub.docker.com/_/mysql>

## Lizenz

MIT – siehe [LICENSE](LICENSE).
